import re

# The rule-based value score. 
# value score (0 to 100) = 70% quality score + 30% price score
#   quality score: how good the specs are (battery, RAM, ...), compared with a fixed range
#   price score:   how cheap the product is compared with the budget
# spec  shortcut of specification, e.g. "battery" or "camera"

QUALITY_SHARE = 0.7
PRICE_SHARE = 0.3

BASE_WEIGHT = 1       # every spec counts once
PRIORITY_WEIGHT = 2   # and twice if the user said it matters (e.g. "good camera")
STRONG_SPEC_SCORE = 0.75  # a spec at or above this is mentioned in the "reasons"

# For each category: the specs we score.
# "worst" gets 0 points and "best" gets full points. Values in between get a share,
# and values beyond the range are cut to 0 or full points.
SPEC_RULES = {
    "phones": {
        "battery": {"column": "battery_mah", "label": "Battery", "unit": "mAh", "worst": 3000, "best": 5500},
        "camera": {"column": "camera_mp", "label": "Main camera", "unit": "MP", "worst": 8, "best": 50},
        "ram": {"column": "ram_gb", "label": "RAM", "unit": "GB", "worst": 3, "best": 12},
        "storage": {"column": "storage_gb", "label": "Storage", "unit": "GB", "worst": 64, "best": 512},
    },
    "laptops": {
        "processor": {"column": "processor", "label": "Processor", "unit": "", "worst": 0, "best": 1, "tier": True},
        "battery": {"column": "battery_hours", "label": "Battery life", "unit": "hours", "worst": 4, "best": 16},
        "ram": {"column": "ram_gb", "label": "RAM", "unit": "GB", "worst": 4, "best": 16},
        "storage": {"column": "storage_gb", "label": "Storage", "unit": "GB", "worst": 128, "best": 512},
    },
    "headphones": {
        "battery": {"column": "battery_hours", "label": "Battery life", "unit": "hours", "worst": 5, "best": 40},
        "noise_cancelling": {"column": "noise_cancelling", "label": "Noise cancelling", "unit": "",
                             "worst": 0, "best": 1, "yes_no": True},
    },
}


# Specs that are shown to the user but not used in the score.
DISPLAY_ONLY_SPECS = [
    {"column": "processor", "label": "Processor", "unit": ""},
    {"column": "screen_inches", "label": "Screen", "unit": "inches"},
]


def build_spec_list(product):
    """A list like [{"label": "Battery", "value": "5500 mAh"}, ...] ready to show on a card."""
    specs = []
    for rule in SPEC_RULES[product["category"]].values():
        value = product.get(rule["column"])
        if value is None:
            continue
        if rule.get("yes_no"):
            text = "Yes" if value == 1 else "No"
        else:
            text = f"{value} {rule['unit']}"
        specs.append({"label": rule["label"], "value": text})

    for spec in DISPLAY_ONLY_SPECS:
        if any(spec["column"] == r["column"] for r in SPEC_RULES[product["category"]].values()):
            continue
        value = product.get(spec["column"])  
        if value is not None:
            specs.append({"label": spec["label"], "value": f"{value} {spec['unit']}".strip()})
    return specs


def score_one_spec(value, worst, best):
    """Turn a spec value into a number from 0 to 1."""
    score = (value - worst) / (best - worst) # normalize the value to a 0-1 range
    return max(0.0, min(1.0, score))


def calculate_quality_score(product, priorities):
    """Weighted average of the spec scores (0 to 1). Returns the score and each spec's score."""
    spec_scores = {}
    total_points = 0
    total_weight = 0

    for spec_name, rule in SPEC_RULES[product["category"]].items():
        value = product.get(rule["column"])
        if value is None:
            continue  

        if rule.get("tier"):
            match = re.search(r"(?:core\s+ultra\s+|core\s+i|ryzen\s+)([3579])", str(value), re.I)
            if not match:
                continue
            spec_score = {"3": .35, "5": .65, "7": .85, "9": 1.0}[match.group(1)]
        else:
            spec_score = score_one_spec(value, rule["worst"], rule["best"])
        spec_scores[spec_name] = spec_score

        weight = PRIORITY_WEIGHT if spec_name in priorities else BASE_WEIGHT
        total_points += spec_score * weight #  example: 0.8 * 2 = 1.6 points for a priority spec
        total_weight += weight  # example: 2 points for a priority spec, 1 point for a normal spec

    if total_weight == 0:
        return 0.0, spec_scores
    return total_points / total_weight, spec_scores # example: 1.6 / 2 = 0.8 quality score for a priority spec


def calculate_price_score(price, budget):
    """1.0 means almost free, 0.0 means the price is at (or above) the budget."""
    if price is None or not budget:
        return 0.0
    score = 1 - price / budget #example: 1 - 2000 / 4000 = 0.5 score for a product that costs half the budget
    return max(0.0, min(1.0, score)) 


def build_reasons(product, spec_scores):
    """Short sentences about the specs where this product is strong."""
    reasons = [] # like: ["Battery: 5500 mAh", "Main camera: 50 MP", "RAM: 12 GB"]
    for spec_name, spec_score in spec_scores.items():
        if spec_score < STRONG_SPEC_SCORE:
            continue
        rule = SPEC_RULES[product["category"]][spec_name]
        if rule.get("yes_no"):
            reasons.append(rule["label"])
        else:
            reasons.append(f"{rule['label']}: {product[rule['column']]} {rule['unit']}")
    return reasons



def rank_products(products, budget=None, priorities=None):
    """Score every product and return them best value first.

    products:   a list of product dictionaries from the search tool (one category only)
    budget:     the user's maximum price. If missing, the most expensive product is used.
    priorities: spec names the user cares about, e.g. ["camera", "battery"].
                Names that do not exist for the category are ignored.
    """
    if not products:
        return []

    categories = {product["category"] for product in products}
    if len(categories) > 1:
        raise ValueError("Products from different categories cannot be ranked together")

    priorities = priorities or []
    if budget is None:
        budget = max((p["price_egp"] for p in products if p["price_egp"] is not None), default=None)

    ranked_products = []
    for product in products:
        quality_score, spec_scores = calculate_quality_score(product, priorities)
        price_score = calculate_price_score(product["price_egp"], budget)
        value_score = 100 * (QUALITY_SHARE * quality_score + PRICE_SHARE * price_score)

        ranked_product = dict(product)  # a copy, so the original product is not changed
        ranked_product["value_score"] = round(value_score, 1)
        ranked_product["quality_score"] = round(100 * quality_score, 1)
        ranked_product["price_score"] = round(100 * price_score, 1)
        ranked_product["reasons"] = build_reasons(product, spec_scores)
        ranked_product["specs"] = build_spec_list(product)
        ranked_products.append(ranked_product)

    # Highest value score first. If two scores are equal, the cheaper product goes first.
    ranked_products.sort(key=lambda p: (-p["value_score"], (p["price_egp"] is None, p["price_egp"] or 0))) # means: sort by value_score descending, then by price_egp ascending
    return ranked_products
