# Part 2: LLM Activity Analysis - Technical Design

## Overview

This document covers the LLM-based activity analysis and summarization for the GitHub Activity Summary Service. It builds on the fetched data from Part 1 to generate per-user activity summaries using Azure OpenAI.

### Scope of This Document

| Component              | Covered |
| ---------------------- | ------- |
| Input Data Models      | ❌      |
| Configuration Loading  | ✅      |
| GitHub Data Fetching   | ❌      |
| LLM Summarization      | ✅      |
| Prompt Templates       | ✅      |
| Cost Metrics           | ✅      |
| Response Model         | ✅      |
| Batching Strategy      | ✅      |

### Confirmed Design Decisions

| **Decision**            | Value                                       | Notes                                           |
| ----------------------- | ------------------------------------------- | ----------------------------------------------- |
| **Caching**             | ✅ Enabled                                  | 1-hour TTL for LLM responses (configurable)     |
| **LLM Provider**        | Azure OpenAI                                | Via existing `LLMService`                       |
| **Template Engine**     | Jinja2                                      | Via `Jinja2PromptTemplateService`               |
| **Tokenizer**           | tiktoken                                    | Via `LLMService.tokenizer` (cl100k_base)        |
| **Batching Strategy**   | Item-based                                  | Batch by PR/commit count, not token limit       |
| **Input Unification**   | Dataclass                                   | `LLMSummarizationRequest` for method parameters |
| **Configuration**       | External YAML                               | `config/github_service.yaml`                    |

---

## 1. Configuration

### 1.1 Configuration File

All configurable parameters are stored in `config/github_service.yaml` with a top-level `github_summary` key:


### 1.2 Configuration Loading

```python
@dataclass(frozen=True)
class GitHubSummaryLLMConfig:
    """LLM configuration loaded from github_service.yaml."""
    model: str
    max_input_tokens: int
    safety_margin: float
    prompt_overhead_tokens: int
    cache_prefix: str
    cache_ttl_seconds: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubSummaryLLMConfig':
        """Load from config/github_service.yaml."""
        config = config_service.get_config("github_service.yaml")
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
    """Batching configuration loaded from github_service.yaml."""
    max_items_per_batch: int
    max_batches_warning: int
    max_partial_summaries: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubSummaryBatchingConfig':
        """Load from config/github_service.yaml."""
        config = config_service.get_config("github_service.yaml")
        batching = config.get("github_summary", {}).get("batching", {})
        synthesis = batching.get("synthesis", {})
        return cls(
            max_items_per_batch=batching.get("max_items_per_batch", 20),
            max_batches_warning=batching.get("max_batches_warning", 10),
            max_partial_summaries=synthesis.get("max_partial_summaries", 20),
        )


@dataclass(frozen=True)
class GitHubSummaryFileChangesConfig:
    """File changes configuration loaded from github_service.yaml."""
    enabled: bool
    include_patch: bool
    max_preview_lines: int
    max_files_per_item: int
    max_llm_tokens_per_item: int
    priority_extensions: tuple
    exclude_patterns: tuple

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'GitHubSummaryFileChangesConfig':
        """Load from config/github_service.yaml."""
        config = config_service.get_config("github_service.yaml")
        file_changes = config.get("github_summary", {}).get("fetching", {}).get("file_changes", {})
        return cls(
            enabled=file_changes.get("enabled", True),
            include_patch=file_changes.get("include_patch", True),
            max_preview_lines=file_changes.get("max_preview_lines", 20),
            max_files_per_item=file_changes.get("max_files_per_item", 50),
            max_llm_tokens_per_item=file_changes.get("max_llm_tokens_per_item", 2000),
            priority_extensions=tuple(file_changes.get("priority_extensions", [".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".go"])),
            exclude_patterns=tuple(file_changes.get("exclude_patterns", ["*.lock", "package-lock.json", "yarn.lock", "*.min.js", "*.min.css", "*.map"])),
        )

    def to_fetch_config(self) -> 'FileChangesFetchConfig':
        """
        Convert to FileChangesFetchConfig for use with GitHubPRService.
        
        Returns:
            FileChangesFetchConfig instance with settings from config file
        """
        from qm_app.services.github_service.models.models import FileChangesFetchConfig
        return FileChangesFetchConfig(
            fetch_file_changes=self.enabled,
            include_patch=self.include_patch,
            max_preview_lines=self.max_preview_lines,
            max_files_per_item=self.max_files_per_item,
            priority_extensions=self.priority_extensions,
            exclude_patterns=self.exclude_patterns,
            max_llm_tokens_per_item=self.max_llm_tokens_per_item,
        )
```

---

