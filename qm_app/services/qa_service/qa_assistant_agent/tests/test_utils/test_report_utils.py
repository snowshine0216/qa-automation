"""Tests for report utility functions."""

from datetime import datetime
from qm_app.services.qa_service.qa_assistant_agent.utils.report_utils import (
    generate_output_filename,
    extract_text_content,
)


class TestGenerateOutputFilename:
    """Test suite for generate_output_filename function."""

    def test_basic_filename_generation(self):
        """Test basic filename with prefix and timestamp."""
        timestamp = datetime(2025, 12, 10, 14, 30, 0)
        filename = generate_output_filename("rca_report", timestamp)

        assert filename == "rca_report_20251210_143000.md"

    def test_different_prefix(self):
        """Test with different prefix."""
        timestamp = datetime(2025, 12, 10, 9, 5, 30)
        filename = generate_output_filename("qa_assistant_analysis", timestamp)

        assert filename == "qa_assistant_analysis_20251210_090530.md"

    def test_midnight_timestamp(self):
        """Test with midnight timestamp."""
        timestamp = datetime(2025, 12, 10, 0, 0, 0)
        filename = generate_output_filename("test", timestamp)

        assert filename == "test_20251210_000000.md"

    def test_end_of_day_timestamp(self):
        """Test with end of day timestamp."""
        timestamp = datetime(2025, 12, 31, 23, 59, 59)
        filename = generate_output_filename("report", timestamp)

        assert filename == "report_20251231_235959.md"


class TestExtractTextContent:
    """Test suite for extract_text_content function (MCP parsing helper)."""

    def test_extract_from_mcp_result_with_content(self):
        """Test extraction from MCP result with content attribute."""
        class MockContentItem:
            def __init__(self, text):
                self.text = text

        class MockMCPResult:
            def __init__(self, text):
                self.content = [MockContentItem(text)]

        result = MockMCPResult("Sample RCA content")
        extracted = extract_text_content(result)

        assert extracted == "Sample RCA content"

    def test_extract_from_mcp_result_multiple_items(self):
        """Test extraction returns first text item."""
        class MockContentItem:
            def __init__(self, text):
                self.text = text

        class MockMCPResult:
            def __init__(self):
                self.content = [
                    MockContentItem("First item"),
                    MockContentItem("Second item"),
                ]

        result = MockMCPResult()
        extracted = extract_text_content(result)

        # Should return first item
        assert extracted == "First item"

    def test_extract_from_none(self):
        """Test extraction from None returns None."""
        extracted = extract_text_content(None)
        assert extracted is None

    def test_extract_from_object_without_content(self):
        """Test fallback to string conversion."""
        class SimpleObject:
            def __str__(self):
                return "Fallback string"

        result = SimpleObject()
        extracted = extract_text_content(result)

        assert extracted == "Fallback string"

    def test_extract_from_string_directly(self):
        """Test with plain string (fallback behavior)."""
        result = "Direct string"
        extracted = extract_text_content(result)

        assert extracted == "Direct string"

    def test_extract_from_content_with_no_text_attr(self):
        """Test when content items lack text attribute."""
        class MockContentItemNoText:
            pass

        class MockMCPResult:
            def __init__(self):
                self.content = [MockContentItemNoText()]

        result = MockMCPResult()
        extracted = extract_text_content(result)

        # Should fallback to string conversion
        assert isinstance(extracted, str)
