# src/scrapers/med7_scraper.py

"""Scraper for Med7 Online (UAE) via Shopify product JSON."""

import json
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag

from src.models.product import Product
from src.scrapers.base_scraper import BaseScraper
from src.scrapers.normalizers import (
    absolute_url,
    coerce_float,
    first_image_url,
    first_non_empty,
    normalize_query,
)


class Med7Scraper(BaseScraper):
    """Scraper for med7online.com via Shopify HTML search + JSON enrichment.

    Med7 is a Shopify storefront.  The search page exposes product
    links under ``/collections/.../products/...``.  Appending ``.json``
    to a canonical product URL returns the Shopify product payload,
    which is the source of truth for title, price, and image.
    """

    SEARCH_URL = (
        "https://www.med7online.com/search?q={query}"
    )
    BASE_URL = "https://www.med7online.com"

    def __init__(self) -> None:
        super().__init__("med7")

    def _get_homepage(self) -> str:
        """Return the Med7 Online homepage URL."""
        return "https://www.med7online.com/"

    @staticmethod
    def _canonicalize_href(href: str) -> str:
        """Strip query parameters from a product href."""
        parsed = urlparse(href)
        return parsed._replace(
            query="", fragment=""
        ).geturl()

    def _collect_product_hrefs(
        self, soup: BeautifulSoup,
    ) -> list[str]:
        """Collect deduplicated product hrefs from a search page."""
        card_sel = self.selectors.get("product_card", "")
        url_sel = self.selectors.get("url", "")
        if not card_sel or not url_sel:
            self.logger.error(
                "[med7] Missing product_card/url selectors"
            )
            return []

        seen: set[str] = set()
        hrefs: list[str] = []
        for card in soup.select(card_sel):
            anchor = card.select_one(url_sel)
            if not anchor:
                continue
            raw_href = str(anchor.get("href", ""))
            if not raw_href:
                continue
            canonical = self._canonicalize_href(raw_href)
            canonical = absolute_url(self.BASE_URL, canonical)
            if canonical not in seen:
                seen.add(canonical)
                hrefs.append(canonical)
        return hrefs

    def _fetch_product_json(
        self, product_url: str,
    ) -> Product | None:
        """Fetch the Shopify ``.json`` payload for a product URL."""
        json_url = product_url.rstrip("/") + ".json"
        headers: dict[str, str] = {
            **self._session_headers,
            "Accept": "application/json",
            "Referer": self._get_homepage(),
        }
        resp = self._fetch_get(json_url, headers)
        if not resp:
            return None
        return self._parse_product_json(resp.text, product_url)

    def _parse_product_json(
        self, raw: str, product_url: str,
    ) -> Product | None:
        """Parse a Shopify product JSON payload into a Product."""
        try:
            data: dict[str, Any] = json.loads(raw)
            product_data: dict[str, Any] = data.get(
                "product", {}
            )
            if not product_data:
                return None

            title = first_non_empty(
                product_data.get("title"),
                "N/A",
            )

            variants: list[dict[str, Any]] = (
                product_data.get("variants", [])
            )
            price = (
                coerce_float(variants[0].get("price"))
                if variants
                else 0.0
            )

            image_url = self._extract_image_url(
                product_data
            )

            return Product(
                title=title,
                price=price,
                currency="AED",
                rating="",
                url=product_url,
                source="med7",
                image_url=image_url,
            )
        except (json.JSONDecodeError, ValueError, KeyError):
            self.logger.warning(
                "[med7] Failed to parse product JSON for %s",
                product_url,
            )
            return None

    @staticmethod
    def _extract_image_url(
        product_data: dict[str, Any],
    ) -> str:
        """Extract the primary image URL from the Shopify payload."""
        images: list[dict[str, Any]] = product_data.get(
            "images", []
        )
        image_url = first_image_url(images)
        if image_url:
            return image_url

        image: dict[str, Any] = product_data.get("image", {}) or {}
        return first_image_url(image)

    def _find_next_page_url(
        self, soup: BeautifulSoup,
    ) -> str | None:
        """Find the next pagination link on a search results page."""
        pager_sel = self.selectors.get("next_page", "")
        if not pager_sel:
            return None

        pager: Tag | None = soup.select_one(pager_sel)
        if not pager:
            return None
        href = str(pager.get("href", ""))
        if not href:
            return None
        return absolute_url(self.BASE_URL, href)

    def search(self, query: str) -> list[Product]:
        """Search Med7 Online for products matching the query."""
        try:
            products: list[Product] = []
            seen_urls: set[str] = set()
            url = self.SEARCH_URL.format(query=normalize_query(query))

            for page in range(
                1, self.settings.MAX_PAGES + 1
            ):
                self.logger.info(
                    "[med7] Fetching page %d (%d so far)",
                    page,
                    len(products),
                )
                soup = self._get_page(url)
                if not soup:
                    break

                hrefs = self._collect_product_hrefs(soup)
                if not hrefs:
                    self.logger.warning(
                        "[med7] No product links found on page %d",
                        page,
                    )
                    break

                for href in hrefs:
                    self._wait()
                    product = self._fetch_product_json(href)
                    if product and product.url not in seen_urls:
                        seen_urls.add(product.url)
                        products.append(product)

                next_url = self._find_next_page_url(soup)
                if not next_url:
                    break
                url = next_url

            return products
        except Exception as exc:
            self.logger.error(
                "[med7] Search failed: %s",
                exc,
                exc_info=True,
            )
            return []
