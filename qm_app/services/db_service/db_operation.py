import asyncio
import json
import sys
import traceback
from typing import Callable, List, Optional, Tuple
import django
import os
from pathlib import Path
from django.db.models import Q
from django.db import connection, transaction
from asgiref.sync import sync_to_async


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
from qm_app.utils.encoder import SetEncoder
from qm_app.utils.logger import app_logger
from qm_app.services.db_service.db_query import get_build_results, get_db_results_by_filters
from qm_app.models.aba_models import ABALULog, ABATestAnalysis, ABATestAnalysisSummary, ABATestResult, ABALUAnalysis
from qm_app.services.aba_v2.aba_models.statistics import Statistics

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

# Setup logging
logger = app_logger


def bulk_update_or_create(model, objects_data, id_field, batch_size=1000):
    """
    Efficiently bulk update or create records, supporting single or composite keys.

    Args:
        model: Django model class
        objects_data: List of tuples (key_value(s), data_dict)
        id_field: Name of the ID field (str) or list of field names (for composite key)
        batch_size: Number of records to process in each batch (default: 1000)

    Returns:
        Tuple of (created_count, updated_count)
    """
    if not objects_data:
        return 0, 0

    # Support both single and multiple id fields
    if isinstance(id_field, str):
        id_fields = [id_field]
    else:
        id_fields = list(id_field)

    # Validate that all id_fields exist in the model
    model_fields = {f.name for f in model._meta.get_fields()}
    for field in id_fields:
        if field not in model_fields:
            raise ValueError(
                f"Field '{field}' does not exist in model {model.__name__}")

    created_count = 0
    updated_count = 0

    with transaction.atomic():
        # Process in batches to prevent memory issues
        for i in range(0, len(objects_data), batch_size):
            batch = objects_data[i:i + batch_size]

            # Build lookup for existing objects
            q_objects = Q()
            key_tuples = []

            for key_data, _ in batch:
                if isinstance(key_data, dict):
                    # If key_data is a dictionary, extract values using field names
                    key_tuple = tuple(key_data[field] for field in id_fields)
                elif isinstance(key_data, (list, tuple)):
                    # If key_data is a list/tuple, use it directly
                    key_tuple = tuple(key_data[:len(id_fields)])
                else:
                    # If key_data is a single value, make it a tuple
                    key_tuple = (key_data,)

                key_tuples.append(key_tuple)

                # Build OR query for this key
                q = Q(**dict(zip(id_fields, key_tuple)))
                q_objects |= q

            # Get existing objects
            existing_objs = {
                tuple(getattr(obj, field) for field in id_fields): obj
                for obj in model.objects.filter(q_objects)
            }

            # Prepare objects for bulk operations
            to_create = []
            to_update = []
            processed_keys = set()  # Track keys already processed in this batch

            for (key_data, data_dict) in batch:
                if isinstance(key_data, dict):
                    key_tuple = tuple(key_data[field] for field in id_fields)
                    # Merge key fields with data
                    data = {**key_data, **data_dict}
                elif isinstance(key_data, (list, tuple)):
                    key_tuple = tuple(key_data[:len(id_fields)])
                    data = dict(zip(id_fields, key_tuple))
                    data.update(data_dict)
                else:
                    key_tuple = (key_data,)
                    data = {id_fields[0]: key_data}
                    data.update(data_dict)

                # Skip if we've already processed this key in this batch
                if key_tuple in processed_keys:
                    logger.warning(
                        f"Duplicate key {key_tuple} found in batch, skipping...")
                    continue

                processed_keys.add(key_tuple)

                if key_tuple in existing_objs:
                    # Update existing object
                    obj = existing_objs[key_tuple]
                    for field, value in data.items():
                        if field in model_fields:  # Only update existing fields
                            setattr(obj, field, value)
                    to_update.append(obj)
                else:
                    # Create new object
                    to_create.append(model(**data))

            # Perform bulk operations
            if to_create:
                model.objects.bulk_create(to_create)
                created_count += len(to_create)

            if to_update:
                # Get all fields that exist in the model from the first data_dict
                fields_to_update = [
                    field for field in batch[0][1].keys()
                    if field in model_fields and field not in id_fields
                ]
                if fields_to_update:
                    model.objects.bulk_update(
                        to_update, fields=fields_to_update)
                    updated_count += len(to_update)

    return created_count, updated_count


