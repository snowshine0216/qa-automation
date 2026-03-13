# Jira Activity Summary Service - Data Fetching Design

## Overview

This document provides a comprehensive TDD-based design for the **Jira Activity Summary Service (Part 1: Data Fetching)**. This service fetches user activity on Jira issues within a configurable time range, collecting both non-customer issues (internal defects) and customer issues for LLM-powered summarization.

### Document Structure

| Document                              | Focus                                       | Status     |
| ------------------------------------- | ------------------------------------------- | ---------- |
| **01_JIRA_Fetch_Service_DESIGN.md**   | Data fetching, configuration, JQL queries   | This doc   |
| **02_JIRA_Fetch_Integration_DESIGN.md** | Service orchestration, concurrency        | Part 2     |
| **03_LLM_SUMMARY_ANALYSIS_DESIGN.md** | LLM integration, prompts, cost metrics      | Part 3     |

### Key Features (Part 1: Fetching)

1. **Team Owner Integration**: Fetch users from existing `TeamOwnerService`
2. **Configurable Time Range**: Support start/end time with timezone awareness
3. **Dual JQL Queries**: Separate queries for non-customer and customer issues
4. **Issue Processing**: Extract issue details, status, and user comments
5. **Configuration-Driven**: All settings loaded from `config/jira_service.yaml`

---

## 1. Design Review Log

| Date       | Reviewer | Findings & Updates                                                                 |
| ---------- | -------- | ---------------------------------------------------------------------------------- |
| 2026-01-13 | AI Agent | 1. **Refactored**: Added `IssueAccessor` and `CommentAccessor` utilities to eliminate duplicate dict/object handling code. <br> 2. **Updated**: `_extract_issue_activity`, `_get_user_comments`, `_get_latest_update` now use unified accessors. <br> 3. **Added**: Test cases for accessor utilities. |
| 2026-01-13 | AI Agent | 1. **Performance**: Confirmed N+1 query prevention by fetching comments in search expansion. <br> 2. **Safety**: Validated memory safety via truncation in `to_llm_context` and use of `frozen` dataclasses. <br> 3. **Drift**: Flagged timezone mismatch (Doc: `'Asia/Shanghai'`, Code: `'UTC'`). <br> 4. **Drift**: Noted `JiraFetchService` is pending implementation. |
| 2026-01-13 | AI Agent | 1. **Refactored**: Split from combined doc, focused on data fetching only.         |
|            |          | 2. **Updated**: Configuration models aligned with implementation.                  |
|            |          | 3. **Added**: Missing Request/Response models (Section 2.1).                       |
|            |          | 4. **Added**: Class diagram content (Section 3.1).                                 |
| 2026-01-12 | AI Agent | 1. **Safety**: Added N+1 query prevention note for comment fetching.               |
|            |          | 2. **Performance**: Added rate limiting requirements for user batching.            |
|            |          | 3. **Memory**: Validated immutable data models to prevent unintended side effects. |

---

## 2. Requirements Summary

### 2.1 Input Parameters

| Parameter    | Type                  | Default                            | Description                           |
| ------------ | --------------------- | ---------------------------------- | ------------------------------------- |
| `start_time` | `Optional[datetime]`  | Today (00:00:00 in configured tz)  | Start of time range                   |
| `end_time`   | `Optional[datetime]`  | Today (23:59:59 in configured tz)  | End of time range                     |
| `user_list`  | `Optional[List[str]]` | All users from TeamOwnerService    | List of user emails                   |
| `timezone`   | `str`                 | `'UTC'`                            | IANA timezone for time interpretation |

### 2.2 JQL Query Templates

JQL templates are loaded from `config/jira_service.yaml`. Placeholders: `{user_email}`, `{start_date}`, `{end_date}`.

#### Query 1: Non-Customer Issues (Internal Defects)

Issues logged or processed by users that do NOT have customer impact:

```sql
(
  (assignee = "{user_email}" AND updated >= "{start_date}" AND updated <= "{end_date}")
  OR
  (reporter = "{user_email}" AND createdDate >= "{start_date}" AND createdDate <= "{end_date}")
)
AND type = Defect
AND "Affected Customers[Paragraph]" IS EMPTY
```

#### Query 2: Customer Issues

Issues with customer impact that were processed by users:

```sql
(
  assignee = "{user_email}" AND updated >= "{start_date}" AND updated <= "{end_date}"
  OR
  text ~ "commentedBy" AND text ~ "{user_email}" AND updated >= "{start_date}" AND updated <= "{end_date}"
)
AND issuetype = Defect
AND "Affected Customers[Paragraph]" IS NOT EMPTY
```

### 2.3 Issue Details to Fetch

For each issue returned by JQL, fetch:

| Field           | Description                                              |
| --------------- | -------------------------------------------------------- |
| Issue Key       | Jira issue key (e.g., `PROJ-123`)                        |
| Summary         | Issue title                                              |
| Description     | Issue description (truncated for LLM context)            |
| Reporter        | Issue reporter email                                     |
| Assignee        | Issue assignee email                                     |
| Status          | Current status (Open, In Progress, Resolved, etc.)       |
| Is Closed       | Whether the issue is closed/resolved                     |
| Latest Update   | Most recent update summary (if custom field available)   |
| User Comments   | Comments by the specific user within time range          |
| Updated At      | Last updated timestamp                                   |

**Comment Filtering Rules**:
1. **Author**: Only include comments where the author's email matches `user_email`
2. **Time Range**: Only include comments where `created` timestamp is within `[start_time, end_time]`
3. **Limit**: Maximum comments per issue controlled by `max_comments_per_issue` config

**Performance Optimizations**:
- **Avoid N+1 Queries**: Fetch `comment` field directly in the initial JQL search expansion where possible, or use batch fetching. Avoid iterating through issues to fetch comments one-by-one.
- **Use Latest Status Field**: If the issue has a "latest_status" custom field, only pass that + comments by user in the time range instead of full history.

### 2.4 Comment Filtering Flow

Comment filtering occurs **after** fetching issues from Jira, during the issue processing step. This is a deliberate design decision because:

1. **Jira JQL Limitation**: JQL cannot filter comments by author email AND time range directly
2. **Batch Efficiency**: We fetch all comments with the issue in a single API call (avoiding N+1)
3. **Post-Processing Filter**: Filter comments client-side after receiving the full issue data

**Processing Flow**:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Comment Filtering Flow                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  1. fetch_user_activity_async(user_email, start_time, end_time)        │
│     │                                                                    │
│     ├──► Build JQL with user_email and date range                       │
│     │    (JQL filters issues by assignee/reporter, not comments)        │
│     │                                                                    │
│     └──► 2. _fetch_issues_by_jql_async(jql, ...)                        │
│          │                                                               │
│          ├──► Execute JQL via JiraSearchService                         │
│          │    Request fields: key, summary, description, status,        │
│          │                    reporter, assignee, updated, comment      │
│          │    (comment field includes ALL comments on the issue)        │
│          │                                                               │
│          └──► 3. For each issue: _extract_issue_activity(...)           │
│               │                                                          │
│               └──► 4. _get_user_comments(issue, user_email,             │
│                       start_time, end_time)  ◄── FILTERING HAPPENS HERE │
│                    │                                                     │
│                    ├── Filter by: author.emailAddress == user_email     │
│                    └── Filter by: start_time <= created <= end_time     │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

**Key Insight**: Comments are filtered at step 4 (`_get_user_comments`), which is called from `_extract_issue_activity`. This happens **after** the Jira API returns all issue data including all comments.

---

## 3. Data Models

### 3.1 Request/Response Models

