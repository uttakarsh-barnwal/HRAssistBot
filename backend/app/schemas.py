from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field

from app.db.queries import EmployeeProfile, LeaveBalancesResult, LeaveHistoryResult


class LeaveBalanceWidgetItem(BaseModel):
    leave_type: str
    quota: int
    used: int
    remaining: int


class LeaveBalanceWidget(BaseModel):
    type: Literal["leave_balance"] = "leave_balance"
    items: list[LeaveBalanceWidgetItem]
    total_remaining: int


class EmployeeProfileWidget(BaseModel):
    type: Literal["employee_profile"] = "employee_profile"
    id: int
    name: str
    email: str
    department: str
    designation: str
    manager_name: str | None
    join_date: str
    location: str


class LeaveHistoryRow(BaseModel):
    id: int
    leave_type: str
    start_date: str
    end_date: str
    status: Literal["approved", "pending", "rejected"]
    days: int


class LeaveHistoryWidget(BaseModel):
    type: Literal["leave_history"] = "leave_history"
    rows: list[LeaveHistoryRow]


Widget = Annotated[
    Union[LeaveBalanceWidget, EmployeeProfileWidget, LeaveHistoryWidget],
    Field(discriminator="type"),
]


class ErrorDetail(BaseModel):
    code: str
    message: str
    retryable: bool


class ChatResponse(BaseModel):
    request_id: str
    message: str = Field(..., max_length=2000)
    widget: Widget | None = None
    error: ErrorDetail | None = None


def build_leave_balance_widget(result: LeaveBalancesResult) -> LeaveBalanceWidget:
    """Deterministically build a LeaveBalanceWidget from DB query results."""
    items = [
        LeaveBalanceWidgetItem(
            leave_type=b.leave_type,
            quota=b.annual_quota,
            used=b.used,
            remaining=b.remaining,
        )
        for b in result.balances
    ]
    return LeaveBalanceWidget(
        items=items,
        total_remaining=result.total_remaining,
    )


def build_employee_profile_widget(profile: EmployeeProfile) -> EmployeeProfileWidget:
    """Deterministically build an EmployeeProfileWidget from DB query results."""
    return EmployeeProfileWidget(
        id=profile.id,
        name=profile.name,
        email=profile.email,
        department=profile.department,
        designation=profile.designation,
        manager_name=profile.manager_name,
        join_date=profile.join_date,
        location=profile.location,
    )


def build_leave_history_widget(history: LeaveHistoryResult) -> LeaveHistoryWidget:
    """Deterministically build a LeaveHistoryWidget from DB query results."""
    rows = [
        LeaveHistoryRow(
            id=r.id,
            leave_type=r.leave_type,
            start_date=r.start_date,
            end_date=r.end_date,
            status=r.status,
            days=r.days,
        )
        for r in history.requests
    ]
    return LeaveHistoryWidget(rows=rows)
