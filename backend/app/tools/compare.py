import logging

from app.tools.scoring import SPEC_RULES, rank_products
from app.tools.search import search_products

logger = logging.getLogger(__name__)

MINIMUM_PRODUCTS_PER_REQUEST = 3  
SHORTLIST_SIZE = 6  # how many products semantic search keeps before they are ranked


def find_best_positions(values, higher_is_better=True):
    """Return the positions (0, 1, 2...) that hold the best value in a row.
    Returns an empty list when there is no clear winner (all equal or all missing)."""
    known_values = [value for value in values if value is not None]
    if not known_values or len(set(known_values)) == 1:
        return []

    best_value = max(known_values) if higher_is_better else min(known_values)
    return [position for position, value in enumerate(values) if value == best_value]


def compare_products(products):
    """Build a comparison table: one row per spec, one value for each product."""
    if len(products) < 2:
        raise ValueError("At least two products are needed for a comparison")

    categories = {product["category"] for product in products}
    if len(categories) > 1:
        raise ValueError("Products from different categories cannot be compared")

    category = products[0]["category"]

    prices = [product["price_egp"] for product in products]
    rows = [{
        "label": "Price (EGP)",
        "values": prices,
        "best_positions": find_best_positions(prices, higher_is_better=False),  # lower is better
    }]

    for rule in SPEC_RULES[category].values():
        if rule.get("tier"):
            continue
        values = [product.get(rule["column"]) for product in products]
        best_positions = find_best_positions(values)

        if rule.get("yes_no"):
            shown_values = [None if value is None else ("Yes" if value == 1 else "No") for value in values]
            label = rule["label"]
        else:
            shown_values = values
            label = f"{rule['label']} ({rule['unit']})"

        rows.append({"label": label, "values": shown_values, "best_positions": best_positions})

    if category == "laptops":
        rows.append({"label": "Processor", "values": [p.get("processor") for p in products], "best_positions": []})
    return {
        "category": category,
        "product_names": [product["name"] for product in products],
        "rows": rows,
    }


def narrow_with_semantic_search(matches, needs_text, category, max_price, brands):
    """Keep only the matches that are closest in meaning to what the user asked for.
    If semantic search is not available, return the matches unchanged."""
    try:
        from app.tools.semantic import semantic_search
        relevant_ids = semantic_search(needs_text, category, max_price, brands, SHORTLIST_SIZE,
                                       [product["id"] for product in matches])
    except Exception as error:  # any failure here must not stop the recommendation
        logger.warning("Semantic search failed, using exact filters only: %s", error)
        return matches

    shortlist = [product for product in matches if product["id"] in relevant_ids]
    return shortlist if shortlist else matches


def recommend_products(category, max_price=None, brands=None, priorities=None,
                       needs_text=None, top_n=3, min_price=None, required=None):
    """Search the catalog, rank the matches by value, and compare the best ones.

    needs_text is the user's needs in their own words (for example "good camera").
    When it is given, semantic search (RAG) picks the most relevant products first."""
    if category is None:
        raise ValueError("A category is required (for example 'phones')")

    matches = search_products(category=category, max_price=max_price, min_price=min_price,
                              brands=brands, required=required, orderable_only=True)
    if needs_text and matches:
        matches = narrow_with_semantic_search(matches, needs_text, category, max_price, brands)
    ranked = rank_products(matches, budget=max_price, priorities=priorities)
    top_products = ranked[:top_n] 

    message = ""
    if len(top_products) == 0:
        message = "No products in the catalog match these filters."
    elif len(top_products) < MINIMUM_PRODUCTS_PER_REQUEST:
        message = f"Only {len(top_products)} matching product(s) found in the catalog."

    comparison = compare_products(top_products) if len(top_products) >= 2 else None

    return {"products": top_products, "comparison": comparison, "message": message}
