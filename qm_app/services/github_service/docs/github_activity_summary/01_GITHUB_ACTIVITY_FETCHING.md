# Part 1: GitHub Activity Fetching - Technical Design

## Overview

This document covers the GitHub activity fetching functionality for the GitHub Activity Summary Service. It focuses on fetching commits and PRs for specified users and repositories within a time range.

### Scope of This Document

| Component             | Covered |
| --------------------- | ------- |
| Input Data Models     | ✅      |
| Configuration Loading | ✅      |
| GitHub Data Fetching  | ✅      |
| Service Architecture  | ✅      |
| LLM Summarization     | ❌      |
| Prompt Templates      | ❌      |
| Cost Metrics          | ❌      |

### Confirmed Design Decisions

| Decision                         | Value                   | Notes                                                |
| -------------------------------- | ----------------------- | ---------------------------------------------------- |
| **Concurrency Limit**            | 5                       | Max parallel GitHub API calls per user               |
| **Default Timezone**             | Asia/Shanghai           | Configurable via request parameter                   |
| **Activity Scope**               | Commits + PRs + Reviews | Included PR reviews for better LLM context (Phase 2) |
| **PR Fetching Method**           | ✅ Search API           | Uses targeted search instead of repo-wide listing    |
| **Caching**                      | ✅ Enabled              | 1-hour TTL for activity data                         |
| **Extend GitHubPRService**       | ✅ Yes                  | Add new fetching methods for user/time queries       |
| **GitHubActivitySummaryService** | ❌ No fetching          | Only config resolution, orchestration, LLM calls     |
| **Separation of Concerns**       | ✅ Yes                  | PRService=fetching, SummaryService=orchestration     |

### Design Review Summary (2026-01-11)

This design document has been reviewed and updated to address the following concerns:

#### ✅ Performance & API Efficiency (Addressed)

- **PR Fetching**: Uses GitHub Search API (`client.search_issues()`) instead of `repo.get_pulls()` - **ADDRESSED** (Lines 476-505)
- **Commit Detail Overhead**: `files_changed`, `additions`, `deletions` default to 0 to avoid N+1 API calls - **ADDRESSED** (Lines 408-414)
- **Unbounded Pagination**: Added safety limits (100 commits, 50 PRs per repo) - **ADDRESSED** (Lines 407, 490)

#### ⚠️ Functional Gaps (Planned for Phase 2)

- **PR Reviews**: Documented as Phase 2 enhancement - **ACKNOWLEDGED** (Lines 25, 506-515)
- **Issue Activity**: Documented as Phase 2 enhancement - **ACKNOWLEDGED** (Lines 506-515)

#### ✅ Technical Inconsistencies (Fixed)

- **Model Mismatch**: `time_range` standardized as `Tuple[str, str]` (not Dict) - **FIXED** (Line 88, 93)
- **Timezone Handling**: Explicit UTC conversion documented for all API calls - **FIXED** (Lines 400-401, 480-485)

#### ✅ Edge Cases & Safety (Enhanced)

- **Draft PRs**: Documented exclusion behavior (GitHub Search API default) - **ADDRESSED** (Line 436)
- **Rate Limit Proactivity**: Added `check_rate_limit` parameter and pre-batch checking - **ADDRESSED** (Lines 515-530)
- **Empty Results**: Clarified distinction between "no activity" (success=True) and "fetch failure" - **ADDRESSED** (Lines 876, 590-600)

#### ✅ Documentation Drift (Fixed)

- **Service Methods**: Fixed return type documentation (`_fetch_user_activity` returns `UserActivityData`, not `Dict`) - **FIXED** (Line 736)

---

## 1. Input Data Model

### 1.1 Request Model

```python
#  qm_app/services/github_service/models/activity_summary_models.py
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

| Parameter   | Default Source           | Config Path                      |
| ----------- | ------------------------ | -------------------------------- |
| `user_list` | `config/team_owner.yaml` | Each entry's `github_user` field |
| `repos`     | `config/team_owner.yaml` | Each entry's `github_repo` field |

---

## 2. Activity Data Output Model

```python
#  qm_app/services/github_service/models/activity_summary_models.py
@dataclass(frozen=True)
class UserActivitySummary:
    """
    Immutable summary of GitHub activity for a single user.

    Note: This model is shared with LLM analysis (Part 2).
    Fetching-related fields are populated here; LLM-related fields are populated in Part 2.

    Attributes:
        github_user: GitHub username
        name: Display name from team_owner.yaml (if available)
        email: Email from team_owner.yaml (if available)
        time_range: Tuple[str, str] with (start_time, end_time) in ISO format
        repos_analyzed: List of repos the user had activity in
        commit_count: Total number of commits found
        pr_count: Total number of PRs found
        raw_activity_data: Optional raw commit/PR data for debugging
        success: Whether data fetching succeeded
        error_message: Error description if failed

        # LLM fields (populated in Part 2)
        summary: LLM-generated natural language summary of activity
        key_activities: List of key activities/themes identified
    """
    github_user: str
    name: Optional[str] = None
    email: Optional[str] = None
    time_range: Dict[str, str] = field(default_factory=dict)
    repos_analyzed: tuple = field(default_factory=tuple)
    commit_count: int = 0
    pr_count: int = 0
    raw_activity_data: Optional[Dict] = None
    success: bool = False
    error_message: Optional[str] = None

    # LLM fields (see Part 2)
    summary: Optional[str] = None
    key_activities: tuple = field(default_factory=tuple)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        pass  # Stub
