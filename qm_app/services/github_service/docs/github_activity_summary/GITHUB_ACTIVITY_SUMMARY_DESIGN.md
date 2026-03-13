# GitHub Activity Summary Service - Technical Design

## Overview

A service to capture and summarize GitHub activity (commits, PRs) within a specified time range for given users and repositories. Uses LLM to generate per-user activity summaries with cost metrics tracking.

### Confirmed Design Decisions

| Decision              | Value                  | Notes                                          |
| --------------------- | ---------------------- | ---------------------------------------------- |
| **Caching**           | ✅ Enabled             | 1-hour TTL for activity data and LLM responses |
| **Concurrency Limit** | 5                      | Max parallel GitHub API calls per user         |
| **Default Timezone**  | Asia/Shanghai          | Configurable via request parameter             |
| **LLM Provider**      | Azure OpenAI           | Via existing `LLMService`                      |
| **Activity Scope**    | Commits + Authored PRs | PR reviews/comments in future enhancement      |

---

## 1. Input Data Model

### 1.1 Request Model

```python
@dataclass
class GitHubActivitySummaryRequest:
    """
    Request model for GitHub activity summary.

    Attributes:
        start_time: Start of time range (default: today 00:00:00 in configured timezone)
        end_time: End of time range (default: today 23:59:59 in configured timezone)
        user_list: List of GitHub usernames (default: from team_owner.yaml github_user field)
        repos: List of GitHub repos (default: from auto_approve.yaml auto_approve_repos)
        timezone: Timezone for time interpretation (default: 'Asia/Shanghai')
    """
    start_time: Optional[datetime] = None  # If None, defaults to today 00:00:00
    end_time: Optional[datetime] = None    # If None, defaults to today 23:59:59
    user_list: Optional[List[str]] = None  # If None, load from config/team_owner.yaml
    repos: Optional[List[str]] = None      # If None, load from config/auto_approve.yaml
    timezone: str = 'Asia/Shanghai'        # Configurable timezone (IANA format)

    def __post_init__(self) -> None:
        """Set defaults after initialization."""
        pass  # Stub - validation and default setting
```

### 1.2 Configuration Sources

| Parameter   | Default Source             | Config Path                      |
| ----------- | -------------------------- | -------------------------------- |
| `user_list` | `config/team_owner.yaml`   | Each entry's `github_user` field |
| `repos`     | `config/auto_approve.yaml` | `auto_approve_repos` list        |

---

## 2. Output Data Model

### 2.1 Response Model

```python
@dataclass(frozen=True)
class UserActivitySummary:
    """
    Immutable summary of GitHub activity for a single user.

    Attributes:
        github_user: GitHub username
        name: Display name from team_owner.yaml (if available)
        email: Email from team_owner.yaml (if available)
        time_range: Dict with start_time and end_time (ISO format)
        repos_analyzed: List of repos the user had activity in
        commit_count: Total number of commits found
        pr_count: Total number of PRs found
        summary: LLM-generated natural language summary of activity
        key_activities: List of key activities/themes identified
        raw_activity_data: Optional raw commit/PR data for debugging
        success: Whether summarization succeeded
        error_message: Error description if failed
    """
    github_user: str
    name: Optional[str] = None
    email: Optional[str] = None
    time_range: Dict[str, str] = field(default_factory=dict)
    repos_analyzed: tuple = field(default_factory=tuple)
    commit_count: int = 0
    pr_count: int = 0
    summary: Optional[str] = None
    key_activities: tuple = field(default_factory=tuple)
    raw_activity_data: Optional[Dict] = None
    success: bool = False
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        pass  # Stub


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

### 2.2 Cost Metrics Model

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

## 3. Service Architecture

### 3.1 Class Diagram

```
GitHubBaseService
       ↑
       │ (inheritance)
       │
GitHubActivitySummaryService
       │
       ├── uses → TeamOwnerService (load default users)
       ├── uses → ConfigurationService (load default repos)
       ├── uses → LLMService (generate summaries via Azure OpenAI)
       └── uses → Jinja2PromptTemplateService (load & render Jinja2 prompts)
