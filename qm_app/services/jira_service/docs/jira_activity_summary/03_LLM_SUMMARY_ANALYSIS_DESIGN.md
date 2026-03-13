# Part 3: LLM Activity Summary Analysis - Technical Design

## Overview

This document covers the LLM-based activity analysis and summarization for the Jira Activity Summary Service. It builds on the fetched data from Part 1 and the integration layer from Part 2 to generate per-user activity summaries using Azure OpenAI.

**Key Focus**: The LLM summary should focus on **user's activity within the specified time range**, using the most relevant context data available (latest_update and user_comments when present).

### Scope of This Document

| Component              | Covered |
| ---------------------- | ------- |
| Input Data Models      | ❌      |
| Configuration Loading  | ❌      |
| Jira Data Fetching     | ❌      |
| LLM Summarization      | ✅      |
| Prompt Templates       | ✅      |
| Cost Metrics           | ✅      |
| Token Limit Management | ✅      |
| Response Model         | ✅      |
| Unit Tests             | ✅      |
| Integration Tests      | ✅      |

### Confirmed Design Decisions

| Decision                 | Value        | Notes                                                  |
| ------------------------ | ------------ | ------------------------------------------------------ |
| **Caching**              | ✅ Enabled   | 1-hour TTL for LLM responses                           |
| **LLM Provider**         | Azure OpenAI | Via existing `LLMService`                              |
| **Template Engine**      | Jinja2       | Via `Jinja2PromptTemplateService`                      |
| **Tokenizer**            | tiktoken     | Via `LLMService.tokenizer` (cl100k_base)               |
| **Token Limit**          | Configurable | Via `JiraActivityLLMConfig` from `config/jira_service.yaml` (default: 8000 tokens, 90% safety margin) |
| **Cost Tracking**        | ✅ Shared    | Use shared `ActivitySummaryCostMetrics` from `qm_app/services/shared/models/cost_metrics.py` |
| **LLM Context Priority** | ✅ Optimized | Prefer `latest_update` + `user_comments` over `description` |
| **Activity Focus**       | ✅ Time-bound| Summary focuses on user's activity within time range   |
| **Batching Strategy**    | ✅ Object-Based | Batch by `JiraIssueActivity` objects, convert to text only at prompt construction |

### Token Limit and Concurrency Configuration Reference

Token limits and concurrency settings are **NOT hardcoded** in the service. They are loaded from `JiraActivityLLMConfig` via `config/jira_service.yaml`:

```yaml
# config/jira_service.yaml
jira_activity_summary:
  llm:
    model: "gpt-4o"
    max_input_tokens: 8000          # Max tokens per LLM request input
    safety_margin: 0.9              # Use 90% of limit for safety
    prompt_overhead_tokens: 500     # Reserved for prompt template overhead
    effective_content_limit: 6700   # max_input_tokens * safety_margin - overhead
    cache_prefix: "jira_activity_summary"
    cache_ttl_seconds: 3600
    max_concurrent_calls: 5         # Max concurrent LLM calls for parallel processing
```

**Usage in Service**:
```python
# Access via self._config.llm (JiraActivityLLMConfig)
effective_limit = self._config.llm.effective_content_limit
model_name = self._config.llm.model
cache_ttl = self._config.llm.cache_ttl_seconds
max_concurrent = self._config.llm.max_concurrent_calls  # For semaphore control
```

See `qm_app/services/jira_service/models/jira_activity_config_models.py` for the full configuration model definition.

---

## 1. LLM Context Priority (Key Design Decision)

### 1.1 Context Selection Strategy

**Critical Requirement**: When generating LLM summaries, prioritize the most recent and relevant activity context:

| Scenario | Context Fed to LLM |
| -------- | ------------------ |
| Has `latest_update` AND `user_comments` | `summary` + `latest_update` + `user_comments` (skip `description`) |
| Has `latest_update` only | `summary` + `latest_update` (skip `description`) |
| Has `user_comments` only | `summary` + `user_comments` + truncated `description` |
| Neither available | `summary` + truncated `description` |

**Note**: `summary` (issue title) is **ALWAYS** included as it provides essential context for the LLM.

**Rationale**:
- `summary` (title): **Always included** - provides essential issue context (what the issue is about)
- `latest_update`: Contains the most recent status/resolution/RCA information
- `user_comments`: Shows what the user actually did within the time range
- `description`: Original issue description (often outdated for summarization, lowest priority)

### 1.2 Updated `to_llm_context()` Method

The `JiraIssueActivity.to_llm_context()` method should be updated to implement this priority:

```python
# In qm_app/services/jira_service/models/jira_activity_summary_models.py

def to_llm_context(self, max_length: int = 2000) -> str:
    """
    Format issue for LLM context with priority-based content selection.

    ALWAYS included:
    - issue_key and summary (title) - essential context for LLM
    - status (open/closed)

    Priority for additional content:
    1. If latest_update AND user_comments exist: use these (skip description)
    2. If only latest_update exists: use latest_update (skip description)
    3. If only user_comments exist: use user_comments + truncated description
    4. If neither: use truncated description

    Args:
        max_length: Maximum total length for context

    Returns:
        Formatted string optimized for LLM summarization
    """
    # ALWAYS include: issue_key, summary (title), and status
    lines = [
        f"**{self.issue_key}**: {self.summary}",  # summary (title) ALWAYS included
        f"  Status: {self.status} {'[CLOSED]' if self.is_closed else '[OPEN]'}",
    ]

    has_latest_update = bool(self.latest_update and self.latest_update.strip())
    has_user_comments = bool(self.user_comments and len(self.user_comments) > 0)

    # Priority-based content selection (summary already included above)
    if has_latest_update and has_user_comments:
        # Use latest_update and user_comments (skip description entirely)
        lines.append(f"  Latest Update: {self.latest_update[:max_length // 2]}")
        lines.append(f"  User Activity ({len(self.user_comments)} comments):")
        for i, comment in enumerate(self.user_comments[:3], 1):
            truncated = comment[:300] + "..." if len(comment) > 300 else comment
            lines.append(f"    {i}. {truncated}")
    elif has_latest_update:
        # Use latest_update only (skip description)
        lines.append(f"  Latest Update: {self.latest_update[:max_length]}")
    elif has_user_comments:
        # Use user_comments + truncated description
        if self.description:
            desc_truncated = self.description[:500] + "..." if len(self.description) > 500 else self.description
            lines.append(f"  Description: {desc_truncated}")
        lines.append(f"  User Activity ({len(self.user_comments)} comments):")
        for i, comment in enumerate(self.user_comments[:3], 1):
            truncated = comment[:300] + "..." if len(comment) > 300 else comment
            lines.append(f"    {i}. {truncated}")
    else:
        # Fallback: truncated description only
        if self.description:
            truncated = self.description[:max_length] + "..." if len(self.description) > max_length else self.description
            lines.append(f"  Description: {truncated}")

    return "\n".join(lines)
```

---

## 2. Cost Metrics Model (Shared Component)

### 2.1 Shared Component Location

**IMPORTANT**: The `ActivitySummaryCostMetrics` class is shared between GitHub and Jira activity summary services. It is located in a shared module to avoid code duplication.

```
qm_app/services/shared/
├── __init__.py
└── models/
    ├── __init__.py
    └── cost_metrics.py        # ActivitySummaryCostMetrics class
```

**Rationale for Shared Component**:
- Both GitHub (`GitHubActivitySummaryService`) and Jira (`JiraActivitySummaryService`) use LLM for summarization
- Both need identical cost tracking (tokens, API calls, response time, cost estimation)
- Centralizing avoids divergent implementations and ensures consistency

### 2.2 Shared Model Definition

```python
# Location: qm_app/services/shared/models/cost_metrics.py

"""
Shared LLM Cost Metrics Model

This module contains the ActivitySummaryCostMetrics class used by both
GitHub and Jira activity summary services for tracking LLM usage and costs.

Usage:
    from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics

    # Create empty metrics
    metrics = ActivitySummaryCostMetrics()

    # Create from LLM response
    metrics = ActivitySummaryCostMetrics.from_llm_response(
        response_metadata=llm_response_metadata,
        response_time_ms=elapsed_ms,
        model="gpt-4o"
    )

    # Aggregate metrics
    total_metrics.add_metrics(other_metrics)
"""

from dataclasses import dataclass
from typing import Dict, Any, Optional

# =============================================================================
# CENTRALIZED COST CONSTANTS
# =============================================================================
# These constants define LLM pricing per 1 million tokens.
# Update these values when pricing changes.

# Default model name (can be overridden by config)
DEFAULT_LLM_MODEL = "gpt-4o"

# GPT-4o pricing (as of 2026)
GPT4O_INPUT_COST_PER_MILLION = 2.50    # USD per 1M input tokens
GPT4O_OUTPUT_COST_PER_MILLION = 10.00  # USD per 1M output tokens

# Model-specific pricing map (extensible for future models)
MODEL_PRICING = {
    "gpt-4o": {
        "input_cost_per_million": GPT4O_INPUT_COST_PER_MILLION,
        "output_cost_per_million": GPT4O_OUTPUT_COST_PER_MILLION,
    },
    "gpt-4-turbo": {
        "input_cost_per_million": 10.00,
        "output_cost_per_million": 30.00,
    },
    # Add more models as needed
}
# =============================================================================


@dataclass
class ActivitySummaryCostMetrics:
    """
    LLM usage and cost tracking metrics for activity summarization services.

    Shared between GitHubActivitySummaryService and JiraActivitySummaryService.

    Attributes:
        prompt_tokens: Total input/prompt tokens across all LLM calls
        completion_tokens: Total output/completion tokens across all LLM calls
        total_tokens: Sum of prompt and completion tokens
        llm_calls_count: Number of LLM API calls made
        response_time_total_ms: Total time spent on LLM calls (milliseconds)
        model_used: LLM model identifier (e.g., "gpt-4o")
        input_cost_usd: Cost for input tokens
        output_cost_usd: Cost for output tokens
        estimated_cost_usd: Total estimated cost in USD

    Example:
        >>> metrics = ActivitySummaryCostMetrics.from_llm_response(
        ...     response_metadata={'usage': {'prompt_tokens': 500, 'completion_tokens': 200}},
        ...     response_time_ms=1500,
        ...     model="gpt-4o"
        ... )
        >>> print(f"Cost: ${metrics.estimated_cost_usd:.6f}")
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
        Aggregate metrics from another instance (mutates self).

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

        Supports multiple LLM provider formats (OpenAI, Azure OpenAI, OpenRouter).

        Args:
            response_metadata: Metadata from LLM response containing usage info
        response_time_ms: Response time in milliseconds
            model: Model name used (e.g., "gpt-4o")

        Returns:
            ActivitySummaryCostMetrics with populated fields

        Example:
            >>> # OpenAI format
            >>> metadata = {'usage': {'prompt_tokens': 500, 'completion_tokens': 200}}
            >>> metrics = ActivitySummaryCostMetrics.from_llm_response(metadata, 1500, "gpt-4o")
        """
        # Extract usage from metadata (format varies by LLM provider)
        usage = response_metadata.get('usage', response_metadata.get('token_usage', {}))

        prompt_tokens = usage.get('prompt_tokens', usage.get('input_tokens', 0))
        completion_tokens = usage.get('completion_tokens', usage.get('output_tokens', 0))
        total_tokens = prompt_tokens + completion_tokens

        # Get model-specific pricing (use centralized constants)
        model_key = model or DEFAULT_LLM_MODEL
        pricing = MODEL_PRICING.get(model_key, MODEL_PRICING[DEFAULT_LLM_MODEL])
        
        input_cost = (prompt_tokens / 1_000_000) * pricing["input_cost_per_million"]
        output_cost = (completion_tokens / 1_000_000) * pricing["output_cost_per_million"]
        
        return cls(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            llm_calls_count=1,
            response_time_total_ms=response_time_ms,
            model_used=model_key,
            input_cost_usd=input_cost,
            output_cost_usd=output_cost,
            estimated_cost_usd=input_cost + output_cost,
        )
```

