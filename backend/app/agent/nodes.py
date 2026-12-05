"""Request parsing, catalog selection and deterministic answers."""
import json
import operator
import re
from decimal import Decimal

from app.agent import llm, live_offers
from app.agent.model_identity import _models, _normalized, has_explicit_model, model_spans, requested_models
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

STOCK = re.compile(r"\b(?:in stock|out of stock|stock status|availability|available to buy)\b|متوفر|متاح للشراء|متاح للطلب|في المخزون|نفد")
NOISE_CANCELLING = re.compile(
    r"\b(?:anc|(?:active )?noise[ -]cancel(?:l?ing|l?ation))\b|(?:عزل|الغاء) (?:ال)?ضوضاء|عزل الصوت"
)
LIFETIME = re.compile(r"\b(?:lasts? (?:longer|shorter|longest|shortest)|battery life|battery hours)\b|مده (?:ال)?بطاري")
DIFFERENCE = re.compile(r"\b(?:difference|by how (?:much|many))\b|الفرق|بفرق كام|فرق (?:في )?(?:ال)?سعر")
TOTAL = re.compile(r"\b(?:total|combined (?:price|cost)|altogether)\b|اجمالي|مجموع")
BUNDLE_BUDGET = re.compile(r"\b(?:afford (?:both|all)|enough for (?:both|all)|short by)\b|يكف\w*|ناقصني|تكفي")
BUDGET_AMOUNT = re.compile(r"(?:\b(?:egp|budget(?: is)?|i have)\s*|معايا\s*|ميزانيتي\s*)"
                           r"([\d,.]+)\s*(k\b|(?:ا?لاف|الف)\b)?")
PRICE_STATUS = re.compile(r"\b(?:verified|unverified|confirmed)\b|موثق|مؤكد")
CLAUSE = re.compile(r"[؟?؛;]\s*|\band\s+(?=(?:is|are|which|what|how|does|do|tell)\b)|\s+و(?=(?:هل|مين|انهي|ايه|كام))")
CONTEXT = re.compile(r"\b(?:both|same (?:two|three|four)|it|each one)\b|الاتنين|للاتنين|التلاته|دول|لكل واحد")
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
PRICE_LOW = re.compile(r"\b(cheap(?:er|est)|least expensive|most affordable|lower cost)\b|ارخص|اوفر")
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


def _name_spans(message, catalog, *, allow_aliases=True):
    names = {row["name"].lower(): row["name"] for row in catalog}
    if allow_aliases:
        aliases = {}
        for row in catalog:
            prefix = row["brand"] + " "
            if row["name"].lower().startswith(prefix.lower()):
                label = row["name"][len(prefix):].lower()
                aliases.setdefault(label, []).append(row["name"])
                # Product-line words are often omitted ("Anker Q30", "HP 15-fd0531nia").
                # Only shorten an alphanumeric model code and only when it stays unique.
                parts = label.split()
                if len(parts) > 1 and re.fullmatch(r"(?=.*[a-z])(?=.*\d)[a-z\d-]{3,}", parts[-1]):
                    aliases.setdefault(prefix.lower() + parts[-1], []).append(row["name"])
        names.update({a: values[0] for a, values in aliases.items() if len(values) == 1 and a not in names})
    spans = []
    for phrase, name in sorted(names.items(), key=lambda pair: -len(pair[0])):
        for match in re.finditer(r"(?:(?<!\w)|(?<=و))" + re.escape(phrase) + r"(?![\w-])", message, re.I):
            if not any(match.start() < end and start < match.end() for start, end, _ in spans):
                spans.append((match.start(), match.end(), name))
    return sorted(spans)


def _measures(question):
    """One clause may ask for several facts. Names are masked before parsing."""
    low_price, high_price = bool(PRICE_LOW.search(question)), bool(PRICE_HIGH.search(question))
    has_battery = bool(METRICS["battery"].search(question) or LIFETIME.search(question))
    price = low_price or high_price or METRICS["price"].search(question) or (
        not has_battery and re.search(r"\bhow much\b|بكام|بكم|كام جنيه", question))
    if low_price or high_price:
        directional = PRICE_LOW.sub(" ", PRICE_HIGH.sub(" ", question))
    else:
        directional = question
    lo, hi = bool(LOW.search(directional)), bool(HIGH.search(directional))
    op = ("min" if lo else "max") if lo != hi else "list"
    if price:
        price_op = ("min" if low_price else "max") if low_price != high_price else (op if not has_battery else "list")
        if price_op == "list" and PRICE_STATUS.search(question) and not STOCK.search(question):
            price_op = "status"
        yield "price", price_op
    if STOCK.search(question):
        yield "stock", "list"
    if has_battery:
        yield "battery", f"difference_{op}" if DIFFERENCE.search(question) and op in ("min", "max") else op
    if NOISE_CANCELLING.search(question):
        yield "noise_cancelling", "list"
    for metric in ("ram", "storage", "camera", "value"):
        if METRICS[metric].search(question):
            yield metric, "max" if metric == "value" else op


def _focused_plan(message, catalog, saved_ids):
    # Strip names while retaining offsets, so connectors in a product name are not split.
    spans = _name_spans(message, catalog)
    # Normalization may remove diacritics; use unnormalized text for clause boundaries.
    raw = list(message)
    for start, end, _ in spans:
        raw[start:end] = " " * (end - start)
    masked_raw = "".join(raw)
    question = normalize_question(masked_raw)
    names = list(dict.fromkeys(name for _, _, name in spans))
    refs = REFERENCES.search(question) or CONTEXT.search(question)

    if TOTAL.search(question) or (refs and BUNDLE_BUDGET.search(question)):
        if len(names) >= 2 or (not names and refs and len(saved_ids) >= 2):
            amount = BUDGET_AMOUNT.search(question.translate(DIGITS))
            budget = to_positive_price(amount[1]) if amount else None
            if budget and amount[2]:
                budget *= 1000
            return [{"metric": "bundle", "operation": "list", "names": names, "budget": budget}]

    if not names and not saved_ids:
        return []
    if not names and (PURCHASE.search(question) or re.search(
        r"\b(?:recommend|show|find|under|budget|options)\b|رشح|ميزاني|عايز|عاوز|تحت", question
    )):
        return []  # categories/budgets are still handled by the recommendation workflow

    clauses = []
    start = 0
    for match in CLAUSE.finditer(masked_raw.lower()):
        clauses.append((start, match.start()))
        start = match.end()
    clauses.append((start, len(message)))
    plans = []
    for start, end in clauses:
        clause = normalize_question(masked_raw[start:end])
        measures = list(_measures(clause))
        if not measures:
            continue
        local_names = list(dict.fromkeys(name for left, _, name in spans if start <= left < end))
        local_refs = REFERENCES.search(clause) or CONTEXT.search(clause)
        if not local_names:
            # A reference before a newly named product points back, not forward.
            directional_question = QUESTION.search(clause) and any(op in ("min", "max") for _, op in measures)
            if not ((local_refs or directional_question) and saved_ids and start == 0 and len(clauses) > 1):
                local_names = names
        if not local_names and not (local_refs or (
            QUESTION.search(clause) and not re.search(r"\d", clause)
        )):
            continue
        if len(names) == 1 and COMPARISON_WORDS.search(question) and len(clauses) == 1:
            return []  # don't silently drop an unresolved comparison target
        for metric, operation in measures:
            plan = {"metric": metric, "operation": operation, "names": local_names}
            if plan not in plans:
                plans.append(plan)
    return plans


