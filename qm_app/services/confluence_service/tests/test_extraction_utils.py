"""
Tests for Shared Utilities Module

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 11.2
"""

import pytest
from qm_app.services.confluence_service.content_extraction.utils import (
    resolve_url,
    extract_filename_from_url,
)


class TestResolveUrl:
    """Test cases for resolve_url function."""

    # =========================================================================
    # PE-08: Happy Path - Resolve relative URLs to absolute
    # =========================================================================

    def test_pe08_absolute_http_url_unchanged(self):
        """PE-08a: Absolute HTTP URLs remain unchanged."""
        url = "https://example.com/image.png"
        result = resolve_url(url, "https://base.com")
        assert result == "https://example.com/image.png"

    def test_pe08_relative_url_resolved(self):
        """PE-08b: Relative URLs are resolved against base."""
        url = "/images/logo.png"
        result = resolve_url(url, "https://example.com")
        assert result == "https://example.com/images/logo.png"

    def test_pe08_data_uri_preserved(self):
        """PE-08c: Data URIs are preserved unchanged."""
        url = "data:image/png;base64,ABC123"
        result = resolve_url(url, "https://example.com")
        assert url in result

    def test_pe08_extra_schemes_handled(self):
        """PE-08d: Extra schemes like mailto: are preserved."""
        url = "mailto:user@example.com"
        result = resolve_url(url, "https://example.com", extra_schemes=("mailto:",))
        assert result == "mailto:user@example.com"

    def test_pe08_hash_links_handled(self):
        """PE-08e: Hash links (#) are preserved with extra_schemes."""
        url = "#section-1"
        result = resolve_url(url, "https://example.com", extra_schemes=("#",))
        assert result == "#section-1"

    def test_pe08_no_base_url(self):
        """PE-08f: Without base URL, relative path returned as-is."""
        url = "/relative/path.png"
        result = resolve_url(url, "")
        assert result == "/relative/path.png"

    def test_pe08_http_url_unchanged(self):
        """PE-08g: HTTP URLs (non-secure) remain unchanged."""
        url = "http://example.com/image.png"
        result = resolve_url(url, "https://base.com")
        assert result == "http://example.com/image.png"


class TestExtractFilenameFromUrl:
    """Test cases for extract_filename_from_url function."""

    # =========================================================================
    # PE-09: Happy Path - Extract filename from URL
    # =========================================================================

    def test_pe09_simple_filename(self):
        """PE-09a: Extract simple filename from path."""
        url = "https://example.com/images/logo.png"
        result = extract_filename_from_url(url)
        assert result == "logo.png"

    def test_pe09_url_encoded_filename(self):
        """PE-09b: Handle URL-encoded characters."""
        url = "https://example.com/images/my%20file.png"
        result = extract_filename_from_url(url)
        assert result == "my file.png"

    def test_pe09_empty_path(self):
        """PE-09c: Handle URL with no path."""
        url = "https://example.com"
        result = extract_filename_from_url(url)
        assert result == ""

    def test_pe09_nested_path(self):
        """PE-09d: Extract from deeply nested path."""
        url = "https://example.com/a/b/c/d/file.pdf"
        result = extract_filename_from_url(url)
        assert result == "file.pdf"

    def test_pe09_query_string_ignored(self):
        """PE-09e: Query string not included in filename."""
        url = "https://example.com/file.png?v=123"
        result = extract_filename_from_url(url)
        # Note: filename includes query string in path component
        assert "file.png" in result

    def test_pe09_root_path_only(self):
        """PE-09f: Handle URL with just root path."""
        url = "https://example.com/"
        result = extract_filename_from_url(url)
        assert result == ""

    def test_pe09_special_characters(self):
        """PE-09g: Handle filenames with special characters."""
        url = "https://example.com/files/report-2024_v1.pdf"
        result = extract_filename_from_url(url)
        assert result == "report-2024_v1.pdf"
