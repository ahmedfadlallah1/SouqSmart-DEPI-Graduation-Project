"""Conversation-scoped, expiring facts from previously displayed market offers.

The long-lived transcript never retains provider prices, links, or merchant
details from a follow-up. Redis has only the minimal display context, without
purchase links or raw data. A missing entry is not a reason to guess.
"""
import hashlib
import re
from datetime import datetime, timezone
from decimal import Decimal

from app.agent import live_offers
from app.agent.model_identity import _models, _normalized
from app.cache import get_cached, save_cached

_RECEIPT_FACT = re.compile(
    r"\b(?:shop|store|retailer|merchant|seller|shipping|delivery|freight)\b"
    r"|(?:ال)?متجر|(?:ال)?بائع|(?:ال)?شحن|(?:ال)?توصيل"
)
_FOLLOW_UP = re.compile(
    r"\b(?:earlier|before|that|these|those|of the (?:two|three|four)|previous|showed|was the|what was|were the)\b"
    r"|اللي|قبل كده|كنت|كان|(?:ال)?عروض|العرض|قولت|قلت|جبته|جبت|منهم|من التلات|من الاتنين|من دول"
)
_QUICK_FACT = re.compile(
    r"^[\sو]*(?:(?:ال)?متجر|(?:ال)?شحن|(?:ال)?توصيل|(?:and )?(?:shipping|delivery|store))[\s؟?!.]*$"
)
_FRESH_LOOKUP = re.compile(r"\b(?:search|refresh|recheck|look up|live price|current price|find (?:me|another|a new))\b"
                           r"|دور|ابحث|حدث|راجع السعر|ات[اأ]كد تاني")
_PRICE = re.compile(r"\b(?:pric\w*|cheapest|lowest|cost|how much|more expensive|difference)\b"
                    r"|(?:ال)?سعر|بكام|بكم|ارخص|اقل\s+(?:سعر|عرض)|اغلي|فرق\s+(?:ال)?سعر")
_LOWEST = re.compile(r"\b(?:cheapest|lowest|least expensive)\b|ارخص|اقل\s+(?:سعر|عرض)")
_HIGHEST = re.compile(r"\b(?:highest|most expensive)\b|اغلي|اعلي\s+سعر")
_DIFF = re.compile(r"\b(?:difference|gap)\b|فرق")
_STOCK = re.compile(r"\b(?:in stock|available|availability|out of stock)\b|متاح|متوفر|نفد")
_CONDITION = re.compile(r"\b(?:new|used|refurbished|condition)\b|جديد|مستعمل|مجدد|حال[هة]\s+(?:ال)?جهاز")
_TOTAL = re.compile(r"\b(?:total|with shipping|incl(?:uding)? shipping|delivered)\b"
                    r"|اجمالي|بالشحن|مع الشحن|شامل الشحن")
_EXCLUDE_SHIPPING = re.compile(r"\b(?:before|without|exclude|excluding) shipping\b|من غير شحن|بدون شحن|قبل الشحن")
_BUDGET = re.compile(r"\b(?:budget(?: is| of)?|under|up to|i have|at most)\s*(?:egp\s*)?"
                     r"|(?:ميزانيتي|معايا|ميزانيه|حد اقصي|تحت|سقف)\s*(?:دلوقتي\s*)?")
_AMOUNT = re.compile(r"([\d,٬]+(?:[.٫]\d+)?)\s*(k\b|(?:الاف|الف)\b)?")
_CATALOG_ONLY = re.compile(r"\b(?:catalog(?:ue)? only|from the catalog)\b|من الكتالوج|الكتالوج بس")
_MERCHANT_GROUPS = (
    ("Aman Stores", "أمان ستورز", ("aman", "aman store", "امان", "امان ستور")),
    ("Jumia", "جوميا", ("jumia egypt", "جوميا مصر")),
    ("Noon", "نون", ("noon egypt", "نون مصر")),
    ("Amazon", "أمازون", ("amazon egypt", "amazon eg", "امازون مصر")),
    ("B.TECH", "بي تك", ("btech", "b tech egypt", "بي تك مصر")),
    ("Raya Shop", "راية شوب", ("raya", "رايه", "رايا", "رايه شوب")),
    ("Dream 2000", "دريم ٢٠٠٠", ("dream2000", "دريم")),
    ("Compumarts", "كومبيومارتس", ("compu marts", "كمبيومارتس")),
    ("2B Egypt", "تو بي", ("2b", "توبي")),
    ("Cairo Sales", "كايرو سيلز", ()),
    ("Tradeline", "تريد لاين", ("trade line", "تريدلاين")),
    ("Sigma Computer", "سيجما كمبيوتر", ("sigma", "سيجما")),
    ("Dubai Phone", "دبي فون", ("dubaiphone",)),
    ("Raneen", "رنين", ()),
)
_FAMILIES = {"apple": r"iphone|اي\s*فون", "samsung": r"samsung|galaxy|سامسونج|جالاكسي",
             "redmi": r"redmi|ريدمي"}