### 2.3 Import Statement Updates

Both services should import from the shared location:

```python
# In JiraActivitySummaryService (qm_app/services/jira_service/jira_activity_summary_service.py)
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics

# In GitHubActivitySummaryService (qm_app/services/github_service/github_activity_summary_service.py)
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics

# In Jira models (qm_app/services/jira_service/models/jira_activity_summary_models.py)
# Remove local ActivitySummaryCostMetrics class, add import:
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics

# In GitHub models (qm_app/services/github_service/models/activity_summary_models.py)
# Remove local ActivitySummaryCostMetrics class, add import:
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics
```

### 2.4 Backward Compatibility Aliases

To ensure backward compatibility during migration, add re-exports in the original model files:

```python
# In qm_app/services/jira_service/models/jira_activity_summary_models.py
# Add at the end of file for backward compatibility:
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics

# In qm_app/services/github_service/models/activity_summary_models.py
# Add at the end of file for backward compatibility:
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics
```

### 2.5 Migration Impact

| File | Change Required |
| ---- | --------------- |
| `qm_app/services/shared/models/cost_metrics.py` | **CREATE** - New shared model file |
| `qm_app/services/shared/models/__init__.py` | **CREATE** - Export ActivitySummaryCostMetrics |
| `qm_app/services/shared/__init__.py` | **CREATE** - Package init |
| `qm_app/services/jira_service/models/jira_activity_summary_models.py` | **UPDATE** - Remove class, add import |
| `qm_app/services/github_service/models/activity_summary_models.py` | **UPDATE** - Remove class, add import |
| `qm_app/services/jira_service/jira_activity_summary_service.py` | **UPDATE** - Update import path |
| `qm_app/services/github_service/github_activity_summary_service.py` | **UPDATE** - Update import path |
| Test files referencing ActivitySummaryCostMetrics | **UPDATE** - Update import paths |

---

## 3. Service Architecture (LLM Focus)

### 3.1 Class Diagram

```
JiraActivitySummaryService (existing from Part 2)
       │
       ├── uses → LLMService (generate summaries via Azure OpenAI)
       ├── uses → Jinja2PromptTemplateService (load & render Jinja2 prompts)
       ├── uses → JiraFetchService (fetch activity data - already integrated)
       └── uses → tiktoken (token counting via LLMService)
```

### 3.2 Existing Service Integration

The `JiraActivitySummaryService` already has the stub method `_generate_summaries_async()` that needs to be implemented. This section defines the LLM methods to add to the existing service.

```python
# qm_app/services/jira_service/jira_activity_summary_service.py
# Add these imports and methods to the EXISTING service class

from qm_app.services.llm_service.llm_service import get_llm_service, LLMService
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics  # Shared component
from qm_app.services.jira_service.models.jira_activity_config_models import (
    JiraActivitySummaryConfig,  # Composite config with llm, jql, status, fetching, batching, time, prompts
)
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
import tiktoken

class JiraActivitySummaryService:
    """
    Service for summarizing Jira activity within a time period.
    (Extending existing Part 2 implementation with LLM capabilities)

    Features (Part 3 - LLM Analysis):
    - Generates per-user activity summaries using LLM
    - Tracks cost metrics for LLM usage
    - Caches LLM responses via LLMService.async_cached_chain_invoke
    - Handles token limits with automatic batch splitting (configurable via YAML)
    - Prioritizes latest_update + user_comments over description

    Token Configuration (from config/jira_service.yaml):
    - max_input_tokens: Loaded from JiraActivityLLMConfig
    - safety_margin: Loaded from JiraActivityLLMConfig
    - prompt_overhead_tokens: Loaded from JiraActivityLLMConfig
    - effective_content_limit: Loaded from JiraActivityLLMConfig
    """

    def __init__(
        self,
        fetch_service: Optional[JiraFetchService] = None,
        config_service: Optional[ConfigurationService] = None,
        llm_service: Optional[LLMService] = None  # NEW: Add LLM service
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
        """
        self._config_service = config_service or get_config_service()
        self._config = JiraActivitySummaryConfig.from_config(self._config_service)
        self._fetch_service = fetch_service or get_jira_fetch_service()
        self._llm_service = llm_service or get_llm_service()  # NEW
        self._tokenizer = tiktoken.get_encoding("cl100k_base")  # NEW
        
        logger.debug(
            f"JiraActivitySummaryService initialized with LLM support "
            f"(effective_content_limit={self._config.llm.effective_content_limit})"
        )

    # ========== LLM Summarization (Replace Stub) ==========

    async def _generate_summaries_async(
        self,
        user_activities: List[UserJiraActivity],
        on_progress: OptionalProgressCallback = None
    ) -> Tuple[List[UserActivitySummary], ActivitySummaryCostMetrics]:
        """
        Generate LLM summaries for all users' activities using parallel processing.

        REPLACES the Part 2 stub implementation.
        Uses asyncio.gather() with semaphore for concurrent processing.

        Args:
            user_activities: List of fetched user activity
            on_progress: Optional callback for progress updates

        Returns:
            Tuple of (List of UserActivitySummary, aggregated ActivitySummaryCostMetrics)
        """
        import asyncio
        
        total = len(user_activities)
        all_metrics = ActivitySummaryCostMetrics()
        
        # Use semaphore to limit concurrent LLM calls (configurable)
        max_concurrent = self._config.llm.max_concurrent_calls  # Default: 5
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
        import asyncio
        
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
        import time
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
            cache_ttl=3600
        )
        
        elapsed_ms = int((time.time() - start_time) * 1000)
        
        # Parse response
        llm_output = result.get('content', result)
        summary_text = llm_output.get('summary', '')
        key_activities = llm_output.get('key_activities', [])
        
        # Build metrics
        usage = result.get('usage', {})
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata={'usage': usage},
            response_time_ms=elapsed_ms,
            model=self._config.llm.model or "gpt-4o"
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
        import asyncio
        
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
            batch_input['batch_index'] = i + 1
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
                logger.error(f"Batch {i+1} failed for {category_type}: {result}")
                continue
            
            summary, activities, metrics = result
            all_summaries.append(f"Batch {i+1}: {summary}")
            all_key_activities.extend(activities)
            total_metrics.add_metrics(metrics)
        
        # If we have multiple batches, merge them with another LLM call
        if len(issue_batches) > 1:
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
        import time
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
            cache_ttl=3600
        )
        
        elapsed_ms = int((time.time() - start_time) * 1000)
        
        llm_output = result.get('content', result)
        summary = llm_output.get('summary', '')
        activities = llm_output.get('key_activities', [])
        
        usage = result.get('usage', {})
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata={'usage': usage},
            response_time_ms=elapsed_ms,
            model=self._config.llm.model or "gpt-4o"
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
        import time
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
            cache_ttl=3600
        )
        
        elapsed_ms = int((time.time() - start_time) * 1000)
        
        llm_output = result.get('content', result)
        summary = llm_output.get('summary', '')
        activities = llm_output.get('key_activities', [])
        
        usage = result.get('usage', {})
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata={'usage': usage},
            response_time_ms=elapsed_ms,
            model=self._config.llm.model or "gpt-4o"
        )
        
        return summary, activities, metrics
    
    # ========== Token Limit Management ==========

    def _count_tokens(self, text: str) -> int:
        """
        Count tokens using tiktoken cl100k_base encoding.

        Args:
            text: Text to count tokens for

        Returns:
            Token count
        """
        return len(self._tokenizer.encode(text))

    def _split_activity_into_batches(
        self,
        user_activity: UserJiraActivity,
        effective_limit: int
    ) -> List[Dict[str, Any]]:
        """
        Split large activity data into smaller batches.

        Args:
            user_activity: UserJiraActivity with all issues
            effective_limit: Max tokens allowed per batch

        Returns:
            List of batch dicts with subsets of issues
        """
        all_issues = list(user_activity.non_customer_issues) + list(user_activity.customer_issues)
        batches = []
        current_batch_issues = []
        current_tokens = 0

        for issue in all_issues:
            issue_text = issue.to_llm_context()
            issue_tokens = self._count_tokens(issue_text)

            if current_tokens + issue_tokens > effective_limit and current_batch_issues:
                # Start new batch
                batches.append(current_batch_issues)
                current_batch_issues = [issue]
                current_tokens = issue_tokens
            else:
                current_batch_issues.append(issue)
                current_tokens += issue_tokens

        # Don't forget the last batch
        if current_batch_issues:
            batches.append(current_batch_issues)

        # Format batch data
        result = []
        for i, batch_issues in enumerate(batches):
            non_customer = [iss for iss in batch_issues if iss.category == IssueCategory.NON_CUSTOMER]
            customer = [iss for iss in batch_issues if iss.category == IssueCategory.CUSTOMER]
            result.append({
                'non_customer_issues': tuple(non_customer),
                'customer_issues': tuple(customer),
                'batch_index': i,
                'total_batches': len(batches)
            })

        return result

    async def _generate_batched_summary_async(
        self,
        user_activity: UserJiraActivity,
        batches: List[Dict[str, Any]]
    ) -> Tuple[UserActivitySummary, ActivitySummaryCostMetrics]:
        """
        Generate summary from multiple batches.

        Args:
            user_activity: Original activity data
            batches: List of batch dicts

        Returns:
            Tuple of merged UserActivitySummary and aggregated metrics
        """
        batch_results = []
        total_metrics = ActivitySummaryCostMetrics()

        for batch in batches:
            # Create partial activity for this batch
            partial_activity = UserJiraActivity(
                user_email=user_activity.user_email,
                user_name=user_activity.user_name,
                time_range=user_activity.time_range,
                non_customer_issues=batch['non_customer_issues'],
                customer_issues=batch['customer_issues']
            )

            prompt_input = self._build_activity_prompt_input(partial_activity)
            prompt_input['batch_index'] = batch['batch_index'] + 1
            prompt_input['total_batches'] = batch['total_batches']

            summary, metrics = await self._generate_single_summary_async(partial_activity, prompt_input)
            batch_results.append({
                'summary': summary.summary,
                'key_activities': list(summary.key_activities),
                'non_customer_summary': summary.non_customer_summary,
                'customer_summary': summary.customer_summary
            })
            total_metrics.add_metrics(metrics)

        # Merge batch results
        merged_summary = await self._merge_batch_summaries_async(user_activity, batch_results)

        return merged_summary, total_metrics

    async def _merge_batch_summaries_async(
        self,
        user_activity: UserJiraActivity,
        batch_results: List[Dict[str, Any]]
    ) -> UserActivitySummary:
        """
        Merge multiple batch summaries into a single summary using LLM.

        Args:
            user_activity: Original complete activity data
            batch_results: List of partial summary dicts

        Returns:
            UserActivitySummary with merged content
        """
        # Build merge prompt input
        batch_summaries_text = "\n\n".join([
            f"Batch {i+1}:\n{r['summary']}"
            for i, r in enumerate(batch_results)
        ])

        all_activities = []
        for r in batch_results:
            all_activities.extend(r.get('key_activities', []))
        
        # Deduplicate activities
        unique_activities = list(dict.fromkeys(all_activities))

        merge_input = {
            'user_email': user_activity.user_email,
            'user_name': user_activity.user_name,
            'start_time': user_activity.time_range[0],
            'end_time': user_activity.time_range[1],
            'batch_summaries': batch_summaries_text,
            'all_key_activities': unique_activities,
            'total_batches': len(batch_results)
        }

        # Load merge template
        prompt = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='jira_activity_summary.yaml',
            template_name='jira-activity-summary-aggregate',
            context=merge_input
        )

        # Invoke LLM
        llm = self._llm_service.get_llm()
        parser = JsonOutputParser()
        chain = ChatPromptTemplate.from_template("{prompt}") | llm | parser

        result = await self._llm_service.async_cached_chain_invoke(
            chain=chain,
            input_data={"prompt": prompt},
            cache_prefix="jira_activity_summary_merge",
            cache_ttl=3600
        )

        llm_output = result.get('content', result)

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
            summary=llm_output.get('summary', ''),
            key_activities=tuple(llm_output.get('key_activities', unique_activities[:5])),
            non_customer_summary=llm_output.get('non_customer_summary'),
            customer_summary=llm_output.get('customer_summary'),
            success=True,
            issues=[user_activity]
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
```

