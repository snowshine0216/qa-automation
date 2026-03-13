# Jira Fetch Service - User Guide

## Overview

The **Jira Fetch Service** retrieves user activity from Jira issues within a configurable time range. It separates issues into **non-customer** and **customer** categories, and filters comments by both author and time range. This data is designed for downstream LLM-powered summarization.

## Features

- **Time-Range Filtering**: Fetch issues updated within a specific date range
- **User-Based Filtering**: Filter issues and comments by user email
- **Category Separation**: Automatically categorize issues as customer-related or non-customer
- **Timezone Support**: Full IANA timezone support for accurate date calculations
- **Comment Filtering**: Extract only relevant user comments within the specified timeframe
- **Configuration-Driven**: All settings loaded from YAML configuration

## Quick Start

### Basic Usage

```python
import asyncio
from datetime import datetime
from qm_app.services.jira_service.jira_fetch_service import JiraFetchService

async def main():
    service = JiraFetchService()
    
    # Fetch user activity for the last 7 days
    user_activity = await service.fetch_user_activity_async(
        user_email="user@example.com",
        start_time=datetime(2024, 1, 1),
        end_time=datetime(2024, 1, 7),
        timezone="Asia/Shanghai"
    )
    
    # Access activity data
    print(f"Total issues: {user_activity.total_issues}")
    print(f"Non-customer issues: {user_activity.non_customer_count}")
    print(f"Customer issues: {user_activity.customer_count}")
    
    # Iterate through issues
    for issue in user_activity.non_customer_issues:
        print(f"{issue.issue_key}: {issue.summary}")
        print(f"  Comments by user: {issue.comment_count}")

asyncio.run(main())
```

### Using Default Parameters

If you omit parameters, the service uses defaults from configuration:

```python
# Uses default user, today's date range, and configured timezone
user_activity = await service.fetch_user_activity_async()
```

## Configuration

Settings are loaded from `config/jira_service.yaml`:

```yaml
jira_activity_summary:
  # Default timezone for date calculations
  default_timezone: "Asia/Shanghai"
  
  # Statuses considered "closed"
  closed_statuses:
    - "Closed"
    - "Done"
    - "Resolved"
  
  # JQL query templates
  jql_templates:
    non_customer: |
      project != STO 
      AND assignee = "{user_email}" 
      AND updated >= "{start_date}" 
      AND updated <= "{end_date}"
      ORDER BY updated DESC
    customer: |
      project = STO 
      AND assignee = "{user_email}" 
      AND updated >= "{start_date}" 
      AND updated <= "{end_date}"
      ORDER BY updated DESC
  
  # Fields to fetch
  issue_fields:
    - "key"
    - "summary"
    - "description"
    - "status"
    - "assignee"
    - "comment"
    - "customfield_14502"
  
  # Custom field for latest status update
  latest_status_field_id: "customfield_14502"
```

## Data Models

### UserJiraActivity

The main response object containing all user activity:

```python
@dataclass(frozen=True)
class UserJiraActivity:
    user_email: str
    start_time: datetime
    end_time: datetime
    timezone: str
    non_customer_issues: list[JiraIssueActivity]
    customer_issues: list[JiraIssueActivity]
    
    # Properties
    total_issues: int
    non_customer_count: int
    customer_count: int
```

### JiraIssueActivity

Individual issue activity details:

```python
@dataclass(frozen=True)
class JiraIssueActivity:
    issue_key: str
    summary: str
    description: str
    status: str
    assignee_email: str | None
    category: IssueCategory
    user_comments: list[dict]
    is_closed: bool
    latest_update: str | None
    
    # Properties
    comment_count: int
```

### IssueCategory

Enum for issue categorization:

```python
class IssueCategory(Enum):
    NON_CUSTOMER = "non_customer"
    CUSTOMER = "customer"
```

## Timezone Utilities

Helper functions for timezone handling:

