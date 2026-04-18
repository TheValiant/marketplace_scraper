# src/scrapers/boots_scraper.py

"""Scraper for Boots UAE via GraphQL search with HTML fallback."""

from typing import Any

from bs4 import Tag

from src.models.product import Product
from src.scrapers.base_scraper import BaseScraper
from src.scrapers.boots_contract import (
    BASE_URL as BOOTS_BASE_URL,
    HITS_PER_PAGE,
    SEARCH_URL as BOOTS_SEARCH_URL,
    build_graphql_headers,
    build_graphql_url,
    extract_hits,
)
from src.scrapers.normalizers import (
    absolute_url,
    coerce_float,
    first_image_url,
    first_non_empty,
    normalize_query,
)


class BootsScraper(BaseScraper):
    """Scraper for ae.boots.com via GraphQL + HTML fallback.

    Boots UAE renders search results via a GraphQL-backed page.
    The primary extraction path replays the captured
    ``getProductSearch`` request with ``curl_cffi``.  HTML card
    parsing is used only as a fallback when the GraphQL response
    is unavailable or its shape changes.
    """

    SEARCH_URL = BOOTS_SEARCH_URL
    BASE_URL = BOOTS_BASE_URL

    def _search_url(self, query: str) -> str:
        """Build the Boots search URL for a query."""
        return self.SEARCH_URL.format(query=normalize_query(query))

    def __init__(self) -> None:
        super().__init__("boots")

    def _get_homepage(self) -> str:
        """Return the Boots UAE homepage URL."""
        return "https://ae.boots.com/en/"

    # --- GraphQL primary path ---

    def _build_graphql_url(
        self, query: str, page: int,
    ) -> str:
        """Build the full GraphQL GET URL with encoded parameters."""
        return build_graphql_url(query, page)

    def _fetch_graphql_page(
        self, query: str, page: int,
    ) -> list[dict[str, Any]]:
        """Fetch one page of GraphQL search results."""
        url = self._build_graphql_url(query, page)
        headers = build_graphql_headers(
            self._session_headers,
            self._search_url(query),
        )

        resp = self._fetch_get(url, headers)
        if not resp:
            return []

        hits, status = extract_hits(resp.text)
        if status != "ok":
            self.logger.warning(
                "[boots] GraphQL parse status=%s on page %d",
                status,
                page,
            )
        return hits

    @staticmethod
    def _parse_graphql_hit(
        hit: dict[str, Any],
    ) -> Product:
        """Map a single GraphQL hit to a Product."""
        title = first_non_empty(hit.get("title"), "N/A")
        price = coerce_float(hit.get("final_price"))
        product_url = absolute_url(
            BOOTS_BASE_URL,
            str(hit.get("url", "")),
        )
        rating = first_non_empty(
            hit.get("attr_bv_average_overall_rating")
        )
        image_url = first_image_url(hit.get("media", []))

        return Product(
            title=title,
            price=price,
            currency="AED",
            rating=rating,
            url=product_url,
            source="boots",
            image_url=image_url,
        )

    # --- HTML fallback path ---

    def _parse_html_cards(
        self, html: str,
    ) -> list[Product]:
        """Parse product cards from the HTML search results page."""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "lxml")
        card_sel = self.selectors.get(
            "product_card", ""
        )
        if not card_sel:
            return []

        cards = soup.select(card_sel)
        products: list[Product] = []
        for card in cards:
            product = self._parse_html_card(card)
            if product:
                products.append(product)
        return products

    def _parse_html_card(
        self, card: Tag,
    ) -> Product | None:
        """Parse a single HTML product card into a Product."""
        title_sel = self.selectors.get("title", "")
        price_sel = self.selectors.get("price", "")
        url_sel = self.selectors.get("url", "")

        title_el = (
            card.select_one(title_sel) if title_sel else None
        )
        price_el = (
            card.select_one(price_sel) if price_sel else None
        )
        url_el = (
            card.select_one(url_sel) if url_sel else None
        )

        if not title_el:
            return None

        title = first_non_empty(title_el.get_text(strip=True), "N/A")
        price = self.extract_price(
            price_el.get_text() if price_el else ""
        )

        raw_href = str(url_el.get("href", "")) if url_el else ""
        product_url = absolute_url(BOOTS_BASE_URL, raw_href)

        return Product(
            title=title,
            price=price,
            currency="AED",
            rating="",
            url=product_url,
            source="boots",
        )

    # --- Main search ---

    def search(self, query: str) -> list[Product]:
        """Search Boots UAE for products matching the query."""
        try:
            products: list[Product] = []
            seen_urls: set[str] = set()

            # Try GraphQL first for all pages
            for page in range(self.settings.MAX_PAGES):
                self.logger.info(
                    "[boots] Fetching GraphQL page %d "
                    "(%d so far)",
                    page,
                    len(products),
                )
                self._wait()
                hits = self._fetch_graphql_page(
                    query, page
                )

                if not hits:
                    # First page empty → fall back to HTML
                    if page == 0:
                        self.logger.info(
                            "[boots] GraphQL returned no "
                            "hits, falling back to HTML"
                        )
                        return self._search_html_fallback(
                            query
                        )
                    self.logger.warning(
                        "[boots] GraphQL returned no hits on "
                        "page %d",
                        page,
                    )
                    break

                for hit in hits:
                    product = self._parse_graphql_hit(hit)
                    if product.url and product.url in seen_urls:
                        continue
                    if product.url:
                        seen_urls.add(product.url)
                    products.append(product)

                if len(hits) < HITS_PER_PAGE:
                    break

            return products
        except Exception as exc:
            self.logger.error(
                "[boots] Search failed: %s",
                exc,
                exc_info=True,
            )
            return []

    def _search_html_fallback(
        self, query: str,
    ) -> list[Product]:
        """Fall back to HTML card parsing when GraphQL fails."""
        try:
            url = self._search_url(query)
            soup = self._get_page(url)
            if not soup:
                self.logger.warning(
                    "[boots] HTML fallback returned no page"
                )
                return []
            products = self._parse_html_cards(str(soup))
            if not products:
                self.logger.warning(
                    "[boots] HTML fallback returned no cards"
                )
            return products
        except Exception as exc:
            self.logger.error(
                "[boots] HTML fallback failed: %s",
                exc,
                exc_info=True,
            )
            return []
