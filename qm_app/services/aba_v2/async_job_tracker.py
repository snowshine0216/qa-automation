"""
Async Job Tracking System

This module provides decorators and context managers for tracking async job statistics
in ABA service operations. It automatically creates, updates, and finalizes job records
in the database without requiring manual implementation in each function.

Usage Examples:

1. Using the decorator:
   @track_async_job("inc_sync_builds")
   def my_sync_function(async_mode=False):
       # Your function logic here
       return results

2. Using the context manager:
   async with AsyncJobTracker("inc_sync_builds", async_mode=True) as tracker:
       # Your processing logic here
       tracker.increment_created(10)
       tracker.increment_updated(5)
       tracker.add_error("Some error occurred")

3. Using both together for complex scenarios:
   @track_async_job("complex_sync")
   def complex_function(async_mode=False):
       # Additional manual tracking within the function
       with get_current_job_tracker() as tracker:
           tracker.increment_created(batch_size)
"""

import functools
import inspect
import sys
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from contextvars import ContextVar
from qm_app.utils.logger import app_logger as logger
from qm_app.models.job_status_models import AsyncJob as AsyncJobType  # Type hint only

# Add project root to path for Django imports
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Lazy Django initialization


def _ensure_django_setup():
    """Ensure Django is set up, but only when needed."""
    import django
    from django.conf import settings

    if not settings.configured:
        import os
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        django.setup()

# Lazy imports to avoid Django initialization at module import time


def _get_async_job_model():
    """Lazy import of AsyncJob model."""
    _ensure_django_setup()
    from qm_app.models.job_status_models import AsyncJob
    return AsyncJob


def _get_sync_to_async():
    """Lazy import of sync_to_async."""
    _ensure_django_setup()
    from asgiref.sync import sync_to_async
    return sync_to_async


# Context variable to store the current job tracker
_current_job_tracker: ContextVar[Optional['AsyncJobTracker']] = ContextVar(
    'current_job_tracker',
    default=None
)


