"""
Jira Update Assignee Service
Updates task assignees to match their parent test set assignees for specified release.

Requirements:
1. Filter test sets by release (e.g., "25.10")
2. Find tasks under each test set
3. Check if task assignee differs from test set assignee
4. Update task assignee to match test set assignee

Uses existing services:
- JiraSearchService for finding test sets
- JiraService for getting issue details
- JiraOperationService for update operations
"""

import asyncio
import sys
from pathlib import Path
from typing import List, Optional
from dataclasses import dataclass

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.services.jira_service.jira_search_service import JiraSearchService
from qm_app.services.jira_service.jira_service import JiraService
from qm_app.services.jira_service.jira_operation_service import JiraOperationService
from qm_app.utils.logger import app_logger as logger


@dataclass
class AssigneeUpdateResult:
    """Result of assignee update operation"""
    task_key: str
    test_set_key: str
    previous_assignee: Optional[str]
    new_assignee: Optional[str]
    success: bool
    error_message: Optional[str] = None


@dataclass
class AssigneeUpdateSummary:
    """Summary of all assignee updates"""
    total_test_sets: int = 0
    total_tasks_checked: int = 0
    total_tasks_updated: int = 0
    total_tasks_failed: int = 0
    results: List[AssigneeUpdateResult] = None

    def __post_init__(self):
        if self.results is None:
            self.results = []


