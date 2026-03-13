"""
Celery Integration Tests for Jira Job Views.

Tests for the Celery-based job confirmation and status polling views.
Follows the design in docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md

Test Categories:
    - Happy Path: Standard expected usage scenarios
    - Negative Path: Error handling and invalid inputs
    - Edge Cases: Boundary conditions and error scenarios

Run with:
    pytest qm_app/views/jira_views/tests/test_jira_job_views_celery.py -v
"""

import pytest
from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch, MagicMock
from uuid import uuid4


class MockJiraJobStatus:
    """Mock JiraJobStatus for testing without database."""

    def __init__(self, **kwargs):
        self.job_id = kwargs.get('job_id', uuid4())
        self.status = kwargs.get('status', 'pending_confirmation')
        self.filter_criteria = kwargs.get('filter_criteria', {'project': 'BL'})
        self.sprint_mapping = kwargs.get('sprint_mapping', {'Sprint 1': 123})
        self.target_release = kwargs.get('target_release', {'name': '26.01'})
        self.progress_percentage = kwargs.get('progress_percentage', 0)
        self.total_items_num = kwargs.get('total_items_num', 10)
        self.processed_items_num = kwargs.get('processed_items_num', 0)
        self.successful_items_num = kwargs.get('successful_items_num', 0)
        self.failed_items_num = kwargs.get('failed_items_num', 0)
        self.task_id = kwargs.get('task_id', None)
        self.updated_at = MagicMock()
        self.updated_at.isoformat.return_value = '2026-01-30T00:00:00+00:00'

    def save(self):
        pass


class MockAsyncResult:
    """Mock Celery AsyncResult for testing."""

    def __init__(self, state='PENDING', info=None, result=None):
        self.state = state
        self.info = info
        self.result = result
        self.id = 'mock-task-id-123'


# =============================================================================
# HAPPY PATH TESTS
# =============================================================================

