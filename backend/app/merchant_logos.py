"""Discover merchant marks from trusted store identity, never from shopper URLs."""
import hashlib
import http.client
import io
import ipaddress
import json
import re
import socket
import ssl
import threading
import time
import unicodedata
from collections import OrderedDict
from contextlib import closing
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from fastapi import APIRouter, Query, Response
from PIL import Image

from app.database.connection import get_connection

router = APIRouter()
_CACHE = OrderedDict()
_CACHE_LOCK = threading.Lock()
_SLOTS = threading.BoundedSemaphore(3)
_DIRECTORY_LOCK = threading.Lock()
_DIRECTORY = (0, {})
_OBSERVED = OrderedDict()
_MISS_TTL = 600
_OK_TTL = 3600
_TLS = ssl.create_default_context()
_PROVIDER = "pricelens.store"
_HEADERS = {"X-Content-Type-Options": "nosniff"}


def _name(value):
    if not isinstance(value, str):
        return ""
    value = value.partition(" · ")[0]
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())[:110]


def _url(raw):
    if not isinstance(raw, str) or len(raw) > 1200 or re.search(r"[\\\s\x00-\x1f\x7f]", raw):
        return None
    try:
        u = urlsplit(raw)
        host = u.hostname or ""
        if (u.scheme != "https" or u.port is not None or u.fragment or u.username is not None
                or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,23}", host)
                or host.rsplit(".", 1)[-1] in {"test", "example", "invalid", "local", "localhost", "internal", "onion"}):
            return None
        return u
    except ValueError:
        return None


def _host(u):
    return u.hostname.removeprefix("www.")


def _catalog(name):
    with closing(get_connection()) as db:
        rows = db.execute("SELECT DISTINCT price_store, price_url FROM products WHERE price_url IS NOT NULL").fetchall()
    matches = {}
    for row in rows:
        if _name(row["price_store"]) == name and (u := _url(row["price_url"])) and _host(u) != _PROVIDER:
            matches[_host(u)] = f"https://{u.hostname}/"
    return (next(iter(matches.values())), None) if len(matches) == 1 else None


def remember_provider_identity(store, row):
    """Called only after validation of a real provider offer, not by the image route."""
    key = _name(store)
    if not key:
        return
    u = _url(row.get("store_url"))
    home = f"https://{u.hostname}/" if u and _host(u) != _PROVIDER else None
    raw_slug = row.get("retailer_slug")
    alias = _name(raw_slug) if isinstance(raw_slug, str) and re.fullmatch(r"[a-z0-9_-]{1,80}", raw_slug) else ""
    logo = _url(row.get("retailer_logo_url") or row.get("store_logo_url"))
    if logo and _host(logo) not in {_PROVIDER, _host(u) if home else None}:
        logo = None
    if not (home or alias or logo):
        return
    item = (home, logo.geturl() if logo else None, alias)
    now = time.monotonic()
    with _CACHE_LOCK:
        old = _OBSERVED.get(key)
        if old and old[0] > now and old[1] is not None:
            old_home, old_logo, old_alias = old[1]
            if ((home and old_home and _host(_url(home)) != _host(_url(old_home))) or
                    (alias and old_alias and alias != old_alias)):
                item = None
            else:
                item = (home or old_home, item[1] or old_logo, alias or old_alias)
        elif old and old[0] > now:
            item = None
        if not old or old[1] != item:
            _CACHE.pop(key, None)
        _OBSERVED[key] = (now + _OK_TTL, item)
        _OBSERVED.move_to_end(key)
        while len(_OBSERVED) > 256:
            _OBSERVED.popitem(last=False)


def _targets(key):
    known = _catalog(key)
    if known:
        return known
    with _CACHE_LOCK:
        observed = _OBSERVED.get(key)
    if observed and observed[0] > time.monotonic():
        if observed[1] is None:
            return None
        home, logo, alias = observed[1]
        if logo or home:
            return home, logo
    else:
        alias = ""
    directory = _directory()
    named, by_slug = directory.get(key), directory.get(alias)
    return None if named and by_slug and named != by_slug else named or by_slug


