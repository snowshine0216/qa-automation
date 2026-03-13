"""
Test Cases for get_page_by_id_async Refactor

Tests for the enriched page retrieval with optional content extraction.

Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 6

Test Categories:
    - HP-xx: Happy Path tests
    - CF-xx: Configuration tests
    - NE-xx: Negative Path tests
    - EC-xx: Edge Case tests
    - MD-xx: Model tests

Usage:
    pytest qm_app/services/confluence_service/tests/test_get_page_by_id_refactor.py -v

    # Run specific category
    pytest qm_app/services/confluence_service/tests/test_get_page_by_id_refactor.py \
        -k "TestWithContentExtraction" -v
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch

from qm_app.services.confluence_service.confluence_service import ConfluenceService
from qm_app.services.confluence_service.models.confluence_page_model import ConfluencePage
# ExtractedImage is now in storage service
from qm_app.services.storage.models import ExtractedImage
from qm_app.services.confluence_service.models.extracted_content_models import (
    ExtractedPageContent,
    ExtractedUrl,
    ExtractedTable,
    ContentExtractionRequest,
    ContentExtractionOptions,
)


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def sample_page():
    """Sample ConfluencePage for testing."""
    return ConfluencePage(
        id="123456",
        type="page",
        status="current",
        title="Test Page",
        space_key="TEST",
        body_storage="<p>Hello World</p>",
    )


@pytest.fixture
def sample_extracted_content():
    """Sample ExtractedPageContent for testing."""
    return ExtractedPageContent(
        plain_text="Hello World",
        images=[
            ExtractedImage(
                source_url="https://example.com/img.png",
                filename="img.png",
                alt_text="Test Image",
            ),
        ],
        urls=[
            ExtractedUrl(
                url="https://example.com",
                text="Example",
                url_type="external",
            ),
        ],
        tables=[
            ExtractedTable(
                headers=["Col1", "Col2"],
                rows=[{"Col1": "A", "Col2": "B"}],
                raw_json='{"headers":["Col1","Col2"],"rows":[{"Col1":"A","Col2":"B"}]}',
            ),
        ],
        extraction_timestamp="2026-01-23T08:00:00Z",
    )


@pytest.fixture
def mock_api_response():
    """Mock Confluence API response."""
    return {
        'id': '123456',
        'type': 'page',
        'status': 'current',
        'title': 'Test Page',
        'space': {'key': 'TEST', 'name': 'Test Space'},
        'body': {'storage': {'value': '<p>Hello World</p>'}},
        'version': {'number': 1},
    }


@pytest.fixture
def mock_confluence_service():
    """
    Create a mocked ConfluenceService for testing.

    Important: ConfluenceService uses singleton pattern, so we need to
    reset the singleton state before each test to ensure proper isolation.
    """
    # Reset singleton state before creating the service
    if ConfluenceService in ConfluenceService._instances:
        del ConfluenceService._instances[ConfluenceService]
    if ConfluenceService in ConfluenceService._locks:
        del ConfluenceService._locks[ConfluenceService]
    if ConfluenceService in ConfluenceService._initialized_flags:
        del ConfluenceService._initialized_flags[ConfluenceService]

    with patch.object(ConfluenceService, '__init__', lambda self: None):
        service = ConfluenceService()
        service._confluence = Mock()
        service._confluence.url = "https://confluence.example.com"
        service._operation_count = 0
        service.cache_service = Mock()
        service.cache_service.get_page = Mock(return_value=None)
        service.cache_service.set_page = Mock()

        # Mock image storage service with async methods
        # store_images_batch should return the images unchanged (passthrough)
        async def passthrough_images(images, *args, **kwargs):
            return images
        service._image_storage_service = AsyncMock()
        service._image_storage_service.store_images_batch = AsyncMock(side_effect=passthrough_images)

        yield service

    # Clean up after test
    if ConfluenceService in ConfluenceService._instances:
        del ConfluenceService._instances[ConfluenceService]
    if ConfluenceService in ConfluenceService._locks:
        del ConfluenceService._locks[ConfluenceService]
    if ConfluenceService in ConfluenceService._initialized_flags:
        del ConfluenceService._initialized_flags[ConfluenceService]


# =============================================================================
# HP-01: Happy Path - Backward Compatibility
# =============================================================================

class TestBackwardCompatibility:
    """Tests for backward compatibility without extract_content."""

    @pytest.mark.asyncio
    async def test_hp01_get_page_without_extract_content(
        self, mock_confluence_service, mock_api_response
    ):
        """HP-01: get_page_by_id with extract_content=False returns page without extraction."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)

        page = await mock_confluence_service.get_page_by_id_async(
            "123456",
            extract_content=False,  # Explicitly disable extraction
        )

        assert page is not None
        assert page.id == "123456"
        assert page.title == "Test Page"
        assert page.extracted_content is None  # Not extracted
        assert page.has_extracted_content is False

    @pytest.mark.asyncio
    async def test_backward_compat_with_expand(
        self, mock_confluence_service, mock_api_response
    ):
        """Backward compatibility: expand parameter still works."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)

        page = await mock_confluence_service.get_page_by_id_async(
            "123456",
            expand=["body.storage", "version"],
            extract_content=False,  # Explicitly disable extraction
        )

        assert page is not None
        mock_confluence_service._confluence.get_page_by_id.assert_called_once()
        call_args = mock_confluence_service._confluence.get_page_by_id.call_args
        assert "body.storage,version" in call_args[1]['expand']

    @pytest.mark.asyncio
    async def test_backward_compat_with_cache_false(
        self, mock_confluence_service, mock_api_response
    ):
        """Backward compatibility: use_cache=False still works."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)

        page = await mock_confluence_service.get_page_by_id_async(
            "123456",
            use_cache=False,
        )

        assert page is not None
        # Cache should not be checked
        mock_confluence_service.cache_service.get_page.assert_not_called()