def _key(session_id):
    digest = hashlib.sha256(session_id.encode("utf-8")).hexdigest()
    return f"souqsmart:market-context:v2:{digest}"


def _fresh(offer, now):
    try:
        timestamp = datetime.fromisoformat(offer["checked_at"])
        return now - live_offers.FRESHNESS <= timestamp <= now
    except (KeyError, TypeError, ValueError):
        return False


def remember(session_id, searches):
    if not searches or not live_offers.configured():
        return
    now = datetime.now(timezone.utc)
    entries = []
    for search in searches:
        if search["status"] != "results":
            continue
        label = " · ".join(x for x in (search["model"], search.get("variant")) if x)
        if not live_offers.model_request(label):
            continue
        offers = [{k: offer.get(k) for k in ("store", "price", "shipping", "checked_at", "condition", "conditional")}
                  for offer in search["offers"] if _fresh(offer, now)]
        if offers:
            entries.append({"label": label, "offers": offers, "partial": bool(search.get("partial"))})
    # An unsuccessful new lookup replaces the active slate, too. Never answer
    # a question about a failed lookup using a previous, unrelated product.
    save_cached(_key(session_id), {"entries": entries}, ttl=600)


def _matches(message, previous):
    family = previous.key[0]
    identities = {key for key, _ in _models(message)}
    if identities and identities != {previous.key}:
        return False
    mentioned = {key for key, pattern in _FAMILIES.items() if re.search(pattern, message)}
    if mentioned and mentioned != {family}:
        return False
    sizes, networks, ram = live_offers._variant(message)
    return (not sizes or sizes == {previous.storage}) and (not networks or networks == {previous.network}) and (
        ram is None or ram == previous.ram)


def _offer_reply(rows):
    """Answer first, then distinguish the earlier result from a fresh check."""
    def shipping_ar(amount):
        if amount is None:
            return "تكلفة الشحن مش معروفة"
        number = f"{amount:,.2f}".rstrip("0").rstrip(".").translate(
            str.maketrans("0123456789,.", "٠١٢٣٤٥٦٧٨٩٬٫"))
        return f"الشحن كان {number} جنيه" if amount else "الشحن كان مجاني"

    def shipping_en(amount):
        if amount is None:
            return "The shipping cost wasn't listed"
        return f"Shipping was EGP {amount:,.2f}".rstrip("0").rstrip(".") if amount else "Shipping was free"

    def store_ar(store):
        return "أمان ستورز" if store.casefold() == "aman stores" else store

    offers = list(dict.fromkeys((row["store"], row["shipping"]) for row in rows))
    if len(offers) == 1:
        store, amount = offers[0]
        english = f"The offer was from {store}. {shipping_en(amount)}."
        arabic = f"العرض كان من {store_ar(store)}. {shipping_ar(amount)}."
    else:
        english = "These are the stores I found:"
        arabic = "دي المتاجر اللي لقيت عندها عروض:"
        for store, amount in offers:
            english += f"\n{store}: {shipping_en(amount)}."
            arabic += f"\n{store_ar(store)}: {shipping_ar(amount)}."
    english += "\nI haven't checked these details again since I showed the offer."
    arabic += "\nدي بيانات آخر مرة عرضتها لك. ما راجعتش العرض من جديد."
    return english, arabic


def _store_key(text):
    return " ".join(re.findall(r"\w+", _normalized(text)))


def _merchant_ids(question, rows):
    """Resolve names only from returned retailers or explicit known aliases."""
    identities = {}
    for row in rows:
        label = _store_key(row["store"])
        if label:
            identities.setdefault(label, {label})
    for en, ar, aliases in _MERCHANT_GROUPS:
        labels = {_store_key(x) for x in (en, ar, *aliases)}
        canonical = _store_key(en)
        for label in labels:
            identities[label] = {canonical, *labels}
    haystack = f" {_store_key(question)} "
    mentioned = set()
    for phrase, choices in identities.items():
        if f" {phrase} " in haystack or f" و{phrase} " in haystack:
            mentioned.update(choices)
    return mentioned


