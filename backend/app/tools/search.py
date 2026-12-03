from app.config import CATEGORIES
from app.database.connection import get_connection


def run_query(sql, values):
    """Run a SELECT query and return the rows as a list of normal dictionaries."""
    connection = get_connection()
    try:
        rows = connection.execute(sql, values).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in rows]


def search_products(category=None, max_price=None, min_price=None, brands=None):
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
        conditions.append("price_egp >= ?")
        values.append(min_price)

    if brands:
        # One "?" for each brand, for example: LOWER(brand) IN (?, ?)
        # Only the question marks are built into the text.
        question_marks = ", ".join("?" for _ in brands)
        conditions.append(f"LOWER(brand) IN ({question_marks})")
        values.extend(brand.strip().lower() for brand in brands)

    sql = "SELECT * FROM products"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY price_egp"

    return run_query(sql, values)


def find_products_by_name(text):
    """Find products whose name contains the text, for example 'iphone 15'."""
    text = text.strip().lower()
    if text == "":
        raise ValueError("Product name must not be empty")
    return run_query(
        "SELECT * FROM products WHERE LOWER(name) LIKE ? ORDER BY price_egp",
        [f"%{text}%"],
    )
