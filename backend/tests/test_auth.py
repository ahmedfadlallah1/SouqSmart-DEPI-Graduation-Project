import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import auth, config
from app.main import app

USER = {"sub": "google-123", "email": "shopper@example.com", "name": "Shopper", "picture": None}


def test_session_token_round_trip():
    token = auth.create_session_token(USER)
    assert auth.decode_session_token(token) == USER


def test_expired_or_tampered_tokens_are_rejected():
    expired = jwt.encode({**USER, "exp": 1}, config.JWT_SECRET, algorithm=config.TOKEN_ALGORITHM)
    with pytest.raises(HTTPException) as expired_error:
        auth.decode_session_token(expired)
    assert expired_error.value.status_code == 401

    with pytest.raises(HTTPException) as wrong_signature:
        auth.decode_session_token(jwt.encode(USER, "not-the-secret-but-long-enough-for-hs256-signing", algorithm="HS256"))
    assert wrong_signature.value.status_code == 401


def test_current_user_requires_a_bearer_token():
    with pytest.raises(HTTPException) as missing:
        auth.current_user("")
    assert missing.value.status_code == 401
    assert "Google" in missing.value.detail


def test_google_sign_in_returns_our_own_token(monkeypatch):
    monkeypatch.setattr("app.routes.auth.verify_google_token", lambda credential: USER)
    response = TestClient(app).post("/api/v1/auth/google", json={"credential": "google-token"})

    assert response.status_code == 200
    body = response.json()
    assert {key: body["user"][key] for key in USER} == USER
    assert auth.decode_session_token(body["token"]) == USER


def test_google_sign_in_rejects_an_invalid_credential(monkeypatch):
    def reject(credential):
        raise HTTPException(status_code=401, detail="Invalid Google sign-in. Please try again.")

    monkeypatch.setattr("app.routes.auth.verify_google_token", reject)
    response = TestClient(app).post("/api/v1/auth/google", json={"credential": "bad"})
    assert response.status_code == 401


def test_chat_is_protected():
    response = TestClient(app).post(
        "/api/v1/chat", json={"session_id": "s1", "message": "hello"}
    )
    assert response.status_code == 401
    assert "sign in" in response.json()["detail"].lower()


def test_me_returns_the_signed_in_user():
    token = auth.create_session_token(USER)
    response = TestClient(app).get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert {key: response.json()[key] for key in USER} == USER
