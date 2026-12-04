"""Validation and additive migration tests for independently checked evidence."""
import sqlite3

import pytest

from app.database.models import CREATE_PRODUCTS_TABLE, PRODUCT_EVIDENCE_COLUMNS, create_tables
from app.database.seed import clean_row, insert_products
from tests.test_catalog import make_valid_row


def check(**fields):
    return clean_row({**make_valid_row(), **fields}, line_number=2)


def test_exact_currency_source_dates_and_legacy_compatibility():
    row = check(
        spec_status="verified", spec_url="https://example.test/manufacturer", spec_checked_on="2026-12-02",
        spec_variant="EXACT-123", price_status="verified", price_url="https://example.test/retailer",
        price_checked_on="2026-12-03", price_store="Example store", price_egp="4999.95",
        review_status="verified", review_url="https://example.test/editorial", review_checked_on="2026-12-01",
    )
    assert row["price_egp"] == 4999.95 and type(row["price_egp"]) is float
    assert row["verified_on"] is None
    assert row["spec_checked_on"] != row["price_checked_on"] != row["review_checked_on"]
    assert type(check(price_egp="4999.00")["price_egp"]) is int
    assert check(spec_url="https://example.test/legacy", verified_on="2026-12-01")["spec_status"] is None


@pytest.mark.parametrize("fields", [
    {"spec_status": "fake"},
    {"spec_status": "verified", "spec_url": "https://example.test/spec", "verified_on": "2026-12-03"},
    {"spec_status": "family_only", "spec_checked_on": "2026-12-03"},
    {"review_status": "verified", "review_url": "https://example.test/only", "review_checked_on": "2026-12-02", "review_excerpt": ""},
    {"review_status": "verified", "review_url": "http://example.test/review", "review_checked_on": "2026-12-01"},
    {"price_status": "unverified"},
    {"price_status": "out_of_stock"},
    {"price_status": "out_of_stock", "price_egp": "", "price_url": "https://example.test/missing-date"},
    {"price_status": "verified", "price_url": "https://example.test/store", "price_checked_on": "2026-12-03"},
    {"price_status": "verified", "price_url": "https://example.test/store", "price_checked_on": "2026-12-03", "price_store": "Retailer", "price_egp": ""},
    {"price_status": "verified", "price_url": "https://example.test/store", "price_checked_on": "2026-02-30", "price_store": "Retailer"},
    {"price_egp": "999.995"},
    {"price_egp": "NaN"},
    {"price_egp": "0.00"},
])
def test_rejects_misleading_or_malformed_evidence(fields):
    with pytest.raises(ValueError, match="Line 2"):
        check(**fields)


def test_unavailable_price_preserves_evidence_without_a_numeric_quote():
    assert check(price_status="unverified", price_egp="", price_note="No exact model confirmed")["price_egp"] is None
    stock = check(price_status="out_of_stock", price_egp="", price_store="Example store",
                  price_url="https://example.test/out-of-stock", price_checked_on="2026-12-03")
    assert stock["price_status"] == "out_of_stock"
    assert stock["price_egp"] is None
    assert stock["price_checked_on"] == "2026-12-03"


def test_additive_migration_and_seed_keep_ids_and_unsupplied_rows():
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.execute(CREATE_PRODUCTS_TABLE)
        db.execute(
            "INSERT INTO products (id, name, brand, category, price_egp, description, review_excerpt, source, last_updated) "
            "VALUES (12, 'Already stored', 'Brand', 'phones', 100, 'Test product', '', 'test', '2026-12-02')"
        )
        create_tables(db)
        create_tables(db)
        fields = {col["name"] for col in db.execute("PRAGMA table_info(products)")}
        assert set(PRODUCT_EVIDENCE_COLUMNS).issubset(fields)

        insert_products(db, [check(name="New product")])
        old = db.execute("SELECT * FROM products WHERE id = 12").fetchone()
        assert old["name"] == "Already stored" and old["price_egp"] == 100
        insert_products(db, [check(name="Already stored", price_egp="100.05")])
        changed = db.execute("SELECT * FROM products WHERE id = 12").fetchone()
        assert changed["price_egp"] == 100.05
        assert db.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 2


def test_price_and_stock_are_independent_but_sold_out_offers_do_not_count_in_totals():
    from app.agent.price_check import catalog_price
    from app.catalog_offer import orderable_cents

    offer = dict(price_status="verified", price_egp="4824", price_store="Example Store",
                 price_url="https://example.test/q30", price_checked_on="2026-12-04")
    out = check(**offer, stock_status="out_of_stock")
    assert out["price_egp"] == 4824 and out["stock_status"] == "out_of_stock"
    assert catalog_price(out) is None and orderable_cents(out) is None

    live = check(**offer, stock_status="in_stock")
    assert catalog_price(live) == 4824 and orderable_cents(live) == 482400
    unknown = check(price_status="unverified", price_egp="", stock_status="unknown")
    assert catalog_price(unknown) is None and orderable_cents(unknown) is None
    with pytest.raises(ValueError, match="confirmed stock status"):
        check(price_status="unverified", price_egp="", stock_status="out_of_stock")
