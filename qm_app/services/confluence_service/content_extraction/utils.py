"""
Shared utilities for content extraction modules.

This module contains common helper functions used across multiple extractors
to avoid DRY violations.

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 4.2
"""

from urllib.parse import urljoin, urlparse, unquote
from typing import Tuple


def resolve_url(url: str, base_url: str, extra_schemes: Tuple[str, ...] = ()) -> str:
    """
    Resolve relative URL to absolute URL.

    Pure function: No side effects.

    Args:
        url: URL to resolve (may be relative or absolute)
        base_url: Base URL for resolving relative paths
        extra_schemes: Additional URL schemes to treat as absolute (e.g., 'mailto:', '#')

    Returns:
        Resolved absolute URL

    Examples:
        >>> resolve_url('/images/logo.png', 'https://example.com')
        'https://example.com/images/logo.png'

        >>> resolve_url('https://other.com/img.png', 'https://example.com')
        'https://other.com/img.png'

        >>> resolve_url('mailto:test@example.com', 'https://example.com', ('mailto:',))
        'mailto:test@example.com'
    """
    # Default schemes that are always treated as absolute
    default_schemes = ("http://", "https://", "data:")
    all_schemes = default_schemes + extra_schemes

    if url.startswith(all_schemes):
        return url
    return urljoin(base_url, url) if base_url else url


def extract_filename_from_url(url: str) -> str:
    """
    Extract filename from URL path.

    Pure function: No side effects.

    Args:
        url: URL to extract filename from

    Returns:
        Extracted filename or empty string if no path

    Examples:
        >>> extract_filename_from_url('https://example.com/images/logo.png')
        'logo.png'

        >>> extract_filename_from_url('https://example.com/images/my%20file.png')
        'my file.png'

        >>> extract_filename_from_url('https://example.com')
        ''
    """
    path = urlparse(url).path
    if not path or path == "/":
        return ""
    return unquote(path.split("/")[-1])
