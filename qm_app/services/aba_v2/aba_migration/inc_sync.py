import sys
import django
import os
from pathlib import Path


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.models.aba_models import ABABuildResult, ABATestResult
from qm_app.utils.logger import app_logger as logger
from qm_app.services.aba_v2.aba_migration.helper import track_build_numbers
from qm_app.services.db_service.db_migration import perform_sync
from qm_app.services.db_service.query_builder.mysql_query import get_query_builder
# Import the refactored functions from aba_migration
from qm_app.services.db_service.aba_migration import (
    get_latest_remote_branch_builds_and_cnt,
    get_latest_local_build_numbers_by_branch_ids,
    get_latest_branch_builds_and_cnt_to_compare,
    sync_customized_builds,
    sync_new_builds_by_branch_ids
)
# Import async job tracking system
from qm_app.services.aba_v2.async_job_tracker import track_async_job, get_current_job_tracker


@track_async_job("inc_sync_builds")
def incremental_sync_taba_exe_build(start_build_number=None, end_build_number=None, async_mode=True):
    """Incremental sync of TABA_EXE_BUILD from SQL Server to PostgreSQL using Django models;
     Returns a list of build numbers that were synced.
     The sync logic is:
     1. Get the latest branch_id from remote database
     2. Get the latest build_number from SQL Server with is_active = 1 and branch_id in latest_branch_ids and level_id in (8, 3, 67, 66) and count(*) >= 2
     3. Get the count of the build_number from SQL Server with is_active = 1 and branch_id in latest_branch_ids and level_id in (8, 3, 67, 66) from above branch ids
     4. Get the latest build_number  and count from local database with branch_id in latest_branch_ids and level_id in (8, 3, 67, 66)
     5. Compare the latest build_number from SQL Server and local database
     6. Sync builds records
     """
    logger.info("Starting incremental sync of TABA_EXE_BUILD")
    tracker = get_current_job_tracker()

    if start_build_number and end_build_number:
        logger.info(f"Starting incremental sync of TABA_EXE_BUILD from {start_build_number} to {end_build_number}")
        try:
            successful_build_numbers = sync_customized_builds(start_build_number, end_build_number, job_tracker=tracker)
            return successful_build_numbers, tracker
        except Exception as e:
            if tracker:
                tracker.add_error(f"Custom build sync error: {e}")
            return [], tracker

    # Use the refactored functions from aba_migration
    try:
        get_remote_fn = get_latest_remote_branch_builds_and_cnt()
        get_local_fn = get_latest_local_build_numbers_by_branch_ids(
            model=ABABuildResult,
            field_name='build_number',
            condition={}
        )

        latest_branch_ids, latest_remote_build_numbers, latest_local_build_numbers = get_latest_branch_builds_and_cnt_to_compare(
            get_remote_fn=get_remote_fn,
            get_local_fn=get_local_fn
        )

        # Sync new builds using the query builder approach
        _, successful_build_numbers = sync_new_builds_by_branch_ids()(
            branch_ids=latest_branch_ids,
            remote_build_numbers=latest_remote_build_numbers,
            local_build_numbers=latest_local_build_numbers,
            job_tracker=tracker
        )

        # Track successful sync
        if tracker:
            tracker.increment_created(len(successful_build_numbers))
            logger.info(f"Tracked {len(successful_build_numbers)} successful build syncs")

        return successful_build_numbers, tracker

    except Exception as e:
        if tracker:
            tracker.add_error(f"Build sync error: {e}")
        return [], tracker

# sync later