def report_progress(state, stage):
    callback = state.get("progress")
    if callback:
        callback(stage)


# A model named in a prohibition is not another requested product.
_NO_SUBSTITUTES = re.compile(
    r"(?:و?(?:لو|اذا)\s+(?:مش|غير)\s+(?:موجود|متاح)\s*[,،]?\s*)?"
    r"(?<!\w)(?:(?:ما\s*(?:تقترح|تقول|تعرض|ترشح|تجيب|تديني)ش|"
    r"لا\s+(?:تقترح|تعرض|ترشح))\b|"
    r"(?:من غير|بدون)\s+(?:اي\s+)?(?:بديل|بدائل|موديل\s+(?:تاني|اخر))|"
    r"(?:no|without)\s+(?:any\s+)?(?:alternatives?|substitutes?)|"
    r"(?:don't|do not|never)\s+(?:suggest|show|offer|recommend|substitute)\b)", re.I
)


def market_status_text(status, reason=None):
    if status == "unavailable":
        if reason in {"provider_quota", "local_quota"}:
            return ("Store search temporarily reached its request limit; no current price was verified.",
                    "بحث المتاجر وصل لحد الطلبات مؤقتًا. مفيش سعر حالي اتأكد.")
        return ("The external price source couldn't be checked right now; no current price was verified.",
                "اتعذّر فحص مصدر الأسعار الخارجي دلوقتي، ومفيش سعر حالي اتأكد.")
    if status == "empty":
        return ("I checked the sources but found no verified offer for this exact version.",
                "فحصت المصادر، لكن ملقتش عرض مؤكد للنسخة دي.")
    return {
        "disabled": ("Live store search is not enabled; I can't verify a current price.",
                     "بحث المتاجر مش مفعّل، فمقدرش أأكد سعر حالي."),
        "ambiguous": ("I found more than one version. Which exact version do you want?",
                      "لقيت أكتر من نسخة. اختار النسخة اللي تقصدها."),
        "results": ("I found offers for this exact version.", "لقيت عروض لنفس النسخة."),
    }[status]


def _with_target(result, request):
    return {**result, "target": request.query}


def external_lookup_answer(state, request, catalog_matches=()):
    msg = state["user_message"]
    result = _with_target(live_offers.search_live_offers(request, state.get("progress")), request)
    status = result["status"]
    english, arabic = market_status_text(status, result.get("reason"))
    if status != "results":
        english = f"{request.query} — {english}"
        arabic = f"{request.query} — {arabic}"
    if status == "results" and len(result.get("offers", [])) == 1:
        english, arabic = "I found one offer for this exact version.", "لقيت عرض واحد لنفس النسخة."
    if result.get("partial"):
        english += " The lookup didn't finish for every result."
        arabic += " البحث ما اكتملش لكل العروض."
    fallback = {}
    if status in ("unavailable", "empty") and len(catalog_matches) == 1:
        product = catalog_matches[0]
        amount = catalog_price(product)
        sources = focused_price_sources([product], "list")
        if (amount is not None and is_orderable(product) and sources and sources[0].get("checked_on")
                and (request.ram is None or product.get("ram_gb") == request.ram)):
            current = _price_amount(msg, amount)
            english += f" Catalog snapshot only: {product['name']} — {current}. This isn't a live price."
            arabic += f" حسب آخر تحقق في الكتالوج: {product['name']} بسعر {current}. ده مش سعر لحظي."
            fallback = {"price_sources": sources}
    return {"intent": "other", "presentation": "text", "reply": localized(msg, english, arabic),
            "external_search": result, "preferences": state["preferences"], **fallback}


_MARKET_SOURCE = re.compile(r"\b(?:online|web|internet|retailers?|stores?)\b|النت|الويب|(?:ال)?متجر|(?:ال)?متاجر|(?:ال)?محلات")
_CATALOG_SOURCE = re.compile(r"\b(?:catalog(?:ue)?|souqsmart)\b|كتالوج")
_TARGET_SEPARATOR = re.compile(r"[,،;؛]|\b(?:vs\.?|versus|and|then)\b|(?<!\w)و(?=\s|سعر|ال|اي|سامسونج|ريدمي|[a-z])")


def _comparison_targets(message):
    """Bound each model's storage, network and source to its own phrase."""
    question = _normalized(message)
    spans = list(model_spans(question))
    targets = []
    shared_prefix = question[:spans[0][2][0]] if spans else ""
    shared_market = _MARKET_SOURCE.search(shared_prefix)
    for index, (identity, _, (start, end)) in enumerate(spans):
        left = spans[index - 1][2][1] if index else 0
        right = spans[index + 1][2][0] if index + 1 < len(spans) else len(question)
        before = list(_TARGET_SEPARATOR.finditer(question, left, start)) if index else []
        after = _TARGET_SEPARATOR.search(question, end, right) if index + 1 < len(spans) else None
        segment = question[(before[-1].end() if before else left if not index else start):
                           (after.start() if after else right)]
        # Exclude accessory/condition requests and conflicting capacities.
        request = live_offers.model_request(segment)
        if request is None or request.key != identity:
            return []
        recorded = bool(_CATALOG_SOURCE.search(segment))
        external = bool(_MARKET_SOURCE.search(segment) or shared_market and not recorded)
        # Words on opposite sides of a single model can express conflicting
        # sources; let that target remain explicit/uncertain rather than swap.
        source = "both" if external and recorded else "market" if external else "catalog" if recorded else None
        target = (request, source)
        if target not in targets:
            targets.append(target)
    return targets


def _catalog_matches_target(request, catalog):
    matches = []
    for row in catalog:
        if request.key not in {key for key, _ in _models(_normalized(row["name"]))}:
            continue
        variant = row["name"] + " " + (row.get("spec_variant") or "")
        sizes, networks, _ = live_offers._variant(variant)
        if row.get("storage_gb"):
            sizes.add(row["storage_gb"])
        if request.storage is not None and sizes != {request.storage}:
            continue
        if request.network is not None and networks != {request.network}:
            continue
        if request.ram is not None and request.ram != row.get("ram_gb"):
            continue
        matches.append(row)
    return matches


