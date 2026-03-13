"""
TDD Test Cases for Jira Activity Summary API Throttling.

Tests rate limiting on POST (task creation) and GET (polling) endpoints.

Run: python -m pytest qm_app/services/jira_service/tests/test_jira_activity_api_throttling.py -v

Design Reference:
    qm_app/services/jira_service/docs/jira_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md Section 5.2
"""

import time
from unittest.mock import patch, MagicMock
from django.test import TestCase, Client, override_settings
from django.core.cache import cache


class TestJiraActivitySummaryThrottling(TestCase):
    """Test rate limiting on Jira Activity Summary endpoints."""

    def setUp(self):
        """Set up test client and clear cache before each test."""
        self.client = Client()
        cache.clear()

    def tearDown(self):
        """Clear cache after each test."""
        cache.clear()

    # === POST Throttle Tests ===

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '2/min',  # Low limit for testing
            }
        }
    )
    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_post_throttle_limits_requests(self, mock_task):
        """Test that POST endpoint is throttled after limit exceeded."""
        # Mock task to return a task ID
        mock_task.return_value = MagicMock(id='test-task-id')

        # First 2 requests should succeed (within rate limit)
        for i in range(2):
            response = self.client.post(
                '/api/jira/activity-summary/',
                data={'user_list': ['test@example.com']},
                content_type='application/json'
            )
            self.assertEqual(
                response.status_code, 202,
                f"Request {i + 1} should succeed (202 Accepted)"
            )

        # Third request should be throttled
        response = self.client.post(
            '/api/jira/activity-summary/',
            data={'user_list': ['test@example.com']},
            content_type='application/json'
        )
        self.assertEqual(
            response.status_code, 429,
            "Request 3 should be throttled (429 Too Many Requests)"
        )

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '2/min',
            }
        }
    )
    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_post_throttle_returns_429(self, mock_task):
        """Test that exceeded throttle returns HTTP 429 with proper message."""
        mock_task.return_value = MagicMock(id='test-task-id')

        # Exhaust rate limit
        for _ in range(2):
            self.client.post(
                '/api/jira/activity-summary/',
                data={'user_list': ['test@example.com']},
                content_type='application/json'
            )

        # Next request should return 429 with throttle message
        response = self.client.post(
            '/api/jira/activity-summary/',
            data={'user_list': ['test@example.com']},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 429)
        response_data = response.json()
        self.assertIn('detail', response_data)
        self.assertIn('throttled', response_data['detail'].lower())

    # === GET Throttle Tests ===

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_polling': '3/min',  # Low limit for testing
            }
        }
    )
    def test_get_throttle_limits_polling(self):
        """Test that GET endpoint is throttled after limit exceeded."""
        task_id = 'test-task-id-123'

        # First 3 requests should succeed
        for i in range(3):
            response = self.client.get(f'/api/jira/activity-summary/{task_id}/')
            self.assertEqual(
                response.status_code, 200,
                f"Request {i + 1} should succeed (200 OK)"
            )

        # Fourth request should be throttled
        response = self.client.get(f'/api/jira/activity-summary/{task_id}/')
        self.assertEqual(
            response.status_code, 429,
            "Request 4 should be throttled (429 Too Many Requests)"
        )

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_polling': '3/min',
            }
        }
    )
    def test_get_throttle_returns_429(self):
        """Test that exceeded GET throttle returns HTTP 429."""
        task_id = 'test-task-id-456'

        # Exhaust rate limit
        for _ in range(3):
            self.client.get(f'/api/jira/activity-summary/{task_id}/')

        # Next request should return 429
        response = self.client.get(f'/api/jira/activity-summary/{task_id}/')
        self.assertEqual(response.status_code, 429)
        response_data = response.json()
        self.assertIn('detail', response_data)

    # === Edge Cases ===

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_polling': '2/min',
            }
        }
    )
    def test_throttle_response_includes_retry_after(self):
        """Test that 429 response includes Retry-After header or message."""
        task_id = 'test-task-id-789'

        # Exhaust rate limit
        for _ in range(2):
            self.client.get(f'/api/jira/activity-summary/{task_id}/')

        # Throttled request should include retry information
        response = self.client.get(f'/api/jira/activity-summary/{task_id}/')
        self.assertEqual(response.status_code, 429)

        # DRF throttling typically includes expected wait time in detail message
        response_data = response.json()
        self.assertIn('detail', response_data)
        # The message typically includes "Expected available in X seconds"
        self.assertTrue(
            'second' in response_data['detail'].lower() or
            'retry' in response_data['detail'].lower(),
            "Response should include retry timing information"
        )

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_polling': '2/min',
            }
        }
    )
    def test_different_ips_not_throttled_together(self):
        """Test that throttling is per-IP, not global."""
        task_id = 'test-task-id-multi-ip'

        # Exhaust rate limit from first IP (default)
        for _ in range(2):
            response = self.client.get(f'/api/jira/activity-summary/{task_id}/')
            self.assertEqual(response.status_code, 200)

        # Third request from same IP should be throttled
        response = self.client.get(f'/api/jira/activity-summary/{task_id}/')
        self.assertEqual(response.status_code, 429)

        # Request from different IP should succeed
        # Simulate different IP by using REMOTE_ADDR
        response = self.client.get(
            f'/api/jira/activity-summary/{task_id}/',
            REMOTE_ADDR='192.168.1.100'
        )
        self.assertEqual(
            response.status_code, 200,
            "Request from different IP should not be throttled"
        )

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '2/min',
                'activity_summary_polling': '3/min',
            }
        }
    )
    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_post_and_get_have_separate_limits(self, mock_task):
        """Test that POST and GET endpoints have independent throttle limits."""
        mock_task.return_value = MagicMock(id='test-task-separate')
        task_id = 'test-task-separate'

        # Exhaust POST limit (2/min)
        for _ in range(2):
            response = self.client.post(
                '/api/jira/activity-summary/',
                data={'user_list': ['test@example.com']},
                content_type='application/json'
            )
            self.assertEqual(response.status_code, 202)

        # POST should now be throttled
        response = self.client.post(
            '/api/jira/activity-summary/',
            data={'user_list': ['test@example.com']},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 429)

        # GET should still work (separate limit of 3/min)
        for i in range(3):
            response = self.client.get(f'/api/jira/activity-summary/{task_id}/')
            self.assertEqual(
                response.status_code, 200,
                f"GET request {i + 1} should succeed despite POST being throttled"
            )

        # Fourth GET should be throttled
        response = self.client.get(f'/api/jira/activity-summary/{task_id}/')
        self.assertEqual(response.status_code, 429)
