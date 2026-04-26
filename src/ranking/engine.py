"""Ranking engine for cross-source product comparison."""

from __future__ import annotations

from typing import List

from src.models.product import Product


def rank_products(products: List[Product]) -> List[Product]:
    """Score and rank products by price, quality, and overall value."""
    if not products:
        return []

    prices = [p.price for p in products]
    min_price = min(prices)
    max_price = max(prices)
    price_range = max_price - min_price if max_price > min_price else 1.0

    for i, product in enumerate(sorted(products, key=lambda p: p.price)):
        product.price_rank = i + 1

    for product in products:
        product.quality_score = _quality_score(product)
        price_score = 1.0 - ((product.price - min_price) / price_range)
        discount_bonus = 0.0
        if product.discount_percent:
            discount_bonus = min(product.discount_percent / 100.0, 0.3)
        product.value_score = round(
            0.4 * price_score + 0.4 * product.quality_score + 0.2 * discount_bonus,
            3,
        )

    products.sort(key=lambda p: (p.value_score or 0), reverse=True)
    return products


def _quality_score(product: Product) -> float:
    score = 0.5
    if product.rating is not None:
        score = product.rating / 5.0
    if product.review_count and product.review_count > 100:
        score = min(score + 0.05, 1.0)
    if product.is_bestseller:
        score = min(score + 0.05, 1.0)
    return round(score, 3)
