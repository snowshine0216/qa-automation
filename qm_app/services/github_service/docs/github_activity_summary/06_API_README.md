# GitHub Activity Summary API

REST API for generating GitHub activity summaries with background task processing.

## Overview

The GitHub Activity Summary API provides endpoints to generate comprehensive summaries of GitHub activity for specified users within a time range. It uses Celery for background task processing and supports progress tracking for long-running operations.

## Endpoints

### Start Summary Task

**POST** `/api/github/activity-summary/`

Start a new GitHub activity summary task.

#### Request Body (All fields optional)

```json
{
    "start_time": "2026-01-01T00:00:00+08:00",
    "end_time": "2026-01-14T23:59:59+08:00",
    "user_list": ["xuyin_mstr", "pchen_mstr"],
    "repos": ["mstr-kiai/web-dossier", "mstr-tech/Yati"],
    "timezone": "Asia/Shanghai",
    "timeout_per_user": 45
}
```

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `start_time` | ISO datetime | No | Today 00:00:00 | Start of time range |
| `end_time` | ISO datetime | No | Today 23:59:59 | End of time range |
| `user_list` | string[] | No | From `team_owner.yaml` | GitHub usernames to process |
| `repos` | string[] | No | From `auto_approve.yaml` | Repositories in `owner/repo` format |
| `timezone` | string | No | `UTC` | IANA timezone string |
| `timeout_per_user` | integer | No | 30 | Per-user timeout in seconds (5-300) |

#### Input Limits

- `user_list`: Maximum 50 users per request (configurable via `github_service.yaml`)

#### Response (202 Accepted)

```json
{
    "success": true,
    "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "status": "STARTED",
    "message": "GitHub activity summary task started"
}
```

#### Error Response (400 Bad Request)

```json
{
    "success": false,
    "error": {
        "timezone": ["Invalid timezone: Invalid/Timezone. Use IANA format (e.g., 'UTC', 'Asia/Shanghai')"]
    }
}
```

---

### Poll Task Status

**GET** `/api/github/activity-summary/{task_id}/`

Poll for task status and results.

#### Response (200 OK)

##### In Progress

```json
{
    "success": true,
    "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "status": "FETCHING",
    "progress": {
        "percent": 35.0,
        "current_user": "xuyin_mstr",
        "current_user_index": 1,
        "total_users": 3,
        "message": "Fetching activity for xuyin_mstr"
    }
}
```

##### Completed (Inline Result)

```json
{
    "success": true,
    "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "status": "COMPLETED",
    "result_inline": true,
    "progress": { "percent": 100, "message": "Completed" },
    "result": {
        "user_summaries": [
            {
                "github_user": "xuyin_mstr",
                "user_name": "Xue, Yin",
                "activity_summary": "...",
                "commit_count": 15,
                "pr_count": 3,
                "file_metrics": { ... }
            }
        ],
        "total_commits": 15,
        "total_prs": 3,
        "cost_metrics": { ... }
    }
}
```

##### Completed (MinIO-Stored Result for Large Payloads)

```json
{
    "success": true,
    "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "status": "COMPLETED",
    "result_inline": false,
    "result_url": "https://minio.example.com/presigned/result.json",
    "expires_at": "2026-01-15T00:00:00Z",
    "progress": { "percent": 100, "message": "Completed" }
}
```

##### Failed

```json
{
    "success": false,
    "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "status": "FAILED",
    "error": "GitHub API rate limit exceeded"
}
```

##### Timeout

```json
{
    "success": false,
    "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "status": "TIMEOUT",
    "error": "Task timed out",
    "timed_out_users": ["user1", "user2"]
}
```

---

## Task States

| State | Description |
|-------|-------------|
| `PENDING` | Task is queued or unknown |
| `STARTED` | Task has started, parameters resolved |
| `FETCHING` | Fetching user activity from GitHub API |
| `SUMMARIZING` | Generating LLM summaries |
| `AGGREGATING` | Aggregating results |
| `COMPLETED` | Task completed successfully |
| `FAILED` | Task failed with error |
| `TIMEOUT` | Task or user processing timed out |

---

## Configuration

API behavior is configured in `config/github_service.yaml`:

```yaml
activity_summary_api:
  max_user_count: 50              # Maximum users per request

  timeout:
    per_user_seconds: 30          # Default per-user timeout
    total_task_seconds: 600       # Maximum total task duration

  celery:
    task_ttl_seconds: 7200        # Task result expiry (2 hours)
    soft_time_limit: 1800         # Celery soft time limit (30 min)
    time_limit: 3600              # Celery hard time limit (1 hour)

  result_storage:
    enabled: true                 # Enable MinIO storage for large results
    max_inline_size_kb: 512       # Threshold for MinIO storage
    bucket: 'github-activity-results'
    ttl_days: 7                   # Result expiry
    presigned_url_expiry_hours: 24
```

---

## Usage Examples

### Python (requests)

```python
import requests
import time

# Start task
response = requests.post(
    'http://localhost:8000/api/github/activity-summary/',
    json={
        'user_list': ['xuyin_mstr'],
        'timezone': 'Asia/Shanghai'
    }
)
task_id = response.json()['task_id']

# Poll for completion
while True:
    status_response = requests.get(
        f'http://localhost:8000/api/github/activity-summary/{task_id}/'
    )
    data = status_response.json()
    
    print(f"Status: {data['status']}, Progress: {data.get('progress', {}).get('percent', 0)}%")
    
    if data['status'] in ['COMPLETED', 'FAILED', 'TIMEOUT']:
        break
    
    time.sleep(2)

# Handle result
if data['status'] == 'COMPLETED':
    if data.get('result_inline', True):
        result = data['result']
    else:
        # Download from MinIO
        result = requests.get(data['result_url']).json()
    print(result)
```

### cURL

```bash
# Start task
curl -X POST http://localhost:8000/api/github/activity-summary/ \
    -H "Content-Type: application/json" \
    -d '{"user_list": ["xuyin_mstr"]}'

# Poll status
curl http://localhost:8000/api/github/activity-summary/{task_id}/
```

---

## Error Handling

### Partial Success

If some users fail but others succeed, the API returns:
- `success: true` (task completed)
- Individual user summaries contain `success: false` and `error` fields for failed users

### API Endpoint Rate Limiting

The API implements throttling to prevent abuse and protect system resources:

| Endpoint | Limit | Scope | Response on Exceed |
|----------|-------|-------|-------------------|
| `POST /api/github/activity-summary/` | 10 requests/min | Per IP | 429 Too Many Requests |
| `GET /api/github/activity-summary/{task_id}/` | 60 requests/min | Per IP | 429 Too Many Requests |

**Throttle Response (429):**

```json
{
    "detail": "Request was throttled. Expected available in 42 seconds."
}
```

**Client Recommendations:**
1. Check for HTTP 429 status code
2. Read `Retry-After` header for backoff duration
3. Implement exponential backoff for retries
4. For polling, use 2-3 second intervals (well within 60/min limit)

### GitHub API Rate Limits

The API respects GitHub API rate limits. If rate limits are hit:
- Per-user timeouts skip slow users
- The task continues processing remaining users
- Timed out users are reported in `timed_out_users`

---

## Related Documentation

- [01_IMPLEMENTATION_README.md](01_IMPLEMENTATION_README.md) - Implementation overview
- [02_LLM_ACTIVITY_ANALYSIS_README.md](02_LLM_ACTIVITY_ANALYSIS_README.md) - LLM Analysis details
- [05_API_IMPLEMENTATION_TDD_PLAN.md](05_API_IMPLEMENTATION_TDD_PLAN.md) - TDD Plan
