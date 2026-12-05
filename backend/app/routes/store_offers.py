"""Public offer destinations and privacy-minimal click collection."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.auth import ensure_same_origin
from app.store_offers import destination_for, offers_for, record_click
from app.tools.search import find_products_by_ids, search_products

router = APIRouter()


class OutboundClick(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: UUID
    product_id: int = Field(strict=True, gt=0, le=2_147_483_647)
    offer_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,47}$")
    placement: Literal["catalog", "product_details", "chat", "wishlist"]


@router.get("/store-offers/links")
def offer_links(response: Response):
    response.headers["Cache-Control"] = "public, max-age=60"
    return [{"product_id": o["product_id"], "offer_id": o["id"], "canonical_url": o["url"], **destination_for(o)}
            for product in search_products() for o in offers_for(product)]


@router.post("/store-offers/clicks", status_code=204)
def click(payload: OutboundClick, request: Request):
    ensure_same_origin(request)
    products = find_products_by_ids([payload.product_id])
    selected = next((o for o in offers_for(products[0]) if o["id"] == payload.offer_id), None) if products else None
    if not selected:
        raise HTTPException(status_code=404, detail="Offer not found.")
    record_click(str(payload.event_id), selected, payload.placement)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
