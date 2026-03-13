# GitHub Activity Summary - LLM Analysis

This document describes the LLM-based activity analysis and summarization functionality for the GitHub Activity Summary Service. It enables generating concise, natural language summaries of developers' GitHub activity (commits and PRs) within a specified time period.

## Overview

The LLM Activity Analysis feature uses Azure OpenAI to generate intelligent summaries of developer activity across multiple repositories. It supports:

- **Per-user activity summaries** with key accomplishments identification
- **Automatic batch processing** for users with high activity volumes
- **Progress tracking** for integration with Celery, Django views, and CLI tools
- **Cost metrics tracking** for LLM usage monitoring
- **Configurable caching** to reduce API costs

## Quick Start

### Basic Usage

```python
import asyncio
from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService,
    GitHubActivitySummaryRequest
)

async def main():
    # Create service
    service = GitHubActivitySummaryService()
    
    # Use defaults (today's activity, all users from config)
    request = GitHubActivitySummaryRequest()
    
    # Generate summaries
    response = await service.summarize_activity_async(request)
    
    # Print JSON output
    print(response.to_json())
    
    # Access individual summaries
    for summary in response.user_summaries:
        print(f"{summary.github_user}: {summary.summary}")
    
    # Check costs
    print(f"Estimated cost: ${response.cost_metrics.estimated_cost_usd:.6f}")

asyncio.run(main())
```

### Custom Time Range

```python
from datetime import datetime, timedelta

request = GitHubActivitySummaryRequest(
    start_time=datetime.now() - timedelta(days=7),
    end_time=datetime.now(),
    timezone='America/New_York'  # Optional, defaults to Asia/Shanghai
)
```

### Specific Users and Repos

```python
request = GitHubActivitySummaryRequest(
    user_list=["xuyin_mstr", "pchen_mstr"],
    repos=["mstr-kiai/web-dossier", "mstr-tech/Yati"]
)
```

## Progress Tracking

The service supports progress callbacks for integration with various frontends.

### CLI Progress Bar

```python
from qm_app.services.github_service.models.llm_summarization_models import (
    SummarizationProgress
)

def cli_progress(progress: SummarizationProgress) -> None:
    """Display progress bar in terminal."""
    bar_length = 40
    filled = int(bar_length * progress.percent_complete / 100)
    bar = '=' * filled + '-' * (bar_length - filled)
    print(f"\r[{bar}] {progress.percent_complete:.0f}% - {progress.message}", end='')
    if progress.percent_complete >= 100:
        print()

response = await service.summarize_activity_async(request, cli_progress)
```

### Celery Integration

```python
from celery import shared_task, current_task

@shared_task(bind=True)
def summarize_activity_task(self, request_params: dict):
    """Celery task with progress tracking."""
    
    def celery_progress(progress):
        self.update_state(
            state='PROGRESS',
            meta=progress.to_dict()
        )
    
    service = GitHubActivitySummaryService()
    request = GitHubActivitySummaryRequest(**request_params)
    
    # Use synchronous wrapper for Celery
    response = service.summarize_activity(request, celery_progress)
    return response.to_dict()
```

### Django Cache Polling

```python
from django.core.cache import cache

def create_cache_callback(task_id: str):
    def _callback(progress):
        cache.set(f'progress_{task_id}', progress.to_dict(), 300)
    return _callback

# In view
response = await service.summarize_activity_async(
    request, 
    create_cache_callback(task_id)
)
```

## Configuration

All settings are in `config/github_service.yaml` under the `github_summary` key:

```yaml
github_summary:
  llm:
    model: "gpt-4o"
    max_input_tokens: 128000
    cache_prefix: "github_activity_summary"
    cache_ttl_seconds: 3600  # 1 hour
  
  batching:
    max_items_per_batch: 20    # Max commits + PRs per LLM call
    max_batches_warning: 10   # Log warning if exceeded
    
  fetching:
    file_changes:
      enabled: true           # Fetch file change details
      max_preview_lines: 20   # Lines per file for LLM context
```

## Output Format

### JSON Response Structure

```json
{
  "request_params": {
    "start_time": "2026-01-10T00:00:00+08:00",
    "end_time": "2026-01-10T23:59:59+08:00",
    "user_list": ["xuyin_mstr"],
    "timezone": "Asia/Shanghai"
  },
  "user_summaries": [
    {
      "github_user": "xuyin_mstr",
      "name": "Xue, Yin",
      "email": "xuyin@microstrategy.com",
      "time_range": {
        "start_time": "2026-01-10T00:00:00+08:00",
        "end_time": "2026-01-10T23:59:59+08:00"
      },
      "repos_analyzed": ["mstr-kiai/web-dossier", "mstr-tech/Yati"],
      "commit_count": 5,
      "pr_count": 2,
      "files_changed": 45,
      "additions": 1200,
      "deletions": 350,
      "repo_metrics": [
        {
          "repo": "mstr-kiai/web-dossier",
          "files_changed": 30,
          "additions": 800,
          "deletions": 250,
          "commit_count": 3,
          "pr_count": 1
        },
        {
          "repo": "mstr-tech/Yati",
          "files_changed": 15,
          "additions": 400,
          "deletions": 100,
          "commit_count": 2,
          "pr_count": 1
        }
      ],
      "summary": "Focused on GitHub activity summary feature...",
      "key_activities": [
        "LLM integration for activity summarization",
        "Progress callback implementation"
      ],
      "success": true
    }
  ],
  "total_users": 1,
  "total_commits": 5,
  "total_prs": 2,
  "total_files_changed": 45,
  "total_additions": 1200,
  "total_deletions": 350,
  "repo_metrics": [
    {
      "repo": "mstr-kiai/web-dossier",
      "files_changed": 30,
      "additions": 800,
      "deletions": 250,
      "commit_count": 3,
      "pr_count": 1
    },
    {
      "repo": "mstr-tech/Yati",
      "files_changed": 15,
      "additions": 400,
      "deletions": 100,
      "commit_count": 2,
      "pr_count": 1
    }
  ],
  "cost_metrics": {
    "prompt_tokens": 2500,
    "completion_tokens": 800,
    "total_tokens": 3300,
    "llm_calls_count": 1,
    "model_used": "gpt-4o",
    "estimated_cost_usd": 0.002225
  },
  "generated_at": "2026-01-10T16:30:00+08:00",
  "success": true,
  "errors": []
}
```

