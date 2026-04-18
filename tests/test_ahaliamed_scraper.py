# tests/test_ahaliamed_scraper.py

"""Tests for the Ahaliamed scraper using mocked HTTP responses."""

import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.scrapers.ahaliamed_scraper import AhaliamedScraper

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestAhaliamedScraper(unittest.TestCase):
    """Tests for the Ahaliamed Magento scraper."""

    def _make_html_response(self, fixture_name: str) -> MagicMock:
        """Create a mock response from an HTML fixture."""
        fixture_path = FIXTURES_DIR / fixture_name
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with open(fixture_path) as f:
            mock_resp.text = f.read()
        return mock_resp

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_returns_products(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify search parses Magento HTML into Product objects."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.return_value = self._make_html_response(
            "ahaliamed_search_collagen.html"
        )

        scraper = AhaliamedScraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        self.assertEqual(len(products), 3)
        self.assertTrue(
            all(p.source == "ahaliamed" for p in products)
        )

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_product_fields_parsed_correctly(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify individual product field extraction."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.return_value = self._make_html_response(
            "ahaliamed_search_collagen.html"
        )

        scraper = AhaliamedScraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        first = products[0]
        self.assertEqual(
            first.title,
            "Vitabalans Collagen Beauty Sticks 20s",
        )
        self.assertEqual(first.price, 65.0)
        self.assertEqual(first.currency, "AED")
        self.assertIn(".html", first.url)
        self.assertIn("ahaliamed.com", first.url)

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_price_without_currency_prefix(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify price extraction works with or without 'AED' prefix."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.return_value = self._make_html_response(
            "ahaliamed_search_collagen.html"
        )

        scraper = AhaliamedScraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        # Third product has price "45.75" without "AED" prefix
        self.assertEqual(products[2].price, 45.75)

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_image_url_extraction(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify product images are extracted from the card."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.return_value = self._make_html_response(
            "ahaliamed_search_collagen.html"
        )

        scraper = AhaliamedScraper()
        scraper.session = mock_session
        products = scraper.search("collagen")

        self.assertTrue(
            all(p.image_url != "" for p in products)
        )
        self.assertIn(
            "ahaliamed.com/media", products[0].image_url
        )

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_returns_empty_on_exception(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify search returns [] when an exception is raised."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.side_effect = ConnectionError("Timeout")

        scraper = AhaliamedScraper()
        scraper.session = mock_session

        with patch("src.scrapers.base_scraper.cloudscraper") as mock_cs:
            mock_cs.create_scraper.return_value.get.side_effect = (
                ConnectionError("Timeout")
            )
            products = scraper.search("collagen")

        self.assertEqual(products, [])

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_handles_empty_results(
        self, mock_session_cls: MagicMock,
    ) -> None:
        """Verify search returns [] when no product cards are found."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = (
            "<html><body><p>No results found</p></body></html>"
        )
        mock_session.get.return_value = mock_resp

        scraper = AhaliamedScraper()
        scraper.session = mock_session
        products = scraper.search("nonexistent_xyz")

        self.assertEqual(products, [])


if __name__ == "__main__":
    unittest.main()
