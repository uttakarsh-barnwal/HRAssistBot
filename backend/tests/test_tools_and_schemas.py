import sqlite3

from pydantic import TypeAdapter, ValidationError
import pytest

from app.db.queries import get_employee_profile, get_leave_balances, get_leave_history
from app.db.seed import DEFAULT_YEAR, seed_db
from app.schemas import (
    ChatResponse,
    EmployeeProfileWidget,
    LeaveBalanceWidget,
    LeaveHistoryWidget,
    Widget,
    build_employee_profile_widget,
    build_leave_balance_widget,
    build_leave_history_widget,
)
from app.tools import FUNCTION_DECLARATIONS, ToolExecutor, ToolValidationError, get_leave_policy


@pytest.fixture()
def db_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON;")
    seed_db(conn)
    yield conn
    conn.close()


def test_declarations_have_no_employee_id_parameter() -> None:
    names = {decl.name for decl in FUNCTION_DECLARATIONS}
    assert names == {
        "get_my_profile",
        "get_my_leave_balance",
        "get_my_leave_history",
        "get_leave_policy",
        "decline",
    }
    for decl in FUNCTION_DECLARATIONS:
        props = (decl.parameters.properties or {}) if decl.parameters else {}
        assert "employee_id" not in props


def test_executor_rejects_unknown_tool(db_conn: sqlite3.Connection) -> None:
    executor = ToolExecutor(employee_id=2, conn=db_conn)
    with pytest.raises(ToolValidationError):
        executor.execute("run_sql", {"query": "SELECT * FROM employees"})
    assert executor.call_log == []


@pytest.mark.parametrize(
    ("tool_name", "args"),
    [
        ("get_my_profile", {"employee_id": 1}),
        ("get_my_leave_balance", {"employee_id": 1}),
        ("get_my_leave_balance", {"leave_type": "Annual", "employee_id": 1}),
        ("get_my_leave_history", {"limit": 5, "employee_id": 1}),
        ("get_leave_policy", {"topic": "accrual", "employee_id": 1}),
        ("decline", {"reason": "out_of_scope", "extra": True}),
    ],
)
def test_executor_rejects_extra_args_including_employee_id(
    db_conn: sqlite3.Connection,
    tool_name: str,
    args: dict[str, object],
) -> None:
    executor = ToolExecutor(employee_id=2, conn=db_conn)
    with pytest.raises(ToolValidationError):
        executor.execute(tool_name, args)
    assert executor.call_log == []


def test_executor_limit_clamping(db_conn: sqlite3.Connection) -> None:
    executor = ToolExecutor(employee_id=2, conn=db_conn)

    res_low = executor.execute("get_my_leave_history", {"limit": 0})
    assert len(res_low["requests"]) == 1
    assert "limit=1" in executor.call_log[-1].result_summary

    res_neg = executor.execute("get_my_leave_history", {"limit": -5})
    assert len(res_neg["requests"]) == 1
    assert "limit=1" in executor.call_log[-1].result_summary

    res_high = executor.execute("get_my_leave_history", {"limit": 50})
    # Rahul has 7 requests, and limit is clamped to 10
    assert len(res_high["requests"]) == 7
    assert "limit=10" in executor.call_log[-1].result_summary


def test_executor_records_calls_and_uses_session_employee(db_conn: sqlite3.Connection) -> None:
    executor = ToolExecutor(employee_id=2, conn=db_conn)
    profile = executor.execute("get_my_profile")
    assert profile["id"] == 2
    assert profile["name"] == "Rahul Verma"

    balance = executor.execute("get_my_leave_balance", {"leave_type": "Annual"})
    assert balance["employee_id"] == 2
    assert balance["total_remaining"] == 10

    declined = executor.execute("decline", {"reason": "other_employee_data"})
    assert declined == {"declined": True, "reason": "other_employee_data"}

    assert [c.name for c in executor.call_log] == [
        "get_my_profile",
        "get_my_leave_balance",
        "decline",
    ]


def test_get_leave_policy_found_and_not_found() -> None:
    sick_note = get_leave_policy("sick note")
    assert sick_note["found"] is True
    assert any("Sick-Note Rule" == s["title"] for s in sick_note["sections"])

    accrual = get_leave_policy("accrual")
    assert accrual["found"] is True
    assert any("Accrual" == s["title"] for s in accrual["sections"])

    carry_forward = get_leave_policy("carry forward")
    assert carry_forward == {"found": False}

    parental = get_leave_policy("parental leave")
    assert parental == {"found": False}


def test_widget_builders_match_db_rows_exactly(db_conn: sqlite3.Connection) -> None:
    adapter = TypeAdapter(Widget)

    db_profile = get_employee_profile(db_conn, 2)
    assert db_profile is not None
    profile_widget = build_employee_profile_widget(db_profile)
    assert isinstance(profile_widget, EmployeeProfileWidget)
    assert profile_widget.model_dump() == {
        "type": "employee_profile",
        "id": db_profile.id,
        "name": db_profile.name,
        "email": db_profile.email,
        "department": db_profile.department,
        "designation": db_profile.designation,
        "manager_name": db_profile.manager_name,
        "join_date": db_profile.join_date,
        "location": db_profile.location,
    }
    assert isinstance(adapter.validate_python(profile_widget.model_dump()), EmployeeProfileWidget)

    db_balances = get_leave_balances(db_conn, 2, DEFAULT_YEAR)
    balance_widget = build_leave_balance_widget(db_balances)
    assert isinstance(balance_widget, LeaveBalanceWidget)
    assert balance_widget.total_remaining == db_balances.total_remaining
    assert [
        (i.leave_type, i.quota, i.used, i.remaining) for i in balance_widget.items
    ] == [
        (b.leave_type, b.annual_quota, b.used, b.remaining) for b in db_balances.balances
    ]
    assert isinstance(adapter.validate_python(balance_widget.model_dump()), LeaveBalanceWidget)

    db_history = get_leave_history(db_conn, 2, limit=10)
    history_widget = build_leave_history_widget(db_history)
    assert isinstance(history_widget, LeaveHistoryWidget)
    assert [r.model_dump() for r in history_widget.rows] == [
        r.model_dump() for r in db_history.requests
    ]
    assert isinstance(adapter.validate_python(history_widget.model_dump()), LeaveHistoryWidget)


def test_chat_response_message_max_length() -> None:
    valid = ChatResponse(request_id="req-1", message="Hello")
    assert valid.widget is None
    assert valid.error is None

    with pytest.raises(ValidationError):
        ChatResponse(request_id="req-2", message="x" * 2001)
