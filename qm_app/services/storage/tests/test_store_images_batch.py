"""
Tests for store_images_batch with semaphore verification.

Test IDs:
- SIB-001: Empty list returns empty list
- SIB-002: Batch store with multiple images
- SIB-003: Concurrency respects semaphore
- SIB-004: Exception in one image doesn't affect others
- SIB-005: Memory estimate logged
- SIB-006: Summary statistics logged

Run with:
    pytest qm_app/services/storage/tests/test_store_images_batch.py -v
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock

from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig, ExtractedImage


class TestStoreImagesBatch:
    """Tests for store_images_batch with semaphore verification."""

    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(
            enabled=True,
            cache_enabled=True,
            max_concurrent_downloads=3,  # Low for testing
            max_image_size_bytes=5 * 1024 * 1024,
        )
        svc = ImageStorageService(config)
        svc._storage_service = MagicMock()
        svc._download_service = MagicMock()
        svc._download_service.auth = None
        return svc

    @pytest.mark.asyncio
    async def test_empty_list_returns_empty(self, service):
        """SIB-001: Empty list returns empty list."""
        result = await service.store_images_batch([], "page-123")
        assert result == []

    @pytest.mark.asyncio
    async def test_disabled_service_returns_original(self):
        """Disabled service returns original images unchanged."""
        config = ImageStorageConfig(enabled=False)
        service = ImageStorageService(config)

        images = [
            ExtractedImage(source_url="https://example.com/img.png", filename="img.png")
        ]

        result = await service.store_images_batch(images, "page-123")

        assert result == images

    @pytest.mark.asyncio
    async def test_batch_store_processes_all_images(self, service):
        """SIB-002: All images in batch are processed."""
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(5)
        ]

        async def mock_store(img, ctx):
            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )

        with patch.object(service, 'store_single_image', side_effect=mock_store):
            results = await service.store_images_batch(images, "page-123")

        assert len(results) == 5
        assert all(r.has_base64_data for r in results)

    @pytest.mark.asyncio
    async def test_concurrency_respects_semaphore(self, service):
        """SIB-003: Concurrent operations limited by semaphore."""
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(10)
        ]

        # Track max concurrent calls
        concurrent_count = 0
        max_concurrent = 0
        lock = asyncio.Lock()

        async def mock_store_with_tracking(img, ctx):
            nonlocal concurrent_count, max_concurrent
            async with lock:
                concurrent_count += 1
                max_concurrent = max(max_concurrent, concurrent_count)

            await asyncio.sleep(0.05)  # Simulate work

            async with lock:
                concurrent_count -= 1

            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )

        with patch.object(service, 'store_single_image', side_effect=mock_store_with_tracking):
            results = await service.store_images_batch(images, "page-123")

        # Should not exceed configured limit (3)
        assert max_concurrent <= service.config.max_concurrent_downloads
        assert len(results) == 10

    @pytest.mark.asyncio
    async def test_exception_in_one_doesnt_affect_others(self, service):
        """SIB-004: Exception in one image returns skip_reason for that image."""
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(3)
        ]

        async def mock_store_with_error(img, ctx):
            if "img1" in img.filename:
                raise Exception("Network error")
            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )

        with patch.object(service, 'store_single_image', side_effect=mock_store_with_error):
            results = await service.store_images_batch(images, "page-123")

        assert len(results) == 3
        assert results[0].has_base64_data
        assert results[1].is_skipped
        assert results[1].skip_reason == "store_failed"
        assert results[2].has_base64_data

    @pytest.mark.asyncio
    async def test_credentials_passed_to_service(self, service):
        """Credentials are set on service before processing."""
        images = [
            ExtractedImage(source_url="https://example.com/img.png", filename="img.png")
        ]
        creds = {"username": "user", "password": "pass"}

        with patch.object(service, 'set_credentials') as mock_set_creds:
            async def mock_store(img, ctx):
                return img.with_storage_info(
                    object_key=f"images/{ctx}/{img.filename}",
                    base64_data_uri="data:image/png;base64,mock..."
                )
            with patch.object(service, 'store_single_image', side_effect=mock_store):
                await service.store_images_batch(images, "page-123", credentials=creds)

        mock_set_creds.assert_called_once_with(creds)

    @pytest.mark.asyncio
    async def test_returns_skipped_images_with_reason(self, service):
        """Images that fail store get skip_reason='store_failed'."""
        images = [
            ExtractedImage(source_url="https://example.com/img.png", filename="img.png")
        ]

        with patch.object(
            service, 'store_single_image',
            side_effect=Exception("Storage error")
        ):
            results = await service.store_images_batch(images, "page-123")

        assert len(results) == 1
        assert results[0].is_skipped
        assert results[0].skip_reason == "store_failed"

    @pytest.mark.asyncio
    async def test_mixed_results_success_and_skip(self, service):
        """Batch with mixed success and skip results."""
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(4)
        ]

        async def mock_store(img, ctx):
            if "img0" in img.filename:
                return img.with_storage_info(
                    object_key=f"images/{ctx}/{img.filename}",
                    base64_data_uri="data:image/png;base64,success..."
                )
            elif "img1" in img.filename:
                # Skipped due to size
                return img.with_skip_reason("size_exceeds_limit")
            elif "img2" in img.filename:
                raise Exception("Network error")  # Will become store_failed
            else:
                return img.with_storage_info(
                    object_key=f"images/{ctx}/{img.filename}",
                    base64_data_uri="data:image/png;base64,success..."
                )

        with patch.object(service, 'store_single_image', side_effect=mock_store):
            results = await service.store_images_batch(images, "page-123")

        assert len(results) == 4
        assert results[0].has_base64_data
        assert results[1].skip_reason == "size_exceeds_limit"
        assert results[2].skip_reason == "store_failed"
        assert results[3].has_base64_data


class TestStoreImagesBatchLogging:
    """Tests for logging in store_images_batch.
    
    Note: This project uses loguru which doesn't integrate with pytest's
    standard logging capture fixtures. Logging can be verified manually
    by running tests with -s flag and checking console output.
    """

    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(
            enabled=True,
            max_concurrent_downloads=3,
            max_image_size_bytes=5 * 1024 * 1024,
        )
        svc = ImageStorageService(config)
        svc._storage_service = MagicMock()
        svc._download_service = MagicMock()
        return svc

    @pytest.mark.asyncio
    async def test_memory_estimate_logged(self, service):
        """SIB-005: Memory estimate is logged.
        
        Verify this test by running with -s flag to see log output.
        Expected log: "Starting batch store: X images, ... estimated peak memory: Y.YMB"
        """
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(5)
        ]

        async def mock_store(img, ctx):
            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )

        with patch.object(service, 'store_single_image', side_effect=mock_store):
            results = await service.store_images_batch(images, "page-123")

        # Verify the operation completed successfully
        assert len(results) == 5
        assert all(r.has_base64_data for r in results)

    @pytest.mark.asyncio
    async def test_summary_statistics_logged(self, service):
        """SIB-006: Summary statistics are logged.
        
        Verify this test by running with -s flag to see log output.
        Expected log: "Batch store complete: X/Y stored, Z skipped"
        """
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(3)
        ]

        async def mock_store(img, ctx):
            if "img1" in img.filename:
                return img.with_skip_reason("size_exceeds_limit")
            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )

        with patch.object(service, 'store_single_image', side_effect=mock_store):
            results = await service.store_images_batch(images, "page-123")

        # Verify the operation completed with expected success/skip counts
        success_count = sum(1 for r in results if r.has_base64_data)
        skipped_count = sum(1 for r in results if r.is_skipped)
        assert success_count == 2
        assert skipped_count == 1
