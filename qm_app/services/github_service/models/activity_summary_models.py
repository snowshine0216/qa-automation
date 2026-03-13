"""
GitHub Activity Summary Data Models

Immutable dataclasses for representing GitHub activity summary request/response.
Following functional programming principles with type safety and JSON serialization.

See design doc: docs/GITHUB_ACTIVITY_SUMMARY_DESIGN.md
See enhancement: docs/github_activity_summary/04_FILE_CHANGE_METRICS_ENHANCEMENT.md
See API design: docs/github_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple, TYPE_CHECKING
import json

from qm_app.core.models.progress import ProgressStage, ProgressUpdate

if TYPE_CHECKING:
    from qm_app.services.github_service.models.models import CommitActivityData, PRActivityData
    from qm_app.services.github_service.models.llm_summarization_models import SummarizationProgress


# =============================================================================
# File Change Metrics Models
# =============================================================================


@dataclass(frozen=True)
class RepoFileMetrics:
    """
    Immutable metrics for file changes within a single repository.

    Tracks aggregated file change statistics (files_changed, additions, deletions)
    along with activity counts (commit_count, pr_count) for a repository.

    Attributes:
        repo: Repository name in 'org/repo' format
        files_changed: Total number of files modified
        additions: Total lines added
        deletions: Total lines removed
        commit_count: Number of commits in this repo
        pr_count: Number of PRs in this repo

    Example:
        >>> metrics = RepoFileMetrics(
        ...     repo="mstr-kiai/web-dossier",
        ...     files_changed=15,
        ...     additions=500,
        ...     deletions=200,
        ...     commit_count=5,
        ...     pr_count=2
        ... )
        >>> metrics.to_dict()
        {'repo': 'mstr-kiai/web-dossier', 'files_changed': 15, ...}
    """
    repo: str
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    commit_count: int = 0
    pr_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'repo': self.repo,
            'files_changed': self.files_changed,
            'additions': self.additions,
            'deletions': self.deletions,
            'commit_count': self.commit_count,
            'pr_count': self.pr_count,
        }


def aggregate_user_file_metrics(
    commits: Tuple['CommitActivityData', ...],
    prs: Tuple['PRActivityData', ...]
) -> Tuple[int, int, int, Tuple[RepoFileMetrics, ...]]:
    """
    Aggregate file metrics from commits and PRs for a single user.

    Groups activity by repository and calculates totals.

    Args:
        commits: Tuple of CommitActivityData from fetched activity
        prs: Tuple of PRActivityData from fetched activity

    Returns:
        Tuple of (total_files_changed, total_additions, total_deletions, repo_metrics)

    Example:
        >>> files, adds, dels, repo_metrics = aggregate_user_file_metrics(commits, prs)
        >>> print(f"Total: {files} files, +{adds}/-{dels}")
    """
    if not commits and not prs:
        return 0, 0, 0, tuple()

    # Group by repo
    repo_data: Dict[str, Dict[str, int]] = {}

    for commit in commits:
        if commit.repo not in repo_data:
            repo_data[commit.repo] = {
                'files_changed': 0, 'additions': 0, 'deletions': 0,
                'commit_count': 0, 'pr_count': 0
            }
        repo_data[commit.repo]['files_changed'] += commit.files_changed
        repo_data[commit.repo]['additions'] += commit.additions
        repo_data[commit.repo]['deletions'] += commit.deletions
        repo_data[commit.repo]['commit_count'] += 1

    for pr in prs:
        if pr.repo not in repo_data:
            repo_data[pr.repo] = {
                'files_changed': 0, 'additions': 0, 'deletions': 0,
                'commit_count': 0, 'pr_count': 0
            }
        repo_data[pr.repo]['files_changed'] += pr.files_changed
        repo_data[pr.repo]['additions'] += pr.additions
        repo_data[pr.repo]['deletions'] += pr.deletions
        repo_data[pr.repo]['pr_count'] += 1

    # Build RepoFileMetrics (sorted alphabetically by repo name)
    repo_metrics = tuple(
        RepoFileMetrics(repo=repo, **data)
        for repo, data in sorted(repo_data.items())
    )

    # Calculate totals
    total_files_changed = sum(m.files_changed for m in repo_metrics)
    total_additions = sum(m.additions for m in repo_metrics)
    total_deletions = sum(m.deletions for m in repo_metrics)

    return total_files_changed, total_additions, total_deletions, repo_metrics


def aggregate_response_file_metrics(
    user_summaries: List['UserActivitySummary']
) -> Tuple[int, int, int, List[RepoFileMetrics]]:
    """
    Aggregate file metrics across all users for response.

    Combines per-repo metrics from all user summaries into response-level totals.

    Args:
        user_summaries: List of UserActivitySummary objects

    Returns:
        Tuple of (total_files_changed, total_additions, total_deletions, repo_metrics)

    Example:
        >>> files, adds, dels, repo_metrics = aggregate_response_file_metrics(summaries)
        >>> print(f"Total across all users: {files} files, +{adds}/-{dels}")
    """
    if not user_summaries:
        return 0, 0, 0, []

    # Aggregate per-repo across all users
    repo_totals: Dict[str, Dict[str, int]] = {}

    for summary in user_summaries:
        for rm in summary.repo_metrics:
            if rm.repo not in repo_totals:
                repo_totals[rm.repo] = {
                    'files_changed': 0, 'additions': 0, 'deletions': 0,
                    'commit_count': 0, 'pr_count': 0
                }
            repo_totals[rm.repo]['files_changed'] += rm.files_changed
            repo_totals[rm.repo]['additions'] += rm.additions
            repo_totals[rm.repo]['deletions'] += rm.deletions
            repo_totals[rm.repo]['commit_count'] += rm.commit_count
            repo_totals[rm.repo]['pr_count'] += rm.pr_count

    # Build aggregated RepoFileMetrics (sorted alphabetically)
    repo_metrics = [
        RepoFileMetrics(repo=repo, **data)
        for repo, data in sorted(repo_totals.items())
    ]

    # Calculate totals from user summaries
    total_files_changed = sum(s.files_changed for s in user_summaries)
    total_additions = sum(s.additions for s in user_summaries)
    total_deletions = sum(s.deletions for s in user_summaries)

    return total_files_changed, total_additions, total_deletions, repo_metrics


# =============================================================================
# Request/Response Models
# =============================================================================


@dataclass
class GitHubActivitySummaryRequest:
    """
    Request model for GitHub activity summary.

    Attributes:
        start_time: Start of time range (default: today 00:00:00 in configured timezone)
        end_time: End of time range (default: today 23:59:59 in configured timezone)
        user_list: List of GitHub usernames (default: from team_owner.yaml github_user field)
        repos: List of GitHub repos (default: from auto_approve.yaml auto_approve_repos)
        timezone: Timezone for time interpretation (default: 'UTC', IANA format)

    Example:
        >>> request = GitHubActivitySummaryRequest()  # Use defaults
        >>> request = GitHubActivitySummaryRequest(
        ...     start_time=datetime(2026, 1, 1),
        ...     end_time=datetime(2026, 1, 7),
        ...     user_list=["xuyin_mstr", "pchen_mstr"],
        ...     timezone='America/New_York'  # Override timezone
        ... )
    """
    start_time: Optional[datetime] = None  # If None, defaults to today 00:00:00
    end_time: Optional[datetime] = None    # If None, defaults to today 23:59:59
    user_list: Optional[List[str]] = None  # If None, load from config/team_owner.yaml
    repos: Optional[List[str]] = None      # If None, load from config/auto_approve.yaml
    timezone: str = 'UTC'        # Configurable timezone (IANA format)

    def __post_init__(self) -> None:
        """Validate and set defaults after initialization."""
        # Validate time range if both provided
        if self.start_time and self.end_time:
            if self.end_time < self.start_time:
                raise ValueError(
                    f"end_time must be >= start_time: "
                    f"{self.end_time.isoformat()} < {self.start_time.isoformat()}"
                )

    def validate(self) -> None:
        """
        Validate request parameters.

        Raises:
            ValueError: If end_time is before start_time
        """
        if self.start_time and self.end_time:
            if self.end_time < self.start_time:
                raise ValueError(
                    f"end_time must be >= start_time: "
                    f"{self.end_time.isoformat()} < {self.start_time.isoformat()}"
                )

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for JSON serialization.

        Returns:
            Dict with request parameters, datetimes in ISO format
        """
        return {
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'user_list': self.user_list,
            'repos': self.repos,
            'timezone': self.timezone,
        }


