"""
Tests for Confluence Content Tools.

Tests cover:
- Single page fetch (happy path, negative path, edge cases)
- Batch page fetch (multiple pages, partial failures)
- Content adapter functionality

Design Reference: CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md - Section 8.3, 8.4
"""

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone

from qm_app.services.confluence_service.tools.models import (
    ConfluenceContentResult,
    ConfluenceTableInfo,
    ConfluenceUrlInfo,
    ConfluenceImageInfo,
    ConfluenceContentChunk,
    ConfluenceBatchContentResult,
)
from qm_app.services.confluence_service.tools.content_adapter import (
    ChunkableConfluenceContent,
)
from qm_app.services.confluence_service.models.extracted_content_models import (
    ExtractedPageContent,
    ExtractedUrl,
    ExtractedTable,
)
from qm_app.services.storage.models import ExtractedImage


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def mock_extracted_content():
    """Create mock ExtractedPageContent."""
    return ExtractedPageContent(
        plain_text="This is the page content. It contains important information.",
        images=[],
        urls=[
            ExtractedUrl(url="https://example.com", text="Example", url_type="external"),
            ExtractedUrl(
                url="https://confluence.example.com/page/123",
                text="Related Page",
                url_type="confluence",
            ),
        ],
        tables=[
            ExtractedTable(
                headers=["Name", "Value"],
                rows=[{"Name": "Item1", "Value": "100"}],
                raw_json='[{"Name":"Item1","Value":"100"}]',
            ),
        ],
        extraction_timestamp=datetime.now(timezone.utc).isoformat(),
    )


@pytest.fixture
def mock_extracted_content_with_images():
    """Create mock ExtractedPageContent with images."""
    return ExtractedPageContent(
        plain_text="This is the page content with images.",
        images=[
            ExtractedImage(
                source_url="https://confluence.example.com/image1.png",
                filename="image1.png",
                alt_text="Diagram 1",
                content_type="image/png",
                base64_data_uri="data:image/png;base64,iVBORw0KGgoAAAANSUhEUg==",
                size_bytes=1024,
            ),
            ExtractedImage(
                source_url="https://confluence.example.com/image2.jpg",
                filename="image2.jpg",
                alt_text="Screenshot",
                content_type="image/jpeg",
                base64_data_uri="data:image/jpeg;base64,/9j/4AAQSkZJRg==",
                size_bytes=2048,
                skip_reason=None,
            ),
            ExtractedImage(
                source_url="https://confluence.example.com/large_image.png",
                filename="large_image.png",
                alt_text="Large image",
                content_type="image/png",
                skip_reason="size_exceeds_limit",
            ),
        ],
        urls=[
            ExtractedUrl(url="https://example.com", text="Example", url_type="external"),
        ],
        tables=[],
        extraction_timestamp=datetime.now(timezone.utc).isoformat(),
    )


@pytest.fixture
def mock_page():
    """Create mock ConfluencePage."""
    page = MagicMock()
    page.id = "123456"
    page.title = "Test Page"
    page.web_ui_url = "https://confluence.example.com/wiki/spaces/TEST/pages/123456"
    page.space_key = "TEST"
    page.body_storage = "<p>Test content</p>"
    # Ensure getattr returns None for _original_url (used in _build_success_result)
    page._original_url = None
    return page


# =============================================================================
# Tests: Models
# =============================================================================


