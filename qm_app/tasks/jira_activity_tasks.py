"""
Celery Tasks for Jira Activity Summary

Background tasks for generating Jira activity summaries with progress tracking.
Integrates JiraActivitySummaryService with Celery task state management.

Task States:
    - STARTED: Task has started, parameters resolved
    - FETCHING: Fetching user activity from Jira
    - SUMMARIZING: Generating LLM summaries
    - SUCCESS: Task completed successfully
    - FAILURE: Task failed with error

Usage:
    # Start task
    result = summarize_jira_activity_task.delay({
        'start_time': '2026-01-01T00:00:00',
        'end_time': '2026-01-10T23:59:59',
        'user_list': ['user@example.com'],
        'timezone': 'UTC'
    })

    # Check progress
    from celery.result import AsyncResult
    task_info = AsyncResult(result.id)
    print(task_info.state)  # 'FETCHING'
    print(task_info.info)   # {'progress_percent': 25, 'current_user': '...'}
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='jira.summarize_activity')
def summarize_jira_activity_task(
    self,
    request_dict: dict,
    notify_on_complete: bool = True
) -> dict:
    """
    Celery task for generating Jira activity summaries.

    Uses callback function to update Celery task state with progress.

    Args:
        self: Celery task instance (bind=True)
        request_dict: Dictionary with request parameters:
            - start_time: ISO format datetime string (optional)
            - end_time: ISO format datetime string (optional)
            - user_list: List of user emails (optional, defaults to all team members)
            - timezone: IANA timezone string (default: 'UTC')
        notify_on_complete: Whether to send notification on completion

    Returns:
        Dictionary representation of JiraActivitySummaryResponse

    Task States:
        - STARTED: Task has started, parameters resolved
        - FETCHING: Fetching user activity from Jira
        - SUMMARIZING: Generating LLM summaries
        - SUCCESS: Task completed successfully
        - FAILURE: Task failed with error

    Example Usage:
        # Start task
        result = summarize_jira_activity_task.delay({
            'start_time': '2026-01-01T00:00:00',
            'end_time': '2026-01-10T23:59:59',
            'user_list': ['user@example.com'],
            'timezone': 'UTC'
        })

        # Check progress
        task_info = AsyncResult(result.id)
        print(task_info.state)  # 'FETCHING'
        print(task_info.info)   # {'progress_percent': 25, 'current_user': '...'}
    """
    from qm_app.services.jira_service.jira_activity_summary_service import (
        JiraActivitySummaryService
    )
    from qm_app.services.jira_service.models.jira_activity_summary_models import (
        ProgressUpdate,
        ProgressStage
    )

    def progress_callback(update: ProgressUpdate) -> None:
        """
        Callback to update Celery task state with progress.

        Maps ProgressStage to Celery task states.
        Only updates state if task has a valid request ID (i.e., running in Celery context).
        """
        # Guard: Skip state update if no valid task ID (e.g., direct call or testing)
        if not self.request.id:
            logger.debug(
                f"Skipping state update (no task_id): {update.stage.value} - "
                f"{update.progress_percent:.1f}% - {update.message}"
            )
            return

        # Map stage to Celery state
        # NOTE: COMPLETED maps to PROGRESS, not SUCCESS!
        # The actual SUCCESS state must come from the task's return value.
        # If we set state='SUCCESS' via update_state(), Celery treats
        # the meta as the final result, losing our actual result.
        state_mapping = {
            ProgressStage.STARTED: 'STARTED',
            ProgressStage.FETCHING: 'FETCHING',
            ProgressStage.SUMMARIZING: 'SUMMARIZING',
            # CRITICAL: COMPLETED must NOT map to SUCCESS
            ProgressStage.COMPLETED: 'PROGRESS',
            ProgressStage.FAILED: 'FAILURE',
        }

        state = state_mapping.get(update.stage, 'PROGRESS')

        # Update task state
        self.update_state(
            state=state,
            meta=update.to_dict()
        )

        logger.debug(
            f"Task {self.request.id}: {update.stage.value} - "
            f"{update.progress_percent:.1f}% - {update.message}"
        )

    try:
        # Parse request
        request = _parse_request(request_dict)

        # Initialize service
        service = JiraActivitySummaryService()

        # Execute with progress callback
        response = service.summarize_activity(
            request=request,
            on_progress=progress_callback
        )

        # Convert response to dict
        result_dict = response.to_dict()

        # Handle large result storage
        try:
            from qm_app.services.jira_service.jira_result_storage_service import (
                get_jira_result_storage_service
            )

            storage = get_jira_result_storage_service()
            stored_ref = storage.store_result_if_large(
                task_id=self.request.id,
                result_dict=result_dict
            )

            # Return stored reference (inline or MinIO URL)
            return stored_ref.to_dict()

        except Exception as storage_error:
            logger.warning(
                f"Result storage failed for task {self.request.id}, "
                f"returning inline result. Error: {storage_error}"
            )
            # Fallback to inline result
            return result_dict

    except Exception as e:
        logger.error(f"Task failed: {e}", exc_info=True)
        # Update state to failed (only if we have a valid task ID)
        if self.request.id:
            self.update_state(
                state='FAILURE',
                meta=ProgressUpdate.failed(str(e)).to_dict()
            )
        raise


@shared_task(bind=True, name='jira.summarize_activity_async')
def summarize_jira_activity_async_task(
    self,
    request_dict: dict
) -> dict:
    """
    Async Celery task for generating Jira activity summaries.

    Preferred for high-throughput scenarios with async workers.

    Args:
        self: Celery task instance
        request_dict: Dictionary representation of JiraActivitySummaryRequest

    Returns:
        Dictionary representation of JiraActivitySummaryResponse
    """
    from qm_app.services.jira_service.jira_activity_summary_service import (
        JiraActivitySummaryService
    )
    from qm_app.services.jira_service.models.jira_activity_summary_models import (
        ProgressUpdate
    )

    def progress_callback(update: ProgressUpdate) -> None:
        """Update Celery task state."""
        self.update_state(
            state=update.stage.value,
            meta=update.to_dict()
        )

    async def run_async():
        request = _parse_request(request_dict)
        service = JiraActivitySummaryService()

        response = await service.summarize_activity_async(
            request=request,
            on_progress=progress_callback
        )

        return response.to_dict()

    return asyncio.run(run_async())


def _parse_request(request_dict: dict) -> 'JiraActivitySummaryRequest':
    """
    Parse request dictionary to JiraActivitySummaryRequest.

    Handles datetime string parsing and default values.

    Args:
        request_dict: Dictionary with request parameters

    Returns:
        JiraActivitySummaryRequest instance
    """
    from qm_app.services.jira_service.models.jira_activity_summary_models import (
        JiraActivitySummaryRequest
    )

    start_time = None
    end_time = None

    # Parse datetime strings if provided
    if request_dict.get('start_time'):
        start_time = datetime.fromisoformat(request_dict['start_time'])
    if request_dict.get('end_time'):
        end_time = datetime.fromisoformat(request_dict['end_time'])

    return JiraActivitySummaryRequest(
        start_time=start_time,
        end_time=end_time,
        user_list=request_dict.get('user_list'),
        timezone=request_dict.get('timezone', 'UTC')
    )
