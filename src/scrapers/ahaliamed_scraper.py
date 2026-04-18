# src/scrapers/ahaliamed_scraper.py

"""Scraper for Ahaliamed (UAE) via Magento HTML search."""

from bs4 import Tag

from src.models.product import Product
from src.scrapers.base_scraper import BaseScraper
from src.scrapers.normalizers import (
    absolute_url,
    first_non_empty,
    normalize_query,
)


class AhaliamedScraper(BaseScraper):
    """Scraper for ahaliamed.com via standard Magento search pages.

    Ahaliamed uses Magento with the standard ``li.item.product
    .product-item`` card structure.  Product URLs end in ``.html``.
    Pagination is not assumed — the scraper stops after the first
    page unless a verified pager is present in the DOM.
    """

    SEARCH_URL = (
        "https://www.ahaliamed.com/"
        "catalogsearch/result/?q={query}"
    )
    BASE_URL = "https://www.ahaliamed.com"

    def __init__(self) -> None:
        super().__init__("ahaliamed")

    def _get_homepage(self) -> str:
        """Return the Ahaliamed homepage URL."""
        return "https://www.ahaliamed.com/"

    def _parse_card(self, card: Tag) -> Product:
        """Parse a single Magento product card into a Product."""
        title_sel = self.selectors.get("title", "")
        price_sel = self.selectors.get("price", "")
        url_sel = self.selectors.get("url", "")

        title_el = card.select_one(title_sel) if title_sel else None
        price_el = card.select_one(price_sel) if price_sel else None
        url_el = card.select_one(url_sel) if url_sel else None

        title = first_non_empty(
            title_el.get_text(strip=True) if title_el else None,
            "N/A",
        )
        price = self.extract_price(
            price_el.get_text() if price_el else ""
        )

        raw_href = str(url_el.get("href", "")) if url_el else ""
        product_url = absolute_url(self.BASE_URL, raw_href)

        image_url = self._extract_image(card)

        return Product(
            title=title,
            price=price,
            currency="AED",
            rating="",
            url=product_url,
            source="ahaliamed",
            image_url=image_url,
        )

    def _extract_image(self, card: Tag) -> str:
        """Extract the product image URL from a Magento card."""
        image_sel = self.selectors.get("image", "")
        if not image_sel:
            return ""

        img = card.select_one(image_sel)
        if not img:
            return ""
        # Prefer data-src for lazy-loaded images
        return absolute_url(
            self.BASE_URL,
            first_non_empty(
                img.get("data-src"),
                img.get("src"),
            ),
        )

    def search(self, query: str) -> list[Product]:
        """Search Ahaliamed for products matching the query."""
        try:
            url = self.SEARCH_URL.format(query=normalize_query(query))
            self.logger.info(
                "[ahaliamed] Searching for '%s'", query
            )

            soup = self._get_page(url)
            if not soup:
                self.logger.warning(
                    "[ahaliamed] Failed to fetch results"
                )
                return []

            card_sel = self.selectors.get(
                "product_card", ""
            )
            if not card_sel:
                self.logger.error(
                    "[ahaliamed] No product_card selector"
                )
                return []

            cards = soup.select(card_sel)
            if not cards:
                self.logger.warning(
                    "[ahaliamed] No product cards found for '%s'",
                    query,
                )
                return []

            products = [
                self._parse_card(card) for card in cards
            ]

            self.logger.info(
                "[ahaliamed] Found %d products",
                len(products),
            )
            return products
        except Exception as exc:
            self.logger.error(
                "[ahaliamed] Search failed: %s",
                exc,
                exc_info=True,
            )
            return []
