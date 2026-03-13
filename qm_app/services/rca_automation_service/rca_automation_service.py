"""
RCA Automation Service

Generates Root Cause Analysis content for Jira issues using LLM.
Integrates with Jira, GitHub, and LLM services.
Inherits from RCABaseService for helper methods.
"""

from typing import List, Dict, Optional, Tuple, Any
import asyncio
from datetime import datetime
from pathlib import Path
import sys

# add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))


from qm_app.services.jira_service.jira_service import JiraService
from qm_app.services.jira_service.models.jira_search_model import JiraFetchOptions
from qm_app.services.jira_service.jira_update_service import JiraUpdateService
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.rca_automation_service.rca_base_service import RCABaseService
from qm_app.services.rca_automation_service.models.rca_models import (
    RCAGenerationResult,
    RCABatchResult,
    JiraIssueSummary
)


class RCAAutomationService(RCABaseService):
    """
    Service for automating Root Cause Analysis generation.
    Inherits helper methods from RCABaseService.

    Features:
    - Generate RCA for single or multiple Jira issues
    - Batch processing with progress tracking
    - Update Jira issues with generated RCA content
    """

    LATEST_STATUS_FIELD_ID = "customfield_10050"

    def __init__(self):
        """Initialize service dependencies."""
        # Initialize base class (github_service, llm_service, prompt_service, logger)
        super().__init__()

        # Initialize Jira-specific services
        self.jira_service = JiraService()
        self.jira_update_service = JiraUpdateService()

    # ========================================================================
    # Public Methods - Main Entry Points
    # ========================================================================

    async def generate_rca_for_issue_async(
        self,
        issue_key: str
    ) -> RCAGenerationResult:
        """
        Generate RCA content for a single Jira issue.

        Args:
            issue_key: Jira issue key (e.g., 'BCVE-5106')

        Returns:
            RCAGenerationResult with generated content and metadata
        """
        try:
            self.logger.info(f"Generating RCA for issue: {issue_key}")
            start_time = datetime.now()

            options = JiraFetchOptions().with_comments()

            # Step 1: Fetch Jira issue data
            jira_issue = await self.jira_service.get_issue_data_async(
                issue_key,
                options=options
            )

            if not jira_issue:
                return RCAGenerationResult(
                    issue_key=issue_key,
                    success=False,
                    error_message=f"Issue {issue_key} not found"
                )

            # Step 2: Extract GitHub PR URLs from comments using GitHubPRService
            pr_urls = GitHubPRService.extract_github_prs_from_comments(
                jira_issue.comments
            )

            # Step 3 & 4: Summarize GitHub PRs and Jira issue content in parallel
            pr_summaries = []
            if pr_urls:
                try:
                    # Run both summarization tasks in parallel with exception handling
                    results = await asyncio.gather(
                        self._summarize_github_prs_async(pr_urls),
                        self._summarize_jira_issue_async(
                            description=jira_issue.description,
                            comments=jira_issue.comments,
                            summary=jira_issue.summary
                        ),
                        return_exceptions=True
                    )

                    # Handle results and exceptions
                    pr_summaries = results[0] if not isinstance(results[0], Exception) else []
                    if isinstance(results[0], Exception):
                        self.logger.error(
                            f"Failed to summarize GitHub PRs: {str(results[0])}"
                        )

                    issue_summary = results[1] if not isinstance(results[1], Exception) else JiraIssueSummary(
                        summary=jira_issue.summary,
                        success=False,
                        error_message=str(results[1])
                    )
                    if isinstance(results[1], Exception):
                        self.logger.error(
                            f"Failed to summarize Jira issue: {str(results[1])}"
                        )

                except Exception as e:
                    self.logger.error(
                        f"Unexpected error during parallel summarization: {str(e)}",
                        exc_info=True
                    )
                    # Fallback to empty PR summaries and error issue summary
                    pr_summaries = []
                    issue_summary = JiraIssueSummary(
                        summary=jira_issue.summary,
                        success=False,
                        error_message=str(e)
                    )
            else:

                issue_summary = await self._summarize_jira_issue_async(
                    description=jira_issue.description,
                    comments=jira_issue.comments,
                    summary=jira_issue.summary
                )

            # Step 5: Generate RCA content
            rca_content = await self._generate_rca_content_async(
                issue_summary=issue_summary,
                pr_summaries=pr_summaries,
                issue_key=issue_key
            )

            duration = (datetime.now() - start_time).total_seconds()

            self.logger.info(
                f"Successfully generated RCA for {issue_key} "
                f"in {duration:.2f}s"
            )

            return RCAGenerationResult(
                issue_key=issue_key,
                success=True,
                rca_content=rca_content,
                pr_urls=pr_urls,
                processing_time_seconds=duration
            )

        except Exception as e:
            self.logger.error(
                f"Failed to generate RCA for {issue_key}: {str(e)}",
                exc_info=True
            )
            return RCAGenerationResult(
                issue_key=issue_key,
                success=False,
                error_message=str(e)
            )

    async def generate_rca_for_issues_async(
        self,
        issue_keys: List[str],
        progress_callback: Optional[callable] = None
    ) -> RCABatchResult:
        """
        Generate RCA content for multiple issues in batch.

        Args:
            issue_keys: List of Jira issue keys
            progress_callback: Optional callback for progress updates
                               Signature: callback(processed, total, current_key)

        Returns:
            RCABatchResult with all results and statistics
        """
        try:
            self.logger.info(
                f"Starting batch RCA generation for {len(issue_keys)} issues"
            )
            start_time = datetime.now()

            results = []
            total = len(issue_keys)

            # Process issues with concurrency control
            batch_size = 5  # Process 5 issues at a time
            for i in range(0, len(issue_keys), batch_size):
                batch = issue_keys[i:i + batch_size]

                # Process batch concurrently
                batch_results = await asyncio.gather(
                    *[self.generate_rca_for_issue_async(key) for key in batch],
                    return_exceptions=True
                )

                # Handle results and exceptions
                for idx, result in enumerate(batch_results):
                    if isinstance(result, Exception):
                        issue_key = batch[idx]
                        self.logger.error(
                            f"Exception processing {issue_key}: {str(result)}"
                        )
                        results.append(RCAGenerationResult(
                            issue_key=issue_key,
                            success=False,
                            error_message=str(result)
                        ))
                    else:
                        results.append(result)

                    # Update progress
                    if progress_callback:
                        processed = len(results)
                        progress_callback(processed, total, batch[idx])

            duration = (datetime.now() - start_time).total_seconds()

            # Calculate statistics
            successful = sum(1 for r in results if r.success)
            failed = len(results) - successful

            self.logger.info(
                f"Batch RCA generation completed: "
                f"{successful} successful, {failed} failed "
                f"in {duration:.2f}s"
            )

            return RCABatchResult(
                total_issues=len(issue_keys),
                successful_count=successful,
                failed_count=failed,
                results=results,
                processing_time_seconds=duration
            )

        except Exception as e:
            self.logger.error(
                f"Batch RCA generation failed: {str(e)}",
                exc_info=True
            )
            return RCABatchResult(
                total_issues=len(issue_keys),
                successful_count=0,
                failed_count=len(issue_keys),
                results=[],
                error_message=str(e)
            )

    async def update_jira_issue_latest_status_async(
        self,
        issue_key: str,
        field_value: str,
        append_mode: bool = True
    ) -> bool:
        """
        Update Jira issue with RCA content in the "latest status" field.

        Args:
            issue_key: Jira issue key
            field_value: RCA content to add
            append_mode: If True, append to existing; if False, replace

        Returns:
            True if update successful, False otherwise
        """
        try:
            self.logger.info(f"Updating Jira issue {issue_key} with RCA content")

            if append_mode:
                # Uses get_issue_data_async(fetch_latest_status=True) internally
                return await self.jira_update_service.update_latest_status_append_async(
                    issue_key=issue_key,
                    new_content=field_value,
                    add_separator=True,
                    add_timestamp=False
                )
            else:
                return await self.jira_update_service.update_issue_field_async(
                    issue_key=issue_key,
                    field_name=self.LATEST_STATUS_FIELD_ID,
                    field_value=field_value
                )

        except Exception as e:
            self.logger.error(
                f"Failed to update Jira issue {issue_key}: {str(e)}",
                exc_info=True
            )
            return False

    async def update_jira_issues_latest_status_batch_async(
        self,
        updates: List[Tuple[str, str]],
        append_mode: bool = True
    ) -> Dict[str, bool]:
        """
        Update multiple Jira issues with RCA content in batch.

        Args:
            updates: List of tuples (issue_key, rca_content)
            append_mode: If True, append to existing; if False, replace

        Returns:
            Dictionary mapping issue_key to success status
        """
        try:
            self.logger.info(
                f"Starting batch update for {len(updates)} issues (append={append_mode})"
            )

            if append_mode:
                # Uses get_issue_data_async(fetch_latest_status=True) internally
                results = await self.jira_update_service.update_latest_status_batch_append_async(
                    updates=updates,
                    add_separator=True,
                    add_timestamp=True
                )
            else:
                results = await self.jira_update_service.update_issue_field_batch_async(
                    updates=updates,
                    field_name=self.LATEST_STATUS_FIELD_ID
                )

            successful = sum(1 for success in results.values() if success)
            failed = len(results) - successful

            self.logger.info(
                f"Batch update completed: {successful} successful, {failed} failed"
            )

            return results

        except Exception as e:
            self.logger.error(
                f"Batch update failed: {str(e)}",
                exc_info=True
            )
            # Return all failures
            return {issue_key: False for issue_key, _ in updates}

    async def update_jira_issues_with_labels_batch_async(
        self,
        updates: List[Tuple[str, str, List[str]]],
        append_mode: bool = True
    ) -> Dict[str, Dict[str, Any]]:
        """
        Update multiple Jira issues with RCA content and optional labels.

        Args:
            updates: List of tuples (issue_key, rca_content, labels_list)
                     labels_list is a list of label strings (can be empty)
            append_mode: If True, append RCA to existing Latest Status

        Returns:
            Dictionary mapping issue_key to result dict:
            {
                "BCVE-5106": {
                    "rca_success": True,
                    "labels_added": ["xuyin_q1_rca", "high_priority"]
                }
            }

        Example:
            updates = [
                ("BCVE-5106", "RCA: Memory leak...", ["xuyin_q1_rca", "high_priority"]),
                ("BCVE-5107", "RCA: Config error...", []),  # No labels
            ]
            results = await service.update_jira_issues_with_labels_batch_async(updates)
        """
        try:
            self.logger.info(
                f"Starting batch update with labels for {len(updates)} issues"
            )

            results: Dict[str, Dict[str, Any]] = {}

            for issue_key, rca_content, labels in updates:
                result = {
                    'rca_success': False,
                    'labels_added': []
                }

                # Update RCA content
                try:
                    rca_success = await self.update_jira_issue_latest_status_async(
                        issue_key=issue_key,
                        field_value=rca_content,
                        append_mode=append_mode
                    )
                    result['rca_success'] = rca_success
                except Exception as e:
                    self.logger.error(f"Failed to update RCA for {issue_key}: {e}")

                # Add labels if provided
                if labels:
                    try:
                        added_labels = await self.jira_update_service.add_labels_async(
                            issue_key=issue_key,
                            labels=labels
                        )
                        result['labels_added'] = added_labels
                    except Exception as e:
                        self.logger.error(f"Failed to add labels for {issue_key}: {e}")

                results[issue_key] = result

            successful_rca = sum(1 for r in results.values() if r['rca_success'])
            total_labels_added = sum(len(r['labels_added']) for r in results.values())

            self.logger.info(
                f"Batch update completed: {successful_rca} RCAs, {total_labels_added} labels added"
            )

            return results

        except Exception as e:
            self.logger.error(f"Batch update with labels failed: {e}", exc_info=True)
            return {
                issue_key: {'rca_success': False, 'labels_added': []}
                for issue_key, _, _ in updates
            }


async def main():
    rca_automation_service = RCAAutomationService()
    batch_results = await rca_automation_service.generate_rca_for_issues_async(
        issue_keys=["BCDA-5654"],
        progress_callback=lambda processed, total, key: print(
            f"Processed {processed}/{total} issues, current: {key}"
        )
    )
    # update jira contents
    await rca_automation_service.update_jira_issues_latest_status_batch_async(
        updates=[(result.issue_key, result.rca_content) for result in batch_results.results]
    )


if __name__ == "__main__":
    asyncio.run(main())