class JiraUpdateAssigneeService:
    """
    Service for updating task assignees to match their parent test set assignees.
    Uses existing Jira services to minimize code duplication.
    """

    def __init__(self, batch_size: int = 10, max_concurrent: int = 5):
        """
        Initialize the service with existing Jira services.

        Args:
            batch_size: Number of issues to process in each batch
            max_concurrent: Maximum number of concurrent operations
        """
        self.search_service = JiraSearchService()
        self.jira_service = JiraService()
        self.operation_service = JiraOperationService()
        self.batch_size = batch_size
        self.max_concurrent = max_concurrent
        self.logger = logger

    async def update_assignees_by_release(self, release: str, dry_run: bool = False) -> AssigneeUpdateSummary:
        """
        Main method to update task assignees for a specific release.

        Args:
            release: Release version (e.g., "25.10")
            dry_run: If True, only check differences without updating

        Returns:
            AssigneeUpdateSummary with operation results
        """
        summary = AssigneeUpdateSummary()

        try:
            self.logger.info(f"Starting assignee update for release {release} (dry_run={dry_run})")

            # Step 1: Search for test sets by release
            test_set_keys = await self._search_test_sets_by_release(release)
            summary.total_test_sets = len(test_set_keys)

            if not test_set_keys:
                self.logger.warning(f"No test sets found for release {release}")
                return summary

            self.logger.info(f"Found {len(test_set_keys)} test sets for release {release}")

            # Step 2: Process test sets in batches
            all_results = []
            for i in range(0, len(test_set_keys), self.batch_size):
                batch_keys = test_set_keys[i:i + self.batch_size]
                self.logger.info(f"Processing batch {i // self.batch_size + 1}: {len(batch_keys)} test sets")

                batch_results = await self._process_test_set_batch(batch_keys, dry_run)
                all_results.extend(batch_results)

                # Update summary
                summary.total_tasks_checked += len(batch_results)
                summary.total_tasks_updated += sum(1 for r in batch_results if r.success and not dry_run)
                summary.total_tasks_failed += sum(1 for r in batch_results if not r.success)

            summary.results = all_results

            # Log summary
            if dry_run:
                updates_needed = sum(1 for r in all_results if r.previous_assignee != r.new_assignee)
                self.logger.info(f"Dry run completed: {summary.total_tasks_checked} tasks checked, "
                                 f"{updates_needed} would be updated")
            else:
                self.logger.info(f"Update completed: {summary.total_tasks_updated} tasks updated, "
                                 f"{summary.total_tasks_failed} failed")

            return summary

        except Exception as e:
            self.logger.error(f"Error in update_assignees_by_release: {str(e)}")
            raise

    async def _search_test_sets_by_release(self, release: str) -> List[str]:
        """
        Search for test sets by release using existing search service.

        Args:
            release: Release version to search for

        Returns:
            List of test set keys
        """
        try:
            # Use JiraSearchService to find test sets (max 5000 per Jira API limit)
            # Add custom JQL to filter test sets with keys starting with "B" but not "BCIN"
            custom_jql = f'issuetype = "Test Set" AND Release = "{release}" AND key ~ "B*" AND key !~ "BCIN*"'

            search_result = await self.search_service.search_issues_async(
                custom_jql=custom_jql,
                fields=['key']  # Only fetch key field for efficiency
            )
            test_set_keys = search_result.issue_keys

            self.logger.info(f"Search found {len(test_set_keys)} test sets starting with 'B' for release {release}")
            return test_set_keys

        except Exception as e:
            self.logger.error(f"Error searching test sets for release {release}: {str(e)}")
            raise

    async def _process_test_set_batch(self, test_set_keys: List[str], dry_run: bool) -> List[AssigneeUpdateResult]:
        """
        Process a batch of test sets concurrently.

        Args:
            test_set_keys: List of test set keys to process
            dry_run: If True, only check differences without updating

        Returns:
            List of update results
        """
        semaphore = asyncio.Semaphore(self.max_concurrent)

        async def process_single_test_set(test_set_key: str) -> List[AssigneeUpdateResult]:
            async with semaphore:
                return await self._process_single_test_set(test_set_key, dry_run)

        # Process all test sets in the batch concurrently
        batch_tasks = [process_single_test_set(key) for key in test_set_keys]
        batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

        # Flatten results and handle exceptions
        all_results = []
        for i, result in enumerate(batch_results):
            if isinstance(result, Exception):
                self.logger.error(f"Error processing test set {test_set_keys[i]}: {str(result)}")
                # Create error result
                error_result = AssigneeUpdateResult(
                    task_key="",
                    test_set_key=test_set_keys[i],
                    previous_assignee=None,
                    new_assignee=None,
                    success=False,
                    error_message=str(result)
                )
                all_results.append(error_result)
            else:
                all_results.extend(result)

        return all_results

    async def _process_single_test_set(self, test_set_key: str, dry_run: bool) -> List[AssigneeUpdateResult]:
        """
        Process a single test set and its tasks.

        Args:
            test_set_key: Test set key to process
            dry_run: If True, only check differences without updating

        Returns:
            List of update results for all tasks in this test set
        """
        results = []

        try:
            # Get test set details using existing service
            test_set_fields = await self.jira_service.get_jira_test_set_fields_async(test_set_key)
            if not test_set_fields:
                self.logger.warning(f"Could not get test set fields for {test_set_key}")
                return results

            test_set_assignee = test_set_fields.assignee
            if not test_set_assignee or not test_set_assignee.get('accountId'):
                self.logger.debug(f"Test set {test_set_key} has no assignee, skipping")
                return results

            # Find tasks under this test set
            task_keys = await self._find_tasks_for_test_set(test_set_key)
            if not task_keys:
                self.logger.debug(f"No tasks found for test set {test_set_key}")
                return results

            self.logger.info(f"Processing {len(task_keys)} tasks for test set {test_set_key}")

            # Process each task
            for task_key in task_keys:
                result = await self._process_single_task(test_set_key, task_key, test_set_assignee, dry_run)
                results.append(result)

            return results

        except Exception as e:
            self.logger.error(f"Error processing test set {test_set_key}: {str(e)}")
            error_result = AssigneeUpdateResult(
                task_key="",
                test_set_key=test_set_key,
                previous_assignee=None,
                new_assignee=None,
                success=False,
                error_message=str(e)
            )
            return [error_result]

    async def _find_tasks_for_test_set(self, test_set_key: str) -> List[str]:
        """
        Find all tasks linked to a test set using JQL search.

        Args:
            test_set_key: Test set key to find tasks for

        Returns:
            List of task keys
        """
        try:
            # Use custom JQL to find linked tasks
            # In Jira, tasks are typically linked to test sets via "groups" link or parent-child relationship
            custom_jql = f'issueFunction in linkedIssuesOf("key = {test_set_key}") AND issuetype = Task'

            search_result = await self.search_service.search_issues_async(
                custom_jql=custom_jql,
                fields=['key']  # Only fetch key field for efficiency
            )
            task_keys = search_result.issue_keys

            # Also check for subtasks (parent-child relationship)
            if not task_keys:
                subtask_jql = f'parent = {test_set_key} AND issuetype = Task'
                search_result = await self.search_service.search_issues_async(
                    custom_jql=subtask_jql,
                    fields=['key']  # Only fetch key field for efficiency
                )
                task_keys = search_result.issue_keys

            return task_keys

        except Exception as e:
            self.logger.error(f"Error finding tasks for test set {test_set_key}: {str(e)}")
            return []

    async def _process_single_task(self, test_set_key: str, task_key: str,
                                   test_set_assignee: dict, dry_run: bool) -> AssigneeUpdateResult:
        """
        Process a single task and update its assignee if needed.

        Args:
            test_set_key: Parent test set key
            task_key: Task key to process
            test_set_assignee: Test set assignee information
            dry_run: If True, only check differences without updating

        Returns:
            AssigneeUpdateResult with operation result
        """
        try:
            # Get task details
            task_fields = await self.jira_service.get_jira_task_fields_async(task_key)
            if not task_fields:
                return AssigneeUpdateResult(
                    task_key=task_key,
                    test_set_key=test_set_key,
                    previous_assignee=None,
                    new_assignee=None,
                    success=False,
                    error_message="Could not get task fields"
                )

            current_assignee = task_fields.assignee
            test_set_assignee_id = test_set_assignee.get('accountId')
            current_assignee_id = current_assignee.get('accountId') if current_assignee else None

            # Check if update is needed
            if current_assignee_id == test_set_assignee_id or '5c6689ca27daf22edc5dc5be' not in current_assignee_id:
                self.logger.debug(f"Task {task_key} already has correct assignee")
                return AssigneeUpdateResult(
                    task_key=task_key,
                    test_set_key=test_set_key,
                    previous_assignee=current_assignee_id,
                    new_assignee=test_set_assignee_id,
                    success=True,  # No update needed is also success
                )

            # Update needed
            if dry_run:
                self.logger.info(f"[DRY RUN] Would update {task_key} assignee: {current_assignee_id} -> {test_set_assignee_id}")
                return AssigneeUpdateResult(
                    task_key=task_key,
                    test_set_key=test_set_key,
                    previous_assignee=current_assignee_id,
                    new_assignee=test_set_assignee_id,
                    success=True,
                )

            # Perform the actual update
            success = await self._update_task_assignee(task_key, test_set_assignee)

            if success:
                self.logger.info(f"Updated {task_key} assignee: {current_assignee_id} -> {test_set_assignee_id}")
            else:
                self.logger.warning(f"Failed to update {task_key} assignee")

            return AssigneeUpdateResult(
                task_key=task_key,
                test_set_key=test_set_key,
                previous_assignee=current_assignee_id,
                new_assignee=test_set_assignee_id,
                success=success,
            )

        except Exception as e:
            self.logger.error(f"Error processing task {task_key}: {str(e)}")
            return AssigneeUpdateResult(
                task_key=task_key,
                test_set_key=test_set_key,
                previous_assignee=None,
                new_assignee=None,
                success=False,
                error_message=str(e)
            )

    async def _update_task_assignee(self, task_key: str, assignee: dict) -> bool:
        """
        Update task assignee using Jira API.

        Args:
            task_key: Task key to update
            assignee: Assignee information with accountId

        Returns:
            True if update successful, False otherwise
        """
        try:
            # Use the existing Jira client from operation service
            jira_client = self.operation_service.get_jira_service()

            # Get the issue and update its assignee
            issue = jira_client.issue(task_key)
            issue.update(fields={'assignee': assignee})

            return True

        except Exception as e:
            self.logger.error(f"Failed to update assignee for {task_key}: {str(e)}")
            return False

    def print_summary(self, summary: AssigneeUpdateSummary, show_details: bool = False):
        """
        Print a formatted summary of the update operation.

        Args:
            summary: Summary object with operation results
            show_details: Whether to show detailed results for each task
        """
        print(f"\n{'=' * 60}")
        print("JIRA ASSIGNEE UPDATE SUMMARY")
        print(f"{'=' * 60}")
        print(f"Total Test Sets: {summary.total_test_sets}")
        print(f"Total Tasks Checked: {summary.total_tasks_checked}")
        print(f"Total Tasks Updated: {summary.total_tasks_updated}")
        print(f"Total Tasks Failed: {summary.total_tasks_failed}")

        if show_details and summary.results:
            print(f"\n{'=' * 60}")
            print("DETAILED RESULTS")
            print(f"{'=' * 60}")

            for result in summary.results:
                status = "✅ SUCCESS" if result.success else "❌ FAILED"
                print(f"\n{status} - Task: {result.task_key}")
                print(f"  Test Set: {result.test_set_key}")
                print(f"  Previous Assignee: {result.previous_assignee}")
                print(f"  New Assignee: {result.new_assignee}")
                if result.error_message:
                    print(f"  Error: {result.error_message}")

    async def close(self):
        """Close the service and clean up resources."""
        try:
            if hasattr(self.search_service, 'close') and callable(self.search_service.close):
                if asyncio.iscoroutinefunction(self.search_service.close):
                    await self.search_service.close()
                else:
                    self.search_service.close()
            if hasattr(self.jira_service, 'close') and callable(self.jira_service.close):
                if asyncio.iscoroutinefunction(self.jira_service.close):
                    await self.jira_service.close()
                else:
                    self.jira_service.close()
            if hasattr(self.operation_service, 'close') and callable(self.operation_service.close):
                if asyncio.iscoroutinefunction(self.operation_service.close):
                    await self.operation_service.close()
                else:
                    self.operation_service.close()
        except Exception as e:
            self.logger.error(f"Error closing services: {str(e)}")


async def main():
    """Example usage of the JiraUpdateAssigneeService."""
    service = JiraUpdateAssigneeService(batch_size=5, max_concurrent=3)

    try:
        # # Example 1: Dry run to see what would be updated
        # print("Running dry run for release 25.10...")
        # dry_run_summary = await service.update_assignees_by_release("25.10", dry_run=True)
        # service.print_summary(dry_run_summary, show_details=True)

        # Example 2: Uncomment to perform actual updates
        print("\nPerforming actual updates...")
        actual_summary = await service.update_assignees_by_release("25.10", dry_run=False)
        service.print_summary(actual_summary, show_details=True)

    except Exception as e:
        print(f"Error in main: {str(e)}")
    finally:
        await service.close()


if __name__ == "__main__":
    asyncio.run(main())
