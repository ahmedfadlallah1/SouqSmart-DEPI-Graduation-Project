from types import SimpleNamespace

from app import commerce


def test_cart_exact_egp_cents_and_retains_item_when_price_becomes_unknown():
    with commerce.transaction(write=True) as db:
        db.execute("UPDATE products SET price_egp = ?, price_status = ? WHERE id = ?", (1000.25, "verified", 1))
    cart = commerce.add_cart_items("qa-prices", [SimpleNamespace(product_id=1, quantity=3)])
    assert cart["total_egp"] == 3000.75
    assert cart["items"][0]["line_total_egp"] == 3000.75
    assert cart["can_checkout"] is True
    with commerce.transaction(write=True) as db:
        db.execute("UPDATE products SET price_egp = NULL, price_status = ? WHERE id = ?", ("unverified", 1))
    cart = commerce.get_cart("qa-prices")
    assert cart["total_egp"] == 0
    assert cart["total_quantity"] == 3
    assert cart["items"][0]["unit_price_egp"] is None
    assert cart["can_checkout"] is False
