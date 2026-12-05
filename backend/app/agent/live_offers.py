"""Opt-in, typed read-only market lookup. Never scrape search results or trust generated prices."""
import json
import logging
import os
import re
import threading
import time
from collections import Counter, deque
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import quote, urlencode, urlsplit
from uuid import uuid4

import httpx

from app.agent.model_identity import _models, _normalized, _NETWORK, _VARIANT
from app.merchant_logos import remember_provider_identity

BASE = "https://pricelens.store/api/v1/partner"
FRESHNESS = timedelta(hours=24)
_FOREIGN_STORES = re.compile(r"aliexpress|alibaba|temu|shein|international", re.I)
_ID = re.compile(r"[a-zA-Z0-9_-]{1,160}")
_CONDITION = re.compile(r"(?<!\w)(?:used|refurbished|renewed|open[ -]box|مستعمل\w*|مجدد\w*|كسر\s+زيرو)(?!\w)")
_ACCESSORY = re.compile(r"(?<!\w)(?:case|cover|protector|screen replacement|battery replacement|charger|جراب|سكرين|شاحن|لاصقه|لجراب)(?!\w)")
_EXTERNAL_REQUEST = re.compile(r"\b(?:online|web|internet|retailers?|stores|buy)\b|النت|الويب|المتاجر|اشتري|متاح للشراء")
_MARKET_REQUEST = re.compile(r"\b(?:online|web|internet|retailers?|stores|buy|price|cheapest|how much)\b|سعر|ارخص|بكام|بكم|للبيع|النت|الويب|المتاجر|اشتري|متاح")
_STORE_SEARCH = re.compile(
    r"(?:(?:دور|ابحث|ابص|شوف|هات|جيب|اعرض|قارن|فين)\w*.*"
    r"(?<!\w)[وبف]?(?:ال)?(?:متاجر|محلات|متجر|محل)(?!\w)"
    r"|(?<!\w)(?:في|من|عند)\s+(?:(?:اكتر|اكثر)\s+من\s+)?(?:ال)?(?:متاجر|محلات|متجر|محل)(?!\w))"
)
_OFFER_SEARCH = re.compile(r"(?:دور|ابحث|شوف|هات|جيب|اعرض|قارن)\w*.*(?<!\w)(?:ال)?عروض(?!\w)")
_CATALOG_SCOPE = re.compile(r"كتالوج|\bcatalog(?:ue)?\b")
_LOCK = threading.Lock()
_CALLS = deque()
_MINUTE_LIMIT = 20
_DAY_LIMIT = 250
_LOOKUP_SECONDS = 12
_DISCOVERY_SECONDS = 7
_MAX_CANDIDATES = 3
_RETRYABLE_HTTP = {408, 500, 502, 503, 504}
_RETRY_CHECK = (httpx.HTTPStatusError, httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)
_LOG = logging.getLogger(__name__)
_DIAGNOSTICS = ContextVar("pricelens_diagnostics", default=None)


class _LocalQuota(TimeoutError):
    pass


def _count(key, number=1):
    counters = _DIAGNOSTICS.get()
    if counters is not None:
        counters[key] += number


def _failure(error):
    if isinstance(error, _LocalQuota):
        return "local_quota"
    if isinstance(error, (TimeoutError, httpx.TimeoutException)):
        return "timeout"
    if isinstance(error, httpx.HTTPStatusError):
        code = error.response.status_code
        if code in (401, 403):
            return "authorization"
        if code == 402:
            return "entitlement"
        if code == 429:
            return "provider_quota"
        if code in (408, 504):
            return "timeout"
        return "provider_http_error"
    if isinstance(error, ValueError):
        return "malformed_response"
    return "transport_error"


@dataclass(frozen=True)
class ModelRequest:
    key: tuple[str, str, str]
    title: str
    storage: int | None
    network: str | None
    ram: int | None

    @property
    def query(self):
        return " ".join(piece for piece in (
            self.title, f"{self.storage}GB" if self.storage else "",
            self.network or "", f"{self.ram}GB RAM" if self.ram else "",
        ) if piece)


