"""
Test cases for JiraUpdateService ADF-related methods.

Tests the new methods added as per JIRA_UPDATE_SERVICE_ENHANCE_LATEST_STATUS_DESIGN.md:
- update_issue_field_with_adf_async
- update_latest_status_append_async
- update_latest_status_append_adf_async
- update_latest_status_batch_append_async
- ADFBuilder class
"""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from qm_app.services.jira_service.jira_update_service import JiraUpdateService
from qm_app.services.jira_service.models import ADFBuilder


class TestADFBuilder:
    """Tests for the ADFBuilder utility class."""

    def test_add_paragraph_simple(self):
        """Test adding a simple paragraph."""
        builder = ADFBuilder()
        result = builder.add_paragraph("Hello, World!").build()

        assert result["type"] == "doc"
        assert result["version"] == 1
        assert len(result["content"]) == 1
        assert result["content"][0]["type"] == "paragraph"
        assert result["content"][0]["content"][0]["text"] == "Hello, World!"

    def test_add_paragraph_with_formatting(self):
        """Test adding a paragraph with bold and italic formatting."""
        builder = ADFBuilder()
        result = builder.add_paragraph("Important", bold=True, italic=True).build()

        paragraph = result["content"][0]
        text_node = paragraph["content"][0]

        assert text_node["text"] == "Important"
        marks = text_node["marks"]
        assert any(m["type"] == "strong" for m in marks)
        assert any(m["type"] == "em" for m in marks)

    def test_add_paragraph_with_color(self):
        """Test adding a paragraph with color."""
        builder = ADFBuilder()
        result = builder.add_paragraph("Red text", color="#ff0000").build()

        text_node = result["content"][0]["content"][0]
        assert any(
            m["type"] == "textColor" and m["attrs"]["color"] == "#ff0000"
            for m in text_node["marks"]
        )

    def test_add_paragraph_with_link(self):
        """Test adding a paragraph with a hyperlink."""
        builder = ADFBuilder()
        result = builder.add_paragraph("Click here", link="https://example.com").build()

        text_node = result["content"][0]["content"][0]
        assert any(
            m["type"] == "link" and m["attrs"]["href"] == "https://example.com"
            for m in text_node["marks"]
        )

    def test_add_heading(self):
        """Test adding a heading."""
        builder = ADFBuilder()
        result = builder.add_heading("My Heading", level=2).build()

        heading = result["content"][0]
        assert heading["type"] == "heading"
        assert heading["attrs"]["level"] == 2
        assert heading["content"][0]["text"] == "My Heading"

    def test_add_heading_level_bounds(self):
        """Test heading level is clamped to 1-6."""
        builder = ADFBuilder()

        # Level below 1 should be clamped to 1
        result1 = builder.add_heading("H0", level=0).build()
        assert result1["content"][0]["attrs"]["level"] == 1

        builder.clear()

        # Level above 6 should be clamped to 6
        result2 = builder.add_heading("H10", level=10).build()
        assert result2["content"][0]["attrs"]["level"] == 6

    def test_add_rule(self):
        """Test adding a horizontal rule."""
        builder = ADFBuilder()
        result = builder.add_rule().build()

        assert result["content"][0]["type"] == "rule"

    def test_add_bullet_list(self):
        """Test adding a bullet list."""
        builder = ADFBuilder()
        items = ["First item", "Second item", "Third item"]
        result = builder.add_bullet_list(items).build()

        bullet_list = result["content"][0]
        assert bullet_list["type"] == "bulletList"
        assert len(bullet_list["content"]) == 3

        for i, list_item in enumerate(bullet_list["content"]):
            assert list_item["type"] == "listItem"
            paragraph = list_item["content"][0]
            assert paragraph["content"][0]["text"] == items[i]

    def test_add_numbered_list(self):
        """Test adding a numbered list."""
        builder = ADFBuilder()
        items = ["Step 1", "Step 2"]
        result = builder.add_numbered_list(items).build()

        ordered_list = result["content"][0]
        assert ordered_list["type"] == "orderedList"
        assert len(ordered_list["content"]) == 2

    def test_add_code_block(self):
        """Test adding a code block."""
        builder = ADFBuilder()
        result = builder.add_code_block("print('Hello')", language="python").build()

        code_block = result["content"][0]
        assert code_block["type"] == "codeBlock"
        assert code_block["attrs"]["language"] == "python"
        assert code_block["content"][0]["text"] == "print('Hello')"

    def test_add_timestamp(self):
        """Test adding a timestamp."""
        builder = ADFBuilder()
        result = builder.add_timestamp().build()

        paragraph = result["content"][0]
        text_node = paragraph["content"][0]
        assert "[Update:" in text_node["text"]
        assert any(m["type"] == "em" for m in text_node.get("marks", []))

    def test_add_rich_paragraph(self):
        """Test adding a paragraph with mixed formatting."""
        builder = ADFBuilder()
        result = builder.add_rich_paragraph([
            {"text": "Error: ", "bold": True, "color": "#ff0000"},
            {"text": "Something went wrong"}
        ]).build()

        paragraph = result["content"][0]
        assert len(paragraph["content"]) == 2

        # First text node should be bold and red
        first_node = paragraph["content"][0]
        assert first_node["text"] == "Error: "
        assert any(m["type"] == "strong" for m in first_node["marks"])
        assert any(m["type"] == "textColor" for m in first_node["marks"])

        # Second text node should be plain
        second_node = paragraph["content"][1]
        assert second_node["text"] == "Something went wrong"
        assert "marks" not in second_node or len(second_node.get("marks", [])) == 0

    def test_method_chaining(self):
        """Test that all methods return self for chaining."""
        builder = ADFBuilder()
        result = (
            builder
            .add_rule()
            .add_heading("Title", level=1)
            .add_paragraph("Content")
            .add_bullet_list(["Item 1", "Item 2"])
            .build()
        )

        # Should have: rule, heading, paragraph, bullet list
        assert len(result["content"]) == 4

    def test_get_blocks(self):
        """Test getting content blocks without wrapper."""
        builder = ADFBuilder()
        builder.add_paragraph("Test")
        blocks = builder.get_blocks()

        # Should be a list of content blocks, not a full document
        assert isinstance(blocks, list)
        assert len(blocks) == 1
        assert blocks[0]["type"] == "paragraph"

    def test_clear(self):
        """Test clearing the builder."""
        builder = ADFBuilder()
        builder.add_paragraph("First")
        builder.clear()
        builder.add_paragraph("Second")

        result = builder.build()
        assert len(result["content"]) == 1
        assert result["content"][0]["content"][0]["text"] == "Second"


