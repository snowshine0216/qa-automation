import sys
import django
import os
from pathlib import Path
from typing import Any, Callable, List, Tuple, Optional, Type


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.models.aba_models import ABABuildResult
from qm_app.utils.logger import app_logger as logger
from qm_app.services.db_service.db_migration import perform_sync
from qm_app.services.db_service.query_builder.mysql_query import get_query_builder
from qm_app.services.db_service.sqlserver_conn import SqlServerConn
from qm_app.services.db_service.db_query import get_latest_value_cnt
from qm_app.utils.helper import compare_build_versions
from qm_app.services.aba_v2.async_job_tracker import AsyncJobTracker


class ABAMigrationError(Exception):
    """Custom exception for ABA migration errors"""
    pass


def track_build_numbers(row_dict: dict, successful_identifiers: set[str]) -> None:
    """Track build numbers from successful operations.

    Args:
        row_dict: Dictionary containing row data
        successful_identifiers: Set to add successful build numbers to
    """
    if 'build_number' in row_dict and row_dict['build_number']:
        successful_identifiers.add(str(row_dict['build_number']))


def get_latest_remote_branch_ids() -> List[int]:
    """Get latest branch IDs using the new query builder

    Returns:
        List[int]: List of latest branch IDs

    Raises:
        ABAMigrationError: If no branch IDs are found or database error occurs
    """
    try:
        logger.info("Getting latest branch IDs from remote database")

        # Use the query builder to get distinct branch IDs
        query_builder = get_query_builder('get_distinct_branch_ids')
        query = query_builder.query

        # Execute query and get results
        sqlserver_conn = SqlServerConn()
        latest_branch_ids = sqlserver_conn.get_multiple_values(query)

        if latest_branch_ids:
            latest_branch_ids = [row[0] for row in latest_branch_ids[:3]]
            logger.info(f"Retrieved {latest_branch_ids} from TABA_EXE_BUILD Table")
            return latest_branch_ids
        else:
            error_msg = "No latest branch retrieved from TABA_EXE_BUILD Table"
            logger.warning(error_msg)
            raise ABAMigrationError(error_msg)

    except Exception as e:
        error_msg = f"Error retrieving latest branch IDs: {str(e)}"
        logger.error(error_msg)
        raise ABAMigrationError(error_msg) from e


def get_latest_remote_branch_builds_and_cnt(build_type: str = 'taba_exe_build_latest_build', cnt_type: str = 'taba_exe_build_cnt') -> Callable:
    def get_latest_remote_branch_builds_and_cnt_inner() -> Tuple[List[int], List[Tuple[str, int]]]:
        try:
            # Get latest branch IDs
            latest_branch_ids = get_latest_remote_branch_ids()

            # Get the latest build_number from SQL Server with is_active = 1 and branch_id in latest_branch_ids
            remote_build_numbers = []
            for branch_id in latest_branch_ids:
                try:
                    sqlserver_conn = SqlServerConn()
                    query_builder = get_query_builder(build_type)
                    query = query_builder.query
                    params = query_builder.execute_params(branch_id)
                    value = sqlserver_conn.get_one_value(query, params)
                    remote_build_numbers.append(value)
                except Exception as e:
                    logger.error(f"Error getting build number for branch_id {branch_id}: {str(e)}")
                    remote_build_numbers.append(None)

            if not any(remote_build_numbers):
                error_msg = f'No latest build number retrieved from {build_type} for branch_id in {latest_branch_ids}'
                logger.warning(error_msg)
                raise ABAMigrationError(error_msg)

            # Get count for each build number
            remote_builds_cnt = []
            for build_number in remote_build_numbers:
                if build_number:
                    try:
                        sqlserver_conn = SqlServerConn()
                        query_builder = get_query_builder(cnt_type)
                        query = query_builder.query
                        params = query_builder.execute_params(build_number)
                        count = sqlserver_conn.get_one_value(query, params)
                        remote_builds_cnt.append(count)
                    except Exception as e:
                        logger.error(f"Error getting count for build_number {build_number}: {str(e)}")
                        remote_builds_cnt.append(0)
                else:
                    remote_builds_cnt.append(0)

            latest_remote_build_numbers = list(zip(remote_build_numbers, remote_builds_cnt))
            logger.info(f"Latest build number in SQL Server: {latest_remote_build_numbers}")

            return latest_branch_ids, latest_remote_build_numbers

        except ABAMigrationError:
            # Re-raise ABAMigrationError as is
            raise
        except Exception as e:
            error_msg = f"Unexpected error in get_latest_remote_branch_builds_and_cnt_inner: {str(e)}"
            logger.error(error_msg)
            raise ABAMigrationError(error_msg) from e

    return get_latest_remote_branch_builds_and_cnt_inner


