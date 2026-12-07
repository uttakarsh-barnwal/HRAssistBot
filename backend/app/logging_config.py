import json
import logging
from typing import Any

logger = logging.getLogger("hrassist")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def log_chat_event(
    *,
    request_id: str,
    employee_id: int | None,
    tools: list[dict[str, Any]],
    latency_ms: float,
    error_code: str | None = None,
) -> None:
    """Emit a structured JSON log line without message content or leave data values."""
    payload = {
        "event": "chat_request",
        "request_id": request_id,
        "employee_id": employee_id,
        "tools": tools,
        "latency_ms": round(latency_ms, 2),
        "error_code": error_code,
    }
    logger.info(json.dumps(payload))


def log_unhandled_error(*, request_id: str, exc_type: str) -> None:
    """Emit a structured JSON log line for an unhandled exception without message or traceback."""
    payload = {
        "event": "unhandled_error",
        "request_id": request_id,
        "exception_type": exc_type,
    }
    logger.error(json.dumps(payload))
