# RAG: semantic search with Chroma.
import hashlib
import json

import chromadb
from chromadb.utils import embedding_functions

from app.config import CHROMA_PATH, EMBEDDING_MODEL
from app.tools.search import search_products
from app.tools.scoring import build_spec_list

COLLECTION_NAME = "products_multilingual_v3"
INDEX_VERSION = ":specs-v4"

_embedding_function = None


def get_embedding_function():
    """Load the multilingual model; the first index build downloads it."""
    global _embedding_function
    if _embedding_function is None:
        _embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=EMBEDDING_MODEL
        )
    return _embedding_function


def get_collection():
    client = chromadb.PersistentClient(path=str(CHROMA_PATH))
    return client.get_or_create_collection(
        name=COLLECTION_NAME, embedding_function=get_embedding_function()
    )


def make_document_text(product):
    """The text that gets turned into an embedding."""
    category_labels = {"phones": "موبايل هاتف", "laptops": "لابتوب كمبيوتر", "headphones": "سماعة صوت"}
    spec_labels = {"Battery": "بطارية", "Battery life": "مدة البطارية", "Main camera": "كاميرا",
                   "Storage": "مساحة تخزين", "RAM": "رام ذاكرة", "Noise cancelling": "عزل الضوضاء",
                   "Processor": "معالج", "Screen": "شاشة"}
    specs = ", ".join(f"{x['label']} {spec_labels.get(x['label'], '')}: {x['value']}"
                      for x in build_spec_list(product))
    review = f" Verified review: {product['review_excerpt']}" if product.get("review_url") else ""
    category = product["category"]
    return (f"{product['name']} ({product['brand']} {category} {category_labels[category]}). "
            f"{product['description']} {specs}.{review}")


def _specs_revision(products):
    records = sorted((p["id"], make_document_text(p)) for p in products)
    return hashlib.sha256(json.dumps(records, ensure_ascii=False).encode()).hexdigest() + INDEX_VERSION


def build_index():
    """Copy every product from SQLite into Chroma (replacing what was there before)."""
    products = search_products()
    collection = get_collection()

    old_ids = collection.get()["ids"]
    if old_ids:
        collection.delete(ids=old_ids)

    collection.add(
        ids=[str(product["id"]) for product in products],
        documents=[make_document_text(product) for product in products],
        metadatas=[
            {
                "category": product["category"],
                "brand_lower": product["brand"].lower(),
                "product_id": product["id"],
            }
            for product in products
        ],
    )
    (CHROMA_PATH / "catalog-revision.txt").write_text(_specs_revision(products), encoding="ascii")
    return len(products)


def build_filter(category, max_price, brands, eligible_ids=None):
    """Turn our filters into Chroma's 'where' format. Returns None if there are no filters."""
    conditions = []
    if category:
        conditions.append({"category": category})
    if max_price:
        conditions.append({"price_egp": {"$lte": max_price}})
    if brands:
        conditions.append({"brand_lower": {"$in": [brand.lower() for brand in brands]}})

    if eligible_ids:
        conditions.append({"product_id": {"$in": eligible_ids}})

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


def semantic_search(text, category=None, max_price=None, brands=None, top_n=6, eligible_ids=None):
    """Return the ids of the products closest in meaning to the text, best first."""
    if eligible_ids == []:
        return []
    stamp = CHROMA_PATH / "catalog-revision.txt"
    if not stamp.exists() or stamp.read_text(encoding="ascii") != _specs_revision(search_products()):
        return []
    if max_price:
        current = [p["id"] for p in search_products(category=category, brands=brands, max_price=max_price)]
        allow = set(eligible_ids) if eligible_ids is not None else None
        eligible_ids = [pid for pid in current if allow is None or pid in allow]
        if not eligible_ids:
            return []
    collection = get_collection()
    if collection.count() == 0:
        return []

    results = collection.query(
        query_texts=[text],
        n_results=top_n,
        where=build_filter(category, None, brands, eligible_ids),
    )
    return [int(product_id) for product_id in results["ids"][0]]


if __name__ == "__main__":
    print(f"Indexed {build_index()} products in Chroma.")
