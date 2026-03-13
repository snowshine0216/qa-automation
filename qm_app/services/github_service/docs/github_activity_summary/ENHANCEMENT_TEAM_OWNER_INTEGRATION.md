# Enhancement: Team Owner Integration & Parameter Simplification

## Overview

This enhancement document describes changes to integrate the `GitHubActivitySummaryService` with the `TeamOwnerService` for user-to-repository mapping and simplifies method signatures by extracting common parameters into a dedicated model.

## Change Summary

1. **Team Owner Integration**: Use `TeamOwnerService.get_repos_for_owner()` to fetch repositories for each user instead of using a global repository list from `auto_approve.yaml`.
2. **Parameter Model Extraction**: Create a new `ActivityFetchRequest` dataclass to simplify the function signatures by grouping common parameters.

---

## 1. Team Owner Integration for Repository Lookup

### Current Behavior

Currently, `GitHubActivitySummaryService` uses two separate configuration sources:

- **Users**: From `team_owner.yaml` via `_get_default_users()`
- **Repositories**: From `auto_approve.yaml` via `_get_default_repos()`

All users are queried against all repositories, which is inefficient when each user is only responsible for a subset of repositories.

### Proposed Behavior

Use `TeamOwnerService.get_repos_for_owner(github_user)` to fetch the repositories assigned to each user via their `github_repos` field in `team_owner.yaml`.

This provides:

- **Scoped queries**: Each user is only queried against their assigned repositories
- **Reduced API calls**: No unnecessary queries to repositories where a user has no activity
- **Consistent data source**: Single source of truth (`team_owner.yaml`) for user-to-repository mapping

### Data Model Reference (from TeamOwnerService)

```yaml
# config/team_owner.yaml
- name: "Yaoli, Li"
  email: "yaolli@microstrategy.com"
  github_user: "yaolli_mstr"
  github_repos: # <-- Used for scoped queries
    - "mstr-tech/Yati"
    - "mstr-kiai/web-dossier"
    - "mstr-kiai/workstation-automation"
  features:
    - Transaction
```

### Service Method Reference (from TeamOwnerService)

```python
# Get repositories for a specific owner (by name, email, or github_user)
repos = service.get_repos_for_owner('yaolli_mstr')
# Returns: ['mstr-tech/yati', 'mstr-kiai/web-dossier', 'mstr-kiai/workstation-automation']
```

> **Performance Note**: The current implementation of `get_repos_for_owner()` performs an O(N) lookup by iterating through all owners. When this is called within a loop over all users, the overall complexity is O(Users × Owners). **Recommended Optimization**: Implement internal dictionary-based lookup maps in `TeamOwnerService`, keyed by `github_user`, `email`, and normalized `name`, to achieve O(1) access time.

### Changes Required

#### 1.1 Update `_get_repos_for_user()` Method

Add a new method to fetch repositories for a specific GitHub user:

```python
# File: github_activity_summary_service.py

def _get_repos_for_user(self, github_user: str) -> List[str]:
    """
    Get repositories assigned to a GitHub user from team_owner.yaml.

    Uses TeamOwnerService.get_repos_for_owner() for lookup.
    Falls back to _get_default_repos() if no repos assigned.

    Args:
        github_user: GitHub username to look up

    Returns:
        List of repository names in 'org/repo' format
    """
    team_owner_service = self._team_owner_service or get_team_owner_service()

    # Try to get user-specific repos
    repos = team_owner_service.get_repos_for_owner(github_user)

    if repos:
        logger.debug(f"Found {len(repos)} repos for user {github_user} from team_owner.yaml")
        return repos

    # Fallback to global repos if user has no assigned repos
    logger.debug(f"No repos assigned to {github_user}, falling back to auto_approve.yaml")
    return self._get_default_repos()
```

#### 1.2 Update `_resolve_request_params()` Logic

Modify the resolution logic to support per-user repository resolution:

