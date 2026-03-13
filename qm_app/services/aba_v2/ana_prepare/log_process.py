import asyncio

from collections import defaultdict
import sys
from pathlib import Path
import traceback
from typing import List, Optional, Tuple
# from asgiref.sync import sync_to_async


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.aba_v2.aba_models.statistics import Statistics
from qm_app.services.aba_v2.ana_prepare.chroma_process import ChromaProcess
from qm_app.services.aba_v2.ana_prepare.models.test_result_model import TestResultModel, AnalysisResultModel
from qm_app.services.scraping.models.aba_scraper_model import AbaScraperModel
from qm_app.utils.logger import app_logger as logger
from qm_app.models.aba_models import ABATestResult
from qm_app.utils.helper import get_attr
from qm_app.services.db_service.db_operation import save_analysis_results, save_log_data_to_db, update_save_to_log


class LogProcess(ChromaProcess):
    def __init__(self, cache_ttl=60 * 60 * 24, cache_key_prefix='log_process_v7', debug=False):
        super().__init__(cache_ttl, cache_key_prefix, debug)
        self._no_need_analysis_source = ['no_log_data', 'Only Action And No Log Content or Image Compare Failure']

    async def save_log_to_db(self, test_results: List[ABATestResult]) -> Statistics:
        """
        Save logs from test result link to database using bulk operations
        Only keeps result links and log data, nothing else.

        Args:
            test_results: List of ABATestResult objects to process

        Returns:
            dict: {
                'success_ids': List[str],    # result_links that were successfully processed
                'failed_ids': List[str],     # result_links that failed to process
                'total_documents': int,      # total documents processed
                'created_count': int,        # number of new records created
                'updated_count': int         # number of existing records updated
            }
        """
        if not test_results:
            return Statistics(failed_count=0, error_message=[], failed_items=[])

        try:
            # Crawl logs while maintaining order
            logger.info(f"Starting to crawl logs for {len(test_results)} test results")
            tasks = [self.aba_scraper.crawl_log_by_link(str(result.result_link)) for result in test_results]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results in order, maintaining correspondence with input
            valid_results = []  # List of (link, log_data) tuples
            failed_links = []
            success_links = []

            for i, crawl_result in enumerate(results):
                test_result_link = str(test_results[i].result_link)
                if isinstance(crawl_result, Exception):
                    logger.error(f"Error crawling log by link for {test_result_link}: {crawl_result}")
                    failed_links.append(test_result_link)
                elif crawl_result and isinstance(crawl_result, tuple) and len(crawl_result) == 2:
                    link, log_data = crawl_result  # Unpack the tuple
                    if log_data:  # Only consider it successful if we actually got log data
                        valid_results.append((link, log_data))
                        success_links.append(link)
                    else:
                        logger.warning(f"No log data found for {link}")
                        failed_links.append(link)
                else:
                    # This shouldn't happen with the new tuple return, but handle it anyway
                    logger.warning(f"Unexpected empty result for {test_result_link}")
                    failed_links.append(test_result_link)

            logger.info(f"Crawled {len(valid_results)} valid logs from {len(test_results)} test results")

            # Save to database if we have valid results
            created_count = 0
            updated_count = 0

            if valid_results:
                created_count, updated_count = await save_log_data_to_db(valid_results)

                # Update save_to_log field based on results
                if created_count > 0 or updated_count > 0:
                    # Mark successful links as saved (save_value=1)
                    await update_save_to_log(success_links, save_value=1)
                    logger.info(f"Marked {len(success_links)} links as successfully saved")
                else:
                    # If database save failed, mark as failed (save_value=2)
                    failed_links.extend(success_links)
                    success_links.clear()

            # Mark failed links with save_value=2
            if failed_links:
                await update_save_to_log(failed_links, save_value=2)
                logger.info(f"Marked {len(failed_links)} links as failed")

            return Statistics(
                created_count=created_count,
                updated_count=updated_count,
                failed_count=len(failed_links),
                failed_items=failed_links,
                error_message=["Failed to crawl result links"]
            )
        except Exception as e:
            logger.error(f"Unexpected error in save_log_to_db: {str(e)}")
            logger.debug(traceback.format_exc())
            # Mark all as failed in case of unexpected error
            all_links = [str(result.result_link) for result in test_results]
            return Statistics(
                failed_count=len(all_links),
                error_message=[str(e)],
                failed_items=all_links
            )

    async def _merge_scenario(self, existing_result, result) -> None:
        """
        Merge scenarios for duplicate note_ids
        Ensures scenarios are always stored as sets to prevent duplicates
        """
        def normalize_to_set(scenario_data):
            """Convert any scenario data type to a set"""
            if not scenario_data:
                return set()
            if isinstance(scenario_data, set):
                return scenario_data
            elif isinstance(scenario_data, (list, tuple)):
                return set(scenario_data)
            elif isinstance(scenario_data, str):
                # Handle single string scenario
                return {scenario_data}
            else:
                # Handle any other type by converting to string
                return {str(scenario_data)}

        # Handle both TestResultModel and dict types
        if hasattr(existing_result, 'scenario'):
            # TestResultModel
            result_scenario = result.scenario if hasattr(result, 'scenario') else result.get('scenario')
            existing_scenario = existing_result.scenario
        else:
            # Dict
            result_scenario = result.get('scenario')
            existing_scenario = existing_result.get('scenario')

        # Convert both to sets
        result_scenario_set = normalize_to_set(result_scenario)
        existing_scenario_set = normalize_to_set(existing_scenario)

        # Merge the sets (union operation automatically deduplicates)
        merged_scenarios = existing_scenario_set.union(result_scenario_set)

        # Store the merged result as a set
        if hasattr(existing_result, 'scenario'):
            existing_result.scenario = merged_scenarios
        else:
            existing_result['scenario'] = merged_scenarios

    async def _merge_duplicate_note_ids(self, all_results: List) -> List:
        """
        Filter out unique items and merge scenarios for duplicate note_ids

        Args:
            all_results: List of analysis results (TestResultModel or dict)

        Returns:
            List: List of unique results with merged scenarios
        """
        if not all_results or len(all_results) == 1:
            return all_results

        # Remove duplicates based on note_id and merge scenarios
        unique_results = []
        seen_note_ids = {}  # Map note_id to index in unique_results
        note_result_ids = defaultdict(list)
        logger.info(f"Merging duplicate note ids for {len(all_results)} results")

        for result in all_results:
            if result:
                # Get note_id from either TestResultModel or dict
                note_id = result.note_id if hasattr(result, 'note_id') else result.get('note_id')
                note_result_id = result.note_result_id if hasattr(result, 'note_result_id') else result.get('note_result_id')

                if note_id:
                    # only merge if the note_result_id is the same
                    if note_id in seen_note_ids and note_result_id in note_result_ids.get(note_id, []):
                        # Merge scenarios with existing result
                        existing_idx = seen_note_ids[note_id]
                        existing_result = unique_results[existing_idx]
                        await self._merge_scenario(existing_result, result)
                    else:
                        # First time seeing this note_id
                        unique_results.append(result)
                        seen_note_ids[note_id] = len(unique_results) - 1
                        note_result_ids[note_id].append(note_result_id)
                else:
                    # Result without note_id, just append
                    unique_results.append(result)

        logger.info(f"Merged duplicate note ids: {len(all_results)} -> {len(unique_results)} results")
        return unique_results

    async def _merge_duplicate_source(self, all_results: List) -> List:
        """
        If there are duplicate sources, merge the scenarios into one set to prevent duplicates
        """
        source_list = []
        unique_results = []
        for result in all_results:
            if result:
                # Get source from either TestResultModel or dict
                source = result.source if hasattr(result, 'source') else result.get('source')
                if source:
                    # find the same source's idx and then update the scenario
                    idx = next((i for i, s in enumerate(source_list) if s == source), None)
                    if idx is not None:
                        # Use the same merge logic as _merge_scenario to ensure consistent handling
                        await self._merge_scenario(unique_results[idx], result)
                        continue
                    source_list.append(source)
                    unique_results.append(result)
        return unique_results

    async def _deduplicate_no_need_analysis(self, no_need_analysis_results: List) -> List:
        """
        Deduplicate no_need_analysis results: for same scenario, only keep one no_need_analysis result

        Args:
            no_need_analysis_results: List of no_need_analysis results

        Returns:
            List: Deduplicated results grouped by scenario
        """
        if not no_need_analysis_results:
            return no_need_analysis_results

        logger.info(f"Deduplicating {len(no_need_analysis_results)} no_need_analysis results")

        # Group by scenario to deduplicate within each scenario
        scenario_groups = defaultdict(list)

        for result in no_need_analysis_results:
            if result:
                # Get scenario from either TestResultModel or dict
                scenario = result.scenario if hasattr(result, 'scenario') else result.get('scenario')
                scenario_key = str(scenario) if scenario is not None else 'no_scenario'
                scenario_groups[scenario_key].append(result)

        # For each scenario group, keep only one result (merge if needed)
        unique_results = []
        for scenario_key, results in scenario_groups.items():
            if len(results) == 1:
                # Only one result for this scenario, keep it
                unique_results.append(results[0])
            else:
                # Multiple results for same scenario, merge them
                logger.info(f"Merging {len(results)} no_need_analysis results for scenario: {scenario_key}")
                merged_result = results[0]  # Start with first result

                # Merge scenarios from all other results
                for other_result in results[1:]:
                    await self._merge_scenario(merged_result, other_result)

                unique_results.append(merged_result)

        logger.info(f"Deduplicated no_need_analysis results: {len(no_need_analysis_results)} -> {len(unique_results)}")
        return unique_results

    async def process_not_run_data(self, test_result: ABATestResult) -> dict:
        """
        Process not run data for a test result
        """
        return {
            'test_id': test_result.test_id,
            'test_result_id': test_result.test_result_id,
            'build_number': test_result.build_number,
            'test_name': test_result.test_name,
            'level_id': test_result.level_id,
            'consolidate_status': test_result.consolidate_status,
            'scenario_groupname': test_result.scenario_groupname,
            'analysis': [
                TestResultModel(
                    source='not_run',
                    failure_type=4,
                )
            ]
        }

    async def analyze_log_data(self, test_result: ABATestResult) -> dict:
        """
        Prepare analysis data for a test result using functional programming approach.

        This method implements a functional pipeline:
        1. Data retrieval → History analysis → ChromaDB analysis → Deduplication → Result composition
        2. Retry mechanism for empty results

        Args:
            test_result (ABATestResult): Test result to analyze

        Returns:
            Dict[str, Any]: Analysis data for the test result (converted from AnalysisResultModel)

        notes: should finally have 4 kinds sources: last_failed_history_data, no_chroma_db, no_analysis, no_log_data, chroma_db_exact_match, chroma_db_similar_match, chroma_db_no_notes, chroma_db_no_analysis
        """

        # Functional pipeline components
        async def create_base_result(test_result: ABATestResult) -> AnalysisResultModel:
            """Pure function to create base result structure using AnalysisResultModel."""
            return AnalysisResultModel.from_test_result(test_result, get_attr)

        async def retrieve_log_data(test_result: ABATestResult) -> List[AbaScraperModel]:
            """Pure function to retrieve and parse log data."""
            logger.info(f"Crawling log data from {test_result.result_link}")
            parsed_log = []
            # need to check if the log data is already in the database
            parsed_log = await self.get_log_data_by_link(str(test_result.result_link))
            logger.info(f"Found {len(parsed_log)} parsed log entries for {test_result.test_result_id}")
            return parsed_log

        async def analyze_history_data(test_result: ABATestResult, parsed_log: List[AbaScraperModel]) -> List:
            """Functional component for history analysis."""
            # return await self.analyze_log_data_with_last_failed_history(test_result, parsed_log)
            return await self.analyze_log_data_with_last_failed_history_from_chroma_db(test_result, parsed_log)

        def separate_results(history_results: List) -> Tuple[List, List, List]:
            """Pure function to separate history results into different categories."""
            matched_results = []
            no_need_analysis = []
            unmatched_logs = []

            for r in history_results:
                note_id = r.note_id if hasattr(r, 'note_id') else r.get('note_id')
                source = r.source if hasattr(r, 'source') else r.get('source')

                if note_id is not None:
                    matched_results.append(r)
                elif source in self._no_need_analysis_source:
                    no_need_analysis.append(r)
                else:
                    unmatched_logs.append(r)

            return matched_results, no_need_analysis, unmatched_logs

        async def analyze_chroma_data(test_result: ABATestResult, unmatched_logs: List) -> List:
            """Functional component for ChromaDB analysis."""
            if not unmatched_logs:
                return []

            logger.info(f"Searching ChromaDB for {len(unmatched_logs)} unmatched logs")
            chroma_tasks = [
                self.analyze_log_data_in_chroma_db_without_links(test_result, log_entry)
                for log_entry in unmatched_logs
            ]
            chroma_results = await asyncio.gather(*chroma_tasks)

            # Flatten results - handle both single models and lists of models
            flattened_results = sum(filter(None, chroma_results), [])
            return flattened_results

        def process_chroma_results(chroma_results: List, unmatched_logs: List) -> Tuple[List, List]:
            """Pure function to process ChromaDB results."""
            if not chroma_results:
                fallback_results = [TestResultModel(
                    source='no_chroma_db',
                    log=item.log or '',
                    action=item.action or '',
                    failure_type=1
                ) for item in unmatched_logs]
                return [], fallback_results

            having_note_results = []
            no_note_results = []

            for x in chroma_results:
                note_id = x.note_id if hasattr(x, 'note_id') else x.get('note_id')
                if note_id is not None:
                    having_note_results.append(x)
                else:
                    no_note_results.append(x)

            # Sort by action for consistent results
            sorted_no_note_results = sorted(no_note_results, key=lambda x: (x.action if hasattr(x, 'action') else x.get('action', 'none')), reverse=True)
            return having_note_results, sorted_no_note_results

        async def deduplicate_and_finalize(all_results: List) -> List:
            """Functional component for deduplication."""
            # first group by source, then merge duplicate note_ids for each source
            grouped_results = defaultdict(list)
            for result in all_results:
                source = result.source if hasattr(result, 'source') else result.get('source')
                grouped_results[source].append(result)
            for source, results in grouped_results.items():
                grouped_results[source] = await self._merge_duplicate_note_ids(results)

            # Flatten the results instead of returning list of lists
            flattened_results = sum(grouped_results.values(), [])
            return flattened_results

        def create_fallback_analysis(parsed_log: List[AbaScraperModel], has_existing_analysis: bool) -> List:
            """Pure function to create fallback analysis when no meaningful data found."""
            if has_existing_analysis:
                return []

            if parsed_log:
                return [TestResultModel(
                    source='no_analysis',
                    log=item.log or '',
                    action=item.action or ''
                ) for item in parsed_log]
            else:
                return [TestResultModel(
                    source='no_analysis',
                    log=None,
                    action=None
                )]

        def has_meaningful_analysis(analysis: List) -> bool:
            """Pure function to check if analysis all items contains meaningful data."""
            return bool(analysis) and all(
                (item.source if hasattr(item, 'source') else item.get('source')) not in ['no_analysis', 'no_log_data']
                for item in analysis
            )

        async def compose_analysis_result(
            base_result: AnalysisResultModel,
            matched_results: List,
            no_need_analysis: List,
            having_notes_results: List,
            no_notes_results: List,
            fallback_analysis: List
        ) -> dict:
            """Functional composition of all analysis components."""
            all_results = matched_results.copy()

            # Add no-need-analysis results
            base_result.extend_analysis(no_need_analysis)

            # Process valid ChromaDB results
            all_results.extend(having_notes_results)

            # Add invalid ChromaDB results after deduplication
            if no_notes_results:
                unique_no_notes = await self._merge_duplicate_source(no_notes_results)
                base_result.extend_analysis(unique_no_notes)

            # Deduplicate and add main results
            deduplicated_results = await deduplicate_and_finalize(all_results)
            if deduplicated_results:
                base_result.extend_analysis(deduplicated_results)

            # Add fallback analysis if needed
            base_result.extend_analysis(fallback_analysis)

            return base_result.to_dict()

        async def _filter_summary_log(log_list: List[AbaScraperModel]) -> List[AbaScraperModel]:
            """
            Filter summary log: for certain scenario in log, if the log content > 1 and there is action named 'summary' remove the log with action named 'summary'
            """
            # step 1: group by scenario
            grouped_logs = defaultdict(list)
            for log in log_list:
                grouped_logs[str(log.scenario)].append(log)
            # step 2: filter summary log
            for logs in grouped_logs.values():
                if len(logs) > 1 and any(log.action == 'Summary' for log in logs):
                    # remove the log with action named 'summary'
                    log_list = [log for log in logs if log.action != 'Summary']
            return log_list

        async def execute_analysis_pipeline(test_result: ABATestResult) -> dict:
            """Main analysis pipeline using functional composition."""
            try:
                # Step 1: Initialize base result
                base_result = await create_base_result(test_result)

                # Step 2: Retrieve log data
                parsed_log = await retrieve_log_data(test_result)
                parsed_log = await _filter_summary_log(parsed_log)

                if not parsed_log:
                    logger.warning(f"No parsed log data found for {test_result.test_result_id}")
                    # Don't return early, let it go through the pipeline to trigger retry
                    history_results = []
                    matched_results, no_need_analysis, unmatched_logs = [], [], []
                    no_need_analysis_unique = []
                    chroma_results = []
                    having_note_results, sorted_no_note_results = [], []
                else:
                    # Step 3: Analyze history data
                    history_results = await analyze_history_data(test_result, parsed_log)

                    # Step 4: Separate results into categories
                    matched_results, no_need_analysis, unmatched_logs = separate_results(history_results)

                    # step 4.1: deduplicate no_need_analysis results, for same scenario, only keep one no_need_analysis result
                    no_need_analysis_unique = await self._deduplicate_no_need_analysis(no_need_analysis)

                    # Step 5: Analyze unmatched logs in ChromaDB
                    chroma_results = await analyze_chroma_data(test_result, unmatched_logs)

                    # # Step 6: Process ChromaDB results skip this steps since we won't de-duplicate
                    having_note_results, sorted_no_note_results = process_chroma_results(chroma_results, unmatched_logs)

                # Step 7: Create fallback analysis
                has_analysis = bool(matched_results or no_need_analysis_unique or having_note_results or sorted_no_note_results)
                fallback_analysis = create_fallback_analysis(parsed_log, has_analysis)

                # Step 8: Compose final result
                result = await compose_analysis_result(
                    base_result,
                    matched_results,  # history results -> exact match - scenario match / similar match
                    no_need_analysis_unique,  # no log_content need manual check -> should be categorized as 4
                    having_note_results,  # not happened in last 5 builds, exact match / similar match
                    sorted_no_note_results,  # didn't have notes in records
                    fallback_analysis
                )

                # Log completion
                analysis_count = len(result.get('analysis', []))
                if analysis_count > 0:
                    logger.info(f"Analysis completed for {test_result.test_name} with {analysis_count} results")
                else:
                    logger.warning(f"No analysis results found for {test_result.test_result_id} {test_result.test_name}")

                return result

            except Exception as e:
                logger.error(f"Error in analysis pipeline for {test_result.test_result_id}: {str(e)}")
                raise

        async def retry_with_backoff(
            pipeline_func,
            test_result: ABATestResult,
            max_retries: int = 3,
            backoff_seconds: int = 30
        ) -> Optional[dict]:
            """Functional retry mechanism with exponential backoff."""
            for attempt in range(max_retries):
                try:
                    result = await pipeline_func(test_result)

                    # Check for meaningful analysis
                    if has_meaningful_analysis(result.get('analysis', [])):
                        logger.info(f"Found meaningful analysis on attempt {attempt + 1} for {test_result.test_result_id} with {len(result.get('analysis', []))} analysis results")
                        return result

                    # No meaningful analysis found
                    if attempt < max_retries - 1:
                        wait_time = backoff_seconds * (2 ** attempt)  # Exponential backoff
                        logger.warning(f"No meaningful analysis found for {test_result.test_result_id}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(wait_time)
                    else:
                        logger.warning(f"After {max_retries} attempts, no meaningful analysis found for {test_result.test_result_id}")
                        return result

                except Exception as e:
                    if attempt < max_retries - 1:
                        wait_time = 60 * (2 ** attempt)  # Longer wait for errors
                        logger.error(f"Error in attempt {attempt + 1}/{max_retries} for {test_result.test_result_id}: {str(e)}, retrying in {wait_time}s")
                        await asyncio.sleep(wait_time)
                    else:
                        logger.error(f"All {max_retries} attempts failed for {test_result.test_result_id}")
                        raise

        # Main execution with caching
        try:
            logger.info(f"Analyzing log data for test {test_result.test_result_id}")

            # # Check cache first
            cache_key = f"{self.cache_key_prefix}_{test_result.test_result_id}_analysis"
            cached = await self.safe_cache_get(cache_key)
            if cached is not None and not self.debug:
                logger.info(f"Found cached analysis results for {test_result.test_result_id}")
                return cached

            # Execute pipeline with retry logic
            result = await retry_with_backoff(execute_analysis_pipeline, test_result)
            if result is None:
                # Handle case where retry_with_backoff returns None
                error_result = AnalysisResultModel.from_test_result(test_result, get_attr)
                result = error_result.to_dict()
                result.update({
                    'error': 'Analysis pipeline failed after maximum retries',
                    'note_id': None,
                    'note_title': None,
                    'note_build_number': None,
                    'note_result_id': None,
                })

            # Cache successful results only if no_analysis or no_log_data is not in the analysis
            if result.get('analysis') and has_meaningful_analysis(result.get('analysis', [])):
                await self.safe_cache_set(cache_key, result, timeout=self.cache_ttl)

            return result

        except Exception as e:
            logger.error(f"Error analyzing log data for test {test_result.test_result_id}: {str(e)}")
            logger.debug(traceback.format_exc())

            # Return minimal error result using AnalysisResultModel
            error_result = AnalysisResultModel.from_test_result(test_result, get_attr)
            error_dict = error_result.to_dict()
            error_dict.update({
                'error': str(e),
                'note_id': None,
                'note_title': None,
                'note_build_number': None,
                'note_result_id': None,
            })
            return error_dict


if __name__ == '__main__':
    import os
    import django
    from django.conf import settings

    # Setup Django
    if not settings.configured:
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        django.setup()

    async def test():
        log_process = LogProcess(debug=False)
        test_result = await ABATestResult.objects.aget(test_result_id=2664451)

        # Test save_log_to_chroma
        # The code is using Python to call the `save_log_to_chroma` function from the `log_process`
        # module and passing a list containing the `test_result` variable as an argument. The function
        # is likely an asynchronous function based on the use of `await`.
        result = await log_process.save_log_to_chroma([test_result])
        # if result:
        #     cnt = await bulk_update_save_to_chroma([test_result])
        #     print(f"Updated {cnt} records for save_to_chroma")

        # # Test the enhanced save_log_to_db method
        # db_result = await log_process.save_log_to_db([test_result])
        # print(f"Database save result: {db_result}")

        # # Test with multiple test results to verify order is maintained
        # test_results = await sync_to_async(list)(ABATestResult.objects.filter(test_result_id__in=[2122430, 2122431])[:2])
        # if len(test_results) > 1:
        #     multi_db_result = await log_process.save_log_to_db(test_results)
        #     print(f"Multi-record database save result: {multi_db_result}")

        # # log_data = [{'log': 'test', 'action': 'CheckServerJson'}]
        # result = await log_process.analyze_log_data(test_result)
        # await save_analysis_results([result])
        print(result)

    asyncio.run(test())
