from collections.abc import Generator
import sqlite3

from app.config import get_db_path
from app.db.seed import seed_db


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled."""
    conn = sqlite3.connect(db_path or get_db_path(), check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_and_seed_db(db_path: str | None = None) -> None:
    """Initialize schema and idempotently seed the database."""
    conn = get_connection(db_path)
    try:
        seed_db(conn)
    finally:
        conn.close()


def get_db() -> Generator[sqlite3.Connection, None, None]:
    """FastAPI dependency yielding a SQLite connection."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()