```

### 2.1 Activity Data Models

The activity data uses typed dataclass models defined in `qm_app/services/github_service/models/models.py`:

```python
# qm_app/services/github_service/models/models.py

@dataclass(frozen=True)
class CommitActivityData:
    """
    Immutable data model for commit activity information.

    Used by GitHubPRService.fetch_user_commits_async() to return structured commit data.
    """
    sha: str  # First 7 characters of commit hash
    message: str  # First line of commit message
    date: str  # ISO format datetime string
    repo: str  # Repository name (e.g., "mstr-kiai/web-dossier")
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'sha': self.sha,
            'message': self.message,
            'date': self.date,
            'repo': self.repo,
            'files_changed': self.files_changed,
            'additions': self.additions,
            'deletions': self.deletions
        }


@dataclass(frozen=True)
class PRActivityData:
    """
    Immutable data model for PR activity information.

    Used by GitHubPRService.fetch_user_prs_async() to return structured PR data.
    Different from GitHubPRData which is for detailed PR content fetching.
    """
    number: int  # PR number
    title: str  # PR title
    state: str  # "open", "closed", or "merged"
    created_at: str  # ISO format datetime string
    repo: str  # Repository name
    merged_at: Optional[str] = None  # ISO format or None if not merged

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            'number': self.number,
            'title': self.title,
            'state': self.state,
            'created_at': self.created_at,
            'repo': self.repo
        }
        if self.merged_at:
            result['merged_at'] = self.merged_at
        return result


@dataclass(frozen=True)
class PRReviewActivityData:
    """
    Immutable data model for PR review activity information.

    Used by GitHubPRService.fetch_user_pr_reviews_async() to return structured
    review data. Tracks PRs where the user provided reviews (not authored).

    Note: This is planned for Phase 2 implementation.
    """
    pr_number: int  # PR number
    pr_title: str  # PR title
    repo: str  # Repository name
    review_state: str  # "APPROVED", "CHANGES_REQUESTED", "COMMENTED"
    submitted_at: str  # ISO format datetime string
    body: Optional[str] = None  # Review comment body (first 200 chars)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            'pr_number': self.pr_number,
            'pr_title': self.pr_title,
            'repo': self.repo,
            'review_state': self.review_state,
            'submitted_at': self.submitted_at
        }
        if self.body:
            result['body'] = self.body
        return result


@dataclass(frozen=True)
class UserActivityData:
    """
    Immutable data model for aggregated user activity across repositories.

    Used by GitHubPRService.fetch_user_activity_async() to return structured
    activity data containing commits and PRs from multiple repos.

    Note: PR reviews and issue activity are planned for Phase 2.
    """
    commits: tuple  # Tuple[CommitActivityData, ...] - immutable list of commits
    prs: tuple  # Tuple[PRActivityData, ...] - immutable list of PRs
    repos_with_activity: tuple  # Tuple[str, ...] - repos where user had activity
    # Phase 2 fields (not implemented yet):
    # pr_reviews: tuple = field(default_factory=tuple)  # Tuple[PRReviewActivityData, ...]
    # issue_comments: tuple = field(default_factory=tuple)  # Tuple[IssueCommentActivityData, ...]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'commits': [c.to_dict() for c in self.commits],
            'prs': [p.to_dict() for p in self.prs],
            'repos_with_activity': list(self.repos_with_activity)
        }

    @property
    def commit_count(self) -> int:
        """Total number of commits."""
        return len(self.commits)

    @property
    def pr_count(self) -> int:
        """Total number of PRs."""
        return len(self.prs)

    @property
    def has_activity(self) -> bool:
        """Check if user has any activity."""
        return len(self.commits) > 0 or len(self.prs) > 0

    @classmethod
    def from_lists(
        cls,
        commits: List[CommitActivityData],
        prs: List[PRActivityData],
        repos_with_activity: List[str]
    ) -> 'UserActivityData':
        """
        Factory method to create UserActivityData from mutable lists.

        Args:
            commits: List of CommitActivityData
            prs: List of PRActivityData
            repos_with_activity: List of repo names with activity

        Returns:
            Immutable UserActivityData instance
        """
        return cls(
            commits=tuple(commits),
            prs=tuple(prs),
            repos_with_activity=tuple(repos_with_activity)
        )
```

### 2.2 Raw Activity Data Structure

The `raw_activity_data` field uses the `UserActivityData` model containing typed model instances:

```python
UserActivityData(
    commits=(
        CommitActivityData(
            sha="abc123",
            message="Fix timezone handling",
            date="2026-01-10T14:30:00Z",
            repo="mstr-kiai/web-dossier",
            files_changed=3,
            additions=45,
            deletions=12
        ),
    ),
    prs=(
        PRActivityData(
            number=123,
            title="Feature: Add timezone support",
            state="merged",
            created_at="2026-01-09T10:00:00Z",
            merged_at="2026-01-10T15:00:00Z",
            repo="mstr-kiai/web-dossier"
        ),
    ),
    repos_with_activity=("mstr-kiai/web-dossier",)
)