@sync_to_async
def get_db_results_batch(filter_func=None, base_query=None, batch_size=None, filter_condition='test_result_id__gt') -> Callable:
    """
    Get a batch of test results using cursor-based pagination

    Args:
        batch_size: Number of records to fetch
        last_id: ID of the last record processed (for pagination)
        filter_func: Optional filter function to use (default: get_notes_needing_processing_to_db())

    Returns:
        List of test results
    """
    def get_test_db_batch_inner(last_id=None):
        # Use the provided filter or default to notes needing processing
        # if filter_func is None:
        #     filter_func = get_notes_needing_processing_to_db()

        # Build the query using the filter function
        queryset = get_db_results_by_filters(
            filters=filter_func, base_query=base_query).order_by('test_result_id')

        # Add pagination filter if we have a last_id
        if last_id is not None:
            queryset = queryset.filter(**{filter_condition: last_id})

        # Order by test_result_id in descending order (largest/newest first)
        # This ensures consistent pagination and prevents skipping records
        return sync_to_async(list)(queryset[:batch_size]) if batch_size else sync_to_async(list)(queryset)
    return get_test_db_batch_inner


@sync_to_async
def get_total_records(filter_func=None, base_query=None) -> int:
    """
    Get the total count of records matching our criteria

    Args:
        filter_func: Optional filter function to use (default: get_notes_needing_processing_to_db())

    Returns:
        Total count of matching records
    """

    # Build the query using the filter function
    queryset = get_db_results_by_filters(
        filters=filter_func, base_query=base_query)

    return queryset.count()


def prepare_analysis_record(base_result: dict, analysis_item) -> dict:
    """
    Helper function to prepare a single analysis record for database insertion.

    Args:
        base_result (dict): Base test result data
        analysis_item: Individual analysis item from result['analysis'] (TestResultModel or dict)

    Returns:
        dict: Prepared record for ABATestAnalysis table
    """
    import json

    # Extract data from either TestResultModel or dict
    def get_field(item, field_name, default=None):
        if hasattr(item, field_name):
            return getattr(item, field_name)
        elif isinstance(item, dict):
            return item.get(field_name, default)
        return default

    # Extract log data for chroma_entries
    log_content = get_field(analysis_item, 'log', '')
    if isinstance(log_content, dict):
        chroma_entries = json.dumps(log_content)
    elif isinstance(log_content, list):
        chroma_entries = json.dumps(log_content)
    else:
        chroma_entries = str(log_content) if log_content else None

    return {
        'test_id': base_result.get('test_id'),
        'test_result_id': base_result.get('test_result_id'),
        'test_name': base_result.get('test_name'),
        'build_number': base_result.get('build_number'),
        'level_id': base_result.get('level_id'),
        'note_id': get_field(analysis_item, 'note_id'),
        'note_title': get_field(analysis_item, 'note_title'),
        'note_source': get_field(analysis_item, 'source', 'unknown'),
        'note_build_number': get_field(analysis_item, 'note_build_number'),
        'note_result_id': get_field(analysis_item, 'note_result_id'),
        'scenario_groupname': get_field(analysis_item, 'scenario_groupname'),
        'action': get_field(analysis_item, 'action'),
        'type': get_field(analysis_item, 'type'),
        'chroma_entries': chroma_entries,
        'consolidate_status': base_result.get('consolidate_status'),
        'last_failed_build_number': get_field(analysis_item, 'last_failed_build_number'),
        'last_failed_result_id': get_field(analysis_item, 'last_failed_result_id'),
        'failure_type': get_field(analysis_item, 'failure_type', 0),
        'scenario': json.dumps(get_field(analysis_item, 'scenario'), cls=SetEncoder) if get_field(analysis_item, 'scenario') else None,
        'chroma_log': get_field(analysis_item, 'chroma_log'),
        'distance': get_field(analysis_item, 'distance')
    }