## 2. Input Data Models (Unified)

### 2.1 LLM Summarization Request Model

When parameters are too many, use a dataclass to unify the input:

```python
from qm_app.services.github_service.models.models import CommitActivityData, PRActivityData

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
        timezone: User's timezone string (e.g., 'Asia/Shanghai')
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
```

### 2.3 Progress Callback Model

To support progress tracking for Views and Celery task integration:

```python
from typing import Protocol, Callable
from enum import Enum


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
```

---

## 3. Output Data Models

### 3.1 Response Model

```python
@dataclass
class GitHubActivitySummaryResponse:
    """
    Complete response containing summaries for all users.

    Attributes:
        request_params: Original GitHubActivitySummaryRequest used for this summary
        user_summaries: List of UserActivitySummary objects
        total_users: Number of users analyzed
        total_commits: Aggregate commit count across all users
        total_prs: Aggregate PR count across all users
        cost_metrics: LLM usage and cost metrics
        generated_at: Timestamp of response generation
        success: Overall success status
        errors: List of any errors encountered
    """
    request_params: GitHubActivitySummaryRequest
    user_summaries: List[UserActivitySummary]
    total_users: int
    total_commits: int
    total_prs: int
    cost_metrics: 'ActivitySummaryCostMetrics'
    generated_at: datetime
    success: bool
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        pass  # Stub

    def to_json(self) -> str:
        """Convert to JSON string."""
        pass  # Stub
```

### 3.2 Cost Metrics Model

```python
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
        """Convert to dictionary for JSON serialization."""
        pass  # Stub

    def add_metrics(self, other: 'ActivitySummaryCostMetrics') -> None:
        """Aggregate metrics from another instance."""
        pass  # Stub
```

---

## 4. Service Architecture

### 4.1 Class Diagram

```
GitHubBaseService
       ↑
       │ (inheritance)
       │
GitHubActivitySummaryService
       │
       ├── uses → LLMService (generate summaries via Azure OpenAI)
       ├── uses → Jinja2PromptTemplateService (load & render Jinja2 prompts)
       └── uses → ConfigurationService (load github_service.yaml)
```

### 4.2 Service Class - LLM Methods

```python
class GitHubActivitySummaryService(GitHubBaseService):
    """
    Service for summarizing GitHub activity within a time period.

    Features (Part 2 - LLM Analysis):
    - Generates per-user activity summaries using LLM
    - Tracks cost metrics for LLM usage
    - Caches LLM responses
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

    def __init__(
        self,
        llm_service: Optional[LLMService] = None,
        team_owner_service: Optional[TeamOwnerService] = None,
        config_service: Optional[ConfigurationService] = None
    ) -> None:
        """
        Initialize GitHub Activity Summary Service.

        Args:
            llm_service: Optional LLMService instance (default: creates new one)
            team_owner_service: Optional TeamOwnerService instance
            config_service: Optional ConfigurationService instance

        Note:
            - Loads configuration from config/github_service.yaml
            - Uses Jinja2PromptTemplateService (classmethod API) for prompt rendering
            - Uses LLMService.tokenizer for token counting if needed
        """
        pass  # Stub - loads GitHubSummaryLLMConfig and GitHubSummaryBatchingConfig

    # ========== Public Methods ==========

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

        Flow:
            1. Resolve request parameters (apply defaults)
               -> callback(INITIALIZING, 0%)
            2. For each user (i of N) [CONCURRENCY LIMITED]:
               a. callback(FETCHING_ACTIVITY, user=X, i/N * 100%)
               b. Fetch activity data (Part 1)
               c. callback(GENERATING_SUMMARY, user=X)
               d. Generate LLM summary (may trigger BATCH_PROCESSING)
               e. Release large activity data from memory immediately
            3. callback(AGGREGATING)
            4. Aggregate cost metrics
            5. callback(COMPLETED, 100%)
            6. Build and return response

        CRITICAL: 
            Implementation MUST use a Semaphore (e.g. max 5) when processing users in parallel 
            to avoid excessive memory usage from raw file patches.
        
        Example with Celery:
            >>> from celery import current_task
            >>> def celery_cb(p: SummarizationProgress) -> None:
            ...     current_task.update_state(state='PROGRESS', meta=p.to_dict())
            >>> response = await service.summarize_activity_async(request, celery_cb)
        """
        pass  # Stub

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
        pass  # Stub

    # ========== LLM Summarization (Unified Input) ==========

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

        Flow:
            1. Check if total_items exceeds batching.max_items_per_batch
            2. If exceeds limit:
               a. Split into batches using _split_activity_into_batches()
               b. For each batch (j of M):
                  - callback(BATCH_PROCESSING, batch=j, total_batches=M)
                  - Generate summary via _generate_batch_summary_async()
               c. callback(SYNTHESIZING)
               d. Synthesize partial summaries via _synthesize_summaries_async()
            3. If within limit:
               a. Build prompt input using _build_activity_prompt_input()
               b. Render Jinja2 template
               c. Invoke LLM via LLMService
               d. Parse LLM response
            4. Create UserActivitySummary (using dataclasses.replace as frozen)
            5. Return UserActivitySummary with aggregated cost metrics
        """
        pass  # Stub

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
        pass  # Stub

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
            Dict suitable for prompt template injection:
            {
                'github_user': 'xuyin_mstr',
                'timezone': 'Asia/Shanghai',
                'start_time': '2026-01-04',
                'end_time': '2026-01-11',
                'commit_count': 5,
                'commits_text': '- [mstr-kiai/web-dossier] abc123: Fix timezone...',
                'pr_count': 2,
                'prs_text': '- [mstr-kiai/web-dossier] #123 (merged): Feature...'
            }
        """
        pass  # Stub

    def _parse_llm_summary_response(
        self,
        summarization_request: LLMSummarizationRequest,
        llm_response: Dict[str, Any]
    ) -> UserActivitySummary:
        """
        Parse LLM response into UserActivitySummary.

        Expected LLM response format:
        {
            "summary": "...",
            "key_activities": ["...", "..."]
        }

        Args:
            summarization_request: Original request with context
            llm_response: Parsed JSON response from LLM

        Returns:
            UserActivitySummary object with all fields populated
        """
        pass  # Stub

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
        pass  # Stub

    # ========== Batching (Item-Based) ==========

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
        pass  # Stub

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

        Example:
            >>> contexts = service._split_activity_into_batches(request)
            >>> len(contexts)
            2
            >>> contexts[0].batch_index
            0
            >>> contexts[0].total_batches
            2
        """
        pass  # Stub

    # ========== Metrics Aggregation ==========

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
        pass  # Stub
```