### File Change Metrics

The response includes file change metrics at multiple levels:

| Level | Fields | Description |
|-------|--------|-------------|
| **Per-User** | `files_changed`, `additions`, `deletions`, `repo_metrics` | Aggregated from commits and PRs |
| **Per-Repo (in User)** | `RepoFileMetrics` tuple | Breakdown by repository for the user |
| **Response Total** | `total_files_changed`, `total_additions`, `total_deletions`, `repo_metrics` | Aggregated across all users |
| **Per-Repo (in Response)** | `RepoFileMetrics` list | Breakdown by repository across all users |

See [04_FILE_CHANGE_METRICS_ENHANCEMENT.md](04_FILE_CHANGE_METRICS_ENHANCEMENT.md) for implementation details.

## Architecture

### Data Flow

```
Request → Resolve Params → For Each User:
                              │
                              ├─→ Fetch Activity (GitHubPRService)
                              │
                              ├─→ Check Batch Limits
                              │     ├─→ Under limit: Single LLM call
                              │     └─→ Over limit: Split → Batch calls → Synthesize
                              │
                              └─→ Generate UserActivitySummary
                              
                         → Aggregate Metrics → Build Response
```

### Key Components

| Component | File | Purpose |
|-----------|------|---------|
| Service | `github_activity_summary_service.py` | Main orchestration logic |
| Models | `models/llm_summarization_models.py` | Input/progress models |
| Output Models | `models/activity_summary_models.py` | Response models |
| Config | `config/github_service.yaml` | LLM and batching settings |
| Prompts | `prompt_templates/prompt_template_files/github_activity_summary*.yaml` | LLM prompts |

## Testing

### Run Unit Tests

```bash
# Run all LLM analysis unit tests
pytest qm_app/services/github_service/tests/test_llm_activity_analysis.py -v

# Run file change metrics tests
pytest qm_app/services/github_service/tests/test_file_change_metrics.py -v

# Run specific test class
pytest qm_app/services/github_service/tests/test_llm_activity_analysis.py::TestConfigurationLoading -v
```

### Test Categories (Unit Tests)

| Category | Description |
|----------|-------------|
| Configuration Loading | Tests for `GitHubSummaryLLMConfig`, `GitHubSummaryBatchingConfig` |
| Input Models | Tests for `LLMSummarizationRequest`, `BatchSummarizationContext` |
| Output Models | Tests for `UserActivitySummary`, `ActivitySummaryCostMetrics` |
| Progress Callbacks | Tests for `SummarizationProgress`, stage enum |
| Batching Logic | Tests for split detection and batch creation |
| File Change Metrics | Tests for `RepoFileMetrics`, aggregation helpers, and integration |

### Real-World Integration Tests

Real-world tests are in a separate file with debug mode and a runnable main function:

```bash
# Run directly with debug output (recommended)
source .venv/bin/activate
python -m qm_app.services.github_service.tests.test_real_world_integration

# Run specific test
python -m qm_app.services.github_service.tests.test_real_world_integration single
python -m qm_app.services.github_service.tests.test_real_world_integration two_repos
python -m qm_app.services.github_service.tests.test_real_world_integration team_owners

# Via pytest (skipped by default)
pytest qm_app/services/github_service/tests/test_real_world_integration.py -v
```

| Test Case | Description |
|-----------|-------------|
| `single` | One user (xuyin_mstr) with one repo |
| `two_repos` | One user with two repos |
| `team_owners` | All users from `team_owner.yaml` |
| `batch_processing` | Tests batch splitting for high activity |

**Requirements:** `GITHUB_TOKEN` env var and Azure OpenAI credentials.

## Error Handling

The service handles errors gracefully:

| Error Type | Handling |
|------------|----------|
| No activity | Returns success with empty summary |
| LLM rate limit | Retry with exponential backoff |
| LLM timeout | Circuit breaker pattern |
| Invalid JSON response | Fallback to raw text as summary |
| Synthesis failure | Concatenate partial summaries |
| User fetch failure | Return error summary, continue others |

## Memory Safety

The service implements memory safety for large activity volumes:

1. **Concurrency Limit**: `asyncio.Semaphore(5)` limits parallel user processing
2. **Batch Splitting**: Automatically splits large activity into batches
3. **Immediate Release**: Activity data released after summary generation

## See Also

- [GitHub Activity Fetching Design](01_GITHUB_ACTIVITY_FETCHING.md)
- [File Changes and Merged At TDD Plan](03_FILE_CHANGES_AND_MERGED_AT_TDD_PLAN.md)
- [File Change Metrics Enhancement](04_FILE_CHANGE_METRICS_ENHANCEMENT.md)
- [LLM Activity Analysis Technical Design](02_LLM_ACTIVITY_ANALYSIS.md)

## Change Log

| Date | Description |
|------|-------------|
| 2026-01-12 | Add file change metrics (`files_changed`, `additions`, `deletions`, `repo_metrics`) to response |
| 2026-01-12 | Extract real-world tests to `test_real_world_integration.py` with main function |
| 2026-01-12 | Initial implementation of LLM Activity Analysis |

