"""
Unit Tests for ImageStorageService.

Tests cover:
- Configuration loading from YAML
- Single image storage
- Batch image storage with concurrency
- Base64 data URI generation
- Error handling and graceful fallback
- Object key building and sanitization

Run with:
    pytest qm_app/services/storage/tests/test_image_storage_service.py -v

Design Reference:
    qm_app/services/confluence_service/docs/IMAGE_STORAGE_SERVICE_TDD_PLAN.md - Section 6.1
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ExtractedImage, ImageStorageConfig
from qm_app.services.storage.utils import build_object_key, generate_base64_data_uri


# =============================================================================
# Pure Function Tests
# =============================================================================


class TestGenerateBase64DataUri:
    """Tests for generate_base64_data_uri function."""

    def test_png_image(self):
        """Test base64 encoding of PNG image bytes."""
        # PNG header bytes (simplified)
        image_bytes = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
        result = generate_base64_data_uri(image_bytes, 'image/png')

        assert result.startswith('data:image/png;base64,')
        # Verify it contains valid base64
        import base64
        base64_part = result.split(',')[1]
        decoded = base64.b64decode(base64_part)
        assert decoded == image_bytes

    def test_jpeg_image(self):
        """Test base64 encoding of JPEG image bytes."""
        image_bytes = b'\xFF\xD8\xFF\xE0\x00\x10JFIF'
        result = generate_base64_data_uri(image_bytes, 'image/jpeg')

        assert result.startswith('data:image/jpeg;base64,')

    def test_empty_bytes(self):
        """Test with empty image bytes."""
        result = generate_base64_data_uri(b'', 'image/png')
        assert result == 'data:image/png;base64,'


class TestBuildObjectKey:
    """Tests for build_object_key function."""

    def test_basic_key_format(self):
        """Test object key format with basic inputs."""
        ts = datetime(2026, 1, 23, 12, 30, 45, 123456)
        result = build_object_key(
            prefix='confluence-images',
            context_id='page-123',
            filename='screenshot.png',
            timestamp=ts
        )

        assert result.startswith('confluence-images/page-123/')
        assert 'screenshot.png' in result
        assert '20260123_123045' in result

    def test_sanitizes_special_characters(self):
        """Test that special characters are sanitized."""
        result = build_object_key(
            prefix='images',
            context_id='page/with\\spaces and!special@chars',
            filename='my file (1).png',
        )

        # Should not contain problematic characters
        assert '/' not in result.split('/')[-1]  # filename part
        assert '\\' not in result
        assert ' ' not in result

    def test_uses_current_time_if_none(self):
        """Test that current time is used when timestamp is None."""
        result = build_object_key(
            prefix='images',
            context_id='context',
            filename='file.png',
        )

        assert 'images/context/' in result
        # Should have a timestamp format
        parts = result.split('/')
        assert len(parts) == 3

    def test_handles_none_filename(self):
        """Test fallback when filename is None."""
        result = build_object_key(
            prefix='images',
            context_id='ctx',
            filename=None,
        )

        assert 'image' in result


# =============================================================================
# Configuration Tests
# =============================================================================


class TestImageStorageConfig:
    """Tests for ImageStorageConfig."""

    def test_default_values(self):
        """Test default configuration values."""
        config = ImageStorageConfig()

        assert config.enabled is True
        assert config.bucket_name == 'tmp-images'
        assert config.object_key_prefix == 'images'
        assert config.ttl_minutes == 30
        assert config.presigned_url_expiry_hours == 0.5
        assert config.max_concurrent_downloads == 5
        assert config.max_image_size_bytes == 5 * 1024 * 1024

    def test_from_yaml_section_with_values(self):
        """Test loading from YAML section."""
        yaml_config = {
            'enabled': True,
            'bucket_name': 'custom-bucket',
            'ttl_minutes': 60,
            'presigned_url_expiry_hours': 2.0,
            'max_concurrent_downloads': 10,
            'max_image_size_bytes': 10 * 1024 * 1024,
        }

        config = ImageStorageConfig.from_yaml_section(yaml_config, 'test-prefix')

        assert config.enabled is True
        assert config.bucket_name == 'custom-bucket'
        assert config.object_key_prefix == 'test-prefix'
        assert config.ttl_minutes == 60
        assert config.presigned_url_expiry_hours == 2.0
        assert config.max_concurrent_downloads == 10

    def test_presigned_url_expiry_capped_at_168_hours(self):
        """Test that presigned URL expiry is capped at 168 hours (7 days)."""
        yaml_config = {
            'presigned_url_expiry_hours': 200  # Over the limit
        }

        config = ImageStorageConfig.from_yaml_section(yaml_config, 'test')

        assert config.presigned_url_expiry_hours == 168

    def test_from_yaml_section_with_empty_dict(self):
        """Test loading from empty YAML section uses defaults."""
        config = ImageStorageConfig.from_yaml_section({}, 'prefix')

        assert config.enabled is True
        assert config.bucket_name == 'tmp-images'
        assert config.object_key_prefix == 'prefix'

    def test_for_confluence_factory(self):
        """Test Confluence factory method - returns hardcoded config."""
        # Confluence factory returns hardcoded config, doesn't use config_service
        config = ImageStorageConfig.for_confluence()

        assert config.bucket_name == 'confluence-tmp-images'
        assert config.object_key_prefix == 'confluence-images'
        assert config.cache_enabled is True
        assert config.cache_key_prefix == 'confluence_img'

    def test_for_jira_factory(self):
        """Test Jira factory method."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            'image_storage': {
                'enabled': True,
                'bucket_name': 'jira-tmp-images',
            }
        }

        config = ImageStorageConfig.for_jira(mock_config_service)

        assert config.bucket_name == 'jira-tmp-images'
        assert config.object_key_prefix == 'jira-images'
        mock_config_service.get_config.assert_called_once_with('jira_service')