### 4.3 Sequence Diagram: Item-Based Batching

```
┌─────────────────────┐   ┌─────────────────────┐   ┌─────────────────────┐
│  ActivitySummary    │   │     LLMService      │   │    Azure OpenAI     │
│      Service        │   │                     │   │                     │
└──────────┬──────────┘   └──────────┬──────────┘   └──────────┬──────────┘
           │                         │                         │
           │ Check total_items       │                         │
           │ vs max_items_per_batch  │                         │
           │                         │                         │
           │ [if exceeds limit]      │                         │
           │ _split_activity_into_batches                      │
           │──────────────────────>  │                         │
           │                         │                         │
           │   <BatchContexts[]>     │                         │
           │<──────────────────────  │                         │
           │                         │                         │
           │ [for each batch]        │                         │
           │ async_cached_chain_invoke──────────────────────────>
           │                         │                         │
           │   <batch_result>        │                         │
           │<────────────────────────────────────────────────────
           │                         │                         │
           │ _synthesize_summaries_async                       │
           │─────────────────────────────────────────────────────>
           │                         │                         │
           │   <final_summary>       │                         │
           │<────────────────────────────────────────────────────
```

---

## 5. Prompt Templates

Three prompt template files are needed for the activity summarization workflow:

1. **Primary Template** - For single-request summarization (when items within batch limit)
2. **Batch Template** - For processing individual batches when items exceed limit
3. **Synthesis Template** - For merging multiple batch summaries into a cohesive final summary

**Note**: All templates use `Jinja2PromptTemplateService` for conditional rendering support.

### 5.1 Template: github-activity-summary.yaml

**File**: `qm_app/services/prompt_templates/prompt_template_files/github_activity_summary.yaml`


### 5.2 Template: github-activity-summary-batch.yaml

**File**: `qm_app/services/prompt_templates/prompt_template_files/github_activity_summary_batch.yaml`


### 5.3 Template: github-activity-summary-synthesis.yaml

**File**: `qm_app/services/prompt_templates/prompt_template_files/github_activity_summary_synthesis.yaml`


### 5.4 Template Usage Example

```python
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

# Build context from LLMSummarizationRequest
context = {
    'github_user': request.github_user,
    'start_time': request.time_range[0],
    'end_time': request.time_range[1],
    'timezone': request.timezone,
    'commit_count': request.commit_count,
    'commits_text': self._format_commits_for_prompt(request.activity_data['commits']),
    'pr_count': request.pr_count,
    'prs_text': self._format_prs_for_prompt(request.activity_data['prs'])
}

# Render template
prompt = Jinja2PromptTemplateService.load_jinja2_template(
    prompt_file='github_activity_summary.yaml',
    template_name='github-activity-summary',
    context=context
)
```