```python
from qm_app.services.jira_service.utils.timezone_utils import (
    get_day_bounds_in_timezone,
    get_today_bounds_in_timezone,
    convert_to_jql_date,
    is_valid_iana_timezone
)

# Get start/end of a specific day
start, end = get_day_bounds_in_timezone(
    datetime(2024, 1, 15),
    "America/New_York"
)

# Get today's bounds
today_start, today_end = get_today_bounds_in_timezone("Asia/Shanghai")

# Format for JQL
jql_date = convert_to_jql_date(datetime.now())  # "2024-01-15"

# Validate timezone
is_valid = is_valid_iana_timezone("Asia/Shanghai")  # True
```

## Testing

### Running Unit Tests

```bash
# Activate virtual environment
source .venv/bin/activate

# Run all Jira Fetch Service tests
python -m pytest qm_app/services/jira_service/tests/test_jira_activity_summary_models.py \
                 qm_app/services/jira_service/tests/test_timezone_utils.py \
                 qm_app/services/jira_service/tests/test_issue_accessor.py \
                 qm_app/services/jira_service/tests/test_jira_fetch_service.py \
                 -v

# Run with coverage
python -m pytest qm_app/services/jira_service/tests/ -v --cov=qm_app/services/jira_service
```

### Test Files

| File | Description |
|------|-------------|
| `test_jira_activity_summary_models.py` | Data model validation, serialization |
| `test_timezone_utils.py` | Timezone utility functions |
| `test_issue_accessor.py` | Issue/Comment data accessors |
| `test_jira_fetch_service.py` | Service logic, JQL building |
| `test_jira_fetch_service_real_world.py` | Real-world integration (skipped) |

### Real-World Integration Tests

Real-world tests are in a separate file and marked as skipped by default:

```bash
# Run real-world tests (requires Jira credentials)
python -m pytest qm_app/services/jira_service/tests/test_jira_fetch_service_real_world.py \
                 -v --no-header -p no:warnings
```

To enable real-world tests, remove the `@pytest.mark.skip` decorator and ensure:
1. Valid Jira credentials in environment variables
2. Network access to Jira server
3. Test user email exists in Jira

## File Structure

```
qm_app/services/jira_service/
├── jira_fetch_service.py              # Main service
├── models/
│   ├── jira_activity_config_models.py # Configuration models
│   └── jira_activity_summary_models.py # Data models
├── utils/
│   ├── timezone_utils.py              # Timezone helpers
│   └── issue_accessor.py              # Data accessors
├── tests/
│   ├── test_jira_activity_summary_models.py
│   ├── test_jira_fetch_service.py
│   ├── test_timezone_utils.py
│   ├── test_issue_accessor.py
│   └── test_jira_fetch_service_real_world.py  # Skipped
└── docs/
    └── jira_activity_summary/
        ├── 01_JIRA_Fetch_Service_DESIGN.md     # Design spec
        └── JIRA_FETCH_SERVICE_README.md        # This file
```

## Error Handling

The service handles common errors gracefully:

- **Invalid timezone**: Falls back to configured default
- **Missing configuration**: Uses sensible defaults
- **Jira API errors**: Propagated with context
- **Empty results**: Returns empty activity lists

## Dependencies

- `JiraBaseService`: Core Jira connection
- `JiraSearchService`: JQL query execution
- `TeamOwnerService`: Default user resolution
- `ConfigurationService`: YAML configuration loading

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-01 | Initial implementation (Part 1: Data Fetching) |

---

**Related Documents:**
- [01_JIRA_Fetch_Service_DESIGN.md](./01_JIRA_Fetch_Service_DESIGN.md) - Technical design specification
- [02_JIRA_Fetch_Integration_DESIGN.md](./02_JIRA_Fetch_Integration_DESIGN.md) - Service orchestration design
- [03_LLM_SUMMARY_ANALYSIS_DESIGN.md](./03_LLM_SUMMARY_ANALYSIS_DESIGN.md) - LLM integration design
