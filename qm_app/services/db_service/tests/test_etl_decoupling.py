"""
Unit tests for ETL Decoupling

Tests the enhanced EtlStoredProcService with mode/part support,
SQL file loading, and Celery task integration.

Run: source .venv/bin/activate && pytest qm_app/services/db_service/tests/test_etl_decoupling.py -v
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
from unittest.mock import patch, MagicMock
from datetime import datetime

from qm_app.services.db_service.etl_service import EtlStoredProcService
from qm_app.services.db_service.models import (
    EtlExecutionMode,
    EtlPart,
    EtlPartResult,
    EtlExecutionResult,
    EtlTaskStage,
    EtlProgressUpdate,
    EtlTaskRequest,
)


class TestSqlFileLoading:
    """Tests for SQL file loading functionality."""

    def test_load_utility_sql_exists(self):
        """Utility SQL file should exist and be loadable."""
        service = EtlStoredProcService()
        sql_content = service._load_sql_file('etl_utility.sql')

        assert sql_content is not None
        assert 'TEMP_Test_GRP' in sql_content

    def test_load_build_summary_sql_exists(self):
        """Build summary SQL file should exist and be loadable."""
        service = EtlStoredProcService()
        sql_content = service._load_sql_file('etl_build_summary.sql')

        assert sql_content is not None
        assert 'TABA_EXE_BUILD' in sql_content

    def test_load_test_results_sql_exists(self):
        """Test results SQL file should exist and be loadable."""
        service = EtlStoredProcService()
        sql_content = service._load_sql_file('etl_test_results.sql')

        assert sql_content is not None
        assert 'TEST_RESULT_ITEM_2' in sql_content

    def test_load_nonexistent_sql_raises_error(self):
        """Loading nonexistent SQL file should raise FileNotFoundError."""
        service = EtlStoredProcService()

        with pytest.raises(FileNotFoundError):
            service._load_sql_file('nonexistent.sql')

    def test_sql_folder_path_is_correct(self):
        """SQL folder path should point to db_service/sql/."""
        service = EtlStoredProcService()

        assert service.SQL_FOLDER.exists()
        assert service.SQL_FOLDER.name == 'sql'
        assert 'db_service' in str(service.SQL_FOLDER)


class TestEtlExecutionMode:
    """Tests for EtlExecutionMode enum."""

    def test_legacy_mode_value(self):
        """Legacy mode should have value 'legacy'."""
        assert EtlExecutionMode.LEGACY.value == "legacy"

    def test_new_mode_value(self):
        """New mode should have value 'new'."""
        assert EtlExecutionMode.NEW.value == "new"

    def test_mode_from_string(self):
        """Should create mode from string value."""
        assert EtlExecutionMode("legacy") == EtlExecutionMode.LEGACY
        assert EtlExecutionMode("new") == EtlExecutionMode.NEW


class TestEtlPart:
    """Tests for EtlPart enum."""

    def test_all_part_value(self):
        """ALL should have value 'all'."""
        assert EtlPart.ALL.value == "all"

    def test_build_summary_value(self):
        """BUILD_SUMMARY should have value 'build'."""
        assert EtlPart.BUILD_SUMMARY.value == "build"

    def test_test_results_value(self):
        """TEST_RESULTS should have value 'results'."""
        assert EtlPart.TEST_RESULTS.value == "results"


class TestEtlPartResult:
    """Tests for EtlPartResult dataclass."""

    def test_success_result(self):
        """Test successful part result."""
        result = EtlPartResult(
            part_name="build_summary",
            success=True,
            execution_time_seconds=25.5,
            rows_affected=1000
        )
        assert result.success is True
        assert result.error_message is None

    def test_failure_result(self):
        """Test failed part result."""
        result = EtlPartResult(
            part_name="test_results",
            success=False,
            execution_time_seconds=5.0,
            rows_affected=None,
            error_message="Connection timeout"
        )
        assert result.success is False
        assert result.error_message == "Connection timeout"

    def test_to_dict(self):
        """Test serialization."""
        result = EtlPartResult(
            part_name="build_summary",
            success=True,
            execution_time_seconds=25.5,
            rows_affected=1000
        )
        data = result.to_dict()

        assert data['part_name'] == 'build_summary'
        assert data['success'] is True
        assert data['execution_time_seconds'] == 25.5
        assert data['rows_affected'] == 1000


class TestEnhancedEtlExecutionResult:
    """Tests for enhanced EtlExecutionResult with part_results."""

    def test_to_dict_with_part_results(self):
        """Test serialization includes part results."""
        part_results = [
            EtlPartResult("build_summary", True, 25.0, 500),
            EtlPartResult("test_results", True, 40.0, 1000)
        ]
        result = EtlExecutionResult(
            success=True,
            procedure_name="etl_build_summary.sql, etl_test_results.sql",
            execution_mode="new",
            execution_time_seconds=65.0,
            rows_affected=1500,
            started_at=datetime(2026, 1, 10, 10, 0, 0),
            completed_at=datetime(2026, 1, 10, 10, 1, 5),
            part_results=part_results
        )

        data = result.to_dict()

        assert data['execution_mode'] == 'new'
        assert len(data['part_results']) == 2
        assert data['part_results'][0]['part_name'] == 'build_summary'

    def test_to_dict_legacy_mode(self):
        """Test serialization for legacy mode (no part_results)."""
        result = EtlExecutionResult(
            success=True,
            procedure_name="dbo.spExecute_ETL_legacy",
            execution_mode="legacy",
            execution_time_seconds=45.0,
            rows_affected=1000,
            started_at=datetime(2026, 1, 10, 10, 0, 0),
            completed_at=datetime(2026, 1, 10, 10, 0, 45)
        )

        data = result.to_dict()

        assert data['execution_mode'] == 'legacy'
        assert 'part_results' not in data or data.get('part_results') is None


class TestEtlProgressUpdate:
    """Tests for EtlProgressUpdate model."""

    def test_started_progress(self):
        """Test started progress update."""
        update = EtlProgressUpdate.started(total_parts=2)

        assert update.stage == EtlTaskStage.INITIALIZING
        assert update.progress_percent == 0.0
        assert update.total_parts == 2

    def test_executing_utility_progress(self):
        """Test utility execution progress update."""
        update = EtlProgressUpdate.executing_utility(total_parts=2)

        assert update.stage == EtlTaskStage.UTILITY
        assert update.progress_percent == 5.0

    def test_executing_part_progress(self):
        """Test executing part progress update."""
        update = EtlProgressUpdate.executing_part('Build Summary', current_part=1, total_parts=2)

        assert update.stage == EtlTaskStage.BUILD_SUMMARY
        assert 'Part 1' in update.message
        assert update.current_part == 1

    def test_completed_progress(self):
        """Test completed progress update."""
        update = EtlProgressUpdate.completed(execution_time=65.5, rows_affected=1500)

        assert update.stage == EtlTaskStage.COMPLETED
        assert update.progress_percent == 100.0
        assert '65.50s' in update.message
        assert '1500' in update.message

    def test_failed_progress(self):
        """Test failed progress update."""
        update = EtlProgressUpdate.failed('Connection timeout')

        assert update.stage == EtlTaskStage.FAILED
        assert update.error_message == 'Connection timeout'

    def test_timeout_progress(self):
        """Test timeout progress update."""
        update = EtlProgressUpdate.timeout()

        assert update.stage == EtlTaskStage.TIMEOUT
        assert 'timed out' in update.message.lower()

    def test_to_celery_state_mapping(self):
        """Test Celery state mapping."""
        assert EtlProgressUpdate.started().to_celery_state() == 'STARTED'
        assert EtlProgressUpdate.executing_part('Test', 1, 2).to_celery_state() == 'EXECUTING'
        assert EtlProgressUpdate.completed(10.0, 100).to_celery_state() == 'SUCCESS'
        assert EtlProgressUpdate.failed('error').to_celery_state() == 'FAILURE'
        assert EtlProgressUpdate.timeout().to_celery_state() == 'TIMEOUT'

    def test_to_dict_serialization(self):
        """Test dictionary serialization for Celery meta."""
        update = EtlProgressUpdate.executing_part('Build Summary', 1, 2)
        data = update.to_dict()

        assert data['stage'] == 'build_summary'
        assert data['current_part'] == 1
        assert data['total_parts'] == 2
        assert 'message' in data
        assert 'percent' in data


class TestEtlTaskRequest:
    """Tests for EtlTaskRequest model."""

    def test_default_values(self):
        """Test default values."""
        request = EtlTaskRequest()

        assert request.mode == 'new'
        assert request.part == 'all'
        assert request.procedure_name is None
        assert request.timeout is None

    def test_to_dict(self):
        """Test serialization."""
        request = EtlTaskRequest(
            mode='legacy',
            part='build',
            procedure_name='dbo.CustomProc',
            timeout=600
        )
        data = request.to_dict()

        assert data['mode'] == 'legacy'
        assert data['part'] == 'build'
        assert data['procedure_name'] == 'dbo.CustomProc'
        assert data['timeout'] == 600

    def test_from_dict(self):
        """Test deserialization."""
        data = {
            'mode': 'new',
            'part': 'results',
            'procedure_name': None,
            'timeout': 300
        }
        request = EtlTaskRequest.from_dict(data)

        assert request.mode == 'new'
        assert request.part == 'results'
        assert request.timeout == 300


class TestEtlStoredProcServiceDecoupling:
    """Tests for decoupled ETL execution."""

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_default_uses_new_mode(self, mock_conn_class):
        """Default execution should use new mode."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure()

        assert result.execution_mode == 'new'

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_legacy_mode(self, mock_conn_class):
        """Legacy mode should call original procedure via EXEC."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure(mode=EtlExecutionMode.LEGACY)

        assert result.execution_mode == 'legacy'
        assert 'spExecute_ETL_legacy' in result.procedure_name

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_new_mode_all_parts(self, mock_conn_class):
        """New mode with ALL should execute both parts."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [('row1',)]
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            part=EtlPart.ALL
        )

        assert result.success is True
        assert result.part_results is not None
        assert len(result.part_results) == 2

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_new_mode_build_only(self, mock_conn_class):
        """New mode with BUILD_SUMMARY should execute only part 1."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            part=EtlPart.BUILD_SUMMARY
        )

        assert result.success is True
        assert len(result.part_results) == 1
        assert result.part_results[0].part_name == 'build_summary'

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_new_mode_results_only(self, mock_conn_class):
        """New mode with TEST_RESULTS should execute only part 2."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            part=EtlPart.TEST_RESULTS
        )

        assert result.success is True
        assert len(result.part_results) == 1
        assert result.part_results[0].part_name == 'test_results'

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_legacy_mode_ignores_part_parameter(self, mock_conn_class):
        """Legacy mode should ignore part parameter."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.LEGACY,
            part=EtlPart.BUILD_SUMMARY  # Should be ignored
        )

        assert result.execution_mode == 'legacy'
        assert result.part_results is None

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_connection_failure(self, mock_conn_class):
        """Connection failure should result in failure result."""
        mock_conn_class.side_effect = Exception('Connection refused')

        service = EtlStoredProcService()
        result = service.execute_etl_procedure(mode=EtlExecutionMode.NEW)

        assert result.success is False
        assert 'Connection refused' in result.error_message

    def test_sql_file_not_found_error(self):
        """Missing SQL file should produce clear error."""
        service = EtlStoredProcService()

        with pytest.raises(FileNotFoundError) as exc_info:
            service._load_sql_file('missing_etl.sql')

        assert 'missing_etl.sql' in str(exc_info.value)

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_progress_callback_called(self, mock_conn_class):
        """Progress callback should be called during execution."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn

        progress_updates = []

        def progress_callback(update):
            progress_updates.append(update)

        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            part=EtlPart.ALL,
            progress_callback=progress_callback
        )

        assert result.success is True
        assert len(progress_updates) > 0
        # Should have at least: started, utility, part1 executing, part1 completed, part2 executing, part2 completed, completed
        assert any(u.stage == EtlTaskStage.INITIALIZING for u in progress_updates)
        assert any(u.stage == EtlTaskStage.COMPLETED for u in progress_updates)


# Real-world test placeholder (requires actual database)
class TestEtlRealWorld:
    """Real-world integration tests (requires actual database connection).

    These tests are marked with skip by default and should be run manually
    with actual database credentials configured.

    To run:
        pytest qm_app/services/db_service/tests/test_etl_decoupling.py::TestEtlRealWorld -v --no-skip
    """

    @pytest.mark.skip(reason="Real-world test - requires database connection")
    def test_execute_new_mode_real(self):
        """Execute new mode ETL with real database."""
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            part=EtlPart.ALL
        )

        print(f"Result: {result.to_dict()}")
        assert result.success is True

    @pytest.mark.skip(reason="Real-world test - requires database connection")
    def test_execute_legacy_mode_real(self):
        """Execute legacy mode ETL with real database."""
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.LEGACY
        )

        print(f"Result: {result.to_dict()}")
        assert result.success is True
