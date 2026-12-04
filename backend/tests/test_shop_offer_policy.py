"""A verified listing is not proof that an item can be ordered."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app import commerce
from app.agent.agent import run_agent
from app.catalog_offer import is_orderable
from app.tools.compare import recommend_products
from app.tools.search import search_products


@pytest.fixture
def mixed_offers():
    rows = search_products("phones")
    names = [p["name"] for p in rows]
    assert len(rows) >= 7
    with commerce.transaction(write=True) as db:
        for i, product in enumerate(rows):
            db.execute(
                "UPDATE products SET stock_status = ?, price_status = ? WHERE id = ?",
                ("in_stock" if i >= len(rows) - 3 else "unknown", "verified", product["id"]),
            )
    try:
        yield rows, names
    finally:
        with commerce.transaction(write=True) as db:
            db.executemany(
                "UPDATE products SET stock_status = ?, price_status = ? WHERE id = ?",
                [(p["stock_status"], p["price_status"], p["id"]) for p in rows],
            )


@pytest.mark.parametrize("stock,status,price,expected", [
    ("in_stock", "verified", 100.25, True),
    ("in_stock", "unverified", 100, False),
    ("in_stock", None, 100, False),
    ("in_stock", "verified", 100.255, False),
    ("in_stock", "verified", None, False),
    ("unknown", "verified", 100, False),
    (None, "verified", 100, False),
    ("out_of_stock", "verified", 100, False),
])
def test_orderable_offer_requires_explicit_status_and_amount(stock, status, price, expected):
    assert is_orderable(dict(stock_status=stock, price_status=status, price_egp=price)) is expected


def test_budget_and_cheapest_filter_before_any_shortlist(mixed_offers, monkeypatch, fake_llm):
    rows, names = mixed_offers
    eligible_ids = {p["id"] for p in rows[-3:]}
    def shortlist(text, category, max_price, brands, top_n, candidates):
        assert set(candidates) == eligible_ids
        return candidates
    monkeypatch.setattr("app.tools.semantic.semantic_search", shortlist)
    max_price = rows[-1]["price_egp"]
    result = recommend_products("phones", max_price=max_price, needs_text="good phone")
    assert {p["id"] for p in result["products"]} == eligible_ids

    fake_llm.understanding = {"intent": "recommend", "category": "phones", "max_price": max_price}
    result = run_agent("stock-cheapest", "Show cheapest phones under EGP " + str(max_price))
    assert result["products"][0]["name"] == names[-3]
    assert names[-3] in result["reply"]
    assert names[0] not in result["reply"]
    result = run_agent("stock-compare", "Compare prices: " + names[0] + " and " + names[-3])
    assert [p["name"] for p in result["products"]] == [names[0], names[-3]]
    assert result["products"][0]["price_egp"] == rows[0]["price_egp"]
    assert names[0] in run_agent("stock-compare", "Which is cheapest?")["reply"]
    result = run_agent("stock-compare", "Which of these is cheapest to buy?")
    assert names[-3] in result["reply"] and names[0] not in result["reply"]


def test_cart_rejects_unknown_stock_and_refuses_checkout_after_stock_change(mixed_offers):
    rows, _ = mixed_offers
    missing = rows[0]["id"]
    eligible = rows[-1]["id"]
    shopper = "stock-policy-test"
    item = lambda pid: SimpleNamespace(product_id=pid, quantity=1)
    with pytest.raises(HTTPException) as error:
        commerce.add_cart_items(shopper, [item(eligible), item(missing)])
    assert error.value.status_code == 409
    assert commerce.get_cart(shopper)["items"] == []

    previous = commerce.add_cart_items(shopper, [item(eligible)])
    order = commerce.create_order(shopper, "stock-order-historical", previous["revision"])["order"]
    cart = commerce.add_cart_items(shopper, [item(eligible)])
    with commerce.transaction(write=True) as db:
        db.execute("UPDATE products SET stock_status = 'unknown' WHERE id = ?", (eligible,))
    assert commerce.get_order(shopper, order["id"]) == order
    current = commerce.get_cart(shopper)
    assert current["items"][0]["quantity"] == 1
    assert current["items"][0]["unit_price_egp"] is None
    assert not current["can_checkout"]
    with pytest.raises(HTTPException) as error:
        commerce.create_order(shopper, "stock-order-unavailable", cart["revision"])
    assert error.value.status_code == 409
    with pytest.raises(HTTPException) as error:
        commerce.set_cart_quantity(shopper, eligible, 2)
    assert error.value.status_code == 409
    assert commerce.set_cart_quantity(shopper, eligible, 0)["items"] == []



def test_semantic_index_filters_by_eligible_id_before_top_n(mixed_offers):
    from app.tools import semantic

    rows, _ = mixed_offers
    eligible_ids = [p["id"] for p in rows[-3:]]
    semantic.build_index()
    # Even for query text copied from an ineligible device, eligible IDs
    # reach Chroma's query filter and every available place gets filled.
    hits = semantic.semantic_search(rows[0]["name"], category="phones",
                                    top_n=3, eligible_ids=eligible_ids)
    assert set(hits) == set(eligible_ids)