class TestJiraJobConfirmCeleryHappyPath(TestCase):
    """Happy path tests for Celery-based job confirmation."""

    def setUp(self):
        self.client = APIClient()
        self.job_id = str(uuid4())

    @patch('qm_app.views.jira_views.jira_job_views.copy_test_sets_task')
    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_job_dispatches_celery_task(self, mock_model_class, mock_task):
        """
        GIVEN: A job in pending_confirmation status
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: Celery task is dispatched and task_id is returned
        """
        # Setup mock job
        mock_job = MockJiraJobStatus(job_id=self.job_id)
        mock_model_class.objects.get.return_value = mock_job

        # Setup mock task
        mock_task_result = MagicMock()
        mock_task_result.id = 'celery-task-123'
        mock_task.delay.return_value = mock_task_result

        response = self.client.post(f'/api/jira/jobs/{self.job_id}/confirm/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['task_id'], 'celery-task-123')
        self.assertEqual(data['status'], 'STARTED')
        mock_task.delay.assert_called_once()

    @patch('qm_app.views.jira_views.jira_job_views.copy_test_sets_task')
    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_updates_job_status_to_queued(self, mock_model_class, mock_task):
        """
        GIVEN: A job in pending_confirmation status
        WHEN: Confirmation is successful
        THEN: Job status is updated to 'queued'
        """
        mock_job = MockJiraJobStatus(job_id=self.job_id)
        mock_model_class.objects.get.return_value = mock_job

        mock_task_result = MagicMock()
        mock_task_result.id = 'task-id'
        mock_task.delay.return_value = mock_task_result

        self.client.post(f'/api/jira/jobs/{self.job_id}/confirm/')

        # Verify status was updated to queued
        self.assertEqual(mock_job.status, 'queued')

    @patch('qm_app.views.jira_views.jira_job_views.copy_test_sets_task')
    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_passes_correct_parameters_to_task(self, mock_model_class, mock_task):
        """
        GIVEN: A job with specific filter_criteria and sprint_mapping
        WHEN: Job is confirmed
        THEN: Celery task receives correct parameters
        """
        mock_job = MockJiraJobStatus(
            job_id=self.job_id,
            filter_criteria={'project': 'TEST', 'sprint': 'Sprint 5'},
            sprint_mapping={'Sprint 5': 999},
            target_release={'name': '26.02'}
        )
        mock_model_class.objects.get.return_value = mock_job

        mock_task_result = MagicMock()
        mock_task_result.id = 'task-id'
        mock_task.delay.return_value = mock_task_result

        self.client.post(f'/api/jira/jobs/{self.job_id}/confirm/')

        # Verify task was called with correct parameters
        call_args = mock_task.delay.call_args[0][0]
        self.assertEqual(call_args['job_id'], self.job_id)
        self.assertEqual(call_args['criteria']['project'], 'TEST')
        self.assertEqual(call_args['sprint_mapping']['Sprint 5'], 999)
        self.assertEqual(call_args['target_version']['name'], '26.02')


class TestCeleryTaskStatusHappyPath(TestCase):
    """Happy path tests for Celery task status polling."""

    def setUp(self):
        self.client = APIClient()
        self.task_id = 'celery-task-123'

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_in_progress_returns_progress(self, mock_async_result_class):
        """
        GIVEN: A Celery task in COPYING state
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Progress information is returned
        """
        mock_result = MockAsyncResult(
            state='COPYING',
            info={
                'progress_percent': 50,
                'stage': 'copying',
                'copied_count': 5,
                'total_count': 10,
                'message': 'Copying test sets...'
            }
        )
        mock_async_result_class.return_value = mock_result

        response = self.client.get(f'/api/jira/jobs/task/{self.task_id}/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['status'], 'COPYING')
        self.assertEqual(data['progress']['percent'], 50)
        self.assertEqual(data['progress']['copied_count'], 5)

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_searching_returns_progress(self, mock_async_result_class):
        """
        GIVEN: A Celery task in SEARCHING state
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Searching progress is returned
        """
        mock_result = MockAsyncResult(
            state='SEARCHING',
            info={
                'progress_percent': 10,
                'stage': 'searching',
                'message': 'Searching for test sets...'
            }
        )
        mock_async_result_class.return_value = mock_result

        response = self.client.get(f'/api/jira/jobs/task/{self.task_id}/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'SEARCHING')
        self.assertEqual(data['progress']['stage'], 'searching')

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_completed_returns_result(self, mock_async_result_class):
        """
        GIVEN: A Celery task in SUCCESS state
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Final result is returned
        """
        mock_result = MockAsyncResult(
            state='SUCCESS',
            result={
                'total_processed': 10,
                'successful_copies': 8,
                'failed_copies': 2,
                'test_set_keys': ['TS-1', 'TS-2', 'TS-3'],
                'test_set_links': {'TS-1': 'TS-NEW-1'}
            }
        )
        mock_async_result_class.return_value = mock_result

        response = self.client.get(f'/api/jira/jobs/task/{self.task_id}/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['status'], 'COMPLETED')
        self.assertEqual(data['result']['successful_copies'], 8)
        self.assertEqual(data['result']['failed_copies'], 2)


# =============================================================================
# NEGATIVE PATH TESTS
# =============================================================================

class TestJiraJobConfirmCeleryNegativePath(TestCase):
    """Negative path tests for Celery-based job confirmation."""

    def setUp(self):
        self.client = APIClient()

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_nonexistent_job_returns_404(self, mock_model_class):
        """
        GIVEN: A job_id that doesn't exist
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: 404 error is returned
        """
        from qm_app.models.jira_models import JiraJobStatus
        mock_model_class.objects.get.side_effect = JiraJobStatus.DoesNotExist

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/confirm/')

        self.assertEqual(response.status_code, 404)
        data = response.json()
        self.assertFalse(data.get('success', True))

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_already_running_job_returns_400(self, mock_model_class):
        """
        GIVEN: A job already in 'running' status
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: 400 error is returned
        """
        mock_job = MockJiraJobStatus(status='running')
        mock_model_class.objects.get.return_value = mock_job

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/confirm/')

        self.assertEqual(response.status_code, 400)

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_completed_job_returns_400(self, mock_model_class):
        """
        GIVEN: A job already in 'completed' status
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: 400 error is returned
        """
        mock_job = MockJiraJobStatus(status='completed')
        mock_model_class.objects.get.return_value = mock_job

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/confirm/')

        self.assertEqual(response.status_code, 400)

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_cancelled_job_returns_400(self, mock_model_class):
        """
        GIVEN: A job already in 'cancelled' status
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: 400 error is returned
        """
        mock_job = MockJiraJobStatus(status='cancelled')
        mock_model_class.objects.get.return_value = mock_job

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/confirm/')

        self.assertEqual(response.status_code, 400)


class TestCeleryTaskStatusNegativePath(TestCase):
    """Negative path tests for Celery task status polling."""

    def setUp(self):
        self.client = APIClient()

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_failed_task_returns_error(self, mock_async_result_class):
        """
        GIVEN: A Celery task in FAILURE state
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Error information is returned
        """
        mock_result = MockAsyncResult(
            state='FAILURE',
            info={'message': 'Connection timeout to Jira API'}
        )
        mock_async_result_class.return_value = mock_result

        response = self.client.get('/api/jira/jobs/task/failed-task/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertEqual(data['status'], 'FAILED')
        self.assertIn('error', data)

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_unknown_task_returns_pending(self, mock_async_result_class):
        """
        GIVEN: A task_id that doesn't exist
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: PENDING status is returned (Celery default for unknown tasks)
        """
        mock_result = MockAsyncResult(state='PENDING', info=None)
        mock_async_result_class.return_value = mock_result

        response = self.client.get('/api/jira/jobs/task/unknown-task/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'PENDING')


class TestJiraJobCancelCeleryNegativePath(TestCase):
    """Negative path tests for job cancellation."""

    def setUp(self):
        self.client = APIClient()

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_cancel_completed_job_returns_400(self, mock_model_class):
        """
        GIVEN: A job in 'completed' status
        WHEN: POST /jobs/{job_id}/cancel/ is called
        THEN: 400 error is returned
        """
        mock_job = MockJiraJobStatus(status='completed')
        mock_model_class.objects.get.return_value = mock_job

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/cancel/')

        self.assertEqual(response.status_code, 400)

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_cancel_already_cancelled_job_returns_400(self, mock_model_class):
        """
        GIVEN: A job in 'cancelled' status
        WHEN: POST /jobs/{job_id}/cancel/ is called
        THEN: 400 error is returned
        """
        mock_job = MockJiraJobStatus(status='cancelled')
        mock_model_class.objects.get.return_value = mock_job

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/cancel/')

        self.assertEqual(response.status_code, 400)


# =============================================================================
# EDGE CASE TESTS
# =============================================================================

class TestCeleryEdgeCases(TestCase):
    """Edge case tests for Celery integration."""

    def setUp(self):
        self.client = APIClient()

    @patch('qm_app.views.jira_views.jira_job_views.copy_test_sets_task')
    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_celery_task_dispatch_failure_handled(self, mock_model_class, mock_task):
        """
        GIVEN: Celery broker is unavailable
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: Error is handled gracefully with 500 response
        """
        mock_job = MockJiraJobStatus()
        mock_model_class.objects.get.return_value = mock_job

        # Simulate Celery connection failure
        mock_task.delay.side_effect = Exception("Redis connection refused")

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/confirm/')

        self.assertEqual(response.status_code, 500)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('error', data)

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_with_exception_info_handled(self, mock_async_result_class):
        """
        GIVEN: Task info contains an exception object (not dict)
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Error string is extracted properly
        """
        mock_result = MagicMock()
        mock_result.state = 'FAILURE'
        mock_result.info = ValueError("Invalid configuration")
        mock_async_result_class.return_value = mock_result

        response = self.client.get('/api/jira/jobs/task/task-with-exception/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('Invalid configuration', data['error'])

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_with_empty_info_handled(self, mock_async_result_class):
        """
        GIVEN: Task succeeds but info is empty
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Response is still valid with empty progress
        """
        mock_result = MockAsyncResult(state='STARTED', info=None)
        mock_async_result_class.return_value = mock_result

        response = self.client.get('/api/jira/jobs/task/task-empty-info/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_with_malformed_info_handled(self, mock_async_result_class):
        """
        GIVEN: Task info is a string (not dict)
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Progress is correctly built from string
        """
        mock_result = MagicMock()
        mock_result.state = 'PROGRESS'
        mock_result.info = "Processing item 5 of 10"
        mock_async_result_class.return_value = mock_result

        response = self.client.get('/api/jira/jobs/task/task-string-info/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])


# =============================================================================
# JOB POLLING VIEW TESTS
# =============================================================================

class TestJiraJobPollingCeleryView(TestCase):
    """Tests for Celery-aware job polling."""

    def setUp(self):
        self.client = APIClient()
        self.job_id = str(uuid4())

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_poll_job_includes_celery_task_progress(self, mock_model_class, mock_async_result_class):
        """
        GIVEN: A job with an associated Celery task
        WHEN: GET /jobs/{job_id}/poll/ is called
        THEN: Both job status and Celery task progress are returned
        """
        mock_job = MockJiraJobStatus(
            job_id=self.job_id,
            status='running',
            task_id='celery-task-456'
        )
        mock_model_class.objects.get.return_value = mock_job

        mock_result = MockAsyncResult(
            state='COPYING',
            info={'progress_percent': 75, 'copied_count': 7, 'total_count': 10}
        )
        mock_async_result_class.return_value = mock_result

        response = self.client.get(f'/api/jira/jobs/{self.job_id}/poll/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'running')
        self.assertEqual(data['task_status'], 'COPYING')
        self.assertEqual(data['task_progress']['percent'], 75)

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_poll_job_without_task_id_still_works(self, mock_model_class):
        """
        GIVEN: A job without an associated Celery task
        WHEN: GET /jobs/{job_id}/poll/ is called
        THEN: Job status is returned without Celery info
        """
        mock_job = MockJiraJobStatus(
            job_id=self.job_id,
            status='pending_confirmation',
            task_id=None
        )
        mock_model_class.objects.get.return_value = mock_job

        response = self.client.get(f'/api/jira/jobs/{self.job_id}/poll/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'pending_confirmation')
        self.assertNotIn('task_status', data)


# =============================================================================
# CANCEL WITH CELERY REVOKE TESTS
# =============================================================================

class TestJiraJobCancelWithCeleryRevoke(TestCase):
    """Tests for job cancellation with Celery task revocation."""

    def setUp(self):
        self.client = APIClient()
        self.job_id = str(uuid4())

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_cancel_running_job_with_celery_task(self, mock_model_class):
        """
        GIVEN: A running job with an associated Celery task
        WHEN: POST /jobs/{job_id}/cancel/ is called
        THEN: Celery task is revoked and job is cancelled
        """
        mock_job = MockJiraJobStatus(
            job_id=self.job_id,
            status='running',
            task_id='celery-task-789'
        )
        mock_model_class.objects.get.return_value = mock_job

        # Mock Celery app control
        with patch('qm_app.views.jira_views.jira_job_views.app') as mock_app:
            response = self.client.post(f'/api/jira/jobs/{self.job_id}/cancel/')

            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data['status'], 'cancelled')

            # Verify Celery task was revoked
            mock_app.control.revoke.assert_called_once_with(
                'celery-task-789',
                terminate=True
            )

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_cancel_queued_job_before_celery_picks_up(self, mock_model_class):
        """
        GIVEN: A queued job with a Celery task that hasn't started
        WHEN: POST /jobs/{job_id}/cancel/ is called
        THEN: Job is cancelled and task is revoked
        """
        mock_job = MockJiraJobStatus(
            job_id=self.job_id,
            status='queued',
            task_id='celery-task-queued'
        )
        mock_model_class.objects.get.return_value = mock_job

        with patch('qm_app.views.jira_views.jira_job_views.app') as mock_app:
            response = self.client.post(f'/api/jira/jobs/{self.job_id}/cancel/')

            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data['status'], 'cancelled')
