"""
Celery tasks for ABA long-running operations.

Note: Uses async_to_sync from asgiref (Django's async utilities) instead of
manual event loop management. This is the recommended pattern per Django conventions.
"""

# Standard library
from typing import Optional

# Third-party
from celery import shared_task

# Local
from qm_app.services.aba_v2.task_manager import ABATaskManager
from qm_app.services.aba_v2.aba_migration.inc_sync import (
    incremental_sync_taba_exe_build,
    incremental_sync_test_result_item
)
from qm_app.services.aba_v2.ana_prepare.preparation_main import PreparationMain
from qm_app.services.aba_v2.aba_analyze.analyze_build import AnalyzeBuild
from qm_app.services.aba_v2.aba_analyze.prepare_report_data import PrepareReportData
from qm_app.utils.generate_test_summary_report import generate_test_summary_report
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def run_full_workflow_task(self, build_number: str, consolidate_status: int = 0):
    """
    Celery task for full ABA workflow execution.

    Uses async_to_sync from asgiref per Django conventions instead of
    manual event loop management (asyncio.new_event_loop is not recommended).

    Progress breakdown:
        Stage 1 (Sync Builds):      0-20%   (20% range)
        Stage 2 (Sync Tests):      20-40%   (20% range)
        Stage 3 (RAG Storage):     40-60%   (20% range) - TIME CONSUMING
        Stage 4 (Build Analysis):  60-85%   (25% range) - TIME CONSUMING
        Stage 5 (Report Gen):      85-100%  (15% range)

    Args:
        build_number: The build number string (e.g., '11.5.0100.0057')
        consolidate_status: Consolidation status flag
    """
    from asgiref.sync import async_to_sync

    task_id = self.request.id
    logger.info("Starting full workflow task", extra={
        'task_id': task_id,
        'build_number': build_number,
        'consolidate_status': consolidate_status
    })

    # Initialize task tracking if not already created
    # (The view may have already created it to prevent 404 on first poll)
    if not ABATaskManager.get_status(task_id):
        ABATaskManager.create_task(task_id, 'full_workflow')

    try:
        # ============================================================
        # Stage 1: Sync Builds (0-20%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 0, f"Starting build sync for build {build_number}...",
            'sync_builds', 1, 5
        )
        ABATaskManager.log_message(task_id, "Fetching build metadata from Jenkins...")

        synced_builds, tracker = incremental_sync_taba_exe_build(
            start_build_number=build_number,
            end_build_number=build_number
        )

        ABATaskManager.log_message(task_id, f"Build sync complete: {len(synced_builds)} builds synced")
        ABATaskManager.update_progress(
            task_id, 20, f"Build sync complete: {len(synced_builds)} builds",
            'sync_builds', 1, 5
        )

        # ============================================================
        # Stage 2: Sync Tests (20-40%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 20, f"Syncing test results for build {build_number}...",
            'sync_tests', 2, 5
        )
        ABATaskManager.log_message(task_id, "Fetching test result items from database...")

        tracker = incremental_sync_test_result_item(
            build_number_list=[build_number]
        )

        stats = tracker.get_stats()
        test_count = stats.get('created_count', 0) + stats.get('updated_count', 0)
        ABATaskManager.log_message(task_id, f"Test sync complete: {test_count} test items")
        ABATaskManager.update_progress(
            task_id, 40, "Test sync complete",
            'sync_tests', 2, 5
        )

        # ============================================================
        # Stage 3: RAG Storage / Analysis Preparation (40-60%)
        # This is TIME CONSUMING - use detailed progress callbacks
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 40, "Preparing analysis data and storing RAG embeddings...",
            'prepare_analysis', 3, 5
        )

        # Create progress callback for granular updates
        rag_callback = ABATaskManager.create_progress_callback(
            task_id,
            base_progress=40,      # Stage starts at 40%
            progress_range=20,     # Stage covers 20% (40-60%)
            stage='prepare_analysis'
        )

        preparation = PreparationMain(batch_size=5)
        async_to_sync(preparation.prepare_analysis_data)(
            build_number=build_number,
            consolidate_status=consolidate_status,
            progress_callback=rag_callback  # Pass callback for detailed progress
        )

        ABATaskManager.log_message(task_id, "RAG storage and analysis preparation complete")
        ABATaskManager.update_progress(
            task_id, 60, "Analysis preparation complete",
            'prepare_analysis', 3, 5
        )

        # ============================================================
        # Stage 4: Build Analysis / LLM Summarization (60-85%)
        # This is TIME CONSUMING - use detailed progress callbacks
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 60, f"Analyzing build {build_number} with LLM...",
            'analyze_build', 4, 5
        )

        # Create progress callback for analysis stage
        analysis_callback = ABATaskManager.create_progress_callback(
            task_id,
            base_progress=60,      # Stage starts at 60%
            progress_range=25,     # Stage covers 25% (60-85%)
            stage='analyze_build'
        )

        analyzer = AnalyzeBuild(
            build_number=build_number,
            consolidate_status=consolidate_status
        )
        async_to_sync(analyzer.summarize)(
            progress_callback=analysis_callback  # Pass callback for detailed progress
        )

        ABATaskManager.log_message(task_id, "Build analysis and LLM summarization complete")
        ABATaskManager.update_progress(
            task_id, 85, "Build analysis complete",
            'analyze_build', 4, 5
        )

        # ============================================================
        # Stage 5: Report Generation (85-100%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 85, "Generating final report...",
            'generate_report', 5, 5
        )
        ABATaskManager.log_message(task_id, "Preparing report data...")

        report_preparer = PrepareReportData(
            build_number=build_number,
            consolidate_status=consolidate_status
        )
        build_summary, report_data = async_to_sync(report_preparer.prepare)()

        ABATaskManager.log_message(task_id, "Generating HTML/PDF reports...")
        report_paths = generate_test_summary_report(
            build_summary=build_summary,
            report_data=report_data,
            consolidate_status=consolidate_status
        )

        # Complete
        result = {
            'build_number': build_number,
            'report_paths': report_paths,
            'report_count': len(report_paths) if isinstance(report_paths, list) else 1
        }
        ABATaskManager.complete_task(task_id, result)

        logger.info("Full workflow completed", extra={
            'task_id': task_id,
            'build_number': build_number,
            'report_count': result['report_count']
        })

        return result

    except Exception as e:
        logger.error("Full workflow failed", extra={
            'task_id': task_id,
            'build_number': build_number,
            'error': str(e)
        }, exc_info=True)
        ABATaskManager.fail_task(task_id, str(e))
        raise  # Re-raise for Celery retry mechanism


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def run_store_rag_data_task(self, build_number: Optional[str] = None, save_value: int = 0):
    """
    Celery task for storing RAG data (logs to ChromaDB).

    This is a TIME CONSUMING operation - stores test logs to ChromaDB for RAG retrieval.

    Progress breakdown:
        Stage 1 (Initialize):        0-5%    (5% range)
        Stage 2 (Process Batches):   5-95%   (90% range) - TIME CONSUMING
        Stage 3 (Finalize):          95-100% (5% range)

    Args:
        build_number: Optional build number to filter (e.g., '11.5.0100.0057')
        save_value: Save value filter (default: 0 for unprocessed)
    """
    from asgiref.sync import async_to_sync

    task_id = self.request.id
    logger.info("Starting store RAG data task", extra={
        'task_id': task_id,
        'build_number': build_number,
        'save_value': save_value
    })

    # Initialize task tracking
    if not ABATaskManager.get_status(task_id):
        ABATaskManager.create_task(task_id, 'store_rag_data')

    try:
        # ============================================================
        # Stage 1: Initialize (0-5%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 0, f"Initializing RAG data storage...",
            'initialize', 1, 3
        )
        build_info = f"for build {build_number}" if build_number else "for all pending builds"
        ABATaskManager.log_message(task_id, f"Starting RAG storage {build_info}")

        # Create progress callback for granular updates
        rag_callback = ABATaskManager.create_progress_callback(
            task_id,
            base_progress=5,       # Stage starts at 5%
            progress_range=90,     # Stage covers 90% (5-95%)
            stage='process_batches'
        )

        ABATaskManager.update_progress(
            task_id, 5, "Processing test logs and storing to ChromaDB...",
            'process_batches', 2, 3
        )

        # ============================================================
        # Stage 2: Process Batches (5-95%) - TIME CONSUMING
        # ============================================================
        preparation = PreparationMain(batch_size=2)
        tracker = async_to_sync(preparation.store_rag_data)(
            build_number=build_number,
            save_value=save_value,
            exclude=True
        )

        # Get stats from tracker
        stats = tracker.get_stats() if tracker else {}
        created_count = stats.get('created_count', 0)
        updated_count = stats.get('updated_count', 0)
        error_count = stats.get('error_count', 0)
        total_processed = created_count + updated_count

        ABATaskManager.log_message(
            task_id,
            f"RAG storage complete: {total_processed} items processed, {error_count} errors"
        )

        # ============================================================
        # Stage 3: Finalize (95-100%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 95, "Finalizing RAG storage...",
            'finalize', 3, 3
        )

        # Complete
        result = {
            'build_number': build_number,
            'created_count': created_count,
            'updated_count': updated_count,
            'error_count': error_count,
            'total_processed': total_processed
        }
        ABATaskManager.complete_task(task_id, result)

        logger.info("Store RAG data task completed", extra={
            'task_id': task_id,
            'build_number': build_number,
            'total_processed': total_processed
        })

        return result

    except Exception as e:
        logger.error("Store RAG data task failed", extra={
            'task_id': task_id,
            'build_number': build_number,
            'error': str(e)
        }, exc_info=True)
        ABATaskManager.fail_task(task_id, str(e))
        raise  # Re-raise for Celery retry mechanism


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def run_analyze_results_task(self, build_number: str, consolidate_status: Optional[int] = None, debug: bool = False):
    """
    Celery task for analyzing test results (prepare analysis data).

    This is a TIME CONSUMING operation - analyzes test results and prepares data for reporting.

    Progress breakdown:
        Stage 1 (Initialize):           0-5%    (5% range)
        Stage 2 (Analyze Not-Run):      5-50%   (45% range) - TIME CONSUMING
        Stage 3 (Analyze Log Data):     50-95%  (45% range) - TIME CONSUMING
        Stage 4 (Finalize):             95-100% (5% range)

    Args:
        build_number: The build number string (e.g., '11.5.0100.0057')
        consolidate_status: Consolidation status flag (optional)
        debug: Enable debug mode
    """
    from asgiref.sync import async_to_sync

    task_id = self.request.id
    logger.info("Starting analyze results task", extra={
        'task_id': task_id,
        'build_number': build_number,
        'consolidate_status': consolidate_status,
        'debug': debug
    })

    # Initialize task tracking
    if not ABATaskManager.get_status(task_id):
        ABATaskManager.create_task(task_id, 'analyze_results')

    try:
        # ============================================================
        # Stage 1: Initialize (0-5%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 0, f"Initializing analysis for build {build_number}...",
            'initialize', 1, 4
        )
        ABATaskManager.log_message(task_id, f"Starting analysis preparation for build {build_number}")
        if consolidate_status is not None:
            ABATaskManager.log_message(task_id, f"Consolidate status: {consolidate_status}")

        # Create progress callback for granular updates
        analysis_callback = ABATaskManager.create_progress_callback(
            task_id,
            base_progress=5,       # Stage starts at 5%
            progress_range=90,     # Stage covers 90% (5-95%)
            stage='analyze_data'
        )

        ABATaskManager.update_progress(
            task_id, 5, "Preparing analysis data...",
            'analyze_data', 2, 4
        )

        # ============================================================
        # Stage 2 & 3: Analyze Data (5-95%) - TIME CONSUMING
        # ============================================================
        preparation = PreparationMain(batch_size=5, debug=debug)
        tracker = async_to_sync(preparation.prepare_analysis_data)(
            build_number=build_number,
            consolidate_status=consolidate_status,
            progress_callback=analysis_callback
        )

        # Get stats from tracker
        stats = tracker.get_stats() if tracker else {}
        created_count = stats.get('created_count', 0)
        updated_count = stats.get('updated_count', 0)
        error_count = stats.get('error_count', 0)
        total_processed = created_count + updated_count

        ABATaskManager.log_message(
            task_id,
            f"Analysis complete: {total_processed} items processed, {error_count} errors"
        )

        # ============================================================
        # Stage 4: Finalize (95-100%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 95, "Finalizing analysis...",
            'finalize', 4, 4
        )

        # Complete
        result = {
            'build_number': build_number,
            'consolidate_status': consolidate_status,
            'created_count': created_count,
            'updated_count': updated_count,
            'error_count': error_count,
            'total_processed': total_processed
        }
        ABATaskManager.complete_task(task_id, result)

        logger.info("Analyze results task completed", extra={
            'task_id': task_id,
            'build_number': build_number,
            'total_processed': total_processed
        })

        return result

    except Exception as e:
        logger.error("Analyze results task failed", extra={
            'task_id': task_id,
            'build_number': build_number,
            'error': str(e)
        }, exc_info=True)
        ABATaskManager.fail_task(task_id, str(e))
        raise  # Re-raise for Celery retry mechanism
