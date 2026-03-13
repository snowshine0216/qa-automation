import sys
import django
import os
import pytz
import pandas as pd
from django.utils import timezone
from pathlib import Path
from typing import List, Dict, Any, Tuple, Callable, Optional, Set


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.utils.logger import app_logger as logger
from qm_app.services.aba_v2.async_job_tracker import AsyncJobTracker, update_async_job_stats
from qm_app.services.db_service.db_operation import bulk_update_or_create
from qm_app.services.db_service.sqlserver_conn import SqlServerConn


def clean_dataframe_for_django(df):
    """Clean pandas DataFrame to be compatible with Django ORM"""
    # Make a copy to avoid modifying the original DataFrame
    df_clean = df.copy()

    # Handle datetime columns
    datetime_columns = df_clean.select_dtypes(include=['datetime64']).columns
    for col in datetime_columns:
        # Replace NaT with None
        df_clean[col] = df_clean[col].where(pd.notnull(df_clean[col]), None)

    # Handle float columns by explicitly converting NaN to None
    float_columns = df_clean.select_dtypes(include=['float']).columns
    for col in float_columns:
        df_clean[col] = df_clean[col].where(pd.notnull(df_clean[col]), None)

    # Handle integer columns
    int_columns = df_clean.select_dtypes(include=['int']).columns
    for col in int_columns:
        # Integers cannot be None in pandas, but can be None in Django
        # If there are NaN values, convert the column to float first, then handle NaN
        if df_clean[col].isnull().any():
            df_clean[col] = df_clean[col].astype('float')
            df_clean[col] = df_clean[col].where(
                pd.notnull(df_clean[col]), None)

    logger.info(f"Cleaned DataFrame: processed {len(datetime_columns)} datetime columns, "
                f"{len(float_columns)} float columns, and {len(int_columns)} integer columns")

    return df_clean


def prepare_row_dict(row: pd.Series) -> Dict[str, Any]:
    """Prepare a pandas row for insertion into Django model by handling special data types.

    Args:
        row: Pandas Series representing a single row

    Returns:
        Dict with values properly formatted for Django
    """
    row_dict = {}
    row.drop(columns=['rn'], inplace=True, errors='ignore')
    for column, value in row.items():
        # Convert pandas NaT or Timestamp to proper Python values
        if pd.isna(value):
            row_dict[column] = None
        elif isinstance(value, pd.Timestamp):
            # Store all timestamps as UTC
            aware_dt = value.to_pydatetime()
            if timezone.is_naive(aware_dt):
                # If naive, make it timezone-aware
                aware_dt = timezone.make_aware(aware_dt)
            # Now convert to UTC for storage
            row_dict[column] = timezone.localtime(aware_dt, timezone=pytz.UTC)
        elif str(column).lower() == 'build_number' and value is not None:
            # Ensure build_number is always a string
            row_dict[column] = str(value).strip()
        else:
            row_dict[column] = value
    return row_dict


