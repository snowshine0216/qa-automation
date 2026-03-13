"""
Unit tests for Figma URL parser.

Test Cases:
- UP-01: Happy - Parse standard file URL
- UP-02: Happy - Parse design URL (new format)
- UP-03: Happy - Parse URL with node-id param
- UP-04: Happy - Parse URL with multiple node-ids
- UP-05: Happy - Parse prototype URL
- UP-06: Happy - Parse raw 22-char file key
- UP-07: Negative - Invalid URL raises ValueError
- UP-08: Negative - Empty string raises ValueError
- UP-09: Edge - URL with trailing slash
- UP-10: Edge - URL with URL-encoded characters
"""

import pytest

from qm_app.services.figma_service.url_parser import (
    parse_figma_url,
    is_valid_figma_url,
)


class TestParseFigmaUrl:
    """Tests for parse_figma_url function."""

    # UP-01: Happy - Parse standard file URL
    def test_parse_standard_file_url(self):
        url = "https://www.figma.com/file/abc123XYZ789012345678/MyDesign"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"
        assert result.node_ids == []
        assert not result.is_prototype

    # UP-02: Happy - Parse design URL (new format)
    def test_parse_design_url(self):
        url = "https://www.figma.com/design/abc123XYZ789012345678/MyDesign"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"
        assert result.node_ids == []
        assert not result.is_prototype

    # UP-03: Happy - Parse URL with node-id
    def test_parse_url_with_node_id(self):
        url = "https://figma.com/file/abc123XYZ789012345678/Design?node-id=1-234"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"
        assert result.node_ids == ["1-234"]

    # UP-04: Happy - Parse URL with multiple node-ids
    def test_parse_url_with_multiple_node_ids(self):
        url = "https://figma.com/file/abc123XYZ789012345678/Design?node-id=1-234,5-678"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"
        assert result.node_ids == ["1-234", "5-678"]

    # UP-05: Happy - Parse prototype URL
    def test_parse_prototype_url(self):
        url = "https://www.figma.com/proto/abc123XYZ789012345678/Prototype"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"
        assert result.is_prototype is True

    # UP-06: Happy - Parse raw file key
    def test_parse_raw_file_key(self):
        file_key = "abc123XYZ789012345678"
        result = parse_figma_url(file_key)
        assert result.file_key == file_key
        assert result.node_ids == []

    # UP-07: Negative - Invalid URL
    def test_invalid_url_raises_error(self):
        with pytest.raises(ValueError, match="Invalid Figma URL"):
            parse_figma_url("https://google.com/not-figma")

    # UP-08: Negative - Empty string
    def test_empty_string_raises_error(self):
        with pytest.raises(ValueError, match="empty string"):
            parse_figma_url("")

    # UP-09: Edge - URL with trailing slash
    def test_url_with_trailing_slash(self):
        url = "https://www.figma.com/file/abc123XYZ789012345678/MyDesign/"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"

    # UP-10: Edge - URL with whitespace
    def test_url_with_whitespace(self):
        url = "  https://www.figma.com/file/abc123XYZ789012345678/MyDesign  "
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"


class TestIsValidFigmaUrl:
    """Tests for is_valid_figma_url function."""

    def test_valid_url_returns_true(self):
        assert is_valid_figma_url("https://figma.com/file/abc123XYZ789012345678/Test")

    def test_valid_file_key_returns_true(self):
        assert is_valid_figma_url("abc123XYZ789012345678")

    def test_invalid_url_returns_false(self):
        assert not is_valid_figma_url("https://google.com")

    def test_empty_string_returns_false(self):
        assert not is_valid_figma_url("")

    def test_short_key_returns_false(self):
        assert not is_valid_figma_url("abc123")


class TestParseFigmaUrlEdgeCases:
    """Edge case tests for parse_figma_url."""

    def test_url_without_www(self):
        url = "https://figma.com/file/abc123XYZ789012345678/Test"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"

    def test_url_with_http(self):
        url = "http://figma.com/file/abc123XYZ789012345678/Test"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"

    def test_url_with_query_params(self):
        url = "https://figma.com/file/abc123XYZ789012345678/Test?node-id=1-2&type=design"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"
        assert result.node_ids == ["1-2"]

    def test_url_with_fragment(self):
        url = "https://figma.com/file/abc123XYZ789012345678/Test#section1"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"
