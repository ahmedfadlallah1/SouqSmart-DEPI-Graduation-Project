from fastapi import APIRouter

from app import config
from app.cache import is_cache_available

router = APIRouter()


@router.get("/health")
def health_check():
    """Quick check that the API is running, and which optional parts are ready."""
    return {
        "status": "ok",
        "api_version": "v1",
        "cache_available": is_cache_available(),
        "llm_configured": bool(config.GROQ_API_KEY),
    }