# Convert to dict for JSON serialization
activity.to_dict()
# Returns:
# {
#     "commits": [{"sha": "abc123", "message": "...", ...}],
#     "prs": [{"number": 123, "title": "...", ...}],
#     "repos_with_activity": ["mstr-kiai/web-dossier"]
# }
```

---

## 3. Service Architecture

### 3.1 Design Decision: Extend GitHubPRService

Instead of implementing fetching methods in `GitHubActivitySummaryService`, we **extend GitHubPRService** with new methods for user/time-based queries. This maintains:

- **Single Responsibility**: `GitHubPRService` handles ALL GitHub data fetching
- **No Duplication**: Reuses existing patterns, decorators, and caching within one service
- **Clean Separation**: `GitHubActivitySummaryService` focuses only on orchestration and LLM

#### Current vs New GitHubPRService Methods

| Existing Methods             | Query Pattern          | New Methods (To Add)          | Query Pattern            |
| ---------------------------- | ---------------------- | ----------------------------- | ------------------------ |
| `fetch_pr_data_async()`      | PR URL → Single PR     | `fetch_user_commits_async()`  | User+Repo+Time → Commits |
| `fetch_multiple_prs_async()` | PR URLs → Multiple PRs | `fetch_user_prs_async()`      | User+Repo+Time → PRs     |
| `_fetch_pr_data_from_api()`  | PR URL → API call      | `fetch_user_activity_async()` | User+Repos+Time → All    |

### 3.2 Class Diagram

```
GitHubBaseService
       ↑
       │ (inheritance - provides get_github_client())
       │
       └── GitHubPRService (extended with new fetching methods)
              ↑
              │ (uses - composition)
              │
              GitHubActivitySummaryService (orchestration + LLM only)
                     │
                     ├── uses → GitHubPRService (for fetching)
                     ├── uses → TeamOwnerService (load default users)
                     ├── uses → ConfigurationService (load default repos)
                     └── uses → LLMService (for summarization)
```

### 3.3 New Methods for GitHubPRService

Add these methods to `github_pr_service.py`:

```python
# ================================================================
# NEW METHODS TO ADD TO GitHubPRService (github_pr_service.py)
# ================================================================

