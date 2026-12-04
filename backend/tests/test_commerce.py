"""Regression tests for account-scoped shopping and atomic demo checkout."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth import create_session_token
from app.database.connection import get_connection
from app.database.seed import seed_database
from app.main import app


def user(sub):
    return {"sub": sub, "email": "same-address@example.test", "name": sub, "picture": None}


def client(sub):
    return TestClient(app, headers={"Authorization": f"Bearer {create_session_token(user(sub))}"})


@pytest.fixture(autouse=True)
def shopping_database(tmp_path, monkeypatch, populate_sample_offers):
    monkeypatch.setattr("app.database.connection.DATABASE_PATH", Path(tmp_path) / "shop.db")
    seed_database()
    populate_sample_offers()


def priced_products(c):
    return [p for p in c.get("/api/v1/products").json() if p["price_egp"]][:2]


def add(c, *items):
    return c.post("/api/v1/shop/cart/add", json={
        "items": [{"product_id": product_id, "quantity": quantity} for product_id, quantity in items],
    })


def checkout(c, key, revision):
    return c.post("/api/v1/shop/orders", json={"idempotency_key": key, "cart_revision": revision})


def test_requires_signed_in_shopper_and_rejects_client_owner_or_price():
    anonymous = TestClient(app)
    for action, url in (
        ("get", "/wishlist"), ("get", "/cart"), ("get", "/orders"),
        ("put", "/wishlist/1"), ("put", "/cart/1"), ("post", "/cart/add"), ("post", "/orders"),
    ):
        assert anonymous.request(action, "/api/v1/shop" + url, json={}).status_code == 401
    c = client("buyer")
    pid = priced_products(c)[0]["id"]
    for extra in ({"price_egp": 1}, {"shopper_sub": "other"}):
        result = c.post("/api/v1/shop/cart/add", json={"items": [{"product_id": pid, "quantity": 2, **extra}]})
        assert result.status_code == 422
    assert c.get("/api/v1/shop/cart").headers["cache-control"] == "private, no-store"


def test_refresh_and_sign_in_again_preserve_wishlist_cart_and_order(monkeypatch):
    c = client("buyer")
    peer = client("different-google-sub-same-email")
    p = priced_products(c)[0]
    pid = p["id"]
    wishlist_route = f"/api/v1/shop/wishlist/{pid}"
    assert c.put(wishlist_route, json={"saved": True}).json()["items"] == [p]
    assert c.put(wishlist_route, json={"saved": True}).json()["items"] == [p]
    assert add(c, (pid, 1)).status_code == 200
    cart = add(c, (pid, 1)).json()
    assert cart["total_quantity"] == 2
    assert cart["total_egp"] == p["price_egp"] * 2
    assert len(cart["items"]) == 1
    assert cart["items"][0] == {
        "product": p, "quantity": 2,
        "unit_price_egp": p["price_egp"], "line_total_egp": p["price_egp"] * 2,
    }
    assert c.get("/api/v1/shop/cart").json() == cart

    monkeypatch.setattr("app.routes.auth.verify_google_token", lambda token: user("buyer"))
    fresh_token = TestClient(app).post(
        "/api/v1/auth/google", json={"credential": "verified-provider-fixture"}
    ).json()["token"]
    signed_in_again = TestClient(app, headers={"Authorization": f"Bearer {fresh_token}"})
    assert signed_in_again.get("/api/v1/shop/cart").json() == cart

    assert peer.get("/api/v1/shop/cart").json()["items"] == []
    assert peer.get("/api/v1/shop/wishlist").json() == {"items": []}
    confirmed = checkout(signed_in_again, "demo-key-one", cart["revision"]).json()
    order = confirmed["order"]
    assert confirmed["cart"]["items"] == []
    assert confirmed["cart"]["total_quantity"] == 0
    assert order["items"][0] == {
        "product_id": pid, "name": p["name"], "brand": p["brand"], "category": p["category"],
        "quantity": 2, "unit_price_egp": p["price_egp"], "line_total_egp": p["price_egp"] * 2,
    }
    assert checkout(c, "demo-key-one", cart["revision"]).json()["order"] == order
    order_url = "/api/v1/shop/orders/" + order["id"]
    assert c.get(order_url).json() == order
    assert peer.get(order_url).status_code == 404
    assert peer.get("/api/v1/shop/orders").json() == {"items": []}
    assert c.get("/api/v1/shop/wishlist").json()["items"] == [p]

    with closing(get_connection()) as db, db:
        db.execute("UPDATE products SET name = ?, price_egp = price_egp + 500 WHERE id = ?", ("New catalog name", pid))
    assert c.get(order_url).json() == order
    later_cart = add(c, (pid, 1)).json()
    next_order = checkout(c, "demo-key-two", later_cart["revision"]).json()["order"]
    assert next_order["items"][0]["name"] == "New catalog name"
    assert c.get("/api/v1/shop/orders").json()["items"] == [next_order, order]
    assert c.put(wishlist_route, json={"saved": False}).json() == {"items": []}


def test_failed_checkout_and_bulk_add_leave_cart_unchanged():
    c = client("buyer")
    p, other = priced_products(c)
    pid = p["id"]
    saved_cart = add(c, (pid, 1)).json()
    assert add(c, (pid, 3), (9_000_000, 1)).status_code == 404
    assert add(c, (pid, 98), (pid, 1)).status_code == 409
    assert c.get("/api/v1/shop/cart").json() == saved_cart

    with closing(get_connection()) as db, db:
        db.execute("UPDATE products SET price_egp = price_egp + 100 WHERE id = ?", (pid,))
    assert checkout(c, "stale-key", saved_cart["revision"]).status_code == 409
    current_cart = c.get("/api/v1/shop/cart").json()
    assert current_cart["total_quantity"] == 1
    assert current_cart["total_egp"] == p["price_egp"] + 100
    assert current_cart["revision"] != saved_cart["revision"]
    assert c.get("/api/v1/shop/orders").json()["items"] == []

    with closing(get_connection()) as db, db:
        db.execute("UPDATE products SET price_egp = NULL WHERE id = ?", (pid,))
    missing_price = c.get("/api/v1/shop/cart").json()
    assert missing_price["can_checkout"] is False
    assert missing_price["items"][0]["unit_price_egp"] is None
    assert checkout(c, "missing-price", missing_price["revision"]).status_code == 409
    assert c.get("/api/v1/shop/cart").json() == missing_price

    with closing(get_connection()) as db, db:
        db.execute("DELETE FROM products WHERE id = ?", (pid,))
    assert c.get("/api/v1/shop/cart").json()["items"][0]["product"]["name"] == p["name"]
    assert c.put(f"/api/v1/shop/cart/{pid}", json={"quantity": 0}).json()["items"] == []
    cart = add(c, (other["id"], 3)).json()
    assert cart["total_quantity"] == 3
    cart = c.put(f"/api/v1/shop/cart/{other['id']}", json={"quantity": 2}).json()
    assert cart["total_quantity"] == 2


def test_simultaneous_confirmation_with_even_different_keys_creates_one_order():
    c = client("buyer")
    p = priced_products(c)[0]
    revision = add(c, (p["id"], 2)).json()["revision"]

    def send(key):
        return checkout(client("buyer"), key, revision)

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(send, ["first-key", "second-key"]))
    assert [response.status_code for response in responses] == [200, 200]
    assert responses[0].json()["order"] == responses[1].json()["order"]
    assert len(c.get("/api/v1/shop/orders").json()["items"]) == 1
    assert c.get("/api/v1/shop/cart").json()["items"] == []
