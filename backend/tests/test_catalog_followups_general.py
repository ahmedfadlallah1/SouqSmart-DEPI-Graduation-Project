"""Generalized price and spec follow-ups: replay with the real catalog and chat API."""


from app.agent import nodes
from tests.test_live_catalog_chat_regressions import chat


def test_group_price_gap_does_not_change_comparison_or_include_unknown(chat, fake_llm):
    chat("قارن أسعار Samsung Galaxy A16 وSamsung Galaxy A17 4G وXiaomi Redmi Note 14.")
    gap = chat("طيب فرق السعر بين السامسونج الاتنين كام؟")
    assert "٣٬٩٥٠" in gap and "A16" in gap and "A17" in gap and "Redmi" not in gap
    battery = chat("بعيد عن السعر، مين فيهم بطاريته أكبر؟")
    assert "Redmi Note 14" in battery and "٥٬٥٠٠" in battery and "جنيه" not in battery
    picked = chat("معايا ١٢ ألف جنيه. من اللي قارناهم، أنهي اختيار سعره مؤكد ويدخل في الميزانية؟")
    assert "Samsung Galaxy A16" in picked and "١١٬٠٤٩" in picked
    assert all(name not in picked for name in ("A07", "A17", "Redmi"))
    assert not fake_llm.calls


def test_winner_spec_followup_does_not_repeat_price_or_other_rows(chat, fake_llm):
    chat("Compare the RAM and catalog prices of Lenovo IdeaPad Slim 3 15IRU8, "
         "Lenovo IdeaPad Slim 3 15IRH10, and HP Laptop 15-fd0531nia.")
    assert "HP Laptop 15-fd0531nia" in chat("Which one is cheapest among the same three?")
    specs = chat("هو الأرخص ده ينفع للبرمجة؟ عايز أعرف الرام والتخزين الحقيقيين بتوعه بس.")
    assert all(term in specs for term in ("HP Laptop 15-fd0531nia", "الرام: ٤ جيجا", "التخزين: ٢٥٦ جيجا"))
    assert all(term not in specs for term in ("Lenovo", "جنيه", "٢٢٬٢٢٢"))
    assert not fake_llm.calls


def test_closest_over_budget_stays_in_category_and_keeps_saved_budget(monkeypatch):
    def candidate(name, price, stock="in_stock"):
        return {"name": name, "price_egp": price, "stock_status": stock, "price_status": "verified"}

    rows = [candidate("Too expensive", 49990), candidate("Shop sold out", 20100, "out_of_stock"),
            candidate("Laptop just above", 22222), candidate("Within budget", 19990)]
    prefs = {"category": "laptops", "max_price": 20000, "brands": ["Test"], "required": []}

    def search(category, **kwargs):
        assert category == "laptops" and kwargs == {"brands": ["Test"], "required": [], "orderable_only": True}
        return rows

    monkeypatch.setattr(nodes, "search_products", search)
    for msg in (
        "طيب إيه أقرب اختيار فوق الميزانية والفرق كام؟",
        "طيب من غير ما تغيّر الميزانية، لو مفيش لابتوب مناسب قول أقرب سعر فوقها وقد إيه ناقصني.",
        "What is the nearest price over it? Don't change my budget.",
    ):
        reply = nodes.understand_request({"user_message": msg, "preferences": prefs})
        assert "Laptop just above" in reply["reply"]
        assert "٢٬٢٢٢ جنيه" in reply["reply"] or "EGP 2,222" in reply["reply"]
        assert reply["preferences"]["max_price"] == 20000
        assert reply["presentation"] == "text"


def test_explicit_pair_and_missing_price_are_handled_across_brands(chat, fake_llm):
    reply = chat("What is the price difference between Anker Soundcore Q30 and JBL Tune 770NC?")
    assert "EGP 1,375" in reply and "Anker" in reply and "JBL" in reply
    assert "44 hours" in chat("Which of the two has a longer battery life?")
    reply = chat("What is the price difference between Samsung Galaxy A16 and Xiaomi Redmi Note 14?")
    assert "no verified price for Xiaomi Redmi Note 14" in reply and "EGP" not in reply
    assert not fake_llm.calls


def test_budget_change_uses_requested_amount_not_previous_amount(fake_llm):
    fake_llm.understanding = {"intent": "recommend", "category": "laptops", "max_price": 30000}
    reply = nodes.understand_request({
        "user_message": "خلّي الميزانية دلوقتي ٢٠ ألف جنيه بدل ٣٠ ألف",
        "preferences": {"category": "laptops", "max_price": 30000},
        "history": [],
    })
    assert reply["intent"] == "recommend" and reply["preferences"]["max_price"] == 20000
