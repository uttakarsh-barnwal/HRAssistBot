import sqlite3
from typing import Literal

from pydantic import BaseModel


class DataAccessError(Exception):
    """Raised when a database operation fails without leaking internal error details."""


class EmployeeProfile(BaseModel):
    id: int
    name: str
    email: str
    department: str
    designation: str
    manager_id: int | None
    manager_name: str | None
    join_date: str
    location: str


class LeaveBalanceItem(BaseModel):
    leave_type: str
    annual_quota: int
    year: int
    used: int
    remaining: int


class LeaveBalancesResult(BaseModel):
    employee_id: int
    year: int
    leave_type_found: bool
    requested_leave_type: str | None = None
    balances: list[LeaveBalanceItem]
    total_remaining: int


class LeaveRequestItem(BaseModel):
    id: int
    leave_type: str
    start_date: str
    end_date: str
    status: Literal["approved", "pending", "rejected"]
    days: int


class LeaveHistoryResult(BaseModel):
    employee_id: int
    requests: list[LeaveRequestItem]


def get_employee_profile(
    conn: sqlite3.Connection,
    emp_id: int,
) -> EmployeeProfile | None:
    """Return an employee's profile including manager name, or None if not found."""
    try:
        cursor = conn.execute(
            """
            SELECT
                e.id,
                e.name,
                e.email,
                e.department,
                e.designation,
                e.manager_id,
                m.name AS manager_name,
                e.join_date,
                e.location
            FROM employees e
            LEFT JOIN employees m ON e.manager_id = m.id
            WHERE e.id = ?
            """,
            (emp_id,),
        )
        row = cursor.fetchone()
    except sqlite3.Error as exc:
        raise DataAccessError("Unable to retrieve employee profile.") from exc

    if row is None:
        return None

    return EmployeeProfile(
        id=row[0],
        name=row[1],
        email=row[2],
        department=row[3],
        designation=row[4],
        manager_id=row[5],
        manager_name=row[6],
        join_date=row[7],
        location=row[8],
    )


def get_leave_balances(
    conn: sqlite3.Connection,
    emp_id: int,
    year: int,
    leave_type_name: str | None = None,
) -> LeaveBalancesResult:
    """Return leave balances for an employee and year, optionally filtered by leave type."""
    try:
        leave_type_id: int | None = None
        if leave_type_name is not None:
            type_row = conn.execute(
                """
                SELECT id
                FROM leave_types
                WHERE LOWER(name) = LOWER(?)
                """,
                (leave_type_name,),
            ).fetchone()
            if type_row is None:
                return LeaveBalancesResult(
                    employee_id=emp_id,
                    year=year,
                    leave_type_found=False,
                    requested_leave_type=leave_type_name,
                    balances=[],
                    total_remaining=0,
                )
            leave_type_id = type_row[0]

        rows = conn.execute(
            """
            SELECT
                lt.name,
                lt.annual_quota,
                lb.year,
                lb.used,
                lb.remaining
            FROM leave_balances lb
            JOIN leave_types lt ON lb.leave_type_id = lt.id
            WHERE lb.employee_id = ?
              AND lb.year = ?
              AND (? IS NULL OR lt.id = ?)
            ORDER BY lt.id
            """,
            (emp_id, year, leave_type_id, leave_type_id),
        ).fetchall()
    except sqlite3.Error as exc:
        raise DataAccessError("Unable to retrieve leave balances.") from exc

    balances = [
        LeaveBalanceItem(
            leave_type=row[0],
            annual_quota=row[1],
            year=row[2],
            used=row[3],
            remaining=row[4],
        )
        for row in rows
    ]
    total_remaining = sum(item.remaining for item in balances)

    return LeaveBalancesResult(
        employee_id=emp_id,
        year=year,
        leave_type_found=True,
        requested_leave_type=leave_type_name,
        balances=balances,
        total_remaining=total_remaining,
    )


def get_leave_history(
    conn: sqlite3.Connection,
    emp_id: int,
    limit: int = 10,
) -> LeaveHistoryResult:
    """Return recent leave requests for an employee, ordered most recent first."""
    try:
        rows = conn.execute(
            """
            SELECT
                lr.id,
                lt.name,
                lr.start_date,
                lr.end_date,
                lr.status,
                lr.days
            FROM leave_requests lr
            JOIN leave_types lt ON lr.leave_type_id = lt.id
            WHERE lr.employee_id = ?
            ORDER BY lr.start_date DESC, lr.id DESC
            LIMIT ?
            """,
            (emp_id, limit),
        ).fetchall()
    except sqlite3.Error as exc:
        raise DataAccessError("Unable to retrieve leave history.") from exc

    requests = [
        LeaveRequestItem(
            id=row[0],
            leave_type=row[1],
            start_date=row[2],
            end_date=row[3],
            status=row[4],
            days=row[5],
        )
        for row in rows
    ]
    return LeaveHistoryResult(employee_id=emp_id, requests=requests)
