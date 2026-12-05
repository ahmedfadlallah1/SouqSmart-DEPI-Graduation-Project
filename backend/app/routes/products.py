from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.tools.compare import recommend_products
from app.store_offers import offers_for, ranked_offers
from app.tools.search import find_products_by_ids, search_products

router = APIRouter()


class RecommendRequest(BaseModel):
    category: str
    max_price: int | None = Field(default=None, gt=0)
    min_price: int | None = Field(default=None, gt=0)
    required: list[str] = Field(default_factory=list, max_length=5)
    brands: list[str] = []
    priorities: list[str] = []
    needs_text: str | None = Field(default=None, max_length=200)


@router.get("/products")
def list_products(response: Response, category: str | None = None, max_price: int | None = None, brand: str | None = None,
                  min_price: int | None = None):
    """Browse the catalog. Example: /api/v1/products?category=phones&max_price=15000"""
    response.headers["Cache-Control"] = "no-store"
    try:
        brands = [brand] if brand else None
        return search_products(category=category, max_price=max_price, min_price=min_price, brands=brands)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/recommend")
def recommend(request: RecommendRequest):
    """Structured recommendation with no AI: filters, value score and comparison."""
    try:
        return recommend_products(
            request.category,
            max_price=request.max_price,
            min_price=request.min_price,
            required=request.required,
            brands=request.brands,
            priorities=request.priorities,
            needs_text=request.needs_text,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/products/{product_id}")
def product_details(product_id: int, response: Response):
    """One exact catalog product and its recorded retailer listings, without paid-link data."""
    response.headers["Cache-Control"] = "no-store"
    products = find_products_by_ids([product_id]) if 0 < product_id <= 2_147_483_647 else []
    if not products:
        raise HTTPException(status_code=404, detail="Product not found.")
    product = products[0]
    offers = offers_for(product)
    ranked, includes_shipping = ranked_offers(offers)
    available = {o["id"] for o in ranked}
    unranked = [o for o in offers if o["id"] not in available]
    best, _ = ranked_offers(offers, unconditional=True)
    # With mixed shipping information, keep displayed price and shipping separate.
    return {"product": product, "offers": ranked + unranked,
            "primary_offer_id": (best or ranked or unranked or [{}])[0].get("id"),
            "rank_includes_shipping": includes_shipping}
