"""
Main Jira Test Set Copy Service.
Orchestrates the complete test set copy workflow with async support and error handling.
"""

import asyncio
import time
from typing import Dict, Any, List, Optional
from django.conf import settings
from jira.exceptions import JIRAError
import sys
from pathlib import Path
from asgiref.sync import sync_to_async

from jira.resources import Issue
from requests.models import Response

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.services.jira_service import JiraService
from qm_app.utils.logger import app_logger as logger
from qm_app.utils.retry import retry_async_call
from qm_app.services.jira_service.models import (JiraCopyRequest, JiraCopyResponse,
                                                 CopyOperationStatus, JiraTestSetFields, JiraTaskFields
                                                 )
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.services.jira_service.models.jira_data_model import MediaMappingResult

import io
import re
from qm_app.services.jira_service.utils.adf_parser import (
    extract_media_nodes,
    rebuild_adf_with_media_mapping,
)

# ── UUID regex for Atlassian Media service redirect URLs ───────────────
_MEDIA_UUID_RE = re.compile(
    r'/file/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/'
)
from qm_app.services.jira_service.jira_status_update_service import get_status_update_service


class JiraOperationService(JiraService):
    """
    Main service for copying Jira test sets with their associated test cases.
    Extends JiraBaseService for singleton pattern and connection management.
    """

    def __init__(self):
        """Initialize with JiraBaseService singleton pattern and helper services."""
        super().__init__(cache_key_prefix="jira:operation_service:v1")
        self.jira_service = self.get_jira_service()
        self.status_service = get_status_update_service()

        # Performance optimization: Connection pooling
        self._connection_pool = asyncio.Semaphore(10)  # Limit concurrent connections

    def _get_cache_key(self, data_type: str, identifier: str) -> str:
        """Generate consistent cache key using the same pattern as JiraService."""
        return self.cache_config.get_cache_key(data_type, identifier)

    async def get_jira_test_set_fields_async_cached(self, source_test_set_key: str) -> Optional[JiraTestSetFields]:
        """Get test set fields with caching using safe_cache_get/safe_cache_set."""
        cache_key = self._get_cache_key("test_set_fields", source_test_set_key)

        # Check cache first if caching is enabled
        if self.cache_config.enable_cache:
            cached_data = safe_cache_get(cache_key)
            if cached_data:
                logger.debug(f"Cache hit for test set fields: {source_test_set_key}")
                if hasattr(JiraTestSetFields, 'from_dict'):
                    return JiraTestSetFields.from_dict(cached_data)
                else:
                    logger.warning("JiraTestSetFields does not have from_dict method")

        # Fetch from API with retry mechanism
        try:
            result = await retry_async_call(
                self.get_jira_test_set_fields_async,
                source_test_set_key,
                max_attempts=3,
                min_wait=1.0,
                max_wait=15.0
            )

            # Cache the result if caching is enabled
            if result and self.cache_config.enable_cache:
                safe_cache_set(cache_key, result.to_dict(), timeout=self.cache_config.jql_results_ttl)
                logger.debug(f"Cached test set fields for key: {cache_key}")

            return result
        except Exception as e:
            logger.error(f"Failed to fetch test set fields for {source_test_set_key}: {str(e)}")
            return None

    # step 1: create issue

    def simple_create_issue(self) -> Issue:
        # test_fields = JiraTestSetFields().to_dict()
        # test_fields.pop('issueLinks')
        # test_fields.pop('customfield_10039')
        # test_fields.pop('subtasks')
        issue = self.jira_service.create_issue(fields={'issuetype': {'name': 'Test Set'}, 'assignee': {'accountId': '5c6689ca27daf22edc5dc5be'}, 'customfield_10020': 178, 'customfield_10225': {'value': 'Functional'}, 'customfield_10322': {'value': 'Unexecuted'}, 'customfield_10422': {
                                               'name': '26.01'}, 'customfield_10423': {'value': 'GA Build Validation'}, 'project': {'key': 'BL'}, 'summary': ' [Acceptance]  iOS | MicroStrategy Library | Automation results check for Library latest build'})
        return issue
    # step 2: update story points

    def simple_update_issue(self, issue_key: str) -> Issue:
        issue = self.jira_service.issue(issue_key)
        issue.update(fields={'customfield_10039': 0.75})
        return issue

    # step 3: create subtasks with parent issue key
    def simple_create_subtasks(self, parent_issue_key: str) -> Issue:
        subtask_fields = JiraTaskFields().to_dict()
        subtask_fields['parent'] = {'key': parent_issue_key}
        task = self.jira_service.create_issue(fields=subtask_fields)
        return task

    # step 4: create "groups" links (id: 10038)
    def simple_create_groups_link(self, test_set_key: str, test_case_key: str) -> Response:
        response = self.jira_service.create_issue_link(type='Groups', inwardIssue=test_set_key, outwardIssue=test_case_key)
        return response

    async def copy_data_async_with_job_tracking(self, request: JiraCopyRequest, job_id: str) -> JiraCopyResponse:
        """
        Copy data with job tracking integration.

        Args:
            request: TestSetCopyRequest with all copy parameters
            job_id: UUID of the job to track

        Returns:
            TestSetCopyResponse with operation results
        """
        start_time = time.time()
        response = JiraCopyResponse(status=CopyOperationStatus.PENDING)
        response.update_step("Initializing", 0, "Starting test set copy operation with job tracking")

        try:
            # Increment operation count
            self._operation_count += 1
            source_test_set_key = request.source_test_set_key

            logger.info(f"Starting test set copy operation with job tracking: {request.source_test_set_key} -> {request.target_version} (Job: {job_id})")

            # 1. Discovery phase - find test set and linked test cases (with caching)
            response.update_step("Discovery", 20, f"Retrieving test set data for {request.source_test_set_key}")
            jira_test_set_fields = await self.get_jira_test_set_fields_async_cached(
                source_test_set_key
            )
            if not jira_test_set_fields:
                error_msg = f"Test set {source_test_set_key} not found"
                response.add_error("NotFoundError", error_msg, "Discovery")
                response.set_status(CopyOperationStatus.ERROR, "Test set not found")

                # Update test set creation status
                self.status_service.add_test_set_error(job_id, source_test_set_key, "NotFoundError", error_msg, "Discovery")
                self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "create_test_set", "failed", error_msg)
                self.status_service.add_job_error(job_id, "NotFoundError", error_msg, source_test_set_key)

                return response

            # 2. Prepare fields for creation
            response.update_step("Field Preparation", 40, "Preparing fields for new test set")
            try:
                prepared_fields = self._prepare_create_fields(
                    source_test_set_key, jira_test_set_fields, request.target_version, request.sprint_mapping, response
                )
            except Exception as e:
                error_msg = str(e)
                response.add_error("FieldPreparationError", error_msg, "Field Preparation")
                response.set_status(CopyOperationStatus.ERROR, "Failed to prepare fields")

                # Update test set creation status
                self.status_service.add_test_set_error(job_id, source_test_set_key, "FieldPreparationError", error_msg, "Field Preparation")
                self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "create_test_set", "failed", error_msg)
                self.status_service.add_job_error(job_id, "FieldPreparationError", error_msg, source_test_set_key)

                return response

            # 3. Create new test set (required before other operations)
            response.update_step("Test Set Creation", 60, "Creating new test set in Jira")
            try:
                new_test_set = await self._create_test_set_copy_with_retry(prepared_fields, response)
                response.new_test_set_key = new_test_set["key"]

                # Update test set creation status for successful creation
                self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "create_test_set", "success")
                self.status_service.update_test_set_new_key(job_id, source_test_set_key, new_test_set["key"])

            except Exception as e:
                error_msg = str(e)
                response.add_error("CreationError", error_msg, "Test Set Creation")
                response.set_status(CopyOperationStatus.ERROR, "Failed to create test set")

                # Update test set creation status
                self.status_service.add_test_set_error(job_id, source_test_set_key, "CreationError", error_msg, "Test Set Creation")
                self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "create_test_set", "failed", error_msg)
                self.status_service.add_job_error(job_id, "CreationError", error_msg, source_test_set_key)

                return response

            # 4-6. Execute independent operations in parallel for better performance
            response.update_step("Parallel Operations", 70, "Executing parallel operations")

            # Create tasks for parallel execution
            story_points_task = self._update_story_points(new_test_set["key"], jira_test_set_fields, response)
            subtasks_task = self._create_subtasks(new_test_set["key"], jira_test_set_fields, response)
            groups_links_task = self._create_groups_links(new_test_set["key"], jira_test_set_fields, response)

            adf_description = getattr(jira_test_set_fields, 'description_adf', None) or {}
            media_copy_task = self._copy_media_with_adf_update(
                source_test_set_key,
                new_test_set["key"],
                adf_description,
                response,
            )

            # Execute all parallel operations
            try:
                results = await asyncio.gather(
                    story_points_task,
                    subtasks_task,
                    groups_links_task,
                    media_copy_task,
                    return_exceptions=True
                )

                # Check results and handle any exceptions
                story_points_result, subtasks_result, groups_links_result, media_copy_result = results

                # Update status for story points
                if isinstance(story_points_result, Exception):
                    response.add_error("StoryPointsUpdateError", str(story_points_result), "Story Points Update")
                    self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "update_story_points", "failed", str(story_points_result))
                    self.status_service.add_test_set_error(job_id, source_test_set_key, "StoryPointsUpdateError", str(story_points_result), "Story Points Update")
                else:
                    self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "update_story_points", "success")

                # Update status for subtasks
                if isinstance(subtasks_result, Exception):
                    response.add_error("SubtaskCreationError", str(subtasks_result), "Subtask Creation")
                    self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "create_sub_tasks", "failed", str(subtasks_result))
                    self.status_service.add_test_set_error(job_id, source_test_set_key, "SubtaskCreationError", str(subtasks_result), "Subtask Creation")
                else:
                    self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "create_sub_tasks", "success")

                # Update status for groups links
                if isinstance(groups_links_result, Exception):
                    response.add_error("GroupsLinksCreationError", str(groups_links_result), "Groups Links Creation")
                    self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "create_links", "failed", str(groups_links_result))
                    self.status_service.add_test_set_error(job_id, source_test_set_key, "GroupsLinksCreationError", str(groups_links_result), "Groups Links Creation")
                else:
                    self.status_service.update_test_set_stage_status(job_id, source_test_set_key, "create_links", "success")

                # Update status for media copy
                if isinstance(media_copy_result, Exception):
                    response.add_warning(str(media_copy_result), "Media Copy")
                    self.status_service.update_test_set_stage_status(
                        job_id, source_test_set_key, "copy_media", "failed", str(media_copy_result)
                    )
                else:
                    self.status_service.update_test_set_stage_status(
                        job_id, source_test_set_key, "copy_media", "success"
                    )

            except Exception as e:
                response.add_error("ParallelOperationError", str(e), "Parallel Operations")
                response.set_status(CopyOperationStatus.ERROR, "Failed to execute parallel operations")
                return response

            # Check if we have warnings but still succeeded
            if response.has_warnings() and not response.has_errors():
                response.set_status(CopyOperationStatus.WARNING, "Operation completed with warnings")
            else:
                response.set_status(CopyOperationStatus.SUCCESS, "Test set copied successfully")

            # Update overall test set creation status
            self.status_service.update_test_set_overall_status(job_id, source_test_set_key)

            # Log success metrics
            operation_time = time.time() - start_time
            response.operation_time = f"{operation_time:.2f}s"
            response.update_step("Completed", 100, f"Operation completed in {operation_time:.2f}s")

            # Use the new logging method
            self._log_operation_summary(response, operation_time)

            return response

        except Exception as e:
            # Handle unexpected errors
            operation_time = time.time() - start_time
            response.operation_time = f"{operation_time:.2f}s"
            response.add_error("UnexpectedError", str(e), response.current_step or "Unknown")
            response.set_status(CopyOperationStatus.ERROR, "Unexpected error occurred")

            # Update test set creation status
            self.status_service.add_test_set_error(job_id, request.source_test_set_key, "UnexpectedError", str(e))
            self.status_service.add_job_error(job_id, "UnexpectedError", str(e), request.source_test_set_key)

            # Use the new logging method for error cases too
            self._log_operation_summary(response, operation_time)
            return response

    async def copy_data_async(self, request: JiraCopyRequest) -> JiraCopyResponse:
        """
        Main entry point for single test set copying with comprehensive error handling.
        This method delegates to copy_data_async_with_job_tracking with a dummy job_id.

        Args:
            request: TestSetCopyRequest with all copy parameters

        Returns:
            TestSetCopyResponse with operation results
        """
        # Use the job tracking version with a dummy job_id for backward compatibility
        return await self.copy_data_async_with_job_tracking(request, "dummy_job_id")

    async def _update_story_points(self, test_set_key: str, jira_test_set_fields: JiraTestSetFields, response: JiraCopyResponse) -> Issue:
        """Update story points for the test set using source data with retry"""
        try:
            async def update_story_points_operation():
                """Async wrapper for updating story points."""
                issue = await sync_to_async(self.jira_service.issue)(test_set_key)
                story_points = jira_test_set_fields.customfield_10039
                await sync_to_async(issue.update)(fields={'customfield_10039': story_points})
                return issue

            issue = await retry_async_call(
                update_story_points_operation,
                max_attempts=3,
                min_wait=1.0,
                max_wait=15.0
            )

            story_points = jira_test_set_fields.customfield_10039
            response.update_step("Story Points Update", 80, f"Updated story points to {story_points}")
            return issue
        except Exception as e:
            response.add_error("StoryPointsUpdateError", str(e), "Story Points Update")
            raise

    async def _create_subtasks(self, parent_issue_key: str, jira_test_set_fields: JiraTestSetFields, response: JiraCopyResponse) -> List[Issue]:
        """Create subtasks for the test set using source subtask data"""
        try:
            created_subtasks = []
            source_subtasks = jira_test_set_fields.subtasks

            if not source_subtasks:
                response.update_step("Subtask Creation", 85, "No subtasks to create")
                return created_subtasks

            response.update_step("Subtask Creation", 85, f"Creating {len(source_subtasks)} subtasks")

            for i, subtask_data in enumerate(source_subtasks):
                try:
                    # Get the source subtask key
                    source_subtask_key = subtask_data.get('key')
                    if not source_subtask_key:
                        response.add_warning(f"Subtask {i + 1} has no key, skipping", "Subtask Creation")
                        continue

                    # Get source subtask fields using JiraTaskFields model
                    source_subtask_fields = await self.get_jira_task_fields_async(source_subtask_key)
                    if not source_subtask_fields:
                        response.add_warning(f"Could not retrieve fields for subtask {source_subtask_key}, skipping", "Subtask Creation")
                        continue

                    # Prepare subtask fields with parent set to new test set
                    subtask_fields = source_subtask_fields.to_dict()
                    subtask_fields['parent'] = {'key': parent_issue_key}

                    def handle_assignee(source_subtask_fields: JiraTaskFields, response: Optional[JiraCopyResponse] = None) -> dict | None:
                        if (source_subtask_fields.assignee and
                            isinstance(source_subtask_fields.assignee, dict) and
                                source_subtask_fields.assignee.get('active', False)):
                            return {'accountId': source_subtask_fields.assignee.get('accountId')}
                        else:
                            if response:
                                response.add_warning(f"Subtask {i + 1} has no active assignee, setting to Unassigned", "Subtask Creation")
                            return None
                    subtask_fields['assignee'] = handle_assignee(source_subtask_fields, response)

                    # Create the subtask with retry
                    async def create_subtask_operation():
                        """Async wrapper for creating subtask."""
                        subtask = await sync_to_async(self.jira_service.create_issue)(fields=subtask_fields)
                        await sync_to_async(subtask.update)(fields={'assignee': subtask_fields['assignee']})
                        return subtask

                    subtask = await retry_async_call(
                        create_subtask_operation,
                        max_attempts=3,
                        min_wait=1.0,
                        max_wait=15.0
                    )
                    created_subtasks.append(subtask)

                    response.update_step("Subtask Creation", 85 + (i + 1) * 5, f"Created subtask {subtask.key}")

                except Exception as e:
                    response.add_warning(f"Failed to create subtask {i + 1}: {str(e)}", "Subtask Creation")
                    continue

            response.update_step("Subtask Creation", 90, f"Successfully created {len(created_subtasks)} subtasks")
            return created_subtasks

        except Exception as e:
            response.add_error("SubtaskCreationError", str(e), "Subtask Creation")
            raise

    async def _create_groups_links(self, test_set_key: str, jira_test_set_fields: JiraTestSetFields, response: JiraCopyResponse) -> List[Response]:
        """Create groups links for the test set using source issue links data with parallel processing"""
        import asyncio

        try:
            source_issue_links = jira_test_set_fields.issueLinks

            # Filter for Groups links only
            groups_links = list(filter(lambda link: link.get('type_name') == 'Groups', source_issue_links))

            if not groups_links:
                response.update_step("Groups Links Creation", 95, "No Groups links to create")
                return []

            response.update_step("Groups Links Creation", 95, f"Creating {len(groups_links)} Groups links in parallel")

            # Create async tasks for parallel link creation with retry
            async def create_single_link(link_data: dict, index: int) -> tuple[Response | None, str | None]:
                """Create a single groups link with retry and return result with error info"""
                try:
                    # Get the linked issue key
                    linked_issue_key = link_data.get('key')
                    if not linked_issue_key:
                        return None, f"Groups link {index + 1} has no key, skipping"

                    # Create the groups link with retry
                    async def create_link_operation():
                        """Async wrapper for creating issue link."""
                        return await sync_to_async(self.jira_service.create_issue_link)(
                            type='Groups',
                            inwardIssue=test_set_key,
                            outwardIssue=linked_issue_key
                        )

                    link_response = await retry_async_call(
                        create_link_operation,
                        max_attempts=3,
                        min_wait=1.0,
                        max_wait=15.0
                    )

                    return link_response, None

                except Exception as e:
                    return None, f"Failed to create Groups link {index + 1}: {str(e)}"

            # Create all tasks
            tasks = [
                create_single_link(link_data, i)
                for i, link_data in enumerate(groups_links)
            ]

            # Execute all tasks in parallel
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            created_links = []
            successful_count = 0

            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    response.add_warning(f"Groups link {i + 1} failed with exception: {str(result)}", "Groups Links Creation")
                    continue

                link_response, error_msg = result
                if error_msg:
                    response.add_warning(error_msg, "Groups Links Creation")
                elif link_response:
                    created_links.append(link_response)
                    successful_count += 1

            response.update_step("Groups Links Creation", 100, f"Successfully created {successful_count}/{len(groups_links)} Groups links")
            return created_links

        except Exception as e:
            response.add_error("GroupsLinksCreationError", str(e), "Groups Links Creation")
            raise

    def _prepare_create_fields(self, source_test_set_key: str, jira_test_set_fields: JiraTestSetFields, target_version: dict, sprint_mapping: dict, response: JiraCopyResponse) -> Dict[str, Any]:
        """
        Prepare fields for test set creation with validation and warnings.

        ENHANCEMENT: Now includes ADF description to preserve rich text formatting.
        """
        prepared_fields = JiraTestSetFields()

        # Basic field mapping with validation
        if (jira_test_set_fields.assignee and
            isinstance(jira_test_set_fields.assignee, dict) and
                jira_test_set_fields.assignee.get('active', False)):
            prepared_fields.assignee = {'accountId': jira_test_set_fields.assignee.get('accountId')}
        else:
            prepared_fields.assignee = None
            if response:
                response.add_warning("No active assignee found in source test set, setting to Unassigned", "Field Preparation")

        # Copy ADF description fields for later processing
        if hasattr(jira_test_set_fields, 'description_adf') and jira_test_set_fields.description_adf:
            prepared_fields.description_adf = jira_test_set_fields.description_adf
            prepared_fields.description_text = jira_test_set_fields.description_text
        if jira_test_set_fields.description:
            prepared_fields.description = jira_test_set_fields.description

        if jira_test_set_fields.summary:
            prepared_fields.summary = jira_test_set_fields.summary
        else:
            if response:
                response.add_warning("No summary found in source test set, using default", "Field Preparation")
            prepared_fields.summary = f"Copy of {source_test_set_key}"

        # Required fields
        # use sprint mapping to get target sprint id

        prepared_fields.customfield_10020 = sprint_mapping.get(jira_test_set_fields.sprint) or list(sprint_mapping.values())[0]
        prepared_fields.customfield_10225['value'] = jira_test_set_fields.customfield_10225.get('value')
        prepared_fields.customfield_10422['name'] = target_version.get('name')
        prepared_fields.project['key'] = jira_test_set_fields.project.get('key')

        # Optional fields with validation
        if jira_test_set_fields.customfield_10423:
            prepared_fields.customfield_10423 = jira_test_set_fields.customfield_10423
        elif response:
            response.add_warning("Custom field 10423 not found in source test set", "Field Preparation")

        # Convert to dict for API call
        returned_fields = prepared_fields.to_dict()

        # Remove fields that shouldn't be in create request
        returned_fields.pop('customfield_10039', None)
        returned_fields.pop('issueLinks', None)
        returned_fields.pop('subtasks', None)
        returned_fields.pop('sprint', None)

        # === ADF Description handling ===
        # Remove the basic 'description' first (from to_dict)
        returned_fields.pop('description', None)

        # KEY CHANGE: Include description if ADF is available
        if hasattr(prepared_fields, 'description_adf') and prepared_fields.description_adf:
            # AFTER (safe create payload — media nodes stripped):
            returned_fields['description'] = rebuild_adf_with_media_mapping(prepared_fields.description_adf)
            logger.debug(f"ADF description stripped of media nodes for safe create on {source_test_set_key}")
        elif prepared_fields.description:
            # Fallback to JiraDescription model conversion
            if hasattr(prepared_fields.description, 'to_dict'):
                returned_fields['description'] = prepared_fields.description.to_dict()
            else:
                # No valid description - already popped above
                if response:
                    response.add_warning(
                        "Description format not compatible, skipping",
                        "Field Preparation"
                    )
        else:
            # No description - already popped above
            if response:
                response.add_warning("No description found in source test set", "Field Preparation")

        # Remove internal tracking fields
        returned_fields.pop('description_adf', None)
        returned_fields.pop('description_text', None)

        return returned_fields

    async def _create_test_set_copy_with_retry(self, prepared_fields: dict, response: JiraCopyResponse) -> Dict[str, Any]:
        """Create test set copy with retry mechanism and status updates."""
        max_retries = getattr(settings, 'JIRA_RETRY_ATTEMPTS', 3)

        async def create_issue_operation():
            """Async wrapper for creating issue."""
            return await sync_to_async(self.jira_service.create_issue)(fields=prepared_fields)

        try:
            response.update_step("Test Set Creation", 60, "Creating test set in Jira")

            # Use the consolidated retry utility
            new_issue = await retry_async_call(
                create_issue_operation,
                max_attempts=max_retries,
                min_wait=1.0,
                max_wait=30.0
            )

            logger.info(f"Test set created successfully: {new_issue.key}")
            response.update_step("Test Set Creation", 80, f"Test set {new_issue.key} created successfully")

            return {
                "key": new_issue.key,
                "id": new_issue.id,
                "url": f"{settings.JIRA_SERVER}/browse/{new_issue.key}"
            }

        except JIRAError as e:
            error_message = str(e)
            response.add_error("JIRAError", f"Test set creation failed after {max_retries} attempts: {error_message}", "Test Set Creation")
            logger.error(f"Test set creation failed after {max_retries} attempts")
            raise
        except Exception as e:
            error_message = str(e)
            response.add_error("CreationError", f"Test set creation failed: {error_message}", "Test Set Creation")
            logger.error(f"Test set creation failed: {error_message}")
            raise

    async def _copy_media_with_adf_update(
        self,
        source_issue_key: str,
        target_issue_key: str,
        adf_description: dict,
        response: JiraCopyResponse,
    ) -> Dict[str, Any]:
        """
        2nd-pass description pipeline (Option A):
        1. Extract media nodes from the original source ADF.
        2. Fetch source attachments.
        3. Resolve ADF UUID → Attachment mapping.
        4. Download each attachment; upload to target; resolve new UUID.
        5. Patch target description with re-mapped ADF (full, including new media IDs).

        The target issue was created with a media-stripped description (Step 3).
        This method replaces that with the complete description once media is migrated.

        Never raises. Per-attachment failures are logged as warnings.
        Returns summary dict: {total, succeeded, failed, mapping}.
        """
        try:
            media_nodes = extract_media_nodes(adf_description)
            if not media_nodes:
                logger.info(f"No media blocks in ADF for {source_issue_key}, skipping media copy.")
                return {}

            logger.info(f"Identified {len(media_nodes)} media blocks in ADF for {source_issue_key}.")

            source_attachments = await self._get_issue_attachments(source_issue_key)
            old_uuid_to_attachment = await self._map_media_uuids_to_attachments(
                source_attachments, media_nodes
            )
            logger.info(
                f"Resolved {len(old_uuid_to_attachment)}/{len(media_nodes)} "
                f"media UUIDs to attachments for {source_issue_key}."
            )

            transfer_results: List[MediaMappingResult] = await asyncio.gather(
                *[
                    self._transfer_single_attachment(uuid, att, target_issue_key)
                    for uuid, att in old_uuid_to_attachment.items()
                ]
            )

            old_to_new: Dict[str, str] = {
                r.old_media_id: r.new_media_id
                for r in transfer_results
                if r.status == "SUCCESS" and r.new_media_id
            }

            for r in transfer_results:
                if r.status == "FAILED":
                    logger.warning(
                        f"Failed to copy media '{r.filename}': {r.error_message}. "
                        "Proceeding with text-only description."
                    )
                    response.add_warning(
                        f"Media copy failed for '{r.filename}': {r.error_message}", "Media Copy"
                    )

            if old_to_new or len(transfer_results) > 0:
                new_adf = rebuild_adf_with_media_mapping(adf_description, old_to_new)
                await self._update_issue_description_adf(target_issue_key, new_adf)
                logger.info(
                    f"Patched ADF description on {target_issue_key} "
                    f"with {len(old_to_new)} new media IDs and stripped {len(transfer_results) - len(old_to_new)} failed IDs."
                )

            summary = {
                "total": len(media_nodes),
                "succeeded": len(old_to_new),
                "failed": len(transfer_results) - len(old_to_new),
                "mapping": old_to_new,
            }
            logger.info(f"Media copy complete for {target_issue_key}: {summary}")
            return summary

        except Exception as e:
            logger.error(f"Unexpected error in _copy_media_with_adf_update: {e}")
            response.add_warning(f"Media copy aborted unexpectedly: {e}", "Media Copy")
            return {}

    async def _get_issue_attachments(self, issue_key: str) -> List[Any]:
        """
        Fetch attachment objects from issue.fields.attachment.
        Returns [] on any failure.
        Uses retry_async_call with max_attempts=3.
        """
        try:
            async def _fetch():
                issue = await sync_to_async(self.jira_service.issue)(issue_key)
                return getattr(issue.fields, 'attachment', []) or []
            return await retry_async_call(_fetch, max_attempts=3, min_wait=1.0, max_wait=15.0)
        except Exception as e:
            logger.error(f"Failed to fetch attachments for {issue_key}: {e}")
            return []

    async def _resolve_attachment_media_uuid(self, attachment: Any) -> Optional[str]:
        """
        Follow attachment.content URL (no redirect) and extract Atlassian
        Media Service UUID from the Location header using regex:
            r'/file/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/'
        Returns None on any failure (network error, no Location header, UUID not found).
        Uses retry_async_call with max_attempts=2, max_wait=5.0.
        """
        try:
            async def _resolve():
                resp = await sync_to_async(self.jira_service._session.get)(
                    attachment.content, allow_redirects=False
                )
                location = resp.headers.get('Location', '')
                match = _MEDIA_UUID_RE.search(location)
                return match.group(1) if match else None
            return await retry_async_call(_resolve, max_attempts=2, min_wait=0.5, max_wait=5.0)
        except Exception as e:
            logger.debug(f"Could not resolve media UUID for attachment {attachment.id}: {e}")
            return None

    async def _map_media_uuids_to_attachments(
        self,
        attachments: List[Any],
        media_nodes: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Resolve media UUIDs for all attachments concurrently (asyncio.gather).
        Returns Dict[adf_media_uuid → Attachment] for UUIDs that appear in
        both the ADF media nodes and the resolved attachment list.
        Attachments whose UUID cannot be resolved are silently skipped.
        """
        target_uuids = {
            node.get('attrs', {}).get('id') for node in media_nodes
        } - {None}

        if not target_uuids or not attachments:
            return {}

        resolved = await asyncio.gather(
            *[self._resolve_attachment_media_uuid(att) for att in attachments],
            return_exceptions=True,
        )

        return {
            uuid: att
            for att, uuid in zip(attachments, resolved)
            if isinstance(uuid, str) and uuid in target_uuids
        }

    async def _transfer_single_attachment(
        self,
        old_uuid: str,
        attachment: Any,
        target_issue_key: str,
    ) -> MediaMappingResult:
        """
        Download attachment binary (retry, in-memory BytesIO).
        Upload to target_issue_key (retry).
        Resolve new media UUID from uploaded attachment.
        Returns MediaMappingResult with status="SUCCESS" or "FAILED".
        Never raises.
        """
        filename = getattr(attachment, 'filename', 'unknown')
        try:
            async def _download():
                resp = await sync_to_async(self.jira_service._session.get)(attachment.content)
                resp.raise_for_status()
                return resp.content

            content = await retry_async_call(_download, max_attempts=3, min_wait=1.0, max_wait=30.0)

            async def _upload():
                return await sync_to_async(self.jira_service.add_attachment)(
                    issue=target_issue_key,
                    attachment=io.BytesIO(content),
                    filename=filename,
                )

            new_attachment = await retry_async_call(_upload, max_attempts=3, min_wait=1.0, max_wait=30.0)
            new_uuid = await self._resolve_attachment_media_uuid(new_attachment)

            if new_uuid:
                return MediaMappingResult(
                    old_media_id=old_uuid, new_media_id=new_uuid,
                    filename=filename, status="SUCCESS",
                )
            return MediaMappingResult(
                old_media_id=old_uuid, filename=filename, status="FAILED",
                error_message="Uploaded but could not resolve new media UUID",
            )
        except Exception as e:
            return MediaMappingResult(
                old_media_id=old_uuid, filename=filename,
                status="FAILED", error_message=str(e),
            )

    async def _update_issue_description_adf(
        self,
        issue_key: str,
        new_adf: Dict[str, Any],
    ) -> None:
        """
        PATCH the description field of issue_key with new_adf via issue.update().
        Uses retry_async_call with max_attempts=3.
        Raises on final failure (caller handles).
        """
        async def _update():
            issue = await sync_to_async(self.jira_service.issue)(issue_key)
            await sync_to_async(issue.update)(fields={'description': new_adf})
        await retry_async_call(_update, max_attempts=3, min_wait=1.0, max_wait=30.0)

    def _log_operation_summary(self, response: JiraCopyResponse, operation_time: float):
        """Log a summary of the operation results."""
        status_emoji = {
            CopyOperationStatus.SUCCESS: "✅",
            CopyOperationStatus.WARNING: "⚠️",
            CopyOperationStatus.ERROR: "❌",
            CopyOperationStatus.PARTIAL_SUCCESS: "🔄"
        }

        emoji = status_emoji.get(response.status, "❓")
        logger.info(f"{emoji} Test set copy operation completed: {response.status.value} in {operation_time:.2f}s")

        if response.new_test_set_key:
            logger.info(f"📋 New test set created: {response.new_test_set_key}")

        if response.has_warnings():
            logger.warning(f"⚠️ Operation completed with {len(response.warnings)} warnings")
            for warning in response.warnings:
                logger.warning(f"  - {warning}")

        if response.has_errors():
            logger.error(f"❌ Operation failed with {len(response.errors)} errors")
            for error in response.errors:
                logger.error(f"  - {error.get('type', 'Unknown')}: {error.get('message', 'No message')}")


async def main():
    jira_copy_service = JiraOperationService()
    # issue = jira_copy_service.simple_create_issue()
    # issue = jira_copy_service.simple_update_issue(issue.key)
    # jira_copy_service.simple_create_subtasks(issue.key)
    # response = jira_copy_service.simple_create_groups_link(issue.key, "BV-2954")
    # print(response)
    all_sprints = jira_copy_service.get_sprints()
    all_versions = jira_copy_service.get_versions()
    print(all_sprints)
    print(all_versions)
    target_sprint = all_sprints[7]
    target_version = all_versions[13]
    await jira_copy_service.copy_data_async_with_job_tracking(
        job_id="1234567890",
        request=JiraCopyRequest(
            source_test_set_key="BCDA-2084",
            target_version={"id": target_version.get('id'), "name": target_version.get('name')},
            sprint_mapping={"None": target_sprint.get('id')}

        ))

if __name__ == "__main__":
    asyncio.run(main())
