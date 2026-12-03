"""Request parsing, catalog selection and deterministic answers."""
import json
import re

from app.agent import llm
from app.agent.prompts import UNDERSTAND_PROMPT
from app.config import CATEGORIES
from app.tools.compare import compare_products, recommend_products
from app.tools.scoring import SPEC_RULES, rank_products
from app.tools.search import find_products_by_name, find_products_by_ids, search_products

PRIORITY_NAMES = {name for rules in SPEC_RULES.values() for name in rules}
CATEGORIES_AR = {"phones": "موبايلات", "laptops": "لابتوبات", "headphones": "سماعات"}
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٬٫", "01234567890123456789,.")
REFERENCES = re.compile(r"\b(them|these|those|of the (two|three|four)|which one)\b|منهم|فيهم|من دول|التلاتة|التلاته|الثلاثة|الاتنين|أنهي|انهي")
METRICS = {
    "price": re.compile(r"\b(cheapest|lowest pric\w*|prices?|affordable)\b|[اأ]رخص|ال[اأ]قل سعر|[اأ]سعار|سعر"),
    "battery": re.compile(r"\b(battery|battery life)\b|بطاري"),
    "value": re.compile(r"\b(best value|value for money)\b|[اأ]فضل قيمة|قيمة مقابل"),
}
SHORT_FOLLOW_UP = re.compile(r"^(?:و\s*)?(?:(?:مين|أيه|ايه|ما هو|which(?: is)?)\s+)?(?:ال[اأ]رخص|[اأ]رخص واحد|the cheapest|cheapest|best value|[اأ]فضل قيمة|[اأ]كبر بطارية)[\s?!؟.]*$", re.I)
RANGE = re.compile(r"(?:من|between|from)\s*([\d,.]+)\s*(ألف|الف|آلاف|k)?\s*(?:ل(?:حد)?|إلى|الى|لـ|and|to|[-–])\s*([\d,.]+)\s*(ألف|الف|آلاف|k)?", re.I)


def ar(text):
    return bool(re.search("[\u0600-\u06ff]", text))


def localized(text, english, arabic):
    return arabic if ar(text) else english


def to_positive_int(value):
    if isinstance(value, bool):
        return None
    try:
        num = float(str(value).translate(DIGITS).replace(",", ""))
        return int(num) if 1 <= num < 100_000_000 else None
    except (ValueError, TypeError, OverflowError):
        return None


def clean_text_list(value, limit):
    if not isinstance(value, list):
        return []
    return [item.strip()[:100] for item in value if isinstance(item, str) and item.strip()][:limit]


def clean_understanding(data):
    data = data if isinstance(data, dict) else {}
    intent = data.get("intent")
    category = data.get("category")
    category = category.strip().lower() if isinstance(category, str) else None
    return {
        "intent": intent if intent in ("recommend", "compare", "other") else "other",
        "reply": data.get("reply", "").strip()[:500] if isinstance(data.get("reply"), str) else "",
        "product_names": clean_text_list(data.get("product_names"), 4),
        "preferences": {
            "category": category if category in CATEGORIES else None,
            "min_price": to_positive_int(data.get("min_price")),
            "max_price": to_positive_int(data.get("max_price")),
            "brands": clean_text_list(data.get("brands"), 5),
            "priorities": [n for n in clean_text_list(data.get("priorities"), 5) if n in PRIORITY_NAMES],
            "required": [n for n in clean_text_list(data.get("required"), 5) if n == "noise_cancelling"],
            "needs_text": data["needs_text"].strip()[:200] if isinstance(data.get("needs_text"), str) else None,
        },
    }


def requested_metric(text):
    return next((name for name, pattern in METRICS.items() if pattern.search(text.lower())), None)


def _all_names_explicit(message, spans):
    for start, end, _ in sorted(spans, reverse=True):
        message = message[:start] + " " + message[end:]
    stripped = re.sub(r"\b(compare|price|prices|and|vs|versus|between|of|for)\b|قارن|مقارنة|أسعار|سعر|بين|(?<!\w)و(?!\w)", "", message, flags=re.I)
    return not re.search(r"\w", stripped)


