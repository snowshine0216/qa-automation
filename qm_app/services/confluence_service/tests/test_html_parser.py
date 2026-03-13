"""
Tests for HTML Parser Module

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 11.1
"""

import pytest
from qm_app.services.confluence_service.content_extraction.html_parser import (
    html_to_plain_text,
    _normalize_whitespace,
)


class TestHtmlToPlainText:
    """Test cases for html_to_plain_text function."""

    # =========================================================================
    # PE-01: Happy Path - Extract plain text from valid HTML
    # =========================================================================

    def test_pe01_basic_html_extraction(self):
        """PE-01a: Extract text from basic HTML paragraph."""
        html = "<p>Hello World</p>"
        result = html_to_plain_text(html)
        assert result == "Hello World"

    def test_pe01_multiple_paragraphs(self):
        """PE-01b: Preserve paragraph breaks."""
        html = "<p>First paragraph</p><p>Second paragraph</p>"
        result = html_to_plain_text(html)
        assert "First paragraph" in result
        assert "Second paragraph" in result

    def test_pe01_nested_elements(self):
        """PE-01c: Handle nested elements (div, span, etc.)."""
        html = "<div><span>Nested</span> <strong>content</strong></div>"
        result = html_to_plain_text(html)
        assert "Nested" in result
        assert "content" in result

    def test_pe01_confluence_storage_format(self):
        """PE-01d: Handle Confluence storage format with macros."""
        html = """
        <ac:structured-macro ac:name="info">
            <ac:rich-text-body>
                <p>Important information here</p>
            </ac:rich-text-body>
        </ac:structured-macro>
        """
        result = html_to_plain_text(html)
        assert "Important information here" in result

    def test_pe01_lists_extraction(self):
        """PE-01e: Extract text from ordered/unordered lists."""
        html = "<ul><li>Item 1</li><li>Item 2</li></ul>"
        result = html_to_plain_text(html)
        assert "Item 1" in result
        assert "Item 2" in result

    def test_pe01_headings_extraction(self):
        """PE-01f: Extract text from headings."""
        html = "<h1>Title</h1><h2>Subtitle</h2><p>Content</p>"
        result = html_to_plain_text(html)
        assert "Title" in result
        assert "Subtitle" in result
        assert "Content" in result

    # =========================================================================
    # NE-01: Negative - Empty HTML content
    # =========================================================================

    def test_ne01_empty_string(self):
        """NE-01a: Handle empty string input."""
        result = html_to_plain_text("")
        assert result == ""

    def test_ne01_none_input(self):
        """NE-01b: Handle None-like falsy input."""
        result = html_to_plain_text(None)  # type: ignore
        assert result == ""

    def test_ne01_whitespace_only(self):
        """NE-01c: Handle whitespace-only HTML."""
        result = html_to_plain_text("   \n\t   ")
        assert result == ""

    # =========================================================================
    # NE-02: Negative - Malformed HTML
    # =========================================================================

    def test_ne02_unclosed_tags(self):
        """NE-02a: Handle unclosed HTML tags gracefully."""
        html = "<p>Unclosed paragraph<div>Another div"
        result = html_to_plain_text(html)
        assert "Unclosed paragraph" in result
        assert "Another div" in result

    def test_ne02_invalid_nesting(self):
        """NE-02b: Handle invalid tag nesting."""
        html = "<p><div>Invalid nesting</p></div>"
        result = html_to_plain_text(html)
        assert "Invalid nesting" in result

    # =========================================================================
    # EC-04: Edge Case - Very large HTML content
    # =========================================================================

    def test_ec04_large_html_content(self):
        """EC-04a: Handle large HTML content efficiently."""
        # Generate 10000 paragraphs
        large_html = "<p>Paragraph</p>" * 10000
        result = html_to_plain_text(large_html)
        assert "Paragraph" in result
        # Should complete without timeout or memory issues


class TestNormalizeWhitespace:
    """Test cases for _normalize_whitespace helper."""

    def test_collapse_multiple_spaces(self):
        """Collapse multiple spaces to single space."""
        text = "Hello    World"
        result = _normalize_whitespace(text)
        assert result == "Hello World"

    def test_collapse_multiple_newlines(self):
        """Collapse 3+ newlines to double newline."""
        text = "First\n\n\n\n\nSecond"
        result = _normalize_whitespace(text)
        assert result == "First\n\nSecond"

    def test_preserve_double_newline(self):
        """Preserve double newline (paragraph break)."""
        text = "First\n\nSecond"
        result = _normalize_whitespace(text)
        assert result == "First\n\nSecond"

    def test_strip_leading_trailing_whitespace(self):
        """Strip leading and trailing whitespace."""
        text = "   Hello World   "
        result = _normalize_whitespace(text)
        assert result == "Hello World"

    def test_handle_tabs(self):
        """Handle tab characters."""
        text = "Hello\t\tWorld"
        result = _normalize_whitespace(text)
        assert result == "Hello World"


class TestNonContentTagRemoval:
    """EC-06: Test removal of non-content tags (iframe, noscript, etc.)."""

    def test_ec06_remove_iframe_tags(self):
        """EC-06a: Remove iframe tags and their content."""
        html = '<p>Before</p><iframe src="https://example.com">Embedded content</iframe><p>After</p>'
        result = html_to_plain_text(html)
        assert "Before" in result
        assert "After" in result
        assert "iframe" not in result.lower()
        assert "Embedded content" not in result

    def test_ec06_remove_noscript_tags(self):
        """EC-06b: Remove noscript tags and their content."""
        html = '<p>Visible</p><noscript>JavaScript is required</noscript><p>More content</p>'
        result = html_to_plain_text(html)
        assert "Visible" in result
        assert "More content" in result
        assert "JavaScript" not in result

    def test_ec06_remove_object_embed_tags(self):
        """EC-06c: Remove object and embed tags."""
        html = '<p>Content</p><object data="movie.swf"></object><embed src="plugin.swf"><p>End</p>'
        result = html_to_plain_text(html)
        assert "Content" in result
        assert "End" in result
        assert "movie" not in result
        assert "plugin" not in result

    def test_ec06_remove_script_style_tags(self):
        """EC-06d: Remove script and style tags."""
        html = '<p>Text</p><script>alert("test")</script><style>.class{}</style><p>End</p>'
        result = html_to_plain_text(html)
        assert "Text" in result
        assert "End" in result
        assert "alert" not in result
        assert "class" not in result
