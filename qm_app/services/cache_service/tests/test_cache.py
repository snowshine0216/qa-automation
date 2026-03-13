import sys
from pathlib import Path
# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from django.test import TestCase
from unittest.mock import patch
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    safe_cache_delete,
    safe_cache_clear,
    is_redis_available
)


class CacheUtilsTestCase(TestCase):
    """Test the Redis cache utility functions."""

    @patch('qm_app.services.cache_service.cache_utils.cache')
    def test_safe_cache_get_success(self, mock_cache):
        """Test safe_cache_get returns value when cache is available."""
        # Setup mock
        mock_cache.get.return_value = {'test': 'data'}

        # Test function
        result = safe_cache_get('test_key')

        # Assert
        self.assertEqual(result, {'test': 'data'})
        mock_cache.get.assert_called_once_with('test_key', None)

    @patch('qm_app.services.cache_service.cache_utils.cache')
    def test_safe_cache_get_exception(self, mock_cache):
        """Test safe_cache_get returns None on exception."""
        # Setup mock to raise exception
        mock_cache.get.side_effect = Exception("Connection error")

        # Test function
        result = safe_cache_get('test_key')

        # Assert
        self.assertIsNone(result)
        mock_cache.get.assert_called_once_with('test_key', None)

    @patch('qm_app.services.cache_service.cache_utils.cache')
    def test_safe_cache_set_success(self, mock_cache):
        """Test safe_cache_set returns True on success."""
        # Setup mock
        mock_cache.set.return_value = True

        # Test function
        result = safe_cache_set('test_key', 'test_value', 3600)

        # Assert
        self.assertTrue(result)
        mock_cache.set.assert_called_once_with(
            'test_key', 'test_value', timeout=3600)

    @patch('qm_app.services.cache_service.cache_utils.cache')
    def test_safe_cache_set_exception(self, mock_cache):
        """Test safe_cache_set returns False on exception."""
        # Setup mock to raise exception
        mock_cache.set.side_effect = Exception("Connection error")

        # Test function
        result = safe_cache_set('test_key', 'test_value', 3600)

        # Assert
        self.assertFalse(result)
        mock_cache.set.assert_called_once_with(
            'test_key', 'test_value', timeout=3600)

    @patch('qm_app.services.cache_service.cache_utils.cache')
    def test_safe_cache_delete_success(self, mock_cache):
        """Test safe_cache_delete returns True on success."""
        # Setup mock
        mock_cache.delete.return_value = True

        # Test function
        result = safe_cache_delete('test_key')

        # Assert
        self.assertTrue(result)
        mock_cache.delete.assert_called_once_with('test_key')

    @patch('qm_app.services.cache_service.cache_utils.cache')
    def test_safe_cache_delete_exception(self, mock_cache):
        """Test safe_cache_delete returns False on exception."""
        # Setup mock to raise exception
        mock_cache.delete.side_effect = Exception("Connection error")

        # Test function
        result = safe_cache_delete('test_key')

        # Assert
        self.assertFalse(result)
        mock_cache.delete.assert_called_once_with('test_key')

    @patch('qm_app.services.cache_service.cache_utils.cache')
    def test_safe_cache_clear_success(self, mock_cache):
        """Test safe_cache_clear returns True on success."""
        # Setup mock
        mock_cache.clear.return_value = True

        # Test function
        result = safe_cache_clear()

        # Assert
        self.assertTrue(result)
        mock_cache.clear.assert_called_once()

    @patch('qm_app.services.cache_service.cache_utils.cache')
    def test_safe_cache_clear_exception(self, mock_cache):
        """Test safe_cache_clear returns False on exception."""
        # Setup mock to raise exception
        mock_cache.clear.side_effect = Exception("Connection error")

        # Test function
        result = safe_cache_clear()

        # Assert
        self.assertFalse(result)
        mock_cache.clear.assert_called_once()

    @patch('qm_app.services.cache_service.cache_utils.cache.client.get_client')
    def test_is_redis_available_true(self, mock_get_client):
        """Test is_redis_available returns True when Redis is available."""
        # Setup mock
        mock_redis = mock_get_client.return_value
        mock_redis.ping.return_value = True

        # Test function
        result = is_redis_available()

        # Assert
        self.assertTrue(result)
        mock_redis.ping.assert_called_once()

    @patch('qm_app.services.cache_service.cache_utils.cache.client.get_client')
    def test_is_redis_available_false(self, mock_get_client):
        """Test is_redis_available returns False when Redis is unavailable."""
        # Setup mock to raise exception
        mock_redis = mock_get_client.return_value
        mock_redis.ping.side_effect = Exception("Connection error")

        # Test function
        result = is_redis_available()

        # Assert
        self.assertFalse(result)
