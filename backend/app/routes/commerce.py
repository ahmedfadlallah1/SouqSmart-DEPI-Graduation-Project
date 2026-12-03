"""Authenticated wishlist, cart, and demo-order API."""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from app import commerce
from app.auth import CurrentUser, current_user


def private_response(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/shop", dependencies=[Depends(private_response)])
Shopper = Annotated[CurrentUser, Depends(current_user)]
ProductId = Annotated[int, Path(ge=1, le=commerce.MAX_PRODUCT_ID)]


class ShopBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WishlistChange(ShopBody):
    saved: StrictBool


class CartItem(ShopBody):
    product_id: int = Field(strict=True, ge=1, le=commerce.MAX_PRODUCT_ID)
    quantity: int = Field(strict=True, ge=1, le=commerce.MAX_QUANTITY)


class CartAdd(ShopBody):
    items: list[CartItem] = Field(min_length=1, max_length=100)


class QuantityChange(ShopBody):
    quantity: int = Field(strict=True, ge=0, le=commerce.MAX_QUANTITY)


class Checkout(ShopBody):
    idempotency_key: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    cart_revision: str = Field(min_length=64, max_length=64, pattern=r"^[a-f0-9]+$")


@router.get("/wishlist")
def wishlist(user: Shopper):
    return commerce.get_wishlist(user["sub"])


@router.put("/wishlist/{product_id}")
def update_wishlist(product_id: ProductId, body: WishlistChange, user: Shopper):
    return commerce.set_wishlist(user["sub"], product_id, body.saved)


@router.get("/cart")
def cart(user: Shopper):
    return commerce.get_cart(user["sub"])


@router.post("/cart/add")
def add_to_cart(body: CartAdd, user: Shopper):
    return commerce.add_cart_items(user["sub"], body.items)


@router.put("/cart/{product_id}")
def update_cart(product_id: ProductId, body: QuantityChange, user: Shopper):
    return commerce.set_cart_quantity(user["sub"], product_id, body.quantity)


@router.post("/orders")
def checkout(body: Checkout, user: Shopper):
    return commerce.create_order(user["sub"], body.idempotency_key, body.cart_revision)


@router.get("/orders")
def orders(user: Shopper):
    return commerce.get_orders(user["sub"])


@router.get("/orders/{order_id}")
def order(order_id: Annotated[str, Path(min_length=32, max_length=32, pattern=r"^[a-f0-9]+$")], user: Shopper):
    return commerce.get_order(user["sub"], order_id)
