# GitHub Activity Fetching - Implementation Guide

## Overview

This document describes the implementation of the GitHub Activity Fetching functionality, which enables fetching commits and PRs for specified users across multiple repositories within a time range.

## Implementation Summary

### ✅ Completed Components

#### 1. **Data Models** (`models/models.py`)

Seven immutable dataclass models are available:

- **`FileChangeData`** - Represents individual file changes within a commit or PR (**NEW**)

  - Fields: `filename`, `status`, `additions`, `deletions`, `patch`, `patch_preview`, `previous_filename`
  - Immutable (frozen=True)
  - Methods: `to_dict()`, `to_llm_summary()`, `from_github_file()` factory method
  - Stores both raw patch (for auditing) and truncated preview (for LLM context)

- **`FileChangesFetchConfig`** - Configuration for file changes fetching (**NEW**)

  - Fields: `fetch_file_changes`, `include_patch`, `max_preview_lines`, `max_files_per_item`, `priority_extensions`, `exclude_patterns`, `max_llm_tokens_per_item`
  - Immutable (frozen=True)
  - Methods: `should_include_file()`, `get_file_priority()`
  - Opt-in by default (`fetch_file_changes=False`) to avoid N+1 API calls

- **`CommitActivityData`** - Represents a single commit with metadata

  - Fields: `sha`, `message`, `date`, `repo`, `files_changed`, `additions`, `deletions`, **`file_changes`** (**ENHANCED**)
  - Immutable (frozen=True)
  - Methods: `to_dict()`, **`get_llm_summary()`** (**NEW**)
  - Now includes optional file change details when `FileChangesFetchConfig` is configured

- **`PRActivityData`** - Represents a single PR with metadata

  - Fields: `number`, `title`, `state`, `created_at`, `repo`, `merged_at`, **`files_changed`**, **`additions`**, **`deletions`**, **`file_changes`** (**ENHANCED**)
  - Immutable (frozen=True)
  - Methods: `to_dict()`, **`get_llm_summary()`** (**NEW**)
  - Note: `merged_at` remains `None` when fetching via Search API to support efficient batch fetching

- **`PRReviewActivityData`** - Represents PR review activity (Phase 2 placeholder)

  - Fields: `pr_number`, `pr_title`, `repo`, `review_state`, `submitted_at`, `body`
  - Planned for Phase 2 implementation

- **`UserActivityData`** - Aggregated activity data for a user
  - Fields: `commits`, `prs`, `repos_with_activity`
  - Immutable with tuple fields
  - Properties: `commit_count`, `pr_count`, `has_activity`
  - Factory method: `from_lists()` for easy construction
  - Includes `to_dict()` for JSON serialization

- **`ActivityFetchRequest`** - Request parameters for fetching GitHub activity (**ENHANCED**)
  - Fields: `github_user`, `repos`, `start_time`, `end_time`, `cache_enabled`, **`file_changes_config`** (**NEW**)
  - Immutable (frozen=True)
  - Property: **`should_fetch_file_changes`** (**NEW**) - checks if file fetching is enabled
  - Validation: `end_time >= start_time`, `repos` must be non-empty
  - Includes `to_dict()` for JSON serialization
  - Groups common parameters used by `fetch_user_commits_async`, `fetch_user_prs_async`, and `fetch_user_activity_async`

#### 2. **GitHubPRService Extensions** (`github_pr_service.py`)

Three async methods for user/time-based activity fetching (updated to use `ActivityFetchRequest`):

##### Service Initialization

```python
class GitHubPRService:
    def __init__(
        self,
        github_client: Github | None = None,
        max_concurrent: int = 5,
        cache_ttl: int = 300
    ):
        self._github_client = github_client
        self._max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)  # Shared across all calls
        self.cache_ttl = cache_ttl
```

> **Concurrency Control**: The semaphore is initialized at the service `__init__` level (`self._semaphore`) to provide global rate limiting across all concurrent requests.

##### `fetch_user_commits_async(request: ActivityFetchRequest)`

- Fetches commits for a user across multiple repos within a time range
- Uses `ActivityFetchRequest` to group common parameters
- Uses service-level semaphore for rate control
- Parallel fetching across repos with fault tolerance
- Includes caching (configurable TTL)
- Returns: `List[CommitActivityData]`

##### `fetch_user_prs_async(request: ActivityFetchRequest)`

- Fetches PRs authored by user across multiple repos using GitHub Search API
- Uses `ActivityFetchRequest` to group common parameters
- Efficient targeted query: `type:pr author:{user} repo:{repo} created:{start}..{end}`
- Uses service-level semaphore for rate control
- Returns: `List[PRActivityData]`

##### `fetch_user_activity_async(request: ActivityFetchRequest, check_rate_limit=True)`