```python
# Current signature:
def _resolve_request_params(
    self,
    request: GitHubActivitySummaryRequest
) -> Tuple[datetime, datetime, List[str], List[str]]:

# Updated: Only return time range and users; repos resolved per-user
def _resolve_request_params(
    self,
    request: GitHubActivitySummaryRequest
) -> Tuple[datetime, datetime, List[str]]:
    """
    Resolve request parameters, applying defaults where needed.

    Note: Repository list is now resolved per-user via _get_repos_for_user().

    Returns:
        Tuple of (start_time, end_time, user_list)
    """
    # ... existing timezone and time resolution logic ...

    # Resolve user list (repos resolved per-user later)
    user_list = request.user_list or self._get_default_users()

    return start_time, end_time, user_list
```

#### 1.3 Update `summarize_activity_async()` Main Loop

```python
async def summarize_activity_async(
    self,
    request: GitHubActivitySummaryRequest,
    user_batch_size: int = 3
) -> GitHubActivitySummaryResponse:
    """
    Main entry point for activity summarization.

    Args:
        request: Summary request parameters
        user_batch_size: Number of users to process in parallel (default: 3)

    Returns:
        GitHubActivitySummaryResponse with user summaries
    """

    # Resolve parameters (time range and users)
    start_time, end_time, user_list = self._resolve_request_params(request)

    async def process_user(github_user: str) -> UserActivitySummary:
        """Process a single user's activity."""
        # Get repos for this specific user
        repos = request.repos or self._get_repos_for_user(github_user)

        # Fetch activity for user across their repos
        activity = await self._fetch_user_activity(
            github_user=github_user,
            repos=repos,
            start_time=start_time,
            end_time=end_time
        )
        return activity

    # Process users in batches to control concurrency
    all_summaries: List[UserActivitySummary] = []
    for i in range(0, len(user_list), user_batch_size):
        batch = user_list[i:i + user_batch_size]
        batch_results = await asyncio.gather(
            *[process_user(user) for user in batch],
            return_exceptions=True
        )
        for result in batch_results:
            if isinstance(result, Exception):
                logger.warning(f"Failed to process user: {result}")
                continue
            all_summaries.append(result)

    # ... rest of processing ...
```

> **Performance Note**: The previous sequential approach became a bottleneck for large teams. This batched approach processes `user_batch_size` users in parallel while maintaining control over total concurrent API calls.

---

## 2. Parameter Model Extraction

### Current Method Signatures

The following methods have repetitive parameter lists:

```python
# GitHubPRService methods
async def fetch_user_commits_async(
    self,
    github_user: str,           # <-- Common
    repo: str,                  # <-- Common
    start_time: datetime,       # <-- Common
    end_time: datetime,         # <-- Common
    cache_enabled: bool = True  # <-- Common
) -> List[CommitActivityData]:

async def fetch_user_prs_async(
    self,
    github_user: str,           # <-- Same
    repo: str,                  # <-- Same
    start_time: datetime,       # <-- Same
    end_time: datetime,         # <-- Same
    cache_enabled: bool = True  # <-- Same
) -> List[PRActivityData]:

async def fetch_user_activity_async(
    self,
    github_user: str,           # <-- Same
    repos: List[str],           # Slightly different (List vs single)
    start_time: datetime,       # <-- Same
    end_time: datetime,         # <-- Same
    max_concurrent: int = 5,
    cache_enabled: bool = True, # <-- Same
    check_rate_limit: bool = True
) -> UserActivityData:
```

### Proposed: `ActivityFetchRequest` Dataclass

Create a new dataclass to group common parameters:

