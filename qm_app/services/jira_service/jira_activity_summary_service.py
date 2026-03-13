"""
Jira Activity Summary Service - Integration Layer with LLM Analysis

Service for orchestrating Jira activity fetching and LLM-powered summarization.
Implements Part 2 (Integration) and Part 3 (LLM Analysis) of the Jira Activity Summary feature.

Features:
- Integrates JiraFetchService for data fetching
- Supports optional progress callback for Celery task integration
- Generates per-user activity summaries using LLM
- Parallel processing with semaphore for concurrency control
- Separate LLM calls for non-customer and customer issues
- Token management with object-based batching
- Cost metrics tracking

Configuration:
    All settings are loaded from config/jira_service.yaml via JiraActivitySummaryConfig.

Usage:
    from qm_app.services.jira_service.jira_activity_summary_service import (
        JiraActivitySummaryService,
        get_jira_activity_summary_service
    )
    from qm_app.services.jira_service.models import (
        JiraActivitySummaryRequest,
        ProgressUpdate
    )

    # Create service
    service = JiraActivitySummaryService()

    # Define progress callback for Celery
    def progress_callback(update: ProgressUpdate) -> None:
        task.update_state(state=update.stage.value, meta=update.to_dict())

    # Generate summaries with progress tracking
    response = await service.summarize_activity_async(
        request=JiraActivitySummaryRequest(timezone='Asia/Shanghai'),
        on_progress=progress_callback
    )

    # Or use sync wrapper
    response = service.summarize_activity(request, on_progress=progress_callback)
"""

import asyncio
import logging
import time
from datetime import datetime
from typing import Optional, List, Tuple, Dict, Any

import tiktoken
from asgiref.sync import async_to_sync
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate

from qm_app.services.jira_service.jira_fetch_service import (
    JiraFetchService,
    get_jira_fetch_service
)
from qm_app.services.configuration_service import ConfigurationService, get_config_service
from qm_app.services.llm.llm_service import LLMService, get_llm_service
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    JiraIssueActivity,
    UserJiraActivity,
    UserActivitySummary,
    JiraActivitySummaryResponse,
    ProgressUpdate,
    OptionalProgressCallback
)
from qm_app.services.jira_service.models.jira_activity_config_models import (
    JiraActivitySummaryConfig,
)

logger = logging.getLogger(__name__)


