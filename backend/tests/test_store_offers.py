import json
from contextlib import closing
from datetime import date
from uuid import uuid4

from fastapi.testclient import TestClient

from app import config
from app.auth import COOKIE_NAME, create_session_token
from app.database.connection import get_connection
from app.main import app
from app.store_offers import destination_for, offers_for, ranked_offers
from app.tools.search import search_products

PREFIX = "/api/v1"
ADMIN = {"X-Admin-Password": config.ADMIN_PASSWORD}
SHOPPER = {"sub": "offer-tester", "name": "Offers fixture", "email": "offers@example.test", "picture": None}
VARIANT = "Exact fixture variant / 8 GB / 256 GB"


def test_track_one_event_per_id_per_store_and_exclude_old_clicks(monkeypatch):
    p = search_products()[0]
    with closing(get_connection()) as conn, conn:
        conn.execute("DELETE FROM store_offer_clicks")
        previous = dict(conn.execute("SELECT * FROM products WHERE id=?", (p["id"],)).fetchone())
        conn.execute("UPDATE products SET price_status='verified', price_egp=10000, price_url=?, price_store=? WHERE id=?",
                     ("https://fixture.example/one", "Fixture shop · Store seller", p["id"]))
    c = TestClient(app, base_url="https://testserver")
    click = {"event_id": str(uuid4()), "product_id": p["id"], "offer_id": "catalog", "placement": "catalog"}
    try:
        for _ in range(2):
            assert c.post(PREFIX + "/store-offers/clicks", json=click).status_code == 204
        assert c.post(PREFIX + "/store-offers/clicks", json={**click, "event_id": str(uuid4()), "placement": "chat"}).status_code == 204
        assert c.post(PREFIX + "/store-offers/clicks", json={**click,"offer_id": "unknown"}).status_code == 404
        assert c.post(PREFIX + "/store-offers/clicks", json={**click,"store": "Injected"}).status_code == 422
        assert c.post(PREFIX + "/store-offers/clicks", json=click,
                      headers={"Origin": "https://outside.example"}).status_code == 403
        with closing(get_connection()) as conn, conn:
            conn.execute("INSERT INTO store_offer_clicks VALUES (?, ?, ?, ?, ?, ?)",
                         (str(uuid4()), 1, "Expired store", p["id"], "catalog", "catalog"))
            assert [row[0] for row in conn.execute("SELECT DISTINCT placement FROM store_offer_clicks WHERE at_utc>1 ORDER BY 1")] == ["catalog", "chat"]
        assert c.get(PREFIX + "/monitoring").status_code == 401
        d = c.get(PREFIX + "/monitoring", headers=ADMIN).json()["analytics"]
        assert d["store_outbound_clicks_30d"] == [{"name": "Fixture shop", "count": 2}]
    finally:
        with closing(get_connection()) as conn, conn:
            conn.execute("DELETE FROM store_offer_clicks")
            conn.execute("UPDATE products SET price_status=?, price_egp=?, price_url=?, price_store=? WHERE id=?",
                         (*[previous[k] for k in ("price_status","price_egp","price_url","price_store")], p["id"]))


def test_chat_cheapest_and_comparison_do_not_depend_on_affiliate(monkeypatch, tmp_path, fake_llm):
    from app.database.seed import seed_database
    monkeypatch.setattr("app.database.connection.DATABASE_PATH", tmp_path / "offer-neutrality.db")
    seed_database()
    p = search_products(category="phones")[0]
    with closing(get_connection()) as conn, conn:
        conn.execute("UPDATE products SET spec_variant=?, spec_status='verified', price_status='unverified' WHERE id=?",
                     (VARIANT, p["id"]))
    a, b = "https://fixture-a.example/model?variant=abc", "https://fixture-b.example/model?variant=abc"
    common = {"product_id": p["id"], "variant": VARIANT, "condition": "new", "stock":"in_stock",
              "shipping_egp": 0, "checked_on": date.today().isoformat()}
    rows = [{**common, "id":"a","store":"Store A","url":a,"price_egp":11_000},
            {**common, "id":"b","store":"Store B","url":b,"price_egp":10_500},
            {**common, "id":"wrong","store":"Other variant","url":b,"price_egp":1000,"variant":"128GB"}]
    monkeypatch.setattr(config, "SOUQSMART_VERIFIED_OFFERS_JSON", json.dumps(rows))
    client = TestClient(app, base_url="https://testserver",
                        headers={"Cookie": f"{COOKIE_NAME}={create_session_token(SHOPPER)}"})
    results = []
    for n, (partner, url) in enumerate((("Store A", a), ("Store B", b))):
        setting = {partner: {"enabled": True, "links": {url: url + "&tag=fixture"}}}
        monkeypatch.setattr(config, "SOUQSMART_AFFILIATE_LINKS_JSON", json.dumps(setting))
        links = {row["offer_id"]: row for row in client.get(PREFIX + "/store-offers/links").json()
                 if row["product_id"] == p["id"]}
        assert list(links) == ["a", "b"]
        assert {row["canonical_url"] for row in links.values() if row["affiliate"]} == {url}

        def ask(message):
            response = client.post(PREFIX + "/chat", json={"session_id": f"neutrality-{n}", "message": message})
            assert response.status_code == 200, response.text
            return response.json()

        cheapest = ask(f"فين أرخص سعر لـ {p['name']}؟")
        compare = ask("قارن السعرين")
        assert "١٠٬٥٠٠" in cheapest["reply"] and "١١٬٠٠٠" not in cheapest["reply"]
        assert [x["store"] for x in cheapest["price_sources"]] == ["Store B"]
        assert all(v in compare["reply"] for v in ("١٠٬٥٠٠", "١١٬٠٠٠"))
        assert "أرخص" not in compare["reply"] and "أفضل" not in compare["reply"]
        assert [x["store"] for x in compare["price_sources"]] == ["Store B", "Store A"]
        assert all("tag=" not in source["url"] for result in (cheapest, compare) for source in result["price_sources"])
        results.append((cheapest["reply"], compare["reply"]))
    assert results[0] == results[1]
    assert fake_llm.calls == []


def test_tracking_url_cannot_change_variant_or_host(monkeypatch):
    url = "https://fixture.example/model?variant=128"
    offer = {"store": "Fixture", "url": url}
    for unsafe in ("https://fixture.example/model?variant=256&tag=approved",
                   url + "&variant=256", "https://other.example/model?variant=128", "javascript:alert(1)"):
        monkeypatch.setattr(config, "SOUQSMART_AFFILIATE_LINKS_JSON",
                            json.dumps({"Fixture": {"enabled": True, "links": {url: unsafe}}}))
        assert destination_for(offer) == {"href": url, "affiliate": False}


def test_rank_uses_total_only_when_all_shipping_amounts_are_known():
    a = {"id":"a", "store":"a", "stock":"in_stock", "terms":"", "price_egp":100, "shipping_egp":30}
    b = {**a,"id":"b","store":"b","price_egp":120,"shipping_egp":0}
    assert ranked_offers([a,b]) == ([b,a], True)
    unknown = {**b, "shipping_egp":None}
    assert ranked_offers([a,unknown]) == ([a,unknown], False)
    assert ranked_offers([a,{**b, "terms":"required coupon"}], unconditional=True) == ([a], True)