```python
# File: qm_app/services/github_service/models/models.py

from dataclasses import dataclass, field
from datetime import datetime
from typing import List

@dataclass(frozen=True)
class ActivityFetchRequest:
    """
    Immutable request parameters for fetching GitHub activity.

    Groups common parameters used by fetch_user_commits_async,
    fetch_user_prs_async, and fetch_user_activity_async.

    Attributes:
        github_user: GitHub username to fetch activity for
        repos: List of repository names to query (in 'org/repo' format)
        start_time: Start of time range (timezone-aware recommended)
        end_time: End of time range (timezone-aware recommended)
        cache_enabled: Whether to use caching (default: True)

    Usage:
        >>> from zoneinfo import ZoneInfo
        >>> request = ActivityFetchRequest(
        ...     github_user='xuyin_mstr',
        ...     repos=['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
        ...     start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
        ...     end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
        ... )
        >>> activity = await pr_service.fetch_user_activity_async(request)
    """
    github_user: str
    repos: List[str]
    start_time: datetime
    end_time: datetime
    cache_enabled: bool = True

    def __post_init__(self):
        """Validate request parameters."""
        if self.end_time < self.start_time:
            raise ValueError(
                f"end_time ({self.end_time.isoformat()}) must be >= "
                f"start_time ({self.start_time.isoformat()})"
            )
        if not self.repos:
            raise ValueError("'repos' must be a non-empty list")

    def to_dict(self) -> dict:
        """Convert to dictionary for logging/serialization."""
        return {
            'github_user': self.github_user,
            'repos': list(self.repos),
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'cache_enabled': self.cache_enabled
        }
```

### Updated Method Signatures

With the new `ActivityFetchRequest` model, all activity-fetching methods use a clean, unified signature:

> **Concurrency Control**: The semaphore is initialized at the **service `__init__` level** (`self._semaphore`) to provide global rate limiting across all concurrent requests. This ensures that GitHub API rate limits are respected regardless of how many callers invoke the service simultaneously.

```python
# GitHubPRService - service initialization with shared semaphore

class GitHubPRService:
    """Service for fetching GitHub PR and commit activity."""

    def __init__(
        self,
        github_client: Github | None = None,
        max_concurrent: int = 5,
        cache_ttl: int = 300
    ):
        """
        Initialize GitHubPRService.

        Args:
            github_client: Optional pre-configured GitHub client
            max_concurrent: Max parallel API calls (default: 5)
            cache_ttl: Cache time-to-live in seconds (default: 300)
        """
        self._github_client = github_client
        self._max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)  # Shared across all calls
        self.cache_ttl = cache_ttl


async def fetch_user_commits_async(
    self,
    request: ActivityFetchRequest
) -> List[CommitActivityData]:
    """
    Fetch commits for a user across repositories within time range.

    Uses parallel fetching with the service-level semaphore for rate control.

    Args:
        request: ActivityFetchRequest with github_user, repos, time range, cache settings

    Returns:
        List[CommitActivityData]
    """
    async def fetch_repo_commits(repo: str) -> List[CommitActivityData]:
        """Fetch commits for a single repo with caching."""
        async with self._semaphore:
            # Check cache first if enabled
            if request.cache_enabled:
                cache_key = generate_cache_key(
                    "github:commits",
                    f"{request.github_user}:{repo}:"
                    f"{request.start_time.isoformat()}:{request.end_time.isoformat()}"
                )
                cached_data = await sync_to_async(safe_cache_get)(cache_key)
                if cached_data:
                    logger.debug(f"Cache hit for commits {request.github_user}/{repo}")
                    return cached_data

            # Fetch from API
            commits = await self._fetch_commits_for_repo(
                request.github_user, repo, request.start_time, request.end_time
            )

            # Cache results
            if request.cache_enabled and commits:
                await sync_to_async(safe_cache_set)(cache_key, commits, timeout=self.cache_ttl)

            return commits

    # Fetch all repos in parallel with fault tolerance
    tasks = [fetch_repo_commits(repo) for repo in request.repos]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Aggregate results, handling exceptions gracefully
    all_commits: List[CommitActivityData] = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.warning(f"Failed to fetch commits from {request.repos[i]}: {result}")
            continue
        all_commits.extend(result)

    return all_commits


async def fetch_user_prs_async(
    self,
    request: ActivityFetchRequest
) -> List[PRActivityData]:
    """
    Fetch PRs for a user across repositories within time range.

    Uses parallel fetching with the service-level semaphore for rate control.

    Args:
        request: ActivityFetchRequest with github_user, repos, time range, cache settings

    Returns:
        List[PRActivityData]
    """
    async def fetch_repo_prs(repo: str) -> List[PRActivityData]:
        """Fetch PRs for a single repo with caching."""
        async with self._semaphore:
            # Check cache first if enabled
            if request.cache_enabled:
                cache_key = generate_cache_key(
                    "github:prs",
                    f"{request.github_user}:{repo}:"
                    f"{request.start_time.isoformat()}:{request.end_time.isoformat()}"
                )
                cached_data = await sync_to_async(safe_cache_get)(cache_key)
                if cached_data:
                    logger.debug(f"Cache hit for PRs {request.github_user}/{repo}")
                    return cached_data

            # Fetch from API
            prs = await self._fetch_prs_for_repo(
                request.github_user, repo, request.start_time, request.end_time
            )

            # Cache results
            if request.cache_enabled and prs:
                await sync_to_async(safe_cache_set)(cache_key, prs, timeout=self.cache_ttl)

            return prs

    # Fetch all repos in parallel with fault tolerance
    tasks = [fetch_repo_prs(repo) for repo in request.repos]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Aggregate results
    all_prs: List[PRActivityData] = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.warning(f"Failed to fetch PRs from {request.repos[i]}: {result}")
            continue
        all_prs.extend(result)

    return all_prs


async def fetch_user_activity_async(
    self,
    request: ActivityFetchRequest,
    check_rate_limit: bool = True
) -> UserActivityData:
    """
    Fetch all commits and PRs for a user across multiple repos.

    Uses parallel fetching for both commits and PRs simultaneously.
    Rate limiting is controlled by the service-level semaphore (`self._semaphore`).

    Args:
        request: ActivityFetchRequest with github_user, repos, time range, cache settings
        check_rate_limit: Whether to check rate limit before batch (default: True)

    Returns:
        UserActivityData: Immutable data model containing commits, prs, and active repos
    """
    # Optional: Check rate limit before starting batch
    if check_rate_limit:
        github_client = self.get_github_client()
        rate_limit = await asyncio.to_thread(github_client.get_rate_limit)
        remaining = rate_limit.core.remaining
        # Each repo needs ~2 API calls (commits + PRs)
        if remaining < len(request.repos) * 2:
            logger.warning(
                f"Low rate limit remaining ({remaining}) for {len(request.repos)} repos."
            )

    # Fetch commits and PRs in parallel (semaphore is shared at service level)
    commits_task = self.fetch_user_commits_async(request)
    prs_task = self.fetch_user_prs_async(request)

    all_commits, all_prs = await asyncio.gather(commits_task, prs_task)

    # Determine repos with activity
    repos_with_activity = set()
    for commit in all_commits:
        repos_with_activity.add(commit.repo)
    for pr in all_prs:
        repos_with_activity.add(pr.repo)

    logger.info(
        f"Fetched activity for {request.github_user}: "
        f"{len(all_commits)} commits, {len(all_prs)} PRs "
        f"across {len(repos_with_activity)} repos"
    )

    return UserActivityData.from_lists(
        commits=all_commits,
        prs=all_prs,
        repos_with_activity=sorted(repos_with_activity)
    )
```

