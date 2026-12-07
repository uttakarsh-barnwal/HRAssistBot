from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.jwt import decode_access_token

_bearer_scheme = HTTPBearer(auto_error=False)
_AUTH_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid or expired authentication token.",
    headers={"WWW-Authenticate": "Bearer"},
)


def current_employee(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> int:
    """Validate Bearer JWT and return the authenticated session employee_id."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _AUTH_ERROR

    try:
        return decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise _AUTH_ERROR from exc
