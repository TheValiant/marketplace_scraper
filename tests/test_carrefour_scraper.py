"""Tests for the Carrefour scraper using mocked HTTP responses."""

import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.scrapers.carrefour_scraper import CarrefourScraper

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestCarrefourScraper(unittest.TestCase):
    """Tests for the Carrefour UAE API scraper."""

    def _make_json_response(self, fixture_name: str) -> MagicMock:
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
        mock_session.get.return_value = \
            self._make_json_response("carrefour_search.json")

        scraper = CarrefourScraper()
        scraper.session = mock_session
        products = scraper.search("milk")

        self.assertEqual(len(products), 2)
        self.assertTrue(all(p.source == "carrefour" for p in products))

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_product_fields_parsed_correctly(self, mock_session_cls: MagicMock) -> None:
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.get.return_value = \
            self._make_json_response("carrefour_search.json")

        scraper = CarrefourScraper()
        scraper.session = mock_session
        products = scraper.search("milk")

        first = products[0]
        self.assertEqual(first.title, "Fresh Milk Full Cream 2L")
        self.assertEqual(first.price, 11.5)
        self.assertEqual(first.currency, "AED")
        self.assertEqual(
            first.url, "https://www.carrefouruae.com/mafuae/en/fresh-milk/1"
        )
        self.assertEqual(first.image_url, "https://cdn.carrefouruae.com/milk.jpg")

    @patch("src.scrapers.base_scraper.curl_requests.Session")
    def test_search_handles_empty_results(self, mock_session_cls: MagicMock) -> None:
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = '{"response": {"results": []}}'
        mock_session.get.return_value = mock_resp

        scraper = CarrefourScraper()
        scraper.session = mock_session
        products = scraper.search("nonexistent")

        self.assertEqual(products, [])


if __name__ == "__main__":
    unittest.main()
