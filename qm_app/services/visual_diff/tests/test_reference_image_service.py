"""
Tests for ReferenceImageService

Tests for managing reference image uploads for feature change analysis.
"""

import pytest
import base64
from unittest.mock import Mock, patch, MagicMock
from qm_app.services.visual_diff.reference_image_service import (
    ReferenceImageService
)


class TestReferenceImageService:
    """Tests for ReferenceImageService."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.visual_diff.reference_image_service.MinIOStorageService') as mock_minio:
            mock_instance = MagicMock()
            mock_minio.return_value = mock_instance
            svc = ReferenceImageService()
            svc.storage_service = mock_instance
            return svc

    def test_parse_data_uri_png(self, service):
        """Test parsing PNG data URI."""
        sample_data = base64.b64encode(b'fake-png-data').decode()
        data_uri = f"data:image/png;base64,{sample_data}"

        file_data, content_type = service._parse_data_uri(data_uri)

        assert content_type == 'image/png'
        assert file_data == b'fake-png-data'

    def test_parse_data_uri_jpeg(self, service):
        """Test parsing JPEG data URI."""
        sample_data = base64.b64encode(b'fake-jpeg-data').decode()
        data_uri = f"data:image/jpeg;base64,{sample_data}"

        file_data, content_type = service._parse_data_uri(data_uri)

        assert content_type == 'image/jpeg'

    def test_parse_data_uri_invalid_format(self, service):
        """Test invalid data URI raises ValueError."""
        with pytest.raises(ValueError, match="must start with 'data:'"):
            service._parse_data_uri("not-a-data-uri")

    def test_upload_from_bytes_success(self, service):
        """Test successful upload from bytes."""
        service.storage_service.save_file = Mock()
        service.storage_service.get_presigned_url = Mock(return_value='https://presigned-url')

        result = service.upload_from_bytes(
            file_data=b'test-image-data',
            filename='test.png',
            content_type='image/png',
            session_id='test-session'
        )

        assert result.success is True
        assert result.presigned_url == 'https://presigned-url'
        assert result.data_uri.startswith('data:image/png;base64,')
        assert result.object_key is not None
        assert 'reference/test-session/' in result.object_key

    def test_upload_from_bytes_failure(self, service):
        """Test upload failure returns error result."""
        service.storage_service.save_file = Mock(side_effect=Exception("Upload failed"))

        result = service.upload_from_bytes(
            file_data=b'test-data',
            filename='test.png',
            content_type='image/png',
            session_id='test-session'
        )

        assert result.success is False
        assert result.error is not None

    def test_upload_from_data_uri_success(self, service):
        """Test upload from data URI."""
        service.storage_service.save_file = Mock()
        service.storage_service.get_presigned_url = Mock(return_value='https://url')

        sample_data = base64.b64encode(b'image-bytes').decode()
        data_uri = f"data:image/png;base64,{sample_data}"

        result = service.upload_from_data_uri(
            data_uri=data_uri,
            filename='mockup.png',
            session_id='abc123'
        )

        assert result.success is True

    def test_upload_from_data_uri_invalid(self, service):
        """Test upload with invalid data URI."""
        result = service.upload_from_data_uri(
            data_uri="invalid",
            filename='test.png',
            session_id='abc'
        )

        assert result.success is False
        assert "must start with 'data:'" in result.error

    def test_upload_multiple(self, service):
        """Test uploading multiple files."""
        service.storage_service.save_file = Mock()
        service.storage_service.get_presigned_url = Mock(return_value='https://url')

        files = [
            (b'data1', 'img1.png', 'image/png'),
            (b'data2', 'img2.jpg', 'image/jpeg'),
        ]

        results = service.upload_multiple(files, session_id='multi-test')

        assert len(results) == 2
        assert all(r.success for r in results)

    def test_delete_session_images(self, service):
        """Test deleting all session images."""
        service.storage_service.delete_by_prefix = Mock(return_value=3)

        deleted = service.delete_session_images('session-to-delete')

        assert deleted == 3
        service.storage_service.delete_by_prefix.assert_called_once_with(
            'reference/session-to-delete/'
        )