---

## 3. Implementation Checklist

### Phase 1: Add New Model

- [ ] Add `ActivityFetchRequest` dataclass to `models/models.py`
- [ ] Add unit tests for `ActivityFetchRequest` validation
- [ ] Update `__init__.py` exports

### Phase 2: Update GitHubPRService

- [ ] Update `fetch_user_commits_async` to accept `ActivityFetchRequest`
- [ ] Update `fetch_user_prs_async` to accept `ActivityFetchRequest`
- [ ] Update `fetch_user_activity_async` to accept `ActivityFetchRequest`
- [ ] Update all callers to use new request-based API
- [ ] Update unit tests for new signatures

### Phase 3: Update GitHubActivitySummaryService

- [ ] Add `_get_repos_for_user(github_user)` method
- [ ] Update `_resolve_request_params()` to remove global repos
- [ ] Update `_fetch_user_activity()` to use per-user repos and `ActivityFetchRequest`
- [ ] Update `summarize_activity_async()` main loop with parallel user processing
- [ ] Add unit tests for new per-user repository lookup

### Phase 4: Update TeamOwnerService (Performance Optimization)

- [ ] Add internal dictionary maps for O(1) owner lookup:
  - `_github_user_to_owner: Dict[str, TeamOwnerData]`
  - `_email_to_owner: Dict[str, TeamOwnerData]`
  - `_name_to_owner: Dict[str, TeamOwnerData]`
