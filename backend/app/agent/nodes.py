#   understand_request  -> the AI turns the message into a structured request (JSON)
#   search_catalog      -> plain Python: search, rank and compare products
#   compare_named_products -> plain Python: compare products the user named
#   write_answer        -> the AI explains the results, using only the catalog facts

import json
import logging

from app.agent import llm
from app.agent.price_check import build_fallback_reply, find_unknown_prices
from app.agent.prompts import ANSWER_PROMPT, UNDERSTAND_PROMPT
from app.config import CATEGORIES
from app.tools.compare import compare_products, recommend_products
from app.tools.scoring import SPEC_RULES, rank_products
from app.tools.search import find_products_by_name, search_products

logger = logging.getLogger(__name__)

VALID_INTENTS = ["recommend", "compare", "other"]
PRIORITY_NAMES = {name for rules in SPEC_RULES.values() for name in rules}

HELP_TEXT = ("I can help you find and compare phones, laptops and headphones. "
             "For example: 'Find a phone under EGP 15,000 with a good camera and long battery life.'")
ASK_CATEGORY_TEXT = "Sure! Are you looking for phones, laptops or headphones?"
ASK_TWO_PRODUCTS_TEXT = "Which two (or more) products would you like me to compare?"
TRY_AGAIN_TEXT = "Sorry, I did not understand that. Could you say it in a different way?"
NO_RESULTS_TEXT = "I could not find matching products in the catalog."

def ask_details_text(category):
    return (f"Sure! To find the best {category} for you, tell me: "
            "1) your budget in EGP, 2) a preferred brand (if any), "
            "3) what matters most (camera, battery, performance...). "
            "Or just say 'any' and I'll show you the best options.")
# Checking what the AI returned (never trust it blindly)

def to_positive_int(value):
    """Turn 15000, '15000' or '15,000' into 15000. Anything else becomes None."""
    if isinstance(value, bool):
        return None
    try:
        number = float(str(value).replace(",", ""))
    except ValueError:
        return None
    return int(number) if 0 < number < 100_000_000 else None


def clean_text_list(value, limit):
    if not isinstance(value, list):
        return []
    items = [str(item).strip()[:60] for item in value if str(item).strip()]
    return items[:limit]


def clean_understanding(data):
    """Check the AI's JSON and return a safe, complete dictionary."""
    if not isinstance(data, dict):
        data = {}

    intent = data.get("intent")
    if intent not in VALID_INTENTS:
        intent = "other"

    category = data.get("category")
    category = category.strip().lower() if isinstance(category, str) else None
    if category not in CATEGORIES:
        category = None

    needs_text = data.get("needs_text")
    needs_text = needs_text.strip()[:200] if isinstance(needs_text, str) and needs_text.strip() else None

    reply = data.get("reply")
    reply = reply.strip()[:500] if isinstance(reply, str) else ""

    return {
        "intent": intent,
        "reply": reply,
        "product_names": clean_text_list(data.get("product_names"), limit=4),
        "preferences": {
            "category": category,
            "max_price": to_positive_int(data.get("max_price")),
            "brands": clean_text_list(data.get("brands"), limit=5),
            "priorities": [name for name in clean_text_list(data.get("priorities"), limit=5)
                           if name in PRIORITY_NAMES],
            "needs_text": needs_text,
        },
    }


# Node 1: understand the request 

def understand_request(state):
    saved_preferences = state["preferences"]

    messages = [{"role": "system", "content": UNDERSTAND_PROMPT}]
    messages += state["history"]
    messages.append({
        "role": "user",
        "content": f"Saved preferences: {json.dumps(saved_preferences)}\nNew message: {state['user_message']}",
    })

    try:
        data = json.loads(llm.ask_llm(messages, json_mode=True))
    except (ValueError, TypeError):
        # The AI did not return valid JSON. Keep what we know and ask the user to rephrase.
        return {"intent": "other", "reply": TRY_AGAIN_TEXT, "preferences": saved_preferences,
                "product_names": []}

    understood = clean_understanding(data)
    intent = understood["intent"]
    reply = understood["reply"]
    preferences = understood["preferences"]

    if intent == "other":
        preferences = saved_preferences  # small talk must not erase the saved preferences
    elif intent == "recommend" and preferences["category"] is None:
        intent, reply = "other", ASK_CATEGORY_TEXT
    elif intent == "compare" and len(understood["product_names"]) < 2:
        intent, reply = "other", ASK_TWO_PRODUCTS_TEXT
    elif intent == "recommend" and preferences["max_price"] is None and not preferences["brands"]:
        # category is known but budget and brand are missing: ask once
        question = ask_details_text(preferences["category"])
        already_asked = any(m["role"] == "assistant" and m["content"] == question
                            for m in state["history"])
        if not already_asked:
            intent, reply = "other", question

    if intent == "other" and not reply:
        reply = HELP_TEXT

    return {"intent": intent, "reply": reply, "preferences": preferences,
            "product_names": understood["product_names"]}

