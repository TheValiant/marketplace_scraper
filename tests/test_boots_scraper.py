# tests/test_boots_scraper.py

"""Tests for the Boots UAE scraper using mocked HTTP responses."""

import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.scrapers.boots_scraper import BootsScraper

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestBootsScraper(unittest.TestCase):
    """Tests for the Boots UAE GraphQL + HTML scraper."""

    def _load_fixture(self, name: str) -> str:
        """Load a text fixture from the fixtures directory."""
        fixture_path = FIXTURES_DIR / name
        with open(fixture_path) as f:
            return f.read()

    def _make_json_response(self, fixture_name: str) -> MagicMock:
        """Create a mock response from a JSON fixture."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        raw = self._load_fixture(fixture_name)
        mock_resp.text = raw
        mock_resp.json.return_value = json.loads(raw)
        return mock_resp

    def _make_html_response(self, fixture_name: str) -> MagicMock:
        """Create a mock response from an HTML fixture."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = self._load_fixture(fixture_name)
        return mock_resp

    # --- GraphQL search tests ---

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_graphql_returns_products(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify full GraphQL search returns Product objects."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.return_value = self._make_json_response(
            "boots_graphql_page1.json"
        )

        scraper = BootsScraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        self.assertEqual(len(products), 3)
        self.assertTrue(
            all(p.source == "boots" for p in products)
        )
        self.assertTrue(all(p.price > 0 for p in products))

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_product_fields_from_graphql(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify Product fields are mapped from GraphQL hits."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.return_value = self._make_json_response(
            "boots_graphql_page1.json"
        )

        scraper = BootsScraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        first = products[0]
        self.assertEqual(
            first.title,
            "Boots Collagen Plus Vitamin C 60 Capsules",
        )
        self.assertEqual(first.price, 79.0)
        self.assertEqual(first.currency, "AED")
        self.assertEqual(first.source, "boots")
        self.assertEqual(first.rating, "4.2")
        self.assertIn("ae.boots.com", first.url)
        self.assertIn(
            "boots-collagen-plus.jpg", first.image_url
        )

    # --- HTML fallback tests ---

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_falls_back_to_html(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify search falls back to HTML when GraphQL returns empty."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        # GraphQL returns empty, then HTML fallback returns valid page
        empty_gql = MagicMock()
        empty_gql.status_code = 200
        empty_gql.text = json.dumps({"data": {}})

        html_resp = self._make_html_response(
            "boots_search_collagen.html"
        )
        mock_session.get.side_effect = [empty_gql, html_resp]

        scraper = BootsScraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        self.assertEqual(len(products), 3)
        self.assertTrue(
            all(p.source == "boots" for p in products)
        )

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_html_fallback_parses_correct_fields(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify HTML fallback card parsing extracts correct fields."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        empty_gql = MagicMock()
        empty_gql.status_code = 200
        empty_gql.text = json.dumps({"data": {}})

        html_resp = self._make_html_response(
            "boots_search_collagen.html"
        )
        mock_session.get.side_effect = [empty_gql, html_resp]

        scraper = BootsScraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        first = products[0]
        self.assertEqual(
            first.title,
            "Boots Collagen Plus Vitamin C 60 Capsules",
        )
        self.assertEqual(first.price, 79.0)

    # --- Exception handling ---

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_returns_empty_on_exception(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify search returns [] when an exception is raised."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.side_effect = ConnectionError("Timeout")

        scraper = BootsScraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        self.assertEqual(products, [])

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_handles_invalid_graphql_json(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify search handles malformed GraphQL response gracefully."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        bad_resp = MagicMock()
        bad_resp.status_code = 200
        bad_resp.text = "not json"
        mock_session.get.return_value = bad_resp

        scraper = BootsScraper()
        scraper.session = mock_session

        with patch("src.scrapers.base_scraper.cloudscraper") as mock_cs:
            mock_cs.create_scraper.return_value.get.return_value = bad_resp
            products = scraper.search("collagen")

        self.assertEqual(products, [])

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_handles_empty_results(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify search returns [] when GraphQL has zero results."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        empty_resp = MagicMock()
        empty_resp.status_code = 200
        empty_resp.text = json.dumps(
            {"data": {"getProductSearch": {"results": []}}}
        )

        empty_html = MagicMock()
        empty_html.status_code = 200
        empty_html.text = (
            "<html><body><p>No results</p></body></html>"
        )
        mock_session.get.side_effect = [empty_resp, empty_html]

        scraper = BootsScraper()
        scraper.session = mock_session
        products = scraper.search("nonexistent_xyz")

        self.assertEqual(products, [])


if __name__ == "__main__":
    unittest.main()
