import re

# Matches "EGP 11,500" and also "11,500 EGP"
PRICE_PATTERN = re.compile(r"EGP\s*([\d,]+)|([\d,]+)\s*EGP", re.IGNORECASE)


def find_unknown_prices(reply, allowed_prices):
    """Return the prices written in the reply that are not in the allowed list."""
    unknown_prices = []
    for text_before, text_after in PRICE_PATTERN.findall(reply):
        digits = (text_before or text_after).replace(",", "")
        if digits.isdigit() and int(digits) not in allowed_prices:
            unknown_prices.append(int(digits))
    return unknown_prices


def build_fallback_reply(products, note, last_updated):
    """A simple answer written by our own code, with no AI involved."""
    lines = ["Here are the best matches from the catalog:"]
    for rank, product in enumerate(products, start=1):
        strengths = ", ".join(product["reasons"]) or "a balanced all-round choice"
        lines.append(f"{rank}. {product['name']} - EGP {product['price_egp']:,} - {strengths}")
    if note:
        lines.append(note)
    if last_updated:
        lines.append(f"Prices come from a catalog snapshot dated {last_updated} and are not live prices.")
    return "\n".join(lines)