def get_latest_local_build_numbers_by_branch_ids(model, field_name: str, condition: dict):
    """Get latest local build numbers by branch IDs using Django query functions"""

    results = []

    def get_latest_local_build_numbers_by_branch_ids_inner(branch_ids: List[int]) -> List[Tuple[str, int]]:
        try:
            logger.info(f"Getting latest local build numbers for branch IDs: {branch_ids}")
            for branch_id in branch_ids:
                try:
                    # Create a copy of condition and add branch_id
                    branch_condition = condition.copy()
                    branch_condition['branch_id'] = branch_id

                    latest_value, _ = get_latest_value_cnt(
                        model=model,
                        field_name=field_name,
                        condition=branch_condition
                    )
                    if latest_value:
                        # Create a copy of condition and add build_number
                        build_condition = condition.copy()
                        build_condition['build_number'] = latest_value

                        _, cnt = get_latest_value_cnt(
                            model=model,
                            field_name=field_name,
                            condition=build_condition
                        )
                        results.append((latest_value, cnt))
                    else:
                        results.append((None, 0))
                except Exception as e:
                    logger.error(f"Error getting latest build number for branch_id {branch_id}: {str(e)}")
                    results.append((None, 0))

            return results

        except Exception as e:
            error_msg = f"Unexpected error in get_latest_local_build_numbers_by_branch_ids_inner: {str(e)}"
            logger.error(error_msg)
            raise ABAMigrationError(error_msg) from e

    return get_latest_local_build_numbers_by_branch_ids_inner


def get_latest_branch_builds_and_cnt_to_compare(
        get_remote_fn: Callable = get_latest_remote_branch_builds_and_cnt,
        get_local_fn: Callable = get_latest_local_build_numbers_by_branch_ids) -> Tuple[List[int], List[Tuple[str, int]], List[Tuple[str, int]]]:
    """
    Get latest branch builds and cnt to compare with local database

    Args:
        get_remote_fn: Function to get latest remote build numbers: get_latest_remote_branch_builds_and_cnt
        get_local_fn: Function to get latest local build numbers:  get_latest_local_build_numbers_by_branch_ids

    Returns:
        Tuple[List[int], List[Tuple[str, int]], List[Tuple[str, int]]]: Latest branch IDs, latest remote build numbers, latest local build numbers

    Raises:
        ABAMigrationError: If any step in the comparison process fails
    """
    try:
        # Get latest branch IDs and remote build numbers
        latest_branch_ids, latest_remote_build_numbers = get_remote_fn()
        logger.info(f"Latest build number in SQL Server: {latest_remote_build_numbers}")

        # Get the latest build_number from local database
        latest_local_build_numbers = get_local_fn(latest_branch_ids)
        logger.info(f"Latest build number in local database: {latest_local_build_numbers}")

        return latest_branch_ids, latest_remote_build_numbers, latest_local_build_numbers

    except ABAMigrationError:
        # Re-raise ABAMigrationError as is
        raise
    except Exception as e:
        error_msg = f"Unexpected error in get_latest_branch_builds_and_cnt_to_compare: {str(e)}"
        logger.error(error_msg)
        raise ABAMigrationError(error_msg) from e


