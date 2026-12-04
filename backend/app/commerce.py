"""Private shopper commerce backed by the server-side catalog."""
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from fastapi import HTTPException

from app.database.connection import get_connection

MAX_QUANTITY = 99
MAX_PRODUCT_ID = 2**53 - 1


@contextmanager
def transaction(*, write=False):
    # A write reservation before reading protects increments, prices, and checkout
    # from concurrent writes. SQLite rolls back the whole operation on failure.
    try:
        with closing(get_connection()) as db, db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
    except sqlite3.OperationalError as error:
        if getattr(error, "sqlite_errorname", "") in {"SQLITE_BUSY", "SQLITE_LOCKED"}:
            raise HTTPException(503, "Shopping data is busy. Please try again.") from error
        raise


def _catalog_product(db, product_id):
    row = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Product not found.")
    return dict(row)


def _wishlist(db, sub):
    rows = db.execute(
        """SELECT p.* FROM shop_wishlist AS w JOIN products AS p ON p.id = w.product_id
           WHERE w.shopper_sub = ? ORDER BY w.rowid DESC""",
        (sub,),
    )
    return {"items": [dict(row) for row in rows]}


def get_wishlist(sub):
    with transaction() as db:
        return _wishlist(db, sub)


def set_wishlist(sub, product_id, saved):
    with transaction(write=True) as db:
        if saved:
            _catalog_product(db, product_id)
            db.execute(
                "INSERT OR IGNORE INTO shop_wishlist (shopper_sub, product_id) VALUES (?, ?)",
                (sub, product_id),
            )
        else:
            db.execute(
                "DELETE FROM shop_wishlist WHERE shopper_sub = ? AND product_id = ?",
                (sub, product_id),
            )
        return _wishlist(db, sub)


def _catalog_cents(product):
    """Only current catalog prices take part in commerce totals."""
    if product.get("stock_status") == "out_of_stock" or product.get("price_status") not in (None, "", "verified"):
        return None
    value = product.get("price_egp")
    if type(value) not in (int, float):
        return None
    try:
        amount = Decimal(str(value)) * 100
        if not amount.is_finite() or amount <= 0 or amount != amount.to_integral_value():
            return None
        return int(amount)
    except InvalidOperation:
        return None


def _egp(cents):
    return cents // 100 if cents % 100 == 0 else cents / 100


def _cart(db, sub):
    rows = db.execute(
        """SELECT p.*, c.product_id AS cart_id, c.quantity AS cart_quantity,
                  c.product_name AS cart_name, c.product_brand AS cart_brand,
                  c.product_category AS cart_category
           FROM shop_cart AS c LEFT JOIN products AS p ON p.id = c.product_id
           WHERE c.shopper_sub = ? ORDER BY c.product_id""",
        (sub,),
    )
    items = []
    total_cents = 0
    for row in rows:
        product = dict(row)
        product_id = product.pop("cart_id")
        quantity = product.pop("cart_quantity")
        name = product.pop("cart_name")
        brand = product.pop("cart_brand")
        category = product.pop("cart_category")
        if product["id"] is None:
            product = {"id": product_id, "name": name, "brand": brand, "category": category, "price_egp": None}
        cents = _catalog_cents(product)
        if cents is not None:
            total_cents += cents * quantity
        items.append({
            "product": product,
            "quantity": quantity,
            "unit_price_egp": _egp(cents) if cents is not None else None,
            "line_total_egp": _egp(cents * quantity) if cents is not None else None,
        })
    version = db.execute(
        "SELECT version FROM shop_cart_versions WHERE shopper_sub = ?", (sub,)
    ).fetchone()
    quote = [
        [item["product"][key] for key in ("id", "name", "brand", "category")]
        + [item["quantity"], item["unit_price_egp"]]
        for item in items
    ]
    revision = hashlib.sha256(json.dumps([version[0] if version else 0, quote]).encode()).hexdigest()
    return {
        "items": items,
        "total_quantity": sum(item["quantity"] for item in items),
        "total_egp": _egp(total_cents),
        "can_checkout": bool(items) and all(item["unit_price_egp"] is not None for item in items),
        "revision": revision,
    }


def _bump_cart(db, sub):
    db.execute(
        """INSERT INTO shop_cart_versions (shopper_sub, version) VALUES (?, 1)
           ON CONFLICT (shopper_sub) DO UPDATE SET version = shop_cart_versions.version + 1""",
        (sub,),
    )