def _variant(text):
    normalized = _normalized(text)
    ram_match = re.search(r"(?:\bram\s*[: -]?\s*(\d{1,2})\s*(?:gb|جيجا)|\b(\d{1,2})\s*(?:gb|جيجا)\s*(?:ram|رام))", normalized)
    ram = int(ram_match[1] or ram_match[2]) if ram_match else None
    storage = {1024 * int(value) for value in re.findall(r"\b([12])\s*(?:tb\b|تيرا)", normalized)}
    storage |= {int(value) for value in _VARIANT.findall(normalized) if int(value) >= 32}
    network = {value + "G" for value in _NETWORK.findall(normalized)}
    return storage, network, ram


def model_request(text):
    normalized = _normalized(text)
    identities = set(key for key, _ in _models(normalized))
    if len(identities) != 1 or _ACCESSORY.search(normalized) or _CONDITION.search(normalized):
        return None
    key = next(iter(identities))
    family, number, edition = key
    if family not in ("apple", "samsung", "redmi"):
        return None
    suffix = {"promax":"Pro Max", "pro":"Pro", "plus":"Plus", "mini":"mini", "e":"e",
              "ultra":"Ultra", "fe":"FE", "proplus":"Pro+"}.get(edition, "")
    prefix = {"apple":"iPhone", "samsung":"Samsung Galaxy", "redmi":"Redmi Note"}[family]
    display = f"{prefix} {number.upper()}" + (suffix if suffix == "e" else f" {suffix}" if suffix else "")
    storage, network, ram = _variant(text)
    if len(storage) > 1 or len(network) > 1:
        return None
    return ModelRequest(key, display, next(iter(storage), None), next(iter(network), None), ram)


def configured():
    return bool(os.getenv("SOUQSMART_PRICELENS_LICENSED") == "1" and os.getenv("SOUQSMART_PRICELENS_API_KEY", "").strip())


def market_requested(text):
    return bool(_MARKET_REQUEST.search(_normalized(text))) or explicitly_external(text)


def explicitly_external(text):
    text = _normalized(text)
    return bool(_EXTERNAL_REQUEST.search(text) or _STORE_SEARCH.search(text)
                or _OFFER_SEARCH.search(text) and not _CATALOG_SCOPE.search(text))


def _reserve():
    now = time.monotonic()
    with _LOCK:
        while _CALLS and _CALLS[0] <= now - 86400:
            _CALLS.popleft()
        recent = sum(stamp > now - 60 for stamp in _CALLS)
        if recent >= _MINUTE_LIMIT or len(_CALLS) >= _DAY_LIMIT:
            return False
        _CALLS.append(now)
        return True


def _fetch(client, path, deadline, params=None):
    if deadline - time.monotonic() < .1:
        raise TimeoutError("Market lookup budget exhausted")
    if not _reserve():
        raise _LocalQuota("Market lookup quota exhausted")
    cap = max(.1, min(5.0, deadline - time.monotonic()))
    with client.stream("GET", BASE + path, params=params, timeout=cap) as response:
        _count(f"http_{'search' if path == '/search' else 'market'}_{response.status_code}")
        response.raise_for_status()
        body = bytearray()
        for chunk in response.iter_bytes():
            if time.monotonic() > deadline:
                raise TimeoutError("Market response timed out")
            if len(body) + len(chunk) > 400_000:
                raise ValueError("Market response exceeded limits")
            body.extend(chunk)
        parsed = json.loads(body)
    if not isinstance(parsed, dict) or parsed.get("success") is False:
        raise ValueError("Unexpected market data")
    data = parsed.get("data", parsed)
    if isinstance(data, list):
        # Some provider responses wrap rows directly instead of naming the list.
        return {"rows": data, "currency": parsed.get("currency", "EGP")}
    if not isinstance(data, dict):
        raise ValueError("Unexpected market data envelope")
    # Keep outer currency metadata in scope; never treat other currencies as EGP.
    if data is not parsed and "currency" in parsed:
        if "currency" in data and str(data["currency"]).upper() != str(parsed["currency"]).upper():
            raise ValueError("Conflicting market currencies")
        data = {"currency": parsed["currency"], **data}
    return data


