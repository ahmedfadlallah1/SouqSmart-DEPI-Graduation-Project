"""Conversation-scoped, expiring facts from previously displayed market offers.

The long-lived transcript never retains provider prices, links, or merchant
details from a follow-up. Redis has only the minimal display context, without
purchase links or raw data. A missing entry is not a reason to guess.
"""
import hashlib
import re
from datetime import datetime, timezone

from app.agent import live_offers
from app.agent.model_identity import _models, _normalized
from app.cache import get_cached, save_cached

_RECEIPT_FACT = re.compile(
    r"\b(?:shop|store|retailer|merchant|seller|shipping|delivery|freight)\b"
    r"|(?:ال)?متجر|(?:ال)?بائع|(?:ال)?شحن|(?:ال)?توصيل"
)
_FOLLOW_UP = re.compile(r"\b(?:earlier|before|that|previous|showed|did you find|was the|what was)\b"
                        r"|اللي|قبل كده|كنت|كان|العرض|قولت|قلت|جبته|جبت")
_QUICK_FACT = re.compile(r"^[\sو]*(?:(?:ال)?متجر|(?:ال)?شحن|(?:ال)?توصيل|(?:and )?(?:shipping|delivery|store))[\s؟?!.]*$")
_FRESH_LOOKUP = re.compile(r"\b(?:search|find|refresh|current|now|another|different)\b|دور|ابحث|دلوقتي|حدث|تاني")
_FAMILIES = {"apple": r"iphone|اي\s*فون", "samsung": r"samsung|galaxy|سامسونج|جالاكسي",
             "redmi": r"redmi|ريدمي"}


def _key(session_id):
    digest = hashlib.sha256(session_id.encode("utf-8")).hexdigest()
    return f"souqsmart:market-context:v1:{digest}"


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
        offers = [{k: offer.get(k) for k in ("store", "shipping", "checked_at")}
                  for offer in search["offers"] if _fresh(offer, now)]
        if offers:
            entries.append({"label": label, "offers": offers})
    if entries:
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


def recall(session_id, message, session):
    if not live_offers.configured():
        return None
    question = _normalized(message)
    if (not _RECEIPT_FACT.search(question) or not (_FOLLOW_UP.search(question) or _QUICK_FACT.fullmatch(question))
            or _FRESH_LOOKUP.search(question)):
        return None
    turns = session.get("turns", [])
    last_answer = turns[-1]["answer"] if turns else {}
    def searches(answer):
        return answer.get("external_searches") or ([answer["external_search"]] if answer.get("external_search") else [])
    def market_turn(answer):
        return any(s.get("status") == "expired" for s in searches(answer)) or answer.get("market_follow_up")
    named = any(re.search(pattern, question) for pattern in _FAMILIES.values())
    if not market_turn(last_answer) and not (named and any(market_turn(t["answer"]) for t in turns[-6:])):
        return None
    entries = (get_cached(_key(session_id)) or {}).get("entries", [])
    match = [item for item in entries if (request := live_offers.model_request(item["label"])) and _matches(question, request)]
    now = datetime.now(timezone.utc)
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
            english, arabic = _offer_reply(lines)
    is_ar = bool(re.search("[\u0600-\u06ff]", message))
    return {"reply": arabic if is_ar else english, "intent": "other", "presentation": "text",
            "products": [], "comparison": None, "price_sources": [], "preferences": session["preferences"],
            "market_follow_up": True}
