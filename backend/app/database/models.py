CREATE_PRODUCTS_TABLE = """
CREATE TABLE IF NOT EXISTS products (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL UNIQUE,
    brand            TEXT NOT NULL,
    category         TEXT NOT NULL,
    price_egp        INTEGER CHECK (price_egp > 0),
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
    last_updated     TEXT NOT NULL,
    spec_url         TEXT,
    price_url        TEXT,
    review_url       TEXT,
    verified_on      TEXT
)
"""

PRODUCT_EVIDENCE_COLUMNS = (
    'spec_status', 'spec_variant', 'spec_checked_on', 'spec_note',
    'stock_status', 'price_status', 'price_store', 'price_checked_on', 'price_note',
    'review_status', 'review_checked_on', 'review_note',
)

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



CREATE_SHOP_TABLES = (
    """CREATE TABLE IF NOT EXISTS shop_wishlist (
        shopper_sub TEXT NOT NULL,
        product_id INTEGER NOT NULL,
        PRIMARY KEY (shopper_sub, product_id)
    )""",
    """CREATE TABLE IF NOT EXISTS shop_cart (
        shopper_sub TEXT NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 99),
        product_name TEXT NOT NULL,
        product_brand TEXT NOT NULL,
        product_category TEXT NOT NULL,
        PRIMARY KEY (shopper_sub, product_id)
    )""",
    """CREATE TABLE IF NOT EXISTS shop_cart_versions (
        shopper_sub TEXT PRIMARY KEY NOT NULL,
        version INTEGER NOT NULL CHECK (version > 0)
    )""",
    """CREATE TABLE IF NOT EXISTS shop_orders (
        id TEXT PRIMARY KEY NOT NULL,
        shopper_sub TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        cart_revision TEXT NOT NULL,
        created_at TEXT NOT NULL,
        total_egp INTEGER NOT NULL CHECK (total_egp > 0),
        items_json TEXT NOT NULL,
        UNIQUE (shopper_sub, idempotency_key),
        UNIQUE (shopper_sub, cart_revision)
    )""",
    """CREATE INDEX IF NOT EXISTS shop_orders_shopper_date_idx
       ON shop_orders (shopper_sub, created_at DESC)""",
)

def create_tables(connection):
    """Create the tables if they do not exist yet. Safe to call many times."""
    from app.offer_audit import create_table

    create_table(connection)
    connection.execute(CREATE_PRODUCTS_TABLE)
    product_columns = {row['name']: row for row in connection.execute('PRAGMA table_info(products)')}
    if product_columns['price_egp']['notnull']:
        fields = ', '.join(product_columns)
        with connection:
            connection.execute('ALTER TABLE products RENAME TO products_legacy')
            connection.execute(CREATE_PRODUCTS_TABLE)
            connection.execute(f'INSERT INTO products ({fields}) SELECT {fields} FROM products_legacy')
            connection.execute('DROP TABLE products_legacy')
    for column in PRODUCT_EVIDENCE_COLUMNS:
        if column not in product_columns:
            connection.execute(f'ALTER TABLE products ADD COLUMN {column} TEXT')
    if 'price_feed_updated_at' not in product_columns:
        connection.execute('ALTER TABLE products ADD COLUMN price_feed_updated_at TEXT')
    connection.execute("""
        CREATE TABLE IF NOT EXISTS retailer_price_cursors (
            product_id INTEGER PRIMARY KEY,
            observed_at INTEGER NOT NULL,
            received_at INTEGER NOT NULL
        )
    """)
    connection.execute('CREATE TABLE IF NOT EXISTS chat_sessions (id TEXT PRIMARY KEY, state TEXT NOT NULL)')
    connection.execute("""
        CREATE TABLE IF NOT EXISTS chat_session_index (
            scoped_id TEXT PRIMARY KEY NOT NULL,
            owner_sub TEXT NOT NULL,
            public_id TEXT NOT NULL,
            first_label TEXT NOT NULL,
            title TEXT,
            pinned INTEGER NOT NULL DEFAULT 0 CHECK (pinned IN (0,1)),
            archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0,1)),
            updated_at TEXT NOT NULL,
            deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0,1)),
            UNIQUE(owner_sub, public_id)
        )
    """)
    connection.execute("""CREATE INDEX IF NOT EXISTS chat_owned_sessions_order
                       ON chat_session_index (owner_sub, deleted, pinned DESC, updated_at DESC, public_id)""")
    connection.execute(CREATE_REQUEST_LOGS_TABLE)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS shopper_profiles (
            google_sub TEXT PRIMARY KEY NOT NULL,
            display_name TEXT NOT NULL,
            favorite_category TEXT,
            usual_budget_egp INTEGER,
            favorite_brands TEXT NOT NULL DEFAULT '[]',
            avatar BLOB
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS shopper_sessions (
            token_hash TEXT PRIMARY KEY NOT NULL,
            expires_at INTEGER NOT NULL,
            sub TEXT NOT NULL,
            email TEXT NOT NULL,
            name TEXT NOT NULL,
            picture TEXT
        )
    """)
    connection.execute("CREATE INDEX IF NOT EXISTS shopper_sessions_expiry_idx ON shopper_sessions (expires_at)")

    connection.execute("""
        CREATE TABLE IF NOT EXISTS store_offer_clicks (
            event_id TEXT PRIMARY KEY,
            at_utc INTEGER NOT NULL,
            store TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            offer_id TEXT NOT NULL,
            placement TEXT NOT NULL
        )
    """)
    connection.execute("CREATE INDEX IF NOT EXISTS store_clicks_period ON store_offer_clicks (at_utc, store)")

    for statement in CREATE_SHOP_TABLES:
        connection.execute(statement)

    # Add identity fields to existing databases without discarding prior monitoring data.
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(request_logs)")}
    if "operation" not in columns:
        connection.execute("ALTER TABLE request_logs ADD COLUMN operation TEXT NOT NULL DEFAULT 'legacy'")
    if "user_id" not in columns:
        connection.execute("ALTER TABLE request_logs ADD COLUMN user_id TEXT")
    if "user_email" not in columns:
        connection.execute("ALTER TABLE request_logs ADD COLUMN user_email TEXT")
    connection.commit()