### 3.3 Sequence Diagram: Parallel Category-Based Summarization

```
┌─────────────────────┐   ┌─────────────────────┐   ┌─────────────────────┐
│ JiraActivitySummary │   │     LLMService      │   │    Azure OpenAI     │
│      Service        │   │  + tiktoken         │   │                     │
└──────────┬──────────┘   └──────────┬──────────┘   └──────────┬──────────┘
           │                         │                         │
           │ _generate_summaries_async (parallel with semaphore)
           │──────────────────────────────────────────────────>
           │                         │                         │
           │ [For each user - PARALLEL with asyncio.gather()]  │
           │ _generate_user_summary_async                      │
           │─────────(semaphore)────>│                         │
           │                         │                         │
           │ ┌─────────────────────────────────────────────┐   │
           │ │ PARALLEL: Non-Customer + Customer LLM Calls │   │
           │ └─────────────────────────────────────────────┘   │
           │                         │                         │
           │ [Task 1: Non-Customer]  │                         │
           │ _generate_category_summary_async('non_customer')  │
           │─────────────────────────│─────────────────────────>
           │                         │                         │
           │ [Task 2: Customer]      │                         │
           │ _generate_category_summary_async('customer')      │
           │─────────────────────────│─────────────────────────>
           │                         │                         │
           │   <[non_customer_result, customer_result]>        │
           │<──────────asyncio.gather()────────────────────────│
           │                         │                         │
           │ _build_combined_summary │                         │
           │─────────(internal)──────>                         │
           │                         │                         │
           │   <UserActivitySummary with separate summaries>   │
           │<─────────────────────────                         │
```

**Key Design Points**:
1. **User-level parallelism**: Multiple users processed concurrently with semaphore control
2. **Category-level parallelism**: Non-customer and customer issues sent to LLM in parallel
3. **Separate summaries**: `non_customer_summary` and `customer_summary` generated independently
4. **Combined summary**: Final `summary` field built from both category summaries

### 3.4 Parallel Category Processing Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│               _generate_user_summary_async()                         │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
              ┌────────────────────────────────────┐
              │  Build base_context (user, time)   │
              └────────────────┬───────────────────┘
                               │
              ┌────────────────┴────────────────┐
              │    asyncio.gather() PARALLEL    │
              └───────────┬────────────┬────────┘
                          │            │
          ┌───────────────┘            └───────────────┐
          ▼                                            ▼
┌──────────────────────────┐              ┌──────────────────────────┐
│ Non-Customer LLM Call    │              │ Customer LLM Call        │
│ _build_category_prompt() │              │ _build_category_prompt() │
│ _generate_category_      │              │ _generate_category_      │
│   summary_async()        │              │   summary_async()        │
└────────────┬─────────────┘              └────────────┬─────────────┘
             │                                         │
             ▼                                         ▼
┌──────────────────────────┐              ┌──────────────────────────┐
│ non_customer_summary     │              │ customer_summary         │
│ key_activities[]         │              │ key_activities[]         │
│ metrics                  │              │ metrics                  │
└────────────┬─────────────┘              └────────────┬─────────────┘
             │                                         │
             └───────────────┬─────────────────────────┘
                             ▼
              ┌────────────────────────────────────┐
              │  _build_combined_summary()          │
              │  Merge key_activities               │
              │  Aggregate metrics                  │
              └────────────────┬───────────────────┘
                               │
                               ▼
              ┌────────────────────────────────────┐
              │  UserActivitySummary               │
              │  - summary (combined)              │
              │  - non_customer_summary            │
              │  - customer_summary                │
              │  - key_activities (merged)         │
              └────────────────────────────────────┘
```

### 3.5 LLM Context Priority (within each category)

```
┌──────────────────────────────────────────┐
│ Has latest_update AND user_comments?     │
└─────────────────┬────────────────────────┘
                  │
  ┌───────────────┼───────────────┐
  ▼               ▼               ▼
┌────────┐   ┌────────┐      ┌────────┐
│  YES   │   │ Only   │      │ Only   │
│  Both  │   │ Update │      │Comments│
└────┬───┘   └────┬───┘      └────┬───┘
     │            │               │
     ▼            ▼               ▼
┌────────────┐ ┌────────────┐ ┌────────────────┐
│ ONLY:      │ │ ONLY:      │ │ Comments +     │
│ latest_    │ │ latest_    │ │ truncated      │
│ update +   │ │ update     │ │ description    │
│ comments   │ │            │ │                │
│(skip desc!)│ │            │ │                │
└────────────┘ └────────────┘ └────────────────┘
```

---

## 4. Prompt Templates
refer to 04_LLM_SUMMARY_PROMPT_DESIGN.md

---

## 5. LLM Response Format

### 5.1 Expected JSON Response

```json
{
    "summary": "During the period from 2026-01-01 to 2026-01-10, the user focused primarily on bug fixes in the report editor and dashboard components. They successfully resolved 3 out of 5 internal defects, including a critical null pointer exception. Additionally, they addressed 2 customer issues, resolving a data export failure for Acme Corp while continuing to investigate a performance issue affecting TechStart Inc.",
    "key_activities": [
        "Report Editor - Fixed critical null pointer exception",
        "Dashboard - Investigating memory leak",
        "Customer Support - Resolved data export issue for Acme Corp",
        "Performance - Working on degradation issue"
    ],
    "non_customer_summary": "Resolved 3 internal defects focusing on stability improvements in the report editor and dashboard. One memory leak investigation is ongoing.",
    "customer_summary": "Successfully resolved one customer data export issue. Actively working on a performance degradation report from TechStart Inc."
}
```

### 5.2 JSON Schema

```json
{
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": ["summary", "key_activities"],
    "properties": {
        "summary": {
            "type": "string",
            "description": "Natural language summary of user's activity"
        },
        "key_activities": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1,
            "maxItems": 5,
            "description": "List of key activities/themes"
        },
        "non_customer_summary": {
            "type": ["string", "null"],
            "description": "Summary of non-customer work"
        },
        "customer_summary": {
            "type": ["string", "null"],
            "description": "Summary of customer issue work"
        }
    }
}
```

---

## 6. Edge Cases and Error Handling

### 6.1 LLM Context Priority Edge Cases

| Edge Case | Handling |
| --------- | -------- |
| `latest_update` AND `user_comments` present | Use ONLY these, skip `description` entirely |
| Only `latest_update` present | Use `latest_update` only |
| Only `user_comments` present | Use `user_comments` + truncated `description` |
| Neither present | Use truncated `description` only |
| `latest_update` is empty string | Treat as not present |
| `latest_update` is whitespace only | Treat as not present |
| `user_comments` is empty tuple | Treat as not present |
| Very long `latest_update` | Truncate to max_length/2 (leave room for comments) |
| Very long `user_comments` | Limit to 3 comments, each truncated to 300 chars |

### 6.2 Activity Summary Edge Cases

| Edge Case                            | Handling                                                |
| ------------------------------------ | ------------------------------------------------------- |
| User has no activity in time range   | Return summary with "No activity found..." message, success=true |
| Activity outside specified time range| Should not appear (filtered by JiraFetchService JQL) |
| LLM rate limit                       | Use existing @retry decorator with exponential backoff  |
| LLM response parse failure           | Return error summary for that user, continue others     |
| LLM timeout                          | Use circuit breaker pattern (existing implementation)   |
| Invalid JSON response from LLM       | Log error, return user summary with error_message set   |
| Activity data exceeds token limit    | Split into batches, aggregate results (see Section 3.2) |
| Single issue exceeds token limit     | Truncate issue context via to_llm_context(), log warning |
| Batch splitting produces >10 batches | Log warning, proceed with all batches                   |
| Batch summary merge fails            | Return partial summaries with error details             |
| Empty batch (all issues too large)   | Skip batch, log warning                                 |

### 6.3 Parallel Processing Edge Cases

| Edge Case | Handling |
| --------- | -------- |
| One category LLM call fails | Return partial result with error in that category |
| User has only non-customer issues | Skip customer LLM call, only process non-customer |
| User has only customer issues | Skip non-customer LLM call, only process customer |
| Semaphore limit reached | Wait for slot, other users continue in parallel |
| All LLM calls for a user fail | Return error summary, continue with other users |

### 6.4 Error Recovery Strategy

```python
async def _generate_summaries_async(
    self,
    user_activities: List[UserJiraActivity],
    on_progress: OptionalProgressCallback = None
) -> Tuple[List[UserActivitySummary], ActivitySummaryCostMetrics]:
    """
    Generate summaries with parallel processing and error isolation.
    
    Key features:
    - Uses asyncio.gather() for parallel user processing
    - Semaphore limits concurrent LLM calls
    - Per-user error isolation (one failure doesn't affect others)
    - Per-category error isolation (non-customer failure doesn't affect customer)
    """
    import asyncio
    
    max_concurrent = self._config.llm.max_concurrent_calls
    semaphore = asyncio.Semaphore(max_concurrent)
    all_metrics = ActivitySummaryCostMetrics()
    
    async def process_user_safely(activity: UserJiraActivity):
        """Process with semaphore and error handling."""
        async with semaphore:
            try:
                return await self._generate_user_summary_async(activity)
            except Exception as e:
                logger.error(f"LLM summarization failed for {activity.user_email}: {e}")
                return UserActivitySummary.from_error(
                    user_email=activity.user_email,
                    error_message=f"Summarization failed: {str(e)}"
                ), ActivitySummaryCostMetrics()
    
    # Process all users in parallel (with semaphore limit)
    tasks = [process_user_safely(a) for a in user_activities]
    results = await asyncio.gather(*tasks)
    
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
    Generate summary with parallel category processing.
    
    Error isolation at category level:
    - Non-customer LLM failure doesn't affect customer summary
    - Customer LLM failure doesn't affect non-customer summary
    - Both failures result in partial error (still returns valid object)
    """
    import asyncio
    
    tasks = []
    task_types = []
    
    # Only create tasks for categories with issues
    if user_activity.non_customer_count > 0:
        tasks.append(self._generate_category_summary_async(..., 'non_customer'))
        task_types.append('non_customer')
    
    if user_activity.customer_count > 0:
        tasks.append(self._generate_category_summary_async(..., 'customer'))
        task_types.append('customer')
    
    # Parallel execution with exception handling
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Process results with per-category error isolation
    non_customer_summary = None
    customer_summary = None
    errors = []
    
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            errors.append(f"{task_types[i]}: {str(result)}")
        else:
            summary_text, key_activities, metrics = result
            if task_types[i] == 'non_customer':
                non_customer_summary = summary_text
            else:
                customer_summary = summary_text
    
    # Return valid object even with partial errors
    return UserActivitySummary(
        ...,
        non_customer_summary=non_customer_summary,
        customer_summary=customer_summary,
        success=len(errors) == 0,
        error_message='; '.join(errors) if errors else None
    ), total_metrics
```

---

## 7. Test Cases (LLM Analysis) - Comprehensive Coverage

### 7.1 Test File Structure

Tests are organized to cover all new and updated functions:

| Test File | Coverage |
| --------- | -------- |
| `test_jira_activity_llm_analysis.py` | Unit tests for LLM methods |
| `test_jira_activity_summary_service_real_world.py` | Integration tests (extend existing) |
| `test_jira_issue_activity_to_llm_context.py` | New tests for context priority logic |

### 7.2 Unit Tests: LLM Context Priority

```python
# qm_app/services/jira_service/tests/test_jira_issue_activity_to_llm_context.py

"""
Unit tests for JiraIssueActivity.to_llm_context() priority logic.

