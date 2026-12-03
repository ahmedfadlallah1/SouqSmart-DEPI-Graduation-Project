# The project's success metric: "correctly identifies the best-value option within a
# defined budget in at least 8 out of 10 test cases".
#
# IMPORTANT: the "expected" winners below are a human judgment of which product a sensible
# shopper would pick. They are NOT calculated by the formula. A person on your team should
# review them. If the expected answers are adjusted just to match the formula,
# this test proves nothing.

from app.tools.compare import recommend_products

TEST_CASES = [
    {"category": "phones", "budget": 15000, "priorities": ["camera", "battery"], "expected": "Xiaomi Redmi Note 14 Pro"},
    {"category": "phones", "budget": 10000, "priorities": [], "expected": "Infinix Note 40"},
    {"category": "phones", "budget": 7000, "priorities": [], "expected": "Xiaomi Redmi 14C"},
    {"category": "phones", "budget": 25000, "priorities": ["battery"], "expected": "Xiaomi Redmi Note 14"},
    {"category": "phones", "budget": 13000, "priorities": ["ram", "storage"], "expected": "Infinix Note 40"},
    {"category": "laptops", "budget": 45000, "priorities": [], "expected": "HP Pavilion 14"},
    {"category": "laptops", "budget": 30000, "priorities": ["battery"], "expected": "Lenovo IdeaPad Slim 3 15"},
    {"category": "laptops", "budget": 40000, "priorities": ["battery"], "expected": "HP Pavilion 14"},
    {"category": "headphones", "budget": 5000, "priorities": ["noise_cancelling"], "expected": "Anker Soundcore Q30"},
    {"category": "headphones", "budget": 20000, "priorities": [], "expected": "Anker Soundcore Q30"},
]


def test_there_are_ten_test_cases():
    assert len(TEST_CASES) == 10


def test_best_value_is_correct_in_at_least_8_of_10_cases():
    wrong_answers = []

    for case in TEST_CASES:
        result = recommend_products(case["category"], max_price=case["budget"], priorities=case["priorities"])
        winner = result["products"][0]["name"]
        if winner != case["expected"]:
            wrong_answers.append(
                f"{case['category']} under {case['budget']}: expected {case['expected']}, got {winner}"
            )

    correct_count = len(TEST_CASES) - len(wrong_answers)
    assert correct_count >= 8, f"Only {correct_count}/10 correct. Wrong: {wrong_answers}"
