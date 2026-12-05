"""Catalog offer selection, optional affiliate destinations, and anonymous click counts."""
import json
import logging
import re
from contextlib import closing
from decimal import Decimal
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from urllib.parse import parse_qsl, urlsplit

from app import config
from app.database.connection import get_connection
from app.offer_audit import load_checks, offer_result

LOG = logging.getLogger(__name__)
EXTRA_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}")


@lru_cache(maxsize=8)
def _config_json(raw, array):
    try:
        value = json.loads(raw)
        if isinstance(value, list if array else dict):
            return value
    except (ValueError, TypeError):
        pass
    LOG.warning("Invalid store-offer configuration; ignoring setting")
    return [] if array else {}


def _safe_url(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 2048 or re.search(r"[\s\\\x00-\x1f]", value):
        return None
    try:
        url = urlsplit(value)
        return url if (url.scheme == "https" and url.hostname and not url.username and not url.password
                       and url.port in (443, None)) else None
    except ValueError:
        return None


def _checked_on(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value and date.fromisoformat(value) <= date.today()
    except ValueError:
        return False


def _money(value, *, allow_zero=False):
    if type(value) not in (int, float) or not (0 if allow_zero else 0.01) <= value <= 100_000_000:
        return False
    cents = Decimal(str(value)) * 100
    return cents == cents.to_integral_value()


def _default_offer(product):
    price, url, store = (product.get(k) for k in ("price_egp", "price_url", "price_store"))
    confirmed_price = product.get("price_status") == "verified" and _money(price)
    stock = product.get("stock_status") or "unknown"
    if not (_safe_url(url) and store and (confirmed_price or (
            stock == "out_of_stock" and _checked_on(product.get("price_checked_on"))))):
        return None
    store, sep, seller = store.partition(" · ")
    return {"id": "catalog", "product_id": product["id"], "store": store, "seller": seller if sep else "",
            "url": url, "price_egp": price if confirmed_price else None, "shipping_egp": None, "variant": product.get("spec_variant"),
            "stock": product.get("stock_status") or "unknown", "condition": "new", "terms": "",
            "checked_on": product.get("price_feed_updated_at") or product.get("price_checked_on"),
            "updated_by_feed": bool(product.get("price_feed_updated_at"))}


def offers_for(product, *, audit=True):
    """A manual extra needs a verified, exact variant and an explicit confirmation date."""
    base = _default_offer(product)
    result = [base] if base else []
    variant = product.get("spec_variant")
    if not variant or product.get("spec_status") != "verified":
        return result
    ids = {"catalog"}
    stores = {base["store"].casefold()} if base else set()
    extra = _config_json(config.SOUQSMART_VERIFIED_OFFERS_JSON, True)
    checks = {}
    if extra and audit:
        with closing(get_connection()) as db:
            checks = load_checks(db)
    for item in extra:
        if not isinstance(item, dict) or item.get("product_id") != product["id"] or item.get("variant") != variant:
            continue
        oid, store, url = (item.get(k) for k in ("id", "store", "url"))
        stock, price, freight = (item.get(k) for k in ("stock", "price_egp", "shipping_egp"))
        seller, terms = item.get("seller", ""), item.get("terms", "")
        if (not isinstance(oid, str) or not EXTRA_ID.fullmatch(oid) or oid in ids
                or not isinstance(store, str) or not 1 <= len(store.strip()) <= 100
                or store.strip().casefold() in stores or not _safe_url(url)
                or stock not in ("in_stock", "out_of_stock", "unknown") or not _money(price)
                or (freight is not None and not _money(freight, allow_zero=True))
                or item.get("condition") != "new"
                or not isinstance(seller, str) or len(seller)>100 or not isinstance(terms, str) or len(terms)>200
                or not _checked_on(item.get("checked_on"))):
            continue
        candidate = {"id": oid, "product_id": product["id"], "store": store.strip(), "seller": seller, "url": url,
                     "price_egp": price, "shipping_egp": freight, "stock": stock,
                     "terms": terms, "variant": variant, "condition": "new", "checked_on": item["checked_on"]}
        if audit:
            state, checked = offer_result(candidate, checks)
            if state:
                continue
            if checked:
                candidate["checked_on"] = max(checked, candidate["checked_on"])
        result.append(candidate)
        ids.add(oid)
        stores.add(store.strip().casefold())
    return result


def ranked_offers(offers, *, unconditional=False):
    """Pricing only. Never read affiliate settings, ads, or engagement here."""
    eligible = [o for o in offers if o["stock"] == "in_stock" and _money(o["price_egp"]) and (not unconditional or not o["terms"])]
    with_shipping = bool(eligible) and all(o["shipping_egp"] is not None for o in eligible)
    def amount(offer):
        return offer["price_egp"] + (offer["shipping_egp"] if with_shipping else 0)
    return sorted(eligible, key=lambda o: (amount(o), o["store"].casefold(), o["id"])), with_shipping


def destination_for(offer):
    """Optional and keyed by the exact trusted listing. Require its path and variant params."""
    normal = offer["url"]
    stores = _config_json(config.SOUQSMART_AFFILIATE_LINKS_JSON, False)
    setting = stores.get(offer["store"])
    if not isinstance(setting, dict) or setting.get("enabled") is not True:
        return {"href": normal, "affiliate": False}
    links = setting.get("links")
    alternative = links.get(normal) if isinstance(links, dict) else None
    orig, dest = _safe_url(normal), _safe_url(alternative)
    if orig and dest and (orig.hostname, orig.path, orig.fragment) == (dest.hostname, dest.path, dest.fragment):
        orig_q = parse_qsl(orig.query, keep_blank_values=True)
        dest_q = parse_qsl(dest.query, keep_blank_values=True)
        # Forbid variant changes, including adding a competing value for an existing key.
        if orig_q == [(k, v) for k, v in dest_q if k in {key for key, _ in orig_q}] and alternative != normal:
            return {"href": alternative, "affiliate": True}
    return {"href": normal, "affiliate": False}


def record_click(event_id, offer, placement):
    now = datetime.now(timezone.utc)
    with closing(get_connection()) as conn, conn:
        conn.execute("DELETE FROM store_offer_clicks WHERE at_utc < ?", (int(now.timestamp()) - 31 * 86400,))
        conn.execute("INSERT OR IGNORE INTO store_offer_clicks (event_id, at_utc, store, product_id, offer_id, placement) VALUES (?, ?, ?, ?, ?, ?)",
                     (event_id, int(now.timestamp()), offer["store"], offer["product_id"], offer["id"], placement))


def click_summary():
    now = datetime.now(timezone.utc)
    cutoff = int((now - timedelta(days=30)).timestamp())
    with closing(get_connection()) as conn:
        rows = conn.execute("""SELECT store AS name, COUNT(*) AS count
            FROM store_offer_clicks WHERE at_utc >= ?
            GROUP BY store ORDER BY count DESC, store COLLATE NOCASE""", (cutoff,)).fetchall()
    return [dict(row) for row in rows]
