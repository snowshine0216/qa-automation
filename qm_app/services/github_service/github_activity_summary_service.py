"""
GitHub Activity Summary Service

Service for summarizing GitHub activity (commits, PRs) within a time period
for specified users and repositories. Uses LLM to generate per-user summaries.

See design doc: docs/GITHUB_ACTIVITY_SUMMARY_DESIGN.md
"""

import asyncio
import time
from datetime import datetime, timedelta  # noqa: F401 - used in implementation
from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path
import sys

# Timezone support
try:
    from zoneinfo import ZoneInfo  # Python 3.9+
except ImportError:
    from backports.zoneinfo import ZoneInfo  # type: ignore  # noqa: F401

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[3]))

from qm_app.services.github_service.github_base_service import GitHubBaseService
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubActivitySummaryRequest,
    GitHubActivitySummaryResponse,
    UserActivitySummary,
    ActivitySummaryCostMetrics
)
from qm_app.services.github_service.models.models import UserActivityData, ActivityFetchRequest
from qm_app.services.github_service.models.llm_summarization_models import (
    GitHubSummaryLLMConfig,
    GitHubSummaryBatchingConfig,
    GitHubSummaryFileChangesConfig,
    GitHubSummaryPromptConfig,
    GitHubSummaryGeneralConfig,
    LLMSummarizationRequest,
    BatchSummarizationContext,
    SummarizationStage,
    SummarizationProgress,
    ProgressCallback,
)
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.team_owner.team_owner_service import TeamOwnerService, get_team_owner_service
from qm_app.services.configuration_service import ConfigurationService, get_config_service
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService
from qm_app.utils.logger import app_logger as logger
from qm_app.utils.timezone_utils import convert_time_range_to_utc


# Configuration is now loaded from github_service.yaml via models in llm_summarization_models.py


