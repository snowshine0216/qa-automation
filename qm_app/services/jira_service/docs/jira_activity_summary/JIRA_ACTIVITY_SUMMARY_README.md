# Jira Activity Summary Service - User Guide

## Overview

The **Jira Activity Summary Service** provides comprehensive user activity summarization from Jira issues. It fetches user activity within configurable time ranges, separates issues into categories, and prepares data for LLM-powered summarization.

This service consists of four main components:
1. **JiraFetchService** (Part 1): Data fetching from Jira
2. **JiraActivitySummaryService** (Part 2): Service orchestration and integration
3. **LLM Summarization** (Part 3): AI-powered activity summaries ✅ **Implemented**
4. **REST API** (Part 4): Async task-based API with Celery integration ✅ **Implemented**

## Features

- **Time-Range Filtering**: Fetch issues updated within a specific date range
- **User-Based Filtering**: Filter issues and comments by user email
- **Category Separation**: Automatically categorize issues as customer-related or non-customer
- **Timezone Support**: Full IANA timezone support for accurate date calculations
- **Comment Filtering**: Extract only relevant user comments within the specified timeframe
- **Progress Tracking**: Real-time progress callbacks for Celery task integration
- **Async-First Architecture**: All operations support both async and sync patterns
- **LLM-Powered Summarization** (Part 3): AI-generated activity summaries using Azure OpenAI
- **Parallel Processing**: Concurrent LLM calls for multiple users with semaphore-controlled concurrency
- **Cost Tracking**: Detailed token usage and cost metrics for LLM operations
- **Object-Based Batching**: Safe batching of large issue sets without data corruption

## Quick Start

### Basic Usage

```python
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from qm_app.services.jira_service.jira_activity_summary_service import (
    JiraActivitySummaryService,
    get_jira_activity_summary_service
)
from qm_app.services.jira_service.models import (
    JiraActivitySummaryRequest,
    ProgressUpdate
)

async def main():
    # Get singleton service instance
    service = get_jira_activity_summary_service()

    # Create request for specific users
    request = JiraActivitySummaryRequest(
        user_list=["user@example.com"],
        timezone="Asia/Shanghai"
    )

    # Generate summaries (async)
    response = await service.summarize_activity_async(request)

    # Access results
    print(f"Total users: {response.total_users}")
    print(f"Total non-customer issues: {response.total_non_customer_issues}")
    print(f"Total customer issues: {response.total_customer_issues}")

    for summary in response.user_summaries:
        print(f"\n{summary.user_email}:")
        print(f"  Non-customer: {summary.non_customer_count}")
        print(f"  Customer: {summary.customer_count}")
        print(f"  RCA issues: {summary.rca_customer_count}")

asyncio.run(main())
```

### Sync Usage

```python
from qm_app.services.jira_service.jira_activity_summary_service import (
    JiraActivitySummaryService
)
from qm_app.services.jira_service.models import JiraActivitySummaryRequest

# Create service
service = JiraActivitySummaryService()

# Create request
request = JiraActivitySummaryRequest(
    user_list=["user@example.com"],
    timezone="Asia/Shanghai"
)

# Generate summaries (sync)
response = service.summarize_activity(request)

print(f"Success: {response.success}")
print(f"Total issues: {response.total_non_customer_issues + response.total_customer_issues}")
```

### With Progress Callback

```python
from qm_app.services.jira_service.models import ProgressUpdate, ProgressStage

def progress_callback(update: ProgressUpdate) -> None:
    """Handle progress updates."""
    print(f"[{update.stage.value}] {update.progress_percent:.1f}% - {update.message}")

response = service.summarize_activity(request, on_progress=progress_callback)
```

### Custom Time Range

```python
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

tz = ZoneInfo("America/New_York")
end_time = datetime.now(tz)
start_time = end_time - timedelta(days=7)

request = JiraActivitySummaryRequest(
    start_time=start_time,
    end_time=end_time,
    user_list=["user@example.com"],
    timezone="America/New_York"
)

response = service.summarize_activity(request)
```

