from collections import defaultdict
import json
import os
from pathlib import Path
import sys
import time
import traceback
from typing import Any, Dict, List
from asgiref.sync import sync_to_async
import django
import hashlib
import asyncio


sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.models.aba_models import ABABuildResult, ABATestAnalysis, ABATestAnalysisSummary
from qm_app.services.db_service.db_query import get_build_results
from qm_app.utils.helper import calculate_pass_ratio, get_attr
from qm_app.utils.logger import app_logger as aba_logger
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.services.db_service.db_operation import bulk_update_or_create
from qm_app.services.db_service.db_query import get_db_results_by_filters
from qm_app.services.db_service.db_operation import get_test_analysis_results
from qm_app.services.aba_v2.aba_models.report_data import ReportData

LEVEL_ID_REGRESSION = [8, 67]
LEVEL_ID_ACCEPTANCE = [3, 66]


class AnalyzeBuild():
    """
    Categorize the build by level id
    we need to:
    1. get the build results of the build from buildresult table by build_number and consolidate_status
    2. group them by level id
        2.1 (8, 67) -> Regression level
        2.2 (3, 66) -> Acceptance level
    3. for each group level, merge the  os, planned_tests, completed_tests, tot_nbr_passed, tot_nbr_failed, tot_nbr_mismatched, tot_nbr
    4. count the pass ratio of each group level
    5. save to testanalysis summary table with failure_type = 0 for each level group
    4. retrieve the test analysis results of the build by build_number and consolidate_status
    5. group by level_id
    6. calculate the newly_occurred_failures_num, old_failures_num, total_failures save to db by level group with failure_type = 0
    6. calculate product_defect_num, automation_defect_num, others_num, high_confidence_num, medium_confidence_num, os_distribution for each failure_type (1, 2) by group level and save to db by failure type
    7. send note_title to LLM to get insight by failure type , group level to retrieve insights and recommendations
    8. save to testanalysis summary table with failure_type = 1, 2 for each level group
    """

    def __init__(self, build_number, consolidate_status=0, cache_key_prefix='aba_categorize_build_v1'):
        # super().__init__(
        #     build_number=build_number,
        #     consolidate_status=consolidate_status,
        #     cache_key_prefix=cache_key_prefix,
        #     batch_size=10,
        #     cache_ttl=7200
        # )
        self.build_number = build_number
        self.consolidate_status = consolidate_status
        self.cache_key_prefix = cache_key_prefix
        self.cache_ttl = 7200
        self.batch_size = 10

    @sync_to_async
    def _get_build_results(self) -> List[ABABuildResult]:
        """
        Get build results from buildresult table
        """
        queryset = get_db_results_by_filters(
            filters=get_build_results(build_number=self.build_number, consolidate_status=self.consolidate_status),
            base_query=ABABuildResult.objects
        ).values('level_name', 'level_id', 'os', 'planned_tests', 'completed_tests', 'tot_nbr_passed', 'tot_nbr_failed', 'tot_nbr_mismatched', 'tot_nbr').order_by('-level_name')
        return list(queryset)

    def _group_build_results(self, build_results: List[ABABuildResult]) -> Dict[int, Dict[str, Any]]:
        """
        Group build results by level id with cache handling
        """
        if not build_results:
            return {}

        # Generate cache key based on build results content
        build_results_hash = hashlib.md5(
            json.dumps([dict(result) for result in build_results], sort_keys=True).encode('utf-8')
        ).hexdigest()
        cache_key = f"{self.cache_key_prefix}_group_build_results_{build_results_hash}"

        # Try to get cached result
        cached_result = safe_cache_get(cache_key)
        if cached_result is not None:
            aba_logger.info(f"Cache hit for grouping {len(build_results)} build results")
            return cached_result

        aba_logger.info(f"Cache miss - Grouping {len(build_results)} build results")

        grouped_results = defaultdict(list)
        for result in build_results:
            level_id = int(get_attr(result, 'level_id', 0))
            if level_id == 0:
                raise ValueError(f"Level id is not found for build {self.build_number} and consolidate_status {self.consolidate_status}")
            if level_id in LEVEL_ID_REGRESSION:
                grouped_results[min(LEVEL_ID_REGRESSION)].append(result)
            elif level_id in LEVEL_ID_ACCEPTANCE:
                grouped_results[min(LEVEL_ID_ACCEPTANCE)].append(result)

        # sum the distinct os, planned_tests, completed_tests, tot_nbr_passed, tot_nbr_failed, tot_nbr_mismatched, tot_nbr
        total_nbr_passed = sum([get_attr(result, 'tot_nbr_passed', 0) for result in build_results])
        total_nbr = sum([get_attr(result, 'tot_nbr', 0) for result in build_results])
        total_nbr_failed = sum([get_attr(result, 'tot_nbr_failed', 0) for result in build_results])
        total_nbr_mismatched = sum([get_attr(result, 'tot_nbr_mismatched', 0) for result in build_results])

        for level_id, results in grouped_results.items():
            grouped_results[level_id] = {
                'os': len(set([get_attr(result, 'os', '') for result in results])),
                'planned_tests': sum([get_attr(result, 'planned_tests', 0) for result in results]),
                'completed_tests': sum([get_attr(result, 'completed_tests', 0) for result in results]),
                'tot_nbr_passed': total_nbr_passed,
                'tot_nbr_failed': total_nbr_failed,
                'tot_nbr_mismatched': total_nbr_mismatched,
                'tot_nbr': total_nbr,
                'passed_ratio': calculate_pass_ratio(
                    total_nbr_passed,
                    total_nbr
                ),
                'failed_ratio': calculate_pass_ratio(
                    total_nbr_failed,
                    total_nbr
                ),
                'mismatched_ratio': calculate_pass_ratio(
                    total_nbr_mismatched,
                    total_nbr
                ),
                'level_id': level_id,
                'failure_type': 0,
                'consolidate_status': self.consolidate_status,
                'build_number': self.build_number
            }

        # Cache the result
        safe_cache_set(cache_key, dict(grouped_results), timeout=self.cache_ttl)
        aba_logger.info(f"Successfully grouped and cached {len(build_results)} build results")

        return grouped_results

    @sync_to_async
    def _save_build_results(self, build_results: Dict[int, Dict[str, Any]]):
        """
        Save build results to db using bulk_update_or_create
        """
        if not build_results:
            return 0, 0

        # Prepare objects data for bulk_update_or_create
        objects_data = []

        for level_id, data in build_results.items():
            # Key for unique identification
            key_dict = {
                'build_number': self.build_number,
                'level_id': level_id,
                'consolidate_status': self.consolidate_status,
                'failure_type': 0  # Build results always have failure_type = 0
            }

            # Data to be saved/updated
            data_dict = {
                'build_number': self.build_number,
                'level_id': level_id,
                'consolidate_status': self.consolidate_status,
                'failure_type': 0,
                # 'os': data.get('os'),
                'planned_tests': data.get('planned_tests', 0),
                'completed_tests': data.get('completed_tests', 0),
                # 'tot_nbr_passed': data.get('tot_nbr_passed', 0),
                # 'tot_nbr_failed': data.get('tot_nbr_failed', 0),
                # 'tot_nbr_mismatched': data.get('tot_nbr_mismatched', 0),
                # 'tot_nbr': data.get('tot_nbr', 0),
                'passed_ratio': data.get('passed_ratio', 0),
                'failed_ratio': data.get('failed_ratio', 0),
                'mismatched_ratio': data.get('mismatched_ratio', 0)
            }

            objects_data.append((key_dict, data_dict))

        if objects_data:
            # Use composite key for unique identification
            id_field = ['build_number', 'level_id', 'consolidate_status', 'failure_type']

            created, updated = bulk_update_or_create(
                model=ABATestAnalysisSummary,
                objects_data=objects_data,
                id_field=id_field,
                batch_size=1000
            )

            aba_logger.info(f"Saved build results: {created} created, {updated} updated")
            return created, updated

        return 0, 0

    def _group_test_analysis_results_by_level(self, test_analysis_results: List[ABATestAnalysis]) -> Dict[int, Dict[str, Any]]:
        """
        Group test analysis results by level id and failure type with cache handling
        """
        if not test_analysis_results:
            return {}

        # Generate cache key based on test analysis results content
        test_results_hash = hashlib.md5(
            json.dumps([dict(result) for result in test_analysis_results], sort_keys=True).encode('utf-8')
        ).hexdigest()
        cache_key = f"{self.cache_key_prefix}_group_test_analysis_results_{test_results_hash}"

        # Try to get cached result
        cached_result = safe_cache_get(cache_key)
        if cached_result is not None:
            aba_logger.info(f"Cache hit for grouping {len(test_analysis_results)} test analysis results")
            return cached_result

        aba_logger.info(f"Cache miss - Grouping {len(test_analysis_results)} test analysis results")

        report_data = ReportData(test_analysis_results)
        grouped_results = report_data.get_report_data()
        # Cache the result
        # result_dict = dict(grouped_results)
        # safe_cache_set(cache_key, result_dict, timeout=self.cache_ttl)
        aba_logger.info(f"Successfully grouped and cached {len(test_analysis_results)} test analysis results")

        return grouped_results

    def _calculate_failure_nums_summary(self, test_analysis_results: Dict[int, Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
        """
        Calculate the failure numbers for each level and failure type
        """
        if not test_analysis_results:
            return {}

        # # Generate cache key based on test analysis results content
        # results_hash = hashlib.md5(
        #     json.dumps(test_analysis_results, sort_keys=True, default=str).encode('utf-8')
        # ).hexdigest()
        # cache_key = f"{self.cache_key_prefix}_calculate_failure_nums_{results_hash}"

        # # Try to get cached result
        # cached_result = safe_cache_get(cache_key)
        # if cached_result is not None:
        #     aba_logger.info("Cache hit for calculating failure numbers summary")
        #     return cached_result

        # aba_logger.info("Cache miss - Calculating failure numbers summary")
        report_data = ReportData(test_analysis_results)
        grouped_results = report_data.get_report_data()

        summary = defaultdict(dict)
        for level_id, results in grouped_results.items():
            new_fail_num = report_data.calculate_failure_nums_by_failure_type(level_id, 1)
            old_fail_num = report_data.calculate_failure_nums_by_failure_type(level_id, 2)
            old_similar_fail_num = report_data.calculate_failure_nums_by_failure_type(level_id, 3)
            history_recurring_fail_num = report_data.calculate_failure_nums_by_failure_type(level_id, 4)
            total_fail_num = new_fail_num + old_fail_num + old_similar_fail_num + history_recurring_fail_num
            summary[level_id] = {
                'newly_occurred_failures_num': new_fail_num,
                'old_failures_num': old_fail_num,
                'old_similar_failures_num': old_similar_fail_num,
                'history_recurring_failures_num': history_recurring_fail_num,
                'total_failures': total_fail_num,
            }
            # for failure_type, _ in results.items():
            #     if failure_type not in summary[level_id]:
            #         summary[level_id][failure_type] = {
            #             'product_defect_num': 0,
            #             'automation_defect_num': 0,
            #             'others_num': 0,
            #             'need_manual_check_num': 0,
            #             'os_distribution': {}
            #         }

            #     # os_distribution = defaultdict(int)

            #     summary[level_id][failure_type]['product_defect_num'] = report_data.calculate_failure_nums_by_category(level_id, failure_type, 1)
            #     summary[level_id][failure_type]['automation_defect_num'] = report_data.calculate_failure_nums_by_category(level_id, failure_type, 2)
            #     summary[level_id][failure_type]['others_num'] = report_data.calculate_failure_nums_by_category(level_id, failure_type, 3)
            #     summary[level_id][failure_type]['need_manual_check_num'] = report_data.calculate_failure_nums_by_category(level_id, failure_type, 4)

            # summary[level_id][failure_type]['os_distribution'] = dict(os_distribution)

        # Cache the result
        # result_dict = dict(summary)
        # safe_cache_set(cache_key, result_dict, timeout=self.cache_ttl)
        aba_logger.info("Successfully calculated and cached failure numbers summary")

        return summary

    @sync_to_async
    def _save_failure_nums_summary(self, failure_nums_summary: Dict[int, Dict[str, Any]]):
        """
        Save failure numbers summary to db
        For level_id = 0, skip updating existing records
        For other level_ids, create new records using bulk_update_or_create
        """
        if not failure_nums_summary:
            return 0, 0

        # Prepare objects data for bulk_update_or_create
        objects_data = []

        for level_id, summary_data in failure_nums_summary.items():

            # Base record data common to all failure types
            base_data = {
                'build_number': self.build_number,
                'level_id': level_id,
                'consolidate_status': self.consolidate_status,
                'newly_occurred_failures_num': summary_data.get('newly_occurred_failures_num', 0),
                'old_failures_num': summary_data.get('old_failures_num', 0),
                'old_similiar_failures_num': summary_data.get('old_similiar_failures_num', 0),
                'history_recurring_failures_num': summary_data.get('history_recurring_failures_num', 0),
                'total_failures': summary_data.get('total_failures', 0),
            }
            failure_type_0_data = {**base_data}
            failure_type_0_key = {
                'build_number': self.build_number,
                'level_id': level_id,
                'consolidate_status': self.consolidate_status,
                'failure_type': 0
            }
            objects_data.append((failure_type_0_key, failure_type_0_data))

            # for failure_type in [1, 2, 3]:
            #     if failure_type not in summary_data:
            #         continue
            #     failure_data = summary_data[failure_type]
            #     failure_type_key = {
            #         'build_number': self.build_number,
            #         'level_id': level_id,
            #         'consolidate_status': self.consolidate_status,
            #         'failure_type': failure_type
            #     }
            #     failure_type_data = {
            #         **base_data,
            #         'failure_type': failure_type,
            #         'product_defect_num': failure_data.get('product_defect_num', 0),
            #         'automation_defect_num': failure_data.get('automation_defect_num', 0),
            #         'others_num': failure_data.get('others_num', 0),
            #         'need_manual_check_num': failure_data.get('need_manual_check_num', 0),
            #         'os_distribution': json.dumps(failure_data.get('os_distribution', {}))
            #     }
            #     objects_data.append((failure_type_key, failure_type_data))

        if objects_data:
            # Use composite key for unique identification
            id_field = ['build_number', 'level_id', 'consolidate_status', 'failure_type']

            created, updated = bulk_update_or_create(
                model=ABATestAnalysisSummary,
                objects_data=objects_data,
                id_field=id_field,
                batch_size=1000
            )

            aba_logger.info(f"Saved failure nums summary: {created} created, {updated} updated (skipped level_id=0 records)")
            return created, updated

        return 0, 0

    async def summarize(self, progress_callback=None):
        """
        Summarize the build

        Args:
            progress_callback: Optional callback (current, total, message) for progress updates
        """
        # Define total steps for progress tracking
        total_steps = 4

        try:
            aba_logger.info(f"Starting build summary for build {self.build_number} and consolidate_status {self.consolidate_status}")
            start_time = time.time()

            # Report initial progress
            if progress_callback:
                progress_callback(0, total_steps, f"Starting build analysis for build {self.build_number}")

            async def summarize_build_results():
                # Step 1: Get build results
                if progress_callback:
                    progress_callback(0, total_steps, "Step 1/4: Fetching build results from database...")
                build_results = await self._get_build_results()
                aba_logger.info(f"Successfully got {len(build_results)} build results")
                if progress_callback:
                    progress_callback(1, total_steps, f"Step 1/4: Retrieved {len(build_results)} build results")

                # Step 2: Group and save build results
                if progress_callback:
                    progress_callback(1, total_steps, "Step 2/4: Grouping and saving build results...")
                build_results = self._group_build_results(build_results)
                aba_logger.info(f"Successfully grouped {len(build_results)} build results")

                created, updated = await self._save_build_results(build_results)
                aba_logger.info(f"Successfully saved {created} build results and {updated} build results updated")
                if progress_callback:
                    progress_callback(2, total_steps, f"Step 2/4: Saved {created} created, {updated} updated build results")

            async def summarize_test_analysis_results():
                # Step 3: Get test analysis results
                if progress_callback:
                    progress_callback(2, total_steps, "Step 3/4: Retrieving test analysis results...")
                test_analysis_results = await get_test_analysis_results(
                    build_number=self.build_number,
                    consolidate_status=self.consolidate_status
                )
                aba_logger.info(f"Successfully got {len(test_analysis_results)} test analysis results")
                if progress_callback:
                    progress_callback(3, total_steps, f"Step 3/4: Retrieved {len(test_analysis_results)} test analysis results")

                # Step 4: Calculate and save failure summary
                if progress_callback:
                    progress_callback(3, total_steps, "Step 4/4: Calculating failure numbers summary...")
                failure_nums_summary = self._calculate_failure_nums_summary(test_analysis_results)
                aba_logger.info("Successfully calculated failure numbers summary")

                created, updated = await self._save_failure_nums_summary(failure_nums_summary)
                aba_logger.info(f"Successfully saved {created} failure numbers summary and {updated} failure numbers summary updated")
                if progress_callback:
                    progress_callback(4, total_steps, f"Step 4/4: Saved failure summary - {created} created, {updated} updated")

                return test_analysis_results

            await summarize_build_results()
            await summarize_test_analysis_results()

            elapsed_time = time.time() - start_time
            aba_logger.info(f"Completed build summary in {elapsed_time:.2f} seconds")
            if progress_callback:
                progress_callback(total_steps, total_steps, f"Build analysis completed in {elapsed_time:.2f}s")

            return True

        except Exception as e:
            aba_logger.error(f"Error in build summary: {str(e)}")
            aba_logger.debug(traceback.format_exc())
            if progress_callback:
                progress_callback(0, total_steps, f"Build analysis failed: {str(e)}")
            return False


if __name__ == "__main__":
    async def main():
        summarizer = AnalyzeBuild(build_number="11.5.0600.0135", consolidate_status=0)
        await summarizer.summarize()

    asyncio.run(main())
