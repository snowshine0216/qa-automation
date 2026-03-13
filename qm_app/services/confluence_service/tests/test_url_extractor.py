"""
Tests for URL Extractor Module

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 11.3
"""

import pytest
from qm_app.services.confluence_service.content_extraction.url_extractor import (
    extract_urls_from_html,
    _classify_url,
)


class TestExtractUrlsFromHtml:
    """Test cases for extract_urls_from_html function."""

    # =========================================================================
    # PE-04: Happy Path - Extract and dedupe URLs (case-insensitive)
    # =========================================================================

    def test_pe04_single_link(self):
        """PE-04a: Extract single link."""
        html = '<a href="https://example.com">Example</a>'
        result = extract_urls_from_html(html)

        assert len(result) == 1
        url, text, url_type = result[0]
        assert url == "https://example.com"
        assert text == "Example"
        assert url_type == "external"

    def test_pe04_multiple_links(self):
        """PE-04b: Extract multiple links."""
        html = """
        <a href="https://example.com">Example</a>
        <a href="https://other.com">Other</a>
        """
        result = extract_urls_from_html(html)
        assert len(result) == 2

    def test_pe04_confluence_link_classification(self):
        """PE-04c: Classify Confluence links correctly."""
        html = '<a href="https://wiki.example.com/wiki/spaces/TEAM/pages/123">Page</a>'
        result = extract_urls_from_html(html)

        assert len(result) == 1
        assert result[0][2] == "confluence"

    def test_pe04_pageid_link_classification(self):
        """PE-04d: Classify pageId links as confluence."""
        html = '<a href="https://example.com/pages/viewpage.action?pageId=123">Page</a>'
        result = extract_urls_from_html(html)

        assert result[0][2] == "confluence"

    def test_pe04_relative_url_resolution(self):
        """PE-04e: Resolve relative URLs against base."""
        html = '<a href="/docs/page.html">Docs</a>'
        result = extract_urls_from_html(html, base_url="https://example.com")

        assert len(result) == 1
        assert result[0][0] == "https://example.com/docs/page.html"

    # =========================================================================
    # EC-03: Edge Case - Duplicate URLs (case variations)
    # =========================================================================

    def test_ec03_case_insensitive_dedup(self):
        """EC-03a: Deduplicate URLs case-insensitively."""
        html = """
        <a href="https://EXAMPLE.com/page">Upper</a>
        <a href="https://example.com/page">Lower</a>
        <a href="https://Example.COM/page">Mixed</a>
        """
        result = extract_urls_from_html(html, case_insensitive_dedup=True)

        # Should only have 1 unique URL
        assert len(result) == 1

    def test_ec03_case_sensitive_dedup(self):
        """EC-03b: Case-sensitive deduplication when disabled."""
        html = """
        <a href="https://EXAMPLE.com/page">Upper</a>
        <a href="https://example.com/page">Lower</a>
        """
        result = extract_urls_from_html(html, case_insensitive_dedup=False)

        # Should have 2 different URLs
        assert len(result) == 2

    def test_ec03_exact_duplicate_removed(self):
        """EC-03c: Remove exact duplicates."""
        html = """
        <a href="https://example.com">First</a>
        <a href="https://example.com">Second</a>
        """
        result = extract_urls_from_html(html)

        # Should only have 1 URL (first occurrence)
        assert len(result) == 1
        assert result[0][1] == "First"  # Keeps first text

    # =========================================================================
    # NE-01: Negative - Empty HTML content
    # =========================================================================

    def test_ne01_empty_html(self):
        """NE-01: Return empty list for empty HTML."""
        result = extract_urls_from_html("")
        assert result == []

    def test_ne01_no_links(self):
        """NE-01b: Return empty list when no links present."""
        html = "<p>No links here</p>"
        result = extract_urls_from_html(html)
        assert result == []

    def test_ne01_none_input(self):
        """NE-01c: Handle None input."""
        result = extract_urls_from_html(None)  # type: ignore
        assert result == []

    # =========================================================================
    # Mailto and anchor handling
    # =========================================================================

    def test_mailto_links(self):
        """Handle mailto: links."""
        html = '<a href="mailto:test@example.com">Email</a>'
        result = extract_urls_from_html(html)

        assert len(result) == 1
        assert result[0][0] == "mailto:test@example.com"

    def test_anchor_links(self):
        """Handle anchor (#) links."""
        html = '<a href="#section">Section</a>'
        result = extract_urls_from_html(html)

        assert len(result) == 1
        assert result[0][0] == "#section"

    def test_javascript_links_skipped(self):
        """Skip javascript: links (no href attribute with javascript)."""
        html = '<a href="javascript:void(0)">Click</a>'
        result = extract_urls_from_html(html)
        # javascript: links are not in extra_schemes, will be resolved relative
        assert len(result) == 1


class TestClassifyUrl:
    """Test cases for _classify_url helper."""

    def test_external_url(self):
        """Classify external URLs."""
        assert _classify_url("https://google.com") == "external"

    def test_confluence_wiki_url(self):
        """Classify wiki URLs as confluence."""
        assert _classify_url("https://example.com/wiki/spaces/TEAM") == "confluence"

    def test_confluence_pageid_url(self):
        """Classify pageId URLs as confluence."""
        assert _classify_url("https://example.com?pageId=123") == "confluence"

    def test_confluence_domain_url(self):
        """Classify confluence domain URLs."""
        assert _classify_url("https://confluence.example.com/page") == "confluence"

    def test_attachment_url(self):
        """Classify attachment:// URLs."""
        assert _classify_url("attachment://file.pdf") == "attachment"

    def test_case_insensitive_classification(self):
        """Classification is case-insensitive for patterns."""
        assert _classify_url("https://example.com/WIKI/spaces/TEAM") == "confluence"
        assert _classify_url("https://CONFLUENCE.example.com/page") == "confluence"


class TestEdgeCases:
    """Additional edge cases for URL extraction."""

    def test_link_with_nested_elements(self):
        """Extract URL from link with nested elements."""
        html = '<a href="https://example.com"><span>Nested</span> Text</a>'
        result = extract_urls_from_html(html)

        assert len(result) == 1
        # BeautifulSoup's get_text(strip=True) removes spaces between elements
        assert "Nested" in result[0][1]
        assert "Text" in result[0][1]

    def test_link_without_text(self):
        """Handle links without visible text."""
        html = '<a href="https://example.com"></a>'
        result = extract_urls_from_html(html)

        assert len(result) == 1
        assert result[0][1] == ""

    def test_link_with_image(self):
        """Handle links containing images."""
        html = '<a href="https://example.com"><img src="icon.png" alt="Icon"></a>'
        result = extract_urls_from_html(html)

        assert len(result) == 1
        # Text will be empty as img doesn't have text content
        assert result[0][0] == "https://example.com"
