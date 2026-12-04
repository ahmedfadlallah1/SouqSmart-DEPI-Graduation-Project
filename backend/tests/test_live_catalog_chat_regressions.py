"""Replay live-demo chat regressions against an isolated catalog and the real chat API."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth import create_session_token
from app.database.seed import seed_database
from app.main import app


@pytest.fixture
def chat(monkeypatch, tmp_path):
    monkeypatch.setattr("app.database.connection.DATABASE_PATH", tmp_path / "demo-test.db")
    catalog = Path(__file__).resolve().parents[1] / "data" / "catalog.csv"
    monkeypatch.setattr("app.database.seed.CATALOG_PATH", catalog)
    seed_database()
    user = {"sub": "catalog-regression", "email": "test@example.com", "name": "Test", "picture": None}
    headers = {"Cookie": f"souqsmart_session={create_session_token(user)}"}
    client = TestClient(app, headers=headers)

    def ask(question):
        response = client.post("/api/v1/chat", json={"session_id": "catalog-facts-test", "message": question})
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["presentation"] == "text"
        assert result["products"] == [] and result["comparison"] is None
        return result["reply"]

    return ask


def test_dual_question_price_and_verification_preserves_full_comparison(chat, fake_llm):
    reply = chat("قارن أسعار Samsung Galaxy A16 وSamsung Galaxy A17 4G وXiaomi Redmi Note 14.")
    assert all(value in reply for value in ("١١٬٠٤٩", "١٤٬٩٩٩", "Xiaomi Redmi Note 14"))
    reply = chat("مين أرخص واحد من اللي سعره معروف؟ وهل سعر Redmi Note 14 موثّق؟")
    assert "Samsung Galaxy A16" in reply and "١١٬٠٤٩" in reply
    assert "Xiaomi Redmi Note 14" in reply and "السعر غير مؤكّد" in reply
    assert "Samsung Galaxy A16" in chat("طيب مين أرخص واحد فيهم؟")
    assert not fake_llm.calls


def test_two_requested_fields_and_followups_are_separate(chat, fake_llm):
    reply = chat("Compare the RAM and catalog prices of Lenovo IdeaPad Slim 3 15IRU8, "
                 "Lenovo IdeaPad Slim 3 15IRH10, and HP Laptop 15-fd0531nia.")
    assert all(value in reply for value in ("25,375", "45,555", "22,222", "8 GB", "16 GB", "4 GB"))
    reply = chat("Which of those has the most RAM?")
    assert "15IRH10" in reply and "16 GB" in reply and "EGP" not in reply
    assert "22,222" in chat("Which one is cheapest among the same three?")
    assert not fake_llm.calls


def test_arabic_price_and_playback_time(chat, fake_llm):
    reply = chat("قارن سعر ومدة بطارية Anker Soundcore Q30 وAnker Soundcore Space One وJBL Tune 770NC.")
    assert all(value in reply for value in ("٤٬٨٢٤", "٤٬٨٧٥", "٦٬١٩٩", "٤٠ ساعة", "٤٤ ساعة"))
    reply = chat("مين فيهم أطول بطارية؟")
    assert "JBL Tune 770NC" in reply and "٤٤ ساعة" in reply and "جنيه" not in reply
    reply = chat("طيب أنهي واحد أوفر؟")
    assert "Anker Soundcore Q30" in reply and "٤٬٨٢٤" in reply and "ساعة" not in reply
    assert not fake_llm.calls


def test_english_battery_hours_and_difference(chat, fake_llm):
    reply = chat("What are the catalog battery hours for Sony WH-1000XM5 and Sony WF-1000XM5?")
    assert reply.splitlines() == ["Sony WH-1000XM5 — 30 hours", "Sony WF-1000XM5 — 8 hours"]
    reply = chat("Which of the two lasts longer and by how many hours?")
    assert "Sony WH-1000XM5" in reply and "22 hours" in reply and "EGP" not in reply
    assert not fake_llm.calls


def test_bundle_budget_uses_catalog_across_categories(chat, fake_llm):
    reply = chat("لو هشتري Samsung Galaxy A16 وAnker Soundcore R50i، كام سعر كل واحد وإجمالي الاتنين؟")
    assert all(value in reply for value in ("١١٬٠٤٩", "١٬٠٥٥", "١٢٬١٠٤"))
    reply = chat("لو معايا ١٢ ألف جنيه، يكفوا للاتنين ولا ناقصني كام؟")
    assert "١٢٬١٠٤" in reply and "ناقصك ١٠٤ جنيه" in reply
    assert not fake_llm.calls


def test_bundle_does_not_treat_unknown_price_as_zero(chat, fake_llm):
    reply = chat("What's the total cost for Samsung Galaxy A16 and Xiaomi Redmi Note 14?")
    assert "can't calculate the total" in reply and "Xiaomi Redmi Note 14" in reply
    assert "Total: EGP" not in reply
    assert not fake_llm.calls


def test_price_and_stock_are_answered_independently(chat, fake_llm):
    reply = chat("Okay, how much is the Samsung Galaxy A16 instead, and is it listed in stock?")
    assert "EGP 11,049" in reply and "Listed in stock" in reply
    reply = chat("Is Sony WH-1000XM5 in stock?")
    assert "Stock not confirmed" in reply and "EGP" not in reply
    assert not fake_llm.calls


def test_cheapest_with_its_price_does_not_repeat_comparison(chat, fake_llm):
    chat("قارن أسعار Samsung Galaxy A16 وSamsung Galaxy A17 4G وXiaomi Redmi Note 14.")
    reply = chat("مين أرخص واحد من التلاتة دول وسعره كام؟")
    assert "Samsung Galaxy A16" in reply and "١١٬٠٤٩" in reply
    assert "Samsung Galaxy A17" not in reply and "Xiaomi Redmi Note 14" not in reply
    assert not fake_llm.calls
