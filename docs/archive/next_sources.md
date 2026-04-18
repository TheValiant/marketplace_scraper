# Next Sources Plan: Med7, Boots, Ahaliamed

This plan is verified against the current `ecom_search` architecture and the URL
patterns provided for the three target sites. It is designed to fit the existing
scraper contract, source registry, selector split, and anti-detection rules in
this repository.

## Verification Basis

The implementation must stay aligned with the current project conventions:

- All scrapers inherit from `BaseScraper` and return `list[Product]`.
- HTTP must use `curl_cffi` first, with `cloudscraper` only as a fallback.
- HTML parsing must use `BeautifulSoup` with the `lxml` parser.
- CSS selectors must live in `src/config/selectors.json`, not in scraper code.
- Scrapers must catch `Exception`, log the failure, and return `[]`.
- Source registration must flow through `Settings.AVAILABLE_SOURCES` so the UI,
	orchestrator, and health checker pick up the new sources automatically.
- All user-facing controls remain asynchronous and driven by the existing TUI.

Live response schemas are not assumed here. Before merging implementation, capture
fixtures from each site and confirm the actual product-card, pagination, and
product-detail shapes.

## Live Verification Results

These findings came from live checks against the public storefronts and should
drive the implementation order.

- Med7 Online is confirmed as a Shopify storefront. Search results are public,
	product links resolve under `/collections/.../products/...`, and the search
	page exposes numbered pagination links. Public content loads without blocking.
- Boots UAE search results are public and render product cards directly. The
	page shows a finite result set with a "Load more products" control, so the
	scraper should treat Boots as a search-result storefront with load-more or
	XHR-backed expansion rather than assuming classic next-page links.
- Ahaliamed is confirmed as a Magento search page. Product cards use the
	standard `li.item.product.product-item` structure, product URLs end in
	`.html`, and the current `collagen` fixture does not expose a visible pager.
## Atomic Implementation Packet

This phase should implement only the three verified public sources:

| Source | Status | File | Primary Strategy | Config Impact |
|---|---|---|---|---|
| Med7 Online | Ready | `src/scrapers/med7_scraper.py` | Shopify HTML search plus product `.json` enrichment | New registry entry only |
| Boots UAE | Ready | `src/scrapers/boots_scraper.py` | GraphQL-backed search with HTML fallback | New registry entry; selectors optional |
| Ahaliamed | Ready | `src/scrapers/ahaliamed_scraper.py` | Magento HTML search | New registry entry and selector block |

Exact registry entries for `Settings.AVAILABLE_SOURCES` in phase 1:

```python
[
	{
		"id": "med7",
		"label": "Med7 Online",
		"scraper": "src.scrapers.med7_scraper.Med7Scraper",
		"timeout": "15",
	},
	{
		"id": "boots",
		"label": "Boots UAE",
		"scraper": "src.scrapers.boots_scraper.BootsScraper",
		"timeout": "20",
	},
	{
		"id": "ahaliamed",
		"label": "Ahaliamed",
		"scraper": "src.scrapers.ahaliamed_scraper.AhaliamedScraper",
		"timeout": "15",
	},
]
```

Do not change `QUERY_ENHANCED_PLATFORMS`. Do not add new environment variables. Do not
change the price-history schema; the orchestrator already persists valid
`Product` objects automatically.

## Target Sources

The new source IDs should follow the current registry pattern and remain stable
for the rest of the codebase:

- `med7` for Med7 Online
- `boots` for Boots UAE
- `ahaliamed` for Ahaliamed

Recommended labels:

- Med7 Online
- Boots UAE
- Ahaliamed

## Source Strategy

### Med7 Online

Med7 appears to be Shopify-based, which makes it the most predictable source in
this set.

- Preferred scraper shape: HTML search page plus product JSON enrichment.
- Verified search page hooks:
	- Product links use `/collections/.../products/...` URLs.
	- Product card host element is `product-card.prd`.
	- Pagination links use `a.pagination__item.link.pager`.
	- The next-page anchor uses `a.page-link-next.hidden`.
- Verified JSON enrichment hook: append `.json` to a public product URL and
	parse the Shopify product payload.
- Product JSON fields to map:
	- `product.title` -> `Product.title`
	- `product.variants[0].price` -> `Product.price`
	- `product.variants[0].price_currency` -> `Product.currency` when present,
		otherwise use `AED`
	- `product.images[0].src` or `product.image.src` -> `Product.image_url`
	- `product.vendor` -> optional fallback brand text if needed
- Main risk: the visible search card is partially hydrated and may not expose a
	stable title node, so the scraper should use the product link href as the
	canonical key and the `.json` payload as the source of truth.

Implementation notes:

- Build a dedicated `med7_scraper.py` under `src/scrapers/`.
- Canonicalize product URLs by stripping query parameters from the search result
	href before requesting `.json`.
