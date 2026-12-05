import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
load_dotenv(PROJECT_DIR / ".env")

DATABASE_PATH = BACKEND_DIR / "data" / "souqsmart.db"
CATALOG_PATH = BACKEND_DIR / "data" / "catalog.csv"
CHROMA_PATH = BACKEND_DIR / "data" / "chroma"
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")  # The password for the admin dashboard.
if not ADMIN_PASSWORD:
    raise ValueError("ADMIN_PASSWORD is not configured.")
# The product categories in the catalog.
# Used by the seed script and by search.
CATEGORIES = ["phones", "laptops", "headphones"]


# All API addresses start with this.
API_PREFIX = "/api/v1"


GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
# How long a cached answer is reused.
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "600"))

# The websites that are allowed to call the API from a browser.
FRONTEND_ORIGINS = os.getenv("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000").split(",")

# The embedding model used for semantic search 
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


# The session token store uses JWT_SECRET as an HMAC pepper; keep it out of Git.
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
JWT_SECRET = os.getenv("JWT_SECRET", "")
if not JWT_SECRET:
    raise ValueError("JWT_SECRET is not configured.")
SESSION_TOKEN_TTL_SECONDS = int(os.getenv("SESSION_TOKEN_TTL_SECONDS", str(24 * 60 * 60)))

if SESSION_TOKEN_TTL_SECONDS < 1:
    raise ValueError("SESSION_TOKEN_TTL_SECONDS must be positive.")
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "1") != "0"
GOOGLE_REDIRECT_ENABLED = os.getenv("GOOGLE_REDIRECT_ENABLED", "0") == "1"

# Langfuse stays optional so local development works without tracing credentials.
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_BASE_URL = os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com")
LANGFUSE_ENABLED = bool(LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY)

# Optional catalog offers and individually approved store destinations. Neither is a live feed.
SOUQSMART_VERIFIED_OFFERS_JSON = os.getenv("SOUQSMART_VERIFIED_OFFERS_JSON") or "[]"
SOUQSMART_AFFILIATE_LINKS_JSON = os.getenv("SOUQSMART_AFFILIATE_LINKS_JSON") or "{}"

# Off until a merchant has approved sending price data for the mapped listing.
SOUQSMART_RETAILER_WEBHOOKS_JSON = os.getenv("SOUQSMART_RETAILER_WEBHOOKS_JSON") or "{}"
