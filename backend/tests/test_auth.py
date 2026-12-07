from collections.abc import Generator
from datetime import timedelta
import sqlite3

from fastapi.testclient import TestClient
import jwt
import pytest

from app.auth.jwt import ALGORITHM, create_access_token
from app.db.connection import get_db
from app.db.seed import seed_db
from app.main import app


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-at-least-32-bytes")
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    seed_db(conn)

    def override_get_db() -> Generator[sqlite3.Connection, None, None]:
        yield conn

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    conn.close()


def test_list_employees_returns_id_and_name_only(client: TestClient) -> None:
    resp = client.get("/auth/employees")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 10
    assert set(data[0].keys()) == {"id", "name"}


def test_login_issues_valid_jwt_with_sub_only(client: TestClient) -> None:
    resp = client.post("/auth/login", json={"employee_id": 2})
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"

    payload = jwt.decode(
        body["access_token"],
        "unit-test-secret-key-at-least-32-bytes",
        algorithms=[ALGORITHM],
    )
    assert payload["sub"] == "2"
    assert set(payload.keys()) == {"sub", "iat", "exp"}


def test_login_unknown_employee_returns_404(client: TestClient) -> None:
    resp = client.post("/auth/login", json={"employee_id": 9999})
    assert resp.status_code == 404


def test_me_requires_token_no_token(client: TestClient) -> None:
    resp = client.get("/auth/me")
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid or expired authentication token."


def test_me_rejects_tampered_token(client: TestClient) -> None:
    login_resp = client.post("/auth/login", json={"employee_id": 2})
    token = login_resp.json()["access_token"]
    header, payload, signature = token.split(".")
    tampered_sig = ("A" if signature[0] != "A" else "B") + signature[1:]
    tampered = f"{header}.{payload}.{tampered_sig}"

    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid or expired authentication token."


def test_me_rejects_expired_token(client: TestClient) -> None:
    expired_token = create_access_token(2, expires_delta=timedelta(seconds=-10))
    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid or expired authentication token."


def test_me_accepts_valid_token(client: TestClient) -> None:
    login_resp = client.post("/auth/login", json={"employee_id": 2})
    token = login_resp.json()["access_token"]

    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    profile = resp.json()
    assert profile["id"] == 2
    assert profile["name"] == "Rahul Verma"
    assert profile["manager_name"] == "Priya Sharma"
