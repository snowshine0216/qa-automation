"""
Jira Background Job Service.
Handles background processing of Jira test set copy jobs.
"""

import asyncio
import threading
import time
from typing import Dict, Any, Optional
from qm_app.models.jira_models import JiraJobStatus, JiraTestSetCreationStatus
from qm_app.services.jira_service.jira_copy_ts import JiraCopyTestSet
from qm_app.utils.logger import app_logger as logger


class JiraBackgroundJobService:
    """
    Service for managing background Jira test set copy jobs.
    """

    def __init__(self):
        self.running_jobs: Dict[str, threading.Thread] = {}
        self.job_results: Dict[str, Dict[str, Any]] = {}
        self.lock = threading.Lock()

    def submit_copy_job(self, job_id: str, filter_criteria: Dict[str, Any],
                        sprint_mapping: Dict[str, int], target_release: Dict[str, str]) -> bool:
        """
        Submit a new copy job for background processing.

        Args:
            job_id: UUID of the job
            filter_criteria: Search criteria for test sets
            sprint_mapping: Sprint mapping information with source sprint name and target sprint id
            target_release: Target release information

        Returns:
            True if job was submitted successfully, False otherwise
        """
        try:
            # Check if job already exists and is not running
            with self.lock:
                if job_id in self.running_jobs:
                    logger.warning(f"Job {job_id} is already running")
                    return False

                # Start background thread
                thread = threading.Thread(
                    target=self._run_copy_job,
                    args=(job_id, filter_criteria, sprint_mapping, target_release),
                    daemon=True
                )
                self.running_jobs[job_id] = thread
                thread.start()

                logger.info(f"Submitted copy job {job_id} for background processing")
                return True

        except Exception as e:
            logger.error(f"Failed to submit copy job {job_id}: {str(e)}")
            return False

    def _run_copy_job(self, job_id: str, filter_criteria: Dict[str, Any],
                      sprint_mapping: Dict[str, int], target_release: Dict[str, Any]):
        """
        Run the copy job in a background thread.

        Args:
            job_id: UUID of the job
            filter_criteria: Search criteria for test sets
            sprint_mapping: Sprint mapping information with source sprint name and target sprint id
            target_release: Target release information
        """
        try:
            # Create new event loop for this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            # Run the async copy operation
            result = loop.run_until_complete(
                self._execute_copy_operation(job_id, filter_criteria, sprint_mapping, target_release)
            )

            # Store result
            with self.lock:
                self.job_results[job_id] = result

        except Exception as e:
            logger.error(f"Error in background copy job {job_id}: {str(e)}")
            # Update job status to failed
            try:
                job = JiraJobStatus.objects.get(job_id=job_id)
                job.status = 'failed'
                job.save()
            except Exception as db_error:
                logger.error(f"Failed to update job status in database: {str(db_error)}")
        finally:
            # Clean up
            with self.lock:
                if job_id in self.running_jobs:
                    del self.running_jobs[job_id]
            loop.close()

    async def _execute_copy_operation(self, job_id: str, filter_criteria: Dict[str, Any],
                                      sprint_mapping: Dict[str, int], target_release: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the actual copy operation.

        Args:
            job_id: UUID of the job
            filter_criteria: Search criteria for test sets
            sprint_mapping: Sprint mapping information with source sprint name and target sprint id
            target_release: Target release information

        Returns:
            Dictionary with operation results
        """
        try:
            # Initialize copy service
            copy_service = JiraCopyTestSet(batch_size=10, max_concurrent=5)

            # Execute copy operation with job tracking
            formatted_results, batch_result = await copy_service.copy_test_sets_with_job_tracking(
                job_id=job_id,
                target_version=target_release,
                sprint_mapping=sprint_mapping,
                criteria=filter_criteria,
            )

            # Close service
            await copy_service.close()

            return {
                'success': True,
                'formatted_results': formatted_results,
                'batch_result': {
                    'total_processed': batch_result.total_processed,
                    'successful_copies': batch_result.successful_copies,
                    'failed_copies': batch_result.failed_copies,
                    'test_set_links': batch_result.test_set_links
                }
            }

        except Exception as e:
            logger.error(f"Error executing copy operation for job {job_id}: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the status of a background job.

        Args:
            job_id: UUID of the job

        Returns:
            Dictionary with job status information or None if not found
        """
        try:
            # Check if job is running
            with self.lock:
                is_running = job_id in self.running_jobs

            # Get job from database
            job = JiraJobStatus.objects.get(job_id=job_id)

            # Get test set creation details
            test_set_details = []
            test_set_creations = JiraTestSetCreationStatus.objects.filter(job=job)

            for test_set in test_set_creations:
                test_set_details.append({
                    'id': test_set.id,
                    'test_set_key': test_set.test_set_key,
                    'new_test_set_key': test_set.new_test_set_key,
                    'overall_status': test_set.overall_status,
                    'progress_percentage': test_set.progress_percentage,
                    'create_test_set_status': test_set.create_test_set_status,
                    'create_test_set_error': test_set.create_test_set_error,
                    'update_story_points_status': test_set.update_story_points_status,
                    'update_story_points_error': test_set.update_story_points_error,
                    'create_sub_tasks_status': test_set.create_sub_tasks_status,
                    'create_sub_tasks_error': test_set.create_sub_tasks_error,
                    'create_links_status': test_set.create_links_status,
                    'create_links_error': test_set.create_links_error,
                    'created_at': test_set.created_at.isoformat(),
                    'updated_at': test_set.updated_at.isoformat(),
                    'error_messages': test_set.error_messages,
                    'warning_messages': test_set.warning_messages
                })

            return {
                'job_id': str(job.job_id),
                'status': job.status,
                'progress_percentage': job.progress_percentage,
                'total_items_num': job.total_items_num,
                'processed_items_num': job.processed_items_num,
                'successful_items_num': job.successful_items_num,
                'failed_items_num': job.failed_items_num,
                'total_items': job.total_items,
                'processed_items': job.processed_items,
                'successful_items': job.successful_items,
                'failed_items': job.failed_items,
                'created_at': job.created_at.isoformat(),
                'updated_at': job.updated_at.isoformat(),
                'filter_criteria': job.filter_criteria,
                'sprint_mapping': job.sprint_mapping,
                'target_release': job.target_release,
                'formatted_results': job.formatted_results,
                'error_messages': job.error_messages,
                'warning_messages': job.warning_messages,
                'test_set_details': test_set_details,
                'is_running': is_running
            }

        except JiraJobStatus.DoesNotExist:
            return None
        except Exception as e:
            logger.error(f"Error getting job status for {job_id}: {str(e)}")
            return None

    def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a running job.

        Args:
            job_id: UUID of the job

        Returns:
            True if job was cancelled successfully, False otherwise
        """
        try:
            with self.lock:
                if job_id in self.running_jobs:
                    # Note: We can't actually cancel a running thread in Python
                    # We can only mark it for cancellation and let it finish gracefully
                    logger.info(f"Job {job_id} will be marked for cancellation")

                    # Update job status in database
                    job = JiraJobStatus.objects.get(job_id=job_id)
                    job.status = 'failed'
                    job.save()

                    return True
                else:
                    logger.warning(f"Job {job_id} is not running")
                    return False

        except Exception as e:
            logger.error(f"Error cancelling job {job_id}: {str(e)}")
            return False

    def get_running_jobs(self) -> list:
        """
        Get list of currently running job IDs.

        Returns:
            List of running job IDs
        """
        with self.lock:
            return list(self.running_jobs.keys())

    async def _async_prepare_copy_job(self, job_id: str, filter_criteria: Dict[str, Any],
                                      sprint_mapping: Dict[str, int], target_release: Dict[str, str]) -> Dict[str, Any]:
        """
        Async method to prepare copy job by searching for test sets and returning preview.

        This is the first step of the two-step workflow. It:
        1. Validates the criteria
        2. Searches for test sets
        3. Generates JQL query
        4. Returns preview data (JQL + test set keys)

        Args:
            job_id: UUID of the job
            filter_criteria: Search criteria for test sets
            sprint_mapping: Sprint mapping information
            target_release: Target release information

        Returns:
            Dictionary containing preview data or error
        """
        from asgiref.sync import sync_to_async

        try:
            # Initialize copy service
            copy_service = JiraCopyTestSet(batch_size=10, max_concurrent=5)

            try:
                # Update job status to pending_confirmation (wrap sync DB operation)
                await sync_to_async(copy_service.update_job_status)(job_id, 'pending_confirmation')

                if not filter_criteria:
                    error_msg = "No search criteria available"
                    await sync_to_async(copy_service.add_job_error)(job_id, "ValidationError", error_msg)
                    await sync_to_async(copy_service.update_job_status)(job_id, 'failed')
                    return {'error': error_msg}

                if not target_release or not sprint_mapping:
                    error_msg = "Failed to resolve target version or sprint"
                    await sync_to_async(copy_service.add_job_error)(job_id, "ValidationError", error_msg)
                    await sync_to_async(copy_service.update_job_status)(job_id, 'failed')
                    return {'error': error_msg}

                logger.info(f"Preparing copy job {job_id} with preview")

                # Search for test set keys (result includes JQL query)
                search_result = await copy_service._search_test_set_keys(filter_criteria)

                # Extract data from search result
                test_set_keys = search_result.issue_keys if search_result else []
                jql = search_result.jql_query if search_result else "N/A"

                logger.info(f"Generated JQL: {jql}")

                if not test_set_keys:
                    warning_msg = "No test sets found matching criteria"
                    await sync_to_async(copy_service.add_job_warning)(job_id, "NoResults", warning_msg)

                # Update job with preview data (wrap sync DB operation)
                await sync_to_async(copy_service.update_job_status)(
                    job_id,
                    'pending_confirmation',
                    total_items_num=len(test_set_keys),
                    total_items=test_set_keys
                )

                preview_data = {
                    'job_id': job_id,
                    'jql': jql,
                    'test_set_keys': test_set_keys,
                    'total_count': len(test_set_keys),
                    'target_version': target_release,
                    'sprint_mapping': sprint_mapping,
                    'filter_criteria': filter_criteria
                }

                logger.info(f"Job {job_id} prepared with {len(test_set_keys)} test sets")
                return preview_data

            finally:
                # Close service
                await copy_service.close()

        except Exception as e:
            error_msg = f"Error in prepare_copy_job: {str(e)}"
            logger.error(error_msg)
            try:
                copy_service = JiraCopyTestSet(batch_size=10, max_concurrent=5)
                await sync_to_async(copy_service.add_job_error)(job_id, "UnexpectedError", error_msg)
                await sync_to_async(copy_service.update_job_status)(job_id, 'failed')
            except Exception as update_error:
                logger.error(f"Failed to update job status: {str(update_error)}")
            return {'error': error_msg}

    def prepare_copy_job(self, job_id: str, filter_criteria: Dict[str, Any],
                         sprint_mapping: Dict[str, int], target_release: Dict[str, str]) -> tuple[bool, Optional[Dict[str, Any]]]:
        """
        Prepare a copy job by searching for test sets and returning preview.

        This is the first step of the two-step workflow. It performs the search
        synchronously and returns the preview data immediately.

        Args:
            job_id: UUID of the job
            filter_criteria: Search criteria for test sets
            sprint_mapping: Sprint mapping information
            target_release: Target release information

        Returns:
            Tuple of (success, preview_data)
        """
        try:
            # Create new event loop for this operation
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            try:
                # Call the async method
                preview_data = loop.run_until_complete(
                    self._async_prepare_copy_job(
                        job_id=job_id,
                        filter_criteria=filter_criteria,
                        sprint_mapping=sprint_mapping,
                        target_release=target_release
                    )
                )

                if 'error' in preview_data:
                    logger.error(f"Error preparing job {job_id}: {preview_data['error']}")
                    return False, preview_data

                logger.info(f"Successfully prepared job {job_id} with {preview_data.get('total_count', 0)} test sets")
                return True, preview_data

            finally:
                loop.close()

        except Exception as e:
            logger.error(f"Failed to prepare copy job {job_id}: {str(e)}")
            return False, {'error': str(e)}

    def execute_copy_job(self, job_id: str) -> bool:
        """
        Execute a prepared copy job in the background.

        This is the second step of the two-step workflow. It starts the actual
        copy operation in a background thread.

        Args:
            job_id: UUID of the job

        Returns:
            True if job execution was started successfully, False otherwise
        """
        try:
            # Get job from database to retrieve stored parameters
            job = JiraJobStatus.objects.get(job_id=job_id)

            if job.status != 'pending_confirmation':
                logger.warning(f"Job {job_id} is not in pending_confirmation status (current: {job.status})")
                return False

            # Check if job already running
            with self.lock:
                if job_id in self.running_jobs:
                    logger.warning(f"Job {job_id} is already running")
                    return False

                # Start background thread
                thread = threading.Thread(
                    target=self._run_execute_job,
                    args=(
                        job_id,
                        job.filter_criteria,
                        job.sprint_mapping,
                        job.target_release,
                        job.total_items  # Pass the test set keys from preview
                    ),
                    daemon=True
                )
                self.running_jobs[job_id] = thread
                thread.start()

                logger.info(f"Started execution for job {job_id}")
                return True

        except JiraJobStatus.DoesNotExist:
            logger.error(f"Job {job_id} not found in database")
            return False
        except Exception as e:
            logger.error(f"Failed to execute copy job {job_id}: {str(e)}")
            return False

    def _run_execute_job(self, job_id: str, filter_criteria: Dict[str, Any],
                         sprint_mapping: Dict[str, int], target_release: Dict[str, Any],
                         test_set_keys: list):
        """
        Run the execute phase of copy job in a background thread.

        Args:
            job_id: UUID of the job
            filter_criteria: Search criteria (for reference)
            sprint_mapping: Sprint mapping information
            target_release: Target release information
            test_set_keys: List of test set keys to copy (from preview)
        """
        try:
            # Create new event loop for this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            # Run the async execute operation
            result = loop.run_until_complete(
                self._execute_confirmed_copy(job_id, sprint_mapping, target_release, test_set_keys)
            )

            # Store result
            with self.lock:
                self.job_results[job_id] = result

        except Exception as e:
            logger.error(f"Error in background execute job {job_id}: {str(e)}")
            # Update job status to failed
            try:
                job = JiraJobStatus.objects.get(job_id=job_id)
                job.status = 'failed'
                job.save()
            except Exception as db_error:
                logger.error(f"Failed to update job status in database: {str(db_error)}")
        finally:
            # Clean up
            with self.lock:
                if job_id in self.running_jobs:
                    del self.running_jobs[job_id]
            loop.close()

    async def _execute_confirmed_copy(self, job_id: str, sprint_mapping: Dict[str, int],
                                      target_release: Dict[str, Any], test_set_keys: list) -> Dict[str, Any]:
        """
        Execute the confirmed copy operation.

        This is the second step of the two-step workflow. It:
        1. Updates job status to running
        2. Copies the test sets
        3. Formats results
        4. Completes the job

        Args:
            job_id: UUID of the job
            sprint_mapping: Sprint mapping information
            target_release: Target release information
            test_set_keys: List of test set keys to copy (from preview)

        Returns:
            Dictionary with operation results
        """
        try:
            # Initialize copy service
            copy_service = JiraCopyTestSet(batch_size=10, max_concurrent=5)

            try:
                # Update job status to running
                copy_service.update_job_status(job_id, 'running')

                if not test_set_keys:
                    warning_msg = "No test sets to copy"
                    copy_service.add_job_warning(job_id, "NoResults", warning_msg)
                    copy_service.update_job_status(job_id, 'completed')
                    return {
                        'success': True,
                        'formatted_results': [],
                        'batch_result': {
                            'total_processed': 0,
                            'successful_copies': 0,
                            'failed_copies': 0,
                            'test_set_links': []
                        }
                    }

                logger.info(f"Executing copy job {job_id} for {len(test_set_keys)} test sets")

                # Update job with total items
                copy_service.update_job_progress(job_id, 0, total_items=test_set_keys)
                copy_service.update_job_status(
                    job_id,
                    'running',
                    total_items_num=len(test_set_keys),
                    total_items=test_set_keys
                )

                # Copy test sets in parallel batches with progress tracking
                logger.info(f"Copying {len(test_set_keys)} test sets in parallel batches")
                copy_results = await copy_service._copy_test_sets_in_batches_with_tracking(
                    job_id, test_set_keys, target_release, sprint_mapping
                )

                # Format results
                logger.info("Formatting results")
                formatted_results = copy_service.get_formatted_results_from_batch(copy_results)

                # Complete the job
                final_results = {
                    'summary': 'Copy operation completed successfully',
                    'total_processed': copy_results.total_processed,
                    'successful_copies': copy_results.successful_copies,
                    'failed_copies': copy_results.failed_copies,
                    'test_set_links': copy_results.test_set_links
                }

                copy_service.complete_job(job_id, final_results)

                logger.info(f"Copy operation completed. Successfully copied {len(formatted_results)} test sets")

                return {
                    'success': True,
                    'formatted_results': formatted_results,
                    'batch_result': {
                        'total_processed': copy_results.total_processed,
                        'successful_copies': copy_results.successful_copies,
                        'failed_copies': copy_results.failed_copies,
                        'test_set_links': copy_results.test_set_links
                    }
                }

            finally:
                # Close service
                await copy_service.close()

        except Exception as e:
            error_msg = f"Error executing confirmed copy for job {job_id}: {str(e)}"
            logger.error(error_msg)
            try:
                copy_service = JiraCopyTestSet(batch_size=10, max_concurrent=5)
                copy_service.add_job_error(job_id, "UnexpectedError", error_msg)
                copy_service.update_job_status(job_id, 'failed')
            except Exception as update_error:
                logger.error(f"Failed to update job status: {str(update_error)}")
            return {
                'success': False,
                'error': str(e)
            }

    def cleanup_completed_jobs(self):
        """
        Clean up completed job results (optional maintenance method).
        """
        with self.lock:
            # Remove old results (older than 1 hour)
            current_time = time.time()
            jobs_to_remove = []

            for job_id, result in self.job_results.items():
                if 'timestamp' in result and current_time - result['timestamp'] > 3600:
                    jobs_to_remove.append(job_id)

            for job_id in jobs_to_remove:
                del self.job_results[job_id]
                logger.info(f"Cleaned up completed job result: {job_id}")


# Global instance
background_service = JiraBackgroundJobService()
