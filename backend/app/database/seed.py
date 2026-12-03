import csv
from urllib.parse import urlparse
from datetime import datetime

from app.config import CATALOG_PATH, CATEGORIES
from app.database.connection import get_connection
from app.database.models import create_tables

# Columns that must have a value in every row.
REQUIRED_COLUMNS = [
    "name", "brand", "category", "description", "source", "last_updated",
]

# Columns that hold numbers.
WHOLE_NUMBER_COLUMNS = [
    "price_egp", "ram_gb", "storage_gb", "battery_mah", "camera_mp", "noise_cancelling",
]
DECIMAL_NUMBER_COLUMNS = ["battery_hours", "screen_inches"]


def convert_to_number(value, column, line_number, number_type):
    try:
        return number_type(value)
    except ValueError:
        raise ValueError(f"Line {line_number}: '{column}' must be a number, but got '{value}'")


def clean_row(row, line_number):
    """Check one CSV row and return it with empty cells as None and numbers converted."""
    cleaned = {}
    for column, value in row.items():
        value = (value or "").strip()
        cleaned[column] = value if value != "" else None

    for column in REQUIRED_COLUMNS:
        if cleaned.get(column) is None:
            raise ValueError(f"Line {line_number}: '{column}' is missing")

    if cleaned["category"] not in CATEGORIES:
        raise ValueError(f"Line {line_number}: unknown category '{cleaned['category']}'")

    for column in WHOLE_NUMBER_COLUMNS:
        if cleaned[column] is not None:
            cleaned[column] = convert_to_number(cleaned[column], column, line_number, int)

    for column in DECIMAL_NUMBER_COLUMNS:
        if cleaned[column] is not None:
            cleaned[column] = convert_to_number(cleaned[column], column, line_number, float)

    if cleaned["price_egp"] is not None and cleaned["price_egp"] <= 0:
        raise ValueError(f"Line {line_number}: price must be greater than 0")

    try:
        datetime.strptime(cleaned["last_updated"], "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Line {line_number}: last_updated must look like 2026-11-17")

    for col in ("spec_url", "price_url", "review_url", "verified_on"):
        cleaned.setdefault(col, None)
    for col in ("spec_url", "price_url", "review_url"):
        if cleaned[col]:
            url = urlparse(cleaned[col])
            if url.scheme != "https" or not url.hostname or url.username or not cleaned["verified_on"]:
                raise ValueError(f"Line {line_number}: {col} needs a source URL and verification date")
    if cleaned["verified_on"]:
        datetime.strptime(cleaned["verified_on"], "%Y-%m-%d")
    cleaned["review_excerpt"] = cleaned.get("review_excerpt") or ""
    return cleaned


def read_catalog_file():
    """Read catalog.csv and return a list of checked products (one dictionary each)."""
    products = []
    with open(CATALOG_PATH, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        # Line 1 is the header, so the first product is on line 2.
        for line_number, row in enumerate(reader, start=2):
            products.append(clean_row(row, line_number))
    return products


def insert_products(connection, products):
    # Remove the old products first, so running the seed again never creates duplicates.
    existing = {r["name"] for r in connection.execute("SELECT name FROM products")}
    removed = existing - {p["name"] for p in products}
    connection.executemany("DELETE FROM products WHERE name=?", [(name,) for name in removed])

    sql = """
        INSERT INTO products (
            name, brand, category, price_egp, ram_gb, storage_gb, battery_mah,
            battery_hours, camera_mp, screen_inches, processor, noise_cancelling,
            description, review_excerpt, source, last_updated, spec_url, price_url, review_url, verified_on
        ) VALUES (
            :name, :brand, :category, :price_egp, :ram_gb, :storage_gb, :battery_mah,
            :battery_hours, :camera_mp, :screen_inches, :processor, :noise_cancelling,
            :description, :review_excerpt, :source, :last_updated, :spec_url, :price_url, :review_url, :verified_on
        ) ON CONFLICT(name) DO UPDATE SET
            brand=excluded.brand, category=excluded.category, price_egp=excluded.price_egp,
            ram_gb=excluded.ram_gb, storage_gb=excluded.storage_gb, battery_mah=excluded.battery_mah,
            battery_hours=excluded.battery_hours, camera_mp=excluded.camera_mp,
            screen_inches=excluded.screen_inches, processor=excluded.processor,
            noise_cancelling=excluded.noise_cancelling, description=excluded.description,
            review_excerpt=excluded.review_excerpt, source=excluded.source, last_updated=excluded.last_updated,
            spec_url=excluded.spec_url, price_url=excluded.price_url, review_url=excluded.review_url,
            verified_on=excluded.verified_on
    """
    for product in products:
        connection.execute(sql, product)
    connection.commit()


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
