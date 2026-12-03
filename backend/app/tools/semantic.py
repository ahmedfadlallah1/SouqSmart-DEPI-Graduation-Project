# RAG: semantic search with Chroma.
import chromadb
from chromadb.utils import embedding_functions

from app.config import CHROMA_PATH, EMBEDDING_MODEL
from app.tools.search import search_products

COLLECTION_NAME = "products"

_embedding_function = None


def get_embedding_function():
    """Load the embedding model once. The first run downloads it (about 90 MB)."""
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
    return (f"{product['name']} ({product['brand']} {product['category']}). "
            f"{product['description']} Customer review: {product['review_excerpt']}")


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
                "price_egp": product["price_egp"],
            }
            for product in products
        ],
    )
    return len(products)


def build_filter(category, max_price, brands):
    """Turn our filters into Chroma's 'where' format. Returns None if there are no filters."""
    conditions = []
    if category:
        conditions.append({"category": category})
    if max_price:
        conditions.append({"price_egp": {"$lte": max_price}})
    if brands:
        conditions.append({"brand_lower": {"$in": [brand.lower() for brand in brands]}})

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


def semantic_search(text, category=None, max_price=None, brands=None, top_n=6):
    """Return the ids of the products closest in meaning to the text, best first."""
    collection = get_collection()
    if collection.count() == 0:
        return []

    results = collection.query(
        query_texts=[text],
        n_results=top_n,
        where=build_filter(category, max_price, brands),
    )
    return [int(product_id) for product_id in results["ids"][0]]


if __name__ == "__main__":
    print(f"Indexed {build_index()} products in Chroma.")