def mixed_price_answer(state, catalog, targets):
    """Compare explicitly named phones without feeding provider facts to an LLM."""
    if len(targets) < 2:
        return None
    msg = state["user_message"]
    loc = lambda en, arabic: localized(msg, en, arabic)
    resolved = [(request, source, _catalog_matches_target(request, catalog))
                for request, source in targets]
    # Regular catalog-only comparisons retain their existing operations and
    # rendering. Explicit capacity/network on multiple targets must not be lost.
    if all(rows and source not in ("market", "both") for _, source, rows in resolved):
        # Keep the structured catalog comparison and its follow-up state when
        # exact scoping has not ruled out any of the catalog variants.
        _, previous_matches = requested_models(msg, catalog)
        if {row["id"] for row in previous_matches} == {
            row["id"] for _, _, rows in resolved for row in rows
        } and len({req.key for req, _, _ in resolved}) == len(resolved):
            return None
    if len(resolved) > 4:
        return {"intent": "other", "presentation": "text", "preferences": state["preferences"],
                "reply": loc("Compare up to four models at a time.", "قارن لحد أربع موديلات في المرة الواحدة.")}
    lines, sources, searches = [], [], []
    calls = 0
    for request, source, rows in resolved:
        label = request.query
        if source != "market" and (rows or source in ("catalog", "both")):
            price = catalog_price(rows[0]) if len(rows) == 1 else None
            if price is not None:
                row = rows[0]
                variant = row.get("spec_variant")
                name = row["name"] + (f" · {variant}" if variant else "")
                lines.append(f"{name} · " + loc("Catalog snapshot: ", "من الكتالوج: ") + _price_amount(msg, price))
                sources.extend(focused_price_sources(rows, "list"))
            elif len(rows) > 1:
                lines.append(f"{label} · " + loc("More than one catalog version. Specify capacity or network.",
                                                 "فيه أكتر من نسخة في الكتالوج. حدّد السعة أو الشبكة."))
            else:
                lines.append(f"{label} · " + loc("No verified catalog price for this version.",
                                                 "مفيش سعر موثّق للنسخة دي في الكتالوج."))
        if source in ("market", "both") or not rows and source != "catalog":
            if calls == 2:
                lines.append(f"{label} · " + loc("Ask separately to check this model in stores.",
                                                 "اسأل عن الموديل ده لوحده عشان أراجعه في المتاجر."))
                continue
            calls += 1
            result = _with_target(live_offers.search_live_offers(request, state.get("progress")), request)
            searches.append(result)
            status = result["status"]
            if status == "results":
                detail = (loc("One exact-version store offer below.", "عرض متجر واحد لنفس النسخة تحت.")
                          if len(result.get("offers", [])) == 1 else loc("Exact-version store offers below.", "عروض المتاجر لنفس النسخة تحت."))
            elif status == "ambiguous":
                detail = loc("Choose the exact version below.", "اختار النسخة اللي تقصدها من تحت.")
            elif status == "unavailable":
                detail = loc(*market_status_text(status, result.get("reason")))
            elif status == "disabled":
                detail = loc("Store search isn't available right now.", "بحث المتاجر مش متاح دلوقتي.")
            else:
                detail = loc(*market_status_text(status, result.get("reason")))
            lines.append(f"{label} · {detail}")
    metric, operation = requested_measure(msg)
    if searches and (operation != "list" or TOTAL.search(normalize_question(msg)) or BUNDLE_BUDGET.search(normalize_question(msg))):
        lines.append(loc("I won't rank or total catalog snapshots alongside store prices with different checks or shipping.",
                         "مش هرتّب أو أجمع سعر كتالوج مع عرض متجر لو وقت التحقق أو الشحن مختلف."))
    return {"intent": "other", "presentation": "text", "reply": "\n".join(lines),
            "preferences": state["preferences"], "price_sources": sources,
            **({"external_search": searches[0]} if len(searches) == 1
               else {"external_searches": searches} if searches else {})}


SCOPED = re.compile(r"قارناهم|قارنناهم|اللي قارنا|من اللي فوق|\b(?:among|of) (?:these|those|the ones we compared)\b")
ABOVE_BUDGET = re.compile(r"فوق (?:ال)?ميزاني|اعلي من (?:ال)?ميزاني|\b(?:above|over) (?:my |the )?budget\b")
ABOVE_BUDGET_REF = re.compile(r"فوقها|اعلي منها|اغلي منها|يتعداها|\b(?:above|over) (?:it|that|the limit)\b")
NEAREST = re.compile(r"اقرب|\b(?:closest|nearest|smallest shortfall)\b")
IGNORE_PRICE = re.compile(r"(?:بعيد[ًا]? عن|تجاهل|بغض النظر عن) (?:ال)?سعر|\b(?:ignoring|aside from|regardless of) (?:the )?price\b")
WINNER_REF = re.compile(r"(?:ال)?(?:ارخص|اوفر) (?:ده|دا|واحد|اختيار|جهاز)|(?:الجهاز|الموديل) الارخص|"
                        r"\b(?:the )?(?:cheapest|least expensive) (?:one|option|model|laptop|phone)\b")
BRAND_ALIASES = {"samsung": ("سامسونج", "سامسونغ"), "apple": ("ابل", "آبل"), "xiaomi": ("شاومي",),
                 "lenovo": ("لينوفو",), "hp": ("اتش بي",), "dell": ("ديل",), "asus": ("اسوس",),
                 "oppo": ("اوبو",), "realme": ("ريلمي",), "anker": ("انكر",), "sony": ("سوني",)}

_SCOPED_CATALOG = re.compile(r"من\s+(?:نفس\s+)?(?:اللي|(?:ال)?(?:تلات|ثلاث|اتنين|اربعه)|"
                             r"(?:ال)?(?:موبايل|لابتوب|سماع)\w*ين)|\b(?:from|among|of)\s+(?:the\s+)?(?:same\s+)?(?:two|three|four|them|those|these)\b")
