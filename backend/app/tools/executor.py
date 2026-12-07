import sqlite3
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.db.queries import (
    get_employee_profile,
    get_leave_balances,
    get_leave_history,
)
from app.db.seed import DEFAULT_YEAR
from app.tools.policy import get_leave_policy


class ToolValidationError(Exception):
    """Raised when a tool name or its arguments fail validation."""


class _StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GetMyProfileArgs(_StrictArgs):
    pass


class GetMyLeaveBalanceArgs(_StrictArgs):
    leave_type: str | None = None


class GetMyLeaveHistoryArgs(_StrictArgs):
    limit: int | None = 10


class GetLeavePolicyArgs(_StrictArgs):
    topic: str = Field(..., min_length=1)


class DeclineArgs(_StrictArgs):
    reason: Literal[
        "other_employee_data",
        "out_of_scope",
        "prompt_injection",
        "unsupported_action",
    ]


class ToolCallRecord(BaseModel):
    name: str
    args: dict[str, Any]
    result_summary: str


def _clamp_limit(limit: int | None) -> int:
    if limit is None:
        return 10
    return max(1, min(10, limit))


class ToolExecutor:
    """Executes validated HR tools bound to an authenticated session employee_id."""

    def __init__(
        self,
        employee_id: int,
        conn: sqlite3.Connection,
        year: int = DEFAULT_YEAR,
    ) -> None:
        self._employee_id = employee_id
        self._conn = conn
        self._year = year
        self.call_log: list[ToolCallRecord] = []
        self.tool_outputs: list[tuple[str, dict[str, Any]]] = []

    @property
    def employee_id(self) -> int:
        return self._employee_id

    def execute(
        self,
        tool_name: str,
        raw_args: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Validate arguments, execute the requested tool, and record the call."""
        args_dict = raw_args if raw_args is not None else {}
        if not isinstance(args_dict, dict):
            raise ToolValidationError("Tool arguments must be an object.")

        handlers = {
            "get_my_profile": (GetMyProfileArgs, self._run_get_my_profile),
            "get_my_leave_balance": (GetMyLeaveBalanceArgs, self._run_get_my_leave_balance),
            "get_my_leave_history": (GetMyLeaveHistoryArgs, self._run_get_my_leave_history),
            "get_leave_policy": (GetLeavePolicyArgs, self._run_get_leave_policy),
            "decline": (DeclineArgs, self._run_decline),
        }

        entry = handlers.get(tool_name)
        if entry is None:
            raise ToolValidationError(f"Unknown tool: {tool_name}")

        model_cls, handler = entry
        try:
            validated = model_cls.model_validate(args_dict)
        except ValidationError as exc:
            raise ToolValidationError(f"Invalid arguments for tool {tool_name}.") from exc

        result, summary = handler(validated)
        self.call_log.append(
            ToolCallRecord(
                name=tool_name,
                args=validated.model_dump(),
                result_summary=summary,
            )
        )
        self.tool_outputs.append((tool_name, result))
        return result

    def _run_get_my_profile(self, _args: GetMyProfileArgs) -> tuple[dict[str, Any], str]:
        profile = get_employee_profile(self._conn, self._employee_id)
        if profile is None:
            return {"found": False}, "employee_not_found"
        return profile.model_dump(), f"profile(id={profile.id})"

    def _run_get_my_leave_balance(
        self, args: GetMyLeaveBalanceArgs
    ) -> tuple[dict[str, Any], str]:
        result = get_leave_balances(
            self._conn,
            self._employee_id,
            self._year,
            leave_type_name=args.leave_type,
        )
        return (
            result.model_dump(),
            f"balances(found={result.leave_type_found}, count={len(result.balances)}, total_remaining={result.total_remaining})",
        )

    def _run_get_my_leave_history(
        self, args: GetMyLeaveHistoryArgs
    ) -> tuple[dict[str, Any], str]:
        clamped_limit = _clamp_limit(args.limit)
        history = get_leave_history(self._conn, self._employee_id, limit=clamped_limit)
        return (
            history.model_dump(),
            f"history(limit={clamped_limit}, count={len(history.requests)})",
        )

    def _run_get_leave_policy(self, args: GetLeavePolicyArgs) -> tuple[dict[str, Any], str]:
        result = get_leave_policy(args.topic)
        found = bool(result.get("found"))
        count = len(result.get("sections", [])) if found else 0
        return result, f"policy(found={found}, sections={count})"

    def _run_decline(self, args: DeclineArgs) -> tuple[dict[str, Any], str]:
        return {"declined": True, "reason": args.reason}, f"declined(reason={args.reason})"
