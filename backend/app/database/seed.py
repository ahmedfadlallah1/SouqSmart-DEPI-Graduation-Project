import csv
import re
from datetime import date
from decimal import Decimal
from urllib.parse import urlparse

from app.config import CATALOG_PATH, CATEGORIES
from app.database.connection import get_connection
from app.database.models import PRODUCT_EVIDENCE_COLUMNS, create_tables

REQUIRED_COLUMNS = ("name", "brand", "category", "description", "source", "last_updated")
WHOLE_NUMBER_COLUMNS = ("ram_gb", "storage_gb", "battery_mah", "camera_mp", "noise_cancelling")
DECIMAL_NUMBER_COLUMNS = ("battery_hours", "screen_inches")
EVIDENCE_STATUSES = {
    "spec": {"verified", "family_only", "unverified"},
    "price": {"verified", "out_of_stock", "unverified"},
    "review": {"verified", "unverified"},
}
PRODUCT_COLUMNS = (
    "name", "brand", "category", "price_egp", "ram_gb", "storage_gb", "battery_mah",
    "battery_hours", "camera_mp", "screen_inches", "processor", "noise_cancelling",
    "description", "review_excerpt", "source", "last_updated", "spec_url", "price_url",
    "review_url", "verified_on", *PRODUCT_EVIDENCE_COLUMNS,
)


def convert_to_number(value, column, line_number, number_type):
    try:
        return number_type(value)
    except ValueError as error:
        raise ValueError(f"Line {line_number}: '{column}' must be a number, but got '{value}'") from error


def _parse_price(value, line_number):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", value):
        raise ValueError(f"Line {line_number}: 'price_egp' needs a positive amount with at most two decimals")
    amount = Decimal(value)
    if amount <= 0 or amount * 100 > 2**53 - 1:
        raise ValueError(f"Line {line_number}: price must be greater than 0 and fit the supported EGP range")
    return int(amount) if amount == amount.to_integral_value() else float(amount)


def _check_date(value, field, line_number):
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError
        date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"Line {line_number}: '{field}' must be a valid YYYY-MM-DD date") from error


def _check_source_url(value, field, line_number):
    try:
        url = urlparse(value)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.password is not None or any(char.isspace() for char in value)):
            raise ValueError
        # Accessing .port rejects malformed explicit ports.
        url.port
    except ValueError as error:
        raise ValueError(f"Line {line_number}: '{field}' must be an HTTPS source URL") from error


def _check_evidence(product, line_number):
    if product["verified_on"]:
        _check_date(product["verified_on"], "verified_on", line_number)
    for kind, allowed in EVIDENCE_STATUSES.items():
        status_key, url_key, date_key = f"{kind}_status", f"{kind}_url", f"{kind}_checked_on"
        status, url, checked = product[status_key], product[url_key], product[date_key]
        if status is not None and status not in allowed:
            raise ValueError(f"Line {line_number}: unknown {status_key} '{status}'")
        if url:
            _check_source_url(url, url_key, line_number)
        if checked:
            _check_date(checked, date_key, line_number)
        # Old sample rows may still use the single legacy date. New states
        # cannot accidentally earn verification from another source's date.
        if status is not None or checked is not None:
            if bool(url) != bool(checked):
                raise ValueError(f"Line {line_number}: '{url_key}' and '{date_key}' must be supplied together")
            if status == "verified" and not url:
                raise ValueError(f"Line {line_number}: verified {kind} needs '{url_key}' and '{date_key}'")
        elif url and not product["verified_on"]:
            raise ValueError(f"Line {line_number}: {url_key} needs a source URL and verification date")

    stock = product["stock_status"]
    if stock not in (None, "in_stock", "out_of_stock", "unknown"):
        raise ValueError(f"Line {line_number}: unknown stock_status '{stock}'")
    if stock in ("in_stock", "out_of_stock") and not all(product[k] for k in ("price_store", "price_url", "price_checked_on")):
        raise ValueError(f"Line {line_number}: a confirmed stock status needs a seller, source URL and check date")
    if product["price_status"] == "verified":
        if product["price_egp"] is None or not product["price_store"]:
            raise ValueError(f"Line {line_number}: a verified price needs an amount and store")
    elif product["price_status"] in {"out_of_stock", "unverified"} and product["price_egp"] is not None:
        raise ValueError(f"Line {line_number}: unverified or out-of-stock prices must not have an amount")

    if product["review_status"] == "verified" and not product["review_excerpt"]:
        raise ValueError(f"Line {line_number}: a verified review needs a review excerpt")


