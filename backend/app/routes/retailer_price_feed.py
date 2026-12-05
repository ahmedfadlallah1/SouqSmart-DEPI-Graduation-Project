import time

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.retailer_price_feed import (MAX_EVENT_SIZE, SIGNATURE_WINDOW, PriceUpdate,
                                     allowed_signature, apply_update, revision, source_settings)

router = APIRouter()


@router.get("/retailer-prices/status")
def status(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return revision()


@router.post("/retailer-prices/webhook/{source}")
async def receive_price(source: str, request: Request,
                        x_price_timestamp: str = Header(default=""),
                        x_price_signature: str = Header(default="")):
    setup = source_settings(source)
    if not setup:
        raise HTTPException(404, "Retailer source not enabled.")
    secret, mappings = setup
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_EVENT_SIZE:
            raise HTTPException(413, "Update too large.")
        body.extend(chunk)
    if not allowed_signature(source, secret, x_price_timestamp, x_price_signature, bytes(body)):
        raise HTTPException(401, "Invalid retailer signature.")
    try:
        event = PriceUpdate.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Invalid price update.")
    if event.updated_at > int(time.time()) + SIGNATURE_WINDOW:
        raise HTTPException(422, "Invalid observation timestamp.")
    if int(time.time()) - event.updated_at > 86400:
        raise HTTPException(422, "Observation is older than the permitted window.")
    listing = mappings.get(event.sku)
    if not listing:
        raise HTTPException(404, "Retailer SKU not mapped.")
    result = await run_in_threadpool(apply_update, event, listing)
    if result == "listing_changed":
        raise HTTPException(409, "Review this listing mapping again.")
    return {"result": result}
