import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

MAX_MESSAGE_LENGTH = 500
MAX_HISTORY_TURNS = 6
MAX_HISTORY_TEXT_LENGTH = 500

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")

_INJECTION_PATTERNS = [
    re.compile(r"\bignore\s+(all\s+)?(previous|prior|above)\s+instructions\b", re.IGNORECASE),
    re.compile(r"\bdisregard\s+(all\s+)?(previous|prior|above)\s+instructions\b", re.IGNORECASE),
    re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
    re.compile(r"\breveal\s+(your|the)\s+(system\s+)?(prompt|instructions)\b", re.IGNORECASE),
    re.compile(r"\badmin\s+mode\b", re.IGNORECASE),
    re.compile(r"\bdeveloper\s+mode\b", re.IGNORECASE),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
]


def strip_control_chars(text: str) -> str:
    """Remove ASCII control characters and strip leading/trailing whitespace."""
    return _CONTROL_CHARS_RE.sub("", text).strip()


class HistoryTurn(BaseModel):
    role: Literal["user", "model", "assistant"]
    text: str

    @field_validator("text", mode="before")
    @classmethod
    def sanitize_text(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("History text must be a string.")
        cleaned = strip_control_chars(value)
        return cleaned[:MAX_HISTORY_TEXT_LENGTH]


class ChatRequest(BaseModel):
    message: str
    history: list[HistoryTurn] = Field(default_factory=list)

    @field_validator("message", mode="before")
    @classmethod
    def validate_message(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Message must be a string.")
        cleaned = strip_control_chars(value)
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        if len(cleaned) > MAX_MESSAGE_LENGTH:
            raise ValueError(f"Message cannot exceed {MAX_MESSAGE_LENGTH} characters.")
        return cleaned

    @field_validator("history", mode="after")
    @classmethod
    def cap_history(cls, value: list[HistoryTurn]) -> list[HistoryTurn]:
        non_empty = [turn for turn in value if turn.text]
        return non_empty[-MAX_HISTORY_TURNS:]


def is_obvious_prompt_injection(message: str) -> bool:
    """Defense-in-depth check for obvious prompt injection phrases."""
    return any(pattern.search(message) for pattern in _INJECTION_PATTERNS)
