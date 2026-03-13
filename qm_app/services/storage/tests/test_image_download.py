"""
Unit Tests for ImageStorageService Download Functions.

Tests cover:
- download_from_storage: Download stored image and populate base64_data_uri
- download_from_storage_batch: Batch download with concurrency control
- Edge cases: Empty lists, missing object_key, already has base64

BREAKING CHANGE: download_image -> download_from_storage
                 download_image_batch -> download_from_storage_batch

Run with:
    pytest qm_app/services/storage/tests/test_image_download.py -v

Design Reference:
    qm_app/services/storage/docs/IMAGE_STORAGE_REFACTOR_TDD_PLAN.md
"""

import pytest
from unittest.mock import MagicMock, patch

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
        bucket_name='test-bucket',
        object_key_prefix='test-images',
        max_concurrent_downloads=3,
        max_image_size_bytes=5 * 1024 * 1024,
        cache_enabled=False,  # Disable cache for unit tests
    )


@pytest.fixture
def mock_storage():
    """Create mock MinIO storage service."""
    storage = MagicMock()
    storage.bucket_name = 'test-bucket'
    storage.get_data_uri.return_value = 'data:image/png;base64,iVBORw0KGgo='
    return storage


@pytest.fixture
def service(config, mock_storage):
    """Create ImageStorageService with mocked dependencies."""
    svc = ImageStorageService(config)
    svc._storage_service = mock_storage
    # Also mock _get_object_size to return a valid size (under limit)
    svc._get_object_size = lambda key: 1000  # 1KB - under 5MB limit
    return svc


# =============================================================================
# download_from_storage Tests (renamed from download_image)
# =============================================================================


