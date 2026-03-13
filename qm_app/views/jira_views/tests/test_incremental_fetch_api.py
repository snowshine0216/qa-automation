"""
Happy path tests for incremental fetch API parameter.

Tests that the incremental=true parameter correctly filters defects
that have already been fetched today.
"""

import pytest
from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch, AsyncMock, MagicMock
from datetime import date

from qm_app.services.jira_service.customer_defect_service.models.incremental_fetch_models import (
    IncrementalFetchResult
)


class MockJob:
    """Mock CustomerDefectJobStatus for testing."""

    def __init__(self, job_id="test-job-123"):
        self.job_id = job_id


class MockDefect:
    """Mock CustomerDefectDetails for testing."""

    def __init__(self, key, **kwargs):
        self.key = key
        self.defect_id = kwargs.get('defect_id', 1)
        self.summary = kwargs.get('summary', f'Summary for {key}')
        self.description = kwargs.get('description', '')
        self.category = kwargs.get('category', 'unscheduled')
        self.status = kwargs.get('status', 'Open')
        self.priority = kwargs.get('priority', 'High')
        self.assignee = kwargs.get('assignee', 'test@example.com')
        self.reporter = kwargs.get('reporter', 'reporter@example.com')
        self.proposed_owner = kwargs.get('proposed_owner', 'John')
        self.new_proposed_owner = kwargs.get('new_proposed_owner', None)
        self.reason = kwargs.get('reason', None)
        self.confidence = kwargs.get('confidence', None)
        self.defect_created = kwargs.get('defect_created', None)
        self.defect_updated = kwargs.get('defect_updated', None)
        self.issuetype = kwargs.get('issuetype', 'Bug')
        self.project = kwargs.get('project', 'TEST')
        self.labels = kwargs.get('labels', [])
        self.components = kwargs.get('components', [])
        self.fix_versions = kwargs.get('fix_versions', [])
        self.resolution = kwargs.get('resolution', None)
        self.url = kwargs.get('url', f'https://jira.example.com/{key}')
        self.affected_customers_text = kwargs.get('affected_customers_text', '')


