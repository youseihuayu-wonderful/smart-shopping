"""Amazon product scraper using requests + BeautifulSoup."""

from __future__ import annotations

import re
import time
import random
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

from src.models.product import Product
from src.scrapers.base import BaseScraper


class AmazonScraper(BaseScraper):

    BASE_URL = "https://www.amazon.com/s"

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
    }

    @property
    def source_name(self) -> str:
        return "amazon"

    def search(self, query: str, max_results: int = 10, category: str = "golf_drivers") -> List[Product]:
        """Search Amazon for products matching the query."""
        params = {"k": query, "ref": "nb_sb_noss"}
        try:
            response = requests.get(
                self.BASE_URL,
                params=params,
                headers=self.HEADERS,
                timeout=15,
            )
            response.raise_for_status()
        except requests.RequestException:
            return []

        products = self._parse_search_results(response.text, category)
        products = self._validate_and_filter(products)
        return products[:max_results]

    def _parse_search_results(self, html: str, category: str) -> List[Product]:
        """Parse Amazon search results HTML into Product objects."""
        soup = BeautifulSoup(html, "lxml")
        products = []

        items = soup.select('[data-component-type="s-search-result"]')

        for item in items:
            try:
                product = self._parse_single_item(item, category)
                if product:
                    products.append(product)
            except Exception:
                continue

        return products

    def _parse_single_item(self, item, category: str) -> Optional[Product]:
        """Parse a single search result item."""
        # ASIN
        asin = item.get("data-asin", "")
        if not asin:
            return None

        # Product name
        title_el = item.select_one("h2 a span") or item.select_one("h2 span")
        if not title_el:
            return None
        name = title_el.get_text(strip=True)
        if not name:
            return None

        # Product URL
        link_el = item.select_one("h2 a")
        href = link_el.get("href", "") if link_el else ""
        if href and not href.startswith("http"):
            source_url = "https://www.amazon.com" + href
        else:
            source_url = href or "https://www.amazon.com/dp/" + asin

        # Price
        price = self._extract_price(item)
        if price is None:
            return None

        # Original price (strikethrough)
        original_price = self._extract_original_price(item)

        # Rating
        rating = self._extract_rating(item)

        # Review count
        review_count = self._extract_review_count(item)

        # Image
        img_el = item.select_one("img.s-image")
        image_url = img_el.get("src") if img_el else None

        # Brand (from name heuristic — first word or two before the product type)
        brand = self._extract_brand(name)

        # Bestseller badge
        is_bestseller = bool(item.select_one('[data-component-type="s-status-badge-component"]'))

        # Prime
        is_prime = bool(item.select_one(".s-prime") or item.select_one('[aria-label="Amazon Prime"]'))

        return Product(
            name=name,
            price=price,
            source="amazon",
            source_url=source_url,
            source_product_id=asin,
            brand=brand,
            original_price=original_price,
            rating=rating,
            review_count=review_count,
            is_bestseller=is_bestseller,
            category=category,
            image_url=image_url,
            in_stock=True,
            is_prime=is_prime,
        )

    def _extract_price(self, item) -> Optional[float]:
        """Extract current price from a search result item."""
        # Try whole + fraction format
        whole_el = item.select_one(".a-price:not(.a-text-price) .a-price-whole")
        frac_el = item.select_one(".a-price:not(.a-text-price) .a-price-fraction")
        if whole_el:
            whole = whole_el.get_text(strip=True).replace(",", "").replace(".", "")
            frac = frac_el.get_text(strip=True) if frac_el else "00"
            try:
                return float(f"{whole}.{frac}")
            except ValueError:
                pass

        # Try offscreen price text
        price_el = item.select_one(".a-price .a-offscreen")
        if price_el:
            return self._parse_price_text(price_el.get_text(strip=True))

        return None

    def _extract_original_price(self, item) -> Optional[float]:
        """Extract original (strikethrough) price."""
        orig_el = item.select_one(".a-text-price .a-offscreen")
        if orig_el:
            return self._parse_price_text(orig_el.get_text(strip=True))
        return None

    def _extract_rating(self, item) -> Optional[float]:
        """Extract star rating."""
        rating_el = item.select_one('[aria-label*="out of 5 stars"]')
        if rating_el:
            label = rating_el.get("aria-label", "")
            match = re.search(r"([\d.]+)\s+out of", label)
            if match:
                return float(match.group(1))
        return None

    def _extract_review_count(self, item) -> Optional[int]:
        """Extract number of reviews."""
        review_el = item.select_one('[aria-label*="ratings"]') or item.select_one(
            '.s-underline-text'
        )
        if review_el:
            text = review_el.get_text(strip=True).replace(",", "")
            match = re.search(r"([\d]+)", text)
            if match:
                return int(match.group(1))
        return None

    def _extract_brand(self, name: str) -> Optional[str]:
        """Extract brand from product name (heuristic)."""
        known_golf_brands = [
            "TaylorMade", "Callaway", "Titleist", "Ping", "Cobra",
            "Mizuno", "Cleveland", "Srixon", "Bridgestone", "Wilson",
            "Odyssey", "Scotty Cameron", "Vokey", "Adams", "Tour Edge",
        ]
        name_lower = name.lower()
        for brand in known_golf_brands:
            if brand.lower() in name_lower:
                return brand
        # Fallback: first word
        parts = name.split()
        return parts[0] if parts else None

    @staticmethod
    def _parse_price_text(text: str) -> Optional[float]:
        """Parse a price string like '$299.99' into a float."""
        cleaned = re.sub(r"[^\d.]", "", text)
        try:
            return float(cleaned)
        except ValueError:
            return None
