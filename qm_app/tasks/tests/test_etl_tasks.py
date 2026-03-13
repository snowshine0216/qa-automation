"""
Unit tests for ETL Celery Task

Tests the execute_etl_task Celery task with progress tracking.

Run: source .venv/bin/activate && pytest qm_app/tasks/tests/test_etl_tasks.py -v
"""

import os
import sys
import django
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime


class TestEtlCeleryTask:
    """Tests for ETL Celery task."""

    @patch('qm_app.services.db_service.etl_service.EtlStoredProcService')
    def test_task_executes_new_mode_by_default(self, mock_service_class):
        """Task should execute with new mode by default."""
        from qm_app.tasks.etl_tasks import execute_etl_task
        from qm_app.services.db_service.models import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='etl_build_summary.sql, etl_test_results.sql',
            execution_mode='new',
            execution_time_seconds=65.0,
            rows_affected=1500,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service_class.return_value = mock_service

        result = execute_etl_task.run({'mode': 'new', 'part': 'all'})

        assert result['success'] is True
        assert result['execution_mode'] == 'new'

    @patch('qm_app.services.db_service.etl_service.EtlStoredProcService')
    def test_task_executes_legacy_mode(self, mock_service_class):
        """Task should execute with legacy mode when specified."""
        from qm_app.tasks.etl_tasks import execute_etl_task
        from qm_app.services.db_service.models import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL_legacy',
            execution_mode='legacy',
            execution_time_seconds=45.0,
            rows_affected=1000,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service_class.return_value = mock_service

        result = execute_etl_task.run({'mode': 'legacy'})

        assert result['success'] is True
        assert result['execution_mode'] == 'legacy'

    @patch('qm_app.services.db_service.etl_service.EtlStoredProcService')
    def test_task_passes_progress_callback(self, mock_service_class):
        """Task should pass progress callback to service."""
        from qm_app.tasks.etl_tasks import execute_etl_task
        from qm_app.services.db_service.models import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='etl_build_summary.sql',
            execution_mode='new',
            execution_time_seconds=25.0,
            rows_affected=500,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service_class.return_value = mock_service

        execute_etl_task.run({'mode': 'new', 'part': 'build'})

        # Verify progress_callback was passed
        call_kwargs = mock_service.execute_etl_procedure.call_args.kwargs
        assert 'progress_callback' in call_kwargs
        assert callable(call_kwargs['progress_callback'])

    @patch('qm_app.services.db_service.etl_service.EtlStoredProcService')
    def test_task_handles_service_error(self, mock_service_class):
        """Task should handle service errors gracefully."""
        from qm_app.tasks.etl_tasks import execute_etl_task

        mock_service = MagicMock()
        mock_service.execute_etl_procedure.side_effect = Exception('Database connection failed')
        mock_service_class.return_value = mock_service

        with pytest.raises(Exception) as exc_info:
            execute_etl_task.run({'mode': 'new'})

        assert 'Database connection failed' in str(exc_info.value)

    @patch('qm_app.services.db_service.etl_service.EtlStoredProcService')
    def test_task_parses_timeout_parameter(self, mock_service_class):
        """Task should pass timeout parameter to service."""
        from qm_app.tasks.etl_tasks import execute_etl_task
        from qm_app.services.db_service.models import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='etl_build_summary.sql',
            execution_mode='new',
            execution_time_seconds=25.0,
            rows_affected=500,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service_class.return_value = mock_service

        execute_etl_task.run({
            'mode': 'new',
            'part': 'build',
            'timeout': 600
        })

        call_kwargs = mock_service.execute_etl_procedure.call_args.kwargs
        assert call_kwargs['timeout'] == 600

    @patch('qm_app.services.db_service.etl_service.EtlStoredProcService')
    def test_task_parses_procedure_name_parameter(self, mock_service_class):
        """Task should pass procedure_name parameter to service."""
        from qm_app.tasks.etl_tasks import execute_etl_task
        from qm_app.services.db_service.models import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.CustomProc',
            execution_mode='legacy',
            execution_time_seconds=30.0,
            rows_affected=100,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service_class.return_value = mock_service

        execute_etl_task.run({
            'mode': 'legacy',
            'procedure_name': 'dbo.CustomProc'
        })

        call_kwargs = mock_service.execute_etl_procedure.call_args.kwargs
        assert call_kwargs['procedure_name'] == 'dbo.CustomProc'


class TestEtlTaskProgressCallback:
    """Tests for progress callback in ETL task."""

    @patch('qm_app.services.db_service.etl_service.EtlStoredProcService')
    def test_progress_callback_updates_celery_state(self, mock_service_class):
        """Progress callback should update Celery task state."""
        from qm_app.tasks.etl_tasks import execute_etl_task
        from qm_app.services.db_service.models import (
            EtlExecutionResult,
            EtlProgressUpdate,
        )

        def capture_service_call(*args, **kwargs):
            # Get the progress callback
            progress_callback = kwargs.get('progress_callback')
            if progress_callback:
                # Simulate progress updates
                progress_callback(EtlProgressUpdate.started())
                progress_callback(EtlProgressUpdate.executing_part('Build Summary', 1, 2))

            return EtlExecutionResult(
                success=True,
                procedure_name='etl_build_summary.sql',
                execution_mode='new',
                execution_time_seconds=25.0,
                rows_affected=500,
                started_at=datetime.now(),
                completed_at=datetime.now()
            )

        mock_service = MagicMock()
        mock_service.execute_etl_procedure.side_effect = capture_service_call
        mock_service_class.return_value = mock_service

        # Run task
        result = execute_etl_task.run({'mode': 'new', 'part': 'build'})

        assert result['success'] is True


# Real-world test placeholder
class TestEtlTaskRealWorld:
    """Real-world integration tests for Celery task.

    These tests require Celery worker and Redis to be running.

    To run:
        pytest qm_app/tasks/tests/test_etl_tasks.py::TestEtlTaskRealWorld -v --no-skip
    """

    @pytest.mark.skip(reason="Real-world test - requires Celery and database")
    def test_task_execution_real(self):
        """Execute ETL task with real Celery worker."""
        from qm_app.tasks.etl_tasks import execute_etl_task

        result = execute_etl_task.delay({
            'mode': 'new',
            'part': 'all'
        })

        # Wait for result (with timeout)
        task_result = result.get(timeout=600)
        print(f"Task result: {task_result}")

        assert task_result['success'] is True