async def save_analysis_results(results: List[dict]):
    """
    Save analysis results to the ABATestAnalysis table.

    New structure: Each result contains 'analysis' list with individual analysis items.
    Each analysis item becomes a separate database record.

    Args:
        results (List[Dict]): List of analysis results from prepare_analysis_data
        Each result has structure:
        {
            'test_id': ...,
            'test_result_id': ...,
            'build_number': ...,
            'test_name': ...,
            'level_id': ...,
            'consolidate_status': ...,
            'analysis': [
                TestResultModel(...) or {
                    'note_id': ...,
                    'note_title': ...,
                    'source': ...,
                    'log': ...,
                    ...
                }
            ]
        }

    Returns:
        int: Number of records saved
    """
    try:
        logger.info(
            f"Processing {len(results)} test results for analysis data")
        saved_count = 0
        total_analysis_items = 0

        # Collect all analysis records to save
        records_to_save = []

        for result in results:
            # Skip results with errors
            if 'error' in result:
                logger.warning(
                    f"Skipping result with error: {result.get('test_result_id')}")
                continue

            # Get analysis data from the result
            analysis_data = result.get('analysis', [])
            if not analysis_data:
                logger.warning(
                    f"Saving Analysis data: No analysis data found for test_result_id: {result.get('test_result_id')}")
                # continue

            # Handle both list of analysis items and single items
            if not isinstance(analysis_data, list):
                analysis_data = [analysis_data]

            total_analysis_items += len(analysis_data)

            # Process each analysis item
            for analysis_item in analysis_data:
                if isinstance(analysis_item, str):
                    # Handle special case where analysis_item is just a string (e.g., 'CheckServerJson or Image Compare Failure')
                    # This should be rare with the new TestResultModel approach
                    analysis_record = {
                        'test_id': result.get('test_id'),
                        'test_result_id': result.get('test_result_id'),
                        'test_name': result.get('test_name'),
                        'build_number': result.get('build_number'),
                        'level_id': result.get('level_id'),
                        'note_id': None,
                        'note_title': None,
                        'note_source': analysis_item,
                        'note_build_number': None,
                        'note_result_id': None,
                        'scenario_groupname': None,
                        'action': None,
                        'type': None,
                        'scenario': None,
                        'chroma_entries': None,
                        'consolidate_status': result.get('consolidate_status'),
                        'last_failed_build_number': None,
                        'last_failed_result_id': None,
                        'failure_type': None,
                        'chroma_log': None,
                        'distance': None
                    }
                else:
                    # Handle both TestResultModel and dict - use the common prepare_analysis_record function
                    analysis_record = prepare_analysis_record(
                        result, analysis_item)

                records_to_save.append(analysis_record)

        logger.info(
            f"Found {total_analysis_items} analysis items across {len(results)} test results")
        logger.info(
            f"Prepared {len(records_to_save)} records for database insertion")

        # Prepare data for bulk_update_or_create
        objects_data_with_note_id = []
        objects_data_with_note_source = []
        for record in records_to_save:
            if record.get('note_id'):
                note_key_dict = {
                    'test_result_id': record['test_result_id'],
                    'build_number': record['build_number'],
                    'note_id': record['note_id'],
                    'note_result_id': record['note_result_id']
                }
                objects_data_with_note_id.append((note_key_dict, record))

            else:
                note_source_key_dict = {
                    'test_result_id': record['test_result_id'],
                    'build_number': record['build_number'],
                    'note_source': record['note_source'],
                    'note_result_id': record['note_result_id']
                }
                objects_data_with_note_source.append(
                    (note_source_key_dict, record))

        # Initialize all count variables to 0
        created_count_with_note_id = 0
        updated_count_with_note_id = 0
        created_count_with_note_source = 0
        updated_count_with_note_source = 0

        if objects_data_with_note_id:
            created_count_with_note_id, updated_count_with_note_id = await sync_to_async(bulk_update_or_create)(
                ABATestAnalysis,
                objects_data_with_note_id,
                id_field=['test_result_id', 'build_number',
                          'note_result_id', 'note_id']
            )
        if objects_data_with_note_source:
            created_count_with_note_source, updated_count_with_note_source = await sync_to_async(bulk_update_or_create)(
                ABATestAnalysis,
                objects_data_with_note_source,
                id_field=['test_result_id', 'build_number',
                          'note_result_id', 'note_source']
            )

        saved_count = created_count_with_note_id + updated_count_with_note_id + \
            created_count_with_note_source + updated_count_with_note_source
        updated_count = updated_count_with_note_id + updated_count_with_note_source
        created_count = created_count_with_note_id + created_count_with_note_source

        logger.info(
            f"Bulk operation completed: {created_count} created, {updated_count} updated analysis records with note_id")

        return saved_count

    except Exception as e:
        logger.error(f"Error in save_analysis_results: {str(e)}")
        logger.debug(traceback.format_exc())
        return 0