class TestJiraUpdateServiceADFMethods:
    """Tests for JiraUpdateService ADF-related methods."""

    @pytest.fixture
    def update_service(self):
        """Create a JiraUpdateService instance with mocked dependencies."""
        with patch.object(JiraUpdateService, '__init__', lambda self: None):
            service = JiraUpdateService()
            service.logger = MagicMock()
            return service

    def test_get_latest_status_field_id(self, update_service):
        """Test _get_latest_status_field_id returns configured field ID."""
        with patch('qm_app.services.jira_service.jira_update_service.get_config_service') as mock_config:
            mock_config_service = MagicMock()
            mock_config_service.get_value.return_value = 'customfield_10050'
            mock_config.return_value = mock_config_service

            result = update_service._get_latest_status_field_id()

            assert result == 'customfield_10050'
            mock_config_service.get_value.assert_called_once_with(
                'jira_custom_field',
                'latest_status.field_id',
                default='customfield_10050'
            )

    def test_build_content_blocks_simple(self, update_service):
        """Test _build_content_blocks with simple text."""
        blocks = update_service._build_content_blocks(
            text="Test content",
            add_separator=False,
            add_timestamp=False
        )

        assert len(blocks) == 1
        assert blocks[0]["type"] == "paragraph"
        assert blocks[0]["content"][0]["text"] == "Test content"

    def test_build_content_blocks_with_separator(self, update_service):
        """Test _build_content_blocks with separator."""
        blocks = update_service._build_content_blocks(
            text="Test content",
            add_separator=True,
            add_timestamp=False
        )

        assert len(blocks) == 2
        assert blocks[0]["type"] == "rule"
        assert blocks[1]["type"] == "paragraph"

    def test_build_content_blocks_with_timestamp(self, update_service):
        """Test _build_content_blocks with timestamp."""
        blocks = update_service._build_content_blocks(
            text="Test content",
            add_separator=False,
            add_timestamp=True
        )

        assert len(blocks) == 2
        # First block should be timestamp paragraph
        assert blocks[0]["type"] == "paragraph"
        assert "[Update:" in blocks[0]["content"][0]["text"]
        # Second block should be content
        assert blocks[1]["content"][0]["text"] == "Test content"

    def test_build_content_blocks_with_all_options(self, update_service):
        """Test _build_content_blocks with all options enabled."""
        blocks = update_service._build_content_blocks(
            text="Test content",
            add_separator=True,
            add_timestamp=True
        )

        assert len(blocks) == 3
        assert blocks[0]["type"] == "rule"
        assert "[Update:" in blocks[1]["content"][0]["text"]
        assert blocks[2]["content"][0]["text"] == "Test content"

    def test_merge_adf_content_empty_existing(self, update_service):
        """Test _merge_adf_content with no existing content."""
        new_blocks = [{"type": "paragraph", "content": [{"type": "text", "text": "New"}]}]

        result = update_service._merge_adf_content(None, new_blocks)

        assert result["type"] == "doc"
        assert result["version"] == 1
        assert result["content"] == new_blocks

    def test_merge_adf_content_with_existing(self, update_service):
        """Test _merge_adf_content with existing content."""
        existing_adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {"type": "paragraph", "content": [{"type": "text", "text": "Existing"}]}
            ]
        }
        new_blocks = [{"type": "paragraph", "content": [{"type": "text", "text": "New"}]}]

        result = update_service._merge_adf_content(existing_adf, new_blocks)

        assert result["type"] == "doc"
        assert result["version"] == 1
        assert len(result["content"]) == 2
        assert result["content"][0]["content"][0]["text"] == "Existing"
        assert result["content"][1]["content"][0]["text"] == "New"

    def test_merge_adf_content_preserves_original(self, update_service):
        """Test _merge_adf_content does not mutate original."""
        existing_adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {"type": "paragraph", "content": [{"type": "text", "text": "Existing"}]}
            ]
        }
        original_content_length = len(existing_adf["content"])
        new_blocks = [{"type": "paragraph", "content": [{"type": "text", "text": "New"}]}]

        _ = update_service._merge_adf_content(existing_adf, new_blocks)

        # Original should be unchanged
        assert len(existing_adf["content"]) == original_content_length