## LLM Summarization (Part 3)

The service uses Azure OpenAI (GPT-4o) to generate intelligent summaries of user activity. Summaries are generated separately for **non-customer issues** and **customer issues**, then combined.

### LLM-Generated Fields

```python
# Access LLM-generated content
for summary in response.user_summaries:
    print(f"User: {summary.user_email}")
    print(f"Combined Summary: {summary.summary}")
    print(f"Non-Customer Summary: {summary.non_customer_summary}")
    print(f"Customer Summary: {summary.customer_summary}")
    print(f"Key Activities: {summary.key_activities}")

# Access cost metrics
print(f"Total LLM Calls: {response.cost_metrics.llm_calls_count}")
print(f"Total Tokens: {response.cost_metrics.total_tokens}")
print(f"Estimated Cost: ${response.cost_metrics.estimated_cost_usd:.6f}")
```

### LLM Context Priority

The service optimizes LLM context by prioritizing the most relevant information:

| Scenario | Context Fed to LLM |
| -------- | ------------------ |
| Has `latest_update` AND `user_comments` | `summary` + `latest_update` + `user_comments` (skip `description`) |
| Has `latest_update` only | `summary` + `latest_update` (skip `description`) |
| Has `user_comments` only | `summary` + `user_comments` + truncated `description` |
| Neither available | `summary` + truncated `description` |

### Object-Based Batching

When user activity exceeds token limits, the service uses **object-based batching**:

1. Issues are grouped into batches based on token count
2. Each batch is summarized separately by the LLM
3. Batch summaries are merged into a final category summary

This approach ensures data integrity (no corruption from newlines in issue content).

### Parallel Processing Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    summarize_activity_async                  │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────┐    │
│  │          _generate_summaries_async                   │    │
│  │    (parallel processing with semaphore control)      │    │
│  ├─────────────────────────────────────────────────────┤    │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐              │    │
│  │  │  User 1 │  │  User 2 │  │  User N │  (parallel)  │    │
│  │  └────┬────┘  └────┬────┘  └────┬────┘              │    │
│  │       │            │            │                    │    │
│  │       ▼            ▼            ▼                    │    │
│  │  ┌─────────────────────────────────────────────┐    │    │
│  │  │       _generate_user_summary_async          │    │    │
│  │  │  (parallel: non-customer + customer calls)  │    │    │
│  │  └─────────────────────────────────────────────┘    │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

### LLM Configuration

```yaml
# config/jira_service.yaml
jira_activity_summary:
  llm:
    model: "gpt-4o"
    max_input_tokens: 8000
    safety_margin: 0.9
    prompt_overhead_tokens: 500
    effective_content_limit: 6700
    cache_prefix: "jira_activity_summary"
    cache_ttl_seconds: 3600
    max_concurrent_calls: 5  # Controls parallel LLM requests
```

## Celery Task Integration

### Starting a Background Task

```python
from qm_app.tasks.jira_activity_tasks import summarize_jira_activity_task

# Start task
result = summarize_jira_activity_task.delay({
    'start_time': '2026-01-01T00:00:00',
    'end_time': '2026-01-10T23:59:59',
    'user_list': ['user@example.com'],
    'timezone': 'Asia/Shanghai'
})

task_id = result.id
print(f"Task started: {task_id}")
```

### Checking Task Progress

```python
from celery.result import AsyncResult

# Check progress
task_info = AsyncResult(task_id)

print(f"State: {task_info.state}")

if task_info.state == 'SUCCESS':
    result = task_info.result
    print(f"Completed! Total users: {result['total_users']}")
elif task_info.info:
    progress = task_info.info
    print(f"Progress: {progress.get('progress_percent', 0):.1f}%")
    print(f"Message: {progress.get('message', '')}")
```

### Task States

| State | Description |
|-------|-------------|
| `PENDING` | Task waiting to be executed |
| `STARTED` | Task has started, parameters resolved |
| `FETCHING` | Fetching user activity from Jira |
| `SUMMARIZING` | Generating summaries for each user |
| `SUCCESS` | Task completed successfully |
| `FAILURE` | Task failed with error |