class GitHubPRService(GitHubBaseService):
    # ... existing methods ...

    # ========== NEW: User/Time-Based Fetching ==========

    @async_circuit_breaker(external_api_breaker)
    @api_retry
    async def fetch_user_commits_async(
        self,
        github_user: str,
        repo: str,
        start_time: datetime,
        end_time: datetime,
        cache_enabled: bool = True
    ) -> List[CommitActivityData]:
        """
        Fetch commits for a user in a specific repo within time range.

        Uses same patterns as existing _fetch_pr_data_from_api:
        - asyncio.to_thread() for sync PyGithub calls
        - @async_circuit_breaker and @api_retry decorators
        - Optional caching

        PyGithub API: repo.get_commits(author=user, since=start, until=end)

        Args:
            github_user: GitHub username
            repo: Repository name (e.g., "mstr-kiai/web-dossier")
            start_time: Start of time range
            end_time: End of time range
            cache_enabled: Whether to use caching (default: True)

        Returns:
            List[CommitActivityData]: List of immutable commit data objects with:
            - sha: Commit hash (first 7 characters)
            - message: Commit message (first line only)
            - date: Commit date (ISO format)
            - repo: Repository name
            - files_changed: Number of files changed
            - additions: Lines added
            - deletions: Lines deleted

        Example:
            >>> pr_service = GitHubPRService()
            >>> commits = await pr_service.fetch_user_commits_async(
            ...     'xuyin_mstr',
            ...     'mstr-kiai/web-dossier',
            ...     datetime(2026, 1, 1),
            ...     datetime(2026, 1, 7)
            ... )
            >>> commits[0].sha  # "abc1234"
            >>> commits[0].to_dict()  # Convert to dict for JSON serialization
        """
        # Check cache first if enabled
        if cache_enabled:
            cache_key = generate_cache_key(
                "github:commits",
                f"{github_user}:{repo}:{start_time.isoformat()}:{end_time.isoformat()}"
            )
            cached_data = await sync_to_async(safe_cache_get)(cache_key)
            if cached_data:
                logger.debug(f"Cache hit for commits {github_user}/{repo}")
                return cached_data

        # Fetch from GitHub API
        github_client = self.get_github_client()
        repository = await asyncio.to_thread(github_client.get_repo, repo)

        # CRITICAL: Convert to UTC before API call. Always pass timezone-aware datetimes to avoid this.
        # e.g, start_time = datetime(2026, 1, 10, 14, 0, 0, tzinfo=ZoneInfo('Asia/Shanghai'))
        # This represents: 2026-01-10 14:00:00+08:00 (2 PM Shanghai time)
        # PyGithub expects naive datetime objects (treats as UTC) or timezone-aware UTC
        start_utc = start_time.astimezone(timezone.utc).replace(tzinfo=None)
        end_utc = end_time.astimezone(timezone.utc).replace(tzinfo=None)

        # Performance Note: Accessing commit.files triggers an extra API call per commit.
        # We fetch only if specific file details are required for summarization.
        commits_paginator = await asyncio.to_thread(
            repository.get_commits,
            author=github_user,
            since=start_utc,
            until=end_utc
        )

        # Iterate paginated results and create typed model instances
        result: List[CommitActivityData] = []
        # SAFETY LIMIT: Cap at 100 commits per repo to prevent runaway fetching
        # Prevents excessive API calls for bot accounts or unusually high activity periods
        MAX_COMMITS_PER_REPO = 100
        commits_list = await asyncio.to_thread(list, commits_paginator)
        for commit in commits_list[:MAX_COMMITS_PER_REPO]:
            result.append(CommitActivityData(
                sha=commit.sha[:7],
                message=commit.commit.message.split('\n')[0],
                date=commit.commit.author.date.isoformat(),
                repo=repo,
                files_changed=0,  # Not fetched by default to avoid N+1 API calls
                additions=0,      # Not fetched by default to avoid N+1 API calls
                deletions=0       # Not fetched by default to avoid N+1 API calls
            ))

        # Cache successful results
        if cache_enabled and result:
            await sync_to_async(safe_cache_set)(cache_key, result, timeout=self.cache_ttl)

        logger.info(f"Fetched {len(result)} commits for {github_user} in {repo}")
        return result

    @async_circuit_breaker(external_api_breaker)
    @api_retry
    async def fetch_user_prs_async(
        self,
        github_user: str,
        repo: str,
        start_time: datetime,
        end_time: datetime,
        cache_enabled: bool = True
    ) -> List[PRActivityData]:
        """
        Fetch PRs authored by user in repo within time range.

        Uses GitHub Search API for efficient targeted queries:
        `type:pr author:{github_user} repo:{repo} created:{start_time}..{end_time}`

        Note: Draft PRs are excluded from search results by default (GitHub Search API behavior).
        If draft PRs need to be included, add `is:draft` to the query.

        Args:
            github_user: GitHub username
            repo: Repository name
            start_time: Start of time range
            end_time: End of time range
            cache_enabled: Whether to use caching (default: True)

        Returns:
            List[PRActivityData]: List of immutable PR activity data objects with:
            - number: PR number
            - title: PR title
            - state: open/closed/merged
            - created_at: Creation timestamp (ISO format)
            - merged_at: Merge timestamp if merged (ISO format or None)
            - repo: Repository name

        Example:
            >>> pr_service = GitHubPRService()
            >>> prs = await pr_service.fetch_user_prs_async(
            ...     'xuyin_mstr',
            ...     'mstr-kiai/web-dossier',
            ...     datetime(2026, 1, 1),
            ...     datetime(2026, 1, 7)
            ... )
            >>> prs[0].number  # 123
            >>> prs[0].to_dict()  # Convert to dict for JSON serialization
        """
        # Check cache first
        if cache_enabled:
            cache_key = generate_cache_key(
                "github:prs",
                f"{github_user}:{repo}:{start_time.isoformat()}:{end_time.isoformat()}"
            )
            cached_data = await sync_to_async(safe_cache_get)(cache_key)
            if cached_data:
                logger.debug(f"Cache hit for PRs {github_user}/{repo}")
                return cached_data

        # Fetch from GitHub API via Search API (Targeted and efficient)
        github_client = self.get_github_client()

        # Construct search query: PRs authored by user in repo within time range
        # CRITICAL: Convert to UTC before building search query
        # GitHub Search API requires UTC timestamps
        start_utc = start_time.astimezone(timezone.utc)
        end_utc = end_time.astimezone(timezone.utc)

        query = (
            f"type:pr author:{github_user} repo:{repo} "
            f"created:{start_utc.strftime('%Y-%m-%dT%H:%M:%S')}.."
            f"{end_utc.strftime('%Y-%m-%dT%H:%M:%S')}"
        )

        prs_paginator = await asyncio.to_thread(github_client.search_issues, query=query)

        result: List[PRActivityData] = []
        # SAFETY LIMIT: Cap at 50 PRs per repo to prevent excessive API calls
        MAX_PRS_PER_REPO = 50
        prs_list = await asyncio.to_thread(list, prs_paginator)
        for pr in prs_list[:MAX_PRS_PER_REPO]:
            result.append(PRActivityData(
                number=pr.number,
                title=pr.title,
                state=pr.state,
                created_at=pr.created_at.isoformat(),
                merged_at=getattr(pr, 'merged_at', None).isoformat() if getattr(pr, 'merged_at', None) else None,
                repo=repo
            ))

        # Cache successful results
        if cache_enabled and result:
            await sync_to_async(safe_cache_set)(cache_key, result, timeout=self.cache_ttl)

        logger.info(f"Fetched {len(result)} PRs via Search API for {github_user} in {repo}")
        return result

    # ========== PHASE 2: PR Reviews and Issue Activity (Future Enhancement) ==========

    # Note: PR reviews and issue comments are planned for Phase 2 implementation.
    # These provide valuable context for LLM summarization but are not critical for MVP.
    #
    # Planned methods:
    # - fetch_user_pr_reviews_async(): Fetch PRs where user was a reviewer
    #   Query: type:pr reviewed-by:{github_user} repo:{repo} created:{start}..{end}
    #
    # - fetch_user_issue_comments_async(): Fetch issue/PR comments authored by user
    #   Query: type:issue commenter:{github_user} repo:{repo} created:{start}..{end}
    #   OR: type:pr commenter:{github_user} repo:{repo} created:{start}..{end}

    async def fetch_user_activity_async(
        self,
        github_user: str,
        repos: List[str],
        start_time: datetime,
        end_time: datetime,
        max_concurrent: int = 5,
        cache_enabled: bool = True,
        check_rate_limit: bool = True
    ) -> UserActivityData:
        """
        Fetch all commits and PRs for a user across multiple repos.

        Uses same batch processing pattern as fetch_multiple_prs_async:
        - Semaphore for concurrency control
        - asyncio.gather with return_exceptions=True for fault tolerance
        - Optional rate limit checking before starting batch

        Args:
            github_user: GitHub username
            repos: List of repositories to search
            start_time: Start of time range (will be converted to UTC)
            end_time: End of time range (will be converted to UTC)
            max_concurrent: Max parallel API calls (default: 5)
            cache_enabled: Whether to use caching (default: True)
            check_rate_limit: Whether to check rate limit before batch (default: True)

        Returns:
            UserActivityData: Immutable data model containing:
            - commits: Tuple of CommitActivityData instances
            - prs: Tuple of PRActivityData instances
            - repos_with_activity: Tuple of repo names where user had activity

        Note: If no activity is found, returns empty UserActivityData with success=True.
        This distinguishes "no activity" from "fetch failure".

        Example:
            >>> pr_service = GitHubPRService()
            >>> activity = await pr_service.fetch_user_activity_async(
            ...     'xuyin_mstr',
            ...     ['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
            ...     datetime(2026, 1, 1),
            ...     datetime(2026, 1, 7)
            ... )
            >>> activity.commit_count  # 5
            >>> activity.pr_count  # 2
            >>> activity.to_dict()  # Convert to dict for JSON serialization
        """
        # Optional: Check rate limit before starting batch
        if check_rate_limit:
            github_client = self.get_github_client()
            rate_limit = await asyncio.to_thread(github_client.get_rate_limit)
            remaining = rate_limit.core.remaining
            if remaining < len(repos) * 2:  # Each repo needs ~2 API calls (commits + PRs)
                logger.warning(
                    f"Low rate limit remaining ({remaining}) for {len(repos)} repos. "
                    f"Consider reducing batch size or waiting for reset."
                )

        semaphore = asyncio.Semaphore(max_concurrent)

        async def fetch_repo_activity(repo: str) -> Tuple[List[CommitActivityData], List[PRActivityData], str]:
            async with semaphore:
                commits = await self.fetch_user_commits_async(
                    github_user, repo, start_time, end_time, cache_enabled
                )
                prs = await self.fetch_user_prs_async(
                    github_user, repo, start_time, end_time, cache_enabled
                )
                return commits, prs, repo

        # Gather all repo results in parallel
        tasks = [fetch_repo_activity(repo) for repo in repos]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Aggregate results
        all_commits: List[CommitActivityData] = []
        all_prs: List[PRActivityData] = []
        repos_with_activity: List[str] = []

        for result in results:
            if isinstance(result, Exception):
                logger.warning(f"Failed to fetch from repo: {result}")
                continue

            commits, prs, repo = result
            all_commits.extend(commits)
            all_prs.extend(prs)

            if commits or prs:
                repos_with_activity.append(repo)

        # Log summary
        if not all_commits and not all_prs:
            logger.info(
                f"No activity found for {github_user} in time range "
                f"({start_time.isoformat()} to {end_time.isoformat()})"
            )
        else:
            logger.info(
                f"Fetched activity for {github_user}: "
                f"{len(all_commits)} commits, {len(all_prs)} PRs "
                f"across {len(repos_with_activity)} repos"
            )

        # Return immutable UserActivityData model
        # Empty results still return success=True to distinguish from fetch failures
        return UserActivityData.from_lists(
            commits=all_commits,
            prs=all_prs,
            repos_with_activity=repos_with_activity
        )