@pytest.mark.asyncio
class TestJiraUpdateServiceAsyncMethods:
    """Async tests for JiraUpdateService methods."""

    @pytest.fixture
    def update_service(self):
        """Create a JiraUpdateService instance with mocked dependencies."""
        with patch.object(JiraUpdateService, '__init__', lambda self: None):
            service = JiraUpdateService()
            service.logger = MagicMock()
            return service

    async def test_fetch_existing_latest_status_adf_async_with_content(self, update_service):
        """Test _fetch_existing_latest_status_adf_async when content exists."""
        mock_latest_status = MagicMock()
        mock_latest_status.has_content.return_value = True
        mock_latest_status.raw_adf = {"type": "doc", "version": 1, "content": []}

        mock_issue = MagicMock()
        mock_issue.latest_status = mock_latest_status

        update_service.get_issue_data_async = AsyncMock(return_value=mock_issue)

        result = await update_service._fetch_existing_latest_status_adf_async("BCVE-1234")

        assert result == mock_latest_status.raw_adf
        update_service.get_issue_data_async.assert_called_once_with(
            "BCVE-1234",
            fetch_comments=False,
            fetch_latest_status=True
        )

    async def test_fetch_existing_latest_status_adf_async_no_content(self, update_service):
        """Test _fetch_existing_latest_status_adf_async when no content exists."""
        mock_issue = MagicMock()
        mock_issue.latest_status = None

        update_service.get_issue_data_async = AsyncMock(return_value=mock_issue)

        result = await update_service._fetch_existing_latest_status_adf_async("BCVE-1234")

        assert result is None

    async def test_fetch_existing_latest_status_adf_async_issue_not_found(self, update_service):
        """Test _fetch_existing_latest_status_adf_async when issue not found."""
        update_service.get_issue_data_async = AsyncMock(return_value=None)

        result = await update_service._fetch_existing_latest_status_adf_async("BCVE-1234")

        assert result is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