def _provider_wide(error):
    """These provider-wide errors aren't fixed by trying a different product."""
    if not isinstance(error, httpx.HTTPStatusError):
        return False
    return error.response.status_code in (401, 402, 403, 429) or bool(error.response.headers.get("Retry-After"))


def _fetch_with_retry(client, path, deadline, params, retry):
    """Allow one transient retry per lookup, within the same time/quota limits."""
    try:
        return _fetch(client, path, deadline, params)
    except _RETRY_CHECK as error:
        if isinstance(error, httpx.HTTPStatusError) and (
                _provider_wide(error) or error.response.status_code not in _RETRYABLE_HTTP):
            raise
        if not retry[0] or deadline - time.monotonic() < .5:
            raise
        retry[0] = False
        return _fetch(client, path, deadline, params)


def _list(data, *keys):
    for key in (*keys, "rows"):
        if isinstance(data.get(key), list):
            source = data[key][:60]
            rows = [row for row in source if isinstance(row, dict)]
            if source and not rows:
                raise ValueError("Unexpected market list rows")
            return rows
    raise ValueError("Unexpected market list")


def _title(row):
    return " ".join(text.strip() for text in (row.get("title"), row.get("title_ar"), row.get("name"))
                    if isinstance(text, str))[:500]


def _fingerprint(title, request):
    text = _normalized(title)
    if {key for key, _ in _models(text)} != {request.key} or _ACCESSORY.search(text) or _CONDITION.search(text):
        return None
    storage, networks, ram = _variant(text)
    if len(storage) != 1 or len(networks) > 1:
        return None
    capacity, network = next(iter(storage)), next(iter(networks), None)
    if (request.storage is not None and request.storage != capacity
            or request.network is not None and request.network != network
            or request.ram is not None and request.ram != ram):
        return None
    return capacity, network, ram


def _money(value, *, zero=False):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        number = Decimal(str(value))
        if number.is_finite() and 0 <= number <= 1_000_000 and (number or zero) and number == number.quantize(Decimal(".01")):
            return float(number)
    except InvalidOperation:
        pass
    return None


def _ship_url(value):
    if not isinstance(value, str) or len(value) > 1800 or any(c.isspace() for c in value):
        return None
    try:
        p = urlsplit(value)
    except ValueError:
        return None
    # The provider's explicitly documented delivery-link host and path only.
    return value if (p.scheme == "https" and p.netloc == "pricelens.store"
                     and p.path.startswith("/api/v1/affiliate/go/") and not p.fragment) else None


def _gtin(row):
    value = row.get("gtin") or row.get("ean") or row.get("upc")
    return str(value) if re.fullmatch(r"[0-9]{8,14}", str(value)) else None


def _text(value, length=100):
    return " ".join(value.split())[:length] if isinstance(value, str) else ""


def _offer(row, fingerprint, product, request, now, *, scoped_product_id=None):
    listing = row.get("listing") if isinstance(row.get("listing"), dict) else row
    listing_title = _text(listing.get("listing_title") or listing.get("title") or listing.get("name"), 300)
    gtin = _gtin(product)
    if listing_title and _fingerprint(listing_title, request) != fingerprint:
        _count("listing_variant_mismatch")
        return None
    listing_gtin = _gtin(listing)
    if gtin and listing_gtin and gtin != listing_gtin:
        _count("listing_variant_mismatch")
        return None
    if scoped_product_id and any(
        v is not None and v != scoped_product_id
        for v in (row.get("product_id"), listing.get("product_id"))
    ):
        _count("listing_variant_mismatch")
        return None
    if not listing_title and not (gtin and gtin == listing_gtin) and not scoped_product_id:
        _count("listing_identity_unknown")
        return None
    if row.get("in_stock") is not True or str(row.get("currency", "EGP")).upper() != "EGP":
        _count("listing_stock_or_currency")
        return None
    checked = row.get("last_seen")
    if not isinstance(checked, str):
        _count("listing_timestamp")
        return None
    try:
        moment = datetime.fromisoformat(checked.replace("Z", "+00:00"))
        if moment.tzinfo is None or not now - FRESHNESS <= moment <= now + timedelta(minutes=2):
            _count("listing_timestamp")
            return None
    except ValueError:
        _count("listing_timestamp")
        return None
    price = _money(row.get("price"))
    url = _ship_url(row.get("link"))
    retailer = _text(row.get("retailer") or row.get("store"))
    if price is None or not url or not retailer or _FOREIGN_STORES.search(retailer):
        _count("listing_price_link_or_store")
        return None
    raw_condition = _normalized(_text(row.get("condition") or listing.get("condition")))
    if raw_condition in ("used", "refurbished", "renewed", "open box", "مستعمل", "مجدد"):
        _count("listing_condition")
        return None
    condition = "new" if raw_condition in ("new", "newcondition", "جديد") else None
    terms = _text(row.get("terms") or row.get("price_condition"), 160)
    # Coupon/installment offers can be inspected but never silently win a ranking.
    conditional = bool(terms or row.get("coupon") or row.get("requires_coupon") or row.get("payment_method"))
    return {"store": retailer, "seller": _text(row.get("seller")), "url": url, "price": price,
            "checked_at": moment.isoformat(), "shipping": _money(row.get("shipping_egp"), zero=True),
            "condition": condition, "terms": terms, "conditional": conditional}


