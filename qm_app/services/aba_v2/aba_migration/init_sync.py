import sys
import django
import os
from pathlib import Path
# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.aba_v2.aba_migration.helper import track_build_numbers
from qm_app.services.db_service.db_migration import perform_sync


# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.models.aba_models import ABATestResult, ABABuildResult
from qm_app.utils.logger import app_logger as logger
from qm_app.services.db_service.query_builder.mysql_query import get_query_builder, level_ids
# Import async job tracking system
from qm_app.services.aba_v2.async_job_tracker import track_async_job, get_current_job_tracker


# Specific sync implementations using the generic framework
# Updated to use the new MySQLQueryBuilder from qm_app.services.db_service.query_builder.mysql_query


@track_async_job("init_sync_test_items")
def initial_sync_test_result_item(async_mode=False):
    """Initial sync of TEST_RESULT_ITEM_2 from SQL Server to PostgreSQL using Django models"""
    logger.info("Starting initial sync of TEST_RESULT_ITEM_2")
    tracker = get_current_job_tracker()

    try:
        # Get query and params from new query builder
        query_builder = get_query_builder('init_sync_test_item')
        query = query_builder.query
        # params = level_ids  # Use the level_ids from the query templates

        success_count, _ = perform_sync(
            query=query,
            model=ABATestResult,
            id_field='test_result_id',
            # params=params,
            clear_existing=True,
            job_tracker=tracker
        )

        # Track successful sync
        if tracker:
            tracker.increment_created(success_count)
            logger.info(f"Tracked {success_count} successful initial test item syncs")

        return success_count > 0

    except Exception as e:
        if tracker:
            tracker.add_error(f"Initial test item sync error: {e}")
        raise


@track_async_job("init_sync_builds")
def initial_sync_taba_exe_build(async_mode=False):
    """Initial sync of TABA_EXE_BUILD from SQL Server to PostgreSQL using Django models"""
    logger.info("Starting initial sync of TABA_EXE_BUILD")
    tracker = get_current_job_tracker()

    try:
        # Get query and params from new query builder
        query_builder = get_query_builder('init_sync_build')
        query = query_builder.query
        params = level_ids  # Use the level_ids from the query templates

        success_count, _ = perform_sync(
            query=query,
            model=ABABuildResult,
            id_field=['build_number', 'branch_id', 'level_id', 'os'],
            params=params,
            clear_existing=True,
            tracking_field='build_number',
            additional_processing=track_build_numbers,
            job_tracker=tracker
        )

        # Track successful sync
        if tracker:
            tracker.increment_created(success_count)
            logger.info(f"Tracked {success_count} successful initial build syncs")

        return success_count > 0

    except Exception as e:
        if tracker:
            tracker.add_error(f"Initial build sync error: {e}")
        raise


@track_async_job("run_initial_sync")
def run_initial_sync(async_mode=False):
    """Run both initial sync operations"""
    logger.info("Starting complete initial sync process")
    tracker = get_current_job_tracker()

    try:
        # Sync test result items first
        test_result_success = initial_sync_test_result_item(async_mode=False)  # Disable nested tracking
        logger.info(f"Test result sync completed: {'Success' if test_result_success else 'Failed'}")

        # Sync build results
        build_result_success = initial_sync_taba_exe_build(async_mode=False)  # Disable nested tracking
        logger.info(f"Build result sync completed: {'Success' if build_result_success else 'Failed'}")

        overall_success = test_result_success and build_result_success
        logger.info(f"Overall initial sync: {'Success' if overall_success else 'Failed'}")

        # Track overall completion
        if tracker:
            if overall_success:
                tracker.increment_created(1)  # Mark overall sync as successful
            else:
                tracker.add_error("One or more sync operations failed")

        return overall_success

    except Exception as e:
        logger.error(f"Initial sync failed with error: {e}")
        if tracker:
            tracker.add_error(f"Initial sync error: {e}")
        raise


if __name__ == "__main__":
    # Run initial sync when script is executed directly
    success = run_initial_sync()
    exit(0 if success else 1)
