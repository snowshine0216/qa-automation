from pathlib import Path
import sys
from django.test import TestCase, RequestFactory
from unittest.mock import patch, MagicMock
import os
import django

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from qm_app.views import home, project_stats
from qm_app.services.jenkins.cache_utils import get_server_stats_cache_key

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.models import JenkinsServer, JenkinsJob
from django.contrib.auth.models import User


class ViewsCacheIntegrationTest(TestCase):
    """Test the integration of cache utilities with views."""

    def setUp(self):
        """Set up test data."""
        self.factory = RequestFactory()
        self.user = User.objects.create_user(
            username='testuser',
            email='testuser@example.com',
            password='testpassword'
        )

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

        JenkinsJob.objects.create(
            server=self.server,
            job_name='test-job-2',
            job_url='http://test-jenkins.example.com/job/test-job-2',
            job_owner='testuser',
            is_active=True,
            total_builds=95,
            total_passed=45,
            total_failed=50,
            pass_ratio=45.0,
            last_build_time=None,
            last_build_result='FAILURE'
        )

    @patch('qm_app.views.is_redis_available')
    @patch('qm_app.views.render')
    def test_home_view_cache_available(self, mock_render, mock_is_redis_available):
        """Test home view with cache available."""
        # Mock cache availability
        mock_is_redis_available.return_value = True
        mock_response = MagicMock()
        mock_render.return_value = mock_response

        # Set up request with user
        request = self.factory.get('/home/')
        request.user = self.user

        # Call view
        response = home(request)

        # Check response
        self.assertEqual(response, mock_response)
        # Verify render was called with cache_available=True
        context = mock_render.call_args[0][2]
        self.assertIn('cache_available', context)
        self.assertTrue(context['cache_available'])

    @patch('qm_app.views.is_redis_available')
    @patch('qm_app.views.render')
    def test_home_view_cache_unavailable(self, mock_render, mock_is_redis_available):
        """Test home view with cache unavailable."""
        # Mock cache unavailability
        mock_is_redis_available.return_value = False
        mock_response = MagicMock()
        mock_render.return_value = mock_response

        # Set up request with user
        request = self.factory.get('/home/')
        request.user = self.user

        # Call view
        response = home(request)

        # Check response
        self.assertEqual(response, mock_response)
        # Verify render was called with cache_available=False
        context = mock_render.call_args[0][2]
        self.assertIn('cache_available', context)
        self.assertFalse(context['cache_available'])

    @patch('qm_app.views.get_object_or_404')
    @patch('qm_app.views.get_jobs_data')
    @patch('qm_app.views.safe_cache_get')
    @patch('qm_app.views.safe_cache_set')
    @patch('qm_app.views.is_redis_available')
    @patch('qm_app.views.render')
    def test_project_stats_cache_hit(self, mock_render, mock_is_redis_available,
                                     mock_safe_cache_set, mock_safe_cache_get,
                                     mock_get_jobs_data, mock_get_object):
        """Test project_stats view with cache hit."""
        # Mock dependencies
        mock_is_redis_available.return_value = True
        mock_server = MagicMock()
        mock_server.id = self.server.id
        mock_get_object.return_value = mock_server
        mock_server_stats = {
            'total_jobs': 2,
            'passing_jobs': 1,
            'failing_jobs': 1,
            'avg_pass_ratio': 65.25
        }
        mock_safe_cache_get.return_value = mock_server_stats
        mock_jobs_data = [
            {
                'name': 'test-job-1',
                'pass_ratio': 85.5
            },
            {
                'name': 'test-job-2',
                'pass_ratio': 45.0
            }
        ]
        mock_get_jobs_data.return_value = mock_jobs_data
        mock_response = MagicMock()
        mock_render.return_value = mock_response

        # Set up request with user
        request = self.factory.get(f'/qm/project/{self.server.server_type}/')
        request.user = self.user

        # Call view with server_type parameter
        response = project_stats(request, server_type=self.server.server_type)

        # Check response
        self.assertEqual(response, mock_response)
        # Verify render was called with the right context
        context = mock_render.call_args[0][2]
        self.assertIn('cache_available', context)
        self.assertTrue(context['cache_available'])
        self.assertIn('stats', context)
        self.assertEqual(context['stats'], mock_server_stats)
        self.assertIn('jobs', context)
        self.assertEqual(context['jobs'], mock_jobs_data)

        # Verify cache was checked but not set
        cache_key = get_server_stats_cache_key(self.server.id)
        mock_safe_cache_get.assert_called_once_with(cache_key)
        mock_safe_cache_set.assert_not_called()
        mock_get_jobs_data.assert_called_once_with(self.server.server_type)

    @patch('qm_app.views.get_object_or_404')
    @patch('qm_app.views.get_jobs_data')
    @patch('qm_app.views.calculate_server_stats')
    @patch('qm_app.views.safe_cache_get')
    @patch('qm_app.views.safe_cache_set')
    @patch('qm_app.views.is_redis_available')
    @patch('qm_app.views.render')
    def test_project_stats_cache_miss(self, mock_render, mock_is_redis_available,
                                      mock_safe_cache_set, mock_safe_cache_get,
                                      mock_calculate_stats, mock_get_jobs_data,
                                      mock_get_object):
        """Test project_stats view with cache miss."""
        # Mock dependencies
        mock_is_redis_available.return_value = True
        mock_server = MagicMock()
        mock_server.id = self.server.id
        mock_server_stats = {
            'total_jobs': 2,
            'passing_jobs': 1,
            'failing_jobs': 1,
            'avg_pass_ratio': 65.25
        }
        mock_calculate_stats.return_value = mock_server_stats
        mock_get_object.return_value = mock_server
        mock_safe_cache_get.return_value = None
        mock_jobs_data = [
            {
                'name': 'test-job-1',
                'pass_ratio': 85.5
            },
            {
                'name': 'test-job-2',
                'pass_ratio': 45.0
            }
        ]
        mock_get_jobs_data.return_value = mock_jobs_data
        mock_response = MagicMock()
        mock_render.return_value = mock_response

        # Set up request with user
        request = self.factory.get(f'/qm/project/{self.server.server_type}/')
        request.user = self.user

        # Call view with server_type parameter
        response = project_stats(request, server_type=self.server.server_type)

        # Check response
        self.assertEqual(response, mock_response)
        # Verify render was called with the right context
        context = mock_render.call_args[0][2]
        self.assertIn('cache_available', context)
        self.assertTrue(context['cache_available'])
        self.assertIn('jobs', context)
        self.assertEqual(context['jobs'], mock_jobs_data)

        # Verify cache was checked and calculate_server_stats was called
        cache_key = get_server_stats_cache_key(self.server.id)
        mock_safe_cache_get.assert_called_once_with(cache_key)
        mock_calculate_stats.assert_called_once_with(self.server.server_type)
        mock_get_jobs_data.assert_called_once_with(self.server.server_type)

        # Verify cache was set
        self.assertEqual(mock_safe_cache_set.call_count, 1)