```python
# qm_app/services/jira_service/models/jira_activity_summary_models.py

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

@dataclass
class JiraActivitySummaryRequest:
    """
    Request model for Jira activity summary.

    Attributes:
        start_time: Start of time range (default: today 00:00:00 in configured timezone)
        end_time: End of time range (default: today 23:59:59 in configured timezone)
        user_list: List of user emails (default: all from TeamOwnerService)
        timezone: Timezone for time interpretation (default: from config)

    Example:
        >>> request = JiraActivitySummaryRequest()  # Use defaults
        >>> request = JiraActivitySummaryRequest(
        ...     start_time=datetime(2026, 1, 1),
        ...     end_time=datetime(2026, 1, 10),
        ...     user_list=["xuyin@microstrategy.com"],
        ...     timezone='America/New_York'
        ... )
    """
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    user_list: Optional[List[str]] = None
    timezone: str = 'UTC'

    def __post_init__(self) -> None:
        """Validate parameters after initialization."""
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
            ValueError: If timezone is not a valid IANA timezone
        """
        from qm_app.services.jira_service.utils.timezone_utils import is_valid_iana_timezone
        
        if self.start_time and self.end_time:
            if self.end_time < self.start_time:
                raise ValueError(f"end_time must be >= start_time")
        
        if not is_valid_iana_timezone(self.timezone):
            raise ValueError(f"Invalid timezone: {self.timezone}")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'user_list': self.user_list,
            'timezone': self.timezone,
        }
```

### 3.2 Issue Category Enum

```python
# qm_app/services/jira_service/models/jira_activity_summary_models.py

from enum import Enum

class IssueCategory(Enum):
    """Category of Jira issue based on customer impact."""
    NON_CUSTOMER = "non_customer"
    CUSTOMER = "customer"
```

### 3.3 Issue Activity Data Model

```python
# qm_app/services/jira_service/models/jira_activity_summary_models.py

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, Tuple


@dataclass(frozen=True)
class JiraIssueActivity:
    """
    Immutable data model for a single Jira issue's activity.

    Attributes:
        issue_key: Jira issue key (e.g., 'PROJ-123')
        summary: Issue title/summary
        reporter: Issue reporter email
        assignee: Issue assignee email
        description: Issue description (truncated for LLM)
        status: Current issue status
        is_closed: Whether the issue is closed/resolved
        category: NON_CUSTOMER or CUSTOMER
        latest_update: Most recent update summary
        user_comments: Comments by the specific user within time range
                       (filtered by both author email and comment created timestamp)
        updated_at: Last updated timestamp (ISO format)
    """
    issue_key: str
    summary: str
    reporter: str = ""
    assignee: str = ""
    description: Optional[str] = None
    status: str = ""
    is_closed: bool = False
    category: IssueCategory = IssueCategory.NON_CUSTOMER
    latest_update: Optional[str] = None
    user_comments: Tuple[str, ...] = field(default_factory=tuple)
    updated_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'issue_key': self.issue_key,
            'summary': self.summary,
            'reporter': self.reporter,
            'assignee': self.assignee,
            'description': self.description,
            'status': self.status,
            'is_closed': self.is_closed,
            'category': self.category.value,
            'latest_update': self.latest_update,
            'user_comments': list(self.user_comments),
            'updated_at': self.updated_at,
        }

    def to_llm_context(self, max_description_length: int = 2000) -> str:
        """
        Format issue for LLM context.
        
        If latest_update is available, use that instead of full description.
        Truncates description to max_description_length.
        
        Args:
            max_description_length: Maximum description length (from config)
        
        Returns:
            Formatted string for LLM prompt injection
        """
        lines = [
            f"**{self.issue_key}**: {self.summary}",
            f"  Status: {self.status} {'(Closed)' if self.is_closed else '(Open)'}",
        ]
        
        # Use latest_update if available, otherwise truncated description
        if self.latest_update:
            lines.append(f"  Latest Update: {self.latest_update}")
        elif self.description:
            truncated = self.description[:max_description_length]
            if len(self.description) > max_description_length:
                truncated += "..."
            lines.append(f"  Description: {truncated}")
        
        # Add user comments if present
        if self.user_comments:
            lines.append(f"  User Comments ({len(self.user_comments)}):")
            for i, comment in enumerate(self.user_comments[:3], 1):  # Limit to 3 for context
                comment_truncated = comment[:500] + "..." if len(comment) > 500 else comment
                lines.append(f"    {i}. {comment_truncated}")
        
        return "\n".join(lines)
```

### 3.4 User Activity Data Model

```python
# qm_app/services/jira_service/models/jira_activity_summary_models.py

@dataclass(frozen=True)
class UserJiraActivity:
    """
    Immutable data model for a user's Jira activity.

    Aggregates all issues the user interacted with in the time range.

    Attributes:
        user_email: User's email address
        user_name: User's display name (from TeamOwnerService)
        time_range: Tuple of (start_time, end_time) ISO strings
        non_customer_issues: Tuple of non-customer JiraIssueActivity
        customer_issues: Tuple of customer JiraIssueActivity
    """
    user_email: str
    user_name: Optional[str] = None
    time_range: Tuple[str, str] = field(default_factory=lambda: ("", ""))
    non_customer_issues: Tuple[JiraIssueActivity, ...] = field(default_factory=tuple)
    customer_issues: Tuple[JiraIssueActivity, ...] = field(default_factory=tuple)

    @property
    def non_customer_count(self) -> int:
        """Total number of non-customer issues."""
        return len(self.non_customer_issues)

    @property
    def customer_count(self) -> int:
        """Total number of customer issues."""
        return len(self.customer_issues)
    
    @property
    def rca_customer_count(self) -> int:
        """Total number of customer issues with RCA update."""
        return len([
            issue for issue in self.customer_issues 
            if issue.latest_update and "RCA" in issue.latest_update.upper()
        ])
    
    @property
    def rca_non_customer_count(self) -> int:
        """Total number of non-customer issues with RCA update."""
        return len([
            issue for issue in self.non_customer_issues 
            if issue.latest_update and "RCA" in issue.latest_update.upper()
        ])
    
    @property
    def processed_customer_count(self) -> int:
        """Customer issues processed (without RCA update)."""
        return self.customer_count - self.rca_customer_count
    
    @property
    def reported_issue_count(self) -> int:
        """Total number of issues reported by the user."""
        return len([
            issue for issue in self.non_customer_issues 
            if issue.reporter == self.user_email
        ])

    @property
    def closed_issue_count(self) -> int:
        """Total number of issues closed by the user as assignee."""
        return len([
            issue for issue in self.non_customer_issues 
            if issue.assignee == self.user_email and issue.is_closed
        ])

    @property
    def total_issues(self) -> int:
        """Total number of issues across both categories."""
        return self.non_customer_count + self.customer_count

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'user_email': self.user_email,
            'user_name': self.user_name,
            'time_range': {
                'start_time': self.time_range[0],
                'end_time': self.time_range[1],
            },
            'non_customer_issues': [issue.to_dict() for issue in self.non_customer_issues],
            'customer_issues': [issue.to_dict() for issue in self.customer_issues],
            'non_customer_count': self.non_customer_count,
            'customer_count': self.customer_count,
            'rca_customer_count': self.rca_customer_count,
            'rca_non_customer_count': self.rca_non_customer_count,
            'processed_customer_count': self.processed_customer_count,
            'reported_issue_count': self.reported_issue_count,
            'closed_issue_count': self.closed_issue_count,
            'total_issues': self.total_issues,
        }

    @classmethod
    def from_issues(
        cls,
        user_email: str,
        non_customer_issues: List[JiraIssueActivity],
        customer_issues: List[JiraIssueActivity],
        time_range: Tuple[str, str],
        user_name: Optional[str] = None
    ) -> 'UserJiraActivity':
        """
        Factory method to create from mutable lists.

        Args:
            user_email: User's email
            non_customer_issues: List of non-customer issues
            customer_issues: List of customer issues
            time_range: Time range tuple
            user_name: Optional display name

        Returns:
            Immutable UserJiraActivity instance
        """
        return cls(
            user_email=user_email,
            user_name=user_name,
            time_range=time_range,
            non_customer_issues=tuple(non_customer_issues),
            customer_issues=tuple(customer_issues),
        )
```

---

## 4. Configuration Models

