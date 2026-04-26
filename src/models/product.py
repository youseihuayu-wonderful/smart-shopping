"""Unified product schema for cross-site comparison."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, List


VALID_SOURCES = {"secondswing", "carlsgolfland", "golfdiscount"}
VALID_CATEGORIES = {"golf_drivers", "golf_irons", "golf_balls", "golf_accessories", "headphones"}


@dataclass
class Product:
    # Required — every source must provide these
    name: str
    price: float
    source: str
    source_url: str
    source_product_id: str

    # Optional — best-effort from each source
    brand: str | None = None
    original_price: float | None = None
    currency: str = "USD"

    rating: float | None = None
    review_count: int | None = None
    is_bestseller: bool = False

    category: str = "golf_drivers"
    image_url: str | None = None
    description: str | None = None
    key_features: List[str] = field(default_factory=list)

    in_stock: bool = True
    is_prime: bool = False
    shipping_info: str | None = None

    # Computed by ranking engine — never from API
    price_rank: int | None = None
    quality_score: float | None = None
    value_score: float | None = None

    def validate(self) -> list[str]:
        """Return a list of validation errors. Empty list means valid."""
        errors = []

        if not self.name or not self.name.strip():
            errors.append("name is required")

        if self.price is None or self.price < 0:
            errors.append("price must be non-negative")

        if self.source not in VALID_SOURCES:
            errors.append(f"source must be one of {VALID_SOURCES}")

        if not self.source_url:
            errors.append("source_url is required")

        if not self.source_product_id:
            errors.append("source_product_id is required")

        if self.rating is not None and not (0.0 <= self.rating <= 5.0):
            errors.append("rating must be between 0.0 and 5.0")

        if self.review_count is not None and self.review_count < 0:
            errors.append("review_count must be non-negative")

        if self.category not in VALID_CATEGORIES:
            errors.append(f"category must be one of {VALID_CATEGORIES}")

        return errors

    @property
    def is_valid(self) -> bool:
        return len(self.validate()) == 0

    @property
    def discount_percent(self) -> float | None:
        """Calculate discount percentage if original price is available."""
        if self.original_price and self.original_price > self.price:
            return round((1 - self.price / self.original_price) * 100, 1)
        return None

    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "name": self.name,
            "price": self.price,
            "source": self.source,
            "source_url": self.source_url,
            "source_product_id": self.source_product_id,
            "brand": self.brand,
            "original_price": self.original_price,
            "currency": self.currency,
            "rating": self.rating,
            "review_count": self.review_count,
            "is_bestseller": self.is_bestseller,
            "category": self.category,
            "image_url": self.image_url,
            "description": self.description,
            "key_features": self.key_features,
            "in_stock": self.in_stock,
            "is_prime": self.is_prime,
            "shipping_info": self.shipping_info,
            "discount_percent": self.discount_percent,
            "price_rank": self.price_rank,
            "quality_score": self.quality_score,
            "value_score": self.value_score,
        }