class TestIncrementalFetchAPIHappyPath(TestCase):
    """Happy path tests for incremental fetch API parameter."""

    def setUp(self):
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/details/'

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_false_returns_all_defects(self, mock_db_service_class):
        """
        GIVEN: 10 defects, 3 fetched earlier today
        WHEN: Calling GET /details/?incremental=false
        THEN: Returns all 10 defects
        """
        # Setup mock
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        # Create 10 mock defects
        mock_defects = [MockDefect(f"KEY-{i:03d}") for i in range(10)]

        # Setup async mocks
        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        response = self.client.get(f'{self.url}?incremental=false')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['total'], 10)
        self.assertEqual(len(data['defects']), 10)
        # incremental_info should NOT be in response when incremental=false
        self.assertNotIn('incremental_info', data)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_filters_todays_fetches(self, mock_db_service_class):
        """
        GIVEN: 10 defects, 3 fetched earlier today
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns 7 defects (excludes 3)
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        # Create 10 mock defects
        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(10)]
        # After filtering, only 7 remain
        filtered_defects = all_defects[3:]  # Exclude first 3

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        # Mock filter_incremental_async to return filtered results
        filter_result = IncrementalFetchResult(
            original_count=10,
            filtered_count=7,
            excluded_count=3,
            excluded_keys={"KEY-000", "KEY-001", "KEY-002"},
            fetch_date=date(2026, 1, 10)
        )
        mock_instance.filter_incremental_async = AsyncMock(
            return_value=(filtered_defects, filter_result)
        )

        response = self.client.get(f'{self.url}?incremental=true')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['total'], 7)
        self.assertEqual(len(data['defects']), 7)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_includes_metadata(self, mock_db_service_class):
        """
        GIVEN: Incremental fetch request
        WHEN: Calling GET /details/?incremental=true
        THEN: Response includes incremental_info object
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(5)]
        filtered_defects = all_defects[2:]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        filter_result = IncrementalFetchResult(
            original_count=5,
            filtered_count=3,
            excluded_count=2,
            excluded_keys={"KEY-000", "KEY-001"},
            fetch_date=date(2026, 1, 10)
        )
        mock_instance.filter_incremental_async = AsyncMock(
            return_value=(filtered_defects, filter_result)
        )

        response = self.client.get(f'{self.url}?incremental=true')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('incremental_info', data)
        self.assertEqual(data['incremental_info']['original_count'], 5)
        self.assertEqual(data['incremental_info']['filtered_count'], 3)
        self.assertEqual(data['incremental_info']['excluded_count'], 2)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_response_contains_fetch_date(self, mock_db_service_class):
        """
        GIVEN: Incremental fetch returns 7 defects
        WHEN: Request completes successfully
        THEN: Response incremental_info contains correct fetch_date (Shanghai timezone)
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        mock_defects = [MockDefect("KEY-001")]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        filter_result = IncrementalFetchResult(
            original_count=1,
            filtered_count=1,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_instance.filter_incremental_async = AsyncMock(
            return_value=(mock_defects, filter_result)
        )

        response = self.client.get(f'{self.url}?incremental=true')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('incremental_info', data)
        self.assertEqual(data['incremental_info']['fetch_date'], '2026-01-10')

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_without_incremental_param_defaults_false(self, mock_db_service_class):
        """
        GIVEN: Request without incremental parameter
        WHEN: Calling GET /details/
        THEN: Returns all defects, no filtering
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        mock_defects = [MockDefect(f"KEY-{i:03d}") for i in range(5)]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['total'], 5)
        # filter_incremental_async should NOT be called
        mock_instance.filter_incremental_async.assert_not_called()
        # incremental_info should NOT be in response
        self.assertNotIn('incremental_info', data)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_with_category_filter(self, mock_db_service_class):
        """
        GIVEN: Category=unscheduled, incremental=true
        WHEN: Calling GET /details/?category=unscheduled&incremental=true
        THEN: Filters based on unscheduled-specific history
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        mock_defects = [MockDefect(f"KEY-{i:03d}", category='unscheduled') for i in range(3)]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        filter_result = IncrementalFetchResult(
            original_count=3,
            filtered_count=3,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_instance.filter_incremental_async = AsyncMock(
            return_value=(mock_defects, filter_result)
        )

        response = self.client.get(f'{self.url}?category=unscheduled&incremental=true')

        self.assertEqual(response.status_code, 200)
        # Verify filter was called with category
        mock_instance.filter_incremental_async.assert_called_once()
        call_args = mock_instance.filter_incremental_async.call_args
        # Category should be passed to filter
        self.assertEqual(call_args[1].get('category') or call_args[0][1], 'unscheduled')

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_combined_with_limit(self, mock_db_service_class):
        """
        GIVEN: 20 new defects, limit=10, incremental=true
        WHEN: Calling GET /details/?limit=10&incremental=true
        THEN: Returns 10 defects (limit applied after incremental filter)
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        # 20 defects before any filtering
        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(20)]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        # After incremental filter, all 20 remain (none fetched today)
        filter_result = IncrementalFetchResult(
            original_count=20,
            filtered_count=20,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_instance.filter_incremental_async = AsyncMock(
            return_value=(all_defects, filter_result)
        )

        response = self.client.get(f'{self.url}?limit=10&incremental=true')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        # Limit should apply after incremental filtering
        self.assertEqual(len(data['defects']), 10)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_first_call_of_day_returns_all(self, mock_db_service_class):
        """
        GIVEN: No fetch history for today
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns all defects (nothing to exclude)
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        mock_defects = [MockDefect(f"KEY-{i:03d}") for i in range(5)]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        # First call of day - no exclusions
        filter_result = IncrementalFetchResult(
            original_count=5,
            filtered_count=5,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_instance.filter_incremental_async = AsyncMock(
            return_value=(mock_defects, filter_result)
        )

        response = self.client.get(f'{self.url}?incremental=true')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['total'], 5)
        self.assertEqual(data['incremental_info']['excluded_count'], 0)