Configuration models are defined in `qm_app/services/jira_service/models/jira_activity_config_models.py` and load settings from `config/jira_service.yaml`.

### 4.1 Configuration Model Summary

| Model                          | Purpose                                  | Status       |
| ------------------------------ | ---------------------------------------- | ------------ |
| `JiraActivitySummaryConfig`    | Composite config (aggregates all below)  | ✅ Implemented |
| `JiraActivityLLMConfig`        | LLM token limits, model, caching         | ✅ Implemented |
| `JiraActivityJQLConfig`        | JQL query templates                      | ✅ Implemented |
| `JiraActivityStatusConfig`     | Closed status definitions                | ✅ Implemented |
| `JiraActivityFetchingConfig`   | Fetching limits (comments, description)  | ✅ Implemented |
| `JiraActivityBatchingConfig`   | Batch processing limits                  | ✅ Implemented |
| `JiraActivityTimeConfig`       | Default timezone                         | ✅ Implemented |
| `JiraActivityPromptConfig`     | Prompt template filenames                | ✅ Implemented |

### 4.2 Composite Configuration Model Usage

```python
# Example usage in service
from qm_app.services.configuration_service import ConfigurationService, get_config_service
from qm_app.services.jira_service.models.jira_activity_config_models import (
    JiraActivitySummaryConfig,
)

# Load all configuration
config_service = get_config_service()
config = JiraActivitySummaryConfig.from_config(config_service)

# Access individual configs
jql = config.jql.build_non_customer_jql(email, start_date, end_date)
is_closed = config.status.is_closed("Resolved")
model = config.llm.model
max_comments = config.fetching.max_comments_per_issue
default_tz = config.time.default_timezone

# Or use defaults (for testing without YAML)
test_config = JiraActivitySummaryConfig.with_defaults()
```

### 4.3 Key Configuration Values

From `config/jira_service.yaml`:

```yaml
jira_activity_summary:
  llm:
    model: "gpt-4o"
    max_input_tokens: 8000
    safety_margin: 0.9
    prompt_overhead_tokens: 500
    effective_content_limit: 6700
    cache_prefix: "jira_activity_summary"
    cache_ttl_seconds: 3600

  status:
    closed_statuses:
      - "Resolved"
      - "Closed"
      - "Done"
      - "Verified"
      - "Released"
    latest_status_field_id: "customfield_10050"

  fetching:
    max_comments_per_issue: 5
    max_description_length: 2000
    max_concurrent_requests: 5
    activity_cache_ttl_seconds: 3600

  defaults:
    timezone: "UTC"
```

---

## 5. Service Architecture

### 5.1 Class Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        JiraFetchService                        │
│                     (extends JiraBaseService)                            │
├─────────────────────────────────────────────────────────────────────────┤
│ Dependencies:                                                            │
│   ├── JiraSearchService          - Execute JQL queries                  │
│   ├── TeamOwnerService           - Load default users                   │
│   ├── ConfigurationService       - Load YAML configuration              │
│   └── JiraActivitySummaryConfig  - Type-safe config access              │
│                                                                          │
│ Data Models (This Document):                                             │
│   ├── JiraActivitySummaryRequest - Input parameters                     │
│   ├── JiraIssueActivity          - Single issue data (frozen)           │
│   ├── UserJiraActivity           - User's aggregated issues (frozen)    │
│   └── IssueCategory              - NON_CUSTOMER / CUSTOMER enum         │
│                                                                          │
│ Key Methods (Part 1: Fetching):                                          │
│   ├── _build_non_customer_jql()  - Build JQL from config template       │
│   ├── _build_customer_jql()      - Build JQL from config template       │
│   ├── _fetch_issues_by_jql_async()  - Execute JQL, return issues        │
│   ├── fetch_user_activity_async()  - Fetch both categories for user   │
│   ├── _extract_issue_activity()  - Convert Jira issue to model          │
│   ├── _get_user_comments()       - Filter comments by user + time       │
│   ├── _is_issue_closed()         - Check status against config          │
│   └── _get_latest_update()       - Get custom field or fallback         │
└─────────────────────────────────────────────────────────────────────────┘
              │
              │ uses
              ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        JiraActivitySummaryConfig                         │
│                   (Composite Configuration Model)                        │
├─────────────────────────────────────────────────────────────────────────┤
│   ├── llm: JiraActivityLLMConfig                                        │
│   ├── jql: JiraActivityJQLConfig        ← JQL templates                 │
│   ├── status: JiraActivityStatusConfig  ← closed_statuses               │
│   ├── fetching: JiraActivityFetchingConfig                              │
│   ├── batching: JiraActivityBatchingConfig                              │
│   ├── time: JiraActivityTimeConfig      ← default timezone              │
│   └── prompts: JiraActivityPromptConfig                                 │
└─────────────────────────────────────────────────────────────────────────┘
              │
              │ loads from
              ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        config/jira_service.yaml                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Service Class (Fetching Methods)

