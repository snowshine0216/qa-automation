"""
Negative/edge case tests for incremental fetch API.

Tests error handling and edge cases for the incremental fetch parameter.
"""

from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch, AsyncMock, MagicMock


class MockJob:
    """Mock CustomerDefectJobStatus for testing."""

    def __init__(self, job_id="test-job-123"):
        self.job_id = job_id


class TestIncrementalFetchAPINegative(TestCase):
    """Negative/edge case tests for incremental fetch API."""

    def setUp(self):
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/details/'

    def test_invalid_incremental_param_string(self):
        """
        GIVEN: incremental="invalid_string"
        WHEN: Calling GET /details/?incremental=invalid_string
        THEN: Returns 400 with error message
        """
        response = self.client.get(f'{self.url}?incremental=invalid_string')

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('Invalid incremental parameter', data.get('error', ''))

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_db_service_error_fails_gracefully(self, mock_db_service_class):
        """
        GIVEN: CustomerDefectDBService.filter_incremental_async raises exception
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns 500 with error, does not crash
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=[])
        mock_instance.filter_incremental_async = AsyncMock(
            side_effect=Exception("Database connection error")
        )

        response = self.client.get(f'{self.url}?incremental=true')

        self.assertEqual(response.status_code, 500)
        data = response.json()
        self.assertFalse(data['success'])

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_filter_error_fails_gracefully(self, mock_db_service_class):
        """
        GIVEN: filter_incremental_async raises exception
        WHEN: Request completes
        THEN: Returns error response, logs exception
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        # Mock the job successfully
        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=[MagicMock()])

        # But filter fails
        mock_instance.filter_incremental_async = AsyncMock(
            side_effect=ValueError("Filter operation failed")
        )

        response = self.client.get(f'{self.url}?incremental=true')

        self.assertEqual(response.status_code, 500)
        data = response.json()
        self.assertFalse(data['success'])

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_no_completed_job_returns_404(self, mock_db_service_class):
        """
        GIVEN: No completed job exists
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns 404 (same behavior as without incremental)
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        # No completed job
        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=None)

        response = self.client.get(f'{self.url}?incremental=true')

        self.assertEqual(response.status_code, 404)
        data = response.json()
        self.assertFalse(data['success'])