def _lookup(client, request, report):
    deadline = time.monotonic() + _LOOKUP_SECONDS
    retry = [True]  # Shared across discovery and duplicate candidate inspections.
    report("web_search")
    result = _fetch_with_retry(client, "/search", min(deadline, time.monotonic() + _DISCOVERY_SECONDS),
                               {"q": request.query, "limit": 15}, retry)
    candidates = {}
    rows = _list(result, "results", "products", "items")
    _count("search_rows", len(rows))
    for row in rows:
        candidate = row.get("product") if isinstance(row.get("product"), dict) else row
        identity = _fingerprint(_title(candidate), request)
        pid = candidate.get("id")
        if identity and isinstance(pid, str) and _ID.fullmatch(pid):
            candidates[pid] = (identity, candidate)
        elif not identity:
            _count("search_variant_mismatch")
        else:
            _count("search_invalid_id")
    _count("matched_candidates", len(candidates))
    variants = set(identity for identity, _ in candidates.values())
    if len(variants) > 1:
        return {"status": "ambiguous", "variants": sorted({" · ".join(x for x in (
            f"{n} GB", band or "", f"{ram} GB RAM" if ram else "") if x) for n, band, ram in variants})}
    if not candidates:
        return {"status": "empty"}
    report("web_verify")
    now = datetime.now(timezone.utc)
    offers = {}
    batch = list(candidates.items())[:_MAX_CANDIDATES]
    incomplete = len(candidates) > len(batch)
    if incomplete:
        _count("candidate_cap")
    for i, (pid, (identity, product)) in enumerate(batch):
        delay = deadline - time.monotonic()
        if delay < .1:
            _count("failure_timeout")
            incomplete = True
            break
        # Reserve time for remaining duplicate exact IDs, so an unresponsive
        # provider record cannot consume the entire verification window.
        candidate_deadline = min(deadline, time.monotonic() + delay / (len(batch) - i))
        try:
            data = _fetch_with_retry(client, f"/products/{quote(pid, safe='')}/market",
                                     candidate_deadline, {"days": 1}, retry)
            if str(data.get("currency", "EGP")).upper() != "EGP":
                _count("market_currency")
                continue
            listings = _list(data, "competitors", "offers", "listings")
        except (httpx.HTTPError, TimeoutError, ValueError) as error:
            _count("failure_" + _failure(error))
            incomplete = True
            if _provider_wide(error):
                break
            continue
        _count("markets_completed")
        _count("listing_rows", len(listings))
        # The partner market response uses competitors, not the search results list.
        # PriceLens's v1 market response groups title-less competitor rows under
        # its canonical product. Trust the group only when the response itself
        # confirms the requested ID and exactly the same model/variant.
        canonical = data.get("product")
        scoped_id = pid if (isinstance(data.get("competitors"), list)
                            and isinstance(canonical, dict) and canonical.get("id") == pid
                            and _fingerprint(_title(canonical), request) == identity) else None
        for row in listings:
            offer = _offer(row, identity, product, request, now, scoped_product_id=scoped_id)
            if offer:
                remember_provider_identity(offer["store"], row)
                key = (offer["store"].casefold(), offer["seller"].casefold(), offer["url"])
                previous = offers.get(key)
                if not previous or offer["checked_at"] > previous["checked_at"]:
                    offers[key] = offer
    if not offers:
        return {"status": "unavailable" if incomplete else "empty"}
    _count("accepted_offers", len(offers))
    _count("accepted_stores", len({o["store"].casefold() for o in offers.values()}))
    comparable = [o for o in offers.values() if o["condition"] == "new" and not o["conditional"]]
    separate = [o for o in offers.values() if o not in comparable]
    all_shipping = bool(comparable) and all(o["shipping"] is not None for o in comparable)
    comparable.sort(key=lambda o: (o["price"] + (o["shipping"] if all_shipping else 0), o["store"].casefold()))
    separate.sort(key=lambda o: o["store"].casefold())
    if all_shipping:
        for offer in comparable:
            offer["total"] = float(Decimal(str(offer["price"])) + Decimal(str(offer["shipping"])))
    count = len({o["store"].casefold() for o in comparable})
    storage, network, ram = next(iter(variants))
    return {"status": "results", "offers": (comparable + separate)[:10],
            "variant": " · ".join(x for x in (f"{storage} GB", network or "", f"{ram} GB RAM" if ram else "") if x),
            "ranking": ("total" if all_shipping else "item") if count >= 2 and not incomplete else None,
            "comparable_stores": count, **({"partial": True} if incomplete else {})}