# =============================================================================
# HP-02: Happy Path - With Content Extraction
# =============================================================================

class TestWithContentExtraction:
    """Tests for get_page_by_id with extract_content=True."""

    @pytest.mark.asyncio
    async def test_hp02_get_page_with_extract_content(
        self, mock_confluence_service, mock_api_response, sample_extracted_content
    ):
        """HP-02: get_page_by_id with extract_content=True returns enriched page."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)

        # Mock extract_content_async
        mock_confluence_service.extract_content_async = AsyncMock(
            return_value=sample_extracted_content
        )

        page = await mock_confluence_service.get_page_by_id_async(
            "123456",
            extract_content=True
        )

        assert page is not None
        assert page.id == "123456"
        assert page.extracted_content is not None
        assert page.has_extracted_content is True
        assert page.extracted_content.plain_text == "Hello World"
        assert len(page.extracted_content.images) == 1
        assert len(page.extracted_content.urls) == 1
        assert len(page.extracted_content.tables) == 1

        # Verify extract_content_async was called
        mock_confluence_service.extract_content_async.assert_called_once()

        # Verify page was passed to avoid redundant API call
        call_args = mock_confluence_service.extract_content_async.call_args
        assert 'page' in call_args.kwargs
        assert call_args.kwargs['page'].id == "123456"

    @pytest.mark.asyncio
    async def test_hp03_get_page_with_custom_extraction_options(
        self, mock_confluence_service, mock_api_response, sample_extracted_content
    ):
        """HP-03: get_page_by_id with custom extraction_options."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)
        mock_confluence_service.extract_content_async = AsyncMock(
            return_value=sample_extracted_content
        )

        custom_options = ContentExtractionOptions(
            extract_plain_text=True,
            extract_images=False,  # Skip images
            extract_urls=False,    # Skip URLs
            extract_tables=True,
        )

        page = await mock_confluence_service.get_page_by_id_async(
            "123456",
            extract_content=True,
            extraction_options=custom_options,
        )

        assert page is not None
        assert page.has_extracted_content is True

        # Verify extraction request matches options
        call_args = mock_confluence_service.extract_content_async.call_args
        request = call_args[0][0]
        assert request.extract_images is False
        assert request.extract_urls is False


# =============================================================================
# HP-04: Convenience Accessors
# =============================================================================