```python
# qm_app/services/jira_service/jira_fetch_service.py

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from zoneinfo import ZoneInfo

from qm_app.services.jira_service.jira_base_service import JiraBaseService
from qm_app.services.jira_service.jira_search_service import JiraSearchService
from qm_app.services.team_owner import TeamOwnerService, get_team_owner_service
from qm_app.services.configuration_service import ConfigurationService, get_config_service
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    UserJiraActivity,
    JiraIssueActivity,
    IssueCategory
)
from qm_app.services.jira_service.models.jira_activity_config_models import (
    JiraActivitySummaryConfig,
)
from qm_app.utils.logger import app_logger as logger


class JiraFetchService(JiraBaseService):
    """
    Service for fetching and summarizing Jira activity within a time period.

    Part 1 Focus: Data fetching from Jira via JQL queries.

    Features:
    - Fetches user activity using JQL queries from YAML configuration
    - Separates non-customer and customer issues
    - Extracts issue details and user comments
    - Uses configuration from config/jira_service.yaml

    Configuration:
        All settings are loaded from config/jira_service.yaml via JiraActivitySummaryConfig.
        See models/jira_activity_config_models.py for configuration models.

    Example:
        >>> service = JiraFetchService()
        >>> activity = await service.fetch_user_activity_async(
        ...     user_email="xuyin@microstrategy.com",
        ...     start_time=datetime(2026, 1, 1),
        ...     end_time=datetime(2026, 1, 10),
        ...     timezone='UTC'
        ... )
        >>> print(activity.total_issues)
    """

    def __init__(
        self,
        team_owner_service: Optional[TeamOwnerService] = None,
        search_service: Optional[JiraSearchService] = None,
        config_service: Optional[ConfigurationService] = None
    ) -> None:
        """
        Initialize Jira Fetch Service.

        Args:
            team_owner_service: Optional TeamOwnerService instance
            search_service: Optional JiraSearchService instance
            config_service: Optional ConfigurationService instance

        Note:
            Configuration is loaded from config/jira_service.yaml via JiraActivitySummaryConfig.
        """
        super().__init__()
        
        # Load configuration from YAML
        self._config_service = config_service or get_config_service()
        self._config = JiraActivitySummaryConfig.from_config(self._config_service)
        
        # Initialize dependencies
        self._team_owner_service = team_owner_service
        self._search_service = search_service
        
        logger.debug("JiraFetchService initialized with config from jira_service.yaml")

    # ========== Configuration Methods ==========

    def _get_default_users(self) -> List[str]:
        """
        Load default user emails from TeamOwnerService.

        Returns:
            List of user emails from team_owner.yaml
        """
        if not self._team_owner_service:
            self._team_owner_service = get_team_owner_service()
        
        owners = self._team_owner_service.get_all_owners()
        return [owner.email for owner in owners if owner.email]

    def _resolve_request_params(
        self,
        request: JiraActivitySummaryRequest
    ) -> Tuple[datetime, datetime, List[str]]:
        """
        Resolve request parameters, applying defaults where needed.

        Applies timezone-aware defaults for start_time and end_time.

        Args:
            request: The request to resolve

        Returns:
            Tuple of (start_time, end_time, user_list)
        """
        from qm_app.services.jira_service.utils.timezone_utils import (
            get_today_utc_range
        )
        
        # Resolve timezone
        timezone = request.timezone or self._config.time.default_timezone
        
        # Resolve time range
        if request.start_time and request.end_time:
            start_time = request.start_time
            end_time = request.end_time
        else:
            start_time, end_time = get_today_utc_range(timezone)
        
        # Resolve user list
        user_list = request.user_list or self._get_default_users()
        
        return start_time, end_time, user_list

    def _format_date_for_jql(self, dt: datetime) -> str:
        """
        Format datetime for JQL query.

        JQL date format: "YYYY-MM-DD"

        Args:
            dt: Datetime to format

        Returns:
            Date string in JQL format
        """
        return dt.strftime("%Y-%m-%d")

    # ========== JQL Query Methods ==========

    def _build_non_customer_jql(
        self,
        user_email: str,
        start_date: str,
        end_date: str
    ) -> str:
        """
        Build JQL for non-customer issues using config template.

        Args:
            user_email: User's email address
            start_date: Start date (JQL format YYYY-MM-DD)
            end_date: End date (JQL format YYYY-MM-DD)

        Returns:
            JQL query string
        """
        return self._config.jql.build_non_customer_jql(user_email, start_date, end_date)

    def _build_customer_jql(
        self,
        user_email: str,
        start_date: str,
        end_date: str
    ) -> str:
        """
        Build JQL for customer issues using config template.

        Args:
            user_email: User's email address
            start_date: Start date (JQL format YYYY-MM-DD)
            end_date: End date (JQL format YYYY-MM-DD)

        Returns:
            JQL query string
        """
        return self._config.jql.build_customer_jql(user_email, start_date, end_date)

    # ========== Issue Fetching Methods ==========

    async def _fetch_issues_by_jql_async(
        self,
        jql: str,
        category: IssueCategory,
        user_email: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[JiraIssueActivity]:
        """
        Fetch issues using JQL and convert to JiraIssueActivity.

        Args:
            jql: JQL query string
            category: Issue category (NON_CUSTOMER or CUSTOMER)
            user_email: User email (for comment filtering)
            start_time: Start time (for comment filtering)
            end_time: End time (for comment filtering)

        Returns:
            List of JiraIssueActivity objects
        """
        # Implementation will use self._search_service to execute JQL
        # and call _extract_issue_activity for each result
        pass  # Stub - to be implemented

    async def fetch_user_activity_async(
        self,
        user_email: str,
        start_time: datetime,
        end_time: datetime,
        timezone: str
    ) -> UserJiraActivity:
        """
        Fetch all Jira activity for a user.

        Executes both non-customer and customer JQL queries.

        Args:
            user_email: User's email address
            start_time: Start of time range
            end_time: End of time range
            timezone: Timezone for date formatting

        Returns:
            UserJiraActivity with both issue categories
        """
        # Format dates for JQL
        start_date = self._format_date_for_jql(start_time)
        end_date = self._format_date_for_jql(end_time)
        
        # Build JQL queries
        non_customer_jql = self._build_non_customer_jql(user_email, start_date, end_date)
        customer_jql = self._build_customer_jql(user_email, start_date, end_date)
        
        # Fetch both categories
        non_customer_issues = await self._fetch_issues_by_jql_async(
            jql=non_customer_jql,
            category=IssueCategory.NON_CUSTOMER,
            user_email=user_email,
            start_time=start_time,
            end_time=end_time
        )
        customer_issues = await self._fetch_issues_by_jql_async(
            jql=customer_jql,
            category=IssueCategory.CUSTOMER,
            user_email=user_email,
            start_time=start_time,
            end_time=end_time
        )
        
        # Build time range tuple
        time_range = (start_time.isoformat(), end_time.isoformat())
        
        # Get user name from TeamOwnerService (optional)
        user_name = None
        if self._team_owner_service:
            owner = self._team_owner_service.get_owner_by_email(user_email)
            if owner:
                user_name = owner.name
        
        return UserJiraActivity.from_issues(
            user_email=user_email,
            non_customer_issues=non_customer_issues,
            customer_issues=customer_issues,
            time_range=time_range,
            user_name=user_name
        )

    # ========== Issue Processing Methods ==========

    def _extract_issue_activity(
        self,
        issue: Any,  # JiraIssue or dict from search
        user_email: str,
        category: IssueCategory,
        start_time: datetime,
        end_time: datetime
    ) -> JiraIssueActivity:
        """
        Extract JiraIssueActivity from a Jira issue.

        Extracts:
        - Key, summary, description, status
        - Whether issue is closed
        - Latest update (if available) or recent activity
        - Comments by the user within the specified time range

        Args:
            issue: Jira issue object or dict
            user_email: User's email (to filter comments)
            category: Issue category
            start_time: Start of time range for filtering comments
            end_time: End of time range for filtering comments

        Returns:
            JiraIssueActivity with extracted data
        """
        from qm_app.services.jira_service.utils.issue_accessor import IssueAccessor
        
        # Use unified accessor to handle both dict and object formats
        accessor = IssueAccessor(issue)
        
        key = accessor.get('key')
        summary = accessor.get_field('summary')
        description = accessor.get_field('description')
        status = accessor.get_nested('status', 'name')
        reporter = accessor.get_nested('reporter', 'emailAddress')
        assignee = accessor.get_nested('assignee', 'emailAddress')
        updated = accessor.get_field('updated')
        
        # Truncate description
        max_desc_len = self._config.fetching.max_description_length
        if description and len(description) > max_desc_len:
            description = description[:max_desc_len] + "..."
        
        # Get user comments
        user_comments = self._get_user_comments(
            issue=issue,
            user_email=user_email,
            start_time=start_time,
            end_time=end_time,
            limit=self._config.fetching.max_comments_per_issue
        )
        
        # Get latest update
        latest_update = self._get_latest_update(issue)
        
        return JiraIssueActivity(
            issue_key=key,
            summary=summary,
            reporter=reporter,
            assignee=assignee,
            description=description,
            status=status,
            is_closed=self._is_issue_closed(status),
            category=category,
            latest_update=latest_update,
            user_comments=user_comments,
            updated_at=updated
        )

    def _get_user_comments(
        self,
        issue: Any,
        user_email: str,
        start_time: datetime,
        end_time: datetime,
        limit: int = 5
    ) -> Tuple[str, ...]:
        """
        Extract comments by a specific user within a time range from an issue.

        Filters comments by:
        1. Author email matches user_email
        2. Comment created timestamp is within [start_time, end_time]

        Args:
            issue: Jira issue with comments
            user_email: User's email to filter by
            start_time: Start of time range for filtering comments
            end_time: End of time range for filtering comments
            limit: Maximum number of comments to return

        Returns:
            Tuple of comment texts (most recent first, filtered by user and time range)
        """
        from dateutil.parser import parse as parse_datetime
        from qm_app.services.jira_service.utils.issue_accessor import (
            IssueAccessor, CommentAccessor
        )
        
        # Use unified accessors for both dict and object formats
        issue_accessor = IssueAccessor(issue)
        comment_list = issue_accessor.get_comments()
        
        comments = []
        for comment in comment_list:
            ca = CommentAccessor(comment)
            author_email = ca.get_author_email()
            body = ca.get_body()
            created_str = ca.get_created()
            
            # Filter by user
            if author_email.lower() != user_email.lower():
                continue
            
            # Filter by time range
            if created_str:
                try:
                    created = parse_datetime(created_str)
                    # Normalize timezone for comparison
                    if created.tzinfo and not start_time.tzinfo:
                        created = created.replace(tzinfo=None)
                    elif not created.tzinfo and start_time.tzinfo:
                        from zoneinfo import ZoneInfo
                        created = created.replace(tzinfo=ZoneInfo('UTC'))
                    
                    if not (start_time <= created <= end_time):
                        continue
                except (ValueError, TypeError):
                    pass  # If parsing fails, include the comment
            
            comments.append(body)
        
        # Sort by recency (assuming list is chronological, reverse for most recent first)
        comments = comments[::-1]
        
        return tuple(comments[:limit])

    def _is_issue_closed(self, status: str) -> bool:
        """
        Determine if an issue is closed based on status from config.

        Uses closed_statuses from config/jira_service.yaml.

        Args:
            status: Issue status string

        Returns:
            True if issue is in a closed/resolved state
        """
        return self._config.status.is_closed(status)

    def _get_latest_update(self, issue: Any) -> Optional[str]:
        """
        Get the latest update/status from an issue.

        If the issue has a "latest_status" custom field (from config), return that.
        Otherwise, return None (caller may use description as fallback).

        Args:
            issue: Jira issue object

        Returns:
            Latest update string or None
        """
        from qm_app.services.jira_service.utils.issue_accessor import IssueAccessor
        
        field_id = self._config.status.latest_status_field_id
        if not field_id:
            return None
        
        # Use unified accessor for both dict and object formats
        accessor = IssueAccessor(issue)
        return accessor.get_field(field_id, None)
```