def process_dataframe_chunk(
    df_chunk: pd.DataFrame,
    model,
    id_field: str | list,
    batch_size: int = 5000,
    additional_processing: Optional[Callable] = None,
    job_tracker: Optional[AsyncJobTracker] = None,
) -> Tuple[int, int, Set[str], int]:
    """Process a chunk of data for synchronization.

    Args:
        df_chunk: DataFrame chunk to process
        model: Django model to sync with
        id_field: Primary key field name
        batch_size: Number of records to process in each batch
        additional_processing: Optional function to perform additional processing on each row
        job_tracker: Optional AsyncJobTracker to update statistics

    Returns:
        Tuple of (success_count, record_count, successful_identifiers, error_count)
    """
    assert isinstance(id_field, str) or isinstance(id_field, list), "id_field must be a string or a list"
    if df_chunk.empty:
        return 0, 0, set(), 0

    # Convert to lowercase column names for Django model compatibility
    df_chunk.columns = [col.lower() for col in df_chunk.columns]

    # Pre-process DataFrame to handle problematic values
    df_chunk = clean_dataframe_for_django(df_chunk)

    objects_to_update = []
    id_values = []
    successful_identifiers = set()
    chunk_record_count = 0
    chunk_success_count = 0
    chunk_error_count = 0

    # Process rows
    for index, row in df_chunk.iterrows():
        try:
            # Convert pandas row to dict with explicit handling of special data types
            row_dict = prepare_row_dict(row)
            if 'rn' in row_dict:
                row_dict.pop('rn')

            # Optional additional processing
            if additional_processing:
                additional_processing(row_dict, successful_identifiers)

            # Check if id_field exists in row_dict before trying to extract it
            if isinstance(id_field, str):
                if id_field not in row_dict:
                    logger.error(f"ID field '{id_field}' not found in row at index {index}")
                    logger.error(f"Available fields in row: {list(row_dict.keys())}")
                    logger.error(f"Row data: {row_dict}")
                    chunk_error_count += 1
                    continue
                id_value = row_dict.pop(id_field)
            else:
                # Handle composite key
                missing_fields = [field for field in id_field if field not in row_dict]
                if missing_fields:
                    logger.error(f"ID fields {missing_fields} not found in row at index {index}")
                    logger.error(f"Available fields in row: {list(row_dict.keys())}")
                    logger.error(f"Row data: {row_dict}")
                    chunk_error_count += 1
                    continue
                id_value = tuple(row_dict.pop(field) for field in id_field)

            id_values.append(id_value)
            objects_to_update.append((id_value, row_dict))
            chunk_record_count += 1

            # Process in batches to avoid memory issues
            if len(objects_to_update) >= batch_size:
                try:
                    # Use bulk_update_or_create for better performance
                    created, updated = bulk_update_or_create(model, objects_to_update, id_field)
                    if job_tracker:
                        update_async_job_stats(job_tracker, created=created, updated=updated)
                    chunk_success_count += created + updated
                    logger.info(f"Processed batch: {created} created, {updated} updated")

                except Exception as batch_error:
                    chunk_error_count += len(objects_to_update)
                    error_msg = f"Error processing batch at index {index}: {batch_error}"
                    logger.error(error_msg)

                    # Update async job with error if job_tracker is provided
                    if job_tracker:
                        update_async_job_stats(job_tracker, failed=len(objects_to_update), error_message=[str(batch_error)])

                # Clear the batch regardless of success or failure
                objects_to_update = []
                id_values = []

        except Exception as row_error:
            chunk_error_count += 1
            error_msg = f"Error processing row at index {index}: {row_error}"
            logger.error(error_msg)
            logger.error(f"Problematic row: {row}")

            # Update async job with individual row error if job_tracker is provided
            if job_tracker:
                update_async_job_stats(job_tracker, failed=len(objects_to_update), error_message=[str(row_error)])
            continue

    # Process any remaining objects
    if objects_to_update:
        try:
            created, updated = bulk_update_or_create(model, objects_to_update, id_field)
            if job_tracker:
                update_async_job_stats(job_tracker, created=created, updated=updated)
            chunk_success_count += created + updated
            logger.info(f"Processed final batch: {created} created, {updated} updated")

        except Exception as batch_error:
            chunk_error_count += len(objects_to_update)
            error_msg = f"Error processing final batch: {batch_error}"
            logger.error(error_msg)

            # Update async job with error if job_tracker is provided
            if job_tracker:
                update_async_job_stats(job_tracker, failed=len(objects_to_update), error_message=[str(batch_error)])

    logger.info(f"Processed chunk with {chunk_record_count} records, {chunk_success_count} successes, {chunk_error_count} errors")
    return chunk_success_count, chunk_record_count, successful_identifiers, chunk_error_count


