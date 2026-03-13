"""
LLM Summarization Data Models

Immutable dataclasses for LLM-based activity summarization.
These models unify input parameters and support batching for large activity data.

See design doc: docs/github_activity_summary/02_LLM_ACTIVITY_ANALYSIS.md
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, Tuple, List, Callable, Protocol

from qm_app.services.github_service.models.models import (
    CommitActivityData,
    PRActivityData,
    UserActivityData,
    FileChangesFetchConfig
)
from qm_app.services.configuration_service import ConfigurationService


# =============================================================================
# Configuration Loading Models
# =============================================================================


@dataclass(frozen=True)
class GitHubSummaryLLMConfig:
    """
    LLM configuration loaded from github_service.yaml.

    Attributes:
        model: LLM model name (e.g., 'gpt-4o')
        max_input_tokens: Maximum input token limit for model
        safety_margin: Percentage of limit to use (e.g., 0.9 = 90%)
        prompt_overhead_tokens: Tokens reserved for prompt template
        cache_prefix: Cache key prefix for LLM responses
        cache_ttl_seconds: Cache TTL in seconds
    """
    model: str
    max_input_tokens: int
    safety_margin: float
    prompt_overhead_tokens: int
    cache_prefix: str
    cache_ttl_seconds: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubSummaryLLMConfig':
        """Load from config/github_service.yaml."""
        config = config_service.get_config("github_service")
        llm_config = config.get("github_summary", {}).get("llm", {})
        return cls(
            model=llm_config.get("model", "gpt-4o"),
            max_input_tokens=llm_config.get("max_input_tokens", 128000),
            safety_margin=llm_config.get("safety_margin", 0.9),
            prompt_overhead_tokens=llm_config.get("prompt_overhead_tokens", 2000),
            cache_prefix=llm_config.get("cache_prefix", "github_activity_summary"),
            cache_ttl_seconds=llm_config.get("cache_ttl_seconds", 3600),
        )


@dataclass(frozen=True)
class GitHubSummaryBatchingConfig:
    """
    Batching configuration loaded from github_service.yaml.

    Attributes:
        max_items_per_batch: Maximum commits + PRs per LLM call
        max_batches_warning: Log warning if batches exceed this count
        max_partial_summaries: Maximum partial summaries before truncation
    """
    max_items_per_batch: int
    max_batches_warning: int
    max_partial_summaries: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubSummaryBatchingConfig':
        """Load from config/github_service.yaml."""
        config = config_service.get_config("github_service")
        batching = config.get("github_summary", {}).get("batching", {})
        synthesis = batching.get("synthesis", {})
        return cls(
            max_items_per_batch=batching.get("max_items_per_batch", 20),
            max_batches_warning=batching.get("max_batches_warning", 10),
            max_partial_summaries=synthesis.get("max_partial_summaries", 20),
        )


@dataclass(frozen=True)
class GitHubSummaryFileChangesConfig:
    """
    File changes configuration loaded from github_service.yaml.

    Attributes:
        enabled: Whether file changes fetching is enabled
        include_patch: Whether to store full patch content
        max_preview_lines: Max lines per file for patch preview
        max_files_per_item: Max files to fetch per commit/PR
        max_llm_tokens_per_item: Token budget for LLM summary generation
        priority_extensions: File extensions to prioritize for LLM summary
        exclude_patterns: Glob patterns for files to exclude
    """
    enabled: bool
    include_patch: bool
    max_preview_lines: int
    max_files_per_item: int
    max_llm_tokens_per_item: int
    priority_extensions: Tuple[str, ...]
    exclude_patterns: Tuple[str, ...]

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubSummaryFileChangesConfig':
        """Load from config/github_service.yaml."""
        config = config_service.get_config("github_service")
        file_changes = config.get("github_summary", {}).get("fetching", {}).get("file_changes", {})
        return cls(
            enabled=file_changes.get("enabled", True),
            include_patch=file_changes.get("include_patch", True),
            max_preview_lines=file_changes.get("max_preview_lines", 20),
            max_files_per_item=file_changes.get("max_files_per_item", 50),
            max_llm_tokens_per_item=file_changes.get("max_llm_tokens_per_item", 2000),
            priority_extensions=tuple(file_changes.get("priority_extensions", [
                ".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".go"
            ])),
            exclude_patterns=tuple(file_changes.get("exclude_patterns", [
                "*.lock", "package-lock.json", "yarn.lock", "*.min.js", "*.min.css", "*.map"
            ])),
        )

    def to_fetch_config(self) -> 'FileChangesFetchConfig':
        """
        Convert to FileChangesFetchConfig for use with GitHubPRService.

        Returns:
            FileChangesFetchConfig instance with settings from config file
        """
        return FileChangesFetchConfig(
            fetch_file_changes=self.enabled,
            include_patch=self.include_patch,
            max_preview_lines=self.max_preview_lines,
            max_files_per_item=self.max_files_per_item,
            priority_extensions=self.priority_extensions,
            exclude_patterns=self.exclude_patterns,
            max_llm_tokens_per_item=self.max_llm_tokens_per_item,
        )


@dataclass(frozen=True)
class GitHubSummaryPromptConfig:
    """
    Prompt template configuration loaded from github_service.yaml.

    Attributes:
        prompt_file: YAML file containing primary prompt
        prompt_name: Name of primary prompt in YAML
        batch_prompt_file: YAML file containing batch prompt
        batch_prompt_name: Name of batch prompt in YAML
        synthesis_prompt_file: YAML file containing synthesis prompt
        synthesis_prompt_name: Name of synthesis prompt in YAML
    """
    prompt_file: str
    prompt_name: str
    batch_prompt_file: str
    batch_prompt_name: str
    synthesis_prompt_file: str
    synthesis_prompt_name: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubSummaryPromptConfig':
        """Load from config/github_service.yaml."""
        config = config_service.get_config("github_service")
        templates = config.get("github_summary", {}).get("templates", {})

        # Default prompt names if not in config
        return cls(
            prompt_file=templates.get("primary", "github_activity_summary.yaml"),
            prompt_name=templates.get("primary_name", "github-activity-summary"),
            batch_prompt_file=templates.get("batch", "github_activity_summary_batch.yaml"),
            batch_prompt_name=templates.get("batch_name", "github-activity-summary-batch"),
            synthesis_prompt_file=templates.get("synthesis", "github_activity_summary_synthesis.yaml"),
            synthesis_prompt_name=templates.get("synthesis_name", "github-activity-summary-synthesis"),
        )


@dataclass(frozen=True)
class GitHubSummaryGeneralConfig:
    """
    General service configuration loaded from github_service.yaml.

    Attributes:
        concurrency_limit: Max concurrent user processing
        default_timezone: Default timezone for requests
        activity_cache_ttl: TTL for fetched activity data
    """
    concurrency_limit: int
    default_timezone: str
    activity_cache_ttl: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubSummaryGeneralConfig':
        """Load from config/github_service.yaml."""
        config = config_service.get_config("github_service")
        summary = config.get("github_summary", {})
        fetching = summary.get("fetching", {})
        defaults = summary.get("defaults", {})

        return cls(
            concurrency_limit=fetching.get("max_concurrent_requests", 5),
            default_timezone=defaults.get("timezone", "UTC"),
            activity_cache_ttl=fetching.get("activity_cache_ttl_seconds", 3600),
        )


@dataclass(frozen=True)
class GitHubActivityAPIConfig:
    """
    Configuration for GitHub Activity Summary API.

    Loaded from config/github_service.yaml via ConfigurationService.
    YAML is the source of truth; dataclass defaults are fallbacks only.

    Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 3.2
    """
    per_user_timeout: int = 30        # Timeout per user in seconds
    total_task_timeout: int = 600     # Total task timeout in seconds
    task_ttl: int = 7200              # Celery task result TTL
    soft_time_limit: int = 1800       # Celery soft time limit
    time_limit: int = 3600            # Celery hard time limit
    max_user_count: int = 50          # Maximum users per request

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubActivityAPIConfig':
        """Load configuration from github_service.yaml."""
        config = config_service.get_config('github_service')
        api_config = config.get('activity_summary_api', {})
        timeout_config = api_config.get('timeout', {})
        celery_config = api_config.get('celery', {})

        return cls(
            per_user_timeout=timeout_config.get('per_user_seconds', 30),
            total_task_timeout=timeout_config.get('total_task_seconds', 600),
            task_ttl=celery_config.get('task_ttl_seconds', 7200),
            soft_time_limit=celery_config.get('soft_time_limit', 1800),
            time_limit=celery_config.get('time_limit', 3600),
            max_user_count=api_config.get('max_user_count', 50),
        )


@dataclass(frozen=True)
class GitHubResultStorageConfig:
    """
    Configuration for storing large Celery task results in MinIO.

    When result payload exceeds max_inline_size_kb, the full result is stored
    in MinIO and a presigned URL reference is returned instead.

    This addresses the Celery Result Payload Size risk where large
    GitHubActivitySummaryResponse payloads could exceed Redis limits.

    Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 4.4.3
    """
    enabled: bool = True
    max_inline_size_kb: int = 512  # 512 KB default threshold
    bucket: str = 'github-activity-results'
    ttl_days: int = 7
    presigned_url_expiry_hours: int = 24

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubResultStorageConfig':
        """Load configuration from github_service.yaml."""
        config = config_service.get_config('github_service')
        api_config = config.get('activity_summary_api', {})
        storage_config = api_config.get('result_storage', {})

        return cls(
            enabled=storage_config.get('enabled', True),
            max_inline_size_kb=storage_config.get('max_inline_size_kb', 512),
            bucket=storage_config.get('bucket', 'github-activity-results'),
            ttl_days=storage_config.get('ttl_days', 7),
            presigned_url_expiry_hours=storage_config.get('presigned_url_expiry_hours', 24),
        )


# =============================================================================
# Input Models (Unified)
# =============================================================================


@dataclass(frozen=True)
class LLMSummarizationRequest:
    """
    Unified input for LLM summarization methods.

    Groups related parameters to reduce method signature complexity.

    Attributes:
        github_user: GitHub username being summarized
        name: Display name (from team_owner.yaml)
        email: Email address (from team_owner.yaml)
        commits: Tuple of CommitActivityData from fetched activity
        prs: Tuple of PRActivityData from fetched activity
        time_range: Tuple of (start_time_iso, end_time_iso)
        timezone: User's timezone string (e.g., 'UTC')
    """
    github_user: str
    commits: Tuple[CommitActivityData, ...]
    prs: Tuple[PRActivityData, ...]
    time_range: Tuple[str, str]
    timezone: str
    name: Optional[str] = None
    email: Optional[str] = None

    @property
    def commit_count(self) -> int:
        """Total number of commits."""
        return len(self.commits)

    @property
    def pr_count(self) -> int:
        """Total number of PRs."""
        return len(self.prs)

    @property
    def total_items(self) -> int:
        """Total count of commits + PRs."""
        return self.commit_count + self.pr_count

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'github_user': self.github_user,
            'name': self.name,
            'email': self.email,
            'commit_count': self.commit_count,
            'pr_count': self.pr_count,
            'time_range': {
                'start_time': self.time_range[0],
                'end_time': self.time_range[1]
            },
            'timezone': self.timezone,
        }

    @classmethod
    def from_user_activity(
        cls,
        github_user: str,
        user_activity: 'UserActivityData',
        time_range: Tuple[str, str],
        timezone: str,
        name: Optional[str] = None,
        email: Optional[str] = None
    ) -> 'LLMSummarizationRequest':
        """
        Factory method to create from UserActivityData.

        Args:
            github_user: GitHub username
            user_activity: UserActivityData from fetch
            time_range: Tuple of (start_time_iso, end_time_iso)
            timezone: User's timezone
            name: Optional display name
            email: Optional email

        Returns:
            LLMSummarizationRequest instance
        """
        return cls(
            github_user=github_user,
            commits=user_activity.commits,
            prs=user_activity.prs,
            time_range=time_range,
            timezone=timezone,
            name=name,
            email=email,
        )


@dataclass(frozen=True)
class BatchSummarizationContext:
    """
    Context for batch summarization when activity exceeds batch limits.

    Attributes:
        request: Original LLMSummarizationRequest
        batch_index: Current batch number (0-indexed)
        total_batches: Total number of batches
        batch_commits: Tuple of CommitActivityData for this batch
        batch_prs: Tuple of PRActivityData for this batch
    """
    request: LLMSummarizationRequest
    batch_index: int
    total_batches: int
    batch_commits: Tuple[CommitActivityData, ...]
    batch_prs: Tuple[PRActivityData, ...]

    @property
    def batch_commit_count(self) -> int:
        """Number of commits in this batch."""
        return len(self.batch_commits)

    @property
    def batch_pr_count(self) -> int:
        """Number of PRs in this batch."""
        return len(self.batch_prs)

    @property
    def batch_total_items(self) -> int:
        """Total items in this batch."""
        return self.batch_commit_count + self.batch_pr_count


# =============================================================================
# Progress Tracking Models
# =============================================================================


class SummarizationStage(Enum):
    """Stages of the summarization process."""
    INITIALIZING = "initializing"
    FETCHING_ACTIVITY = "fetching_activity"
    GENERATING_SUMMARY = "generating_summary"
    BATCH_PROCESSING = "batch_processing"
    SYNTHESIZING = "synthesizing"
    AGGREGATING = "aggregating"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class SummarizationProgress:
    """
    Progress information for activity summarization.

    Designed for integration with:
    - Django Views (progress polling endpoints)
    - Celery tasks (task state updates)
    - WebSocket notifications

    Attributes:
        stage: Current stage of processing
        current_user: GitHub user currently being processed
        current_user_index: Index of current user (0-based)
        total_users: Total number of users to process
        current_batch: Current batch index (for batch processing)
        total_batches: Total batches for current user
        message: Human-readable status message
        percent_complete: Overall progress (0-100)
        details: Optional additional context
    """
    stage: SummarizationStage
    current_user: Optional[str] = None
    current_user_index: int = 0
    total_users: int = 0
    current_batch: int = 0
    total_batches: int = 0
    message: str = ""
    percent_complete: float = 0.0
    details: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for JSON serialization (Celery/API responses)."""
        return {
            'stage': self.stage.value,
            'current_user': self.current_user,
            'current_user_index': self.current_user_index,
            'total_users': self.total_users,
            'current_batch': self.current_batch,
            'total_batches': self.total_batches,
            'message': self.message,
            'percent_complete': round(self.percent_complete, 1),
            'details': self.details,
        }


# Type alias for progress callback function
# Can be sync or async callable
ProgressCallback = Callable[[SummarizationProgress], None]


class ProgressCallbackProtocol(Protocol):
    """
    Protocol for progress callback functions.

    Implementations can be:
    - Simple print function for CLI
    - Celery task.update_state() wrapper
    - WebSocket broadcast function
    - Django cache setter for polling

    Example implementations:

        # Simple CLI callback
        def cli_progress(progress: SummarizationProgress) -> None:
            print(f"[{progress.percent_complete:.0f}%] {progress.message}")

        # Celery task callback
        def celery_progress(progress: SummarizationProgress) -> None:
            current_task.update_state(
                state='PROGRESS',
                meta=progress.to_dict()
            )

        # Django cache callback (for polling)
        def cache_progress(task_id: str) -> ProgressCallback:
            def _callback(progress: SummarizationProgress) -> None:
                cache.set(f'task_progress_{task_id}', progress.to_dict(), 300)
            return _callback
    """

    def __call__(self, progress: SummarizationProgress) -> None:
        """Report progress update."""
        ...