_CATALOG_PICK = re.compile(r"عايز|عاوز|اختار|اختاري|رشح|هات|اقترح|ينفع|\b(?:pick|recommend|choose|suggest|want|need|show|give)\b")
_OTHER_ITEM = re.compile(r"(?:ال)?(?:تاني|ثاني)(?:ه|ة|ين)?\b|\bthe other(?: one)?\b|\bthe second(?: one| product)?\b")
_BUDGET_FIT = re.compile(r"داخل|خارج|يناسب|يكفي|اقدر اشتري|\b(?:fit|fits|within|afford|under|over)\b")
_AMOUNT_PART = r"(?:(?:egp|le|جنيه)\s*)?(\d+(?:[,\s]\d{3})*(?:\.\d+)?)\s*(k\b|(?:ا?لاف|الف)\b)?"
_STRICT_CAP = re.compile(r"(?:\b(?:under|below|less than)\b|(?<!\w)(?:تحت|اقل من|اقل مِن)(?!\w))\s*" + _AMOUNT_PART)
_INCLUSIVE_CAP = re.compile(
    r"(?:\b(?:up to|at most|no more than|not more than|maximum(?: of)?|cap(?: of)?|budget(?: is| of| to| at| now)?|within)\b"
    r"|(?:ب?حد\s*اقص[ىي]|(?:ب?سقف|لحد|حدود)(?!\w)|(?:ال)?ميزاني[هة](?:\s+دلوقتي)?|ميزانيتي|معايا))"
    r"\s*(?:ل\s*)?(?:[:=]\s*)?" + _AMOUNT_PART
)
_MIN_PRICE = re.compile(r"(?:\b(?:at least|minimum(?: of)?|no less than)\b|بحد ادني|على الاقل)\s*" + _AMOUNT_PART
                        + r"\s*(?:egp\b|جنيه|le\b)")
_PICK_CATEGORIES = {
    "phones": re.compile(r"موبايل|تليفون|هاتف|\b(?:smartphones?|phones?)\b"),
    "laptops": re.compile(r"لابتوب|لاب توب|\b(?:notebooks?|laptops?)\b"),
    "headphones": re.compile(r"سماع[هة]|سماعات|\b(?:earbuds?|headphones?|headsets?)\b"),
}
_COUNT_VALUE = {
    "one": 1, "single": 1, "واحد": 1, "واحده": 1, "two": 2, "اتنين": 2, "اثنين": 2,
    "three": 3, "تلاته": 3, "ثلاثه": 3, "four": 4, "اربعه": 4, "five": 5, "خمسه": 5,
}
_PICK_COUNT = re.compile(
    r"(?<!\w)(one|single|two|three|four|five|واحده?|اتنين|اثنين|تلاته|ثلاثه|اربعه|خمسه|[1-9])"
    r"\s*(?:بس|فقط|only|just|سماع[هة]|سماعات|منتج|اختيار|موديل|لابتوب|موبايل|"
    r"headphones?\b|earbuds?\b|options?\b|products?\b|models?\b|picks?\b|phones?\b|laptops?\b|من\s+(?:نفس\s+)?ال|of\s+(?:the|those|them|these)\b)"
)
_NON_MONEY_UNIT = re.compile(r"\s*(?:gb\b|gib\b|جيجا|ساع[هة]|hours?\b|mah\b|مللي\s*امبير|mp\b|ميجابكسل)")
_SPEC_LIMIT = re.compile(
    r"(?:(?P<before>\bram\b|(?:ال)?رام|\bstorage\b|(?:ال)?تخزين|\bbattery\b|(?:ال)?بطاري[هة])\s*)?"
    r"(?P<operator>at least|at most|more than|less than|minimum(?: of)?|maximum(?: of)?|"
    r"على الاقل|حد ادني|حد اقصي|اكتر من|اكثر من|اقل من|تحت|فوق)\s*"
    r"(?P<amount>\d+(?:\.\d+)?)\s*(?P<unit>gb\b|gib\b|جيجا(?:بايت)?|hours?\b|ساع[هة]|mah\b|مللي\s*امبير)"
    r"(?:\s*(?P<after>\bram\b|(?:ال)?رام|\bstorage\b|(?:ال)?تخزين|\bbattery\b|(?:ال)?بطاري[هة]))?"
)
_SPEC_OPERATIONS = {">": operator.gt, "<": operator.lt, ">=": operator.ge, "<=": operator.le}


def _parse_cap_amount(match):
    amount = to_positive_price(re.sub(r"\s+", "", match[1]))
    return amount * (1000 if match[2] else 1) if amount else None


def _catalog_limit(question):
    """Return (amount, inclusive); a bare saved budget is inclusive."""
    question = normalize_question(question).translate(DIGITS)
    candidates = [(match.start(), _parse_cap_amount(match), inclusive)
                  for pattern, inclusive in ((_STRICT_CAP, False), (_INCLUSIVE_CAP, True))
                  for match in pattern.finditer(question)
                  if not _NON_MONEY_UNIT.match(question, match.end())]
    if candidates:
        _, amount, inclusive = max(candidates, key=lambda item: item[0])
        return amount, inclusive
    return None, True