def _directory_rows(data):
    """Only a unique identity from the authenticated provider can seed discovery."""
    from app.agent.live_offers import _list

    found = {}
    for row in _list(data, "stores", "retailers", "items"):
        if not isinstance(row, dict):
            continue
        names = {_name(row.get(k)) for k in ("name", "name_ar", "name_en", "retailer", "store", "retailer_slug", "slug")}
        home = next((u for k in ("website", "website_url", "homepage", "domain", "store_url", "retailer_url")
                     if (value := row.get(k)) and isinstance(value, str)
                     and (u := _url("https://" + value if k == "domain" and "://" not in value else value))
                     and _host(u) != _PROVIDER), None)
        logo = next((u for k in ("logo_url", "icon_url", "favicon_url", "logo")
                     if (value := row.get(k)) and isinstance(value, str)
                     and (u := _url(urljoin("https://" + _PROVIDER + "/", value)))
                     and (_host(u) == _PROVIDER or home and _host(u) == _host(home))), None)
        if home or logo:
            for key in names - {""}:
                found.setdefault(key, set()).add((f"https://{home.hostname}/" if home else None,
                                                   logo.geturl() if logo else None))
    return {key: next(iter(identities)) for key, identities in found.items() if len(identities) == 1}


def _directory():
    global _DIRECTORY
    import httpx
    import os
    from app.agent.live_offers import configured, _fetch

    if not configured():
        return {}
    with _DIRECTORY_LOCK:
        now = time.monotonic()
        if _DIRECTORY[0] > now:
            return _DIRECTORY[1]
        try:
            with httpx.Client(follow_redirects=False, trust_env=False,
                              headers={"Authorization": "Bearer " + os.environ["SOUQSMART_PRICELENS_API_KEY"].strip(),
                                       "Accept": "application/json"}) as client:
                rows = _directory_rows(_fetch(client, "/stores", now + 3))
        except (httpx.HTTPError, ValueError, TimeoutError):
            _DIRECTORY = (now + _MISS_TTL, {})
        else:
            _DIRECTORY = (now + _OK_TTL, rows)
        return _DIRECTORY[1]


class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, addr, timeout):
        super().__init__(host, timeout=timeout, context=_TLS)
        self.addr = addr

    def connect(self):
        raw = socket.create_connection((self.addr, 443), self.timeout)
        try:
            self.sock = _TLS.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def _get(url, origin, deadline, max_bytes):
    for _ in range(3):
        u = _url(url)
        if not u or _host(u) != origin or time.monotonic() >= deadline:
            return None
        addresses = {x[4][0] for x in socket.getaddrinfo(u.hostname, 443, type=socket.SOCK_STREAM)}
        if not addresses or any(not ipaddress.ip_address(addr).is_global
                                or ipaddress.ip_address(addr).is_multicast for addr in addresses):
            return None
        # Check and pin the IP actually dialed; TLS still authenticates the store hostname.
        ordered = sorted(addresses, key=lambda a: (":" in a, a))
        with closing(_PinnedHTTPS(u.hostname, ordered[0], min(2.0, max(.1, deadline - time.monotonic())))) as conn:
            conn.request("GET", (u.path or "/") + ("?" + u.query if u.query else ""),
                         headers={"User-Agent": "SouqSmartMerchantLogo/1.0", "Accept-Encoding": "identity"})
            with conn.getresponse() as response:
                if response.status in {301, 302, 303, 307, 308}:
                    url = urljoin(url, response.getheader("Location", ""))
                    continue
                if response.status != 200 or response.getheader("Content-Encoding", "identity").lower() != "identity":
                    return None
                body = bytearray()
                while time.monotonic() < deadline:
                    part = response.read1(16384)
                    if not part:
                        return url, response.getheader("Content-Type", "").split(";")[0].strip().lower(), bytes(body)
                    body.extend(part)
                    if len(body) > max_bytes:
                        return None
                return None
    return None


