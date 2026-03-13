"""
Jira Link Defects Service.
Links all defects under a feature key to a story key with "relates to" relationship.
"""

import asyncio
import copy
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.services.jira_service.jira_search_service import JiraSearchService
from qm_app.services.jira_service.jira_operation_service import JiraOperationService
from qm_app.models.jira_models import JiraJobStatus, JiraTestSetCreationStatus
from qm_app.utils.logger import app_logger as logger
from qm_app.services.jira_service.jira_status_update_service import get_status_update_service


class JiraLinkDefects:
    """
    Service for linking all defects under a feature key to a story key with "relates to" relationship.
    Searches for defects and creates links in parallel batches with job tracking.
    """

    def __init__(self, batch_size: int = 10, max_concurrent: int = 5):
        """
        Initialize the Jira Link Defects service.

        Args:
            batch_size: Number of defects to process in each batch
            max_concurrent: Maximum number of concurrent link operations
        """
        self.search_service = JiraSearchService()
        self.operation_service = JiraOperationService()
        self.status_service = get_status_update_service()
        self.batch_size = batch_size
        self.max_concurrent = max_concurrent
        self.logger = logger

    async def link_defects_with_job_tracking(
        self,
        job_id: str,
        story_key: str,
        feature_key: str,
    ) -> tuple[List[Dict[str, str]], Dict[str, Any]]:
        """
        Link all defects under a feature key to a story key with database job tracking.

        Args:
            job_id: UUID of the job to track
            story_key: The story key to link defects to
            feature_key: The feature key to search defects under

        Returns:
            Tuple of (formatted_results, operation_result)
        """
        try:
            # Update job status to running
            self.update_job_status(job_id, 'running')

            if not story_key or not feature_key:
                error_msg = "Story key and feature key are required"
                self.add_job_error(job_id, "ValidationError", error_msg)
                self.update_job_status(job_id, 'failed')
                return [], {}

            self.logger.info(f"Starting defect linking operation with job tracking: {job_id}")
            self.logger.info(f"Story key: {story_key}, Feature key: {feature_key}")

            # Step 1: Search for defects under the feature key
            self.logger.info("Step 1: Searching for defects under feature key")
            defect_keys = await self._search_defects_under_feature(feature_key)

            if not defect_keys:
                warning_msg = f"No defects found under feature {feature_key}"
                self.add_job_warning(job_id, "NoResults", warning_msg)
                self.update_job_status(job_id, 'completed')
                return [], {}

            # Update job with total items
            self.update_job_progress(job_id, 0, total_items=defect_keys)
            self.update_job_status(job_id, 'running', total_items_num=len(defect_keys), total_items=defect_keys)

            to_be_linked_defect_keys = copy.deepcopy(defect_keys)
            self.logger.info(f"Found {len(defect_keys)} defects to link: {defect_keys}")

            # Step 2: Search for defects already linked to the story key
            self.logger.info("Step 2: Searching for defects already linked to story key")
            linked_defect_keys = await self._search_linked_defects(story_key)

            if len(linked_defect_keys) > 0:
                # filter out existing linked defects
                self.logger.info(f"Found {len(linked_defect_keys)} defects already linked to story {story_key}: {linked_defect_keys}")
                to_be_linked_defect_keys = [key for key in to_be_linked_defect_keys if key not in linked_defect_keys]
                self.logger.info(f"After filter existing linked defects, Found {len(to_be_linked_defect_keys)} defects to link: {to_be_linked_defect_keys}")

                # Update job with filtered items
                self.update_job_status(job_id, 'running',
                                       total_items_num=len(to_be_linked_defect_keys),
                                       total_items=to_be_linked_defect_keys)

                # Check if all defects are already linked
                if not to_be_linked_defect_keys:
                    info_msg = f"All defects are already linked to story {story_key}"
                    self.logger.info(info_msg)
                    self.add_job_warning(job_id, "AllAlreadyLinked", info_msg)

                    final_results = {
                        'summary': 'All defects already linked',
                        'story_key': story_key,
                        'feature_key': feature_key,
                        'total_processed': 0,
                        'successful_links': 0,
                        'failed_links': 0,
                        'defect_keys': defect_keys,
                        'already_linked': linked_defect_keys,
                        'link_details': []
                    }
                    self.complete_job(job_id, final_results)
                    return [], {}

            # Step 3: Link defects in parallel batches with progress tracking
            self.logger.info(f"Step 3: Linking {len(to_be_linked_defect_keys)} defects to story {story_key}")
            link_results = await self._link_defects_in_batches_with_tracking(
                job_id, story_key, to_be_linked_defect_keys
            )

            # Step 4: Format results
            self.logger.info("Step 4: Formatting results")
            formatted_results = self._format_link_results(link_results, story_key)

            # Complete the job
            final_results = {
                'summary': 'Link operation completed successfully',
                'story_key': story_key,
                'feature_key': feature_key,
                'total_defects_found': len(defect_keys),
                'already_linked': len(linked_defect_keys),
                'already_linked_defects': linked_defect_keys,
                'total_processed': link_results.get('total_processed', 0),
                'successful_links': link_results.get('successful_links', 0),
                'failed_links': link_results.get('failed_links', 0),
                'defect_keys': defect_keys,
                'to_be_linked_defect_keys': to_be_linked_defect_keys,
                'link_details': formatted_results
            }

            self.complete_job(job_id, final_results)

            self.logger.info(f"Link operation completed. Successfully linked {link_results.get('successful_links', 0)} defects")
            return formatted_results, link_results

        except Exception as e:
            error_msg = f"Error in link_defects_with_job_tracking: {str(e)}"
            self.logger.error(error_msg)
            self.add_job_error(job_id, "UnexpectedError", error_msg)
            self.update_job_status(job_id, 'failed')
            return [], {}

    async def link_defects_async(
        self,
        story_key: str,
        feature_key: str,
    ) -> tuple[List[Dict[str, str]], Dict[str, Any]]:
        """
        Link all defects under a feature key to a story key with "relates to" relationship.

        Args:
            story_key: The story key to link defects to
            feature_key: The feature key to search defects under

        Returns:
            Tuple of (formatted_results, operation_result) where:
            - formatted_results: List of dictionaries containing link information
            - operation_result: Detailed operation results with statistics
        """
        try:
            if not story_key or not feature_key:
                self.logger.error("Story key and feature key are required")
                return [], {}

            self.logger.info("Starting defect linking operation")
            self.logger.info(f"Story key: {story_key}, Feature key: {feature_key}")

            # Step 1: Search for defects under the feature key
            self.logger.info("Step 1: Searching for defects under feature key")
            defect_keys = await self._search_defects_under_feature(feature_key)

            if not defect_keys:
                self.logger.warning(f"No defects found under feature {feature_key}")
                return [], {}

            to_be_linked_defect_keys = copy.deepcopy(defect_keys)
            self.logger.info(f"Found {len(defect_keys)} defects to link: {defect_keys}")

            # Step 2: Search for defects under the story key
            linked_defect_keys = await self._search_linked_defects(story_key)

            if len(linked_defect_keys) > 0:
                # filter out existing linked defects
                self.logger.info(f"Found {len(linked_defect_keys)} defects already linked to story {story_key}: {linked_defect_keys}")
                to_be_linked_defect_keys = [key for key in to_be_linked_defect_keys if key not in linked_defect_keys]
                self.logger.info(f"After filter existing linked defects, Found {len(to_be_linked_defect_keys)} defects to link: {to_be_linked_defect_keys}")

            # Step 3: Link defects in parallel batches
            self.logger.info(f"Step 3: Linking {len(to_be_linked_defect_keys)} defects to story {story_key}")
            link_results = await self._link_defects_in_batches(story_key, defect_keys)

            # Step 4: Format results
            self.logger.info("Step 3: Formatting results")
            formatted_results = self._format_link_results(link_results, story_key)

            self.logger.info(f"Link operation completed. Successfully linked {link_results.get('successful_links', 0)} defects")
            return formatted_results, link_results

        except Exception as e:
            self.logger.error(f"Error in link_defects_async: {str(e)}")
            return [], {}

    async def _search_linked_defects(self, story_key: str) -> List[str]:
        """
        Search for all defects linked to a story key with "relates to" relationship.

        Args:
            story_key: The story key to find linked defects for

        Returns:
            List of defect keys that are linked to the story via "relates to" relationship
        """
        try:
            # Build JQL query to find defects with "relates to" link to the story
            # The linkedIssues() function finds issues linked via a specific link type
            custom_jql = f'issue in linkedIssues("{story_key}")'

            self.logger.info(f"Searching for defects linked to story {story_key} with JQL: issuetype = Defect AND {custom_jql}")

            search_result = await self.search_service.search_issues_async(
                issue_types=['Defect'],
                custom_jql=custom_jql,
                fields=['key']
            )

            # Extract issue keys from the search result
            if hasattr(search_result, 'issue_keys'):
                return search_result.issue_keys
            else:
                return search_result if isinstance(search_result, list) else []

        except Exception as e:
            self.logger.error(f"Error searching for linked defects to story {story_key}: {str(e)}")
            return []

    async def _search_defects_under_feature(self, feature_key: str) -> List[str]:
        """
        Search for all defects (Bug issue type) under a specific feature key.

        Args:
            feature_key: The feature key to search defects under

        Returns:
            List of defect keys
        """
        try:
            # Build custom JQL query to find bugs under the feature
            # This assumes defects are linked to the feature with some relationship
            # Adjust the JQL based on your Jira structure
            custom_jql = f'"Epic Link" = "{feature_key}" OR parent = "{feature_key}" OR "Feature" ~ "{feature_key}"'

            self.logger.info(f"Searching for defects with JQL: issuetype = Bug AND ({custom_jql})")

            # Use the search service to find defect keys
            search_result = await self.search_service.search_issues_async(
                issue_types=['Defect'],
                custom_jql=custom_jql,
                fields=['key']  # Only fetch key field for efficiency
            )

            return search_result.issue_keys

        except Exception as e:
            self.logger.error(f"Error searching for defects under feature {feature_key}: {str(e)}")
            return []

    async def _link_defects_in_batches_with_tracking(
        self,
        job_id: str,
        story_key: str,
        defect_keys: List[str]
    ) -> Dict[str, Any]:
        """
        Link defects to story in parallel batches with job progress tracking.

        Args:
            job_id: UUID of the job to track
            story_key: The story key to link defects to
            defect_keys: List of defect keys to link

        Returns:
            Dictionary with link operation results
        """
        link_results = {
            'total_processed': 0,
            'successful_links': 0,
            'failed_links': 0,
            'link_details': [],
            'errors': []
        }

        processed_items = []
        successful_items = []
        failed_items = []

        try:
            # Create defect link status records for all defects (reusing test set creation status)
            for defect_key in defect_keys:
                self.create_test_set_creation_status(job_id, defect_key)
                # For link defects operations, set irrelevant stages to 'skipped'
                # since we only care about the create_links stage
                self.update_test_set_stage_status(job_id, defect_key, "create_test_set", "skipped")
                self.update_test_set_stage_status(job_id, defect_key, "update_story_points", "skipped")
                self.update_test_set_stage_status(job_id, defect_key, "create_sub_tasks", "skipped")

            # Process defects in batches
            for i in range(0, len(defect_keys), self.batch_size):
                batch = defect_keys[i:i + self.batch_size]
                self.logger.info(f"Processing batch {i // self.batch_size + 1}: {batch}")

                # Create semaphore to limit concurrent operations
                semaphore = asyncio.Semaphore(self.max_concurrent)

                async def link_single_defect(defect_key: str):
                    """Link a single defect to the story."""
                    async with semaphore:
                        try:
                            # Create the "relates to" link
                            await self._create_relates_to_link_async(story_key, defect_key, job_id)
                            return {'status': 'success', 'defect_key': defect_key, 'error': None}
                        except Exception as e:
                            return {'status': 'error', 'defect_key': defect_key, 'error': str(e)}

                # Execute batch link operations in parallel
                batch_responses = await asyncio.gather(
                    *[link_single_defect(defect_key) for defect_key in batch],
                    return_exceptions=True
                )

                # Process results and handle exceptions
                for j, response in enumerate(batch_responses):
                    defect_key = batch[j]

                    if isinstance(response, Exception):
                        # Handle exceptions from gather
                        link_results['failed_links'] += 1
                        link_results['link_details'].append({
                            'defect_key': defect_key,
                            'status': 'error',
                            'error': str(response)
                        })
                        processed_items.append(defect_key)
                        failed_items.append(defect_key)
                        self.update_test_set_stage_status(job_id, defect_key, "create_links", "failed", str(response))
                    else:
                        # Process successful response
                        link_results['link_details'].append(response)
                        processed_items.append(defect_key)

                        if response['status'] == 'success':
                            link_results['successful_links'] += 1
                            successful_items.append(defect_key)
                            self.update_test_set_stage_status(job_id, defect_key, "create_links", "success")
                        else:
                            link_results['failed_links'] += 1
                            failed_items.append(defect_key)
                            self.update_test_set_stage_status(job_id, defect_key, "create_links", "failed", response.get('error'))

                    link_results['total_processed'] += 1

                # Update job progress
                processed_count = i + len(batch)
                self.update_job_progress(job_id, processed_count,
                                         processed_items=processed_items,
                                         successful_items=successful_items,
                                         failed_items=failed_items)

                successful_count = len([r for r in batch_responses if not isinstance(r, Exception) and r.get('status') == 'success'])
                failed_count = len(batch_responses) - successful_count

                self.logger.info(f"Batch {i // self.batch_size + 1} completed: {successful_count} successful, {failed_count} failed")

            return link_results

        except Exception as e:
            self.logger.error(f"Error in _link_defects_in_batches_with_tracking: {str(e)}")
            self.add_job_error(job_id, "BatchProcessingError", str(e))
            link_results['errors'].append({"batch_error": str(e)})
            return link_results

    async def _link_defects_in_batches(
        self,
        story_key: str,
        defect_keys: List[str]
    ) -> Dict[str, Any]:
        """
        Link defects to story in parallel batches.

        Args:
            story_key: The story key to link defects to
            defect_keys: List of defect keys to link

        Returns:
            Dictionary with link operation results
        """
        link_results = {
            'total_processed': 0,
            'successful_links': 0,
            'failed_links': 0,
            'link_details': [],
            'errors': []
        }

        try:
            # Process defects in batches
            for i in range(0, len(defect_keys), self.batch_size):
                batch = defect_keys[i:i + self.batch_size]
                self.logger.info(f"Processing batch {i // self.batch_size + 1}: {batch}")

                # Create semaphore to limit concurrent operations
                semaphore = asyncio.Semaphore(self.max_concurrent)

                async def link_single_defect(defect_key: str):
                    """Link a single defect to the story."""
                    async with semaphore:
                        try:
                            # Create the "relates to" link
                            await self._create_relates_to_link_async(story_key, defect_key)
                            return {'status': 'success', 'defect_key': defect_key, 'error': None}
                        except Exception as e:
                            return {'status': 'error', 'defect_key': defect_key, 'error': str(e)}

                # Execute batch link operations in parallel
                batch_responses = await asyncio.gather(
                    *[link_single_defect(defect_key) for defect_key in batch],
                    return_exceptions=True
                )

                # Process results and handle exceptions
                for j, response in enumerate(batch_responses):
                    defect_key = batch[j]

                    if isinstance(response, Exception):
                        # Handle exceptions from gather
                        link_results['failed_links'] += 1
                        link_results['link_details'].append({
                            'defect_key': defect_key,
                            'status': 'error',
                            'error': str(response)
                        })
                    else:
                        # Process successful response
                        link_results['link_details'].append(response)

                        if response['status'] == 'success':
                            link_results['successful_links'] += 1
                        else:
                            link_results['failed_links'] += 1

                    link_results['total_processed'] += 1

                successful_count = len([r for r in batch_responses if not isinstance(r, Exception) and r.get('status') == 'success'])
                failed_count = len(batch_responses) - successful_count

                self.logger.info(f"Batch {i // self.batch_size + 1} completed: {successful_count} successful, {failed_count} failed")

            return link_results

        except Exception as e:
            self.logger.error(f"Error in _link_defects_in_batches: {str(e)}")
            link_results['errors'].append({"batch_error": str(e)})
            return link_results

    async def _create_relates_to_link_async(self, story_key: str, defect_key: str, job_id: str = None) -> None:
        """
        Create a "relates to" link between story and defect asynchronously.

        Args:
            story_key: The story key
            defect_key: The defect key to link to the story
            job_id: Optional job ID for error tracking
        """
        try:
            def create_link_operation():
                """Sync operation to create issue link."""
                return self.operation_service.jira_service.create_issue_link(
                    type='Relates',
                    inwardIssue=story_key,
                    outwardIssue=defect_key
                )

            # Use the consolidated retry utility from utils/retry
            from qm_app.utils.retry import retry_async_call
            await retry_async_call(
                create_link_operation,
                max_attempts=3,
                min_wait=1.0,
                max_wait=5.0
            )

            self.logger.info(f"Successfully created 'relates to' link: {story_key} -> {defect_key}")

        except Exception as e:
            error_msg = f"Failed to create 'relates to' link {story_key} -> {defect_key}: {str(e)}"
            self.logger.error(error_msg)
            if job_id:
                self.add_test_set_error(job_id, defect_key, "LinkCreationError", error_msg, "create_links")
            raise

    def _format_link_results(self, link_results: Dict[str, Any], story_key: str) -> List[Dict[str, str]]:
        """
        Format link results for display.

        Args:
            link_results: Raw link results
            story_key: The story key that was linked

        Returns:
            List of formatted result dictionaries
        """
        formatted_results = []

        for detail in link_results.get('link_details', []):
            defect_key = detail.get('defect_key', 'Unknown')
            status = detail.get('status', 'unknown')
            error = detail.get('error')

            result = {
                "story_key": story_key,
                "defect_key": defect_key,
                "link_type": "relates to",
                "status": status
            }

            if error:
                result["error"] = error

            formatted_results.append(result)

        return formatted_results

    def create_job_record(self, ip_address: str, story_key: str, feature_key: str) -> Optional[JiraJobStatus]:
        """
        Create a new job record in the database.

        Args:
            ip_address: IP address of the user
            story_key: Story key for the job
            feature_key: Feature key for the job

        Returns:
            JiraJobStatus instance or None if status updates disabled
        """
        filter_criteria = {
            "story_key": story_key,
            "feature_key": feature_key,
            "operation": "link_defects"
        }
        # Use empty dicts for sprint_mapping and target_release as they're not applicable
        return self.status_service.create_job_record(ip_address, filter_criteria, {}, {})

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
            total_items: List of all defect keys found
            processed_items: List of defect keys that were processed
            successful_items: List of defect keys that were successful
            failed_items: List of defect keys that failed

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.update_job_progress(job_id, processed_items_num, total_items, processed_items, successful_items, failed_items)

    def add_job_error(self, job_id: str, error_type: str, message: str, defect_key: str = None) -> bool:
        """
        Add an error message to the job.

        Args:
            job_id: UUID of the job
            error_type: Type of error
            message: Error message
            defect_key: Related defect key (optional)

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.add_job_error(job_id, error_type, message, defect_key)

    def add_job_warning(self, job_id: str, warning_type: str, message: str, defect_key: str = None) -> bool:
        """
        Add a warning message to the job.

        Args:
            job_id: UUID of the job
            warning_type: Type of warning
            message: Warning message
            defect_key: Related defect key (optional)

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.add_job_warning(job_id, warning_type, message, defect_key)

    def create_test_set_creation_status(self, job_id: str, defect_key: str) -> Optional[JiraTestSetCreationStatus]:
        """
        Create a new defect link status record (reusing test set creation status).

        Args:
            job_id: UUID of the job
            defect_key: Defect key

        Returns:
            JiraTestSetCreationStatus instance or None if failed/disabled
        """
        return self.status_service.create_test_set_creation_status(job_id, defect_key)

    def update_test_set_stage_status(self, job_id: str, defect_key: str, stage: str,
                                     status: str, error_message: str = None) -> bool:
        """
        Update a specific stage status for a defect link creation (reusing test set stage status).

        Args:
            job_id: UUID of the job
            defect_key: Defect key
            stage: Stage name (create_links is the main stage for linking)
            status: Status (pending, success, failed, skipped)
            error_message: Error message if status is failed

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.update_test_set_stage_status(job_id, defect_key, stage, status, error_message)

    def add_test_set_error(self, job_id: str, defect_key: str, error_type: str,
                           message: str, stage: str = None) -> bool:
        """
        Add an error message to a specific defect link creation (reusing test set error).

        Args:
            job_id: UUID of the job
            defect_key: Defect key
            error_type: Type of error
            message: Error message
            stage: Stage where error occurred (optional)

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.add_test_set_error(job_id, defect_key, error_type, message, stage)

    def add_test_set_warning(self, job_id: str, defect_key: str, warning_type: str,
                             message: str, stage: str = None) -> bool:
        """
        Add a warning message to a specific defect link creation (reusing test set warning).

        Args:
            job_id: UUID of the job
            defect_key: Defect key
            warning_type: Type of warning
            message: Warning message
            stage: Stage where warning occurred (optional)

        Returns:
            True if successful, False otherwise
        """
        return self.status_service.add_test_set_warning(job_id, defect_key, warning_type, message, stage)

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
            self.logger.info("JiraLinkDefects service closed successfully")
        except Exception as e:
            self.logger.error(f"Error closing JiraLinkDefects service: {str(e)}")


# Example usage
async def main():
    """Example usage of the JiraLinkDefects service."""
    # Initialize the service
    link_service = JiraLinkDefects(batch_size=10, max_concurrent=5)

    story_key = "BCIN-5809"  # Replace with actual story key
    feature_key = "BCIN-156"  # Replace with actual feature key

    try:
        print("Starting defect linking operation...")

        # Link defects using the async method
        formatted_results, operation_result = await link_service.link_defects_async(
            story_key=story_key,
            feature_key=feature_key
        )

        print("\nLink operation completed. Results:")
        print(f"Total processed: {operation_result.get('total_processed', 0)}")
        print(f"Successful links: {operation_result.get('successful_links', 0)}")
        print(f"Failed links: {operation_result.get('failed_links', 0)}")

        print("\nFormatted results:")
        for result in formatted_results:
            status_text = result['status']
            if result.get('error'):
                status_text += f" (Error: {result['error']})"
            print(f"  - {result['defect_key']} -> {result['story_key']}: {status_text}")

    except Exception as e:
        print(f"Error in main: {str(e)}")
    finally:
        await link_service.close()


if __name__ == "__main__":
    asyncio.run(main())
