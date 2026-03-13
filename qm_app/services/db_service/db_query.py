import os
from typing import Dict, List, Optional
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from django.db.models import F
from qm_app.models.aba_models import ABALUAnalysis, ABATestResult, ABATestAnalysis
from qm_app.utils.logger import app_logger as logger


def get_db_results_by_filters(filters=None, base_query=None, exclude_filters=None):
    """
    Highly flexible query builder with customizable filters

    Args:
        filters: Dict of filter conditions or callable that modifies a queryset
        base_query: Optional starting queryset (if None, uses ABATestResult.objects)
        exclude_filters: Dict or callable for exclude conditions (overrides defaults)

    Returns:
        Django queryset with applied filters
    """
    # Start with the base query or all ABATestResult objects
    queryset = base_query if base_query is not None else ABATestResult.objects

    # Apply exclude conditions if provided, otherwise use defaults
    if exclude_filters is not None:
        if callable(exclude_filters):
            queryset = exclude_filters(queryset)
        elif isinstance(exclude_filters, dict):
            queryset = queryset.exclude(**exclude_filters)
    # Apply custom filters if provided
    if filters:
        if callable(filters):
            # If filters is a function, call it with the queryset
            queryset = filters(queryset)
        elif isinstance(filters, dict):
            # If filters is a dict, apply each filter
            queryset = queryset.filter(**filters)

    return queryset

# Add a helper to specifically include passed results


def with_min_build(build_number):
    """
    Returns a function that filters by minimum build number

    Args:
        build_number: The minimum build number (exclusive)

    Returns:
        Function that adds the filter to a queryset
    """
    def filter_func(queryset):
        return queryset.filter(build_number__gt=build_number)
    return filter_func


def with_build_number(build_number):
    """
    Returns a function that filters by exact build number

    Args:
        build_number: The exact build number to match

    Returns:
        Function that adds the filter to a queryset
    """
    def filter_func(queryset):
        return queryset.filter(build_number=build_number)
    return filter_func


def with_level_id(level_ids=[8, 3, 67, 66]):
    """
    Returns a function that filters by exact level_id
    """
    def filter_func(queryset):
        return queryset.filter(level_id__in=level_ids)
    return filter_func


def without_empty_planned_tests():
    """
    Returns a function that filters by empty planned_test_results
    """
    def filter_func(queryset):
        return queryset.filter(planned_tests__isnull=False)
    return filter_func


def with_test_id(test_id):
    """
    Returns a function that filters by exact test_id
    """
    def filter_func(queryset):
        return queryset.filter(test_id=test_id)
    return filter_func


def with_empty_notes():
    """
    Returns a function that filters by empty notes

    Returns:
        Function that adds the filter to a queryset
    """
    def filter_func(queryset):
        return queryset.filter(
            concatenated_notes__isnull=False,
            # note_title__isnull=True,
            # note_description__isnull=True,
            build_number__gt='11.5.0300.0020'
        )
    return filter_func


def with_empty_failure_category():
    """
    Returns a function that filters by empty failure_category
    """
    def filter_func(queryset):
        return queryset.filter(failure_category__isnull=True)
    return filter_func


def exclude_zero_record_and_passed():
    """
    Returns a function that excludes level_id=41 and result_type='Passed'

    Returns:
        Function that adds the filter to a queryset
    """
    def filter_func(queryset):
        return queryset.exclude(
            result_type_id=10,
        ).filter(
            tot_nbr__gt=0
        )
    return filter_func


def exclude_passed():
    """
    Returns a function that excludes level_id=41 and result_type='Passed'
    """
    def filter_func(queryset):
        return queryset.exclude(result_type_id=10)
    return filter_func


def filter_not_run_or_zero():
    """
    Returns a function that filters by not_run OR zero total number
    Matches SQL: (tot_nbr = 0 or (tot_nbr_failed >= tot_nbr and tot_nbr > 1)) and result_type_id != 10
    updated: only count tot_nbr = 0 or tot_nbr_failed == tot_nbr and tot_nbr > 1
    """
    def filter_func(queryset):
        from django.db.models import Q
        return queryset.filter(
            Q(tot_nbr=0) | Q(tot_nbr_failed=F('tot_nbr'), tot_nbr__gt=1),
            start_time__isnull=False
        ).exclude(
            result_type_id=10,
        )
    return filter_func


def exclude_not_run():
    """
    Returns a function that excludes not_run results
    """
    def filter_func(queryset):
        from django.db.models import Q
        return queryset.exclude(
            Q(tot_nbr=0) | Q(tot_nbr_failed__gte=F('tot_nbr') - 1, tot_nbr__gt=1)
        )
    return filter_func


def with_consolidate_status(consolidate_status):
    """
    Returns a function that filters by consolidate_status
    """
    def filter_func(queryset):
        return queryset.filter(consolidate_status=consolidate_status)
    return filter_func