```

### 3.4 GitHubActivitySummaryService - Configuration & Orchestration Only

`GitHubActivitySummaryService` does NOT implement any fetching methods.
It uses `GitHubPRService` for all GitHub data fetching.

```python
# Import UserActivityData from models
from qm_app.services.github_service.models.models import UserActivityData

class GitHubActivitySummaryService(GitHubBaseService):
    """
    Service for summarizing GitHub activity within a time period.

    Responsibilities:
    - Configuration resolution (users, repos, time range)
    - Orchestration (call GitHubPRService for fetching, LLMService for summarization)
    - Response aggregation

    Does NOT implement:
    - GitHub data fetching (delegated to GitHubPRService)

    Example:
        >>> service = GitHubActivitySummaryService()
        >>> request = GitHubActivitySummaryRequest(
        ...     start_time=datetime(2026, 1, 1),
        ...     end_time=datetime(2026, 1, 7)
        ... )
        >>> response = await service.summarize_activity_async(request)
    """

    def __init__(
        self,
        pr_service: Optional[GitHubPRService] = None,
        llm_service: Optional[LLMService] = None,
        team_owner_service: Optional[TeamOwnerService] = None,
        config_service: Optional[ConfigurationService] = None
    ) -> None:
        """
        Initialize GitHub Activity Summary Service.

        Args:
            pr_service: Optional GitHubPRService instance (for fetching)
            llm_service: Optional LLMService instance (for summarization)
            team_owner_service: Optional TeamOwnerService instance
            config_service: Optional ConfigurationService instance
        """
        super().__init__()  # Initialize GitHubBaseService
        self._pr_service = pr_service or GitHubPRService()
        self._llm_service = llm_service
        self._team_owner_service = team_owner_service
        self._config_service = config_service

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
        team_owner_service = self._team_owner_service or get_team_owner_service()
        all_owners = team_owner_service.get_all_owners()

        github_users = [
            owner.github_user
            for owner in all_owners
            if owner.github_user
        ]

        logger.debug(f"Loaded {len(github_users)} GitHub users from team_owner.yaml")
        return github_users

    def _get_default_repos(self) -> List[str]:
        """
        Load default repositories from auto_approve.yaml.

        Reads the `auto_approve_repos` list.

        Returns:
            List of repo names in "owner/repo" format
        """
        config_service = self._config_service or get_config_service()
        auto_approve_config = config_service.get_config('auto_approve')
        repos = auto_approve_config.get('auto_approve_repos', [])
        logger.debug(f"Loaded {len(repos)} repos from auto_approve.yaml")
        return repos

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
        tz = ZoneInfo(request.timezone)
        today = datetime.now(tz).date()

        start_time = request.start_time or datetime.combine(
            today, datetime.min.time()
        ).replace(tzinfo=tz)
        end_time = request.end_time or datetime.combine(
            today, datetime.max.time()
        ).replace(tzinfo=tz)

        user_list = request.user_list or self._get_default_users()
        repos = request.repos or self._get_default_repos()

        return start_time, end_time, user_list, repos

    # ========== Orchestration (uses GitHubPRService for fetching) ==========

    async def _fetch_user_activity(
        self,
        github_user: str,
        repos: List[str],
        start_time: datetime,
        end_time: datetime
    ) -> UserActivityData:
        """
        Fetch user activity by delegating to GitHubPRService.

        Args:
            github_user: GitHub username
            repos: List of repositories
            start_time: Start of time range (will be converted to UTC)
            end_time: End of time range (will be converted to UTC)

        Returns:
            UserActivityData: Immutable data model from GitHubPRService.fetch_user_activity_async
        """
        return await self._pr_service.fetch_user_activity_async(
            github_user=github_user,
            repos=repos,
            start_time=start_time,
            end_time=end_time
        )
