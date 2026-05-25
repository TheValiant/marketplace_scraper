"""Tests for the Sephora scraper using mocked HTTP responses."""

import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.scrapers.sephora_scraper import SephoraScraper

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestSephoraScraper(unittest.TestCase):
    """Tests for the Sephora UAE flight data scraper."""

    def _make_html_response(self, fixture_name: str) -> MagicMock:
        fixture_path = FIXTURES_DIR / fixture_name
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with open(fixture_path) as f:
            mock_resp.text = f.read()
        return mock_resp

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_returns_products(self, mock_session_cls: MagicMock) -> None:
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.return_value = self._make_html_response("sephora_search.html")

        scraper = SephoraScraper()
        scraper.session = mock_session
        products = scraper.search("blush")

        self.assertEqual(len(products), 2)
        self.assertTrue(all(p.source == "sephora" for p in products))

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_product_fields_parsed_correctly(self, mock_session_cls: MagicMock) -> None:
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.return_value = self._make_html_response("sephora_search.html")

        scraper = SephoraScraper()
        scraper.session = mock_session
        products = scraper.search("blush")

        first = products[0]
        self.assertEqual(first.title, "Fenty Beauty - Gloss Bomb Lip Luminizer")
        self.assertEqual(first.price, 105.0)
        self.assertEqual(first.currency, "AED")
        self.assertEqual(first.rating, "4.8")
        self.assertEqual(
            first.url,
            "https://www.sephora.me/ae-en/p/gloss-bomb-lip-luminizer/111"
        )
        self.assertEqual(first.image_url, "/gloss.jpg")

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_handles_empty_results(self, mock_session_cls: MagicMock) -> None:
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = '<html><body></body></html>'
        mock_session.get.return_value = mock_resp

        scraper = SephoraScraper()
        scraper.session = mock_session
        products = scraper.search("nonexistent")

        self.assertEqual(products, [])


if __name__ == "__main__":
    unittest.main()
