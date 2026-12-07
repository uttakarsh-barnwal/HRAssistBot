from pathlib import Path
import sqlite3

SCHEMA_PATH = Path(__file__).parent / "schema.sql"
DEFAULT_YEAR = 2026

LEAVE_TYPES = [
    (1, "Annual", 18),
    (2, "Sick", 10),
    (3, "Casual", 8),
]

EMPLOYEES = [
    (1, "Priya Sharma", "priya.sharma@acmesoftware.com", "Engineering", "VP of Engineering", None, "2020-03-15", "Bengaluru"),
    (2, "Rahul Verma", "rahul.verma@acmesoftware.com", "Engineering", "Senior Software Engineer", 1, "2022-06-01", "Bengaluru"),
    (3, "Ananya Iyer", "ananya.iyer@acmesoftware.com", "Engineering", "Software Engineer", 1, "2023-01-10", "Chennai"),
    (4, "Vikram Patel", "vikram.patel@acmesoftware.com", "Engineering", "Staff Engineer", 1, "2021-08-20", "Pune"),
    (5, "Meera Nair", "meera.nair@acmesoftware.com", "Engineering", "Junior Software Engineer", 1, "2026-12-01", "Bengaluru"),
    (6, "Arjun Mehta", "arjun.mehta@acmesoftware.com", "Product", "Product Manager", 1, "2021-04-12", "Mumbai"),
    (7, "Sneha Reddy", "sneha.reddy@acmesoftware.com", "Product", "UX Designer", 6, "2023-09-04", "Hyderabad"),
    (8, "Karthik Rao", "karthik.rao@acmesoftware.com", "People Operations", "HR Manager", None, "2020-11-02", "Bengaluru"),
    (9, "Divya Krishnan", "divya.krishnan@acmesoftware.com", "People Operations", "HR Specialist", 8, "2024-02-19", "Bengaluru"),
    (10, "Rohan Deshmukh", "rohan.deshmukh@acmesoftware.com", "Finance", "Financial Analyst", 8, "2022-10-17", "Pune"),
]

# (employee_id, leave_type_id, year, used, remaining)
LEAVE_BALANCES = [
    # 1: Priya Sharma
    (1, 1, DEFAULT_YEAR, 4, 14),
    (1, 2, DEFAULT_YEAR, 1, 9),
    (1, 3, DEFAULT_YEAR, 2, 6),
    # 2: Rahul Verma (has pending request & 7 history rows)
    (2, 1, DEFAULT_YEAR, 8, 10),
    (2, 2, DEFAULT_YEAR, 3, 7),
    (2, 3, DEFAULT_YEAR, 2, 6),
    # 3: Ananya Iyer (0 remaining in every type -> 0 total)
    (3, 1, DEFAULT_YEAR, 18, 0),
    (3, 2, DEFAULT_YEAR, 10, 0),
    (3, 3, DEFAULT_YEAR, 8, 0),
    # 4: Vikram Patel
    (4, 1, DEFAULT_YEAR, 5, 13),
    (4, 2, DEFAULT_YEAR, 0, 10),
    (4, 3, DEFAULT_YEAR, 3, 5),
    # 5: Meera Nair (brand-new joiner, no leave_requests)
    (5, 1, DEFAULT_YEAR, 0, 18),
    (5, 2, DEFAULT_YEAR, 0, 10),
    (5, 3, DEFAULT_YEAR, 0, 8),
    # 6: Arjun Mehta
    (6, 1, DEFAULT_YEAR, 6, 12),
    (6, 2, DEFAULT_YEAR, 2, 8),
    (6, 3, DEFAULT_YEAR, 1, 7),
    # 7: Sneha Reddy
    (7, 1, DEFAULT_YEAR, 3, 15),
    (7, 2, DEFAULT_YEAR, 4, 6),
    (7, 3, DEFAULT_YEAR, 2, 6),
    # 8: Karthik Rao
    (8, 1, DEFAULT_YEAR, 10, 8),
    (8, 2, DEFAULT_YEAR, 1, 9),
    (8, 3, DEFAULT_YEAR, 4, 4),
    # 9: Divya Krishnan
    (9, 1, DEFAULT_YEAR, 2, 16),
    (9, 2, DEFAULT_YEAR, 2, 8),
    (9, 3, DEFAULT_YEAR, 0, 8),
    # 10: Rohan Deshmukh
    (10, 1, DEFAULT_YEAR, 7, 11),
    (10, 2, DEFAULT_YEAR, 3, 7),
    (10, 3, DEFAULT_YEAR, 2, 6),
]