- [ ] Update `get_repos_for_owner()` to use dict lookup
- [ ] Add unit tests for dict-based lookup performance

### Phase 5: Update Tests

- [ ] Update `test_github_activity_fetching.py` with new model tests
- [ ] Update `test_github_activity_summary_service.py` for per-user repos
- [ ] Add integration tests for team owner integration
- [ ] Add tests for shared semaphore concurrency control

---

## 4. Test Stubs

### 4.1 Test ActivityFetchRequest Model

```python
# File: tests/test_github_activity_fetching.py

class TestActivityFetchRequest:
    """Tests for ActivityFetchRequest dataclass."""

    def test_create_with_repos(self):
        """Test creating request with repos list."""
        request = ActivityFetchRequest(
            github_user='xuyin_mstr',
            repos=['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
        )
        assert request.github_user == 'xuyin_mstr'
        assert request.repos == ['mstr-kiai/web-dossier', 'mstr-tech/Yati']
        assert request.cache_enabled is True  # Default

    def test_create_with_single_repo_in_list(self):
        """Test creating request with single repo in list."""
        request = ActivityFetchRequest(
            github_user='xuyin_mstr',
            repos=['mstr-kiai/web-dossier'],
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
        )
        assert request.repos == ['mstr-kiai/web-dossier']

    def test_validation_end_before_start(self):
        """Test validation rejects end_time before start_time."""
        with pytest.raises(ValueError, match="end_time .* must be >= start_time"):
            ActivityFetchRequest(
                github_user='xuyin_mstr',
                repos=['mstr-kiai/web-dossier'],
                start_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC')),
                end_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC'))
            )

    def test_validation_empty_repos(self):
        """Test validation requires non-empty repos list."""
        with pytest.raises(ValueError, match="'repos' must be a non-empty list"):
            ActivityFetchRequest(
                github_user='xuyin_mstr',
                repos=[],
                start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
                end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
            )

    def test_to_dict(self):
        """Test to_dict serialization."""
        request = ActivityFetchRequest(
            github_user='xuyin_mstr',
            repos=['mstr-kiai/web-dossier'],
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC')),
            cache_enabled=False
        )
        result = request.to_dict()
        assert result['github_user'] == 'xuyin_mstr'
        assert result['repos'] == ['mstr-kiai/web-dossier']
        assert result['cache_enabled'] is False
```

### 4.2 Test Team Owner Integration

```python
# File: tests/test_github_activity_summary_service.py

class TestTeamOwnerIntegration:
    """Tests for team owner repository lookup integration."""

    @pytest.fixture
    def mock_team_owner_service(self):
        """Create mock TeamOwnerService."""
        service = Mock(spec=TeamOwnerService)
        service.get_repos_for_owner.return_value = [
            'mstr-kiai/web-dossier',
            'mstr-tech/yati'
        ]
        return service

    def test_get_repos_for_user_returns_assigned_repos(
        self,
        mock_team_owner_service,
        github_activity_summary_service
    ):
        """Test _get_repos_for_user returns repos from team_owner.yaml."""
        github_activity_summary_service._team_owner_service = mock_team_owner_service

        repos = github_activity_summary_service._get_repos_for_user('xuyin_mstr')

        assert repos == ['mstr-kiai/web-dossier', 'mstr-tech/yati']
        mock_team_owner_service.get_repos_for_owner.assert_called_once_with('xuyin_mstr')

    def test_get_repos_for_user_fallback_to_default(
        self,
        mock_team_owner_service,
        mock_config_service,
        github_activity_summary_service
    ):
        """Test fallback to auto_approve.yaml when no repos assigned."""
        mock_team_owner_service.get_repos_for_owner.return_value = []
        mock_config_service.get_config.return_value = {
            'auto_approve_repos': ['fallback/repo']
        }
        github_activity_summary_service._team_owner_service = mock_team_owner_service
        github_activity_summary_service._config_service = mock_config_service

        repos = github_activity_summary_service._get_repos_for_user('unknown_user')

        assert repos == ['fallback/repo']
```

---

## 5. Sequence Diagram: Per-User Repository Resolution