class _BrandMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.logos, self.icons, self.scripts = [], [], []
        self.script = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        relation = (a.get("rel") or "").lower().split()
        if tag == "link" and any(r == "icon" or r.startswith("apple-touch-icon") for r in relation):
            self.icons.append(a.get("href"))
        if tag == "meta" and (a.get("property") or "").lower() == "og:logo":
            self.logos.append(a.get("content"))
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self.script = []

    def handle_data(self, text):
        if self.script is not None:
            self.script.append(text)

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            self.scripts.append("".join(self.script))
            self.script = None


def _organization_marks(markup, name):
    for script in markup.scripts[:20]:
        try:
            data = json.loads(script)
        except (ValueError, RecursionError):
            continue
        queue = data if isinstance(data, list) else [data]
        for elem in queue[:30]:
            if not isinstance(elem, dict):
                continue
            group = elem.get("@graph")
            for row in [elem, *(group[:30] if isinstance(group, list) else [])]:
                if not isinstance(row, dict) or _name(row.get("name")) != name:
                    continue
                kind = row.get("@type")
                types = kind if isinstance(kind, list) else [kind]
                if not any(isinstance(t, str) and t.rsplit("/", 1)[-1] in {"Organization", "Store", "OnlineStore",
                           "LocalBusiness", "ElectronicsStore", "Corporation"} for t in types):
                    continue
                logo = row.get("logo")
                yield (logo.get("contentUrl") or logo.get("url")) if isinstance(logo, dict) else logo


def _convert(body):
    with Image.open(io.BytesIO(body), formats=["PNG", "JPEG", "WEBP", "ICO", "GIF"]) as im:
        if im.width < 16 or im.height < 10 or im.width * im.height > 1_500_000:
            return None
        im = im.convert("RGBA")
        im.thumbnail((256, 128), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        im.save(out, format="WEBP", quality=88)
        return out.getvalue()


def _discover(name, targets):
    deadline = time.monotonic() + 5.5
    home, provider_logo = targets
    candidates = []
    if provider_logo:
        candidates.append((provider_logo, _host(_url(provider_logo))))
    if home:
        origin = _host(_url(home))
        try:
            page = _get(home, origin, min(deadline, time.monotonic() + 2.3), 330_000)
        except (OSError, http.client.HTTPException):
            page = None
        if page and page[1] in {"text/html", "application/xhtml+xml"}:
            parsed = _BrandMarkup()
            try:
                parsed.feed(page[2].decode("utf-8", errors="replace"))
            except (ValueError, RecursionError):
                pass
            for path in [*_organization_marks(parsed, name), *parsed.logos, *parsed.icons]:
                if isinstance(path, str) and len(path) <= 1200:
                    candidates.append((urljoin(page[0], path), origin))
        candidates.append((urljoin(home, "/favicon.ico"), origin))
    for link, origin in dict.fromkeys(candidates):
        try:
            image = _get(link, origin, min(deadline, time.monotonic() + 1.7), 220_000)
            if image and image[1].startswith("image/") and (data := _convert(image[2])):
                return data
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError, http.client.HTTPException):
            continue
    return None


@router.get("/merchant-logo", include_in_schema=False)
def merchant_logo(store: str = Query(min_length=1, max_length=110)):
    key = _name(store)
    if not key:
        return Response(status_code=404, headers={**_HEADERS, "Cache-Control": "public, max-age=600"})
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if entry and entry[0] > time.monotonic():
            return _response(entry[1])
    if not _SLOTS.acquire(blocking=False):
        return Response(status_code=503, headers={**_HEADERS, "Retry-After": "2"})
    try:
        targets = _targets(key)
        body = _discover(key, targets) if targets else None
        with _CACHE_LOCK:
            _CACHE[key] = (time.monotonic() + (_OK_TTL if body else _MISS_TTL), body)
            _CACHE.move_to_end(key)
            while len(_CACHE) > 256:
                _CACHE.popitem(last=False)
        return _response(body)
    finally:
        _SLOTS.release()


def _response(body):
    if body:
        return Response(content=body, media_type="image/webp",
                        headers={**_HEADERS, "Cache-Control": "public, max-age=3600",
                                 "ETag": '"' + hashlib.sha256(body).hexdigest() + '"'})
    return Response(status_code=404, headers={**_HEADERS, "Cache-Control": "public, max-age=600"})