def sync_customized_builds(start_build_number: str, end_build_number: str, job_tracker=None):
    """Sync the customized builds by build_number using the new query builder"""
    try:
        query_builder = get_query_builder('taba_exe_build_within_build_number')
        query = query_builder.build_query_with_string_params(
            start_build_number=start_build_number,
            end_build_number=end_build_number
        )  # No params needed for string formatting
        _, successful_build_numbers = perform_sync(
            query=query,
            model=ABABuildResult,
            id_field=['branch_id', 'level_id', 'os'],
            tracking_field='build_number',
            additional_processing=track_build_numbers,
            job_tracker=job_tracker
        )
        logger.info(f"Synced {len(successful_build_numbers)} builds for build_number from {start_build_number} to {end_build_number}")
        return successful_build_numbers

    except Exception as e:
        error_msg = f"Error syncing customized builds from {start_build_number} to {end_build_number}: {str(e)}"
        logger.error(error_msg)
        raise ABAMigrationError(error_msg) from e

# to do in sync logic later


def sync_new_builds_by_branch_ids(
    model: Type[Any] = ABABuildResult,
    query_builder_type: list[str] = ['taba_exe_build_all_build_in_branch', 'taba_exe_build_within_build_number', 'taba_exe_build_with_build_number'],
    id_field: str | list[str] = ['branch_id', 'level_id', 'os'],
    additional_processing: Optional[Callable] = track_build_numbers,
    job_tracker: Optional[AsyncJobTracker] = None
) -> Callable:
    """Sync the new builds by branch_ids using the new query builder"""
    successful_build_numbers = []

    def sync_new_builds_by_branch_ids_inner(branch_ids: List[int], remote_build_numbers: List[str], local_build_numbers: List[str], job_tracker=None) -> Tuple[int, List[str]]:
        try:
            success_counts = 0
            for idx, (branch_id, latest_local_build_number, latest_remote_build_number) in enumerate(zip(branch_ids, local_build_numbers, remote_build_numbers)):
                try:
                    if latest_remote_build_number[0] is None:
                        logger.info(f"No remote build number for branch_id {branch_id}")
                        continue

                    # Determine which query to use based on build number comparison
                    query = None
                    params = []

                    if latest_local_build_number[0] is None:
                        # No local builds, get all builds for this branch
                        query_builder = get_query_builder(query_builder_type[0])
                        query = query_builder.query
                        params = query_builder.execute_params(branch_id)

                    elif compare_build_versions(latest_local_build_number[0], latest_remote_build_number[0]) < 0:
                        # Local build is older, get builds within range
                        query_builder = get_query_builder(query_builder_type[1])
                        query = query_builder.build_query_with_string_params(
                            start_build_number=latest_local_build_number[0],
                            end_build_number=latest_remote_build_number[0]
                        )
                        params = []  # No params needed for string formatting

                    elif compare_build_versions(latest_local_build_number[0], latest_remote_build_number[0]) == 0:
                        if latest_local_build_number[1] < latest_remote_build_number[1]:
                            # Same build number but different count, get specific build
                            query_builder = get_query_builder(query_builder_type[2])
                            query = query_builder.build_query_with_string_params(build_number=latest_local_build_number[0])
                            params = []  # No params needed for string formatting
                        else:
                            logger.info(f"No new builds to sync for branch_id {branch_id} and build_number {latest_local_build_number[0]}")
                            continue
                    else:
                        logger.info(f"No new builds to sync for branch_id {branch_id}")
                        continue

                    if query:
                        logger.info(f"Syncing query: {query} and params: {params}")

                        success_count, successful_builds = perform_sync(
                            query=query,
                            model=model,
                            id_field=id_field,
                            tracking_field='build_number',
                            additional_processing=additional_processing,
                            params=params,
                            job_tracker=job_tracker
                        )

                        success_counts += success_count
                        if successful_builds:
                            successful_build_numbers.extend(successful_builds)
                            logger.info(f"Synced {success_count} builds for branch_id {branch_id}")
                        else:
                            logger.info(f"No builds synced for branch_id {branch_id}")

                except Exception as e:
                    logger.error(f"Error syncing builds for branch_id {branch_id}: {str(e)}")
                    continue  # Continue with next branch

            if successful_build_numbers:
                logger.info(f"Total synced builds: {len(successful_build_numbers)}")
            else:
                logger.info("No builds synced in total")

            return success_counts, successful_build_numbers

        except Exception as e:
            error_msg = f"Unexpected error in sync_new_builds_by_branch_ids_inner: {str(e)}"
            logger.error(error_msg)
            raise ABAMigrationError(error_msg) from e

    return sync_new_builds_by_branch_ids_inner
