"""
ETL Stored Procedure Service

Enhanced ETL service with decoupled client-side SQL execution support.
Supports both legacy (stored procedure) and new (client-side SQL) execution modes.

Usage:
    from qm_app.services.db_service.etl_service import EtlStoredProcService
    from qm_app.services.db_service.models import EtlExecutionMode, EtlPart

    # Execute ETL with new mode (default)
    service = EtlStoredProcService()
    result = service.execute_etl_procedure()

    # Execute specific part only
    result = service.execute_etl_procedure(
        mode=EtlExecutionMode.NEW,
        part=EtlPart.BUILD_SUMMARY
    )
    
    # Execute legacy mode (original stored procedure)
    result = service.execute_etl_procedure(mode=EtlExecutionMode.LEGACY)

Design Reference: ETL_DECOUPLING_TDD_PLAN.md
"""

import time
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Any, Dict, Callable
from django.conf import settings

from qm_app.services.db_service.sqlserver_conn import SqlServerConn
from qm_app.services.db_service.models import (
    EtlExecutionMode,
    EtlPart,
    EtlPartResult,
    EtlExecutionResult,
    EtlProgressUpdate,
)
from qm_app.utils.logger import app_logger as logger


# Type alias for progress callback
ProgressCallback = Optional[Callable[[EtlProgressUpdate], None]]


