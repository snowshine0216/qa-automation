"""
Celery Tasks for Jira Test Set Copy

Background tasks for copying Jira test sets with progress tracking.
Integrates JiraCopyTestSet service with Celery task state management.

Uses shared utilities from qm_app.utils.api_utils for consistent progress
tracking and state management across all Celery tasks.

Task States:
    - STARTED: Task has started, parameters resolved
    - SEARCHING: Searching for test sets matching criteria (copy-specific)
    - COPYING: Copying test sets in batches (copy-specific)
    - SUCCESS: Task completed successfully
    - FAILURE: Task failed with error

Design Reference:
    - qm_app/utils/api_utils.py - Shared Celery state and progress utilities
    - qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md

Usage:
    # Start task
    result = copy_test_sets_task.delay({
        'job_id': 'uuid-string',
        'target_version': {'id': 123, 'name': '26.01'},
        'sprint_mapping': {'Sprint 1': 456},
        'criteria': {'project': 'BL'}
    })

    # Check progress (using shared utils)
    from celery.result import AsyncResult
    from qm_app.utils.api_utils import build_progress_response, map_celery_state

    task_info = AsyncResult(result.id)
    status = map_celery_state(task_info.state, JIRA_COPY_STATE_MAPPING)
    progress = build_progress_response(task_info.info)
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Dict, Any, Optional

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded

logger = logging.getLogger(__name__)


# ========================================
# Copy-Specific State Mapping Extension
# ========================================
# Extends DEFAULT_CELERY_STATE_MAPPING from api_utils.py with copy-specific states
JIRA_COPY_STATE_MAPPING: Dict[str, str] = {
    'SEARCHING': 'SEARCHING',    # Custom: Searching for test sets
    'COPYING': 'COPYING',        # Custom: Copying test sets in batches
}

# Stage to Celery state mapping (internal use)
_STAGE_TO_STATE: Dict[str, str] = {
    'started': 'STARTED',
    'searching': 'SEARCHING',
    'copying': 'COPYING',
    'completed': 'PROGRESS',  # Don't use SUCCESS - let return value set it
    'failed': 'FAILURE',
}


def _build_copy_progress_meta(
    stage: str,
    progress_percent: float,
    message: str,
    copied_count: Optional[int] = None,
    total_count: Optional[int] = None,
    **extra_meta
) -> Dict[str, Any]:
    """
    Build progress meta dict consistent with api_utils.build_progress_response().

    This function creates a meta dict that can be processed by the shared
    build_progress_response() utility for consistent API responses.

    The meta dict uses standard keys from api_utils:
        - progress_percent: Progress percentage (0-100)
        - message: Human-readable status message

    Plus copy-specific keys:
        - stage: Current operation stage (searching, copying, etc.)
        - copied_count: Number of items copied so far
        - total_count: Total number of items to copy

    Args:
        stage: Current operation stage
        progress_percent: Progress percentage (0-100)
        message: Human-readable status message
        copied_count: Optional count of copied items
        total_count: Optional total items to copy
        **extra_meta: Additional metadata fields

    Returns:
        Dict compatible with build_progress_response()
    """
    return {
        # Standard fields (compatible with build_progress_response)
        'progress_percent': progress_percent,
        'message': message,
        # Copy-specific fields
        'stage': stage,
        'copied_count': copied_count,
        'total_count': total_count,
        **extra_meta
    }


@shared_task(
    bind=True,
    name='jira.copy_test_sets',
    soft_time_limit=7200,  # 2 hours - increased from default 1 hour
    time_limit=7800        # 2 hours 10 minutes hard limit
)
def copy_test_sets_task(
    self,
    request_dict: dict
) -> dict:
    """
    Celery task for copying test sets with progress tracking.

    Uses callback function to update Celery task state with progress.
    Progress meta is structured to be compatible with api_utils.build_progress_response().

    **IMPORTANT**: This task also persists job status and results to the database.

    **TIME LIMITS:**
    - Soft limit: 7200s (2 hours) - allows graceful cleanup on timeout
    - Hard limit: 7800s (2h 10m) - forces termination if soft limit cleanup fails

    **RATIONALE:**
    Increased from default 3600s (1 hour) to accommodate large batch operations.
    For batches >100 test sets, consider implementing chunked processing.

    See: docs/fixes/JIRA_COPY_TEST_SETS_SOFT_TIME_LIMIT_FIX.md

    Args:
        self: Celery task instance (bind=True)
        request_dict: Dictionary with request parameters:
            - job_id: UUID of the job to track
            - target_version: Dict with 'id' and 'name' keys
            - sprint_mapping: Dict mapping sprint names to IDs
            - criteria: Optional search criteria dict

    Returns:
        Dictionary with copy results including:
        - total_processed: int
        - successful_copies: int
        - failed_copies: int
        - test_set_keys: List[str]
        - test_set_links: Dict[str, str]

    Task States (compatible with api_utils.map_celery_state with JIRA_COPY_STATE_MAPPING):
        - STARTED: Task has started, parameters resolved
        - SEARCHING: Searching for test sets matching criteria
        - COPYING: Copying test sets in batches
        - SUCCESS: Task completed successfully
        - FAILURE: Task failed with error
    """
    from qm_app.services.jira_service.jira_copy_ts import JiraCopyTestSet

    # Track execution time for monitoring
    start_time = time.time()

    def update_progress(
        stage: str,
        progress_percent: float,
        message: str,
        copied_count: Optional[int] = None,
        total_count: Optional[int] = None,
        **extra_meta
    ) -> None:
        """
        Callback to update Celery task state with progress.

        Uses _build_copy_progress_meta() to ensure meta is compatible
        with api_utils.build_progress_response().

        Only updates state if task has a valid request ID.
        """
        if not self.request.id:
            logger.debug(
                f"Skipping state update (no task_id): {stage} - "
                f"{progress_percent:.1f}% - {message}"
            )
            return

        state = _STAGE_TO_STATE.get(stage.lower(), 'PROGRESS')

        # Build meta compatible with api_utils.build_progress_response()
        meta = _build_copy_progress_meta(
            stage=stage,
            progress_percent=progress_percent,
            message=message,
            copied_count=copied_count,
            total_count=total_count,
            **extra_meta
        )

        self.update_state(state=state, meta=meta)
        logger.debug(
            f"Task {self.request.id}: {stage} - {progress_percent:.1f}% - {message}"
        )

    # Initialize copy_service outside try block for error handling
    copy_service = None
    job_id = None

    try:
        # Parse request
        job_id = request_dict.get('job_id')
        target_version = request_dict.get('target_version', {})
        sprint_mapping = request_dict.get('sprint_mapping', {})
        criteria = request_dict.get('criteria')

        if not job_id:
            raise ValueError("job_id is required")

        update_progress('started', 0, f"Starting test set copy for job {job_id}")

        # Initialize service
        copy_service = JiraCopyTestSet()

        # ========================================
        # STEP 1: Update job status to 'running'
        # ========================================
        copy_service.update_job_status(job_id, 'running')
        logger.info(f"Job {job_id} status updated to 'running'")

        # Execute copy operation using asyncio
        async def run_copy():
            return await copy_service.copy_test_sets_with_job_tracking(
                job_id=job_id,
                target_version=target_version,
                sprint_mapping=sprint_mapping,
                criteria=criteria
            )

        # Run async operation
        formatted_results, batch_result = asyncio.run(run_copy())

        # ========================================
        # STEP 2: Format results from batch
        # ========================================
        formatted_results_list = copy_service.get_formatted_results_from_batch(batch_result)
        logger.info(f"Formatted {len(formatted_results_list)} results")

        # Prepare final results dict for job completion
        final_results = {
            'summary': 'Copy operation completed successfully',
            'total_processed': batch_result.total_processed,
            'successful_copies': batch_result.successful_copies,
            'failed_copies': batch_result.failed_copies,
            'test_set_links': batch_result.test_set_links
        }

        # ========================================
        # STEP 3: Complete the job (save to database)
        # ========================================
        copy_service.complete_job(job_id, final_results)
        logger.info(
            f"Job {job_id} completed: {batch_result.successful_copies}/"
            f"{batch_result.total_processed} copied successfully"
        )

        # Prepare result dict for Celery return
        result_dict = {
            'job_id': job_id,
            'total_processed': batch_result.total_processed,
            'successful_copies': batch_result.successful_copies,
            'failed_copies': batch_result.failed_copies,
            'test_set_keys': batch_result.test_set_keys,
            'test_set_links': batch_result.test_set_links,
            'formatted_results': formatted_results
        }

        update_progress(
            'completed', 100,
            f"Completed: {batch_result.successful_copies}/{batch_result.total_processed} copied",
            copied_count=batch_result.successful_copies,
            total_count=batch_result.total_processed,
            **result_dict
        )

        # Log execution time for monitoring
        elapsed_time = time.time() - start_time
        logger.info(
            f"Task {self.request.id} completed in {elapsed_time:.2f}s "
            f"({elapsed_time / 60:.2f} minutes)"
        )

        # Alert if approaching time limit (90 minutes = 75% of 2-hour limit)
        if elapsed_time > 5400:
            logger.warning(
                f"Task {self.request.id} took {elapsed_time / 60:.2f} minutes, "
                f"approaching time limit. Consider chunking this operation."
            )

        return result_dict

    except SoftTimeLimitExceeded:
        logger.warning(
            f"Task {self.request.id} exceeded soft time limit (2 hours), "
            f"saving partial progress for job {job_id}"
        )

        # Save partial results if available
        if job_id and copy_service:
            try:
                copy_service.add_job_error(
                    job_id,
                    'SoftTimeLimitExceeded',
                    'Task exceeded 2-hour time limit. Consider splitting into smaller batches.'
                )
                copy_service.update_job_status(job_id, 'failed')
                logger.info(f"Job {job_id} marked as failed due to timeout")
            except Exception as save_error:
                logger.error(f"Failed to save timeout status to database: {save_error}")

        # Update Celery task state
        if self.request.id:
            self.update_state(
                state='FAILURE',
                meta=_build_copy_progress_meta(
                    stage='timeout',
                    progress_percent=0,
                    message='Task exceeded soft time limit (2 hours)',
                    error_type='SoftTimeLimitExceeded'
                )
            )

        raise  # Re-raise to mark task as failed

    except Exception as e:
        logger.error(f"Task failed: {e}", exc_info=True)

        # ========================================
        # STEP 4: Save error status to database
        # ========================================
        if job_id:
            try:
                if copy_service is None:
                    copy_service = JiraCopyTestSet()

                # Add error to job record
                copy_service.add_job_error(job_id, type(e).__name__, str(e))

                # Update job status to failed
                copy_service.update_job_status(job_id, 'failed')
                logger.info(f"Job {job_id} marked as failed in database")

            except Exception as db_error:
                logger.error(f"Failed to update job status in database: {db_error}")

        # Update Celery task state with error meta compatible with api_utils
        if self.request.id:
            self.update_state(
                state='FAILURE',
                meta=_build_copy_progress_meta(
                    stage='failed',
                    progress_percent=0,
                    message=str(e),
                    error_type=type(e).__name__
                )
            )
        raise

    finally:
        # ========================================
        # STEP 5: Cleanup - close service
        # ========================================
        if copy_service is not None:
            try:
                asyncio.run(copy_service.close())
            except Exception as close_error:
                logger.warning(f"Error closing copy service: {close_error}")