class AsyncJobTracker:
    """
    Context manager for tracking async job statistics and status.

    Handles automatic job creation, updates, and finalization.
    Can be used standalone or via the decorator.
    """

    def __init__(
        self,
        job_name: str,
        async_mode: bool = False,
        auto_start: bool = True,
        batch_size: int = 100,
        total_count: int = 0
    ):
        """
        Initialize the async job tracker.

        Args:
            job_name: Name prefix for the job (e.g., "inc_sync_builds")
            async_mode: Whether to create and track the job
            auto_start: Whether to automatically mark job as started
            batch_size: Batch size for progress tracking
            total_count: Total number of items to process (optional, can be set later)
        """
        self.job_name = job_name
        self.async_mode = async_mode
        self.auto_start = auto_start
        self.batch_size = batch_size

        # Job tracking state
        self.job: Optional['AsyncJobType'] = None
        self.total_cnt = total_count
        self.created_count = 0
        self.updated_count = 0
        self.error_count = 0
        self.errors: List[str] = []
        self.failed_items: List[str] = []
        self.is_started = False
        self.is_finished = False

        # Thread safety
        self._lock = threading.Lock()

    def __enter__(self):
        """Synchronous context manager entry."""
        if self.async_mode:
            # Create job synchronously
            self._create_job()
            if self.auto_start:
                self._start_job()

        # Set as current tracker
        _current_job_tracker.set(self)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Synchronous context manager exit."""
        if self.async_mode and self.job:
            # Handle any exception that occurred
            if exc_type is not None:
                self.add_error(f"{exc_type.__name__}: {exc_val}")
                self._mark_job_failed()
            elif self.error_count > 0:
                # Mark as failed if errors were added during execution
                self._mark_job_failed()
            else:
                self._mark_job_success()

        # Clear current tracker
        _current_job_tracker.set(None)
        return False  # Don't suppress exceptions

    async def __aenter__(self):
        """Asynchronous context manager entry."""
        if self.async_mode:
            await self._create_job_async()
            if self.auto_start:
                await self._start_job_async()

        # Set as current tracker
        _current_job_tracker.set(self)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Asynchronous context manager exit."""
        if self.async_mode and self.job:
            # Handle any exception that occurred
            if exc_type is not None:
                import asyncio

                # Special handling for CancelledError - don't mark as complete failure
                # if some processing was done successfully
                if exc_type == asyncio.CancelledError:
                    error_msg = f"CancelledError: {exc_val}"
                    self.add_error(error_msg)

                    # If we have some successful results, mark as partial success
                    if self.created_count > 0 or self.updated_count > 0:
                        logger.warning(f"Job {self.job.job_id} was cancelled but had partial success: created={self.created_count}, updated={self.updated_count}")
                        await self._mark_job_success_async()  # Mark as success with errors
                    else:
                        await self._mark_job_failed_async()
                else:
                    # Handle other exceptions normally
                    self.add_error(f"{exc_type.__name__}: {exc_val}")
                    await self._mark_job_failed_async()
            elif self.error_count > 0:
                # Mark as failed if errors were added during execution
                await self._mark_job_failed_async()
            else:
                await self._mark_job_success_async()

        # Clear current tracker
        _current_job_tracker.set(None)
        return False  # Don't suppress exceptions

    def _generate_job_id(self) -> str:
        """Generate a unique job ID."""
        from django.db.models import Max

        # Get the next incremental ID for this job name
        AsyncJob = _get_async_job_model()
        last_job = AsyncJob.objects.filter(
            job_id__startswith=f"{self.job_name}_"
        ).aggregate(Max('id'))

        next_id = (last_job['id__max'] or 0) + 1
        return f"{self.job_name}_{next_id}"

    def _create_job(self) -> None:
        """Create the async job record synchronously."""
        try:
            AsyncJob = _get_async_job_model()
            job_id = self._generate_job_id()
            self.job = AsyncJob.objects.create(job_id=job_id)
            logger.info(f"Created async job: {job_id}")
        except Exception as e:
            logger.error(f"Failed to create async job: {e}")
            raise

    async def _create_job_async(self) -> None:
        """Create the async job record asynchronously."""
        sync_to_async = _get_sync_to_async()
        await sync_to_async(self._create_job)()

    def _start_job(self) -> None:
        """Mark job as started synchronously."""
        if self.job and not self.is_started:
            self.job.mark_started(auto_increment=False)
            self.is_started = True
            logger.info(f"Started async job: {self.job.job_id}")

    async def _start_job_async(self) -> None:
        """Mark job as started asynchronously."""
        sync_to_async = _get_sync_to_async()
        await sync_to_async(self._start_job)()

    def _update_job_stats(self) -> None:
        """Update job statistics synchronously."""
        if not self.job:
            return

        try:
            # Refresh from database to get latest values
            self.job.refresh_from_db()

            # Use the higher of tracker values or database values to preserve any updates
            # that may have happened via update_async_job_stats during execution
            self.job.created_cnt = max(self.job.created_cnt or 0, self.created_count)
            self.job.updated_cnt = max(self.job.updated_cnt or 0, self.updated_count)
            self.job.failed_cnt = max(self.job.failed_cnt or 0, self.error_count)

            # Update total_cnt only if it's not already set (since it's a fixed value)
            if self.total_cnt > 0 and (self.job.total_cnt or 0) == 0:
                self.job.total_cnt = self.total_cnt

            # Update error information if there are errors from tracker
            if self.errors:
                # Get current errors from database (should be a list)
                current_errors = self.job.error or []
                if not isinstance(current_errors, list):
                    current_errors = []

                # Get current error strings already in database to avoid duplicates
                existing_error_set = set(current_errors)

                # Add only new errors from tracker (avoid duplicates)
                new_errors = []
                for error in self.errors[-10:]:  # Keep last 10 errors from tracker
                    if error not in existing_error_set:
                        new_errors.append(error)
                        existing_error_set.add(error)

                if new_errors:
                    current_errors.extend(new_errors)
                    # Limit total errors to prevent field size issues
                    self.job.error = current_errors[-20:]  # Keep last 20 errors total

            # Update failed items if there are any from tracker
            if self.failed_items:
                # Get current failed items from database (should be a list)
                current_failed = self.job.failed_items or []
                if not isinstance(current_failed, list):
                    current_failed = []

                # Get current failed items already in database to avoid duplicates
                existing_failed_set = set(current_failed)

                # Add only new failed items from tracker (avoid duplicates)
                new_failed = []
                for item in self.failed_items:
                    if item not in existing_failed_set:
                        new_failed.append(item)
                        existing_failed_set.add(item)

                if new_failed:
                    current_failed.extend(new_failed)
                    self.job.failed_items = current_failed

            self.job.save()

        except Exception as e:
            logger.error(f"Failed to update job stats for {self.job.job_id}: {e}")

    async def _update_job_stats_async(self) -> None:
        """Update job statistics asynchronously."""
        sync_to_async = _get_sync_to_async()
        await sync_to_async(self._update_job_stats)()

    def _mark_job_success(self) -> None:
        """Mark job as successful synchronously."""
        if self.job and not self.is_finished:
            self._update_job_stats()
            self.job.mark_success(auto_increment=False)
            self.is_finished = True
            logger.info(
                f"Completed async job {self.job.job_id}: "
                f"created={self.created_count}, updated={self.updated_count}, "
                f"errors={self.error_count}"
            )

    async def _mark_job_success_async(self) -> None:
        """Mark job as successful asynchronously."""
        sync_to_async = _get_sync_to_async()
        await sync_to_async(self._mark_job_success)()

    def _mark_job_failed(self) -> None:
        """Mark job as failed synchronously."""
        if self.job and not self.is_finished:
            self._update_job_stats()

            # Only set error message if job doesn't already have errors (preserve original errors)
            error_msg = None
            existing_errors = self.job.error or []
            if len(existing_errors) == 0:  # Only if no existing error messages
                # Determine appropriate error message
                if self.errors:
                    if len(self.errors) == 1:
                        error_msg = self.errors[0]
                    else:
                        # Multiple errors - provide summary
                        error_msg = f"Multiple errors occurred ({len(self.errors)} total). Last: {self.errors[-1]}"
                else:
                    error_msg = "Job completed with errors"

            self.job.mark_failure(error_msg, auto_increment=False)
            self.is_finished = True

            # Log with current error message (either existing or new)
            if error_msg:
                final_error_msg = error_msg
            elif existing_errors:
                # Use the last error from the existing errors list
                final_error_msg = existing_errors[-1] if existing_errors else "Unknown error"
            else:
                final_error_msg = "Unknown error"

            logger.error(
                f"Failed async job {self.job.job_id}: "
                f"created={self.created_count}, updated={self.updated_count}, "
                f"errors={self.error_count}, error_msg={final_error_msg}"
            )

    async def _mark_job_failed_async(self) -> None:
        """Mark job as failed asynchronously."""
        sync_to_async = _get_sync_to_async()
        await sync_to_async(self._mark_job_failed)()

    # Public interface methods for updating statistics

    def increment_created(self, count: int = 1) -> None:
        """Increment the created count."""
        with self._lock:
            self.created_count += count

    def increment_updated(self, count: int = 1) -> None:
        """Increment the updated count."""
        with self._lock:
            self.updated_count += count

    def increment_errors(self, count: int = 1) -> None:
        """Increment the error count."""
        with self._lock:
            self.error_count += count

    def add_error(self, error_message: str) -> None:
        """Add an error message and increment error count."""
        with self._lock:
            # data format should remove ms
            self.errors.append(f"{datetime.now().isoformat(timespec='seconds')}: {error_message}")
            self.error_count += 1

    def set_total_count(self, total: int) -> None:
        """Set the total count for the job (should be called once at the beginning)."""
        with self._lock:
            self.total_cnt = total

        # Also update the database if job exists
        if self.job and (self.job.total_cnt or 0) == 0:
            self.job.total_cnt = total
            self.job.save()

    def update_progress(self, created: int = 0, updated: int = 0, errors: int = 0) -> None:
        """Update multiple statistics at once."""
        with self._lock:
            self.created_count += created
            self.updated_count += updated
            self.error_count += errors

    async def update_progress_async(self, created: int = 0, updated: int = 0, errors: int = 0) -> None:
        """Update statistics and sync to database asynchronously."""
        self.update_progress(created, updated, errors)
        if self.job:
            await self._update_job_stats_async()

    def get_stats(self) -> Dict[str, Any]:
        """Get current statistics."""
        return {
            'job_id': self.job.job_id if self.job else None,
            'total_count': self.total_cnt,
            'created_count': self.created_count,
            'updated_count': self.updated_count,
            'error_count': self.error_count,
            'status': self.job.status if self.job else 'NOT_TRACKED',
            'errors': self.errors[-5:] if self.errors else []  # Last 5 errors
        }