def exclude_existing_testanalysis_results(build_number, consolidate_status=None):
    """
    Returns a function that excludes test_result_ids that already exist in ABATestAnalysis table
    for the given build_number and consolidate_status

    Args:
        build_number: The build number to check
        consolidate_status: The consolidate status to check (optional)

    Returns:
        Function that adds the filter to a queryset
    """
    def filter_func(queryset):
        # Get existing test_result_ids from ABATestAnalysis table
        analysis_filter = {'build_number': build_number}
        if consolidate_status is not None:
            analysis_filter['consolidate_status'] = consolidate_status

        existing_test_result_ids = ABATestAnalysis.objects.filter(
            **analysis_filter
        ).values_list('test_result_id', flat=True)

        # Exclude these test_result_ids from the queryset
        return queryset.exclude(test_result_id__in=existing_test_result_ids)
    return filter_func

# Function to compose multiple filter functions


def exclude_existing_failure_type_filter():
    """
    Returns a function that excludes existing failure type
    """
    def filter_func(queryset):
        return queryset.exclude(failure_type__isnull=False)
    return filter_func


def compose_filters(*filter_funcs):
    """
    Compose multiple filter functions into a single function

    Args:
        *filter_funcs: One or more filter functions to compose

    Returns:
        Function that applies all the filters in sequence
    """
    def composed(queryset):
        for filter_func in filter_funcs:
            queryset = filter_func(queryset)
        return queryset
    return composed

# Complete function for the specific query used in result_process_update.py


def get_notes_needing_processing_to_db(build_number=None):
    """
    Get test results that need note processing, matching the query:
    - Exclude level_id=41 and result_type='Passed'
    - Include build_number > min_build
    - Include empty note_title and note_description but has concatenated_notes

    Args:
        min_build: Minimum build number (default: '11.4.1200.0031')
# The code snippet `logger.debug("[DEBUG] SQL Query:", queryset.query)` is used to print the actual
# SQL query being executed by the Django queryset for debugging purposes. This can be helpful in
# understanding and troubleshooting the database queries being generated by Django ORM. The
# `queryset.query` attribute provides access to the raw SQL query that will be executed when the
# queryset is evaluated. By logging this information, developers can inspect the generated SQL query
# and analyze its structure, performance, and correctness during development and debugging
# processes.

    Returns:
        Function that returns a filtered queryset
    """
    if build_number is not None:
        return compose_filters(
            exclude_zero_record_and_passed(),
            with_empty_notes(),
            with_level_id(),
            with_build_number(build_number)
        )
    return compose_filters(
        exclude_zero_record_and_passed(),
        with_empty_notes(),
        with_level_id()
    )


def get_results_to_analyze(build_number, consolidate_status=None):
    """
    Get test results that need analysis, matching the query:
    - Exclude level_id=41 and result_type='Passed'
    - Include build_number = build_number
    - Include empty note_title and note_description but has concatenated_notes
    - Exclude test_result_ids that already exist in ABATestAnalysis table
    - Exclude not_run results
    """
    base_filters = [
        exclude_zero_record_and_passed(),
        with_build_number(build_number),
        with_level_id(),
        exclude_existing_testanalysis_results(build_number, consolidate_status),
        exclude_not_run()
    ]
    if consolidate_status is None:
        return compose_filters(*base_filters)
    else:
        return compose_filters(*base_filters, with_consolidate_status(consolidate_status))


def get_results_not_run(build_number, consolidate_status=None):
    """
    Get test results that are not run, matching the query:
    - Include build_number = build_number
    - Include level_id in [8, 3, 67, 66]
    - Include not_run results: (tot_nbr = 0 or tot_nbr_failed >= tot_nbr - 1) and result_type_id != 10
    - For each test_id (same level, same os, same build_number), return distinct results (max test_result_id if duplicated)
    - Exclude test_ids that have other results with tot_nbr > 0 in the same group
    """
    base_filters = [
        with_build_number(build_number),
        with_level_id(),
        filter_not_run_or_zero(),
        # exclude_zero_record_and_passed(),
        # with_distinct_test_ids(),
        # exclude_test_ids_with_executed_results()
        exclude_existing_testanalysis_results(build_number, consolidate_status)
    ]
    if consolidate_status is None:
        return compose_filters(*base_filters)
    else:
        return compose_filters(*base_filters, with_consolidate_status(consolidate_status))


def get_results_to_prepare_history(build_number, consolidate_status=None):
    """
    Get test results that need to prepare history records, matching the query:
    - Exclude level_id=41 and result_type='Passed'
    - Include build_number = build_number
    - Include empty note_title and note_description but has concatenated_notes
    """
    return compose_filters(
        exclude_zero_record_and_passed(),
        with_build_number(build_number),
        with_level_id(),

    )