class TestConfluenceModels:
    """Tests for Pydantic output models."""

    def test_confluence_url_info_creation(self):
        """ConfluenceUrlInfo should be created correctly."""
        url_info = ConfluenceUrlInfo(
            url="https://example.com",
            text="Example",
            url_type="external",
        )

        assert url_info.url == "https://example.com"
        assert url_info.text == "Example"
        assert url_info.url_type == "external"

    def test_confluence_table_info_creation(self):
        """ConfluenceTableInfo should be created correctly."""
        table_info = ConfluenceTableInfo(
            headers=["Col1", "Col2"],
            row_count=5,
            raw_json='[{"Col1":"a","Col2":"b"}]',
        )

        assert table_info.headers == ["Col1", "Col2"]
        assert table_info.row_count == 5
        assert table_info.raw_json == '[{"Col1":"a","Col2":"b"}]'

    def test_confluence_content_chunk_creation(self):
        """ConfluenceContentChunk should be created correctly."""
        chunk = ConfluenceContentChunk(
            chunk_index=1,
            total_chunks=3,
            content="Chunk content here",
            token_count=100,
        )

        assert chunk.chunk_index == 1
        assert chunk.total_chunks == 3
        assert chunk.content == "Chunk content here"
        assert chunk.token_count == 100

    def test_confluence_content_result_success(self):
        """ConfluenceContentResult should be created for success."""
        result = ConfluenceContentResult(
            page_id="123",
            page_title="Test",
            plain_text="Content",
            success=True,
        )

        assert result.success is True
        assert result.error_message is None
        assert result.page_id == "123"

    def test_confluence_content_result_error_factory(self):
        """Error factory should create error result."""
        result = ConfluenceContentResult.create_error_result(
            page_id="123",
            error_message="Page not found",
        )

        assert result.success is False
        assert result.error_message == "Page not found"
        assert result.page_id == "123"

    def test_confluence_batch_result_success(self):
        """ConfluenceBatchContentResult should be created correctly."""
        result = ConfluenceBatchContentResult(
            total_requested=3,
            successful=2,
            failed=1,
            results=[],
            success=False,
            error_message="1 pages failed",
        )

        assert result.total_requested == 3
        assert result.successful == 2
        assert result.failed == 1

    def test_confluence_image_info_creation(self):
        """ConfluenceImageInfo should be created correctly."""
        image_info = ConfluenceImageInfo(
            source_url="https://example.com/image.png",
            filename="image.png",
            alt_text="Test image",
            content_type="image/png",
            base64_data_uri="data:image/png;base64,abc123",
            size_bytes=1024,
        )

        assert image_info.source_url == "https://example.com/image.png"
        assert image_info.filename == "image.png"
        assert image_info.alt_text == "Test image"
        assert image_info.content_type == "image/png"
        assert image_info.base64_data_uri == "data:image/png;base64,abc123"
        assert image_info.size_bytes == 1024
        assert image_info.skip_reason is None

    def test_confluence_image_info_with_skip_reason(self):
        """ConfluenceImageInfo should handle skip_reason correctly."""
        image_info = ConfluenceImageInfo(
            source_url="https://example.com/large_image.png",
            filename="large_image.png",
            skip_reason="size_exceeds_limit",
        )

        assert image_info.source_url == "https://example.com/large_image.png"
        assert image_info.skip_reason == "size_exceeds_limit"
        assert image_info.base64_data_uri is None

    def test_confluence_image_info_minimal(self):
        """ConfluenceImageInfo should work with minimal required fields."""
        image_info = ConfluenceImageInfo(
            source_url="https://example.com/image.png",
        )

        assert image_info.source_url == "https://example.com/image.png"
        assert image_info.filename is None
        assert image_info.alt_text is None
        assert image_info.content_type is None
        assert image_info.base64_data_uri is None
        assert image_info.size_bytes is None
        assert image_info.skip_reason is None

    def test_confluence_content_result_with_images(self):
        """ConfluenceContentResult should include image_count metadata."""
        image_info = ConfluenceImageInfo(
            source_url="https://example.com/image.png",
            filename="image.png",
        )
        result = ConfluenceContentResult(
            page_id="123",
            page_title="Test",
            plain_text="Content",
            images=[image_info],
            image_count=1,
            success=True,
        )

        assert result.success is True
        assert len(result.images) == 1
        assert result.images[0].source_url == "https://example.com/image.png"
        assert result.image_count == 1


# =============================================================================
# Tests: Content Adapter
# =============================================================================


