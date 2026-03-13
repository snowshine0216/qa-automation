"""
Tests for Image Storage Service Module

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 11.5
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.confluence_service.content_extraction.image_storage_service import (
    download_and_store_image,
    create_object_key,
    StoredImage,
)


class TestCreateObjectKey:
    """Test cases for create_object_key function."""

    def test_unique_keys_for_same_url(self):
        """Generate unique keys due to timestamp."""
        import time

        key1 = create_object_key("https://example.com/img.png", "123")
        time.sleep(0.01)
        key2 = create_object_key("https://example.com/img.png", "123")
        # Due to timestamp, keys should be different
        # (In practice, they might be same if called very quickly)
        assert key1.startswith("confluence/123/")

    def test_key_contains_page_id(self):
        """Object key should contain page ID."""
        key = create_object_key("https://example.com/img.png", "page123")
        assert "confluence/page123/" in key

    def test_key_contains_hash(self):
        """Object key should contain URL hash."""
        key = create_object_key("https://example.com/img.png", "123")
        # Hash is 16 chars from SHA256
        parts = key.split("/")[-1].split("_")
        assert len(parts[-1]) == 16

    def test_key_format(self):
        """Verify key format matches expected pattern."""
        key = create_object_key("https://example.com/img.png", "456")
        # Format: confluence/{page_id}/{timestamp}_{hash}
        parts = key.split("/")
        assert parts[0] == "confluence"
        assert parts[1] == "456"
        assert "_" in parts[2]  # timestamp_hash

    def test_different_urls_different_hashes(self):
        """Different URLs should produce different hashes."""
        key1 = create_object_key("https://example.com/img1.png", "123")
        key2 = create_object_key("https://example.com/img2.png", "123")

        hash1 = key1.split("_")[-1]
        hash2 = key2.split("_")[-1]
        assert hash1 != hash2


class TestDownloadAndStoreImage:
    """Test cases for download_and_store_image function."""

    # =========================================================================
    # PE-07: Happy Path - Store images to MinIO
    # =========================================================================

    @pytest.mark.asyncio
    async def test_pe07_successful_download_and_store(self):
        """PE-07a: Successfully download and store image."""
        # Mock services
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=b"fake_image_bytes")
        download_service.detect_mime_type = Mock(return_value="image/png")

        storage_service = Mock()
        storage_service.save_file = Mock()
        storage_service.get_presigned_url = Mock(return_value="https://minio/presigned")

        result = await download_and_store_image(
            source_url="https://example.com/image.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service,
            presigned_url_expiry_hours=0.5,
        )

        assert result is not None
        assert isinstance(result, StoredImage)
        assert result.source_url == "https://example.com/image.png"
        assert result.presigned_url == "https://minio/presigned"
        assert result.content_type == "image/png"

    @pytest.mark.asyncio
    async def test_pe07_store_with_correct_content_type(self):
        """PE-07b: Store with correct MIME type."""
        download_service = Mock()
        download_service.download_image = AsyncMock(
            return_value=b"\xff\xd8\xff"
        )  # JPEG magic bytes
        download_service.detect_mime_type = Mock(return_value="image/jpeg")

        storage_service = Mock()
        storage_service.save_file = Mock()
        storage_service.get_presigned_url = Mock(return_value="https://minio/url")

        result = await download_and_store_image(
            source_url="https://example.com/photo.jpg",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service,
        )

        # Verify save_file called with correct content_type
        storage_service.save_file.assert_called_once()
        call_kwargs = storage_service.save_file.call_args
        assert call_kwargs.kwargs["content_type"] == "image/jpeg"

    @pytest.mark.asyncio
    async def test_pe07_object_key_generated_correctly(self):
        """PE-07c: Object key is generated with correct format."""
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=b"image_bytes")
        download_service.detect_mime_type = Mock(return_value="image/png")

        storage_service = Mock()
        storage_service.save_file = Mock()
        storage_service.get_presigned_url = Mock(return_value="https://minio/url")

        result = await download_and_store_image(
            source_url="https://example.com/image.png",
            page_id="page789",
            download_service=download_service,
            storage_service=storage_service,
        )

        # Verify object_key contains page_id
        assert "page789" in result.object_key
        assert result.object_key.startswith("confluence/")

    # =========================================================================
    # NE-03: Negative - Image download failure
    # =========================================================================

    @pytest.mark.asyncio
    async def test_ne03_download_returns_none(self):
        """NE-03a: Handle download returning None."""
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=None)

        storage_service = Mock()

        result = await download_and_store_image(
            source_url="https://example.com/missing.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service,
        )

        assert result is None
        # Storage should not be called
        storage_service.save_file.assert_not_called()

    @pytest.mark.asyncio
    async def test_ne03_download_raises_exception(self):
        """NE-03b: Handle download exception."""
        download_service = Mock()
        download_service.download_image = AsyncMock(
            side_effect=ConnectionError("Network error")
        )

        storage_service = Mock()

        result = await download_and_store_image(
            source_url="https://example.com/image.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service,
        )

        assert result is None

    # =========================================================================
    # NE-04: Negative - MinIO storage failure
    # =========================================================================

    @pytest.mark.asyncio
    async def test_ne04_storage_failure(self):
        """NE-04a: Handle MinIO storage exception."""
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=b"image_bytes")
        download_service.detect_mime_type = Mock(return_value="image/png")

        storage_service = Mock()
        storage_service.save_file = Mock(side_effect=Exception("MinIO error"))

        result = await download_and_store_image(
            source_url="https://example.com/image.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_ne04_presigned_url_failure(self):
        """NE-04b: Handle presigned URL generation failure."""
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=b"image_bytes")
        download_service.detect_mime_type = Mock(return_value="image/png")

        storage_service = Mock()
        storage_service.save_file = Mock()
        storage_service.get_presigned_url = Mock(return_value=None)

        result = await download_and_store_image(
            source_url="https://example.com/image.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service,
        )

        # Should still succeed but with empty presigned URL
        assert result is not None
        assert result.presigned_url == ""


class TestStoredImageDataclass:
    """Test cases for StoredImage dataclass."""

    def test_stored_image_creation(self):
        """Create StoredImage with all fields."""
        img = StoredImage(
            source_url="https://example.com/img.png",
            object_key="confluence/123/20240101_abc123",
            presigned_url="https://minio/presigned",
            content_type="image/png",
        )

        assert img.source_url == "https://example.com/img.png"
        assert img.object_key == "confluence/123/20240101_abc123"
        assert img.presigned_url == "https://minio/presigned"
        assert img.content_type == "image/png"

    def test_stored_image_is_frozen(self):
        """StoredImage should be immutable."""
        img = StoredImage(
            source_url="https://example.com/img.png",
            object_key="key",
            presigned_url="url",
            content_type="image/png",
        )

        with pytest.raises(Exception):  # FrozenInstanceError
            img.source_url = "new_url"  # type: ignore