def understand_request(state):
    msg = state["user_message"]
    saved = state["preferences"]
    metric = requested_metric(msg)
    if metric and (REFERENCES.search(msg.lower()) or SHORT_FOLLOW_UP.fullmatch(msg.strip())):
        if state.get("product_ids"):
            return {"intent": "follow_up", "metric": metric, "preferences": saved}
        return {"intent": "other", "preferences": saved, "reply": localized(
            msg, "Which products do you mean? Compare or search for them first.",
            "تقصد أنهي منتجات؟ ابعت أسماءهم أو قارن بينهم الأول.")}
    if re.search(r"\bcompare\b|قارن|مقارنة", msg, re.I):
        # Recognize exact full model names without giving the parser permission to replace them.
        spans = []
        for product in sorted(search_products(), key=lambda p: -len(p["name"])):
            for match in re.finditer(r"(?<!\w)" + re.escape(product["name"]) + r"(?!\w)", msg, re.I):
                if not any(match.start() < end and start < match.end() for start, end, _ in spans):
                    spans.append((match.start(), match.end(), product["name"]))
        # Use the parser for shorthand, missing names, and explicit preference changes.
        if len(spans) >= 2 and _all_names_explicit(msg, spans):
            return {"intent": "compare", "preferences": saved, "metric": metric,
                    "product_names": [name for _, _, name in sorted(spans)]}
    prompt = [{"role": "system", "content": UNDERSTAND_PROMPT}, *state["history"],
              {"role": "user", "content": f"Saved preferences: {json.dumps(saved)}\nNew message: {msg}"}]
    try:
        data = json.loads(llm.ask_llm(prompt, json_mode=True))
        if not isinstance(data, dict):
            raise ValueError("Expected an object")
    except (ValueError, TypeError):
        return {"intent": "other", "reply": localized(msg,
                "Sorry, I did not understand that. Could you rephrase?",
                "مفهمتش الطلب. ممكن تكتبه بطريقة تانية؟"), "preferences": saved}
    result = clean_understanding(data)
    prefs = result["preferences"]
    intent = result["intent"]
    if intent == "other":
        result["preferences"] = saved
        result["reply"] = result["reply"] or localized(msg,
            "I can help you find and compare phones, laptops and headphones.",
            "أقدر أساعدك تدور وتقارن بين الموبايلات واللابتوبات والسماعات.")
        return result
    if intent == "compare":
        # Named comparisons retain shopper preferences unless this turn supplies a change.
        for key in ("min_price", "max_price", "priorities", "required"):
            if key not in data:
                prefs[key] = saved.get(key)
    if match := RANGE.search(msg.translate(DIGITS).lower()):
        low, a, high, b = match.groups()
        lo, hi = to_positive_int(low), to_positive_int(high)
        if lo and hi:
            prefs["min_price"] = lo * (1000 if a or (b and lo < 1000) else 1)
            prefs["max_price"] = hi * (1000 if b else 1)
    if prefs["min_price"] and prefs["max_price"] and prefs["min_price"] > prefs["max_price"]:
        return {"intent": "other", "preferences": saved, "reply": localized(
            msg, "The minimum price is higher than the maximum price.",
            "أقل سعر أكبر من أعلى سعر. ظبّط حدود الميزانية وجرب تاني.")}
    if re.search(r"(?:must|mandatory|required|لازم|ضروري|شرط).*(?:noise.cancell|ANC|عزل)", msg, re.I):
        prefs["required"] = list(dict.fromkeys([*(prefs["required"] or []), "noise_cancelling"]))
    result["metric"] = metric
    if intent == "recommend" and prefs["category"] is None:
        result.update(intent="other", reply=localized(msg, "Are you looking for phones, laptops or headphones?",
                                                      "بتدور على موبايل ولا لابتوب ولا سماعة؟"))
    elif intent == "compare" and len(result["product_names"]) < 2:
        result.update(intent="other", reply=localized(msg, "Which products would you like to compare?",
                                                      "عايز تقارن بين أنهي منتجات؟"))
    return result


def search_catalog(state):
    p, msg = state["preferences"], state["user_message"]
    result = recommend_products(p["category"], max_price=p["max_price"], min_price=p["min_price"],
        brands=p["brands"], priorities=p["priorities"], needs_text=p["needs_text"], required=p["required"])
    note = ""
    if not result["products"]:
        details = []
        if p["min_price"] or p["max_price"]:
            details.append(localized(msg, "price range", "حدود السعر"))
        if p["required"]:
            details.append(localized(msg, "required noise cancelling", "عزل الضوضاء الإلزامي"))
        if p["brands"]:
            details.append(localized(msg, "selected brands", "الماركات المحددة"))
        note = localized(msg, "No products match these filters", "مفيش منتجات مطابقة للشروط")
        if details:
            note += ": " + ", ".join(details)
        note += "."
    products = result["products"]
    if state.get("metric") == "price":
        products.sort(key=lambda product: (product["price_egp"] is None, product["price_egp"] or 0))
    table = compare_products(products) if len(products) >= 2 else None
    return {"products": products, "comparison": table, "search_message": note}


def resolve_name(name):
    matches = find_products_by_name(name)
    normalized = name.strip().casefold()
    exact = [p for p in matches if p["name"].casefold() == normalized or
             p["name"].casefold() == f"{p['brand'].casefold()} {normalized}"]
    return exact if exact else matches