def get_current_job_tracker() -> Optional[AsyncJobTracker]:
    """Get the current job tracker from context."""
    return _current_job_tracker.get()


def track_async_job(
    job_name: str,
    async_param: str = "async_mode",
    auto_start: bool = True,
    batch_size: int = 100,
    total_count: int = 0
):
    """
    Decorator for automatically tracking async job statistics.

    Args:
        job_name: Name prefix for the job
        async_param: Parameter name that controls async mode (default: "async_mode")
        auto_start: Whether to automatically start the job
        batch_size: Batch size for progress tracking
        total_count: Total number of items to process (optional)

    Usage:
        @track_async_job("inc_sync_builds", total_count=1000)
        def my_function(async_mode=False, other_param="value"):
            # Function implementation
            return results
    """

    def decorator(func: Callable) -> Callable:
        # Determine if function is async
        is_async_func = inspect.iscoroutinefunction(func)

        # Get function signature to handle both positional and keyword arguments
        sig = inspect.signature(func)
        param_names = list(sig.parameters.keys())

        def extract_async_mode(args, kwargs):
            # First try to get from kwargs
            if async_param in kwargs:
                return kwargs.get(async_param, False)

            # If not in kwargs, check if it's in positional args
            if async_param in param_names:
                param_index = param_names.index(async_param)
                if param_index < len(args):
                    return args[param_index]

            # Default value
            return True

        if is_async_func:
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                # Extract async_mode parameter
                async_mode = extract_async_mode(args, kwargs)

                # Use async context manager
                async with AsyncJobTracker(
                    job_name=job_name,
                    async_mode=async_mode,
                    auto_start=auto_start,
                    batch_size=batch_size,
                    total_count=total_count
                ) as tracker:
                    try:
                        result = await func(*args, **kwargs)

                        # the update function should be already called in the function
                        # so we don't need to update the tracker here

                        # # If result contains statistics, update tracker
                        # if isinstance(result, dict) and async_mode:
                        #     _update_tracker_from_result(tracker, result)
                        # elif isinstance(result, (list, tuple)) and async_mode:
                        #     # Assume list/tuple represents success count
                        #     tracker.increment_created(len(result))
                        # elif isinstance(result, int) and async_mode:
                        #     # Assume int represents success count
                        #     tracker.increment_created(result)

                        return result

                    except Exception as e:
                        tracker.add_error(str(e))
                        raise

            return async_wrapper

        else:
            @functools.wraps(func)
            def sync_wrapper(*args, **kwargs):
                # Extract async_mode parameter
                async_mode = extract_async_mode(args, kwargs)

                # Use sync context manager
                with AsyncJobTracker(
                    job_name=job_name,
                    async_mode=async_mode,
                    auto_start=auto_start,
                    batch_size=batch_size,
                    total_count=total_count
                ) as tracker:
                    try:
                        result = func(*args, **kwargs)

                        # # If result contains statistics, update tracker
                        # if isinstance(result, dict) and async_mode:
                        #     _update_tracker_from_result(tracker, result)
                        # elif isinstance(result, (list, tuple)) and async_mode:
                        #     # Assume list/tuple represents success count
                        #     tracker.increment_created(len(result))
                        # elif isinstance(result, int) and async_mode:
                        #     # Assume int represents success count
                        #     tracker.increment_created(result)

                        return result

                    except Exception as e:
                        tracker.add_error(str(e))
                        raise

            return sync_wrapper

    return decorator


