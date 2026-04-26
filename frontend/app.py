"""Smart Golf Shopping — Cross-retailer comparison tool."""

from __future__ import annotations

import sys
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st

from src.scrapers.secondswing import SecondSwingScraper
from src.scrapers.carlsgolfland import CarlsGolflandScraper
from src.scrapers.golfdiscount import GolfDiscountScraper
from src.ranking.engine import rank_products

st.set_page_config(
    page_title="Smart Golf Shopping",
    page_icon="⛳",
    layout="wide",
)

SOURCE_LABELS = {
    "secondswing": "2nd Swing Golf",
    "carlsgolfland": "Carl's Golfland",
    "golfdiscount": "Golf Discount",
}

SCRAPERS = {
    "secondswing": SecondSwingScraper(),
    "carlsgolfland": CarlsGolflandScraper(),
    "golfdiscount": GolfDiscountScraper(),
}


def main():
    st.title("Smart Golf Shopping")
    st.markdown("Compare golf equipment prices across **2nd Swing Golf**, **Carl's Golfland**, and **Golf Discount** in real time.")

    col1, col2, col3 = st.columns([3, 1, 1])
    with col1:
        query = st.text_input("Search golf products", value="golf drivers", key="search_query")
    with col2:
        category = st.selectbox("Category", ["golf_drivers", "golf_irons", "golf_balls"], format_func=lambda c: c.replace("_", " ").title())
    with col3:
        sort_by = st.selectbox("Sort by", ["Best Value", "Price: Low to High", "Price: High to Low", "Brand A-Z"])

    st.markdown("---")

    selected_sources = st.multiselect(
        "Sources",
        options=list(SOURCE_LABELS.keys()),
        default=list(SOURCE_LABELS.keys()),
        format_func=lambda s: SOURCE_LABELS[s],
    )

    search_clicked = st.button("Search All Retailers", type="primary", use_container_width=True)

    if search_clicked:
        with st.spinner("Searching across retailers..."):
            all_products = _fetch_products(query, category, selected_sources)

        if all_products:
            ranked = rank_products(all_products)
            ranked = _apply_sort(ranked, sort_by)
            st.session_state["products"] = ranked
            st.session_state["query"] = query
        else:
            st.warning("No products found. Try a different search term or category.")
            st.session_state["products"] = []

    products = st.session_state.get("products", [])
    if not products:
        st.info("Click **Search All Retailers** to compare golf equipment prices across stores.")
        return

    _render_summary(products)
    st.markdown("---")

    col_filter1, col_filter2 = st.columns(2)
    with col_filter1:
        brands = sorted({p.brand for p in products if p.brand})
        selected_brands = st.multiselect("Filter by brand", brands)
    with col_filter2:
        if products:
            min_p = min(p.price for p in products)
            max_p = max(p.price for p in products)
            if min_p < max_p:
                price_range = st.slider("Price range", min_value=int(min_p), max_value=int(max_p) + 1, value=(int(min_p), int(max_p) + 1))
            else:
                price_range = (int(min_p), int(max_p) + 1)
        else:
            price_range = (0, 10000)

    filtered = products
    if selected_brands:
        filtered = [p for p in filtered if p.brand in selected_brands]
    filtered = [p for p in filtered if price_range[0] <= p.price <= price_range[1]]

    st.markdown(f"**{len(filtered)} products** found across {len({p.source for p in filtered})} retailers")
    st.markdown("---")

    for i in range(0, len(filtered), 3):
        cols = st.columns(3)
        for j, col in enumerate(cols):
            if i + j < len(filtered):
                _render_product_card(col, filtered[i + j])


def _fetch_products(query, category, selected_sources):
    all_products = []

    def _scrape(source_key):
        scraper = SCRAPERS[source_key]
        return scraper.search(query, max_results=20, category=category)

    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(_scrape, s): s for s in selected_sources}
        for future in as_completed(futures):
            source = futures[future]
            try:
                results = future.result()
                all_products.extend(results)
            except Exception:
                st.warning(f"Failed to fetch from {SOURCE_LABELS.get(source, source)}")

    return all_products


def _apply_sort(products, sort_by):
    if sort_by == "Price: Low to High":
        return sorted(products, key=lambda p: p.price)
    elif sort_by == "Price: High to Low":
        return sorted(products, key=lambda p: p.price, reverse=True)
    elif sort_by == "Brand A-Z":
        return sorted(products, key=lambda p: (p.brand or "ZZZ", p.price))
    return products


def _render_summary(products):
    sources = {p.source for p in products}
    brands = {p.brand for p in products if p.brand}
    avg_price = sum(p.price for p in products) / len(products) if products else 0
    on_sale = sum(1 for p in products if p.discount_percent)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Products", len(products))
    col2.metric("Retailers", len(sources))
    col3.metric("Avg Price", f"${avg_price:,.0f}")
    col4.metric("On Sale", on_sale)


def _render_product_card(col, product):
    with col:
        with st.container(border=True):
            if product.image_url:
                st.image(product.image_url, use_container_width=True)

            source_label = SOURCE_LABELS.get(product.source, product.source)
            st.caption(source_label)

            st.markdown(f"**{product.name}**")

            if product.brand:
                st.caption(f"Brand: {product.brand}")

            price_col, score_col = st.columns(2)
            with price_col:
                if product.original_price and product.discount_percent:
                    st.markdown(f"**${product.price:,.2f}** ~~${product.original_price:,.2f}~~")
                    st.caption(f"{product.discount_percent:.0f}% off")
                else:
                    st.markdown(f"**${product.price:,.2f}**")

            with score_col:
                if product.value_score is not None:
                    score_pct = int(product.value_score * 100)
                    st.markdown(f"Value: **{score_pct}/100**")
                if product.price_rank is not None:
                    st.caption(f"Price rank: #{product.price_rank}")

            if product.rating is not None:
                stars = "★" * int(product.rating) + "☆" * (5 - int(product.rating))
                review_text = f"({product.review_count:,})" if product.review_count else ""
                st.caption(f"{stars} {product.rating} {review_text}")

            st.link_button("View on Store", product.source_url, use_container_width=True)


if __name__ == "__main__":
    main()