```

### 3.2 Service Class

```python
class GitHubActivitySummaryService(GitHubBaseService):
    """
    Service for summarizing GitHub activity within a time period.

    Inherits from GitHubBaseService for GitHub API access.

    Features:
    - Fetches commits and PRs for specified users and repos
    - Generates per-user activity summaries using LLM
    - Tracks cost metrics for LLM usage
    - Supports async batch processing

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
            Uses Jinja2PromptTemplateService (classmethod API) for prompt rendering.
        """
        pass  # Stub

    # ========== Public Methods ==========

    async def summarize_activity_async(
        self,
        request: GitHubActivitySummaryRequest
    ) -> GitHubActivitySummaryResponse:
        """
        Generate activity summaries for all users in the request.

        Main entry point for async activity summarization.

        Args:
            request: GitHubActivitySummaryRequest with time range, users, repos

        Returns:
            GitHubActivitySummaryResponse with per-user summaries and cost metrics

        Raises:
            ValueError: If request parameters are invalid
        """
        pass  # Stub

    def summarize_activity(
        self,
        request: GitHubActivitySummaryRequest
    ) -> GitHubActivitySummaryResponse:
        """
        Synchronous wrapper for summarize_activity_async.

        Args:
            request: GitHubActivitySummaryRequest with time range, users, repos

        Returns:
            GitHubActivitySummaryResponse with per-user summaries and cost metrics
        """
        pass  # Stub

    # ========== Configuration Loading ==========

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

        Reads the `auto_approve_repos` list.

        Returns:
            List of repo names in "owner/repo" format

        Example:
            auto_approve_repos:
              - "mstr-tech/Yati"
              - "mstr-kiai/web-dossier"
        """
        pass  # Stub

    def _resolve_request_params(
        self,
        request: GitHubActivitySummaryRequest
    ) -> Tuple[datetime, datetime, List[str], List[str]]:
        """
        Resolve request parameters, applying defaults where needed.

        Args:
            request: The request to resolve

        Returns:
            Tuple of (start_time, end_time, user_list, repos)
        """
        pass  # Stub

    # ========== GitHub Data Fetching ==========

    async def _fetch_user_commits_async(
        self,
        github_user: str,
        repo: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict[str, Any]]:
        """
        Fetch commits for a user in a specific repo within time range.

        Uses PyGithub API: repo.get_commits(author=user, since=start, until=end)

        Args:
            github_user: GitHub username
            repo: Repository name (e.g., "mstr-kiai/web-dossier")
            start_time: Start of time range
            end_time: End of time range

        Returns:
            List of commit dicts with sha, message, date, files_changed
        """
        pass  # Stub

    async def _fetch_user_prs_async(
        self,
        github_user: str,
        repo: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict[str, Any]]:
        """
        Fetch PRs created/updated by user in repo within time range.

        Uses PyGithub API: repo.get_pulls(state='all')
        Filters by author and time range.

        Args:
            github_user: GitHub username
            repo: Repository name
            start_time: Start of time range
            end_time: End of time range

        Returns:
            List of PR dicts with number, title, state, created_at
        """
        pass  # Stub

    async def _fetch_all_user_activity_async(
        self,
        github_user: str,
        repos: List[str],
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, Any]:
        """
        Fetch all commits and PRs for a user across all repos.

        Aggregates results from _fetch_user_commits_async and _fetch_user_prs_async
        for each repository.

        Args:
            github_user: GitHub username
            repos: List of repositories to search
            start_time: Start of time range
            end_time: End of time range

        Returns:
            Dict with structure:
            {
                "commits": [...],
                "prs": [...],
                "repos_with_activity": [...]
            }
        """
        pass  # Stub

    # ========== LLM Summarization ==========

    async def _generate_user_summary_async(
        self,
        github_user: str,
        activity_data: Dict[str, Any],
        time_range: Dict[str, str]
    ) -> Tuple[UserActivitySummary, ActivitySummaryCostMetrics]:
        """
        Generate LLM summary for a single user's activity.

        Uses existing LLMService with async_cached_chain_invoke for caching.

        Args:
            github_user: GitHub username
            activity_data: Dict containing commits and PRs
            time_range: Dict with start_time and end_time strings

        Returns:
            Tuple of (UserActivitySummary, ActivitySummaryCostMetrics)
        """
        pass  # Stub

    def _build_activity_prompt_input(
        self,
        github_user: str,
        activity_data: Dict[str, Any],
        time_range: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Build input data for LLM prompt template.

        Formats commits and PRs into prompt-friendly structure.

        Args:
            github_user: GitHub username
            activity_data: Raw activity data from GitHub API
            time_range: Time range for context

        Returns:
            Dict suitable for prompt template injection
        """
        pass  # Stub

    def _parse_llm_summary_response(
        self,
        github_user: str,
        llm_response: Dict[str, Any],
        activity_data: Dict[str, Any],
        time_range: Dict[str, str]
    ) -> UserActivitySummary:
        """
        Parse LLM response into UserActivitySummary.

        Expected LLM response format:
        {
            "summary": "...",
            "key_activities": ["...", "..."]
        }

        Args:
            github_user: GitHub username
            llm_response: Parsed JSON response from LLM
            activity_data: Original activity data
            time_range: Time range dict

        Returns:
            UserActivitySummary object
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
            Aggregated ActivitySummaryCostMetrics
        """
        pass  # Stub
