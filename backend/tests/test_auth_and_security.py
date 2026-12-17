from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.core.security import sha256_hex
from app.models.admin_user import PasswordResetToken


def _login(client, email: str, password: str):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password, "remember_me": True},
    )


def test_authentication_lifecycle_and_security_headers(test_db_and_client):
    client = test_db_and_client["client"]

    # Unauthenticated access rejected
    unauth = client.get("/api/dashboard/overview")
    assert unauth.status_code == 401
    assert unauth.headers.get("X-Content-Type-Options") == "nosniff"
    assert unauth.headers.get("X-Frame-Options") == "DENY"

    # Invalid password rejected
    bad = _login(client, "admin@databridge.test", "WrongPass999")
    assert bad.status_code == 401

    # Valid login succeeds
    ok = _login(client, "admin@databridge.test", "AdminPass123!")
    assert ok.status_code == 200
    body = ok.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["email"] == "admin@databridge.test"

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Test Admin"

    # Refresh token rotation works and old refresh token is revoked
    refreshed = client.post("/api/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != body["refresh_token"]

    reuse_old = client.post("/api/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert reuse_old.status_code == 401

    # Logout revokes current session
    out = client.post("/api/auth/logout", json={"refresh_token": new_refresh}, headers=headers)
    assert out.status_code == 200
    after_logout = client.post("/api/auth/refresh", json={"refresh_token": new_refresh})
    assert after_logout.status_code == 401


def test_forgot_and_reset_password_flow(test_db_and_client):
    client = test_db_and_client["client"]
    session_factory = test_db_and_client["session_factory"]
    admin = test_db_and_client["admin"]

    fp = client.post("/api/auth/forgot-password", json={"email": admin.email})
    assert fp.status_code == 200

    # Insert known reset token directly to test reset completion endpoint
    raw_token = "reset-token-1234567890abcdef"
    db = session_factory()
    db.add(
        PasswordResetToken(
            user_id=admin.id,
            token_hash=sha256_hex(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=20),
        )
    )
    db.commit()
    db.close()

    reset_res = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "NewStrongPassword!99"},
    )
    assert reset_res.status_code == 200

    # Old password fails, new password succeeds
    assert _login(client, admin.email, "AdminPass123!").status_code == 401
    assert _login(client, admin.email, "NewStrongPassword!99").status_code == 200


def test_rbac_enforcement_for_settings(test_db_and_client):
    client = test_db_and_client["client"]
    op_login = _login(client, "operator@databridge.test", "OperatorPass123!")
    assert op_login.status_code == 200
    op_headers = {"Authorization": f"Bearer {op_login.json()['access_token']}"}

    # Operator can read settings, but PATCH requires admin role
    assert client.get("/api/settings", headers=op_headers).status_code == 200
    patch_res = client.patch("/api/settings", json={"default_batch_size": 500}, headers=op_headers)
    assert patch_res.status_code == 403
