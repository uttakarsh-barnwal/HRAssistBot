import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "hrassist.db"


def get_jwt_secret() -> str:
    """Return the JWT signing secret from environment variables."""
    secret = os.environ.get("JWT_SECRET", "").strip()
    if not secret:
        raise RuntimeError("JWT_SECRET environment variable is not configured.")
    return secret


def get_db_path() -> str:
    """Return the SQLite database path from environment variables."""
    return os.environ.get("DB_PATH", str(DEFAULT_DB_PATH))