def compare_named_products(state):
    p, msg = state["preferences"], state["user_message"]
    missing = []
    if state["intent"] == "follow_up":
        products = find_products_by_ids(state.get("product_ids", []))
    else:
        found = {}
        for name in state["product_names"]:
            matches = resolve_name(name)
            if len(matches) > 1:
                choices = ", ".join(product["name"] for product in matches)
                return {"products": [], "comparison": None, "search_message": localized(
                    msg, f'Which model did you mean by "{name}"? {choices}',
                    f'تقصد أنهي موديل بـ «{name}»؟ {choices}')}
            if not matches:
                missing.append(name)
            else:
                product = matches[0]
                found[product["id"]] = product
        products = list(found.values())
    note = ""
    if missing:
        names = ", ".join(missing)
        note = localized(msg, f"I could not find: {names}.", f"ملقتش في الكتالوج: {names}.")
    if not products or len({product["category"] for product in products}) > 1:
        reason = localized(msg, "I can only compare products from the same category.",
                             "أقدر أقارن المنتجات لما تكون من نفس الفئة.")
        return {"products": [], "comparison": None, "search_message": note or reason}
    ranked = rank_products(products, budget=p["max_price"], priorities=p["priorities"])
    if state.get("metric") == "price":
        ranked.sort(key=lambda x: (x["price_egp"] is None, x["price_egp"] or 0))
    return {"products": ranked, "comparison": compare_products(ranked) if len(ranked) > 1 else None,
            "search_message": note}


def write_answer(state):
    """Never ask a model to associate amounts with products. Render the catalog rows directly."""
    products, msg = state["products"], state["user_message"]
    note = state["search_message"]
    if not products:
        return {"reply": note, "catalog_last_updated": None}
    last_updated = max(product["last_updated"] for product in products)
    metric, intent = state.get("metric"), state["intent"]
    lead = localized(msg, "Here are the best matches:", "دي الاختيارات اللي في الكتالوج:")
    if intent == "compare":
        lead = localized(msg, "Here's the catalog comparison:", "دي المقارنة من الكتالوج:")
    if metric == "price" and intent in ("follow_up", "compare"):
        products = sorted(products, key=lambda x: (x["price_egp"] is None, x["price_egp"] or 0))
        if products[0]["price_egp"] is not None:
            amount = products[0]["price_egp"]
            names = ", ".join(x["name"] for x in products if x["price_egp"] == amount)
            lead = localized(msg, f"Lowest listed price: **{names}** at EGP {amount:,}.",
                             f"أقل سعر فيهم: **{names}** بـ **{amount:,} جنيه**.")
        else:
            lead = localized(msg, "These products have no listed prices.", "مفيش أسعار متاحة للمنتجات دي.")
    elif metric == "battery" and intent in ("follow_up", "compare"):
        column = "battery_mah" if products[0]["category"] == "phones" else "battery_hours"
        unit = "mAh" if column == "battery_mah" else localized(msg, "hours", "ساعة")
        known = [p for p in products if p.get(column) is not None]
        if known:
            maximum = max(p[column] for p in known)
            names = ", ".join(p["name"] for p in known if p[column] == maximum)
            lead = localized(msg, f"Best listed battery: **{names}** ({maximum:g} {unit}).",
                             f"أعلى بطارية حسب الكتالوج: **{names}** ({maximum:g} {unit}).")
        else:
            lead = localized(msg, "Battery specs are unknown.", "مواصفات البطارية مش معروفة.")
    elif metric == "value" or (intent == "recommend" and metric is None):
        winner = next((p for p in products if p["price_egp"] is not None), None)
        if winner:
            reasons = ", ".join(winner["reasons"])
            lead += " " + localized(msg, f"Best value by our score: **{winner['name']}**.",
                                    f"أفضل قيمة حسب التقييم: **{winner['name']}**.")
            if reasons:
                lead += f" ({reasons})"
    lines = [item for item in (note, lead) if item]
    for product in products:
        amount = product["price_egp"]
        price = localized(msg, "Price unavailable", "السعر غير متاح") if amount is None else localized(
            msg, f"EGP {amount:,}", f"{amount:,} جنيه")
        lines.append(f"• {product['name']}: {price}")
    if any(not p.get("price_url") for p in products):
        lines.append(localized(msg, "Unsourced prices are demo values.", "الأسعار من غير مصدر بيانات تجريبية."))
    lines.append(localized(msg, f"Catalog snapshot ({last_updated}); not live prices.",
                           f"دي أسعار من الكتالوج بتاريخ {last_updated}، مش أسعار لحظية."))
    return {"reply": "\n".join(lines), "catalog_last_updated": last_updated}
