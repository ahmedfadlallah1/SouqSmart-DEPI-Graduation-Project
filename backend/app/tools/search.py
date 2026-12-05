import hashlib
import json

from app.catalog_offer import is_orderable
from app.config import CATEGORIES
from app.offer_audit import checks_stamp, load_checks, public_product
from app.database.connection import get_connection


def run_query(sql, values):
    """Run a SELECT query and return the rows as a list of normal dictionaries."""
    connection = get_connection()
    try:
        rows = connection.execute(sql, values).fetchall()
        checks = load_checks(connection)
    finally:
        connection.close()
    products = [public_product(dict(row), checks) for row in rows]
    return sorted(products, key=lambda p: (p["price_egp"] is None, p["price_egp"] or 0, p["id"]))


def search_products(category=None, max_price=None, min_price=None, brands=None, required=None, *, orderable_only=False):
    """Return the products that match ALL the given filters, cheapest first.
    A filter left as None is ignored."""
    conditions = []
    values = []

    if category is not None:
        category = category.strip().lower()
        if category not in CATEGORIES:
            raise ValueError(f"Unknown category '{category}'. Choose one of: {CATEGORIES}")
        conditions.append("category = ?")
        values.append(category)

    if max_price is not None:
        if max_price <= 0:
            raise ValueError("max_price must be greater than 0")
        conditions.append("price_egp <= ?")
        values.append(max_price)

    if min_price is not None:
        if min_price <= 0 or (max_price and min_price > max_price):
            raise ValueError('Invalid minimum price or price range')
        conditions.append("price_egp >= ?")
        values.append(min_price)

    if brands:
        # One "?" for each brand, for example: LOWER(brand) IN (?, ?)
        # Only the question marks are built into the text.
        question_marks = ", ".join("?" for _ in brands)
        conditions.append(f"LOWER(brand) IN ({question_marks})")
        values.extend(brand.strip().lower() for brand in brands)

    if required:
        if set(required) - {'noise_cancelling'}:
            raise ValueError('Unsupported required feature')
        conditions.append('noise_cancelling = 1')

    sql = "SELECT * FROM products"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY price_egp IS NULL, price_egp, id"

    matches = run_query(sql, values)
    if max_price is not None or min_price is not None:
        matches = [p for p in matches if p["price_egp"] is not None]
    return [product for product in matches if is_orderable(product)] if orderable_only else matches


def find_products_by_name(text):
    """Find products whose name contains the text, for example 'iphone 15'."""
    text = text.strip().lower()
    if text == "":
        raise ValueError("Product name must not be empty")
    return run_query(
        "SELECT * FROM products WHERE INSTR(LOWER(name), ?) > 0 ORDER BY price_egp IS NULL, price_egp, id",
        [text],
    )


def find_products_by_ids(ids):
    if not ids:
        return []
    rows = run_query("SELECT * FROM products WHERE id IN (" + ", ".join("?" for _ in ids) + ")", ids)
    found = {p["id"]: p for p in rows}
    return [found[pid] for pid in ids if pid in found]


def catalog_revision():
    raw = json.dumps([search_products(), checks_stamp()], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:20]
