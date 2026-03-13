"""
Celery tasks for RCA categorization workflows.

This module provides async task wrappers for the RCA categorization pipeline,
enabling Django API integration with background job processing.
"""

from celery import shared_task
from typing import Optional

from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


@shared_task(bind=True, max_retries=3)
def run_rca_categorization_pipeline_task(
    self,
    resolved_start: Optional[str] = None,
    resolved_end: Optional[str] = None
) -> str:
    """
    Celery task wrapper for RCA categorization pipeline.

    Uses Django's async_to_sync utility to run the async workflow
    without manual event loop management (following Django best practices).

    Args:
        resolved_start: Override start date (YYYY-MM-DD)
        resolved_end: Override end date (YYYY-MM-DD)

    Returns:
        String path to generated report

    Raises:
        Retries task on failure (max 3 retries with 60s countdown)

    Example:
        task = run_rca_categorization_pipeline_task.delay(
            resolved_start="2025-12-01",
            resolved_end="2025-12-07"
        )
        result = task.get()  # Wait for completion
    """
    try:
        logger.info(
            "Starting RCA categorization task",
            extra={
                "task_id": self.request.id,
                "resolved_start": resolved_start,
                "resolved_end": resolved_end,
            }
        )

        # Import here to avoid circular dependencies
        from qm_app.services.qa_service.qa_assistant_agent.workflows.rca_categorization_workflow import (
            run_rca_categorization_pipeline
        )

        # Run async workflow using Django's async_to_sync utility
        # This avoids manual event loop management which is not recommended in Django
        from asgiref.sync import async_to_sync

        output_path = async_to_sync(run_rca_categorization_pipeline)(
            resolved_start,
            resolved_end
        )

        logger.info(
            "RCA categorization task complete",
            extra={
                "task_id": self.request.id,
                "output_path": str(output_path),
            }
        )

        return str(output_path)

    except Exception as exc:
        logger.error(
            "RCA categorization task failed",
            extra={
                "task_id": self.request.id,
                "error": str(exc),
                "retry_count": self.request.retries,
            },
            exc_info=True
        )
        # Retry on failure
        raise self.retry(exc=exc, countdown=60)  # Retry after 60 seconds


__all__ = [
    "run_rca_categorization_pipeline_task",
]
