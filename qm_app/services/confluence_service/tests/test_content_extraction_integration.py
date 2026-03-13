"""
Integration Tests for Content Extraction Pipeline

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 11.6
"""

import pytest
import time
from unittest.mock import patch, MagicMock, AsyncMock
from qm_app.services.confluence_service.content_extraction import (
    html_to_plain_text,
    extract_urls_from_html,
    extract_tables_from_html,
)
from qm_app.services.storage.models.extracted_image import ExtractedImage


class TestContentExtractionIntegration:
    """Integration tests for full content extraction pipeline."""

    # Sample Confluence HTML content
    SAMPLE_HTML = """
    <div>
        <h1>Test Page</h1>
        <p>This is a paragraph with a <a href="https://example.com/page">link</a>.</p>
        <p>Another paragraph with <a href="https://EXAMPLE.com/page">another link</a>.</p>
        <img src="https://example.com/image.png" alt="Test image">
        <ac:image><ri:attachment ri:filename="attached.png"/></ac:image>
        <table>
            <thead><tr><th>Header1</th><th>Header2</th></tr></thead>
            <tbody><tr><td>Data1</td><td>Data2</td></tr></tbody>
        </table>
    </div>
    """

    # =========================================================================
    # PE-06: Happy Path - Full extraction pipeline
    # =========================================================================

    def test_pe06_extract_all_content_types(self):
        """PE-06a: Extract text, URLs, and tables from sample HTML.

        Note: Image extraction is now handled via Confluence Attachments API
        and tested separately in TestAPIBasedImageExtraction.
        """
        html = self.SAMPLE_HTML

        # Extract content types (images now via API, not HTML parsing)
        plain_text = html_to_plain_text(html)
        urls = extract_urls_from_html(html, case_insensitive_dedup=True)
        tables = extract_tables_from_html(html)

        # Verify plain text
        assert "Test Page" in plain_text
        assert "This is a paragraph" in plain_text

        # Verify URLs (should be deduplicated: example.com appears twice with diff case)
        assert len(urls) == 1  # Case-insensitive dedup

        # Verify tables
        assert len(tables) == 1
        assert tables[0]["headers"] == ["Header1", "Header2"]

    def test_pe06_selective_extraction(self):
        """PE-06b: Test selective extraction (only some features)."""
        html = self.SAMPLE_HTML

        # Only extract text and tables (simulating config flags)
        plain_text = html_to_plain_text(html)
        tables = extract_tables_from_html(html)

        assert "Test Page" in plain_text
        assert len(tables) == 1

    def test_pe06_empty_html_graceful_handling(self):
        """PE-06c: HTML extractors handle empty HTML gracefully.

        Note: Image extraction is now via API, tested in TestAPIBasedImageExtraction.
        """
        html = ""

        plain_text = html_to_plain_text(html)
        urls = extract_urls_from_html(html)
        tables = extract_tables_from_html(html)

        assert plain_text == ""
        assert urls == []
        assert tables == []

    # =========================================================================
    # EC-04: Edge Case - Very large HTML content
    # =========================================================================

    def test_ec04_large_html_performance(self):
        """EC-04: Test performance with large HTML content."""
        # Generate large HTML (1000 links, 1000 paragraphs)
        large_html = ""
        for i in range(1000):
            large_html += f'<p>Paragraph {i} with <a href="https://example{i}.com">link {i}</a></p>'

        start = time.time()
        plain_text = html_to_plain_text(large_html)
        urls = extract_urls_from_html(large_html)
        elapsed = time.time() - start

        # Should complete in reasonable time (< 5 seconds)
        assert elapsed < 5.0
        assert len(urls) == 1000

    def test_ec04_large_table_performance(self):
        """EC-04b: Test performance with large tables."""
        # Generate table with 100 rows
        rows_html = ""
        for i in range(100):
            rows_html += f"<tr><td>Row{i}Col1</td><td>Row{i}Col2</td><td>Row{i}Col3</td></tr>"

        large_table_html = f"""
        <table>
            <thead><tr><th>Col1</th><th>Col2</th><th>Col3</th></tr></thead>
            <tbody>{rows_html}</tbody>
        </table>
        """

        start = time.time()
        tables = extract_tables_from_html(large_table_html)
        elapsed = time.time() - start

        assert elapsed < 2.0
        assert len(tables) == 1
        assert len(tables[0]["rows"]) == 100

    # =========================================================================
    # NE-02: Negative - Malformed HTML
    # =========================================================================

    def test_ne02_malformed_html_graceful_handling(self):
        """NE-02: Handle malformed HTML in full pipeline."""
        malformed_html = "<p>Unclosed<div>Mixed<a href='test'>link"

        # Should not raise exceptions
        plain_text = html_to_plain_text(malformed_html)
        urls = extract_urls_from_html(malformed_html)

        assert "Unclosed" in plain_text
        assert "Mixed" in plain_text
        assert len(urls) == 1  # Should still find the link

    def test_ne02_broken_tags(self):
        """NE-02b: Handle HTML with broken tags."""
        broken_html = """
        <p>Start<img src="test.png" <p>Middle</p>End</p>
        """

        # Should not crash
        plain_text = html_to_plain_text(broken_html)

        assert "Start" in plain_text or "Middle" in plain_text


