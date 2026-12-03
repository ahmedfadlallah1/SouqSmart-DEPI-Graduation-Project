import pytest

from app.tools.search import find_products_by_name, search_products


def test_filter_by_category():
    products = search_products(category="laptops")
    assert len(products) > 0
    assert all(product["category"] == "laptops" for product in products)


def test_filter_by_max_price():
    products = search_products(category="phones", max_price=15000)
    assert len(products) > 0
    assert all(product["price_egp"] <= 15000 for product in products)


def test_filter_by_brand_ignores_capital_letters():
    products = search_products(category="phones", brands=["SAMSUNG"])
    assert len(products) > 0
    assert all(product["brand"] == "Samsung" for product in products)


def test_filter_by_several_brands():
    products = search_products(category="phones", brands=["samsung", "xiaomi"])
    brands = {product["brand"] for product in products}
    assert brands == {"Samsung", "Xiaomi"}


def test_results_are_sorted_cheapest_first():
    prices = [product["price_egp"] for product in search_products(category="headphones")]
    assert prices == sorted(prices)


def test_no_match_returns_empty_list():
    assert search_products(category="phones", max_price=1000) == []


def test_unknown_category_is_rejected():
    with pytest.raises(ValueError):
        search_products(category="toasters")


def test_max_price_must_be_positive():
    with pytest.raises(ValueError):
        search_products(category="phones", max_price=0)


def test_find_product_by_name():
    products = find_products_by_name("iphone 15")
    assert [product["name"] for product in products] == ["Apple iPhone 15"]


def test_empty_name_is_rejected():
    with pytest.raises(ValueError):
        find_products_by_name("   ")