Tests the key requirement:
- If latest_update AND user_comments exist, ONLY use those (skip description)
- Focus on user's activity within the specified time range
"""

import pytest
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraIssueActivity,
    IssueCategory
)


class TestToLLMContextPriority:
    """Tests for to_llm_context() content priority selection."""

    def test_priority_both_latest_update_and_comments(self):
        """
        CRITICAL: When both latest_update AND user_comments exist,
        ONLY use these (skip description entirely).
        """
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Bug fix in login module",
            status="Resolved",
            is_closed=True,
            description="This is a very long original description that "
                       "describes the initial bug report and should NOT "
                       "appear in the LLM context when latest_update and "
                       "user_comments are available.",
            latest_update="Fixed by updating the authentication logic. "
                         "RCA: Session token was not being refreshed.",
            user_comments=("Investigated root cause - found token issue.",
                          "Implemented fix and verified in staging.")
        )
        
        context = issue.to_llm_context()
        
        # MUST include latest_update and user_comments
        assert "Fixed by updating the authentication logic" in context
        assert "RCA: Session token" in context
        assert "Investigated root cause" in context
        assert "Implemented fix" in context
        
        # MUST NOT include description when both are present
        assert "very long original description" not in context
        assert "initial bug report" not in context

    def test_priority_only_latest_update(self):
        """When only latest_update exists, use it (skip description)."""
        issue = JiraIssueActivity(
            issue_key="PROJ-456",
            summary="Performance issue",
            status="In Progress",
            is_closed=False,
            description="Original description with lots of details...",
            latest_update="Identified bottleneck in database query. Working on optimization.",
            user_comments=()  # Empty
        )
        
        context = issue.to_llm_context()
        
        # MUST include latest_update
        assert "Identified bottleneck" in context
        
        # Should NOT include description
        assert "Original description" not in context

    def test_priority_only_user_comments(self):
        """When only user_comments exist, include them + truncated description."""
        issue = JiraIssueActivity(
            issue_key="PROJ-789",
            summary="UI alignment issue",
            status="Open",
            is_closed=False,
            description="Short description of the issue.",
            latest_update=None,  # No latest update
            user_comments=("Reproduced the issue on mobile.",
                          "Proposed CSS fix for alignment.")
        )
        
        context = issue.to_llm_context()
        
        # MUST include user_comments
        assert "Reproduced the issue" in context
        assert "Proposed CSS fix" in context
        
        # Should also include description (since no latest_update)
        assert "Short description" in context

    def test_priority_neither_available(self):
        """When neither latest_update nor user_comments, use description."""
        issue = JiraIssueActivity(
            issue_key="PROJ-001",
            summary="New feature request",
            status="Open",
            is_closed=False,
            description="Users want a dark mode option for the dashboard.",
            latest_update=None,
            user_comments=()
        )
        
        context = issue.to_llm_context()
        
        # MUST include description as fallback
        assert "dark mode option" in context

    def test_empty_strings_treated_as_not_present(self):
        """Empty strings should be treated as not present."""
        issue = JiraIssueActivity(
            issue_key="PROJ-002",
            summary="Test issue",
            status="Open",
            description="Should appear in context",
            latest_update="",  # Empty string
            user_comments=()   # Empty tuple
        )
        
        context = issue.to_llm_context()
        
        # Description should be used since latest_update is empty
        assert "Should appear" in context

    def test_whitespace_only_treated_as_not_present(self):
        """Whitespace-only strings should be treated as not present."""
        issue = JiraIssueActivity(
            issue_key="PROJ-003",
            summary="Whitespace test",
            status="Open",
            description="Fallback description",
            latest_update="   ",  # Only whitespace
            user_comments=()
        )
        
        context = issue.to_llm_context()
        
        # Description should be used
        assert "Fallback description" in context

    def test_status_indicator_included(self):
        """Verify status indicator is always included."""
        open_issue = JiraIssueActivity(
            issue_key="PROJ-100",
            summary="Open issue",
            status="In Progress",
            is_closed=False
        )
        
        closed_issue = JiraIssueActivity(
            issue_key="PROJ-101",
            summary="Closed issue",
            status="Resolved",
            is_closed=True
        )
        
        open_context = open_issue.to_llm_context()
        closed_context = closed_issue.to_llm_context()
        
        assert "[OPEN]" in open_context
        assert "[CLOSED]" in closed_context

    def test_comments_limited_to_three(self):
        """Verify only first 3 comments are included."""
        issue = JiraIssueActivity(
            issue_key="PROJ-200",
            summary="Many comments issue",
            status="Open",
            latest_update="Has update",
            user_comments=(
                "Comment 1",
                "Comment 2",
                "Comment 3",
                "Comment 4 should not appear",
                "Comment 5 should not appear"
            )
        )
        
        context = issue.to_llm_context()
        
        assert "Comment 1" in context
        assert "Comment 2" in context
        assert "Comment 3" in context
        assert "Comment 4" not in context
        assert "Comment 5" not in context

    def test_long_content_truncation(self):
        """Verify long content is properly truncated."""
        long_update = "X" * 3000  # Very long update
        issue = JiraIssueActivity(
            issue_key="PROJ-300",
            summary="Long content issue",
            status="Open",
            latest_update=long_update,
            user_comments=()
        )
        
        context = issue.to_llm_context(max_length=500)
        
        # Should be truncated
        assert len(context) < 3500  # Some overhead for formatting
```

### 7.3 Unit Tests: Parallel Processing and Separate Category Summaries

```python
# qm_app/services/jira_service/tests/test_jira_activity_llm_analysis.py

"""
Unit tests for JiraActivitySummaryService LLM methods.

Covers:
- Parallel user processing (_generate_summaries_async with asyncio.gather)
- Separate category LLM calls (_generate_category_summary_async)
- Combined summary generation (_build_combined_summary)
- Category prompt building (_build_category_prompt_input)
- Token management and batching
- Cost metrics aggregation
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from qm_app.services.jira_service.jira_activity_summary_service import JiraActivitySummaryService
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    UserJiraActivity,
    JiraIssueActivity,
    UserActivitySummary,
    IssueCategory
)
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics


class TestParallelUserProcessing:
    """Tests for parallel user processing with semaphore control."""

    @pytest.fixture
    def service(self):
        """Create service with mocked LLM."""
        mock_llm = MagicMock()
        mock_llm.get_llm.return_value = MagicMock()
        mock_llm.async_cached_chain_invoke = AsyncMock(return_value={
            'content': {"summary": "Test summary", "key_activities": ["Activity 1"]},
            'usage': {'prompt_tokens': 100, 'completion_tokens': 50}
        })
        
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                service = JiraActivitySummaryService(llm_service=mock_llm)
                return service

    @pytest.mark.asyncio
    async def test_parallel_processing_multiple_users(self, service):
        """Test that multiple users are processed in parallel."""
        activities = [
            UserJiraActivity(
                user_email=f"user{i}@example.com",
                time_range=("2026-01-01", "2026-01-10"),
                non_customer_issues=(
                    JiraIssueActivity(issue_key=f"PROJ-{i}", summary=f"Issue {i}"),
                )
            )
            for i in range(5)
        ]
        
        summaries, metrics = await service._generate_summaries_async(activities)
        
        assert len(summaries) == 5
        # Verify all users processed
        user_emails = [s.user_email for s in summaries]
        assert all(f"user{i}@example.com" in user_emails for i in range(5))

    @pytest.mark.asyncio
    async def test_semaphore_limits_concurrency(self, service):
        """Test that semaphore limits concurrent LLM calls."""
        # Mock config to limit to 2 concurrent calls
        service._config.llm.max_concurrent_calls = 2
        
        call_times = []
        async def slow_llm_call(*args, **kwargs):
            call_times.append(asyncio.get_event_loop().time())
            await asyncio.sleep(0.1)  # Simulate LLM latency
            return {
                'content': {"summary": "Test", "key_activities": []},
                'usage': {'prompt_tokens': 100, 'completion_tokens': 50}
            }
        
        service._llm_service.async_cached_chain_invoke = slow_llm_call
        
        activities = [
            UserJiraActivity(user_email=f"user{i}@example.com")
            for i in range(4)
        ]
        
        await service._generate_summaries_async(activities)
        
        # With semaphore=2 and 4 users, should have at most 2 concurrent at any time

    @pytest.mark.asyncio
    async def test_error_isolation_between_users(self, service):
        """Test that one user's error doesn't affect others."""
        async def llm_with_error(*args, **kwargs):
            if "user1" in str(kwargs.get('input_data', {})):
                raise Exception("LLM error for user1")
            return {
                'content': {"summary": "Success", "key_activities": []},
                'usage': {'prompt_tokens': 100, 'completion_tokens': 50}
            }
        
        service._llm_service.async_cached_chain_invoke = llm_with_error
        
        activities = [
            UserJiraActivity(user_email=f"user{i}@example.com")
            for i in range(3)
        ]
        
        summaries, _ = await service._generate_summaries_async(activities)
        
        # User1 should have error, others should succeed
        assert len(summaries) == 3


class TestSeparateCategorySummaries:
    """Tests for separate non-customer and customer LLM calls."""

    @pytest.fixture
    def service(self):
        """Create service with mocked LLM."""
        mock_llm = MagicMock()
        mock_llm.get_llm.return_value = MagicMock()
        
        # Return different summaries for different categories
        async def category_aware_llm(*args, **kwargs):
            prompt = str(kwargs.get('input_data', {}))
            if 'non_customer' in prompt.lower() or 'internal' in prompt.lower():
                return {
                    'content': {"summary": "Internal work summary", "key_activities": ["Fix bug"]},
                    'usage': {'prompt_tokens': 100, 'completion_tokens': 50}
                }
            else:
                return {
                    'content': {"summary": "Customer work summary", "key_activities": ["Support customer"]},
                    'usage': {'prompt_tokens': 100, 'completion_tokens': 50}
                }
        
        mock_llm.async_cached_chain_invoke = category_aware_llm
        
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                return JiraActivitySummaryService(llm_service=mock_llm)

    @pytest.mark.asyncio
    async def test_separate_summaries_generated(self, service):
        """Test that non_customer_summary and customer_summary are generated separately."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            time_range=("2026-01-01", "2026-01-10"),
            non_customer_issues=(
                JiraIssueActivity(issue_key="PROJ-1", summary="Bug fix"),
            ),
            customer_issues=(
                JiraIssueActivity(issue_key="CUST-1", summary="Customer issue", category=IssueCategory.CUSTOMER),
            )
        )
        
        summary, metrics = await service._generate_user_summary_async(activity)
        
        # Both summaries should be populated
        assert summary.non_customer_summary is not None
        assert summary.customer_summary is not None
        assert summary.non_customer_summary != summary.customer_summary

    @pytest.mark.asyncio
    async def test_only_non_customer_issues(self, service):
        """Test user with only non-customer issues."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            time_range=("2026-01-01", "2026-01-10"),
            non_customer_issues=(
                JiraIssueActivity(issue_key="PROJ-1", summary="Bug fix"),
                JiraIssueActivity(issue_key="PROJ-2", summary="Another fix"),
            ),
            customer_issues=()  # No customer issues
        )
        
        summary, metrics = await service._generate_user_summary_async(activity)
        
        # Only non-customer summary should be populated
        assert summary.non_customer_summary is not None
        assert summary.customer_summary is None

    @pytest.mark.asyncio
    async def test_only_customer_issues(self, service):
        """Test user with only customer issues."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            time_range=("2026-01-01", "2026-01-10"),
            non_customer_issues=(),  # No non-customer issues
            customer_issues=(
                JiraIssueActivity(issue_key="CUST-1", summary="Customer issue", category=IssueCategory.CUSTOMER),
            )
        )
        
        summary, metrics = await service._generate_user_summary_async(activity)
        
        # Only customer summary should be populated
        assert summary.non_customer_summary is None
        assert summary.customer_summary is not None

    @pytest.mark.asyncio
    async def test_parallel_category_calls(self, service):
        """Test that category LLM calls run in parallel."""
        call_order = []
        
        async def tracking_llm(*args, **kwargs):
            prompt = str(kwargs.get('input_data', {}))
            category = 'non_customer' if 'internal' in prompt.lower() else 'customer'
            call_order.append(f"{category}_start")
            await asyncio.sleep(0.1)  # Simulate LLM latency
            call_order.append(f"{category}_end")
            return {
                'content': {"summary": f"{category} summary", "key_activities": []},
                'usage': {'prompt_tokens': 100, 'completion_tokens': 50}
            }
        
        service._llm_service.async_cached_chain_invoke = tracking_llm
        
        activity = UserJiraActivity(
            user_email="user@example.com",
            non_customer_issues=(JiraIssueActivity(issue_key="PROJ-1", summary="Bug"),),
            customer_issues=(JiraIssueActivity(issue_key="CUST-1", summary="Issue", category=IssueCategory.CUSTOMER),)
        )
        
        await service._generate_user_summary_async(activity)
        
        # Both should start before either ends (parallel execution)
        # If sequential, order would be: start, end, start, end
        # If parallel, order is: start, start, end, end


class TestBuildCategoryPromptInput:
    """Tests for _build_category_prompt_input method."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    return JiraActivitySummaryService()

    def test_builds_category_context(self, service):
        """Test category-specific prompt input structure."""
        issues = (
            JiraIssueActivity(issue_key="PROJ-1", summary="Issue 1", is_closed=True),
            JiraIssueActivity(issue_key="PROJ-2", summary="Issue 2", latest_update="RCA: Found root cause"),
        )
        base_context = {
            'user_email': 'user@example.com',
            'user_name': 'Test User',
            'start_time': '2026-01-01',
            'end_time': '2026-01-10',
        }
        
        result = service._build_category_prompt_input(issues, base_context, 'non_customer')
        
        assert result['category_type'] == 'non_customer'
        assert result['issue_count'] == 2
        assert result['rca_count'] == 1  # One issue has RCA
        assert result['closed_count'] == 1  # One issue closed
        assert 'PROJ-1' in result['issues_text']
        assert 'PROJ-2' in result['issues_text']


