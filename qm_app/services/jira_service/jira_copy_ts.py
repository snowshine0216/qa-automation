"""
Jira Copy Test Set Service.
Searches for test sets based on criteria and copies them in parallel batches.
"""

import asyncio
import json
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.services.jira_service.jira_search_service import JiraSearchService
from qm_app.services.jira_service.jira_operation_service import JiraOperationService
from qm_app.services.jira_service.models.jira_data_model import (
    BatchCopyResult, CopyResult, CopyOperationStatus, JiraCopyRequest
)
from qm_app.models.jira_models import JiraJobStatus, JiraTestSetCreationStatus
from qm_app.utils.logger import app_logger as logger
from qm_app.services.jira_service.jira_status_update_service import get_status_update_service


class JiraCopyTestSet:
    """
    Service for copying Jira test sets based on search criteria.
    Searches for test sets and copies them in parallel batches.
    """

    def __init__(self, batch_size: int = 10, max_concurrent: int = 5):
        """
        Initialize the Jira Copy Test Set service.

        Args:
            batch_size: Number of test sets to process in each batch
            max_concurrent: Maximum number of concurrent copy operations
        """
        self.search_service = JiraSearchService()
        self.operation_service = JiraOperationService()
        self.status_service = get_status_update_service()
        self.batch_size = batch_size
        self.max_concurrent = max_concurrent
        self.logger = logger

    def load_criteria_from_file(self, file_path: str = "qm_app/services/jira_service/TestSets.json") -> Dict[str, Any]:
        """
        Load search criteria from TestSets.json file.

        Args:
            file_path: Path to the TestSets.json file

        Returns:
            Dictionary containing search criteria
        """
        try:
            with open(file_path, 'r') as f:
                criteria = json.load(f)
            self.logger.info(f"Loaded criteria from {file_path}")
            return criteria.get('Filter', {})
        except Exception as e:
            self.logger.error(f"Failed to load criteria from {file_path}: {str(e)}")
            return {}

    async def copy_test_sets_with_job_tracking(
        self,
        job_id: str,
        target_version: dict,
        sprint_mapping: dict,
        criteria: Optional[Dict[str, Any]] = None,
    ) -> tuple[List[Dict[str, str]], BatchCopyResult]:
        """
        Copy test sets with database job tracking (legacy single-step method).

        This method is kept for backward compatibility. For new implementations,
        use prepare_copy_job() and execute_copy_job() for two-step workflow.

        Args:
            job_id: UUID of the job to track
            target_version: Target version for copied test sets
            sprint_mapping: Sprint mapping information with source sprint name and target sprint id
            criteria: Search criteria dictionary. If None, loads from TestSets.json

        Returns:
            Tuple of (formatted_results, batch_result)
        """
        try:
            # Update job status to running
            self.update_job_status(job_id, 'running')

            # Load criteria if not provided
            if criteria is None:
                criteria = self.load_criteria_from_file()

            if not criteria:
                error_msg = "No search criteria available"
                self.add_job_error(job_id, "ValidationError", error_msg)
                self.update_job_status(job_id, 'failed')
                return [], BatchCopyResult()

            if not target_version or not sprint_mapping:
                error_msg = "Failed to resolve target version or sprint"
                self.add_job_error(job_id, "ValidationError", error_msg)
                self.update_job_status(job_id, 'failed')
                return [], BatchCopyResult()

            self.logger.info(f"Starting test set copy operation with job tracking: {job_id}")

            # Step 1: Search for test set keys using criteria
            self.logger.info("Step 1: Searching for test set keys")
            search_result = await self._search_test_set_keys(criteria)
            test_set_keys = search_result.issue_keys if search_result else []

            if not test_set_keys:
                warning_msg = "No test sets found matching criteria"
                self.add_job_warning(job_id, "NoResults", warning_msg)
                self.update_job_status(job_id, 'completed')
                return [], BatchCopyResult()

            # Update job with total items and original items
            self.update_job_progress(job_id, 0, total_items=test_set_keys)
            self.update_job_status(job_id, 'running', total_items_num=len(test_set_keys), total_items=test_set_keys)

            self.logger.info(f"Found {len(test_set_keys)} test sets to copy: {test_set_keys}")

            # Step 2: Copy test sets in parallel batches with progress tracking
            self.logger.info(f"Step 2: Copying {len(test_set_keys)} test sets in parallel batches")
            copy_results = await self._copy_test_sets_in_batches_with_tracking(
                job_id, test_set_keys, target_version, sprint_mapping
            )

            # Step 3: Format results
            self.logger.info("Step 3: Formatting results")
            formatted_results = self.get_formatted_results_from_batch(copy_results)

            # Complete the job
            final_results = {
                'summary': 'Copy operation completed successfully',
                'total_processed': copy_results.total_processed,
                'successful_copies': copy_results.successful_copies,
                'failed_copies': copy_results.failed_copies,
                'test_set_links': copy_results.test_set_links
            }

            self.complete_job(job_id, final_results)

            self.logger.info(f"Copy operation completed. Successfully copied {len(formatted_results)} test sets")
            return formatted_results, copy_results

        except Exception as e:
            error_msg = f"Error in copy_test_sets_with_job_tracking: {str(e)}"
            self.logger.error(error_msg)
            self.add_job_error(job_id, "UnexpectedError", error_msg)
            self.update_job_status(job_id, 'failed')
            return [], BatchCopyResult()

    async def _search_test_set_keys(self, criteria: Dict[str, Any]):
        """
        Search for test set keys using the provided criteria.

        Args:
            criteria: Search criteria dictionary

        Returns:
            JiraSearchResult object containing issue_keys and jql_query
        """
        try:
            # Extract criteria parameters
            # Fix: releases should be a list of strings, not a list containing a single string
            release_value = criteria.get('release')
            releases = release_value if release_value else None
            stages = criteria.get('stage', [])
            project_names = criteria.get('project', [])
            keywords = criteria.get('keywords', [])
            sprints = criteria.get('sprint', [])

            # Add Test Set as issue type
            issue_types = ['Test Set']

            self.logger.info(f"Searching with criteria - releases: {releases}, stages: {stages}, "
                             f"projects: {project_names}, keywords: {keywords[:5] if keywords else []}..., sprints: {sprints}")

            # Use the search service to find test set keys
            search_result = await self.search_service.search_issues_async(
                releases=releases,  # type: ignore
                stages=stages,
                project_names=project_names,
                keywords=keywords,
                issue_types=issue_types,
                sprints=sprints,
                fields=['key']  # Only fetch key field for efficiency
            )

            return search_result

        except Exception as e:
            self.logger.error(f"Error searching for test set keys: {str(e)}")
            # Return empty result object
            from qm_app.services.jira_service.models.jira_search_model import JiraSearchResult
            return JiraSearchResult(
                total=0,
                start_at=0,
                issue_keys=[],
                jql_query="Error occurred during search",
                has_more=False,
                cached=False
            )

    async def _copy_test_sets_in_batches_with_tracking(
        self,
        job_id: str,
        test_set_keys: List[str],
        target_version: dict,
        sprint_mapping: dict,
    ) -> BatchCopyResult:
        """
        Copy test sets in parallel batches with job progress tracking.
        Directly uses JiraOperationService.copy_data_async_with_job_tracking.

        Args:
            job_id: UUID of the job to track
            test_set_keys: List of test set keys to copy
            target_version: Target version object
            sprint_mapping: Sprint mapping object

        Returns:
            BatchCopyResult with copy operation results
        """
        batch_result = BatchCopyResult()
        jira_base_url = self.operation_service.get_jira_server_info().get('baseUrl')
        if not jira_base_url:
            jira_base_url = 'https://strategyagile.atlassian.net'

        processed_items = []
        successful_items = []
        failed_items = []

        try:
            # Create test set creation status records for all test sets
            for test_set_key in test_set_keys:
                self.create_test_set_creation_status(job_id, test_set_key)

            # Process test sets in batches
            for i in range(0, len(test_set_keys), self.batch_size):
                batch = test_set_keys[i:i + self.batch_size]
                self.logger.info(f"Processing batch {i // self.batch_size + 1}: {batch}")

                # Create semaphore to limit concurrent operations
                semaphore = asyncio.Semaphore(self.max_concurrent)

                async def copy_single_test_set(test_set_key: str):
                    """Copy a single test set using the operation service directly."""
                    async with semaphore:
                        # Create copy request
                        request = JiraCopyRequest(
                            source_test_set_key=test_set_key,
                            target_version=target_version,
                            sprint_mapping=sprint_mapping
                        )

                        # Use the operation service's copy method with job tracking directly
                        return await self.operation_service.copy_data_async_with_job_tracking(request, job_id)

                # Execute batch copy operations in parallel - let operation service handle everything
                batch_responses = await asyncio.gather(
                    *[copy_single_test_set(test_set_key) for test_set_key in batch],
                    return_exceptions=True
                )

                # Process results and handle exceptions
                for j, response in enumerate(batch_responses):
                    test_set_key = batch[j]

                    if isinstance(response, Exception):
                        # Handle exceptions from gather
                        batch_result.add_result(CopyResult(
                            original_key=test_set_key,
                            status=CopyOperationStatus.ERROR,
                            error_message=str(response)
                        ), jira_base_url)
                        processed_items.append(test_set_key)
                        failed_items.append(test_set_key)
                    else:
                        # Convert JiraCopyResponse to CopyResult
                        error_message = None
                        if response.has_errors():
                            error_message = "; ".join([error.get('message', 'Unknown error') for error in response.errors])

                        copy_result = CopyResult(
                            original_key=test_set_key,
                            new_key=response.new_test_set_key,
                            status=response.status,
                            error_message=error_message
                        )

                        batch_result.add_result(copy_result, jira_base_url)
                        processed_items.append(test_set_key)

                        if response.status == CopyOperationStatus.SUCCESS and response.new_test_set_key:
                            successful_items.append(response.new_test_set_key)
                        else:
                            failed_items.append(test_set_key)

                # Update job progress
                processed_count = i + len(batch)
                self.update_job_progress(job_id, processed_count,
                                         processed_items=processed_items,
                                         successful_items=successful_items,
                                         failed_items=failed_items)

                successful_count = len([r for r in batch_responses if not isinstance(r, Exception) and r.status == CopyOperationStatus.SUCCESS])
                failed_count = len(batch_responses) - successful_count

                self.logger.info(f"Batch {i // self.batch_size + 1} completed: {successful_count} successful, {failed_count} failed")

            return batch_result

        except Exception as e:
            self.logger.error(f"Error in _copy_test_sets_in_batches_with_tracking: {str(e)}")
            self.add_job_error(job_id, "BatchProcessingError", str(e))
            batch_result.errors.append({"batch_error": str(e)})
            return batch_result

    async def _copy_test_sets_in_batches(
        self,
        test_set_keys: List[str],
        target_version: dict,
        sprint_mapping: dict,
    ) -> BatchCopyResult:
        """
        Copy test sets in parallel batches.

        Args:
            test_set_keys: List of test set keys to copy
            target_version: Target version object
            sprint_mapping: Sprint mapping object

        Returns:
            BatchCopyResult with copy operation results
        """
        batch_result = BatchCopyResult()
        jira_base_url = self.operation_service.get_jira_server_info().get('baseUrl')
        if not jira_base_url:
            jira_base_url = 'https://strategyagile.atlassian.net'
        try:
            # Process test sets in batches
            for i in range(0, len(test_set_keys), self.batch_size):
                batch = test_set_keys[i:i + self.batch_size]
                self.logger.info(f"Processing batch {i // self.batch_size + 1}: {batch}")

                # Create copy requests for this batch
                copy_requests = []
                for test_set_key in batch:
                    request = JiraCopyRequest(
                        source_test_set_key=test_set_key,
                        target_version=target_version,
                        sprint_mapping=sprint_mapping
                    )
                    copy_requests.append(request)

                # Execute batch copy operations in parallel using operation service directly
                batch_results = await self._execute_batch_copy_direct(copy_requests)

                # Add results to batch result
                for result in batch_results:
                    batch_result.add_result(result, jira_base_url)

                self.logger.info(f"Batch {i // self.batch_size + 1} completed: "
                                 f"{len([r for r in batch_results if r.status == CopyOperationStatus.SUCCESS])} "
                                 f"successful, {len([r for r in batch_results if r.status == CopyOperationStatus.ERROR])} failed")

            return batch_result

        except Exception as e:
            self.logger.error(f"Error in _copy_test_sets_in_batches: {str(e)}")
            batch_result.errors.append({"batch_error": str(e)})
            return batch_result

    async def _execute_batch_copy_direct(self, copy_requests: List[JiraCopyRequest]) -> List[CopyResult]:
        """
        Execute batch copy operations using JiraOperationService directly.

        Args:
            copy_requests: List of copy requests to execute

        Returns:
            List of copy results
        """
        try:
            # Create semaphore to limit concurrent operations
            semaphore = asyncio.Semaphore(self.max_concurrent)

            async def copy_single_test_set(request: JiraCopyRequest):
                """Copy a single test set using the operation service directly."""
                async with semaphore:
                    # Use the operation service's copy method directly
                    return await self.operation_service.copy_data_async(request)

            # Execute all copy operations in parallel - let operation service handle everything
            responses = await asyncio.gather(
                *[copy_single_test_set(request) for request in copy_requests],
                return_exceptions=True
            )

            # Process results and handle exceptions
            processed_results = []
            for i, response in enumerate(responses):
                request = copy_requests[i]

                if isinstance(response, Exception):
                    # Handle exceptions from gather
                    processed_results.append(CopyResult(
                        original_key=request.source_test_set_key,
                        status=CopyOperationStatus.ERROR,
                        error_message=str(response)
                    ))
                else:
                    # Convert JiraCopyResponse to CopyResult
                    error_message = None
                    if response.has_errors():
                        error_message = "; ".join([error.get('message', 'Unknown error') for error in response.errors])

                    processed_results.append(CopyResult(
                        original_key=request.source_test_set_key,
                        new_key=response.new_test_set_key,
                        status=response.status,
                        error_message=error_message
                    ))

            return processed_results

        except Exception as e:
            self.logger.error(f"Error in _execute_batch_copy_direct: {str(e)}")
            # Return error results for all requests
            return [
                CopyResult(
                    original_key=request.source_test_set_key,
                    status=CopyOperationStatus.ERROR,
                    error_message=str(e)
                )
                for request in copy_requests
            ]

    def get_formatted_results_from_batch(self, batch_result: BatchCopyResult) -> List[Dict[str, str]]:
        """
        Get formatted results directly from BatchCopyResult.

        Args:
            batch_result: Batch copy result containing test set keys and links

        Returns:
            List of dictionaries with test set key and link information
        """
        formatted_results = []

        for i, test_set_key in enumerate(batch_result.test_set_keys):
            if i < len(batch_result.test_set_links):
                formatted_results.append({
                    "test_set_key": test_set_key,
                    "link": batch_result.test_set_links[i]
                })

        return formatted_results

    def create_job_record(self, ip_address: str, filter_criteria: Dict[str, Any],
                          sprint_mapping: Dict[str, Any], target_release: Dict[str, Any]) -> Optional[JiraJobStatus]:
        """
        Create a new job record in the database.

        Args:
            ip_address: IP address of the user
            filter_criteria: Filter criteria for the job
            sprint_mapping: Sprint mapping object with id and name
            target_release: Target release object with id and name

        Returns:
            JiraJobStatus instance or None if status updates disabled
        """
        return self.status_service.create_job_record(ip_address, filter_criteria, sprint_mapping, target_release)

    def update_job_status(self, job_id: str, status: str, **kwargs) -> bool:
        """
        Update job status and other fields.

        Args:
            job_id: UUID of the job
            status: New status (queued/running/completed/failed)
            **kwargs: Additional fields to update

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.update_job_status(job_id, status, **kwargs)

    def update_job_progress(self, job_id: str, processed_items_num: int,
                            total_items: List[str] = None, processed_items: List[str] = None,
                            successful_items: List[str] = None, failed_items: List[str] = None) -> bool:
        """
        Update job progress and items.

        Args:
            job_id: UUID of the job
            processed_items_num: Number of items processed
            total_items: List of all test set keys found
            processed_items: List of test set keys that were processed
            successful_items: List of test set keys that were successful
            failed_items: List of test set keys that failed

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.update_job_progress(job_id, processed_items_num, total_items, processed_items, successful_items, failed_items)

    def add_job_error(self, job_id: str, error_type: str, message: str, test_set_key: str = None) -> bool:
        """
        Add an error message to the job.

        Args:
            job_id: UUID of the job
            error_type: Type of error
            message: Error message
            test_set_key: Related test set key (optional)

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.add_job_error(job_id, error_type, message, test_set_key)

    def add_job_warning(self, job_id: str, warning_type: str, message: str, test_set_key: str = None) -> bool:
        """
        Add a warning message to the job.

        Args:
            job_id: UUID of the job
            warning_type: Type of warning
            message: Warning message
            test_set_key: Related test set key (optional)

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.add_job_warning(job_id, warning_type, message, test_set_key)

    def create_test_set_creation_status(self, job_id: str, test_set_key: str) -> Optional[JiraTestSetCreationStatus]:
        """
        Create a new test set creation status record.

        Args:
            job_id: UUID of the job
            test_set_key: Original test set key

        Returns:
            JiraTestSetCreationStatus instance or None if failed/disabled
        """
        return self.status_service.create_test_set_creation_status(job_id, test_set_key)

    def update_test_set_stage_status(self, job_id: str, test_set_key: str, stage: str,
                                     status: str, error_message: str = None) -> bool:
        """
        Update a specific stage status for a test set creation.

        Args:
            job_id: UUID of the job
            test_set_key: Test set key
            stage: Stage name (create_test_set, update_story_points, create_sub_tasks, create_links)
            status: Status (pending, success, failed, skipped)
            error_message: Error message if status is failed

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.update_test_set_stage_status(job_id, test_set_key, stage, status, error_message)

    def update_test_set_new_key(self, job_id: str, test_set_key: str, new_test_set_key: str) -> bool:
        """
        Update the new test set key after creation.

        Args:
            job_id: UUID of the job
            test_set_key: Original test set key
            new_test_set_key: Newly created test set key

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.update_test_set_new_key(job_id, test_set_key, new_test_set_key)

    def add_test_set_error(self, job_id: str, test_set_key: str, error_type: str,
                           message: str, stage: str = '') -> bool:
        """
        Add an error message to a specific test set creation.

        Args:
            job_id: UUID of the job
            test_set_key: Test set key
            error_type: Type of error
            message: Error message
            stage: Stage where error occurred (optional)

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.add_test_set_error(job_id, test_set_key, error_type, message, stage)

    def add_test_set_warning(self, job_id: str, test_set_key: str, warning_type: str,
                             message: str, stage: str = '') -> bool:
        """
        Add a warning message to a specific test set creation.

        Args:
            job_id: UUID of the job
            test_set_key: Test set key
            warning_type: Type of warning
            message: Warning message
            stage: Stage where warning occurred (optional)

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.add_test_set_warning(job_id, test_set_key, warning_type, message, stage)

    def complete_job(self, job_id: str, formatted_results: Dict[str, Any]) -> bool:
        """
        Mark job as completed and store results.

        Args:
            job_id: UUID of the job
            formatted_results: Final formatted results

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.complete_job(job_id, formatted_results)

    async def close(self):
        """Close the service and clean up resources."""
        try:
            if hasattr(self.search_service, 'close'):
                self.search_service.close()
            if hasattr(self.operation_service, 'close'):
                self.operation_service.close()
            self.logger.info("JiraCopyTestSet service closed successfully")
        except Exception as e:
            self.logger.error(f"Error closing JiraCopyTestSet service: {str(e)}")


# Example usage
async def main():
    """Example usage of the JiraCopyTestSet service."""
    # Initialize the service
    copy_service = JiraCopyTestSet(batch_size=10, max_concurrent=5)

    all_sprints = copy_service.operation_service.get_sprints()
    all_versions = copy_service.operation_service.get_versions()
    print("Available sprints:", len(all_sprints))
    print("Available versions:", len(all_versions))

    target_sprint = all_sprints[0]
    target_version = all_versions[9]
    sprint_mapping_input = {
        "None": 127
    }

    criteria = {
        "release": ["25.08"],
        "stage": ["Release Validation"],
        "project": ["BI-Integrations CTC"],
        "sprint": [],
        "keywords": "Acceptance,acceptance,Performance,performance,Certification,certification,Platform,platform,Regression,regression,manual,Manual,E2E,Validation,validation,Compatibility,Certify,certify,Stability,stability,UB,Benchmark,Post GA,GA,compatibility,Security,Smoke,Internationalization,Release Validation,GA Validation,RC Validation,Sanity,sanity,Release validation,ABA,CUVP,CI,Pre-Submission,Post-Submission,Bi-Weekly"
    }

    # try:
    #     print("Starting copy operation...")

    #     # Copy test sets using criteria from TestSets.json
    #     formatted_results, batch_result = await copy_service.copy_test_sets_with_job_tracking(
    #         target_version=target_version,
    #         sprint_mapping=sprint_mapping_input,
    #         criteria=criteria
    #     )

    #     print(f"\nCopy operation completed. Results:")
    #     print(f"Total processed: {batch_result.total_processed}")
    #     print(f"Successful copies: {batch_result.successful_copies}")
    #     print(f"Failed copies: {batch_result.failed_copies}")
    #     print(f"Test set keys: {batch_result.test_set_keys}")
    #     print(f"Test set links: {batch_result.test_set_links}")

    #     print(f"\nFormatted results:")
    #     for result in formatted_results:
    #         print(f"  - {result['test_set_key']}: {result['link']}")

    # except Exception as e:
    #     print(f"Error in main: {str(e)}")
    # finally:
    #     await copy_service.close()


if __name__ == "__main__":
    asyncio.run(main())