async def save_history_results(history_results):
    """
    Save history results to the ABATestAnalysis table in bulk using bulk_update_or_create.

    Args:
        history_results (List[Dict]): List of history results with last_failed information

    Returns:
        int: Number of records updated
    """
    try:
        logger.info(
            f"Updating {len(history_results)} records with history information (bulk)")
        if not history_results:
            return 0

        # Prepare data for bulk_update_or_create
        # Each item: (key_dict, update_dict)
        objects_data = []
        for result in history_results:
            key_dict = {
                'test_result_id': result['test_result_id'],
                'build_number': result['build_number'],
            }
            update_dict = {
                'last_failed_build_number': result['last_failed_build_number'],
                'last_failed_result_id': result['last_failed_result_id'],
            }
            objects_data.append((key_dict, update_dict))

        # Use bulk_update_or_create utility
        from qm_app.services.db_service.db_operation import bulk_update_or_create
        _, updated_count = await sync_to_async(bulk_update_or_create)(
            ABATestAnalysis,
            objects_data,
            id_field=['test_result_id', 'build_number']
        )

        logger.info(
            f"Successfully updated {updated_count} records with history information (bulk)")
        return updated_count

    except Exception as e:
        logger.error(f"Error in save_history_results: {str(e)}")
        logger.debug(traceback.format_exc())
        return 0


@sync_to_async
def get_previous_build_result_by_off_set(test_name, offset: int = 5, build_number: str = None, os: str = None, level_name: str = None, scenario_groupname: str = None):
    """
        Synchronous version of getting previous build results for a specific test.

        Args:
            test_name (str): Name of the test to match
            offset (int): Maximum number of records to return
            build_number (str, optional): If provided, only return results with build_number less than this value
            os (str, optional): If provided, filter by operating system
            level_name (str, optional): If provided, filter by level name
            scenario_groupname (str, optional): If provided, filter by scenario group name

        Returns:
            List[ABATestResult]: List of test results ordered by build_number desc
        """
    # Using raw SQL to implement the CTE with window functions
    where_clause = "test_name = %s"
    params = [test_name]

    if build_number:
        where_clause += " AND build_number < %s"
        params.append(build_number)

    if os:
        where_clause += " AND os = %s"
        params.append(os)

    if level_name:
        where_clause += " AND level_name = %s"
        params.append(level_name)

    if scenario_groupname:
        where_clause += " AND scenario_groupname = %s"
        params.append(scenario_groupname)

    # Add filter for result_type != 'Pass' and build_number < build_number
    where_clause += " AND result_type != 'Passed'"

    raw_query = f"""
    WITH ranked_results AS (
        SELECT
            *,
            ROW_NUMBER() OVER (
                PARTITION BY build_number
                ORDER BY
                    build_number DESC
            ) AS rn
        FROM
            qm_app_aba_testresult
        WHERE
            {where_clause}
    )
    SELECT
        *
    FROM
        ranked_results
    WHERE
        rn = 1
    ORDER BY
        build_number DESC
    LIMIT %s;
    """
    params.append(offset)
    return list(ABATestResult.objects.raw(raw_query, params))


@sync_to_async
def get_last_failed_history_data(test_name: str, level_id: int, scenario_groupname: Optional[str] = None, limit: int = 1) -> List[ABATestResult]:
    """
    Get the last failed history data for a specific test.
    """
    queryset = ABATestResult.objects.filter(
        test_name=test_name,
        level_id=level_id,
        scenario_groupname=scenario_groupname,
    ).exclude(result_type_id=10).exclude(concatenated_notes__isnull=True).order_by('-build_number')[:limit]

    return list(queryset)


@sync_to_async
def get_last_failed_history_data_with_distinct_build_numbers(test_name: str, level_id: int, scenario_groupname: str = None, limit: int = 5) -> List[ABATestResult]:
    """
    Get the last failed history data for a specific test with distinct build numbers.
    Returns results from up to 'limit' different build numbers.
    """
    # Get distinct build numbers first, ordered by descending build_number
    distinct_build_numbers = ABATestResult.objects.filter(
        test_name=test_name,
        level_id=level_id,
        scenario_groupname=scenario_groupname,
    ).exclude(result_type_id=10).exclude(concatenated_notes__isnull=True).values_list(
        'build_number', flat=True
    ).distinct().order_by('-build_number')[:limit]

    # Get one result for each distinct build number
    results = []
    for build_number in distinct_build_numbers:
        result = ABATestResult.objects.filter(
            test_name=test_name,
            level_id=level_id,
            scenario_groupname=scenario_groupname,
            build_number=build_number
        ).exclude(result_type_id=10).exclude(concatenated_notes__isnull=True).first()

        if result:
            results.append(result)

    return results