def _update_tracker_from_result(tracker, result: dict) -> None:
    """Update tracker statistics from function result."""
    if 'created_count' in result:
        tracker.increment_created(result['created_count'])
    if 'updated_count' in result:
        tracker.increment_updated(result['updated_count'])
    if 'error_count' in result:
        tracker.increment_errors(result['error_count'])
    if 'errors' in result and isinstance(result['errors'], list):
        for error in result['errors']:
            tracker.add_error(str(error))


# Utility functions for batch processing

def track_batch_progress(batch_results: List[Any], tracker: Optional[AsyncJobTracker] = None) -> None:
    """
    Track progress for a batch of results.

    Args:
        batch_results: List of results from batch processing
        tracker: Optional specific tracker, uses current context if None
    """
    if not tracker:
        tracker = get_current_job_tracker()

    if not tracker:
        return

    # Count successful vs failed results
    success_count = 0
    error_count = 0

    for result in batch_results:
        if result is None or (isinstance(result, dict) and result.get('error')):
            error_count += 1
        else:
            success_count += 1

    tracker.update_progress(created=success_count, errors=error_count)


@contextmanager
def batch_progress_tracker(expected_batch_size: int, tracker: Optional[AsyncJobTracker] = None):
    """
    Context manager for tracking batch progress with automatic updates.

    Usage:
        with batch_progress_tracker(100) as batch_tracker:
            # Process batch
            batch_tracker.success()  # Mark one success
            batch_tracker.error("Error message")  # Mark one error
    """
    if not tracker:
        tracker = get_current_job_tracker()

    class BatchTracker:
        def __init__(self):
            self.successes = 0
            self.errors = 0
            self.error_messages = []

        def success(self, count: int = 1):
            self.successes += count

        def error(self, message: str = ""):
            self.errors += 1
            if message:
                self.error_messages.append(message)

    batch_tracker = BatchTracker()

    try:
        yield batch_tracker
    finally:
        if tracker:
            tracker.update_progress(
                created=batch_tracker.successes,
                errors=batch_tracker.errors
            )
            for error_msg in batch_tracker.error_messages:
                tracker.add_error(error_msg)