## REST API (Part 4)

The Jira Activity Summary API provides HTTP endpoints for asynchronous task execution with Celery integration.

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/jira/activity-summary/` | Start a new activity summary task |
| `GET` | `/api/jira/activity-summary/{task_id}/` | Poll for task status and results |

### Starting a Task (POST)

```bash
curl -X POST http://localhost:8000/api/jira/activity-summary/ \
  -H "Content-Type: application/json" \
  -d '{
    "start_time": "2026-01-01T00:00:00+08:00",
    "end_time": "2026-01-14T23:59:59+08:00",
    "user_list": ["user@example.com"],
    "timezone": "Asia/Shanghai",
    "timeout_per_user": 45
  }'
```

**Response (202 Accepted):**
```json
{
  "success": true,
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "STARTED",
  "message": "Jira activity summary task started"
}
```

### Polling for Results (GET)

```bash
curl http://localhost:8000/api/jira/activity-summary/{task_id}/
```

**Response (In Progress):**
```json
{
  "success": true,
  "task_id": "550e8400-...",
  "status": "FETCHING",
  "progress": {
    "percent": 35,
    "current_user": "user@example.com",
    "current_user_index": 1,
    "total_users": 3,
    "message": "Fetching activity for user@example.com..."
  }
}
```

**Response (Completed - Inline Result):**
```json
{
  "success": true,
  "task_id": "550e8400-...",
  "status": "COMPLETED",
  "result_inline": true,
  "result": {
    "request_params": {...},
    "user_summaries": [...],
    "total_users": 3,
    "success": true
  },
  "progress": {
    "percent": 100,
    "message": "Completed"
  }
}
```

**Response (Completed - Large Payload in MinIO):**
```json
{
  "success": true,
  "task_id": "550e8400-...",
  "status": "COMPLETED",
  "result_inline": false,
  "result_url": "https://minio.example.com/jira-activity-results/...",
  "expires_at": "2026-01-15T10:30:00Z",
  "progress": {
    "percent": 100,
    "message": "Completed"
  }
}
```

### Request Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `start_time` | ISO datetime | No | Today 00:00:00 | Start of time range |
| `end_time` | ISO datetime | No | Today 23:59:59 | End of time range |
| `user_list` | Array[Email] | No | All team members | List of user emails (max 50) |
| `timezone` | String | No | UTC | IANA timezone string |
| `timeout_per_user` | Integer | No | 30 | Timeout per user in seconds (5-300) |

### Rate Limiting

The API implements rate limiting to prevent abuse:

| Endpoint | Rate Limit | Scope |
|----------|------------|-------|
| POST `/activity-summary/` | 10 requests/minute | Per IP |
| GET `/activity-summary/{task_id}/` | 60 requests/minute | Per IP (1 req/sec) |

**Rate Limit Response (429 Too Many Requests):**
```json
{
  "detail": "Request was throttled. Expected available in 45 seconds."
}
```

**Best Practices:**
- Check for HTTP 429 status code
- Read `Retry-After` header for backoff duration
- Implement exponential backoff for retries
- Poll at reasonable intervals (1-2 seconds)

### Result Storage

Large results (> 512KB) are automatically stored in MinIO:

- **Small results**: Returned inline in the response
- **Large results**: Stored in MinIO with presigned URL
- **URL expiry**: 24 hours (configurable)
- **Bucket**: `jira-activity-results`
- **TTL**: 7 days (configurable)

### Error Responses

**Validation Error (400 Bad Request):**
```json
{
  "success": false,
  "error": {
    "timezone": ["Invalid timezone: Invalid/Timezone. Use IANA format"]
  }
}
```

**Task Failed (200 OK with success=false):**
```json
{
  "success": false,
  "task_id": "550e8400-...",
  "status": "FAILED",
  "error": "Jira API connection failed",
  "progress": {
    "percent": 25,
    "message": "Task failed during fetching stage"
  }
}
```

### API Testing

```bash
# Run API tests
source .venv/bin/activate
python -m pytest qm_app/views/jira_views/tests/test_jira_activity_api_basic.py -v

