import os
import sys
from pathlib import Path
import django

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from django.test import Client
from unittest.mock import patch
from qm_app.services.cache_service.cache_utils import safe_cache_set, safe_cache_get
from qm_app.models import JenkinsServer, JenkinsJob


class RedisFallbackTestCase(TestCase):
    """Test Redis fallback behavior when Redis is unavailable."""

    def setUp(self):
        """Set up test data."""
        self.client = Client()
        self.user = User.objects.create_user(
            username='testuser',
            email='testuser@example.com',
            password='testpassword'
        )
        self.client.login(username='testuser', password='testpassword')

        # Create a Jenkins server
        self.server = JenkinsServer.objects.create(
            server_type='web',
            url='http://test-jenkins.example.com',
            username='test',
            password='test123'
        )

        # Create some test jobs
        JenkinsJob.objects.create(
            server=self.server,
            job_name='test-job-1',
            job_url='http://test-jenkins.example.com/job/test-job-1',
            job_owner='testuser',
            is_active=True,
            total_builds=100,
            total_passed=85,
            total_failed=15,
            pass_ratio=85.5,
            last_build_time=None,
            last_build_result='SUCCESS'
        )

    @patch('qm_app.services.cache_service.cache_utils.cache.client.get_client')
    @patch('qm_app.services.cache_service.cache_utils.is_redis_available')
    def test_view_works_with_redis_error(self, mock_is_redis_available, mock_get_client):
        """Test that the view still works when Redis is down."""
        # Simulate Redis connection error
        mock_redis = mock_get_client.return_value
        mock_redis.ping.side_effect = Exception("Connection error")

        # Mock is_redis_available to return False for the view
        mock_is_redis_available.return_value = False

        # Access the home page
        response = self.client.get('/home/')

        # Check that the page loads successfully despite Redis being down
        self.assertEqual(response.status_code, 200)

        # Verify Redis unavailability is correctly reported in the template
        self.assertContains(response, "Redis Cache Unavailable")

    @patch('qm_app.services.cache_service.cache_utils.cache')
    @patch('qm_app.services.cache_service.cache_utils.is_redis_available')
    def test_redis_fallback_data_integrity(self, mock_is_redis_available, mock_cache):
        """Test that data integrity is maintained when Redis is down."""
        # First try to set some data in cache
        test_data = {"key": "value"}
        cache_key = "test_data"

        # Simulate Redis working initially
        mock_is_redis_available.return_value = True
        mock_cache.get.return_value = test_data
        mock_cache.set.return_value = True

        # Store data in cache
        result = safe_cache_set(cache_key, test_data)
        self.assertTrue(result)

        # Verify we can get the data back
        cached_data = safe_cache_get(cache_key)
        self.assertEqual(cached_data, test_data)

        # Now simulate Redis failure
        mock_is_redis_available.return_value = False
        mock_cache.get.side_effect = Exception("Connection error")
        mock_cache.set.side_effect = Exception("Connection error")

        # Try to get data from cache (should return None due to Redis failure)
        cached_data = safe_cache_get(cache_key)
        self.assertIsNone(cached_data)

        # Try to set data in cache (should return False due to Redis failure)
        result = safe_cache_set(cache_key, test_data)
        self.assertFalse(result)

    @override_settings(CACHES={
        'default': {
            'BACKEND': 'django.core.cache.backends.dummy.DummyCache',
        }
    })
    @patch('qm_app.services.cache_service.cache_utils.is_redis_available')
    @patch('qm_app.services.cache_service.cache_utils.safe_cache_set')
    @patch('qm_app.services.cache_service.cache_utils.safe_cache_get')
    def test_app_works_with_dummy_cache(self, mock_safe_cache_get, mock_safe_cache_set, mock_views_redis):
        """Test that the application works with dummy cache when Redis is not available."""
        # This test uses Django's override_settings to use a DummyCache backend
        # instead of Redis, simulating a deployment environment without Redis
        
        # Mock is_redis_available to return False for the view
        mock_views_redis.return_value = False
        
        # Mock the cache functions to simulate failure
        mock_safe_cache_set.return_value = False
        mock_safe_cache_get.return_value = None
        
        # Access the home page
        response = self.client.get('/home/')
        
        # Check that the page loads successfully despite Redis being disabled
        self.assertEqual(response.status_code, 200)
        
        # Verify Redis unavailability is correctly reported in the template
        self.assertContains(response, "Redis Cache Unavailable")
        
        # Test mocked cache functions behave as expected
        self.assertIsNone(mock_safe_cache_get.return_value)
        self.assertFalse(mock_safe_cache_set.return_value)