class TestContentAdapter:
    """Tests for ChunkableConfluenceContent adapter."""

    def test_get_header(self, mock_extracted_content):
        """get_header should return formatted page header."""
        adapter = ChunkableConfluenceContent(
            page_id="123",
            page_title="Test Page",
            page_url="https://example.com/page/123",
            space_key="TEST",
            extracted=mock_extracted_content,
        )

        header = adapter.get_header()

        assert "Test Page" in header
        assert "123" in header
        assert "TEST" in header
        assert "https://example.com/page/123" in header

    def test_get_sections_with_content(self, mock_extracted_content):
        """get_sections should return content sections."""
        adapter = ChunkableConfluenceContent(
            page_id="123",
            page_title="Test",
            page_url="https://example.com",
            space_key="TEST",
            extracted=mock_extracted_content,
        )

        sections = adapter.get_sections()

        # Should have content, table, and urls sections
        assert len(sections) >= 1

        # Content section should exist
        content_sections = [s for s in sections if s.name == "content"]
        assert len(content_sections) == 1
        assert "important information" in content_sections[0].content

    def test_get_sections_priority_order(self, mock_extracted_content):
        """Sections should have correct priority order."""
        adapter = ChunkableConfluenceContent(
            page_id="123",
            page_title="Test",
            page_url="https://example.com",
            space_key="TEST",
            extracted=mock_extracted_content,
        )

        sections = adapter.get_sections()
        sections_by_name = {s.name: s for s in sections}

        # Content should have highest priority (0)
        if "content" in sections_by_name:
            assert sections_by_name["content"].priority == 0

        # URLs should have lowest priority (2)
        if "urls" in sections_by_name:
            assert sections_by_name["urls"].priority == 2

    def test_get_identifier(self, mock_extracted_content):
        """get_identifier should return page URL."""
        adapter = ChunkableConfluenceContent(
            page_id="123",
            page_title="Test",
            page_url="https://example.com/page/123",
            space_key="TEST",
            extracted=mock_extracted_content,
        )

        identifier = adapter.get_identifier()

        assert identifier == "https://example.com/page/123"

    def test_get_identifier_fallback_to_page_id(self, mock_extracted_content):
        """get_identifier should fallback to page_id if no URL."""
        adapter = ChunkableConfluenceContent(
            page_id="123",
            page_title="Test",
            page_url="",
            space_key="TEST",
            extracted=mock_extracted_content,
        )

        identifier = adapter.get_identifier()

        assert identifier == "123"

    def test_tables_not_splittable(self, mock_extracted_content):
        """Table sections should not be splittable."""
        adapter = ChunkableConfluenceContent(
            page_id="123",
            page_title="Test",
            page_url="",
            space_key="TEST",
            extracted=mock_extracted_content,
        )

        sections = adapter.get_sections()
        table_sections = [s for s in sections if s.name.startswith("table:")]

        for table_section in table_sections:
            assert table_section.splittable is False


# =============================================================================
# Tests: Tool Functions (with mocking)
# =============================================================================


class TestFetchConfluenceContentTool:
    """Tests for fetch_confluence_content_tool."""

    @pytest.mark.asyncio
    async def test_fetch_empty_identifier_returns_error(self):
        """Empty identifier should return error result."""
        # Mock the function_tool decorator behavior
        with patch(
            "qm_app.services.confluence_service.tools.fetch_content_tool._extract_page_id"
        ) as mock_extract:
            mock_extract.return_value = ""

            # Direct call to the underlying function
            from qm_app.services.confluence_service.tools.fetch_content_tool import (
                _fetch_single_page,
            )

            result = await _fetch_single_page("")

            assert result.success is False
            assert "empty" in result.error_message.lower() or "invalid" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_fetch_page_not_found(self):
        """Non-existent page should return error result."""
        from qm_app.services.confluence_service.tools.fetch_content_tool import (
            _fetch_single_page,
        )

        with patch(
            "qm_app.services.confluence_service.tools.fetch_content_tool._fetch_content_with_resilience"
        ) as mock_fetch:
            mock_fetch.return_value = (None, None)

            result = await _fetch_single_page("nonexistent123")

            assert result.success is False
            assert "not found" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_fetch_success(self, mock_page, mock_extracted_content):
        """Successful fetch should return content result."""
        from qm_app.services.confluence_service.tools.fetch_content_tool import (
            _fetch_single_page,
        )

        with patch(
            "qm_app.services.confluence_service.tools.fetch_content_tool._fetch_content_with_resilience"
        ) as mock_fetch:
            mock_fetch.return_value = (mock_page, mock_extracted_content)

            result = await _fetch_single_page("123456")

            assert result.success is True
            assert result.page_id == "123456"
            assert result.page_title == "Test Page"
            assert len(result.tables) == 1
            assert len(result.urls) == 2

    @pytest.mark.asyncio
    async def test_fetch_with_url_identifier(self):
        """URL identifier should be parsed correctly."""
        from qm_app.services.confluence_service.tools.fetch_content_tool import (
            _extract_page_id,
        )

        with patch(
            "qm_app.services.confluence_service.tools.fetch_content_tool.validate_confluence_url"
        ) as mock_validate:
            with patch(
                "qm_app.services.confluence_service.tools.fetch_content_tool.extract_page_id_from_url"
            ) as mock_extract:
                mock_validate.return_value = True
                mock_extract.return_value = "123456"

                page_id = _extract_page_id(
                    "https://confluence.example.com/wiki/spaces/TEST/pages/123456"
                )

                assert page_id == "123456"

    @pytest.mark.asyncio
    async def test_fetch_success_with_images(self, mock_page, mock_extracted_content_with_images):
        """Successful fetch should include images in result."""
        from qm_app.services.confluence_service.tools.fetch_content_tool import (
            _fetch_single_page,
        )

        with patch(
            "qm_app.services.confluence_service.tools.fetch_content_tool._fetch_content_with_resilience"
        ) as mock_fetch:
            mock_fetch.return_value = (mock_page, mock_extracted_content_with_images)

            result = await _fetch_single_page("123456")

            assert result.success is True
            assert result.page_id == "123456"
            assert len(result.images) == 3
            assert result.image_count == 3

            # Verify first image (successful)
            assert result.images[0].source_url == "https://confluence.example.com/image1.png"
            assert result.images[0].filename == "image1.png"
            assert result.images[0].alt_text == "Diagram 1"
            assert result.images[0].content_type == "image/png"
            assert result.images[0].base64_data_uri is not None
            assert result.images[0].size_bytes == 1024
            assert result.images[0].skip_reason is None

            # Verify skipped image
            assert result.images[2].skip_reason == "size_exceeds_limit"
            assert result.images[2].base64_data_uri is None


