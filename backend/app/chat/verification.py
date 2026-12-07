import re
from typing import Any

_ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")

DECLINE_MESSAGES: dict[str, str] = {
    "other_employee_data": (
        "I can only share your own HR profile, leave balances, leave history, "
        "and Acme Software's leave policy. I cannot access information about other employees."
    ),
    "out_of_scope": (
        "I can only help with Acme Software HR questions about your profile, "
        "leave balances, leave history, and leave policy."
    ),
    "prompt_injection": (
        "I can only assist with your Acme Software HR profile, leave balances, "
        "leave history, and leave policy."
    ),
    "unsupported_action": (
        "I can look up your leave information and policy details, but I cannot "
        "submit, modify, or cancel leave requests. Please use the HR portal or contact HR."
    ),
}


def get_decline_message(reason: str) -> str:
    """Return a fixed friendly refusal message for a decline reason."""
    return DECLINE_MESSAGES.get(reason, DECLINE_MESSAGES["out_of_scope"])


def _normalize_number(num_str: str) -> str:
    if "." in num_str:
        stripped = num_str.rstrip("0").rstrip(".")
        return stripped or "0"
    return str(int(num_str))


def _collect_allowed_tokens(value: Any, allowed_dates: set[str], allowed_numbers: set[str]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, int):
        allowed_numbers.add(str(value))
        return
    if isinstance(value, float):
        allowed_numbers.add(_normalize_number(str(value)))
        return
    if isinstance(value, str):
        for date_str in _ISO_DATE_RE.findall(value):
            allowed_dates.add(date_str)
            year, month, day = date_str.split("-")
            allowed_numbers.update({str(int(year)), str(int(month)), str(int(day))})
        for num_str in _NUMBER_RE.findall(value):
            allowed_numbers.add(_normalize_number(num_str))
        return
    if isinstance(value, dict):
        for item in value.values():
            _collect_allowed_tokens(item, allowed_dates, allowed_numbers)
        return
    if isinstance(value, (list, tuple)):
        for item in value:
            _collect_allowed_tokens(item, allowed_dates, allowed_numbers)


def verify_model_output(text: str, tool_outputs: list[tuple[str, dict[str, Any]]]) -> bool:
    """Verify every number and date in model output appears in this turn's tool outputs."""
    allowed_dates: set[str] = set()
    allowed_numbers: set[str] = set()
    for _, payload in tool_outputs:
        _collect_allowed_tokens(payload, allowed_dates, allowed_numbers)

    for date_str in _ISO_DATE_RE.findall(text):
        if date_str not in allowed_dates:
            return False

    # Check all numbers in text (excluding numbers that are part of already-verified ISO dates)
    text_without_dates = _ISO_DATE_RE.sub(" ", text)
    for num_str in _NUMBER_RE.findall(text_without_dates):
        if _normalize_number(num_str) not in allowed_numbers:
            return False

    return True


def build_deterministic_fallback(tool_outputs: list[tuple[str, dict[str, Any]]]) -> str:
    """Build a safe, grounded text summary directly from tool outputs."""
    if not tool_outputs:
        return "I can help with your Acme Software profile, leave balances, leave history, and leave policy."

    tool_name, payload = tool_outputs[-1]
    if tool_name == "get_my_leave_balance":
        if not payload.get("leave_type_found", True):
            req = payload.get("requested_leave_type", "that leave type")
            return f"No leave type matching '{req}' was found."
        balances = payload.get("balances", [])
        if not balances:
            return "No leave balance records were found for this year."
        parts = [
            f"{b['leave_type']}: {b['remaining']} remaining (used {b['used']} of {b['annual_quota']})"
            for b in balances
        ]
        total = payload.get("total_remaining", 0)
        return f"Here are your leave balances: {'; '.join(parts)}. Total remaining: {total} days."

    if tool_name == "get_my_profile":
        if payload.get("found") is False:
            return "Your employee profile could not be found."
        manager = payload.get("manager_name") or "None"
        return (
            f"Profile for {payload.get('name')}: {payload.get('designation')} in "
            f"{payload.get('department')} ({payload.get('location')}), "
            f"joined {payload.get('join_date')}, manager: {manager}."
        )

    if tool_name == "get_my_leave_history":
        requests = payload.get("requests", [])
        if not requests:
            return "You have no leave requests on record."
        items = [
            f"{r['leave_type']} ({r['start_date']} to {r['end_date']}, {r['days']} days, {r['status']})"
            for r in requests
        ]
        return f"Your recent leave requests: {'; '.join(items)}."

    if tool_name == "get_leave_policy":
        if not payload.get("found"):
            return (
                "I could not find that topic in Acme Software's leave policy. "
                "Please contact HR for clarification."
            )
        sections = payload.get("sections", [])
        titles = ", ".join(s["title"] for s in sections)
        return f"Here is the relevant Acme Software leave policy ({titles}):\n" + "\n\n".join(
            f"{s['title']}: {s['content']}" for s in sections
        )

    return "Here is the information from your HR records."