```

---

## 4. Prompt Template

Create new prompt file: `qm_app/services/prompt_templates/prompt_template_files/github_activity_summary.yaml`

**Note**: Uses `Jinja2PromptTemplateService` for conditional rendering support.

```yaml
# GitHub Activity Summary Prompt Template
# Uses Jinja2 for conditional rendering

content:
  - name: "github-activity-summary"
    description: "Summarize a user's GitHub activity within a time period"
    version: "1.0"
    required_variables:
      - github_user
      - start_time
      - end_time
      - commit_count
      - commits_text
      - pr_count
      - prs_text
    optional_variables: []
    template: |
      You are a technical writer summarizing a developer's GitHub activity.

      ## Developer Information
      - GitHub Username: {{ github_user }}
      - Time Period: {{ start_time }} to {{ end_time }}

      ## Activity Data

      ### Commits ({{ commit_count }} total):
      {% if commit_count > 0 %}
      {{ commits_text }}
      {% else %}
      No commits found in this time period.
      {% endif %}

      ### Pull Requests ({{ pr_count }} total):
      {% if pr_count > 0 %}
      {{ prs_text }}
      {% else %}
      No pull requests found in this time period.
      {% endif %}

      ## Instructions

      Generate a concise summary of this developer's work during this time period.
      {% if commit_count == 0 and pr_count == 0 %}
      Note: This developer had no activity in the specified time period. 
      Return an appropriate summary indicating no activity was found.
      {% else %}
      Focus on:
      1. Main areas of work/features worked on
      2. Key accomplishments or significant changes
      3. Patterns in the work (e.g., bug fixes, new features, refactoring)
      {% endif %}

      Respond in JSON format:
      {
          "summary": "A 2-3 sentence natural language summary of the developer's activity",
          "key_activities": ["Activity 1", "Activity 2", "Activity 3"]
      }
```

### 4.1 Template Usage Example

```python
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

# Build context
context = {
    'github_user': 'xuyin_mstr',
    'start_time': '2026-01-04',
    'end_time': '2026-01-11',
    'commit_count': 5,
    'commits_text': '- abc123: Fix timezone handling\n- def456: Update UI',
    'pr_count': 2,
    'prs_text': '- #123: Feature enhancement\n- #124: Bug fix'
}

# Render template
prompt = Jinja2PromptTemplateService.load_jinja2_template(
    prompt_file='github_activity_summary.yaml',
    template_name='github-activity-summary',
    context=context
)
```

---

## 5. Configuration Updates

### 5.1 team_owner.yaml (Already has github_user field)

```yaml
# Existing structure - no changes needed
- name: "Xue, Yin"
  email: "xuyin@microstrategy.com"
  github_user: "xuyin_mstr" # Use this field
  features:
    - Report Editor
```

### 5.2 auto_approve.yaml (Already has auto_approve_repos)

```yaml
# Existing structure - no changes needed
auto_approve_repos:
  - "mstr-tech/Yati"
  - "mstr-kiai/web-dossier"
```

---

## 6. Edge Cases and Error Handling

| Edge Case                          | Handling                                               |
| ---------------------------------- | ------------------------------------------------------ |
| User has no activity in time range | Return empty summary with success=true, commit_count=0 |
| Repository not accessible          | Skip repo, continue with others, log warning           |
| LLM rate limit                     | Use existing retry decorator with exponential backoff  |
| Invalid time range (end < start)   | Raise ValueError with descriptive message              |
| GitHub API rate limit              | Use circuit breaker pattern (existing implementation)  |
| User not found in team_owner.yaml  | Continue without name/email enrichment                 |
| Empty user list after defaults     | Return empty response with appropriate message         |
| LLM response parse failure         | Return error summary for that user, continue others    |

---

## 7. Test Cases

### 7.1 Unit Tests

```python
# test_github_activity_summary_models.py

