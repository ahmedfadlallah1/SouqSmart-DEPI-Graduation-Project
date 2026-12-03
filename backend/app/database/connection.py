import sqlite3

from app.config import DATABASE_PATH


def get_connection():
    """Open the SQLite database file. The caller should close it when done."""
    connection = sqlite3.connect(DATABASE_PATH)

    # With Row, we can read a column by name: row["price_egp"] instead of row[3].
    connection.row_factory = sqlite3.Row
    return connection