- Use HTML search results only to collect candidate product URLs and page links.
- Use `.json` for the final product record whenever a candidate product URL is
	available.
- If an HTML fallback is ever required, use `a[href*="/products/"]` as the link
	hook and keep the fallback selector block out of Python code.

Implementation packet:

1. Fetch `https://www.med7online.com/search?q={query}` with query encoding.
2. Collect product hrefs that match `href*="/products/"`.
3. Deduplicate hrefs per page before fetching details.
4. Append `.json` to the canonical product URL and parse the Shopify payload.
5. Build `Product` objects with title, numeric AED price, url, and image URL.
6. Follow page links from `a.pagination__item.link.pager` until no new page is
	 available or `MAX_PAGES` is reached.
7. Return `[]` if any unexpected exception escapes the page loop.

### Boots UAE

Boots is not a simple HTML paginator. Live verification shows a public search
results page plus a GraphQL-backed load-more request.

- Preferred scraper shape: GraphQL-first search scraper with HTML fallback.
- Verified public hooks:
	- Search result URLs are under `https://ae.boots.com/en/search?q={query}`.
	- Product card host element is `div.product-item.card`.
	- Title anchor is `a.product-item-title`.
	- Discount price is `span.item-price-discounted`.
	- Original price is `span.item-price-original-slashed`.
	- Load-more button is `button.pager-button`.
- Verified GraphQL endpoint:
	- `https://ae.boots.com/graphql`
	- Operation name: `getProductSearch`
	- Static search index: `bp_prod_ae_en`
	- First visible page size: `hitsPerPage=35`
	- Hidden/load-more request observed with `page=1`
	- Filter: `stock > 0`
- Captured request shape:
	- HTTP method: `GET`
	- Path: `/graphql`
	- Search params: `query` and `variables`
	- `query` contains the GraphQL document for `getProductSearch`
	- `variables` is URL-encoded JSON with `indexName1`, `indexNameEn1`,
	  `params1`, `query`, and `page`
	- `params1` includes `query=collagen`, `page=1`, `hitsPerPage=35`,
	  `filters=stock > 0`, `clickAnalytics=true`, and the visible
	  `attributesToRetrieve` and `responseFields` lists
- GraphQL hit fields to map:
	- `title` -> `Product.title`
	- `url` -> `Product.url`
	- `final_price` -> `Product.price`
	- `original_price` -> optional compare-at reference, not stored directly
	- `attr_bv_average_overall_rating` -> `Product.rating` when present
	- `attr_bv_total_review_count` -> optional review-count text if needed
	- `media[0].url` -> `Product.image_url`
	- `attr_product_brand` -> optional brand text if needed
- Main risk: the GraphQL request contains a large static query string. The
	scraper should preserve the captured query shape and vary only query/page
	inputs, not invent a new endpoint or browser automation layer.

Implementation notes:

- Keep the scraper localized to `https://ae.boots.com/en/`.
- Use the search page HTML for first-page validation and the GraphQL endpoint for
	pagination.
- Capture the `getProductSearch` request once in development, then replay the
	same request shape with `curl_cffi`.
- Use HTML card parsing only as a fallback if the GraphQL response shape changes.

Implementation packet:

1. Fetch the public search page for the first batch of results.
2. Parse the first rendered card batch from `div.product-item.card`.
3. Click-trace or network-trace the `button.pager-button` request in dev only
	 to capture the GraphQL template.
4. Replay the GraphQL request directly with `curl_cffi` for page 1 and later
	 pages.
5. Map each hit to `Product` using `title`, `final_price`, `url`, and `media`.
6. Stop when the GraphQL response returns fewer hits than the page size or no
	 more results remain.
7. Keep a fallback HTML selector block only if the GraphQL path becomes unstable.

### Ahaliamed

Ahaliamed matches a standard Magento search flow, which is usually a good fit for
the current scraper architecture.

- Preferred scraper shape: Magento HTML search scraper.
- Verified search page hooks:
	- Search URL: `https://www.ahaliamed.com/catalogsearch/result/?q={query}`
	- Product card host element: `li.item.product.product-item`
	- Title anchor: `a.product-item-link`
	- Product URL shape: `https://www.ahaliamed.com/[slug].html`
	- Price element: `.price-final_price .price`
	- Optional image hook: `img.product-image-photo[data-src]`
- Verified behavior of the current `collagen` fixture:
	- The page renders 12 product cards.
	- No pager is visible on the current result set.
	- No `p=` links were exposed in the visible DOM.
- Pagination rule: do not fabricate paging. Only loop beyond page 1 if a
	multi-page fixture exposes a real pager or a verified `p` parameter.