class TestGitHubActivitySummaryRequest:
    def test_default_time_range_is_today(self):
        """Verify start_time and end_time default to today."""
        pass

    def test_explicit_time_range(self):
        """Verify explicit time range is preserved."""
        pass

    def test_invalid_time_range_raises_error(self):
        """Verify end_time before start_time raises ValueError."""
        pass


class TestUserActivitySummary:
    def test_to_dict_serialization(self):
        """Verify to_dict produces valid JSON-serializable output."""
        pass

    def test_frozen_immutability(self):
        """Verify dataclass is immutable (frozen=True)."""
        pass


class TestActivitySummaryCostMetrics:
    def test_add_metrics_aggregation(self):
        """Verify add_metrics correctly sums all fields."""
        pass

    def test_to_dict_format(self):
        """Verify to_dict output matches expected format."""
        pass
```

### 7.2 Integration Tests

```python
# test_github_activity_summary_service.py

class TestGitHubActivitySummaryService:
    @pytest.fixture
    def service(self):
        """Create service instance with mocked dependencies."""
        pass

    async def test_get_default_users_from_config(self, service):
        """Verify users are loaded from team_owner.yaml."""
        pass

    async def test_get_default_repos_from_config(self, service):
        """Verify repos are loaded from auto_approve.yaml."""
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

    async def test_handles_user_with_no_activity(self, service):
        """Verify graceful handling of users with no commits/PRs."""
        pass

    async def test_handles_github_api_error(self, service):
        """Verify API errors are caught and reported."""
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

- `GitHubBaseService` - GitHub API connection management
- `LLMService` - LLM invocation with caching and retry (Azure OpenAI)
- `TeamOwnerService` - Load team owner configuration
- `ConfigurationService` - Load YAML configurations
- `Jinja2PromptTemplateService` - Load and render Jinja2 prompt templates

### 10.2 New Files to Create

| File                                                                                  | Purpose                     |
| ------------------------------------------------------------------------------------- | --------------------------- |
| `qm_app/services/github_service/github_activity_summary_service.py`                   | Main service implementation |
| `qm_app/services/github_service/models/activity_summary_models.py`                    | Data models                 |
| `qm_app/services/prompt_templates/prompt_template_files/github_activity_summary.yaml` | Prompt template             |
| `qm_app/services/github_service/tests/test_github_activity_summary_service.py`        | Tests                       |

---

## 11. Implementation Checklist

- [ ] Create `activity_summary_models.py` with data models
- [ ] Create `github_activity_summary.yaml` prompt template
- [ ] Implement `GitHubActivitySummaryService` class
- [x] Add `_get_default_users()` using TeamOwnerService
- [ ] Add `_get_default_repos()` using ConfigurationService
- [ ] Implement `_fetch_user_commits_async()`
- [ ] Implement `_fetch_user_prs_async()`
- [ ] Implement `_fetch_all_user_activity_async()`
- [ ] Implement `_generate_user_summary_async()`
- [ ] Implement `summarize_activity_async()` main entry point
- [ ] Add synchronous wrapper `summarize_activity()`
- [ ] Write unit tests for models
- [ ] Write integration tests for service
- [ ] Add example usage in `__main__` block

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

## 13. Success Criteria

- [ ] Service correctly loads default users from `team_owner.yaml` (github_user field)
- [ ] Service correctly loads default repos from `auto_approve.yaml` (auto_approve_repos)
- [ ] Time range defaults work correctly (today if not specified)
- [ ] LLM generates coherent per-user summaries
- [ ] Cost metrics are accurately tracked and aggregated
- [ ] JSON output matches specified format
- [ ] All tests pass
- [ ] No regression in existing GitHub services

---

## 14. Changelog

### 2026-01-18

**FETCH_COMMITS Feature Flag**

Added `FETCH_COMMITS` feature flag to `github_pr_service.py` (default: `False`) that controls commit data fetching:

| Method                             | Behavior when `FETCH_COMMITS=False` |
| ---------------------------------- | ----------------------------------- |
| `_fetch_pr_commits_async()`        | Returns empty list immediately      |
| `fetch_user_commits_async()`       | Returns empty list immediately      |
| `_fetch_commits_for_single_repo()` | Returns empty list immediately      |

**Impact on Activity Summary**:

- When `FETCH_COMMITS` is `False`, the `commit_count` in `UserActivitySummary` will be `0`
- PR data remains fully available since it's fetched via separate methods
- Reduces GitHub API rate limit consumption significantly

**Rationale**: PR metadata already contains comprehensive file change information (additions, deletions, file details), making individual commit fetching optional for most use cases.