@dataclass(frozen=True)
class UserActivitySummary:
    """
    Immutable summary of GitHub activity for a single user.

    Attributes:
        github_user: GitHub username
        name: Display name from team_owner.yaml (if available)
        email: Email from team_owner.yaml (if available)
        time_range: Dict with start_time and end_time (ISO format)
        repos_analyzed: Tuple of repos the user had activity in
        commit_count: Total number of commits found
        pr_count: Total number of PRs found
        files_changed: Total number of files modified (across commits and PRs)
        additions: Total lines added
        deletions: Total lines removed
        repo_metrics: Per-repository file change metrics breakdown
        summary: LLM-generated natural language summary of activity
        key_activities: Tuple of key activities/themes identified
        raw_activity_data: Optional raw commit/PR data for debugging
        success: Whether summarization succeeded
        error_message: Error description if failed
    """
    github_user: str
    name: Optional[str] = None
    email: Optional[str] = None
    time_range: Tuple[str, str] = field(default_factory=lambda: ("", ""))
    repos_analyzed: Tuple[str, ...] = field(default_factory=tuple)
    commit_count: int = 0
    pr_count: int = 0
    # File change metrics (NEW)
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    repo_metrics: Tuple[RepoFileMetrics, ...] = field(default_factory=tuple)
    # Summary fields
    summary: Optional[str] = None
    key_activities: Tuple[str, ...] = field(default_factory=tuple)
    raw_activity_data: Optional[Dict[str, Any]] = None
    success: bool = False
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for JSON serialization.

        Returns:
            Dict with all fields, tuples converted to lists
        """
        result: Dict[str, Any] = {
            'github_user': self.github_user,
            'name': self.name,
            'email': self.email,
            'time_range': {
                'start_time': self.time_range[0],
                'end_time': self.time_range[1]
            },
            'repos_analyzed': list(self.repos_analyzed),
            'commit_count': self.commit_count,
            'pr_count': self.pr_count,
            # File change metrics
            'files_changed': self.files_changed,
            'additions': self.additions,
            'deletions': self.deletions,
            'repo_metrics': [m.to_dict() for m in self.repo_metrics],
            # Summary fields
            'summary': self.summary,
            'key_activities': list(self.key_activities),
            'success': self.success,
        }
        if self.error_message:
            result['error_message'] = self.error_message
        # Exclude raw_activity_data from serialization by default
        return result

    @classmethod
    def from_error(cls, github_user: str, error_message: str) -> 'UserActivitySummary':
        """
        Factory method to create error result.

        Args:
            github_user: GitHub username that failed
            error_message: Error description

        Returns:
            UserActivitySummary with error state
        """
        return cls(
            github_user=github_user,
            success=False,
            error_message=error_message
        )

    @classmethod
    def from_llm_response(
        cls,
        github_user: str,
        llm_response: Dict[str, Any],
        activity_data: Dict[str, Any],
        time_range: Tuple[str, str],
        repos_analyzed: Tuple[str, ...],
        name: Optional[str] = None,
        email: Optional[str] = None
    ) -> 'UserActivitySummary':
        """
        Factory method to create from LLM response.

        Args:
            github_user: GitHub username
            llm_response: Parsed JSON from LLM with summary and key_activities
            activity_data: Raw activity data with commits and prs
            time_range: Tuple of (start_time, end_time) ISO strings
            repos_analyzed: Tuple of repo names where activity was found
            name: Optional display name from team_owner.yaml
            email: Optional email from team_owner.yaml

        Returns:
            UserActivitySummary with populated fields
        """
        # Extract commit and PR counts from activity data
        commits = activity_data.get('commits', [])
        prs = activity_data.get('prs', [])

        return cls(
            github_user=github_user,
            name=name,
            email=email,
            time_range=time_range,
            repos_analyzed=repos_analyzed,
            commit_count=len(commits) if isinstance(commits, list) else 0,
            pr_count=len(prs) if isinstance(prs, list) else 0,
            summary=llm_response.get('summary'),
            key_activities=tuple(llm_response.get('key_activities', [])),
            success=True,
            error_message=None
        )

    @classmethod
    def from_llm_response_with_metrics(
        cls,
        github_user: str,
        llm_response: Dict[str, Any],
        commits: Tuple['CommitActivityData', ...],
        prs: Tuple['PRActivityData', ...],
        time_range: Tuple[str, str],
        repos_analyzed: Tuple[str, ...],
        name: Optional[str] = None,
        email: Optional[str] = None
    ) -> 'UserActivitySummary':
        """
        Factory method to create from LLM response with file metrics aggregation.

        This method aggregates file change metrics (files_changed, additions, deletions)
        from the commits and PRs tuples.

        Args:
            github_user: GitHub username
            llm_response: Parsed JSON from LLM with summary and key_activities
            commits: Tuple of CommitActivityData objects
            prs: Tuple of PRActivityData objects
            time_range: Tuple of (start_time, end_time) ISO strings
            repos_analyzed: Tuple of repo names where activity was found
            name: Optional display name from team_owner.yaml
            email: Optional email from team_owner.yaml

        Returns:
            UserActivitySummary with file metrics aggregated from activity data
        """
        # Aggregate file metrics from commits and PRs
        files_changed, additions, deletions, repo_metrics = aggregate_user_file_metrics(
            commits=commits,
            prs=prs
        )

        return cls(
            github_user=github_user,
            name=name,
            email=email,
            time_range=time_range,
            repos_analyzed=repos_analyzed,
            commit_count=len(commits),
            pr_count=len(prs),
            files_changed=files_changed,
            additions=additions,
            deletions=deletions,
            repo_metrics=repo_metrics,
            summary=llm_response.get('summary'),
            key_activities=tuple(llm_response.get('key_activities', [])),
            success=True,
            error_message=None
        )


@dataclass
class ActivitySummaryCostMetrics:
    """
    Tracks LLM usage and cost for activity summarization.

    Follows existing OpenRouterUsageMetrics pattern for consistency.

    Attributes:
        prompt_tokens: Total input tokens across all LLM calls
        completion_tokens: Total output tokens across all LLM calls
        total_tokens: Sum of prompt and completion tokens
        llm_calls_count: Number of LLM invocations made
        response_time_total_ms: Total time spent on LLM calls
        model_used: LLM model identifier
        input_cost_usd: Cost for input tokens
        output_cost_usd: Cost for output tokens
        estimated_cost_usd: Total estimated cost
    """
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    llm_calls_count: int = 0
    response_time_total_ms: int = 0
    model_used: str = ""
    input_cost_usd: float = 0.0
    output_cost_usd: float = 0.0
    estimated_cost_usd: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for JSON serialization.

        Returns:
            Dict with all metric fields
        """
        return {
            'prompt_tokens': self.prompt_tokens,
            'completion_tokens': self.completion_tokens,
            'total_tokens': self.total_tokens,
            'llm_calls_count': self.llm_calls_count,
            'response_time_total_ms': self.response_time_total_ms,
            'model_used': self.model_used,
            'input_cost_usd': self.input_cost_usd,
            'output_cost_usd': self.output_cost_usd,
            'estimated_cost_usd': self.estimated_cost_usd,
        }

    def add_metrics(self, other: 'ActivitySummaryCostMetrics') -> 'ActivitySummaryCostMetrics':
        """
        Aggregate metrics from another instance.

        Mutates self by adding all values from other.

        Args:
            other: Another ActivitySummaryCostMetrics to add

        Returns:
            self (for method chaining)
        """
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.total_tokens += other.total_tokens
        self.llm_calls_count += other.llm_calls_count
        self.response_time_total_ms += other.response_time_total_ms
        self.input_cost_usd += other.input_cost_usd
        self.output_cost_usd += other.output_cost_usd
        self.estimated_cost_usd += other.estimated_cost_usd
        # Keep existing model_used (typically they should be the same)
        if not self.model_used and other.model_used:
            self.model_used = other.model_used
        return self

    @classmethod
    def empty(cls) -> 'ActivitySummaryCostMetrics':
        """Create an empty metrics instance with zeros."""
        return cls()

    @classmethod
    def from_llm_response(
        cls,
        response_metadata: Dict[str, Any],
        response_time_ms: int = 0,
        model: str = ""
    ) -> 'ActivitySummaryCostMetrics':
        """
        Factory method to create from LLM response metadata.

        Args:
            response_metadata: Metadata from LLM response containing usage info
            response_time_ms: Response time in milliseconds
            model: Model name used

        Returns:
            ActivitySummaryCostMetrics with populated fields
        """
        # Extract usage from metadata (format varies by LLM provider)
        usage = response_metadata.get('usage', response_metadata.get('token_usage', {}))

        prompt_tokens = usage.get('prompt_tokens', usage.get('input_tokens', 0))
        completion_tokens = usage.get('completion_tokens', usage.get('output_tokens', 0))
        total_tokens = prompt_tokens + completion_tokens

        # Cost estimation for GPT-4o (approximate pricing)
        # Input: $2.50 per 1M tokens, Output: $10.00 per 1M tokens
        input_cost = (prompt_tokens / 1_000_000) * 2.50
        output_cost = (completion_tokens / 1_000_000) * 10.00

        return cls(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            llm_calls_count=1,
            response_time_total_ms=response_time_ms,
            model_used=model,
            input_cost_usd=input_cost,
            output_cost_usd=output_cost,
            estimated_cost_usd=input_cost + output_cost,
        )