# Node 2a: search the catalog
def search_catalog(state):
    preferences = state["preferences"]
    options = dict(brands=preferences["brands"], priorities=preferences["priorities"],
                   needs_text=preferences["needs_text"])

    result = recommend_products(preferences["category"],
                                max_price=preferences["max_price"], **options)
    products, comparison, message = result["products"], result["comparison"], result["message"]

    budget = preferences["max_price"]
    if not products and budget:
        # take ALL matching products (not just the top 3), keep those above the budget,
        # and pick the cheapest ones = the closest to what the user can pay
        all_matches = search_products(category=preferences["category"],
                                      max_price=None, brands=preferences["brands"])
        above = sorted((p for p in all_matches if p["price_egp"] > budget),
                       key=lambda p: p["price_egp"])[:3]
        if above:
            products = sorted(rank_products(above), key=lambda p: p["price_egp"])
            comparison = compare_products(products) if len(products) >= 2 else None
            message = (f"I found nothing within EGP {budget:,}. "
                       "These are the closest options just above your budget.")

    return {"products": products, "comparison": comparison, "search_message": message}

# Node 2b: compare products the user named

def pick_product_by_name(name):
    matches = find_products_by_name(name)
    for product in matches:
        if product["name"].lower() == name.strip().lower():
            return product  # exact match wins
    return matches[0] if matches else None


def compare_named_products(state):
    products = []
    for name in state["product_names"]:
        product = pick_product_by_name(name)
        already_added = product is not None and product["id"] in [p["id"] for p in products]
        if product and not already_added:
            products.append(product)

    note = ""
    if len(products) < 2:
        note = "I could not find at least two of those products in the catalog."
    elif len({product["category"] for product in products}) > 1:
        note = "I can only compare products from the same category."

    if note:
        return {"products": [], "comparison": None, "search_message": note}

    ranked = rank_products(products)
    return {"products": ranked, "comparison": compare_products(ranked), "search_message": ""}


# Node 3: write the answer 

def build_facts(state, last_updated):
    """The only information the AI is allowed to use when it writes the answer."""
    return {
        "user_request": state["user_message"],
        "budget_egp": state["preferences"]["max_price"],
        "products": [
            {
                "rank": rank,
                "name": product["name"],
                "brand": product["brand"],
                "price_egp": product["price_egp"],
                "value_score": product["value_score"],
                "reasons": product["reasons"],
                "specs": [f"{spec['label']}: {spec['value']}" for spec in product["specs"]],
                "review_excerpt": product["review_excerpt"],
            }
            for rank, product in enumerate(state["products"], start=1)
        ],
        "note": state["search_message"],
        "catalog_last_updated": last_updated,
    }


def write_answer(state):
    products = state["products"]
    if not products:
        return {"reply": state["search_message"] or NO_RESULTS_TEXT, "catalog_last_updated": None}

    last_updated = max(product["last_updated"] for product in products)
    facts = build_facts(state, last_updated)

    # Prices the AI is allowed to mention: the catalog prices and the user's own budget.
    allowed_prices = {product["price_egp"] for product in products}
    if state["preferences"]["max_price"]:
        allowed_prices.add(state["preferences"]["max_price"])

    reply = None
    try:
        reply = llm.ask_llm([
            {"role": "system", "content": ANSWER_PROMPT},
            {"role": "user", "content": json.dumps(facts)},
        ])
    except Exception as error:  # if the AI fails at this step, we still have the facts
        logger.warning("Could not get an answer from the AI: %s", error)

    if reply and find_unknown_prices(reply, allowed_prices):
        logger.warning("The AI wrote a price that is not in the catalog. Using the plain answer.")
        reply = None

    if not reply:
        reply = build_fallback_reply(products, state["search_message"], last_updated)

    return {"reply": reply, "catalog_last_updated": last_updated}
