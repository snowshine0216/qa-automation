"""
Basic Integration Tests for Jira Activity Summary API

These tests verify the basic functionality of the API endpoints.
Following the workflow: minimum mocks, real-world tests with placeholders.

Run: python -m pytest qm_app/views/jira_views/tests/test_jira_activity_api_basic.py -v
"""

from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch, MagicMock


class TestJiraActivitySummaryAPIBasic(TestCase):
    """Basic integration tests for Jira Activity Summary API."""

    def test_urls_are_registered(self):
        """Test that the API URLs are properly registered."""
        # Test POST endpoint exists
        url = reverse('jira_activity_summary_start')
        self.assertEqual(url, '/api/jira/activity-summary/')

        # Test GET endpoint exists
        url = reverse('jira_activity_summary_status', kwargs={'task_id': 'test-id'})
        self.assertIn('/api/jira/activity-summary/test-id/', url)

    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_start_endpoint_returns_202(self, mock_delay):
        """Test that POST endpoint returns 202 Accepted."""
        # Mock Celery task
        mock_task = MagicMock()
        mock_task.id = 'test-task-id-123'
        mock_delay.return_value = mock_task

        # Make request
        url = reverse('jira_activity_summary_start')
        response = self.client.post(
            url,
            data={},
            content_type='application/json'
        )

        # Verify response
        self.assertEqual(response.status_code, 202)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['task_id'], 'test-task-id-123')
        self.assertEqual(data['status'], 'STARTED')

    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_start_endpoint_with_valid_params(self, mock_delay):
        """Test POST endpoint with valid parameters."""
        mock_task = MagicMock()
        mock_task.id = 'test-task-id-456'
        mock_delay.return_value = mock_task

        url = reverse('jira_activity_summary_start')
        response = self.client.post(
            url,
            data={
                'user_list': ['test@example.com'],
                'timezone': 'UTC',
                'timeout_per_user': 30
            },
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 202)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(mock_delay.called)

    def test_start_endpoint_with_invalid_timezone(self):
        """Test POST endpoint rejects invalid timezone."""
        url = reverse('jira_activity_summary_start')
        response = self.client.post(
            url,
            data={
                'timezone': 'Invalid/Timezone'
            },
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('error', data)

    def test_start_endpoint_with_too_many_users(self):
        """Test POST endpoint rejects user_list exceeding limit."""
        url = reverse('jira_activity_summary_start')
        # Create list of 51 users (exceeds MAX_USER_COUNT of 50)
        user_list = [f'user{i}@example.com' for i in range(51)]

        response = self.client.post(
            url,
            data={'user_list': user_list},
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('user_list', data['error'])

    @patch('qm_app.views.jira_views.jira_activity_summary_views.AsyncResult')
    def test_status_endpoint_returns_pending(self, mock_async_result):
        """Test GET endpoint returns PENDING for unknown task."""
        # Mock AsyncResult
        mock_result = MagicMock()
        mock_result.state = 'PENDING'
        mock_result.info = None
        mock_async_result.return_value = mock_result

        url = reverse('jira_activity_summary_status', kwargs={'task_id': 'unknown-task-id'})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['status'], 'PENDING')

    @patch('qm_app.views.jira_views.jira_activity_summary_views.AsyncResult')
    def test_status_endpoint_returns_completed(self, mock_async_result):
        """Test GET endpoint returns completed task with inline result."""
        # Mock AsyncResult
        mock_result = MagicMock()
        mock_result.state = 'SUCCESS'
        mock_result.result = {
            'total_users': 1,
            'user_summaries': [],
            'success': True
        }
        mock_async_result.return_value = mock_result

        url = reverse('jira_activity_summary_status', kwargs={'task_id': 'completed-task-id'})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['status'], 'COMPLETED')
        self.assertTrue(data['result_inline'])
        self.assertIn('result', data)