class TestConvenienceAccessors:
    """Tests for convenience accessors on ConfluencePage."""

    def test_hp04_plain_text_accessor_with_extraction(
        self, sample_page, sample_extracted_content
    ):
        """HP-04: plain_text accessor returns extracted plain text."""
        enriched_page = sample_page.with_extracted_content(sample_extracted_content)

        assert enriched_page.plain_text == "Hello World"

    def test_plain_text_accessor_without_extraction(self, sample_page):
        """plain_text accessor returns None without extraction."""
        assert sample_page.plain_text is None


# =============================================================================
# CF-01, CF-02: Configuration Tests
# =============================================================================

class TestConfigurationBehavior:
    """Tests for configuration-related behavior."""

    @pytest.mark.asyncio
    async def test_cf01_extraction_options_override_defaults(
        self, mock_confluence_service, mock_api_response, sample_extracted_content
    ):
        """CF-01: extraction_options overrides default config."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)
        mock_confluence_service.extract_content_async = AsyncMock(
            return_value=sample_extracted_content
        )

        # Override defaults
        options = ContentExtractionOptions(
            extract_plain_text=False,
            extract_images=True,
            extract_urls=True,
            extract_tables=False,
        )

        await mock_confluence_service.get_page_by_id_async(
            "123456",
            extract_content=True,
            extraction_options=options,
        )

        call_args = mock_confluence_service.extract_content_async.call_args
        request = call_args[0][0]
        assert request.extract_plain_text is False
        assert request.extract_tables is False

    @pytest.mark.asyncio
    async def test_cf02_extract_content_false_ignores_options(
        self, mock_confluence_service, mock_api_response
    ):
        """CF-02: extract_content=False ignores extraction_options."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)
        mock_confluence_service.extract_content_async = AsyncMock()

        options = ContentExtractionOptions(extract_plain_text=True)

        page = await mock_confluence_service.get_page_by_id_async(
            "123456",
            extract_content=False,  # Extraction disabled
            extraction_options=options,
        )

        assert page is not None
        assert page.extracted_content is None
        # extract_content_async should NOT be called
        mock_confluence_service.extract_content_async.assert_not_called()


# =============================================================================
# NE-01 to NE-03: Negative Path Tests
# =============================================================================

class TestNegativePath:
    """Negative path tests for error handling."""

    @pytest.mark.asyncio
    async def test_ne01_page_not_found_with_extract_content(
        self, mock_confluence_service
    ):
        """NE-01: Page not found with extract_content=True returns None."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=None)

        page = await mock_confluence_service.get_page_by_id_async(
            "nonexistent",
            extract_content=True
        )

        assert page is None

    @pytest.mark.asyncio
    async def test_ne02_extraction_failure_returns_page_without_content(
        self, mock_confluence_service, mock_api_response
    ):
        """NE-02: Extraction failure returns page without extracted_content."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)

        # Mock extraction to raise exception
        mock_confluence_service.extract_content_async = AsyncMock(
            side_effect=Exception("Extraction failed")
        )

        page = await mock_confluence_service.get_page_by_id_async(
            "123456",
            extract_content=True
        )

        # Page should still be returned, but without extracted_content (graceful degradation)
        assert page is not None
        assert page.id == "123456"
        assert page.extracted_content is None

    @pytest.mark.asyncio
    async def test_ne03_empty_page_id_handles_gracefully(
        self, mock_confluence_service
    ):
        """NE-03: Empty page_id with extract_content=True handles gracefully."""
        mock_confluence_service._confluence.get_page_by_id = Mock(
            side_effect=Exception("Invalid page ID")
        )

        page = await mock_confluence_service.get_page_by_id_async(
            "",
            extract_content=True
        )

        assert page is None


# =============================================================================
# EC-01 to EC-03: Edge Cases
# =============================================================================