- Aggregates commits and PRs across multiple repos
- Uses `ActivityFetchRequest` for all core parameters
- Rate limiting controlled by service-level semaphore
- Includes rate limit checking before batch operations
- Fault-tolerant with `asyncio.gather(return_exceptions=True)`
- Returns: `UserActivityData` (immutable)

#### 3. **GitHubActivitySummaryService Updates** (`github_activity_summary_service.py`)

Configuration and orchestration methods were implemented:

- **`__init__(pr_service, llm_service, team_owner_service, config_service)`**

  - Accepts optional service dependencies for testing
  - Initializes `pr_service` for delegation

- **`_get_default_users()`**

  - Loads GitHub usernames from `config/team_owner.yaml`
  - Reads `github_user` field from each team owner entry

- **`_get_default_repos()`**

  - Loads repositories from `config/auto_approve.yaml`
  - Reads `auto_approve_repos` list
  - Used as fallback when user has no assigned repos

- **`_get_repos_for_user(github_user)`** (**NEW**)

  - Gets repositories assigned to a specific GitHub user from `team_owner.yaml`
  - Uses `TeamOwnerService.get_repos_for_owner()` for lookup
  - Falls back to `_get_default_repos()` if no repos assigned
  - Returns list of repository names in 'org/repo' format

- **`_resolve_request_params(request)`**

  - Resolves time range with timezone awareness
  - Applies defaults: today 00:00:00 to 23:59:59 in configured timezone
  - Validates time range (end_time >= start_time)
  - Validates timezone (IANA format)
  - **Returns**: `Tuple[datetime, datetime, List[str]]` (start_time, end_time, user_list)
  - **Note**: Repository list is now resolved per-user via `_get_repos_for_user()`

- **`_get_user_info(github_user)`**

  - Looks up user display name and email from `team_owner.yaml`
  - Returns tuple of (name, email) or (None, None)

- **`_fetch_user_activity(github_user, repos, start_time, end_time)`**
  - Delegates to `GitHubPRService.fetch_user_activity_async()`
  - Creates `ActivityFetchRequest` from parameters
  - Returns `UserActivityData`

- **`summarize_activity_async(request, user_batch_size=3)`** (**UPDATED**)

  - Main entry point for activity summarization
  - Processes users in batches for parallel execution
  - Per-user repository resolution via `_get_repos_for_user()`
  - Returns `GitHubActivitySummaryResponse` with user summaries

## Usage Examples

### Example 1: Fetch Commits for a User

```python
from datetime import datetime
from zoneinfo import ZoneInfo
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import ActivityFetchRequest

# Initialize service
pr_service = GitHubPRService()

# Create request with time range and repos
request = ActivityFetchRequest(
    github_user='xuyin_mstr',
    repos=['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
    start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
    end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
)

# Fetch commits
commits = await pr_service.fetch_user_commits_async(request)

# Process results
for commit in commits:
    print(f"{commit.sha}: {commit.message}")
    print(f"  Date: {commit.date}")
    print(f"  Repo: {commit.repo}")
```

### Example 2: Fetch PRs for a User

```python
from datetime import datetime
from zoneinfo import ZoneInfo
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import ActivityFetchRequest

# Initialize service
pr_service = GitHubPRService()

# Create request
request = ActivityFetchRequest(
    github_user='xuyin_mstr',
    repos=['mstr-kiai/web-dossier'],
    start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
    end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
)

# Fetch PRs
prs = await pr_service.fetch_user_prs_async(request)

# Process results
for pr in prs:
    print(f"PR #{pr.number}: {pr.title}")
    print(f"  State: {pr.state}")
    print(f"  Created: {pr.created_at}")
    if pr.merged_at:
        print(f"  Merged: {pr.merged_at}")
```

### Example 3: Fetch Aggregated Activity Across Multiple Repos

```python
from datetime import datetime
from zoneinfo import ZoneInfo
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import ActivityFetchRequest

# Initialize service with concurrency control
pr_service = GitHubPRService(max_concurrent=5)

# Create request for multiple repos
request = ActivityFetchRequest(
    github_user='xuyin_mstr',
    repos=['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
    start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
    end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
)

# Fetch activity with rate limit check
activity = await pr_service.fetch_user_activity_async(
    request,
    check_rate_limit=True
)

# Process results
print(f"Total commits: {activity.commit_count}")
print(f"Total PRs: {activity.pr_count}")
print(f"Active repos: {', '.join(activity.repos_with_activity)}")

# Convert to dict for JSON serialization
activity_dict = activity.to_dict()
```

### Example 3b: Fetch Activity with File Changes (**NEW**)

