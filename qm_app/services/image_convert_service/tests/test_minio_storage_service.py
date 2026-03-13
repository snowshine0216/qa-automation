"""
Tests for MinIO Storage Service
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from minio.error import S3Error
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService


class TestMinIOStorageService:
    """Test suite for MinIOStorageService"""

    @pytest.fixture
    def mock_minio_client(self):
        """Create a mock MinIO client"""
        with patch('qm_app.services.image_convert_service.minio_storage_service.Minio') as mock:
            client = MagicMock()
            mock.return_value = client
            client.bucket_exists.return_value = True
            yield client

    @pytest.fixture
    def storage_service(self, mock_minio_client):
        """Create MinIOStorageService instance with mocked client"""
        with patch('qm_app.services.image_convert_service.minio_storage_service.settings') as mock_settings:
            mock_settings.MINIO_ENDPOINT = 'minio:9000'
            mock_settings.MINIO_ACCESS_KEY = 'minioadmin'
            mock_settings.MINIO_SECRET_KEY = 'minioadmin'
            mock_settings.MINIO_BUCKET_NAME = 'test-bucket'
            mock_settings.MINIO_TTL_DAYS = 7
            mock_settings.MINIO_SECURE = False

            service = MinIOStorageService()
            service.client = mock_minio_client
            return service

    def test_init_with_defaults(self, mock_minio_client):
        """Test initialization with default settings"""
        with patch('qm_app.services.image_convert_service.minio_storage_service.settings') as mock_settings:
            mock_settings.MINIO_ENDPOINT = 'minio:9000'
            mock_settings.MINIO_ACCESS_KEY = 'minioadmin'
            mock_settings.MINIO_SECRET_KEY = 'minioadmin'
            mock_settings.MINIO_BUCKET_NAME = 'qanalyst-storage'
            mock_settings.MINIO_TTL_DAYS = 7
            mock_settings.MINIO_SECURE = False

            service = MinIOStorageService()

            assert service.endpoint == 'minio:9000'
            assert service.bucket_name == 'qanalyst-storage'
            assert service.ttl_days == 7
            assert service.secure is False

    def test_init_with_custom_params(self, mock_minio_client):
        """Test initialization with custom parameters"""
        service = MinIOStorageService(
            endpoint='custom:9000',
            bucket_name='custom-bucket',
            ttl_days=14,
            secure=True
        )

        assert service.endpoint == 'custom:9000'
        assert service.bucket_name == 'custom-bucket'
        assert service.ttl_days == 14
        assert service.secure is True

    def test_save_file_success(self, storage_service, mock_minio_client):
        """Test successful file upload"""
        file_data = b'test image data'
        object_key = 'test/image.png'

        result = storage_service.save_file(
            object_key=object_key,
            file_data=file_data,
            content_type='image/png',
            metadata={'test': 'value'}
        )

        assert result == object_key
        mock_minio_client.put_object.assert_called_once()
        call_args = mock_minio_client.put_object.call_args
        assert call_args.kwargs['bucket_name'] == 'test-bucket'
        assert call_args.kwargs['object_name'] == object_key
        assert call_args.kwargs['content_type'] == 'image/png'

    def test_save_file_error(self, storage_service, mock_minio_client):
        """Test file upload error handling"""
        mock_minio_client.put_object.side_effect = S3Error(
            code='InternalError',
            message='Upload failed',
            resource='test-bucket',
            request_id='123',
            host_id='456',
            response=Mock()
        )

        with pytest.raises(S3Error):
            storage_service.save_file(
                object_key='test/image.png',
                file_data=b'test data',
                content_type='image/png'
            )

    def test_get_file_success(self, storage_service, mock_minio_client):
        """Test successful file retrieval"""
        expected_data = b'test image data'
        mock_response = Mock()
        mock_response.read.return_value = expected_data
        mock_minio_client.get_object.return_value = mock_response

        result = storage_service.get_file('test/image.png')

        assert result == expected_data
        mock_response.close.assert_called_once()
        mock_response.release_conn.assert_called_once()

    def test_get_file_not_found(self, storage_service, mock_minio_client):
        """Test file retrieval when file doesn't exist"""
        mock_minio_client.get_object.side_effect = S3Error(
            code='NoSuchKey',
            message='File not found',
            resource='test-bucket',
            request_id='123',
            host_id='456',
            response=Mock()
        )

        result = storage_service.get_file('nonexistent.png')

        assert result is None

    def test_get_presigned_url_success(self, storage_service, mock_minio_client):
        """Test presigned URL generation"""
        expected_url = 'http://minio:9000/test-bucket/test/image.png?signature=xyz'
        mock_minio_client.stat_object.return_value = Mock()
        mock_minio_client.presigned_get_object.return_value = expected_url

        result = storage_service.get_presigned_url('test/image.png', expiry_hours=24)

        assert result == expected_url
        mock_minio_client.stat_object.assert_called_once()

    def test_get_presigned_url_not_found(self, storage_service, mock_minio_client):
        """Test presigned URL generation for non-existent file"""
        mock_minio_client.stat_object.side_effect = S3Error(
            code='NoSuchKey',
            message='File not found',
            resource='test-bucket',
            request_id='123',
            host_id='456',
            response=Mock()
        )

        result = storage_service.get_presigned_url('nonexistent.png')

        assert result is None

    def test_delete_file_success(self, storage_service, mock_minio_client):
        """Test successful file deletion"""
        result = storage_service.delete_file('test/image.png')

        assert result is True
        mock_minio_client.remove_object.assert_called_once_with('test-bucket', 'test/image.png')

    def test_delete_file_error(self, storage_service, mock_minio_client):
        """Test file deletion error handling"""
        mock_minio_client.remove_object.side_effect = S3Error(
            code='InternalError',
            message='Delete failed',
            resource='test-bucket',
            request_id='123',
            host_id='456',
            response=Mock()
        )

        result = storage_service.delete_file('test/image.png')

        assert result is False

    def test_delete_by_prefix(self, storage_service, mock_minio_client):
        """Test deleting files by prefix"""
        # Mock list_objects to return some objects
        mock_objects = [
            Mock(object_name='test/image1.png'),
            Mock(object_name='test/image2.png'),
            Mock(object_name='test/image3.png')
        ]
        mock_minio_client.list_objects.return_value = mock_objects

        result = storage_service.delete_by_prefix('test/')

        assert result == 3
        assert mock_minio_client.remove_object.call_count == 3

    def test_list_files(self, storage_service, mock_minio_client):
        """Test listing files"""
        from datetime import datetime

        mock_objects = [
            Mock(
                object_name='test/image1.png',
                size=1024,
                last_modified=datetime.now(),
                etag='abc123'
            ),
            Mock(
                object_name='test/image2.png',
                size=2048,
                last_modified=datetime.now(),
                etag='def456'
            )
        ]
        mock_minio_client.list_objects.return_value = mock_objects

        result = storage_service.list_files(prefix='test/')

        assert len(result) == 2
        assert result[0]['object_name'] == 'test/image1.png'
        assert result[0]['size'] == 1024
        assert result[1]['object_name'] == 'test/image2.png'

    def test_file_exists_true(self, storage_service, mock_minio_client):
        """Test file existence check - file exists"""
        mock_minio_client.stat_object.return_value = Mock()

        result = storage_service.file_exists('test/image.png')

        assert result is True

    def test_file_exists_false(self, storage_service, mock_minio_client):
        """Test file existence check - file doesn't exist"""
        mock_minio_client.stat_object.side_effect = S3Error(
            code='NoSuchKey',
            message='File not found',
            resource='test-bucket',
            request_id='123',
            host_id='456',
            response=Mock()
        )

        result = storage_service.file_exists('nonexistent.png')

        assert result is False

    def test_sanitize_path_component(self):
        """Test path component sanitization"""
        assert MinIOStorageService.sanitize_path_component('test/path') == 'test_path'
        assert MinIOStorageService.sanitize_path_component('test\\path') == 'test_path'
        assert MinIOStorageService.sanitize_path_component('test path') == 'test_path'
        assert MinIOStorageService.sanitize_path_component('test@#$path') == 'testpath'
        assert MinIOStorageService.sanitize_path_component('test-path.name') == 'test-path.name'

    def test_build_object_key(self):
        """Test object key building"""
        # Without extension
        key = MinIOStorageService.build_object_key('visual-diff', 'TEST-001', 'baseline')
        assert key == 'visual-diff/TEST-001/baseline'

        # With extension
        key = MinIOStorageService.build_object_key('visual-diff', 'TEST-001', 'baseline', extension='png')
        assert key == 'visual-diff/TEST-001/baseline.png'

        # With extension that has leading dot
        key = MinIOStorageService.build_object_key('reports', '2024-12-04', 'summary', extension='.json')
        assert key == 'reports/2024-12-04/summary.json'

        # With special characters in parts
        key = MinIOStorageService.build_object_key('visual-diff', 'TEST 001', 'base/line', extension='png')
        assert key == 'visual-diff/TEST_001/base_line.png'
