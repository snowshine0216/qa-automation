"""
Example of how to update prepare_report_data.py to use the new ReportData class
This shows the key changes needed to leverage the existing functions from ReportDataBase
"""

import asyncio
from pathlib import Path
import sys
import os
import traceback
from typing import Any, Dict, List
import django
from asgiref.sync import sync_to_async


sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.models.aba_models import ABATestAnalysis, ABATestResult
from qm_app.utils.helper import get_attr
from qm_app.utils.logger import app_logger as aba_logger
from qm_app.services.aba_v2.aba_models.report_data import ReportData
from qm_app.services.db_service.db_operation import get_test_analysis_results, get_build_summary
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set

values_for_report = ['fullname', 'team_name', 'email', 'transversal', 'scrum_master', 'tot_nbr', 'tot_nbr_passed', 'tot_nbr_failed', 'tot_nbr_mismatched', 'os', 'scenario_groupname', 'result_link']


class PrepareReportData:
    """
    Updated class that uses the new ReportData instead of the old approach
    """

    def __init__(self, build_number: int, consolidate_status: int = 0):
        self.build_number = build_number
        self.consolidate_status = consolidate_status
        self.cache_key_prefix = 'v2'
        self.cache_ttl = 7200

    async def _batch_retrieve_extra_info(self, test_result_ids: List[int], values: List[str] = None) -> Dict[int, Dict[str, Any]]:
        """
        True batch retrieve extra info for test results
        """
        if not test_result_ids:
            return {}

        if values is None:
            values = values_for_report

        # Generate cache keys for all test_result_ids
        cache_keys = [f"extra_info_{test_result_id}_{'_'.join(values)}" for test_result_id in test_result_ids]
        cached_results = {}
        uncached_ids = []

        # Check cache for all test_result_ids
        for test_result_id, cache_key in zip(test_result_ids, cache_keys):
            cached_result = safe_cache_get(cache_key)
            if cached_result is not None:
                cached_results[test_result_id] = cached_result
            else:
                uncached_ids.append(test_result_id)

        aba_logger.debug(f"Cache hits: {len(cached_results)}, Cache misses: {len(uncached_ids)}")

        # Batch query for uncached test_result_ids
        extra_info_map = cached_results.copy()
        if uncached_ids:
            batch_results = await self._batch_query_extra_info(uncached_ids, values)

            # Cache the results and add to the map
            for test_result_id, result in batch_results.items():
                cache_key = f"extra_info_{test_result_id}_{'_'.join(values)}"
                safe_cache_set(cache_key, result, timeout=self.cache_ttl)
                extra_info_map[test_result_id] = result

        return extra_info_map

    async def _batch_get_result_links(self, note_result_ids: List[int]) -> Dict[int, str]:
        """
        True batch get result links for note results
        """
        if not note_result_ids:
            return {}

        # Filter out None values
        valid_ids = [rid for rid in note_result_ids if rid is not None]
        if not valid_ids:
            return {}

        result_links = await self._batch_query_result_links(valid_ids)
        return result_links

    @sync_to_async
    def _batch_query_extra_info(self, test_result_ids: List[int], values: List[str]) -> Dict[int, Dict[str, Any]]:
        """
        Synchronous batch query for extra info from ABATestResult table
        """
        try:
            aba_logger.debug(f"Batch querying extra info for {len(test_result_ids)} test results")

            # Single query to get all results
            results = ABATestResult.objects.filter(
                test_result_id__in=test_result_ids
            ).values('test_result_id', *values)

            # Convert to dictionary mapping test_result_id to result
            extra_info_map = {}
            for result in results:
                test_result_id = result.pop('test_result_id')
                extra_info_map[test_result_id] = result

            # Fill in missing test_result_ids with default values
            for test_result_id in test_result_ids:
                if test_result_id not in extra_info_map:
                    aba_logger.warning(f"No extra info found for test result {test_result_id}")
                    extra_info_map[test_result_id] = {field: None for field in values}

            aba_logger.debug(f"Successfully batch retrieved extra info for {len(test_result_ids)} test results")
            return extra_info_map

        except Exception as e:
            aba_logger.error(f"Error in batch query extra info: {str(e)}")
            # Return default values for all test_result_ids
            return {test_result_id: {field: None for field in values} for test_result_id in test_result_ids}

    @sync_to_async
    def _batch_query_result_links(self, note_result_ids: List[int]) -> Dict[int, str]:
        """
        Synchronous batch query for result links from ABATestResult table
        """
        try:
            aba_logger.debug(f"Batch querying result links for {len(note_result_ids)} note results")

            # Single query to get all result links
            results = ABATestResult.objects.filter(
                test_result_id__in=note_result_ids
            ).values('test_result_id', 'result_link')

            # Convert to dictionary mapping test_result_id to result_link
            result_links = {}
            for result in results:
                test_result_id = result['test_result_id']
                result_link = result['result_link']
                result_links[test_result_id] = result_link

            # Fill in missing note_result_ids with None
            for note_result_id in note_result_ids:
                if note_result_id not in result_links:
                    aba_logger.warning(f"No result link found for note result {note_result_id}")
                    result_links[note_result_id] = None

            aba_logger.debug(f"Successfully batch retrieved result links for {len(note_result_ids)} note results")
            return result_links

        except Exception as e:
            aba_logger.error(f"Error in batch query result links: {str(e)}")
            # Return None for all note_result_ids
            return {note_result_id: None for note_result_id in note_result_ids}

    @sync_to_async
    def _retrieve_extra_info(self, test_result_id: str, values: List[str] = None) -> Dict[str, Any]:
        """
        Synchronous version: Retrieve the log content and OS from db qm_app_aba_testresult.
        """
        try:
            aba_logger.debug(f"Retrieving extra info for test result {test_result_id}")
            extra_info = ABATestResult.objects.filter(
                test_result_id=test_result_id
            ).values(*values)

            cache_key = f"extra_info_{test_result_id}_{'_'.join(values)}"
            cached_result = safe_cache_get(cache_key)
            if cached_result is not None:
                aba_logger.debug(f"Using cached extra info for test result {test_result_id}")
                return cached_result

            if extra_info.exists():
                result = extra_info.first()  # Get the first item from the QuerySet
                aba_logger.debug(f"Retrieved extra info for test result {test_result_id}")
                safe_cache_set(cache_key, result, timeout=self.cache_ttl)
                return result
            else:
                aba_logger.warning(f"No extra info found for test result {test_result_id}")
                return {'log_data': None, 'os': None}

        except Exception as e:
            aba_logger.error(f"Error retrieving extra info for test result {test_result_id}: {str(e)}")
            aba_logger.debug(traceback.format_exc())
            return {'log_data': None, 'os': None}

    async def _categorize_result_data_with_new_approach(self, result_summary: List[ABATestAnalysis]) -> Dict:
        """
        New approach using ReportData class - replaces the old _categorize_result_data_by_failure_type
        """
        aba_logger.info(f"Creating ReportData with {len(result_summary)} test analysis results")

        # Create ReportData instance - this automatically processes all the data
        report_data = ReportData(result_summary)

        # Add extra info for each test result
        raw_data = report_data.get_report_data()

        # Collect all test_result_ids and note_result_ids from the data
        test_result_ids = set()
        note_result_ids = set()

        for level_data in raw_data.values():
            for failure_type_data in level_data.values():
                for test_data in failure_type_data.values():
                    for test_result in test_data:
                        test_result_id = get_attr(test_result, 'test_result_id', None)
                        note_result_id = get_attr(test_result, 'note_result_id', None)

                        if test_result_id:
                            test_result_ids.add(test_result_id)
                        if note_result_id:
                            note_result_ids.add(note_result_id)

        aba_logger.info(f"Batch processing extra info for {len(test_result_ids)} test results and {len(note_result_ids)} note results")

        # Batch retrieve all extra info and result links
        extra_info_map = await self._batch_retrieve_extra_info(list(test_result_ids), values_for_report)
        note_result_links = await self._batch_get_result_links(list(note_result_ids))

        # Apply the extra info to all test results
        for level_data in raw_data.values():
            for failure_type_data in level_data.values():
                for test_data in failure_type_data.values():
                    for test_result in test_data:
                        test_result_id = get_attr(test_result, 'test_result_id', None)
                        note_result_id = get_attr(test_result, 'note_result_id', None)

                        if test_result_id:
                            test_result.update(extra_info_map.get(test_result_id, {}))
                        if note_result_id:
                            test_result['note_result_link'] = note_result_links.get(note_result_id)

        aba_logger.info("Successfully added extra info to all test results")
        return raw_data

    async def prepare(self):
        """
        Updated prepare method using the new ReportData approach
        """
        try:
            from qm_app.utils.performance_monitor import DatabasePerformanceLogger

            # Monitor build summary retrieval performance
            with DatabasePerformanceLogger(f"get_build_summary_{self.build_number}", warn_threshold=2.0):
                aba_logger.info(f"Retrieving build summary for build {self.build_number} and consolidate_status {self.consolidate_status}")
                build_summary = await get_build_summary(build_number=self.build_number, consolidate_status=self.consolidate_status)
                aba_logger.info(f"Successfully retrieved {len(build_summary)} build summary")

            # Monitor test analysis results retrieval performance
            with DatabasePerformanceLogger(f"get_test_analysis_results_{self.build_number}", warn_threshold=5.0):
                aba_logger.info(f"Retrieving result summary for build {self.build_number} and consolidate_status {self.consolidate_status}")
                result_summary = await get_test_analysis_results(build_number=self.build_number, consolidate_status=self.consolidate_status)
                aba_logger.info(f"Successfully retrieved {len(result_summary)} result summary")

            # Monitor report data categorization performance
            with DatabasePerformanceLogger(f"categorize_result_data_{self.build_number}", warn_threshold=10.0):
                # NEW APPROACH: Use ReportData class
                report_data = await self._categorize_result_data_with_new_approach(result_summary)

            # # Get formatted report data with build summary - all in one step
            # formatted_report_data = report_data.get_formatted_report_with_build_summary(build_summary)

            # aba_logger.info(f"Successfully constructed report data for {len(formatted_report_data)} levels")
            # return formatted_report_data
            return build_summary, report_data

        except Exception as e:
            aba_logger.error(f"Error preparing report data: {str(e)}")
            raise


# Example usage:
async def main():
    """
    Example of how to use the new PrepareReportDataNew class
    """
    build_number = '11.5.0600.0094'
    consolidate_status = 1

    preparer = PrepareReportData(build_number, consolidate_status)
    build_summary, report_data = await preparer.prepare()

    # The report_data now has the expected structure:
    # {
    #   level_id: {
    #     'build_summary': {...},
    #     'new_failures': {...},
    #     'recurring_failures': {...},
    #     'recurring_similar_failures': {...}
    #   }
    # }

    # print(f"Generated report data for {len(report_data)} levels")
    # for level_id, level_data in report_data.items():
    #     print(f"Level {level_id}:")
    #     print(f"  - Build summary: {level_data.get('build_summary', {})}")
    #     print(f"  - New failures: {len(level_data.get('new_failures', {}).get('tests', {}))}")
    #     print(f"  - Recurring failures: {len(level_data.get('recurring_failures', {}).get('tests', {}))}")
    #     print(f"  - Recurring similar failures: {len(level_data.get('recurring_similar_failures', {}).get('tests', {}))}")


if __name__ == "__main__":
    asyncio.run(main())