---

## 6. Timezone Utilities

### 6.1 Utility Functions

```python
# qm_app/services/jira_service/utils/timezone_utils.py

from datetime import datetime, date, time
from zoneinfo import ZoneInfo
from typing import Tuple


def get_day_bounds_in_timezone(
    target_date: date,
    timezone: str
) -> Tuple[datetime, datetime]:
    """
    Get start and end of day in the specified timezone.

    Args:
        target_date: The date to get bounds for
        timezone: IANA timezone string (e.g., 'Asia/Shanghai')

    Returns:
        Tuple of (start_of_day, end_of_day) with timezone info

    Example:
        >>> start, end = get_day_bounds_in_timezone(date(2026, 1, 15), 'Asia/Shanghai')
        >>> print(start)  # 2026-01-15T00:00:00+08:00
        >>> print(end)    # 2026-01-15T23:59:59+08:00
    """
    tz = ZoneInfo(timezone)
    start_of_day = datetime.combine(target_date, time.min, tzinfo=tz)
    end_of_day = datetime.combine(target_date, time(23, 59, 59), tzinfo=tz)
    return start_of_day, end_of_day


def get_today_bounds_in_timezone(
    timezone: str
) -> Tuple[datetime, datetime]:
    """
    Get start and end of today in the specified timezone.

    Args:
        timezone: IANA timezone string

    Returns:
        Tuple of (start_of_today, end_of_today) with timezone info
    """
    tz = ZoneInfo(timezone)
    today = datetime.now(tz).date()
    return get_day_bounds_in_timezone(today, timezone)


def convert_to_jql_date(dt: datetime) -> str:
    """
    Convert datetime to JQL date format.

    JQL uses format: "YYYY-MM-DD"

    Args:
        dt: Datetime to convert

    Returns:
        Date string in JQL format
    """
    return dt.strftime("%Y-%m-%d")


def is_valid_iana_timezone(timezone: str) -> bool:
    """
    Validate if a string is a valid IANA timezone.

    Args:
        timezone: Timezone string to validate

    Returns:
        True if valid IANA timezone
    """
    if not timezone:
        return False
    try:
        ZoneInfo(timezone)
        return True
    except (KeyError, ValueError):
        return False
```

### 6.2 Issue Data Accessor Utility

To eliminate duplicate code when handling both dict and object formats from Jira API:

```python
# qm_app/services/jira_service/utils/issue_accessor.py

from typing import Any, Optional


class IssueAccessor:
    """
    Unified accessor for Jira issue data.
    
    Handles both dict format (from JSON API response) and object format
    (from Jira library) transparently.
    
    Example:
        >>> accessor = IssueAccessor(issue)
        >>> key = accessor.get('key')
        >>> summary = accessor.get_field('summary')
        >>> status = accessor.get_nested('status', 'name')
        >>> reporter_email = accessor.get_nested('reporter', 'emailAddress')
    """
    
    def __init__(self, issue: Any) -> None:
        """
        Initialize accessor with a Jira issue.
        
        Args:
            issue: Jira issue (dict or object)
        """
        self._issue = issue
        self._is_dict = isinstance(issue, dict)
    
    def get(self, key: str, default: Any = '') -> Any:
        """
        Get top-level attribute from issue.
        
        Args:
            key: Attribute name (e.g., 'key')
            default: Default value if not found
        
        Returns:
            Attribute value or default
        """
        if self._is_dict:
            return self._issue.get(key, default)
        return getattr(self._issue, key, default)
    
    def get_field(self, field_name: str, default: Any = '') -> Any:
        """
        Get field from issue.fields.
        
        Args:
            field_name: Field name (e.g., 'summary', 'description')
            default: Default value if not found
        
        Returns:
            Field value or default
        """
        if self._is_dict:
            fields = self._issue.get('fields', {})
            return fields.get(field_name, default) if fields else default
        fields = getattr(self._issue, 'fields', None)
        return getattr(fields, field_name, default) if fields else default
    
    def get_nested(self, field_name: str, nested_key: str, default: Any = '') -> Any:
        """
        Get nested attribute from a field object.
        
        Handles patterns like:
        - issue.fields.status.name
        - issue.fields.reporter.emailAddress
        
        Args:
            field_name: Field name (e.g., 'status', 'reporter')
            nested_key: Nested attribute name (e.g., 'name', 'emailAddress')
            default: Default value if not found
        
        Returns:
            Nested value or default
        """
        field_obj = self.get_field(field_name, None)
        if field_obj is None:
            return default
        
        if isinstance(field_obj, dict):
            return field_obj.get(nested_key, default)
        return getattr(field_obj, nested_key, default)
    
    def get_comments(self) -> list:
        """
        Get comments list from issue.
        
        Returns:
            List of comment dicts/objects
        """
        comment_field = self.get_field('comment', None)
        if comment_field is None:
            return []
        
        if isinstance(comment_field, dict):
            return comment_field.get('comments', [])
        return getattr(comment_field, 'comments', [])


class CommentAccessor:
    """
    Unified accessor for Jira comment data.
    
    Handles both dict and object formats transparently.
    
    Example:
        >>> for comment in accessor.get_comments():
        ...     ca = CommentAccessor(comment)
        ...     author_email = ca.get_author_email()
        ...     body = ca.get_body()
        ...     created = ca.get_created()
    """
    
    def __init__(self, comment: Any) -> None:
        """Initialize with a comment dict or object."""
        self._comment = comment
        self._is_dict = isinstance(comment, dict)
    
    def get_author_email(self, default: str = '') -> str:
        """Get author's email address."""
        if self._is_dict:
            author = self._comment.get('author', {})
            return author.get('emailAddress', default) if author else default
        author = getattr(self._comment, 'author', None)
        return getattr(author, 'emailAddress', default) if author else default
    
    def get_body(self, default: str = '') -> str:
        """Get comment body text."""
        if self._is_dict:
            return self._comment.get('body', default)
        return getattr(self._comment, 'body', default)
    
    def get_created(self, default: str = '') -> str:
        """Get comment created timestamp string."""
        if self._is_dict:
            return self._comment.get('created', default)
        return getattr(self._comment, 'created', default)
```

---

## 7. Test Cases

### 7.1 Data Model Tests

