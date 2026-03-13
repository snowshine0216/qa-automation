"""
HTML to Plain Text Parser

Pure function module for converting HTML content to readable plain text.
Handles Confluence storage format and standard HTML.

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 4.1
"""

import re
from typing import List

from bs4 import BeautifulSoup


# Tags to remove during HTML cleanup (non-content elements)
# Includes script, style, head, meta, and additional non-content tags
# per review feedback for deeper cleanup
NON_CONTENT_TAGS: List[str] = [
    "script",
    "style",
    "head",
    "meta",
    "noscript",
    "iframe",
    "object",
    "embed",
]


def html_to_plain_text(html_content: str) -> str:
    """
    Convert HTML to plain text, preserving paragraph structure.

    Pure function: No side effects, deterministic output.

    Args:
        html_content: Raw HTML/storage format content

    Returns:
        Plain text with newlines preserved

    Examples:
        >>> html_to_plain_text('<p>Hello World</p>')
        'Hello World'

        >>> html_to_plain_text('<p>First</p><p>Second</p>')
        'First\\nSecond'
    """
    if not html_content:
        return ""

    soup = BeautifulSoup(html_content, "html.parser")

    # Remove non-content elements (script, style, iframe, noscript, etc.)
    for element in soup(NON_CONTENT_TAGS):
        element.decompose()

    # Get text with separator
    text = soup.get_text(separator="\n", strip=True)

    # Normalize whitespace while preserving paragraph breaks
    return _normalize_whitespace(text)


def _normalize_whitespace(text: str) -> str:
    """
    Normalize whitespace while preserving paragraph structure.

    Pure function: No side effects.

    Args:
        text: Text with potential excess whitespace

    Returns:
        Text with normalized whitespace

    Examples:
        >>> _normalize_whitespace('Hello    World')
        'Hello World'

        >>> _normalize_whitespace('First\\n\\n\\n\\n\\nSecond')
        'First\\n\\nSecond'
    """
    # Collapse multiple spaces to single space
    text = re.sub(r"[ \t]+", " ", text)
    # Collapse multiple newlines to double newline (paragraph break)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
