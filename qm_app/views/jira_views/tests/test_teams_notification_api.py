# File: qm_app/views/jira_views/tests/test_teams_notification_api.py
"""
Unit Tests for Teams Notification API Endpoint

Tests for POST /api/jira/customer-defects/notify-teams
"""

from datetime import date
from unittest.mock import patch, MagicMock, AsyncMock
from django.test import TestCase
from rest_framework.test import APIClient

from qm_app.services.jira_service.customer_defect_service.models.incremental_fetch_models import (
    IncrementalFetchResult
)


class MockDefect:
    """Mock CustomerDefectDetails for testing."""

    def __init__(self, key, **kwargs):
        self.key = key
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
        self.url = kwargs.get('url', f'https://jira.example.com/{key}')
        self.affected_customers_text = kwargs.get('affected_customers_text', '')


class TestTeamsNotificationAPIEndpoint(TestCase):
    """Test the Teams notification API endpoint."""

    def setUp(self):
        """Set up test client."""
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/notify-teams/'

    def test_invalid_category_returns_400(self):
        """
        GIVEN: The notify-teams endpoint is configured
        WHEN: Making a POST request with invalid category
        THEN: Returns 400 (proving endpoint exists and handles validation)
        """
        response = self.client.post(self.url, {'category': 'invalid'}, format='json')

        # Should be 400 (invalid category - endpoint exists and handles validation)
        self.assertEqual(response.status_code, 400)

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_notify_success(self, mock_db_service, mock_notification_service):
        """
        GIVEN: Valid category parameter and defects exist
        WHEN: POST /api/jira/customer-defects/notify-teams with category=unscheduled
        THEN: Returns success with notification details
        """
        # Mock DB service to return defects
        mock_db = MagicMock()
        mock_defect = MagicMock(
            key='BCDA-001',
            summary='Test defect',
            description='Test description',
            category='unscheduled',
            status='Open',
            priority='High',
            proposed_owner='Test Owner'
        )
        mock_db.get_latest_job_by_status_async = AsyncMock(return_value=MagicMock(
            job_id='test-job-123'
        ))
        mock_db.get_defects_by_job_async = AsyncMock(return_value=[mock_defect])
        # Mock filter_incremental_async for default incremental=True
        filter_result = IncrementalFetchResult(
            original_count=1, filtered_count=1, excluded_count=0, fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(return_value=([mock_defect], filter_result))
        mock_db_service.return_value = mock_db

        # Mock notification service
        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True,
            cards_sent=1,
            defects_notified=1,
            message='Sent 1/1 cards',
            errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {'category': 'unscheduled'}, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get('success'))

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_notify_no_defects(self, mock_db_service, mock_notification_service):
        """
        GIVEN: No defects found for the category
        WHEN: POST /api/jira/customer-defects/notify-teams
        THEN: Returns success with 0 defects notified
        """
        # Mock DB service to return no defects
        mock_db = MagicMock()
        mock_db.get_latest_job_by_status_async = AsyncMock(return_value=MagicMock(
            job_id='test-job-123'
        ))
        mock_db.get_defects_by_job_async = AsyncMock(return_value=[])
        # Mock filter_incremental_async for default incremental=True
        filter_result = IncrementalFetchResult(
            original_count=0, filtered_count=0, excluded_count=0, fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(return_value=([], filter_result))
        mock_db_service.return_value = mock_db

        # Mock notification service
        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True,
            cards_sent=0,
            defects_notified=0,
            message='No defects to notify',
            errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {'category': 'unscheduled'}, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get('success'))
        self.assertEqual(data.get('defects_notified', 0), 0)

    def test_notify_invalid_category(self):
        """
        GIVEN: Invalid category parameter
        WHEN: POST /api/jira/customer-defects/notify-teams with category=invalid
        THEN: Returns 400 error
        """
        response = self.client.post(self.url, {'category': 'invalid_category'}, format='json')

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data.get('success'))

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_notify_no_completed_job(self, mock_db_service):
        """
        GIVEN: No completed job exists
        WHEN: POST /api/jira/customer-defects/notify-teams
        THEN: Returns 404 error
        """
        # Mock DB service to return no job
        mock_db = MagicMock()
        mock_db.get_latest_job_by_status_async = AsyncMock(return_value=None)
        mock_db_service.return_value = mock_db

        response = self.client.post(self.url, {'category': 'unscheduled'}, format='json')

        self.assertEqual(response.status_code, 404)
        data = response.json()
        self.assertFalse(data.get('success'))

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_notify_with_custom_webhook_url(self, mock_db_service, mock_notification_service):
        """
        GIVEN: Custom webhook URL provided
        WHEN: POST with webhook_url parameter
        THEN: Uses the custom webhook URL
        """
        # Mock DB service
        mock_db = MagicMock()
        mock_defect = MagicMock(
            key='TEST-1', summary='Test', description='Desc', category='unscheduled',
            status='Open', priority='High', proposed_owner='Owner'
        )
        mock_db.get_latest_job_by_status_async = AsyncMock(return_value=MagicMock(job_id='test'))
        mock_db.get_defects_by_job_async = AsyncMock(return_value=[mock_defect])
        # Mock filter_incremental_async for default incremental=True
        filter_result = IncrementalFetchResult(
            original_count=1, filtered_count=1, excluded_count=0, fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(return_value=([mock_defect], filter_result))
        mock_db_service.return_value = mock_db

        # Mock notification service
        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=1, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        custom_url = 'https://custom.webhook.url/test'
        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'webhook_url': custom_url
        }, format='json')

        self.assertEqual(response.status_code, 200)

        # Verify custom webhook was passed
        mock_service.send_defect_notification.assert_called_once()
        call_kwargs = mock_service.send_defect_notification.call_args[1]
        self.assertEqual(call_kwargs.get('webhook_url'), custom_url)