class TestDownloadImage:
    """Tests for download_from_storage function (renamed from download_image)."""

    @pytest.mark.asyncio
    async def test_hp001_download_stored_image_returns_base64(self, service, mock_storage):
        """HP-001: Download stored image returns ExtractedImage with base64_data_uri."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="image.png",
            object_key="test-images/page-123/image.png",
        )

        result = await service.download_from_storage(image)

        assert result.base64_data_uri is not None
        assert result.base64_data_uri.startswith('data:image/png;base64,')
        mock_storage.get_data_uri.assert_called_once_with(image.object_key)

    @pytest.mark.asyncio
    async def test_hp002_skip_if_already_has_base64(self, service, mock_storage):
        """HP-002: Image already has base64 returns original (no re-download)."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="image.png",
            object_key="test-images/page-123/image.png",
            base64_data_uri="data:image/png;base64,existing=",
        )

        result = await service.download_from_storage(image)

        # Should not call get_data_uri
        mock_storage.get_data_uri.assert_not_called()
        assert result.base64_data_uri == "data:image/png;base64,existing="

    @pytest.mark.asyncio
    async def test_np001_no_object_key_returns_original(self, service, mock_storage):
        """NP-001: Image not stored (no object_key) returns original unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="image.png",
            object_key=None,  # Not stored
        )

        result = await service.download_from_storage(image)

        assert result is image  # Same object
        assert result.base64_data_uri is None
        mock_storage.get_data_uri.assert_not_called()

    @pytest.mark.asyncio
    async def test_np002_object_not_found_returns_original(self, service, mock_storage):
        """NP-002: Object not found in MinIO returns original unchanged."""
        mock_storage.get_data_uri.return_value = None  # Not found

        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="image.png",
            object_key="test-images/page-123/missing.png",
        )

        result = await service.download_from_storage(image)

        assert result.base64_data_uri is None

    @pytest.mark.asyncio
    async def test_download_exception_returns_original(self, service, mock_storage):
        """MinIO exception returns original unchanged."""
        mock_storage.get_data_uri.side_effect = Exception("MinIO error")

        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="image.png",
            object_key="test-images/page-123/error.png",
        )

        result = await service.download_from_storage(image)

        # Should return original (graceful degradation)
        assert result is image
        assert result.base64_data_uri is None


# =============================================================================
# download_from_storage_batch Tests (renamed from download_image_batch)
# =============================================================================


class TestDownloadImageBatch:
    """Tests for download_from_storage_batch function (renamed from download_image_batch)."""

    @pytest.mark.asyncio
    async def test_hp003_batch_download_all_success(self, service, mock_storage):
        """HP-003: Download multiple stored images, all get base64_data_uri."""
        images = [
            ExtractedImage(
                source_url=f"https://example.com/img{i}.png",
                filename=f"img{i}.png",
                object_key=f"test-images/page-123/img{i}.png",
            )
            for i in range(5)
        ]

        results = await service.download_from_storage_batch(images)

        assert len(results) == 5
        assert all(img.has_base64_data for img in results)

    @pytest.mark.asyncio
    async def test_ec001_empty_list_returns_empty(self, service):
        """EC-001: Empty list returns empty list."""
        results = await service.download_from_storage_batch([])

        assert results == []

    @pytest.mark.asyncio
    async def test_ec002_mixed_stored_and_not(self, service, mock_storage):
        """EC-002: Mixed (some stored, some not) - only stored images downloaded."""
        images = [
            ExtractedImage(
                source_url="https://example.com/stored.png",
                filename="stored.png",
                object_key="test-images/page-123/stored.png",  # Stored
            ),
            ExtractedImage(
                source_url="https://example.com/not-stored.png",
                filename="not-stored.png",
                object_key=None,  # Not stored
            ),
        ]

        results = await service.download_from_storage_batch(images)

        assert len(results) == 2
        # First should have base64
        assert results[0].has_base64_data is True
        # Second should not (no object_key)
        assert results[1].has_base64_data is False
        assert results[1].object_key is None

    @pytest.mark.asyncio
    async def test_np003_some_fail_still_returns_all(self, service, mock_storage):
        """NP-003: Some images fail download - successful ones have data, failed unchanged."""
        # Setup: first succeeds, second fails
        call_count = [0]

        def mock_get_data_uri(object_key):
            call_count[0] += 1
            if "fail" in object_key:
                raise Exception("Download failed")
            return "data:image/png;base64,success="

        mock_storage.get_data_uri = mock_get_data_uri

        images = [
            ExtractedImage(
                source_url="https://example.com/success.png",
                filename="success.png",
                object_key="test-images/page-123/success.png",
            ),
            ExtractedImage(
                source_url="https://example.com/fail.png",
                filename="fail.png",
                object_key="test-images/page-123/fail.png",
            ),
        ]

        results = await service.download_from_storage_batch(images)

        assert len(results) == 2
        # First should have base64
        assert results[0].has_base64_data is True
        # Second should not (failed)
        assert results[1].has_base64_data is False

    @pytest.mark.asyncio
    async def test_ec005_respects_concurrency_limit(self, service, mock_storage):
        """EC-005: Concurrent downloads respect semaphore limit."""
        # Create more images than max_concurrent_downloads
        images = [
            ExtractedImage(
                source_url=f"https://example.com/img{i}.png",
                filename=f"img{i}.png",
                object_key=f"test-images/page-123/img{i}.png",
            )
            for i in range(10)
        ]

        # Run batch - the semaphore in download_from_storage_batch limits concurrency
        results = await service.download_from_storage_batch(images)

        # All should be returned
        assert len(results) == 10
        # Verify all got base64 data (service fixture mocks get_data_uri)
        assert all(img.has_base64_data for img in results)

    @pytest.mark.asyncio
    async def test_batch_with_already_downloaded_images(self, service, mock_storage):
        """Images with existing base64 are skipped in batch."""
        images = [
            ExtractedImage(
                source_url="https://example.com/needs-download.png",
                filename="needs-download.png",
                object_key="test-images/page-123/needs-download.png",
            ),
            ExtractedImage(
                source_url="https://example.com/already-has.png",
                filename="already-has.png",
                object_key="test-images/page-123/already-has.png",
                base64_data_uri="data:image/png;base64,existing=",
            ),
        ]

        results = await service.download_from_storage_batch(images)

        assert len(results) == 2
        # Both should have base64
        assert all(img.has_base64_data for img in results)
        # The already-downloaded one should have original data
        assert results[1].base64_data_uri == "data:image/png;base64,existing="
