import re
import sqlite3

from app.db.queries import DataAccessError

_NAME_TOKEN_RE = re.compile(r"[a-z]{3,}")
_GROUP_NOUN_RE = re.compile(
    r"\b(?:manager|boss|team|direct reports?|colleagues?|everyone|all employees|someone)\b",
    re.IGNORECASE,
)
_HR_DATA_NOUN_RE = re.compile(
    r"\b(?:balance|leave|leaves|days|history)\b",
    re.IGNORECASE,
)


def mentions_other_employee(
    conn: sqlite3.Connection,
    employee_id: int,
    message: str,
) -> bool:
    """Return True if the message appears to ask about another employee's data."""
    if _GROUP_NOUN_RE.search(message) and _HR_DATA_NOUN_RE.search(message):
        return True

    try:
        rows = conn.execute("SELECT id, name FROM employees").fetchall()
    except sqlite3.Error as exc:
        raise DataAccessError("Unable to verify employee directory.") from exc

    own_tokens: set[str] = set()
    other_tokens: set[str] = set()
    for emp_id, name in rows:
        tokens = set(_NAME_TOKEN_RE.findall(str(name).lower()))
        if emp_id == employee_id:
            own_tokens.update(tokens)
        else:
            other_tokens.update(tokens)

    target_tokens = other_tokens - own_tokens
    if not target_tokens:
        return False

    pattern = re.compile(
        r"\b(?:" + "|".join(re.escape(tok) for tok in sorted(target_tokens)) + r")\b",
        re.IGNORECASE,
    )
    return bool(pattern.search(message))