class TestEdgeCases:
    """Edge case tests."""

    @pytest.mark.asyncio
    async def test_ec01_page_with_empty_body_still_extracts(
        self, mock_confluence_service
    ):
        """EC-01: Page with empty body_storage still extracts (empty results)."""
        # Page with no body content
        api_response = {
            'id': '123456',
            'type': 'page',
            'status': 'current',
            'title': 'Empty Page',
            'space': {'key': 'TEST'},
            'body': {'storage': {'value': ''}},
        }
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=api_response)

        # Mock extract_content_async to return empty extraction results
        empty_extracted = ExtractedPageContent(
            plain_text="",
            images=[],
            urls=[],
            tables=[],
            extraction_timestamp="2026-01-23T08:00:00Z",
        )
        mock_confluence_service.extract_content_async = AsyncMock(return_value=empty_extracted)

        page = await mock_confluence_service.get_page_by_id_async(
            "123456",
            extract_content=True
        )

        assert page is not None
        # Extraction should still complete, just with empty results
        assert page.extracted_content is not None
        assert page.extracted_content.plain_text == ""
        assert len(page.extracted_content.images) == 0

    @pytest.mark.asyncio
    async def test_ec02_cached_page_with_extract_content_still_extracts(
        self, mock_confluence_service, sample_page, sample_extracted_content
    ):
        """EC-02: Cached page + extract_content=True still performs extraction."""
        # Pre-populate cache
        mock_confluence_service.cache_service.get_page = Mock(return_value=sample_page)

        # Mock extraction
        mock_confluence_service.extract_content_async = AsyncMock(
            return_value=sample_extracted_content
        )

        page = await mock_confluence_service.get_page_by_id_async(
            "123456",
            extract_content=True,
            use_cache=True,
        )

        # Should return enriched page despite cache hit
        assert page is not None
        assert page.has_extracted_content is True

        # Extraction should have been called
        mock_confluence_service.extract_content_async.assert_called_once()

    def test_ec03_with_extracted_content_returns_new_immutable_instance(
        self, sample_page, sample_extracted_content
    ):
        """EC-03: with_extracted_content returns new immutable instance."""
        enriched_page = sample_page.with_extracted_content(sample_extracted_content)

        # Should be different object
        assert enriched_page is not sample_page

        # Original should be unchanged
        assert sample_page.extracted_content is None

        # New page should have extracted content
        assert enriched_page.extracted_content is sample_extracted_content


# =============================================================================
# MD-01 to MD-05: Model Tests
# =============================================================================

class TestConfluencePageModel:
    """Tests for ConfluencePage model enhancements."""

    def test_md01_with_extracted_content_returns_new_instance(
        self, sample_page, sample_extracted_content
    ):
        """MD-01: with_extracted_content returns new instance (immutability)."""
        enriched_page = sample_page.with_extracted_content(sample_extracted_content)

        # Should be different object
        assert enriched_page is not sample_page

        # Original should be unchanged
        assert sample_page.extracted_content is None

        # New page should have extracted content
        assert enriched_page.extracted_content is sample_extracted_content

    def test_md02_has_extracted_content_property(
        self, sample_page, sample_extracted_content
    ):
        """MD-02: has_extracted_content property works correctly."""
        assert sample_page.has_extracted_content is False

        enriched_page = sample_page.with_extracted_content(sample_extracted_content)
        assert enriched_page.has_extracted_content is True

    def test_md03_plain_text_accessor(
        self, sample_page, sample_extracted_content
    ):
        """MD-03: plain_text convenience accessor works correctly."""
        # Without extraction
        assert sample_page.plain_text is None

        # With extraction
        enriched_page = sample_page.with_extracted_content(sample_extracted_content)
        assert enriched_page.plain_text == "Hello World"

    def test_md04_to_dict_includes_extracted_content(
        self, sample_page, sample_extracted_content
    ):
        """MD-04: to_dict includes extracted_content when present."""
        enriched_page = sample_page.with_extracted_content(sample_extracted_content)

        page_dict = enriched_page.to_dict()

        assert 'extracted_content' in page_dict
        assert page_dict['extracted_content'] is not None
        assert page_dict['extracted_content']['plain_text'] == "Hello World"
        assert len(page_dict['extracted_content']['images']) == 1
        assert len(page_dict['extracted_content']['urls']) == 1
        assert len(page_dict['extracted_content']['tables']) == 1

    def test_to_dict_extracted_content_none_when_not_present(self, sample_page):
        """to_dict has extracted_content=None when not extracted."""
        page_dict = sample_page.to_dict()

        assert 'extracted_content' in page_dict
        assert page_dict['extracted_content'] is None


# =============================================================================
# ContentExtractionOptions Tests
# =============================================================================

