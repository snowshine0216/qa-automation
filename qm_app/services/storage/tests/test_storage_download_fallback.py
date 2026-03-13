"""
Tests for _try_storage_download_with_fallback helper.

Test IDs:
- TSF-001: Storage download succeeds with base64
- TSF-002: Storage download returns image without base64
- TSF-003: should_cache_on_success=True caches on success
- TSF-004: should_cache_on_success=False does not cache
- TSF-005: Cache HIT + Storage HIT but download returns empty base64

Run with:
    pytest qm_app/services/storage/tests/test_storage_download_fallback.py -v
"""

import pytest
from unittest.mock import patch, MagicMock

from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig, ExtractedImage


class TestTryStorageDownloadWithFallback:
    """
    Tests for _try_storage_download_with_fallback helper.

    This helper is critical for the DRY refactoring and must correctly
    handle all fallback scenarios identified in the review.
    """

    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(enabled=True, cache_enabled=True)
        svc = ImageStorageService(config)
        svc._storage_service = MagicMock()
        return svc

    @pytest.mark.asyncio
    async def test_storage_download_success_returns_no_fallback(self, service):
        """TSF-001: Successful storage download returns (result, False)."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        successful_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            base64_data_uri="data:image/png;base64,iVBOR..."
        )

        with patch.object(
            service, 'download_from_storage',
            return_value=successful_image
        ):
            result, should_fallback = await service._try_storage_download_with_fallback(
                image=image,
                object_key="images/page-123/abc123_test.png",
                context_id="page-123",
                filename="test.png",
                source="cache",
                should_cache_on_success=False,
            )

        assert should_fallback is False
        assert result is not None
        assert result.has_base64_data is True
        assert result.base64_data_uri == "data:image/png;base64,iVBOR..."

    @pytest.mark.asyncio
    async def test_storage_download_no_base64_triggers_fallback(self, service):
        """TSF-002: Storage download without base64 triggers fallback."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        # Storage returns image WITHOUT base64_data_uri (simulates download failure)
        failed_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            # base64_data_uri is NOT set
        )

        with patch.object(
            service, 'download_from_storage',
            return_value=failed_image
        ):
            result, should_fallback = await service._try_storage_download_with_fallback(
                image=image,
                object_key="images/page-123/abc123_test.png",
                context_id="page-123",
                filename="test.png",
                source="s3",
                should_cache_on_success=False,
            )

        assert should_fallback is True
        assert result is None

    @pytest.mark.asyncio
    async def test_caches_on_success_when_flag_set(self, service):
        """TSF-003: Caches object key when should_cache_on_success=True."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        successful_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            base64_data_uri="data:image/png;base64,iVBOR..."
        )

        with patch.object(service, 'download_from_storage', return_value=successful_image):
            with patch.object(service, '_cache_object_key') as mock_cache:
                result, should_fallback = await service._try_storage_download_with_fallback(
                    image=image,
                    object_key="images/page-123/abc123_test.png",
                    context_id="page-123",
                    filename="test.png",
                    source="s3",
                    should_cache_on_success=True,  # Should cache
                )

        assert should_fallback is False
        mock_cache.assert_called_once_with(
            "images/page-123/abc123_test.png",
            "page-123",
            "test.png"
        )

    @pytest.mark.asyncio
    async def test_does_not_cache_when_flag_not_set(self, service):
        """TSF-004: Does not cache when should_cache_on_success=False."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        successful_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            base64_data_uri="data:image/png;base64,iVBOR..."
        )

        with patch.object(service, 'download_from_storage', return_value=successful_image):
            with patch.object(service, '_cache_object_key') as mock_cache:
                result, should_fallback = await service._try_storage_download_with_fallback(
                    image=image,
                    object_key="images/page-123/abc123_test.png",
                    context_id="page-123",
                    filename="test.png",
                    source="cache",
                    should_cache_on_success=False,  # Should NOT cache
                )

        assert should_fallback is False
        mock_cache.assert_not_called()

    @pytest.mark.asyncio
    async def test_cache_hit_storage_hit_but_download_empty_base64(self, service):
        """
        TSF-005: CRITICAL FALLBACK SCENARIO

        Per review: "Explicitly testing the 'Cache says yes, Storage says yes,
        but Download fails' scenario requires careful mocking of
        download_from_storage to return an image *without* base64 data."

        This test verifies the helper correctly signals fallback when:
        1. Cache lookup succeeded (found object_key)
        2. S3 object exists (storage_service.file_exists = True)
        3. But download_from_storage returns image WITHOUT base64_data_uri

        The fallback mechanism must trigger source download in this case.
        """
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        # CRITICAL: Storage download returns image with object_key but NO base64
        # This simulates: object exists in S3 but retrieval failed (corrupted, network issue, etc.)
        storage_hit_but_download_failed = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            minio_url="https://minio.example.com/...",  # URL exists
            # base64_data_uri is NOT set - this is the failure condition
        )

        with patch.object(
            service, 'download_from_storage',
            return_value=storage_hit_but_download_failed
        ):
            result, should_fallback = await service._try_storage_download_with_fallback(
                image=image,
                object_key="images/page-123/abc123_test.png",
                context_id="page-123",
                filename="test.png",
                source="cache",  # Simulating cache hit scenario
                should_cache_on_success=False,
            )

        # CRITICAL ASSERTION: Must trigger fallback
        assert should_fallback is True, (
            "Fallback should be triggered when storage download succeeds "
            "but base64_data_uri is not populated"
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_does_not_cache_on_failure(self, service):
        """Cache is not updated when download fails (fallback triggered)."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        # Download fails - no base64
        failed_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
        )

        with patch.object(service, 'download_from_storage', return_value=failed_image):
            with patch.object(service, '_cache_object_key') as mock_cache:
                result, should_fallback = await service._try_storage_download_with_fallback(
                    image=image,
                    object_key="images/page-123/abc123_test.png",
                    context_id="page-123",
                    filename="test.png",
                    source="s3",
                    should_cache_on_success=True,  # Would cache if successful
                )

        assert should_fallback is True
        mock_cache.assert_not_called()  # Should NOT cache on failure

    @pytest.mark.asyncio
    async def test_source_parameter_used_in_logging(self, service):
        """The source parameter is used for logging purposes."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        successful_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            base64_data_uri="data:image/png;base64,iVBOR..."
        )

        # Test with different source values
        for source in ["cache", "s3"]:
            with patch.object(service, 'download_from_storage', return_value=successful_image):
                result, should_fallback = await service._try_storage_download_with_fallback(
                    image=image,
                    object_key="images/page-123/abc123_test.png",
                    context_id="page-123",
                    filename="test.png",
                    source=source,
                    should_cache_on_success=False,
                )

            assert should_fallback is False
            assert result is not None