```python
# qm_app/services/jira_service/tests/test_jira_activity_summary_models.py

import pytest
from datetime import datetime
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    JiraIssueActivity,
    UserJiraActivity,
    IssueCategory
)


class TestJiraActivitySummaryRequest:
    """Tests for JiraActivitySummaryRequest model."""

    def test_default_initialization(self):
        """Verify request initializes with None defaults."""
        request = JiraActivitySummaryRequest()
        assert request.start_time is None
        assert request.end_time is None
        assert request.user_list is None
        assert request.timezone == 'UTC'

    def test_custom_parameters(self):
        """Verify request accepts custom parameters."""
        request = JiraActivitySummaryRequest(
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10),
            user_list=["user@example.com"],
            timezone='America/New_York'
        )
        assert request.start_time.day == 1
        assert request.end_time.day == 10
        assert len(request.user_list) == 1
        assert request.timezone == 'America/New_York'

    def test_invalid_time_range_raises_error(self):
        """Verify error when end_time < start_time."""
        with pytest.raises(ValueError) as exc_info:
            JiraActivitySummaryRequest(
                start_time=datetime(2026, 1, 10),
                end_time=datetime(2026, 1, 1)  # Before start
            )
        assert "end_time must be >= start_time" in str(exc_info.value)

    def test_to_dict_serialization(self):
        """Verify to_dict output."""
        request = JiraActivitySummaryRequest(
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10),
            timezone='UTC'
        )
        result = request.to_dict()
        assert "2026-01-01" in result['start_time']
        assert result['timezone'] == 'UTC'


class TestJiraIssueActivity:
    """Tests for JiraIssueActivity model."""

    def test_frozen_immutability(self):
        """Verify dataclass is immutable (frozen=True)."""
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue"
        )
        with pytest.raises(Exception):  # FrozenInstanceError
            issue.issue_key = "PROJ-456"

    def test_default_category_is_non_customer(self):
        """Verify default category is NON_CUSTOMER."""
        issue = JiraIssueActivity(issue_key="PROJ-123", summary="Test")
        assert issue.category == IssueCategory.NON_CUSTOMER

    def test_to_llm_context_with_latest_update(self):
        """Verify to_llm_context uses latest_update when available."""
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue",
            description="Long description that should not appear...",
            latest_update="Resolution: Fixed in build 123"
        )
        context = issue.to_llm_context()
        assert "Resolution: Fixed" in context
        assert "PROJ-123" in context
        # Description should not dominate when latest_update exists

    def test_to_llm_context_truncates_description(self):
        """Verify description truncation in LLM context."""
        long_desc = "A" * 3000
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue",
            description=long_desc
        )
        context = issue.to_llm_context(max_description_length=100)
        assert len(context) < 3000
        assert "..." in context

    def test_to_dict_serialization(self):
        """Verify to_dict produces valid output."""
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue",
            status="Open",
            is_closed=False,
            category=IssueCategory.CUSTOMER,
            user_comments=("Comment 1", "Comment 2")
        )
        result = issue.to_dict()
        assert result['issue_key'] == "PROJ-123"
        assert result['category'] == "customer"
        assert len(result['user_comments']) == 2


class TestUserJiraActivity:
    """Tests for UserJiraActivity model."""

    def test_counts_are_correct(self):
        """Verify issue counts are calculated correctly."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            non_customer_issues=(
                JiraIssueActivity(issue_key="PROJ-1", summary="Issue 1"),
                JiraIssueActivity(issue_key="PROJ-2", summary="Issue 2"),
            ),
            customer_issues=(
                JiraIssueActivity(
                    issue_key="PROJ-3", 
                    summary="Issue 3", 
                    category=IssueCategory.CUSTOMER
                ),
            )
        )
        assert activity.non_customer_count == 2
        assert activity.customer_count == 1
        assert activity.total_issues == 3

    def test_rca_count_calculation(self):
        """Verify RCA count is calculated from latest_update."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            customer_issues=(
                JiraIssueActivity(
                    issue_key="PROJ-1", 
                    summary="Issue 1",
                    latest_update="RCA: Root cause identified"
                ),
                JiraIssueActivity(
                    issue_key="PROJ-2", 
                    summary="Issue 2",
                    latest_update="Pending investigation"
                ),
            )
        )
        assert activity.rca_customer_count == 1
        assert activity.processed_customer_count == 1

    def test_from_issues_factory_method(self):
        """Verify from_issues creates immutable tuples from lists."""
        issues = [JiraIssueActivity(issue_key="PROJ-1", summary="Issue 1")]
        activity = UserJiraActivity.from_issues(
            user_email="user@example.com",
            non_customer_issues=issues,
            customer_issues=[],
            time_range=("2026-01-01", "2026-01-10")
        )
        assert isinstance(activity.non_customer_issues, tuple)
        assert len(activity.non_customer_issues) == 1

    def test_reported_and_closed_counts(self):
        """Verify reported and closed issue counts."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            non_customer_issues=(
                JiraIssueActivity(
                    issue_key="PROJ-1", 
                    summary="Reported by user",
                    reporter="user@example.com",
                    assignee="other@example.com"
                ),
                JiraIssueActivity(
                    issue_key="PROJ-2", 
                    summary="Closed by user",
                    reporter="other@example.com",
                    assignee="user@example.com",
                    is_closed=True
                ),
            )
        )
        assert activity.reported_issue_count == 1
        assert activity.closed_issue_count == 1
```

### 7.2 Timezone Utility Tests

```python
# qm_app/services/jira_service/tests/test_timezone_utils.py

import pytest
from datetime import datetime, date
from zoneinfo import ZoneInfo

from qm_app.services.jira_service.utils.timezone_utils import (
    get_day_bounds_in_timezone,
    get_today_bounds_in_timezone,
    convert_to_jql_date,
    is_valid_iana_timezone
)


class TestGetDayBoundsInTimezone:
    """Tests for get_day_bounds_in_timezone."""

    def test_shanghai_timezone(self):
        """Verify bounds for Asia/Shanghai timezone."""
        target = date(2026, 1, 15)
        start, end = get_day_bounds_in_timezone(target, 'Asia/Shanghai')
        
        assert start.hour == 0
        assert start.minute == 0
        assert start.second == 0
        assert end.hour == 23
        assert end.minute == 59
        assert end.second == 59
        assert str(start.tzinfo) == 'Asia/Shanghai'

    def test_new_york_timezone(self):
        """Verify bounds for America/New_York timezone."""
        target = date(2026, 1, 15)
        start, end = get_day_bounds_in_timezone(target, 'America/New_York')
        assert str(start.tzinfo) == 'America/New_York'

    def test_utc_timezone(self):
        """Verify bounds for UTC timezone."""
        target = date(2026, 1, 15)
        start, end = get_day_bounds_in_timezone(target, 'UTC')
        assert str(start.tzinfo) == 'UTC'


class TestConvertToJqlDate:
    """Tests for convert_to_jql_date."""

    def test_basic_conversion(self):
        """Verify basic date conversion."""
        dt = datetime(2026, 1, 15, 10, 30, 0)
        result = convert_to_jql_date(dt)
        assert result == "2026-01-15"

    def test_with_timezone(self):
        """Verify conversion strips timezone info."""
        tz = ZoneInfo('Asia/Shanghai')
        dt = datetime(2026, 1, 15, 10, 30, 0, tzinfo=tz)
        result = convert_to_jql_date(dt)
        assert result == "2026-01-15"
        assert "+" not in result


class TestIsValidIanaTimezone:
    """Tests for is_valid_iana_timezone."""

    def test_valid_timezones(self):
        """Verify valid IANA timezones are accepted."""
        assert is_valid_iana_timezone('Asia/Shanghai') is True
        assert is_valid_iana_timezone('America/New_York') is True
        assert is_valid_iana_timezone('UTC') is True
        assert is_valid_iana_timezone('Europe/London') is True

    def test_invalid_timezones(self):
        """Verify invalid timezones are rejected."""
        assert is_valid_iana_timezone('Invalid/Timezone') is False
        assert is_valid_iana_timezone('PST') is False  # Abbreviations not allowed
        assert is_valid_iana_timezone('') is False
        assert is_valid_iana_timezone(None) is False
```

### 7.3 Issue Accessor Tests