def _scoped_pick(msg, question, ids, prefs):
    """Select from the user's scope, then use that exact set in text and sources."""
    if not _CATALOG_PICK.search(question) or COMPARISON_WORDS.search(question):
        return None
    scoped = bool(SCOPED.search(question) or REFERENCES.search(question) or _SCOPED_CATALOG.search(question))
    category_candidates = [category for category, pattern in _PICK_CATEGORIES.items() if pattern.search(question)]
    category = category_candidates[0] if len(category_candidates) == 1 else None
    budget, inclusive = _catalog_limit(question)
    question_digits = question.translate(DIGITS)
    if count_match := _PICK_COUNT.search(question_digits):
        word = count_match[1]
        count = int(word) if word.isdecimal() else _COUNT_VALUE[word]
    else:
        count = None
    noise = bool(NOISE_CANCELLING.search(question))
    need_verified = PRICE_STATUS.search(question)
    specs = []
    for match in _SPEC_LIMIT.finditer(question_digits):
        label = match["after"] or match["before"] or ""
        unit = match["unit"]
        if unit.startswith(("hour", "ساع")):
            column = "battery_hours"
        elif unit.startswith(("mah", "مللي")):
            column = "battery_mah"
        elif METRICS["ram"].search(label):
            column = "ram_gb"
        elif METRICS["storage"].search(label):
            column = "storage_gb"
        else:
            continue
        operator = match["operator"]
        op = (">" if operator in {"more than", "اكتر من", "اكثر من", "فوق"} else
              "<" if operator in {"less than", "اقل من", "تحت"} else
              "<=" if operator in {"at most", "حد اقصي"} or operator.startswith("maximum") else ">=")
        specs.append((column, float(match["amount"]), op))
    if not (budget or count or noise or need_verified or specs):
        return None
    # This intentionally does not take a new generic request back to old IDs.
    # Only explicit references or explicit catalog model names create that scope.
    explicit = has_explicit_model(msg)
    if explicit:
        full_catalog = search_products()
        missing, exact = requested_models(msg, full_catalog)
        if missing:
            return None  # leave unavailable/mismatched identities to exact-model routing
        names = {span[2] for span in _name_spans(msg, full_catalog)}
        rows = [row for row in full_catalog if row["name"] in names] or exact
        if not rows:
            return None
    elif scoped:
        rows = find_products_by_ids(ids)
    else:
        return None

    cap = budget or prefs.get("max_price")
    minimum = _parse_cap_amount(min_price) if (min_price := _MIN_PRICE.search(question_digits)) else prefs.get("min_price")
    anc_not_wanted = re.search(r"(?:من غير|بدون|مش عايز|\b(?:without|no)\b)\s*(?:ال)?(?:anc|عزل|noise)", question)
    eligible = []
    for row in rows:
        price = catalog_price(row)
        if price is None or not is_orderable(row) or (category and row["category"] != category):
            continue
        if noise and row.get("noise_cancelling") != (0 if anc_not_wanted else 1):
            continue
        if cap is not None and (price > cap or (not inclusive and price == cap)):
            continue
        if minimum is not None and price < minimum:
            continue
        if any((value := row.get(column)) is None or not _SPEC_OPERATIONS[op](value, limit)
               for column, limit, op in specs):
            continue
        eligible.append(row)
    selected = sorted(eligible, key=lambda row: (catalog_price(row), row["name"]))[:count or 3]
    if not selected:
        return localized(msg, "I couldn't verify an available catalog product that meets all those conditions.",
                          "ملقتش اختيار متاح في الكتالوج بسعر مؤكد وبيحقق كل الشروط دي."), []
    lines = []
    for row in selected:
        line = f"{row['name']} — {_price_amount(msg, catalog_price(row))}"
        if row.get("price_store"):
            line += f" · {row['price_store']}"
        if noise:
            line += localized(msg, " · without ANC" if anc_not_wanted else " · with ANC",
                              " · بدون عزل نشط" if anc_not_wanted else " · فيه عزل نشط")
        lines.append(line)
    if count and len(selected) < count:
        lines.append(localized(msg, f"Only {len(selected)} confirmed products meet all your conditions.",
                               f"عدد الاختيارات المؤكدة المطابقة للشروط: {format_number(msg, len(selected))}."))
    return "\n".join(lines), selected


def _cheapest_and_other_budget(msg, question, rows, saved_budget):
    """Answer both clauses even when one of the two prices isn't verified."""
    if not (PRICE_LOW.search(question) and _OTHER_ITEM.search(question) and _BUDGET_FIT.search(question)):
        return None
    budget, inclusive = _catalog_limit(question)
    budget = budget or saved_budget
    if budget is None:
        return None
    if len(rows) != 2:
        return localized(msg, "Which two products should I check?", "تقصد أنهي منتجين بالضبط؟"), []
    a, b = rows
    pa, pb = catalog_price(a), catalog_price(b)
    loc = lambda en, rtl: localized(msg, en, rtl)
    money = lambda value: _price_amount(msg, value)
    if pa is None or pb is None:
        lead = loc("I can't tell which is cheaper because not both prices are verified.",
                   "مقدرش أحدد الأرخص لأن مش كل الأسعار مؤكدة.")
        checked = rows
    elif pa == pb:
        lead = loc(f"Both products tie at {money(pa)}.", f"الاتنين نفس السعر: {money(pa)} لكل واحد.")
        checked = rows
    else:
        winner, other = (a, b) if pa < pb else (b, a)
        price = money(catalog_price(winner))
        lead = loc(f"{winner['name']} is cheaper at {price}.", f"{winner['name']} أرخص بـ{price}.")
        checked = [other]
    lines = [lead]
    for row in checked:
        price = catalog_price(row)
        if price is None:
            lines.append(loc(f"{row['name']}: no verified price, so I can't check the budget.",
                             f"{row['name']}: مفيش سعر مؤكد، فمقدرش أقول إذا كان داخل الميزانية."))
            continue
        fits = price <= budget if inclusive else price < budget
        verdict = loc("within the budget" if fits else "over the budget limit",
                      "داخل الميزانية" if fits else "خارج الميزانية")
        lines.append(loc(f"{row['name']} costs {money(price)}, so it is {verdict} ({money(budget)}).",
                         f"{row['name']} بـ{money(price)}، فده {verdict} ({money(budget)})."))
    return "\n".join(lines), rows


def _budget_ceiling(question):
    text = question.translate(DIGITS)
    match = BUDGET_AMOUNT.search(text)
    if not match:
        match = re.search(r"(?:الميزاني[هة](?: دلوقتي)?|(?:حد|سقف) (?:ال)?ميزاني[هة]|حد اقصي|تحت|لحد|"
                          r"\b(?:under|up to|budget(?: now)?|no more than)\b)\s*(?:is\s*|egp\s*|[:=]\s*)?"
                          r"([\d,.]+)\s*(k\b|(?:ا?لاف|الف)\b)?", text)
    if not match:
        return None
    amount = to_positive_price(match[1])
    return amount * (1000 if match[2] else 1) if amount else None


def _catalog_price_gap(state, pair):
    msg = state["user_message"]
    result = {"intent": "other", "presentation": "text", "preferences": state["preferences"]}
    if len(pair) != 2:
        result["reply"] = localized(msg, "Which two products should I use to calculate the price difference?",
                                    "تحب أحسب فرق السعر بين أنهي منتجين بالضبط؟")
        return result
    prices = [catalog_price(p) for p in pair]
    if any(price is None for price in prices):
        missing = localized(msg, ", ", "، ").join(p["name"] for p, price in zip(pair, prices) if price is None)
        result["reply"] = localized(msg, f"I can’t calculate the difference: no verified price for {missing}.",
                                    f"مقدرش أحسب الفرق لأن سعر {missing} مش مؤكد.")
        return result
    gap = _price_amount(msg, abs(Decimal(str(prices[0])) - Decimal(str(prices[1]))))
    a, b = (p["name"] for p in pair)
    result["reply"] = localized(msg, f"The price difference between {a} and {b} is {gap}.",
                                f"فرق السعر بين {a} و{b} هو {gap}.")
    result["price_sources"] = focused_price_sources(pair, "list")
    return result