def get_existing_analysis_results(build_number, consolidate_status=None, use_empty_failure_category=False, exclude_existing_failure_type=True):
    """
    Get existing analysis results, matching the query:
    - Include build_number = build_number
    - Include level_id in [8, 3, 67, 66]
    """
    base_filters = [
        with_build_number(build_number),
        with_level_id()
    ]
    if use_empty_failure_category:
        base_filters.append(with_empty_failure_category())
    if consolidate_status is not None:
        base_filters.append(with_consolidate_status(consolidate_status))
    if exclude_existing_failure_type:
        base_filters.append(exclude_existing_failure_type_filter())
    return compose_filters(*base_filters)


def get_build_results(build_number, consolidate_status=None):
    """
    Get build results, matching the query:
    - Include build_number = build_number
    - Include level_id in [8, 3, 67, 66]
    """
    base_filters = [
        with_build_number(build_number),
        with_level_id(),
        without_empty_planned_tests()
    ]
    if consolidate_status is not None:
        base_filters.append(with_consolidate_status(consolidate_status))
    return compose_filters(*base_filters)


def get_latest_value_cnt(model, field_name: str, condition: Dict) -> tuple:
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


def get_distinct_value(model, field_name: str, condition: Optional[Dict] = None) -> List[str]:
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


def get_existing_analysis_result_v2(build_number, consolidate_status=None, use_empty_failure_category=False):
    """
    Get existing analysis results with lu_analysis data, matching the query:
    - Include build_number = build_number
    - Include level_id in [8, 3, 67, 66]
    - Left join with ABALUAnalysis to get note_title, category_id, reason from lu_analysis table
    - For each test_name, only include one result per unique category_id (but preserve multiple test_result_ids for same note_id)

    Returns:
        QuerySet with additional fields from ABALUAnalysis: lu_note_title, lu_category_id, lu_reason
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

    # Apply the base filters
    base_filters = [
        with_build_number(build_number),
        with_level_id()
    ]
    if use_empty_failure_category:
        base_filters.append(with_empty_failure_category())
    if consolidate_status is not None:
        base_filters.append(with_consolidate_status(consolidate_status))

    filter_func = compose_filters(*base_filters)

    # Return a function that don't filter duplicate
    def annotated_filter_func(queryset):
        return filter_func(queryset).annotate(
            lu_note_title=Subquery(lu_note_title),
            lu_category_id=Subquery(lu_category_id),
            lu_reason=Subquery(lu_reason)
        ).order_by('test_name', 'lu_category_id')

    # # Return a function that applies filters and annotations
    # def annotated_filter_func_distinct(queryset):
    #     filtered_queryset = filter_func(queryset).annotate(
    #         lu_note_title=Subquery(lu_note_title),
    #         lu_category_id=Subquery(lu_category_id),
    #         lu_reason=Subquery(lu_reason)
    #     )

    #     # Use window function to assign row numbers within each (test_name, lu_category_id) group
    #     # Order by note_id to ensure consistent selection when multiple note_ids have same category_id
    #     annotated_queryset = filtered_queryset.annotate(
    #         rn=Window(
    #             expression=RowNumber(),
    #             partition_by=[F('test_result_id'), F('lu_category_id')],
    #             order_by='note_id'
    #         )
    #     )

    #     # Only keep the first record in each (test_name, lu_category_id) group
    #     # This preserves multiple test_result_ids for the same note_id while deduplicating by category_id
    #     return annotated_queryset.filter(rn=1).order_by('test_name', 'lu_category_id')
    #     # return annotated_queryset.order_by('test_name', 'lu_category_id') # do not filter duplicate

    return annotated_filter_func


def exclude_existing_note_ids():
    def filter_func(queryset):
        from django.db.models import Q

        existing_note_ids = set(ABALUAnalysis.objects.all().values_list('note_id', flat=True))

        # Build a complex Q object to exclude records where ALL individual notes already exist
        exclude_conditions = Q()

        for result in queryset:
            concatenated_notes = result.concatenated_notes
            if concatenated_notes:
                # Split the concatenated notes
                individual_notes = [note.strip() for note in concatenated_notes.split(',') if note.strip()]

                # If ALL individual notes exist in ABALUAnalysis, exclude this record
                if individual_notes and all(note in existing_note_ids for note in individual_notes):
                    exclude_conditions |= Q(test_result_id=result.test_result_id)

        return queryset.exclude(exclude_conditions)
    return filter_func


def get_notes_needs_saving_to_db(build_number=None):
    """
    Get test results that need note processing, matching the query:
    - Exclude level_id=41 and result_type='Passed'
    - Include build_number > min_build
    - exclude note ids existing in lu_analysis table

    Args:
        min_build: Minimum build number (default: '11.4.1200.0031')

    Returns:
        Function that returns a filtered queryset
    """
    if build_number is not None:
        return compose_filters(
            exclude_zero_record_and_passed(),
            with_empty_notes(),
            with_level_id(),
            with_build_number(build_number),
            exclude_existing_note_ids()
        )
    return compose_filters(
        exclude_zero_record_and_passed(),
        with_empty_notes(),
        with_level_id(),
        exclude_existing_note_ids()
    )


def with_save_value_to_chroma(save_value=0):
    def filter_func(queryset):
        return queryset.filter(save_to_chroma=save_value)
    return filter_func


def exclude_save_value_to_chroma():
    def filter_func(queryset):
        return queryset.exclude(save_to_chroma=1)
    return filter_func


def get_results_needs_saving_logs_to_chroma(build_number=None, save_value=0, exclude=True):
    """
    Get test results that need note processing, matching the query:
    - Exclude level_id=41 and result_type='Passed'
    - Include build_number > min_build
    - Include empty note_title and note_description but has concatenated_notes

    Args:
        min_build: Minimum build number (default: '11.4.1200.0031')

    Returns:
        Function that returns a filtered queryset
    """

    base_filters = [
        # exclude_zero_record_and_passed(),
        exclude_passed(),
        with_empty_notes(),
        with_level_id(),
        # default is exclude save_to_chroma=1, so that both not saved and saved failed will be included
        # the exception is that when debugging, we want to check specific save_to_chroma value
        exclude_save_value_to_chroma() if exclude else with_save_value_to_chroma(save_value=save_value)
    ]
    if build_number is not None:
        base_filters.append(with_build_number(build_number))
    return compose_filters(*base_filters)


def with_save_value_to_log(save_value=0):
    def filter_func(queryset):
        return queryset.filter(save_to_log=save_value)
    return filter_func


def with_distinct_result_links():
    """
    Returns a function that filters to get only test_result_ids with distinct result_links.
    For each unique result_link, it will return the test_result with the highest test_result_id.

    Returns:
        Function that adds the distinct filter to a queryset
    """
    def filter_func(queryset):
        from django.db.models import Max

        # Get the maximum test_result_id for each distinct result_link
        max_ids_per_link = queryset.values('result_link').annotate(
            max_test_result_id=Max('test_result_id')
        ).values_list('max_test_result_id', flat=True)

        # Filter to only include records with those maximum test_result_ids
        return queryset.filter(test_result_id__in=max_ids_per_link)

    return filter_func


def with_distinct_test_ids():
    """
    Returns a function that filters to get only test_result_ids with distinct test_ids.
    For each unique combination of (test_id, level_id, os, build_number),
    it will return the test_result with the highest test_result_id.

    Returns:
        Function that adds the distinct filter to a queryset
    """
    def filter_func(queryset):
        from django.db.models import Max

        # Get the maximum test_result_id for each distinct (test_id, level_id, os, build_number)
        max_ids_per_test = queryset.values('test_id', 'level_id', 'os', 'build_number').annotate(
            max_test_result_id=Max('test_result_id')
        ).values_list('max_test_result_id', flat=True)

        # Filter to only include records with those maximum test_result_ids
        return queryset.filter(test_result_id__in=max_ids_per_test)

    return filter_func


def exclude_test_ids_with_executed_results():
    """
    Returns a function that excludes test_ids that have other results with tot_nbr > 0
    in the same (test_id, level_id, os, build_number) group.

    Returns:
        Function that adds the exclusion filter to a queryset
    """
    def filter_func(queryset):
        from django.db.models import Exists, OuterRef

        # Find test_ids that have other results with tot_nbr > 0 in the same group
        has_passed_results = ABATestResult.objects.filter(
            test_id=OuterRef('test_id'),
            level_id=OuterRef('level_id'),
            os=OuterRef('os'),
            build_number=OuterRef('build_number'),
            tot_nbr__gt=0
        )

        # Exclude test_result_ids where there are other results with tot_nbr > 0
        return queryset.exclude(Exists(has_passed_results))

    return filter_func


def get_results_needs_saving_logs_to_db(build_number=None, save_value=0):
    """
    Get test results that need log saving to database with distinct result_links.
    Only returns test_result_ids with unique result_links (highest test_result_id per link).

    Args:
        build_number: Specific build number to filter by (optional)
        save_value: Save status value to filter by (default: 0)

    Returns:
        Function that returns a filtered queryset with distinct result_links
    """
    base_filters = [
        exclude_zero_record_and_passed(),
        with_level_id(),
        with_save_value_to_log(save_value=save_value),
        with_distinct_result_links()  # Add distinct result_links filter
    ]
    if build_number is not None:
        base_filters.append(with_build_number(build_number))
    return compose_filters(*base_filters)