class TestTeamsNotificationIncrementalFetch(TestCase):
    """Tests for incremental fetch support in Teams notification endpoint."""

    def setUp(self):
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/notify-teams/'

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_filters_defects(self, mock_db_service, mock_notification_service):
        """
        GIVEN: 10 defects, 3 already fetched today
        WHEN: POST with incremental=true
        THEN: Only notifies for 7 new defects
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        # Create mock defects
        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(10)]
        filtered_defects = all_defects[3:]  # 7 defects after filtering

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        # Mock incremental filter
        filter_result = IncrementalFetchResult(
            original_count=10,
            filtered_count=7,
            excluded_count=3,
            excluded_keys={"KEY-000", "KEY-001", "KEY-002"},
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(filtered_defects, filter_result)
        )

        # Mock notification service
        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True,
            cards_sent=1,
            defects_notified=7,
            message='Sent 1/1 cards',
            errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': True
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['defects_notified'], 7)

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_includes_metadata(self, mock_db_service, mock_notification_service):
        """
        GIVEN: Incremental mode enabled
        WHEN: POST with incremental=true
        THEN: Response includes incremental_info object
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        mock_defects = [MockDefect("KEY-001")]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        filter_result = IncrementalFetchResult(
            original_count=5,
            filtered_count=1,
            excluded_count=4,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(mock_defects, filter_result)
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=1, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': True
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('incremental_info', data)
        self.assertEqual(data['incremental_info']['original_count'], 5)
        self.assertEqual(data['incremental_info']['filtered_count'], 1)
        self.assertEqual(data['incremental_info']['excluded_count'], 4)
        self.assertEqual(data['incremental_info']['fetch_date'], '2026-01-10')

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_false_no_filtering(self, mock_db_service, mock_notification_service):
        """
        GIVEN: 10 defects
        WHEN: POST with incremental=false
        THEN: All 10 defects are notified, no incremental_info in response
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        mock_defects = [MockDefect(f"KEY-{i:03d}") for i in range(10)]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=10, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': False
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['defects_notified'], 10)
        self.assertNotIn('incremental_info', data)
        mock_db.filter_incremental_async.assert_not_called()

    def test_invalid_incremental_param_returns_400(self):
        """
        GIVEN: Invalid incremental parameter value
        WHEN: POST with incremental="maybe"
        THEN: Returns 400 error
        """
        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': 'maybe'
        }, format='json')

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('Invalid incremental parameter', data['error'])

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_with_limit(self, mock_db_service, mock_notification_service):
        """
        GIVEN: 20 new defects, limit=10, incremental=true
        WHEN: POST with both parameters
        THEN: Limit applied after incremental filter
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(20)]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        # After incremental filter, all 20 remain
        filter_result = IncrementalFetchResult(
            original_count=20,
            filtered_count=20,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(all_defects, filter_result)
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=10, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': True,
            'limit': 10
        }, format='json')

        self.assertEqual(response.status_code, 200)
        # Verify limit is applied (only 10 defects in notification)
        call_args = mock_service.send_defect_notification.call_args
        api_response = call_args[1].get('api_response') or call_args[0][0]
        self.assertEqual(len(api_response['defects']), 10)

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_string_true(self, mock_db_service, mock_notification_service):
        """
        GIVEN: incremental parameter as string "true"
        WHEN: POST with incremental="true"
        THEN: Correctly parses and applies incremental filtering
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        mock_defects = [MockDefect("KEY-001")]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        filter_result = IncrementalFetchResult(
            original_count=1,
            filtered_count=1,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(mock_defects, filter_result)
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=1, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': 'true'  # String, not boolean
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('incremental_info', data)
        mock_db.filter_incremental_async.assert_called_once()

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_without_incremental_defaults_true(self, mock_db_service, mock_notification_service):
        """
        GIVEN: Request without incremental parameter
        WHEN: POST without incremental
        THEN: Defaults to True, filtering applied, incremental_info in response
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        mock_defects = [MockDefect("KEY-001")]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        filter_result = IncrementalFetchResult(
            original_count=1,
            filtered_count=1,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(mock_defects, filter_result)
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=1, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled'
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        # Default is now True, so incremental_info should be present
        self.assertIn('incremental_info', data)
        mock_db.filter_incremental_async.assert_called_once()

    @patch('qm_app.services.teams_service.customer_defect_notification_service.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_all_excluded_sends_empty_notification(
        self, mock_db_service, mock_notification_service
    ):
        """
        GIVEN: All defects already fetched today
        WHEN: POST with incremental=true
        THEN: Sends notification with 0 defects
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(5)]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        # All defects excluded
        filter_result = IncrementalFetchResult(
            original_count=5,
            filtered_count=0,
            excluded_count=5,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=([], filter_result)  # Empty list
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=0, defects_notified=0,
            message='No defects to notify', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': True
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['defects_notified'], 0)
        self.assertEqual(data['incremental_info']['excluded_count'], 5)