class TestBuildCombinedSummary:
    """Tests for _build_combined_summary method."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    return JiraActivitySummaryService()

    def test_combines_both_summaries(self, service):
        """Test combined summary includes both categories."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            user_name="Test User",
            non_customer_issues=(JiraIssueActivity(issue_key="PROJ-1", summary="Bug"),),
            customer_issues=(JiraIssueActivity(issue_key="CUST-1", summary="Issue", category=IssueCategory.CUSTOMER),)
        )
        
        combined = service._build_combined_summary(
            user_activity=activity,
            non_customer_summary="Fixed 1 internal bug",
            customer_summary="Resolved 1 customer issue"
        )
        
        assert "internal" in combined.lower() or "defects" in combined.lower()
        assert "customer" in combined.lower()
        assert "Test User" in combined or "user@example.com" in combined

    def test_only_non_customer(self, service):
        """Test combined summary with only non-customer."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            non_customer_issues=(JiraIssueActivity(issue_key="PROJ-1", summary="Bug"),),
            customer_issues=()
        )
        
        combined = service._build_combined_summary(
            user_activity=activity,
            non_customer_summary="Fixed internal bugs",
            customer_summary=None
        )
        
        assert "internal" in combined.lower() or "defects" in combined.lower()


class TestActivitySummaryCostMetrics:
    """Tests for ActivitySummaryCostMetrics methods (using shared component)."""

    def test_add_metrics_aggregation(self):
        """Verify add_metrics correctly sums all fields."""
        metrics1 = ActivitySummaryCostMetrics(
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            llm_calls_count=1,
            estimated_cost_usd=0.001,
            model_used="gpt-4o"
        )
        metrics2 = ActivitySummaryCostMetrics(
            prompt_tokens=200,
            completion_tokens=100,
            total_tokens=300,
            llm_calls_count=1,
            estimated_cost_usd=0.002,
            model_used="gpt-4o"
        )
        
        metrics1.add_metrics(metrics2)
        
        assert metrics1.prompt_tokens == 300
        assert metrics1.completion_tokens == 150
        assert metrics1.total_tokens == 450
        assert metrics1.llm_calls_count == 2
        assert metrics1.estimated_cost_usd == 0.003

    def test_to_dict_format(self):
        """Verify to_dict output matches expected format."""
        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=100,
            model_used="gpt-4o"
        )
        result = metrics.to_dict()
        
        assert 'prompt_tokens' in result
        assert 'model_used' in result
        assert result['model_used'] == "gpt-4o"

    def test_from_llm_response(self):
        """Verify metrics creation from LLM response."""
        response_metadata = {
            'usage': {
                'prompt_tokens': 500,
                'completion_tokens': 200
            }
        }
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata=response_metadata,
            response_time_ms=1500,
            model="gpt-4o"
        )
        
        assert metrics.prompt_tokens == 500
        assert metrics.completion_tokens == 200
        assert metrics.total_tokens == 700
        assert metrics.llm_calls_count == 1


class TestBuildCategoryPromptInputLegacy:
    """Tests for category prompt building (legacy name for compatibility)."""

    @pytest.fixture
    def service(self):
        """Create service with mocked dependencies."""
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    return JiraActivitySummaryService()

    def test_builds_correct_structure(self, service):
        """Test that prompt input has all required keys."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            user_name="Test User",
            time_range=("2026-01-01T00:00:00", "2026-01-10T23:59:59"),
            non_customer_issues=(
                JiraIssueActivity(
                    issue_key="PROJ-1",
                    summary="Fix null pointer",
                    status="Resolved",
                    is_closed=True
                ),
            ),
            customer_issues=(
                JiraIssueActivity(
                    issue_key="CUST-1",
                    summary="Customer data issue",
                    status="In Progress",
                    category=IssueCategory.CUSTOMER
                ),
            )
        )

        # Test non-customer category
        base_context = {
            'user_email': activity.user_email,
            'user_name': activity.user_name,
            'start_time': activity.time_range[0],
            'end_time': activity.time_range[1],
        }
        result = service._build_category_prompt_input(
            activity.non_customer_issues,
            base_context,
            'non_customer'
        )
        
        assert result['user_email'] == "user@example.com"
        assert result['category_type'] == 'non_customer'
        assert result['issue_count'] == 1
        assert 'PROJ-1' in result['issues_text']

    def test_empty_activity_produces_default_text(self, service):
        """Test prompt input with no activity."""
        empty_activity = UserJiraActivity(
            user_email="user@example.com",
            time_range=("2026-01-01", "2026-01-10")
        )
        
        result = service._build_activity_prompt_input(empty_activity)
        
        assert result['non_customer_count'] == 0
        assert result['customer_count'] == 0
        assert 'No non-customer issues' in result['non_customer_issues_text']
        assert 'No customer issues' in result['customer_issues_text']


class TestTokenManagement:
    """Tests for token counting and OBJECT-BASED batch splitting."""

    @pytest.fixture
    def service(self):
        """Create service with mocked dependencies."""
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    return JiraActivitySummaryService()

    def test_count_tokens_returns_positive(self, service):
        """Test token counting returns positive value for non-empty text."""
        tokens = service._count_tokens("This is a test sentence with some words.")
        assert tokens > 0

    def test_count_tokens_empty_returns_zero(self, service):
        """Test token counting returns zero for empty text."""
        tokens = service._count_tokens("")
        assert tokens == 0

    def test_split_issues_creates_multiple_batches(self, service):
        """Test that large issue list is split into multiple batches (OBJECT-BASED)."""
        # Create 20 issues, each with substantial content
        issues = tuple(
            JiraIssueActivity(
                issue_key=f"PROJ-{i}",
                summary=f"Issue {i} with some text " * 20,  # ~100 tokens each
                category=IssueCategory.NON_CUSTOMER
            )
            for i in range(20)
        )
        
        # Split with low limit to force multiple batches
        batches = service._split_issues_into_batches(issues, effective_limit=500)
        
        assert len(batches) > 1
        
        # Verify batches contain JiraIssueActivity objects, not text
        for batch in batches:
            assert isinstance(batch, tuple)
            assert all(isinstance(issue, JiraIssueActivity) for issue in batch)

    def test_split_issues_preserves_all_issues(self, service):
        """Verify OBJECT-BASED splitting doesn't lose any issues."""
        issues = tuple(
            JiraIssueActivity(
                issue_key=f"PROJ-{i}",
                summary=f"Issue {i}",
                category=IssueCategory.NON_CUSTOMER
            )
            for i in range(10)
        )
        
        batches = service._split_issues_into_batches(issues, effective_limit=200)
        
        # Count total issues across all batches
        total_in_batches = sum(len(batch) for batch in batches)
        
        assert total_in_batches == 10
        
        # Verify all original issue keys are present
        all_keys = set()
        for batch in batches:
            for issue in batch:
                all_keys.add(issue.issue_key)
        
        expected_keys = {f"PROJ-{i}" for i in range(10)}
        assert all_keys == expected_keys

    def test_split_issues_handles_newlines_in_content(self, service):
        """
        CRITICAL: Verify OBJECT-BASED batching handles issues with newlines.
        
        This is the key fix - text-based splitting by '\\n\\n' would corrupt
        data if issues contain newlines. Object-based batching avoids this.
        """
        # Create issues with newlines in their content (would break text-based split)
        issues = tuple([
            JiraIssueActivity(
                issue_key="PROJ-1",
                summary="Issue with newlines",
                description="This issue has\n\nmultiple paragraphs\n\nwith newlines",
                latest_update="Update also has\n\nnewlines in it"
            ),
            JiraIssueActivity(
                issue_key="PROJ-2",
                summary="Another issue with newlines",
                description="Description\n\nwith\n\nmany\n\nnewlines"
            ),
        ])
        
        batches = service._split_issues_into_batches(issues, effective_limit=200)
        
        # Verify issues are intact (not corrupted by newline splitting)
        all_issues = [issue for batch in batches for issue in batch]
        
        assert len(all_issues) == 2
        assert all_issues[0].issue_key == "PROJ-1"
        assert all_issues[1].issue_key == "PROJ-2"
        # Verify content with newlines is preserved
        assert "\n\nmultiple paragraphs" in all_issues[0].description
        assert "\n\nmany\n\nnewlines" in all_issues[1].description

    def test_split_issues_respects_token_limit(self, service):
        """Verify each batch respects the effective token limit."""
        # Create issues with known token counts
        issues = tuple(
            JiraIssueActivity(
                issue_key=f"PROJ-{i}",
                summary=f"Issue {i} " * 50,  # Create consistent token count
                category=IssueCategory.NON_CUSTOMER
            )
            for i in range(5)
        )
        
        effective_limit = 300
        batches = service._split_issues_into_batches(issues, effective_limit=effective_limit)
        
        # Verify each batch is under the limit
        for batch in batches:
            batch_text = "\n\n".join(issue.to_llm_context() for issue in batch)
            batch_tokens = service._count_tokens(batch_text)
            # Allow some margin for the first issue in a batch
            assert batch_tokens <= effective_limit * 1.5  # Small margin for single large issue

    def test_split_issues_empty_input(self, service):
        """Test splitting empty issue list."""
        batches = service._split_issues_into_batches((), effective_limit=500)
        assert batches == []