# =============================================================================
# Service Tests
# =============================================================================


class TestImageStorageService:
    """Tests for ImageStorageService."""

    @pytest.fixture
    def mock_storage(self):
        """Create mock MinIO storage service."""
        storage = MagicMock()
        storage.save_file.return_value = 'object/key'
        storage.get_presigned_url.return_value = 'https://minio/presigned-url'
        return storage

    @pytest.fixture
    def mock_download(self):
        """Create mock image download service."""
        download = MagicMock()
        download.download_image = AsyncMock(return_value=b'\x89PNG\r\n\x1a\n')
        download.detect_mime_type.return_value = 'image/png'
        return download

    @pytest.fixture
    def service(self, mock_storage, mock_download):
        """Create ImageStorageService with mocked dependencies."""
        config = ImageStorageConfig(
            enabled=True,
            bucket_name='test-bucket',
            object_key_prefix='test-images',
        )
        svc = ImageStorageService(config)
        svc._storage_service = mock_storage
        svc._download_service = mock_download
        return svc

    @pytest.mark.asyncio
    async def test_store_single_image_success(self, service, mock_storage, mock_download):
        """Test successful single image storage."""
        image = ExtractedImage(
            source_url='https://example.com/image.png',
            filename='image.png',
            alt_text='Test image',
        )

        result = await service.store_single_image(image, 'page-123')

        assert result.is_stored
        assert result.source_url == image.source_url
        assert result.filename == image.filename
        assert result.alt_text == image.alt_text
        assert result.minio_url == 'https://minio/presigned-url'
        assert result.base64_data_uri.startswith('data:image/png;base64,')
        assert result.object_key is not None
        assert result.stored_at is not None
        assert result.expires_at is not None

    @pytest.mark.asyncio
    async def test_store_single_image_download_failure(self, service, mock_download):
        """Test graceful fallback when download fails."""
        mock_download.download_image = AsyncMock(return_value=None)

        image = ExtractedImage(
            source_url='https://example.com/missing.png',
            filename='missing.png',
        )

        result = await service.store_single_image(image, 'page-123')

        # Should return image with skip_reason (not stored)
        assert not result.is_stored
        assert result.is_skipped is True
        assert result.skip_reason == 'download_failed'

    @pytest.mark.asyncio
    async def test_store_single_image_minio_failure(self, service, mock_storage):
        """Test graceful fallback when MinIO fails."""
        mock_storage.save_file.side_effect = Exception('MinIO connection error')

        image = ExtractedImage(
            source_url='https://example.com/image.png',
            filename='image.png',
        )

        result = await service.store_single_image(image, 'page-123')

        # Should return original image unchanged
        assert result is image
        assert not result.is_stored

    @pytest.mark.asyncio
    async def test_store_images_batch_success(self, service):
        """Test batch storage of multiple images."""
        images = [
            ExtractedImage(source_url=f'https://example.com/img{i}.png', filename=f'img{i}.png')
            for i in range(3)
        ]

        results = await service.store_images_batch(images, 'page-123')

        assert len(results) == 3
        assert all(img.is_stored for img in results)

    @pytest.mark.asyncio
    async def test_store_images_batch_empty_list(self, service):
        """Test batch storage with empty list."""
        results = await service.store_images_batch([], 'page-123')

        assert results == []

    @pytest.mark.asyncio
    async def test_store_images_batch_disabled(self):
        """Test batch storage when service is disabled."""
        config = ImageStorageConfig(enabled=False)
        service = ImageStorageService(config)

        images = [
            ExtractedImage(source_url='https://example.com/img.png', filename='img.png')
        ]

        results = await service.store_images_batch(images, 'page-123')

        # Should return original images unchanged
        assert results == images

    @pytest.mark.asyncio
    async def test_store_images_respects_concurrency_limit(self, service, mock_download):
        """Test that concurrent downloads respect the semaphore limit."""
        # Track concurrent calls
        concurrent_count = 0
        max_concurrent = 0

        async def tracked_download(url):
            nonlocal concurrent_count, max_concurrent
            concurrent_count += 1
            max_concurrent = max(max_concurrent, concurrent_count)
            await asyncio.sleep(0.01)  # Simulate network delay
            concurrent_count -= 1
            return b'\x89PNG'

        mock_download.download_image = tracked_download

        images = [
            ExtractedImage(source_url=f'https://example.com/img{i}.png', filename=f'img{i}.png')
            for i in range(10)
        ]

        # Mock storage service and cache methods
        with patch.object(service, '_get_cached_object_key', return_value=None):
            with patch.object(service.storage_service, 'file_exists', return_value=False):
                await service.store_images_batch(images, 'page-123')

        # Should not exceed config limit
        assert max_concurrent <= service.config.max_concurrent_downloads

    @pytest.mark.asyncio
    async def test_store_single_image_when_disabled(self, service):
        """Test store returns original when service is disabled."""
        service.config.enabled = False
        image = ExtractedImage(
            source_url='https://example.com/test.png',
            filename='test.png',
        )

        result = await service.store_single_image(image, 'page-123')

        assert result is image  # Returns original unchanged


# Need to import asyncio for the concurrency test
import asyncio


# =============================================================================
# Factory Function Tests
# =============================================================================


class TestFactoryFunctions:
    """Tests for factory functions."""

    def test_get_confluence_image_storage(self):
        """Test Confluence factory function - returns hardcoded config."""
        from qm_app.services.storage.image_storage_service import (
            get_confluence_image_storage,
        )

        # Confluence uses hardcoded config
        service = get_confluence_image_storage()

        assert isinstance(service, ImageStorageService)
        assert service.config.bucket_name == 'confluence-tmp-images'
        assert service.config.object_key_prefix == 'confluence-images'
        assert service.config.cache_enabled is True

    def test_get_jira_image_storage(self):
        """Test Jira factory function."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            'image_storage': {
                'enabled': True,
                'bucket_name': 'jira-bucket',
            }
        }

        from qm_app.services.storage.image_storage_service import (
            get_jira_image_storage,
        )

        service = get_jira_image_storage(mock_config_service)

        assert isinstance(service, ImageStorageService)
        assert service.config.bucket_name == 'jira-bucket'
        assert service.config.object_key_prefix == 'jira-images'
