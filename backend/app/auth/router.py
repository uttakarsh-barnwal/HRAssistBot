import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.auth.dependencies import current_employee
from app.auth.jwt import create_access_token
from app.db.connection import get_db
from app.db.queries import DataAccessError, EmployeeProfile, get_employee_profile

router = APIRouter(prefix="/auth", tags=["auth"])


class EmployeeOption(BaseModel):
    id: int
    name: str


class LoginRequest(BaseModel):
    employee_id: int


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.get("/employees", response_model=list[EmployeeOption])
def list_employees(conn: sqlite3.Connection = Depends(get_db)) -> list[EmployeeOption]:
    """Return id and name only for the mock sign-in dropdown."""
    try:
        rows = conn.execute(
            "SELECT id, name FROM employees ORDER BY id"
        ).fetchall()
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load employees.",
        ) from exc

    return [EmployeeOption(id=row[0], name=row[1]) for row in rows]


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> TokenResponse:
    """Issue a signed JWT for the selected employee_id."""
    try:
        profile = get_employee_profile(conn, body.employee_id)
    except DataAccessError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service error.",
        ) from exc

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    token = create_access_token(profile.id)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=EmployeeProfile)
def get_me(
    employee_id: int = Depends(current_employee),
    conn: sqlite3.Connection = Depends(get_db),
) -> EmployeeProfile:
    """Return the authenticated employee's profile."""
    try:
        profile = get_employee_profile(conn, employee_id)
    except DataAccessError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load employee profile.",
        ) from exc

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )
    return profile
