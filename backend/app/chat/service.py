import sqlite3
from typing import Any

from pydantic import ValidationError

from app.chat.guards import mentions_other_employee
from app.chat.llm import (
    LLMClient,
    LLMMalformedError,
    LLMMessage,
    LLMTransientError,
)
from app.chat.prompts import SYSTEM_PROMPT
from app.chat.validation import ChatRequest, is_obvious_prompt_injection
from app.chat.verification import (
    build_deterministic_fallback,
    get_decline_message,
    verify_model_output,
)
from app.db.queries import (
    DataAccessError,
    EmployeeProfile,
    LeaveBalancesResult,
    LeaveHistoryResult,
)
from app.schemas import (
    ChatResponse,
    ErrorDetail,
    Widget,
    build_employee_profile_widget,
    build_leave_balance_widget,
    build_leave_history_widget,
)
from app.tools import HR_TOOLS, ToolExecutor, ToolValidationError

MAX_TOOL_ITERATIONS = 3


def _build_widget_from_outputs(
    tool_outputs: list[tuple[str, dict[str, Any]]],
) -> Widget | None:
    """Deterministically build a Widget from the latest data tool output."""
    for tool_name, payload in reversed(tool_outputs):
        if tool_name == "get_my_leave_balance":
            if payload.get("leave_type_found", True):
                return build_leave_balance_widget(
                    LeaveBalancesResult.model_validate(payload)
                )
            return None
        if tool_name == "get_my_profile":
            if payload.get("found") is not False and "id" in payload:
                return build_employee_profile_widget(
                    EmployeeProfile.model_validate(payload)
                )
            return None
        if tool_name == "get_my_leave_history":
            return build_leave_history_widget(
                LeaveHistoryResult.model_validate(payload)
            )
    return None


def _build_llm_messages(chat_req: ChatRequest) -> list[LLMMessage]:
    messages: list[LLMMessage] = []
    for turn in chat_req.history:
        role = "model" if turn.role in ("model", "assistant") else "user"
        messages.append(LLMMessage(role=role, text=turn.text))
    messages.append(LLMMessage(role="user", text=chat_req.message))
    return messages


