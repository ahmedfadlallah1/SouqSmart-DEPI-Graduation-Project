from app.agent.model_identity import requested_models

CATALOG = [
    {"name":"Apple iPhone 16", "storage_gb":128},
    {"name":"Apple iPhone 15", "storage_gb":128},
    {"name":"Samsung Galaxy A56 5G", "storage_gb":256},
    {"name":"Xiaomi Redmi Note 14 Pro", "spec_variant":"4G · 256GB"},
]


def test_number_suffix_and_capacity_do_not_substitute_models():
    for text in ("ايفون ١٣ بروماكس", "iPhone 15 Pro Max", "iPhone 16e", "iPhone 16 256GB",
                 "Samsung Galaxy A56 4G", "Redmi Note 14"):
        missing, matched = requested_models(text, CATALOG)
        assert len(missing) == 1 and not matched, text
    for text, row in (("ايفون ١٦ 128 جيجا", 0), ("Galaxy A56 256 GB", 2), ("ريدمي نوت 14 برو", 3)):
        assert requested_models(text, CATALOG) == ([], [CATALOG[row]])


def test_multi_model_request_checks_each_generation():
    missing, matched = requested_models("قارن iPhone 15 وiPhone 13 Pro Max", CATALOG)
    assert missing == ["iPhone 13 pro max"]
    assert matched == [CATALOG[1]]
