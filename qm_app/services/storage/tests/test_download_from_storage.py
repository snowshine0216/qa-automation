"""
Tests for download_from_storage function.

Test IDs:
- DFST-001: Download stored image
- DFST-002: Image already has base64
- DFST-003: Image has no object_key
- DFST-004: MinIO retrieval fails
- DFST-005: Image exceeds size limit

Run with:
    pytest qm_app/services/storage/tests/test_download_from_storage.py -v
"""

import pytest
from unittest.mock import patch, MagicMock

from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig, ExtractedImage


class TestDownloadFromStorage:
    """Tests for download_from_storage function."""

    @pytest.fixture
    def service(self):
        """Create service with mocked storage."""
        config = ImageStorageConfig(enabled=True, enforce_size_on_download=True)
        svc = ImageStorageService(config)
        svc._storage_service = MagicMock()
        return svc

    @pytest.mark.asyncio
    async def test_download_stored_image_returns_base64(self, service):
        """DFST-001: Stored image returns ExtractedImage with base64."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            object_key="images/page-123/abc123_test.png",
        )

        with patch.object(service, '_get_object_size', return_value=1024):
            service._storage_service.get_data_uri.return_value = 'data:image/png;base64,iVBOR...'

            result = await service.download_from_storage(image)

        assert result.base64_data_uri == 'data:image/png;base64,iVBOR...'
        assert result.has_base64_data

    @pytest.mark.asyncio
    async def test_image_already_has_base64_returns_unchanged(self, service):
        """DFST-002: Image with base64 returns unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            object_key="images/page-123/test.png",
            base64_data_uri="data:image/png;base64,existing...",
        )

        result = await service.download_from_storage(image)

        assert result == image  # Unchanged
        service._storage_service.get_data_uri.assert_not_called()

    @pytest.mark.asyncio
    async def test_image_no_object_key_returns_unchanged(self, service):
        """DFST-003: Image without object_key returns unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        result = await service.download_from_storage(image)

        assert result == image  # Unchanged
        service._storage_service.get_data_uri.assert_not_called()

    @pytest.mark.asyncio
    async def test_minio_retrieval_fails_returns_original(self, service):
        """DFST-004: MinIO retrieval failure returns original image."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            object_key="images/page-123/test.png",
        )

        with patch.object(service, '_get_object_size', return_value=1024):
            service._storage_service.get_data_uri.side_effect = Exception("MinIO error")

            result = await service.download_from_storage(image)

        assert result == image  # Unchanged
        assert not result.has_base64_data

    @pytest.mark.asyncio
    async def test_oversized_image_returns_original(self, service):
        """DFST-005: Oversized image returns original unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="large.png",
            object_key="images/page-123/large.png",
        )

        # Image exceeds limit
        with patch.object(
            service, '_get_object_size',
            return_value=10 * 1024 * 1024  # 10MB > 5MB default
        ):
            result = await service.download_from_storage(image)

        assert result == image  # Unchanged
        assert not result.has_base64_data
        service._storage_service.get_data_uri.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_data_uri_returns_none(self, service):
        """When get_data_uri returns None, returns original image."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            object_key="images/page-123/test.png",
        )

        with patch.object(service, '_get_object_size', return_value=1024):
            service._storage_service.get_data_uri.return_value = None

            result = await service.download_from_storage(image)

        assert result == image  # Unchanged

    @pytest.mark.asyncio
    async def test_size_check_disabled(self):
        """When enforce_size_on_download=False, skips size check."""
        config = ImageStorageConfig(enabled=True, enforce_size_on_download=False)
        service = ImageStorageService(config)
        service._storage_service = MagicMock()

        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            object_key="images/page-123/test.png",
        )

        with patch.object(service, '_get_object_size') as mock_size:
            service._storage_service.get_data_uri.return_value = 'data:image/png;base64,abc...'

            result = await service.download_from_storage(image)

        mock_size.assert_not_called()  # Size check skipped
        assert result.has_base64_data


class TestDownloadFromStorageBatch:
    """Tests for download_from_storage_batch function."""

    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(enabled=True, max_concurrent_downloads=3)
        svc = ImageStorageService(config)
        svc._storage_service = MagicMock()
        return svc

    @pytest.mark.asyncio
    async def test_empty_list_returns_empty(self, service):
        """Empty list returns empty list."""
        result = await service.download_from_storage_batch([])
        assert result == []

    @pytest.mark.asyncio
    async def test_batch_processes_all_images(self, service):
        """All images in batch are processed."""
        images = [
            ExtractedImage(
                source_url=f"https://example.com/img{i}.png",
                filename=f"img{i}.png",
                object_key=f"images/page-123/img{i}.png"
            )
            for i in range(3)
        ]

        service._storage_service.get_data_uri.return_value = 'data:image/png;base64,mock...'

        with patch.object(service, '_get_object_size', return_value=1024):
            results = await service.download_from_storage_batch(images)

        assert len(results) == 3
        assert all(r.has_base64_data for r in results)

    @pytest.mark.asyncio
    async def test_exception_in_one_doesnt_affect_others(self, service):
        """Exception during one download returns original for that image."""
        images = [
            ExtractedImage(
                source_url=f"https://example.com/img{i}.png",
                filename=f"img{i}.png",
                object_key=f"images/page-123/img{i}.png"
            )
            for i in range(3)
        ]

        # First call succeeds, second fails, third succeeds
        service._storage_service.get_data_uri.side_effect = [
            'data:image/png;base64,mock1...',
            Exception("MinIO error"),
            'data:image/png;base64,mock3...',
        ]

        with patch.object(service, '_get_object_size', return_value=1024):
            results = await service.download_from_storage_batch(images)

        assert len(results) == 3
        assert results[0].has_base64_data
        assert not results[1].has_base64_data  # Failed one returns original
        assert results[2].has_base64_data
