# Caching repeated questions in Redis, so the AI does not have to answer them twice.
import hashlib
import json
import logging
from sqlite3 import Error as DatabaseError

import redis

from app.tools.search import catalog_revision

from app.config import CACHE_TTL_SECONDS, REDIS_URL

logger = logging.getLogger(__name__)

_client = None


def get_client():
    """Create the Redis connection the first time it is needed, then reuse it."""
    global _client
    if _client is None:
        _client = redis.Redis.from_url(
            REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=0.5,  # do not make users wait if Redis is down
            socket_timeout=0.5,
        )
    return _client


def make_cache_key(message):
    """'Phone under 15000' and '  phone  UNDER 15000 ' should share one cache entry."""
    normalized = " ".join(message.lower().split())
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    try:
        revision = catalog_revision()
    except DatabaseError as error:
        logger.warning("Could not read the catalog revision; skipping the chat cache: %s", error)
        return None
    return f"souqsmart:chat:v11:{revision}:{digest}" if revision else None


def get_cached(key):
    """Return the saved answer, or None if there is none (or Redis is unavailable)."""
    try:
        text = get_client().get(key)
    except redis.RedisError as error:
        logger.warning("Redis is unavailable, skipping the cache: %s", error)
        return None
    try:
        value = json.loads(text) if text else None
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def save_cached(key, value, *, ttl=CACHE_TTL_SECONDS):
    try:
        get_client().setex(key, ttl, json.dumps(value))
    except redis.RedisError as error:
        logger.warning("Could not save to Redis: %s", error)


def is_cache_available():
    try:
        return bool(get_client().ping())
    except redis.RedisError:
        return False
