"""
Integration tests for ETL API views

Tests the REST API endpoints for ETL stored procedure execution.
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

import pytest
from django.test import TestCase, Client
from unittest.mock import patch, MagicMock
from datetime import datetime


class TestEtlApiViews(TestCase):
    """Integration tests for ETL API views."""

    def setUp(self):
        self.client = Client()

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_execute_etl_success(self, mock_service_class):
        """Test successful ETL execution via API."""
        from qm_app.services.db_service.etl_service import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL',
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

        response = self.client.post('/api/etl/execute')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['procedure_name'], 'dbo.spExecute_ETL')
        self.assertEqual(data['execution_time_seconds'], 45.0)
        self.assertEqual(data['rows_affected'], 100)

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_execute_etl_failure(self, mock_service_class):
        """Test failed ETL execution via API."""
        from qm_app.services.db_service.etl_service import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=False,
            procedure_name='dbo.spExecute_ETL',
            execution_time_seconds=5.0,
            rows_affected=None,
            started_at=datetime.now(),
            completed_at=datetime.now(),
            error_message='Database error'
        )

        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service.__enter__ = MagicMock(return_value=mock_service)
        mock_service.__exit__ = MagicMock(return_value=False)
        mock_service_class.return_value = mock_service

        response = self.client.post('/api/etl/execute')

        self.assertEqual(response.status_code, 500)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertEqual(data['error_message'], 'Database error')

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_execute_etl_with_custom_parameters(self, mock_service_class):
        """Test ETL execution with custom parameters."""
        from qm_app.services.db_service.etl_service import EtlExecutionResult
        import json

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.CustomProc',
            execution_time_seconds=30.0,
            rows_affected=50,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )

        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service.__enter__ = MagicMock(return_value=mock_service)
        mock_service.__exit__ = MagicMock(return_value=False)
        mock_service_class.return_value = mock_service

        request_data = {
            'procedure_name': 'dbo.CustomProc',
            'timeout': 600
        }

        response = self.client.post(
            '/api/etl/execute',
            data=json.dumps(request_data),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['procedure_name'], 'dbo.CustomProc')

        # Verify the service was called with custom parameters
        mock_service.execute_etl_procedure.assert_called_once_with(
            procedure_name='dbo.CustomProc',
            timeout=600
        )

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_execute_etl_exception_handling(self, mock_service_class):
        """Test API exception handling."""
        mock_service_class.side_effect = Exception('Service initialization failed')

        response = self.client.post('/api/etl/execute')

        self.assertEqual(response.status_code, 500)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('error', data)

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_health_check_healthy(self, mock_service_class):
        """Test health check when database is healthy."""
        mock_service = MagicMock()
        mock_service.check_connection_health.return_value = {
            'healthy': True,
            'server': 'test-server',
            'database': 'test-db',
            'timestamp': '2025-12-15T10:00:00'
        }
        mock_service.__enter__ = MagicMock(return_value=mock_service)
        mock_service.__exit__ = MagicMock(return_value=False)
        mock_service_class.return_value = mock_service

        response = self.client.get('/api/etl/health')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['healthy'])
        self.assertEqual(data['server'], 'test-server')
        self.assertEqual(data['database'], 'test-db')

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_health_check_unhealthy(self, mock_service_class):
        """Test health check when database is unhealthy."""
        mock_service = MagicMock()
        mock_service.check_connection_health.return_value = {
            'healthy': False,
            'error': 'Connection timeout',
            'timestamp': '2025-12-15T10:00:00'
        }
        mock_service.__enter__ = MagicMock(return_value=mock_service)
        mock_service.__exit__ = MagicMock(return_value=False)
        mock_service_class.return_value = mock_service

        response = self.client.get('/api/etl/health')

        self.assertEqual(response.status_code, 503)
        data = response.json()
        self.assertFalse(data['healthy'])
        self.assertEqual(data['error'], 'Connection timeout')

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_health_check_exception(self, mock_service_class):
        """Test health check exception handling."""
        mock_service_class.side_effect = Exception('Service error')

        response = self.client.get('/api/etl/health')

        self.assertEqual(response.status_code, 503)
        data = response.json()
        self.assertFalse(data['healthy'])
        self.assertIn('error', data)

    def test_execute_etl_get_returns_info(self):
        """Test that GET request returns API info."""
        response = self.client.get('/api/etl/execute')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['endpoint'], '/api/etl/execute')
        self.assertEqual(data['method'], 'POST')
        self.assertEqual(data['description'], 'Execute the ETL stored procedure')
        self.assertIn('parameters', data)

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_execute_etl_with_invalid_json(self, mock_service_class):
        """Test ETL execution with invalid JSON body."""
        from qm_app.services.db_service.etl_service import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL',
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

        # Send invalid JSON
        response = self.client.post(
            '/api/etl/execute',
            data='invalid json {{{',
            content_type='application/json'
        )

        # Should still work by falling back to defaults
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])

        # Verify service was called with defaults (None parameters)
        mock_service.execute_etl_procedure.assert_called_once_with(
            procedure_name=None,
            timeout=None
        )

    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_execute_etl_empty_body(self, mock_service_class):
        """Test ETL execution with empty request body."""
        from qm_app.services.db_service.etl_service import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL',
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

        response = self.client.post('/api/etl/execute')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])

        # Verify service was called with defaults
        mock_service.execute_etl_procedure.assert_called_once_with(
            procedure_name=None,
            timeout=None
        )