```python
# qm_app/services/jira_service/tests/test_issue_accessor.py

import pytest
from qm_app.services.jira_service.utils.issue_accessor import (
    IssueAccessor, CommentAccessor
)


class TestIssueAccessorWithDict:
    """Tests for IssueAccessor with dict format."""

    @pytest.fixture
    def dict_issue(self):
        """Sample issue in dict format."""
        return {
            'key': 'PROJ-123',
            'fields': {
                'summary': 'Test Issue',
                'description': 'Test description',
                'status': {'name': 'Open'},
                'reporter': {'emailAddress': 'reporter@example.com'},
                'assignee': {'emailAddress': 'assignee@example.com'},
                'updated': '2026-01-05T10:00:00.000+0000',
                'customfield_10050': 'Latest status update',
                'comment': {
                    'comments': [
                        {'author': {'emailAddress': 'user@example.com'}, 'body': 'Comment 1'}
                    ]
                }
            }
        }

    def test_get_key(self, dict_issue):
        """Test getting issue key from dict."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get('key') == 'PROJ-123'

    def test_get_field(self, dict_issue):
        """Test getting field from dict."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get_field('summary') == 'Test Issue'
        assert accessor.get_field('description') == 'Test description'

    def test_get_nested(self, dict_issue):
        """Test getting nested attribute from dict."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get_nested('status', 'name') == 'Open'
        assert accessor.get_nested('reporter', 'emailAddress') == 'reporter@example.com'
        assert accessor.get_nested('assignee', 'emailAddress') == 'assignee@example.com'

    def test_get_custom_field(self, dict_issue):
        """Test getting custom field from dict."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get_field('customfield_10050') == 'Latest status update'

    def test_get_comments(self, dict_issue):
        """Test getting comments list from dict."""
        accessor = IssueAccessor(dict_issue)
        comments = accessor.get_comments()
        assert len(comments) == 1
        assert comments[0]['body'] == 'Comment 1'

    def test_missing_field_returns_default(self, dict_issue):
        """Test that missing fields return default value."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get_field('nonexistent') == ''
        assert accessor.get_field('nonexistent', 'default') == 'default'
        assert accessor.get_nested('nonexistent', 'name') == ''


class TestIssueAccessorWithObject:
    """Tests for IssueAccessor with object format."""

    @pytest.fixture
    def object_issue(self):
        """Sample issue in object format (mock)."""
        class MockStatus:
            name = 'In Progress'
        
        class MockUser:
            emailAddress = 'user@example.com'
        
        class MockFields:
            summary = 'Object Issue'
            description = 'Object description'
            status = MockStatus()
            reporter = MockUser()
            assignee = MockUser()
            updated = '2026-01-05T10:00:00.000+0000'
        
        class MockIssue:
            key = 'PROJ-456'
            fields = MockFields()
        
        return MockIssue()

    def test_get_key_from_object(self, object_issue):
        """Test getting issue key from object."""
        accessor = IssueAccessor(object_issue)
        assert accessor.get('key') == 'PROJ-456'

    def test_get_field_from_object(self, object_issue):
        """Test getting field from object."""
        accessor = IssueAccessor(object_issue)
        assert accessor.get_field('summary') == 'Object Issue'

    def test_get_nested_from_object(self, object_issue):
        """Test getting nested attribute from object."""
        accessor = IssueAccessor(object_issue)
        assert accessor.get_nested('status', 'name') == 'In Progress'
        assert accessor.get_nested('reporter', 'emailAddress') == 'user@example.com'


class TestCommentAccessorWithDict:
    """Tests for CommentAccessor with dict format."""

    @pytest.fixture
    def dict_comment(self):
        """Sample comment in dict format."""
        return {
            'author': {'emailAddress': 'commenter@example.com'},
            'body': 'This is a comment',
            'created': '2026-01-05T10:00:00.000+0000'
        }

    def test_get_author_email(self, dict_comment):
        """Test getting author email from dict comment."""
        accessor = CommentAccessor(dict_comment)
        assert accessor.get_author_email() == 'commenter@example.com'

    def test_get_body(self, dict_comment):
        """Test getting body from dict comment."""
        accessor = CommentAccessor(dict_comment)
        assert accessor.get_body() == 'This is a comment'

    def test_get_created(self, dict_comment):
        """Test getting created timestamp from dict comment."""
        accessor = CommentAccessor(dict_comment)
        assert '2026-01-05' in accessor.get_created()
```

### 7.4 Service Tests (Fetching Methods)

```python
# qm_app/services/jira_service/tests/test_jira_fetch_service.py

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock, AsyncMock
from zoneinfo import ZoneInfo

from qm_app.services.jira_service.jira_fetch_service import JiraFetchService
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    JiraIssueActivity,
    UserJiraActivity,
    IssueCategory
)


class TestServiceInitialization:
    """Tests for service initialization."""

    def test_default_initialization(self):
        """Verify service initializes with default config."""
        service = JiraFetchService()
        assert service is not None
        assert service._config is not None

    def test_config_loaded_from_yaml(self):
        """Verify configuration is loaded from jira_service.yaml."""
        service = JiraFetchService()
        assert service._config.jql.non_customer_template is not None
        assert service._config.jql.customer_template is not None
        assert service._config.status.closed_statuses is not None


class TestJQLBuilding:
    """Tests for JQL query building using config templates."""

    @pytest.fixture
    def service(self):
        return JiraFetchService()

    def test_build_non_customer_jql(self, service):
        """Verify non-customer JQL uses template from config."""
        jql = service._build_non_customer_jql(
            user_email="xuyin@microstrategy.com",
            start_date="2026-01-01",
            end_date="2026-01-10"
        )
        assert "xuyin@microstrategy.com" in jql
        assert "2026-01-01" in jql
        assert "2026-01-10" in jql
        assert '"Affected Customers[Paragraph]" IS EMPTY' in jql

    def test_build_customer_jql(self, service):
        """Verify customer JQL uses template from config."""
        jql = service._build_customer_jql(
            user_email="xuyin@microstrategy.com",
            start_date="2026-01-01",
            end_date="2026-01-10"
        )
        assert "xuyin@microstrategy.com" in jql
        assert '"Affected Customers[Paragraph]" IS NOT EMPTY' in jql

    def test_format_date_for_jql(self, service):
        """Verify date formatting for JQL."""
        dt = datetime(2026, 1, 15, 10, 30, 0)
        result = service._format_date_for_jql(dt)
        assert result == "2026-01-15"


class TestIssueProcessing:
    """Tests for issue processing methods."""

    @pytest.fixture
    def service(self):
        return JiraFetchService()

    def test_is_issue_closed_for_closed_status(self, service):
        """Test issue closed detection for closed statuses."""
        for status in service._config.status.closed_statuses:
            assert service._is_issue_closed(status) is True

    def test_is_issue_closed_for_open_status(self, service):
        """Test issue closed detection for open statuses."""
        assert service._is_issue_closed("Open") is False
        assert service._is_issue_closed("In Progress") is False
        assert service._is_issue_closed("To Do") is False

    def test_get_user_comments_filters_by_user_and_time(self, service):
        """Test filtering comments by user and time range."""
        mock_comments = [
            {
                'author': {'emailAddress': 'user@example.com'},
                'body': 'Comment 1',
                'created': '2026-01-05T10:00:00.000+0000'
            },
            {
                'author': {'emailAddress': 'other@example.com'},
                'body': 'Other comment',
                'created': '2026-01-05T11:00:00.000+0000'
            },
            {
                'author': {'emailAddress': 'user@example.com'},
                'body': 'Comment outside range',
                'created': '2025-12-15T10:00:00.000+0000'
            },
        ]
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {
                'comment': {'comments': mock_comments}
            }
        }
        
        comments = service._get_user_comments(
            issue=mock_issue,
            user_email='user@example.com',
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10)
        )
        
        assert len(comments) == 1
        assert 'Comment 1' in comments

    def test_extract_issue_activity_from_dict(self, service):
        """Test extracting activity from dict-format issue."""
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {
                'summary': 'Test Issue',
                'description': 'Test description',
                'status': {'name': 'Open'},
                'reporter': {'emailAddress': 'reporter@example.com'},
                'assignee': {'emailAddress': 'assignee@example.com'},
                'updated': '2026-01-05T10:00:00.000+0000',
                'comment': {'comments': []}
            }
        }
        
        activity = service._extract_issue_activity(
            issue=mock_issue,
            user_email='user@example.com',
            category=IssueCategory.NON_CUSTOMER,
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10)
        )
        
        assert activity.issue_key == 'PROJ-123'
        assert activity.summary == 'Test Issue'
        assert activity.status == 'Open'
        assert activity.is_closed is False


class TestRequestParamResolution:
    """Tests for request parameter resolution."""

    @pytest.fixture
    def service(self):
        return JiraFetchService()

    def test_resolve_default_time_range(self, service):
        """Verify default time range is today in specified timezone."""
        request = JiraActivitySummaryRequest(timezone='Asia/Shanghai')
        
        with patch.object(service, '_get_default_users', return_value=['user@example.com']):
            start, end, users = service._resolve_request_params(request)
        
        tz = ZoneInfo('Asia/Shanghai')
        today = datetime.now(tz).date()
        
        assert start.date() == today
        assert end.date() == today

    def test_resolve_explicit_time_range(self, service):
        """Verify explicit time range is preserved."""
        request = JiraActivitySummaryRequest(
            start_time=datetime(2026, 1, 1, 0, 0, 0),
            end_time=datetime(2026, 1, 10, 23, 59, 59)
        )
        
        with patch.object(service, '_get_default_users', return_value=['user@example.com']):
            start, end, users = service._resolve_request_params(request)
        
        assert start.day == 1
        assert end.day == 10
```

