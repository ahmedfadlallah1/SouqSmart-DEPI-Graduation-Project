import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException

from app import config
from app.cache import is_cache_available
from app.monitoring import get_analytics_summary
from app.store_offers import click_summary
from app.observability import check_connection as check_langfuse_connection
from app.observability import get_status as get_langfuse_status

router = APIRouter()


def check_admin_password(x_admin_password: str = Header(default="")):
    """The admin dashboard sends its password in the X-Admin-Password header."""
    if not config.ADMIN_PASSWORD:
        raise HTTPException(status_code=503, detail="ADMIN_PASSWORD is not set on the server.")
    # compare_digest compares in constant time, so the password cannot be guessed by timing.
    if not secrets.compare_digest(x_admin_password.encode(), config.ADMIN_PASSWORD.encode()):
        raise HTTPException(status_code=401, detail="Wrong admin password.")


@router.get("/analytics", dependencies=[Depends(check_admin_password)])
def analytics():
    """The numbers shown on the admin dashboard (password protected)."""
    return {**get_analytics_summary(), "store_outbound_clicks_30d": click_summary()}


@router.get("/monitoring", dependencies=[Depends(check_admin_password)])
def monitoring():
    """Provide one password-protected snapshot for the monitoring page."""
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "services": {
            "api": "online",
            "llm": "configured" if config.GROQ_API_KEY else "missing",
            "cache": "available" if is_cache_available() else "unavailable",
            "google_login": "configured" if config.GOOGLE_CLIENT_ID and not config.GOOGLE_CLIENT_ID.startswith("your_") else "missing",
        },
        "langfuse": get_langfuse_status(),
        "analytics": analytics(),
    }


@router.get("/monitoring/langfuse/check", dependencies=[Depends(check_admin_password)])
def check_langfuse():
    """Check Langfuse credentials without returning either key to the browser."""
    return check_langfuse_connection()
