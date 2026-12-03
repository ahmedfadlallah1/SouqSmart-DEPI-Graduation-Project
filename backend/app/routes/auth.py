from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import create_session_token, current_user, verify_google_token

router = APIRouter()


class GoogleRequest(BaseModel):
    credential: str = Field(min_length=1, max_length=8192)


@router.post("/auth/google")
def google_sign_in(request: GoogleRequest):
    """Exchange a Google ID token from the browser for this API's session token."""
    user = verify_google_token(request.credential)
    return {"token": create_session_token(user), "user": user}


@router.get("/auth/me")
def me(user=Depends(current_user)):
    """Used by the frontend on page load to restore a session."""
    return user
