from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.security import create_access_token


def test_register_login_and_me(client: TestClient) -> None:
    register_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ananya@example.com",
            "full_name": "Ananya Iyer",
            "password": "SecurePassword!9",
            "role": "loan_officer",
        },
    )
    assert register_resp.status_code == 201
    data = register_resp.json()
    assert data["user"]["email"] == "ananya@example.com"
    assert data["user"]["role"] == "loan_officer"
    assert "hashed_password" not in data["user"]

    # Duplicate email rejected
    dup_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ananya@example.com",
            "full_name": "Ananya Duplicate",
            "password": "SecurePassword!9",
            "role": "loan_officer",
        },
    )
    assert dup_resp.status_code == 409

    # Login succeeds
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "ananya@example.com", "password": "SecurePassword!9"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    # Profile endpoint works
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "ananya@example.com"


def test_login_invalid_password_rejected(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "user@example.com",
            "full_name": "Test User",
            "password": "CorrectPassword1!",
            "role": "loan_officer",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "WrongPassword!"},
    )
    assert resp.status_code == 401


def test_rbac_audit_logs_admin_only(
    client: TestClient,
    officer_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    denied = client.get("/api/v1/auth/audit-logs", headers=officer_headers)
    assert denied.status_code == 403

    allowed = client.get("/api/v1/auth/audit-logs", headers=admin_headers)
    assert allowed.status_code == 200
    assert len(allowed.json()) >= 2


def test_expired_token_rejected(client: TestClient) -> None:
    expired_token = create_access_token(
        subject="00000000-0000-0000-0000-000000000001",
        role="loan_officer",
        expires_delta=timedelta(seconds=-5),
    )
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401