```python
from datetime import datetime
from zoneinfo import ZoneInfo
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import (
    ActivityFetchRequest,
    FileChangesFetchConfig
)

# Initialize service
pr_service = GitHubPRService(max_concurrent=5)

# Create file changes config (opt-in)
file_config = FileChangesFetchConfig(
    fetch_file_changes=True,  # Enable file change fetching
    max_files_per_item=20,    # Limit files per commit/PR
    max_preview_lines=10,     # Truncate patch preview
    exclude_patterns=('*.lock', 'package-lock.json', '*.min.js')  # Skip lock files
)

# Create request with file changes config
request = ActivityFetchRequest(
    github_user='xuyin_mstr',
    repos=('mstr-kiai/web-dossier',),
    start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
    end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC')),
    file_changes_config=file_config
)

# Fetch activity with file changes
activity = await pr_service.fetch_user_activity_async(request)

# Access file changes on commits
for commit in activity.commits:
    print(f"Commit {commit.sha}: {commit.message}")
    print(f"  Files changed: {commit.files_changed}")
    for fc in commit.file_changes:
        print(f"    - {fc.filename} ({fc.status}): +{fc.additions}/-{fc.deletions}")

# Generate LLM-friendly summary
for commit in activity.commits:
    llm_summary = commit.get_llm_summary(max_tokens=500)
    print(llm_summary)
```

### Example 4: Using GitHubActivitySummaryService

```python
from datetime import datetime
from zoneinfo import ZoneInfo
from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService
)
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubActivitySummaryRequest
)

# Initialize service
service = GitHubActivitySummaryService()

# Create request with defaults (uses config files)
request = GitHubActivitySummaryRequest()

# Or create request with custom parameters
request = GitHubActivitySummaryRequest(
    start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('America/New_York')),
    end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('America/New_York')),
    user_list=['xuyin_mstr'],
    repos=['mstr-kiai/web-dossier'],  # Optional: if not provided, uses per-user repos
    timezone='America/New_York'
)

# Resolve parameters (applies defaults) - returns time range and users only
start_time, end_time, user_list = service._resolve_request_params(request)

# Get repos for a specific user (uses TeamOwnerService)
repos = service._get_repos_for_user('xuyin_mstr')

# Fetch activity for a user with per-user repos
activity = await service._fetch_user_activity(
    github_user='xuyin_mstr',
    repos=repos,
    start_time=start_time,
    end_time=end_time
)
```

### Example 5: Summarize Activity with Parallel User Processing

```python
from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService
)
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubActivitySummaryRequest
)

# Initialize service
service = GitHubActivitySummaryService()

# Create request (repos resolved per-user from team_owner.yaml)
request = GitHubActivitySummaryRequest(
    user_list=['xuyin_mstr', 'yaolli_mstr', 'john_doe'],
    timezone='Asia/Shanghai'
)

# Summarize activity with parallel user processing (3 users at a time)
response = await service.summarize_activity_async(
    request,
    user_batch_size=3  # Process 3 users in parallel
)

# Each user is queried only against their assigned repos
for summary in response.summaries:
    print(f"{summary.github_user}: {summary.commit_count} commits, {summary.pr_count} PRs")
```

## Configuration

### team_owner.yaml

The service reads GitHub usernames and user-assigned repositories from `config/team_owner.yaml`:

```yaml
- name: "Xue, Yin"
  email: "xuyin@microstrategy.com"
  github_user: "xuyin_mstr"  # Used for user identification
  github_repos:              # Used for per-user repository scoping
    - "mstr-tech/Yati"
    - "mstr-kiai/web-dossier"
    - "mstr-kiai/workstation-automation"
  features:
    - Report Editor
```

> **Per-User Repository Lookup**: The `github_repos` field enables scoped queries where each user is only queried against their assigned repositories, reducing unnecessary API calls.

### auto_approve.yaml

The service reads repositories from `config/auto_approve.yaml` as a **fallback** when a user has no assigned repos:

```yaml
auto_approve_repos:
  - "mstr-tech/Yati"
  - "mstr-kiai/web-dossier"
```

## Testing

### Running Unit Tests

```bash
# Run all unit tests
pytest qm_app/services/github_service/tests/test_github_activity_fetching.py -v

# Run specific test class
pytest qm_app/services/github_service/tests/test_github_activity_fetching.py::TestCommitActivityData -v

# Run with coverage
pytest qm_app/services/github_service/tests/test_github_activity_fetching.py --cov=qm_app/services/github_service -v
```

### Running Integration Tests

Integration tests require a valid GitHub token and access to test repositories:

```bash
# Run integration tests (requires GITHUB_TOKEN)
pytest qm_app/services/github_service/tests/test_github_activity_integration.py -v -m integration

# Skip integration tests
pytest qm_app/services/github_service/tests/ -v -m "not integration"
```

### Test Coverage

- **30+ unit tests** covering:

  - Data models (CommitActivityData, PRActivityData, UserActivityData, ActivityFetchRequest)
  - Request validation (GitHubActivitySummaryRequest, ActivityFetchRequest)
  - Service configuration methods
  - Service delegation
  - Team Owner integration (`_get_repos_for_user`)
  - Parallel user processing
  - Shared semaphore concurrency control

