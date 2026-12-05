"""Recognize explicit commercial model identities without fuzzy substitutions."""
import re
import unicodedata

_PHONE = re.compile(
    r"(?:(?<![\w-])|(?<=و))(?:(?P<apple>i\s*phone|اي\s*فون)\s*(?P<apple_no>\d{1,2})"
    r"(?:\s*(?P<apple_suffix>pro\s*max|برو\s*ماكس|pro|برو|plus|بلس|mini|ميني|e))?\b"
    r"|(?P<samsung>(?:samsung\s+)?galaxy|(?:سامسونج\s+)?جالاكسي|سامسونج)\s*"
    r"(?P<galaxy_no>[asmfz]\s*\d{1,2})(?:\s*(?P<galaxy_suffix>ultra|الترا|plus|بلس|fe|\+))?(?!\w)"
    r"|(?P<redmi>redmi\s*note|ريدمي\s*نوت)\s*(?P<redmi_no>\d{1,2})"
    r"(?:\s*(?P<redmi_suffix>pro\s*(?:plus|\+)|برو\s*بلس|pro|برو))?(?!\w))"
)
_VARIANT = re.compile(r"(?<!\w)(\d{2,4})\s*(?:gb\b|gib\b|جيجا(?:بايت)?)")
_NETWORK = re.compile(r"(?<!\w)([45])\s*g\b")
_SUFFIX = {"بروماكس":"promax", "برو":"pro", "بلس":"plus", "+":"plus", "ميني":"mini",
           "الترا":"ultra", "pro+":"proplus", "بروبلس":"proplus"}
_AR = str.maketrans("أإآى", "اااي")


def _normalized(text):
    text = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text.casefold()).translate(_AR)
    return "".join(str(unicodedata.decimal(char)) if char.isdecimal() else char for char in text)


def model_spans(text):
    for match in _PHONE.finditer(text):
        for brand, number, suffix in (("apple", "apple_no", "apple_suffix"),
                                      ("samsung", "galaxy_no", "galaxy_suffix"),
                                      ("redmi", "redmi_no", "redmi_suffix")):
            if match[brand]:
                ending = re.sub(r"\s+", "", match[suffix] or "")
                yield (brand, re.sub(r"\s+", "", match[number]), _SUFFIX.get(ending, ending)), match.group(), match.span()
                break


def _models(text):
    for key, label, _ in model_spans(text):
        yield key, label


def requested_models(text, catalog):
    """Return missing labels and exact candidate rows for explicit supported models.

    Missing is different from a fuzzy hit. Capacity/network checks are applied
    only to a single named product so a comparison can't mix up variants.
    """
    question = _normalized(text)
    models = list(dict(_models(question)).items())
    if not models:
        return [], []
    capacities = set(_VARIANT.findall(question)) if len(models) == 1 else set()
    networks = set(_NETWORK.findall(question)) if len(models) == 1 else set()
    missing, matched = [], []
    for identity, label in models:
        candidates = []
        for row in catalog:
            name = _normalized(row["name"])
            if not any(key == identity for key, _ in _models(name)):
                continue
            variant = _normalized(row["name"] + " " + (row.get("spec_variant") or ""))
            sizes = set(_VARIANT.findall(variant))
            if row.get("storage_gb"):
                sizes.add(str(row["storage_gb"]))
            if not capacities <= sizes or not networks <= set(_NETWORK.findall(variant)):
                continue
            candidates.append(row)
        if candidates:
            matched.extend(candidates)
        else:
            extras = [*(f"{n} GB" for n in sorted(capacities)), *(f"{n}G" for n in sorted(networks))]
            label = re.sub(r"\biphone\b", "iPhone", label)
            missing.append(" ".join([label, *(part for part in extras if part.casefold() not in label.casefold())]))
    return missing, matched


def has_explicit_model(text):
    return _PHONE.search(_normalized(text)) is not None