# Test specific functionality
python -m pytest qm_app/views/jira_views/tests/test_jira_activity_api_basic.py::TestJiraActivitySummaryAPIBasic -v
python -m pytest qm_app/views/jira_views/tests/test_jira_activity_api_basic.py::TestSharedAPIUtilities -v
python -m pytest qm_app/views/jira_views/tests/test_jira_activity_api_basic.py::TestJiraSerializers -v
```

## Configuration

All settings are loaded from `config/jira_service.yaml`:

```yaml
jira_activity_summary:
  # Default timezone for date calculations
  defaults:
    timezone: "Asia/Shanghai"

  # Statuses considered "closed"
  status:
    closed_statuses:
      - "Closed"
      - "Done"
      - "Resolved"
      - "Verified"
      - "Released"
    latest_status_field_id: "customfield_14502"

  # JQL query templates (placeholders: {user_email}, {start_date}, {end_date})
  jql_templates:
    non_customer: |
      (assignee = "{user_email}" AND updated >= "{start_date}" AND updated <= "{end_date}")
      AND type = Defect
      AND "Affected Customers[Paragraph]" IS EMPTY
    customer: |
      (assignee = "{user_email}" AND updated >= "{start_date}" AND updated <= "{end_date}")
      AND issuetype = Defect
      AND "Affected Customers[Paragraph]" IS NOT EMPTY

  # Fetching configuration
  fetching:
    max_comments_per_issue: 5
    max_description_length: 2000
    max_comments_length: 1000
    max_concurrent_requests: 5
    activity_cache_ttl_seconds: 3600

  # LLM configuration (Part 3)
  llm:
    model: "gpt-4o"
    max_input_tokens: 8000
```

## Data Models

### JiraActivitySummaryRequest

Request parameters for activity summarization:

```python
@dataclass
class JiraActivitySummaryRequest:
    start_time: Optional[datetime] = None  # Default: today start
    end_time: Optional[datetime] = None    # Default: today end
    user_list: Optional[List[str]] = None  # Default: all team members
    timezone: str = 'UTC'                  # IANA timezone
```

### JiraActivitySummaryResponse

Complete response with all user summaries:

```python
@dataclass
class JiraActivitySummaryResponse:
    request_params: JiraActivitySummaryRequest
    user_summaries: List[UserActivitySummary]
    total_users: int
    total_non_customer_issues: int
    total_customer_issues: int
    cost_metrics: ActivitySummaryCostMetrics
    generated_at: datetime
    success: bool
    errors: List[str]
```

### UserActivitySummary

Per-user activity summary:

```python
@dataclass
class UserActivitySummary:
    user_email: str
    user_name: Optional[str]
    time_range: Tuple[str, str]
    non_customer_count: int
    customer_count: int
    rca_customer_count: int
    rca_non_customer_count: int
    processed_customer_count: int
    reported_issue_count: int
    closed_issue_count: int
    summary: Optional[str]                 # LLM-generated combined summary
    key_activities: Tuple[str, ...]         # LLM-generated key activities
    non_customer_summary: Optional[str]     # LLM-generated (Part 3)
    customer_summary: Optional[str]         # LLM-generated (Part 3)
    success: bool
    error_message: Optional[str]
```

### ActivitySummaryCostMetrics

LLM usage and cost tracking (shared with GitHub service):

```python
@dataclass
class ActivitySummaryCostMetrics:
    prompt_tokens: int           # Total input tokens
    completion_tokens: int       # Total output tokens
    total_tokens: int            # Sum of input + output
    llm_calls_count: int         # Number of LLM API calls
    response_time_total_ms: int  # Total LLM response time
    model_used: str              # e.g., "gpt-4o"
    input_cost_usd: float        # Cost for input tokens
    output_cost_usd: float       # Cost for output tokens
    estimated_cost_usd: float    # Total estimated cost
