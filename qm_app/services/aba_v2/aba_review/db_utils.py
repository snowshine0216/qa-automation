from typing import List, Optional
from asgiref.sync import sync_to_async
import sys
import os
import django
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from django.db import connection
from qm_app.models.aba_models import ABATestAnalysis
from qm_app.models.aba_review_models import ABAReviewSummary, ABAReviewDetail
from qm_app.services.aba_v2.aba_review.models import TestAnalysisReviewData, TestAnalysisReviewSummary
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set, safe_cache_delete
import logging

logger = logging.getLogger(__name__)


@sync_to_async
def get_review_summary_data_by_build_number(build_number: str) -> List[TestAnalysisReviewSummary]:
    """
    Get review summary data by build number from ABAReviewSummary table.
    Uses caching to improve performance.

    Args:
        build_number: The build number to filter by

    Returns:
        List of TestAnalysisReviewSummary objects
    """
    # Create cache key
    cache_key = f"aba_review_summary:{build_number}"

    # Try to get from cache first
    cached_data = safe_cache_get(cache_key)
    if cached_data is not None:
        logger.debug(f"Cache hit for review summary build {build_number}")
        return cached_data

    logger.debug(f"Cache miss for review summary build {build_number}, fetching from database")

    # Cache miss - fetch from database
    summaries = ABAReviewSummary.objects.filter(build_number=build_number).order_by('-create_time_stamp')

    result = [
        TestAnalysisReviewSummary(
            build_number=summary.build_number,
            total_cnt=summary.total_cnt or 0,
            no_review_cnt=summary.no_review_cnt or 0,
            tp_cnt=summary.tp_cnt or 0,
            fp_cnt=summary.fp_cnt or 0,
            fn_cnt=summary.fn_cnt or 0,
            tn_cnt=summary.tn_cnt or 0,
            match_tp_cnt=summary.match_tp_cnt or 0,
            match_fp_cnt=summary.match_fp_cnt or 0,
            match_fn_cnt=summary.match_fn_cnt or 0,
            match_tn_cnt=summary.match_tn_cnt or 0,
            similar_tp_cnt=summary.similar_tp_cnt or 0,
            similar_fp_cnt=summary.similar_fp_cnt or 0,
            similar_fn_cnt=summary.similar_fn_cnt or 0,
            similar_tn_cnt=summary.similar_tn_cnt or 0,
        )
        for summary in summaries
    ]

    # Cache the result if we have data (cache for 1 hour = 3600 seconds)
    if result:
        cache_success = safe_cache_set(cache_key, result, timeout=3600)
        if cache_success:
            logger.debug(f"Cached review summary for build {build_number}")
        else:
            logger.warning(f"Failed to cache review summary for build {build_number}")

    return result


