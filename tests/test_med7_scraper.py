# tests/test_med7_scraper.py

"""Tests for the Med7 Online scraper using mocked HTTP responses."""

import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.scrapers.med7_scraper import Med7Scraper

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestMed7Scraper(unittest.TestCase):
    """Tests for the Med7 Online Shopify scraper."""

    def _load_fixture(self, name: str) -> str:
        """Load a text fixture from the fixtures directory."""
        fixture_path = FIXTURES_DIR / name
        with open(fixture_path) as f:
            return f.read()

    def _make_html_response(self, fixture_name: str) -> MagicMock:
        """Create a mock response from an HTML fixture."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = self._load_fixture(fixture_name)
        return mock_resp

    def _make_json_response(self, fixture_name: str) -> MagicMock:
        """Create a mock response from a JSON fixture."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        raw = self._load_fixture(fixture_name)
        mock_resp.text = raw
        mock_resp.json.return_value = json.loads(raw)
        return mock_resp

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_returns_products(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify full search flow: HTML page → JSON enrichment → Products."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        html_resp = self._make_html_response("med7_search_collagen.html")
        json_resp = self._make_json_response("med7_product_solaray.json")
        # First call returns HTML search page, subsequent calls return JSON
        mock_session.get.side_effect = [html_resp] + [json_resp] * 3

        scraper = Med7Scraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        # Fixture has 4 links, but 2 are the same product (deduped → 3)
        self.assertEqual(len(products), 3)
        self.assertTrue(all(p.source == "med7" for p in products))
        self.assertTrue(all(p.price > 0 for p in products))

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_product_fields_from_json_enrichment(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify Product fields from the Shopify JSON payload."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        html_resp = self._make_html_response("med7_search_collagen.html")
        json_resp = self._make_json_response("med7_product_solaray.json")
        mock_session.get.side_effect = [html_resp] + [json_resp] * 3

        scraper = Med7Scraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        first = products[0]
        self.assertEqual(
            first.title,
            "Solaray Collagen Bone Complete 90 Capsules",
        )
        self.assertEqual(first.price, 89.0)
        self.assertEqual(first.currency, "AED")
        self.assertEqual(first.source, "med7")
        self.assertIn("shopify.com", first.image_url)

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_deduplicates_variant_hrefs(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify duplicate product hrefs (different variants) are merged."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        html_resp = self._make_html_response("med7_search_collagen.html")
        json_resp = self._make_json_response("med7_product_solaray.json")
        # 1 HTML page + 3 unique product JSONs = 4 total
        # Each _fetch_product_json calls _fetch_get which calls session.get
        mock_session.get.side_effect = (
            [html_resp] + [json_resp] * 10
        )

        scraper = Med7Scraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        # Fixture has 4 anchors but 2 point to the same product
        # so only 3 unique products are returned
        self.assertEqual(len(products), 3)

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_returns_empty_on_exception(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify search returns [] when an exception is raised."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.side_effect = ConnectionError("Network error")

        scraper = Med7Scraper()
        scraper.session = mock_session

        with patch("src.scrapers.base_scraper.cloudscraper") as mock_cs:
            mock_cs.create_scraper.return_value.get.side_effect = (
                ConnectionError("Network error")
            )
            products = scraper.search("collagen")

        self.assertEqual(products, [])

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_handles_empty_search_page(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify search returns [] when no product links are found."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "<html><body><p>No results</p></body></html>"
        mock_session.get.return_value = mock_resp

        scraper = Med7Scraper()
        scraper.session = mock_session
        products = scraper.search("nonexistent_xyz")

        self.assertEqual(products, [])

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_handles_invalid_json(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify graceful handling when product JSON is malformed."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        html_resp = self._make_html_response("med7_search_collagen.html")
        bad_json = MagicMock()
        bad_json.status_code = 200
        bad_json.text = "not valid json"
        mock_session.get.side_effect = [html_resp] + [bad_json] * 3

        scraper = Med7Scraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        # All JSON fetches fail → empty products
        self.assertEqual(products, [])


if __name__ == "__main__":
    unittest.main()