```
┌─────────────────────┐     ┌──────────────────────┐     ┌────────────────────┐
│ GitHubActivity      │     │  TeamOwnerService    │     │  GitHubPRService   │
│ SummaryService      │     │                      │     │                    │
└─────────────────────┘     └──────────────────────┘     └────────────────────┘
         │                            │                            │
         │ summarize_activity_async() │                            │
         ├────────────────────────────┤                            │
         │                            │                            │
         │ For each github_user:      │                            │
         │                            │                            │
         │ get_repos_for_owner(user)  │                            │
         ├───────────────────────────>│                            │
         │                            │                            │
         │ ['repo1', 'repo2', ...]    │                            │
         │<───────────────────────────┤                            │
         │                            │                            │
         │         fetch_user_activity_async(user, [repo1, repo2]) │
         ├────────────────────────────────────────────────────────>│
         │                            │                            │
         │                            │   UserActivityData         │
         │<────────────────────────────────────────────────────────┤
         │                            │                            │
         │ Generate LLM summary...    │                            │
         │                            │                            │
```

---

## 6. Breaking Changes

### API Changes

| Change Type | Component                   | Current       | Proposed                          | Migration                                      |
| ----------- | --------------------------- | ------------- | --------------------------------- | ---------------------------------------------- |
| Signature   | `fetch_user_commits_async`  | 5 params      | `ActivityFetchRequest` object     | Wrap existing params in `ActivityFetchRequest` |
| Signature   | `fetch_user_prs_async`      | 5 params      | `ActivityFetchRequest` object     | Wrap existing params in `ActivityFetchRequest` |
| Signature   | `fetch_user_activity_async` | 7 params      | `ActivityFetchRequest` + 2 params | Wrap core params in `ActivityFetchRequest`     |
| Behavior    | `_resolve_request_params`   | Returns repos | Does not return repos             | Internal only                                  |

### Migration Guide

**Before (old API):**

```python
commits = await pr_service.fetch_user_commits_async(
    github_user='xuyin_mstr',
    repo='mstr-kiai/web-dossier',
    start_time=start,
    end_time=end,
    cache_enabled=True
)
```

**After (new API):**

```python
request = ActivityFetchRequest(
    github_user='xuyin_mstr',
    repos=['mstr-kiai/web-dossier'],
    start_time=start,
    end_time=end,
    cache_enabled=True
)
commits = await pr_service.fetch_user_commits_async(request)
```

---

## 7. Changelog

| Version | Date       | Changes                                                                                                                                                                                                                                                                                                             |
| ------- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.6     | 2026-01-11 | **Implementation Complete**: All changes implemented and tested. Added `ActivityFetchRequest` model to `models.py`, updated `GitHubPRService` methods to use new API, added `_get_repos_for_user()` to `GitHubActivitySummaryService`, updated `_resolve_request_params()` return type. All 30 unit tests passing.  |
| 1.5     | 2026-01-11 | **Semaphore Refactor**: Moved shared semaphore from per-call creation to service `__init__` level (`self._semaphore`) for global rate limiting. Simplified method signatures by removing `max_concurrent` and `semaphore` parameters from individual methods.                                                       |
| 1.4     | 2026-01-11 | **Review Fixes**: Incorporated design review findings: (1) Added O(1) lookup recommendation for `TeamOwnerService`, (2) Fixed semaphore overlap with shared semaphore pattern, (3) Added missing `max_concurrent` params, (4) Added parallel user processing with batch size, (5) Updated implementation checklist. |
| 1.3     | 2026-01-11 | **Enhancement**: Team Owner Integration & Parameter Simplification. Added `ActivityFetchRequest` model with `repos: List[str]`, per-user repository lookup via `TeamOwnerService.get_repos_for_owner()`. Breaking change: methods now require `ActivityFetchRequest` instead of individual parameters.              |

---

## 8. References

- [Team Owner Service README](../../../../team_owner/docs/README.md)
- [GitHub Activity Fetching Implementation](./01_IMPLEMENTATION_README.md)
- [LLM Activity Analysis Design](./02_LLM_ACTIVITY_ANALYSIS.md)
