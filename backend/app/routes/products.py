from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.tools.compare import recommend_products
from app.tools.search import search_products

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
def list_products(category: str | None = None, max_price: int | None = None, brand: str | None = None,
                  min_price: int | None = None):
    """Browse the catalog. Example: /api/v1/products?category=phones&max_price=15000"""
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
