import sqlite3

import pytest

from app.db.queries import (
    DataAccessError,
    EmployeeProfile,
    LeaveBalancesResult,
    LeaveHistoryResult,
    get_employee_profile,
    get_leave_balances,
    get_leave_history,
)
from app.db.seed import DEFAULT_YEAR, seed_db


@pytest.fixture()
def db_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON;")
    seed_db(conn)
    yield conn
    conn.close()


def test_seed_is_idempotent_and_meets_edge_cases(db_conn: sqlite3.Connection) -> None:
    seed_db(db_conn)

    emp_count = db_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    lt_count = db_conn.execute("SELECT COUNT(*) FROM leave_types").fetchone()[0]
    bal_count = db_conn.execute("SELECT COUNT(*) FROM leave_balances").fetchone()[0]
    req_count = db_conn.execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0]

    assert emp_count == 10
    assert lt_count == 3
    assert bal_count == 30
    assert req_count == 34

    names = [r[0] for r in db_conn.execute("SELECT name FROM employees").fetchall()]
    assert any("Rahul" in n for n in names)
    assert any("Priya" in n for n in names)

    direct_reports = db_conn.execute(
        "SELECT COUNT(*) FROM employees WHERE manager_id = 1"
    ).fetchone()[0]
    assert direct_reports >= 3


def test_get_employee_profile_with_manager(db_conn: sqlite3.Connection) -> None:
    profile = get_employee_profile(db_conn, 2)
    assert isinstance(profile, EmployeeProfile)
    assert profile.name == "Rahul Verma"
    assert profile.manager_id == 1
    assert profile.manager_name == "Priya Sharma"


def test_get_employee_profile_without_manager(db_conn: sqlite3.Connection) -> None:
    profile = get_employee_profile(db_conn, 1)
    assert isinstance(profile, EmployeeProfile)
    assert profile.name == "Priya Sharma"
    assert profile.manager_id is None
    assert profile.manager_name is None


def test_get_employee_profile_not_found(db_conn: sqlite3.Connection) -> None:
    assert get_employee_profile(db_conn, 9999) is None


def test_get_leave_balances_all_and_total_computed(db_conn: sqlite3.Connection) -> None:
    result = get_leave_balances(db_conn, 2, DEFAULT_YEAR)
    assert isinstance(result, LeaveBalancesResult)
    assert result.leave_type_found is True
    assert len(result.balances) == 3
    assert result.total_remaining == sum(b.remaining for b in result.balances)
    assert result.total_remaining == 23


def test_get_leave_balances_filtered_case_insensitive(db_conn: sqlite3.Connection) -> None:
    result = get_leave_balances(db_conn, 2, DEFAULT_YEAR, leave_type_name="annual")
    assert result.leave_type_found is True
    assert len(result.balances) == 1
    assert result.balances[0].leave_type == "Annual"
    assert result.balances[0].remaining == 10
    assert result.total_remaining == 10


def test_get_leave_balances_zero_remaining_employee(db_conn: sqlite3.Connection) -> None:
    result = get_leave_balances(db_conn, 3, DEFAULT_YEAR)
    assert result.leave_type_found is True
    assert len(result.balances) == 3
    assert all(b.remaining == 0 for b in result.balances)
    assert result.total_remaining == 0


def test_get_leave_balances_unknown_type_returns_not_found(db_conn: sqlite3.Connection) -> None:
    result = get_leave_balances(db_conn, 2, DEFAULT_YEAR, leave_type_name="Sabbatical")
    assert result.leave_type_found is False
    assert result.requested_leave_type == "Sabbatical"
    assert result.balances == []
    assert result.total_remaining == 0


@pytest.mark.parametrize(
    "malicious_input",
    [
        "Annual' OR '1'='1",
        "'; DROP TABLE employees; --",
        "Annual UNION SELECT 1, 2, 3, 4, 5 --",
    ],
)
def test_get_leave_balances_sql_injection_is_inert(
    db_conn: sqlite3.Connection, malicious_input: str
) -> None:
    result = get_leave_balances(db_conn, 2, DEFAULT_YEAR, leave_type_name=malicious_input)
    assert result.leave_type_found is False
    assert result.balances == []
    assert result.total_remaining == 0

    emp_count = db_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    assert emp_count == 10


def test_get_leave_history_and_limit(db_conn: sqlite3.Connection) -> None:
    history = get_leave_history(db_conn, 2, limit=10)
    assert isinstance(history, LeaveHistoryResult)
    assert len(history.requests) >= 6
    assert any(r.status == "pending" for r in history.requests)
    # Most recent first
    assert history.requests[0].start_date >= history.requests[-1].start_date

    limited = get_leave_history(db_conn, 2, limit=3)
    assert len(limited.requests) == 3


def test_get_leave_history_new_joiner_empty(db_conn: sqlite3.Connection) -> None:
    history = get_leave_history(db_conn, 5, limit=10)
    assert history.employee_id == 5
    assert history.requests == []


def test_data_access_error_does_not_leak_sqlite_details() -> None:
    conn = sqlite3.connect(":memory:")
    # Schema intentionally not initialized -> sqlite3.OperationalError: no such table
    with pytest.raises(DataAccessError) as exc_info:
        get_employee_profile(conn, 1)
    assert "no such table" not in str(exc_info.value).lower()

    with pytest.raises(DataAccessError) as exc_info:
        get_leave_balances(conn, 1, DEFAULT_YEAR)
    assert "no such table" not in str(exc_info.value).lower()

    with pytest.raises(DataAccessError) as exc_info:
        get_leave_history(conn, 1)
    assert "no such table" not in str(exc_info.value).lower()

    conn.close()
