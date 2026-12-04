"""Verified catalog offer policy shared by ordering and recommendations."""
from decimal import Decimal, InvalidOperation


def orderable_cents(product):
    """An informational price never implies stock or eligibility to buy."""
    if product.get("stock_status") != "in_stock" or product.get("price_status") != "verified":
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


def is_orderable(product):
    return orderable_cents(product) is not None
