"""
Unit Tests for Size Limit Enforcement on Image Downloads.

Tests cover:
- SL-001: Oversized image returns original unchanged
- SL-002: Image at exact size limit succeeds
- SL-003: Size check skipped when disabled
- SL-004: _get_object_size returns correct size
- SL-005: _get_object_size returns None on error
- SL-006: Batch with mixed sizes
- SL-007: Memory calculation

Run with:
    pytest qm_app/services/storage/tests/test_image_download_size_limits.py -v

Design Reference:
    qm_app/services/storage/docs/IMAGE_STORAGE_ENHANCEMENT_TDD_PLAN.md - Section 5.2.4
"""

import pytest
from unittest.mock import MagicMock, patch

from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ExtractedImage, ImageStorageConfig


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def config_with_small_limit():
    """Config with 1KB size limit for testing."""
    return ImageStorageConfig(
        enabled=True,
        max_image_size_bytes=1024,  # 1KB limit for testing
        enforce_size_on_download=True,
        cache_enabled=False,
    )


@pytest.fixture
def config_without_size_check():
    """Config with size check disabled."""
    return ImageStorageConfig(
        enabled=True,
        max_image_size_bytes=1024,
        enforce_size_on_download=False,  # Disabled
        cache_enabled=False,
    )


@pytest.fixture
def mock_storage():
    """Create mock MinIO storage service."""
    storage = MagicMock()
    storage.bucket_name = 'test-bucket'
    storage.get_data_uri.return_value = 'data:image/png;base64,iVBORw0KGgo='
    return storage


# =============================================================================
# Size Limit Enforcement Tests
# =============================================================================


class TestImageDownloadSizeLimits:
    """Test size limit enforcement on download."""

    @pytest.mark.asyncio
    async def test_sl001_download_rejects_oversized_image(self, config_with_small_limit, mock_storage):
        """SL-001: Oversized image returns original unchanged."""
        service = ImageStorageService(config_with_small_limit)
        service._storage_service = mock_storage

        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="large.png",
            object_key="images/page-123/large.png",
        )

        # Mock size check to return 2KB (over 1KB limit)
        with patch.object(service, '_get_object_size', return_value=2048):
            result = await service.download_from_storage(image)

        # Original returned, no base64
        assert result.base64_data_uri is None
        assert result.object_key == image.object_key  # Preserved
        mock_storage.get_data_uri.assert_not_called()  # Should not download

    @pytest.mark.asyncio
    async def test_sl002_download_accepts_image_at_limit(self, config_with_small_limit, mock_storage):
        """SL-002: Image exactly at size limit succeeds."""
        service = ImageStorageService(config_with_small_limit)
        service._storage_service = mock_storage

        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="exact.png",
            object_key="images/page-123/exact.png",
        )

        # Mock size check to return exactly 1KB (at limit)
        with patch.object(service, '_get_object_size', return_value=1024):
            result = await service.download_from_storage(image)

        assert result.base64_data_uri is not None
        mock_storage.get_data_uri.assert_called_once()

    @pytest.mark.asyncio
    async def test_sl003_download_skips_size_check_when_disabled(self, config_without_size_check, mock_storage):
        """SL-003: Size check skipped when enforce_size_on_download=False."""
        service = ImageStorageService(config_without_size_check)
        service._storage_service = mock_storage

        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="large.png",
            object_key="images/page-123/large.png",
        )

        # Size check should not be called
        with patch.object(service, '_get_object_size') as mock_size:
            result = await service.download_from_storage(image)

        mock_size.assert_not_called()
        assert result.base64_data_uri is not None

    def test_sl004_get_object_size_returns_correct_size(self, config_with_small_limit, mock_storage):
        """SL-004: _get_object_size returns correct size."""
        service = ImageStorageService(config_with_small_limit)
        service._storage_service = mock_storage

        # Mock stat_object to return size
        mock_stat = MagicMock()
        mock_stat.size = 5000
        mock_storage.client.stat_object.return_value = mock_stat

        result = service._get_object_size("images/test.png")

        assert result == 5000
        mock_storage.client.stat_object.assert_called_once_with(
            mock_storage.bucket_name,
            "images/test.png"
        )

    def test_sl005_get_object_size_returns_none_on_error(self, config_with_small_limit, mock_storage):
        """SL-005: _get_object_size returns None on error."""
        service = ImageStorageService(config_with_small_limit)
        service._storage_service = mock_storage

        # Mock stat_object to raise exception
        mock_storage.client.stat_object.side_effect = Exception("Object not found")

        result = service._get_object_size("images/missing.png")

        assert result is None

    @pytest.mark.asyncio
    async def test_sl006_batch_with_mixed_sizes(self, config_with_small_limit, mock_storage):
        """SL-006: Mixed sizes - over-limit images unchanged, others downloaded."""
        service = ImageStorageService(config_with_small_limit)
        service._storage_service = mock_storage

        images = [
            ExtractedImage(
                source_url="https://example.com/small.png",
                filename="small.png",
                object_key="images/page-123/small.png",
            ),
            ExtractedImage(
                source_url="https://example.com/large.png",
                filename="large.png",
                object_key="images/page-123/large.png",
            ),
        ]

        # Mock size check - first is under limit, second is over
        def mock_get_size(object_key):
            if "small" in object_key:
                return 500  # Under 1KB limit
            return 2048  # Over limit

        with patch.object(service, '_get_object_size', side_effect=mock_get_size):
            results = await service.download_from_storage_batch(images)

        assert len(results) == 2
        # First should have base64 (under limit)
        assert results[0].has_base64_data is True
        # Second should not (over limit)
        assert results[1].has_base64_data is False


# =============================================================================
# Memory Calculation Tests
# =============================================================================


class TestMemoryCalculation:
    """Test memory calculation methods."""

    def test_sl007_memory_calculation(self):
        """SL-007: Verify batch memory calculation."""
        config = ImageStorageConfig(
            max_image_size_bytes=5 * 1024 * 1024,  # 5MB
            max_concurrent_downloads=5,
        )

        # 5MB * 1.34 * 5 = ~33.5MB
        # Use approximate comparison due to floating point precision
        expected = int(5 * 1024 * 1024 * 1.34 * 5)
        actual = config.calculate_batch_memory_usage(5)

        # Allow for small rounding differences (within 0.1%)
        assert abs(actual - expected) <= max(1, expected * 0.001)

    def test_memory_calculation_single_image(self):
        """Memory calculation for single image."""
        config = ImageStorageConfig(
            max_image_size_bytes=1024 * 1024,  # 1MB
        )

        # 1MB * 1.34 * 1 = ~1.34MB
        expected = int(1024 * 1024 * 1.34)
        actual = config.calculate_batch_memory_usage(1)

        assert actual == expected

    def test_max_image_size_with_base64_overhead(self):
        """Test base64 overhead property."""
        config = ImageStorageConfig(
            max_image_size_bytes=1000,  # 1000 bytes
        )

        # 1000 * 1.34 = 1340
        assert config.max_image_size_with_base64_overhead == 1340

    def test_cache_ttl_seconds_calculation(self):
        """Test cache TTL calculation from presigned URL expiry."""
        config = ImageStorageConfig(
            presigned_url_expiry_hours=0.5,  # 30 minutes
        )

        # 0.5 hours * 3600 = 1800 seconds
        assert config.cache_ttl_seconds == 1800

        config2 = ImageStorageConfig(
            presigned_url_expiry_hours=2.0,  # 2 hours
        )

        assert config2.cache_ttl_seconds == 7200
