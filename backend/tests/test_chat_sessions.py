"""Conversation management API regressions against the isolated database."""
from fastapi.testclient import TestClient

from app.agent.agent import answer_message
from app.auth import create_session_token
from app.chat_sessions import scoped_id
from app.main import app


BASE = "/api/v1/chat"
SESSIONS = BASE + "/sessions"


def client(sub):
    user = {"sub": sub, "email": "same@email.example", "name": sub, "picture": None}
    return TestClient(app, headers={"Cookie": "souqsmart_session=" + create_session_token(user)})


def send(c, session_id, message):
    return c.post(BASE, json={"session_id": session_id, "message": message})


def test_history_edits_survive_new_client_and_import_and_do_not_cross_accounts(fake_llm):
    alice, bob = client("alice"), client("bob")
    assert TestClient(app).get(SESSIONS).status_code == 401
    assert alice.get(SESSIONS).json() == {"items": []}
    assert send(alice, "legacy-16-hex", "Which phone should I buy?").status_code == 200
    assert send(alice, "another", "What about headphones?").status_code == 200
    before = alice.get(SESSIONS)
    assert before.headers["cache-control"] == "private, no-store"
    assert {row["label"] for row in before.json()["items"]} == {
        "Which phone should I buy?", "What about headphones?",
    }

    url = SESSIONS + "/legacy-16-hex"
    assert bob.patch(url, json={"title": "Other title"}).status_code == 404
    assert bob.get(BASE + "/legacy-16-hex").json() == {"turns": []}
    assert bob.post(SESSIONS + "/import", json={"items": [{"id": "legacy-16-hex"}]}).json() == {"items": []}
    assert bob.delete(url).status_code == 204
    assert alice.get(BASE + "/legacy-16-hex").json()["turns"]

    edited = alice.patch(url, json={"title": "  Phones   shortlist ", "pinned": True, "archived": True}).json()
    assert edited["label"] == edited["title"] == "Phones shortlist"
    assert edited["pinned"] and edited["archived"]
    assert client("alice").get(SESSIONS).json()["items"][0] == edited
    imported = alice.post(SESSIONS + "/import", json={"items": [{"id": "legacy-16-hex", "label": "Stale"}]})
    assert imported.json()["items"][0] == edited
    reset = alice.patch(url, json={"title": None, "archived": False}).json()
    assert reset["label"] == "Which phone should I buy?"
    assert reset["pinned"] and not reset["archived"]
    assert reset["updated_at"] == edited["updated_at"]
    assert alice.patch(url, json={"pinned": None}).status_code == 422
    assert alice.patch(url, json={"title": " "}).status_code == 422
    assert alice.patch(url, json={"title": "a" * 121}).status_code == 422
    assert alice.patch(url, json={"title": "ok", "owner_sub": "bob"}).status_code == 422


def test_legacy_first_import_orders_and_delete_cannot_restore(fake_llm):
    alice = client("alice")
    for session_id, text in (("old-a", "First message A"), ("old-b", "First message B"),
                             ("old-c", "First message C")):
        answer_message(scoped_id("alice", session_id), text)
    answer_message(scoped_id("bob", "old-peer"), "Secret to Bob")
    assert alice.get(BASE + "/old-a").json()["turns"][0]["message"] == "First message A"
    assert alice.get(SESSIONS).json() == {"items": []}
    data = {"items": [
        {"id": "old-a", "label": "Old browser title", "updated_at": "2025-08-01T11:00:00+01:00"},
        {"id": "old-b", "updated_at": "2025-08-01T11:30:00Z"},
        {"id": "old-c", "updated_at": "bogus"},
        {"id": "old-peer"},
    ]}
    items = alice.post(SESSIONS + "/import", json=data).json()["items"]
    assert [row["id"] for row in items] == ["old-b", "old-a", "old-c"]
    assert items[0]["label"] == "First message B"
    assert items[1]["label"] == "Old browser title"
    assert alice.delete(SESSIONS + "/old-a").status_code == 204
    assert alice.delete(SESSIONS + "/old-a").status_code == 204
    assert alice.get(BASE + "/old-a").json() == {"turns": []}
    assert [row["id"] for row in alice.post(SESSIONS + "/import", json=data).json()["items"]] == ["old-b", "old-c"]
    assert send(alice, "old-a", "Stale browser").status_code == 404
    assert alice.patch(SESSIONS + "/old-a", json={"pinned": True}).status_code == 404


def test_delete_during_response_never_restores_chat(fake_llm, monkeypatch):
    alice = client("alice")
    assert send(alice, "pending", "Existing message").status_code == 200
    original = answer_message
    def delete_after_request_started(session_id, message, *, owner):
        assert alice.delete(SESSIONS + "/pending").status_code == 204
        return original(session_id, message, owner=owner)
    monkeypatch.setattr("app.routes.chat.answer_message", delete_after_request_started)
    assert send(alice, "pending", "In-flight assistant reply").status_code == 404
    assert alice.get(BASE + "/pending").json() == {"turns": []}
    assert alice.get(SESSIONS).json() == {"items": []}
