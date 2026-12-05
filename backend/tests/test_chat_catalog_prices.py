"""Regression tests for unverified prices and revision-aware chat caching."""
from decimal import Decimal

from app.agent.agent import answer_message, run_agent
from app.agent.memory import get_session, visible_answer
from app.agent.price_check import build_fallback_reply, find_unknown_prices
from app.cache import make_cache_key


def catalog(monkeypatch):
    names = ["Example Phone A", "Example Phone B", "Example Phone C", "Example Phone D"]
    rows = [
        {"id": i, "name": name, "brand": "Example", "category": "phones",
         "price_status": status, "stock_status": "in_stock", "price_egp": price, "last_updated": "2026-12-01"}
        for i, (name, status, price) in enumerate(zip(
            names, ["verified", "unverified", "verified", "verified"], [1950.25, 40, 10, 1950.25]
        ), 1)
    ]
    rows[2]["stock_status"] = "out_of_stock"
    monkeypatch.setattr("app.agent.nodes.search_products", lambda *args, **kwargs: rows)
    monkeypatch.setattr("app.agent.nodes.find_products_by_name", lambda name: [p for p in rows if p["name"] == name])
    monkeypatch.setattr("app.agent.nodes.find_products_by_ids", lambda ids: [p for pid in ids for p in rows if p["id"] == pid])
    return rows


def test_mixed_price_compare_preserves_names_order_and_known_ties(monkeypatch, fake_llm):
    rows = catalog(monkeypatch)
    order = [rows[i]["name"] for i in (2, 0, 1, 3)]
    result = run_agent("verified-price-compare", "Compare prices: " + ", ".join(order))
    assert result["reply"].splitlines() == [
        "Example Phone C — Price unavailable",
        "Example Phone A — EGP 1,950.25",
        "Example Phone B — Price unavailable",
        "Example Phone D — EGP 1,950.25",
    ]
    result = run_agent("verified-price-compare", "Which of them is cheapest?")
    assert result["reply"] == ("Among products with available data: Tied for lowest price: "
                               "Example Phone A, Example Phone D (EGP 1,950.25).")
    assert not fake_llm.calls


def test_unknown_single_price_and_all_unknown_followup_bypass_model(monkeypatch, fake_llm):
    rows = catalog(monkeypatch)
    rows[2]["price_egp"] = None
    result = run_agent("unverified-price-single", "How much is Example Phone B?")
    assert result["reply"] == "Example Phone B — Price unavailable"
    result = run_agent("unverified-price-followup", "Compare prices: Example Phone B, Example Phone C")
    assert "EGP" not in result["reply"]
    result = run_agent("unverified-price-followup", "Which is cheapest?")
    assert result["reply"] == "No price data is listed for these products."
    assert not fake_llm.calls


def test_restart_cache_namespace_preserves_prior_entries_and_tracks_new_revision(monkeypatch, clean_state, fake_llm):
    rows = catalog(monkeypatch)
    migration = ["old"]
    monkeypatch.setattr("app.cache.catalog_revision", lambda: migration[0])
    question = "Price of Example Phone A"
    first_key = make_cache_key(question)
    value, cached = answer_message("old-first", question)
    assert not cached and "1,950.25" in value["reply"]
    assert answer_message("old-second", question)[1]

    rows[0]["price_status"], rows[0]["price_egp"] = "unverified", None
    migration[0] = "new"
    assert make_cache_key(question) != first_key
    value, cached = answer_message("fresh", question)
    assert not cached and value["reply"] == "Example Phone A — Price unavailable"
    assert clean_state.get(first_key) is not None


def test_decimal_currency_matching_and_unavailable_fallback():
    assert find_unknown_prices("EGP 1,200.50 or ١٬٢٠٠٫٥٠ جنيه", {1200.50}) == []
    assert find_unknown_prices("It costs EGP 1,200.55.", {1200.50}) == [Decimal("1200.55")]
    assert "Price unavailable" in build_fallback_reply(
        [{"name": "Example", "price_egp": 120.55, "price_status": "unverified"}], None, None)


def test_cheapest_budget_search_uses_all_matching_verified_prices(monkeypatch, fake_llm):
    rows = catalog(monkeypatch)
    fake_llm.understanding = {'intent': 'recommend', 'category': 'phones', 'max_price': 2000.50}
    rows[3]['price_egp'] = 1999.50
    result = run_agent('catalog-extreme', 'Show cheapest phones under EGP 2,000.50')
    assert result['preferences']['max_price'] == 2000.50
    assert result['reply'] == 'Example Phone A has the lowest listed price: EGP 1,950.25.'
    assert [p['name'] for p in result['products']] == ['Example Phone A', 'Example Phone D']
    assert result['presentation'] == 'text'


def test_unrecognized_price_question_never_surfaces_ai_amount(monkeypatch, fake_llm):
    catalog(monkeypatch)
    fake_llm.understanding = {"intent": "other", "reply": "It costs EGP 999.50."}
    result = run_agent("unknown-model", "How much does Nonexistent Model cost?")
    assert "verified catalog price" in result["reply"]
    assert "999.50" not in result["reply"]


def test_price_sources_stay_relevant_and_are_saved_in_text_history(monkeypatch, fake_llm):
    rows = catalog(monkeypatch)
    for row in rows:
        row.update(price_url=f'https://store.example/{row["id"]}', price_store='Example Store',
                   price_checked_on='2026-12-01')
    rows[3]['price_egp'] = 2200
    session = 'verified-price-links'
    compared = run_agent(session, 'Compare prices: Example Phone B, Example Phone A, Example Phone D')
    sources = compared['price_sources']
    assert sources == [
        {'name': rows[i]['name'], 'url': rows[i]['price_url'], 'store': 'Example Store',
         'product_id': rows[i]['id'], 'offer_id': 'catalog', 'checked_on': '2026-12-01'} for i in (0, 3)
    ]
    assert sources[0]['url'] not in compared['reply']
    assert visible_answer(compared)['products'] == []
    cheapest = run_agent(session, 'Which is cheapest?')
    assert cheapest['price_sources'] == sources[:1]
    assert get_session(session)['turns'][-1]['answer']['price_sources'] == sources[:1]
    result = run_agent(session, 'What does Example Phone B cost?')
    assert not result['price_sources']
    assert not fake_llm.calls
