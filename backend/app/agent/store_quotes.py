"""Deterministic comparison of recorded offers for one exact catalog variant."""
import re

from app.agent.model_identity import requested_models
from app.agent.nodes import DIGITS, _name_spans, _price_amount, localized, normalize_question
from app.store_offers import offers_for, ranked_offers
from app.tools.search import search_products

CHEAPEST = re.compile(r"فين\s+(?:ال)?ارخص\s+سعر|ارخص\s+(?:عرض|متجر)|\b(?:cheapest|lowest)\s+(?:store|offer|price)\b")
CAPACITY = re.compile(r"(\d+)\s*(?:gb\b|gib\b|جيجا(?:بايت)?)")
NETWORK = re.compile(r"\b([45])\s*g\b")
COMPARE = re.compile(r"(?:قارن|مقارنه)\s+(?:بين\s+)?(?:ال)?(?:سعرين|عرضين|عروض|اسعار\s+المتاجر)|\bcompar(?:e|ison of)\s+(?:the\s+)?(?:two\s+)?(?:offers|store prices|prices from)\b")


def store_quote(message, session, *, progress=None):
    normalized = normalize_question(message)
    compare, cheapest = COMPARE.search(normalized), CHEAPEST.search(normalized)
    if not (cheapest or compare):
        return None
    if progress:
        progress("catalog")
    catalog = search_products()
    if requested_models(message, catalog)[0]:
        return None
    names = {row["name"]: row for row in catalog}
    mentioned = list(dict.fromkeys(name for _, _, name in _name_spans(message, catalog, allow_aliases=False)))
    if len(mentioned) == 1:
        product = names[mentioned[0]]
    elif not mentioned and len(session["product_ids"]) == 1:
        product = next((p for p in catalog if p["id"] == session["product_ids"][0]), None)
        # Strip the measured operation and accept only common follow-up words.
        # An unknown model in the new message must not silently re-use the last model.
        remainder = (COMPARE if compare else CHEAPEST).sub(" ", normalized)
        followup = {"طيب", "دلوقتي", "لو", "سمحت", "منهم", "بينهم", "فيهم", "ده", "اللي", "دول",
                    "where", "is", "the", "for", "it", "now", "and", "please", "there", "then", "what"}
        if any(word not in followup for word in re.findall(r"\w+", remainder)):
            return None
    else:
        return None
    if product is None:
        return None
    variant_name = product.get("spec_variant") or ""
    requested_variant = normalized.translate(DIGITS)
    canonical_variant = normalize_question(product["name"] + " " + variant_name).translate(DIGITS)
    if any(set(metric.findall(requested_variant)) - set(metric.findall(canonical_variant))
           for metric in (CAPACITY, NETWORK)):
        return None
    if progress:
        progress("recorded_offers")
    offers = offers_for(product)
    ranked, with_shipping = ranked_offers(offers, unconditional=not compare)
    if len(offers) < 2 or not ranked:
        return None

    def amount(offer):
        return offer["price_egp"] + (offer["shipping_egp"] if with_shipping else 0)

    selected = ranked if compare else [o for o in ranked if amount(o) == amount(ranked[0])]
    local = lambda en, ar: localized(message, en, ar)
    lines = [product["name"] + (f" · {variant_name}" if variant_name else "")]
    if not compare:
        lines.append(local("Lowest recorded price:", "أرخص سعر مسجّل:"))
    for offer in selected:
        price = _price_amount(message, offer["price_egp"])
        freight = offer["shipping_egp"]
        extra = (local("shipping unknown", "الشحن غير معروف") if freight is None
                 else local("shipping ", "الشحن ") + _price_amount(message, freight))
        if with_shipping:
            extra += local("; total ", "؛ الإجمالي ") + _price_amount(message, amount(offer))
        line = f'{offer["store"]}: {price} ({extra})'
        if offer["terms"]:
            line += " · " + offer["terms"]
        lines.append(line)
    if not with_shipping:
        lines.append(local("Ranked by item price; totals may differ.", "الترتيب بسعر المنتج؛ الإجمالي ممكن يختلف."))
    lines.append(local("Recorded catalog offers, not live prices.", "عروض مسجّلة في الكتالوج، مش أسعار لحظية."))
    sources = [{"name": product["name"], "product_id": o["product_id"], "offer_id": o["id"], "store": o["store"],
                "url": o["url"], "checked_on": o["checked_on"]} for o in selected]
    return {"reply": "\n".join(lines), "intent": "compare", "products": [product],
            "comparison": None, "presentation": "text", "preferences": session["preferences"],
            "catalog_last_updated": product.get("last_updated"), "price_sources": sources}
