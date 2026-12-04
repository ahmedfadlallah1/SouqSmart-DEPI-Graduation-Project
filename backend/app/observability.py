# Optional Langfuse tracing. If the keys are missing, every function here is a
# no-op, so local development and the tests need no account or network access.

import hashlib
import importlib.util
import logging
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from urllib.parse import urlparse

from app.config import (LANGFUSE_BASE_URL, LANGFUSE_ENABLED, LANGFUSE_PUBLIC_KEY,
                        LANGFUSE_SECRET_KEY)

logger = logging.getLogger(__name__)

_client = None
_last_error = None
_CAPTURE_CONTENT = os.getenv("LANGFUSE_CAPTURE_CONTENT", "1") != "0"


def get_client():
    """Create the Langfuse client once, only when tracing is configured."""
    global _client, _last_error
    if not LANGFUSE_ENABLED:
        return None
    if _client is None:
        try:
            from langfuse import Langfuse
            _client = Langfuse(
                public_key=LANGFUSE_PUBLIC_KEY,
                secret_key=LANGFUSE_SECRET_KEY,
                base_url=LANGFUSE_BASE_URL,
            )
            _last_error = None
        except Exception as error:
            _last_error = "Check the Langfuse project settings and backend configuration."
            logger.warning("Langfuse could not start; tracing stays off (%s)", type(error).__name__)
            return None
    return _client


def get_status():
    """Return safe Langfuse settings for the monitoring page (never the keys)."""
    sdk_installed = importlib.util.find_spec("langfuse") is not None
    parsed = urlparse(LANGFUSE_BASE_URL)
    dashboard_url = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else None

    if not LANGFUSE_ENABLED:
        message = "Add LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY to .env, then restart the backend."
    elif not sdk_installed:
        message = "The langfuse package is missing. Run pip install -r requirements.txt."
    elif _last_error:
        message = f"Langfuse could not start: {_last_error}"
    else:
        message = "Langfuse tracing is enabled. Traces appear after the next chat request."

    return {
        "enabled": LANGFUSE_ENABLED,
        "sdk_installed": sdk_installed,
        "public_key_set": bool(LANGFUSE_PUBLIC_KEY),
        "secret_key_set": bool(LANGFUSE_SECRET_KEY),
        "base_url": LANGFUSE_BASE_URL,
        "dashboard_url": dashboard_url,
        "last_error": _last_error,
        "message": message,
    }


def check_connection():
    """Ask Langfuse whether the configured keys are valid. Used by the dashboard."""
    global _last_error
    status = get_status()
    checked_at = datetime.now(timezone.utc).isoformat()

    if not status["enabled"]:
        return {**status, "ok": False, "checked_at": checked_at}

    client = get_client()
    if client is None:
        return {**get_status(), "ok": False, "checked_at": checked_at}

    try:
        ok = bool(client.auth_check())
        _last_error = None if ok else "Langfuse rejected the public/secret key pair."
        return {
            **get_status(),
            "ok": ok,
            "checked_at": checked_at,
            "message": "Connected to Langfuse successfully." if ok else _last_error,
        }
    except Exception as error:
        _last_error = "Could not verify the configured Langfuse project. Check the API keys and region."
        logger.warning("Langfuse connection check failed (%s)", type(error).__name__)
        return {
            **get_status(),
            "ok": False,
            "checked_at": checked_at,
            "message": _last_error,
        }


class ChatTrace:
    """Small wrapper so callers do not need to import Langfuse in their code."""

    def __init__(self, span, client):
        self.span = span
        self.client = client

    def update(self, **values):
        try:
            if not _CAPTURE_CONTENT:
                values.pop("input", None)
                values.pop("output", None)
            self.span.update(**values)
        except Exception as error:
            logger.debug("Could not update the Langfuse span: %s", error)


def enter(manager):
    """Enter an optional context manager without letting tracing break the app."""
    try:
        return manager, manager.__enter__()
    except Exception as error:
        logger.debug("Could not start a Langfuse observation: %s", error)
        return None, None


def close(manager):
    try:
        manager.__exit__(None, None, None)
    except Exception as error:
        logger.debug("Could not close a Langfuse observation: %s", error)


@contextmanager
def chat_trace(user, session_id, message):
    """Trace one chat request without exporting Google profile details."""
    client = get_client()
    if not client:
        yield None
        return

    from langfuse import propagate_attributes

    span_manager, span = enter(client.start_as_current_observation(
        as_type="span", name="chat-request", input={"message": message} if _CAPTURE_CONTENT else None
    ))
    if span_manager is None:
        yield None
        return

    # Keep traces grouped by shopper without sending their Google profile.
    attributes_manager = None
    if _CAPTURE_CONTENT:
        user_ref = hashlib.sha256(f"souqsmart:langfuse:{user['sub']}".encode()).hexdigest()
        attributes_manager, _ = enter(propagate_attributes(user_id=user_ref, session_id=session_id))
    trace = ChatTrace(span, client)
    try:
        yield trace
    except Exception:
        trace.update(level="ERROR", status_message="Chat request failed")
        raise
    finally:
        if attributes_manager:
            close(attributes_manager)
        close(span_manager)


@contextmanager
def llm_generation(name, model, messages):
    """Trace one LLM call as a child of the current chat request."""
    client = get_client()
    if not client:
        yield None
        return

    manager, generation = enter(client.start_as_current_observation(
        as_type="generation", name=name, model=model, input=messages if _CAPTURE_CONTENT else None
    ))
    if manager is None:
        yield None
        return

    try:
        yield ChatTrace(generation, client)
    finally:
        close(manager)
