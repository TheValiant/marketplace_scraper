"""Boots UAE GraphQL contract helpers and constants."""

import json
import uuid
from typing import cast
from urllib.parse import urlencode

from src.scrapers.normalizers import normalize_query


SEARCH_URL = "https://ae.boots.com/en/search?q={query}"
GRAPHQL_URL = "https://ae.boots.com/graphql"
BASE_URL = "https://ae.boots.com"
SEARCH_INDEX = "bp_prod_ae_en"
HITS_PER_PAGE = 35
ALGOLIA_APP_ID = "LQE0C6VCY3"
ALGOLIA_API_KEY = "f12de14eaa992a4ae3a13f40b61c3978"
ALGOLIA_PATH = "/1/indexes/*/queries"
ALGOLIA_STORE_CODE = "united_arab_emirates_store"
ALGOLIA_STORE_VIEW_CODE = "are_en"
ALGOLIA_WEBSITE_CODE = "are"
MESH_CONTEXT = "live"
MESH_LOCALE = "en"
MESH_MARKET = "ae-da"
GRAPHQL_QUERY = """
query getProductSearch(
    $indexName1: String!,
    $params1: String!
) {
    getProductSearch(input: {
        requests: [{
            indexName: $indexName1,
            params: $params1
        }]
    }) {
        results {
            page
            hitsPerPage
            nbHits
            hits {
                sku
                title
                url
                final_price
                original_price
                in_stock
                attr_bv_rating
                attr_bv_total_review_count
                attr_bv_average_overall_rating
                media {
                    url
                    image_type
                }
                gtm {
                    gtm_brand
                    gtm_stock
                    gtm_name
                    gtm_price
                    gtm_old_price
                }
            }
        }
    }
}
""".strip()
SEARCH_ATTRIBUTES = """
[
  "url",
  "attr_fragrance_name",
  "attr_fragrance_category",
  "attr_product_category",
  "attr_product_collection",
  "attr_form",
  "attr_collection_1",
  "attr_sub_title",
  "attr_preview_preaccess_data",
  "attr_bv_rating",
  "attr_bv_total_review_count",
  "attr_bv_average_overall_rating",
  "product_labels",
  "media",
  "media_pdp",
  "title",
  "article_swatches",
  "promotions",
  "product_labels",
  "discount",
  "original_price",
  "final_price",
  "gtm",
  "sku",
  "attr_color",
  "in_stock",
  "member_price",
  "swatches",
  "attr_size",
  "attr_product_brand"
]
""".strip()
SEARCH_RESPONSE_FIELDS = """
[
  "userData",
  "facets",
  "renderingContent",
  "hits",
  "nbHits",
  "page",
  "hitsPerPage",
  "params"
]
""".strip()


def build_graphql_params(
    query: str,
    page: int,
    user_token: str | None = None,
) -> str:
    """Build the Algolia-style params payload for Boots GraphQL."""
    token = user_token or f"anonymous-{uuid.uuid4()}"
    return (
        f"attributesToRetrieve={SEARCH_ATTRIBUTES}"
        f"&responseFields={SEARCH_RESPONSE_FIELDS}"
        f"&clickAnalytics=true"
        f"&facets=[\"*\"]"
        f"&filters=stock > 0"
        f"&highlightPostTag=</ais-highlight-0000000000>"
        f"&highlightPreTag=<ais-highlight-0000000000>"
        f"&hitsPerPage={HITS_PER_PAGE}"
        f"&analyticsTags=[\"web\",\"customer\"]"
        f"&query={normalize_query(query)}"
        f"&page={page}"
        f"&userToken={token}"
        f"&optionalFilters=field_category_name.lvl1:Edits > UAE Bestsellers"
        f"&filters=\"final_price\">=0.01 AND \"discount\"<=95"
    )


def build_graphql_url(
    query: str,
    page: int,
    user_token: str | None = None,
) -> str:
    """Build the full Boots GraphQL URL for a query and page."""
    variables: dict[str, str] = {
        "indexName1": SEARCH_INDEX,
        "params1": build_graphql_params(query, page, user_token),
    }
    qs = urlencode(
        {
            "query": GRAPHQL_QUERY,
            "variables": json.dumps(variables),
        }
    )
    return f"{GRAPHQL_URL}?{qs}"


def build_graphql_headers(
    session_headers: dict[str, str],
    referer: str,
) -> dict[str, str]:
    """Build the browser-matching request headers for Boots GraphQL."""
    return {
        **session_headers,
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Referer": referer,
        "magento-store-code": ALGOLIA_STORE_CODE,
        "magento-store-view-code": ALGOLIA_STORE_VIEW_CODE,
        "magento-website-code": ALGOLIA_WEBSITE_CODE,
        "mesh_context": MESH_CONTEXT,
        "mesh_locale": MESH_LOCALE,
        "mesh_market": MESH_MARKET,
        "path": ALGOLIA_PATH,
        "store": ALGOLIA_STORE_VIEW_CODE,
        "x-algolia-application-id": ALGOLIA_APP_ID,
        "x-algolia-api-key": ALGOLIA_API_KEY,
    }


def extract_hits(raw: str) -> tuple[list[dict[str, object]], str]:
    """Extract product hits and a parse status from a GraphQL response."""
    try:
        parsed_raw = json.loads(raw)
    except json.JSONDecodeError:
        return [], "invalid_json"

    if not isinstance(parsed_raw, dict):
        return [], "missing_container"

    parsed = cast(dict[str, object], parsed_raw)

    search_container = parsed.get("data")
    if not isinstance(search_container, dict):
        return [], "missing_container"

    search_container = cast(dict[str, object], search_container)

    search_data = search_container.get("getProductSearch")
    if not isinstance(search_data, dict):
        return [], "missing_container"

    search_data = cast(dict[str, object], search_data)

    results_obj = search_data.get("results")
    if not isinstance(results_obj, list):
        return [], "missing_results"
    if not results_obj:
        return [], "empty_results"

    results: list[object] = cast(list[object], results_obj)

    first_result: object = results[0]
    if not isinstance(first_result, dict):
        return [], "invalid_result"

    first_result_dict: dict[str, object] = cast(
        dict[str, object], first_result
    )

    hits_obj = first_result_dict.get("hits")
    if not isinstance(hits_obj, list):
        return [], "missing_hits"

    hits: list[object] = cast(list[object], hits_obj)

    typed_hits = [
        cast(dict[str, object], hit)
        for hit in hits
        if isinstance(hit, dict)
    ]
    return typed_hits, "ok"
