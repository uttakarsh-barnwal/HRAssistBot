from datetime import UTC, datetime, timedelta

import jwt

from app.config import get_jwt_secret

ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 1


def create_access_token(
    employee_id: int,
    expires_delta: timedelta | None = None,
) -> str:
    """Issue an HS256 JWT containing only the employee ID in `sub`."""
    now = datetime.now(UTC)
    exp = now + (expires_delta if expires_delta is not None else timedelta(hours=TOKEN_EXPIRE_HOURS))
    payload = {
        "sub": str(employee_id),
        "iat": now,
        "exp": exp,
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> int:
    """Validate an HS256 JWT and return the integer employee_id from `sub`."""
    try:
        payload = jwt.decode(
            token,
            get_jwt_secret(),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        sub = payload.get("sub")
        if sub is None:
            raise ValueError("Missing subject.")
        return int(sub)
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise ValueError("Invalid or expired token.") from exc