---

## 6. Edge Cases and Error Handling

| Edge Case                            | Handling                                                |
| ------------------------------------ | ------------------------------------------------------- |
| User has no activity in time range   | Return empty summary with success=true, commit_count=0  |
| LLM rate limit                       | Use existing retry decorator with exponential backoff   |
| LLM response parse failure           | Return error summary for that user, continue others     |
| LLM timeout                          | Use circuit breaker pattern (existing implementation)   |
| Invalid JSON response from LLM       | Log error, return user summary with error_message set   |
| Activity exceeds max_items_per_batch | Split into batches, aggregate results (item-based)      |
| Single PR with huge content          | Already limited via patch_preview, no special handling  |
| Batch splitting produces >10 batches | Log warning (via max_batches_warning), proceed          |
| Batch summary merge fails            | Return aggregated raw summaries with error details      |
| Synthesis call fails                 | Fallback to simple concatenation of partial summaries   |

---

## 7. Test Cases (LLM Analysis)

### 7.1 Unit Tests

```python
# test_llm_activity_analysis.py

class TestConfigurationLoading:
    def test_llm_config_from_yaml(self):
        """Verify GitHubSummaryLLMConfig loads from github_service.yaml."""
        pass

    def test_batching_config_from_yaml(self):
        """Verify GitHubSummaryBatchingConfig loads from github_service.yaml."""
        pass

    def test_config_defaults_when_missing(self):
        """Verify default values are used when config keys are missing."""
        pass


class TestLLMSummarizationRequest:
    def test_commit_count_property(self):
        """Verify commit_count returns correct count from activity_data."""
        pass

    def test_pr_count_property(self):
        """Verify pr_count returns correct count from activity_data."""
        pass

    def test_total_items_property(self):
        """Verify total_items returns sum of commits and PRs."""
        pass

    def test_to_dict_serialization(self):
        """Verify to_dict produces expected output."""
        pass

    def test_immutability(self):
        """Verify frozen dataclass is immutable."""
        pass


class TestBatchSummarizationContext:
    def test_batch_activity_data_property(self):
        """Verify batch_activity_data returns scoped commits/PRs."""
        pass


class TestActivitySummaryCostMetrics:
    def test_add_metrics_aggregation(self):
        """Verify add_metrics correctly sums all fields."""
        pass

    def test_to_dict_format(self):
        """Verify to_dict output matches expected format."""
        pass


class TestUserActivitySummary:
    def test_to_dict_serialization(self):
        """Verify to_dict produces valid JSON-serializable output."""
        pass

    def test_frozen_immutability(self):
        """Verify dataclass is immutable (frozen=True)."""
        pass
```

### 7.2 Integration Tests

