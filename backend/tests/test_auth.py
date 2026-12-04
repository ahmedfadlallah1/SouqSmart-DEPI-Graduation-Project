import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import auth
from app.main import app

URL = "https://testserver"
LOGIN = "/api/v1/auth/google"
CALLBACK = LOGIN + "/callback"
ME = "/api/v1/auth/me"
LOGOUT = "/api/v1/auth/logout"
USER = {"sub": "google-123", "email": "shopper@example.com", "name": "Shopper", "picture": None}


def test_expired_or_tampered_sessions_are_rejected(monkeypatch):
    token = auth.create_session_token(USER)
    assert auth.decode_session_token(token) == USER
    for bad in ("x" * 43, token + "x"):
        with pytest.raises(HTTPException, match="expired"):
            auth.decode_session_token(bad)
    now = auth.time.time()
    monkeypatch.setattr("app.auth.time.time", lambda: now + 100_000)
    with pytest.raises(HTTPException, match="expired"):
        auth.decode_session_token(token)


def test_google_cookie_restore_rotate_and_sign_out(monkeypatch):
    monkeypatch.setattr("app.routes.auth.verify_google_token", lambda credential: USER)
    c = TestClient(app, base_url=URL)
    assert c.get(ME).status_code == 401
    response = c.post(LOGIN, json={"credential": "google-token"}, headers={"Origin": URL})
    assert response.status_code == 200
    assert set(response.json()) == {"user"}
    assert {key: response.json()["user"][key] for key in USER} == USER
    cookie = response.headers["set-cookie"].lower()
    for flag in ("httponly", "secure", "samesite=lax", "max-age=", "path=/api/v1"):
        assert flag in cookie
    old = c.cookies[auth.COOKIE_NAME]
    assert c.get(ME).json()["sub"] == USER["sub"]
    # Fresh browser client with only its saved HTTP cookie.
    c2 = TestClient(app, base_url=URL, cookies=c.cookies)
    assert c2.get(ME).status_code == 200
    assert c2.get(ME).headers["cache-control"] == "private, no-store"
    assert c2.post(LOGIN, json={"credential": "google-token"}, headers={"Origin": URL}).status_code == 200
    assert c.get(ME).status_code == 401
    assert c2.cookies[auth.COOKIE_NAME] != old
    active = TestClient(app, base_url=URL, cookies=c2.cookies)
    assert c2.post(LOGOUT, headers={"Origin": URL}).status_code == 204
    assert c2.get(ME).status_code == 401
    assert active.get(ME).status_code == 401


def test_rejects_cross_origin_session_mutations(monkeypatch):
    monkeypatch.setattr("app.routes.auth.verify_google_token", lambda _: USER)
    c = TestClient(app, base_url=URL)
    evil = {"Origin": "https://evil.example"}
    assert c.post(LOGIN, json={"credential": "google-token"}, headers=evil).status_code == 403
    assert c.post(LOGIN, json={"credential": "google-token"}, headers={"Origin": URL}).status_code == 200
    assert c.patch(ME, json={"display_name": "bad"}, headers=evil).status_code == 403
    assert c.post(LOGOUT, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert c.get(ME).status_code == 200


def test_google_sign_in_rejects_an_invalid_credential(monkeypatch):
    def reject(credential):
        raise HTTPException(status_code=401, detail="Invalid Google sign-in. Please try again.")

    monkeypatch.setattr("app.routes.auth.verify_google_token", reject)
    response = TestClient(app).post(LOGIN, json={"credential": "bad"})
    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_google_form_redirect_needs_configuration_and_csrf(monkeypatch):
    c = TestClient(app, base_url=URL)
    data = {"g_csrf_token": "test-csrf", "credential": "test"}
    assert c.post(CALLBACK, data=data, follow_redirects=False).status_code == 404
    monkeypatch.setattr("app.config.GOOGLE_REDIRECT_ENABLED", True)
    monkeypatch.setattr("app.routes.auth.verify_google_token", lambda _: USER)
    for cookie in ("different", ""):
        if cookie:
            c.cookies.set("g_csrf_token", cookie)
        else:
            c.cookies.clear()
        bad = c.post(CALLBACK, data=data, follow_redirects=False)
        assert bad.status_code == 303 and bad.headers["location"] == "/#/login?failed=1"
        assert c.get(ME).status_code == 401
    c.cookies.set("g_csrf_token", "test-csrf")
    success = c.post(CALLBACK, data=data, follow_redirects=False)
    assert success.status_code == 303 and success.headers["location"] == "/#/login?finish=1"
    assert c.get(ME).status_code == 200


def test_chat_still_protects_existing_account_history():
    c = TestClient(app)
    response = c.post("/api/v1/chat", json={"session_id": "s1", "message": "hello"})
    assert response.status_code == 401
    old_token = auth.create_session_token(USER)
    assert c.get(ME, headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