class GitHubActivitySummaryService(GitHubBaseService):
    """
    Service for summarizing GitHub activity within a time period.

    Inherits from GitHubBaseService for GitHub API access.

    Features:
    - Fetches commits and PRs for specified users and repos
    - Generates per-user activity summaries using LLM
    - Tracks cost metrics for LLM usage
    - Supports async batch processing
    - Handles large activity with automatic batch splitting (item-based)

    Configuration loaded from: config/github_service.yaml

    Example:
        >>> service = GitHubActivitySummaryService()
        >>> request = GitHubActivitySummaryRequest(
        ...     start_time=datetime(2026, 1, 1),
        ...     end_time=datetime(2026, 1, 7)
        ... )
        >>> response = await service.summarize_activity_async(request)
        >>> print(response.to_json())
    """

    def __new__(cls, *args, **kwargs):
        """
        Override __new__ to accept arguments that will be passed to __init__.
        The parent Singleton __new__ doesn't accept arguments.
        """
        return super().__new__(cls)

    def __init__(
        self,
        pr_service: Optional[GitHubPRService] = None,
        llm_service: Optional[LLMService] = None,
        team_owner_service: Optional[TeamOwnerService] = None,
        config_service: Optional[ConfigurationService] = None
    ) -> None:
        """
        Initialize GitHub Activity Summary Service.

        Args:
            pr_service: Optional GitHubPRService instance (for fetching)
            llm_service: Optional LLMService instance (default: creates new one)
            team_owner_service: Optional TeamOwnerService instance
            config_service: Optional ConfigurationService instance

        Note:
            - Loads configuration from config/github_service.yaml
            - Uses Jinja2PromptTemplateService (classmethod API) for prompt rendering
            - Uses LLMService.tokenizer for token counting if needed
        """
        # Initialize parent service for GitHub API access
        super().__init__()

        # Store injected services (or None to use singletons later)
        self._pr_service = pr_service or GitHubPRService()
        self._llm_service = llm_service or LLMService()
        self._team_owner_service = team_owner_service
        self._config_service = config_service or get_config_service()

        # Load configuration from github_service.yaml
        self._llm_config = GitHubSummaryLLMConfig.from_config(self._config_service)
        self._batching_config = GitHubSummaryBatchingConfig.from_config(self._config_service)
        self._file_changes_config = GitHubSummaryFileChangesConfig.from_config(self._config_service)
        self._prompt_config = GitHubSummaryPromptConfig.from_config(self._config_service)
        self._general_config = GitHubSummaryGeneralConfig.from_config(self._config_service)

        # Semaphore for concurrency control
        self._semaphore = asyncio.Semaphore(self._general_config.concurrency_limit)

        logger.debug("GitHubActivitySummaryService initialized")

    # ========================================================================
    # PUBLIC METHODS
    # ========================================================================

    async def summarize_activity_async(
        self,
        request: GitHubActivitySummaryRequest,
        progress_callback: Optional[ProgressCallback] = None
    ) -> GitHubActivitySummaryResponse:
        """
        Generate activity summaries for all users in the request.

        Main entry point for async activity summarization.
        Orchestrates data fetching (Part 1) and LLM analysis (Part 2).

        Args:
            request: GitHubActivitySummaryRequest with time range, users, repos
            progress_callback: Optional callback for progress updates.
                               Called at each stage with SummarizationProgress.
                               Useful for:
                               - Celery task.update_state()
                               - Django cache updates for polling
                               - WebSocket notifications
                               - CLI progress display

        Returns:
            GitHubActivitySummaryResponse with per-user summaries and cost metrics

        Raises:
            ValueError: If request parameters are invalid

        CRITICAL:
            Implementation uses a Semaphore (max 5) when processing users in parallel
            to avoid excessive memory usage from raw file patches.
        """
        # Report initialization
        self._report_progress(progress_callback, SummarizationProgress(
            stage=SummarizationStage.INITIALIZING,
            message="Initializing activity summarization...",
            percent_complete=0.0
        ))

        try:
            # 1. Resolve request parameters (apply defaults)
            start_time, end_time, user_list = self._resolve_request_params(request)

            # Convert time range to UTC for consistent API querying
            start_time_utc, end_time_utc = convert_time_range_to_utc(
                start_time, end_time, request.timezone
            )

            time_range = (start_time.isoformat(), end_time.isoformat())
            total_users = len(user_list)

            logger.info(
                f"Starting activity summarization for {total_users} users "
                f"from {start_time_utc.isoformat()} to {end_time_utc.isoformat()} (UTC)"
            )

            # 2. Process each user with concurrency control
            user_summaries: List[UserActivitySummary] = []
            all_metrics: List[ActivitySummaryCostMetrics] = []
            errors: List[str] = []

            for idx, github_user in enumerate(user_list):
                async with self._semaphore:
                    try:
                        # Report fetching progress
                        self._report_progress(progress_callback, SummarizationProgress(
                            stage=SummarizationStage.FETCHING_ACTIVITY,
                            current_user=github_user,
                            current_user_index=idx,
                            total_users=total_users,
                            message=f"Fetching activity for {github_user}...",
                            percent_complete=(idx / total_users) * 50
                        ))

                        # Fetch user's repos and activity (using UTC times)
                        repos = request.repos or self._get_repos_for_user(github_user)
                        activity_data = await self._fetch_user_activity(
                            github_user, repos, start_time_utc, end_time_utc
                        )

                        # Get user info
                        name, email = self._get_user_info(github_user)

                        # Build summarization request
                        summarization_request = LLMSummarizationRequest.from_user_activity(
                            github_user=github_user,
                            user_activity=activity_data,
                            time_range=time_range,
                            timezone=request.timezone,
                            name=name,
                            email=email
                        )

                        # Report summary generation progress
                        self._report_progress(progress_callback, SummarizationProgress(
                            stage=SummarizationStage.GENERATING_SUMMARY,
                            current_user=github_user,
                            current_user_index=idx,
                            total_users=total_users,
                            message=f"Generating summary for {github_user}...",
                            percent_complete=50 + (idx / total_users) * 40
                        ))

                        # Generate LLM summary
                        summary, metrics = await self._generate_user_summary_async(
                            summarization_request, progress_callback
                        )
                        user_summaries.append(summary)
                        all_metrics.append(metrics)

                    except Exception as e:
                        error_msg = f"Error processing {github_user}: {str(e)}"
                        logger.error(error_msg)
                        errors.append(error_msg)
                        user_summaries.append(UserActivitySummary.from_error(github_user, str(e)))
                        all_metrics.append(ActivitySummaryCostMetrics.empty())

            # 3. Aggregate cost metrics
            self._report_progress(progress_callback, SummarizationProgress(
                stage=SummarizationStage.AGGREGATING,
                message="Aggregating results...",
                percent_complete=95
            ))

            aggregated_metrics = self._aggregate_cost_metrics(all_metrics)

            # 4. Build response
            response = GitHubActivitySummaryResponse.from_summaries(
                request=request,
                user_summaries=user_summaries,
                cost_metrics=aggregated_metrics
            )

            # Report completion
            self._report_progress(progress_callback, SummarizationProgress(
                stage=SummarizationStage.COMPLETED,
                message="Activity summarization completed",
                percent_complete=100
            ))

            logger.info(
                f"Completed activity summarization: "
                f"{response.total_users} users, {response.total_commits} commits, "
                f"{response.total_prs} PRs, ${aggregated_metrics.estimated_cost_usd:.6f} cost"
            )

            return response

        except Exception as e:
            # Report failure
            self._report_progress(progress_callback, SummarizationProgress(
                stage=SummarizationStage.FAILED,
                message=f"Summarization failed: {str(e)}",
                percent_complete=0
            ))
            raise

    def summarize_activity(
        self,
        request: GitHubActivitySummaryRequest,
        progress_callback: Optional[ProgressCallback] = None
    ) -> GitHubActivitySummaryResponse:
        """
        Synchronous wrapper for summarize_activity_async.

        Args:
            request: GitHubActivitySummaryRequest with time range, users, repos
            progress_callback: Optional callback for progress updates

        Returns:
            GitHubActivitySummaryResponse with per-user summaries and cost metrics
        """
        return asyncio.run(self.summarize_activity_async(request, progress_callback))

    # ========================================================================
    # CONFIGURATION LOADING
    # ========================================================================

    def _get_default_users(self) -> List[str]:
        """
        Load default GitHub usernames from team_owner.yaml.

        Reads the `github_user` field from each team owner entry.
        Uses TeamOwnerService to load team owners.

        Returns:
            List of GitHub usernames (non-empty values only)

        Example config entry:
            - name: "Xue, Yin"
              email: "xuyin@microstrategy.com"
              github_user: "xuyin_mstr"
        """
        # Get TeamOwnerService instance (use injected or singleton)
        team_owner_service = self._team_owner_service or get_team_owner_service()

        # Load all team owners from team_owner.yaml
        all_owners = team_owner_service.get_all_owners()

        # Extract github_user from each owner, filtering out None/empty values
        github_users = [
            owner.github_user
            for owner in all_owners
            if owner.github_user  # Filter out None and empty strings
        ]

        logger.debug(f"Loaded {len(github_users)} GitHub users from team_owner.yaml")
        return github_users

    def _get_default_repos(self) -> List[str]:
        """
        Load default repositories from auto_approve.yaml.

        Reads the `auto_approve_repos` list using ConfigurationService.

        Returns:
            List of repo names in "owner/repo" format

        Example config:
            auto_approve_repos:
              - "mstr-tech/Yati"
              - "mstr-kiai/web-dossier"
        """
        config_service = self._config_service or get_config_service()
        auto_approve_config = config_service.get_config('auto_approve')
        repos = auto_approve_config.get('auto_approve_repos', [])
        logger.debug(f"Loaded {len(repos)} repos from auto_approve.yaml")
        return repos

    def _get_repos_for_user(self, github_user: str) -> List[str]:
        """
        Get repositories assigned to a GitHub user from team_owner.yaml.

        Uses TeamOwnerService.get_repos_for_owner() for lookup.
        Falls back to _get_default_repos() if no repos assigned.

        Args:
            github_user: GitHub username to look up

        Returns:
            List of repository names in 'org/repo' format
        """
        team_owner_service = self._team_owner_service or get_team_owner_service()

        # Try to get user-specific repos
        repos = team_owner_service.get_repos_for_owner(github_user)

        if repos:
            logger.debug(f"Found {len(repos)} repos for user {github_user} from team_owner.yaml")
            return repos

        # Fallback to global repos if user has no assigned repos
        logger.debug(f"No repos assigned to {github_user}, falling back to auto_approve.yaml")
        return self._get_default_repos()

    def _resolve_request_params(
        self,
        request: GitHubActivitySummaryRequest
    ) -> Tuple[datetime, datetime, List[str]]:
        """
        Resolve request parameters, applying defaults where needed.

        - If start_time is None: defaults to today 00:00:00 in request.timezone
        - If end_time is None: defaults to today 23:59:59 in request.timezone
        - If user_list is None: loads from team_owner.yaml
        - Timezone defaults to config value or 'UTC' (configurable in request)

        Note: Repository list is now resolved per-user via _get_repos_for_user().

        Args:
            request: The request to resolve

        Returns:
            Tuple of (start_time, end_time, user_list)

        Raises:
            ValueError: If end_time is before start_time
            ValueError: If timezone is invalid
        """
        # Parse timezone
        try:
            tz = ZoneInfo(request.timezone)
        except Exception as e:
            raise ValueError(f"Invalid timezone '{request.timezone}': {e}")

        # Get today's date in the specified timezone
        today = datetime.now(tz).date()

        # Resolve time range with timezone awareness
        start_time = request.start_time or datetime.combine(
            today, datetime.min.time()
        ).replace(tzinfo=tz)
        end_time = request.end_time or datetime.combine(
            today, datetime.max.time()
        ).replace(tzinfo=tz)

        # Validate time range
        if end_time < start_time:
            raise ValueError(
                f"end_time ({end_time.isoformat()}) must be >= start_time ({start_time.isoformat()})"
            )

        # Resolve user list (repos resolved per-user later)
        user_list = request.user_list or self._get_default_users()

        logger.debug(
            f"Resolved params: {len(user_list)} users, "
            f"time range: {start_time.isoformat()} to {end_time.isoformat()}"
        )

        return start_time, end_time, user_list

    def _get_user_info(self, github_user: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Get display name and email for a GitHub user from team_owner.yaml.

        Args:
            github_user: GitHub username to look up

        Returns:
            Tuple of (name, email), both may be None if not found
        """
        team_owner_service = self._team_owner_service or get_team_owner_service()
        all_owners = team_owner_service.get_all_owners()

        for owner in all_owners:
            if owner.github_user == github_user:
                return owner.name, owner.email

        return None, None

    # ========================================================================
    # GITHUB DATA FETCHING (Delegation to GitHubPRService)
    # ========================================================================

    async def _fetch_user_activity(
        self,
        github_user: str,
        repos: List[str],
        start_time: datetime,
        end_time: datetime
    ) -> UserActivityData:
        """
        Fetch user activity by delegating to GitHubPRService.

        Args:
            github_user: GitHub username
            repos: List of repositories
            start_time: Start of time range (will be converted to UTC)
            end_time: End of time range (will be converted to UTC)

        Returns:
            UserActivityData: Immutable data model from GitHubPRService.fetch_user_activity_async
        """
        # Build ActivityFetchRequest for the new API
        request = ActivityFetchRequest.from_params(
            github_user=github_user,
            repos=repos,
            start_time=start_time,
            end_time=end_time,
            file_changes_config=self._file_changes_config.to_fetch_config() if self._file_changes_config.enabled else None
        )
        return await self._pr_service.fetch_user_activity_async(request)

    # ========================================================================
    # LLM SUMMARIZATION
    # ========================================================================

    async def _generate_user_summary_async(
        self,
        summarization_request: LLMSummarizationRequest,
        progress_callback: Optional[ProgressCallback] = None
    ) -> Tuple[UserActivitySummary, ActivitySummaryCostMetrics]:
        """
        Generate LLM summary for a single user's activity.

        Uses existing LLMService with async_cached_chain_invoke for caching.
        Batches by item count when activity exceeds max_items_per_batch.

        Args:
            summarization_request: Unified LLMSummarizationRequest containing
                                   all necessary context for summarization
            progress_callback: Optional callback for batch progress updates.
                               Called with BATCH_PROCESSING stage during batch iteration.

        Returns:
            Tuple of (UserActivitySummary, ActivitySummaryCostMetrics)
        """
        github_user = summarization_request.github_user
        time_range = summarization_request.time_range

        # Handle empty activity case
        if summarization_request.total_items == 0:
            logger.info(f"No activity found for {github_user}")
            return (
                UserActivitySummary(
                    github_user=github_user,
                    name=summarization_request.name,
                    email=summarization_request.email,
                    time_range=time_range,
                    commit_count=0,
                    pr_count=0,
                    files_changed=0,
                    additions=0,
                    deletions=0,
                    repo_metrics=tuple(),
                    summary="No activity found in the specified time period.",
                    key_activities=tuple(),
                    success=True
                ),
                ActivitySummaryCostMetrics.empty()
            )

        # Check if batch splitting is needed
        if self._should_split_request(summarization_request):
            # Split into batches and process
            batch_contexts = self._split_activity_into_batches(summarization_request)
            total_batches = len(batch_contexts)

            # Warn if too many batches
            if total_batches > self._batching_config.max_batches_warning:
                logger.warning(
                    f"User {github_user} requires {total_batches} batches "
                    f"(exceeds warning threshold of {self._batching_config.max_batches_warning})"
                )

            # Process each batch
            batch_results: List[Dict[str, Any]] = []
            batch_metrics: List[ActivitySummaryCostMetrics] = []

            for batch_ctx in batch_contexts:
                # Report batch progress
                self._report_progress(progress_callback, SummarizationProgress(
                    stage=SummarizationStage.BATCH_PROCESSING,
                    current_user=github_user,
                    current_batch=batch_ctx.batch_index,
                    total_batches=total_batches,
                    message=f"Processing batch {batch_ctx.batch_index + 1}/{total_batches} for {github_user}..."
                ))

                result, metrics = await self._generate_batch_summary_async(batch_ctx)
                batch_results.append(result)
                batch_metrics.append(metrics)

            # Synthesize partial summaries
            self._report_progress(progress_callback, SummarizationProgress(
                stage=SummarizationStage.SYNTHESIZING,
                current_user=github_user,
                message=f"Synthesizing summaries for {github_user}..."
            ))

            summary, synthesis_metrics = await self._synthesize_summaries_async(
                summarization_request, batch_results
            )

            # Aggregate all batch metrics plus synthesis metrics
            total_metrics = ActivitySummaryCostMetrics.empty()
            total_metrics.model_used = self._llm_config.model
            for metrics in batch_metrics:
                total_metrics.add_metrics(metrics)
            total_metrics.add_metrics(synthesis_metrics)

            return summary, total_metrics

        else:
            # Single-shot summarization
            return await self._generate_single_summary_async(summarization_request)

    async def _generate_single_summary_async(
        self,
        summarization_request: LLMSummarizationRequest
    ) -> Tuple[UserActivitySummary, ActivitySummaryCostMetrics]:
        """
        Generate summary for activity that fits in a single LLM call.

        Args:
            summarization_request: Request with activity data

        Returns:
            Tuple of (UserActivitySummary, ActivitySummaryCostMetrics)
        """
        github_user = summarization_request.github_user
        start_time = time.time()

        try:
            # Build prompt input
            prompt_input = self._build_activity_prompt_input(summarization_request)

            # Render template
            prompt = Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file=self._prompt_config.prompt_file,
                template_name=self._prompt_config.prompt_name,
                context=prompt_input
            )

            # Invoke LLM with caching
            response_content = await self._llm_service.ainvoke_with_cache(
                prompt=prompt,
                cache_key_prefix=f"{self._llm_config.cache_prefix}_{github_user}",
                ttl=self._llm_config.cache_ttl_seconds
            )

            # Parse response
            response_time_ms = int((time.time() - start_time) * 1000)
            llm_response = self._parse_llm_json_response(response_content)

            # Build summary
            repos_with_activity = self._get_repos_from_activity(summarization_request)
            summary = self._parse_llm_summary_response(
                summarization_request, llm_response, repos_with_activity
            )

            # Build metrics (approximate since we don't have exact token counts from simple invoke)
            metrics = ActivitySummaryCostMetrics(
                prompt_tokens=len(prompt) // 4,  # Approximate
                completion_tokens=len(response_content) // 4,
                total_tokens=(len(prompt) + len(response_content)) // 4,
                llm_calls_count=1,
                response_time_total_ms=response_time_ms,
                model_used=self._llm_config.model,
                input_cost_usd=0.0,  # Will be calculated
                output_cost_usd=0.0,
                estimated_cost_usd=0.0
            )

            logger.info(f"Generated summary for {github_user} in {response_time_ms}ms")
            return summary, metrics

        except Exception as e:
            logger.error(f"Failed to generate summary for {github_user}: {e}")
            return (
                UserActivitySummary.from_error(github_user, str(e)),
                ActivitySummaryCostMetrics.empty()
            )

    async def _generate_batch_summary_async(
        self,
        batch_context: BatchSummarizationContext
    ) -> Tuple[Dict[str, Any], ActivitySummaryCostMetrics]:
        """
        Generate summary for a single batch of activity data.

        Args:
            batch_context: BatchSummarizationContext with batch-scoped data

        Returns:
            Tuple of (partial_summary_dict, batch_metrics)

        Note:
            Uses modified prompt that indicates partial data when total_batches > 1
        """
        request = batch_context.request
        start_time = time.time()

        try:
            # Build batch-specific prompt input
            prompt_input = {
                'github_user': request.github_user,
                'start_time': request.time_range[0],
                'end_time': request.time_range[1],
                'timezone': request.timezone,
                'commit_count': batch_context.batch_commit_count,
                'commits_text': self._format_commits_for_prompt(batch_context.batch_commits),
                'pr_count': batch_context.batch_pr_count,
                'prs_text': self._format_prs_for_prompt(batch_context.batch_prs),
                'batch_index': batch_context.batch_index,
                'total_batches': batch_context.total_batches,
            }

            # Render batch template
            prompt = Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file=self._prompt_config.batch_prompt_file,
                template_name=self._prompt_config.batch_prompt_name,
                context=prompt_input
            )

            # Invoke LLM
            response_content = await self._llm_service.ainvoke_with_cache(
                prompt=prompt,
                cache_key_prefix=f"{self._llm_config.cache_prefix}_{request.github_user}_batch_{batch_context.batch_index}",
                ttl=self._llm_config.cache_ttl_seconds
            )

            # Parse response
            response_time_ms = int((time.time() - start_time) * 1000)
            llm_response = self._parse_llm_json_response(response_content)

            # Build metrics
            metrics = ActivitySummaryCostMetrics(
                prompt_tokens=len(prompt) // 4,
                completion_tokens=len(response_content) // 4,
                total_tokens=(len(prompt) + len(response_content)) // 4,
                llm_calls_count=1,
                response_time_total_ms=response_time_ms,
                model_used=self._llm_config.model
            )

            return llm_response, metrics

        except Exception as e:
            logger.error(f"Failed to generate batch summary: {e}")
            return {'summary': f'Error: {str(e)}', 'key_activities': []}, ActivitySummaryCostMetrics.empty()

    def _build_activity_prompt_input(
        self,
        summarization_request: LLMSummarizationRequest
    ) -> Dict[str, Any]:
        """
        Build input data for LLM prompt template.

        Formats commits and PRs into prompt-friendly structure.

        Args:
            summarization_request: Unified request with all context

        Returns:
            Dict suitable for prompt template injection
        """
        return {
            'github_user': summarization_request.github_user,
            'start_time': summarization_request.time_range[0],
            'end_time': summarization_request.time_range[1],
            'timezone': summarization_request.timezone,
            'commit_count': summarization_request.commit_count,
            'commits_text': self._format_commits_for_prompt(summarization_request.commits),
            'pr_count': summarization_request.pr_count,
            'prs_text': self._format_prs_for_prompt(summarization_request.prs),
        }

    def _format_commits_for_prompt(self, commits: Tuple) -> str:
        """
        Format list of commits into text for prompt.

        Args:
            commits: Tuple of CommitActivityData

        Returns:
            Formatted string with one commit per line
        """
        if not commits:
            return "No commits found."

        lines = []
        for commit in commits:
            # Include file changes summary if available
            file_info = ""
            if commit.files_changed > 0:
                file_info = f" ({commit.files_changed} files, +{commit.additions}/-{commit.deletions})"

            lines.append(f"- [{commit.repo}] {commit.sha}: {commit.message}{file_info}")

        return "\n".join(lines)

    def _format_prs_for_prompt(self, prs: Tuple) -> str:
        """
        Format list of PRs into text for prompt.

        Args:
            prs: Tuple of PRActivityData

        Returns:
            Formatted string with one PR per line
        """
        if not prs:
            return "No pull requests found."

        lines = []
        for pr in prs:
            state_info = f"({pr.state})"
            if pr.merged_at:
                state_info = "(merged)"

            file_info = ""
            if pr.files_changed > 0:
                file_info = f" - {pr.files_changed} files, +{pr.additions}/-{pr.deletions}"

            lines.append(f"- [{pr.repo}] #{pr.number} {state_info}: {pr.title}{file_info}")

        return "\n".join(lines)

    def _parse_llm_json_response(self, response_content: str) -> Dict[str, Any]:
        """
        Parse LLM response content as JSON.

        Args:
            response_content: Raw response string from LLM

        Returns:
            Parsed JSON dict
        """
        import json

        # Try to extract JSON from response (may have markdown code blocks)
        content = response_content.strip()

        # Remove markdown code blocks if present
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]

        content = content.strip()

        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM response as JSON: {e}")
            # Return a default structure
            return {
                'summary': content,
                'key_activities': []
            }

    def _parse_llm_summary_response(
        self,
        summarization_request: LLMSummarizationRequest,
        llm_response: Dict[str, Any],
        repos_analyzed: Tuple[str, ...] = tuple()
    ) -> UserActivitySummary:
        """
        Parse LLM response into UserActivitySummary with file change metrics.

        Expected LLM response format:
        {
            "summary": "...",
            "key_activities": ["...", "..."]
        }

        Args:
            summarization_request: Original request with context (includes commits/PRs)
            llm_response: Parsed JSON response from LLM
            repos_analyzed: Tuple of repos where activity was found

        Returns:
            UserActivitySummary object with all fields populated including file metrics
        """
        # Use factory method that aggregates file metrics from commits and PRs
        return UserActivitySummary.from_llm_response_with_metrics(
            github_user=summarization_request.github_user,
            llm_response=llm_response,
            commits=summarization_request.commits,
            prs=summarization_request.prs,
            time_range=summarization_request.time_range,
            repos_analyzed=repos_analyzed,
            name=summarization_request.name,
            email=summarization_request.email
        )

    async def _synthesize_summaries_async(
        self,
        summarization_request: LLMSummarizationRequest,
        batch_results: List[Dict[str, Any]]
    ) -> Tuple[UserActivitySummary, ActivitySummaryCostMetrics]:
        """
        Synthesize multiple batch summaries into a single final UserActivitySummary.

        If total_batches > 1, this method makes a final LLM call to merge partial
        summaries into a cohesive, non-redundant natural language summary.

        Args:
            summarization_request: Original request with complete activity data
            batch_results: List of partial summary dicts from each batch

        Returns:
            Tuple[UserActivitySummary, ActivitySummaryCostMetrics]

        Strategy:
            1. Concatenate partial summaries as context for synthesis prompt.
            2. Deduplicate all key_activities from batch results.
            3. Call LLM with 'github-activity-synthesis' template.
            4. Create final UserActivitySummary using aggregated stats.
        """
        github_user = summarization_request.github_user
        start_time = time.time()

        # Collect and format partial summaries
        partial_summaries_text = "\n\n".join([
            f"Batch {i + 1}: {result.get('summary', 'No summary available')}"
            for i, result in enumerate(batch_results)
        ])

        # Deduplicate key activities
        all_activities = []
        for result in batch_results:
            all_activities.extend(result.get('key_activities', []))
        unique_activities = list(dict.fromkeys(all_activities))  # Preserve order, remove dupes
        key_activities_text = "\n".join([f"- {activity}" for activity in unique_activities])

        try:
            # Build synthesis prompt context
            prompt_input = {
                'github_user': github_user,
                'start_time': summarization_request.time_range[0],
                'end_time': summarization_request.time_range[1],
                'partial_summaries': partial_summaries_text,
                'key_activities': key_activities_text,
            }

            # Render synthesis template
            prompt = Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file=self._prompt_config.synthesis_prompt_file,
                template_name=self._prompt_config.synthesis_prompt_name,
                context=prompt_input
            )

            # Invoke LLM
            response_content = await self._llm_service.ainvoke_with_cache(
                prompt=prompt,
                cache_key_prefix=f"{self._llm_config.cache_prefix}_{github_user}_synthesis",
                ttl=self._llm_config.cache_ttl_seconds
            )

            # Parse response
            response_time_ms = int((time.time() - start_time) * 1000)
            llm_response = self._parse_llm_json_response(response_content)

            # Build final summary
            repos_with_activity = self._get_repos_from_activity(summarization_request)
            summary = self._parse_llm_summary_response(
                summarization_request, llm_response, repos_with_activity
            )

            # Build metrics
            metrics = ActivitySummaryCostMetrics(
                prompt_tokens=len(prompt) // 4,
                completion_tokens=len(response_content) // 4,
                total_tokens=(len(prompt) + len(response_content)) // 4,
                llm_calls_count=1,
                response_time_total_ms=response_time_ms,
                model_used=self._llm_config.model
            )

            return summary, metrics

        except Exception as e:
            logger.error(f"Failed to synthesize summaries for {github_user}: {e}")
            # Fallback: concatenate partial summaries
            fallback_summary = " ".join([
                result.get('summary', '') for result in batch_results
            ])

            # Aggregate file metrics for fallback
            from qm_app.services.github_service.models.activity_summary_models import (
                aggregate_user_file_metrics
            )
            files_changed, additions, deletions, repo_metrics = aggregate_user_file_metrics(
                commits=summarization_request.commits,
                prs=summarization_request.prs
            )

            return (
                UserActivitySummary(
                    github_user=github_user,
                    name=summarization_request.name,
                    email=summarization_request.email,
                    time_range=summarization_request.time_range,
                    repos_analyzed=self._get_repos_from_activity(summarization_request),
                    commit_count=summarization_request.commit_count,
                    pr_count=summarization_request.pr_count,
                    files_changed=files_changed,
                    additions=additions,
                    deletions=deletions,
                    repo_metrics=repo_metrics,
                    summary=fallback_summary,
                    key_activities=tuple(unique_activities[:10]),  # Limit to first 10
                    success=True,
                    error_message=f"Synthesis failed, used fallback: {str(e)}"
                ),
                ActivitySummaryCostMetrics.empty()
            )

    def _get_repos_from_activity(self, request: LLMSummarizationRequest) -> Tuple[str, ...]:
        """Extract unique repo names from commits and PRs."""
        repos = set()
        for commit in request.commits:
            repos.add(commit.repo)
        for pr in request.prs:
            repos.add(pr.repo)
        return tuple(sorted(repos))

    # ========================================================================
    # BATCHING (Item-Based)
    # ========================================================================

    def _should_split_request(
        self,
        summarization_request: LLMSummarizationRequest
    ) -> bool:
        """
        Determine if activity data exceeds batch item limit.

        Since PR content is already limited via patch_preview, we batch by
        item count rather than token count.

        Args:
            summarization_request: Request with activity data

        Returns:
            True if total_items > config.batching.max_items_per_batch
        """
        return summarization_request.total_items > self._batching_config.max_items_per_batch

    def _split_activity_into_batches(
        self,
        summarization_request: LLMSummarizationRequest
    ) -> List[BatchSummarizationContext]:
        """
        Split large activity data into smaller batches.

        Splits commits and PRs into batches based on max_items_per_batch.
        Each batch maintains the same structure as the original.

        Args:
            summarization_request: Request with complete activity data

        Returns:
            List of BatchSummarizationContext, each within item limit

        Strategy:
            1. Combine commits and PRs and sort by timestamp (descending)
            2. Split when batch reaches max_items_per_batch
            3. Each batch gets (batch_index, total_batches) metadata
            4. Ensure each batch has at least one item
        """
        max_items = self._batching_config.max_items_per_batch
        commits = list(summarization_request.commits)
        prs = list(summarization_request.prs)

        # Sort by timestamp descending (most recent first)
        commits.sort(key=lambda c: c.date, reverse=True)
        prs.sort(key=lambda p: p.created_at, reverse=True)

        # Create batches
        batches: List[BatchSummarizationContext] = []

        # Simple batching: alternate between commits and PRs to distribute evenly
        all_items = []
        for commit in commits:
            all_items.append(('commit', commit))
        for pr in prs:
            all_items.append(('pr', pr))

        # Sort by date (most recent first) - use a common accessor
        def get_date(item):
            type_, data = item
            if type_ == 'commit':
                return data.date
            else:
                return data.created_at

        all_items.sort(key=get_date, reverse=True)

        # Split into batches
        total_items = len(all_items)
        total_batches = (total_items + max_items - 1) // max_items  # Ceiling division

        for batch_idx in range(total_batches):
            start_idx = batch_idx * max_items
            end_idx = min(start_idx + max_items, total_items)
            batch_items = all_items[start_idx:end_idx]

            batch_commits = tuple(
                item[1] for item in batch_items if item[0] == 'commit'
            )
            batch_prs = tuple(
                item[1] for item in batch_items if item[0] == 'pr'
            )

            batches.append(BatchSummarizationContext(
                request=summarization_request,
                batch_index=batch_idx,
                total_batches=total_batches,
                batch_commits=batch_commits,
                batch_prs=batch_prs
            ))

        return batches

    # ========================================================================
    # METRICS AGGREGATION
    # ========================================================================

    def _aggregate_cost_metrics(
        self,
        metrics_list: List[ActivitySummaryCostMetrics]
    ) -> ActivitySummaryCostMetrics:
        """
        Aggregate multiple cost metrics into a single summary.

        Sums all token counts and costs.

        Args:
            metrics_list: List of individual cost metrics

        Returns:
            Aggregated ActivitySummaryCostMetrics with:
            - Sum of all prompt_tokens
            - Sum of all completion_tokens
            - Sum of all total_tokens
            - Count of all LLM calls
            - Sum of all response times
            - Sum of all costs
        """
        if not metrics_list:
            return ActivitySummaryCostMetrics.empty()

        aggregated = ActivitySummaryCostMetrics.empty()
        aggregated.model_used = self._llm_config.model

        for metrics in metrics_list:
            aggregated.add_metrics(metrics)

        return aggregated

    # ========================================================================
    # PROGRESS REPORTING
    # ========================================================================

    def _report_progress(
        self,
        callback: Optional[ProgressCallback],
        progress: SummarizationProgress
    ) -> None:
        """
        Report progress via callback if provided.

        Args:
            callback: Optional progress callback function
            progress: Progress state to report
        """
        if callback is not None:
            try:
                callback(progress)
            except Exception as e:
                logger.warning(f"Progress callback failed: {e}")


# Example usage
async def main():
    """Example usage of GitHubActivitySummaryService."""
    import os
    import django

    # Django setup
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
    django.setup()

    # CLI progress callback
    def cli_progress(progress: SummarizationProgress) -> None:
        """Simple CLI progress display."""
        bar_length = 40
        filled = int(bar_length * progress.percent_complete / 100)
        bar = '=' * filled + '-' * (bar_length - filled)
        print(f"\r[{bar}] {progress.percent_complete:.0f}% - {progress.message}", end='', flush=True)
        if progress.percent_complete >= 100:
            print()  # New line at completion

    service = GitHubActivitySummaryService()

    # Use defaults (today, all users, all repos)
    request = GitHubActivitySummaryRequest()

    # Or specify custom parameters
    # request = GitHubActivitySummaryRequest(
    #     start_time=datetime.now() - timedelta(days=7),
    #     end_time=datetime.now(),
    #     user_list=["xuyin_mstr"],
    #     repos=["mstr-kiai/web-dossier"]
    # )

    response = await service.summarize_activity_async(request, cli_progress)

    print("=" * 70)
    print("GitHub Activity Summary Report")
    print("=" * 70)

    for summary in response.user_summaries:
        print(f"\nUser: {summary.github_user}")
        print(f"Name: {summary.name or 'N/A'}")
        print(f"Commits: {summary.commit_count}, PRs: {summary.pr_count}")
        print(f"Summary: {summary.summary}")
        print(f"Key Activities: {summary.key_activities}")

    print("\n" + "=" * 70)
    print("Cost Metrics:")
    print(f"  Total tokens: {response.cost_metrics.total_tokens}")
    print(f"  Estimated cost: ${response.cost_metrics.estimated_cost_usd:.6f}")
    print("=" * 70)

    # Print full JSON
    print("\nJSON Output:")
    print(response.to_json())


if __name__ == "__main__":
    asyncio.run(main())
