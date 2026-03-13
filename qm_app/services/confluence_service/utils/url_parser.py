"""
URL Parser Utilities for Confluence

Extract page ID, space key, and other information from Confluence URLs.
"""

from typing import Optional, Dict
import re
from urllib.parse import urlparse, unquote


def extract_page_id_from_url(url: str) -> Optional[str]:
    """
    Extract page ID from a Confluence URL.

    Args:
        url: Confluence page URL (e.g., 'https://domain.atlassian.net/wiki/spaces/SPACE/pages/123456/Page+Title')

    Returns:
        Page ID as string, or None if not found

    Example:
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156'
        page_id = extract_page_id_from_url(url)  # Returns '5347214603'
    """
    if not url or not isinstance(url, str):
        return None

    # Pattern: /pages/{page_id}/
    pattern = r'/pages/(\d+)/'
    match = re.search(pattern, url)
    if match:
        return match.group(1)

    # Legacy pattern: /pages/viewpage.action?pageId={page_id}
    pattern_legacy = r'[?&]pageId=(\d+)'
    match_legacy = re.search(pattern_legacy, url)
    if match_legacy:
        return match_legacy.group(1)

    return None


def extract_space_key_from_url(url: str) -> Optional[str]:
    """
    Extract space key from a Confluence URL.

    Args:
        url: Confluence page URL

    Returns:
        Space key as string, or None if not found

    Example:
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156'
        space_key = extract_space_key_from_url(url)  # Returns 'CQT'
    """
    if not url or not isinstance(url, str):
        return None

    # Pattern: /spaces/{space_key}/
    pattern = r'/spaces/([^/]+)/'
    match = re.search(pattern, url)
    if match:
        return match.group(1)

    # Legacy pattern: /pages/viewpage.action?spaceKey={space_key}
    pattern_legacy = r'[?&]spaceKey=([^&]+)'
    match_legacy = re.search(pattern_legacy, url)
    if match_legacy:
        return match_legacy.group(1)

    return None


def parse_confluence_url(url: str) -> Dict[str, Optional[str]]:
    """
    Parse a Confluence URL and extract all available information.

    Args:
        url: Confluence page URL

    Returns:
        Dictionary with:
        - page_id: Page ID
        - space_key: Space key
        - page_title: Page title (from URL slug)
        - base_url: Confluence base URL
        - full_url: Original URL

    Example:
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156+Create+Reports'
        parsed = parse_confluence_url(url)
        # Returns: {
        #     'page_id': '5347214603',
        #     'space_key': 'CQT',
        #     'page_title': 'BCIN-156 Create Reports',
        #     'base_url': 'https://microstrategy.atlassian.net',
        #     'full_url': url
        # }
    """
    if not url or not isinstance(url, str):
        return {
            'page_id': None,
            'space_key': None,
            'page_title': None,
            'base_url': None,
            'full_url': url
        }

    parsed_url = urlparse(url)
    base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"

    # Extract page ID
    page_id = extract_page_id_from_url(url)

    # Extract space key
    space_key = extract_space_key_from_url(url)

    # Extract page title from URL slug
    page_title = None
    if page_id:
        # Pattern: /pages/{page_id}/{title-slug}
        pattern = rf'/pages/{re.escape(page_id)}/([^/?]+)'
        match = re.search(pattern, url)
        if match:
            # Decode URL-encoded title and replace + with spaces
            page_title = unquote(match.group(1)).replace('+', ' ')

    return {
        'page_id': page_id,
        'space_key': space_key,
        'page_title': page_title,
        'base_url': base_url,
        'full_url': url
    }


def validate_confluence_url(url: str) -> bool:
    """
    Validate if a URL is a valid Confluence page URL.

    Args:
        url: URL to validate

    Returns:
        True if valid Confluence URL, False otherwise
    """
    if not url or not isinstance(url, str):
        return False

    # Check for Confluence URL patterns
    confluence_patterns = [
        r'/wiki/spaces/[^/]+/pages/\d+',
        r'/pages/viewpage\.action\?pageId=\d+',
    ]

    return any(re.search(pattern, url) for pattern in confluence_patterns)
