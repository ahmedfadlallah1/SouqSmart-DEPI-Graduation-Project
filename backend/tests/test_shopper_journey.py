from contextlib import closing

from app.agent.agent import answer_message, run_agent
from app.agent.memory import get_session
from app.database.connection import get_connection
from app.tools.compare import compare_products, recommend_products
from app.tools.search import search_products


TRIO = ["Infinix Note 40", "Xiaomi Redmi Note 14", "Xiaomi Redmi 14C"]


def test_comparison_and_arabic_cheapest_survive_storage(fake_llm):
    fake_llm.understanding = {"intent": "compare", "product_names": TRIO}
    first = run_agent("returning", "قارن أسعار " + " و ".join(TRIO))
    assert set(first["comparison"]["product_names"]) == set(TRIO)
    # A fresh read from a separate SQLite connection sees the saved display data.
    assert get_session("returning")["turns"][0]["answer"] == first
    calls = len(fake_llm.calls)
    second = run_agent("returning", "مين أرخص واحد من التلاتة دول؟")
    assert len(fake_llm.calls) == calls
    assert "Xiaomi Redmi 14C" in second["reply"].splitlines()[0]
    assert "6,000 جنيه" in second["reply"].splitlines()[0]
    assert set(second["comparison"]["product_names"]) == set(TRIO)
    assert not get_session("other-user")["turns"]
    short_follow_up = run_agent("returning", "مين الأرخص؟")
    assert short_follow_up["products"][0]["name"] == "Xiaomi Redmi 14C"
    assert len(fake_llm.calls) == calls


def test_mandatory_feature_and_inclusive_range():
    result = recommend_products("headphones", min_price=300, max_price=12000,
                                required=["noise_cancelling"], top_n=40)
    assert result["products"]
    assert all(300 <= p["price_egp"] <= 12000 and p["noise_cancelling"] == 1 for p in result["products"])


def test_ambiguous_name_asks_and_partial_results_name_missing(fake_llm):
    fake_llm.understanding = {"intent": "compare", "product_names": ["Redmi", TRIO[0]]}
    response = run_agent("ambiguous", "Compare Redmi and Infinix")
    assert "Which model" in response["reply"]
    fake_llm.understanding["product_names"] = [*TRIO[:2], "Nokia 3310"]
    response = run_agent("partial", "Compare the three devices")
    assert "Nokia 3310" in response["reply"]
    assert response["comparison"]


def test_unknown_price_and_feature_keep_distinct_states():
    products = search_products("headphones")[:2]
    products[0].update(price_egp=None, noise_cancelling=None)
    products[1]["noise_cancelling"] = 0
    table = compare_products(products)
    assert table["rows"][0]["values"][0] is None
    assert next(row for row in table["rows"] if row["label"] == "Noise cancelling")["values"] == [None, "No"]


def test_catalog_change_invalidates_an_old_cache_entry(fake_llm):
    fake_llm.understanding = {"intent": "compare", "product_names": TRIO}
    query = "Compare prices: " + ", ".join(TRIO)
    _, cached = answer_message("before", query)
    assert not cached
    old = search_products("phones")[0]
    with closing(get_connection()) as db:
        try:
            db.execute("UPDATE products SET price_egp=price_egp+1 WHERE id=?", (old["id"],))
            db.commit()
            _, cached = answer_message("after", query)
            assert not cached
        finally:
            db.execute("UPDATE products SET price_egp=? WHERE id=?", (old["price_egp"], old["id"]))
            db.commit()