- **Integration tests** with placeholders for: [TODO]
  - Real GitHub API calls
  - Caching verification
  - Edge cases (nonexistent users, invalid repos, empty results)

## Design Decisions

### ✅ Separation of Concerns

- **GitHubPRService**: Handles ALL GitHub data fetching
- **GitHubActivitySummaryService**: Handles orchestration and configuration

### ✅ Immutable Models

- All activity data models use `frozen=True` dataclasses
- Tuple fields instead of lists for immutability

### ✅ UTC Conversion

- Explicit timezone conversion before all GitHub API calls
- Prevents timezone-related bugs

### ✅ Search API for PRs

- Uses GitHub Search API for efficient PR fetching
- Avoids fetching all PRs from a repo

### ✅ Safety Limits

- Caps at 100 commits per repo
- Caps at 50 PRs per repo
- Prevents runaway API calls

### ✅ Caching

- Configurable TTL for activity data (default: 300 seconds)
- Reduces API calls for repeated queries

### ✅ Concurrency Control

- **Service-level semaphore** limits parallel API calls (default: 5)
- Initialized at `GitHubPRService.__init__()` for global rate limiting
- Shared across all concurrent requests
- Prevents rate limit exhaustion

### ✅ Per-User Repository Scoping

- Uses `TeamOwnerService.get_repos_for_owner()` for user-specific repos
- Falls back to `auto_approve.yaml` if no repos assigned
- Reduces unnecessary API calls to repos where user has no activity

### ✅ Parallel User Processing

- Users processed in batches (configurable `user_batch_size`)
- Maintains control over total concurrent API calls

### ✅ Rate Limit Awareness

- Optional rate limit checking before batch operations
- Logs warnings when rate limit is low

## Known Limitations

1. **Phase 2 Features Not Implemented**:

   - PR reviews (`fetch_user_pr_reviews_async`)
   - Issue comments

2. **File Change Details**:

   - File changes are opt-in via `FileChangesFetchConfig(fetch_file_changes=True)`
   - When disabled (default), `files_changed`, `additions`, `deletions` default to 0
   - When enabled, fetches full commit/PR details (N+1 API calls)
   - Use `exclude_patterns` to skip lock files and minified assets

3. **`merged_at` Field for PRs**:
   - `merged_at` is `None` when fetching PRs via Search API
   - This is a design decision to support efficient batch fetching of both Open and Closed PRs
   - See `03_FILE_CHANGES_AND_MERGED_AT_TDD_PLAN.md` for rationale

4. **Draft PRs**:
   - Excluded by default (GitHub Search API behavior)
   - Can be included by modifying the search query

## Troubleshooting

### "Bad credentials" Error

If you see a 401 error, check:

1. `GITHUB_TOKEN` is set in Django settings or `.env`
2. Token is valid and not expired
3. Token has required permissions (repo access, read permissions)

### Empty Results

If no activity is returned:

1. Verify the user has activity in the specified time range
2. Check that the user has access to the repositories
3. Verify the time range is correct (timezone-aware)

### Rate Limit Errors

If you hit rate limits:

1. Enable rate limit checking: `check_rate_limit=True`
2. Reduce `max_concurrent` parameter
3. Enable caching: `cache_enabled=True`
4. Wait for rate limit reset (check `github_client.get_rate_limit()`)

## Next Steps

According to the design document, the following items are next:

1. ~~**LLM Summarization** (Part 2 of the design)~~ ✅ **COMPLETED** - See `02_LLM_ACTIVITY_ANALYSIS_README.md`
2. **PR Reviews** (Phase 2 enhancement)
3. **Issue Activity** (Phase 2 enhancement)
4. **TeamOwnerService O(1) Lookup Optimization** (Performance enhancement)

See `docs/github_activity_summary/02_LLM_ACTIVITY_ANALYSIS.md` for LLM implementation details.

## Related Documentation

- [Enhancement: Team Owner Integration](./ENHANCEMENT_TEAM_OWNER_INTEGRATION.md) - Detailed design for per-user repository lookup and parameter model changes
- [File Changes and merged_at TDD Plan](./03_FILE_CHANGES_AND_MERGED_AT_TDD_PLAN.md) - Design for file changes fetching and merged_at handling (**NEW**)
- [Team Owner Service README](../../../../team_owner/docs/README.md) - TeamOwnerService documentation
- [LLM Activity Analysis Design](./02_LLM_ACTIVITY_ANALYSIS.md) - LLM summarization technical design
- [LLM Activity Analysis README](./02_LLM_ACTIVITY_ANALYSIS_README.md) - User-facing guide for LLM summarization (**NEW**)
