"""Google identity verification and revocable first-party shopper sessions."""

import hashlib
import hmac
import logging
import secrets
import time
from contextlib import closing
from typing import TypedDict

from fastapi import HTTPException, Request, Response
from google.auth.exceptions import TransportError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app import config
from app.database.connection import get_connection

logger = logging.getLogger(__name__)
COOKIE_NAME = "souqsmart_session"
COOKIE_PATH = config.API_PREFIX


class CurrentUser(TypedDict):
    sub: str
    email: str
    name: str
    picture: str | None


def verify_google_token(credential: str) -> CurrentUser:
    if not config.GOOGLE_CLIENT_ID or config.GOOGLE_CLIENT_ID.startswith("your_"):
        raise HTTPException(status_code=503, detail="Google login is not configured on the server.")

    transport = google_requests.Request()

    def bounded_request(*args, **kwargs):
        kwargs["timeout"] = 5
        return transport(*args, **kwargs)

    try:
        info = id_token.verify_oauth2_token(credential, bounded_request, audience=config.GOOGLE_CLIENT_ID)
    except ValueError:
        logger.warning("Rejected a Google ID token")
        raise HTTPException(status_code=401, detail="Invalid Google sign-in. Please try again.")
    except TransportError:
        logger.warning("Could not contact Google to verify sign-in")
        raise HTTPException(status_code=503, detail="Could not verify Google sign-in. Please try again.")
    if not info.get("email") or info.get("email_verified") is not True or not info.get("sub"):
        raise HTTPException(status_code=401, detail="The Google account has no usable verified identity.")
    return {
        "sub": str(info["sub"]),
        "email": str(info["email"]),
        "name": str(info.get("name") or ""),
        "picture": info.get("picture"),
    }


def _digest(token: str) -> str:
    return hmac.new(config.JWT_SECRET.encode(), token.encode(), hashlib.sha256).hexdigest()


def revoke_session(token: str | None) -> None:
    if not token or len(token) != 43:
        return
    with closing(get_connection()) as conn, conn:
        conn.execute("DELETE FROM shopper_sessions WHERE token_hash=?", (_digest(token),))


def create_session_token(user: CurrentUser, previous_token: str | None = None) -> str:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    expires = now + config.SESSION_TOKEN_TTL_SECONDS
    with closing(get_connection()) as conn, conn:
        conn.execute("DELETE FROM shopper_sessions WHERE expires_at <= ?", (now,))
        if previous_token and len(previous_token) == 43:
            conn.execute("DELETE FROM shopper_sessions WHERE token_hash=?", (_digest(previous_token),))
        conn.execute(
            "INSERT INTO shopper_sessions VALUES (?, ?, ?, ?, ?, ?)",
            (_digest(token), expires, user["sub"], user["email"], user["name"], user["picture"]),
        )
    return token


def decode_session_token(token: str) -> CurrentUser:
    if len(token) == 43:
        with closing(get_connection()) as conn:
            row = conn.execute(
                "SELECT sub, email, name, picture FROM shopper_sessions WHERE token_hash=? AND expires_at>?",
                (_digest(token), int(time.time())),
            ).fetchone()
        if row is not None:
            return dict(row)
    raise HTTPException(status_code=401, detail="Your session expired. Please sign in again.")


def ensure_same_origin(request: Request) -> None:
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(status_code=403, detail="Cross-site session request rejected.")
    origin = request.headers.get("origin")
    own_origin = f"{request.url.scheme}://{request.url.netloc}"
    if origin is not None and origin != own_origin and origin not in config.FRONTEND_ORIGINS:
        raise HTTPException(status_code=403, detail="Cross-site session request rejected.")


def current_user(request: Request) -> CurrentUser:
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        ensure_same_origin(request)
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Please sign in with Google first.")
    return decode_session_token(token)


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(COOKIE_NAME, token, max_age=config.SESSION_TOKEN_TTL_SECONDS,
                        path=COOKIE_PATH, secure=config.SESSION_COOKIE_SECURE,
                        httponly=True, samesite="lax")
    response.headers["Cache-Control"] = "no-store"


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH,
                           secure=config.SESSION_COOKIE_SECURE, httponly=True, samesite="lax")
    response.headers["Cache-Control"] = "no-store"