@track_async_job("inc_sync_test_notes")
def incremental_sync_test_result_note(async_mode=True):
    """Incremental sync of TEST_RESULT_ITEM_2 records with non-null Concatenated_Notes from SQL Server to PostgreSQL.
     1. Get the latest branch_id from remote database
     2. Get the latest build_number from TB_EXE_BUILD is_active = 1 and branch_id in latest_branch_ids and level_id in (8, 3, 67, 66) and CONSOLIDATE_STATUS = 2
     3. Get the count of test results from TEST_RESULT_ITEM_2 with build_number in above build_numbers and level_id in (8, 3, 67, 66) and concatenated_notes is not null
     4. Get the latest build_number and cnt from local database (ABATestResult) with build_numbers in above build_numbers and level_id in (8, 3, 67, 66) and concatenated_notes is not null
     5. Compare the latest build_number from SQL Server and local database
     6. Sync test results records
    """
    logger.info("Starting incremental sync of TEST_RESULT_ITEM_2 with notes")
    tracker = get_current_job_tracker()

    try:
        # Use the refactored functions from aba_migration
        get_remote_fn = get_latest_remote_branch_builds_and_cnt(
            build_type='taba_exe_build_latest_consolidated_build',
            cnt_type='test_result_consolidated_cnt'
        )
        get_local_fn = get_latest_local_build_numbers_by_branch_ids(
            model=ABATestResult,
            field_name='build_number',
            condition={'consolidate_status': 2}
        )

        latest_branch_ids, latest_remote_build_numbers, latest_local_build_numbers = get_latest_branch_builds_and_cnt_to_compare(
            get_remote_fn=get_remote_fn,
            get_local_fn=get_local_fn
        )

        if not any(latest_remote_build_numbers):
            logger.info(f"No latest build number with notes in SQL Server for branch_id in {latest_branch_ids}")
            return 0

        logger.info(f"Latest build number with notes in SQL Server: {latest_remote_build_numbers}")
        logger.info(f"Latest build number with notes in local database: {latest_local_build_numbers}")

        # job_id = tracker.job.job_id if (tracker and tracker.job) else None

        # Sync new test results using the query builder approach with test result note queries
        _, _ = sync_new_builds_by_branch_ids(
            query_builder_type=['test_result_note_all_build_in_branch', 'test_result_note_within_build_number', 'test_result_note_with_build_number'],
            model=ABATestResult,
            id_field='test_result_id',
            additional_processing=track_build_numbers
        )(
            branch_ids=latest_branch_ids,
            remote_build_numbers=latest_remote_build_numbers,
            local_build_numbers=latest_local_build_numbers,
            job_tracker=tracker
        )

        return tracker

    except Exception as e:
        if tracker:
            tracker.add_error(f"Test note sync error: {e}")
        raise


@track_async_job("inc_sync_test_items")
def incremental_sync_test_result_item(build_number_list=None, async_mode=True):
    """Incremental sync of TEST_RESULT_ITEM_2 from SQL Server to PostgreSQL using Django models;
    it will sync records with BUILD_NUMBER in the provided list and RESULT_TYPE != 'In Progress'"""
    logger.info("Starting incremental sync of TEST_RESULT_ITEM_2")
    tracker = get_current_job_tracker()

    try:
        if build_number_list and len(build_number_list) > 0:
            # Get query template from query builder
            query_builder = get_query_builder('incremental_syn_test_item_within_build_number')

            # Format the query with the specific placeholders
            query = query_builder.build_query_with_build_numbers(build_numbers=build_number_list)

            logger.info(f"Syncing test results for build numbers: {build_number_list}")
        else:
            logger.info("No build numbers specified. Exiting...")
            return 0

        _, _ = perform_sync(
            query=query,
            model=ABATestResult,
            id_field='test_result_id',
            params=build_number_list,
            job_tracker=tracker
        )

        return tracker

    except Exception as e:
        if tracker:
            tracker.add_error(f"Test item sync error: {e}")
        raise


if __name__ == "__main__":
    # incremental_sync_test_result_item(['11.5.0600.0075', '11.5.0600.0079', '11.5.0600.0067', '11.5.0600.0072', '11.5.0600.0082', '11.5.0600.0090'])
    # incremental_sync_taba_exe_build()
    # incremental_sync_test_result_item(['11.5.0700.0100'])
    incremental_sync_test_result_note()
