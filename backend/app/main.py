import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.merchant_logos import router as merchant_logos_router
from app.offer_audit import start_worker
from app.config import API_PREFIX, FRONTEND_ORIGINS
from app.database.connection import get_connection
from app.database.models import create_tables
from app.observability import get_client as get_langfuse
from app.routes import analytics, auth, chat, commerce, health, products, retailer_price_feed, store_offers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
access_logger = logging.getLogger("souqsmart.access")


@asynccontextmanager
async def lifespan(app):
    # Runs once when the server starts. Makes sure all tables exist.
    connection = get_connection()
    try:
        create_tables(connection)
    finally:
        connection.close()
    audit_stop = start_worker()
    try:
        yield
    finally:
        audit_stop.set()
    client = get_langfuse()
    if client:
        try:
            client.flush()
        except Exception:
            access_logger.exception("Could not flush Langfuse events during shutdown")


app = FastAPI(title="SouqSmart API", version="1.0.0", lifespan=lifespan)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log a request id and duration so monitoring can correlate browser/API logs."""
    supplied_id = request.headers.get("X-Request-ID", "").strip()
    safe_id = supplied_id[:64] if supplied_id and supplied_id.replace("-", "").isalnum() else ""
    request_id = safe_id or uuid.uuid4().hex[:12]
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        access_logger.exception("request_id=%s %s %s failed", request_id, request.method, request.url.path)
        raise
    duration_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id
    access_logger.info("request_id=%s %s %s -> %s (%.1f ms)", request_id, request.method, request.url.path, response.status_code, duration_ms)
    return response


# Lets the React app (running on another port) call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

app.include_router(health.router, prefix=API_PREFIX)
app.include_router(merchant_logos_router, prefix=API_PREFIX)
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(products.router, prefix=API_PREFIX)
app.include_router(retailer_price_feed.router, prefix=API_PREFIX)
app.include_router(store_offers.router, prefix=API_PREFIX)
app.include_router(chat.router, prefix=API_PREFIX)
app.include_router(commerce.router, prefix=API_PREFIX)
app.include_router(analytics.router, prefix=API_PREFIX)
