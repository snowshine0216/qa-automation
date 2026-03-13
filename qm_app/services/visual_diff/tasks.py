"""
Celery tasks for Visual Diff Service

This module provides Celery task implementations for visual diff analysis
with granular progress tracking and two-phase save workflow.
"""

from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import Enum
from celery import shared_task
from qm_app.services.visual_diff.main import VisualDiffAnalyzer
from qm_app.services.visual_diff.data_model import JenkinsCredentials, FeatureChangeContext
from qm_app.services.cache_service.cache_utils import safe_cache_set
from qm_app.utils.logger import app_logger as logger
import asyncio


def _convert_dataclass_to_dict(obj):
    """
    Recursively convert dataclass objects to dictionaries for JSON serialization.

    This fixes the Celery serialization error:
    "Object of type GroupedStatistics is not JSON serializable"

    Args:
        obj: Object to convert (can be dataclass, list, dict, or primitive)

    Returns:
        JSON-serializable dict/list/primitive
    """
    if is_dataclass(obj) and not isinstance(obj, type):
        # Convert dataclass to dict recursively
        return {
            key: _convert_dataclass_to_dict(value)
            for key, value in asdict(obj).items()
        }
    elif isinstance(obj, dict):
        # Recursively convert dict values
        return {
            key: _convert_dataclass_to_dict(value)
            for key, value in obj.items()
        }
    elif isinstance(obj, list):
        # Recursively convert list items
        return [_convert_dataclass_to_dict(item) for item in obj]
    elif isinstance(obj, datetime):
        # Convert datetime to ISO string
        return obj.isoformat()
    elif isinstance(obj, Enum):
        # Convert enum to its value
        return obj.value
    elif isinstance(obj, set):
        # Convert set to list
        return list(obj)
    else:
        # Return primitive types as-is
        return obj


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    time_limit=3600,  # 1 hour hard limit (matches CELERY_TASK_SOFT_TIME_LIMIT)
    soft_time_limit=3300,  # 55 minutes soft limit
    queue='visual_diff'  # Route to dedicated visual_diff queue
)
def visual_diff_analysis_task(
    self,
    jenkins_url: str,
    username: str = None,
    api_token: str = None,
    max_jobs: int = None,
    cache_enabled: bool = True,
    vision_model: str = "qwen/qwen3-vl-8b-instruct",
    analysis_mode: str = 'standard',
    feature_context: dict = None
):
    """
    Celery task for visual diff analysis with granular progress tracking.

    This task executes a 4-step analysis workflow:
    1. Scrape Jenkins (0-10%)
    2. Convert Images (10-55% with granular progress)
    3. AI Analysis (55-80% with granular progress) - Two-Phase Save Phase 1
    4. Generate Report & Save (80-100%) - Two-Phase Save Phase 2

    Two-Phase Save Workflow:
    - Phase 1 (Step 3): Process all tests WITHOUT saving to DB
    - Phase 2 (Step 4): Save report summary first, then batch save test analyses

    Args:
        self: Celery task instance (bound)
        jenkins_url: Jenkins view/job URL
        username: Optional Jenkins username
        api_token: Optional Jenkins API token
        max_jobs: Max jobs to analyze
        cache_enabled: Enable database caching for analysis results
        vision_model: Vision model to use
        analysis_mode: Analysis mode ('standard', 'regression', 'feature_change')
        feature_context: Optional dict containing:
            - change_description: Expected changes description
            - reference_image_urls: List of reference image data URIs
            - minio_object_keys: List of MinIO object keys

    Returns:
        dict: Analysis results with structure:
            {
                'status': 'success',
                'summary_report': {...},  # Statistics and classification
                'group_analysis_results': [...],  # Detailed test results
                'report_id': int,  # Database report ID
                'saved_count': int  # Number of test analyses saved
            }

    Raises:
        Retries on failure up to 3 times with 60s delay
    """
    # CRITICAL: Clean up any existing metadata before starting
    # This prevents "Exception information must include the exception type" errors
    # when Celery tries to merge results with corrupted old metadata
    try:
        # Delete any existing result from backend to start fresh
        self.backend.forget(self.request.id)
        logger.debug(f"[{self.request.id}] Cleared any existing task metadata")
    except Exception as e:
        # Ignore errors during cleanup - task can still proceed
        logger.debug(f"[{self.request.id}] Could not clear existing metadata: {e}")

    try:
        # Initialize task state
        self.update_state(
            state='PROGRESS',
            meta={'progress': 0, 'message': 'Initializing analysis...'}
        )

        logger.info(f"[{self.request.id}] Starting visual diff analysis for {jenkins_url}")
        logger.info(f"[{self.request.id}] Analysis mode: {analysis_mode}")

        # Prepare credentials
        credentials = None
        if username and api_token:
            credentials = JenkinsCredentials(
                username=username,
                password=api_token
            )

        # Parse feature context if provided
        feature_ctx = None
        if feature_context:
            try:
                feature_ctx = FeatureChangeContext.from_dict(feature_context)
                logger.info(f"[{self.request.id}] Feature context loaded: {feature_ctx.change_description[:50]}...")
            except Exception as e:
                logger.warning(f"[{self.request.id}] Failed to parse feature_context: {e}")

        # Run async analysis with granular progress tracking
        async def run():
            # Note: VisualDiffAnalyzer uses async context manager
            async with VisualDiffAnalyzer(
                jenkins_url=jenkins_url,
                credentials=credentials,
                cache_enabled=cache_enabled,
                vision_model=vision_model,
                task_id=self.request.id,
                celery_task=self,  # Pass task for direct progress updates
                analysis_mode=analysis_mode,
                feature_context=feature_ctx
            ) as analyzer:
                # analyzer.analyze() handles:
                # - Step 1: Scrape Jenkins (10%)
                # - Step 2: Convert Images with progress callback (30-55%)
                # - Step 3: AI Analysis with progress callback (55-80%)
                # - Step 4: Generate Report & Two-Phase Save (80-100%)
                return await analyzer.analyze(max_jobs=max_jobs)

        result = asyncio.run(run())

        logger.info(f"[{self.request.id}] Visual diff analysis completed successfully")
        logger.info(f"[{self.request.id}] Report ID: {result.get('report_id')}, Saved: {result.get('saved_count')} tests")

        # Convert dataclass objects to dicts for JSON serialization
        # This fixes: "Object of type GroupedStatistics is not JSON serializable"
        serializable_result = _convert_dataclass_to_dict(result)

        # Cache result for quick retrieval (1 hour TTL)
        safe_cache_set(
            f'visual_diff_result:{self.request.id}',
            serializable_result,
            timeout=3600
        )

        return serializable_result

    except Exception as exc:
        # Log the error with full traceback
        error_msg = str(exc)
        logger.error(f"[{self.request.id}] Visual diff analysis failed: {error_msg}", exc_info=True)

        # DO NOT manually set FAILURE state - let Celery handle it
        # Manual FAILURE state update corrupts exception metadata format
        # which causes "Exception information must include the exception type" error

        # Retry on failure (max 3 retries, 60s delay)
        # Celery will automatically set proper FAILURE state if retries exhausted
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3)
def debug_analysis_task(
    self,
    baseline_image_url: str = None,
    actual_image_url: str = None,
    mismatch_image_url: str = None,
    feature_context: dict = None,
    test_name: str = "Debug Analysis",
    vision_model: str = "openai/gpt-5.1-codex-mini",
):
    """
    Celery task for debug mode analysis (Phase 1 - URL input only).

    Unlike the standard visual diff task, this task:
    - Does NOT require Jenkins URL
    - Accepts image URLs directly
    - Tracks detailed cost metrics

    Args:
        baseline_image_url: URL for baseline image
        actual_image_url: URL for actual image
        mismatch_image_url: URL for mismatch image
        feature_context: Optional feature context with references (already uploaded)
        test_name: Test case name
        vision_model: Vision model to use
    """
    import asyncio
    from qm_app.services.visual_diff.data_model import DebugAnalysisRequest, FeatureChangeContext
    from qm_app.services.visual_diff.debug_analyzer import DebugModeAnalyzer
    from qm_app.utils.logger import app_logger as logger

    task_id = self.request.id
    logger.info(f"Starting debug analysis task: {task_id}")

    try:
        # Update progress
        self.update_state(
            state='PROGRESS',
            meta={'progress': 5, 'message': 'Initializing debug analysis...'}
        )

        async def process_and_analyze():
            # Build FeatureChangeContext if provided
            fc = None
            if feature_context:
                fc = FeatureChangeContext.from_dict(feature_context)

            # Build DebugAnalysisRequest
            debug_request = DebugAnalysisRequest(
                baseline_image_url=baseline_image_url,
                actual_image_url=actual_image_url,
                mismatch_image_url=mismatch_image_url,
                feature_context=fc,
                test_name=test_name,
                vision_model=vision_model,
            )

            # Validate
            if not debug_request.is_valid():
                raise ValueError(debug_request.get_validation_error())

            # Run debug analyzer (vision_model is in debug_request)
            analyzer = DebugModeAnalyzer(
                debug_request=debug_request,
                celery_task=self,
                task_id=task_id,
            )

            return await analyzer.analyze()

        # Run async function
        result = asyncio.get_event_loop().run_until_complete(process_and_analyze())

        logger.info(f"Debug analysis completed: {task_id}")

        return {
            'status': 'success',
            'task_id': task_id,
            'report_id': result.get('report_id'),
            'debug_metrics': result.get('debug_metrics'),
        }

    except Exception as e:
        logger.error(f"Debug analysis task failed: {e}", exc_info=True)
        self.update_state(
            state='FAILURE',
            meta={'progress': 0, 'message': str(e)}
        )
        raise


@shared_task
def cleanup_debug_images_task(session_id: str, delay_hours: int = 24):
    """
    Cleanup debug images after a delay.

    Called after analysis completes to schedule cleanup of temporary images.
    """
    from qm_app.services.storage import get_debug_image_storage
    from qm_app.utils.logger import app_logger as logger

    try:
        storage = get_debug_image_storage()
        prefix = f"debug/{session_id}/"

        # List and delete objects with prefix
        deleted_count = storage.delete_objects_with_prefix(prefix)

        logger.info(f"Cleaned up {deleted_count} debug images for session {session_id}")

        return {'deleted_count': deleted_count}

    except Exception as e:
        logger.error(f"Failed to cleanup debug images: {e}")
        raise