```

### ProgressUpdate

Progress callback data:

```python
@dataclass
class ProgressUpdate:
    stage: ProgressStage
    progress_percent: float
    current_item: int
    total_items: int
    current_user: Optional[str]
    message: Optional[str]
    error: Optional[str]
    metadata: Optional[Dict[str, Any]]
```

## Testing

### Running Unit Tests

```bash
# Activate virtual environment
source .venv/bin/activate

# Run all related tests (Parts 1-3)
python -m pytest qm_app/services/jira_service/tests/test_jira_activity_summary_models.py \
                 qm_app/services/jira_service/tests/test_jira_fetch_service.py \
                 qm_app/services/jira_service/tests/test_timezone_utils.py \
                 qm_app/services/jira_service/tests/test_issue_accessor.py \
                 qm_app/services/jira_service/tests/test_jira_issue_activity_to_llm_context.py \
                 qm_app/services/jira_service/tests/test_jira_activity_llm_analysis.py \
                 qm_app/services/shared/models/tests/test_cost_metrics.py \
                 -v

# Run LLM-specific tests only (Part 3)
python -m pytest qm_app/services/jira_service/tests/test_jira_issue_activity_to_llm_context.py \
                 qm_app/services/jira_service/tests/test_jira_activity_llm_analysis.py \
                 qm_app/services/shared/models/tests/test_cost_metrics.py \
                 -v

# Run with coverage
python -m pytest qm_app/services/jira_service/tests/ -v --cov=qm_app/services/jira_service
```

### Running Real-World Integration Tests

Real-world tests are in a separate file and skipped by default. To run them:

#### Option 1: Via pytest

```bash
# Enable real-world tests with environment variable
ENABLE_REAL_JIRA_TESTS=1 python -m pytest \
    qm_app/services/jira_service/tests/test_jira_activity_summary_service_real_world.py -v -s
```

#### Option 2: Direct execution for IDE debugging

```bash
# Run directly (enables real tests automatically)
python qm_app/services/jira_service/tests/test_jira_activity_summary_service_real_world.py
```

This runs the `main()` function which executes all tests in order:
1. Service initialization
2. Sync summarization
3. Progress callback tracking
4. Past week summarization
5. Response serialization
6. Async summarization
7. Celery task parsing
8. Celery task execution (mocked state)
9. Progress factory methods
10. Callback exception handling

#### Option 3: Run a single test for debugging

Edit the `if __name__ == "__main__":` block in the test file:

```python
if __name__ == "__main__":
    os.environ['ENABLE_REAL_JIRA_TESTS'] = '1'

    # Run single test for focused debugging
    run_single_test('sync')  # Options: init, sync, async, progress, multi, week, serialize, celery, parse, factories, exception
```

### Test Files

| File | Description |
|------|-------------|
| `test_jira_activity_summary_models.py` | Data model validation, serialization |
| `test_jira_fetch_service.py` | JiraFetchService unit tests |
| `test_jira_fetch_service_real_world.py` | Real-world fetch service tests |
| `test_jira_activity_summary_service_real_world.py` | Real-world summary service and Celery tests |
| `test_timezone_utils.py` | Timezone utility functions |
| `test_issue_accessor.py` | Issue/Comment data accessors |
| `test_jira_issue_activity_to_llm_context.py` | **Part 3** LLM context priority tests |
| `test_jira_activity_llm_analysis.py` | **Part 3** LLM analysis unit tests |
| `test_jira_activity_llm_real_world.py` | **Part 3** Real-world LLM tests with main() |
| `shared/models/tests/test_cost_metrics.py` | **Part 3** Shared cost metrics tests |

## File Structure

```
qm_app/
├── services/
│   ├── shared/                                   # Part 3: Shared components
│   │   └── models/
│   │       ├── __init__.py
│   │       ├── cost_metrics.py                   # ActivitySummaryCostMetrics
│   │       └── tests/
│   │           └── test_cost_metrics.py
│   └── jira_service/
│       ├── jira_fetch_service.py                 # Part 1: Data fetching
│       ├── jira_activity_summary_service.py      # Part 2 & 3: Service + LLM
│       ├── models/
│       │   ├── jira_activity_config_models.py    # Config (inc. LLM settings)
│       │   └── jira_activity_summary_models.py   # Data models
│       ├── utils/
│       │   ├── timezone_utils.py                 # Timezone helpers
│       │   └── issue_accessor.py                 # Data accessors
│       ├── tests/
│       │   ├── test_jira_activity_summary_models.py
│       │   ├── test_jira_fetch_service.py
│       │   ├── test_jira_fetch_service_real_world.py
│       │   ├── test_jira_activity_summary_service_real_world.py
│       │   ├── test_jira_issue_activity_to_llm_context.py  # Part 3
│       │   ├── test_jira_activity_llm_analysis.py          # Part 3
│       │   └── test_jira_activity_llm_real_world.py        # Part 3
│       └── docs/jira_activity_summary/
│           ├── 01_JIRA_Fetch_Service_DESIGN.md
│           ├── 02_JIRA_Fetch_Integration_DESIGN.md
│           ├── 03_LLM_SUMMARY_ANALYSIS_DESIGN.md           # Part 3
│           ├── 04_LLM_SUMMARY_PROMPT_DESIGN.md             # Part 3
│           ├── JIRA_FETCH_SERVICE_README.md
│           └── JIRA_ACTIVITY_SUMMARY_README.md             # This file
├── tasks/
│   └── jira_activity_tasks.py                    # Celery tasks
└── services/llm/
    └── llm_service.py                            # LLM service (singleton)
