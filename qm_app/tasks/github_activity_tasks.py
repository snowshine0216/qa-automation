"""
Celery Tasks for GitHub Activity Summary

Background tasks for generating GitHub activity summaries with progress tracking.
Integrates GitHubActivitySummaryService with Celery task state management.

Task States:
    - STARTED: Task has started, parameters resolved
    - FETCHING: Fetching user activity from GitHub API
    - SUMMARIZING: Generating LLM summaries
    - SUCCESS: Task completed successfully
    - FAILURE: Task failed with error
    - TIMEOUT: Task or user processing timed out

Usage:
    # Start task
    result = summarize_github_activity_task.delay({
        'start_time': '2026-01-01T00:00:00',
        'end_time': '2026-01-14T23:59:59',
        'user_list': ['xuyin_mstr'],
        'timezone': 'Asia/Shanghai'
    })

    # Check progress
    from celery.result import AsyncResult
    task_info = AsyncResult(result.id)
    print(task_info.state)  # 'FETCHING'
    print(task_info.info)   # {'percent': 25, 'current_user': '...'}

Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 6.1
"""

from datetime import datetime

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded

from qm_app.utils.logger import app_logger as logger


@shared_task(bind=True, name='github.summarize_activity', soft_time_limit=1800, time_limit=3600)
def summarize_github_activity_task(
    self,
    request_dict: dict
) -> dict:
    """
    Celery task for generating GitHub activity summaries.

    Uses callback function to update Celery task state with progress.
    Supports configurable per-user timeout (default: 30s from config).

    Args:
        self: Celery task instance (bind=True)
        request_dict: Dictionary with request parameters:
            - start_time: ISO format datetime string (optional)
            - end_time: ISO format datetime string (optional)
            - user_list: List of GitHub usernames (optional)
            - repos: List of repos in owner/repo format (optional)
            - timezone: IANA timezone string (default: 'UTC')
            - timeout_per_user: Timeout per user in seconds (optional, default: 30)

    Returns:
        Dictionary representation of GitHubActivitySummaryResponse

    Task States:
        - STARTED: Task has started, parameters resolved
        - FETCHING: Fetching user activity from GitHub API
        - SUMMARIZING: Generating LLM summaries
        - AGGREGATING: Aggregating results
        - SUCCESS: Task completed successfully
        - FAILURE: Task failed with error
        - TIMEOUT: Task or user processing timed out

    Timeout Handling:
        - Per-user timeout: Skips user if processing exceeds timeout_per_user
        - Soft time limit (30 min): Celery sends SoftTimeLimitExceeded, task completes gracefully
        - Hard time limit (1 hour): Celery terminates task forcefully
    """
    # Lazy imports to avoid circular dependencies
    from qm_app.services.github_service.github_activity_summary_service import (
        GitHubActivitySummaryService
    )
    from qm_app.services.github_service.models.activity_summary_models import (
        GitHubSummaryProgressUpdate
    )
    from qm_app.services.github_service.models.llm_summarization_models import (
        SummarizationProgress
    )

    def progress_callback(progress: SummarizationProgress) -> None:
        """
        Callback to update Celery task state with progress.

        Uses GitHubSummaryProgressUpdate.from_summarization_progress() for
        encapsulated state mapping logic.
        Only updates state if task has a valid request ID (i.e., running in Celery context).
        """
        # Guard: Skip state update if no valid task ID (e.g., direct call or testing)
        if not self.request.id:
            logger.debug(
                "Skipping state update (no task_id): progress update received"
            )
            return

        update = GitHubSummaryProgressUpdate.from_summarization_progress(progress)

        # Use encapsulated to_celery_state() for state mapping
        state = update.to_celery_state()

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
        request = _parse_github_request(request_dict)

        # Update state to STARTED
        update_started = GitHubSummaryProgressUpdate.started(
            total_users=len(request.user_list) if request.user_list else 0
        )
        self.update_state(state='STARTED', meta=update_started.to_dict())

        # Initialize service
        service = GitHubActivitySummaryService()

        # Execute with progress callback
        response = service.summarize_activity(
            request=request,
            progress_callback=progress_callback
        )

        # Convert response to dict
        result_dict = response.to_dict()

        # Handle large result storage
        try:
            from qm_app.services.storage.result_storage_service import (
                get_github_result_storage
            )

            storage = get_github_result_storage()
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

    except SoftTimeLimitExceeded:
        logger.warning(f"Task {self.request.id}: Soft time limit exceeded")
        update = GitHubSummaryProgressUpdate.timeout(timed_out_users=[])
        self.update_state(state='TIMEOUT', meta=update.to_dict())
        raise

    except Exception as e:
        logger.error(f"Task failed: {e}", exc_info=True)
        # Update state to failed
        self.update_state(
            state='FAILURE',
            meta=GitHubSummaryProgressUpdate.failed(str(e)).to_dict()
        )
        raise


def _parse_github_request(request_dict: dict) -> 'GitHubActivitySummaryRequest':
    """
    Parse request dictionary to GitHubActivitySummaryRequest.

    Handles datetime string parsing and default values.

    Args:
        request_dict: Dictionary with request parameters

    Returns:
        GitHubActivitySummaryRequest instance
    """
    from qm_app.services.github_service.models.activity_summary_models import (
        GitHubActivitySummaryRequest
    )

    start_time = None
    end_time = None

    # Parse datetime strings if provided
    if request_dict.get('start_time'):
        start_time = datetime.fromisoformat(request_dict['start_time'])
    if request_dict.get('end_time'):
        end_time = datetime.fromisoformat(request_dict['end_time'])

    return GitHubActivitySummaryRequest(
        start_time=start_time,
        end_time=end_time,
        user_list=request_dict.get('user_list'),
        repos=request_dict.get('repos'),
        timezone=request_dict.get('timezone', 'UTC')
    )