class TestStorageFirstPatternIntegration:
    """Integration tests for the storage-first pattern in store_single_image."""

    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(
            enabled=True,
            cache_enabled=True,
            object_key_prefix="test-images",
            max_image_size_bytes=5 * 1024 * 1024,
        )
        svc = ImageStorageService(config)
        svc._storage_service = MagicMock()
        svc._download_service = MagicMock()
        svc._download_service.auth = None
        return svc

    @pytest.mark.asyncio
    async def test_cache_hit_success_path(self, service):
        """Cache hit with successful storage download returns without source download."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        # Mock cache hit
        with patch.object(
            service, '_get_cached_object_key',
            return_value="test-images/page-123/abc123_test.png"
        ):
            # Mock successful storage download
            with patch.object(
                service, 'download_from_storage',
                return_value=image.with_storage_info(
                    object_key="test-images/page-123/abc123_test.png",
                    base64_data_uri="data:image/png;base64,cached..."
                )
            ):
                # download_from_source should NOT be called
                with patch.object(service, 'download_from_source') as mock_source:
                    result = await service.store_single_image(image, "page-123")

        assert result.has_base64_data
        mock_source.assert_not_called()

    @pytest.mark.asyncio
    async def test_cache_hit_but_storage_fails_falls_back(self, service):
        """Cache hit but storage download fails -> falls back to source."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        # Mock cache hit
        with patch.object(
            service, '_get_cached_object_key',
            return_value="test-images/page-123/abc123_test.png"
        ):
            # Mock failed storage download (no base64)
            with patch.object(
                service, 'download_from_storage',
                return_value=image.with_storage_info(
                    object_key="test-images/page-123/abc123_test.png",
                    # No base64 - simulates failure
                )
            ):
                # Should fall back to source
                with patch.object(
                    service, 'download_from_source',
                    return_value=(b'fresh_bytes', None)
                ):
                    service._download_service.detect_mime_type.return_value = 'image/png'
                    service._storage_service.get_presigned_url.return_value = 'https://minio/url'

                    result = await service.store_single_image(image, "page-123")

        assert result.has_base64_data  # Got data from source