class TestComplexConfluenceContent:
    """Tests for complex Confluence-specific HTML patterns."""

    def test_confluence_macro_with_content(self):
        """Handle Confluence macros with nested content.

        Note: Image extraction is now via API, not HTML parsing.
        """
        html = """
        <ac:structured-macro ac:name="note">
            <ac:rich-text-body>
                <p>Important note with <a href="https://example.com">link</a></p>
                <img src="icon.png" alt="icon">
            </ac:rich-text-body>
        </ac:structured-macro>
        """

        plain_text = html_to_plain_text(html)
        urls = extract_urls_from_html(html)

        assert "Important note" in plain_text
        assert len(urls) == 1

    def test_confluence_code_block(self):
        """Handle Confluence code blocks."""
        html = """
        <ac:structured-macro ac:name="code">
            <ac:plain-text-body><![CDATA[def hello():
    print("Hello World")]]></ac:plain-text-body>
        </ac:structured-macro>
        """

        plain_text = html_to_plain_text(html)
        # CDATA content should be extracted
        assert "hello" in plain_text.lower() or "print" in plain_text.lower()

    def test_mixed_content_types(self):
        """Handle page with all content types mixed together.

        Note: Image extraction is now via API, not HTML parsing.
        """
        html = """
        <h1>Documentation</h1>
        <p>See the <a href="https://docs.example.com">documentation</a> for details.</p>
        
        <h2>Screenshots</h2>
        <img src="https://cdn.example.com/screenshot.png" alt="Screenshot">
        <ac:image><ri:attachment ri:filename="diagram.png"/></ac:image>
        
        <h2>Requirements</h2>
        <table>
            <tr><th>Feature</th><th>Status</th></tr>
            <tr><td>Login</td><td>Done</td></tr>
            <tr><td>Dashboard</td><td>In Progress</td></tr>
        </table>
        
        <h2>Links</h2>
        <ul>
            <li><a href="https://github.com/example">GitHub</a></li>
            <li><a href="https://example.com/wiki/page">Wiki Page</a></li>
        </ul>
        """

        plain_text = html_to_plain_text(html)
        urls = extract_urls_from_html(html)
        tables = extract_tables_from_html(html)

        # Verify all sections extracted
        assert "Documentation" in plain_text
        assert "Screenshots" in plain_text
        assert "Requirements" in plain_text

        # Verify URLs (3 total: docs, github, wiki)
        assert len(urls) >= 3

        # Verify tables
        assert len(tables) == 1
        assert len(tables[0]["rows"]) == 2


class TestUrlDeduplication:
    """Tests specifically for URL deduplication behavior."""

    def test_case_insensitive_domain_dedup(self):
        """Deduplicate URLs with case variations in domain."""
        html = """
        <a href="https://EXAMPLE.COM/page">Link 1</a>
        <a href="https://example.com/page">Link 2</a>
        <a href="https://Example.Com/page">Link 3</a>
        """

        urls = extract_urls_from_html(html, case_insensitive_dedup=True)
        assert len(urls) == 1

    def test_case_insensitive_path_dedup(self):
        """Deduplicate URLs with case variations in path."""
        html = """
        <a href="https://example.com/PAGE">Link 1</a>
        <a href="https://example.com/page">Link 2</a>
        """

        urls = extract_urls_from_html(html, case_insensitive_dedup=True)
        assert len(urls) == 1

    def test_different_paths_not_deduplicated(self):
        """Different paths should not be deduplicated."""
        html = """
        <a href="https://example.com/page1">Link 1</a>
        <a href="https://example.com/page2">Link 2</a>
        """

        urls = extract_urls_from_html(html, case_insensitive_dedup=True)
        assert len(urls) == 2


# =============================================================================
# API-Based Image Extraction Tests
# =============================================================================