def _catalog_followup(state, question):
    """Answer scope-sensitive arithmetic and specs without asking the model to choose a new set."""
    msg, prefs = state["user_message"], state["preferences"]
    ids = state.get("product_ids", [])
    has_model = has_explicit_model(msg)
    if live_offers.explicitly_external(msg):
        return None

    def answer(reply, rows=()):
        return {"intent": "other", "presentation": "text", "reply": reply, "preferences": prefs,
                "price_sources": focused_price_sources(rows, "list") if rows else []}

    def shown(amount):
        return _price_amount(msg, amount)

    above_budget = ABOVE_BUDGET.search(question) or (prefs.get("max_price") and ABOVE_BUDGET_REF.search(question))
    if NEAREST.search(question) and above_budget and not has_model:
        budget = _budget_ceiling(question) or prefs.get("max_price")
        if not budget:
            return answer(localized(msg, "What’s your maximum budget?", "ميزانيتك كام بالضبط؟"))
        if SCOPED.search(question) or REFERENCES.search(question):
            rows = find_products_by_ids(ids)
        elif prefs.get("category"):
            rows = search_products(prefs["category"], brands=prefs.get("brands"), required=prefs.get("required"),
                                   orderable_only=True)
        else:
            return answer(localized(msg, "Which category should I check?", "بتدور على موبايل ولا لابتوب ولا سماعة؟"))
        rows = [p for p in rows if is_orderable(p) and catalog_price(p) is not None and catalog_price(p) > budget]
        if not rows:
            return answer(localized(msg, "I couldn’t verify an available option above that budget.",
                                     "ملقتش اختيار متاح بسعر مؤكد فوق الميزانية دي."))
        amount = min(catalog_price(p) for p in rows)
        nearest = [p for p in rows if catalog_price(p) == amount]
        names = localized(msg, ", ", "، ").join(p["name"] for p in nearest)
        gap = shown(Decimal(str(amount)) - Decimal(str(budget)))
        return answer(localized(msg, f"Closest above your budget: {names}, at {shown(amount)}. That’s {gap} over {shown(budget)}.",
                                f"أقرب اختيار فوق ميزانيتك: {names} بسعر {shown(amount)}. ده أعلى من ميزانيتك ({shown(budget)}) بـ{gap}."), nearest)

    if not has_model and ids and (SCOPED.search(question) or REFERENCES.search(question) or _SCOPED_CATALOG.search(question)
                                  or _OTHER_ITEM.search(question)):
        if compound := _cheapest_and_other_budget(msg, question, find_products_by_ids(ids), prefs.get("max_price")):
            return answer(*compound)
    if selection := _scoped_pick(msg, question, ids, prefs):
        return answer(*selection)

    if not ids or has_model:
        return None
    scoped_budget = _budget_ceiling(question) or prefs.get("max_price")
    if scoped_budget and (SCOPED.search(question) or REFERENCES.search(question)) and not (
            TOTAL.search(question) or BUNDLE_BUDGET.search(question)):
        budget = scoped_budget
        if re.search(r"ميزاني|معايا|\bbudget\b|يدخل|يناسب|\bafford\b", question):
            rows = find_products_by_ids(ids)
            eligible = sorted((p for p in rows if is_orderable(p) and catalog_price(p) is not None
                               and catalog_price(p) <= budget), key=catalog_price)
            if not eligible:
                return answer(localized(msg, f"None of the products we compared is confirmed available at {shown(budget)} or less.",
                                        f"مفيش منتج من اللي قارناهم متاح بسعر مؤكد في حدود {shown(budget)}."))
            lines = "\n".join(f"{p['name']} — {shown(catalog_price(p))}" for p in eligible)
            return answer(localized(msg, f"From the products we compared, these are available within {shown(budget)}:",
                                    f"من المنتجات اللي قارناها، دي الاختيارات المتاحة في حدود {shown(budget)}:") + "\n" + lines, eligible)

    if DIFFERENCE.search(question) and METRICS["price"].search(question):
        rows = find_products_by_ids(ids)
        by_brand = []
        for row in rows:
            brand = normalize_question(row["brand"])
            names = (brand, *BRAND_ALIASES.get(brand, ()))
            if any(re.search(r"(?<!\w)(?:ال)?" + re.escape(normalize_question(name)) + r"(?!\w)", question) for name in names):
                by_brand.append(row)
        pair = by_brand or rows
        return _catalog_price_gap(state, pair)

    if WINNER_REF.search(question) and any(METRICS[m].search(question) for m in ("ram", "storage", "battery", "camera")):
        rows = find_products_by_ids(ids)
        # If we just discussed a single named winner, retain that model even after
        # a catalog refresh or a previous cheapest calculation on a named subset.
        history = state.get("history", [])
        previous = history[-1].get("content", "") if history and history[-1].get("role") == "assistant" else ""
        prior_names = {span[2] for span in _name_spans(previous, rows, allow_aliases=False)}
        prior = [row for row in rows if row["name"] in prior_names]
        previous_is_winner = bool(PRICE_LOW.search(normalize_question(previous)) or
                                  re.search(r"\blowest listed price\b", previous, re.I))
        known = [row for row in rows if catalog_price(row) is not None]
        cheapest = min(map(catalog_price, known), default=None)
        winners = prior if previous_is_winner and len(prior) == 1 else [
            row for row in known if catalog_price(row) == cheapest
        ]
        if len(winners) != 1:
            return answer(localized(msg, "Which model do you mean? I can’t identify a single cheapest model from these prices.",
                                    "تقصد أنهي موديل؟ الأسعار دي مش بتحدد موديل واحد باعتباره الأرخص."))
        winner = winners[0]
        lines = []
        for metric, en, arabic in (("ram", "RAM", "الرام"), ("storage", "Storage", "التخزين"),
                                    ("battery", "Battery", "البطارية"), ("camera", "Camera", "الكاميرا")):
            if not METRICS[metric].search(question):
                continue
            spec = SPEC_RULES[winner["category"]].get(metric)
            value = winner.get(spec["column"]) if spec else None
            unit = localized(msg, spec["unit"], {"GB": "جيجا", "MP": "ميجابكسل", "hours": "ساعة"}.get(spec["unit"], spec["unit"])) if spec else ""
            formatted = f"{format_number(msg, value)} {unit}" if value is not None else localized(msg, "not listed", "مش مسجّل في الكتالوج")
            lines.append(f"{localized(msg, en, arabic)}: {formatted}")
        return answer(winner["name"] + "\n" + "\n".join(lines))

    if IGNORE_PRICE.search(question) and (REFERENCES.search(question) or CONTEXT.search(question)):
        plans = [(metric, operation) for metric, operation in _measures(IGNORE_PRICE.sub(" ", question))
                 if metric not in ("price", "value", "stock")]
        rows = find_products_by_ids(ids)
        if plans and rows:
            reply, _ = _render_focused_queries({**state, "products": rows, "search_message": "",
                "focused_queries": [{"metric": metric, "operation": operation, "names": []}
                                    for metric, operation in plans]})
            return answer(reply)
    return None