def _is_ar(text):
    return bool(re.search("[\u0600-\u06ff]", text))


def _budget(question):
    if not (start := _BUDGET.search(question)) or not (amount := _AMOUNT.match(question, start.end())):
        return None
    try:
        number = Decimal(amount[1].replace(",", "").replace("٬", "").replace("٫", "."))
        if amount[2]:
            number *= 1000
        return number if 0 < number < 100_000_000 else None
    except ArithmeticError:
        return None


def _money(amount, rtl):
    number = f"{amount:,.2f}".rstrip("0").rstrip(".")
    return (number.translate(str.maketrans("0123456789,.", "٠١٢٣٤٥٦٧٨٩٬٫")) + " جنيه"
            if rtl else "EGP " + number)


def _prior_price_reply(question, item, all_rows, rtl, budget):
    def t(en, ar):
        return ar if rtl else en

    requested_merchants = _merchant_ids(question, all_rows)
    rows = [r for r in all_rows if not requested_merchants or _store_key(r["store"]) in requested_merchants]
    if not rows:
        return t("None of the earlier offers was from that store. I haven't checked again.",
                 "العروض اللي ظهرت قبل كده ماكانش فيها المتجر ده. ما عملتش بحث جديد.")

    if not (_PRICE.search(question) or budget is not None):
        if _STOCK.search(question):
            return t("These offers were in stock when checked. I haven't confirmed stock again.",
                     "العروض دي كانت متاحة وقت التحقق. ما اتأكدتش من التوفر من جديد.")
        if _CONDITION.search(question) and not _RECEIPT_FACT.search(question):
            return t(
                "The earlier offer data doesn't confirm the item's condition." if any(not r["condition"] for r in rows)
                else "The earlier offer data marked the item as new.",
                "بيانات العرض السابق ما أكدتش حالة الجهاز." if any(not r["condition"] for r in rows)
                else "بيانات العرض السابق بتقول إن الجهاز جديد.",
            )
        return _offer_reply(rows)[int(rtl)]

    total_requested = bool(_TOTAL.search(question) and not _EXCLUDE_SHIPPING.search(question))
    received = [r for r in rows if isinstance(r["price"], (int, float)) and not isinstance(r["price"], bool)]
    amounts = [(r, Decimal(str(r["price"])) + (
        Decimal(str(r["shipping"])) if total_requested and r["shipping"] is not None else Decimal(0)
    )) for r in received if not total_requested or r["shipping"] is not None]
    if total_requested and len(amounts) != len(received) and (_LOWEST.search(question) or _HIGHEST.search(question) or _DIFF.search(question)):
        return t("I can't compare totals: shipping wasn't listed for every offer. I can compare the item prices without shipping.",
                 "مقدرش أقارن الإجمالي لأن الشحن مش معروف لكل العروض. أقدر أقارن سعر المنتج من غير الشحن.")
    if not amounts:
        return t("I don't have enough price and shipping details from the earlier offers.",
                 "بيانات السعر والشحن من العرض السابق مش كفاية عشان أحسب المطلوب.")

    def describe(row, amount):
        notes = []
        if row["conditional"]:
            notes.append(t("conditional price", "السعر مشروط"))
        if not row["condition"]:
            notes.append(t("item condition not confirmed", "حالة الجهاز مش مؤكدة"))
        if not total_requested and row["shipping"] is None:
            notes.append(t("shipping unknown", "الشحن مش معروف"))
        base = f'{row["store"]}: {_money(amount, rtl)}'
        return base + (" (" + t("; ", "؛ ").join(notes) + ")" if notes else "")

    if budget is not None:
        included = [(r, n) for r, n in amounts if n <= budget]
        prefix = t("Earlier offers within ", "من العروض اللي شوفتها، اللي في حدود ") + _money(budget, rtl)
        prefix += (t(" including known shipping:", " بالشحن المعروف:") if total_requested
                   else t(" for the item only:", " لسعر المنتج بس:"))
        if not included:
            return t("None of the earlier offers with known prices fits that limit. Check the current price at the store.",
                     "مفيش عرض بسعر معروف من اللي ظهروا يدخل في السقف ده. راجع سعر المتجر لو هتشتري.")
        answer = prefix + "\n" + "\n".join(describe(r, n) for r, n in included)
    elif _DIFF.search(question):
        if len(amounts) != 2:
            return t("Which two stores should I compare?", "تحب أحسب فرق السعر بين أنهي متجرين؟")
        value = abs(amounts[0][1] - amounts[1][1])
        answer = t("The difference between the earlier prices was ", "فرق السعر بين العرضين كان ") + _money(value, rtl)
        answer += t(" including shipping.", " بالشحن.") if total_requested else t(" before shipping.", " قبل الشحن.")
    elif _LOWEST.search(question) or _HIGHEST.search(question):
        if re.search(r"\b(?:egypt|everywhere|anywhere|all stores)\b|في مصر|كل المتاجر", question):
            return t("I can't confirm the lowest price in Egypt. I can only compare the offers that were shown.",
                     "مقدرش أأكد إنه الأرخص في مصر. أقدر أقارن بس العروض اللي ظهرت لك.")
        if len(amounts) == 1:
            answer = t("I only have one earlier price here, so I can't rank it against other stores:", "عندي سعر واحد هنا، فمقدرش أرتّبه مقارنة بمتاجر تانية:")
            selected = amounts
        else:
            best = (max if _HIGHEST.search(question) else min)(n for _, n in amounts)
            selected = [(r, n) for r, n in amounts if n == best]
            answer = (t("Highest price shown", "أعلى سعر ظهر") if _HIGHEST.search(question)
                      else t("Lowest price shown", "أقل سعر ظهر"))
            answer += t(" with shipping:", " بالشحن:") if total_requested else t(" before shipping:", " من غير الشحن:")
        answer += "\n" + "\n".join(describe(r, n) for r, n in selected)
    else:
        answer = (t("The earlier total with known shipping:", "الإجمالي اللي ظهر بالشحن المعروف:")
                  if total_requested else t("Earlier item price, before shipping:", "سعر المنتج في العرض اللي ظهر، من غير الشحن:"))
        answer += "\n" + "\n".join(describe(r, n) for r, n in amounts)
    if item.get("partial"):
        answer += t("\nThe earlier results were incomplete.", "\nنتائج البحث السابق مش شاملة كل العروض.")
    answer += t("\nI haven't checked prices again.", "\nدي أسعار العرض وقتها. ما راجعتش السعر من جديد.")
    return answer