def _set_quantity(db, sub, product_id, quantity, product=None):
    if not quantity:
        result = db.execute(
            "DELETE FROM shop_cart WHERE shopper_sub = ? AND product_id = ?", (sub, product_id)
        )
        return bool(result.rowcount)
    product = product or _catalog_product(db, product_id)
    if _catalog_cents(product) is None:
        raise HTTPException(409, "Product has no current catalog price.")
    if quantity > MAX_QUANTITY:
        raise HTTPException(409, "A product is limited to 99 pieces.")
    result = db.execute(
        """INSERT INTO shop_cart
             (shopper_sub, product_id, quantity, product_name, product_brand, product_category)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT (shopper_sub, product_id) DO UPDATE SET quantity = excluded.quantity,
              product_name = excluded.product_name, product_brand = excluded.product_brand,
              product_category = excluded.product_category
           WHERE shop_cart.quantity != excluded.quantity""",
        (sub, product_id, quantity, product["name"], product["brand"], product["category"]),
    )
    return bool(result.rowcount)


def get_cart(sub):
    with transaction() as db:
        return _cart(db, sub)


def add_cart_items(sub, items):
    totals = Counter()
    for item in items:
        totals[item.product_id] += item.quantity
    with transaction(write=True) as db:
        for product_id, addition in totals.items():
            current = db.execute(
                "SELECT quantity FROM shop_cart WHERE shopper_sub = ? AND product_id = ?", (sub, product_id)
            ).fetchone()
            _set_quantity(db, sub, product_id, (current[0] if current else 0) + addition)
        _bump_cart(db, sub)
        return _cart(db, sub)


def set_cart_quantity(sub, product_id, quantity):
    with transaction(write=True) as db:
        if _set_quantity(db, sub, product_id, quantity):
            _bump_cart(db, sub)
        return _cart(db, sub)


def _order(row):
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "total_egp": row["total_egp"],
        "items": json.loads(row["items_json"]),
    }


def get_orders(sub):
    with transaction() as db:
        rows = db.execute(
            "SELECT * FROM shop_orders WHERE shopper_sub = ? ORDER BY created_at DESC, rowid DESC",
            (sub,),
        )
        return {"items": [_order(row) for row in rows]}


def get_order(sub, order_id):
    with transaction() as db:
        row = db.execute("SELECT * FROM shop_orders WHERE shopper_sub = ? AND id = ?", (sub, order_id)).fetchone()
        if row is None:
            raise HTTPException(404, "Order not found.")
        return _order(row)


def create_order(sub, idempotency_key, cart_revision):
    with transaction(write=True) as db:
        existing_key = db.execute(
            "SELECT * FROM shop_orders WHERE shopper_sub = ? AND idempotency_key = ?", (sub, idempotency_key)
        ).fetchone()
        if existing_key is not None:
            if existing_key["cart_revision"] != cart_revision:
                raise HTTPException(409, "This checkout key was already used. Refresh your cart.")
            return {"order": _order(existing_key), "cart": _cart(db, sub)}
        existing_revision = db.execute(
            "SELECT * FROM shop_orders WHERE shopper_sub = ? AND cart_revision = ?", (sub, cart_revision)
        ).fetchone()
        if existing_revision is not None:
            return {"order": _order(existing_revision), "cart": _cart(db, sub)}

        cart = _cart(db, sub)
        if not cart["items"]:
            raise HTTPException(409, "Your cart is empty.")
        if not cart["can_checkout"]:
            raise HTTPException(409, "Some products have no current catalog price. Remove them to continue.")
        if cart["revision"] != cart_revision:
            raise HTTPException(409, "Your cart changed. Review its items and prices before confirming.")
        snapshots = [
            {
                "product_id": item["product"]["id"], "name": item["product"]["name"],
                "brand": item["product"]["brand"], "category": item["product"]["category"],
                "unit_price_egp": item["unit_price_egp"], "quantity": item["quantity"],
                "line_total_egp": item["line_total_egp"],
            }
            for item in cart["items"]
        ]
        order = {
            "id": uuid4().hex,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "total_egp": cart["total_egp"],
            "items": snapshots,
        }
        db.execute(
            """INSERT INTO shop_orders
               (id, shopper_sub, idempotency_key, cart_revision, created_at, total_egp, items_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (order["id"], sub, idempotency_key, cart_revision, order["created_at"],
             order["total_egp"], json.dumps(snapshots, ensure_ascii=False)),
        )
        db.execute("DELETE FROM shop_cart WHERE shopper_sub = ?", (sub,))
        _bump_cart(db, sub)
        return {"order": order, "cart": _cart(db, sub)}
