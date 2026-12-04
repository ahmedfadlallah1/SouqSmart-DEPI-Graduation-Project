"""Request parsing, catalog selection and deterministic answers."""
import json
import re

from app.agent import llm
from app.agent.prompts import UNDERSTAND_PROMPT
from app.agent.price_check import catalog_price, find_unknown_prices, focused_price_sources, with_catalog_price
from app.catalog_offer import is_orderable
from app.config import CATEGORIES
from app.tools.compare import compare_products, recommend_products
from app.tools.scoring import SPEC_RULES, rank_products
from app.tools.search import find_products_by_name, find_products_by_ids, search_products

PRIORITY_NAMES = {name for rules in SPEC_RULES.values() for name in rules}
CATEGORIES_AR = {"phones": "موبايلات", "laptops": "لابتوبات", "headphones": "سماعات"}
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٬٫", "01234567890123456789,.")

COMPARISON_WORDS = re.compile(r"\bcompar(?:e|ison)\b|قارن|مقارنة", re.I)
REFERENCES = re.compile(
    r"\b(them|these|those|of the (two|three|four))\b|منهم|فيهم|من دول|التلات[هة]|الثلاث[هة]|الاتنين|المنتجات دي", re.I
)
PURCHASE = re.compile(r"\b(?:buy|purchase|recommend|order|should I get)\b|اشتري|اشتريه|تنصح|اطلب|للشراء", re.I)
QUESTION = re.compile(r"\b(which|who|what|one)\b|مين|انهي|ايه|اي واحد|ايهم|كام", re.I)
METRICS = {
    "value": re.compile(r"\b(best value|value for money)\b|افضل قيم[هة]|قيم[هة] مقابل"),
    "battery": re.compile(r"\b(batter(?:y|ies)|mah)\b|(?:ال)?بطاري\w*"),
    "ram": re.compile(r"\bram\b|\b(?:ال)?رام\b|ذاكر[هة] عشوائي"),
    "storage": re.compile(r"\bstorage\b|تخزين"),
    "camera": re.compile(r"\bcamera\b|كاميرا"),
    "price": re.compile(r"\b(pric\w*|costs?)\b|(?:ال)?اسعار|(?:ال)?سعر\w*|تكلف[هة]"),
}
PRICE_LOW = re.compile(r"\b(cheapest|least expensive|most affordable|lower cost)\b|ارخص|اوفر")
PRICE_HIGH = re.compile(r"\b(priciest|(?:most|more) expensive|higher cost)\b|اغل[ىي]")
LOW = re.compile(r"\b(small(?:er|est)|low(?:er|est)|least|short(?:er|est)|less|minimum)\b|اقل|اصغر|اقصر|اضعف")
HIGH = re.compile(r"\b(big(?:ger|gest)|larg(?:er|est)|high(?:er|est)|long(?:er|est)|most|maximum|best)\b|اكبر|اعل[ىي]|اكثر|اطول|اقو[ىي]")
AR_NORMALIZE = str.maketrans("أإآى", "اااي")
AR_NUMBERS = str.maketrans("0123456789,.", "٠١٢٣٤٥٦٧٨٩٬٫")
RANGE = re.compile(r"(?:من|between|from)\s*([\d,.]+)\s*(ألف|الف|آلاف|k)?\s*(?:ل(?:حد)?|إلى|الى|لـ|and|to|[-–])\s*([\d,.]+)\s*(ألف|الف|آلاف|k)?", re.I)


def ar(text):
    return bool(re.search("[\u0600-\u06ff]", text))


def localized(text, english, arabic):
    return arabic if ar(text) else english


def to_positive_price(value):
    if isinstance(value, bool):
        return None
    try:
        num = float(str(value).translate(DIGITS).replace(",", ""))
        return (int(num) if num.is_integer() else num) if 0 < num < 100_000_000 else None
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
            "min_price": to_positive_price(data.get("min_price")),
            "max_price": to_positive_price(data.get("max_price")),
            "brands": clean_text_list(data.get("brands"), 5),
            "priorities": [n for n in clean_text_list(data.get("priorities"), 5) if n in PRIORITY_NAMES],
            "required": [n for n in clean_text_list(data.get("required"), 5) if n == "noise_cancelling"],
            "needs_text": data["needs_text"].strip()[:200] if isinstance(data.get("needs_text"), str) else None,
        },
    }