@sync_to_async
def save_note_analysis_results(results: List[dict]):
    """
    Save note analysis results to ABALUAnalysis table using bulk_update_or_create.

    input: [
        {
            "note_id": "string",
            "category": "int",
            "reason": "string"
        }
    ]

    Returns:
        Tuple of (created_count, updated_count)
    """
    try:
        logger.info(
            f"Saving {len(results)} note analysis results to ABALUAnalysis table (bulk)")
        if not results:
            return 0, 0

        # Prepare data for bulk_update_or_create
        # Each item: (key_value, update_dict)
        objects_data = []
        for result in results:
            key_value = result['note_id']  # note_id is the unique identifier
            update_dict = {
                # Map 'category' to 'category_id'
                'category_id': result.get('category'),
                'reason': result.get('reason'),
                # # Set other fields to None if not provided
                # 'note_title': result.get('note_title'),
                # 'note_description': result.get('note_description'),
                # 'log_data': result.get('log_data'),
                # 'test_id': result.get('test_id'),
            }
            # Remove None values to avoid overwriting existing data with None
            update_dict = {k: v for k, v in update_dict.items()
                           if v is not None}

            objects_data.append((key_value, update_dict))

        # Use bulk_update_or_create utility
        created_count, updated_count = bulk_update_or_create(
            ABALUAnalysis,
            objects_data,
            id_field='note_id'
        )

        logger.info(
            f"Successfully processed {created_count} created, {updated_count} updated note analysis records")
        return created_count, updated_count

    except Exception as e:
        logger.error(f"Error in save_note_analysis_results: {str(e)}")
        logger.debug(traceback.format_exc())
        return 0, 0


@sync_to_async
def get_test_analysis_results(build_number, consolidate_status) -> List[ABATestAnalysis]:
    """
    Get test analysis results from testanalysis table
    """
    from django.db.models import OuterRef, Subquery
    from qm_app.models.aba_models import ABALUAnalysis

    # Create subqueries to get data from ABALUAnalysis
    lu_note_title = ABALUAnalysis.objects.filter(
        note_id=OuterRef('note_id')
    ).values('note_title')[:1]

    lu_category_id = ABALUAnalysis.objects.filter(
        note_id=OuterRef('note_id')
    ).values('category_id')[:1]

    lu_reason = ABALUAnalysis.objects.filter(
        note_id=OuterRef('note_id')
    ).values('reason')[:1]

    # Use direct filtering instead of get_existing_analysis_result_v2 to avoid deduplication
    queryset = ABATestAnalysis.objects.filter(
        build_number=build_number,
        level_id__in=[8, 3, 67, 66]
    )

    # Add consolidate_status filter if provided
    if consolidate_status is not None:
        queryset = queryset.filter(consolidate_status=consolidate_status)

    # Add annotations for lu_analysis data
    queryset = queryset.annotate(
        lu_note_title=Subquery(lu_note_title),
        lu_category_id=Subquery(lu_category_id),
        lu_reason=Subquery(lu_reason)
    ).values(
        'test_result_id',
        'test_name',
        'note_id',
        'note_title',
        'note_source',
        'failure_type',
        'note_build_number',
        'note_result_id',
        'level_id',
        'scenario',
        'scenario_groupname',
        'action',
        'distance',
        'chroma_log',
        'chroma_entries',
        'lu_note_title',      # From lu_analysis table
        'lu_category_id',     # From lu_analysis table
        'lu_reason'          # From lu_analysis table
    ).order_by('-test_name')

    return list(queryset)


@sync_to_async
def get_build_summary(build_number: str, consolidate_status: int | None = None) -> List[ABATestAnalysisSummary]:
    """
    Get build summary from testanalysis_summary table
    """
    logger.info(
        f"Getting build summary for build_number: {build_number} and consolidate_status: {consolidate_status}")
    queryset = get_db_results_by_filters(
        filters=get_build_results(
            build_number=build_number, consolidate_status=consolidate_status),
        base_query=ABATestAnalysisSummary.objects
    ).values()
    logger.info(f"Build summary: {queryset}")
    return list(queryset)


@sync_to_async
def bulk_update_save_to_chroma(test_result_ids: List[int], save_value: int = 1) -> int:
    """
    Bulk update save_to_chroma field for multiple test results

    Args:
        test_results: List of ABATestResult objects to update

    Returns:
        int: Number of records updated
    """
    if not test_result_ids:
        return 0

    try:
        with transaction.atomic():
            updated_count = ABATestResult.objects.filter(
                test_result_id__in=test_result_ids
            ).update(save_to_chroma=save_value)

            logger.info(
                f"Bulk updated save_to_chroma={save_value} for {updated_count} records")
            return Statistics(updated_count=updated_count)

    except Exception as e:
        logger.error(f"Error in bulk update save_to_chroma: {str(e)}")
        return Statistics(failed_count=len(test_result_ids), error_message=[str(e)], failed_items=test_result_ids)


