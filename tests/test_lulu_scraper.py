"""Tests for the LuLu scraper using mocked HTTP responses."""

import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.scrapers.lulu_scraper import LuluScraper

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestLuluScraper(unittest.TestCase):
    """Tests for the LuLu UAE RSC extraction scraper."""

    def _make_html_response(self, fixture_name: str) -> MagicMock:
        fixture_path = FIXTURES_DIR / fixture_name
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with open(fixture_path) as f:
            mock_resp.text = f.read()
        return mock_resp

    @patch("src.scrapers.lulu_scraper.LuluScraper._fetch_page_html")
    def test_search_returns_products(self, mock_fetch: MagicMock) -> None:
        mock_fetch.side_effect = [
            self._make_html_response("lulu_search.html").text,
            None
        ]

        scraper = LuluScraper()
        products = scraper.search("milk")

        self.assertEqual(len(products), 2)
        self.assertTrue(all(p.source == "lulu" for p in products))

    @patch("src.scrapers.lulu_scraper.LuluScraper._fetch_page_html")
    def test_product_fields_parsed_correctly(self, mock_fetch: MagicMock) -> None:
        mock_fetch.side_effect = [
            self._make_html_response("lulu_search.html").text,
            None
        ]

        scraper = LuluScraper()
        products = scraper.search("milk")

        first = products[0]
        self.assertEqual(first.title, "Organic Banana")
        self.assertEqual(first.price, 14.5)
        self.assertEqual(first.currency, "AED")
        self.assertEqual(first.url, "https://gcc.luluhypermarket.com/en-ae/p/P1")
        self.assertEqual(first.image_url, "https://gcc.luluhypermarket.com/banana.jpg")

    @patch("src.scrapers.lulu_scraper.LuluScraper._fetch_page_html")
    def test_search_handles_empty_results(self, mock_fetch: MagicMock) -> None:
        mock_fetch.return_value = "<html><body></body></html>"

        scraper = LuluScraper()
        products = scraper.search("nonexistent")

        self.assertEqual(products, [])


if __name__ == "__main__":
    unittest.main()
