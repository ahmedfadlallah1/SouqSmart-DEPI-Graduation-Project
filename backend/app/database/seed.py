import csv
from datetime import datetime

from app.config import CATALOG_PATH, CATEGORIES
from app.database.connection import get_connection
from app.database.models import create_tables

# Columns that must have a value in every row.
REQUIRED_COLUMNS = [
    "name", "brand", "category", "price_egp",
    "description", "review_excerpt", "source", "last_updated",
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

    if cleaned["price_egp"] <= 0:
        raise ValueError(f"Line {line_number}: price must be greater than 0")

    try:
        datetime.strptime(cleaned["last_updated"], "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Line {line_number}: last_updated must look like 2026-11-17")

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
    connection.execute("DELETE FROM products")

    sql = """
        INSERT INTO products (
            name, brand, category, price_egp, ram_gb, storage_gb, battery_mah,
            battery_hours, camera_mp, screen_inches, processor, noise_cancelling,
            description, review_excerpt, source, last_updated
        ) VALUES (
            :name, :brand, :category, :price_egp, :ram_gb, :storage_gb, :battery_mah,
            :battery_hours, :camera_mp, :screen_inches, :processor, :noise_cancelling,
            :description, :review_excerpt, :source, :last_updated
        )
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
        print(f"  {row['category']:<11} {row['total']:>2} products   "
              f"EGP {row['cheapest']:,} - {row['most_expensive']:,}")


def seed_database():
    try:
        products = read_catalog_file()
    except (ValueError, FileNotFoundError) as error:
        print(f"Could not load the catalog: {error}")
        return

    connection = get_connection()
    try:
        create_tables(connection)
        insert_products(connection, products)
        print_summary(connection)
    finally:
        connection.close()


if __name__ == "__main__":
    seed_database()
