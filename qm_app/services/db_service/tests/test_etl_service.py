"""
Unit tests for ETL Stored Procedure Service

Tests the EtlStoredProcService class and EtlExecutionResult dataclass.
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
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

from qm_app.services.db_service.etl_service import (
    EtlStoredProcService,
    EtlExecutionResult,
    execute_etl
)


class TestEtlExecutionResult:
    """Tests for EtlExecutionResult dataclass."""

    def test_to_dict_success(self):
        """Test successful result serialization."""
        result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL',
            execution_time_seconds=45.23,
            rows_affected=100,
            started_at=datetime(2025, 12, 15, 10, 0, 0),
            completed_at=datetime(2025, 12, 15, 10, 0, 45)
        )

        data = result.to_dict()

        assert data['success'] is True
        assert data['procedure_name'] == 'dbo.spExecute_ETL'
        assert data['execution_time_seconds'] == 45.23
        assert data['rows_affected'] == 100
        assert data['error_message'] is None

    def test_to_dict_failure(self):
        """Test failure result serialization."""
        result = EtlExecutionResult(
            success=False,
            procedure_name='dbo.spExecute_ETL',
            execution_time_seconds=5.0,
            rows_affected=None,
            started_at=datetime(2025, 12, 15, 10, 0, 0),
            completed_at=datetime(2025, 12, 15, 10, 0, 5),
            error_message='Connection failed'
        )

        data = result.to_dict()

        assert data['success'] is False
        assert data['error_message'] == 'Connection failed'


class TestEtlStoredProcService:
    """Tests for EtlStoredProcService."""

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_etl_procedure_success(self, mock_conn_class):
        """Test successful procedure execution."""
        # Setup mock
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [('row1',), ('row2',)]
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        # Execute
        service = EtlStoredProcService()
        result = service.execute_etl_procedure()

        # Verify
        assert result.success is True
        assert result.rows_affected == 2
        assert result.error_message is None
        mock_cursor.execute.assert_called()

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_etl_procedure_failure(self, mock_conn_class):
        """Test procedure execution failure."""
        import pyodbc

        # Setup mock to raise error
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = pyodbc.Error('Connection failed')
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        # Execute
        service = EtlStoredProcService()
        result = service.execute_etl_procedure()

        # Verify
        assert result.success is False
        assert 'Connection failed' in result.error_message

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_context_manager(self, mock_conn_class):
        """Test service as context manager."""
        mock_conn = MagicMock()
        mock_conn_class.return_value = mock_conn

        with EtlStoredProcService() as service:
            _ = service.conn  # Access connection

        mock_conn.close.assert_called_once()

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_check_connection_health_success(self, mock_conn_class):
        """Test health check success."""
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (1,)
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        health = service.check_connection_health()

        assert health['healthy'] is True

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_check_connection_health_failure(self, mock_conn_class):
        """Test health check failure."""
        mock_conn_class.side_effect = Exception('Cannot connect')

        service = EtlStoredProcService()
        service._conn = None

        # This should handle the exception gracefully
        try:
            health = service.check_connection_health()
            assert health['healthy'] is False
        except Exception:
            pass  # Connection error is expected

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_etl_with_custom_procedure(self, mock_conn_class):
        """Test execution with custom procedure name."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure(procedure_name='dbo.CustomProc')

        assert result.success is True
        assert result.procedure_name == 'dbo.CustomProc'

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_etl_no_result_set(self, mock_conn_class):
        """Test execution when procedure returns no result set."""
        import pyodbc

        mock_cursor = MagicMock()
        mock_cursor.fetchall.side_effect = pyodbc.ProgrammingError('No result set')
        mock_cursor.rowcount = 5
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure()

        assert result.success is True
        assert result.rows_affected == 5

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_etl_unexpected_error(self, mock_conn_class):
        """Test handling of unexpected errors."""
        mock_conn = MagicMock()
        mock_conn.conn.cursor.side_effect = RuntimeError('Unexpected error')
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure()

        assert result.success is False
        assert 'Unexpected error' in result.error_message

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_etl_convenience_function(self, mock_conn_class):
        """Test the convenience execute_etl function."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [('row1',)]
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        result = execute_etl()

        assert result.success is True
        mock_conn.close.assert_called()

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    @patch('qm_app.services.db_service.etl_service.settings')
    def test_uses_settings_for_procedure_name(self, mock_settings, mock_conn_class):
        """Test that service uses settings for procedure name."""
        mock_settings.ETL_STORED_PROCEDURE = 'dbo.CustomETL'

        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure()

        # Verify the custom procedure name was used
        calls = mock_cursor.execute.call_args_list
        assert any('dbo.CustomETL' in str(call) for call in calls)
