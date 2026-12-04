import hmac
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app import config
from app.auth import (COOKIE_NAME, clear_session_cookie, create_session_token, current_user,
                      ensure_same_origin, revoke_session, set_session_cookie, verify_google_token)
from app.profile import ProfileUpdate, get_profile, save_profile

router = APIRouter()


class GoogleRequest(BaseModel):
    credential: str = Field(min_length=1, max_length=8192)


@router.get("/auth/config")
def sign_in_config():
    return {"google_client_id": config.GOOGLE_CLIENT_ID, "google_redirect": config.GOOGLE_REDIRECT_ENABLED}


@router.post("/auth/google")
def google_sign_in(payload: GoogleRequest, request: Request, response: Response):
    ensure_same_origin(request)
    user = verify_google_token(payload.credential)
    profile = get_profile(user)
    set_session_cookie(response, create_session_token(user, request.cookies.get(COOKIE_NAME)))
    return {"user": profile}


@router.post("/auth/google/callback")
async def google_callback(request: Request):
    """Optional GIS full-page redirect. Protect the Google form POST with its CSRF token."""
    if not config.GOOGLE_REDIRECT_ENABLED:
        raise HTTPException(status_code=404)
    failed = RedirectResponse("/#/login?failed=1", status_code=303, headers={"Cache-Control": "no-store"})
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/x-www-form-urlencoded":
        return failed
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 16_384:
            return failed
    try:
        fields = parse_qs(body.decode("utf-8"), max_num_fields=15)
    except (UnicodeError, ValueError):
        return failed
    csrf_cookie = request.cookies.get("g_csrf_token", "")
    csrf_form = fields.get("g_csrf_token", [])
    credentials = fields.get("credential", [])
    if (not csrf_cookie or len(csrf_form) != 1 or not credentials or len(credentials) != 1
            or len(credentials[0]) > 8192 or not hmac.compare_digest(csrf_cookie.encode(), csrf_form[0].encode())):
        return failed
    from starlette.concurrency import run_in_threadpool

    def exchange():
        user = verify_google_token(credentials[0])
        token = create_session_token(user, request.cookies.get(COOKIE_NAME))
        response = RedirectResponse("/#/login?finish=1", status_code=303)
        set_session_cookie(response, token)
        return response

    try:
        return await run_in_threadpool(exchange)
    except HTTPException:
        return failed


@router.post("/auth/logout", status_code=204)
def sign_out(request: Request):
    ensure_same_origin(request)
    revoke_session(request.cookies.get(COOKIE_NAME))
    response = Response(status_code=204)
    clear_session_cookie(response)
    return response


@router.get("/auth/me")
def me(response: Response, user=Depends(current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    return get_profile(user)


@router.patch("/auth/me")
def update_me(payload: ProfileUpdate, response: Response, user=Depends(current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    return save_profile(user, payload)
