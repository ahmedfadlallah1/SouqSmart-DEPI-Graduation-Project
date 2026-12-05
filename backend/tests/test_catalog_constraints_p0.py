"""Catalog chat regression: scope, specification, exact price cap, compound answers."""
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth import create_session_token
from app.database.seed import seed_database
from app.main import app

from app.agent import nodes
from app.database.connection import get_connection


@pytest.fixture
def chat(monkeypatch, tmp_path):
    monkeypatch.setattr("app.database.connection.DATABASE_PATH", tmp_path / "demo-test.db")
    catalog = Path(__file__).resolve().parents[1] / "data" / "catalog.csv"
    monkeypatch.setattr("app.database.seed.CATALOG_PATH", catalog)
    seed_database()
    user = {"sub": "scoped-catalog-regression", "email": "test@example.com", "name": "Test", "picture": None}
    headers = {"Cookie": f"souqsmart_session={create_session_token(user)}"}
    client = TestClient(app, headers=headers)

    def ask(question):
        response = client.post("/api/v1/chat", json={"session_id": "catalog-constraints-test", "message": question})
        assert response.status_code == 200, response.text
        return response.json()

    return ask


def test_scoped_pick_filters_result_links_and_text(chat, fake_llm):
    chat("قارن Anker Q30 وJBL 770NC وSony WH-CH520")
    result = chat("عايز واحدة بس من التلاتة تحت ٥٬٠٠٠ جنيه، فيها ANC وسعرها مؤكد")
    reply = result["reply"]
    assert [source["name"] for source in result["price_sources"]] == ["Anker Soundcore Q30"]
    assert result["products"] == [] and result["comparison"] is None
    assert "Anker Soundcore Q30" in reply and "٤٬٨٢٤" in reply
    assert "JBL" not in reply and "Sony" not in reply
    assert not fake_llm.calls


def test_strict_and_inclusive_caps_and_relevant_sources(chat):
    with closing(get_connection()) as connection, connection:
        connection.execute("UPDATE products SET price_egp=5000 WHERE name='Anker Soundcore Q30'")
        product_ids = [row[0] for row in connection.execute(
            "SELECT id FROM products WHERE name IN ('Anker Soundcore Q30','JBL Tune 770NC','Sony WH-CH520')"
        )]
    def ask(message):
        return nodes.understand_request({"user_message": message, "preferences": {}, "product_ids": product_ids})
    strict = ask("عايز واحدة بس من التلاتة تحت ٥٬٠٠٠ جنيه فيها ANC وسعرها مؤكد")
    assert "ملقتش" in strict["reply"] and strict["price_sources"] == []
    inclusive = ask("عايز واحدة بس من التلاتة بحد أقصى ٥٬٠٠٠ جنيه فيها ANC وسعرها مؤكد")
    assert "٥٬٠٠٠" in inclusive["reply"]
    assert [source["name"] for source in inclusive["price_sources"]] == ["Anker Soundcore Q30"]


def test_cheapest_and_other_outside_budget_in_same_chat(chat, fake_llm):
    chat("قارن أسعار MacBook Air M2 وHP 15-fd0531nia")
    reply = chat("مين أرخص من اللابتوبين، وهل التاني داخل سقف ٢٥ ألف؟")["reply"]
    assert all(value in reply for value in ("HP Laptop 15-fd0531nia", "٢٢٬٢٢٢", "MacBook Air M2", "٨٩٬٠٠٠", "خارج الميزانية"))
    assert not fake_llm.calls


def test_cheapest_and_other_inside_budget_and_comparison_without_pick(chat, fake_llm):
    comparison = chat("Compare prices only: Lenovo IdeaPad Slim 3 15IRU8 and HP Laptop 15-fd0531nia")["reply"]
    assert "25,375" in comparison and "22,222" in comparison
    assert all(word not in comparison.lower() for word in ("recommend", "best", "cheaper", "cheapest"))
    reply = chat("Which of the two is cheaper and does the other one fit within EGP 26,000?")["reply"]
    assert all(value in reply for value in ("HP Laptop 15-fd0531nia", "22,222", "15IRU8", "25,375", "within the budget"))
    assert not fake_llm.calls


def test_scoped_catalog_count_and_numeric_spec_use_verified_orderable_prices(monkeypatch):
    def laptop(index, name, cost, ram, **changes):
        return {"id": index, "name": name, "price_egp": cost, "ram_gb": ram, "category": "laptops",
                "price_url": f"https://retailer.example/offer/{index}", "stock_status": "in_stock",
                "price_status": "verified", **changes}

    records = [
        laptop(1, "Verified 16GB", 24_000, 16),
        laptop(2, "Verified 32GB at cap", 25_000, 32),
        laptop(3, "Insufficient RAM", 18_000, 8),
        laptop(4, "Unverified cheap offer", 19_000, 16, price_status="unverified"),
        laptop(5, "Sold out cheap offer", 20_000, 16, stock_status="out_of_stock"),
        laptop(6, "More expensive confirmed", 26_000, 32),
        laptop(7, "Cheap same RAM phone", 20_000, 16, category="phones"),
    ]
    monkeypatch.setattr(nodes, "find_products_by_ids", lambda ids: [p for p in records if p["id"] in ids])
    answer = nodes.understand_request({
        "user_message": "I want two laptops from those, up to EGP 25,000, with at least 16 GB RAM.",
        "preferences": {}, "product_ids": [record["id"] for record in records],
    })
    assert [source["product_id"] for source in answer["price_sources"]] == [1, 2]
    assert "EGP 24,000" in answer["reply"] and "EGP 25,000" in answer["reply"]
    assert all(record["name"] not in answer["reply"] for record in records[2:])
