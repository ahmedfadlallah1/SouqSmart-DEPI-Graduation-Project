"""Recheck trusted, exact catalog listings off the request path."""
import json
import logging
import os
import re
import threading
import time
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

LOG = logging.getLogger(__name__)
AUDIT_ENABLED = os.getenv("SOUQSMART_OFFER_AUDIT_ENABLED", "0") == "1"
BOT = "SouqSmartOfferCheck"
INTERVAL = 6 * 3600
MAX_AGE = timedelta(days=7)
PAGE_LIMIT = 1_500_000
HOSTS = frozenset({
    "jumia.com.eg", "tv-it.com", "btech.com", "elghazawy.com", "compumarts.com",
    "safqa.net", "store-eg.com", "ennap.com", "games2egypt.com", "clikartstore.com",
    "cairovolt.com", "gamesworldegypt.com", "kimostore.net", "2b.com.eg",
    "noon.com", "amazon.eg", "amanstores.com", "dream2000.com", "tradeline-stores.com",
    "raneen.com", "rayashop.com", "mobilemasr.com",
})


def create_table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS catalog_offer_checks (
        product_id INTEGER NOT NULL, offer_id TEXT NOT NULL, evidence TEXT NOT NULL,
        result TEXT NOT NULL, checked_at TEXT NOT NULL, PRIMARY KEY(product_id, offer_id)
    )""")


def checks_stamp():
    if not AUDIT_ENABLED:
        return None
    from app.database.connection import get_connection

    with closing(get_connection()) as db:
        rows = db.execute("SELECT product_id,offer_id,result,SUBSTR(checked_at,1,10),evidence FROM catalog_offer_checks ORDER BY product_id,offer_id").fetchall()
    return [datetime.now(timezone.utc).date().isoformat(), [tuple(row) for row in rows]]


def _evidence(offer):
    keys = ("url", "store", "seller", "variant", "checked_on", "stock", "price_egp", "terms")
    return json.dumps([offer.get(key) for key in keys], ensure_ascii=False, separators=(",", ":"))


def _date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def load_checks(db):
    if not AUDIT_ENABLED:
        return {}
    return {(r["product_id"], r["offer_id"]): dict(r)
            for r in db.execute("SELECT * FROM catalog_offer_checks")}


def catalog_candidate(product):
    store, _, seller = (product.get("price_store") or "").partition(" · ")
    return {"product_id": product["id"], "id": "catalog", "url": product.get("price_url"), "store": store,
            "seller": seller, "variant": product.get("spec_variant"), "price_egp": product.get("price_egp"),
            "checked_on": product.get("price_feed_updated_at") or product.get("price_checked_on"),
            "stock": product.get("stock_status") or "unknown", "terms": ""}


def offer_result(offer, checks, today=None):
    """A transport error is not proof of stock or absence. Old evidence expires."""
    if not AUDIT_ENABLED or not offer.get("url"):
        return None, None
    today = today or datetime.now(timezone.utc).date()
    checked = checks.get((offer["product_id"], offer["id"]))
    if checked and checked["evidence"] == _evidence(offer):
        if checked["result"] in {"invalid", "out_of_stock", "changed"}:
            return checked["result"], checked["checked_at"][:10]
        confirmed = _date(checked["checked_at"]) if checked["result"] == "confirmed" else None
    else:
        confirmed = None
    original = _date(offer.get("checked_on"))
    latest = max((d for d in (original, confirmed) if d and d <= today), default=None)
    if latest and today - latest > MAX_AGE:
        return "stale", None
    return None, confirmed.isoformat() if confirmed and confirmed <= today else None


_NOTES = {
    "invalid": "The retailer link no longer points to this exact listing. | رابط المتجر مبقاش بيفتح العرض المحدد.",
    "out_of_stock": "The retailer reports this listing is out of stock. | المتجر بيقول إن العرض ده خلص.",
    "changed": "The store shows a different price; the recorded price needs a fresh check. | السعر عند المتجر اتغيّر والسعر المسجل محتاج تحقق جديد.",
    "stale": "The store price and stock could not be reconfirmed. | ما قدرناش نأكد السعر والتوفر من المتجر من جديد.",
}


def public_product(product, checks):
    if not AUDIT_ENABLED or not product.get("price_url"):
        return product
    state, date_checked = offer_result(catalog_candidate(product), checks)
    if state:
        return dict(product, price_status="unverified", price_egp=None,
                    price_url=None if state == "invalid" else product["price_url"],
                    price_note=_NOTES[state], price_feed_updated_at=None,
                    price_checked_on=date_checked if state == "out_of_stock" else None,
                    stock_status="out_of_stock" if state == "out_of_stock" else "unknown")
    if date_checked and not product.get("price_feed_updated_at"):
        return dict(product, price_checked_on=max(product.get("price_checked_on") or "", date_checked))
    return product


def _location(raw):
    try:
        u = urlsplit(raw)
        host = (u.hostname or "").removeprefix("www.")
        if (u.scheme != "https" or host not in HOSTS or u.username or u.password or u.port not in (443, None)
                or re.search(r"[\s\\\x00-\x1f]", raw) or len(raw) > 2048):
            return None
        return u, host
    except (TypeError, ValueError):
        return None


def _identity(location):
    u, host = location
    path = re.sub(r"^/(?:ar|en)(?:-[a-z]{2})?/", "/", u.path, flags=re.I).rstrip("/")
    # Variant / seller query parameters cannot silently disappear during a redirect.
    query = tuple(sorted((k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
                         if not k.startswith("utm_") and k not in {"gclid", "fbclid", "order", "sort"}))
    if host == "jumia.com.eg":
        sku = re.fullmatch(r"/[^/]+-(\d+)\.html", path)
        if sku:
            path = "/jumia/" + sku[1]
    return host, path, query


class _Markup(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.data = []
        self.parts = None
        self.canonical = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "script" and attrs.get("type") == "application/ld+json":
            self.parts = []
        if tag == "link" and "canonical" in (attrs.get("rel") or "").lower().split():
            self.canonical = attrs.get("href")

    def handle_data(self, data):
        if self.parts is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.parts is not None:
            try:
                self.data.append(json.loads("".join(self.parts)))
            except (ValueError, RecursionError):
                pass
            self.parts = None


def _nodes(value):
    # JSON-LD graphs and root arrays; never descend through related product widgets.
    values = value if isinstance(value, list) else [value]
    for item in values:
        if isinstance(item, dict):
            yield item
            for nested in item.get("@graph", []) if isinstance(item.get("@graph"), list) else []:
                if isinstance(nested, dict):
                    yield nested


def _type(row, kind):
    kinds = row.get("@type")
    return kind in (kinds if isinstance(kinds, list) else [kinds])


def _check_markup(html, url, identity, offer):
    parser = _Markup()
    parser.feed(html)
    if parser.canonical:
        canonical = _location(urljoin(url, parser.canonical))
        if not canonical or _identity(canonical)[:2] != identity[:2]:
            return "invalid"
    products = [row for block in parser.data for row in _nodes(block) if _type(row, "Product")]
    if len(products) != 1:
        return "unconfirmed"
    product = products[0]
    if isinstance(product.get("url"), str):
        loc = _location(urljoin(url, product["url"]))
        if not loc or _identity(loc) != identity:
            return "unconfirmed"
    quotes = product.get("offers")
    # Multiple offers / AggregateOffer can belong to different sellers or variants.
    quotes = quotes if isinstance(quotes, list) else [quotes]
    if len(quotes) != 1 or not isinstance(quotes[0], dict) or not _type(quotes[0], "Offer"):
        return "unconfirmed"
    q = quotes[0]
    if q.get("url"):
        loc = _location(urljoin(url, str(q["url"])))
        if not loc or _identity(loc) != identity:
            return "unconfirmed"
    elif identity[2]:
        return "unconfirmed"
    if offer.get("seller"):
        seller = q.get("seller")
        if not isinstance(seller, dict) or str(seller.get("name", "")).strip().casefold() != offer["seller"].casefold():
            return "unconfirmed"
    availability = str(q.get("availability", "")).rstrip("/").split("/")[-1]
    if availability in {"OutOfStock", "SoldOut", "Discontinued"}:
        return "out_of_stock"
    if availability not in {"InStock", "LimitedAvailability"} or q.get("priceCurrency") != "EGP" or offer.get("terms"):
        return "unconfirmed"
    try:
        amount = Decimal(str(q.get("price")))
        published = Decimal(str(offer.get("price_egp")))
    except InvalidOperation:
        return "unconfirmed"
    if not amount.is_finite() or not published.is_finite() or not 0 < amount < 100_000_000:
        return "unconfirmed"
    return "confirmed" if amount == published else "changed"


def inspect_offer(client, offer, permitted=lambda url: True, throttled=lambda url: None):
    """Never follow a transition to another listing or off the approved host."""
    url = offer["url"]
    location = _location(url)
    if not location:
        return "unconfirmed"
    identity = _identity(location)
    if not identity[1]:
        return "invalid"
    try:
        for _ in range(4):
            if not permitted(url):
                return "unconfirmed"
            with client.stream("GET", url, follow_redirects=False) as reply:
                status = reply.status_code
                if status in {403, 429, 503}:
                    throttled(url)
                    return "unconfirmed"
                if status in {404, 410}:
                    return "invalid"
                if status in {301, 302, 303, 307, 308}:
                    dest = reply.headers.get("location")
                    if not dest:
                        return "unconfirmed"
                    next_url = urljoin(url, dest)
                    target = _location(next_url)
                    if not target or _identity(target) != identity:
                        # Bot/auth/localization barriers are not conclusive consumer failures.
                        if not target or target[1] != identity[0] or re.search(
                                r"/(?:captcha|security|login|auth|consent|challenge|sign.?in)(?:/|$)", target[0].path, re.I):
                            return "unconfirmed"
                        return "invalid"
                    url = next_url
                    continue
                if status != 200 or "text/html" not in reply.headers.get("content-type", "").lower():
                    return "unconfirmed"
                buf = bytearray()
                for chunk in reply.iter_bytes(chunk_size=32768):
                    buf.extend(chunk)
                    if len(buf) > PAGE_LIMIT:
                        return "unconfirmed"
                return _check_markup(buf.decode(reply.encoding or "utf-8", errors="replace"), url, identity, offer)
    except (httpx.HTTPError, ValueError, LookupError, RecursionError):
        return "unconfirmed"
    return "unconfirmed"


def _robots(client, cache, url):
    u, host = _location(url)
    origin = "https://" + u.netloc
    if origin not in cache:
        parser = RobotFileParser()
        # An unreachable or forbidden policy isn't permission to keep probing.
        try:
            with client.stream("GET", origin + "/robots.txt", follow_redirects=False) as reply:
                if reply.status_code == 404:
                    parser.parse([])
                    cache[origin] = parser
                elif reply.status_code == 200:
                    data = bytearray()
                    for chunk in reply.iter_bytes(chunk_size=16384):
                        data.extend(chunk)
                        if len(data) > 100_000:
                            break
                    if len(data) <= 100_000:
                        parser.parse(data.decode("utf-8", errors="replace").splitlines())
                        cache[origin] = parser
        except httpx.HTTPError:
            pass
        cache.setdefault(origin, None)
    return bool(cache[origin] and cache[origin].can_fetch(BOT, url))


def run_audit(stop=None):
    from app.database.connection import get_connection
    from app.store_offers import offers_for

    with closing(get_connection()) as db:
        products = [dict(r) for r in db.execute("SELECT * FROM products ORDER BY id")]
    records = []
    rules = {}
    blocked = set()
    last_request = {}
    with httpx.Client(timeout=httpx.Timeout(5.0, connect=3.0), headers={"User-Agent": BOT}, trust_env=False) as client:
        def permitted(url):
            host = _location(url)[1]
            if host in blocked or not _robots(client, rules, url):
                return False
            remaining = 1 - (time.monotonic() - last_request.get(host, 0))
            if remaining > 0:
                if stop and stop.wait(remaining):
                    return False
                if not stop:
                    time.sleep(remaining)
            last_request[host] = time.monotonic()
            return True

        for product in products:
            for offer in offers_for(product, audit=False):
                if stop and stop.is_set():
                    return {}
                state = inspect_offer(client, offer, permitted, lambda url: blocked.add(_location(url)[1]))
                records.append(state)
                if state == "unconfirmed":
                    continue
                with closing(get_connection()) as db, db:
                    db.execute("""INSERT INTO catalog_offer_checks VALUES (?,?,?,?,?)
                                  ON CONFLICT(product_id,offer_id) DO UPDATE SET
                                      evidence=excluded.evidence,result=excluded.result,checked_at=excluded.checked_at""",
                               (offer["product_id"], offer["id"], _evidence(offer),
                                state, datetime.now(timezone.utc).isoformat()))
    count = {state: records.count(state) for state in set(records)}
    LOG.info("Catalog offer audit: %s", count)
    return count


def start_worker():
    stop = threading.Event()
    if not AUDIT_ENABLED:
        return stop
    def worker():
        while not stop.is_set():
            try:
                run_audit(stop)
            except Exception:
                LOG.exception("Catalog offer audit failed")
            stop.wait(INTERVAL)
    threading.Thread(target=worker, name="catalog-offer-audit", daemon=True).start()
    return stop
