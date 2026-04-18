"""Shared normalization helpers for scraper payloads."""

from typing import cast
from urllib.parse import quote_plus, urljoin


def normalize_query(query: str) -> str:
    """Encode a query string for use in marketplace URLs."""
    return quote_plus(query.strip())


def absolute_url(base_url: str, raw_url: str | None) -> str:
    """Resolve a possibly relative URL against a base URL."""
    if not raw_url:
        return ""

    candidate = raw_url.strip()
    if not candidate:
        return ""

    if candidate.startswith(("http://", "https://")):
        return candidate

    return urljoin(base_url, candidate)


def coerce_float(value: object, default: float = 0.0) -> float:
    """Convert numeric-like values to float safely."""
    if value is None or isinstance(value, bool):
        return default

    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).strip().replace(",", "")
    if not text:
        return default

    try:
        return float(text)
    except ValueError:
        return default


def first_non_empty(*values: object) -> str:
    """Return the first non-empty stringified value."""
    for value in values:
        if value is None:
            continue

        text = str(value).strip()
        if text:
            return text

    return ""


def first_image_url(images: object | None) -> str:
    """Return the first available image URL from payload data."""
    if images is None:
        return ""

    candidates: list[dict[str, object]] = []
    if isinstance(images, dict):
        candidates.append(cast(dict[str, object], images))
    elif isinstance(images, list):
        image_list: list[dict[str, object]] = cast(
            list[dict[str, object]], images
        )
        for image in image_list:
            candidates.append(image)
    else:
        return ""

    for image in candidates:
        candidate = first_non_empty(
            image.get("data-src"),
            image.get("src"),
            image.get("url"),
        )
        if candidate:
            return candidate

    return ""
