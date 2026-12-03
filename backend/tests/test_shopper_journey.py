from contextlib import closing

from app.agent.agent import answer_message, run_agent
from app.agent.memory import get_session, visible_answer
from app.database.connection import get_connection
from app.tools.compare import compare_products, recommend_products
from app.tools.search import search_products


TRIO = ["Infinix Note 40", "Xiaomi Redmi Note 14", "Xiaomi Redmi 14C"]



def test_focused_comparison_follows_current_turn_and_remembers_only_product_set(fake_llm):
    questions = [
        ("قارن أسعار Infinix Note 40 وXiaomi Redmi Note 14 وXiaomi Redmi 14C",
         "\n".join(f"{name} — {price} جنيه" for name, price in zip(TRIO, ("٩٬٥٠٠", "١١٬٥٠٠", "٦٬٠٠٠")))),
        ("مين أرخص واحد من التلاتة دول وسعره كام؟",
         "أرخص واحد هو Xiaomi Redmi 14C، وسعره ٦٬٠٠٠ جنيه حسب الكتالوج."),
        ("طيب مين فيهم عنده أكبر سعة بطارية؟",
         "Xiaomi Redmi Note 14 عنده أكبر بطارية بين التلاتة، بسعة ٥٬٥٠٠ mAh."),
        ("ومين فيهم بطاريته أصغر؟",
         "Infinix Note 40 عنده أصغر بطارية بين التلاتة، بسعة ٥٬٠٠٠ mAh."),
        ("مين أغلى واحد فيهم؟",
         "أغلى واحد هو Xiaomi Redmi Note 14، وسعره ١١٬٥٠٠ جنيه حسب الكتالوج."),
        ("مين عنده أعلى رام؟",
         "Infinix Note 40 وXiaomi Redmi Note 14 متعادلين في أعلى رام: ٨ جيجا رام لكل واحد."),
        ("أنهي واحد أوفر؟",
         "أرخص واحد هو Xiaomi Redmi 14C، وسعره ٦٬٠٠٠ جنيه حسب الكتالوج."),
        ("بطارية أنهي واحد أقل؟",
         "Infinix Note 40 عنده أصغر بطارية بين التلاتة، بسعة ٥٬٠٠٠ mAh."),
    ]
    for question, expected in questions:
        result = run_agent("returning", question)
        assert result["reply"] == expected
        answer = get_session("returning")["turns"][-1]["answer"]
        assert answer == visible_answer(result)
        assert answer["presentation"] == "text"
        assert answer["products"] == [] and answer["comparison"] is None
    assert not fake_llm.calls
    assert not get_session("other-user")["turns"]


def test_focused_comparison_from_cache_retains_product_order_and_context(fake_llm):
    query = "Compare prices for " + ", ".join(TRIO)
    answer_message("alice", query)
    initial, cached = answer_message("bob", query)
    assert cached
    assert [p["name"] for p in initial["products"]] == TRIO
    assert get_session("bob")["turns"][0]["answer"]["products"] == []
    result = run_agent("bob", "Which has the smallest battery?")
    assert result["reply"] == "Infinix Note 40 has the lowest listed battery spec: 5,000 mAh."
    assert not fake_llm.calls


def test_another_category_uses_catalog_and_keeps_all_ties(fake_llm):
    options = [p for p in search_products("headphones") if p["battery_hours"] is not None]
    products = options[:3]
    names = [p["name"] for p in products]
    initial = run_agent("other-category", "Compare prices: " + ", ".join(names))
    assert [p["name"] for p in initial["products"]] == names
    lo = min(p["battery_hours"] for p in products)
    answer = run_agent("other-category", "Which one has the shortest battery life?")
    assert f"{lo:g} hours" in answer["reply"]
    assert all((p["name"] in answer["reply"]) == (p["battery_hours"] == lo) for p in products)
    assert answer["presentation"] == "text"
    assert not fake_llm.calls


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