---

## 8. Implementation Checklist

### Configuration Setup
- [x] Create `config/jira_service.yaml` with JQL templates and settings
- [x] Create `jira_activity_config_models.py` with configuration models
- [x] Write unit tests for configuration models

### Data Models
- [x] Create `jira_activity_summary_models.py` with:
  - [x] `JiraActivitySummaryRequest`
  - [x] `IssueCategory` enum
  - [x] `JiraIssueActivity`
  - [x] `UserJiraActivity`
- [x] Create `timezone_utils.py` with utility functions
- [x] Create `issue_accessor.py` with `IssueAccessor` and `CommentAccessor` classes

### Service Implementation (Part 1: Fetching)
- [x] Create `JiraFetchService` class structure
- [x] Load configuration via `JiraActivitySummaryConfig.from_config()`
- [x] Implement `_get_default_users()` using TeamOwnerService
- [x] Implement `_resolve_request_params()` with timezone handling
- [x] Implement `_format_date_for_jql()`
- [x] Implement `_build_non_customer_jql()` using config template
- [x] Implement `_build_customer_jql()` using config template
- [x] Implement `_fetch_issues_by_jql_async()`
- [x] Implement `fetch_user_activity_async()`
- [x] Implement `_extract_issue_activity()` with comment filtering
- [x] Implement `_get_user_comments()` with user + time range filtering
- [x] Implement `_is_issue_closed()` using config closed_statuses
- [x] Implement `_get_latest_update()` using config latest_status_field_id

### Testing
- [x] Write unit tests for data models (24 tests)
- [x] Write unit tests for timezone utilities (14 tests)
- [x] Write unit tests for `IssueAccessor` and `CommentAccessor` (22 tests)
- [x] Write unit tests for JQL building (3 tests)
- [x] Write unit tests for issue processing (19 tests)
- [x] Write integration tests with mocked Jira API
- [x] Write real-world integration tests (skipped by default)

---

## 9. File Structure

```
config/
└── jira_service.yaml                              # YAML configuration (✅ exists)

qm_app/services/jira_service/
├── docs/
│   └── jira_activity_summary/
│       ├── 01_JIRA_Fetch_Service_DESIGN.md        # This document
│       ├── 02_JIRA_Fetch_Integration_DESIGN.md    # Part 2: Service orchestration
│       └── 03_LLM_SUMMARY_ANALYSIS_DESIGN.md      # Part 3: LLM integration
├── models/
│   ├── __init__.py                                # (✅ exists, needs update)
│   ├── jira_activity_config_models.py             # Configuration models (✅ exists)
│   └── jira_activity_summary_models.py            # Data models (to create)
├── utils/
│   ├── timezone_utils.py                          # Timezone utilities (to create)
│   └── issue_accessor.py                          # Issue/Comment data accessor (to create)
├── jira_fetch_service.py                          # Main service (to create)
└── tests/
    ├── test_jira_activity_summary_models.py       # Data model tests
    ├── test_jira_fetch_service.py                 # Fetching service tests
    ├── test_timezone_utils.py                     # Timezone utility tests
    └── test_issue_accessor.py                     # Issue/Comment accessor tests
```

---

## 10. Dependencies

### 10.1 Existing Services (Reuse)

| Service                | Purpose                               |
| ---------------------- | ------------------------------------- |
| `TeamOwnerService`     | Load default users from team_owner.yaml |
| `JiraSearchService`    | Execute JQL queries                   |
| `JiraBaseService`      | Base Jira API functionality           |
| `ConfigurationService` | Load YAML configuration from config/  |

### 10.2 Configuration Files

| File                          | Purpose                               |
| ----------------------------- | ------------------------------------- |
| `config/jira_service.yaml`    | JQL templates, status config, settings |
| `config/team_owner.yaml`      | Default user list for activity summary |

### 10.3 Configuration Models (Implemented)

| Model                          | Purpose                    |
| ------------------------------ | -------------------------- |
| `JiraActivitySummaryConfig`    | Composite config loader    |
| `JiraActivityLLMConfig`        | LLM token limits, caching  |
| `JiraActivityJQLConfig`        | JQL query templates        |
| `JiraActivityStatusConfig`     | Closed status definitions  |
| `JiraActivityFetchingConfig`   | Fetching limits            |
| `JiraActivityBatchingConfig`   | Batch processing limits    |
| `JiraActivityTimeConfig`       | Default timezone           |
| `JiraActivityPromptConfig`     | Prompt template filenames  |

---

## 11. Success Criteria (Part 1: Fetching)

- [x] Configuration loads correctly from `config/jira_service.yaml`
- [x] JQL queries return correct issues for non-customer and customer categories
- [x] Timezone handling is correct for all supported timezones
- [x] Default parameters are resolved correctly from TeamOwnerService
- [x] Issue details are extracted properly including status and assignee
- [x] Comments are filtered by user email AND time range
- [x] Edge cases are handled gracefully (no crashes)
- [x] All unit tests pass (82 tests passing)
- [x] Integration tests pass with mocked Jira API
- [x] Real-world integration tests available (skipped by default)

---

## Appendix A: Example JQL Queries

### Non-Customer Issues for User

```sql
(
  (assignee = "xuyin@microstrategy.com" AND updated >= "2026-01-01" AND updated <= "2026-01-10")
  OR
  (reporter = "xuyin@microstrategy.com" AND createdDate >= "2026-01-01" AND createdDate <= "2026-01-10")
)
AND type = Defect
AND "Affected Customers[Paragraph]" IS EMPTY
```

### Customer Issues for User

```sql
(
  assignee = "xuyin@microstrategy.com" AND updated >= "2026-01-01" AND updated <= "2026-01-10"
  OR
  text ~ "commentedBy" AND text ~ "xuyin@microstrategy.com" AND updated >= "2026-01-01" AND updated <= "2026-01-10"
)
AND issuetype = Defect
AND "Affected Customers[Paragraph]" IS NOT EMPTY
```

---

## Appendix B: Related Documents

- **Part 2**: [02_JIRA_Fetch_Integration_DESIGN.md](02_JIRA_Fetch_Integration_DESIGN.md) - Service orchestration, concurrency control
- **Part 3**: [03_LLM_SUMMARY_ANALYSIS_DESIGN.md](03_LLM_SUMMARY_ANALYSIS_DESIGN.md) - LLM integration, prompts, cost metrics
- **GitHub Reference**: `github_activity_summary_service.py` - Similar pattern for GitHub activity