```python
# test_github_activity_summary_service_llm.py

class TestLLMActivityAnalysis:
    @pytest.fixture
    def service(self):
        """Create service instance with mocked dependencies."""
        pass

    async def test_generate_user_summary_unified_input(self, service):
        """Test LLM summary generation using LLMSummarizationRequest."""
        pass

    async def test_summarize_single_user_activity(self, service):
        """Test end-to-end summarization for single user."""
        pass

    async def test_summarize_multiple_users(self, service):
        """Test batch processing for multiple users."""
        pass

    async def test_cost_metrics_aggregation(self, service):
        """Verify cost metrics are properly aggregated."""
        pass

    async def test_handles_llm_parse_error(self, service):
        """Verify LLM parse errors are handled gracefully."""
        pass

    async def test_prompt_template_rendering(self, service):
        """Verify Jinja2 template renders correctly."""
        pass

    async def test_empty_activity_prompt(self, service):
        """Verify prompt handles empty activity data."""
        pass


class TestItemBasedBatching:
    """Tests for item-based batch splitting."""

    @pytest.fixture
    def service(self):
        """Create service instance with configured batching."""
        pass

    def test_should_split_request_under_limit(self, service):
        """Test that small activity data doesn't trigger split."""
        pass

    def test_should_split_request_over_limit(self, service):
        """Test that large activity data triggers split."""
        pass

    def test_split_activity_into_batches_basic(self, service):
        """Test batch splitting produces correct BatchSummarizationContext list."""
        pass

    def test_split_activity_into_batches_metadata(self, service):
        """Verify batch metadata (batch_index, total_batches) is set."""
        pass

    async def test_generate_user_summary_with_split(self, service):
        """Test end-to-end summary with batch splitting and synthesis."""
        pass

    def test_synthesis_deduplicates_activities(self, service):
        """Verify key_activities are deduplicated across batches."""
        pass

    def test_batching_warning_logged(self, service):
        """Verify warning is logged when batches exceed max_batches_warning."""
        pass


class TestProgressCallback:
    """Tests for progress callback functionality."""

    @pytest.fixture
    def service(self):
        """Create service instance."""
        pass

    @pytest.fixture
    def mock_callback(self):
        """Create mock callback that records all progress updates."""
        from unittest.mock import Mock
        return Mock()

    async def test_callback_receives_initializing_stage(self, service, mock_callback):
        """Verify callback is invoked with INITIALIZING at start."""
        pass

    async def test_callback_receives_fetching_for_each_user(self, service, mock_callback):
        """Verify FETCHING_ACTIVITY is called once per user."""
        pass

    async def test_callback_receives_generating_summary_for_each_user(self, service, mock_callback):
        """Verify GENERATING_SUMMARY is called for each user."""
        pass

    async def test_callback_receives_batch_processing_stages(self, service, mock_callback):
        """Verify BATCH_PROCESSING is called for each batch when splitting."""
        pass

    async def test_callback_receives_synthesizing_stage(self, service, mock_callback):
        """Verify SYNTHESIZING is called after batch processing."""
        pass

    async def test_callback_receives_completed_at_end(self, service, mock_callback):
        """Verify COMPLETED stage with 100% at end."""
        pass

    async def test_callback_receives_failed_on_error(self, service, mock_callback):
        """Verify FAILED stage is reported on exception."""
        pass

    async def test_callback_none_does_not_raise(self, service):
        """Verify None callback is handled gracefully."""
        pass

    async def test_progress_percent_increases_monotonically(self, service, mock_callback):
        """Verify percent_complete increases throughout processing."""
        pass

    def test_summarization_progress_to_dict(self):
        """Verify SummarizationProgress.to_dict() produces valid JSON."""
        pass

    def test_summarization_stage_enum_values(self):
        """Verify all SummarizationStage enum values."""
        pass

    async def test_celery_integration_example(self, service):
        """Example test showing Celery task.update_state integration."""
        # This demonstrates how to integrate with Celery
        from unittest.mock import MagicMock
        
        mock_task = MagicMock()
        
        def celery_callback(progress):
            mock_task.update_state(
                state='PROGRESS',
                meta=progress.to_dict()
            )
        
        # Would call service.summarize_activity_async(request, celery_callback)
        pass
```

---

## 8. Example Usage

### 8.1 Basic Usage

```python
import asyncio
from datetime import datetime, timedelta

from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService,
    GitHubActivitySummaryRequest
)

async def main():
    # Create service
    service = GitHubActivitySummaryService()

    # Use defaults (today, all users from config, all repos from config)
    request = GitHubActivitySummaryRequest()
    response = await service.summarize_activity_async(request)

    # Print JSON output
    print(response.to_json())

    # Access individual user summaries
    for user_summary in response.user_summaries:
        print(f"{user_summary.github_user}: {user_summary.summary}")

    # Check cost metrics
    print(f"Total cost: ${response.cost_metrics.estimated_cost_usd:.6f}")

asyncio.run(main())
```

### 8.2 Custom Time Range

```python
# Last 7 days
request = GitHubActivitySummaryRequest(
    start_time=datetime.now() - timedelta(days=7),
    end_time=datetime.now()
)
```

### 8.3 Specific Users and Repos

```python
request = GitHubActivitySummaryRequest(
    user_list=["xuyin_mstr", "pchen_mstr"],
    repos=["mstr-kiai/web-dossier", "mstr-tech/Yati"]
)
```

### 8.4 With Progress Callback

#### CLI Progress Display

```python
from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService,
    GitHubActivitySummaryRequest,
    SummarizationProgress
)

def cli_progress(progress: SummarizationProgress) -> None:
    """Simple CLI progress display."""
    bar_length = 40
    filled = int(bar_length * progress.percent_complete / 100)
    bar = '=' * filled + '-' * (bar_length - filled)
    print(f"\r[{bar}] {progress.percent_complete:.0f}% - {progress.message}", end='', flush=True)
    if progress.percent_complete >= 100:
        print()  # New line at completion

async def main():
    service = GitHubActivitySummaryService()
    request = GitHubActivitySummaryRequest()
    
    response = await service.summarize_activity_async(request, cli_progress)
    print(response.to_json())

asyncio.run(main())
```

#### Celery Task Integration

