"""
URL Extractor

Pure function module for extracting and deduplicating URLs from HTML content.
Supports case-insensitive deduplication and URL classification.

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 4.4
"""

from typing import List, Tuple, Set

from bs4 import BeautifulSoup

from qm_app.services.confluence_service.content_extraction.utils import resolve_url


def extract_urls_from_html(
    html_content: str,
    base_url: str = "",
    case_insensitive_dedup: bool = True,
) -> List[Tuple[str, str, str]]:
    """
    Extract and deduplicate URLs from HTML content.

    Pure function: Returns list of (url, text, url_type) tuples.

    Args:
        html_content: Raw HTML content
        base_url: Base URL for resolving relative paths
        case_insensitive_dedup: If True, dedupe case-insensitively

    Returns:
        Deduplicated list of (url, text, url_type) tuples

    Examples:
        >>> extract_urls_from_html('<a href="https://example.com">Example</a>')
        [('https://example.com', 'Example', 'external')]

        >>> html = '<a href="https://EXAMPLE.com">A</a><a href="https://example.com">B</a>'
        >>> extract_urls_from_html(html, case_insensitive_dedup=True)
        [('https://EXAMPLE.com', 'A', 'external')]
    """
    if not html_content:
        return []

    soup = BeautifulSoup(html_content, "html.parser")
    urls: List[Tuple[str, str, str]] = []
    seen: Set[str] = set()

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        # Use shared resolve_url with mailto: and # as extra schemes
        full_url = resolve_url(href, base_url, extra_schemes=("mailto:", "#"))
        text = a_tag.get_text(strip=True)
        url_type = _classify_url(full_url)

        # Deduplication key
        dedup_key = full_url.lower() if case_insensitive_dedup else full_url

        if dedup_key not in seen:
            seen.add(dedup_key)
            urls.append((full_url, text, url_type))

    return urls


def _classify_url(url: str) -> str:
    """
    Classify URL type.

    Pure function: No side effects.

    Args:
        url: URL to classify

    Returns:
        URL type: 'confluence', 'attachment', or 'external'

    Examples:
        >>> _classify_url('https://example.com/wiki/spaces/TEAM')
        'confluence'

        >>> _classify_url('attachment://file.pdf')
        'attachment'

        >>> _classify_url('https://google.com')
        'external'
    """
    url_lower = url.lower()
    if "/wiki/" in url_lower or "confluence" in url_lower or "pageid=" in url_lower:
        return "confluence"
    if url.startswith("attachment://"):
        return "attachment"
    return "external"