- Main risk: the site is Magento, but pager behavior can vary by query and
	category template, so pagination must be fixture-driven rather than assumed.

Implementation notes:

- Build a dedicated `ahaliamed_scraper.py` under `src/scrapers/`.
- Use `quote_plus` or equivalent query encoding for search terms.
- Normalize absolute `.html` product URLs before returning `Product` objects.
- Use `a.product-item-link` for the title and `li.item.product.product-item` for
	the card root.
- Use `BaseScraper.extract_price` only if the `.price` text needs fallback
	parsing; otherwise read the HTML price node directly.

Implementation packet:

1. Fetch `https://www.ahaliamed.com/catalogsearch/result/?q={query}`.
2. Parse cards from `li.item.product.product-item`.
3. Read the canonical product URL from `a.product-item-link`.
4. Read price from `.price-final_price .price` and normalize to float.
5. Leave rating blank unless a stable numeric review metric is observed.
6. Stop after the first page unless a verified pager or `p` parameter exists in
	 a captured multi-page fixture.
7. Return `[]` on any exception and let the orchestrator continue with the other
	 sources.

## Shared Implementation Rules

The three phase-1 scrapers should follow the same project-wide patterns:

- Add one scraper module per source under `src/scrapers/`.
- Keep the class name aligned with the registry path and the source ID.
- Implement `_get_homepage()` for correct `Referer` headers and health checks.
- Build requests with the inherited `curl_cffi` session and the existing default
	headers from `BaseScraper`.
- Use source-specific timeouts only when needed, and keep them in
	`Settings.AVAILABLE_SOURCES`.
- Return `[]` on any scraper failure after logging the exception.
- Do not hardcode CSS selectors in Python files.
- Do not use `requests` or `urllib.request` for scraping.
- Keep any URL normalization or price parsing logic inside the scraper or the
	shared helper methods, not in the UI or orchestrator.
- No database schema changes are required; once a scraper returns valid
	`Product` objects, the existing orchestrator already records them into the
	price-history database.
- No changes are needed in `src/services/search_orchestrator.py`,
  `src/services/health_checker.py`, `src/ui/app.py`, or `src/cli/runner.py`
  beyond the source registry entries, because those components already consume
  `Settings.AVAILABLE_SOURCES` dynamically.
- No changes are needed in `src/scrapers/__init__.py`; the project imports
	scrapers by dotted path, so package exports are unnecessary.
- No new secrets or `.env` variables are required for these three public sources.

Query handling guidance:

- Do not add these new sources to `QUERY_ENHANCED_PLATFORMS` until each site is
	confirmed to support negative search syntax safely.
- Preserve the current search-orchestrator flow so filtering, deduplication, and
	price recording continue to work unchanged.

## Repository Changes To Make

1. Add three scraper modules:
	- `src/scrapers/med7_scraper.py`
	- `src/scrapers/boots_scraper.py`
	- `src/scrapers/ahaliamed_scraper.py`
2. Register the three verified sources in `Settings.AVAILABLE_SOURCES` with the
	exact registry entries shown above.
3. Add selector blocks for `med7` and `ahaliamed` in `src/config/selectors.json`.
4. Keep the Boots selector block in place if you want HTML fallback coverage
	in addition to the GraphQL primary path.
5. Keep Med7 selector-driven by storing the product card and pager selectors in
	`selectors.json`; do not hardcode CSS selectors in the scraper.
6. Add or update tests under `tests/` with fixture-based coverage for each
	implemented source.
7. Update `README.md` and `project_design.md` to change the supported source
	count from 9 to 12 and list the three new public marketplaces.
8. Preserve the existing empty selector placeholders for `carrefour`,
	`sephora`, and `lulu` in `src/config/selectors.json`; only add the new source
	blocks and do not delete or compact the current blanks.

Docs edit targets:

- `README.md`
	- `## Supported Marketplaces` table
	- `## Features` bullet that says the engine scrapes 9 marketplaces
	- any prose that enumerates the source list in plain text
- `project_design.md`
	- `## 1. Overview` sentence that says the engine scrapes 9 sources
	- `## Key Capabilities` row that says the engine scrapes 9 UAE marketplaces
	- any later source-count mention added during the docs update

Proposed `selectors.json` blocks for fallback coverage:

```json
{
  "ahaliamed": {
	 "product_card": "li.item.product.product-item",
	 "title": "a.product-item-link",
	 "price": ".price-final_price .price",
	 "currency": "",
	 "rating": "",
	 "url": "a.product-item-link",
	 "next_page": "",
	 "image": "img.product-image-photo"
  },
  "med7": {
	 "product_card": "product-card.prd",
	 "title": "span.product-card__title",
	 "price": "",
	 "currency": "",
	 "rating": "",
	 "url": "a",
	 "next_page": "a.pagination__item.link.pager"
  },
  "boots": {
	 "product_card": "div.product-item.card",
	 "title": "a.product-item-title",
	 "price": ".item-price-discounted, .product-item-discount-price",
	 "currency": "",
	 "rating": "",
	 "url": "a.product-item-title",
	 "next_page": "button.pager-button"
  }
}
```