def normalize_question(text):
    return re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text.lower()).translate(AR_NORMALIZE)


def requested_measure(text):
    """Extract the metric and operation independently of the saved product set."""
    text = normalize_question(text)
    explicit_low, explicit_high = PRICE_LOW.search(text), PRICE_HIGH.search(text)
    if explicit_low and explicit_high:
        return "price", "list"
    if explicit_low or explicit_high:
        return "price", "min" if explicit_low else "max"
    metric = next((name for name, pattern in METRICS.items() if pattern.search(text)), None)
    lo, hi = LOW.search(text), HIGH.search(text)
    if metric == "value":
        return metric, "max"
    return metric, ("min" if lo else "max") if metric and bool(lo) != bool(hi) else "list"


def _without_explicit_names(message, spans):
    for start, end, _ in sorted(spans, reverse=True):
        message = message[:start] + " " + message[end:]
    return message


def _all_names_explicit(message):
    text = normalize_question(message)
    text = re.sub(r"\b(compare|and|vs|versus|between|of|for|in|terms|the|their|by)\b|قارن|مقارنة|بين|(?<!\w)و(?!\w)", " ", text)
    for pattern in METRICS.values():
        text = pattern.sub(" ", text)
    for pattern in (LOW, HIGH, PRICE_LOW, PRICE_HIGH):
        text = pattern.sub(" ", text)
    return not re.search(r"\w", text)


