"""Authorized retailer update test. Synthetic retailer and temporary catalog only."""
import hashlib
import hmac
import json
import time
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app.auth import COOKIE_NAME, create_session_token
from app.database.connection import get_connection
from app.database.seed import seed_database
from app.main import app
from app.tools.search import search_products

PATH = "/api/v1/retailer-prices"
URL = "https://fixture-store.test/listing?variant=8-256"
SHOPPER = {"sub":"price-fixture", "name":"Fixture", "email":"fixture@example.test", "picture":None}
FIXTURE_KEY = bytes.fromhex("ba" * 32)


@pytest.fixture
def fixture(monkeypatch, tmp_path):
    monkeypatch.setattr("app.database.connection.DATABASE_PATH", tmp_path / "retailer.db")
    seed_database()
    product = search_products(category="phones")[0]
    with closing(get_connection()) as conn, conn:
        conn.execute("""UPDATE products SET spec_variant=?, spec_status='verified', price_store=?, price_url=?,
                        price_egp=11000, price_status='verified', stock_status='in_stock', price_checked_on='2026-12-01'
                        WHERE id=?""", ("Exact 8/256", "Fixture retailer", URL, product["id"]))
    listing = {"product_id": product["id"], "store":"Fixture retailer", "variant":"Exact 8/256", "url":URL}
    mapping = {"fixture":{"enabled":True,"secret":FIXTURE_KEY.hex(),"offers":{"SKU-8-256":listing}}}
    monkeypatch.setattr("app.config.SOUQSMART_RETAILER_WEBHOOKS_JSON", json.dumps(mapping))
    client = TestClient(app, base_url="https://testserver", headers={"Cookie": f"{COOKIE_NAME}={create_session_token(SHOPPER)}"})
    return client, product, mapping


def post(client, event, *, slug="fixture", key=FIXTURE_KEY, signed_at=None):
    sent = str(int(time.time()) if signed_at is None else signed_at)
    body = json.dumps(event).encode()
    signed = slug.encode() + b"." + sent.encode() + b"." + body
    return client.post(PATH + "/webhook/" + slug, content=body, headers={
        "X-Price-Timestamp":sent, "X-Price-Signature":hmac.new(key, signed, hashlib.sha256).hexdigest(),
    })


def test_price_change_flows_to_detail_catalog_filter_chat_and_cart(fixture, fake_llm):
    c, p, _ = fixture
    details = f"/api/v1/products/{p['id']}"
    now = int(time.time())
    def ask(session):
        response = c.post("/api/v1/chat", json={"session_id": session, "message": "What is the price of " + p["name"] + "?"})
        assert response.status_code == 200, response.text
        return response.json()
    assert "11,000" in ask("price-before")["reply"]
    assert c.get(PATH + "/status").json() == {"configured":True, "revision":None}
    event = {"sku":"SKU-8-256","currency":"EGP","price_piasters":1_050_055,"stock":"in_stock","updated_at":now}
    assert post(c,event).json() == {"result":"applied"}
    assert post(c,event).json() == {"result":"ignored_out_of_order"}
    revision = c.get(PATH + "/status").json()["revision"]
    assert revision is not None
    result = c.get(details).json()
    assert result["product"]["price_egp"] == 10500.55
    assert result["offers"][0]["updated_by_feed"]
    assert result["offers"][0]["checked_on"] == result["product"]["price_feed_updated_at"]
    items = c.get("/api/v1/products?max_price=10700").json()
    assert any(i["id"] == p["id"] and i["price_egp"] == 10500.55 for i in items)
    quote = ask("price-after")
    assert "10,500.55" in quote["reply"] and "11,000" not in quote["reply"]
    assert not quote["cached"]
    cart = c.post("/api/v1/shop/cart/add",json={"items":[{"product_id":p["id"],"quantity":2}]})
    assert cart.status_code == 200
    assert cart.json()["total_egp"] == 21001.10
    older = {**event, "updated_at": now-1, "price_piasters":1}
    assert post(c,older).json() == {"result":"ignored_out_of_order"}
    assert c.get(PATH + "/status").json()["revision"] == revision
    assert post(c,{**event,"updated_at":now+1,"stock":"out_of_stock","price_piasters":None}).json() == {"result":"applied"}
    stopped = c.get(details).json()
    assert stopped["product"]["stock_status"] == "out_of_stock"
    assert stopped["product"]["price_egp"] is None


def test_disabled_or_invalid_stale_wrong_sku_does_not_change_price(fixture, monkeypatch):
    c, p, mapping = fixture
    now = int(time.time())
    event = {"sku":"SKU-8-256","currency":"EGP","price_piasters":100,"stock":"in_stock","updated_at":now}
    assert post(c,event, key=b"other-provider").status_code == 401
    assert post(c,event, signed_at=now-301).status_code == 401
    assert post(c,{**event,"sku":"different-variant"}).status_code == 404
    assert post(c,{**event,"currency":"USD"}).status_code == 422
    assert post(c,{**event,"price_piasters":True}).status_code == 422
    assert post(c,{**event,"updated_at":now-86401}).status_code == 422
    with closing(get_connection()) as db, db:
        db.execute("UPDATE products SET spec_variant='Other configuration' WHERE id=?", (p["id"],))
    assert post(c,event).status_code == 409
    assert c.get(f"/api/v1/products/{p['id']}").json()["product"]["price_egp"] == 11000
    monkeypatch.setattr("app.config.SOUQSMART_RETAILER_WEBHOOKS_JSON","{}")
    assert c.get(PATH + "/status").json() == {"configured":False,"revision":None}
    assert post(c,event).status_code == 404
