"""
Integration Tests for Redis Cache in ImageStorageService.

Tests cover:
- HP-004: store_single_image caches object key
- HP-005: _get_cached_object_key retrieves correct key
- HP-008: _cache_object_key uses deterministic hash (UPDATED)
- NP-004: Redis unavailable returns False
- NP-005: Cache disabled skips Redis
- NP-006: Cache miss returns None
- EC-004: TTL matches presigned URL expiry

BREAKING CHANGE: Cache now uses deterministic hash instead of generate_cache_key
BREAKING CHANGE: _get_or_download_image removed, replaced by storage-first pattern

Run with:
    pytest qm_app/services/storage/tests/test_image_cache_integration.py -v

Design Reference:
    qm_app/services/storage/docs/IMAGE_STORAGE_REFACTOR_TDD_PLAN.md
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock

from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ExtractedImage, ImageStorageConfig


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def config_with_cache():
    """Config with caching enabled."""
    return ImageStorageConfig(
        enabled=True,
        cache_enabled=True,
        cache_key_prefix='test_img',
        presigned_url_expiry_hours=0.5,  # 30 minutes
    )


@pytest.fixture
def config_without_cache():
    """Config with caching disabled."""
    return ImageStorageConfig(
        enabled=True,
        cache_enabled=False,
    )


@pytest.fixture
def mock_storage():
    """Create mock MinIO storage service."""
    storage = MagicMock()
    storage.bucket_name = 'test-bucket'
    storage.save_file.return_value = 'object/key'
    storage.get_presigned_url.return_value = 'https://minio/presigned-url'
    storage.get_data_uri.return_value = 'data:image/png;base64,iVBOR='
    storage.file_exists.return_value = False
    return storage


@pytest.fixture
def mock_download():
    """Create mock image download service."""
    download = MagicMock()
    download.download_image = AsyncMock(return_value=b'\x89PNG\r\n\x1a\n')
    download.detect_mime_type.return_value = 'image/png'
    return download


@pytest.fixture
def service_with_cache(config_with_cache, mock_storage, mock_download):
    """Create service with cache enabled."""
    svc = ImageStorageService(config_with_cache)
    svc._storage_service = mock_storage
    svc._download_service = mock_download
    return svc


@pytest.fixture
def service_without_cache(config_without_cache, mock_storage, mock_download):
    """Create service with cache disabled."""
    svc = ImageStorageService(config_without_cache)
    svc._storage_service = mock_storage
    svc._download_service = mock_download
    return svc


# =============================================================================
# Cache Configuration Tests
# =============================================================================


class TestCacheConfiguration:
    """Test cache configuration properties."""

    def test_ec004_cache_ttl_matches_presigned_url_expiry(self, config_with_cache):
        """EC-004: Cache TTL equals presigned URL expiry time."""
        expected_ttl = int(config_with_cache.presigned_url_expiry_hours * 3600)
        assert config_with_cache.cache_ttl_seconds == expected_ttl
        assert expected_ttl == 1800  # 30 minutes in seconds

    def test_cache_key_prefix_configurable(self):
        """Cache key prefix is configurable."""
        config = ImageStorageConfig(
            cache_key_prefix='custom_prefix',
        )
        assert config.cache_key_prefix == 'custom_prefix'


# =============================================================================
# Cache Object Key Tests - UPDATED for Deterministic Hash
# =============================================================================


class TestCacheObjectKey:
    """Test _cache_object_key method with deterministic hash."""

    def test_hp008_uses_deterministic_hash(self, service_with_cache):
        """HP-008: _cache_object_key uses _generate_deterministic_hash."""
        with patch('qm_app.services.storage.image_storage_service.logger'):
            with patch(
                'qm_app.services.cache_service.cache_utils.safe_cache_set',
                return_value=True
            ) as mock_set:
                result = service_with_cache._cache_object_key(
                    object_key='images/page-123/test.png',
                    context_id='page-123',
                    filename='test.png',
                )

                # Verify safe_cache_set was called with deterministic hash key
                mock_set.assert_called_once()
                # safe_cache_set is called with positional args: (key, value, timeout=...)
                call_args = mock_set.call_args.args
                cache_key = call_args[0]
                # Key should be cache_prefix:deterministic_hash
                assert cache_key.startswith('test_img:')
                assert len(cache_key.split(':')[1]) == 12  # Hash is 12 chars
                assert result is True

    def test_np004_redis_unavailable_returns_false(self, service_with_cache):
        """NP-004: Redis unavailable returns False."""
        with patch('qm_app.services.storage.image_storage_service.logger'):
            with patch(
                'qm_app.services.cache_service.cache_utils.safe_cache_set',
                return_value=False
            ):
                result = service_with_cache._cache_object_key(
                    object_key='images/page-123/test.png',
                    context_id='page-123',
                    filename='test.png',
                )

                assert result is False

    def test_np005_cache_disabled_skips_redis(self, service_without_cache):
        """NP-005: Cache disabled returns False without Redis call."""
        with patch(
            'qm_app.services.cache_service.cache_utils.safe_cache_set'
        ) as mock_set:
            result = service_without_cache._cache_object_key(
                object_key='images/page-123/test.png',
                context_id='page-123',
                filename='test.png',
            )

            mock_set.assert_not_called()
            assert result is False

    def test_deterministic_hash_consistency(self, service_with_cache):
        """Same inputs always produce the same hash."""
        hash1 = service_with_cache._generate_deterministic_hash('page-123', 'test.png')
        hash2 = service_with_cache._generate_deterministic_hash('page-123', 'test.png')
        assert hash1 == hash2
        assert len(hash1) == 12


# =============================================================================
# Get Cached Object Key Tests
# =============================================================================


class TestGetCachedObjectKey:
    """Test _get_cached_object_key method."""

    def test_hp005_retrieves_correct_key(self, service_with_cache):
        """HP-005: Retrieve cached key returns correct object key."""
        with patch('qm_app.services.storage.image_storage_service.logger'):
            with patch(
                'qm_app.services.cache_service.cache_utils.safe_cache_get',
                return_value='images/page-123/test.png'
            ):
                result = service_with_cache._get_cached_object_key(
                    context_id='page-123',
                    filename='test.png',
                )

                assert result == 'images/page-123/test.png'

    def test_np006_cache_miss_returns_none(self, service_with_cache):
        """NP-006: Cache miss returns None."""
        with patch('qm_app.services.storage.image_storage_service.logger'):
            with patch(
                'qm_app.services.cache_service.cache_utils.safe_cache_get',
                return_value=None
            ):
                result = service_with_cache._get_cached_object_key(
                    context_id='page-123',
                    filename='missing.png',
                )

                assert result is None

    def test_cache_disabled_returns_none(self, service_without_cache):
        """Cache disabled returns None without Redis call."""
        with patch(
            'qm_app.services.cache_service.cache_utils.safe_cache_get'
        ) as mock_get:
            result = service_without_cache._get_cached_object_key(
                context_id='page-123',
                filename='test.png',
            )

            mock_get.assert_not_called()
            assert result is None


# =============================================================================
# Storage-First Pattern Tests (replaces _get_or_download_image)
# =============================================================================


class TestStorageFirstPattern:
    """Test the storage-first pattern that replaced _get_or_download_image."""

    @pytest.mark.asyncio
    async def test_cache_hit_triggers_storage_download(self, service_with_cache, mock_storage):
        """Cache hit triggers download from storage."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        with patch('qm_app.services.storage.image_storage_service.logger'):
            with patch.object(
                service_with_cache,
                '_get_cached_object_key',
                return_value='images/page-123/test.png'
            ):
                with patch.object(
                    service_with_cache,
                    'download_from_storage',
                    return_value=image.with_storage_info(
                        object_key='images/page-123/test.png',
                        base64_data_uri='data:image/png;base64,test='
                    )
                ) as mock_download:
                    result = await service_with_cache.store_single_image(image, 'page-123')

                    mock_download.assert_called_once()
                    assert result.has_base64_data is True

    @pytest.mark.asyncio
    async def test_cache_miss_checks_storage_directly(self, service_with_cache, mock_storage):
        """Cache miss checks MinIO directly."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        with patch('qm_app.services.storage.image_storage_service.logger'):
            with patch.object(
                service_with_cache,
                '_get_cached_object_key',
                return_value=None  # Cache miss
            ):
                # MinIO doesn't have it either
                mock_storage.file_exists.return_value = False
                result = await service_with_cache.store_single_image(image, 'page-123')

                # Should have stored the image
                assert result.is_stored is True


# =============================================================================
# Store Integration Tests
# =============================================================================


class TestStoreCacheIntegration:
    """Test cache integration with store operations."""

    @pytest.mark.asyncio
    async def test_hp004_store_image_caches_object_key(self, service_with_cache, mock_storage):
        """HP-004: Storing an image caches the object key."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        # Ensure cache miss and storage miss to trigger full store flow
        mock_storage.file_exists.return_value = False

        with patch('qm_app.services.storage.image_storage_service.logger'):
            with patch.object(
                service_with_cache,
                '_get_cached_object_key',
                return_value=None
            ):
                with patch.object(
                    service_with_cache,
                    '_cache_object_key',
                    return_value=True
                ) as mock_cache:
                    result = await service_with_cache.store_single_image(image, "page-123")

                    mock_cache.assert_called_once()
                    assert result.is_stored is True

    @pytest.mark.asyncio
    async def test_store_without_cache_skips_redis(self, service_without_cache, mock_storage):
        """Cache disabled skips Redis operations during store."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        mock_storage.file_exists.return_value = False

        with patch('qm_app.services.storage.image_storage_service.logger'):
            with patch(
                'qm_app.services.cache_service.cache_utils.safe_cache_set'
            ) as mock_set:
                result = await service_without_cache.store_single_image(image, "page-123")

                mock_set.assert_not_called()
                assert result.is_stored is True
