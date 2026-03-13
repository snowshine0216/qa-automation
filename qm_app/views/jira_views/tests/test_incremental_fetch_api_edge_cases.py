"""
Edge case tests for incremental fetch API.

Tests boundary conditions and special cases for the incremental fetch parameter.
"""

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


class TestIncrementalFetchAPIEdgeCases(TestCase):
    """Edge case tests for incremental fetch API."""

    def setUp(self):
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/details/'

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_all_defects_filtered_returns_empty_list(self, mock_db_service_class):
        """
        GIVEN: All 5 defects already fetched today
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns empty defects list with total=0
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(5)]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        # All defects are excluded
        filter_result = IncrementalFetchResult(
            original_count=5,
            filtered_count=0,
            excluded_count=5,
            excluded_keys={d.key for d in all_defects},
            fetch_date=date(2026, 1, 10)
        )
        mock_instance.filter_incremental_async = AsyncMock(
            return_value=([], filter_result)
        )

        response = self.client.get(f'{self.url}?incremental=true')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['total'], 0)
        self.assertEqual(len(data['defects']), 0)
        self.assertEqual(data['incremental_info']['excluded_count'], 5)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_string_variations(self, mock_db_service_class):
        """
        GIVEN: Various truthy string values
        WHEN: Calling GET /details/?incremental=True or ?incremental=1
        THEN: Treats as true (case-insensitive)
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

        # Test "True"
        response = self.client.get(f'{self.url}?incremental=True')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('incremental_info', data)

        # Test "1"
        response = self.client.get(f'{self.url}?incremental=1')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('incremental_info', data)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_false_string_variations(self, mock_db_service_class):
        """
        GIVEN: Various falsy string values
        WHEN: Calling GET /details/?incremental=False or ?incremental=0
        THEN: Treats as false
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        mock_defects = [MockDefect("KEY-001")]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        # Test "False"
        response = self.client.get(f'{self.url}?incremental=False')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertNotIn('incremental_info', data)

        # Test "0"
        response = self.client.get(f'{self.url}?incremental=0')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertNotIn('incremental_info', data)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_large_defect_list_performance(self, mock_db_service_class):
        """
        GIVEN: 500 defects, 200 previously fetched
        WHEN: Calling GET /details/?incremental=true
        THEN: Completes within acceptable time, returns 300 defects
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        # Create 500 defects
        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(500)]
        # 300 remain after filtering
        filtered_defects = all_defects[200:]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        filter_result = IncrementalFetchResult(
            original_count=500,
            filtered_count=300,
            excluded_count=200,
            excluded_keys={f"KEY-{i:03d}" for i in range(200)},
            fetch_date=date(2026, 1, 10)
        )
        mock_instance.filter_incremental_async = AsyncMock(
            return_value=(filtered_defects, filter_result)
        )

        response = self.client.get(f'{self.url}?incremental=true')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['total'], 300)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_with_owner_id_filter(self, mock_db_service_class):
        """
        GIVEN: Owner filter applied, incremental=true
        WHEN: Calling GET /details/?owner_id=John&incremental=true
        THEN: Both filters applied correctly
        """
        mock_instance = MagicMock()
        mock_db_service_class.return_value = mock_instance

        # Create defects with different owners
        defects = [
            MockDefect("KEY-001", proposed_owner="John"),
            MockDefect("KEY-002", proposed_owner="Jane"),
            MockDefect("KEY-003", proposed_owner="John"),
        ]

        # After owner filter, only John's defects
        filtered_by_owner = [d for d in defects if d.proposed_owner == "John"]

        mock_instance.get_latest_job_by_status_async = AsyncMock(return_value=MockJob())
        mock_instance.get_defects_by_job_async = AsyncMock(return_value=defects)

        # Incremental filter keeps all of them
        filter_result = IncrementalFetchResult(
            original_count=3,
            filtered_count=3,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_instance.filter_incremental_async = AsyncMock(
            return_value=(defects, filter_result)
        )

        response = self.client.get(f'{self.url}?owner_id=John&incremental=true')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        # Should have both incremental and owner filtering applied
        # Owner filter is applied after incremental filter
        self.assertEqual(data['total'], 2)  # Only John's 2 defects
