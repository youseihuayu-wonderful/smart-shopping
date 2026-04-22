"""Abstract base scraper interface.

All site-specific scrapers (Amazon, Best Buy, Walmart) must implement this
interface to ensure consistent behavior across the search pipeline.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from src.models.product import Product


class BaseScraper(ABC):
    """Base class for all product scrapers."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Return the source identifier (e.g., 'amazon', 'bestbuy', 'walmart')."""

    @abstractmethod
    def search(self, query: str, max_results: int = 10) -> list[Product]:
        """Search for products matching the query.

        Args:
            query: Product search term (e.g., "wireless headphones").
            max_results: Maximum number of products to return.

        Returns:
            List of Product objects with at least the required fields populated.
            Products that fail validation are excluded.
        """

    def _validate_and_filter(self, products: list[Product]) -> list[Product]:
        """Filter out invalid products after scraping."""
        valid = []
        for p in products:
            errors = p.validate()
            if not errors:
                valid.append(p)
        return valid