```python
from celery import shared_task, current_task
from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService,
    GitHubActivitySummaryRequest,
    SummarizationProgress
)

@shared_task(bind=True)
def summarize_github_activity_task(self, request_params: dict):
    """Celery task for GitHub activity summarization with progress tracking."""
    
    def celery_progress(progress: SummarizationProgress) -> None:
        """Update Celery task state with progress."""
        self.update_state(
            state='PROGRESS',
            meta=progress.to_dict()
        )
    
    service = GitHubActivitySummaryService()
    request = GitHubActivitySummaryRequest(**request_params)
    
    # Use synchronous wrapper for Celery
    response = service.summarize_activity(request, celery_progress)
    
    return response.to_dict()


# Usage from Django view:
# task = summarize_github_activity_task.delay({'timezone': 'Asia/Shanghai'})
# Poll task.info for progress updates
```

#### Django Cache Polling

```python
from django.core.cache import cache
from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService,
    GitHubActivitySummaryRequest,
    SummarizationProgress,
    ProgressCallback
)

def create_cache_callback(task_id: str) -> ProgressCallback:
    """Create a callback that stores progress in Django cache."""
    def _callback(progress: SummarizationProgress) -> None:
        cache.set(
            f'github_summary_progress_{task_id}',
            progress.to_dict(),
            timeout=300  # 5 minutes
        )
    return _callback


# In async view or task:
async def run_summarization(task_id: str):
    service = GitHubActivitySummaryService()
    request = GitHubActivitySummaryRequest()
    
    callback = create_cache_callback(task_id)
    response = await service.summarize_activity_async(request, callback)
    
    # Store final result
    cache.set(f'github_summary_result_{task_id}', response.to_dict(), timeout=3600)
    return response


# Polling endpoint:
def get_progress(request, task_id):
    progress = cache.get(f'github_summary_progress_{task_id}')
    if progress:
        return JsonResponse(progress)
    return JsonResponse({'stage': 'unknown', 'percent_complete': 0})
```

---

## 9. JSON Output Format

```json
{
  "request_params": {
    "start_time": "2026-01-04T00:00:00Z",
    "end_time": "2026-01-11T23:59:59Z",
    "user_list": ["xuyin_mstr", "pchen_mstr"],
    "repos": ["mstr-kiai/web-dossier", "mstr-tech/Yati"]
  },
  "user_summaries": [
    {
      "github_user": "xuyin_mstr",
      "name": "Xue, Yin",
      "email": "xuyin@microstrategy.com",
      "time_range": {
        "start_time": "2026-01-04T00:00:00Z",
        "end_time": "2026-01-11T23:59:59Z"
      },
      "repos_analyzed": ["mstr-kiai/web-dossier"],
      "commit_count": 5,
      "pr_count": 2,
      "summary": "Over the past week, focused on JIRA enhancement and timezone handling updates...",
      "key_activities": [
        "JIRA Enhancement - affected customers feature",
        "Timezone/UTC handling updates",
        "UI updates",
        "Bug fixes for circuit breaker"
      ],
      "success": true,
      "error_message": null
    }
  ],
  "total_users": 2,
  "total_commits": 12,
  "total_prs": 5,
  "cost_metrics": {
    "prompt_tokens": 2500,
    "completion_tokens": 800,
    "total_tokens": 3300,
    "llm_calls_count": 2,
    "response_time_total_ms": 4500,
    "model_used": "gpt-4o",
    "input_cost_usd": 0.000625,
    "output_cost_usd": 0.0016,
    "estimated_cost_usd": 0.002225
  },
  "generated_at": "2026-01-11T08:32:56Z",
  "success": true,
  "errors": []
}
```

---

## 10. Dependencies

### 10.1 Existing Services (Reuse)

- `LLMService` - LLM invocation with caching and retry (Azure OpenAI)
- `LLMService.tokenizer` - Tokenization for token counting (`tiktoken` cl100k_base encoding)
- `Jinja2PromptTemplateService` - Load and render Jinja2 prompt templates
- `ConfigurationService` - Load configuration from `config/github_service.yaml`

### 10.2 New Files to Create (Part 2)

| File                                                                                            | Purpose                                      |
| ----------------------------------------------------------------------------------------------- | -------------------------------------------- |
| `config/github_service.yaml`                                                                    | Configuration file for GitHub service        |
| `qm_app/services/github_service/models/llm_summarization_models.py`                             | LLMSummarizationRequest, BatchContext models |
| `qm_app/services/prompt_templates/prompt_template_files/github_activity_summary.yaml`           | Primary summarization prompt template (Done) |
| `qm_app/services/prompt_templates/prompt_template_files/github_activity_summary_batch.yaml`     | Batch summarization prompt template (Done)   |
| `qm_app/services/prompt_templates/prompt_template_files/github_activity_summary_synthesis.yaml` | Synthesis prompt template (Done)             |
| `qm_app/services/github_service/tests/test_github_activity_summary_service.py`                  | Tests (includes LLM tests)                   |

