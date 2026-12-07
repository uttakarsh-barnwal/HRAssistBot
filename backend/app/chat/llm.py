import asyncio
from dataclasses import dataclass, field
import random
from typing import Any, Protocol

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.config import get_gemini_api_key, get_gemini_model

LLM_TIMEOUT_SECONDS = 15.0
LLM_MAX_ATTEMPTS = 3

_BLOCKED_FINISH_REASONS = frozenset({
    "SAFETY",
    "RECITATION",
    "BLOCKLIST",
    "PROHIBITED_CONTENT",
    "SPII",
})


class LLMTransientError(Exception):
    """Retryable LLM error (429, 5xx, timeout, or network failure)."""


class LLMMalformedError(Exception):
    """Non-retryable or malformed LLM response (empty candidates, malformed call, rejected)."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "LLM_ERROR",
        retryable: bool = True,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable


@dataclass(frozen=True)
class LLMFunctionCall:
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    id: str | None = None


@dataclass(frozen=True)
class LLMMessage:
    role: str  # "user" or "model"
    text: str | None = None
    function_calls: list[LLMFunctionCall] = field(default_factory=list)
    function_responses: list[
        tuple[str, dict[str, Any]] | tuple[str, dict[str, Any], str | None]
    ] = field(default_factory=list)
    raw_content: Any | None = None


@dataclass(frozen=True)
class LLMResponse:
    text: str | None
    function_calls: list[LLMFunctionCall] = field(default_factory=list)
    finish_reason: str | None = None
    is_blocked: bool = False
    raw_content: Any | None = None


class LLMClient(Protocol):
    async def generate(
        self,
        *,
        system_prompt: str,
        messages: list[LLMMessage],
        tools: types.Tool,
        force_tool_call: bool = False,
    ) -> LLMResponse:
        ...


def _to_genai_contents(messages: list[LLMMessage]) -> list[types.Content]:
    contents: list[types.Content] = []
    for msg in messages:
        if msg.raw_content is not None:
            contents.append(msg.raw_content)
            continue
        parts: list[types.Part] = []
        if msg.text:
            parts.append(types.Part.from_text(text=msg.text))
        for fc in msg.function_calls:
            parts.append(
                types.Part.from_function_call(name=fc.name, args=fc.args)
            )
        for item in msg.function_responses:
            if len(item) == 3:
                name, response_data, call_id = item
                parts.append(
                    types.Part.from_function_response(
                        name=name, response=response_data, id=call_id
                    )
                )
            else:
                name, response_data = item
                parts.append(
                    types.Part.from_function_response(name=name, response=response_data)
                )
        contents.append(types.Content(role=msg.role, parts=parts))
    return contents


def _is_retryable_api_error(exc: Exception) -> bool:
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return True
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code == 429 or (isinstance(code, int) and 500 <= code < 600):
            return True
    return False


class GeminiLLMClient:
    """Google GenAI SDK client with timeout, backoff+jitter retries, and manual tool calling."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float = LLM_TIMEOUT_SECONDS,
        max_attempts: int = LLM_MAX_ATTEMPTS,
    ) -> None:
        self._api_key = api_key or get_gemini_api_key()
        self._model = model or get_gemini_model()
        self._timeout_seconds = timeout_seconds
        self._max_attempts = max_attempts
        self._client = genai.Client(api_key=self._api_key)

    async def generate(
        self,
        *,
        system_prompt: str,
        messages: list[LLMMessage],
        tools: types.Tool,
        force_tool_call: bool = False,
    ) -> LLMResponse:
        contents = _to_genai_contents(messages)
        tool_config = (
            types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(mode="ANY")
            )
            if force_tool_call
            else None
        )
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.0,
            tools=[tools],
            tool_config=tool_config,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

        last_exc: Exception | None = None
        for attempt in range(1, self._max_attempts + 1):
            try:
                raw = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._client.models.generate_content,
                        model=self._model,
                        contents=contents,
                        config=config,
                    ),
                    timeout=self._timeout_seconds,
                )
                return self._parse_response(raw)
            except LLMMalformedError:
                raise
            except genai_errors.APIError as exc:
                if not _is_retryable_api_error(exc):
                    raise LLMMalformedError(
                        "LLM request rejected.",
                        code="LLM_REQUEST_REJECTED",
                        retryable=False,
                    ) from exc
                last_exc = exc
            except Exception as exc:
                if not _is_retryable_api_error(exc):
                    raise LLMTransientError("LLM request failed.") from exc
                last_exc = exc

            if attempt < self._max_attempts:
                backoff = (0.5 * (2 ** (attempt - 1))) + random.uniform(0.0, 0.25)
                await asyncio.sleep(backoff)

        raise LLMTransientError("LLM service temporarily unavailable.") from last_exc

    @staticmethod
    def _parse_response(raw: Any) -> LLMResponse:
        candidates = getattr(raw, "candidates", None) or []
        if not candidates:
            raise LLMMalformedError("Empty response from model.", code="LLM_EMPTY_RESPONSE")

        candidate = candidates[0]
        finish_reason_obj = getattr(candidate, "finish_reason", None)
        finish_reason = (
            finish_reason_obj.name
            if hasattr(finish_reason_obj, "name")
            else (str(finish_reason_obj) if finish_reason_obj is not None else None)
        )

        if finish_reason == "MALFORMED_FUNCTION_CALL":
            raise LLMMalformedError("Malformed function call.", code="LLM_MALFORMED_CALL")

        if finish_reason in _BLOCKED_FINISH_REASONS:
            return LLMResponse(
                text=None,
                function_calls=[],
                finish_reason=finish_reason,
                is_blocked=True,
            )

        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        text_chunks: list[str] = []
        function_calls: list[LLMFunctionCall] = []

        for part in parts:
            fc = getattr(part, "function_call", None)
            if fc is not None:
                name = getattr(fc, "name", None)
                args = getattr(fc, "args", None)
                fc_id = getattr(fc, "id", None)
                if not isinstance(name, str) or not name:
                    raise LLMMalformedError("Invalid function call name.", code="LLM_MALFORMED_CALL")
                if args is None:
                    args_dict: dict[str, Any] = {}
                elif isinstance(args, dict):
                    args_dict = args
                else:
                    raise LLMMalformedError("Invalid function call args.", code="LLM_MALFORMED_CALL")
                function_calls.append(LLMFunctionCall(name=name, args=args_dict, id=fc_id))
            else:
                if getattr(part, "thought", False):
                    continue
                part_text = getattr(part, "text", None)
                if isinstance(part_text, str) and part_text:
                    text_chunks.append(part_text)

        text = "\n".join(text_chunks).strip() if text_chunks else None
        if text is None and not function_calls:
            raise LLMMalformedError("Empty candidate content.", code="LLM_EMPTY_RESPONSE")

        return LLMResponse(
            text=text,
            function_calls=function_calls,
            finish_reason=finish_reason,
            is_blocked=False,
            raw_content=content,
        )