def _reason(status, counters):
    if status == "unavailable":
        for reason in ("authorization", "entitlement", "provider_quota", "local_quota", "timeout",
                       "malformed_response", "provider_http_error", "transport_error"):
            if counters["failure_" + reason]:
                return reason
        return "incomplete_verification"
    if status == "empty":
        if not counters["search_rows"]:
            return "zero_search_results"
        if not counters["matched_candidates"]:
            return "search_variant_mismatch" if not counters["search_invalid_id"] else "invalid_candidate_identity"
        if counters["listing_rows"]:
            return ("listing_variant_mismatch"
                    if counters["listing_variant_mismatch"] == counters["listing_rows"] else "listings_rejected")
        if counters["market_currency"]:
            return "market_currency"
        return "zero_market_listings"
    if status == "results":
        return "multiple_offers" if counters["accepted_offers"] > 1 else "single_offer"
    return status


def search_live_offers(request, progress=None):
    # Model identifiers and options only. Never forward full prompts, user IDs,
    # addresses or chat history. No network call when unlicensed or unconfigured.
    report = progress or (lambda _: None)
    lookup_id = uuid4().hex
    counters = Counter()
    token = _DIAGNOSTICS.set(counters)
    started = time.monotonic()
    try:
        if not configured():
            result = {"status": "disabled"}
        else:
            with httpx.Client(follow_redirects=False,
                              headers={"Authorization": "Bearer " + os.environ["SOUQSMART_PRICELENS_API_KEY"].strip(),
                                       "Accept": "application/json"}) as client:
                result = _lookup(client, request, report)
    except (httpx.HTTPError, ValueError, TimeoutError) as error:
        _count("failure_" + _failure(error))
        result = {"status": "unavailable"}
    finally:
        _DIAGNOSTICS.reset(token)
    reason = _reason(result["status"], counters)
    # Only a random correlation ID, enumerated codes and counts. Never log the
    # query, headers, URL, provider response, or exception string.
    _LOG.info("pricelens_lookup id=%s status=%s reason=%s duration_ms=%d counts=%s",
              lookup_id, result["status"], reason, (time.monotonic() - started) * 1000,
              dict(sorted(counters.items())))
    manual = "https://www.google.com/search?" + urlencode({"q": request.query + " Egypt"})
    return {"model": request.title, "manual_url": manual, "lookup_id": lookup_id,
            "reason": reason, **result}
