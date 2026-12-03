# Tests for semantic search (Chroma). The real embedding model needs a download, so these
# tests use a tiny fake one that counts shared words. It is enough to test our own code:
# building the index, the filters and the shortlist.

import re

import pytest

from app.tools import semantic
from app.tools.compare import recommend_products


class WordCountEmbedding:
    """Turns text into 64 numbers by counting words. Similar words give similar numbers."""

    def __init__(self):
        pass

    def __call__(self, input):
        vectors = []
        for text in input:
            vector = [0.0] * 64
            for word in re.findall(r"[a-z]+", text.lower()):
                vector[hash(word) % 64] += 1.0
            vectors.append(vector)
        return vectors

    def name(self):
        return "word-count-test"

    def embed_query(self, input):
        return self(input)

    def is_legacy(self):
        return False


@pytest.fixture(autouse=True)
def use_fake_embeddings(monkeypatch, tmp_path):
    monkeypatch.setattr("app.tools.semantic.get_embedding_function", lambda: WordCountEmbedding())
    monkeypatch.setattr("app.tools.semantic.CHROMA_PATH", tmp_path / "chroma")


def test_index_contains_every_product():
    assert semantic.build_index() == 40
    assert semantic.get_collection().count() == 40


def test_rebuilding_the_index_does_not_create_duplicates():
    semantic.build_index()
    semantic.build_index()
    assert semantic.get_collection().count() == 40


def test_search_respects_category_price_and_brand_filters():
    semantic.build_index()
    ids = semantic.semantic_search("good battery", category="phones", max_price=15000, brands=["Xiaomi"])
    assert len(ids) > 0
    products = {p["id"]: p for p in semantic.search_products()}
    for product_id in ids:
        assert products[product_id]["category"] == "phones"
        assert products[product_id]["brand"] == "Xiaomi"
        assert products[product_id]["price_egp"] <= 15000


def test_search_finds_products_that_mention_the_words():
    semantic.build_index()
    ids = semantic.semantic_search("noise cancelling", category="headphones", top_n=3)
    products = {p["id"]: p for p in semantic.search_products()}
    assert all(products[i]["category"] == "headphones" for i in ids)


def test_search_on_an_empty_index_returns_nothing():
    assert semantic.semantic_search("anything") == []


def test_build_filter_formats():
    assert semantic.build_filter(None, None, None) is None
    assert semantic.build_filter("phones", None, None) == {"category": "phones"}
    combined = semantic.build_filter("phones", 15000, ["Samsung"])
    assert combined == {"$and": [
        {"category": "phones"},
        {"price_egp": {"$lte": 15000}},
        {"brand_lower": {"$in": ["samsung"]}},
    ]}


def test_recommend_with_needs_text_uses_the_shortlist(monkeypatch):
    monkeypatch.setattr("app.tools.semantic.semantic_search", lambda *args: [4, 6, 8])
    result = recommend_products("phones", max_price=15000, needs_text="good camera")
    assert {p["id"] for p in result["products"]} <= {4, 6, 8}


def test_recommend_still_works_when_semantic_search_breaks(monkeypatch):
    def broken_search(*args):
        raise RuntimeError("model could not be loaded")
    monkeypatch.setattr("app.tools.semantic.semantic_search", broken_search)

    result = recommend_products("phones", max_price=15000, needs_text="good camera")
    assert len(result["products"]) == 3