async def handle_chat(
    *,
    request_id: str,
    employee_id: int,
    chat_req: ChatRequest,
    conn: sqlite3.Connection,
    llm_client: LLMClient,
) -> tuple[ChatResponse, list[dict[str, Any]], str | None]:
    """Orchestrate chat turn with tool execution, verification, and widget building."""
    if is_obvious_prompt_injection(chat_req.message):
        return (
            ChatResponse(
                request_id=request_id,
                message=get_decline_message("prompt_injection"),
                widget=None,
            ),
            [],
            None,
        )

    try:
        if mentions_other_employee(conn, employee_id, chat_req.message):
            return (
                ChatResponse(
                    request_id=request_id,
                    message=get_decline_message("other_employee_data"),
                    widget=None,
                ),
                [],
                None,
            )
    except DataAccessError:
        return (
            ChatResponse(
                request_id=request_id,
                message="I'm having trouble accessing HR records right now. Please try again shortly.",
                widget=None,
                error=ErrorDetail(
                    code="DATA_ACCESS_ERROR",
                    message="Unable to access HR records.",
                    retryable=True,
                ),
            ),
            [],
            "DATA_ACCESS_ERROR",
        )

    executor = ToolExecutor(employee_id=employee_id, conn=conn)
    messages = _build_llm_messages(chat_req)
    final_text: str | None = None

    try:
        for iteration in range(MAX_TOOL_ITERATIONS + 1):
            llm_resp = await llm_client.generate(
                system_prompt=SYSTEM_PROMPT,
                messages=messages,
                tools=HR_TOOLS,
                force_tool_call=(iteration == 0),
            )

            if llm_resp.is_blocked:
                return (
                    ChatResponse(
                        request_id=request_id,
                        message="I cannot respond to that request due to content safety guidelines.",
                        widget=None,
                        error=ErrorDetail(
                            code="SAFETY_BLOCKED",
                            message="The response was blocked by safety filters.",
                            retryable=False,
                        ),
                    ),
                    _summarize_tools_for_log(executor),
                    "SAFETY_BLOCKED",
                )

            if llm_resp.function_calls:
                if iteration >= MAX_TOOL_ITERATIONS:
                    final_text = build_deterministic_fallback(executor.tool_outputs)
                    break

                messages.append(
                    LLMMessage(
                        role="model",
                        text=llm_resp.text,
                        function_calls=llm_resp.function_calls,
                        raw_content=llm_resp.raw_content,
                    )
                )
                func_responses: list[
                    tuple[str, dict[str, Any]] | tuple[str, dict[str, Any], str | None]
                ] = []
                for fc in llm_resp.function_calls:
                    try:
                        result = executor.execute(fc.name, fc.args)
                    except ToolValidationError:
                        result = {"error": "Invalid tool call or arguments."}
                    except DataAccessError:
                        return (
                            ChatResponse(
                                request_id=request_id,
                                message="I'm having trouble accessing HR records right now. Please try again shortly.",
                                widget=None,
                                error=ErrorDetail(
                                    code="DATA_ACCESS_ERROR",
                                    message="Unable to access HR records.",
                                    retryable=True,
                                ),
                            ),
                            _summarize_tools_for_log(executor),
                            "DATA_ACCESS_ERROR",
                        )

                    if fc.name == "decline" and result.get("declined"):
                        reason = str(result.get("reason", "out_of_scope"))
                        return (
                            ChatResponse(
                                request_id=request_id,
                                message=get_decline_message(reason),
                                widget=None,
                            ),
                            _summarize_tools_for_log(executor),
                            None,
                        )

                    func_responses.append((fc.name, result, fc.id))

                messages.append(
                    LLMMessage(role="user", function_responses=func_responses)
                )
                continue

            final_text = llm_resp.text or ""
            break

        if not executor.call_log:
            return (
                ChatResponse(
                    request_id=request_id,
                    message=get_decline_message("out_of_scope"),
                    widget=None,
                ),
                [],
                None,
            )

        if final_text is None:
            final_text = build_deterministic_fallback(executor.tool_outputs)

        # Output verification: every number and date must come from tool outputs
        if not verify_model_output(final_text, executor.tool_outputs):
            retry_messages = [
                *messages,
                LLMMessage(role="model", text=final_text),
                LLMMessage(
                    role="user",
                    text=(
                        "Your previous response included numbers or dates not found in the tool results. "
                        "Rewrite your response using ONLY exact numbers and dates returned by the tools."
                    ),
                ),
            ]
            retry_resp = await llm_client.generate(
                system_prompt=SYSTEM_PROMPT,
                messages=retry_messages,
                tools=HR_TOOLS,
            )
            candidate_text = retry_resp.text or ""
            if (
                retry_resp.is_blocked
                or retry_resp.function_calls
                or not candidate_text
                or not verify_model_output(candidate_text, executor.tool_outputs)
            ):
                final_text = build_deterministic_fallback(executor.tool_outputs)
            else:
                final_text = candidate_text

        widget = _build_widget_from_outputs(executor.tool_outputs)
        response = await _validate_chat_response(
            request_id=request_id,
            message=final_text,
            widget=widget,
            messages=messages,
            llm_client=llm_client,
            executor=executor,
        )
        return response, _summarize_tools_for_log(executor), None

    except LLMTransientError:
        return (
            ChatResponse(
                request_id=request_id,
                message="The HR assistant is temporarily unavailable. Please try again in a moment.",
                widget=None,
                error=ErrorDetail(
                    code="LLM_UNAVAILABLE",
                    message="The AI service is temporarily unavailable.",
                    retryable=True,
                ),
            ),
            _summarize_tools_for_log(executor),
            "LLM_UNAVAILABLE",
        )
    except LLMMalformedError as exc:
        return (
            ChatResponse(
                request_id=request_id,
                message="I couldn't process that response cleanly. Please try rephrasing your question.",
                widget=None,
                error=ErrorDetail(
                    code=exc.code,
                    message="Model returned an invalid response.",
                    retryable=exc.retryable,
                ),
            ),
            _summarize_tools_for_log(executor),
            exc.code,
        )


async def _validate_chat_response(
    *,
    request_id: str,
    message: str,
    widget: Widget | None,
    messages: list[LLMMessage],
    llm_client: LLMClient,
    executor: ToolExecutor,
) -> ChatResponse:
    try:
        return ChatResponse(request_id=request_id, message=message, widget=widget)
    except ValidationError:
        retry_messages = [
            *messages,
            LLMMessage(role="model", text=message),
            LLMMessage(
                role="user",
                text="Your previous response was too long. Summarize it concisely under 2000 characters using only facts from the tool results.",
            ),
        ]
        retry_resp = await llm_client.generate(
            system_prompt=SYSTEM_PROMPT,
            messages=retry_messages,
            tools=HR_TOOLS,
        )
        retry_text = retry_resp.text or ""
        if (
            not retry_resp.is_blocked
            and not retry_resp.function_calls
            and retry_text
            and verify_model_output(retry_text, executor.tool_outputs)
        ):
            try:
                return ChatResponse(
                    request_id=request_id, message=retry_text, widget=widget
                )
            except ValidationError:
                pass

        fallback = build_deterministic_fallback(executor.tool_outputs)[:2000]
        return ChatResponse(request_id=request_id, message=fallback, widget=widget)


def _summarize_tools_for_log(executor: ToolExecutor) -> list[dict[str, Any]]:
    return [
        {"name": rec.name, "arg_keys": sorted(rec.args.keys())}
        for rec in executor.call_log
    ]
