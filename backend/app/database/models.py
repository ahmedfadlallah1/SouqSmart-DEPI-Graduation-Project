CREATE_PRODUCTS_TABLE = """
CREATE TABLE IF NOT EXISTS products (
    id               INTEGER PRIMARY KEY,
    name             TEXT NOT NULL UNIQUE,
    brand            TEXT NOT NULL,
    category         TEXT NOT NULL,
    price_egp        INTEGER NOT NULL CHECK (price_egp > 0),
    ram_gb           INTEGER,
    storage_gb       INTEGER,
    battery_mah      INTEGER,
    battery_hours    REAL,
    camera_mp        INTEGER,
    screen_inches    REAL,
    processor        TEXT,
    noise_cancelling INTEGER,
    description      TEXT NOT NULL,
    review_excerpt   TEXT NOT NULL,
    source           TEXT NOT NULL,
    last_updated     TEXT NOT NULL
)
"""

# dashboards and analytics are stored in this table.
CREATE_REQUEST_LOGS_TABLE = """
CREATE TABLE IF NOT EXISTS request_logs (
    id                INTEGER PRIMARY KEY,
    created_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    query_text        TEXT NOT NULL,
    category          TEXT,
    max_price         INTEGER,
    response_time_ms  REAL NOT NULL,
    cache_hit         INTEGER NOT NULL,
    compared_products TEXT NOT NULL,
    is_error          INTEGER NOT NULL DEFAULT 0,
    user_id           TEXT,
    user_email        TEXT
)
"""


def create_tables(connection):
    """Create the tables if they do not exist yet. Safe to call many times."""
    connection.execute(CREATE_PRODUCTS_TABLE)
    connection.execute(CREATE_REQUEST_LOGS_TABLE)

    # Add identity fields to existing databases without discarding prior monitoring data.
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(request_logs)")}
    if "user_id" not in columns:
        connection.execute("ALTER TABLE request_logs ADD COLUMN user_id TEXT")
    if "user_email" not in columns:
        connection.execute("ALTER TABLE request_logs ADD COLUMN user_email TEXT")
    connection.commit()
