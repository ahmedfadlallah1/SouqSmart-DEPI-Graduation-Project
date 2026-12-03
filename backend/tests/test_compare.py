import pytest

from app.tools.compare import compare_products, find_best_positions, recommend_products
from app.tools.search import search_products


def test_best_positions_for_highest_value():
    assert find_best_positions([4000, 5500, 5000]) == [1]


def test_best_positions_for_lowest_price():
    assert find_best_positions([9000, 7000, 8000], higher_is_better=False) == [1]


def test_best_positions_when_all_equal_has_no_winner():
    assert find_best_positions([8, 8, 8]) == []


def test_best_positions_with_missing_values():
    assert find_best_positions([None, 5, 7]) == [2]


def test_comparison_has_a_row_for_price_and_each_spec():
    products = search_products(category="phones", max_price=15000)[:3]
    table = compare_products(products)
    labels = [row["label"] for row in table["rows"]]
    assert labels[0] == "Price (EGP)"
    assert "Battery (mAh)" in labels
    assert all(len(row["values"]) == 3 for row in table["rows"])


def test_comparison_needs_two_products():
    with pytest.raises(ValueError):
        compare_products(search_products(category="phones")[:1])


def test_comparison_rejects_mixed_categories():
    mixed = search_products(category="phones")[:1] + search_products(category="laptops")[:1]
    with pytest.raises(ValueError):
        compare_products(mixed)


def test_recommend_returns_three_products_within_budget():
    result = recommend_products("phones", max_price=15000)
    assert len(result["products"]) == 3
    assert all(product["price_egp"] <= 15000 for product in result["products"])
    assert result["message"] == ""


def test_recommend_filters_by_brand():
    result = recommend_products("phones", brands=["Samsung"])
    assert all(product["brand"] == "Samsung" for product in result["products"])


def test_recommend_explains_when_fewer_than_three_match():
    result = recommend_products("phones", max_price=7000)
    assert len(result["products"]) == 1
    assert "Only 1" in result["message"]
    assert result["comparison"] is None


def test_recommend_explains_when_nothing_matches():
    result = recommend_products("phones", max_price=1000)
    assert result["products"] == []
    assert result["message"] != ""


def test_recommended_prices_match_the_catalog_exactly():
    # "Zero incorrect price claims": every price we return must equal the database price.
    catalog_prices = {p["name"]: p["price_egp"] for p in search_products()}
    for category in ["phones", "laptops", "headphones"]:
        for product in recommend_products(category)["products"]:
            assert product["price_egp"] == catalog_prices[product["name"]]