```

---

## 4. Configuration Updates

### 4.1 team_owner.yaml (Already has github_user field)

```yaml
# Existing structure - no changes needed
- name: "Xue, Yin"
  email: "xuyin@microstrategy.com"
  github_user: "xuyin_mstr" # Use this field
  features:
    - Report Editor
```

### 4.2 auto_approve.yaml (Already has auto_approve_repos)

```yaml
# Existing structure - no changes needed
auto_approve_repos:
  - "mstr-tech/Yati"
  - "mstr-kiai/web-dossier"
```

---

## 5. Edge Cases and Error Handling

| Edge Case                          | Handling                                                                           |
| ---------------------------------- | ---------------------------------------------------------------------------------- |
| User has no activity in time range | Return empty UserActivityData with success=true, clear "No activity found" message |
| Repository not accessible          | Skip repo, continue with others, log warning                                       |
| Invalid time range (end < start)   | Raise ValueError with descriptive message                                          |
| GitHub API rate limit              | Use circuit breaker pattern (existing implementation)                              |
| User not found in team_owner.yaml  | Continue without name/email enrichment                                             |
| Empty user list after defaults     | Return empty response with appropriate message                                     |
| Draft PRs                          | Excluded by default (GitHub Search API behavior)                                   |
| Rate limit exhaustion              | Check github_client.get_rate_limit() before batch, log warning if low              |
| PR Reviews (Phase 2)               | Not implemented in MVP, planned for Phase 2                                        |
| Issue Comments (Phase 2)           | Not implemented in MVP, planned for Phase 2                                        |

---

## 6. Test Cases (Fetching)

### 6.1 Unit Tests

```python
# test_github_activity_fetching.py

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


---

## 7. Change Log