class TestAPIBasedImageExtraction:
    """Tests for API-based image extraction via Confluence Attachments API.

    Image extraction is now handled by calling the Confluence Attachments API
    instead of parsing HTML content. This provides:
    - Full download URLs with authentication
    - All image types (not just PNG)
    - Reliable attachment metadata
    """

    @pytest.fixture
    def mock_attachments_response(self):
        """Sample Confluence attachments API response."""
        return {
            "results": [
                {
                    "id": "att123",
                    "title": "screenshot.png",
                    "metadata": {"mediaType": "image/png"},
                    "_links": {"download": "/wiki/download/attachments/123456/screenshot.png"}
                },
                {
                    "id": "att456",
                    "title": "diagram.jpg",
                    "metadata": {"mediaType": "image/jpeg"},
                    "_links": {"download": "/wiki/download/attachments/123456/diagram.jpg"}
                },
                {
                    "id": "att789",
                    "title": "icon.svg",
                    "metadata": {"mediaType": "image/svg+xml"},
                    "_links": {"download": "/wiki/download/attachments/123456/icon.svg"}
                },
                {
                    "id": "att999",
                    "title": "document.pdf",
                    "metadata": {"mediaType": "application/pdf"},
                    "_links": {"download": "/wiki/download/attachments/123456/document.pdf"}
                }
            ]
        }

    @pytest.mark.asyncio
    async def test_extract_images_returns_full_urls(self, mock_attachments_response):
        """Verify extracted images have full URLs with base URL prepended."""
        from qm_app.services.confluence_service.confluence_service import ConfluenceService

        service = ConfluenceService()
        base_url = "https://confluence.example.com"

        # Mock the Confluence client
        service._confluence = MagicMock()
        service._confluence.url = base_url
        service._confluence.get_attachments_from_content = MagicMock(
            return_value=mock_attachments_response
        )

        with patch('qm_app.services.confluence_service.confluence_base_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock(return_value=mock_attachments_response)

            images = await service.extract_images_from_page_async("123456")

        # Should have 3 images (PDF filtered out)
        assert len(images) == 3

        # Verify all URLs are full URLs with base_url
        for img in images:
            assert img.source_url.startswith(base_url), f"URL should start with base URL: {img.source_url}"
            assert "/wiki/download/attachments/" in img.source_url

    @pytest.mark.asyncio
    async def test_extract_images_filters_non_image_types(self, mock_attachments_response):
        """Verify non-image attachments (PDF, etc.) are filtered out."""
        from qm_app.services.confluence_service.confluence_service import ConfluenceService

        service = ConfluenceService()
        service._confluence = MagicMock()
        service._confluence.url = "https://confluence.example.com"
        service._confluence.get_attachments_from_content = MagicMock(
            return_value=mock_attachments_response
        )

        with patch('qm_app.services.confluence_service.confluence_base_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock(return_value=mock_attachments_response)

            images = await service.extract_images_from_page_async("123456")

        # PDF should be filtered out
        filenames = [img.filename for img in images]
        assert "document.pdf" not in filenames
        assert "screenshot.png" in filenames
        assert "diagram.jpg" in filenames
        assert "icon.svg" in filenames

    @pytest.mark.asyncio
    async def test_extract_images_includes_all_image_types(self, mock_attachments_response):
        """Verify all image types are extracted (PNG, JPEG, SVG, etc.)."""
        from qm_app.services.confluence_service.confluence_service import ConfluenceService

        service = ConfluenceService()
        service._confluence = MagicMock()
        service._confluence.url = "https://confluence.example.com"
        service._confluence.get_attachments_from_content = MagicMock(
            return_value=mock_attachments_response
        )

        with patch('qm_app.services.confluence_service.confluence_base_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock(return_value=mock_attachments_response)

            images = await service.extract_images_from_page_async("123456")

        content_types = [img.content_type for img in images]
        assert "image/png" in content_types
        assert "image/jpeg" in content_types
        assert "image/svg+xml" in content_types

    @pytest.mark.asyncio
    async def test_extract_images_empty_response(self):
        """Verify empty response is handled gracefully."""
        from qm_app.services.confluence_service.confluence_service import ConfluenceService

        service = ConfluenceService()
        service._confluence = MagicMock()
        service._confluence.url = "https://confluence.example.com"
        service._confluence.get_attachments_from_content = MagicMock(return_value=None)

        with patch('qm_app.services.confluence_service.confluence_base_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock(return_value=None)

            images = await service.extract_images_from_page_async("123456")

        assert images == []

    @pytest.mark.asyncio
    async def test_extract_content_async_uses_api_for_images(self):
        """Verify extract_content_async uses API for image extraction."""
        from qm_app.services.confluence_service.confluence_service import ConfluenceService
        from qm_app.services.confluence_service.models.extracted_content_models import (
            ContentExtractionRequest,
        )

        service = ConfluenceService()
        service._confluence = MagicMock()
        service._confluence.url = "https://confluence.example.com"

        mock_attachments = {
            "results": [
                {
                    "id": "att123",
                    "title": "test.png",
                    "metadata": {"mediaType": "image/png"},
                    "_links": {"download": "/wiki/download/attachments/123456/test.png"}
                }
            ]
        }

        # Mock page fetch
        mock_page = MagicMock()
        mock_page.id = "123456"
        mock_page.body_storage = "<p>Test content</p>"

        with patch.object(service, 'get_page_by_id_async', new_callable=AsyncMock) as mock_get_page:
            mock_get_page.return_value = mock_page

            with patch.object(service, 'extract_images_from_page_async', new_callable=AsyncMock) as mock_extract:
                mock_extract.return_value = [
                    ExtractedImage(
                        source_url="https://confluence.example.com/wiki/download/attachments/123456/test.png",
                        filename="test.png",
                        alt_text="test.png",
                        content_type="image/png"
                    )
                ]

                request = ContentExtractionRequest(
                    page_id="123456",
                    extract_plain_text=True,
                    extract_images=True,
                    extract_urls=False,
                    extract_tables=False,
                )

                result = await service.extract_content_async(request)

                # Verify API method was called
                mock_extract.assert_called_once_with("123456")

                # Verify ExtractedImage has full URL
                assert len(result.images) == 1
                assert result.images[0].source_url.startswith("https://confluence.example.com")
                assert result.images[0].filename == "test.png"
