"""Carl's Golfland scraper using requests + BeautifulSoup."""

from __future__ import annotations

import re
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

from src.models.product import Product
from src.scrapers.base import BaseScraper


class CarlsGolflandScraper(BaseScraper):

    BASE_URL = "https://www.carlsgolfland.com"

    CATEGORY_PATHS = {
        "golf_drivers": "/golf-clubs/drivers",
        "golf_irons": "/golf-clubs/irons",
        "golf_balls": "/golf-balls",
    }

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml",
    }

    KNOWN_BRANDS = [
        "PING", "TaylorMade", "Callaway", "Titleist", "Cobra",
        "Mizuno", "Cleveland", "Srixon", "Bridgestone", "Wilson",
        "Tour Edge", "Odyssey", "Xxio", "Adams",
    ]

    @property
    def source_name(self) -> str:
        return "carlsgolfland"

    def search(self, query: str, max_results: int = 20, category: str = "golf_drivers") -> List[Product]:
        path = self.CATEGORY_PATHS.get(category, "/golf-clubs/drivers")
        url = self.BASE_URL + path

        try:
            response = requests.get(url, headers=self.HEADERS, timeout=15)
            response.raise_for_status()
        except requests.RequestException:
            return []

        products = self._parse_results(response.text, category)
        products = self._validate_and_filter(products)

        if query and query.lower() not in ("golf drivers", "drivers", "golf driver"):
            products = [p for p in products if self._matches_query(p, query)]

        return products[:max_results]

    def _parse_results(self, html: str, category: str) -> List[Product]:
        soup = BeautifulSoup(html, "lxml")
        products = []

        for item in soup.select("div.product-item"):
            try:
                product = self._parse_item(item, category)
                if product:
                    products.append(product)
            except Exception:
                continue

        return products

    def _parse_item(self, item, category: str) -> Optional[Product]:
        name_el = item.select_one("a.product-item-link")
        if not name_el:
            return None
        name = name_el.get_text(strip=True)
        if not name:
            return None

        # Remove "- ON SALE" suffix
        name = re.sub(r"\s*-\s*ON SALE\s*$", "", name, flags=re.IGNORECASE)

        link_el = item.select_one("a.product-item-photo") or item.select_one("a.product-item-link")
        source_url = link_el.get("href", "") if link_el else ""
        if source_url and not source_url.startswith("http"):
            source_url = self.BASE_URL + source_url

        sku = source_url.rstrip("/").split("/")[-1] if source_url else name.replace(" ", "-").lower()[:30]

        price = self._extract_price(item)
        if price is None:
            return None

        original_price = self._extract_original_price(item)

        brand = self._extract_brand(name)

        img_el = item.select_one("img.product-image-photo")
        image_url = img_el.get("src") if img_el else None

        return Product(
            name=name,
            price=price,
            source="carlsgolfland",
            source_url=source_url,
            source_product_id=sku,
            brand=brand,
            original_price=original_price,
            category=category,
            image_url=image_url,
            in_stock=True,
        )

    def _extract_price(self, item) -> Optional[float]:
        price_el = item.select_one(".normal-price [data-price-amount]")
        if price_el:
            try:
                return float(price_el.get("data-price-amount"))
            except (ValueError, TypeError):
                pass

        price_el = item.select_one("[data-price-amount]")
        if price_el:
            try:
                return float(price_el.get("data-price-amount"))
            except (ValueError, TypeError):
                pass

        return None

    def _extract_original_price(self, item) -> Optional[float]:
        old_el = item.select_one(".old-price [data-price-amount]")
        if old_el:
            try:
                return float(old_el.get("data-price-amount"))
            except (ValueError, TypeError):
                pass
        return None

    def _extract_brand(self, name: str) -> Optional[str]:
        name_lower = name.lower()
        for brand in self.KNOWN_BRANDS:
            if brand.lower() in name_lower:
                return brand
        parts = name.split()
        return parts[0] if parts else None

    @staticmethod
    def _matches_query(product: Product, query: str) -> bool:
        q = query.lower()
        name = product.name.lower()
        brand = (product.brand or "").lower()
        return any(term in name or term in brand for term in q.split())