def recall(session_id, message, session):
    if not live_offers.configured():
        return None
    question = _normalized(message)
    budget = _budget(question)
    if (_FRESH_LOOKUP.search(question) or _CATALOG_ONLY.search(question)
            or not (_RECEIPT_FACT.search(question) or _PRICE.search(question) or _STOCK.search(question)
                    or _CONDITION.search(question) or budget is not None)):
        return None
    turns = session.get("turns", [])
    last_answer = turns[-1]["answer"] if turns else {}

    def searches(answer):
        return answer.get("external_searches") or ([answer["external_search"]] if answer.get("external_search") else [])

    def market_turn(answer):
        return any(s.get("status") == "expired" for s in searches(answer)) or answer.get("market_follow_up")

    # An explicit current catalog or product request has priority. Do not
    # hijack unrelated recommendations even if this conversation used a store.
    if not market_turn(last_answer) and not (any(_models(question)) and _FOLLOW_UP.search(question)
            and any(market_turn(t["answer"]) for t in turns[-6:])):
        return None
    if not (_FOLLOW_UP.search(question) or _QUICK_FACT.fullmatch(question)
            or (last_answer.get("market_follow_up") and _LOWEST.search(question) and len(question) < 45)):
        return None
    entries = (get_cached(_key(session_id)) or {}).get("entries", [])
    match = [item for item in entries if (request := live_offers.model_request(item["label"])) and _matches(question, request)]
    now = datetime.now(timezone.utc)
    rtl = _is_ar(message)
    english = "I no longer have the earlier offer details. Ask me to check that exact version again."
    arabic = "تفاصيل العرض السابق مبقتش متاحة. اطلب مني أراجع نفس النسخة تاني."
    if entries and not match:
        english = "I don't have an earlier store offer for that exact version."
        arabic = "مفيش عرض متجر سابق عندي لنفس النسخة اللي سألت عنها."
    elif len(match) > 1:
        english = "Which of these versions do you mean?"
        arabic = "تقصد أنهي نسخة من دول؟"
        tail = "\n" + "\n".join(item["label"] for item in match)
        english += tail
        arabic += tail
    elif len(match) == 1:
        item = match[0]
        lines = [row for row in item["offers"] if _fresh(row, now)]
        if lines:
            english = _prior_price_reply(question, item, lines, False, budget)
            arabic = _prior_price_reply(question, item, lines, True, budget)
    return {"reply": arabic if rtl else english, "intent": "other", "presentation": "text",
            "products": [], "comparison": None, "price_sources": [], "preferences": session["preferences"],
            "market_follow_up": True}
