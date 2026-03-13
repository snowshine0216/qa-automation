"""
Test cases for Activity Summary API rate limiting.

Tests verify that DRF throttling is properly applied to:
- POST /api/github/activity-summary/ (ActivitySummaryStartThrottle)
- GET /api/github/activity-summary/{task_id}/ (ActivitySummaryPollingThrottle)

Design Reference: 07_RATE_LIMITING_FIX_PLAN.md Section 6
"""

import pytest
from django.test import override_settings
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework import status
from unittest.mock import patch, MagicMock


@pytest.mark.django_db
class TestActivitySummaryThrottling:
    """Test rate limiting on Activity Summary endpoints."""

    @pytest.fixture(autouse=True)
    def clear_cache(self):
        """Clear cache before each test to ensure throttle isolation."""
        cache.clear()
        yield
        cache.clear()

    @pytest.fixture
    def client(self):
        """Create API client for testing."""
        return APIClient()

    @pytest.fixture
    def mock_celery_task(self):
        """Mock Celery task to prevent actual task execution."""
        with patch('qm_app.tasks.github_activity_tasks.summarize_github_activity_task.delay') as mock:
            mock_result = MagicMock()
            mock_result.id = 'test-task-id-123'
            mock.return_value = mock_result
            yield mock

    @pytest.fixture
    def mock_async_result(self):
        """Mock AsyncResult for GET endpoint tests."""
        with patch('qm_app.views.github_activity_views.github_activity_views.AsyncResult') as mock:
            mock_result = MagicMock()
            mock_result.state = 'PENDING'
            mock_result.info = None
            mock.return_value = mock_result
            yield mock

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '2/min',  # Low limit for testing
                'activity_summary_polling': '60/min',  # Keep polling rate high
            }
        }
    )
    def test_post_throttle_limits_requests(self, client, mock_celery_task):
        """Test that POST endpoint is throttled after limit exceeded."""
        url = '/api/github/activity-summary/'
        valid_payload = {
            'user_list': ['test_user'],
            'start_time': '2026-01-01T00:00:00+08:00',
            'end_time': '2026-01-14T23:59:59+08:00'
        }

        # First 2 requests should succeed (202 Accepted)
        for i in range(2):
            response = client.post(url, valid_payload, format='json')
            assert response.status_code == status.HTTP_202_ACCEPTED, \
                f"Request {i + 1} should succeed, got {response.status_code}"

        # Third request should be throttled
        response = client.post(url, valid_payload, format='json')
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS, \
            "Third request should be throttled"

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '10/min',  # Keep start rate high
                'activity_summary_polling': '3/min',  # Low limit for testing
            }
        }
    )
    def test_get_throttle_limits_polling(self, client, mock_async_result):
        """Test that GET endpoint is throttled after limit exceeded."""
        url = '/api/github/activity-summary/test-task-id/'

        # First 3 requests should succeed (return 200 with PENDING status)
        for i in range(3):
            response = client.get(url)
            assert response.status_code == status.HTTP_200_OK, \
                f"Request {i + 1} should succeed, got {response.status_code}"

        # Fourth request should be throttled
        response = client.get(url)
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS, \
            "Fourth request should be throttled"

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '1/min',
                'activity_summary_polling': '60/min',
            }
        }
    )
    def test_throttle_response_includes_detail(self, client, mock_celery_task):
        """Test that 429 response includes detail message."""
        url = '/api/github/activity-summary/'
        valid_payload = {
            'user_list': ['test_user'],
            'start_time': '2026-01-01T00:00:00+08:00',
            'end_time': '2026-01-14T23:59:59+08:00'
        }

        # First request succeeds
        response = client.post(url, valid_payload, format='json')
        assert response.status_code == status.HTTP_202_ACCEPTED

        # Second request is throttled
        response = client.post(url, valid_payload, format='json')
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS

        # Check response contains throttle detail
        data = response.json()
        assert 'detail' in data, "Throttle response should include 'detail' field"
        assert 'throttled' in data['detail'].lower(), \
            "Detail message should mention throttling"

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '2/min',
                'activity_summary_polling': '3/min',
            }
        }
    )
    def test_throttles_are_independent(self, client, mock_celery_task, mock_async_result):
        """Test that POST and GET throttles are independent."""
        post_url = '/api/github/activity-summary/'
        get_url = '/api/github/activity-summary/test-task-id/'
        valid_payload = {
            'user_list': ['test_user'],
            'start_time': '2026-01-01T00:00:00+08:00',
            'end_time': '2026-01-14T23:59:59+08:00'
        }

        # Exhaust POST throttle (2 requests)
        for _ in range(2):
            response = client.post(post_url, valid_payload, format='json')
            assert response.status_code == status.HTTP_202_ACCEPTED

        # POST should now be throttled
        response = client.post(post_url, valid_payload, format='json')
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS

        # GET should still work (independent throttle)
        for i in range(3):
            response = client.get(get_url)
            assert response.status_code == status.HTTP_200_OK, \
                f"GET request {i + 1} should succeed despite POST throttle"

        # Now GET should be throttled
        response = client.get(get_url)
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS

    def test_throttles_use_correct_scopes(self):
        """Test that throttle classes use correct scope names."""
        from qm_app.utils.throttles import (
            ActivitySummaryStartThrottle,
            ActivitySummaryPollingThrottle
        )

        assert ActivitySummaryStartThrottle.scope == 'activity_summary_start', \
            "Start throttle should use 'activity_summary_start' scope"
        assert ActivitySummaryPollingThrottle.scope == 'activity_summary_polling', \
            "Polling throttle should use 'activity_summary_polling' scope"

    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '10/min',  # Production rate
                'activity_summary_polling': '60/min',
            }
        }
    )
    def test_production_rate_allows_reasonable_usage(self, client, mock_celery_task):
        """Test that production rate (10/min) allows reasonable usage."""
        url = '/api/github/activity-summary/'
        valid_payload = {
            'user_list': ['test_user'],
            'start_time': '2026-01-01T00:00:00+08:00',
            'end_time': '2026-01-14T23:59:59+08:00'
        }

        # Should allow 10 requests without throttling
        for i in range(10):
            response = client.post(url, valid_payload, format='json')
            assert response.status_code == status.HTTP_202_ACCEPTED, \
                f"Request {i + 1}/10 should succeed under production rate"

        # 11th request should be throttled
        response = client.post(url, valid_payload, format='json')
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS, \
            "11th request should be throttled under 10/min rate"
