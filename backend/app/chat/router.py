import functools
import sqlite3
import time
import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.auth.dependencies import current_employee
from app.chat.llm import GeminiLLMClient, LLMClient
from app.chat.rate_limit import SlidingWindowRateLimiter
from app.chat.service import handle_chat
from app.chat.validation import ChatRequest
from app.config import get_rate_limit_per_min
from app.db.connection import get_db
from app.logging_config import log_chat_event
from app.schemas import ChatResponse, ErrorDetail

router = APIRouter(tags=["chat"])

_rate_limiter: SlidingWindowRateLimiter | None = None


def get_rate_limiter() -> SlidingWindowRateLimiter:
    """Return the shared per-user rate limiter."""
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = SlidingWindowRateLimiter(max_requests=get_rate_limit_per_min())
    return _rate_limiter


@functools.lru_cache(maxsize=1)
def get_llm_client() -> LLMClient:
    """FastAPI dependency providing the cached GeminiLLMClient."""
    return GeminiLLMClient()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    request: Request,
    employee_id: int = Depends(current_employee),
    conn: sqlite3.Connection = Depends(get_db),
    llm_client: LLMClient = Depends(get_llm_client),
    rate_limiter: SlidingWindowRateLimiter = Depends(get_rate_limiter),
) -> ChatResponse | JSONResponse:
    """Process an authenticated employee's chat turn."""
    request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
    start = time.perf_counter()

    allowed, retry_after = rate_limiter.check(employee_id)
    if not allowed:
        latency_ms = (time.perf_counter() - start) * 1000.0
        log_chat_event(
            request_id=request_id,
            employee_id=employee_id,
            tools=[],
            latency_ms=latency_ms,
            error_code="RATE_LIMITED",
        )
        payload = ChatResponse(
            request_id=request_id,
            message=f"You are sending messages too quickly. Please wait {retry_after} seconds and try again.",
            widget=None,
            error=ErrorDetail(
                code="RATE_LIMITED",
                message="Rate limit exceeded.",
                retryable=True,
            ),
        )
        return JSONResponse(
            status_code=429,
            content=payload.model_dump(),
            headers={"Retry-After": str(retry_after)},
        )

    response, tools_summary, error_code = await handle_chat(
        request_id=request_id,
        employee_id=employee_id,
        chat_req=body,
        conn=conn,
        llm_client=llm_client,
    )

    latency_ms = (time.perf_counter() - start) * 1000.0
    log_chat_event(
        request_id=request_id,
        employee_id=employee_id,
        tools=tools_summary,
        latency_ms=latency_ms,
        error_code=error_code,
    )
    return response