async def handle_db_timeout_error(error: Exception, operation_name: str) -> bool:
    """
    Handle database timeout errors with retry logic

    Args:
        error: The exception that occurred
        operation_name: Name of the operation that failed

    Returns:
        bool: True if should retry, False otherwise
    """
    error_str = str(error).lower()
    if any(keyword in error_str for keyword in ['timeout', 'connection', 'lost connection']):
        logger.warning(
            f"Database timeout/connection error in {operation_name}: {str(error)}")
        # Close existing connections to force reconnection
        try:
            connection.close()
            await asyncio.sleep(5)  # Wait before retry
            return True
        except Exception as close_error:
            logger.error(f"Error closing connection: {str(close_error)}")
            return False
    return False


@sync_to_async
def get_log_data_by_test_result_link(test_result_link: str | list[str]) -> List[ABALULog]:
    """
    Get log data by test result link
    """
    if isinstance(test_result_link, list):
        return list(ABALULog.objects.filter(test_result_link__in=test_result_link).order_by('-test_result_link'))
    else:
        return list(ABALULog.objects.filter(test_result_link=test_result_link))


async def get_single_log_data(result_link: str, debug: bool = False):
    if not debug:
        db_logs = await get_log_data_by_test_result_link(result_link)
    else:
        db_logs = None
    if db_logs:
        log_data_str = db_logs[0].log_data
        try:
            log_data = json.loads(log_data_str)
        except Exception:
            log_data = log_data_str
        return {
            "result_link": result_link,
            "log_data": log_data
        }
    else:
        return {
            "result_link": result_link,
            "log_data": None
        }


@sync_to_async
def save_log_data_to_db(logs_data: List[Tuple[str, List[dict]]]) -> Tuple[int, int]:
    """
    Save log data to db

    Returns:
        Tuple[int, int]: (created_count, updated_count)
    """
    # Prepare data for bulk_update_or_create if we have valid results
    created_count = 0
    updated_count = 0

    if logs_data:
        objects_data = []
        for result_link, log_data in logs_data:
            # Convert log_data to JSON string if it's not already
            if isinstance(log_data, (dict, list)):
                log_json = json.dumps(log_data, cls=SetEncoder)
            else:
                log_json = str(log_data) if log_data else None

            # Use test_result_link as the unique identifier
            key_dict = {
                'test_result_link': result_link
            }

            update_dict = {
                'log_data': log_json
            }

            objects_data.append((key_dict, update_dict))

        # Use bulk_update_or_create to save to database
        logger.info(
            f"Saving {len(objects_data)} log records to ABALULog table")
        created_count, updated_count = bulk_update_or_create(
            ABALULog,
            objects_data,
            id_field='test_result_link',
        )

        logger.info(
            f"Bulk operation completed: {created_count} created, {updated_count} updated")
    else:
        logger.warning("No valid log data to save to database")

    return created_count, updated_count


@sync_to_async
def update_save_to_log(test_result_links: List[str], save_value: int = 1) -> int:
    """
    Update save_to_log field for multiple test results

    Args:
        test_result_links: List of result_link strings (URLs)
        save_value: Value to set for save_to_log field (1=success, 2=failed)
    """
    if not test_result_links:
        return 0

    try:
        with transaction.atomic():
            updated_count = ABATestResult.objects.filter(
                result_link__in=test_result_links
            ).update(save_to_log=save_value)

            logger.info(
                f"Bulk updated save_to_log={save_value} for {updated_count} records")
            return updated_count
    except Exception as e:
        logger.error(f"Error in update_save_to_log: {str(e)}")
        raise


async def get_result_link_by_result_id(result_id: int) -> str:
    """
    Get result link by result id
    """
    try:
        result = await ABATestResult.objects.aget(test_result_id=result_id)
        return result.result_link
    except ABATestResult.DoesNotExist:
        logger.warning(f"Test result with ID {result_id} not found")
        return None
    except Exception as e:
        logger.error(
            f"Error fetching result link for ID {result_id}: {str(e)}")
        raise  # Re-raise if you want the caller to handle it
