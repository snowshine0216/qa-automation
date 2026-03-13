import os
from pathlib import Path
import sys
from typing import List
from asgiref.sync import sync_to_async
import django
import asyncio


sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.models.aba_models import ABATestAnalysis
from qm_app.services.db_service.db_query import get_db_results_by_filters, get_existing_analysis_results
from qm_app.utils.helper import compare_build_number, get_attr
from qm_app.utils.logger import app_logger as logger
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set


# 1: new failure
# 2: recurring failure
# 3: similar recurring failure
# 4. not run


class AnalyzeHistory():
    """
    Categorize the result of a build
    we need to:
    1. get the test results of the build from testanalysis table
    2. analyze the failure type of each test result per note_build_number and store to db (1: new failure, 2: recurring failure 3. similar recurring failure)


    Args:
        build_number: the build number to categorize
    Returns:
        None
    """

    def __init__(self, build_number, use_existing_analysis=False, consolidate_status=0, cache_key_prefix='aba_categorize_result_v1', exclude_existing_failure_type=True):
        self.build_number = build_number
        self.use_existing_analysis = use_existing_analysis
        self.consolidate_status = consolidate_status
        self.cache_key_prefix = cache_key_prefix
        self.batch_size = 10
        self.cache_ttl = 7200
        self.exclude_existing_failure_type = exclude_existing_failure_type

    @sync_to_async
    def _get_model_records_to_analyze(self) -> List[ABATestAnalysis]:
        """
        Get test analysis model records from testanalysis table
        """
        return list(get_db_results_by_filters(
            filters=get_existing_analysis_results(build_number=self.build_number, consolidate_status=self.consolidate_status, exclude_existing_failure_type=self.exclude_existing_failure_type),
            # filters=get_existing_analysis_results(build_number=self.build_number, consolidate_status=self.consolidate_status),
            base_query=ABATestAnalysis.objects
        ).order_by('-test_name'))

    @sync_to_async
    def _get_test_results_by_test_result_id(self, test_result_id: int) -> List[ABATestAnalysis]:
        """
        Get test results by test_result_id - returns all matching records
        """
        test_results = []
        for test_result in ABATestAnalysis.objects.filter(test_result_id=test_result_id):
            test_results.append(test_result)
        return test_results

    async def _check_failure_type(self, record: dict) -> int:
        """
        Check the failure type of a test result by note_build_number / note_source
        """
        if get_attr(record, 'note_build_number', None):
            note_source = get_attr(record, 'note_source', None)
            if 'similar' in note_source:
                return 3
            # if compare_build_number(self.build_number, get_attr(record, 'note_build_number', None), 50):  # it's a recurring failure
            #     # if 'exact' in note_source or ('history' in note_source and 'similar' not in note_source):
            #     return 2
            else:
                return 2  # history recurring failure
        return 1

    async def _process_single_record(self, record: ABATestAnalysis):
        """
        Process a single record to determine its failure type
        Returns tuple: (record, should_update, was_cached, was_skipped)
        """
        # Check if failure_type is None
        if record.failure_type is not None and self.exclude_existing_failure_type:
            logger.debug(f"Failure type is not None for test result {record.test_result_id}, skipping analysis")
            return record, False, False, True

        # Generate cache key for this specific test result
        cache_key = f"{self.cache_key_prefix}_failure_type_{record.test_result_id}"
        cached_failure_type = None
        # Check cache for this specific test result
        if self.use_existing_analysis:
            cached_failure_type = await sync_to_async(safe_cache_get)(cache_key)
        if cached_failure_type is not None:
            # # Use cached result
            record.failure_type = cached_failure_type
            return record, True, True, False
        else:
            # Convert model instance to dict for _check_failure_type function
            record_dict = {
                'note_build_number': record.note_build_number,
                'note_source': record.note_source,
                'test_result_id': record.test_result_id,
                'id': record.id,
            }

            # Use the _check_failure_type function
            record.failure_type = await self._check_failure_type(record_dict)

            # Cache the result for this specific test result
            await sync_to_async(safe_cache_set)(cache_key, record.failure_type, timeout=self.cache_ttl)
            return record, True, False, False

    async def _analyze_failure_type(self, debug=False):
        """
        Analyze the failure type of test results in bulk with individual caching using parallel processing
        """
        # Get the actual ABATestAnalysis model instances
        model_records_to_analyze = await self._get_model_records_to_analyze()

        if debug:
            results = await self._get_test_results_by_test_result_id(2282014)
            failure_types = [await self._check_failure_type(result) for result in results]
            print(f"Failure types: {failure_types}")
            return

        # Process all records in parallel
        tasks = [self._process_single_record(record) for record in model_records_to_analyze]
        results = await asyncio.gather(*tasks)

        # Collect statistics and records to update
        records_to_update = []
        skipped_count = 0
        cache_hits = 0
        cache_misses = 0

        for record, should_update, was_cached, was_skipped in results:
            if was_skipped:
                skipped_count += 1
            elif should_update:
                records_to_update.append(record)
                if was_cached:
                    cache_hits += 1
                else:
                    cache_misses += 1

        # Perform bulk update for all records that need updating
        if records_to_update:
            await ABATestAnalysis.objects.abulk_update(
                records_to_update,
                ['failure_type']
            )
            logger.info(f"Bulk updated failure types for {len(records_to_update)} records")

        if skipped_count > 0:
            logger.info(f"Skipped {skipped_count} records with failure_type not None")

        logger.info(f"Cache hits: {cache_hits}, Cache misses: {cache_misses}")
        logger.info(f"Completed failure type analysis for {len(records_to_update)} records")

    async def analyze_history(self, debug=False):
        """
        Categorize the notes from lu_analysis table
        """
        logger.info(f"Starting categorization for build {self.build_number} and consolidate_status {self.consolidate_status}")
        await self._analyze_failure_type(debug=debug)
        logger.info("Successfully analyzed failure types")
        logger.info(f"Categorization for build {self.build_number} and consolidate_status {self.consolidate_status} completed")
        # return results


if __name__ == "__main__":
    async def main():
        categorizer = AnalyzeHistory(build_number="11.5.0600.0135", use_existing_analysis=True, consolidate_status=0)
        await categorizer.analyze_history(debug=False)

    asyncio.run(main())