def clean_row(row, line_number):
    """Check one CSV row and return it with empty cells as None and numbers converted."""
    if None in row:
        raise ValueError(f"Line {line_number}: unexpected extra CSV fields; quote values containing commas")
    cleaned = {column: (row.get(column) or "").strip() or None for column in PRODUCT_COLUMNS}
    for column in REQUIRED_COLUMNS:
        if cleaned[column] is None:
            raise ValueError(f"Line {line_number}: '{column}' is missing")
    if cleaned["category"] not in CATEGORIES:
        raise ValueError(f"Line {line_number}: unknown category '{cleaned['category']}'")
    for column in WHOLE_NUMBER_COLUMNS:
        if cleaned[column] is not None:
            cleaned[column] = convert_to_number(cleaned[column], column, line_number, int)
    for column in DECIMAL_NUMBER_COLUMNS:
        if cleaned[column] is not None:
            cleaned[column] = convert_to_number(cleaned[column], column, line_number, float)
    if cleaned["price_egp"] is not None:
        cleaned["price_egp"] = _parse_price(cleaned["price_egp"], line_number)
    _check_date(cleaned["last_updated"], "last_updated", line_number)
    cleaned["review_excerpt"] = cleaned["review_excerpt"] or ""
    _check_evidence(cleaned, line_number)
    return cleaned


def read_catalog_file(path=None):
    """Read a complete validated CSV snapshot before applying any data changes."""
    products = []
    seen = set()
    with open(path if path is not None else CATALOG_PATH, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames or []
        if not set(REQUIRED_COLUMNS).issubset(fields) or len(fields) != len(set(fields)):
            raise ValueError("Catalog CSV is missing required columns or contains duplicate columns")
        for line_number, row in enumerate(reader, start=2):
            product = clean_row(row, line_number)
            if product["name"] in seen:
                raise ValueError(f"Line {line_number}: duplicate product '{product['name']}'")
            seen.add(product["name"])
            products.append(product)
    if not products:
        raise ValueError("Catalog CSV has no products")
    return products


def insert_products(connection, products):
    # Name-based upserts keep IDs referenced by artwork, wishlists, carts and
    # histories. Do not implicitly delete a product omitted from a new CSV.
    fields = ", ".join(PRODUCT_COLUMNS)
    parameters = ", ".join(":" + field for field in PRODUCT_COLUMNS)
    updates = ", ".join(field + "=excluded." + field for field in PRODUCT_COLUMNS if field != "name")
    # Explicit CSV refresh replaces evidence; don't carry forward a feed provenance badge.
    updates += ", price_feed_updated_at=NULL"
    with connection:
        connection.executemany(
            f"INSERT INTO products ({fields}) VALUES ({parameters}) "
            f"ON CONFLICT(name) DO UPDATE SET {updates}",
            products,
        )


def print_summary(connection):
    rows = connection.execute(
        """
        SELECT category, COUNT(*) AS total, MIN(price_egp) AS cheapest, MAX(price_egp) AS most_expensive
        FROM products
        GROUP BY category
        """
    ).fetchall()

    print("Catalog loaded:")
    for row in rows:
        span = (f"EGP {row['cheapest']:,} - {row['most_expensive']:,}"
                if row["cheapest"] is not None else "no prices available")
        print(f"  {row['category']:<11} {row['total']:>2} products   {span}")


def seed_database():
    try:
        products = read_catalog_file()
    except (ValueError, FileNotFoundError) as error:
        raise SystemExit(f"Could not load the catalog: {error}")

    connection = get_connection()
    try:
        create_tables(connection)
        insert_products(connection, products)
        print_summary(connection)
    finally:
        connection.close()


if __name__ == "__main__":
    seed_database()
