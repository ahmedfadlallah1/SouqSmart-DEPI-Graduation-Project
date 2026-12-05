import math
import re
from decimal import Decimal
from urllib.parse import urlsplit

# Includes English/Arabic grouping and decimal separators without matching a
# decimal fraction as if it were a separate amount.
_AMOUNT = r"\d+(?:(?:[,٬]\d{3})+)?(?:[.٫]\d+)?"
_CURRENCY = r"(?:\bEGP\b|ج\.?\s*م\.?|جنيه(?:ًا)?(?:\s+مصري)?)"
PRICE_PATTERN = re.compile(
    rf"{_CURRENCY}\s*({_AMOUNT})(?![\d.,٬٫]\d)|(?<![\d.,٬٫])({_AMOUNT})\s*{_CURRENCY}",
    re.IGNORECASE,
)


def catalog_price(product):
    """A missing status permits legacy fixtures; explicit unsafe states never do."""
    if product.get("stock_status") == "out_of_stock":
        return None
    price = product.get("price_egp")
    status = product.get("price_status")
    if status is not None and str(status).strip().lower() != "verified":
        return None
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        return None
    return price if math.isfinite(price) and price > 0 else None


def with_catalog_price(product):
    """Do not leak an untrusted numeric price in rich result cards or tables."""
    return {**product, "price_egp": catalog_price(product)}


def focused_price_sources(products, operation):
    """Offer only immediately relevant, verified store links, in answer order."""
    known = [(product, catalog_price(product)) for product in products]
    known = [(product, price) for product, price in known if price is not None]
    if known and operation in ("min", "max"):
        extreme = (min if operation == "min" else max)(price for _, price in known)
        known = [(product, price) for product, price in known if price == extreme]
    sources = []
    for product, _ in known:
        url = product.get("price_url")
        if product.get("price_status") != "verified" or not isinstance(url, str):
            continue
        try:
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                continue
        except ValueError:
            continue
        sources.append({"name": product["name"], "url": url, "store": product.get("price_store"),
                        "product_id": product["id"], "offer_id": "catalog",
                        "checked_on": product.get("price_feed_updated_at") or product.get("price_checked_on")})
    return sources


def find_unknown_prices(reply, allowed_prices):
    """Return the prices written in the reply that are not in the allowed list."""
    allowed = {Decimal(str(price)) for price in allowed_prices if price is not None}
    unknown_prices = []
    for text_before, text_after in PRICE_PATTERN.findall(reply):
        digits = (text_before or text_after).replace(",", "").replace("٬", "").replace("٫", ".")
        value = Decimal(digits)
        if value not in allowed:
            unknown_prices.append(int(value) if value == value.to_integral_value() else value)
    return unknown_prices


def build_fallback_reply(products, note, last_updated):
    """A simple answer written by our own code, with no AI involved."""
    lines = ["Here are the best matches from the catalog:"]
    for rank, product in enumerate(products, start=1):
        strengths = ", ".join(product.get("reasons", [])) or "a balanced all-round choice"
        price = catalog_price(product)
        amount = "Price unavailable" if price is None else f"EGP {Decimal(str(price)):,}"
        lines.append(f"{rank}. {product['name']} - {amount} - {strengths}")
    if note:
        lines.append(note)
    if last_updated:
        lines.append(f"Prices come from a catalog snapshot dated {last_updated} and are not live prices.")
    return "\n".join(lines)
