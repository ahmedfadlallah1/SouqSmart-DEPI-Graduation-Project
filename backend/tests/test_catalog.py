import pytest

from app.database.seed import clean_row, read_catalog_file


def make_valid_row():
    """A small valid row that the tests below can break on purpose."""
    return {
        "name": "Test Phone", "brand": "Test", "category": "phones", "price_egp": "5000",
        "ram_gb": "4", "storage_gb": "", "description": "A test phone.",
        "review_excerpt": "Works fine.", "source": "test", "last_updated": "2026-11-17",
        "battery_hours": "", "screen_inches": "6.5", "battery_mah": "", "camera_mp": "",
        "noise_cancelling": "",
    }


# ---- Tests for the real catalog file ----

def test_catalog_has_between_30_and_50_products():
    products = read_catalog_file()
    assert 30 <= len(products) <= 50


def test_every_category_has_at_least_three_products():
    products = read_catalog_file()
    for category in ["phones", "laptops", "headphones"]:
        count = len([p for p in products if p["category"] == category])
        assert count >= 3, f"{category} has only {count} products"


def test_product_names_are_unique():
    names = [p["name"] for p in read_catalog_file()]
    assert len(names) == len(set(names))


def test_example_query_has_enough_phones_under_15000():
    # The project example: "a phone under EGP 15,000" must find at least 3 phones.
    phones = [p for p in read_catalog_file() if p["category"] == "phones" and p["price_egp"] <= 15000]
    assert len(phones) >= 3


# ---- Tests for the row checking ----

def test_valid_row_is_accepted():
    cleaned = clean_row(make_valid_row(), line_number=2)
    assert cleaned["price_egp"] == 5000
    assert cleaned["storage_gb"] is None


def test_missing_price_is_rejected():
    row = make_valid_row()
    row["price_egp"] = ""
    with pytest.raises(ValueError):
        clean_row(row, line_number=2)


def test_unknown_category_is_rejected():
    row = make_valid_row()
    row["category"] = "toasters"
    with pytest.raises(ValueError):
        clean_row(row, line_number=2)


def test_price_that_is_not_a_number_is_rejected():
    row = make_valid_row()
    row["price_egp"] = "cheap"
    with pytest.raises(ValueError):
        clean_row(row, line_number=2)