def update_async_job_stats(job_tracker: AsyncJobTracker, created: int = 0, updated: int = 0, failed: int = 0, total: int = 0, error_message: List[str] = None, failed_items: List[str] = None):
    """Update async job statistics using the passed tracker.

    Args:
        job_tracker: AsyncJobTracker instance to update
        created: Number of records created
        updated: Number of records updated
        failed: Number of records failed
        total: Total number of records to process (fixed value, set only once)
        error_message: Optional error message to add
        failed_items: Optional failed items to add
    """
    if not job_tracker or not job_tracker.job:
        return

    try:

        job = job_tracker.job

        # Update database statistics
        if created > 0:
            job.created_cnt = (job.created_cnt or 0) + created
        if updated > 0:
            job.updated_cnt = (job.updated_cnt or 0) + updated
        if failed > 0:
            job.failed_cnt = (job.failed_cnt or 0) + failed

        # Update total_cnt only if it's not already set (since it's a fixed value)
        if total > 0 and (job.total_cnt or 0) == 0:
            job.total_cnt = total
            # Also update tracker's internal total
            job_tracker.total_cnt = total

        # Add error messages and failed items to tracker if provided
        if error_message:
            with job_tracker._lock:
                if isinstance(error_message, str):
                    job_tracker.errors.append(error_message)
                elif isinstance(error_message, list):
                    job_tracker.errors.extend(error_message)

            # Save error messages to database (with deduplication)
            if isinstance(error_message, str):
                new_errors = [error_message]
            elif isinstance(error_message, list):
                new_errors = error_message
            else:
                new_errors = [str(error_message)]

            # Merge with existing errors in database, avoiding duplicates
            current_errors = job.error or []
            if not isinstance(current_errors, list):
                current_errors = []

            # Create a set of existing errors for fast lookup
            existing_error_set = set(current_errors)

            # Add only new errors (avoid duplicates)
            unique_new_errors = []
            for error in new_errors:
                if error not in existing_error_set:
                    unique_new_errors.append(error)
                    existing_error_set.add(error)

            if unique_new_errors:
                current_errors.extend(unique_new_errors)
                # Limit total errors to prevent field size issues
                job.error = current_errors[-20:]  # Keep last 20 errors total

        if failed_items:
            with job_tracker._lock:
                if isinstance(failed_items, str):
                    job_tracker.failed_items.append(failed_items)
                elif isinstance(failed_items, list):
                    job_tracker.failed_items.extend(failed_items)

            # Save failed items to database (with deduplication)
            if isinstance(failed_items, str):
                new_failed = [failed_items]
            elif isinstance(failed_items, list):
                new_failed = failed_items
            else:
                new_failed = [str(failed_items)]

            # Merge with existing failed items in database, avoiding duplicates
            current_failed = job.failed_items or []
            if not isinstance(current_failed, list):
                current_failed = []

            # Create a set of existing failed items for fast lookup
            existing_failed_set = set(current_failed)

            # Add only new failed items (avoid duplicates)
            unique_new_failed = []
            for item in new_failed:
                if item not in existing_failed_set:
                    unique_new_failed.append(item)
                    existing_failed_set.add(item)

            if unique_new_failed:
                current_failed.extend(unique_new_failed)
                job.failed_items = current_failed

        job.save()

        logger.debug(f"Updated job {job.job_id}: created +{created}, updated +{updated}, failed +{failed}")

        # Update tracker's internal counters to stay in sync
        job_tracker.update_progress(created=created, updated=updated, errors=failed)

        logger.debug(f"Updated tracker for job {job.job_id}: created +{created}, updated +{updated}, failed +{failed}")

    except Exception as e:
        logger.error(f"Error updating job {job_tracker.job.job_id if job_tracker.job else 'unknown'} statistics: {e}")


# Utility functions for job error handling

def handle_sync_error(tracker: Optional[AsyncJobTracker], error: Exception, context: str = "", re_raise: bool = False) -> None:
    """
    Standardized error handling for sync operations.

    Args:
        tracker: The async job tracker instance
        error: The exception that occurred
        context: Additional context about where the error occurred
        re_raise: Whether to re-raise the exception after logging
    """
    error_msg = f"{context}: {str(error)}" if context else str(error)

    if tracker:
        tracker.add_error(error_msg)

    logger.error(error_msg)

    if re_raise:
        raise


def should_job_fail_fast(error: Exception) -> bool:
    """
    Determine if a specific error should cause immediate job failure.

    Args:
        error: The exception to evaluate

    Returns:
        bool: True if job should fail immediately, False if it can continue
    """
    # Critical errors that should fail fast
    critical_error_types = (
        ConnectionError,
        TimeoutError,
        ImportError,
        SystemError
    )

    # Configuration or authentication errors
    config_errors = (
        "authentication",
        "permission denied",
        "access denied",
        "configuration",
        "settings"
    )

    error_str = str(error).lower()

    return (
        isinstance(error, critical_error_types) or
        any(config_error in error_str for config_error in config_errors)
    )