class JiraActivitySummaryService:
    """
    Service for summarizing Jira activity within a time period.

    Integrates JiraFetchService for data fetching and LLMService for summarization.
    All fetching operations are async-first.

    Features (Part 3 - LLM Analysis):
    - Generates per-user activity summaries using LLM
    - Tracks cost metrics for LLM usage
    - Caches LLM responses via LLMService.async_cached_chain_invoke
    - Handles token limits with automatic batch splitting (configurable via YAML)
    - Prioritizes latest_update + user_comments over description
    - Parallel processing with semaphore for concurrency control

    Token Configuration (from config/jira_service.yaml):
    - max_input_tokens: Loaded from JiraActivityLLMConfig
    - safety_margin: Loaded from JiraActivityLLMConfig
    - prompt_overhead_tokens: Loaded from JiraActivityLLMConfig
    - effective_content_limit: Loaded from JiraActivityLLMConfig
    - max_concurrent_calls: Loaded from JiraActivityLLMConfig

    Example:
        >>> service = JiraActivitySummaryService()
        >>> request = JiraActivitySummaryRequest(timezone='Asia/Shanghai')
        >>> response = await service.summarize_activity_async(request)
        >>> print(f"Processed {response.total_users} users")
    """

    def __init__(
        self,
        fetch_service: Optional[JiraFetchService] = None,
        config_service: Optional[ConfigurationService] = None,
        llm_service: Optional[LLMService] = None
    ) -> None:
        """
        Initialize Jira Activity Summary Service.

        Args:
            fetch_service: JiraFetchService instance (default: singleton)
            config_service: ConfigurationService instance
            llm_service: LLMService instance (default: singleton)

        Configuration:
            Token limits are loaded from JiraActivitySummaryConfig.llm:
            - self._config.llm.max_input_tokens
            - self._config.llm.safety_margin
            - self._config.llm.prompt_overhead_tokens
            - self._config.llm.effective_content_limit
            - self._config.llm.max_concurrent_calls
        """
        self._config_service = config_service or get_config_service()
        self._config = JiraActivitySummaryConfig.from_config(self._config_service)

        # Use existing fetch service (singleton pattern)
        self._fetch_service = fetch_service or get_jira_fetch_service()

        # LLM service and tokenizer for Part 3 implementation
        self._llm_service = llm_service or get_llm_service()
        self._tokenizer = tiktoken.get_encoding("cl100k_base")

        logger.debug(
            f"JiraActivitySummaryService initialized with LLM support "
            f"(effective_content_limit={self._config.llm.effective_content_limit})"
        )

    # ========== Callback Helper ==========

    def _notify_progress(
        self,
        on_progress: OptionalProgressCallback,
        update: ProgressUpdate
    ) -> None:
        """
        Safely invoke progress callback if provided.

        Catches and logs any exceptions from the callback to prevent
        interrupting the main processing flow.

        Args:
            on_progress: Optional callback function
            update: Progress update to send
        """
        if on_progress is None:
            return

        try:
            on_progress(update)
        except Exception as e:
            logger.warning(f"Progress callback failed: {e}", exc_info=True)

    # ========== Public Methods (Async-First with Callback) ==========

    async def summarize_activity_async(
        self,
        request: JiraActivitySummaryRequest,
        on_progress: OptionalProgressCallback = None
    ) -> JiraActivitySummaryResponse:
        """
        Generate activity summaries for all users in the request.

        Main entry point for async activity summarization.
        Delegates fetching to JiraFetchService.

        Supports optional callback for progress tracking (Celery integration).

        Args:
            request: JiraActivitySummaryRequest with time range, users, timezone
            on_progress: Optional callback function for progress updates.
                         Signature: (update: ProgressUpdate) -> None
                         Used for Celery task state updates.

        Returns:
            JiraActivitySummaryResponse with per-user summaries and cost metrics

        Flow:
            1. Notify STARTED → on_progress
            2. Fetch activity for all users via JiraFetchService (async)
               → on_progress(FETCHING) per user
            3. Generate LLM summaries for each user's activity
               → on_progress(SUMMARIZING) per user
            4. Aggregate cost metrics
            5. Notify COMPLETED → on_progress
            6. Return JiraActivitySummaryResponse

        Example:
            # Celery task integration
            @shared_task(bind=True)
            def summarize_jira_activity_task(self, request_dict):
                def progress_callback(update: ProgressUpdate):
                    self.update_state(
                        state=update.stage.value,
                        meta=update.to_dict()
                    )

                service = JiraActivitySummaryService()
                request = JiraActivitySummaryRequest(**request_dict)
                return service.summarize_activity(request, on_progress=progress_callback)
        """
        total_users = len(request.user_list) if request.user_list else 0

        try:
            # Step 0: Notify start
            self._notify_progress(
                on_progress,
                ProgressUpdate.started(total_users, "Starting Jira activity summary")
            )

            # Step 1: Fetch all user activity (delegated to JiraFetchService)
            user_activities = await self._fetch_all_user_activity_async(
                request,
                on_progress=on_progress
            )

            # Step 2: Generate summaries with LLM
            user_summaries, cost_metrics = await self._generate_summaries_async(
                user_activities,
                on_progress=on_progress
            )

            # Step 3: Build response with cost metrics
            response = self._build_response(request, user_summaries, cost_metrics)

            # Step 4: Notify completion
            self._notify_progress(
                on_progress,
                ProgressUpdate.completed(
                    total_items=len(user_summaries),
                    metadata={
                        'total_non_customer': response.total_non_customer_issues,
                        'total_customer': response.total_customer_issues,
                    }
                )
            )

            return response

        except Exception as e:
            # Notify failure
            self._notify_progress(
                on_progress,
                ProgressUpdate.failed(str(e))
            )
            raise

    def summarize_activity(
        self,
        request: JiraActivitySummaryRequest,
        on_progress: OptionalProgressCallback = None
    ) -> JiraActivitySummaryResponse:
        """
        Synchronous wrapper for summarize_activity_async.

        Uses async_to_sync for sync context compatibility.
        Supports optional callback for progress tracking.

        Args:
            request: JiraActivitySummaryRequest with time range, users, timezone
            on_progress: Optional callback function for progress updates.

        Returns:
            JiraActivitySummaryResponse with per-user summaries and cost metrics
        """
        return async_to_sync(self.summarize_activity_async)(request, on_progress)

    # ========== Fetching Methods (Delegated to JiraFetchService) ==========

    async def _fetch_all_user_activity_async(
        self,
        request: JiraActivitySummaryRequest,
        on_progress: OptionalProgressCallback = None
    ) -> List[UserJiraActivity]:
        """
        Fetch activity for all users via JiraFetchService.

        Delegates to fetch_multiple_users_activity_async which handles:
        - Concurrency control via asyncio.Semaphore
        - Parallel JQL queries per user
        - Error handling per user

        Args:
            request: Request with time range and user list
            on_progress: Optional callback for progress updates

        Returns:
            List of UserJiraActivity for each user
        """
        # Note: Progress tracking during fetching is handled by notifying
        # after the batch completes. For more granular progress, JiraFetchService
        # would need to accept a callback parameter (future enhancement).

        return await self._fetch_service.fetch_multiple_users_activity_async(request)

    async def _fetch_single_user_activity_async(
        self,
        user_email: str,
        start_time: datetime,
        end_time: datetime,
        timezone: str = 'UTC'
    ) -> UserJiraActivity:
        """
        Fetch activity for a single user via JiraFetchService.

        Args:
            user_email: User's email address
            start_time: Start of time range
            end_time: End of time range
            timezone: Timezone for date formatting

        Returns:
            UserJiraActivity with issue details
        """
        return await self._fetch_service.fetch_user_activity_async(
            user_email=user_email,
            start_time=start_time,
            end_time=end_time,
            timezone=timezone
        )

    # ========== LLM Summary Generation (Part 3 Implementation) ==========

    async def _generate_summaries_async(
        self,
        user_activities: List[UserJiraActivity],
        on_progress: OptionalProgressCallback = None
    ) -> Tuple[List[UserActivitySummary], ActivitySummaryCostMetrics]:
        """
        Generate LLM summaries for all users' activities using parallel processing.

        Uses asyncio.gather() with semaphore for concurrent processing.

        Args:
            user_activities: List of fetched user activity
            on_progress: Optional callback for progress updates

        Returns:
            Tuple of (List of UserActivitySummary, aggregated ActivitySummaryCostMetrics)
        """
        total = len(user_activities)
        all_metrics = ActivitySummaryCostMetrics()

        # Use semaphore to limit concurrent LLM calls (configurable)
        max_concurrent = self._config.llm.max_concurrent_calls
        semaphore = asyncio.Semaphore(max_concurrent)

        # Track progress atomically
        progress_counter = {'current': 0}
        progress_lock = asyncio.Lock()

        async def process_user_with_semaphore(
            activity: UserJiraActivity
        ) -> Tuple[UserActivitySummary, ActivitySummaryCostMetrics]:
            """Process single user with semaphore control and progress tracking."""
            async with semaphore:
                # Update progress before processing
                async with progress_lock:
                    progress_counter['current'] += 1
                    current_idx = progress_counter['current']

                # Notify summarizing progress
                self._notify_progress(
                    on_progress,
                    ProgressUpdate.summarizing(
                        current_item=current_idx,
                        total_items=total,
                        current_user=activity.user_email
                    )
                )

                try:
                    summary, metrics = await self._generate_user_summary_async(activity)
                    return summary, metrics
                except Exception as e:
                    logger.error(f"LLM summarization failed for {activity.user_email}: {e}")
                    return UserActivitySummary.from_error(
                        user_email=activity.user_email,
                        error_message=str(e)
                    ), ActivitySummaryCostMetrics()

        # Process all users concurrently with semaphore limit
        tasks = [
            process_user_with_semaphore(activity)
            for activity in user_activities
        ]
        results = await asyncio.gather(*tasks, return_exceptions=False)

        # Aggregate results and metrics
        summaries = []
        for summary, metrics in results:
            summaries.append(summary)
            all_metrics.add_metrics(metrics)

        return summaries, all_metrics

    async def _generate_user_summary_async(
        self,
        user_activity: UserJiraActivity
    ) -> Tuple[UserActivitySummary, ActivitySummaryCostMetrics]:
        """
        Generate LLM summary for a single user's Jira activity.

        Processes non-customer and customer issues SEPARATELY with parallel LLM calls.
        Uses asyncio.gather() to run both summarizations concurrently.

        Focus: User's activity within the specified time range.

        Args:
            user_activity: UserJiraActivity with non-customer and customer issues

        Returns:
            Tuple of (UserActivitySummary, ActivitySummaryCostMetrics)
        """
        # Handle empty activity
        if user_activity.total_issues == 0:
            return UserActivitySummary.from_activity(
                activity=user_activity,
                summary="No activity found within the specified time range.",
                key_activities=[]
            ), ActivitySummaryCostMetrics()

        # Build separate prompt inputs for non-customer and customer issues
        base_context = {
            'user_email': user_activity.user_email,
            'user_name': user_activity.user_name or user_activity.user_email.split('@')[0],
            'start_time': user_activity.time_range[0],
            'end_time': user_activity.time_range[1],
        }

        # Prepare parallel LLM calls for non-customer and customer issues
        tasks = []
        task_types = []

        # Non-customer issues LLM call
        if user_activity.non_customer_count > 0:
            non_customer_input = self._build_category_prompt_input(
                user_activity.non_customer_issues,
                base_context,
                category_type='non_customer'
            )
            tasks.append(self._generate_category_summary_async(
                non_customer_input,
                category_type='non_customer'
            ))
            task_types.append('non_customer')

        # Customer issues LLM call
        if user_activity.customer_count > 0:
            customer_input = self._build_category_prompt_input(
                user_activity.customer_issues,
                base_context,
                category_type='customer'
            )
            tasks.append(self._generate_category_summary_async(
                customer_input,
                category_type='customer'
            ))
            task_types.append('customer')

        # Execute both LLM calls in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Aggregate results
        non_customer_summary = None
        customer_summary = None
        all_key_activities = []
        total_metrics = ActivitySummaryCostMetrics()
        errors = []

        for i, result in enumerate(results):
            task_type = task_types[i]

            if isinstance(result, Exception):
                logger.error(f"LLM {task_type} summary failed for {user_activity.user_email}: {result}")
                errors.append(f"{task_type}: {str(result)}")
                continue

            summary_text, key_activities, metrics = result
            total_metrics.add_metrics(metrics)
            all_key_activities.extend(key_activities)

            if task_type == 'non_customer':
                non_customer_summary = summary_text
            else:
                customer_summary = summary_text

        # Build final combined summary
        combined_summary = self._build_combined_summary(
            user_activity=user_activity,
            non_customer_summary=non_customer_summary,
            customer_summary=customer_summary
        )

        # Deduplicate and limit key activities
        unique_activities = list(dict.fromkeys(all_key_activities))[:5]

        return UserActivitySummary(
            user_email=user_activity.user_email,
            user_name=user_activity.user_name,
            time_range=user_activity.time_range,
            non_customer_count=user_activity.non_customer_count,
            customer_count=user_activity.customer_count,
            rca_customer_count=user_activity.rca_customer_count,
            rca_non_customer_count=user_activity.rca_non_customer_count,
            processed_customer_count=user_activity.processed_customer_count,
            reported_issue_count=user_activity.reported_issue_count,
            closed_issue_count=user_activity.closed_issue_count,
            summary=combined_summary,
            key_activities=tuple(unique_activities),
            non_customer_summary=non_customer_summary,
            customer_summary=customer_summary,
            success=len(errors) == 0,
            error_message='; '.join(errors) if errors else None,
            issues=[user_activity]
        ), total_metrics

    def _build_category_prompt_input(
        self,
        issues: Tuple[JiraIssueActivity, ...],
        base_context: Dict[str, Any],
        category_type: str
    ) -> Dict[str, Any]:
        """
        Build prompt input for a specific category of issues.

        IMPORTANT: This method converts JiraIssueActivity objects to text
        at the final step of prompt construction. This ensures object-based
        batching works correctly without data corruption.

        Args:
            issues: Tuple of JiraIssueActivity for this category
            base_context: Common context (user info, time range)
            category_type: 'non_customer' or 'customer'

        Returns:
            Dict suitable for prompt template injection, with 'issues' tuple preserved
        """
        # Convert issues to LLM context text (ONLY done at prompt construction time)
        issue_lines = [issue.to_llm_context() for issue in issues]

        # Count RCA issues for this category
        rca_count = len([
            issue for issue in issues
            if issue.latest_update and "RCA" in issue.latest_update.upper()
        ])

        # Count closed issues for this category
        closed_count = len([issue for issue in issues if issue.is_closed])

        return {
            **base_context,
            'category_type': category_type,
            'issue_count': len(issues),
            'issues': issues,  # Preserve original objects for potential re-batching
            'issues_text': '\n\n'.join(issue_lines) if issue_lines else f'No {category_type.replace("_", " ")} issues.',
            'rca_count': rca_count,
            'closed_count': closed_count,
        }

    async def _generate_category_summary_async(
        self,
        prompt_input: Dict[str, Any],
        category_type: str
    ) -> Tuple[str, List[str], ActivitySummaryCostMetrics]:
        """
        Generate LLM summary for a specific category of issues.

        Uses OBJECT-BASED BATCHING: When token limit is exceeded, this method
        splits by JiraIssueActivity objects (not text), ensuring data integrity.
        Text conversion via to_llm_context() only happens at final prompt construction.

        Args:
            prompt_input: Prompt input dict for this category (contains 'issues' tuple)
            category_type: 'non_customer' or 'customer'

        Returns:
            Tuple of (summary_text, key_activities, metrics)
        """
        start_time = time.time()

        # Check token limit using the already-constructed text
        content_text = prompt_input['issues_text']
        token_count = self._count_tokens(content_text)
        effective_limit = self._config.llm.effective_content_limit

        if token_count > effective_limit:
            # Handle large category using OBJECT-BASED batching
            # Pass the original issues tuple (not text) to preserve data integrity
            issues = prompt_input.get('issues', ())
            return await self._generate_batched_category_summary_async(
                issues=issues,
                base_context={k: v for k, v in prompt_input.items() if k not in ('issues', 'issues_text', 'issue_count')},
                category_type=category_type,
                effective_limit=effective_limit
            )

        # Select appropriate template based on category
        template_name = f'jira-activity-{category_type.replace("_", "-")}-summary'

        # Load prompt template
        prompt = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='jira_activity_summary.yaml',
            template_name=template_name,
            context=prompt_input
        )

        # Build chain
        llm = self._llm_service.get_llm()
        parser = JsonOutputParser()
        chain = ChatPromptTemplate.from_template("{prompt}") | llm | parser

        # Invoke with caching
        result = await self._llm_service.async_cached_chain_invoke(
            chain=chain,
            input_data={"prompt": prompt},
            cache_prefix=f"jira_activity_{category_type}_summary",
            ttl=self._config.llm.cache_ttl_seconds
        )

        elapsed_ms = int((time.time() - start_time) * 1000)

        # Parse response
        llm_output = result if isinstance(result, dict) else {}
        summary_text = llm_output.get('summary', '')
        key_activities = llm_output.get('key_activities', [])

        # Build metrics
        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=self._count_tokens(prompt),
            completion_tokens=self._count_tokens(str(result)),
            total_tokens=self._count_tokens(prompt) + self._count_tokens(str(result)),
            llm_calls_count=1,
            response_time_total_ms=elapsed_ms,
            model_used=self._config.llm.model
        )

        return summary_text, key_activities, metrics

    def _build_combined_summary(
        self,
        user_activity: UserJiraActivity,
        non_customer_summary: Optional[str],
        customer_summary: Optional[str]
    ) -> str:
        """
        Build a combined summary from non-customer and customer summaries.

        Args:
            user_activity: Original activity data
            non_customer_summary: Summary of non-customer work
            customer_summary: Summary of customer work

        Returns:
            Combined natural language summary
        """
        parts = []

        if non_customer_summary:
            parts.append(f"Internal defects: {non_customer_summary}")

        if customer_summary:
            parts.append(f"Customer issues: {customer_summary}")

        if not parts:
            return "No activity summary available."

        # Create a combined summary with issue counts
        header = f"During the period, {user_activity.user_name or user_activity.user_email} "
        header += f"worked on {user_activity.total_issues} issue(s) "
        header += f"({user_activity.non_customer_count} internal, {user_activity.customer_count} customer). "

        return header + " ".join(parts)

    # ========== Batching Methods (Object-Based) ==========

    async def _generate_batched_category_summary_async(
        self,
        issues: Tuple[JiraIssueActivity, ...],
        base_context: Dict[str, Any],
        category_type: str,
        effective_limit: int
    ) -> Tuple[str, List[str], ActivitySummaryCostMetrics]:
        """
        Generate category summary when issues exceed token limit.

        OBJECT-BASED BATCHING: This method splits by JiraIssueActivity objects,
        NOT by text. This ensures data integrity even if issue content contains
        newlines or other delimiters.

        Flow:
        1. Split issues tuple into batches of objects (based on token count)
        2. For each batch, convert objects to text (to_llm_context) at prompt construction
        3. Generate summary for each batch
        4. Merge batch summaries with another LLM call

        Args:
            issues: Tuple of JiraIssueActivity objects to batch
            base_context: Common context (user info, time range)
            category_type: 'non_customer' or 'customer'
            effective_limit: Max tokens per batch

        Returns:
            Tuple of (summary_text, key_activities, aggregated metrics)
        """
        # OBJECT-BASED BATCHING: Split issues into batches by object, not text
        issue_batches = self._split_issues_into_batches(issues, effective_limit)

        batch_tasks = []
        for i, batch_issues in enumerate(issue_batches):
            # Convert batch of objects to prompt input (text conversion happens here)
            batch_input = self._build_category_prompt_input(
                issues=batch_issues,
                base_context=base_context,
                category_type=category_type
            )
            batch_input['batch_index'] = i
            batch_input['total_batches'] = len(issue_batches)

            batch_tasks.append(self._generate_category_batch_summary_async(
                batch_input, category_type
            ))

        # Process batches in parallel
        batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

        # Aggregate batch results
        all_summaries = []
        all_key_activities = []
        total_metrics = ActivitySummaryCostMetrics()

        for i, result in enumerate(batch_results):
            if isinstance(result, Exception):
                logger.error(f"Batch {i + 1} failed for {category_type}: {result}")
                continue

            summary, activities, metrics = result
            all_summaries.append(f"Batch {i + 1}: {summary}")
            all_key_activities.extend(activities)
            total_metrics.add_metrics(metrics)

        # If we have multiple batches, merge them with another LLM call
        if len(issue_batches) > 1 and all_summaries:
            merged_summary, merged_activities, merge_metrics = await self._merge_category_batches_async(
                base_context, category_type, all_summaries, all_key_activities
            )
            total_metrics.add_metrics(merge_metrics)
            return merged_summary, merged_activities, total_metrics
        elif all_summaries:
            # Single batch, just return its result
            return all_summaries[0].replace("Batch 1: ", ""), all_key_activities, total_metrics
        else:
            return f"No {category_type} activity summary available.", [], total_metrics

    def _split_issues_into_batches(
        self,
        issues: Tuple[JiraIssueActivity, ...],
        effective_limit: int
    ) -> List[Tuple[JiraIssueActivity, ...]]:
        """
        Split issues into batches based on token count.

        OBJECT-BASED BATCHING: Iterates through JiraIssueActivity objects,
        sums their token counts (via to_llm_context()), and creates batches
        of objects. Text conversion only happens when building the final prompt.

        This approach ensures data integrity by never splitting text at
        arbitrary boundaries (like \\n\\n) that may appear within issue content.

        Args:
            issues: Tuple of JiraIssueActivity objects
            effective_limit: Max tokens per batch

        Returns:
            List of issue tuples, each representing a batch
        """
        if not issues:
            return []

        batches = []
        current_batch = []
        current_tokens = 0

        for issue in issues:
            # Count tokens for this issue's LLM context
            issue_text = issue.to_llm_context()
            issue_tokens = self._count_tokens(issue_text)

            # Check if adding this issue would exceed the limit
            if current_tokens + issue_tokens > effective_limit and current_batch:
                # Save current batch and start a new one
                batches.append(tuple(current_batch))
                current_batch = [issue]
                current_tokens = issue_tokens
            else:
                # Add issue to current batch
                current_batch.append(issue)
                current_tokens += issue_tokens

        # Don't forget the last batch
        if current_batch:
            batches.append(tuple(current_batch))

        return batches

    async def _generate_category_batch_summary_async(
        self,
        batch_input: Dict[str, Any],
        category_type: str
    ) -> Tuple[str, List[str], ActivitySummaryCostMetrics]:
        """Generate summary for a single batch of category issues."""
        start_time = time.time()

        template_name = f'jira-activity-{category_type.replace("_", "-")}-summary-batch'

        prompt = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='jira_activity_summary.yaml',
            template_name=template_name,
            context=batch_input
        )

        llm = self._llm_service.get_llm()
        parser = JsonOutputParser()
        chain = ChatPromptTemplate.from_template("{prompt}") | llm | parser

        result = await self._llm_service.async_cached_chain_invoke(
            chain=chain,
            input_data={"prompt": prompt},
            cache_prefix=f"jira_activity_{category_type}_batch",
            ttl=self._config.llm.cache_ttl_seconds
        )

        elapsed_ms = int((time.time() - start_time) * 1000)

        llm_output = result if isinstance(result, dict) else {}
        summary = llm_output.get('summary', '')
        activities = llm_output.get('key_activities', [])

        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=self._count_tokens(prompt),
            completion_tokens=self._count_tokens(str(result)),
            total_tokens=self._count_tokens(prompt) + self._count_tokens(str(result)),
            llm_calls_count=1,
            response_time_total_ms=elapsed_ms,
            model_used=self._config.llm.model
        )

        return summary, activities, metrics

    async def _merge_category_batches_async(
        self,
        base_context: Dict[str, Any],
        category_type: str,
        batch_summaries: List[str],
        all_key_activities: List[str]
    ) -> Tuple[str, List[str], ActivitySummaryCostMetrics]:
        """Merge multiple batch summaries into a single category summary."""
        start_time = time.time()

        merge_input = {
            **base_context,
            'category_type': category_type.replace('_', ' '),
            'batch_summaries': '\n\n'.join(batch_summaries),
            'all_key_activities': all_key_activities,
            'total_batches': len(batch_summaries)
        }

        prompt = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='jira_activity_summary.yaml',
            template_name='jira-activity-category-aggregate',
            context=merge_input
        )

        llm = self._llm_service.get_llm()
        parser = JsonOutputParser()
        chain = ChatPromptTemplate.from_template("{prompt}") | llm | parser

        result = await self._llm_service.async_cached_chain_invoke(
            chain=chain,
            input_data={"prompt": prompt},
            cache_prefix=f"jira_activity_{category_type}_merge",
            ttl=self._config.llm.cache_ttl_seconds
        )

        elapsed_ms = int((time.time() - start_time) * 1000)

        llm_output = result if isinstance(result, dict) else {}
        summary = llm_output.get('summary', '')
        activities = llm_output.get('key_activities', [])

        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=self._count_tokens(prompt),
            completion_tokens=self._count_tokens(str(result)),
            total_tokens=self._count_tokens(prompt) + self._count_tokens(str(result)),
            llm_calls_count=1,
            response_time_total_ms=elapsed_ms,
            model_used=self._config.llm.model
        )

        return summary, activities, metrics

    # ========== Token Management ==========

    def _count_tokens(self, text: str) -> int:
        """
        Count tokens using tiktoken cl100k_base encoding.

        Args:
            text: Text to count tokens for

        Returns:
            Token count
        """
        if not text:
            return 0
        return len(self._tokenizer.encode(text))

    # ========== Helper Methods ==========

    def _build_activity_prompt_input(self, activity: UserJiraActivity) -> Dict[str, Any]:
        """
        Build prompt input for a user's activity (legacy method for compatibility).

        Args:
            activity: UserJiraActivity to format

        Returns:
            Dict with formatted input for prompt template
        """
        non_customer_lines = [issue.to_llm_context() for issue in activity.non_customer_issues]
        customer_lines = [issue.to_llm_context() for issue in activity.customer_issues]

        return {
            'user_email': activity.user_email,
            'user_name': activity.user_name or activity.user_email.split('@')[0],
            'start_time': activity.time_range[0],
            'end_time': activity.time_range[1],
            'non_customer_count': activity.non_customer_count,
            'customer_count': activity.customer_count,
            'non_customer_issues_text': '\n\n'.join(non_customer_lines) if non_customer_lines else 'No non-customer issues.',
            'customer_issues_text': '\n\n'.join(customer_lines) if customer_lines else 'No customer issues.',
            'rca_count': activity.rca_customer_count + activity.rca_non_customer_count,
            'closed_count': activity.closed_issue_count,
        }

    def _parse_llm_summary_response(
        self,
        activity: UserJiraActivity,
        llm_response: Dict[str, Any]
    ) -> UserActivitySummary:
        """
        Parse LLM response into UserActivitySummary (legacy method for compatibility).

        Args:
            activity: Original activity data
            llm_response: Parsed LLM JSON response

        Returns:
            UserActivitySummary with counts from activity, summary from LLM
        """
        return UserActivitySummary(
            user_email=activity.user_email,
            user_name=activity.user_name,
            time_range=activity.time_range,
            non_customer_count=activity.non_customer_count,
            customer_count=activity.customer_count,
            rca_customer_count=activity.rca_customer_count,
            rca_non_customer_count=activity.rca_non_customer_count,
            processed_customer_count=activity.processed_customer_count,
            reported_issue_count=activity.reported_issue_count,
            closed_issue_count=activity.closed_issue_count,
            summary=llm_response.get('summary', ''),
            key_activities=tuple(llm_response.get('key_activities', [])),
            non_customer_summary=llm_response.get('non_customer_summary'),
            customer_summary=llm_response.get('customer_summary'),
            success=True,
            issues=[activity]
        )

    def _aggregate_cost_metrics(
        self,
        metrics_list: List[ActivitySummaryCostMetrics]
    ) -> ActivitySummaryCostMetrics:
        """
        Aggregate multiple cost metrics into a single summary.

        Args:
            metrics_list: List of individual cost metrics

        Returns:
            Aggregated ActivitySummaryCostMetrics
        """
        result = ActivitySummaryCostMetrics()
        for m in metrics_list:
            result.add_metrics(m)
        return result

    def _build_response(
        self,
        request: JiraActivitySummaryRequest,
        user_summaries: List[UserActivitySummary],
        cost_metrics: Optional[ActivitySummaryCostMetrics] = None
    ) -> JiraActivitySummaryResponse:
        """
        Build final response from user summaries.

        Args:
            request: Original request
            user_summaries: List of generated summaries
            cost_metrics: Optional aggregated cost metrics

        Returns:
            JiraActivitySummaryResponse with aggregated data
        """
        return JiraActivitySummaryResponse.from_summaries(
            request=request,
            user_summaries=user_summaries,
            cost_metrics=cost_metrics or ActivitySummaryCostMetrics()
        )


# Factory function for singleton access
_summary_service_instance: Optional[JiraActivitySummaryService] = None


def get_jira_activity_summary_service() -> JiraActivitySummaryService:
    """
    Get singleton instance of JiraActivitySummaryService.

    Returns:
        JiraActivitySummaryService singleton instance
    """
    global _summary_service_instance
    if _summary_service_instance is None:
        _summary_service_instance = JiraActivitySummaryService()
    return _summary_service_instance