def understand_request(state):
    msg = state["user_message"]
    saved = state["preferences"]
    question = normalize_question(msg)
    if prohibition := _NO_SUBSTITUTES.search(question):
        # Keep only the requested part: excluded models must never enter retrieval.
        target = question[:prohibition.start()].strip(" ،,.;؛")
        if not _CATALOG_SOURCE.search(target):
            if request := live_offers.model_request(target):
                report_progress(state, "catalog")
                return external_lookup_answer(state, request)
            parts = _comparison_targets(target)
            if len(parts) > 1:
                if answer := mixed_price_answer(state, search_products(), parts):
                    return answer
        # Non-phone catalog models can use the exact names already in the catalog;
        # never fall back to a fuzzy recommendation when alternatives were refused.
        catalog = search_products()
        spans = _name_spans(target, catalog, allow_aliases=False)
        if spans and (not has_explicit_model(target) or not requested_models(target, catalog)[0]):
            return {"intent": "compare", "preferences": saved, "metric": "price", "operation": "list",
                    "product_names": list(dict.fromkeys(span[2] for span in spans))}
        return {"intent": "other", "presentation": "text", "preferences": saved,
                "reply": localized(msg, "I couldn't confirm a verified offer for that exact version.",
                                   "ملقتش عرض مؤكد للنسخة دي.")}
    history = state.get("history", [])
    if len(history) >= 2 and history[-1].get("role") == "assistant" and (
            "more than one version" in history[-1].get("content", "")
            or "أكتر من نسخة" in history[-1].get("content", "")):
        previous = live_offers.model_request(history[-2].get("content", ""))
        size, band, ram = live_offers._variant(msg)
        if previous and len(size) == 1 and len(band) <= 1 and len(msg) <= 40 and not has_explicit_model(msg):
            variant = " ".join(x for x in (previous.title, f"{next(iter(size))} GB", next(iter(band), ""),
                        f"{ram} GB RAM" if ram else "") if x)
            if model := live_offers.model_request(variant):
                return external_lookup_answer(state, model)
    if followup := _catalog_followup(state, question):
        return followup
    metric, operation = requested_measure(msg)
    named_comparison = bool(COMPARISON_WORDS.search(msg))
    price_question = bool(metric == "price" or re.search(r"\bhow much\b|بكام|بكم", question))
    has_model = has_explicit_model(msg)
    if has_model or named_comparison or price_question or TOTAL.search(question) or BUNDLE_BUDGET.search(question) or list(_measures(question)):
        report_progress(state, "catalog")
        catalog = search_products()
        if has_model and (price_question or named_comparison and live_offers.explicitly_external(msg)):
            targets = _comparison_targets(msg)
            if mixed := mixed_price_answer(state, catalog, targets):
                return mixed
            if len(list(model_spans(_normalized(msg)))) >= 2 and not targets and live_offers.explicitly_external(msg):
                return {"intent": "other", "presentation": "text", "preferences": saved,
                        "reply": localized(msg, "Specify the exact version and source for each phone, or ask about one at a time.",
                                           "حدّد النسخة والمصدر لكل موبايل، أو اسأل عن كل موديل لوحده.")}
        missing, exact = requested_models(msg, catalog) if has_model else ([], [])
        shopper_model = live_offers.model_request(msg) if has_model else None
        if shopper_model and (missing and live_offers.market_requested(msg)
                              or exact and live_offers.configured() and live_offers.explicitly_external(msg)):
            return external_lookup_answer(state, shopper_model, exact if not missing else ())
        if missing:
            models = "، ".join(missing) if ar(msg) else ", ".join(missing)
            return {"intent": "other", "presentation": "text", "preferences": saved, "reply": localized(
                msg, f"I couldn't find an exact match for {models} in the catalog. I haven't verified a retailer price for that version.",
                f"ملقتش «{models}» بنفس النسخة في الكتالوج، وما اتأكدتش من سعر النسخة دي في المتاجر.")}
        if DIFFERENCE.search(question) and METRICS["price"].search(question) and not live_offers.explicitly_external(msg):
            pair_names = list(dict.fromkeys(name for _, _, name in _name_spans(msg, catalog)))
            if len(pair_names) == 2 and len(exact) <= 2:
                return {"intent": "compare", "preferences": saved, "product_names": pair_names,
                        "focused_queries": [{"metric": "price", "operation": "difference", "names": pair_names}]}

        plans = _focused_plan(msg, catalog, state.get("product_ids", []))
        if plans:
            product_names = list(dict.fromkeys(name for plan in plans for name in plan["names"]))
            return {"intent": "compare" if product_names else "follow_up", "preferences": saved,
                    "product_names": product_names, "focused_queries": plans}
        spans = _name_spans(msg, catalog, allow_aliases=price_question or named_comparison)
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

        if price_question and len(exact) == 1 and not named_comparison:
            return {"intent": "compare", "preferences": saved, "metric": "price", "operation": "list",
                    "product_names": [exact[0]["name"]]}
        if price_question and len(exact) > 1 and not named_comparison and not spans:
            names = ", ".join(dict.fromkeys(row["name"] for row in exact))
            return {"intent": "other", "preferences": saved, "reply": localized(
                msg, f"Which exact version do you mean? {names}", f"تقصد أنهي نسخة بالضبط؟ {names}")}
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
    asks_for_alternative = bool(re.search(
        r"\b(?:alternatives?|instead of|similar|under|below|budget)\b|بديل|زيه|اقل من|تحت|ميزاني", question))
    if price_question and not named_comparison and not asks_for_alternative and len(result["product_names"]) == 1:
        # An explicit model price is a catalog lookup, never a broad equivalent recommendation.
        result.update(intent="compare", preferences=saved, metric="price", operation="list")
        return result
    if intent == "other":
        if price_question and find_unknown_prices(result["reply"], ()):
            result["reply"] = localized(msg, "I don't have a verified price for that. Which exact model do you mean?",
                                       "مفيش عندي سعر متأكد منه. تقصد أنهي موديل ونسخة؟")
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
    elif intent == "recommend" and (ceiling := _budget_ceiling(question)):
        prefs["max_price"] = ceiling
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
    report_progress(state, "catalog")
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
    report_progress(state, "comparing")
    if state.get("focused_queries"):
        saved_ids = state.get("product_ids", [])
        names = state["product_names"]
        rows = {row["name"]: row for row in search_products() if row["name"] in names}
        previous = find_products_by_ids(saved_ids) if any(not query["names"] for query in state["focused_queries"]) else []
        selected = {row["id"]: with_catalog_price(row) for row in [*previous, *(rows[name] for name in names if name in rows)]}
        ids = [rows[name]["id"] for name in names if name in rows]
        # Single-product drilldowns and compound follow-ups should not destroy
        # an existing comparison (a new named set can still replace it).
        preserve = bool(saved_ids and (not ids or set(ids) <= set(saved_ids) or any(
            not query["names"] for query in state["focused_queries"])))
        return {"products": list(selected.values()), "comparison": None, "search_message": "",
                "presentation": "text", "preserve_product_scope": preserve}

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
        note = localized(msg, f"I could not find {names} in the catalog. I haven't verified a retailer price for those versions.",
                         f"ملقتش في الكتالوج: {names}. ما اتأكدتش من سعر النسخ دي في المتاجر.")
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
    if metric == "noise_cancelling":
        if category != "headphones":
            return localized(msg, "Noise cancellation isn't listed for this category.",
                             "عزل الضوضاء مش مسجّل للفئة دي في الكتالوج.")
        rows = []
        for product in products:
            value = product.get("noise_cancelling")
            status = (("Yes", "موجود") if value == 1 else ("No", "مش موجود")
                      if value == 0 else ("Not listed", "مش مسجّل"))
            rows.append(f"{product['name']} — {localized(msg, *status)}")
        return "\n".join(rows)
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