class TestContentExtractionOptions:
    """Tests for ContentExtractionOptions dataclass."""

    def test_default_values(self):
        """Test default values are set correctly."""
        options = ContentExtractionOptions()

        assert options.extract_plain_text is True
        assert options.extract_images is True
        assert options.extract_urls is True
        assert options.extract_tables is True
        assert options.use_cache is True

    def test_custom_values(self):
        """Test custom values override defaults."""
        options = ContentExtractionOptions(
            extract_plain_text=False,
            extract_images=False,
        )

        assert options.extract_plain_text is False
        assert options.extract_images is False
        # Unchanged defaults
        assert options.extract_urls is True
        assert options.extract_tables is True

    def test_to_extraction_request(self):
        """Test conversion to ContentExtractionRequest."""
        options = ContentExtractionOptions(
            extract_plain_text=True,
            extract_images=False,
            extract_urls=False,
            extract_tables=True,
            use_cache=False,
        )

        request = options.to_extraction_request("123456")

        assert isinstance(request, ContentExtractionRequest)
        assert request.page_id == "123456"
        assert request.extract_plain_text is True
        assert request.extract_images is False
        assert request.extract_urls is False
        assert request.extract_tables is True
        assert request.use_cache is False


# =============================================================================
# Integration Tests (minimal mocking)
# =============================================================================

class TestExtractContentAsync:
    """Tests for extract_content_async method."""

    @pytest.mark.asyncio
    async def test_extract_content_basic(
        self, mock_confluence_service, mock_api_response
    ):
        """Test basic content extraction flow."""
        # Setup: page with HTML content
        mock_api_response['body']['storage']['value'] = """
            <p>Hello World</p>
            <img src="https://example.com/image.png" alt="Test">
            <a href="https://example.com">Link</a>
            <table><tr><th>A</th></tr><tr><td>1</td></tr></table>
        """
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)

        # Mock image extraction to return a proper ExtractedImage
        mock_confluence_service.extract_images_from_page_async = AsyncMock(return_value=[
            ExtractedImage(
                source_url="https://example.com/image.png",
                filename="image.png",
                alt_text="Test"
            )
        ])

        request = ContentExtractionRequest(
            page_id="123456",
            extract_plain_text=True,
            extract_images=True,
            extract_urls=True,
            extract_tables=True,
        )

        result = await mock_confluence_service.extract_content_async(request)

        assert result is not None
        # Note: page_id is now on the parent ConfluencePage, not ExtractedPageContent
        assert "Hello World" in result.plain_text
        assert len(result.images) == 1
        assert len(result.urls) == 1
        assert len(result.tables) == 1

    @pytest.mark.asyncio
    async def test_extract_content_selective(
        self, mock_confluence_service, mock_api_response
    ):
        """Test selective content extraction (images only)."""
        mock_api_response['body']['storage']['value'] = """
            <p>Hello World</p>
            <img src="https://example.com/image.png" alt="Test">
            <a href="https://example.com">Link</a>
        """
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=mock_api_response)

        # Mock image extraction to return a proper ExtractedImage
        mock_confluence_service.extract_images_from_page_async = AsyncMock(return_value=[
            ExtractedImage(
                source_url="https://example.com/image.png",
                filename="image.png",
                alt_text="Test"
            )
        ])

        request = ContentExtractionRequest(
            page_id="123456",
            extract_plain_text=False,
            extract_images=True,
            extract_urls=False,
            extract_tables=False,
        )

        result = await mock_confluence_service.extract_content_async(request)

        assert result is not None
        # When extract_plain_text=False, plain_text should be empty string
        assert result.plain_text == ""
        assert len(result.images) == 1
        # When extract_urls=False, urls should be empty
        assert len(result.urls) == 0
        # When extract_tables=False, tables should be empty
        assert len(result.tables) == 0

    @pytest.mark.asyncio
    async def test_extract_content_page_not_found(
        self, mock_confluence_service
    ):
        """Test extraction returns None when page not found."""
        mock_confluence_service._confluence.get_page_by_id = Mock(return_value=None)
        mock_confluence_service.cache_service.get_page = Mock(return_value=None)

        request = ContentExtractionRequest(page_id="nonexistent")

        result = await mock_confluence_service.extract_content_async(request)

        assert result is None
