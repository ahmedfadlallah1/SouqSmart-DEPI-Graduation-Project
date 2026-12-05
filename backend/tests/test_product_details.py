from contextlib import closing
import json
from datetime import date

from fastapi.testclient import TestClient

from app.database.connection import get_connection
from app.database.seed import seed_database
from app.main import app
from app.tools.search import search_products

PATH = "/api/v1/products/"


def test_public_shareable_details_and_missing():
    c = TestClient(app)
    product = c.get("/api/v1/products").json()[0]
    response = c.get(PATH + str(product["id"]))
    assert response.status_code == 200
    assert response.json()["product"]["id"] == product["id"]
    assert "offers" in response.json()
    assert c.get(PATH + "2147483648").status_code == 404
    assert c.get(PATH + "99999").status_code == 404


def test_missing_price_does_not_imply_out_of_stock_and_stock_link_remains(monkeypatch, tmp_path):
    monkeypatch.setattr("app.database.connection.DATABASE_PATH", tmp_path/"details.db")
    seed_database()
    p = search_products()[0]
    with closing(get_connection()) as db, db:
        db.execute("""UPDATE products SET price_egp=NULL, price_status='unverified',
                      stock_status='out_of_stock', price_url='https://example.test/p/1',
                      price_store='Fixture Store', price_checked_on=? WHERE id=?""",
                   (date.today().isoformat(), p["id"]))
    c = TestClient(app)
    result = c.get(PATH + str(p["id"])).json()
    assert result["primary_offer_id"] == "catalog"
    assert result["offers"][0]["price_egp"] is None
    assert result["offers"][0]["stock"] == "out_of_stock"
    assert result["offers"][0]["url"].startswith("https:")
    with closing(get_connection()) as db, db:
        db.execute("UPDATE products SET stock_status='unknown' WHERE id=?", (p["id"],))
    result = c.get(PATH + str(p["id"])).json()
    assert result["primary_offer_id"] is None and result["offers"] == []


def test_product_detail_ranking_does_not_read_affiliate(monkeypatch, tmp_path):
    monkeypatch.setattr("app.database.connection.DATABASE_PATH", tmp_path/"compare.db")
    seed_database()
    watched = search_products()[0]
    with closing(get_connection()) as db, db:
        db.execute("UPDATE products SET price_egp=NULL, price_status='unverified', spec_status='verified', spec_variant='Exact phone' WHERE id=?",
                   (watched["id"],))
    common = {"product_id":watched["id"], "variant":"Exact phone", "condition":"new", "stock":"in_stock",
              "shipping_egp":0,"checked_on":date.today().isoformat()}
    one = dict(common, id="aff", store="Store A", url="https://a.example/model", price_egp=11000)
    two = dict(common, id="plain", store="Store B", url="https://b.example/model", price_egp=10500)
    monkeypatch.setattr("app.config.SOUQSMART_VERIFIED_OFFERS_JSON", json.dumps([one,two]))
    c = TestClient(app)
    first = c.get(PATH + str(watched["id"])).json()
    monkeypatch.setattr("app.config.SOUQSMART_AFFILIATE_LINKS_JSON", json.dumps({
        "Store A": {"enabled":True, "links":{"https://a.example/model":"https://a.example/model?tag=affiliate"}}}))
    assert c.get(PATH + str(watched["id"])).json() == first
    assert first["primary_offer_id"] == "plain"
    assert [item["price_egp"] for item in first["offers"]] == [10500,11000]