class EtlStoredProcService:
    """
    Enhanced ETL service with decoupled client-side SQL execution support.

    This service supports two execution modes:
    - LEGACY: Execute original monolithic stored procedure via EXEC
    - NEW: Execute decoupled SQL files from disk (default)

    Configuration is read from Django settings:
    - ETL_STORED_PROCEDURE: Name of the legacy stored procedure
    - ETL_COMMAND_TIMEOUT: Command timeout in seconds (default: 300)

    SQL files are stored in qm_app/services/db_service/sql/ folder:
    - etl_utility.sql: Creates shared TEMP_Test_GRP table
    - etl_build_summary.sql: Part 1 - Creates TABA_EXE_BUILD
    - etl_test_results.sql: Part 2 - Creates TEST_RESULT_ITEM_2
    """

    # SQL file paths (relative to sql/ folder)
    SQL_FOLDER = Path(__file__).parent / 'sql'
    UTILITY_SQL = 'etl_utility.sql'
    BUILD_SUMMARY_SQL = 'etl_build_summary.sql'
    TEST_RESULTS_SQL = 'etl_test_results.sql'

    # Legacy procedure name (renamed from spExecute_ETL)
    LEGACY_PROCEDURE = 'dbo.spExecute_ETL_legacy'

    # Default configuration values
    DEFAULT_COMMAND_TIMEOUT = 300  # 5 minutes

    def __init__(self, conn: Optional[SqlServerConn] = None):
        """
        Initialize the ETL service.

        Args:
            conn: Optional SqlServerConn instance. If not provided,
                  a new connection will be created.
        """
        self._conn = conn
        self._owns_connection = conn is None

    @property
    def conn(self) -> SqlServerConn:
        """Get or create the database connection."""
        if self._conn is None:
            # ETL procedures perform DML operations, so autocommit is required
            self._conn = SqlServerConn(autocommit=True)
            self._owns_connection = True
        return self._conn

    def _get_command_timeout(self) -> int:
        """Get the command timeout from settings."""
        return getattr(settings, 'ETL_COMMAND_TIMEOUT', self.DEFAULT_COMMAND_TIMEOUT)

    def _load_sql_file(self, file_name: str) -> str:
        """
        Load SQL content from file in the sql/ folder.

        Args:
            file_name: Name of the SQL file to load

        Returns:
            SQL content as string

        Raises:
            FileNotFoundError: If the SQL file doesn't exist
        """
        sql_path = self.SQL_FOLDER / file_name
        if not sql_path.exists():
            raise FileNotFoundError(f"SQL file not found: {sql_path}")

        with open(sql_path, 'r', encoding='utf-8') as f:
            return f.read()

    def execute_etl_procedure(
        self,
        mode: EtlExecutionMode = EtlExecutionMode.NEW,
        part: EtlPart = EtlPart.ALL,
        procedure_name: Optional[str] = None,
        timeout: Optional[int] = None,
        progress_callback: ProgressCallback = None
    ) -> EtlExecutionResult:
        """
        Execute ETL with mode selection.

        Args:
            mode: LEGACY for original procedure, NEW for decoupled client-side SQL (default)
            part: Which part to execute (only for NEW mode)
            procedure_name: Override procedure name (for LEGACY mode)
            timeout: Command timeout in seconds
            progress_callback: Optional callback for progress updates (for Celery tasks)

        Returns:
            EtlExecutionResult with execution details
        """
        if mode == EtlExecutionMode.LEGACY:
            return self._execute_legacy_etl(
                procedure_name=procedure_name,
                timeout=timeout,
                progress_callback=progress_callback
            )
        else:
            return self._execute_new_etl(
                part=part,
                timeout=timeout,
                progress_callback=progress_callback
            )

    def _execute_legacy_etl(
        self,
        procedure_name: Optional[str] = None,
        timeout: Optional[int] = None,
        progress_callback: ProgressCallback = None
    ) -> EtlExecutionResult:
        """
        Execute original monolithic ETL procedure via EXEC.

        Args:
            procedure_name: Override procedure name (defaults to LEGACY_PROCEDURE)
            timeout: Command timeout in seconds
            progress_callback: Optional callback for progress updates

        Returns:
            EtlExecutionResult with execution details
        """
        proc_name = procedure_name or self.LEGACY_PROCEDURE
        started_at = datetime.now()
        start_time = time.time()

        logger.info(f"Starting legacy ETL procedure execution: {proc_name}")

        # Lazy import pyodbc for exception handling
        try:
            import pyodbc
        except ImportError as e:
            logger.error("pyodbc not available - cannot execute SQL Server procedures")
            return EtlExecutionResult(
                success=False,
                procedure_name=proc_name,
                execution_mode='legacy',
                execution_time_seconds=0,
                error_message="pyodbc not available (unixODBC not installed)",
                started_at=started_at,
                completed_at=datetime.now()
            )

        # Notify progress if callback provided
        if progress_callback:
            progress_callback(EtlProgressUpdate.started(total_parts=1))

        try:
            cursor = self.conn.conn.cursor()

            # Execute the stored procedure with:
            # - SET NOCOUNT ON: Prevents row count messages from interfering with result sets
            # - SET ANSI_WARNINGS OFF: Suppresses warning 8153 (null value eliminated by aggregate)
            cursor.execute(f"SET NOCOUNT ON; SET ANSI_WARNINGS OFF; EXEC {proc_name}")

            # Process all result sets
            total_rows_affected = 0
            result_set_count = 0
            all_results = []

            while True:
                try:
                    rows = cursor.fetchall()
                    if rows:
                        result_set_count += 1
                        total_rows_affected += len(rows)
                        all_results.extend(rows)
                        logger.info(f"Result set {result_set_count}: {len(rows)} row(s)")
                except pyodbc.ProgrammingError:
                    if cursor.rowcount >= 0:
                        total_rows_affected += cursor.rowcount
                        logger.info(f"Statement affected {cursor.rowcount} row(s)")

                if not cursor.nextset():
                    break

            rows_affected = total_rows_affected if total_rows_affected > 0 else None
            result_data = all_results if all_results else None

            cursor.close()

            completed_at = datetime.now()
            elapsed = time.time() - start_time

            logger.info(f"Legacy ETL procedure completed successfully in {elapsed:.2f} seconds")

            # Notify completion
            if progress_callback:
                progress_callback(EtlProgressUpdate.completed(elapsed, rows_affected or 0))

            return EtlExecutionResult(
                success=True,
                procedure_name=proc_name,
                execution_mode='legacy',
                execution_time_seconds=elapsed,
                rows_affected=rows_affected,
                started_at=started_at,
                completed_at=completed_at,
                result_data=result_data
            )

        except pyodbc.Error as e:
            completed_at = datetime.now()
            elapsed = time.time() - start_time
            error_msg = str(e)
            logger.error(f"Legacy ETL procedure failed after {elapsed:.2f} seconds: {error_msg}")

            if progress_callback:
                progress_callback(EtlProgressUpdate.failed(error_msg))

            return EtlExecutionResult(
                success=False,
                procedure_name=proc_name,
                execution_mode='legacy',
                execution_time_seconds=elapsed,
                rows_affected=None,
                started_at=started_at,
                completed_at=completed_at,
                error_message=error_msg
            )

        except Exception as e:
            completed_at = datetime.now()
            elapsed = time.time() - start_time
            error_msg = f"Unexpected error: {str(e)}"
            logger.error(f"Legacy ETL procedure failed with unexpected error: {error_msg}")

            if progress_callback:
                progress_callback(EtlProgressUpdate.failed(error_msg))

            return EtlExecutionResult(
                success=False,
                procedure_name=proc_name,
                execution_mode='legacy',
                execution_time_seconds=elapsed,
                rows_affected=None,
                started_at=started_at,
                completed_at=completed_at,
                error_message=error_msg
            )

    def _execute_new_etl(
        self,
        part: EtlPart = EtlPart.ALL,
        timeout: Optional[int] = None,
        progress_callback: ProgressCallback = None
    ) -> EtlExecutionResult:
        """
        Execute decoupled ETL via client-side SQL execution.

        For each part:
        1. Load utility SQL and execute (creates TEMP_Test_GRP)
        2. Load part-specific SQL and execute

        Args:
            part: Which part to execute (ALL, BUILD_SUMMARY, or TEST_RESULTS)
            timeout: Command timeout in seconds
            progress_callback: Optional callback for progress updates

        Returns:
            EtlExecutionResult with execution details including part_results
        """
        started_at = datetime.now()
        start_time = time.time()

        # Determine parts to execute
        parts_to_execute = self._get_parts_to_execute(part)
        total_parts = len(parts_to_execute)

        logger.info(f"Starting new ETL execution: parts={[p[0] for p in parts_to_execute]}")

        # Notify start
        if progress_callback:
            progress_callback(EtlProgressUpdate.started(total_parts=total_parts))

        part_results: List[EtlPartResult] = []
        total_rows_affected = 0
        procedure_names = []
        overall_success = True

        try:
            # Execute utility SQL first (creates TEMP_Test_GRP)
            if progress_callback:
                progress_callback(EtlProgressUpdate.executing_utility(total_parts=total_parts))

            self._execute_utility_sql(timeout=timeout)
            logger.info("Utility SQL executed successfully (TEMP_Test_GRP created)")

            # Execute each part
            for idx, (part_name, sql_file) in enumerate(parts_to_execute, 1):
                if progress_callback:
                    progress_callback(EtlProgressUpdate.executing_part(
                        part_name=part_name,
                        current_part=idx,
                        total_parts=total_parts
                    ))

                part_result = self._execute_single_part(
                    sql_file_name=sql_file,
                    part_name=part_name,
                    timeout=timeout
                )
                part_results.append(part_result)
                procedure_names.append(sql_file)

                if part_result.success:
                    if part_result.rows_affected:
                        total_rows_affected += part_result.rows_affected

                    if progress_callback:
                        progress_callback(EtlProgressUpdate.part_completed(
                            part_name=part_name,
                            current_part=idx,
                            total_parts=total_parts
                        ))
                else:
                    overall_success = False
                    logger.error(f"Part '{part_name}' failed: {part_result.error_message}")
                    # Continue with next part even if one fails (per design decision)

            completed_at = datetime.now()
            elapsed = time.time() - start_time

            # Notify completion
            if progress_callback:
                if overall_success:
                    progress_callback(EtlProgressUpdate.completed(elapsed, total_rows_affected))
                else:
                    failed_parts = [pr.part_name for pr in part_results if not pr.success]
                    progress_callback(EtlProgressUpdate.failed(
                        f"Parts failed: {', '.join(failed_parts)}"
                    ))

            logger.info(
                f"New ETL execution {'completed' if overall_success else 'failed'} "
                f"in {elapsed:.2f} seconds, {total_rows_affected} rows affected"
            )

            return EtlExecutionResult(
                success=overall_success,
                procedure_name=', '.join(procedure_names),
                execution_mode='new',
                execution_time_seconds=elapsed,
                rows_affected=total_rows_affected if total_rows_affected > 0 else None,
                started_at=started_at,
                completed_at=completed_at,
                part_results=part_results,
                error_message=None if overall_success else "One or more parts failed"
            )

        except FileNotFoundError as e:
            completed_at = datetime.now()
            elapsed = time.time() - start_time
            error_msg = str(e)
            logger.error(f"New ETL execution failed: {error_msg}")

            if progress_callback:
                progress_callback(EtlProgressUpdate.failed(error_msg))

            return EtlExecutionResult(
                success=False,
                procedure_name=', '.join(procedure_names) if procedure_names else 'N/A',
                execution_mode='new',
                execution_time_seconds=elapsed,
                rows_affected=None,
                started_at=started_at,
                completed_at=completed_at,
                part_results=part_results,
                error_message=error_msg
            )

        except Exception as e:
            completed_at = datetime.now()
            elapsed = time.time() - start_time
            error_msg = f"Unexpected error: {str(e)}"
            logger.error(f"New ETL execution failed unexpectedly: {error_msg}")

            if progress_callback:
                progress_callback(EtlProgressUpdate.failed(error_msg))

            return EtlExecutionResult(
                success=False,
                procedure_name=', '.join(procedure_names) if procedure_names else 'N/A',
                execution_mode='new',
                execution_time_seconds=elapsed,
                rows_affected=None,
                started_at=started_at,
                completed_at=completed_at,
                part_results=part_results,
                error_message=error_msg
            )

    def _get_parts_to_execute(self, part: EtlPart) -> List[tuple]:
        """
        Get list of (part_name, sql_file) tuples to execute.

        Args:
            part: Which part(s) to execute

        Returns:
            List of (part_name, sql_file) tuples
        """
        if part == EtlPart.ALL:
            return [
                ('build_summary', self.BUILD_SUMMARY_SQL),
                ('test_results', self.TEST_RESULTS_SQL),
            ]
        elif part == EtlPart.BUILD_SUMMARY:
            return [('build_summary', self.BUILD_SUMMARY_SQL)]
        elif part == EtlPart.TEST_RESULTS:
            return [('test_results', self.TEST_RESULTS_SQL)]
        else:
            return []

    def _execute_utility_sql(self, timeout: Optional[int] = None) -> None:
        """
        Execute the utility SQL to create shared temp tables.
        Called before each part execution.

        Args:
            timeout: Command timeout in seconds

        Raises:
            pyodbc.Error: If SQL execution fails
        """
        sql_content = self._load_sql_file(self.UTILITY_SQL)
        cursor = self.conn.conn.cursor()

        try:
            import pyodbc
        except ImportError:
            logger.error("pyodbc not available")
            raise ImportError("pyodbc required for SQL Server operations")

        try:
            cursor.execute(f"SET NOCOUNT ON; SET ANSI_WARNINGS OFF; {sql_content}")
            cursor.commit() if hasattr(cursor, 'commit') else None
            cursor.close()
        except pyodbc.Error as e:
            cursor.close()
            raise e

    def _execute_single_part(
        self,
        sql_file_name: str,
        part_name: str,
        timeout: Optional[int] = None
    ) -> EtlPartResult:
        """
        Execute a single ETL part by loading and running its SQL file.

        Args:
            sql_file_name: Name of the SQL file to execute
            part_name: Human-readable part name for logging
            timeout: Command timeout in seconds

        Returns:
            EtlPartResult with execution details
        """
        start_time = time.time()
        logger.info(f"Executing part '{part_name}' from {sql_file_name}")

        try:
            import pyodbc
        except ImportError:
            logger.error("pyodbc not available")
            return EtlPartResult(
                part_name=part_name,
                success=False,
                execution_time_seconds=0,
                error_message="pyodbc not available (unixODBC not installed)"
            )

        try:
            sql_content = self._load_sql_file(sql_file_name)
            cursor = self.conn.conn.cursor()

            # Execute with NOCOUNT and ANSI_WARNINGS OFF
            cursor.execute(f"SET NOCOUNT ON; SET ANSI_WARNINGS OFF; {sql_content}")

            # Process result sets
            total_rows = 0
            while True:
                try:
                    rows = cursor.fetchall()
                    if rows:
                        total_rows += len(rows)
                except pyodbc.ProgrammingError:
                    if cursor.rowcount >= 0:
                        total_rows += cursor.rowcount

                if not cursor.nextset():
                    break

            cursor.close()
            elapsed = time.time() - start_time

            logger.info(f"Part '{part_name}' completed in {elapsed:.2f}s, {total_rows} rows")

            return EtlPartResult(
                part_name=part_name,
                success=True,
                execution_time_seconds=elapsed,
                rows_affected=total_rows if total_rows > 0 else None
            )

        except pyodbc.Error as e:
            elapsed = time.time() - start_time
            error_msg = str(e)
            logger.error(f"Part '{part_name}' failed after {elapsed:.2f}s: {error_msg}")

            return EtlPartResult(
                part_name=part_name,
                success=False,
                execution_time_seconds=elapsed,
                rows_affected=None,
                error_message=error_msg
            )

        except Exception as e:
            elapsed = time.time() - start_time
            error_msg = f"Unexpected error: {str(e)}"
            logger.error(f"Part '{part_name}' failed unexpectedly: {error_msg}")

            return EtlPartResult(
                part_name=part_name,
                success=False,
                execution_time_seconds=elapsed,
                rows_affected=None,
                error_message=error_msg
            )

    def check_connection_health(self) -> Dict[str, Any]:
        """
        Check if the database connection is healthy.

        Returns:
            Dictionary with connection health status.
        """
        try:
            cursor = self.conn.conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()

            return {
                'healthy': True,
                'server': getattr(settings, 'ABA_SQL_SERVER', 'unknown'),
                'database': getattr(settings, 'ABA_SQL_SERVER_DATABASE', 'unknown'),
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            return {
                'healthy': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }

    def close(self):
        """Close the database connection if owned by this service."""
        if self._owns_connection and self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - close connection."""
        self.close()


# Convenience function for simple usage
def execute_etl(
    mode: EtlExecutionMode = EtlExecutionMode.NEW,
    part: EtlPart = EtlPart.ALL
) -> EtlExecutionResult:
    """
    Execute the ETL procedure with specified mode and part.

    This is a convenience function that creates a service instance,
    executes the procedure, and cleans up the connection.

    Args:
        mode: Execution mode (NEW or LEGACY)
        part: Part to execute (ALL, BUILD_SUMMARY, or TEST_RESULTS)

    Returns:
        EtlExecutionResult with execution details.
    """
    with EtlStoredProcService() as service:
        return service.execute_etl_procedure(mode=mode, part=part)
