"""Utility helpers for kb2md."""

import re
from urllib.parse import parse_qs, urlparse

REQUEST_TIMEOUT_SECONDS = 30
DEFAULT_OUTPUT_DIR = "./output"


def parse_page_ref(page_ref: str) -> tuple[str | None, str]:
    """Parse a page reference into (base_url, page_id).

    ``page_ref`` may be a numeric page ID or a Confluence page URL.
    For a numeric ID the base URL is returned as ``None`` and must be
    supplied from configuration or the command line.
    """
    page_ref = page_ref.strip()

    if page_ref.isdigit():
        return None, page_ref

    parsed = urlparse(page_ref)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"Cannot parse page ID from: {page_ref}")

    base_url = f"{parsed.scheme}://{parsed.netloc}"

    query = parse_qs(parsed.query)
    if "pageId" in query and query["pageId"]:
        return base_url, query["pageId"][0]

    path_parts = [part for part in parsed.path.split("/") if part]
    if "pageId" in path_parts:
        idx = path_parts.index("pageId")
        if idx + 1 < len(path_parts):
            return base_url, path_parts[idx + 1]

    raise ValueError(f"Cannot parse page ID from: {page_ref}")


def normalize_url(url: str) -> str:
    """Normalize a Confluence base URL by stripping trailing slashes."""
    return url.rstrip("/")


def sanitize_filename(title: str) -> str:
    """Replace characters that are invalid in file names."""
    return re.sub(r'[<>:"/\\|?*]', "_", title)


def parse_cookie_string(cookie_str: str) -> dict[str, str]:
    """Parse a 'key=value; key2=value2' cookie string into a dictionary.

    Invalid parts (missing '=') are skipped so the user can paste a raw
    Cookie header or a simplified key/value list.
    """
    cookies: dict[str, str] = {}
    if not cookie_str:
        return cookies
    for part in cookie_str.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        key, value = part.split("=", 1)
        cookies[key.strip()] = value.strip()
    return cookies
