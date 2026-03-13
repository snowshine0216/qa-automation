"""
Tests for ImageConvertService with MinIO integration
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from qm_app.services.image_convert_service.image_convert_service import ImageConvertService
from qm_app.services.image_convert_service.models import ImageConversionResult


class TestImageConvertServiceMinIO:
    """Test suite for ImageConvertService with MinIO integration"""

    @pytest.fixture
    def mock_config(self):
        """Mock configuration"""
        return {
            'image_convert': {
                'concurrency_limit': 10,
                'cache_enabled': True,
                'use_minio': True,
                'use_data_uri': True
            }
        }

    @pytest.fixture
    def mock_download_service(self):
        """Mock ImageDownloadService"""
        service = Mock()
        service.check_accessibility = AsyncMock(return_value=True)
        service.download_image = AsyncMock(return_value=b'fake_image_data')
        service.detect_mime_type = Mock(return_value='image/png')
        return service

    @pytest.fixture
    def mock_encoding_service(self):
        """Mock ImageEncodingService"""
        service = Mock()
        service.create_data_uri = Mock(return_value='data:image/png;base64,fake_data_uri')
        return service

    @pytest.fixture
    def mock_storage_service(self):
        """Mock MinIOStorageService"""
        service = Mock()
        service.save_file = Mock(return_value='test/image.png')
        service.get_presigned_url = Mock(return_value='http://minio:9000/bucket/test/image.png?signature=xyz')
        service.get_file = Mock(return_value=b'fake_image_data')
        return service

    @pytest.fixture
    def convert_service(self, mock_config, mock_download_service, mock_encoding_service, mock_storage_service):
        """Create ImageConvertService instance with mocked dependencies"""
        with patch('qm_app.services.image_convert_service.image_convert_service.get_config_service') as mock_config_service:
            mock_config_service.return_value.get_config.return_value = mock_config

            service = ImageConvertService(
                download_service=mock_download_service,
                encoding_service=mock_encoding_service,
                storage_service=mock_storage_service,
                use_minio=True,
                use_data_uri=True,
                cache_enabled=True
            )
            return service

    @pytest.mark.asyncio
    async def test_convert_and_store_image_success(
        self,
        convert_service,
        mock_download_service,
        mock_encoding_service,
        mock_storage_service
    ):
        """Test successful image conversion and storage"""
        result = await convert_service.convert_and_store_image(
            url='http://example.com/image.png',
            object_key='test/image.png',
            metadata={'test': 'value'}
        )

        assert result.success is True
        assert result.data_uri == 'data:image/png;base64,fake_data_uri'
        assert result.presigned_url == 'http://minio:9000/bucket/test/image.png?signature=xyz'
        assert result.minio_object_key == 'test/image.png'
        assert result.error is None

        # Verify services were called
        mock_download_service.check_accessibility.assert_called_once_with('http://example.com/image.png')
        mock_download_service.download_image.assert_called_once()
        mock_storage_service.save_file.assert_called_once()
        mock_encoding_service.create_data_uri.assert_called_once()

    @pytest.mark.asyncio
    async def test_convert_and_store_image_no_url(self, convert_service):
        """Test conversion with no URL provided"""
        result = await convert_service.convert_and_store_image(url='')

        assert result.success is False
        assert result.error == "No URL provided"

    @pytest.mark.asyncio
    async def test_convert_and_store_image_not_accessible(
        self,
        convert_service,
        mock_download_service
    ):
        """Test conversion when image is not accessible"""
        mock_download_service.check_accessibility.return_value = False

        result = await convert_service.convert_and_store_image(
            url='http://example.com/image.png'
        )

        assert result.success is False
        assert 'not accessible' in result.error

    @pytest.mark.asyncio
    async def test_convert_and_store_image_download_failed(
        self,
        convert_service,
        mock_download_service
    ):
        """Test conversion when download fails"""
        mock_download_service.download_image.return_value = None

        result = await convert_service.convert_and_store_image(
            url='http://example.com/image.png'
        )

        assert result.success is False
        assert result.error == "Failed to download image"

    @pytest.mark.asyncio
    async def test_convert_and_store_image_auto_key_generation(
        self,
        convert_service,
        mock_storage_service
    ):
        """Test auto-generation of object key when not provided"""
        result = await convert_service.convert_and_store_image(
            url='http://example.com/image.png'
        )

        assert result.success is True
        # Verify that save_file was called with an auto-generated key
        call_args = mock_storage_service.save_file.call_args
        assert call_args.kwargs['object_key'].startswith('images/')
        assert call_args.kwargs['object_key'].endswith('.png')

    @pytest.mark.asyncio
    async def test_convert_and_store_image_minio_disabled(
        self,
        mock_config,
        mock_download_service,
        mock_encoding_service
    ):
        """Test conversion when MinIO is disabled"""
        with patch('qm_app.services.image_convert_service.image_convert_service.get_config_service') as mock_config_service:
            mock_config_service.return_value.get_config.return_value = mock_config

            service = ImageConvertService(
                download_service=mock_download_service,
                encoding_service=mock_encoding_service,
                use_minio=False,
                use_data_uri=True
            )

            result = await service.convert_and_store_image(
                url='http://example.com/image.png'
            )

            assert result.success is True
            assert result.data_uri is not None
            assert result.presigned_url is None
            assert result.minio_object_key is None

    @pytest.mark.asyncio
    async def test_convert_and_store_image_data_uri_disabled(
        self,
        convert_service,
        mock_encoding_service
    ):
        """Test conversion when data URI generation is disabled"""
        convert_service.use_data_uri = False

        result = await convert_service.convert_and_store_image(
            url='http://example.com/image.png',
            object_key='test/image.png'
        )

        assert result.success is True
        assert result.presigned_url is not None
        # Data URI should still be generated as fallback if presigned URL exists
        # but in this case we're testing the logic

    @pytest.mark.asyncio
    async def test_convert_and_store_image_with_cache(
        self,
        convert_service,
        mock_storage_service
    ):
        """Test conversion with caching enabled"""
        with patch('qm_app.services.image_convert_service.image_convert_service.safe_cache_get') as mock_cache_get, \
                patch('qm_app.services.image_convert_service.image_convert_service.safe_cache_set') as mock_cache_set:

            # First call - cache miss
            mock_cache_get.return_value = None

            result = await convert_service.convert_and_store_image(
                url='http://example.com/image.png',
                object_key='test/image.png'
            )

            assert result.success is True
            mock_cache_set.assert_called_once()

    @pytest.mark.asyncio
    async def test_convert_and_store_image_cache_hit(
        self,
        convert_service,
        mock_storage_service,
        mock_encoding_service
    ):
        """Test conversion with cache hit"""
        with patch('qm_app.services.image_convert_service.image_convert_service.safe_cache_get') as mock_cache_get:
            # Cache hit
            mock_cache_get.return_value = 'test/cached_image.png'

            result = await convert_service.convert_and_store_image(
                url='http://example.com/image.png',
                object_key='test/image.png'
            )

            assert result.success is True
            assert result.minio_object_key == 'test/cached_image.png'
            # Verify presigned URL was generated from cached key
            mock_storage_service.get_presigned_url.assert_called_once_with('test/cached_image.png')

    @pytest.mark.asyncio
    async def test_convert_batch_images_success(
        self,
        convert_service
    ):
        """Test batch image conversion"""
        image_specs = [
            {
                'url': 'http://example.com/image1.png',
                'object_key': 'test/image1.png',
                'metadata': {'index': 1}
            },
            {
                'url': 'http://example.com/image2.png',
                'object_key': 'test/image2.png',
                'metadata': {'index': 2}
            },
            {
                'url': 'http://example.com/image3.png',
                'object_key': 'test/image3.png',
                'metadata': {'index': 3}
            }
        ]

        results = await convert_service.convert_batch_images(image_specs)

        assert len(results) == 3
        assert all(r.success for r in results)
        assert all(r.data_uri is not None for r in results)
        assert all(r.presigned_url is not None for r in results)

    @pytest.mark.asyncio
    async def test_convert_batch_images_with_progress_callback(
        self,
        convert_service
    ):
        """Test batch conversion with progress callback"""
        progress_updates = []

        async def progress_callback(current: int, total: int, result: ImageConversionResult):
            progress_updates.append({
                'current': current,
                'total': total,
                'success': result.success
            })

        image_specs = [
            {'url': f'http://example.com/image{i}.png'}
            for i in range(5)
        ]

        results = await convert_service.convert_batch_images(
            image_specs,
            progress_callback=progress_callback
        )

        assert len(results) == 5
        assert len(progress_updates) == 5
        assert progress_updates[-1]['current'] == 5
        assert progress_updates[-1]['total'] == 5

    @pytest.mark.asyncio
    async def test_convert_batch_images_partial_failure(
        self,
        convert_service,
        mock_download_service
    ):
        """Test batch conversion with some failures"""
        # Make second image fail
        call_count = [0]

        async def check_accessibility_side_effect(url):
            call_count[0] += 1
            return call_count[0] != 2  # Second call returns False

        mock_download_service.check_accessibility.side_effect = check_accessibility_side_effect

        image_specs = [
            {'url': f'http://example.com/image{i}.png'}
            for i in range(3)
        ]

        results = await convert_service.convert_batch_images(image_specs)

        assert len(results) == 3
        successful = [r for r in results if r.success]
        failed = [r for r in results if not r.success]

        assert len(successful) == 2
        assert len(failed) == 1

    @pytest.mark.asyncio
    async def test_convert_and_store_image_minio_error_fallback(
        self,
        convert_service,
        mock_storage_service,
        mock_encoding_service
    ):
        """Test fallback to data URI when MinIO storage fails"""
        # Make MinIO save fail
        mock_storage_service.save_file.side_effect = Exception("MinIO error")

        result = await convert_service.convert_and_store_image(
            url='http://example.com/image.png',
            object_key='test/image.png'
        )

        # Should still succeed with data URI as fallback
        assert result.success is True
        assert result.data_uri is not None
        assert result.presigned_url is None  # MinIO failed
        assert result.minio_object_key is None

    @pytest.mark.asyncio
    async def test_get_image_url_priority(self):
        """Test ImageConversionResult.get_image_url() priority"""
        # Presigned URL has priority
        result = ImageConversionResult(
            data_uri='data:image/png;base64,abc',
            presigned_url='http://minio/image.png',
            success=True
        )
        assert result.image_url == 'http://minio/image.png'

        # Falls back to data URI
        result = ImageConversionResult(
            data_uri='data:image/png;base64,abc',
            presigned_url=None,
            success=True
        )
        assert result.image_url == 'data:image/png;base64,abc'

        # Returns None if neither available
        result = ImageConversionResult(
            data_uri=None,
            presigned_url=None,
            success=True
        )
        assert result.image_url is None

    def test_image_conversion_result_to_dict(self):
        """Test ImageConversionResult.to_dict()"""
        result = ImageConversionResult(
            data_uri='data:image/png;base64,abc',
            presigned_url='http://minio/image.png',
            minio_object_key='test/image.png',
            success=True,
            error=None
        )

        result_dict = result.to_dict()

        assert result_dict['data_uri'] == 'data:image/png;base64,abc'
        assert result_dict['presigned_url'] == 'http://minio/image.png'
        assert result_dict['minio_object_key'] == 'test/image.png'
        assert result_dict['success'] is True
        assert result_dict['error'] is None
        assert result_dict['image_url'] == 'http://minio/image.png'