@sync_to_async
def get_review_detail_data_by_build_number(build_number: str) -> List[TestAnalysisReviewData]:
    """
    Get review detail data by build number from ABAReviewDetail table.
    Joins with ABALUAnalysis table to get analysis_note_title and lu_analysis_note_title.
    Uses caching to improve performance.

    Args:
        build_number: The build number to filter by

    Returns:
        List of TestAnalysisReviewData objects
    """
    # Create cache key
    cache_key = f"aba_review_detail_v2:{build_number}"

    # Try to get from cache first
    cached_data = safe_cache_get(cache_key)
    if cached_data is not None:
        logger.debug(f"Cache hit for review detail build {build_number}")
        return cached_data

    logger.debug(f"Cache miss for review detail build {build_number}, fetching from database")

    # Cache miss - fetch from database
    from django.db.models import OuterRef, Subquery
    from qm_app.models.aba_models import ABALUAnalysis

    # Create subqueries to get note titles from ABALUAnalysis
    # Note: actual_category_id and expected_category_id already exist on the model
    actual_note_title_subquery = ABALUAnalysis.objects.filter(
        note_id=OuterRef('actual_note_id')
    ).values('note_title')[:1]

    expected_note_title_subquery = ABALUAnalysis.objects.filter(
        note_id=OuterRef('expected_note_id')
    ).values('note_title')[:1]

    # Query with annotations for the note titles only (category_ids are already model fields)
    details = ABAReviewDetail.objects.filter(
        build_number=build_number
    ).annotate(
        actual_note_title=Subquery(actual_note_title_subquery),
        expected_note_title=Subquery(expected_note_title_subquery)
    ).order_by('-create_time_stamp')

    result = [
        TestAnalysisReviewData(
            id=detail.id,
            test_id=detail.test_id or 0,
            test_result_id=detail.test_result_id or 0,
            test_name=detail.test_name,
            note_source=detail.note_source,
            actual_note_id=detail.actual_note_id,
            actual_note_title=detail.actual_note_title,
            actual_category_id=detail.actual_category_id,
            expected_note_id=detail.expected_note_id,
            expected_note_title=detail.expected_note_title,
            expected_category_id=detail.expected_category_id,
            build_number=detail.build_number,
            level_id=detail.level_id,
            reason=getattr(detail, 'reason', None),
            failure_type=detail.failure_type
        )
        for detail in details
    ]

    # Cache the result if we have data (cache for 30 minutes = 1800 seconds)
    # Detail data might be larger, so shorter cache time
    if result:
        cache_success = safe_cache_set(cache_key, result, timeout=1800)
        if cache_success:
            logger.debug(f"Cached review detail for build {build_number} ({len(result)} records)")
        else:
            logger.warning(f"Failed to cache review detail for build {build_number}")

    return result


async def get_test_analysis_review_data_async(build_number: str) -> List[TestAnalysisReviewData]:
    """
    Get test analysis review data by build number.

    This function executes a join query across ABATestAnalysis, ABATestResult,
    and ABALUAnalysis tables to retrieve review data.

    Args:
        build_number: The build number to filter by

    Returns:
        List of TestAnalysisReviewData objects containing the joined data
    """

    def _execute_query():
        # Use raw SQL to handle the complex joins with table aliases
        query = """
        SELECT
            a.id,
            a.test_id,
            a.test_result_id,
            a.note_id,
            a.build_number,
            a.level_id,
            a.failure_type,
            a.note_source,
            b.test_name,
            b.concatenated_notes,
            c.note_title as lu_analysis_note_title,
            c.category_id as expected_category_id,
            actual_lu.category_id as actual_category_id
        FROM
            qm_app_aba_testanalysis AS a
        LEFT JOIN
            qm_app_aba_testresult AS b
            ON a.test_result_id = b.test_result_id
        LEFT JOIN
            qm_app_aba_lu_analysis AS c
            ON b.concatenated_notes = c.note_id
        LEFT JOIN
            qm_app_aba_lu_analysis AS actual_lu
            ON a.note_id = actual_lu.note_id
        WHERE
            a.build_number = %s
        ORDER BY a.test_result_id ASC
        """

        with connection.cursor() as cursor:
            cursor.execute(query, [build_number])
            rows = cursor.fetchall()

            # Convert rows to objects with proper attribute access
            results = []
            for row in rows:
                class QueryResult:
                    def __init__(self, row_data):
                        (self.id, self.test_id, self.test_result_id, self.note_id,
                         self.build_number, self.level_id, self.failure_type, self.note_source,
                         self.test_name, self.concatenated_notes, self.lu_analysis_note_title,
                         self.expected_category_id, self.actual_category_id) = row_data

                results.append(QueryResult(row))

            return results

    def _convert_to_review_data():
        # Convert the results to TestAnalysisReviewData objects
        results = _execute_query()
        return [
            TestAnalysisReviewData(
                id=None,
                test_id=result.test_id,
                test_result_id=result.test_result_id or 0,
                test_name=result.test_name,
                note_source=result.note_source,
                actual_note_id=result.note_id,
                actual_note_title=None,  # Not available in this query
                actual_category_id=result.actual_category_id,
                expected_note_id=result.concatenated_notes,
                expected_note_title=result.lu_analysis_note_title,
                expected_category_id=result.expected_category_id,
                build_number=result.build_number,
                level_id=result.level_id,
                reason=None,  # Not available in this query
                failure_type=result.failure_type
            )
            for result in results
        ]

    return await sync_to_async(_convert_to_review_data)()