def perform_sync(
    query: str,
    model,
    id_field: str | list,
    chunk_size: int = 50000,
    batch_size: int = 5000,
    tracking_field: Optional[str] = None,
    clear_existing: bool = False,
    additional_processing: Optional[Callable] = None,
    params: Optional[List] = None,
    job_tracker: Optional[AsyncJobTracker] = None

) -> Tuple[int, List[str]]:
    """Generic function to perform synchronization between SQL Server and Django models.

    Args:
        query: SQL query to execute
        model: Django model to sync with
        id_field: Primary key field name
        chunk_size: Number of records to fetch in each chunk
        batch_size: Size of batches for creating/updating records
        tracking_field: Optional field to track successfully processed items (e.g., 'build_number')
        clear_existing: Whether to clear existing records before syncing
        additional_processing: Optional function for additional processing on each row
        params: Optional list of parameters for the SQL query
        job_tracker: Optional AsyncJobTracker to update statistics

    Returns:
        Tuple of (total_success_count, list_of_successfully_tracked_values)
    """
    try:
        sqlserver_conn = SqlServerConn()
        # Clear existing data if requested
        if clear_existing:
            logger.info(f"Deleting all existing records from {model.__name__} table before sync")
            model.objects.all().delete()

        # Process data in chunks
        total_success_count = 0
        total_record_count = 0
        total_error_count = 0
        successful_tracked_values = set()

        # Log query and params for debugging
        logger.debug(f"Executing query: {query}")
        if params:
            logger.debug(f"With parameters: {params}")

        # Pass params to read_data_in_chunks if provided
        for df_chunk in sqlserver_conn.read_data_in_chunks(query, chunk_size, params=params):
            success_count, record_count, chunk_tracked_values, error_count = process_dataframe_chunk(
                df_chunk=df_chunk,
                model=model,
                id_field=id_field,
                batch_size=batch_size,
                additional_processing=additional_processing,
                job_tracker=job_tracker
            )

            total_success_count += success_count
            total_record_count += record_count
            total_error_count += error_count

            if tracking_field and chunk_tracked_values:
                successful_tracked_values.update(chunk_tracked_values)

        logger.info(f"Sync summary: {total_success_count} records successfully synced, {total_error_count} errors")

        if tracking_field and successful_tracked_values:
            tracked_list = list(successful_tracked_values)
            logger.info(f"Successfully synced {tracking_field} values: {tracked_list}")
            return total_success_count, tracked_list

        return total_success_count, list(successful_tracked_values)

    except Exception as e:
        logger.error(f"Error during sync operation: {e}")
        raise


def get_latest_value_cnt_from_target(model, field_name: str, condition: Optional[Dict] = None) -> Optional[tuple]:
    """Get the latest value for a field from the target Django model, and the count of records.

    Args:
        model: Django model
        field_name: Field to get the latest value for
        condition: Optional filter condition as dict

    Returns:
        Latest value or None if not found
    """
    try:
        query = model.objects
        if condition:
            query = query.filter(**condition)

        latest_value = query.order_by(f'-{field_name}').values_list(field_name, flat=True).first()
        count = query.count() if query.exists() else 0

        if latest_value:
            logger.debug(f"Latest count in local database: {count}")
        else:
            logger.debug("No existing data found in local database.")

        return latest_value, count
    except Exception as e:
        logger.error(f"Error getting latest value from {model.__name__}: {e}")
        raise


def get_distinct_value_from_target(model, field_name: str, condition: Optional[Dict] = None) -> List[str]:
    """Get distinct values for a field from the target Django model.

    Args:
        model: Django model
        field_name: Field to get distinct values for
        condition: Optional filter condition as dict

    Returns:
        List of distinct values
    """
    try:
        query = model.objects
        if condition:
            query = query.filter(**condition)

        distinct_values = query.values_list(field_name, flat=True).distinct().order_by(f'-{field_name}')

        if distinct_values:
            logger.info(f"Distinct {field_name} in local database: {distinct_values}")
        else:
            logger.info(f"No existing {field_name} in local database.")

        return distinct_values
    except Exception as e:
        logger.error(f"Error getting distinct values from {model.__name__}: {e}")
        raise