```

## Error Handling

The service handles errors gracefully:

- **Invalid timezone**: Falls back to configured default
- **Missing configuration**: Uses sensible defaults
- **Jira API errors**: Propagated with context
- **Empty results**: Returns empty activity lists with success=True
- **Callback exceptions**: Logged but don't interrupt processing
- **Partial failures**: Individual user failures don't fail the entire request

## Progress Callback Contract

Progress callbacks should:
1. Not raise exceptions (service catches and logs them)
2. Handle all ProgressStage values
3. Be quick to execute (don't block processing)

```python
def safe_progress_callback(update: ProgressUpdate) -> None:
    """Example safe callback implementation."""
    try:
        # Update UI, database, or task state
        print(f"{update.stage.value}: {update.progress_percent:.1f}%")
    except Exception as e:
        # Log but don't raise
        logger.warning(f"Progress callback error: {e}")
```

## Dependencies

- **JiraFetchService**: Data fetching from Jira API
- **TeamOwnerService**: Default user resolution
- **ConfigurationService**: YAML configuration loading
- **Celery**: Background task execution (optional)
- **LLMService** (Part 3): Azure OpenAI integration
- **Jinja2PromptTemplateService** (Part 3): Prompt template rendering
- **tiktoken** (Part 3): Token counting for batching
- **ActivitySummaryCostMetrics** (Part 3): Shared cost tracking with GitHub service

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-01 | Part 1: Data Fetching (JiraFetchService) |
| 1.1.0 | 2026-01 | Part 2: Integration Layer (JiraActivitySummaryService) |
| 1.2.0 | 2026-01 | Part 3: LLM Summarization (GPT-4o integration, parallel processing, cost tracking) |
| 1.3.0 | 2026-01 | Part 4: REST API (Async task-based API, rate limiting, MinIO result storage, comprehensive testing) |

---

**Related Documents:**
- [01_JIRA_Fetch_Service_DESIGN.md](./01_JIRA_Fetch_Service_DESIGN.md) - Fetch service design
- [02_JIRA_Fetch_Integration_DESIGN.md](./02_JIRA_Fetch_Integration_DESIGN.md) - Integration design
- [03_LLM_SUMMARY_ANALYSIS_DESIGN.md](./03_LLM_SUMMARY_ANALYSIS_DESIGN.md) - LLM integration design
- [05_API_IMPLEMENTATION_TDD_PLAN.md](./05_API_IMPLEMENTATION_TDD_PLAN.md) - REST API implementation plan
- [JIRA_FETCH_SERVICE_README.md](./JIRA_FETCH_SERVICE_README.md) - Fetch service user guide