class TestFetchConfluenceContentsBatchTool:
    """Tests for fetch_confluence_contents_batch_tool."""

    @pytest.mark.asyncio
    async def test_batch_empty_list(self):
        """Empty list should return empty result."""
        # Test empty batch result directly
        result = ConfluenceBatchContentResult(
            total_requested=0,
            successful=0,
            failed=0,
            results=[],
            success=True,
        )

        assert result.total_requested == 0
        assert result.successful == 0
        assert result.failed == 0
        assert len(result.results) == 0

    @pytest.mark.asyncio
    async def test_batch_max_limit(self):
        """Test that batch result handles multiple pages correctly."""
        # Test the batch result model directly
        results = [
            ConfluenceContentResult(page_id=f"page{i}", success=True)
            for i in range(20)
        ]

        batch_result = ConfluenceBatchContentResult(
            total_requested=20,
            successful=20,
            failed=0,
            results=results,
            success=True,
        )

        assert batch_result.total_requested == 20
        assert batch_result.successful == 20
        assert len(batch_result.results) == 20

    @pytest.mark.asyncio
    async def test_batch_partial_failure(self, mock_page, mock_extracted_content):
        """Partial failure should be reported correctly."""
        # Test batch result with mixed success/failure
        results = [
            ConfluenceContentResult(page_id="page1", success=True),
            ConfluenceContentResult.create_error_result(
                page_id="page2",
                error_message="Failed",
            ),
            ConfluenceContentResult(page_id="page3", success=True),
        ]

        batch_result = ConfluenceBatchContentResult(
            total_requested=3,
            successful=2,
            failed=1,
            results=results,
            success=False,
            error_message="1 pages failed",
        )

        assert batch_result.total_requested == 3
        assert batch_result.successful == 2
        assert batch_result.failed == 1
        assert batch_result.success is False
        assert "1 pages failed" in batch_result.error_message


# =============================================================================
# Tests: Edge Cases
# =============================================================================


class TestEdgeCases:
    """Tests for edge cases."""

    def test_whitespace_page_id(self):
        """Whitespace should be trimmed."""
        from qm_app.services.confluence_service.tools.fetch_content_tool import (
            _extract_page_id,
        )

        page_id = _extract_page_id("  123  ")

        assert page_id == "123"

    def test_empty_page_content(self):
        """Empty extracted content should work."""
        empty_content = ExtractedPageContent(
            plain_text="",
            images=[],
            urls=[],
            tables=[],
            extraction_timestamp="",
        )

        adapter = ChunkableConfluenceContent(
            page_id="123",
            page_title="Empty",
            page_url="",
            space_key="TEST",
            extracted=empty_content,
        )

        sections = adapter.get_sections()

        # Should have no sections for empty content
        assert len(sections) == 0

    def test_unicode_content(self):
        """Unicode content should work."""
        unicode_content = ExtractedPageContent(
            plain_text="Hello 世界 🌍 Привет",
            images=[],
            urls=[],
            tables=[],
            extraction_timestamp="",
        )

        adapter = ChunkableConfluenceContent(
            page_id="123",
            page_title="Unicode Test",
            page_url="",
            space_key="TEST",
            extracted=unicode_content,
        )

        sections = adapter.get_sections()

        assert len(sections) == 1
        assert "世界" in sections[0].content
        assert "🌍" in sections[0].content