## Suggested Source Ordering In Settings

Keep the new entries grouped near similar source types so the registry remains
easy to scan:

- Shopify-style / JSON-friendly: Med7
- GraphQL storefront: Boots
- Magento storefront: Ahaliamed

Recommended timeout starting points:

- Med7: 15 seconds
- Boots: 20 seconds
- Ahaliamed: 15 seconds

Adjust these only after live fixture verification.

## Test Plan

The tests should stay fully offline and mock `curl_requests.Session`.

Add coverage for:

- `tests/test_med7_scraper.py`
	- parse `tests/fixtures/med7_search_collagen.html`
	- parse `tests/fixtures/med7_product_solaray.json`
	- return `[]` on forced exception
- `tests/test_boots_scraper.py`
	- parse `tests/fixtures/boots_search_collagen.html`
	- parse a captured GraphQL fixture or mocked JSON hit set
	- return `[]` on forced exception
- `tests/test_ahaliamed_scraper.py`
	- parse `tests/fixtures/ahaliamed_search_collagen.html`
	- return `[]` on forced exception
- `tests/test_settings.py` or `tests/test_sources_registry.py`
	- assert `med7`, `boots`, and `ahaliamed` exist in `Settings.AVAILABLE_SOURCES`
- `tests/test_health_checker.py`
	- assert `HealthChecker` can instantiate the three new registry entries
- `tests/test_search_orchestrator.py`
	- assert the three new scrapers can be imported via dotted path

Suggested fixture files:

- `tests/fixtures/med7_search_collagen.html`
- `tests/fixtures/med7_product_solaray.json`
- `tests/fixtures/boots_search_collagen.html`
- `tests/fixtures/boots_graphql_request_template.txt`
- `tests/fixtures/boots_graphql_page1.json`
- `tests/fixtures/ahaliamed_search_collagen.html`

Fixture guidance:

- Med7: preserve the visible search HTML and the public Shopify product JSON.
- Boots: preserve the search HTML and the GraphQL response payload.
- Ahaliamed: preserve the Magento search results HTML only.

Detailed test assertions:

- Med7 search fixture should prove the scraper can collect product hrefs from
	`/collections/.../products/...` links and deduplicate repeated cards.
- Med7 product JSON fixture should prove the scraper reads `product.title`, the
	first variant price, and the image URL from the Shopify payload.
- Boots search fixture should prove the scraper can parse `div.product-item.card`,
	read `a.product-item-title`, and capture the discounted price from the first
	rendered batch.
- Boots GraphQL fixture should prove the scraper can map `title`, `final_price`,
	`url`, and `media[0].url` into `Product` objects and honor the captured page
	template.
- Ahaliamed search fixture should prove the scraper can parse `li.item.product.product-item`,
	read the title from `a.product-item-link`, and normalize the `.html` URL and
	price.
- Every scraper test should include a forced-exception case that returns `[]`.

## Verification Checklist

The implementation is complete only when all of the following are true:

- Each implemented source returns a non-empty `list[Product]` for a known query
  in a local fixture test.
- Source registration makes the new marketplaces visible to the UI, CLI, and
  health checker without any additional wiring.
- No selector values are hardcoded in Python source files.
- No automated test touches a live external storefront.
- `./pylance.sh` passes cleanly after the code changes.
- Documentation reflects the new source count of 12 after phase 1.

Recommended verification commands after implementation:

```bash
pytest tests/test_med7_scraper.py tests/test_boots_scraper.py tests/test_ahaliamed_scraper.py
pytest tests/test_settings.py tests/test_health_checker.py tests/test_search_orchestrator.py
./pylance.sh
```

## Rollout Sequence

Implement the sources in this order to minimize risk:

1. Med7, because Shopify JSON extraction is the simplest and most stable.
2. Ahaliamed, because Magento search pages usually map cleanly to the current
	 HTML-scraper pattern.
3. Boots, because it is likely HTML-heavy and will validate the selector-driven
	 fallback path.
4. Further sources can be added later if needed.

## Known Risks

- Med7 may use Shopify handles or JSON routes that differ slightly from the
	assumed pattern and need live capture before final normalization.
- Boots may require stronger locale and pagination handling than the initial URL
	examples suggest.
- Ahaliamed pagination may vary between search and category result pages.

## Final Rule

Keep the implementation minimal, source-specific, and test-driven. Prefer JSON
or server-rendered HTML extraction over browser automation, and only widen the
stack if a live fixture proves that the simpler path is not viable.
