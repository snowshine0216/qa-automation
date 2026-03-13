import asyncio
import sys
from pathlib import Path
import traceback
from asgiref.sync import sync_to_async


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.aba_v2.aba_models.statistics import Statistics
from qm_app.services.aba_v2.ana_prepare.data_preparation import DataPreparation
from qm_app.utils.logger import app_logger as logger
from qm_app.services.db_service.db_query import get_notes_needs_saving_to_db, get_results_needs_saving_logs_to_chroma, get_results_needs_saving_logs_to_db
from qm_app.models.aba_models import ABATestResult
from qm_app.services.db_service.db_operation import bulk_update_save_to_chroma, get_db_results_batch, get_total_records
from qm_app.services.aba_v2.async_job_tracker import AsyncJobTracker, get_current_job_tracker, track_async_job


class PreparationMain(DataPreparation):
    def __init__(self, batch_size=50, cache_ttl=7200, debug=False):
        super().__init__(batch_size, cache_ttl, debug)

    @track_async_job("store_note_data")
    async def store_note_data(self, build_number=None) -> AsyncJobTracker:
        """
        Store note data for a build number
        """
        try:
            # Get current tracker for statistics tracking
            tracker = get_current_job_tracker()

            # Get total count and setup functions for notes
            total_to_process_notes = await get_total_records(
                filter_func=get_notes_needs_saving_to_db(build_number=build_number),
                base_query=ABATestResult.objects
            )

            get_notes_func = await get_db_results_batch(
                filter_func=get_notes_needs_saving_to_db(build_number=build_number),
                base_query=ABATestResult.objects,
                batch_size=self.batch_size
            )

            get_rally_data_func = self.note_process.get_note_data
            save_notes_func = self.note_process.save_notes_to_aba_lu_analysis

            async def process_batch_notes(batch) -> Statistics:
                """Process a batch of test results: save notes to database"""
                try:
                    return await self._process_batch_with_retry(
                        batch,
                        lambda b: self.note_process.save_notes_to_db(b, get_rally_data_func, save_notes_func)
                    )

                except Exception as e:
                    logger.error(f"Error in process_batch_notes: {str(e)}")
                    # Mark all test_result_ids in this batch as failed
                    failed_ids = [str(result.test_result_id) for result in batch]
                    return Statistics(
                        failed_count=len(batch),
                        error_message=[str(e)],
                        failed_items=failed_ids
                    )

            # Process notes
            await self.process_test_results(total_to_process_notes, get_notes_func, process_batch_notes, job_tracker=tracker)

            # Log summary
            logger.info(f"Note data storage completed for build {build_number}")

            return tracker

        except Exception as e:
            logger.error(f"Error in store_note_data: {str(e)}")
            logger.debug(traceback.format_exc())
            if tracker:
                await self.update_async_job_stats(tracker, error_message=[str(e)], failed=total_to_process_notes)

        return tracker

    @track_async_job("store_log_data")
    async def store_log_data(self, build_number=None, save_value: int = 0) -> AsyncJobTracker:
        """
        Store log data: process logs only (database updates)
        Seems no usage, so not tested yet
        """
        try:
            # Get total count and setup functions for logs
            total_to_process = await get_total_records(
                filter_func=get_results_needs_saving_logs_to_db(build_number=build_number, save_value=save_value),
                base_query=ABATestResult.objects
            )

            get_results_func = await get_db_results_batch(
                filter_func=get_results_needs_saving_logs_to_db(build_number=build_number, save_value=save_value),
                base_query=ABATestResult.objects,
                batch_size=self.batch_size
            )

            # Get current tracker for statistics tracking
            tracker = get_current_job_tracker()

            async def process_batch_logs(batch) -> Statistics:
                """Process a batch of test results: save logs to database"""
                try:
                    result = await self._process_batch_with_retry(
                        batch,
                        lambda b: self.log_process.save_log_to_db(b)
                    )

                    return result
                except Exception as e:
                    logger.error(f"Error in process_batch_logs: {str(e)}")
                    # Mark all test_result_ids in this batch as failed
                    failed_ids = [str(result.test_result_id) for result in batch]

                    return Statistics(failed_count=len(batch), error_message=[str(e)], failed_items=failed_ids)

            # Process logs only
            await self.process_test_results(total_to_process, get_results_func, process_batch_logs, job_tracker=tracker)

            # Log summary
            logger.info(f"Log data storage completed for build {build_number}")

        except Exception as e:
            logger.error(f"Error in store_log_data: {str(e)}")
            logger.debug(traceback.format_exc())
            if tracker:
                await self.update_async_job_stats(tracker, error_message=[str(e)], failed=total_to_process)

        return tracker

    @track_async_job("store_rag_data")
    async def store_rag_data(self, build_number=None, save_value: int = 0, exclude: bool = True) -> AsyncJobTracker:
        """
        Store RAG data: process logs only (ChromaDB storage and database updates)
        """
        try:

            # Get current tracker for statistics tracking
            tracker = get_current_job_tracker()

            # Get total count and setup functions for logs
            total_to_process = await get_total_records(
                filter_func=get_results_needs_saving_logs_to_chroma(build_number=build_number, save_value=save_value, exclude=exclude),
                base_query=ABATestResult.objects
            )

            get_results_func = await get_db_results_batch(
                filter_func=get_results_needs_saving_logs_to_chroma(build_number=build_number, save_value=save_value, exclude=exclude),
                base_query=ABATestResult.objects,
                batch_size=self.batch_size
            )

            async def process_batch_logs(batch) -> Statistics:
                """Process a batch of test results: save logs to chroma and update database"""
                try:
                    # Save to ChromaDB and get results with retry logic
                    save_result = await self._process_batch_with_retry(
                        batch,
                        self.log_process.save_log_to_chroma
                    )

                    logger.info(f"Save result: {save_result}")

                    failed_ids = save_result.failed_items  # List of strings
                    failed_ids_set = set(failed_ids)  # Convert to set for faster lookup
                    success_ids = [str(result.test_result_id) for result in batch if str(result.test_result_id) not in failed_ids_set]
                    # Update database for successful saves with retry logic
                    if success_ids:
                        try:
                            await self._process_batch_with_retry(
                                success_ids,
                                lambda b: bulk_update_save_to_chroma(b, save_value=1)
                            )
                            logger.info(f"Updated database for {len(success_ids)} successful ChromaDB saves")

                        except Exception as update_error:
                            logger.error(f"Failed to update database for successful saves: {str(update_error)}")

                    if failed_ids:
                        # update to 2 which means failed to save to chroma
                        try:
                            await self._process_batch_with_retry(
                                failed_ids,
                                lambda b: bulk_update_save_to_chroma(b, save_value=2)
                            )
                            logger.info(f"Updated database for {len(failed_ids)} failed ChromaDB saves")

                        except Exception as update_error:
                            logger.error(f"Failed to update database for error: {str(update_error)}")

                    return save_result

                except Exception as e:
                    logger.error(f"Error in process_batch_logs: {str(e)}")
                    # Mark all test_result_ids in this batch as failed
                    failed_ids = [str(result.test_result_id) for result in batch]

                    return Statistics(failed_count=len(batch), error_message=[str(e)], failed_items=failed_ids)

            # Process logs only - FIXED: Pass job_tracker parameter
            await self.process_test_results(total_to_process, get_results_func, process_batch_logs, job_tracker=tracker)

            # Log summary
            logger.info(f"Log data storage completed for build {build_number}")
            # logger.info(f"Logs - Success: {len(all_logs_success_ids)}, Failed: {len(all_logs_failed_ids)}")

        except Exception as e:
            logger.error(f"Error in store_rag_data: {str(e)}")
            logger.debug(traceback.format_exc())
            if tracker:
                await self.update_async_job_stats(tracker, error_message=[str(e)], failed=total_to_process)

        return tracker

    @track_async_job("prepare_analysis_data")
    async def prepare_analysis_data(self, build_number, consolidate_status, progress_callback=None):
        """
        Prepare analysis data for a build number

        Args:
            build_number: Build number to prepare
            consolidate_status: Consolidation status
            progress_callback: Optional callback (current, total, message) for progress updates
        """
        import asyncio

        # Define total steps for progress tracking
        total_steps = 2

        try:
            # Get current tracker for statistics tracking
            tracker = get_current_job_tracker()

            logger.info(f"Starting complete analysis process for build {build_number}")

            logger.info(f"Start to analyze consolidated test results for build {build_number} and consolidate_status {consolidate_status}")

            # Report initial progress
            if progress_callback:
                progress_callback(0, total_steps, f"Starting analysis preparation for build {build_number}")

            # Step 1: Process not run data with timeout protection
            try:
                logger.info("Starting Step 1: analyze_not_run_data...")
                if progress_callback:
                    progress_callback(0, total_steps, "Step 1/2: Analyzing not-run test data...")

                # Use asyncio.wait_for with a reasonable timeout to prevent hanging
                await asyncio.wait_for(
                    self.analyze_not_run_data(build_number, consolidate_status, max_records=None, job_tracker=tracker),
                    timeout=3600.0  # 1 hour timeout for this step
                )
                logger.info("Step 1 (analyze_not_run_data) completed successfully")
                if progress_callback:
                    progress_callback(1, total_steps, "Step 1/2: Not-run data analysis completed")
            except asyncio.TimeoutError:
                error_msg = f"Step 1 (analyze_not_run_data) timed out after 1 hour"
                logger.error(error_msg)
                if tracker:
                    tracker.add_error(error_msg)
                if progress_callback:
                    progress_callback(1, total_steps, f"Step 1/2: Timed out - {error_msg}")
                # Continue to next step even if this one fails
            except asyncio.CancelledError:
                error_msg = f"Step 1 (analyze_not_run_data) was cancelled"
                logger.error(error_msg)
                if tracker:
                    tracker.add_error(error_msg)
                # Don't re-raise CancelledError to avoid cascading cancellation
            except Exception as e:
                logger.error(f"Step 1 (analyze_not_run_data) failed: {str(e)}")
                if tracker:
                    tracker.add_error(f"analyze_not_run_data failed: {str(e)}")
                if progress_callback:
                    progress_callback(1, total_steps, f"Step 1/2: Failed - {str(e)}")
                # Continue to next step even if this one fails

            # Step 2: Process log data with timeout protection
            try:
                logger.info("Starting Step 2: analyze_log_data...")
                if progress_callback:
                    progress_callback(1, total_steps, "Step 2/2: Analyzing log data with LLM...")

                # Use asyncio.wait_for with a reasonable timeout to prevent hanging
                await asyncio.wait_for(
                    self.analyze_log_data(build_number, consolidate_status, max_records=None, job_tracker=tracker),
                    timeout=3600.0  # 1 hour timeout for this step
                )
                logger.info("Step 2 (analyze_log_data) completed successfully")
                if progress_callback:
                    progress_callback(2, total_steps, "Step 2/2: Log data analysis completed")
            except asyncio.TimeoutError:
                error_msg = f"Step 2 (analyze_log_data) timed out after 1 hour"
                logger.error(error_msg)
                if tracker:
                    tracker.add_error(error_msg)
                if progress_callback:
                    progress_callback(2, total_steps, f"Step 2/2: Timed out - {error_msg}")
                # Continue even if this step fails
            except asyncio.CancelledError:
                error_msg = f"Step 2 (analyze_log_data) was cancelled"
                logger.error(error_msg)
                if tracker:
                    tracker.add_error(error_msg)
                # Don't re-raise CancelledError to avoid cascading cancellation
            except Exception as e:
                logger.error(f"Step 2 (analyze_log_data) failed: {str(e)}")
                if tracker:
                    tracker.add_error(f"analyze_log_data failed: {str(e)}")
                if progress_callback:
                    progress_callback(2, total_steps, f"Step 2/2: Failed - {str(e)}")
                # Continue even if this step fails

            logger.info(f"Completed analysis for build {build_number}")
            if tracker:
                logger.info(f"Analysis statistics - Created: {tracker.created_count}, Updated: {tracker.updated_count}, Errors: {tracker.error_count}")
            if progress_callback:
                progress_callback(total_steps, total_steps, f"Analysis preparation completed for build {build_number}")
            # return summary
        except asyncio.CancelledError as e:
            error_msg = f"Overall prepare_analysis_data process was cancelled: {str(e)}"
            logger.error(error_msg)
            if tracker:
                tracker.add_error(error_msg)
            # Don't re-raise to prevent job tracker from failing
        except Exception as e:
            logger.error(f"Error in process_complete_analysis: {str(e)}")
            logger.debug(traceback.format_exc())
            if tracker:
                tracker.add_error(f"Overall process failed: {str(e)}")

        return tracker


if __name__ == "__main__":
    async def test_store_logs():
        main = PreparationMain(batch_size=2, debug=False)
        results = await main.store_rag_data()
        print("Log Results:", results)

    async def test_store_notes():
        main = PreparationMain()
        results = await main.store_note_data(build_number=None)
        print("Note Results:", results)

    async def test_prepare_analysis_data():
        main = PreparationMain(batch_size=10, debug=False)
        await main.prepare_analysis_data(build_number='11.5.0600.0124')

    asyncio.run(test_store_logs())
    # asyncio.run(test_store_notes())
    # asyncio.run(PreparationMain(debug=False).prepare_analysis_data(build_number='11.5.0700.0096', consolidate_status=None))
