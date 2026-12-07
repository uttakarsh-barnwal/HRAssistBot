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


def get_gemini_api_key() -> str:
    """Return the Gemini API key from environment variables."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not configured.")
    return key


def get_gemini_model() -> str:
    """Return the Gemini model name from environment variables."""
    return os.environ.get("GEMINI_MODEL", "").strip() or "gemini-2.5-flash"


def get_rate_limit_per_min() -> int:
    """Return per-user requests-per-minute limit from environment variables."""
    raw = os.environ.get("RATE_LIMIT_PER_MIN", "10").strip()
    try:
        val = int(raw)
        return max(1, val)
    except ValueError:
        return 10
