"""Private shopper profile, keyed only by the authenticated Google subject."""
import base64
import binascii
import io
import json
from contextlib import closing
from typing import Annotated, Literal

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field

from app.database.connection import get_connection


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    display_name: str = Field(default="", max_length=80)
    favorite_category: Literal["phones", "laptops", "headphones"] | None = None
    usual_budget_egp: int | None = Field(default=None, ge=1, le=10_000_000, strict=True)
    favorite_brands: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(
        default_factory=list, max_length=10
    )
    avatar: str | None = Field(default=None, max_length=400_000)


def get_profile(user):
    with closing(get_connection()) as db:
        row = db.execute(
            "SELECT display_name, favorite_category, usual_budget_egp, favorite_brands, avatar "
            "FROM shopper_profiles WHERE google_sub = ?", (user["sub"],)
        ).fetchone()
    return {
        **user,
        "name": (row["display_name"] if row else "") or user["name"],
        "favorite_category": row["favorite_category"] if row else None,
        "usual_budget_egp": row["usual_budget_egp"] if row else None,
        "favorite_brands": json.loads(row["favorite_brands"]) if row else [],
        "avatar": (
            "data:image/jpeg;base64," + base64.b64encode(row["avatar"]).decode("ascii")
            if row and row["avatar"] else None
        ),
    }


def normalize_avatar(encoded):
    if encoded is None:
        return None
    try:
        prefix, payload = encoded.split(",", 1)
        if prefix != "data:image/jpeg;base64":
            raise ValueError("Unexpected avatar format")
        source = base64.b64decode(payload, validate=True)
        with Image.open(io.BytesIO(source), formats=["JPEG"]) as image:
            if image.width > 1024 or image.height > 1024:
                raise ValueError("Avatar dimensions are too large")
            image.thumbnail((256, 256))
            target = io.BytesIO()
            clean = Image.new("RGB", image.size)
            clean.paste(image.convert("RGB"))
            clean.save(target, "JPEG", quality=85, optimize=True)
            return target.getvalue()
    except (ValueError, binascii.Error, OSError, UnidentifiedImageError, Image.DecompressionBombError):
        raise HTTPException(422, "Please choose a valid profile image.") from None


def save_profile(user, update: ProfileUpdate):
    changed_avatar = "avatar" in update.model_fields_set
    avatar = normalize_avatar(update.avatar) if changed_avatar else None
    brands = list({brand.casefold(): brand for brand in update.favorite_brands}.values())
    with closing(get_connection()) as db, db:
        db.execute(
            """
            INSERT INTO shopper_profiles
                (google_sub, display_name, favorite_category, usual_budget_egp, favorite_brands, avatar)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(google_sub) DO UPDATE SET
                display_name = CASE WHEN ? THEN excluded.display_name ELSE shopper_profiles.display_name END,
                favorite_category = CASE WHEN ? THEN excluded.favorite_category ELSE shopper_profiles.favorite_category END,
                usual_budget_egp = CASE WHEN ? THEN excluded.usual_budget_egp ELSE shopper_profiles.usual_budget_egp END,
                favorite_brands = CASE WHEN ? THEN excluded.favorite_brands ELSE shopper_profiles.favorite_brands END,
                avatar = CASE WHEN ? THEN excluded.avatar ELSE shopper_profiles.avatar END
            """,
            (user["sub"], update.display_name, update.favorite_category, update.usual_budget_egp,
             json.dumps(brands, ensure_ascii=False), avatar,
             *(field in update.model_fields_set for field in (
                 "display_name", "favorite_category", "usual_budget_egp", "favorite_brands", "avatar"
             ))),
        )
    return get_profile(user)