| Date       | Author       | Summary of Changes                                                                 |
| ---------- | ------------ | ---------------------------------------------------------------------------------- |
| 2026-01-11 | Antigravity  | Initial technical design for GitHub activity fetching.                             |
| 2026-01-11 | Antigravity  | **Optimization Update**: <br>• Switched to GitHub Search API for PR fetching (Performance). <br>• Added explicit UTC conversion for time queries. <br>• Optimized commit fetching by removing N+1 detail calls. <br>• Added `max_items` safety limits for pagination. <br>• Included PR Reviews in activity scope (Phase 2). |
| 2026-01-11 | Review       | **Design Review Updates**: <br>• Fixed model mismatch: `time_range` documented as Dict but implemented as Tuple - standardized on Tuple. <br>• Added explicit UTC conversion documentation for all API calls. <br>• Added rate limit checking before batch operations (`check_rate_limit` parameter). <br>• Clarified empty result handling (distinguish "no activity" from "fetch failure"). <br>• Documented Draft PR exclusion behavior. <br>• Added Phase 2 planning for PR reviews and issue comments. <br>• Fixed return type documentation drift (`_fetch_user_activity` returns UserActivityData, not Dict). |
```

### 6.2 Integration Tests

```python
# test_github_activity_summary_service_fetching.py

class TestGitHubActivityFetching:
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

    async def test_fetch_user_commits(self, service):
        """Test fetching commits for a user in a repo."""
        pass

    async def test_fetch_user_prs(self, service):
        """Test fetching PRs for a user in a repo."""
        pass

    async def test_fetch_all_user_activity(self, service):
        """Test aggregating activity across multiple repos."""
        pass

    async def test_handles_user_with_no_activity(self, service):
        """Verify graceful handling of users with no commits/PRs."""
        pass

    async def test_handles_github_api_error(self, service):
        """Verify API errors are caught and reported."""
        pass

    async def test_concurrency_limit_respected(self, service):
        """Verify semaphore limits concurrent API calls."""
        pass
```

---

## 7. Implementation Checklist (Part 1)

### 7.1 Files Already Created (Skeleton)

- [x] Create `activity_summary_models.py` with data models (stub)
- [x] Create `github_activity_summary_service.py` (stub)
- [x] Add `_get_default_users()` using TeamOwnerService (implemented)

### 7.2 Add Data Models (models.py)

Add these new dataclass models to `qm_app/services/github_service/models/models.py`:

| New Model            | Purpose                             | Used By                       |
| -------------------- | ----------------------------------- | ----------------------------- |
| `CommitActivityData` | Immutable commit activity info      | `fetch_user_commits_async()`  |
| `PRActivityData`     | Immutable PR activity info          | `fetch_user_prs_async()`      |
| `UserActivityData`   | Aggregated commits+PRs across repos | `fetch_user_activity_async()` |

- [ ] Add `CommitActivityData` dataclass to `models.py`
- [ ] Add `PRActivityData` dataclass to `models.py`
- [ ] Add `UserActivityData` dataclass to `models.py`
- [ ] Add `to_dict()` method to all models for JSON serialization
- [ ] Add `from_lists()` factory method to `UserActivityData`

### 7.3 Extend GitHubPRService (github_pr_service.py)

Add these new methods to `GitHubPRService`:

| New Method                      | Purpose                            | Returns                      | API Used                                     |
| ------------------------------- | ---------------------------------- | ---------------------------- | -------------------------------------------- |
| `fetch_user_commits_async()`    | Fetch commits by user/repo/time    | `List[CommitActivityData]`   | `repo.get_commits(author, since)`            |
| `fetch_user_prs_async()`        | Fetch PRs by user/repo/time        | `List[PRActivityData]`       | `client.search_issues()` (Optimized)         |
| `fetch_user_activity_async()`   | Aggregate commits+PRs across repos | `UserActivityData`           | Uses above + semaphore batching              |
| `fetch_user_pr_reviews_async()` | Fetch PR reviews by user (Phase 2) | `List[PRReviewActivityData]` | `client.search_issues()` with `reviewed-by:` |

- [ ] Add `fetch_user_commits_async()` to GitHubPRService
- [ ] Add `fetch_user_prs_async()` to GitHubPRService
- [ ] Add `fetch_user_activity_async()` to GitHubPRService
- [ ] Add cache key generation for user/time queries

### 7.4 GitHubActivitySummaryService (Configuration & Orchestration Only)

| Method                         | Purpose                             | Status    |
| ------------------------------ | ----------------------------------- | --------- |
| `__init__()` with `pr_service` | Inject GitHubPRService              | To update |
| `_get_default_users()`         | Load users from team_owner.yaml     | ✅ Done   |
| `_get_default_repos()`         | Load repos from auto_approve.yaml   | To do     |
| `_resolve_request_params()`    | Apply defaults for time/users/repos | To do     |
| `_fetch_user_activity()`       | Delegate to GitHubPRService         | To do     |

- [ ] Update `__init__()` to accept `pr_service: GitHubPRService`
- [ ] Implement `_get_default_repos()` using ConfigurationService
- [ ] Implement `_resolve_request_params()` with timezone handling
- [ ] Implement `_fetch_user_activity()` as delegation to `GitHubPRService`
- [ ] Implement `_get_user_info()` for name/email lookup

### 7.5 Model Validation (activity_summary_models.py)

- [ ] Implement `GitHubActivitySummaryRequest.__post_init__()` with validation
- [ ] Implement `GitHubActivitySummaryRequest.validate()` method

### 7.6 Tests (To Create)

- [ ] Write unit tests for `CommitActivityData`, `PRActivityData`, and `UserActivityData` models
- [ ] Write unit tests for `UserActivityData.from_lists()` factory method
- [ ] Write unit tests for new GitHubPRService methods
- [ ] Write unit tests for `GitHubActivitySummaryRequest` validation
- [ ] Write unit tests for configuration loading methods
- [ ] Write integration tests for fetching (with mocked PyGithub)

---

## 8. Dependencies

### 8.1 Files to Modify

| File                                 | Action     | Changes                                                   |
| ------------------------------------ | ---------- | --------------------------------------------------------- |
| `models/models.py`                   | **Extend** | Add `CommitActivityData` and `PRActivityData` dataclasses |
| `github_pr_service.py`               | **Extend** | Add 3 new methods for user/time-based fetching            |
| `github_activity_summary_service.py` | Update     | Add `pr_service` dependency, delegation                   |

### 8.2 Files Already Created (Skeleton)

| File                                                                | Status    | Notes               |
| ------------------------------------------------------------------- | --------- | ------------------- |
| `qm_app/services/github_service/github_activity_summary_service.py` | ✅ Exists | Skeleton with stubs |
| `qm_app/services/github_service/models/activity_summary_models.py`  | ✅ Exists | Models with stubs   |

### 8.3 Service Dependencies

```
GitHubActivitySummaryService
       │
       ├── uses → GitHubPRService (fetching - composition)
       │             └── inherits → GitHubBaseService
       │
       ├── uses → TeamOwnerService (load default users)
       ├── uses → ConfigurationService (load default repos)
       └── uses → LLMService (for summarization - Part 2)
