"""2nd Swing Golf scraper using requests + BeautifulSoup."""

from __future__ import annotations

import re
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

from src.models.product import Product
from src.scrapers.base import BaseScraper


class SecondSwingScraper(BaseScraper):

    BASE_URL = "https://www.2ndswing.com"

    CATEGORY_PATHS = {
        "golf_drivers": "/golf-drivers/",
        "golf_irons": "/golf-irons/",
        "golf_balls": "/golf-balls/",
    }

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml",
    }

    @property
    def source_name(self) -> str:
        return "secondswing"

    def search(self, query: str, max_results: int = 20, category: str = "golf_drivers") -> List[Product]:
        path = self.CATEGORY_PATHS.get(category, "/golf-drivers/")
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

        for item in soup.select("li.product-item"):
            try:
                product = self._parse_item(item, category)
                if product:
                    products.append(product)
            except Exception:
                continue

        return products

    def _parse_item(self, item, category: str) -> Optional[Product]:
        brand_el = item.select_one(".product-brand")
        brand = brand_el.get_text(strip=True) if brand_el else None

        title_el = item.select_one(".p-title")
        cat_el = item.select_one(".product-category")
        if not title_el:
            return None

        title = title_el.get_text(strip=True)
        cat_text = cat_el.get_text(strip=True) if cat_el else ""
        name = f"{brand} {title} {cat_text}".strip() if brand else f"{title} {cat_text}".strip()

        if not name:
            return None

        link_el = item.select_one('a[href*="/golf-"]')
        source_url = link_el.get("href", "") if link_el else ""
        if source_url and not source_url.startswith("http"):
            source_url = self.BASE_URL + source_url

        box = item.select_one(".product-box")
        sku = box.get("data-sku", "") if box else ""
        if not sku:
            sku = name.replace(" ", "-").lower()[:30]

        price = self._extract_price(item)
        if price is None:
            return None

        original_price = self._extract_original_price(item)

        img_el = item.select_one("img")
        image_url = img_el.get("src") if img_el else None

        return Product(
            name=name,
            price=price,
            source="secondswing",
            source_url=source_url,
            source_product_id=sku,
            brand=brand,
            original_price=original_price,
            category=category,
            image_url=image_url,
            in_stock=True,
        )

    def _extract_price(self, item) -> Optional[float]:
        new_rate = item.select_one(".product-rate-new")
        if new_rate:
            price_el = new_rate.select_one(".prod-rate-price .price")
            if price_el:
                return self._parse_price_text(price_el.get_text(strip=True))

        prices = item.select(".price")
        if prices:
            return self._parse_price_text(prices[0].get_text(strip=True))

        return None

    def _extract_original_price(self, item) -> Optional[float]:
        was_el = item.select_one(".was-price .price")
        if was_el:
            return self._parse_price_text(was_el.get_text(strip=True))

        prices = item.select(".price")
        if len(prices) >= 2:
            second = self._parse_price_text(prices[1].get_text(strip=True))
            first = self._parse_price_text(prices[0].get_text(strip=True))
            if second and first and second > first:
                return second

        return None

    @staticmethod
    def _parse_price_text(text: str) -> Optional[float]:
        cleaned = re.sub(r"[^\d.]", "", text)
        try:
            return float(cleaned)
        except ValueError:
            return None

    @staticmethod
    def _matches_query(product: Product, query: str) -> bool:
        q = query.lower()
        name = product.name.lower()
        brand = (product.brand or "").lower()
        return any(term in name or term in brand for term in q.split())
