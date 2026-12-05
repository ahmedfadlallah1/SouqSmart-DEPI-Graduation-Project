"""Opt-in price/stock webhooks from approved retailers, scoped to reviewed SKUs."""
import hashlib
import hmac
import json
import re
import time
from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from app import config, offer_audit
from app.database.connection import get_connection

SOURCE_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}")
SIGNATURE = re.compile(r"[a-f0-9]{64}")
TIMESTAMP = re.compile(r"[0-9]{10}")
SIGNATURE_WINDOW = 300
MAX_EVENT_SIZE = 4096


class PriceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    sku: Annotated[str, Field(min_length=1, max_length=100)]
    updated_at: Annotated[int, Field(ge=1, le=4_102_444_800)]
    currency: Literal["EGP"]
    price_piasters: Annotated[int, Field(ge=1, le=10_000_000_000)] | None
    stock: Literal["in_stock", "out_of_stock", "unknown"]


def _valid_url(value):
    if not isinstance(value, str) or not value or len(value) > 2048 or re.search(r"[\s\\]", value):
        return False
    try:
        url = urlsplit(value)
        return url.scheme == "https" and bool(url.hostname) and not url.username and not url.password and url.port in (None, 443)
    except ValueError:
        return False


@lru_cache(maxsize=4)
def _feeds(raw):
    try:
        inputs = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    if not isinstance(inputs, dict):
        return {}
    result = {}
    duplicate_ids = set()
    assigned = set()
    for slug, item in inputs.items():
        if not SOURCE_ID.fullmatch(slug) or not isinstance(item, dict) or item.get("enabled") is not True:
            continue
        secret, offers = item.get("secret"), item.get("offers")
        if (not isinstance(secret, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", secret)
                or not isinstance(offers, dict)):
            continue
        mapped = {}
        for sku, row in offers.items():
            if (not 1 <= len(sku) <= 100 or not isinstance(row, dict)
                    or type(row.get("product_id")) is not int or not 0 < row["product_id"] <= 2_147_483_647
                    or not all(isinstance(row.get(k), str) and 1 <= len(row[k]) <= 220 for k in ("store", "variant"))
                    or not _valid_url(row.get("url"))):
                continue
            pid = row["product_id"]
            if pid in assigned:
                duplicate_ids.add(pid)
            assigned.add(pid)
            mapped[sku] = row
        result[slug] = (bytes.fromhex(secret), mapped)
    # A catalog row can receive updates from one exact authorized listing only.
    return {slug: (secret, {sku: row for sku, row in rows.items() if row["product_id"] not in duplicate_ids})
            for slug, (secret, rows) in result.items() if any(row["product_id"] not in duplicate_ids for row in rows.values())}


def source_settings(slug):
    return _feeds(config.SOUQSMART_RETAILER_WEBHOOKS_JSON).get(slug)


def allowed_signature(slug, secret, timestamp, signature, body):
    if not TIMESTAMP.fullmatch(timestamp) or not SIGNATURE.fullmatch(signature):
        return False
    if abs(int(time.time()) - int(timestamp)) > SIGNATURE_WINDOW:
        return False
    signed = slug.encode("ascii") + b"." + timestamp.encode("ascii") + b"." + body
    return hmac.compare_digest(hmac.new(secret, signed, hashlib.sha256).hexdigest(), signature)


def _timestamp(unix):
    return datetime.fromtimestamp(unix, timezone.utc).isoformat()


def apply_update(update, listing):
    # Retry an identical request without rewriting evidence. An older event cannot
    # overwrite a later price. Map only when the original publication still matches.
    pid = listing["product_id"]
    evidence = _timestamp(update.updated_at)
    with closing(get_connection()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        product = db.execute("""SELECT name, spec_status, spec_variant, price_url, price_store, price_checked_on
                               FROM products WHERE id=?""", (pid,)).fetchone()
        if (not product or product["spec_status"] != "verified"
                or (product["spec_variant"], product["price_url"], product["price_store"])
                != (listing["variant"], listing["url"], listing["store"])):
            return "listing_changed"
        prior = db.execute("SELECT observed_at FROM retailer_price_cursors WHERE product_id=?", (pid,)).fetchone()
        if (prior and prior["observed_at"] >= update.updated_at) or (product["price_checked_on"] or "") > evidence[:10]:
            return "ignored_out_of_order"
        amount = update.price_piasters / 100 if update.price_piasters is not None else None
        db.execute("""UPDATE products SET price_egp=?, price_status=?, price_checked_on=?, stock_status=?,
                      price_feed_updated_at=?, price_note=NULL WHERE id=?""",
                   (amount, "verified" if amount is not None else "unverified", evidence[:10], update.stock, evidence, pid))
        db.execute("""INSERT INTO retailer_price_cursors (product_id, observed_at, received_at) VALUES (?,?,?)
                      ON CONFLICT(product_id) DO UPDATE SET observed_at=excluded.observed_at, received_at=excluded.received_at""",
                   (pid, update.updated_at, time.time_ns()))
    return "applied"


def revision():
    if offer_audit.AUDIT_ENABLED:
        from app.tools.search import catalog_revision
        return {"configured": True, "revision": catalog_revision()}
    sources = _feeds(config.SOUQSMART_RETAILER_WEBHOOKS_JSON)
    if not sources:
        return {"configured": False, "revision": None}
    with closing(get_connection()) as db:
        raw = db.execute("SELECT MAX(received_at) AS recent FROM retailer_price_cursors").fetchone()["recent"]
    return {"configured": True, "revision": str(raw) if raw is not None else None}