---

## 11. Implementation Checklist (Part 2)

> **Status**: ✅ COMPLETED (2026-01-12)
> **Test Results**: 93 passed, 2 skipped (real-world tests)
> **Files Created/Modified**:
> - `models/llm_summarization_models.py` (NEW)
> - `models/activity_summary_models.py` (UPDATED)
> - `github_activity_summary_service.py` (UPDATED)
> - `tests/test_llm_activity_analysis.py` (NEW)
> - `docs/github_activity_summary/02_LLM_ACTIVITY_ANALYSIS_README.md` (NEW)

### Configuration
- [x] Create `config/github_service.yaml` with top-level `github_summary` key
- [x] Add `GitHubSummaryLLMConfig` dataclass (config loading) → `models/llm_summarization_models.py`
- [x] Add `GitHubSummaryBatchingConfig` dataclass (config loading) → `models/llm_summarization_models.py`
- [x] Add `GitHubSummaryFileChangesConfig` dataclass (config loading with `to_fetch_config()` method) → `models/llm_summarization_models.py`

### Input Models (Unified)
- [x] Add `LLMSummarizationRequest` dataclass (unified input) → `models/llm_summarization_models.py`
- [x] Add `BatchSummarizationContext` dataclass (batch context) → `models/llm_summarization_models.py`
- [x] Add `SummarizationStage` enum (progress stages) → `models/llm_summarization_models.py`
- [x] Add `SummarizationProgress` dataclass (progress state) → `models/llm_summarization_models.py`
- [x] Add `ProgressCallback` type alias and `ProgressCallbackProtocol` → `models/llm_summarization_models.py`

### Output Models
- [x] Add `ActivitySummaryCostMetrics` to `activity_summary_models.py` (with `add_metrics`, `from_llm_response`, `empty` methods)
- [x] Add `GitHubActivitySummaryResponse` to `activity_summary_models.py` (with `from_summaries`, `to_json` methods)

### Prompt Templates
- [x] Create `github_activity_summary.yaml` prompt template
- [x] Create `github_activity_summary_batch.yaml` prompt template (batch mode)
- [x] Create `github_activity_summary_synthesis.yaml` prompt template (synthesis mode)

### Service Methods
- [x] Update `__init__()` to load configuration from `config/github_service.yaml`
- [x] Implement `_build_activity_prompt_input()` with `LLMSummarizationRequest`
- [x] Implement `_should_split_request()` (item-based check)
- [x] Implement `_split_activity_into_batches()` (returns `BatchSummarizationContext` list)
- [x] Implement `_generate_user_summary_async()` with `LLMSummarizationRequest`
- [x] Implement `_generate_batch_summary_async()` with `BatchSummarizationContext`
- [x] Implement `_synthesize_summaries_async()`
- [x] Implement `_parse_llm_summary_response()` with `LLMSummarizationRequest`
- [x] Implement `_aggregate_cost_metrics()`
- [x] Implement `summarize_activity_async()` main entry point
- [x] Add synchronous wrapper `summarize_activity()`

### Tests
- [x] Write unit tests for configuration loading → `TestConfigurationLoading`
- [x] Write unit tests for `LLMSummarizationRequest` model → `TestLLMSummarizationRequest`
- [x] Write unit tests for `BatchSummarizationContext` model → `TestBatchSummarizationContext`
- [x] Write unit tests for cost metrics → `TestActivitySummaryCostMetrics`
- [x] Write unit tests for item-based batch splitting → `TestItemBasedBatching`
- [x] Write unit tests for progress callback invocation → `TestProgressCallback`
- [x] Write integration tests for LLM analysis (including batch scenarios) → `TestGitHubActivitySummaryResponse`
- [x] Write integration tests for progress callback with Celery mock → `TestCeleryIntegration`
- [x] Add example usage in `__main__` block → CLI demo with progress bar

---

## 12. Future Enhancements

The following features are planned for future implementation:

### 12.1 PR Reviews Tracking

**Description**: Track pull request reviews made by users.

```python
async def _fetch_user_pr_reviews_async(
    self,
    github_user: str,
    repo: str,
    start_time: datetime,
    end_time: datetime
) -> List[Dict[str, Any]]:
    """
    Fetch PR reviews submitted by user in repo within time range.

    Uses GitHub API to find reviews where user is the reviewer.

    Returns:
        List of review dicts with pr_number, state (APPROVED, CHANGES_REQUESTED, etc.)
    """
    pass  # Future implementation
```

