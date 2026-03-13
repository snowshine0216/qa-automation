import asyncio
import sys
from pathlib import Path
import traceback
import threading
from typing import Dict, List
from asgiref.sync import sync_to_async

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.aba_v2.aba_models.statistics import Statistics
from qm_app.services.aba_v2.async_job_tracker import AsyncJobTracker, update_async_job_stats
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.utils.helper import get_attr
from qm_app.utils.logger import app_logger as aba_logger
from qm_app.services.db_service.db_query import get_results_not_run, get_results_to_analyze, get_results_to_prepare_history
from qm_app.models.aba_models import ABATestResult
from qm_app.services.aba_v2.ana_prepare.log_process import LogProcess
from qm_app.services.aba_v2.ana_prepare.note_process import NoteProcess
from qm_app.services.db_service.db_operation import get_db_results_batch, get_previous_build_result_by_off_set, get_total_records, save_analysis_results, save_history_results, handle_db_timeout_error


class DataPreparation:
    def __init__(self, batch_size=50, cache_ttl=7200, debug=False):
        self.batch_size = batch_size
        self.cache_ttl = cache_ttl
        self.log_process = LogProcess(debug=debug)
        self.note_process = NoteProcess()
        self.stats_lock = threading.Lock()
        self.cache_key_prefix = 'aba_v2_data_preparation'
        self.safe_cache_get = sync_to_async(safe_cache_get)
        self.safe_cache_set = sync_to_async(safe_cache_set)
        self.update_async_job_stats = sync_to_async(update_async_job_stats)

    async def _process_batch_with_retry(self, batch, process_func, max_retries: int = 3) -> Dict:
        """
        Process a batch with retry logic for database timeout errors

        Args:
            batch: Batch data to process
            process_func: Function to process the batch
            max_retries: Maximum number of retries

        Returns:
            Dict: Processing result
        """
        import asyncio

        for attempt in range(max_retries + 1):
            try:
                # Add timeout protection to batch processing to prevent hanging
                result = await asyncio.wait_for(
                    process_func(batch),
                    timeout=300 * 12  # 1hr timeout per batch
                )
                return result
            except asyncio.TimeoutError:
                error_msg = f"Batch processing timed out after 1 hour (attempt {attempt + 1}/{max_retries + 1})"
                aba_logger.error(error_msg)
                if attempt < max_retries:
                    aba_logger.info(f"Retrying batch processing due to timeout (attempt {attempt + 2}/{max_retries + 1})")
                    continue
                else:
                    return Statistics(
                        failed_count=len(batch),
                        error_message=[error_msg],
                        failed_items=[str(getattr(result, 'test_result_id', result)) for result in batch]
                    )
            except asyncio.CancelledError:
                error_msg = f"Batch processing was cancelled (attempt {attempt + 1}/{max_retries + 1})"
                aba_logger.error(error_msg)
                # Don't retry on cancellation, return immediately
                return Statistics(
                    failed_count=len(batch),
                    error_message=[error_msg],
                    failed_items=[str(getattr(result, 'test_result_id', result)) for result in batch]
                )
            except Exception as e:
                if attempt < max_retries and await handle_db_timeout_error(e, f"batch_processing_attempt_{attempt + 1}"):
                    aba_logger.info(f"Retrying batch processing (attempt {attempt + 2}/{max_retries + 1})")
                    continue
                else:
                    aba_logger.error(f"Batch processing failed after {attempt + 1} attempts: {str(e)}")
                    return Statistics(
                        failed_count=len(batch),
                        error_message=[str(e)],
                        failed_items=[str(getattr(result, 'test_result_id', result)) for result in batch]
                    )

    async def process_test_results(self, total_to_process=None, get_results_func=None, process_batch_func=None, max_records=None, job_tracker: AsyncJobTracker = None):
        """
        Process test results in batches, reading from database batch by batch

        Args:
            total_to_process (int): Maximum number of records to process in total.
            get_results_func: Function to get results from database
            process_batch_func: Function to process each batch.
            max_records (int, optional): Additional limit to override total_to_process if smaller
        """
        # Determine the actual limit to process
        if max_records is not None and max_records < total_to_process:
            actual_limit = max_records
        else:
            actual_limit = total_to_process

        aba_logger.info(f"Start to process {actual_limit} records (total available: {total_to_process})")

        processed_count = 0
        last_id = None
        # all_results = []  # Accumulate results from all batches

        # Process until we've reached the target count or run out of records
        while processed_count < actual_limit:
            # Calculate how many records to fetch in this batch
            records_remaining = actual_limit - processed_count
            current_batch_size = min(self.batch_size, records_remaining)

            # Log progress to show we're not stuck
            progress_pct = (processed_count / actual_limit) * 100 if actual_limit > 0 else 0
            aba_logger.info(f"Processing batch {processed_count // self.batch_size + 1}: {processed_count}/{actual_limit} records ({progress_pct:.1f}%)")

            # Fetch the next batch from database with the specified filter
            batch = await get_results_func(last_id)
            if not batch:
                aba_logger.info("No more records to process")
                break

            # Only process up to current_batch_size records
            batch_to_process = batch[:current_batch_size]

            # Process this batch using the provided function
            batch_results = await self._process_batch_with_retry(batch_to_process, process_batch_func)

            # Accumulate results from this batch
            if batch_results:
                # all_results.extend(batch_results)
                if job_tracker:
                    # Join error messages if there are any
                    # error_msg = "; ".join(batch_results.error_message) if batch_results.error_message else None
                    await self.update_async_job_stats(
                        job_tracker,
                        created=batch_results.created_count,
                        updated=batch_results.updated_count,
                        failed=batch_results.failed_count,
                        error_message=batch_results.error_message,
                        failed_items=batch_results.failed_items
                    )

            # Update progress trackers
            processed_count += len(batch_to_process)
            # Find the largest test_result_id in the batch
            max_id = max(result.test_result_id for result in batch_to_process)
            last_id = max_id
            aba_logger.info(f"Updated last_id to {last_id} for next batch")

            aba_logger.info(f"Completed {processed_count}/{actual_limit} records ({processed_count / actual_limit * 100:.1f}%)")

            # If we've processed enough records, break the loop
            if processed_count >= actual_limit:
                break

        aba_logger.info(f"Processing complete. Processed {processed_count}/{actual_limit} records.")
        # return all_results

    def get_statistics_summary(self):
        """
        Get a formatted summary of the statistics gathered during analysis.

        Returns:
            str: A formatted string containing the statistics
        """
        total = self.stats['total_records'] or 1  # Avoid division by zero

        summary = "Analysis Statistics:\n"
        summary += f"Total records processed: {self.stats['total_records']}\n"
        summary += f"Records without log data: {self.stats['no_log_data']} ({self.stats['no_log_data'] / total * 100:.1f}%)\n"
        summary += f"Records not found in ChromaDB: {self.stats['not_in_chroma_db']} ({self.stats['not_in_chroma_db'] / total * 100:.1f}%)\n"
        summary += f"Records using exact match: {self.stats['exact_match']} ({self.stats['exact_match'] / total * 100:.1f}%)\n"
        summary += f"Records using similar search: {self.stats['using_similar_search']} ({self.stats['using_similar_search'] / total * 100:.1f}%)\n"
        summary += f"Records using last fail records: {self.stats['using_last_fail_records']} ({self.stats['using_last_fail_records'] / total * 100:.1f}%)\n"
        summary += f"Records without notes: {self.stats['no_notes']} ({self.stats['no_notes'] / total * 100:.1f}%)\n"
        summary += f"Errors during processing: {self.stats['errors']} ({self.stats['errors'] / total * 100:.1f}%)\n"
        aba_logger.info(f"Analysis statistics: {summary}")

        return summary

    def analyze_data(self, get_results_func, process_func):
        """
        Analyze data for a batch of test results
        """
        async def analyze_batch(build_number: str, consolidate_status: int, max_records: int = None, job_tracker: AsyncJobTracker = None):
            nonlocal get_results_func
            nonlocal process_func

            async def process_batch(batch):
                """Process a batch of test results in parallel"""
                # # Create thread-safe stats wrapper
                # safe_stats = ThreadSafeStats(self.stats, self.stats_lock)

                # Process all test results in the batch concurrently
                error_count = 0
                success_count = 0
                error_messages = []
                failed_items = []

                tasks = [process_func(test_result) for test_result in batch]
                results = await asyncio.gather(*tasks, return_exceptions=True)

                # Handle any exceptions that occurred
                processed_results = []
                for i, result in enumerate(results):
                    if isinstance(result, Exception):
                        aba_logger.error(f"Error analyzing test result {batch[i].test_result_id}: {str(result)}")
                        # safe_stats.increment('errors')
                        # Add a minimal error result
                        processed_results.append({
                            'test_result_id': batch[i].test_result_id,
                            'test_id': batch[i].test_id,
                            'build_number': batch[i].build_number,
                            'error': str(result)
                        })
                        error_count += 1
                        error_messages.append(str(result))
                        failed_items.append(str(batch[i].test_result_id))

                    else:
                        processed_results.append(result)
                        success_count += 1
                await save_analysis_results(processed_results)
                return Statistics(
                    created_count=success_count,
                    failed_count=error_count,
                    error_message=error_messages,
                    failed_items=failed_items
                )

            try:
                aba_logger.info(f"Starting analysis process for build {build_number}, consolidate_status: {consolidate_status}")

                total_to_process = await get_total_records(
                    filter_func=get_results_func(build_number, consolidate_status),
                    base_query=ABATestResult.objects
                )
                get_results_func = await get_db_results_batch(
                    filter_func=get_results_func(build_number, consolidate_status),
                    base_query=ABATestResult.objects,
                    batch_size=self.batch_size
                )

                process_batch_func = process_batch
                await self.process_test_results(
                    total_to_process,
                    get_results_func,
                    process_batch_func,
                    max_records,
                    job_tracker
                )
            except Exception as e:
                aba_logger.error(f"Error processing test results for build {build_number}: {str(e)}")
                aba_logger.debug(traceback.format_exc())
                # Only add the exception error if no individual batch errors were tracked
                # This prevents double counting errors that were already tracked per batch
                if job_tracker:
                    job_tracker.add_error(f"Overall analysis failed: {str(e)}")
                raise

            aba_logger.info(f"Completed analysis process for build {build_number}")
            return []  # Return empty list since results are saved to database

        return analyze_batch

    async def analyze_not_run_data(self, build_number: str, consolidate_status: int, max_records: int = None, job_tracker: AsyncJobTracker = None) -> List[dict]:
        """
        Analyze not run data for a batch of test results
        """
        analyze_batch = self.analyze_data(get_results_func=get_results_not_run, process_func=self.log_process.process_not_run_data)
        return await analyze_batch(build_number, consolidate_status, max_records, job_tracker)

    async def analyze_log_data(self, build_number: str, consolidate_status: int, max_records: int = None, job_tracker: AsyncJobTracker = None) -> List[dict]:
        """
        Analyze log data for a batch of test results
        """
        analyze_batch = self.analyze_data(get_results_func=get_results_to_analyze, process_func=self.log_process.analyze_log_data)
        return await analyze_batch(build_number, consolidate_status, max_records, job_tracker)

    async def prepare_history_records(self, build_number, consolidate_status: int = None, max_records: int = None):
        """
        Prepare history records for failed tests.

        Args:
            build_number (str): Build number to process

        Returns:
            List[Dict]: List of history records with last failed build information
        """
        try:
            aba_logger.info(f"Preparing history records for build {build_number}")
            get_results_func = await get_db_results_batch(
                filter_func=get_results_to_prepare_history(build_number),
                base_query=ABATestResult.objects,
                batch_size=self.batch_size
            )
            total_to_process = await get_total_records(
                filter_func=get_results_to_prepare_history(build_number, consolidate_status),
                base_query=ABATestResult.objects
            )

            process_batch_func = self.process_batch_for_history
            # Get the analysis results using the same filter as process_test_results
            results = await self.process_test_results(
                total_to_process,
                get_results_func,
                process_batch_func,
                max_records
            )

            aba_logger.info(f"Retrieved history records for {len(results)} tests")
            return results
        except Exception as e:
            aba_logger.error(f"Error preparing history records: {str(e)}")
            aba_logger.debug(traceback.format_exc())
            return []

    async def process_batch_for_history(self, batch):
        """
        Process a batch of test results for history records.

        Args:
            batch (List[ABATestResult]): Batch of test results to process
            save_to_db (bool): Not used in this context

        Returns:
            List[Dict]: Processed history records
        """
        try:
            aba_logger.info(f"Processing history batch of {len(batch)} test results")
            results = []

            for test_result in batch:
                try:
                    # Get previous build results for this test
                    prev_results = await self.get_previous_build_result_by_off_set(
                        test_name=get_attr(test_result, 'test_name', None),
                        offset=5,
                        build_number=get_attr(test_result, 'build_number', None),
                        os=get_attr(test_result, 'os', None),
                        level_name=get_attr(test_result, 'level_name', None),
                        scenario_groupname=get_attr(test_result, 'scenario_groupname', None)
                    )

                    if prev_results:
                        # Get the most recent failed build
                        last_failed = next((r for r in prev_results if get_attr(r, 'result_type', None) != 'Passed'), None)

                        if last_failed:
                            results.append({
                                'test_result_id': get_attr(test_result, 'test_result_id', None),
                                'build_number': get_attr(test_result, 'build_number', None),
                                'test_name': get_attr(test_result, 'test_name', None),
                                'last_failed_build_number': get_attr(last_failed, 'build_number', None),
                                'last_failed_result_id': get_attr(last_failed, 'test_result_id', None)
                            })
                except Exception as e:
                    aba_logger.error(f"Error processing history for test {get_attr(test_result, 'test_name', None)}: {str(e)}")
                    continue

            aba_logger.info(f"Completed history batch processing, found {len(results)} history records")
            await save_history_results(results)

            return results
        except Exception as e:
            aba_logger.error(f"Error processing history batch: {str(e)}")
            aba_logger.debug(traceback.format_exc())
            return []

    async def get_previous_build_result_by_off_set(self, test_name, offset: int = 5, build_number: str = None, os: str = None, level_name: str = None, scenario_groupname: str = None):
        """
        Get previous build results for a specific test.

        Uses a window function to rank results and returns the top result for each build.

        Args:
            test_name (str): Name of the test to match
            offset (int): Maximum number of records to return
            build_number (str, optional): If provided, only return results with build_number less than this value
            os (str, optional): If provided, filter by operating system
            level_name (str, optional): If provided, filter by level name
            scenario_groupname (str, optional): If provided, filter by scenario group name

        Returns:
            List[ABATestResult]: List of test results ordered by build_number desc

        Raises:
            Exception: If there is an error retrieving previous build results
        """
        try:
            cache_key = f"{self.cache_key_prefix}_prev_build_{test_name}_{offset}_{build_number}_{os}_{level_name}_{scenario_groupname}"
            cached_results = await self.safe_cache_get(cache_key)
            if cached_results is not None:
                # When retrieved from Redis, the objects will be dictionaries
                return cached_results
            aba_logger.info(f"Retrieving previous build results for {test_name}, offset: {offset}, build: {build_number}, os: {os}, level: {level_name}, scenario: {scenario_groupname}")
            results = await get_previous_build_result_by_off_set(test_name=test_name, offset=offset, build_number=build_number, level_name=level_name, scenario_groupname=scenario_groupname)
            if results:
                await self.safe_cache_set(cache_key, results, timeout=self.cache_ttl)
            aba_logger.info(f"Retrieved {len(results)} previous build results for {test_name}")
            return results
        except Exception as e:
            aba_logger.error(f"Error getting previous build results: {str(e)}")
            aba_logger.debug(traceback.format_exc())
            return []


if __name__ == "__main__":
    # asyncio.run(DataPreparation().analyze_log_data(build_number='11.5.0600.0045', consolidate_status=0))
    asyncio.run(DataPreparation().prepare_history_records(build_number='11.5.0600.0051', consolidate_status=None))