def understand_request(state):
    msg = state["user_message"]
    saved = state["preferences"]
    question = normalize_question(msg)
    metric, operation = requested_measure(msg)
    named_comparison = bool(COMPARISON_WORDS.search(msg))
    price_question = bool(metric == "price" or re.search(r"\bhow much\b|بكام|بكم", question))
    if named_comparison or price_question:
        # Exact names take precedence over references to a previous comparison.
        spans = []
        catalog = search_products()
        for product in sorted(catalog, key=lambda p: -len(p["name"])):
            for match in re.finditer(r"(?:(?<!\w)|(?<=و))" + re.escape(product["name"]) + r"(?!\w)", msg, re.I):
                if not any(match.start() < end and start < match.end() for start, end, _ in spans):
                    spans.append((match.start(), match.end(), product["name"]))
        if price_question and not named_comparison and not spans:
            # A product's unique brandless model spelling is also a safe exact match.
            aliases = {}
            for product in catalog:
                prefix = product["brand"] + " "
                if product["name"].casefold().startswith(prefix.casefold()):
                    alias = product["name"][len(prefix):].casefold()
                    aliases.setdefault(alias, []).append(product["name"])
            for alias, names in sorted(aliases.items(), key=lambda item: -len(item[0])):
                if len(names) == 1 and (match := re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", msg, re.I)):
                    if not any(match.start() < end and start < match.end() for start, end, _ in spans):
                        spans.append((match.start(), match.end(), names[0]))
        remaining = _without_explicit_names(msg, spans)
        if named_comparison and len(spans) >= 2 and _all_names_explicit(remaining):
            metric, operation = requested_measure(remaining)
            return {"intent": "compare", "preferences": saved, "metric": metric, "operation": operation,
                    "product_names": [name for _, _, name in sorted(spans)]}
        if price_question and len(spans) == 1 and not named_comparison and not re.search(
            r"\b(?:recommend|under|below|within|budget|between|worth|versus|vs|and)\b|ميزاني|تحت|اقل من|غيره|ولا",
            normalize_question(remaining),
        ):
            return {"intent": "compare", "preferences": saved, "metric": "price", "operation": "list",
                    "product_names": [spans[0][2]]}

    # A purchase question about a previous set is not an informational
    # comparison, even if it asks for the lowest listed price.
    if state.get("product_ids") and REFERENCES.search(question) and PURCHASE.search(question):
        return {"intent": "follow_up", "metric": metric or "value",
                "operation": operation if metric else "max", "purchase_only": True, "preferences": saved}

    # A bare directional question can refer to the last selection. A new
    # search or a request with a budget should still use the normal parser.
    bare = not re.search(r"\d|\b(?:recommend|show|find|under|buy|phones?|laptops?|headphones?)\b|رشح|عايز|عاوز|موبايل|سماعه|لابتوب|ميزانيه|تحت", question)
    if metric and (REFERENCES.search(question) or (bare and (
            QUESTION.search(question) or operation != "list" or METRICS[metric].fullmatch(question.strip(" ؟?!."))))):
        if state.get("product_ids"):
            return {"intent": "follow_up", "metric": metric, "operation": operation, "preferences": saved}
        if REFERENCES.search(question) or operation != "list":
            return {"intent": "other", "preferences": saved, "reply": localized(
                msg, "Which products do you mean? Compare or search for them first.",
                "تقصد أنهي منتجات؟ ابعت أسماءهم أو قارن بينهم الأول.")}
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
        if price_question and len(result["product_names"]) == 1:
            # The parser may identify a less exact model spelling. Resolve it
            # through the catalog rather than passing along a model-written price.
            result.update(intent="compare", preferences=saved, metric="price", operation="list")
            return result
        if price_question and find_unknown_prices(result["reply"], ()):
            result["reply"] = localized(msg, "I don't have a verified catalog price for that. Which exact model do you mean?",
                                       "مفيش عندي سعر موثّق في الكتالوج. تقصد أنهي موديل بالضبط؟")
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
        lo, hi = to_positive_price(low), to_positive_price(high)
        if lo and hi:
            prefs["min_price"] = lo * (1000 if a or (b and lo < 1000) else 1)
            prefs["max_price"] = hi * (1000 if b else 1)
    if prefs["min_price"] and prefs["max_price"] and prefs["min_price"] > prefs["max_price"]:
        return {"intent": "other", "preferences": saved, "reply": localized(
            msg, "The minimum price is higher than the maximum price.",
            "أقل سعر أكبر من أعلى سعر. ظبّط حدود الميزانية وجرب تاني.")}
    if re.search(r"(?:must|mandatory|required|لازم|ضروري|شرط).*(?:noise.cancell|ANC|عزل)", msg, re.I):
        prefs["required"] = list(dict.fromkeys([*(prefs["required"] or []), "noise_cancelling"]))
    result.update(metric=metric, operation=operation)
    if intent == "recommend" and prefs["category"] is None:
        result.update(intent="other", reply=localized(msg, "Are you looking for phones, laptops or headphones?",
                                                      "بتدور على موبايل ولا لابتوب ولا سماعة؟"))
    elif intent == "compare" and price_question and not named_comparison and len(result["product_names"]) == 1:
        result.update(metric="price", operation="list")
    elif intent == "compare" and len(result["product_names"]) < 2:
        result.update(intent="other", reply=localized(msg, "Which products would you like to compare?",
                                                      "عايز تقارن بين أنهي منتجات؟"))
    return result


def search_catalog(state):
    p, msg = state["preferences"], state["user_message"]
    price_extreme = state.get("metric") == "price" and state.get("operation") in ("min", "max")
    if price_extreme:
        matches = search_products(p["category"], max_price=p["max_price"], min_price=p["min_price"],
                                  brands=p["brands"], required=p["required"], orderable_only=True)
    else:
        matches = recommend_products(p["category"], max_price=p["max_price"], min_price=p["min_price"],
            brands=p["brands"], priorities=p["priorities"], needs_text=p["needs_text"], required=p["required"])["products"]
    note = ""
    products = [with_catalog_price(product) for product in matches if is_orderable(product)]
    if not products:
        details = []
        if p["min_price"] or p["max_price"]:
            details.append(localized(msg, "price range", "حدود السعر"))
        if p["required"]:
            details.append(localized(msg, "required noise cancelling", "عزل الضوضاء الإلزامي"))
        if p["brands"]:
            details.append(localized(msg, "selected brands", "الماركات المحددة"))
        note = localized(msg, "No products confirmed in stock with a verified price match these filters", "لا توجد منتجات مؤكدة التوفر بسعر متحقق منه تطابق هذه الفلاتر")
        if details:
            note += ": " + ", ".join(details)
        note += "."
    if price_extreme:
        return {"products": products, "comparison": None, "search_message": note, "presentation": "text"}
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
        if state.get("purchase_only"):
            products = [product for product in products if is_orderable(product)]
            if not products:
                return {"products": [], "comparison": None, "search_message": localized(
                    msg, "None of these products are confirmed in stock with a verified price.",
                    "لا يوجد من هذه المنتجات ما تأكد توفره بسعر متحقق منه.")}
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
    products = [with_catalog_price(product) for product in products]
    note = ""
    if missing:
        names = ", ".join(missing)
        note = localized(msg, f"I could not find: {names}.", f"ملقتش في الكتالوج: {names}.")
    if not products or len({product["category"] for product in products}) > 1:
        reason = localized(msg, "I can only compare products from the same category.",
                             "أقدر أقارن المنتجات لما تكون من نفس الفئة.")
        return {"products": [], "comparison": None, "search_message": note or reason}

    if state.get("metric"):
        # Keep catalog rows (in requested order) for conversation memory and analytics.
        # Focused answers never need value scores, product cards or a full comparison.
        return {"products": products, "comparison": None, "search_message": note, "presentation": "text"}
    ranked = rank_products(products, budget=p["max_price"], priorities=p["priorities"])
    return {"products": ranked, "comparison": compare_products(ranked) if len(ranked) > 1 else None,
            "search_message": note}


def format_number(message, number):
    shown = f"{number:,}" if isinstance(number, int) else f"{number:,.10f}".rstrip("0").rstrip(".")
    return shown.translate(AR_NUMBERS) if ar(message) else shown


def write_focused_answer(state):
    """Read this turn's requested field and direction from current catalog rows."""
    products, msg = state["products"], state["user_message"]
    metric, operation = state["metric"], state["operation"]
    category = products[0]["category"]
    labels = {
        "price": ("price", "سعر", "أقل سعر", "أعلى سعر"),
        "battery": ("battery", "البطارية", "أصغر بطارية", "أكبر بطارية"),
        "ram": ("RAM", "الرام", "أقل رام", "أعلى رام"),
        "storage": ("storage", "التخزين", "أقل سعة تخزين", "أعلى سعة تخزين"),
        "camera": ("camera resolution", "دقة الكاميرا", "أقل دقة كاميرا", "أعلى دقة كاميرا"),
    }
    if metric == "value":
        prefs = state["preferences"]
        eligible = rank_products([p for p in products if is_orderable(p)],
                                 budget=prefs["max_price"], priorities=prefs["priorities"])
        if not eligible:
            return localized(msg, "None of these products are confirmed in stock with a verified price.",
                             "لا يوجد من هذه المنتجات ما تأكد توفره بسعر متحقق منه.")
        score = eligible[0]["value_score"]
        names = localized(msg, ", ", " و").join(p["name"] for p in eligible if p["value_score"] == score)
        return localized(msg, f"Best value by our score: {names}.", f"أفضل قيمة حسب تقييمنا: {names}.")

    if metric == "price":
        column, unit = "price_egp", "EGP"
    elif spec := SPEC_RULES[category].get(metric):
        column, unit = spec["column"], spec["unit"]
    else:
        english, arabic, *_ = labels[metric]
        return localized(msg, f"The catalog does not list {english} for this category.",
                         f"الكتالوج مش بيسجل {arabic} للفئة دي.")

    def format_value(value):
        number = format_number(msg, value)
        if metric == "price":
            return localized(msg, f"EGP {number}", f"{number} جنيه")
        unit_ar = {"hours": "ساعة", "GB": "جيجا", "MP": "ميجابكسل"}.get(unit, unit)
        if metric == "ram":
            unit_ar += " رام"
        return number + " " + localized(msg, unit, unit_ar)

    known = [p for p in products if p.get(column) is not None]
    english, arabic, lowest, highest = labels[metric]
    if operation == "list":
        unavailable = localized(msg, "Price unavailable", "السعر غير متاح") if metric == "price" else localized(msg, "not listed", "مش متاح في الكتالوج")
        return "\n".join(f"{p['name']} — {format_value(p[column]) if p.get(column) is not None else unavailable}"
                         for p in products)
    if not known:
        return localized(msg, f"No {english} data is listed for these products.",
                         f"مفيش بيانات عن {arabic} للمنتجات دي في الكتالوج.")

    is_min = operation == "min"
    extreme = (min if is_min else max)(p[column] for p in known)
    winners = [p["name"] for p in known if p[column] == extreme]
    amount = format_value(extreme)
    label = lowest if is_min else highest
    english_rank = "Lowest" if is_min else "Highest"
    names = localized(msg, ", ", " و").join(winners)
    if len(winners) > 1:
        result = localized(msg, f"Tied for {english_rank.lower()} {english}: {names} ({amount}).",
                           f"{names} متعادلين في {label}: {amount} لكل واحد.")
    elif metric == "price":
        word = "أرخص" if is_min else "أغلى"
        result = localized(msg, f"{names} has the {english_rank.lower()} listed price: {amount}.",
                           f"{word} واحد هو {names}، وسعره {amount} حسب الكتالوج.")
    elif metric == "battery":
        group = "بين التلاتة" if len(known) == len(products) == 3 else "بين المنتجات دي"
        result = localized(msg, f"{names} has the {english_rank.lower()} listed battery spec: {amount}.",
                           f"{names} عنده {label} {group}، بسعة {amount}." if unit == "mAh" else
                           f"{names} عنده {'أقصر' if is_min else 'أطول'} مدة بطارية: {amount}.")
    else:
        result = localized(msg, f"{names} has the {english_rank.lower()} listed {english}: {amount}.",
                           f"{names} عنده {label}: {amount}.")
    if len(known) < len(products) or state["search_message"]:
        result = localized(msg, "Among products with available data: ", "من البيانات المتاحة: ") + result
    return result


def write_answer(state):
    """Never ask a model to associate amounts with products. Render the catalog rows directly."""
    products, msg = state["products"], state["user_message"]
    note = state["search_message"]
    if not products:
        return {"reply": note, "catalog_last_updated": None}
    last_updated = max(product["last_updated"] for product in products)
    metric, intent = state.get("metric"), state["intent"]
    if state.get("presentation") == "text":
        reply = write_focused_answer(state)
        return {"reply": "\n".join(filter(None, (note, reply))), "catalog_last_updated": last_updated,
                "price_sources": focused_price_sources(products, state["operation"]) if metric == "price" else []}
    lead = localized(msg, "Here are the best matches:", "دي الاختيارات اللي في الكتالوج:")
    if intent == "compare":
        lead = localized(msg, "Here's the catalog comparison:", "دي المقارنة من الكتالوج:")
    if metric == "value" or (intent == "recommend" and metric is None):
        winner = next((p for p in products if is_orderable(p)), None)
        if winner:
            reasons = ", ".join(winner["reasons"])
            lead += " " + localized(msg, f"Best value by our score: **{winner['name']}**.",
                                    f"أفضل قيمة حسب التقييم: **{winner['name']}**.")
            if reasons:
                lead += f" ({reasons})"
    lines = [item for item in (note, lead) if item]
    for product in products:
        amount = catalog_price(product)
        shown = format_number(msg, amount) if amount is not None else None
        price = localized(msg, "Price unavailable", "السعر غير متاح") if amount is None else localized(
            msg, f"EGP {shown}", f"{shown} جنيه")
        lines.append(f"• {product['name']}: {price}")
    if any(catalog_price(p) is not None and not p.get("price_url") for p in products):
        lines.append(localized(msg, "Unsourced prices are demo values.", "الأسعار من غير مصدر بيانات تجريبية."))
    lines.append(localized(msg, f"Catalog snapshot ({last_updated}); not live prices.",
                           f"دي أسعار من الكتالوج بتاريخ {last_updated}، مش أسعار لحظية."))
    return {"reply": "\n".join(lines), "catalog_last_updated": last_updated}
