import io
import socket

from PIL import Image
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import merchant_logos as m


def _png(width=180, height=80):
    out = io.BytesIO()
    Image.new("RGBA", (width, height), "#136aad").save(out, "PNG")
    return out.getvalue()


def test_directory_adds_previously_unknown_store_and_rejects_conflicts():
    rows = {"stores": [
        {"retailer": "Fresh Devices", "retailer_slug": "fresh-eg", "website": "https://www.freshretail.org",
         "logo_url": "https://www.freshretail.org/full-logo.png"},
        {"name": "Conflict", "domain": "first.eg"},
        {"name": "Conflict", "domain": "second.eg"},
        {"name": "No identity", "retailer_slug": "missing"},
        {"name": "Wrong origin", "domain": "realshop.eg", "logo_url": "https://other-eg.org/logo.png"},
    ]}
    results = m._directory_rows(rows)
    assert results["freshdevices"] == results["fresheg"] == (
        "https://www.freshretail.org/", "https://www.freshretail.org/full-logo.png")
    assert "conflict" not in results
    assert "noidentity" not in results
    assert results["wrongorigin"] == ("https://realshop.eg/", None)


def test_logo_uses_official_complete_wordmark_then_site_icon(monkeypatch):
    page = b'''<html><link rel="icon" href="/icon.png"><meta property="og:image" content="/product.png">
      <script type="application/ld+json">{"@graph":[
        {"@type":"Product","name":"Fresh Devices","logo":"/product.png"},
        {"@type":"Organization","name":"Fresh Devices","logo":{"url":"/full.png"}}
      ]}</script></html>'''
    hits = []
    def get(url, origin, *_):
        hits.append(url)
        assert origin == "freshretail.org"
        if url.endswith("/"):
            return url, "text/html", page
        if url.endswith("/full.png"):
            return url, "image/png", _png()
        raise AssertionError("Wrong fallback")
    monkeypatch.setattr(m, "_get", get)
    body = m._discover("freshdevices", ("https://freshretail.org/", None))
    assert Image.open(io.BytesIO(body)).size == (180, 80)
    assert hits == ["https://freshretail.org/", "https://freshretail.org/full.png"]


def test_same_origin_public_network_only(monkeypatch):
    assert not m._url("https://127.0.0.1/image.png")
    assert not m._url("https://172-1-2-3.local/image.png")
    assert not m._url("https://user@merchant.eg/image.png")
    assert not m._url("https://merchant.eg:8080/image.png")
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_a, **_kw: [(None, None, None, None, ("10.0.0.8", 443))])
    monkeypatch.setattr(m, "_PinnedHTTPS", lambda *_: (_ for _ in ()).throw(AssertionError("unexpected connection")))
    assert m._get("https://merchant.eg/image", "merchant.eg", m.time.monotonic()+2, 1024) is None
    assert m._get("https://wrong.eg/image", "merchant.eg", m.time.monotonic()+2, 1024) is None


def test_new_merchant_is_discovered_cached_and_never_fakes_a_logo(monkeypatch):
    monkeypatch.setattr(m, "_CACHE", m.OrderedDict())
    monkeypatch.setattr(m, "_OBSERVED", m.OrderedDict())
    monkeypatch.setattr(m, "_catalog", lambda _: None)
    monkeypatch.setattr(m, "_directory", lambda: {"novadevices": ("https://nova-shop.eg/", None)})
    calls = []
    def discover(name, targets):
        calls.append((name, targets))
        return m._convert(_png())
    monkeypatch.setattr(m, "_discover", discover)
    app = FastAPI()
    app.include_router(m.router)
    browser = TestClient(app)
    for _ in range(2):
        response = browser.get("/merchant-logo", params={"store": "Nova Devices"})
        assert response.status_code == 200 and response.headers["content-type"] == "image/webp"
    assert browser.get("/merchant-logo", params={"store": "Just a name"}).status_code == 404
    assert calls == [("novadevices", ("https://nova-shop.eg/", None))]


def test_real_offer_identity_keeps_tracking_link_and_does_not_guess(monkeypatch):
    monkeypatch.setattr(m, "_CACHE", m.OrderedDict())
    monkeypatch.setattr(m, "_OBSERVED", m.OrderedDict())
    monkeypatch.setattr(m, "_catalog", lambda _: None)
    monkeypatch.setattr(m, "_directory", lambda: {"novastable": ("https://nova-shop.eg/", None)})
    offer = {"retailer_slug": "nova-stable", "link": "https://pricelens.store/api/v1/affiliate/go/1?k=2"}
    m.remember_provider_identity("NOVA Devices", offer)
    assert m._targets("novadevices") == ("https://nova-shop.eg/", None)
    assert offer["link"] == "https://pricelens.store/api/v1/affiliate/go/1?k=2"
