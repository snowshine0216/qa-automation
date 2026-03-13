"""
Celery Tasks for ETL Execution

Background tasks for executing ETL operations with progress tracking.
Follows patterns from github_activity_tasks.py and jira_activity_tasks.py.

Task States:
    - PENDING: Task queued
    - STARTED: Task started, initializing
    - EXECUTING: Executing SQL parts
    - SUCCESS: Task completed successfully
    - FAILURE: Task failed with error
    - TIMEOUT: Task timed out

Usage:
    # Start task
    result = execute_etl_task.delay({
        'mode': 'new',
        'part': 'all',
        'timeout': 300
    })

    # Check progress
    from celery.result import AsyncResult
    task_info = AsyncResult(result.id)
    print(task_info.state)  # 'EXECUTING'
    print(task_info.info)   # {'stage': 'build_summary', 'percent': 50, ...}

Design Reference: ETL_DECOUPLING_TDD_PLAN.md
"""

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded

from qm_app.utils.logger import app_logger as logger


@shared_task(
    bind=True,
    name='etl.execute',
    soft_time_limit=900,   # 15 min soft limit
    time_limit=1200,        # 20 min hard limit
    queue='aba'             # Use aba queue for long-running tasks
)
def execute_etl_task(self, request_dict: dict) -> dict:
    """
    Celery task for executing ETL operations.

    Args:
        self: Celery task instance (bind=True)
        request_dict: Dictionary with request parameters:
            - mode: "legacy" or "new" (default: "new")
            - part: "all", "build", "results" (default: "all")
            - procedure_name: Override for legacy mode (optional)
            - timeout: Command timeout in seconds (optional)

    Returns:
        Dictionary representation of EtlExecutionResult

    Timeout Handling:
        - Soft time limit (15 min): Sends SoftTimeLimitExceeded
        - Hard time limit (20 min): Terminates task forcefully
    """
    # Lazy imports to avoid circular dependencies
    from qm_app.services.db_service.etl_service import EtlStoredProcService
    from qm_app.services.db_service.models import (
        EtlExecutionMode,
        EtlPart,
        EtlTaskRequest,
        EtlProgressUpdate,
    )

    def progress_callback(update: EtlProgressUpdate) -> None:
        """
        Callback to update Celery task state with progress.

        Only updates state if task has a valid request ID.
        """
        if not self.request.id:
            logger.debug("Skipping state update (no task_id)")
            return

        state = update.to_celery_state()
        self.update_state(state=state, meta=update.to_dict())

        logger.debug(
            f"Task {self.request.id}: {update.stage.value} - "
            f"{update.progress_percent:.1f}% - {update.message}"
        )

    try:
        # Parse request
        request = EtlTaskRequest.from_dict(request_dict)
        mode = EtlExecutionMode(request.mode)
        part = EtlPart(request.part)

        # Determine total parts for progress tracking
        total_parts = 2 if part == EtlPart.ALL else 1

        # Update state to STARTED (only if running in Celery context)
        if self.request.id:
            update_started = EtlProgressUpdate.started(total_parts=total_parts)
            self.update_state(state='STARTED', meta=update_started.to_dict())

        # Initialize service and execute
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=mode,
            part=part,
            procedure_name=request.procedure_name,
            timeout=request.timeout,
            progress_callback=progress_callback
        )

        # Return serializable result
        return result.to_dict()

    except SoftTimeLimitExceeded:
        logger.warning(f"Task {self.request.id}: Soft time limit exceeded")
        if self.request.id:
            update = EtlProgressUpdate.timeout()
            self.update_state(state='TIMEOUT', meta=update.to_dict())
        raise

    except Exception as e:
        error_msg = str(e)
        logger.error(f"ETL task failed: {error_msg}", exc_info=True)

        # Build failure result - do NOT re-raise the exception!
        # pyodbc exceptions are tuples that don't serialize properly with Celery.
        # Instead, return a failure result dict that Celery can serialize.
        failure_result = {
            'success': False,
            'error_message': error_msg,
            'status': 'FAILED'
        }

        if self.request.id:
            self.update_state(
                state='FAILURE',
                meta=EtlProgressUpdate.failed(error_msg).to_dict()
            )

        # Return failure result instead of raising
        # This ensures proper serialization and allows the client to see the error
        return failure_result