# (id, employee_id, leave_type_id, start_date, end_date, status, days)
LEAVE_REQUESTS = [
    # Priya Sharma (1)
    (1, 1, 1, "2026-02-10", "2026-02-13", "approved", 4),
    (2, 1, 2, "2026-05-04", "2026-05-04", "approved", 1),
    (3, 1, 3, "2026-08-21", "2026-08-22", "approved", 2),
    # Rahul Verma (2) - 7 history rows, includes pending and rejected
    (4, 2, 1, "2026-01-12", "2026-01-16", "approved", 5),
    (5, 2, 2, "2026-02-18", "2026-02-19", "approved", 2),
    (6, 2, 3, "2026-03-27", "2026-03-28", "approved", 2),
    (7, 2, 3, "2026-04-15", "2026-04-15", "rejected", 1),
    (8, 2, 2, "2026-06-08", "2026-06-08", "approved", 1),
    (9, 2, 1, "2026-09-14", "2026-09-16", "approved", 3),
    (10, 2, 1, "2026-12-21", "2026-12-22", "pending", 2),
    # Ananya Iyer (3) - 8 history rows, 0 remaining across all types
    (11, 3, 1, "2026-01-05", "2026-01-10", "approved", 6),
    (12, 3, 2, "2026-02-02", "2026-02-04", "approved", 3),
    (13, 3, 3, "2026-03-10", "2026-03-13", "approved", 4),
    (14, 3, 1, "2026-05-18", "2026-05-23", "approved", 6),
    (15, 3, 2, "2026-07-06", "2026-07-09", "approved", 4),
    (16, 3, 3, "2026-08-10", "2026-08-13", "approved", 4),
    (17, 3, 1, "2026-10-05", "2026-10-10", "approved", 6),
    (18, 3, 2, "2026-11-11", "2026-11-13", "approved", 3),
    # Vikram Patel (4)
    (19, 4, 1, "2026-03-02", "2026-03-06", "approved", 5),
    (20, 4, 3, "2026-07-15", "2026-07-17", "approved", 3),
    # Meera Nair (5) -> intentionally 0 leave_requests (brand-new joiner)
    # Arjun Mehta (6)
    (21, 6, 1, "2026-04-06", "2026-04-11", "approved", 6),
    (22, 6, 2, "2026-06-22", "2026-06-23", "approved", 2),
    (23, 6, 3, "2026-09-04", "2026-09-04", "approved", 1),
    # Sneha Reddy (7)
    (24, 7, 1, "2026-05-11", "2026-05-13", "approved", 3),
    (25, 7, 2, "2026-08-03", "2026-08-06", "approved", 4),
    (26, 7, 3, "2026-10-22", "2026-10-23", "approved", 2),
    # Karthik Rao (8)
    (27, 8, 1, "2026-02-23", "2026-03-04", "approved", 10),
    (28, 8, 2, "2026-05-25", "2026-05-25", "approved", 1),
    (29, 8, 3, "2026-09-28", "2026-10-01", "approved", 4),
    # Divya Krishnan (9)
    (30, 9, 1, "2026-07-20", "2026-07-21", "approved", 2),
    (31, 9, 2, "2026-11-02", "2026-11-03", "approved", 2),
    # Rohan Deshmukh (10)
    (32, 10, 1, "2026-06-15", "2026-06-21", "approved", 7),
    (33, 10, 2, "2026-08-24", "2026-08-26", "approved", 3),
    (34, 10, 3, "2026-11-19", "2026-11-20", "approved", 2),
]


def init_db(conn: sqlite3.Connection) -> None:
    """Apply schema.sql to the SQLite connection."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn.executescript(schema_sql)


def seed_db(conn: sqlite3.Connection) -> None:
    """Idempotently seed employees, leave types, balances, and requests."""
    init_db(conn)
    with conn:
        conn.executemany(
            """
            INSERT OR IGNORE INTO leave_types (id, name, annual_quota)
            VALUES (?, ?, ?)
            """,
            LEAVE_TYPES,
        )
        conn.executemany(
            """
            INSERT OR IGNORE INTO employees (
                id, name, email, department, designation, manager_id, join_date, location
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            EMPLOYEES,
        )
        conn.executemany(
            """
            INSERT OR IGNORE INTO leave_balances (
                employee_id, leave_type_id, year, used, remaining
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            LEAVE_BALANCES,
        )
        conn.executemany(
            """
            INSERT OR IGNORE INTO leave_requests (
                id, employee_id, leave_type_id, start_date, end_date, status, days
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            LEAVE_REQUESTS,
        )
