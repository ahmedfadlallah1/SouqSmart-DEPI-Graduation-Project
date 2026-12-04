from fastapi.testclient import TestClient

from app import config
from app.auth import create_session_token
from app.main import app


USER = {"sub": "monitor-user", "email": "monitor@example.com", "name": "Monitor", "picture": None}


def client():
    return TestClient(app, headers={
        "Cookie": f"souqsmart_session={create_session_token(USER)}",
        "X-Admin-Password": config.ADMIN_PASSWORD,
    })


def test_monitoring_returns_status_analytics_and_safe_langfuse_fields(monkeypatch):
    monkeypatch.setattr("app.config.GROQ_API_KEY", "test-key")
    monkeypatch.setattr("app.config.LANGFUSE_ENABLED", False)
    monkeypatch.setattr("app.observability.LANGFUSE_ENABLED", False)

    response = client().get("/api/v1/monitoring")

    assert response.status_code == 200
    body = response.json()
    assert body["services"]["api"] == "online"
    assert body["services"]["llm"] == "configured"
    assert body["analytics"]["total_requests"] == 0
    assert body["langfuse"]["enabled"] is False
    assert "secret_key" not in body["langfuse"]


def test_monitoring_requires_the_admin_password():
    response = TestClient(app).get("/api/v1/monitoring", headers={"X-Admin-Password": "wrong"})
    assert response.status_code == 401


def test_langfuse_check_reports_disabled_without_network_calls(monkeypatch):
    monkeypatch.setattr("app.config.LANGFUSE_ENABLED", False)
    monkeypatch.setattr("app.observability.LANGFUSE_ENABLED", False)

    response = client().get("/api/v1/monitoring/langfuse/check")

    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert "LANGFUSE_PUBLIC_KEY" in response.json()["message"]


def test_request_id_is_exposed_for_monitoring():
    response = client().get("/api/v1/health", headers={"X-Request-ID": "monitor-ui-42"})
    assert response.headers["X-Request-ID"] == "monitor-ui-42"


def test_chat_request_log_contains_authenticated_user(fake_llm):
    fake_llm.understanding = {"intent": "other", "reply": "Hello!"}
    response = client().post("/api/v1/chat", json={"session_id": "monitor-session", "message": "hello"})
    assert response.status_code == 200

    monitoring = client().get("/api/v1/monitoring").json()
    assert monitoring["analytics"]["unique_users"] == 1
    assert monitoring["analytics"]["recent_requests"][0]["user_email"] == USER["email"]


def test_cors_accepts_the_loopback_address_used_by_the_local_frontend():
    response = TestClient(app).get(
        "/api/v1/health", headers={"Origin": "http://127.0.0.1:5173"}
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_shopper_session_never_grants_admin_access():
    shopper_only = TestClient(app, headers={
        "Cookie": f"souqsmart_session={create_session_token(USER)}",
    })
    assert shopper_only.get("/api/v1/auth/me").status_code == 200
    for path in ("/analytics", "/monitoring", "/monitoring/langfuse/check"):
        response = shopper_only.get("/api/v1" + path)
        assert response.status_code == 401
        assert set(response.json()) == {"detail"}
