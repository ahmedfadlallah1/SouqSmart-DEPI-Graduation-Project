from contextlib import nullcontext
from unittest.mock import MagicMock

import langfuse

from app import observability


def test_chat_trace_keeps_profile_out_of_langfuse(monkeypatch):
    client = MagicMock()
    client.start_as_current_observation.return_value = nullcontext(MagicMock())
    capture = MagicMock(return_value=nullcontext())
    monkeypatch.setattr(observability, "get_client", lambda: client)
    monkeypatch.setattr(langfuse, "propagate_attributes", capture)
    shopper = {"sub": "oauth-user-17", "email": "person@example.test", "name": "Test Name"}

    with observability.chat_trace(shopper, "test-chat", "Compare two catalog products") as trace:
        assert trace is not None

    kwargs = capture.call_args.kwargs
    assert set(kwargs) == {"user_id", "session_id"}
    assert kwargs["session_id"] == "test-chat"
    assert len(kwargs["user_id"]) == 64
    assert kwargs["user_id"] != shopper["sub"]
    assert client.start_as_current_observation.call_args.kwargs["input"] == {
        "message": "Compare two catalog products",
    }


def test_auth_check_does_not_return_or_log_exception_contents(monkeypatch, caplog):
    monkeypatch.setattr(observability, "LANGFUSE_ENABLED", True)
    monkeypatch.setattr(observability, "_last_error", None)
    client = MagicMock()
    client.auth_check.side_effect = RuntimeError("example-secret-sensitive")
    monkeypatch.setattr(observability, "get_client", lambda: client)

    result = observability.check_connection()

    assert result["ok"] is False
    assert "example-secret-sensitive" not in str(result)
    assert "example-secret-sensitive" not in caplog.text