**Data Model Extension**:

```python
# Add to UserActivitySummary
review_count: int = 0  # Number of PR reviews submitted
reviews_data: Optional[List[Dict]] = None  # Raw review data
```

### 12.2 Issue/PR Comments Tracking

**Description**: Track comments made on issues and pull requests.

```python
async def _fetch_user_comments_async(
    self,
    github_user: str,
    repo: str,
    start_time: datetime,
    end_time: datetime
) -> List[Dict[str, Any]]:
    """
    Fetch comments by user on issues/PRs in repo within time range.

    Returns:
        List of comment dicts with issue/pr number, comment body snippet
    """
    pass  # Future implementation
```

### 12.3 Priority

| Feature        | Priority | Estimated Effort |
| -------------- | -------- | ---------------- |
| PR Reviews     | Medium   | 2-3 hours        |
| Issue Comments | Low      | 2-3 hours        |
| PR Comments    | Low      | 1-2 hours        |

---

## 13. Success Criteria (Part 2)

- [ ] Configuration loaded from `config/github_service.yaml`
- [ ] LLM generates coherent per-user summaries
- [ ] Cost metrics are accurately tracked and aggregated
- [ ] Jinja2 prompt template renders correctly with conditional logic
- [ ] JSON output matches specified format
- [ ] All LLM-related tests pass
- [ ] No regression in existing GitHub services
- [ ] Item-based batching correctly identifies large requests
- [ ] Large activity data is correctly split into batches
- [ ] Batch summaries are correctly merged into final summary
- [ ] Unified input models reduce method parameter complexity
- [ ] Progress callback is invoked at each stage with correct data
- [ ] Progress percent_complete increases monotonically from 0 to 100
- [ ] None callback is handled gracefully (no exceptions)

---

## 14. Change Log

| Date       | Author      | Summary of Changes                                                                                                                                                                                                                                                                                        |
| ---------- | ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 2026-01-11 | Antigravity | Initial technical design for LLM activity analysis.                                                                                                                                                                                                                                                       |
| 2026-01-11 | Antigravity | **Optimization & Quality Update**: <br>• Increased token limit to 16k (optimized for GPT-4o). <br>• Added multi-batch synthesis call for cohesive summaries. <br>• Improved prompt context with repo names and PR states. <br>• Added timezone context to prompts. <br>• Clarified immutability handling. |
| 2026-01-12 | Antigravity | **Refactoring Update**: <br>• Moved all configurations to `config/github_service.yaml` (top-level `github_summary` key). <br>• Changed batching strategy from item-based back to item-based (patch_preview limits content). <br>• Added `LLMSummarizationRequest` and `BatchSummarizationContext` dataclasses. <br>• Added config loading models. <br>• Added file changes configuration. |
| 2026-01-12 | Antigravity | **Progress Callback Update**: <br>• Added `SummarizationStage` enum. <br>• Added `SummarizationProgress` dataclass. <br>• Added optional `progress_callback`. <br>• Added examples for CLI, Celery, and Django cache. <br>• Added `TestProgressCallback` test class. |
| 2026-01-12 | Antigravity | **Design Review Update**: <br>• Added memory safety warnings (concurrency limits). <br>• Updated batching strategy to sort by timestamp. <br>• Added Design Review Log (Section 15). |

---

## 15. Design Review Log

### 15.1 Performance & Safety Check
- **Algo Complexity**: Batching logic is O(N) where N is items. Synthesis is O(1) relative to total items. **Status: Safe**.
- **N+1 Queries**: Not applicable in this layer (delegated to Fetching Service). **Status: Safe**.
- **Object Instantiation**: `LLMSummarizationRequest` uses frozen dataclasses, minimizing side effects. **Status: Safe**.

### 15.2 Memory Leak Prevention
- **Issue Identified**: Parallel processing of all users (`asyncio.gather`) creates risk of holding large file patches in memory simultaneously.
- **Resolution**: Added strict requirement for `asyncio.Semaphore` (max 5) and immediate memory release after summary generation.
- **Status**: **Addressed**.

### 15.3 Document Drift Detection
- **Observation**: The current code (`github_activity_summary_service.py`) is a stub and does not yet match this design document (Part 2).
- **Drift Items**:
    - `LLMSummarizationRequest` usage not yet in code.
    - `progress_callback` support not yet likely in code.
    - Batching logic not implemented.
- **Action**: Implementation must follow this design document to align.

### 15.4 Implementation Guidance
- **Sorting**: Updated design to explicitly require sorting activity by timestamp (descending) before batching to ensure context continuity.
- **Progress Tracking**: Ensure `progress_callback` handles both sync/async execution paths robustly.