def _price_amount(message, amount):
    formatted = format_number(message, amount)
    return localized(message, f"EGP {formatted}", f"{formatted} جنيه")


def _render_focused_queries(state):
    msg = state["user_message"]
    all_products = state["products"]
    by_name = {p["name"]: p for p in all_products}
    by_id = {p["id"]: p for p in all_products}
    queries = state["focused_queries"]
    replies, sources = [], {}
    for query in queries:
        metric, operation = query["metric"], query["operation"]
        products = ([by_name[name] for name in query["names"] if name in by_name] if query["names"] else
                    [by_id[pid] for pid in state.get("product_ids", []) if pid in by_id])
        if not products:
            replies.append(localized(msg, "Which products do you mean?", "تقصد أنهي منتجات؟"))
            continue
        if metric == "bundle":
            prices = [catalog_price(p) for p in products]
            if query["budget"] is None:
                replies.append(write_focused_answer({**state, "products": products, "metric": "price", "operation": "list"}))
            unknown = [p["name"] for p, price in zip(products, prices) if price is None]
            if unknown:
                names = ", ".join(unknown)
                replies.append(localized(msg, f"I can't calculate the total: no verified price for {names}.",
                                         f"مقدرش أحسب الإجمالي: مفيش سعر مؤكد لـ {names}."))
            else:
                total = sum(Decimal(str(price)) for price in prices)
                shown = _price_amount(msg, total)
                replies.append(localized(msg, f"Total: {shown}.", f"الإجمالي: {shown}."))
                if query["budget"] is not None:
                    remaining = Decimal(str(query["budget"])) - total
                    difference = _price_amount(msg, abs(remaining))
                    if remaining < 0:
                        replies.append(localized(msg, f"You're short by {difference}.", f"ناقصك {difference}."))
                    elif remaining > 0:
                        replies.append(localized(msg, f"Your budget covers it, with {difference} left.",
                                                 f"ميزانيتك تكفي وهيتبقى معاك {difference}."))
                    else:
                        replies.append(localized(msg, "Your budget covers it exactly.", "ميزانيتك تكفي بالضبط."))
        elif metric == "stock":
            for product in products:
                status = {
                    "in_stock": ("Listed in stock", "متاح حسب الكتالوج"),
                    "out_of_stock": ("Out of stock", "نفد لدى المتجر"),
                }.get(product.get("stock_status"), ("Stock not confirmed", "التوفر غير مؤكد"))
                store = product.get("price_store")
                label = localized(msg, *status)
                if store and product.get("stock_status") in ("in_stock", "out_of_stock"):
                    label = f"{label} ({store})"
                replies.append(f"{product['name']} - {label}")
        elif metric == "price" and operation == "difference":
            result = _catalog_price_gap(state, products)
            replies.append(result["reply"])
            for source in result.get("price_sources", []):
                sources[(source["name"], source["url"])] = source
            continue
        elif metric == "price" and operation == "status":
            for product in products:
                price = catalog_price(product)
                status = localized(msg, "Price not verified", "السعر غير مؤكّد")
                if price is not None and product.get("price_status") == "verified":
                    status = localized(msg, "Verified price", "سعر موثّق") + f": {_price_amount(msg, price)}"
                replies.append(f"{product['name']} - {status}")
        elif metric not in ("price",) and len({p["category"] for p in products}) > 1:
            replies.append(localized(msg, "That specification isn't comparable across these categories.",
                                     "المواصفة دي مينفعش تتقارن بين الفئات المختلفة دي."))
        else:
            effective_op = operation.removeprefix("difference_")
            reply = write_focused_answer({**state, "products": products, "metric": metric, "operation": effective_op})
            if (len(queries) > 1 or metric == "noise_cancelling") and operation == "list" and metric not in ("price", "value"):
                label = {"battery": ("Battery", "البطارية"), "ram": ("RAM", "الرام"),
                         "storage": ("Storage", "التخزين"), "camera": ("Camera", "الكاميرا"),
                         "noise_cancelling": ("Noise cancellation (catalog)", "عزل الضوضاء حسب الكتالوج")}[metric]
                reply = f"{localized(msg, *label)}:\n{reply}"
            replies.append(reply)
            if operation.startswith("difference_"):
                spec = SPEC_RULES[products[0]["category"]].get(metric)
                values = [p.get(spec["column"]) for p in products] if spec else []
                if len(values) == 2 and all(v is not None for v in values):
                    unit = spec["unit"]
                    shown = format_number(msg, abs(values[0] - values[1]))
                    replies.append(localized(msg, f"Difference: {shown} {unit}.",
                                             f"الفرق: {shown} {'ساعة' if unit == 'hours' else unit}."))
                else:
                    replies.append(localized(msg, "I need two known values to calculate the difference.",
                                             "محتاج قيمتين معروفتين عشان أحسب الفرق."))
        if metric in ("price", "bundle"):
            for source in focused_price_sources(products, operation):
                sources[(source["name"], source["url"])] = source
    return "\n".join(replies), list(sources.values())


def write_answer(state):
    report_progress(state, "reply")
    """Never ask a model to associate amounts with products. Render the catalog rows directly."""
    products, msg = state["products"], state["user_message"]
    note = state["search_message"]
    if not products:
        return {"reply": note, "catalog_last_updated": None}
    last_updated = max(product["last_updated"] for product in products)
    metric, intent = state.get("metric"), state["intent"]
    if state.get("focused_queries"):
        reply, sources = _render_focused_queries(state)
        return {"reply": reply, "catalog_last_updated": last_updated, "price_sources": sources}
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