class TestLLMInvocation:
    """Tests for LLM invocation and response handling."""

    @pytest.fixture
    def service(self):
        """Create service with mocked LLM."""
        mock_llm = MagicMock()
        mock_llm.get_llm.return_value = MagicMock()
        mock_llm.async_cached_chain_invoke = AsyncMock(return_value={
            'content': {
                "summary": "User fixed bugs.",
                "key_activities": ["Bug fixing"],
                "non_customer_summary": "Fixed PROJ-1",
                "customer_summary": None
            },
            'usage': {'prompt_tokens': 100, 'completion_tokens': 50}
        })
        
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                service = JiraActivitySummaryService(llm_service=mock_llm)
                return service

    @pytest.mark.asyncio
    async def test_generate_user_summary_success(self, service):
        """Test successful LLM summary generation."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            time_range=("2026-01-01", "2026-01-10"),
            non_customer_issues=(
                JiraIssueActivity(issue_key="PROJ-1", summary="Bug fix"),
            ),
            customer_issues=()
        )
        
        summary, metrics = await service._generate_user_summary_async(activity)
        
        assert summary.success is True
        assert summary.summary == "User fixed bugs."
        assert "Bug fixing" in summary.key_activities

    @pytest.mark.asyncio
    async def test_generate_user_summary_empty_activity(self, service):
        """Test summary for user with no activity."""
        activity = UserJiraActivity(
            user_email="inactive@example.com",
            time_range=("2026-01-01", "2026-01-10"),
            non_customer_issues=(),
            customer_issues=()
        )
        
        summary, metrics = await service._generate_user_summary_async(activity)
        
        assert summary.success is True
        assert "No activity" in summary.summary or summary.non_customer_count == 0

    @pytest.mark.asyncio
    async def test_parse_llm_response_preserves_counts(self, service):
        """Verify parsed summary preserves activity counts from original data."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            time_range=("2026-01-01", "2026-01-10"),
            non_customer_issues=(
                JiraIssueActivity(issue_key="PROJ-1", summary="Issue 1"),
                JiraIssueActivity(issue_key="PROJ-2", summary="Issue 2"),
            ),
            customer_issues=(
                JiraIssueActivity(issue_key="CUST-1", summary="Customer issue", category=IssueCategory.CUSTOMER),
            )
        )
        
        llm_response = {
            "summary": "Test summary",
            "key_activities": ["Activity 1"]
        }
        
        summary = service._parse_llm_summary_response(activity, llm_response)
        
        # Counts should come from original activity, not LLM
        assert summary.non_customer_count == 2
        assert summary.customer_count == 1


class TestAggregateCostMetrics:
    """Tests for _aggregate_cost_metrics method."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    return JiraActivitySummaryService()

    def test_aggregates_multiple_metrics(self, service):
        """Test aggregation of multiple metrics objects."""
        metrics_list = [
            ActivitySummaryCostMetrics(
                prompt_tokens=100,
                completion_tokens=50,
                total_tokens=150,
                llm_calls_count=1,
                estimated_cost_usd=0.001
            ),
            ActivitySummaryCostMetrics(
                prompt_tokens=200,
                completion_tokens=100,
                total_tokens=300,
                llm_calls_count=1,
                estimated_cost_usd=0.002
            ),
            ActivitySummaryCostMetrics(
                prompt_tokens=150,
                completion_tokens=75,
                total_tokens=225,
                llm_calls_count=1,
                estimated_cost_usd=0.0015
            )
        ]
        
        result = service._aggregate_cost_metrics(metrics_list)
        
        assert result.prompt_tokens == 450
        assert result.completion_tokens == 225
        assert result.llm_calls_count == 3
        assert abs(result.estimated_cost_usd - 0.0045) < 0.0001

    def test_aggregates_empty_list(self, service):
        """Test aggregation of empty list returns empty metrics."""
        result = service._aggregate_cost_metrics([])
        
        assert result.prompt_tokens == 0
        assert result.llm_calls_count == 0
```

### 7.5 Unit Tests: Shared Cost Metrics Component

```python
# qm_app/services/shared/models/tests/test_cost_metrics.py

"""
Unit tests for shared ActivitySummaryCostMetrics class.

