"""Tests for shared scraper normalization and Boots contract helpers."""

import unittest
from pathlib import Path

from src.scrapers.boots_contract import (
    ALGOLIA_APP_ID,
    BASE_URL,
    build_graphql_headers,
    build_graphql_url,
    extract_hits,
)
from src.scrapers.normalizers import (
    absolute_url,
    coerce_float,
    first_image_url,
    normalize_query,
)


FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestScraperNormalizers(unittest.TestCase):
    """Tests for shared normalization helpers."""

    def test_absolute_url(self) -> None:
        """Relative URLs should be resolved against the base URL."""
        self.assertEqual(
            absolute_url(BASE_URL, "/en/test"),
            "https://ae.boots.com/en/test",
        )

    def test_coerce_float(self) -> None:
        """Numeric-like values should become floats safely."""
        self.assertEqual(coerce_float("89.00"), 89.0)
        self.assertEqual(coerce_float(""), 0.0)
        self.assertEqual(coerce_float(None), 0.0)

    def test_first_image_url(self) -> None:
        """The first valid image URL should be returned from a payload."""
        self.assertEqual(
            first_image_url(
                [
                    {"url": ""},
                    {"src": "https://example.com/first.jpg"},
                ]
            ),
            "https://example.com/first.jpg",
        )

    def test_normalize_query(self) -> None:
        """Queries should be URL-encoded consistently."""
        self.assertEqual(normalize_query("collagen serum"), "collagen+serum")


class TestBootsContract(unittest.TestCase):
    """Tests for the Boots GraphQL contract helpers."""

    def test_build_graphql_url(self) -> None:
        """GraphQL URLs should include the captured operation name."""
        url = build_graphql_url(
            "collagen",
            0,
            user_token="anonymous-test",
        )
        self.assertIn("getProductSearch", url)
        self.assertIn("bp_prod_ae_en", url)
        self.assertIn("variables=", url)

    def test_build_graphql_headers(self) -> None:
        """GraphQL headers should include the Boots-specific contract keys."""
        headers = build_graphql_headers(
            {"Accept-Language": "en-US,en;q=0.9"},
            "https://ae.boots.com/en/search?q=collagen",
        )
        self.assertEqual(headers["x-algolia-application-id"], ALGOLIA_APP_ID)
        self.assertEqual(headers["path"], "/1/indexes/*/queries")
        self.assertEqual(
            headers["Referer"],
            "https://ae.boots.com/en/search?q=collagen",
        )

    def test_extract_hits(self) -> None:
        """The live GraphQL fixture should parse into product hits."""
        raw = (FIXTURES_DIR / "boots_graphql_page1.json").read_text()
        hits, status = extract_hits(raw)

        self.assertEqual(status, "ok")
        self.assertEqual(len(hits), 3)
        self.assertEqual(
            hits[0]["title"],
            "Boots Collagen Plus Vitamin C 60 Capsules",
        )

    def test_extract_hits_reports_invalid_json(self) -> None:
        """Malformed responses should be classified cleanly."""
        hits, status = extract_hits("not json")

        self.assertEqual(hits, [])
        self.assertEqual(status, "invalid_json")


if __name__ == "__main__":
    unittest.main()
