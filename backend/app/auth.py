# Google sign-in: verify the ID token from the browser, then give the browser
# a short-lived token signed by this API. That token is sent with every chat call.

import logging
import time
from typing import TypedDict

import jwt
from fastapi import Depends, Header, HTTPException
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app.config import (GOOGLE_CLIENT_ID, JWT_SECRET, SESSION_TOKEN_TTL_SECONDS,
                        TOKEN_ALGORITHM)

logger = logging.getLogger(__name__)


class CurrentUser(TypedDict):
    sub: str
    email: str
    name: str
    picture: str | None


def verify_google_token(credential: str) -> CurrentUser:
    """Check a Google ID token and return only the fields we need."""
    if not GOOGLE_CLIENT_ID or GOOGLE_CLIENT_ID.startswith("your_"):
        raise HTTPException(status_code=503, detail="Google login is not configured on the server.")

    try:
        info = id_token.verify_oauth2_token(
            credential, google_requests.Request(), audience=GOOGLE_CLIENT_ID
        )
    except ValueError as error:
        logger.warning("Rejected a Google ID token: %s", error)
        raise HTTPException(status_code=401, detail="Invalid Google sign-in. Please try again.")

    if not info.get("email") or not info.get("sub"):
        raise HTTPException(status_code=401, detail="The Google account has no usable identity.")

    return {
        "sub": str(info["sub"]),
        "email": str(info["email"]),
        "name": str(info.get("name") or info["email"].split("@")[0]),
        "picture": info.get("picture"),
    }


def create_session_token(user: CurrentUser) -> str:
    now = int(time.time())
    payload = {**user, "iat": now, "exp": now + SESSION_TOKEN_TTL_SECONDS}
    return jwt.encode(payload, JWT_SECRET, algorithm=TOKEN_ALGORITHM)


def decode_session_token(token: str) -> CurrentUser:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[TOKEN_ALGORITHM])
    except jwt.PyJWTError as error:
        logger.warning("Rejected a session token: %s", error)
        raise HTTPException(status_code=401, detail="Your session expired. Please sign in again.")

    sub, email = payload.get("sub"), payload.get("email")
    if not isinstance(sub, str) or not sub or not isinstance(email, str) or not email:
        raise HTTPException(status_code=401, detail="Your session is invalid. Please sign in again.")

    return {
        "sub": sub,
        "email": email,
        "name": str(payload.get("name") or email.split("@")[0]),
        "picture": payload.get("picture"),
    }


def current_user(authorization: str = Header(default="")) -> CurrentUser:
    """FastAPI dependency: every protected endpoint gets the signed-in user."""
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Please sign in with Google first.")
    return decode_session_token(token.strip())