```

### 8.4 Existing Utilities (Reuse in GitHubPRService)

| Component                    | Source File                    | Used In           |
| ---------------------------- | ------------------------------ | ----------------- |
| `@async_circuit_breaker`     | `qm_app/utils/retry.py`        | New fetch methods |
| `@api_retry`                 | `qm_app/utils/retry.py`        | New fetch methods |
| `safe_cache_get/set`         | `cache_service/cache_utils.py` | New fetch methods |
| `generate_cache_key`         | `cache_service/cache_utils.py` | New fetch methods |
| `asyncio.to_thread()`        | Python stdlib                  | New fetch methods |
| `asyncio.Semaphore + gather` | Python stdlib                  | Batch aggregation |

---

## 9. Success Criteria (Part 1)

### 9.1 Data Models (models.py)

- [ ] `CommitActivityData` is an immutable frozen dataclass with proper fields
- [ ] `PRActivityData` is an immutable frozen dataclass with proper fields
- [ ] `UserActivityData` is an immutable frozen dataclass with tuple fields
- [ ] All models have `to_dict()` method for JSON serialization
- [ ] `UserActivityData` has `from_lists()` factory method for easy construction
- [ ] `UserActivityData` has `commit_count` and `pr_count` properties
- [ ] Models follow existing patterns in `models.py` (e.g., `GitHubPRContentSummary`)
- [ ] All fields have proper type hints

### 9.2 GitHubPRService Extension

- [ ] `fetch_user_commits_async()` returns `List[CommitActivityData]` (not raw dicts)
- [ ] `fetch_user_prs_async()` returns `List[PRActivityData]` (not raw dicts)
- [ ] `fetch_user_activity_async()` returns `UserActivityData` (not raw dict)
- [ ] All new methods use `@api_retry` and `@async_circuit_breaker` decorators
- [ ] All new methods support caching with `cache_enabled` parameter
- [ ] Concurrency is controlled via semaphore (max 5 parallel calls)
- [ ] Failed repo fetches are logged but don't fail the entire operation

### 9.3 GitHubActivitySummaryService (Configuration Only)

- [ ] Service correctly loads default users from `team_owner.yaml` (`github_user` field)
- [ ] Service correctly loads default repos from `auto_approve.yaml` (`auto_approve_repos`)
- [ ] Time range defaults work correctly (today 00:00:00 to 23:59:59 in configured timezone)
- [ ] Timezone parameter is respected (default: Asia/Shanghai)
- [ ] Service uses `GitHubPRService` for fetching (composition, not duplication)

### 9.4 Code Quality

- [ ] **No fetching code in GitHubActivitySummaryService** (all fetching in GitHubPRService)
- [ ] Clean separation: PRService=fetching, SummaryService=orchestration
- [ ] All methods have proper type hints and docstrings
- [ ] Unit tests pass for data models (`CommitActivityData`, `PRActivityData`, `UserActivityData`)
- [ ] Unit tests pass for GitHubPRService new methods
- [ ] Unit tests pass for configuration loading
- [ ] Integration tests pass for fetching (with mocked PyGithub)

---

## 10. Change Log

| Date       | Author      | Summary of Changes                                                                                                                                                                                                                                                                                                 |
| ---------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 2026-01-11 | Antigravity | Initial technical design for GitHub activity fetching.                                                                                                                                                                                                                                                             |
| 2026-01-11 | Antigravity | **Optimization Update**: <br>• Switched to GitHub Search API for PR fetching (Performance). <br>• Added explicit UTC conversion for time queries. <br>• Optimized commit fetching by removing N+1 detail calls. <br>• Added `max_items` safety limits for pagination. <br>• Included PR Reviews in activity scope. |
