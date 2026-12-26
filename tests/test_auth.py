from datetime import datetime, timedelta, timezone

import jwt

from backend.security import JWT_ALGORITHM, JWT_SECRET, hash_password, verify_password


def test_health(client):
    assert client.get("/health").json() == {"status": "healthy"}


def test_hash_and_verify():
    hashed = hash_password("secret123")
    assert hashed != "secret123"
    assert verify_password("secret123", hashed)
    assert not verify_password("wrong", hashed)


def test_login_wrong_password(client):
    resp = client.post("/auth/login", data={"username": "analyst", "password": "wrong"})
    assert resp.status_code == 401


def test_me_without_token(client):
    assert client.get("/auth/me").status_code == 401


def test_me_returns_role(client, analyst_headers, approver_headers):
    assert client.get("/auth/me", headers=analyst_headers).json()["role"] == "analyst"
    assert client.get("/auth/me", headers=approver_headers).json()["role"] == "approver"


def test_forged_token_rejected(client):
    fake = jwt.encode({"sub": "analyst", "role": "approver"}, "wrong-secret-" * 4, algorithm="HS256")
    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {fake}"})
    assert resp.status_code == 401


def test_expired_token_rejected(client):
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    old = jwt.encode({"sub": "analyst", "exp": past}, JWT_SECRET, algorithm=JWT_ALGORITHM)
    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {old}"})
    assert resp.status_code == 401