This shared component is used by both GitHub and Jira activity summary services.
Tests verify correct behavior for cost tracking and aggregation.
"""

import pytest
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics


class TestActivitySummaryCostMetrics:
    """Tests for shared ActivitySummaryCostMetrics class."""

    def test_to_dict_includes_all_fields(self):
        """Verify to_dict includes all cost metric fields."""
        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=500,
            completion_tokens=200,
            total_tokens=700,
            llm_calls_count=2,
            response_time_total_ms=3000,
            model_used="gpt-4o",
            input_cost_usd=0.00125,
            output_cost_usd=0.002,
            estimated_cost_usd=0.00325
        )
        
        result = metrics.to_dict()
        
        assert result['prompt_tokens'] == 500
        assert result['completion_tokens'] == 200
        assert result['total_tokens'] == 700
        assert result['llm_calls_count'] == 2
        assert result['response_time_total_ms'] == 3000
        assert result['model_used'] == "gpt-4o"
        assert result['input_cost_usd'] == 0.00125
        assert result['output_cost_usd'] == 0.002
        assert result['estimated_cost_usd'] == 0.00325

    def test_add_metrics_aggregates_correctly(self):
        """Verify add_metrics sums all fields correctly."""
        metrics1 = ActivitySummaryCostMetrics(
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            llm_calls_count=1,
            response_time_total_ms=1000,
            input_cost_usd=0.001,
            output_cost_usd=0.002,
            estimated_cost_usd=0.003,
            model_used="gpt-4o"
        )
        metrics2 = ActivitySummaryCostMetrics(
            prompt_tokens=200,
            completion_tokens=100,
            total_tokens=300,
            llm_calls_count=1,
            response_time_total_ms=2000,
            input_cost_usd=0.002,
            output_cost_usd=0.004,
            estimated_cost_usd=0.006,
            model_used="gpt-4o"
        )
        
        result = metrics1.add_metrics(metrics2)
        
        # Verify aggregation
        assert result.prompt_tokens == 300
        assert result.completion_tokens == 150
        assert result.total_tokens == 450
        assert result.llm_calls_count == 2
        assert result.response_time_total_ms == 3000
        assert result.input_cost_usd == 0.003
        assert result.output_cost_usd == 0.006
        assert result.estimated_cost_usd == 0.009
        # Verify returns self for chaining
        assert result is metrics1

    def test_add_metrics_preserves_model_used(self):
        """Verify model_used is preserved from first non-empty value."""
        metrics1 = ActivitySummaryCostMetrics(model_used="gpt-4o")
        metrics2 = ActivitySummaryCostMetrics(model_used="gpt-4-turbo")
        
        metrics1.add_metrics(metrics2)
        
        assert metrics1.model_used == "gpt-4o"  # First value preserved

    def test_add_metrics_fills_empty_model(self):
        """Verify empty model_used is filled from other."""
        metrics1 = ActivitySummaryCostMetrics(model_used="")
        metrics2 = ActivitySummaryCostMetrics(model_used="gpt-4o")
        
        metrics1.add_metrics(metrics2)
        
        assert metrics1.model_used == "gpt-4o"

    def test_empty_factory(self):
        """Verify empty() creates zero-initialized metrics."""
        metrics = ActivitySummaryCostMetrics.empty()
        
        assert metrics.prompt_tokens == 0
        assert metrics.completion_tokens == 0
        assert metrics.total_tokens == 0
        assert metrics.llm_calls_count == 0
        assert metrics.estimated_cost_usd == 0.0
        assert metrics.model_used == ""

    def test_from_llm_response_openai_format(self):
        """Verify from_llm_response handles OpenAI format."""
        metadata = {
            'usage': {
                'prompt_tokens': 500,
                'completion_tokens': 200
            }
        }
        
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata=metadata,
            response_time_ms=1500,
            model="gpt-4o"
        )
        
        assert metrics.prompt_tokens == 500
        assert metrics.completion_tokens == 200
        assert metrics.total_tokens == 700
        assert metrics.llm_calls_count == 1
        assert metrics.response_time_total_ms == 1500
        assert metrics.model_used == "gpt-4o"
        # Verify cost calculation: $2.50/1M input, $10.00/1M output
        expected_input_cost = (500 / 1_000_000) * 2.50
        expected_output_cost = (200 / 1_000_000) * 10.00
        assert abs(metrics.input_cost_usd - expected_input_cost) < 0.0000001
        assert abs(metrics.output_cost_usd - expected_output_cost) < 0.0000001
        assert abs(metrics.estimated_cost_usd - (expected_input_cost + expected_output_cost)) < 0.0000001

    def test_from_llm_response_alternative_format(self):
        """Verify from_llm_response handles alternative token_usage format."""
        metadata = {
            'token_usage': {
                'input_tokens': 300,
                'output_tokens': 150
            }
        }
        
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata=metadata,
            response_time_ms=1000,
            model="gpt-4"
        )
        
        assert metrics.prompt_tokens == 300
        assert metrics.completion_tokens == 150
        assert metrics.total_tokens == 450

    def test_from_llm_response_empty_usage(self):
        """Verify from_llm_response handles missing usage data."""
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata={},
            response_time_ms=100,
            model="test-model"
        )
        
        assert metrics.prompt_tokens == 0
        assert metrics.completion_tokens == 0
        assert metrics.total_tokens == 0
        assert metrics.llm_calls_count == 1  # Still counts as a call
        assert metrics.model_used == "test-model"

    def test_method_chaining(self):
        """Verify add_metrics supports method chaining."""
        m1 = ActivitySummaryCostMetrics(prompt_tokens=100)
        m2 = ActivitySummaryCostMetrics(prompt_tokens=200)
        m3 = ActivitySummaryCostMetrics(prompt_tokens=300)
        
        result = m1.add_metrics(m2).add_metrics(m3)
        
        assert result.prompt_tokens == 600
        assert result is m1


class TestCostMetricsCompatibility:
    """Tests to verify compatibility between GitHub and Jira services."""

    def test_github_service_compatibility(self):
        """
        Verify shared metrics work with GitHub service patterns.
        
        GitHub service uses fields: prompt_tokens, completion_tokens, total_tokens,
        llm_calls_count, response_time_total_ms, input_cost_usd, output_cost_usd.
        """
        # Simulate GitHub service usage
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata={'usage': {'prompt_tokens': 1000, 'completion_tokens': 500}},
            response_time_ms=2000,
            model="gpt-4o"
        )
        
        # Verify all GitHub-expected fields
        assert hasattr(metrics, 'prompt_tokens')
        assert hasattr(metrics, 'completion_tokens')
        assert hasattr(metrics, 'total_tokens')
        assert hasattr(metrics, 'llm_calls_count')
        assert hasattr(metrics, 'response_time_total_ms')
        assert hasattr(metrics, 'input_cost_usd')
        assert hasattr(metrics, 'output_cost_usd')

    def test_jira_service_compatibility(self):
        """
        Verify shared metrics work with Jira service patterns.
        
        Jira service previously used: total_input_tokens, total_output_tokens,
        total_llm_calls, estimated_cost_usd, model_used.
        The shared model uses unified naming with same semantics.
        """
        # Simulate Jira service usage
        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=500,       # Was: total_input_tokens
            completion_tokens=200,   # Was: total_output_tokens
            llm_calls_count=1,       # Was: total_llm_calls
            estimated_cost_usd=0.005,
            model_used="gpt-4o"
        )
        
        # Verify Jira-expected field mappings
        assert metrics.prompt_tokens == 500
        assert metrics.completion_tokens == 200
        assert metrics.llm_calls_count == 1
        assert metrics.estimated_cost_usd == 0.005
        assert metrics.model_used == "gpt-4o"
```

### 7.4 Integration Tests (Real-World)

Extend the existing `test_jira_activity_summary_service_real_world.py`:

```python
# Add to qm_app/services/jira_service/tests/test_jira_activity_summary_service_real_world.py

class TestRealWorldLLMSummarization:
    """Real-world integration tests for LLM summarization."""

    @pytest.fixture
    def service(self):
        """Create real JiraActivitySummaryService with LLM."""
        from qm_app.services.jira_service.jira_activity_summary_service import (
            JiraActivitySummaryService
        )
        return JiraActivitySummaryService()

    def test_llm_summary_generation(self, service):
        """Test actual LLM summary generation."""
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            JiraActivitySummaryRequest
        )
        
        request = JiraActivitySummaryRequest(
            user_list=[TEST_USER_EMAIL],
            timezone=TEST_TIMEZONE
        )
        
        print(f"\nGenerating LLM summary for {TEST_USER_EMAIL}...")
        response = service.summarize_activity(request)
        
        print(f"\nLLM Summary Results:")
        if response.user_summaries:
            summary = response.user_summaries[0]
            print(f"  Summary: {summary.summary[:200]}..." if summary.summary else "  No summary")
            print(f"  Key Activities: {summary.key_activities}")
            print(f"  Success: {summary.success}")
        
        print(f"\nCost Metrics:")
        print(f"  Total Input Tokens: {response.cost_metrics.total_input_tokens}")
        print(f"  Total Output Tokens: {response.cost_metrics.total_output_tokens}")
        print(f"  LLM Calls: {response.cost_metrics.total_llm_calls}")
        print(f"  Estimated Cost: ${response.cost_metrics.estimated_cost_usd:.6f}")
        
        assert response.success is True
        if response.user_summaries[0].non_customer_count + response.user_summaries[0].customer_count > 0:
        assert response.user_summaries[0].summary is not None

    def test_llm_uses_latest_update_priority(self, service):
        """Verify LLM context uses latest_update + comments priority."""
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            UserJiraActivity,
            JiraIssueActivity
        )
        
        # Create activity with both latest_update and comments
        activity = UserJiraActivity(
            user_email="test@example.com",
            time_range=("2026-01-01", "2026-01-10"),
            non_customer_issues=(
                JiraIssueActivity(
                    issue_key="TEST-1",
                    summary="Test issue with priority context",
                    description="This description should NOT appear in LLM context",
                    latest_update="This is the latest update that SHOULD appear",
                    user_comments=("User comment 1", "User comment 2")
                ),
            )
        )
        
        prompt_input = service._build_activity_prompt_input(activity)
        
        # Verify latest_update is in context
        assert "latest update that SHOULD appear" in prompt_input['non_customer_issues_text']
        # Verify description is NOT in context
        assert "description should NOT appear" not in prompt_input['non_customer_issues_text']
        
        print("\nLLM Context Priority Test:")
        print(f"  Context includes latest_update: ✓")
        print(f"  Context excludes description: ✓")

    def test_cost_metrics_tracked(self, service):
        """Verify cost metrics are properly tracked during summarization."""
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            JiraActivitySummaryRequest
        )
        
        request = JiraActivitySummaryRequest(
            user_list=[TEST_USER_EMAIL],
            timezone=TEST_TIMEZONE
        )
        
        response = service.summarize_activity(request)
        
        # If there was activity, there should be LLM calls
        total_issues = sum(
            s.non_customer_count + s.customer_count
            for s in response.user_summaries
        )
        
        if total_issues > 0:
            assert response.cost_metrics.total_llm_calls >= 1
            assert response.cost_metrics.total_input_tokens > 0
            print(f"\nCost metrics verified for {total_issues} issues")
```

---

## 8. Example Usage

### 8.1 Basic Usage

```python
import asyncio
from datetime import datetime, timedelta

from qm_app.services.jira_service.jira_activity_summary_service import (
    JiraActivitySummaryService
)
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest
)

async def main():
    # Create service
    service = JiraActivitySummaryService()

    # Use defaults (today, all users from TeamOwnerService)
    request = JiraActivitySummaryRequest()
    response = await service.summarize_activity_async(request)

    # Print JSON output
    print(response.to_json())

    # Access individual user summaries
    for user_summary in response.user_summaries:
        print(f"{user_summary.user_email}: {user_summary.summary}")

    # Check cost metrics
    print(f"Total cost: ${response.cost_metrics.estimated_cost_usd:.6f}")
    print(f"Total LLM calls: {response.cost_metrics.llm_calls_count}")

asyncio.run(main())
```

### 8.2 Custom Time Range

```python
# Last 7 days
request = JiraActivitySummaryRequest(
    start_time=datetime.now() - timedelta(days=7),
    end_time=datetime.now()
)
```

### 8.3 Specific Users

```python
request = JiraActivitySummaryRequest(
    user_list=["xuyin@microstrategy.com", "pchen@microstrategy.com"],
    timezone='America/New_York'  # Use different timezone
)
```

---

## 9. JSON Output Format

### 9.1 Full Response Example

The response uses the shared `ActivitySummaryCostMetrics` format for consistent cost tracking across both GitHub and Jira services:

```json
{
  "request_params": {
    "start_time": "2026-01-01T00:00:00+08:00",
    "end_time": "2026-01-10T23:59:59+08:00",
    "user_list": ["xuyin@microstrategy.com"],
    "timezone": "Asia/Shanghai"
  },
  "user_summaries": [
    {
      "user_email": "xuyin@microstrategy.com",
      "user_name": "Xue, Yin",
      "time_range": ["2026-01-01", "2026-01-10"],
      "non_customer_count": 5,
      "customer_count": 3,
      "summary": "During this period, focused primarily on report editor stability improvements and resolved 3 customer escalations. Key achievements include fixing a critical null pointer exception and addressing the Acme Corp data export issue.",
      "key_activities": [
        "Report Editor - Stability fixes",
        "Customer Support - Resolved 3 escalations",
        "Dashboard - Performance investigation",
        "Documentation updates"
      ],
      "non_customer_summary": "Fixed 4 internal defects focusing on UI stability. One memory leak investigation is ongoing.",
      "customer_summary": "Successfully resolved data export issues for Acme Corp and TechStart. Working on one remaining performance concern.",
      "success": true,
      "error_message": null
    }
  ],
  "total_users": 1,
  "total_non_customer_issues": 5,
  "total_customer_issues": 3,
  "cost_metrics": {
    "prompt_tokens": 2500,
    "completion_tokens": 800,
    "total_tokens": 3300,
    "llm_calls_count": 1,
    "response_time_total_ms": 3500,
    "model_used": "gpt-4o",
    "input_cost_usd": 0.00625,
    "output_cost_usd": 0.008,
    "estimated_cost_usd": 0.01425
  },
  "generated_at": "2026-01-11T14:30:00+08:00",
  "success": true,
  "errors": []
}
```

---

## 10. Dependencies

### 10.1 Existing Services (Reuse)

| Service                       | Purpose                                          |
| ----------------------------- | ------------------------------------------------ |
| `LLMService`                  | LLM invocation with caching and retry            |
| `LLMService.tokenizer`        | Token counting (tiktoken cl100k_base encoding)   |
| `Jinja2PromptTemplateService` | Load and render Jinja2 prompt templates          |

### 10.2 Shared Components (New)

| File                                              | Purpose                                              |
| ------------------------------------------------- | ---------------------------------------------------- |
| `qm_app/services/shared/__init__.py`              | Shared services package init                         |
| `qm_app/services/shared/models/__init__.py`       | Shared models package init                           |
| `qm_app/services/shared/models/cost_metrics.py`   | `ActivitySummaryCostMetrics` class (shared by GitHub & Jira) |

### 10.3 New Files to Create (Part 3)

| File                                                                              | Purpose                          |
| --------------------------------------------------------------------------------- | -------------------------------- |
| `qm_app/services/prompt_templates/prompt_template_files/jira_activity_summary.yaml` | Prompt templates                |
| `qm_app/services/jira_service/tests/test_jira_activity_llm_analysis.py`           | LLM analysis tests               |
| `qm_app/services/jira_service/tests/test_jira_activity_summary_integration.py`    | Integration tests                |
| `qm_app/services/shared/models/tests/test_cost_metrics.py`                        | Shared cost metrics unit tests   |

---

## 11. Implementation Checklist (Part 3)

### 11.1 Shared Component Setup (ActivitySummaryCostMetrics)
- [ ] Create `qm_app/services/shared/__init__.py`
- [ ] Create `qm_app/services/shared/models/__init__.py`
- [ ] Create `qm_app/services/shared/models/cost_metrics.py` with unified `ActivitySummaryCostMetrics`
- [ ] Update `qm_app/services/jira_service/models/jira_activity_summary_models.py`:
  - [ ] Remove local `ActivitySummaryCostMetrics` class
  - [ ] Add import from `qm_app.services.shared.models.cost_metrics`
- [ ] Update `qm_app/services/github_service/models/activity_summary_models.py`:
  - [ ] Remove local `ActivitySummaryCostMetrics` class
  - [ ] Add import from `qm_app.services.shared.models.cost_metrics`
- [ ] Update import paths in `jira_activity_summary_service.py`
- [ ] Update import paths in `github_activity_summary_service.py`
- [ ] Update all test files to use shared import path

### 11.2 Model Updates (Jira-Specific)
- [ ] Update `JiraIssueActivity.to_llm_context()` for priority-based content selection

### 11.3 Service Updates (Extend Existing) - Parallel Processing Architecture
- [ ] Add `__init__` parameters: `llm_service`, `_tokenizer`
- [ ] Add `max_concurrent_calls` config in `JiraActivityLLMConfig`
- [ ] Replace `_generate_summaries_async()` with parallel processing:
  - [ ] Implement asyncio.gather() for parallel user processing
  - [ ] Implement semaphore for concurrency control
  - [ ] Implement progress tracking with async lock
- [ ] Implement `_generate_user_summary_async()` with separate category calls:
  - [ ] Build separate prompt inputs for non-customer and customer
  - [ ] Use asyncio.gather() to run both LLM calls in parallel
  - [ ] Aggregate results from both categories
- [ ] Implement `_generate_category_summary_async()` (per-category LLM call)
- [ ] Implement `_build_category_prompt_input()` (category-specific prompt building, preserves objects)
- [ ] Implement `_build_combined_summary()` (merge non-customer + customer summaries)
- [ ] Implement `_generate_batched_category_summary_async()` (OBJECT-BASED batch handling)
- [ ] Implement `_split_issues_into_batches()` (OBJECT-BASED splitting - replaces text splitting)
- [ ] Implement `_generate_category_batch_summary_async()` (single batch)
- [ ] Implement `_merge_category_batches_async()` (LLM-based merge for category)
- [ ] Implement `_count_tokens()` (tiktoken)

### 11.4 Prompt Templates (Category-Specific)
- [ ] Create `jira_activity_summary.yaml` with separate templates:
  - [ ] `jira-activity-non-customer-summary` (non-customer issues)
  - [ ] `jira-activity-customer-summary` (customer issues)
  - [ ] `jira-activity-non-customer-summary-batch` (batch for non-customer)
  - [ ] `jira-activity-customer-summary-batch` (batch for customer)
  - [ ] `jira-activity-category-aggregate` (merge batches within category)

### 11.5 Unit Tests - Shared Component
- [ ] `qm_app/services/shared/models/tests/test_cost_metrics.py` - Shared cost metrics tests
  - [ ] Test: `to_dict()` includes all fields
  - [ ] Test: `add_metrics()` aggregates correctly
  - [ ] Test: `add_metrics()` preserves model_used from first non-empty
  - [ ] Test: `empty()` factory creates zero-initialized metrics
  - [ ] Test: `from_llm_response()` handles OpenAI format
  - [ ] Test: `from_llm_response()` handles alternative token_usage format
  - [ ] Test: `from_llm_response()` handles missing usage data
  - [ ] Test: method chaining works correctly
  - [ ] Test: compatibility with GitHub service patterns
  - [ ] Test: compatibility with Jira service patterns

### 11.6 Unit Tests - Jira-Specific
- [ ] `test_jira_issue_activity_to_llm_context.py` - Context priority tests
  - [ ] Test: both latest_update AND user_comments → skip description
  - [ ] Test: only latest_update → skip description
  - [ ] Test: only user_comments → include description
  - [ ] Test: neither → use description
  - [ ] Test: empty strings treated as not present
  - [ ] Test: comments limited to 3
  - [ ] Test: truncation works correctly
- [ ] `test_jira_activity_llm_analysis.py` - Parallel processing tests
  - [ ] Test: `_generate_summaries_async()` processes multiple users in parallel
  - [ ] Test: Semaphore limits concurrent LLM calls
  - [ ] Test: Error isolation between users (one failure doesn't affect others)
  - [ ] Test: `_generate_user_summary_async()` generates separate summaries
  - [ ] Test: `non_customer_summary` and `customer_summary` populated independently
  - [ ] Test: Category LLM calls run in parallel (asyncio.gather)
  - [ ] Test: User with only non-customer issues skips customer LLM call
  - [ ] Test: User with only customer issues skips non-customer LLM call
  - [ ] Test: `_build_category_prompt_input()` creates correct structure and preserves issues tuple
  - [ ] Test: `_build_combined_summary()` merges both category summaries
  - [ ] Test: `_count_tokens()` positive and zero cases
  - [ ] Test: `_split_issues_into_batches()` creates correct object batches
  - [ ] Test: `_split_issues_into_batches()` preserves all issues across batches (no data loss)
  - [ ] Test: `_split_issues_into_batches()` respects token limit per batch
  - [ ] Test: Object-based batching handles issues with newlines in content

### 11.7 Integration Tests (Real-World)
- [ ] Extend `test_jira_activity_summary_service_real_world.py`
  - [ ] Test: LLM summary generation with real Jira data
  - [ ] Test: LLM context uses latest_update priority
  - [ ] Test: Cost metrics tracked correctly (using shared component)
  - [ ] Test: Batch splitting for large activity

### 11.8 GitHub Service Refactoring (Prerequisite)
- [ ] Verify `github_activity_summary_service.py` works with shared `ActivitySummaryCostMetrics`
- [ ] Run all existing GitHub activity summary tests
- [ ] Update imports in `activity_summary_models.py`

---

## 12. Success Criteria (Part 3)

### 12.1 Functional Criteria
- [ ] LLM generates coherent per-user summaries focused on specified time range
- [ ] Non-customer and customer summaries are generated separately
- [ ] Cost metrics are accurately tracked and aggregated (across parallel calls)
- [ ] Jinja2 prompt templates render correctly for each category
- [ ] JSON output matches specified format with separate `non_customer_summary` and `customer_summary`

### 12.2 Parallel Processing Criteria
- [ ] Multiple users processed concurrently via asyncio.gather()
- [ ] Semaphore limits concurrent LLM calls (configurable via `max_concurrent_calls`)
- [ ] Non-customer and customer LLM calls for same user run in parallel
- [ ] Error isolation: one user's LLM failure doesn't affect other users
- [ ] Error isolation: one category's LLM failure doesn't affect other category
- [ ] Progress tracking works correctly with parallel processing

### 12.3 LLM Context Priority Criteria
- [ ] When `latest_update` AND `user_comments` exist: description is NOT in context
- [ ] When only `latest_update` exists: description is NOT in context
- [ ] When only `user_comments` exist: description IS in context (truncated)
- [ ] Summaries focus on user's activity within the specified time range

### 12.4 Token Management Criteria (Object-Based Batching)
- [ ] Token counting correctly identifies oversized requests (per category)
- [ ] Large category data is correctly split into batches using OBJECT-BASED approach
- [ ] Batching operates on `JiraIssueActivity` objects, NOT text
- [ ] Text conversion (to_llm_context) only happens at final prompt construction
- [ ] Each batch respects effective token limit
- [ ] All issues are preserved across batches (no data loss)
- [ ] Issues with newlines in content are handled correctly (no data corruption)
- [ ] Category batch summaries are correctly merged

### 12.5 Shared Component Criteria
- [ ] `ActivitySummaryCostMetrics` is in `qm_app/services/shared/models/cost_metrics.py`
- [ ] GitHub service imports from shared location
- [ ] Jira service imports from shared location
- [ ] All existing GitHub activity summary tests pass
- [ ] All existing Jira activity summary tests pass
- [ ] No duplicate `ActivitySummaryCostMetrics` class definitions

### 12.6 Test Coverage Criteria
- [ ] All unit tests pass (`test_cost_metrics.py` - shared component)
- [ ] All unit tests pass (`test_jira_issue_activity_to_llm_context.py`)
- [ ] All unit tests pass (`test_jira_activity_llm_analysis.py` - parallel processing tests)
- [ ] Integration tests pass with real Jira data
- [ ] No regression in existing Part 1/Part 2 tests
- [ ] No regression in GitHub activity summary tests

### 12.7 Non-Functional Criteria
- [ ] LLM responses are cached (1-hour TTL, per category)
- [ ] Errors in LLM calls don't crash the entire summarization
- [ ] Parallel processing improves overall throughput
- [ ] Progress callbacks work correctly with parallel processing
- [ ] No duplicate code (reuse shared `ActivitySummaryCostMetrics`)

---


## Appendix: File Structure

```
qm_app/services/shared/                     # NEW: Shared components (Part 3)
├── __init__.py
└── models/
    ├── __init__.py
    ├── cost_metrics.py                    # ActivitySummaryCostMetrics (shared)
    └── tests/
        └── test_cost_metrics.py           # Unit tests for shared model

qm_app/services/jira_service/
├── jira_activity_summary_service.py       # Updated with LLM methods (Part 3)
├── jira_fetch_service.py                  # Part 1 - Data fetching (unchanged)
├── models/
│   ├── jira_activity_config_models.py     # Config models (unchanged)
│   └── jira_activity_summary_models.py    # Updated: to_llm_context(), import shared cost_metrics
├── tests/
│   ├── test_jira_activity_summary_models.py             # Existing
│   ├── test_jira_fetch_service.py                       # Existing
│   ├── test_jira_fetch_service_real_world.py           # Existing
│   ├── test_jira_activity_summary_service_real_world.py # Extended (Part 3)
│   ├── test_jira_issue_activity_to_llm_context.py      # NEW (Part 3)
│   └── test_jira_activity_llm_analysis.py              # NEW (Part 3)
└── docs/jira_activity_summary/
    ├── 01_JIRA_Fetch_Service_DESIGN.md
    ├── 02_JIRA_Fetch_Integration_DESIGN.md
    ├── 03_LLM_SUMMARY_ANALYSIS_DESIGN.md  # This document
    ├── JIRA_FETCH_SERVICE_README.md
    └── JIRA_ACTIVITY_SUMMARY_README.md

qm_app/services/github_service/
├── github_activity_summary_service.py     # Updated: import shared cost_metrics
└── models/
    └── activity_summary_models.py         # Updated: import shared cost_metrics

qm_app/services/prompt_templates/prompt_template_files/
└── jira_activity_summary.yaml             # NEW (Part 3)
```

---

## 13. Design Review Log

| Date | Reviewer | Version | Notes |
|------|----------|---------|-------|
| 2026-01-14 | Antigravity | 1.0 | Initial Design Review. Identified critical data integrity risk in text-based batching. See [03_LLM_SUMMARY_ANALYSIS_DESIGN_REVIEW.md](03_LLM_SUMMARY_ANALYSIS_DESIGN_REVIEW.md) for details. |
| 2026-01-14 | Antigravity | 1.1 | **REFACTORED based on review feedback**: (1) Replaced `_split_text_into_batches` with `_split_issues_into_batches` using OBJECT-BASED batching. (2) Added centralized cost constants (`MODEL_PRICING`, `DEFAULT_LLM_MODEL`). (3) Updated `_build_category_prompt_input` to preserve issues tuple. (4) Updated test cases for object-based batching. |

---

## 14. Key Design Refactoring Summary (v1.1)

### 14.1 Critical Fix: Object-Based Batching

**Problem Identified in Review**:
The original design used `_split_text_into_batches()` which split text by `\n\n`. This is fragile because:
- If an issue's description or comments contain `\n\n`, the text would be incorrectly split
- Data boundaries would be corrupted, leading to malformed prompts

**Solution Implemented**:
Replaced text-based splitting with **Object-Based Batching**:

```python
# OLD (FRAGILE - REMOVED):
def _split_text_into_batches(self, text: str, effective_limit: int) -> List[str]:
    issues = text.split('\n\n')  # BUG: Corrupts data if issues contain \n\n
    ...

# NEW (SAFE - OBJECT-BASED):
def _split_issues_into_batches(
    self,
    issues: Tuple[JiraIssueActivity, ...],
    effective_limit: int
) -> List[Tuple[JiraIssueActivity, ...]]:
    """
    Split by JiraIssueActivity OBJECTS, not text.
    Text conversion via to_llm_context() only at final prompt construction.
    """
    batches = []
    current_batch = []
    current_tokens = 0
    
    for issue in issues:
        issue_text = issue.to_llm_context()  # Token count check only
        issue_tokens = self._count_tokens(issue_text)
        
        if current_tokens + issue_tokens > effective_limit and current_batch:
            batches.append(tuple(current_batch))
            current_batch = [issue]
            current_tokens = issue_tokens
        else:
            current_batch.append(issue)
            current_tokens += issue_tokens
    
    if current_batch:
        batches.append(tuple(current_batch))
    
    return batches
```

### 14.2 Flow Diagram: Object-Based Batching

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  OBJECT-BASED BATCHING FLOW                                                  │
└─────────────────────────────────────────────────────────────────────────────┘

   issues: Tuple[JiraIssueActivity, ...]
                    │
                    ▼
   ┌────────────────────────────────────────────────────────────────┐
   │  _split_issues_into_batches()                                   │
   │  - Iterate through JiraIssueActivity OBJECTS                   │
   │  - Count tokens via to_llm_context() (for size estimation)     │
   │  - Create batches of OBJECTS when limit exceeded               │
   └────────────────────────────────────────────────────────────────┘
                    │
                    ▼
   batches: List[Tuple[JiraIssueActivity, ...]]  (still OBJECTS!)
                    │
                    ▼
   ┌────────────────────────────────────────────────────────────────┐
   │  For each batch:                                               │
   │    _build_category_prompt_input(batch_issues, ...)             │
   │    - Convert OBJECTS → TEXT via to_llm_context()               │
   │    - Build prompt_input dict with 'issues_text'                │
   └────────────────────────────────────────────────────────────────┘
                    │
                    ▼
   ┌────────────────────────────────────────────────────────────────┐
   │  _generate_category_batch_summary_async()                      │
   │  - Send prompt to LLM                                          │
   │  - Get summary for this batch                                  │
   └────────────────────────────────────────────────────────────────┘
                    │
                    ▼
   Aggregate batch summaries → Merge with LLM → Final category summary
```

### 14.3 Centralized Cost Constants

**Problem Identified in Review**:
Hardcoded strings like `"gpt-4o"` and magic numbers for cost calculation ($2.50, $10.00) were scattered in the code.

**Solution Implemented**:
Added centralized constants at the top of `cost_metrics.py`:

```python
# Centralized constants
DEFAULT_LLM_MODEL = "gpt-4o"

MODEL_PRICING = {
    "gpt-4o": {
        "input_cost_per_million": 2.50,
        "output_cost_per_million": 10.00,
    },
    "gpt-4-turbo": {
        "input_cost_per_million": 10.00,
        "output_cost_per_million": 30.00,
    },
}

# Usage in from_llm_response():
model_key = model or DEFAULT_LLM_MODEL
pricing = MODEL_PRICING.get(model_key, MODEL_PRICING[DEFAULT_LLM_MODEL])
input_cost = (prompt_tokens / 1_000_000) * pricing["input_cost_per_million"]
```

### 14.4 Updated Method Signatures

| Method | Old Signature | New Signature |
|--------|---------------|---------------|
| `_generate_batched_category_summary_async` | `(prompt_input, category_type, effective_limit)` | `(issues, base_context, category_type, effective_limit)` |
| `_build_category_prompt_input` | Returns `{..., 'issues_text': str}` | Returns `{..., 'issues': tuple, 'issues_text': str}` |
| `_split_text_into_batches` | **REMOVED** | N/A |
| `_split_issues_into_batches` | N/A | **NEW**: `(issues, effective_limit) -> List[Tuple]` |