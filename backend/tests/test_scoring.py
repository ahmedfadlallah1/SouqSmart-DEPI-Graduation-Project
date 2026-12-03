import pytest

from app.tools.scoring import calculate_quality_score, rank_products, score_one_spec


def make_phone(name, price, battery=4000, camera=48, ram=6, storage=128):
    return {
        "name": name, "category": "phones", "price_egp": price,
        "battery_mah": battery, "camera_mp": camera, "ram_gb": ram, "storage_gb": storage,
    }


def test_spec_score_is_between_zero_and_one():
    assert score_one_spec(4000, worst=3000, best=5000) == 0.5
    assert score_one_spec(1000, worst=3000, best=5000) == 0.0  # worse than "worst"
    assert score_one_spec(9000, worst=3000, best=5000) == 1.0  # better than "best"


def test_priority_makes_that_spec_count_more():
    big_battery_phone = make_phone("A", 10000, battery=5500, ram=3)
    without_priority, _ = calculate_quality_score(big_battery_phone, priorities=[])
    with_priority, _ = calculate_quality_score(big_battery_phone, priorities=["battery"])
    assert with_priority > without_priority


def test_cheaper_phone_wins_when_specs_are_equal():
    cheap = make_phone("Cheap", 8000)
    expensive = make_phone("Expensive", 12000)
    ranked = rank_products([expensive, cheap], budget=15000)
    assert ranked[0]["name"] == "Cheap"


def test_better_specs_win_when_price_is_equal():
    weak = make_phone("Weak", 10000, battery=3500, ram=4)
    strong = make_phone("Strong", 10000, battery=5500, ram=8)
    ranked = rank_products([weak, strong], budget=15000)
    assert ranked[0]["name"] == "Strong"


def test_ranking_is_sorted_from_highest_score():
    phones = [make_phone("A", 9000), make_phone("B", 12000, battery=5500), make_phone("C", 6000, ram=3)]
    scores = [product["value_score"] for product in rank_products(phones, budget=15000)]
    assert scores == sorted(scores, reverse=True)


def test_ranking_does_not_change_the_original_products():
    phone = make_phone("A", 9000)
    rank_products([phone], budget=15000)
    assert "value_score" not in phone


def test_ranking_never_changes_the_price():
    phone = make_phone("A", 9000)
    ranked = rank_products([phone], budget=15000)
    assert ranked[0]["price_egp"] == 9000


def test_missing_spec_is_skipped_without_error():
    phone = make_phone("A", 9000)
    phone["camera_mp"] = None
    ranked = rank_products([phone], budget=15000)
    assert ranked[0]["value_score"] > 0


def test_unknown_priority_is_ignored():
    ranked = rank_products([make_phone("A", 9000)], budget=15000, priorities=["gaming"])
    assert len(ranked) == 1


def test_empty_list_gives_empty_ranking():
    assert rank_products([]) == []


def test_mixed_categories_are_rejected():
    laptop = {"name": "L", "category": "laptops", "price_egp": 20000,
              "battery_hours": 8, "ram_gb": 8, "storage_gb": 512}
    with pytest.raises(ValueError):
        rank_products([make_phone("A", 9000), laptop])
