"""
TDD Test Cases for Shared Result Storage Service.

Run: python -m pytest qm_app/services/storage/tests/test_result_storage_service.py -v
"""

import pytest
from datetime import datetime
from unittest.mock import MagicMock

from qm_app.services.storage.result_storage_service import (
    ResultStorageConfig,
    StoredResultReference,
    SharedResultStorageService,
)


class TestResultStorageConfig:
    """Test cases for ResultStorageConfig dataclass."""

    def test_default_values(self):
        """Test default configuration values."""
        config = ResultStorageConfig()

        assert config.enabled is True
        assert config.max_inline_size_kb == 512
        assert config.bucket == 'task-results'
        assert config.object_key_prefix == 'results'
        assert config.ttl_days == 7
        assert config.presigned_url_expiry_hours == 24

    def test_from_yaml_section(self):
        """Test loading from YAML config section."""
        yaml_config = {
            'enabled': True,
            'max_inline_size_kb': 256,
            'bucket': 'custom-bucket',
            'ttl_days': 14,
            'presigned_url_expiry_hours': 48
        }
        config = ResultStorageConfig.from_yaml_section(yaml_config, 'my-prefix')

        assert config.max_inline_size_kb == 256
        assert config.bucket == 'custom-bucket'
        assert config.object_key_prefix == 'my-prefix'
        assert config.ttl_days == 14
        assert config.presigned_url_expiry_hours == 48

    def test_presigned_url_expiry_capped_at_168_hours(self):
        """Test presigned URL expiry is capped at 168 hours (7 days)."""
        yaml_config = {'presigned_url_expiry_hours': 500}  # Exceeds limit
        config = ResultStorageConfig.from_yaml_section(yaml_config, 'test')

        assert config.presigned_url_expiry_hours == 168  # Capped at 7 days

    def test_for_github_factory(self):
        """Test for_github factory method."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            'activity_summary_api': {
                'result_storage': {
                    'bucket': 'github-results',
                    'max_inline_size_kb': 512
                }
            }
        }
        config = ResultStorageConfig.for_github(mock_config_service)

        assert config.bucket == 'github-results'
        assert 'github' in config.object_key_prefix


class TestStoredResultReference:
    """Test cases for StoredResultReference dataclass."""

    def test_to_dict_inline_result(self):
        """Test to_dict for inline results."""
        ref = StoredResultReference(
            task_id='task-123',
            result_inline=True,
            result={'success': True, 'data': 'value'},
            payload_size_kb=1.5
        )
        result = ref.to_dict()

        assert result['task_id'] == 'task-123'
        assert result['result_inline'] is True
        assert result['result'] == {'success': True, 'data': 'value'}
        assert 'result_url' not in result
        assert result['payload_size_kb'] == 1.5

    def test_to_dict_minio_result(self):
        """Test to_dict for MinIO-stored results."""
        stored_at = datetime(2026, 1, 14, 10, 0, 0)
        expires_at = datetime(2026, 1, 15, 10, 0, 0)

        ref = StoredResultReference(
            task_id='task-456',
            result_inline=False,
            result_url='https://minio.example.com/result.json',
            stored_at=stored_at,
            expires_at=expires_at,
            payload_size_kb=1024.5
        )
        result = ref.to_dict()

        assert result['task_id'] == 'task-456'
        assert result['result_inline'] is False
        assert result['result_url'] == 'https://minio.example.com/result.json'
        assert result['stored_at'] == '2026-01-14T10:00:00'
        assert result['expires_at'] == '2026-01-15T10:00:00'
        assert 'result' not in result

    def test_from_dict_roundtrip(self):
        """Test from_dict recreates equivalent object."""
        original = StoredResultReference(
            task_id='task-789',
            result_inline=True,
            result={'key': 'value'},
            payload_size_kb=0.5
        )
        recreated = StoredResultReference.from_dict(original.to_dict())

        assert recreated.task_id == original.task_id
        assert recreated.result_inline == original.result_inline
        assert recreated.result == original.result


class TestSharedResultStorageService:
    """Test cases for SharedResultStorageService."""

    @pytest.fixture
    def small_config(self):
        """Configuration with 1KB threshold for testing."""
        return ResultStorageConfig(
            enabled=True,
            max_inline_size_kb=1,  # 1KB threshold
            bucket='test-bucket',
            object_key_prefix='test-results',
            presigned_url_expiry_hours=24
        )

    @pytest.fixture
    def mock_storage(self):
        """Mock MinIO storage service."""
        mock = MagicMock()
        mock.save_file.return_value = None
        mock.get_presigned_url.return_value = 'https://minio.test/result.json'
        mock.get_file.return_value = b'{"success": true}'
        return mock

    # === Happy Path Tests ===

    def test_small_payload_returns_inline(self, small_config, mock_storage):
        """Test small payload is returned inline without MinIO storage."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage

        small_result = {'success': True}  # Under 1KB
        stored_ref = service.store_result_if_large('task-small', small_result)

        assert stored_ref.result_inline is True
        assert stored_ref.result == small_result
        assert stored_ref.result_url is None
        mock_storage.save_file.assert_not_called()

    def test_large_payload_stored_in_minio(self, small_config, mock_storage):
        """Test large payload is stored in MinIO with URL reference."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage

        large_result = {'data': 'x' * 2000}  # Over 1KB
        stored_ref = service.store_result_if_large('task-large', large_result)

        assert stored_ref.result_inline is False
        assert stored_ref.result_url == 'https://minio.test/result.json'
        assert stored_ref.result is None
        mock_storage.save_file.assert_called_once()
        mock_storage.get_presigned_url.assert_called_once()

    def test_retrieve_result_success(self, small_config, mock_storage):
        """Test retrieving stored result from MinIO."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage

        result = service.retrieve_result('task-123')

        assert result is not None
        assert result['success'] is True

    # === Negative Path Tests ===

    def test_retrieve_nonexistent_returns_none(self, small_config, mock_storage):
        """Test retrieving non-existent result returns None."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage
        mock_storage.get_file.return_value = None

        result = service.retrieve_result('nonexistent-task')

        assert result is None

    def test_disabled_storage_always_returns_inline(self, mock_storage):
        """Test disabled storage always returns inline result."""
        config = ResultStorageConfig(enabled=False, max_inline_size_kb=0)
        service = SharedResultStorageService(config)
        service._storage_service = mock_storage

        large_result = {'data': 'x' * 10000}
        stored_ref = service.store_result_if_large('task-disabled', large_result)

        assert stored_ref.result_inline is True
        mock_storage.save_file.assert_not_called()

    def test_minio_failure_falls_back_to_inline(self, small_config, mock_storage):
        """Test MinIO failure falls back to inline result."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage
        mock_storage.save_file.side_effect = Exception("MinIO connection failed")

        large_result = {'data': 'x' * 2000}
        stored_ref = service.store_result_if_large('task-fallback', large_result)

        assert stored_ref.result_inline is True
        assert stored_ref.result == large_result

    # === Edge Cases ===

    def test_exactly_at_threshold_returns_inline(self, small_config, mock_storage):
        """Test payload exactly at threshold is returned inline (<=)."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage

        # Create payload at exactly threshold
        threshold_result = {'d': 'x' * 1000}  # Approximately 1KB
        stored_ref = service.store_result_if_large('task-threshold', threshold_result)

        # Should be inline since it's <= threshold
        if stored_ref.payload_size_kb <= 1.0:
            assert stored_ref.result_inline is True

    def test_object_key_includes_date_prefix(self, small_config):
        """Test object key includes date prefix for organization."""
        service = SharedResultStorageService(small_config)
        object_key = service._build_object_key('task-123')

        today = datetime.utcnow().strftime('%Y/%m/%d')
        assert today in object_key
        assert 'task-123' in object_key
        assert object_key.endswith('.json')
        assert object_key.startswith(small_config.object_key_prefix)

    def test_payload_size_tracked(self, small_config, mock_storage):
        """Test payload size is tracked in reference."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage

        result = {'data': 'test'}
        stored_ref = service.store_result_if_large('task-size', result)

        assert stored_ref.payload_size_kb is not None
        assert stored_ref.payload_size_kb > 0
