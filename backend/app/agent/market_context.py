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
    r"^(?:(?:طيب|طب|تمام)[\s،]+)?[\sو]*(?:(?:ال)?متجر|(?:ال)?شحن|(?:ال)?توصيل|(?:and )?(?:shipping|delivery|store))[\s؟?!.]*$"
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
_TOTAL = re.compile(r"\b(?:total|with shipping|incl(?:uding)? shipping|after shipping|delivered)\b"
                    r"|اجمالي|بالشحن|مع الشحن|شامل الشحن|بعد الشحن|بعد التوصيل")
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
        prices = "\n".join(
            f'{row["store"]}: {_money(row["price"], rtl)} · ' +
            (t("shipping unknown", "الشحن مش معروف") if row["shipping"] is None else
             t("shipping ", "الشحن ") + _money(row["shipping"], rtl))
            for row in received
        )
        return t("I can't compare totals: shipping wasn't listed for every offer. Item prices at the earlier check:",
                 "مقدرش أقارن الإجمالي لأن الشحن مش معروف لكل العروض. دي أسعار المنتج وقت التحقق:") + "\n" + prices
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


def _searches(answer):
    return answer.get("external_searches") or ([answer["external_search"]] if answer.get("external_search") else [])


def recent_market_targets(session):
    last = session["turns"][-1]["answer"] if session.get("turns") else {}
    if last.get("market_targets"):
        return last["market_targets"]
    return [{"label": item.get("target") or " · ".join(
                x for x in (item.get("model"), item.get("variant")) if x),
             "status": item["status"]}
            for item in _searches(last) if item.get("status")]


_ALLOW_ALTERNATIVES = re.compile(
    r"^(?:(?:طيب|طب|تمام|okay|ok|now|then)[ ,،.!؟]+)?"
    r"(?:(?:و?وريني|و?ورينى|هات(?:لي)?|اقترح(?:لي)?|اعرض(?:لي)?|عايز|عاوز)\s+(?:لي\s+)?(?:بديل|بدائل)"
    r"|(?:show|give|suggest|recommend|find)\s+(?:me\s+)?(?:some\s+)?alternatives?"
    r"|(?:any\s+)?alternatives?|بدائل?)(?:$|[ .?!؟،])"
)


def alternatives_from_market(message, session):
    if not _ALLOW_ALTERNATIVES.search(_normalized(message).strip()):
        return None
    targets = recent_market_targets(session)
    if len(targets) != 1 or not (target := live_offers.model_request(targets[0]["label"])):
        return None
    from app.agent.price_check import catalog_price, focused_price_sources
    from app.catalog_offer import is_orderable
    from app.tools.search import search_products

    # Same family and category first; alternatives are always explicitly labelled as
    # different catalog products, not listings for the requested exact version.
    rows = []
    for product in search_products(category="phones"):
        keys = {key for key, _ in _models(_normalized(product["name"]))}
        if (any(key[0] == target.key[0] for key in keys) and target.key not in keys
                and is_orderable(product) and catalog_price(product) is not None):
            rows.append(product)
    rows.sort(key=lambda p: (catalog_price(p), p["name"]))
    rtl = _is_ar(message)
    rows = rows[:3]
    reply = (("دي بدائل من الكتالوج، مش عروض لنفس النسخة:" if rtl else
              "These are catalog alternatives, not offers for the original version:") +
             "\n" + "\n".join(p["name"] + " — " + _money(catalog_price(p), rtl) for p in rows)
             if rows else
             ("مفيش بديل من نفس العيلة بسعر وتوفر مؤكدين في الكتالوج."
              if rtl else "No alternative in the same family has a verified price and stock in the catalog."))
    return {"reply": reply, "intent": "compare" if rows else "other", "presentation": "text", "products": rows,
            "comparison": None, "price_sources": focused_price_sources(rows, "list"),
            "preferences": session["preferences"]}


def recall(session_id, message, session):
    question = _normalized(message)
    budget = _budget(question)
    if (_FRESH_LOOKUP.search(question) or _CATALOG_ONLY.search(question)
            or not (_RECEIPT_FACT.search(question) or _PRICE.search(question) or _STOCK.search(question)
                    or _CONDITION.search(question) or budget is not None)):
        return None
    turns = session.get("turns", [])
    last_answer = turns[-1]["answer"] if turns else {}
    targets = recent_market_targets(session)
    if not targets:
        # An unrelated catalog turn keeps priority. A clearly named previous
        # market question may refer back to the currently cached external slate.
        if not (any(_models(question)) and _FOLLOW_UP.search(question) and
                any(_searches(t["answer"]) for t in turns[-6:])):
            return None
    if not _FOLLOW_UP.search(question) and any(_models(question)) and not any(
            (request := live_offers.model_request(t["label"])) and _matches(question, request) for t in targets):
        return None
    has_reference = (_FOLLOW_UP.search(question) or _QUICK_FACT.fullmatch(question)
                     or _TOTAL.search(question) and (_PRICE.search(question) or _RECEIPT_FACT.search(question))
                     or last_answer.get("market_follow_up") and _LOWEST.search(question) and len(question) < 45)
    if not has_reference:
        return None
    entries = (get_cached(_key(session_id)) or {}).get("entries", [])
    match = [item for item in entries if (request := live_offers.model_request(item["label"])) and _matches(question, request)]
    matching_targets = [t for t in targets if (request := live_offers.model_request(t["label"])) and _matches(question, request)]
    now = datetime.now(timezone.utc)
    rtl = _is_ar(message)
    english = "I no longer have the earlier offer details. Ask me to check that exact version again."
    arabic = "تفاصيل العرض السابق مبقتش متاحة. اطلب مني أراجع نفس النسخة تاني."
    if len(matching_targets) > 1 or not targets and len(match) > 1:
        tail = "\n" + "\n".join(t["label"] for t in (matching_targets or match))
        english, arabic = "Which of these versions do you mean?" + tail, "تقصد أنهي نسخة من دول؟" + tail
    elif targets and not matching_targets or not targets and entries and not match:
        english = "I don't have an earlier store offer for that exact version."
        arabic = "مفيش عرض متجر سابق عندي لنفس النسخة اللي سألت عنها."
    elif matching_targets and matching_targets[0]["status"] in {"empty", "unavailable", "disabled", "ambiguous"}:
        target = matching_targets[0]
        label = target["label"]
        english = f"I don't have any verified offers for {label} to compare with shipping."
        arabic = f"معنديش عروض مؤكدة لـ {label} أقدر أقارن إجماليها بعد الشحن."
        if target["status"] == "unavailable":
            english += " The earlier source check couldn't be completed."
            arabic += " فحص مصدر الأسعار المرة اللي فاتت ما اكتملش."
    elif len(match) == 1:
        item = match[0]
        lines = [row for row in item["offers"] if _fresh(row, now)]
        if lines:
            english = _prior_price_reply(question, item, lines, False, budget)
            arabic = _prior_price_reply(question, item, lines, True, budget)
    return {"reply": arabic if rtl else english, "intent": "other", "presentation": "text",
            "products": [], "comparison": None, "price_sources": [], "preferences": session["preferences"],
            "market_follow_up": True, "market_targets": targets}
