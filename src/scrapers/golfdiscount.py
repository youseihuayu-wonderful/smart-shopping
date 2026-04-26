"""Golf Discount scraper using requests + BeautifulSoup."""

from __future__ import annotations

import re
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

from src.models.product import Product
from src.scrapers.base import BaseScraper


class GolfDiscountScraper(BaseScraper):

    BASE_URL = "https://www.golfdiscount.com"

    CATEGORY_PATHS = {
        "golf_drivers": "/collections/golf-clubs-drivers",
        "golf_irons": "/collections/golf-clubs-irons",
        "golf_balls": "/collections/golf-balls",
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
        "TaylorMade", "Callaway", "Titleist", "Ping", "Cobra",
        "Mizuno", "Cleveland", "Srixon", "Bridgestone", "Wilson",
        "Tour Edge", "Odyssey", "Xxio", "Adams",
    ]

    @property
    def source_name(self) -> str:
        return "golfdiscount"

    def search(self, query: str, max_results: int = 20, category: str = "golf_drivers") -> List[Product]:
        path = self.CATEGORY_PATHS.get(category, "/collections/golf-clubs-drivers")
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

        for card in soup.select("div.card"):
            try:
                product = self._parse_card(card, category)
                if product:
                    products.append(product)
            except Exception:
                continue

        return products

    def _parse_card(self, card, category: str) -> Optional[Product]:
        name_el = card.select_one("h3 a") or card.select_one(".card__heading a")
        if not name_el:
            return None
        name = name_el.get_text(strip=True)
        if not name:
            return None

        link_el = card.select_one("a.full-unstyled-link") or name_el
        href = link_el.get("href", "")
        if href and not href.startswith("http"):
            source_url = self.BASE_URL + href
        else:
            source_url = href

        slug = href.rstrip("/").split("/")[-1] if href else name.replace(" ", "-").lower()[:30]

        price = self._extract_price(card)
        if price is None:
            return None

        original_price = self._extract_original_price(card)

        brand = self._extract_brand(name)

        img_el = card.select_one("img")
        image_url = None
        if img_el:
            src = img_el.get("src", "")
            if src.startswith("//"):
                image_url = "https:" + src
            elif src:
                image_url = src

        return Product(
            name=name,
            price=price,
            source="golfdiscount",
            source_url=source_url,
            source_product_id=slug,
            brand=brand,
            original_price=original_price,
            category=category,
            image_url=image_url,
            in_stock=True,
        )

    def _extract_price(self, card) -> Optional[float]:
        sale_el = card.select_one(".price-item--sale")
        if sale_el:
            return self._parse_price_text(sale_el.get_text(strip=True))

        regular_els = card.select(".price-item--regular")
        if regular_els:
            return self._parse_price_text(regular_els[0].get_text(strip=True))

        return None

    def _extract_original_price(self, card) -> Optional[float]:
        sale_container = card.select_one(".price__sale")
        if sale_container:
            regular_in_sale = sale_container.select_one(".price-item--regular")
            if regular_in_sale:
                return self._parse_price_text(regular_in_sale.get_text(strip=True))
        return None

    def _extract_brand(self, name: str) -> Optional[str]:
        name_lower = name.lower()
        for brand in self.KNOWN_BRANDS:
            if brand.lower() in name_lower:
                return brand
        parts = name.split()
        return parts[0] if parts else None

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