class TestSharedAPIUtilities(TestCase):
    """Test shared API utility functions."""

    def test_map_celery_state_success(self):
        """Test SUCCESS state maps to COMPLETED."""
        from qm_app.utils.api_utils import map_celery_state
        self.assertEqual(map_celery_state('SUCCESS'), 'COMPLETED')

    def test_map_celery_state_failure(self):
        """Test FAILURE state maps to FAILED."""
        from qm_app.utils.api_utils import map_celery_state
        self.assertEqual(map_celery_state('FAILURE'), 'FAILED')

    def test_map_celery_state_custom_states(self):
        """Test FETCHING, SUMMARIZING custom states pass through."""
        from qm_app.utils.api_utils import map_celery_state
        self.assertEqual(map_celery_state('FETCHING'), 'FETCHING')
        self.assertEqual(map_celery_state('SUMMARIZING'), 'SUMMARIZING')

    def test_map_celery_state_unknown_passthrough(self):
        """Test unknown state passes through unchanged."""
        from qm_app.utils.api_utils import map_celery_state
        self.assertEqual(map_celery_state('UNKNOWN_STATE'), 'UNKNOWN_STATE')

    def test_build_progress_response_full_info(self):
        """Test progress response with all fields populated."""
        from qm_app.utils.api_utils import build_progress_response

        info = {
            'progress_percent': 50,
            'current_user': 'test@example.com',
            'current_user_index': 2,
            'total_users': 5,
            'message': 'Fetching Jira activity...'
        }
        progress = build_progress_response(info)

        self.assertEqual(progress['percent'], 50)
        self.assertEqual(progress['current_user'], 'test@example.com')
        self.assertEqual(progress['current_user_index'], 2)
        self.assertEqual(progress['total_users'], 5)
        self.assertEqual(progress['message'], 'Fetching Jira activity...')

    def test_build_progress_response_non_dict_info(self):
        """Test progress response returns default for non-dict info."""
        from qm_app.utils.api_utils import build_progress_response

        progress = build_progress_response("some string")
        self.assertEqual(progress['percent'], 0)
        self.assertEqual(progress['message'], "some string")


class TestJiraSerializers(TestCase):
    """Test Jira serializers."""

    def test_request_serializer_valid_empty(self):
        """Test valid request with empty body."""
        from qm_app.serializers.jira_serializers import JiraActivitySummaryRequestSerializer

        serializer = JiraActivitySummaryRequestSerializer(data={})
        self.assertTrue(serializer.is_valid())

    def test_request_serializer_valid_with_users(self):
        """Test valid request with user_list."""
        from qm_app.serializers.jira_serializers import JiraActivitySummaryRequestSerializer

        data = {
            'user_list': ['user1@example.com', 'user2@example.com'],
            'timezone': 'UTC'
        }
        serializer = JiraActivitySummaryRequestSerializer(data=data)
        self.assertTrue(serializer.is_valid())

    def test_request_serializer_invalid_email(self):
        """Test validation error for invalid email format."""
        from qm_app.serializers.jira_serializers import JiraActivitySummaryRequestSerializer

        data = {
            'user_list': ['not-an-email']
        }
        serializer = JiraActivitySummaryRequestSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('user_list', serializer.errors)

    def test_request_serializer_invalid_timezone(self):
        """Test validation error for invalid timezone."""
        from qm_app.serializers.jira_serializers import JiraActivitySummaryRequestSerializer

        data = {
            'timezone': 'Invalid/Timezone'
        }
        serializer = JiraActivitySummaryRequestSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('timezone', serializer.errors)

    def test_request_serializer_timeout_boundaries(self):
        """Test timeout validation at boundaries."""
        from qm_app.serializers.jira_serializers import JiraActivitySummaryRequestSerializer

        # Valid: minimum
        serializer = JiraActivitySummaryRequestSerializer(data={'timeout_per_user': 5})
        self.assertTrue(serializer.is_valid())

        # Valid: maximum
        serializer = JiraActivitySummaryRequestSerializer(data={'timeout_per_user': 300})
        self.assertTrue(serializer.is_valid())

        # Invalid: below minimum
        serializer = JiraActivitySummaryRequestSerializer(data={'timeout_per_user': 4})
        self.assertFalse(serializer.is_valid())

        # Invalid: above maximum
        serializer = JiraActivitySummaryRequestSerializer(data={'timeout_per_user': 301})
        self.assertFalse(serializer.is_valid())
