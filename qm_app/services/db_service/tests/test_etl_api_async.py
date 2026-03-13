"""
Integration tests for async ETL API endpoints

Tests the Celery-based async ETL API with start + polling pattern.

Run: source .venv/bin/activate && pytest qm_app/services/db_service/tests/test_etl_api_async.py -v
"""

import os
import sys
import django
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from django.test import TestCase, Client
from unittest.mock import patch, MagicMock
import json


class TestEtlApiAsync(TestCase):
    """Integration tests for async ETL API."""

    def setUp(self):
        self.client = Client()

    @patch('qm_app.tasks.etl_tasks.execute_etl_task')
    def test_post_starts_task_and_returns_task_id(self, mock_task):
        """POST should start task and return task_id."""
        mock_result = MagicMock()
        mock_result.id = 'test-task-id-123'
        mock_task.delay.return_value = mock_result

        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({'mode': 'new', 'part': 'all'}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 202)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['task_id'], 'test-task-id-123')
        self.assertEqual(data['status'], 'PENDING')

    @patch('qm_app.tasks.etl_tasks.execute_etl_task')
    def test_post_validates_mode(self, mock_task):
        """POST should validate mode parameter."""
        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({'mode': 'invalid'}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('Invalid mode', data['error'])

    @patch('qm_app.tasks.etl_tasks.execute_etl_task')
    def test_post_validates_part(self, mock_task):
        """POST should validate part parameter."""
        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({'mode': 'new', 'part': 'invalid'}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('Invalid part', data['error'])

    @patch('qm_app.tasks.etl_tasks.execute_etl_task')
    def test_post_accepts_default_values(self, mock_task):
        """POST with empty body should use default values."""
        mock_result = MagicMock()
        mock_result.id = 'test-task-id'
        mock_task.delay.return_value = mock_result

        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 202)
        mock_task.delay.assert_called_once()
        # Check the call args - mode should be 'new' and part should be 'all'
        call_args = mock_task.delay.call_args[0][0]
        self.assertEqual(call_args['mode'], 'new')
        self.assertEqual(call_args['part'], 'all')

    @patch('qm_app.tasks.etl_tasks.execute_etl_task')
    def test_post_accepts_legacy_mode(self, mock_task):
        """POST should accept legacy mode."""
        mock_result = MagicMock()
        mock_result.id = 'test-task-id'
        mock_task.delay.return_value = mock_result

        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({'mode': 'legacy'}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 202)
        call_args = mock_task.delay.call_args[0][0]
        self.assertEqual(call_args['mode'], 'legacy')

    @patch('qm_app.tasks.etl_tasks.execute_etl_task')
    def test_post_accepts_build_part(self, mock_task):
        """POST should accept build part."""
        mock_result = MagicMock()
        mock_result.id = 'test-task-id'
        mock_task.delay.return_value = mock_result

        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({'mode': 'new', 'part': 'build'}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 202)
        call_args = mock_task.delay.call_args[0][0]
        self.assertEqual(call_args['part'], 'build')

    @patch('qm_app.tasks.etl_tasks.execute_etl_task')
    def test_post_accepts_results_part(self, mock_task):
        """POST should accept results part."""
        mock_result = MagicMock()
        mock_result.id = 'test-task-id'
        mock_task.delay.return_value = mock_result

        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({'mode': 'new', 'part': 'results'}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 202)
        call_args = mock_task.delay.call_args[0][0]
        self.assertEqual(call_args['part'], 'results')

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_pending_status(self, mock_async_result):
        """GET should return pending status for queued task."""
        mock_result = MagicMock()
        mock_result.state = 'PENDING'
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'PENDING')
        self.assertEqual(data['task_id'], 'test-task-id')

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_started_status(self, mock_async_result):
        """GET should return started status."""
        mock_result = MagicMock()
        mock_result.state = 'STARTED'
        mock_result.info = {
            'stage': 'initializing',
            'percent': 0,
            'message': 'Initializing ETL execution'
        }
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'STARTED')
        self.assertIn('progress', data)

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_executing_status(self, mock_async_result):
        """GET should return executing status with progress."""
        mock_result = MagicMock()
        mock_result.state = 'EXECUTING'
        mock_result.info = {
            'stage': 'build_summary',
            'percent': 50,
            'message': 'Executing Part 1: Build Summary'
        }
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'IN_PROGRESS')  # Mapped state
        self.assertIn('progress', data)

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_completed_result(self, mock_async_result):
        """GET should return completed result."""
        mock_result = MagicMock()
        mock_result.state = 'SUCCESS'
        mock_result.result = {
            'success': True,
            'execution_mode': 'new',
            'execution_time_seconds': 65.5,
            'rows_affected': 1500
        }
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'COMPLETED')
        self.assertIn('result', data)
        self.assertTrue(data['result']['success'])

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_failed_error(self, mock_async_result):
        """GET should return error for failed task."""
        mock_result = MagicMock()
        mock_result.state = 'FAILURE'
        mock_result.info = {'error_message': 'Database connection failed'}
        mock_result.result = 'Database connection failed'
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertEqual(data['status'], 'FAILED')
        self.assertIn('error', data)

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_timeout_error(self, mock_async_result):
        """GET should return error for timed out task."""
        mock_result = MagicMock()
        mock_result.state = 'TIMEOUT'
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertEqual(data['status'], 'TIMEOUT')
        self.assertIn('timed out', data['error'].lower())


class TestEtlLegacyApiBackwardCompatibility(TestCase):
    """Tests for backward compatibility with legacy sync API."""

    def setUp(self):
        self.client = Client()

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_legacy_endpoint_still_works(self, mock_service_class):
        """Legacy endpoint (without trailing slash) should still work."""
        from qm_app.services.db_service.models import EtlExecutionResult
        from datetime import datetime

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL_legacy',
            execution_mode='new',
            execution_time_seconds=45.0,
            rows_affected=100,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )

        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service.__enter__ = MagicMock(return_value=mock_service)
        mock_service.__exit__ = MagicMock(return_value=False)
        mock_service_class.return_value = mock_service

        # Use legacy endpoint (no trailing slash)
        response = self.client.post('/api/etl/execute')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_legacy_endpoint_accepts_mode_param(self, mock_service_class):
        """Legacy endpoint should accept mode parameter."""
        from qm_app.services.db_service.models import EtlExecutionResult, EtlExecutionMode
        from datetime import datetime

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL_legacy',
            execution_mode='legacy',
            execution_time_seconds=45.0,
            rows_affected=100,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )

        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service.__enter__ = MagicMock(return_value=mock_service)
        mock_service.__exit__ = MagicMock(return_value=False)
        mock_service_class.return_value = mock_service

        response = self.client.post(
            '/api/etl/execute',
            data=json.dumps({'mode': 'legacy'}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 200)
        # Verify mode was passed to service
        call_kwargs = mock_service.execute_etl_procedure.call_args[1]
        self.assertEqual(call_kwargs['mode'], EtlExecutionMode.LEGACY)

    def test_legacy_get_returns_updated_api_info(self):
        """GET on legacy endpoint should return updated API info."""
        response = self.client.get('/api/etl/execute')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('mode', data['parameters'])
        self.assertIn('part', data['parameters'])
        self.assertIn('async_endpoint', data)
