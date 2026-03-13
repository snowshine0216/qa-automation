"""
Jira Update Service

Provides methods for updating Jira issue fields.
Inherits from JiraService to reuse existing Jira client functionality.
"""

from typing import List, Dict, Tuple, Optional, Any
from datetime import datetime
import asyncio
import sys
from pathlib import Path
from qm_app.utils.retry import api_retry, async_circuit_breaker, jira_breaker
from asgiref.sync import sync_to_async

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.services.jira_service.jira_service import JiraService
from qm_app.utils.logger import app_logger as logger

# Import for type hints
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import DefectUpdateResult


class JiraUpdateService(JiraService):
    """
    Service for updating Jira issue fields.
    Inherits from JiraService to access Jira client.
    """

    def __init__(self):
        """Initialize JiraUpdateService."""
        super().__init__()
        self.logger = logger

    def transform_to_atlassian_document(self, field_value: str) -> Dict:
        """Transform field value to Atlassian Document format."""
        adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {"type": "text", "text": field_value}
                    ]
                }
            ]
        }
        return adf

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def update_issue_field_async(
        self,
        issue_key: str,
        field_name: str,
        field_value: str,
        append_mode: bool = False,
        preserve_formatting: bool = False,
        add_separator: bool = True,
        add_timestamp: bool = False
    ) -> bool:
        """
        Update a specific field in a Jira issue.

        Enhanced to support both replace and append modes with ADF formatting.

        Note: Append mode currently only supports the Latest Status field.
        For other fields, append_mode=True will raise a warning and fall back to replace.

        Args:
            issue_key: Jira issue key (e.g., 'BCVE-5106')
            field_name: Field name or custom field ID (e.g., 'customfield_10050')
            field_value: Value to set in the field
            append_mode: If True, append to existing content; if False, replace
                        (Note: Only supported for Latest Status field)
            preserve_formatting: If True and append_mode=False, preserve existing
                               content structure (adds new content at end)
            add_separator: Add horizontal rule between old and new content (for append)
            add_timestamp: Add timestamp before new content (for append)

        Returns:
            True if update successful, False otherwise

        Example (Replace mode - default, backward compatible):
            success = await jira_update_service.update_issue_field_async(
                issue_key="BCVE-5106",
                field_name="customfield_10050",
                field_value="Root cause identified..."
            )

        Example (Append mode - Latest Status field only):
            success = await jira_update_service.update_issue_field_async(
                issue_key="BCVE-5106",
                field_name="customfield_10050",  # Must be Latest Status field ID
                field_value="Additional RCA notes...",
                append_mode=True,
                add_separator=True,
                add_timestamp=True
            )
        """
        try:
            self.logger.info(
                f"Updating field '{field_name}' for issue {issue_key} "
                f"(append_mode={append_mode})"
            )

            # Handle append mode - check if field is Latest Status
            latest_status_field_id = self._get_latest_status_field_id()

            if append_mode or preserve_formatting:
                # Check if the field is Latest Status (append supported)
                if field_name == latest_status_field_id:
                    # Use the Latest Status specific append method
                    # which leverages get_issue_data_async(fetch_latest_status=True)
                    return await self.update_latest_status_append_async(
                        issue_key=issue_key,
                        new_content=field_value,
                        add_separator=add_separator,
                        add_timestamp=add_timestamp
                    )
                else:
                    # Append mode not supported for this field yet
                    self.logger.warning(
                        f"Append mode only supported for Latest Status field "
                        f"({latest_status_field_id}). Field '{field_name}' will be replaced."
                    )
                    # Fall through to replace mode

            # Default: Replace mode (original behavior)
            jira_client = self.get_jira_service()
            issue = jira_client.issue(issue_key)
            update_async = sync_to_async(issue.update)

            # Transform to ADF format
            adf_value = self.transform_to_atlassian_document(field_value)
            await update_async(fields={field_name: adf_value})

            self.logger.info(f"Successfully updated {field_name} for {issue_key}")
            return True

        except Exception as e:
            self.logger.error(
                f"Failed to update {field_name} for {issue_key}: {str(e)}",
                exc_info=True
            )
            return False

    async def update_issue_field_batch_async(
        self,
        updates: List[Tuple[str, str]],
        field_name: str
    ) -> Dict[str, bool]:
        """
        Update a specific field for multiple Jira issues in batch.
        Uses asyncio.gather for parallel execution.

        Args:
            updates: List of tuples (issue_key, field_value)
            field_name: Field name or custom field ID to update

        Returns:
            Dictionary mapping issue_key to success status (True/False)

        Example:
            updates = [
                ("BCVE-5106", "Root cause identified..."),
                ("BCVE-5107", "Issue resolved..."),
            ]
            results = await jira_update_service.update_issue_field_batch_async(
                updates=updates,
                field_name="customfield_10050"
            )
            # results = {"BCVE-5106": True, "BCVE-5107": True}
        """
        try:
            self.logger.info(
                f"Starting batch update of {field_name} for {len(updates)} issues"
            )

            # Create tasks for parallel execution
            async def update_single(issue_key: str, field_value: str) -> Tuple[str, bool]:
                """Helper function to update a single issue and return result."""
                success = await self.update_issue_field_async(
                    issue_key=issue_key,
                    field_name=field_name,
                    field_value=field_value
                )
                return (issue_key, success)

            # Execute all updates in parallel using asyncio.gather
            tasks = [update_single(issue_key, field_value) for issue_key, field_value in updates]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            result_dict = {}
            for idx, result in enumerate(results):
                issue_key = updates[idx][0]

                if isinstance(result, Exception):
                    self.logger.error(
                        f"Exception updating {issue_key}: {str(result)}"
                    )
                    result_dict[issue_key] = False
                else:
                    # result is a tuple (issue_key, success)
                    result_dict[result[0]] = result[1]

            successful = sum(1 for success in result_dict.values() if success)
            failed = len(result_dict) - successful

            self.logger.info(
                f"Batch update of {field_name} completed: "
                f"{successful} successful, {failed} failed"
            )

            return result_dict

        except Exception as e:
            self.logger.error(
                f"Batch update of {field_name} failed: {str(e)}",
                exc_info=True
            )
            # Return all failures
            return {issue_key: False for issue_key, _ in updates}

    # =========================================================================
    # ADF-Related Methods for Latest Status Field with Append Support
    # =========================================================================

    def _get_latest_status_field_id(self) -> str:
        """
        Get the Latest Status field ID from configuration.

        Returns:
            Custom field ID (e.g., 'customfield_10050')
        """
        from qm_app.services.configuration_service.configuration_service import get_config_service

        config_service = get_config_service()
        return config_service.get_value(
            'jira_custom_field',
            'latest_status.field_id',
            default='customfield_10050'
        )

    async def _fetch_existing_latest_status_adf_async(
        self,
        issue_key: str
    ) -> Optional[Dict[str, Any]]:
        """
        Fetch the current ADF content of the Latest Status field.

        Uses the existing JiraService.get_issue_data_async() with fetch_latest_status=True
        to leverage the already implemented ADF extraction logic.

        This approach:
        - Reuses existing code from JIRA_INCLUDE_LATEST_STATUS_DESIGN.md
        - Uses _extract_latest_status() and _property_holder_to_dict() from JiraService
        - Maintains single source of truth for ADF extraction

        Args:
            issue_key: Jira issue key

        Returns:
            ADF dictionary or None if field is empty

        Example:
            existing_adf = await self._fetch_existing_latest_status_adf_async("BCVE-5106")
            if existing_adf:
                # Merge with new content
                pass
        """
        try:
            # Use existing get_issue_data_async with latest_status option
            from qm_app.services.jira_service.models.jira_search_model import JiraFetchOptions
            issue = await self.get_issue_data_async(
                issue_key,
                options=JiraFetchOptions(latest_status=True)
            )

            if not issue:
                self.logger.debug(f"Could not fetch issue {issue_key}")
                return None

            # Check if latest_status exists and has content
            if issue.latest_status and issue.latest_status.has_content():
                return issue.latest_status.raw_adf

            return None

        except Exception as e:
            self.logger.debug(f"Could not fetch Latest Status ADF for {issue_key}: {e}")
            return None

    def _build_content_blocks(
        self,
        text: str,
        add_separator: bool = True,
        add_timestamp: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Build ADF content blocks from plain text.

        Args:
            text: Plain text content
            add_separator: Whether to add a horizontal rule
            add_timestamp: Whether to add timestamp header

        Returns:
            List of ADF content blocks
        """
        blocks: List[Dict[str, Any]] = []

        # Add horizontal rule separator
        if add_separator:
            blocks.append({"type": "rule"})

        # Add timestamp if requested
        if add_timestamp:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            blocks.append({
                "type": "paragraph",
                "content": [
                    {
                        "type": "text",
                        "text": f"[Update: {timestamp}]",
                        "marks": [{"type": "em"}]  # Italic
                    }
                ]
            })

        # Add main content paragraph
        blocks.append({
            "type": "paragraph",
            "content": [
                {"type": "text", "text": text}
            ]
        })

        return blocks

    def _merge_adf_content(
        self,
        existing_adf: Optional[Dict[str, Any]],
        new_blocks: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Merge new content blocks into existing ADF document.

        Args:
            existing_adf: Existing ADF document (or None)
            new_blocks: New content blocks to append

        Returns:
            Merged ADF document
        """
        # If no existing content, create new document
        if not existing_adf or not existing_adf.get('content'):
            return {
                "type": "doc",
                "version": 1,
                "content": new_blocks
            }

        # Clone existing ADF to avoid mutation
        merged = {
            "type": existing_adf.get('type', 'doc'),
            "version": existing_adf.get('version', 1),
            "content": list(existing_adf.get('content', []))
        }

        # Append new blocks
        merged['content'].extend(new_blocks)

        return merged

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def update_issue_field_with_adf_async(
        self,
        issue_key: str,
        field_name: str,
        adf_content: Dict[str, Any]
    ) -> bool:
        """
        Update a Jira field with raw ADF content.

        Use this when you have pre-constructed ADF and want direct control
        over the document structure.

        Args:
            issue_key: Jira issue key (e.g., 'BCVE-5106')
            field_name: Field name or custom field ID
            adf_content: Complete ADF document structure

        Returns:
            True if update successful, False otherwise

        Example:
            adf = {
                "type": "doc",
                "version": 1,
                "content": [
                    {"type": "paragraph", "content": [{"type": "text", "text": "Hello"}]}
                ]
            }
            success = await service.update_issue_field_with_adf_async(
                "BCVE-5106", "customfield_10050", adf
            )
        """
        try:
            self.logger.info(f"Updating field '{field_name}' for issue {issue_key} with ADF")

            jira_client = self.get_jira_service()
            issue = jira_client.issue(issue_key)
            update_async = sync_to_async(issue.update)

            await update_async(fields={field_name: adf_content})

            self.logger.info(f"Successfully updated {field_name} for {issue_key} with ADF")
            return True

        except Exception as e:
            self.logger.error(
                f"Failed to update {field_name} for {issue_key} with ADF: {str(e)}",
                exc_info=True
            )
            return False

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def update_latest_status_append_async(
        self,
        issue_key: str,
        new_content: str,
        add_separator: bool = True,
        add_timestamp: bool = False
    ) -> bool:
        """
        Append new content to the Latest Status field while preserving existing content.

        This method:
        1. Fetches the current Latest Status via get_issue_data_async(fetch_latest_status=True)
        2. Appends new content as additional paragraphs
        3. Updates the field with the merged ADF

        Uses existing JiraService functionality to avoid code duplication with
        JIRA_INCLUDE_LATEST_STATUS_DESIGN.md.

        Args:
            issue_key: Jira issue key
            new_content: Text content to append
            add_separator: Whether to add a horizontal rule between old and new content
            add_timestamp: Whether to add timestamp before new content

        Returns:
            True if update successful, False otherwise

        Example:
            success = await service.update_latest_status_append_async(
                issue_key="BCVE-5106",
                new_content="RCA: Root cause identified...",
                add_separator=True,
                add_timestamp=True
            )
        """
        try:
            self.logger.info(
                f"Appending to Latest Status field for issue {issue_key}"
            )

            # Get field ID from configuration
            field_name = self._get_latest_status_field_id()

            # Step 1: Fetch existing ADF content via JiraService
            # Uses get_issue_data_async(fetch_latest_status=True) - no code duplication
            existing_adf = await self._fetch_existing_latest_status_adf_async(issue_key)

            # Step 2: Build new content blocks
            new_content_blocks = self._build_content_blocks(
                text=new_content,
                add_separator=add_separator and bool(existing_adf and existing_adf.get('content')),
                add_timestamp=add_timestamp
            )

            # Step 3: Merge existing and new content
            merged_adf = self._merge_adf_content(existing_adf, new_content_blocks)

            # Step 4: Update with merged ADF
            return await self.update_issue_field_with_adf_async(
                issue_key=issue_key,
                field_name=field_name,
                adf_content=merged_adf
            )

        except Exception as e:
            self.logger.error(
                f"Failed to append to Latest Status for {issue_key}: {str(e)}",
                exc_info=True
            )
            return False

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def update_latest_status_append_adf_async(
        self,
        issue_key: str,
        new_adf_blocks: List[Dict[str, Any]],
        add_separator: bool = True
    ) -> bool:
        """
        Append ADF content blocks to Latest Status field while preserving existing content.

        Use this when you have pre-constructed ADF blocks (paragraphs, lists, etc.)
        and want to append them to existing Latest Status content.

        Uses existing JiraService functionality to avoid code duplication with
        JIRA_INCLUDE_LATEST_STATUS_DESIGN.md.

        Args:
            issue_key: Jira issue key
            new_adf_blocks: List of ADF content blocks to append
            add_separator: Whether to add a horizontal rule between old and new content

        Returns:
            True if update successful, False otherwise

        Example:
            blocks = [
                {
                    "type": "paragraph",
                    "content": [
                        {"type": "text", "text": "Root Cause: ", "marks": [{"type": "strong"}]},
                        {"type": "text", "text": "Memory leak in connection pool"}
                    ]
                }
            ]
            success = await service.update_latest_status_append_adf_async(
                issue_key="BCVE-5106",
                new_adf_blocks=blocks
            )
        """
        try:
            self.logger.info(
                f"Appending ADF blocks to Latest Status field for issue {issue_key}"
            )

            # Get field ID from configuration
            field_name = self._get_latest_status_field_id()

            # Step 1: Fetch existing ADF content via JiraService
            # Uses get_issue_data_async(fetch_latest_status=True) - no code duplication
            existing_adf = await self._fetch_existing_latest_status_adf_async(issue_key)

            # Step 2: Optionally add separator
            blocks_to_add: List[Dict[str, Any]] = []
            if add_separator and existing_adf and existing_adf.get('content'):
                blocks_to_add.append({"type": "rule"})

            blocks_to_add.extend(new_adf_blocks)

            # Step 3: Merge existing and new content
            merged_adf = self._merge_adf_content(existing_adf, blocks_to_add)

            # Step 4: Update with merged ADF
            return await self.update_issue_field_with_adf_async(
                issue_key=issue_key,
                field_name=field_name,
                adf_content=merged_adf
            )

        except Exception as e:
            self.logger.error(
                f"Failed to append ADF blocks to Latest Status for {issue_key}: {str(e)}",
                exc_info=True
            )
            return False

    async def update_latest_status_batch_append_async(
        self,
        updates: List[Tuple[str, str]],
        add_separator: bool = True,
        add_timestamp: bool = False
    ) -> Dict[str, bool]:
        """
        Append content to Latest Status field for multiple Jira issues in batch.

        Preserves existing content for each issue and appends new content.
        Uses existing JiraService functionality via update_latest_status_append_async().

        Args:
            updates: List of tuples (issue_key, new_content)
            add_separator: Add horizontal rule between old and new content
            add_timestamp: Add timestamp before new content

        Returns:
            Dictionary mapping issue_key to success status (True/False)

        Example:
            updates = [
                ("BCVE-5106", "RCA: Memory leak identified"),
                ("BCVE-5107", "RCA: Configuration error"),
            ]
            results = await service.update_latest_status_batch_append_async(
                updates=updates
            )
        """
        try:
            self.logger.info(
                f"Starting batch append to Latest Status for {len(updates)} issues"
            )

            async def update_single(issue_key: str, field_value: str) -> Tuple[str, bool]:
                # Uses update_latest_status_append_async which leverages
                # get_issue_data_async(fetch_latest_status=True)
                success = await self.update_latest_status_append_async(
                    issue_key=issue_key,
                    new_content=field_value,
                    add_separator=add_separator,
                    add_timestamp=add_timestamp
                )
                return (issue_key, success)

            tasks = [
                update_single(issue_key, field_value)
                for issue_key, field_value in updates
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            result_dict: Dict[str, bool] = {}
            for idx, result in enumerate(results):
                issue_key = updates[idx][0]

                if isinstance(result, Exception):
                    self.logger.error(f"Exception updating {issue_key}: {str(result)}")
                    result_dict[issue_key] = False
                else:
                    result_dict[result[0]] = result[1]

            successful = sum(1 for success in result_dict.values() if success)
            failed = len(result_dict) - successful

            self.logger.info(
                f"Batch append to Latest Status completed: "
                f"{successful} successful, {failed} failed"
            )

            return result_dict

        except Exception as e:
            self.logger.error(
                f"Batch append to Latest Status failed: {str(e)}",
                exc_info=True
            )
            return {issue_key: False for issue_key, _ in updates}

    # =========================================================================
    # Labels Management Methods
    # =========================================================================

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def add_labels_async(
        self,
        issue_key: str,
        labels: List[str]
    ) -> List[str]:
        """
        Add multiple labels to a Jira issue.

        The labels are added to the existing labels list (not replaced).
        Labels that already exist on the issue are skipped (idempotent).

        Args:
            issue_key: Jira issue key (e.g., 'BCVE-5106')
            labels: List of label strings to add (e.g., ['xuyin_q1_rca', 'high_priority'])

        Returns:
            List of labels that were actually added (excludes already-existing labels)

        Example:
            added = await jira_update_service.add_labels_async(
                issue_key="BCVE-5106",
                labels=["xuyin_q1_rca", "high_priority"]
            )
            # Returns: ["xuyin_q1_rca", "high_priority"] (or fewer if some already existed)
        """
        try:
            if not labels:
                self.logger.warning(f"Empty labels list provided for {issue_key}, skipping")
                return []

            # Filter out empty labels and strip whitespace
            labels = [label.strip() for label in labels if label and label.strip()]
            if not labels:
                return []

            self.logger.info(f"Adding labels {labels} to issue {issue_key}")

            # Get Jira client
            jira_client = self.get_jira_service()
            issue = jira_client.issue(issue_key)

            # Get current labels
            current_labels = set(issue.fields.labels or [])

            # Find labels that don't already exist
            new_labels = [label for label in labels if label not in current_labels]

            if not new_labels:
                self.logger.info(f"All labels already exist on {issue_key}")
                return []

            # Add new labels to existing labels
            updated_labels = list(current_labels) + new_labels

            # Update issue with new labels list
            update_async = sync_to_async(issue.update)
            await update_async(fields={'labels': updated_labels})

            self.logger.info(f"Successfully added labels {new_labels} to {issue_key}")
            return new_labels

        except Exception as e:
            self.logger.error(
                f"Failed to add labels {labels} to {issue_key}: {str(e)}",
                exc_info=True
            )
            return []

    async def add_labels_batch_async(
        self,
        updates: List[Tuple[str, List[str]]]
    ) -> Dict[str, List[str]]:
        """
        Add labels to multiple Jira issues in batch.

        Args:
            updates: List of tuples (issue_key, labels_list)

        Returns:
            Dictionary mapping issue_key to list of labels actually added

        Example:
            updates = [
                ("BCVE-5106", ["xuyin_q1_rca", "high_priority"]),
                ("BCVE-5107", ["xuyin_q1_rca"]),
            ]
            results = await service.add_labels_batch_async(updates)
            # Returns: {"BCVE-5106": ["xuyin_q1_rca", "high_priority"], "BCVE-5107": ["xuyin_q1_rca"]}
        """
        try:
            self.logger.info(f"Starting batch labels addition for {len(updates)} issues")

            async def add_single(issue_key: str, labels: List[str]) -> Tuple[str, List[str]]:
                added = await self.add_labels_async(issue_key, labels)
                return (issue_key, added)

            tasks = [add_single(issue_key, labels) for issue_key, labels in updates]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            result_dict: Dict[str, List[str]] = {}
            for idx, result in enumerate(results):
                issue_key = updates[idx][0]
                if isinstance(result, Exception):
                    self.logger.error(f"Exception adding labels to {issue_key}: {result}")
                    result_dict[issue_key] = []
                else:
                    result_dict[result[0]] = result[1]

            total_added = sum(len(labels) for labels in result_dict.values())
            self.logger.info(f"Batch labels addition: {total_added} labels added across {len(updates)} issues")

            return result_dict

        except Exception as e:
            self.logger.error(f"Batch labels addition failed: {e}", exc_info=True)
            return {issue_key: [] for issue_key, _ in updates}

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def add_comment_async(
        self,
        issue_key: str,
        comment_body: str
    ) -> bool:
        """
        Add a comment to a Jira issue.
        Uses retry decorator for automatic retry with exponential backoff.

        Args:
            issue_key: Jira issue key (e.g., 'BCVE-5106')
            comment_body: Comment text to add

        Returns:
            True if comment added successfully, False otherwise

        Example:
            success = await jira_update_service.add_comment_async(
                issue_key="BCVE-5106",
                comment_body="This issue has been analyzed and root cause identified."
            )
        """
        try:
            self.logger.info(
                f"Adding comment to issue {issue_key}"
            )

            # Get Jira client from parent class
            jira_client = self.get_jira_service()

            # Add comment using jira_client.add_comment() method
            # Note: Comments use plain text, not ADF format
            add_comment_sync = sync_to_async(jira_client.add_comment)
            adf_comment = self.transform_to_atlassian_document(comment_body)
            await add_comment_sync(issue=issue_key, body=adf_comment)

            self.logger.info(
                f"Successfully added comment to {issue_key}"
            )
            return True

        except Exception as e:
            self.logger.error(
                f"Failed to add comment to {issue_key}: {str(e)}",
                exc_info=True
            )
            return False

    async def add_comment_batch_async(
        self,
        comments: List[Tuple[str, str]]
    ) -> Dict[str, bool]:
        """
        Add comments to multiple Jira issues in batch.
        Uses asyncio.gather for parallel execution.

        Args:
            comments: List of tuples (issue_key, comment_body)

        Returns:
            Dictionary mapping issue_key to success status (True/False)

        Example:
            comments = [
                ("BCVE-5106", "Analysis complete for this issue"),
                ("BCVE-5107", "Issue has been resolved"),
            ]
            results = await jira_update_service.add_comment_batch_async(comments)
            # results = {"BCVE-5106": True, "BCVE-5107": True}
        """
        try:
            self.logger.info(
                f"Starting batch comment addition for {len(comments)} issues"
            )

            # Create tasks for parallel execution
            async def add_single(issue_key: str, comment_body: str) -> Tuple[str, bool]:
                """Helper function to add comment to a single issue and return result."""
                success = await self.add_comment_async(
                    issue_key=issue_key,
                    comment_body=comment_body
                )
                return (issue_key, success)

            # Execute all comment additions in parallel using asyncio.gather
            tasks = [add_single(issue_key, comment_body) for issue_key, comment_body in comments]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            result_dict = {}
            for idx, result in enumerate(results):
                issue_key = comments[idx][0]

                if isinstance(result, Exception):
                    self.logger.error(
                        f"Exception adding comment to {issue_key}: {str(result)}"
                    )
                    result_dict[issue_key] = False
                else:
                    # result is a tuple (issue_key, success)
                    result_dict[result[0]] = result[1]

            successful = sum(1 for success in result_dict.values() if success)
            failed = len(result_dict) - successful

            self.logger.info(
                f"Batch comment addition completed: "
                f"{successful} successful, {failed} failed"
            )

            return result_dict

        except Exception as e:
            self.logger.error(
                f"Batch comment addition failed: {str(e)}",
                exc_info=True
            )
            # Return all failures
            return {issue_key: False for issue_key, _ in comments}

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def mark_defect_done_async(
        self,
        issue_key: str,
        test_summary: str,
        test_results: str,
        resolution_name: Optional[str] = "Done"
    ) -> 'DefectUpdateResult':  # type: ignore
        """
        Mark a defect as Done and add completion comment.

        Performs the following operations:
        1. Add comment with test summary and results
        2. Find transition ID for "Resolve" transition
        3. Transition issue using workflow with resolution field set to "Done"

        Args:
            issue_key: Jira issue key
            test_summary: Summary of testing performed
            test_results: Detailed test results
            resolution_name: Resolution name to set (default: "Done")

        Returns:
            DefectUpdateResult with operation status
        """
        from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import DefectUpdateResult
        from qm_app.services.configuration_service.configuration_service import ConfigurationService

        try:
            # Load config for comment template
            config_service = ConfigurationService()
            config = config_service.get_config("ready_for_test_config")

            # Format comment
            comment_text = config.get('mark_done_comment_template', '').format(
                test_summary=test_summary,
                test_results=test_results
            )

            # Add comment
            comment_added = await self.add_comment_async(issue_key, comment_text)

            # Get Jira client
            jira_client = self.get_jira_service()

            # Find transition ID for "Resolve" transition
            find_transition_async = sync_to_async(self.find_transitionid_by_name)
            transition_id = await find_transition_async(issue_key, "Resolve")

            if not transition_id:
                error_msg = f"Transition 'Resolve' not found for issue {issue_key}"
                self.logger.error(error_msg)
                return DefectUpdateResult(
                    issue_key=issue_key,
                    operation='mark_done',
                    success=False,
                    comment_added=comment_added,
                    error_message=error_msg
                )

            # Transition issue with resolution field
            transition_async = sync_to_async(self.transition_issue)
            status_updated = await transition_async(
                issue_key=issue_key,
                transition=transition_id,
                fields={"resolution": {"name": resolution_name}}
            )

            if not status_updated:
                error_msg = f"Failed to transition issue {issue_key} to Resolve"
                self.logger.error(error_msg)
                return DefectUpdateResult(
                    issue_key=issue_key,
                    operation='mark_done',
                    success=False,
                    comment_added=comment_added,
                    error_message=error_msg
                )

            self.logger.info(f"Successfully transitioned {issue_key} to Resolve with resolution '{resolution_name}'")

            return DefectUpdateResult(
                issue_key=issue_key,
                operation='mark_done',
                success=True,
                status_updated=status_updated,
                comment_added=comment_added
            )

        except Exception as e:
            self.logger.error(f"Error marking defect as done for {issue_key}: {str(e)}", exc_info=True)
            return DefectUpdateResult(
                issue_key=issue_key,
                operation='mark_done',
                success=False,
                error_message=str(e)
            )

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def reopen_defect_async(
        self,
        issue_key: str,
        reason: str,
        next_steps: str,
        reassign_to_previous: bool = True
    ) -> 'DefectUpdateResult':  # type: ignore
        """
        Reopen a defect by setting Ready State to No and reassigning to previous assignee.

        Performs the following operations:
        1. Add comment with reason and next steps
        2. Set Ready State to No
        3. Reassign to previous assignee (from assignee history) if requested

        Uses enhanced assignee history logic that handles cases where the last
        assignee change has from=None (e.g., first assignment from unassigned state).

        Args:
            issue_key: Jira issue key
            reason: Reason for reopening
            next_steps: Next steps for resolution
            reassign_to_previous: Whether to reassign to previous assignee (default: True)

        Returns:
            DefectUpdateResult with operation status
        """
        from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import DefectUpdateResult
        from qm_app.services.configuration_service.configuration_service import ConfigurationService

        try:
            # Load config
            config_service = ConfigurationService()
            config = config_service.get_config("ready_for_test_config")

            # Format comment
            comment_text = config.get('reopen_comment_template', '').format(
                reason=reason,
                next_steps=next_steps
            )

            # Add comment
            comment_added = await self.add_comment_async(issue_key, comment_text)

            # Update Ready State custom field to "No"
            jira_client = self.get_jira_service()
            issue_obj = jira_client.issue(issue_key)

            # Get custom field ID from config
            ready_state_field = config.get('ready_state_field', '')
            ready_state_no_value = config.get('ready_state_no_value', 'No')

            # Update field - try both accountId format and value format
            try:
                # Try with value format (for dropdown fields)
                issue_obj.update(fields={ready_state_field: {"value": ready_state_no_value}})
            except Exception:
                # Try direct value assignment
                try:
                    issue_obj.update(fields={ready_state_field: ready_state_no_value})
                except Exception as e:
                    self.logger.warning(f"Could not update Ready State field using {ready_state_field}: {str(e)}")

            ready_state_updated = True

            # Reassign to previous assignee if requested
            assignee_updated = False
            if reassign_to_previous:
                # Use inherited method from JiraBaseService
                prev_assignee = super().get_previous_assignee_identifier(issue_key)
                if prev_assignee:
                    # Use identifier_for_jql property to get the correct identifier for reassignment
                    assignee_identifier = prev_assignee.identifier_for_jql
                    reassign_success = super().reassign_issue(issue_key, assignee_identifier)
                    if reassign_success:
                        assignee_updated = True
                        self.logger.info(f"Reassigned {issue_key} to previous assignee: {prev_assignee.display_name} ({assignee_identifier})")

            self.logger.info(f"Successfully reopened {issue_key}")

            return DefectUpdateResult(
                issue_key=issue_key,
                operation='reopen',
                success=True,
                comment_added=comment_added,
                ready_state_updated=ready_state_updated,
                assignee_updated=assignee_updated
            )

        except Exception as e:
            self.logger.error(f"Error reopening {issue_key}: {str(e)}", exc_info=True)
            return DefectUpdateResult(
                issue_key=issue_key,
                operation='reopen',
                success=False,
                error_message=str(e)
            )


async def main():
    jira_update_service = JiraUpdateService()
    updates = [
        ("BCVE-5296", "Root cause identified...")
    ]
    field_name = "customfield_10050"
    result = await jira_update_service.update_issue_field_batch_async(
        updates=updates,
        field_name=field_name
    )
    print(result)

if __name__ == "__main__":
    asyncio.run(main())