@dataclass
class GitHubActivitySummaryResponse:
    """
    Complete response containing summaries for all users.

    Attributes:
        request_params: Original request parameters used
        user_summaries: List of UserActivitySummary objects
        total_users: Number of users analyzed
        total_commits: Aggregate commit count across all users
        total_prs: Aggregate PR count across all users
        total_files_changed: Aggregate files changed across all users
        total_additions: Aggregate lines added across all users
        total_deletions: Aggregate lines removed across all users
        repo_metrics: Per-repository file change metrics across all users
        cost_metrics: LLM usage and cost metrics
        generated_at: Timestamp of response generation
        success: Overall success status
        errors: List of any errors encountered
    """
    request_params: Dict[str, Any]
    user_summaries: List[UserActivitySummary]
    total_users: int
    total_commits: int
    total_prs: int
    # File change metrics (NEW)
    total_files_changed: int = 0
    total_additions: int = 0
    total_deletions: int = 0
    repo_metrics: List[RepoFileMetrics] = field(default_factory=list)
    # Other fields
    cost_metrics: ActivitySummaryCostMetrics = field(default_factory=ActivitySummaryCostMetrics.empty)
    generated_at: datetime = field(default_factory=datetime.now)
    success: bool = False
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to JSON-serializable dictionary.

        Returns:
            Dict suitable for JSON serialization
        """
        return {
            'request_params': self.request_params,
            'user_summaries': [s.to_dict() for s in self.user_summaries],
            'total_users': self.total_users,
            'total_commits': self.total_commits,
            'total_prs': self.total_prs,
            # File change metrics
            'total_files_changed': self.total_files_changed,
            'total_additions': self.total_additions,
            'total_deletions': self.total_deletions,
            'repo_metrics': [m.to_dict() for m in self.repo_metrics],
            # Other fields
            'cost_metrics': self.cost_metrics.to_dict(),
            'generated_at': self.generated_at.isoformat(),
            'success': self.success,
            'errors': self.errors,
        }

    def to_json(self) -> str:
        """
        Convert to JSON string.

        Returns:
            JSON formatted string
        """
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    @classmethod
    def from_summaries(
        cls,
        request: 'GitHubActivitySummaryRequest',
        user_summaries: List[UserActivitySummary],
        cost_metrics: ActivitySummaryCostMetrics
    ) -> 'GitHubActivitySummaryResponse':
        """
        Factory method to create response from list of user summaries.

        Args:
            request: Original request object
            user_summaries: List of UserActivitySummary objects
            cost_metrics: Aggregated cost metrics

        Returns:
            GitHubActivitySummaryResponse with computed aggregates including file metrics
        """
        # Aggregate counts from summaries
        total_commits = sum(s.commit_count for s in user_summaries)
        total_prs = sum(s.pr_count for s in user_summaries)

        # Aggregate file change metrics across all users
        total_files_changed, total_additions, total_deletions, repo_metrics = \
            aggregate_response_file_metrics(user_summaries)

        # Collect errors from failed summaries
        errors = [
            f"{s.github_user}: {s.error_message}"
            for s in user_summaries
            if not s.success and s.error_message
        ]

        # Overall success if at least one summary succeeded
        success = any(s.success for s in user_summaries) if user_summaries else False

        return cls(
            request_params=request.to_dict(),
            user_summaries=user_summaries,
            total_users=len(user_summaries),
            total_commits=total_commits,
            total_prs=total_prs,
            total_files_changed=total_files_changed,
            total_additions=total_additions,
            total_deletions=total_deletions,
            repo_metrics=repo_metrics,
            cost_metrics=cost_metrics,
            generated_at=datetime.now(),
            success=success,
            errors=errors,
        )

# =============================================================================
# GitHub-Specific Progress Tracking Models (API Integration)
# =============================================================================


# State mapping from internal SummarizationStage to Celery-compatible ProgressStage
# Centralized here to avoid duplication in Celery task
_STAGE_MAPPING: Dict[str, ProgressStage] = {
    'initializing': ProgressStage.STARTED,
    'fetching_activity': ProgressStage.FETCHING,
    'generating_summary': ProgressStage.SUMMARIZING,
    'batch_processing': ProgressStage.SUMMARIZING,
    'synthesizing': ProgressStage.SUMMARIZING,
    'aggregating': ProgressStage.AGGREGATING,
    'completed': ProgressStage.COMPLETED,
    'failed': ProgressStage.FAILED,
}


# Type alias for GitHub-specific progress stage
# Uses shared ProgressStage directly (Python 3.13 doesn't allow extending enums with members)
GitHubSummaryProgressStage = ProgressStage


@dataclass
class GitHubSummaryProgressUpdate(ProgressUpdate):
    """
    GitHub-specific progress update for Celery task state and polling API.

    Extends shared ProgressUpdate with GitHub-specific fields.
    Encapsulates state mapping logic for clean Celery task integration.

    Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 4.2

    Additional Attributes:
        current_user_index: Index of current user being processed (0-based)
        total_users: Total number of users to process
        current_batch: Current batch number in LLM processing
        total_batches: Total batches to process
        timed_out_users: List of users that timed out during processing
    """
    current_user_index: int = 0
    total_users: int = 0
    current_batch: int = 0
    total_batches: int = 0
    timed_out_users: Optional[List[str]] = field(default=None)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Celery meta and API response."""
        base_dict = super().to_dict()
        base_dict.update({
            'current_user_index': self.current_user_index,
            'total_users': self.total_users,
            'current_batch': self.current_batch,
            'total_batches': self.total_batches,
        })
        if self.timed_out_users:
            base_dict['timed_out_users'] = self.timed_out_users
        return base_dict

    @classmethod
    def from_summarization_progress(cls, progress: 'SummarizationProgress') -> 'GitHubSummaryProgressUpdate':
        """
        Factory to convert from service's SummarizationProgress.

        ENCAPSULATES STATE MAPPING: This is the single source of truth for
        mapping internal SummarizationStage to Celery-compatible ProgressStage.
        The Celery task should call this method instead of defining inline mappings.

        Args:
            progress: SummarizationProgress from the service layer

        Returns:
            GitHubSummaryProgressUpdate suitable for Celery state update
        """
        stage = _STAGE_MAPPING.get(
            progress.stage.value if hasattr(progress.stage, 'value') else str(progress.stage),
            ProgressStage.STARTED
        )
        return cls(
            stage=stage,
            progress_percent=progress.percent_complete,
            current_item=progress.current_user_index,
            total_items=progress.total_users,
            current_user=progress.current_user,
            current_user_index=progress.current_user_index,
            total_users=progress.total_users,
            current_batch=progress.current_batch,
            total_batches=progress.total_batches,
            message=progress.message,
            error=progress.details.get('error') if progress.details else None
        )

    def to_celery_state(self) -> str:
        """
        Convert to Celery task state string.

        This method provides the state string for Celery's update_state() call.

        NOTE: COMPLETED maps to PROGRESS, not SUCCESS!
        The actual SUCCESS state must come from the task's return value, not
        from update_state(). If we set state='SUCCESS' via update_state(),
        Celery treats the meta as the final result, losing our actual result.
        """
        celery_state_mapping = {
            ProgressStage.STARTED: 'STARTED',
            ProgressStage.FETCHING: 'FETCHING',
            ProgressStage.SUMMARIZING: 'SUMMARIZING',
            ProgressStage.AGGREGATING: 'AGGREGATING',
            # CRITICAL: COMPLETED must NOT map to SUCCESS - see docstring
            ProgressStage.COMPLETED: 'PROGRESS',
            ProgressStage.FAILED: 'FAILURE',
            ProgressStage.TIMEOUT: 'TIMEOUT',
        }
        return celery_state_mapping.get(self.stage, 'PROGRESS')

    @classmethod
    def started(cls, total_users: int) -> 'GitHubSummaryProgressUpdate':
        """Factory for STARTED stage."""
        return cls(
            stage=ProgressStage.STARTED,
            progress_percent=0.0,
            total_users=total_users,
            total_items=total_users,
            message=f"Starting activity summary for {total_users} users"
        )

    @classmethod
    def failed(cls, error: str) -> 'GitHubSummaryProgressUpdate':
        """Factory for FAILED stage."""
        return cls(
            stage=ProgressStage.FAILED,
            error=error,
            message=f"Task failed: {error}"
        )

    @classmethod
    def timeout(cls, timed_out_users: List[str]) -> 'GitHubSummaryProgressUpdate':
        """Factory for TIMEOUT stage."""
        return cls(
            stage=ProgressStage.TIMEOUT,
            timed_out_users=timed_out_users,
            error=f"Timeout for {len(timed_out_users)} users",
            message=f"Task timed out processing {len(timed_out_users)} users"
        )
