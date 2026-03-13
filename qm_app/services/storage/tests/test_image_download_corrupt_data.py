"""
Unit Tests for Corrupt Data Handling in Image Downloads.

Tests cover:
- CD-001: Empty file (0 bytes) returns original
- CD-002: Invalid image data returns original
- CD-003: Truncated/partial download returns original
- CD-004: Invalid base64 data URI raises ValidationError

Run with:
    pytest qm_app/services/storage/tests/test_image_download_corrupt_data.py -v

Design Reference:
    qm_app/services/storage/docs/IMAGE_STORAGE_ENHANCEMENT_TDD_PLAN.md - Section 5.2.5
"""

import pytest
from unittest.mock import MagicMock, patch
from pydantic import ValidationError

from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ExtractedImage, ImageStorageConfig


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def config():
    """Default test configuration."""
    return ImageStorageConfig(
        enabled=True,
        max_image_size_bytes=5 * 1024 * 1024,
        enforce_size_on_download=True,
        cache_enabled=False,
    )


@pytest.fixture
def mock_storage():
    """Create mock MinIO storage service."""
    storage = MagicMock()
    storage.bucket_name = 'test-bucket'
    return storage


@pytest.fixture
def service(config, mock_storage):
    """Create ImageStorageService with mocked dependencies."""
    svc = ImageStorageService(config)
    svc._storage_service = mock_storage
    return svc


# =============================================================================
# Corrupt Data Handling Tests
# =============================================================================


class TestCorruptDataHandling:
    """Test handling of corrupt or invalid image data."""

    @pytest.mark.asyncio
    async def test_cd001_empty_file_returns_original(self, service, mock_storage):
        """CD-001: Empty file in MinIO returns original unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="empty.png",
            object_key="images/page-123/empty.png",
        )

        # Mock size check to return 0 (empty file)
        with patch.object(service, '_get_object_size', return_value=0):
            # Mock get_data_uri to return None (empty/corrupt file)
            mock_storage.get_data_uri.return_value = None
            result = await service.download_from_storage(image)

        # Should return original (not blocked by size check since 0 < max)
        assert result.base64_data_uri is None

    @pytest.mark.asyncio
    async def test_cd002_invalid_data_returns_original(self, service, mock_storage):
        """CD-002: Non-image data returns original unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="notimage.png",
            object_key="images/page-123/notimage.png",
        )

        # Mock get_data_uri to raise an exception (invalid data)
        with patch.object(service, '_get_object_size', return_value=100):
            mock_storage.get_data_uri.side_effect = Exception("Invalid image data")
            result = await service.download_from_storage(image)

        # Should return original (graceful degradation)
        assert result is image
        assert result.base64_data_uri is None

    @pytest.mark.asyncio
    async def test_cd003_truncated_download_returns_original(self, service, mock_storage):
        """CD-003: Truncated/partial download returns original."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="truncated.png",
            object_key="images/page-123/truncated.png",
        )

        # Mock get_data_uri to raise IOError (truncated download)
        with patch.object(service, '_get_object_size', return_value=1000):
            mock_storage.get_data_uri.side_effect = IOError("Incomplete read")
            result = await service.download_from_storage(image)

        # Should return original (graceful degradation)
        assert result is image
        assert result.base64_data_uri is None

    def test_cd004_invalid_base64_uri_validation(self):
        """CD-004: Pydantic validates base64 data URI format."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedImage(
                source_url="https://example.com/image.png",
                base64_data_uri="not-a-valid-data-uri",
            )

        assert "base64_data_uri" in str(exc_info.value)

    def test_valid_base64_uri_accepted(self):
        """Verify valid base64 data URI passes validation."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            base64_data_uri="data:image/png;base64,iVBORw0KGgo=",
        )

        assert image.has_base64_data is True

    @pytest.mark.asyncio
    async def test_minio_connection_error_returns_original(self, service, mock_storage):
        """MinIO connection error returns original unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="connection-error.png",
            object_key="images/page-123/connection-error.png",
        )

        # Mock get_data_uri to raise connection error
        with patch.object(service, '_get_object_size', return_value=1000):
            mock_storage.get_data_uri.side_effect = ConnectionError("MinIO unavailable")
            result = await service.download_from_storage(image)

        # Should return original (graceful degradation)
        assert result is image
        assert result.base64_data_uri is None

    @pytest.mark.asyncio
    async def test_timeout_error_returns_original(self, service, mock_storage):
        """Timeout error returns original unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="timeout.png",
            object_key="images/page-123/timeout.png",
        )

        # Mock get_data_uri to raise timeout
        with patch.object(service, '_get_object_size', return_value=1000):
            mock_storage.get_data_uri.side_effect = TimeoutError("Request timed out")
            result = await service.download_from_storage(image)

        # Should return original (graceful degradation)
        assert result is image
        assert result.base64_data_uri is None


# =============================================================================
# Edge Cases
# =============================================================================


class TestCorruptDataEdgeCases:
    """Edge cases for corrupt data handling."""

    @pytest.mark.asyncio
    async def test_none_returned_from_get_data_uri(self, service, mock_storage):
        """None returned from get_data_uri means file not found/empty."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="notfound.png",
            object_key="images/page-123/notfound.png",
        )

        with patch.object(service, '_get_object_size', return_value=1000):
            mock_storage.get_data_uri.return_value = None
            result = await service.download_from_storage(image)

        # Should return original (no base64 available)
        assert result.base64_data_uri is None
        assert result.object_key == image.object_key  # Preserved

    @pytest.mark.asyncio
    async def test_size_check_failure_allows_download(self, service, mock_storage):
        """If size check fails (returns None), download proceeds."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="size-check-fail.png",
            object_key="images/page-123/size-check-fail.png",
        )

        mock_storage.get_data_uri.return_value = "data:image/png;base64,test="

        # Mock size check to return None (error)
        with patch.object(service, '_get_object_size', return_value=None):
            result = await service.download_from_storage(image)

        # Should proceed with download since size check returned None
        assert result.base64_data_uri is not None

    def test_base64_uri_with_special_characters(self):
        """Base64 data URI with special characters in content."""
        # Valid base64 includes +, /, = characters
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            base64_data_uri="data:image/png;base64,iVBOR+w0KGgo/AAA==",
        )

        assert image.has_base64_data is True
        assert "+" in image.base64_data_uri
        assert "/" in image.base64_data_uri
        assert "=" in image.base64_data_uri

    def test_base64_uri_with_various_image_types(self):
        """Base64 data URI with various image MIME types."""
        mime_types = [
            "data:image/png;base64,test=",
            "data:image/jpeg;base64,test=",
            "data:image/gif;base64,test=",
            "data:image/webp;base64,test=",
            "data:image/svg+xml;base64,test=",
        ]

        for uri in mime_types:
            image = ExtractedImage(
                source_url="https://example.com/image",
                base64_data_uri=uri,
            )
            assert image.has_base64_data is True