@sync_to_async
def update_reason_by_id(id: int, reason: str, build_number: Optional[str] = None) -> bool:
    """
    Update the reason for a test result in ABAReviewDetail table.

    Args:
        test_result_id: The test result ID to update
        reason: The reason text to save
        build_number: Optional build number for cache invalidation

    Returns:
        bool: True if update was successful, False otherwise
    """
    try:
        # Update the reason in ABAReviewDetail table
        updated_count = ABAReviewDetail.objects.filter(
            id=id
        ).update(reason=reason)

        if updated_count > 0:
            logger.info(f"Updated reason for id {id}: '{reason}'")

            # Invalidate cache for the build if build_number is provided
            if build_number:
                cache_key = f"aba_review_detail_v2:{build_number}"
                safe_cache_delete(cache_key)
                logger.debug(f"Invalidated cache for build {build_number} after reason update")

            return True
        else:
            logger.warning(f"No records found to update for id {id}")
            return False

    except Exception as e:
        logger.error(f"Error updating reason for id {id}: {str(e)}")
        return False


@sync_to_async
def get_reason_by_id(id: int) -> str:
    """
    Get the reason for a test result from ABAReviewDetail table.

    Args:
        test_result_id: The test result ID to lookup

    Returns:
        str: The reason text, or empty string if not found
    """
    try:
        # Get the reason from ABAReviewDetail table
        detail = ABAReviewDetail.objects.filter(
            id=id
        ).values('reason').first()

        if detail and detail['reason']:
            return detail['reason']
        else:
            return ""

    except Exception as e:
        logger.error(f"Error getting reason for id {id}: {str(e)}")
        return ""


@sync_to_async
def get_all_reasons_by_build_number(build_number: str) -> dict:
    """
    Get all reasons for test results in a build from ABAReviewDetail table.

    Args:
        build_number: The build number to filter by

    Returns:
        dict: Dictionary mapping id to reason
    """
    try:
        # Get all reasons for the build
        details = ABAReviewDetail.objects.filter(
            build_number=build_number
        ).values('id', 'reason')

        # Create a dictionary mapping id to reason
        reasons_dict = {}
        for detail in details:
            record_id = detail['id']
            reason = detail['reason'] or ""
            if record_id:
                reasons_dict[record_id] = reason

        logger.debug(f"Retrieved {len(reasons_dict)} reasons for build {build_number}")
        return reasons_dict

    except Exception as e:
        logger.error(f"Error getting reasons for build {build_number}: {str(e)}")
        return {}


@sync_to_async
def get_distinct_build_numbers(limit: int = 50) -> List[str]:
    """
    Get distinct build numbers from ABATestAnalysisSummary table.
    Uses caching to improve performance.

    Args:
        limit: Maximum number of builds to return (default: 50)

    Returns:
        List of build numbers sorted by descending order
    """
    # Create cache key based on limit
    cache_key = f"aba_distinct_builds:{limit}"

    # Try to get from cache first
    cached_data = safe_cache_get(cache_key)
    if cached_data is not None:
        logger.debug(f"Cache hit for distinct builds (limit: {limit})")
        return cached_data

    logger.debug(f"Cache miss for distinct builds (limit: {limit}), fetching from database")

    try:
        # Import here to avoid circular import issues
        from qm_app.models.aba_models import ABATestAnalysisSummary

        # Get distinct build numbers
        distinct_builds = list(
            ABATestAnalysisSummary.objects.values_list('build_number', flat=True)
            .distinct()
            .order_by('-build_number')[:limit]
        )

        # Cache the result if we have data (cache for 15 minutes = 900 seconds)
        if distinct_builds:
            cache_success = safe_cache_set(cache_key, distinct_builds, timeout=900)
            if cache_success:
                logger.debug(f"Cached {len(distinct_builds)} distinct builds")
            else:
                logger.warning("Failed to cache distinct builds")

        return distinct_builds

    except Exception as e:
        logger.error(f"Error getting distinct build numbers: {str(e)}")
        return []
