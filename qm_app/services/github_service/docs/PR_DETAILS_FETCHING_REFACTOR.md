# Refactoring Plan: Enhanced PR Details Fetching

This document outlines the plan to refactor the `GitHubPRService` to retrieve detailed code updates (patches) and commit history for a Pull Request, providing richer context for LLM agents.

---

## 1. Model Enhancements (`qm_app/services/github_service/models/models.py`)

Update the `GitHubPRData` Pydantic model to include fields for detailed results:

- **`file_details: Optional[List[FileChangeData]]`**: To store structured file changes including filename, additions, deletions, and the patch (diff) content.
- **`commits: Optional[List[CommitActivityData]]`**: To store the history of commits associated with the PR.
- **Use `FileChangesFetchConfig`**: Ensure this existing configuration model is utilized to control the depth of data retrieval (e.g., max files, max preview lines).

---

## 2. Service Refactoring (`qm_app/services/github_service/github_pr_service.py`)

### A. Centralize Single PR Fetching

Refactor `_fetch_pr_data_from_api` to handle the expanded data scope:

1.  **Fetch PR Metadata**: Continue using `repository.get_pull(pr_number)`.
2.  **Fetch Commits**: Call `pr.get_commits()` and map results to `CommitActivityData`.
3.  **Fetch Detailed Files**: Delegate to `_fetch_pr_file_changes_async` to retrieve patches and line-level changes.
4.  **Parameter Injection**: Accept an optional `FileChangesFetchConfig` in public methods to make detailed fetching configurable.

### B. Safety Limits

> **CRITICAL**: Define explicit safety limits to prevent runaway fetching.

```python
# Safety limits for PR detail fetching
MAX_COMMITS_PER_PR = 50      # Cap commits fetched per PR to prevent excessive API calls , should be added to FileChangesFetchConfig
MAX_FILES_PER_PR = 100       # Already exists in FileChangesFetchConfig
MAX_PATCH_SIZE_BYTES = 50000 # Skip large patches to avoid memory issues, should be added to FileChangesFetchConfig
```

**Rationale**: PRs with extensive history (merge commits, rebases) can have hundreds of commits. Without a cap, this could exhaust API rate limits and LLM context windows.

### C. New/Updated Private Helpers

- **`_fetch_pr_commits_async(pr_object, max_commits=MAX_COMMITS_PER_PR)`**: Create a new helper to iterate through `pr.get_commits()` and map them to the unified `CommitActivityData` model. Must respect the safety limit.
- **Optimize `_fetch_pr_file_changes_async`**: Ensure it is utilized as the primary engine for fetching file details within the PR fetch flow.

---

## 3. Logic Flow Update

The internal execution order within `_fetch_pr_data_from_api` will be:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          _fetch_pr_data_from_api                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │ STAGE 1 (Sequential): Get PR Object                                │ │
│  │ • repository.get_pull(pr_number) via asyncio.to_thread            │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                    │                                     │
│                                    ▼                                     │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │ STAGE 1.5 (Conditional): Author Filtering Check                    │ │
│  │ • config.should_include_author(pr_object.user.login)              │ │
│  │                                                                    │ │
│  │  ┌─────────────────────┐                                           │ │
│  │  │ should_include_author                                           │ │
│  │  │ returns False?      │───► EARLY EXIT: Return minimal            │ │
│  │  │                     │     GitHubPRData with excluded=True       │ │
│  │  └─────────┬───────────┘     (commits=None, file_details=None)     │ │
│  │            │ True                                                   │ │
│  │            ▼                                                        │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                    │                                     │
│                                    ▼                                     │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │ STAGE 2 (Parallel): Fetch Details via asyncio.gather              │ │
│  │ • Only executed if author is NOT excluded                         │ │
│  │                                                                    │ │
│  │  ┌─────────────────────────┐    ┌─────────────────────────┐       │ │
│  │  │ _fetch_pr_commits_async │    │ _fetch_pr_file_changes  │       │ │
│  │  │ • Limited to 50 commits │    │ • Uses FileChangesFetch │       │ │
│  │  │ • Maps to CommitData    │    │   Config for filtering  │       │ │
│  │  └─────────────────────────┘    └─────────────────────────┘       │ │
│  │                                                                    │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                    │                                     │
│                                    ▼                                     │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │ STAGE 3 (Aggregation): Construct GitHubPRData                      │ │
│  │ • Populate commits: List[CommitActivityData]                       │ │
│  │ • Populate file_details: List[FileChangeData]                      │ │
│  │ • Handle partial failures gracefully                               │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 3.0.1 Early Exit Behavior

When `should_include_author()` returns `False`, the method returns immediately with:

| Field | Value | Rationale |
|:------|:------|:----------|
| `number` | PR number | Preserve identifier for logging/tracking |
| `author` | PR author login | Preserve for reporting why it was excluded |
| `excluded` | `True` | **New field** to indicate exclusion reason |
| `commits` | `None` | Not fetched |
| `file_details` | `None` | Not fetched |
| Other metadata | Minimal | Only `number`, `title`, `state` from PR object |

**Benefit**: Avoids 2+ API calls (commits + files) per excluded PR, significantly reducing rate limit consumption for repositories with many bot-authored PRs.

### 3.1 Full Implementation Example

```python
async def _fetch_pr_data_from_api(
    self,
    owner: str,
    repo: str,
    pr_number: int,
    file_changes_config: Optional[FileChangesFetchConfig] = None,
) -> GitHubPRData:
    """
    Fetch complete PR data including metadata, commits, and file changes.
    
    Uses parallel fetching for commits and file changes to minimize latency.
    Handles partial failures gracefully - if commits fail, file_details may still succeed.
    Applies author filtering early to avoid unnecessary API calls.
    """
    config = file_changes_config or FileChangesFetchConfig()
    
    # Stage 1: Get PR object (required for subsequent calls)
    async with self._semaphore:
        repository = await self._get_repository_async(owner, repo)
        pr_object = await asyncio.to_thread(repository.get_pull, pr_number)
    
    # Stage 1.5: Author filtering check (early exit for excluded authors)
    pr_author = pr_object.user.login if pr_object.user else None
    if not config.should_include_author(pr_author):
        logger.debug(f"PR #{pr_number} excluded: author '{pr_author}' in exclude list")
        return GitHubPRData(
            number=pr_object.number,
            title=pr_object.title,
            body=pr_object.body,
            state=pr_object.state,
            author=pr_author,
            excluded=True,  # New field indicating exclusion
            commits=None,   # Not fetched
            file_details=None,  # Not fetched
        )
    
    # Stage 2: Parallel fetch with error isolation (only for included authors)
    commits_result, files_result = await asyncio.gather(
        self._fetch_pr_commits_async(pr_object, config),
        self._fetch_pr_file_changes_async(pr_object, config),
        return_exceptions=True  # Don't fail fast - allow partial success
    )
    
    # Stage 3: Aggregate results with graceful degradation
    commits = _extract_or_log_error(commits_result, "commits", pr_number)
    file_details = _extract_or_log_error(files_result, "file_details", pr_number)
    
    return GitHubPRData(
        number=pr_object.number,
        title=pr_object.title,
        body=pr_object.body,
        state=pr_object.state,
        author=pr_author,
        excluded=False,
        commits=commits,
        file_details=file_details,
        # ... other fields
    )


def _extract_or_log_error(
    result: Union[List, Exception], 
    field_name: str, 
    pr_number: int
) -> Optional[List]:
    """Extract result or log error and return None for graceful degradation."""
    if isinstance(result, Exception):
        logger.warning(
            f"Failed to fetch {field_name} for PR #{pr_number}: {result}"
        )
        return None
    return result
```

---

## 4. Error Handling & Partial Failure Behavior

> **MODERATE**: Define explicit behavior when one parallel fetch fails but another succeeds.

### 4.1 Failure Scenarios

| Scenario | Commits Fetch | Files Fetch | Resulting `GitHubPRData` |
|:---------|:--------------|:------------|:-------------------------|
| **Full Success** | ✅ Success | ✅ Success | `commits` and `file_details` populated |
| **Commits Fail** | ❌ Exception | ✅ Success | `commits=None`, `file_details` populated |
| **Files Fail** | ✅ Success | ❌ Exception | `commits` populated, `file_details=None` |
| **Both Fail** | ❌ Exception | ❌ Exception | `commits=None`, `file_details=None` |
| **PR Object Fail** | N/A | N/A | Raise exception (cannot proceed without PR) |

### 4.2 Error Handling Strategy

```python
# Use return_exceptions=True in asyncio.gather
results = await asyncio.gather(
    self._fetch_pr_commits_async(pr_object, config),
    self._fetch_pr_file_changes_async(pr_object, config),
    return_exceptions=True  # Isolate errors, don't fail entire operation
)

# Handle each result independently
for idx, result in enumerate(results):
    if isinstance(result, Exception):
        logger.warning(f"Partial failure in PR fetch: {result}")
        results[idx] = None  # Graceful degradation
```

---

## 5. Caching Strategy

> **MODERATE**: Clarify how enhanced data integrates with existing cache.

### 5.1 Current Behavior

The existing `_fetch_pr_data_from_api` caches PR metadata but **excludes** `pr_files`. This creates a challenge for the enhanced data.

### 5.2 Enhanced Cache Strategy

| Field | Cache Behavior | Invalidation Strategy |
|:------|:---------------|:----------------------|
| **PR Metadata** (title, state, body) | ✅ Cached | TTL-based (existing) |
| **`commits`** | ⚠️ Conditional | Cache if PR is `closed/merged`; skip for `open` PRs |
| **`file_details`** | ⚠️ Conditional | Cache if PR is `closed/merged`; skip for `open` PRs |

**Rationale**: Open PRs may receive new commits/file changes, making cached data stale. Closed/merged PRs are immutable and safe to cache.

### 5.3 Implementation Approach

```python
def _should_cache_enhanced_data(self, pr_state: str) -> bool:
    """Determine if enhanced PR data should be cached."""
    return pr_state in ("closed", "merged")

async def _fetch_pr_data_from_api(self, ...):
    # ... fetch logic ...
    
    pr_data = GitHubPRData(...)
    
    # Only cache enhanced data for immutable PRs
    if self._should_cache_enhanced_data(pr_data.state):
        self._cache.set(cache_key, pr_data)
    
    return pr_data
```

---

## 6. Concurrency & Rate Limiting

> **MODERATE**: Document expected API call volume for batch operations.

### 6.1 API Calls Per PR (Enhanced)

| Operation | API Calls | Notes |
|:----------|:----------|:------|
| `repository.get_pull(pr_number)` | 1 | Base PR metadata |
| `pr.get_commits()` | 1-N | Paginated, ~30 commits/page |
| `pr.get_files()` | 1-N | Paginated, ~30 files/page |

**Total per PR**: 3+ API calls (minimum)

### 6.2 Batch Impact Analysis

For `fetch_multiple_prs_async` with `batch_size=10`:

| Scenario | API Calls (Estimate) | Semaphore Impact |
|:---------|:---------------------|:-----------------|
| 10 PRs × 3 calls/PR | ~30 calls | Throttled by `_semaphore(5)` |
| 10 PRs × 5 calls/PR (large PRs) | ~50 calls | Throttled, may take longer |
| 50 PRs × 3 calls/PR | ~150 calls | Significant throttling |

### 6.3 Mitigation

- **Existing `_semaphore = asyncio.Semaphore(5)`**: Limits concurrent API calls across all operations
- **Batch size tuning**: Reduce `batch_size` for PR fetching with enhanced details
- **Config-driven depth**: Use `FileChangesFetchConfig.fetch_file_changes=False` to skip file details when not needed

---

## 7. Performance & Safety Considerations

- **Concurrency**: Always use `asyncio.to_thread` for PyGithub blocking calls and `asyncio.gather` for parallel resource fetching.
- **Token Management**: Use `FileChangesFetchConfig` to cap the number of files and lines fetched to prevent exceeding LLM context windows.
- **Filtering**: Skip irrelevant files (e.g., `package-lock.json`, `.png`, `.pdf`) using the `should_include_file` logic in the config.
- **Author Filtering**: Use `exclude_authors` tuple in `FileChangesFetchConfig` to exclude commits/PRs from specific authors (e.g., bots like `dependabot`, `github-actions`, or service accounts). Uses case-insensitive matching via `should_include_author()` method.
- **Commit Limit**: Apply `MAX_COMMITS_PER_PR = 50` to prevent runaway fetching on large PRs.

---

## 8. Enhancement: Exclude Authors Filtering

### 8.1 Motivation

When fetching activity summaries, commits/PRs from automated accounts (bots, CI/CD pipelines, service accounts) can clutter the results. This enhancement allows excluding specific authors from the fetched data.

### 8.2 Model Changes (`FileChangesFetchConfig`)

Add a new attribute to the existing frozen dataclass:

```python
@dataclass(frozen=True)
class FileChangesFetchConfig:
    # ... existing fields ...
    exclude_patterns: tuple = (...)
    exclude_authors: tuple = ()  # NEW: Empty by default, no authors excluded
    max_llm_tokens_per_item: int = 2000
```

**Field Details:**
- **`exclude_authors: tuple`** - Tuple of author usernames to exclude (case-insensitive matching)
- Default: `()` (empty tuple - no authors excluded)
- Examples: `('dependabot[bot]', 'github-actions[bot]', 'renovate[bot]')`

### 8.3 New Method: `should_include_author()`

Add a new method to `FileChangesFetchConfig`:

```python
def should_include_author(self, author: str) -> bool:
    """
    Determine if an author should be included based on exclude_authors list.

    Case-insensitive matching is used to handle variations in author names.

    Args:
        author: Author username to check

    Returns:
        True if author should be included, False if excluded
    """
    if not author or not self.exclude_authors:
        return True
    author_lower = author.lower()
    return not any(
        excluded.lower() == author_lower
        for excluded in self.exclude_authors
    )
```

### 8.4 Integration Flow (Sequence Diagram)

```
┌─────────┐     ┌────────────────────┐     ┌─────────────────────────┐
│ Caller  │     │ GitHubPRService    │     │ FileChangesFetchConfig  │
└────┬────┘     └─────────┬──────────┘     └────────────┬────────────┘
     │                    │                             │
     │ fetch_prs_async()  │                             │
     │ ──────────────────>│                             │
     │                    │                             │
     │                    │  For each commit:           │
     │                    │  ─────────────────────────> │
     │                    │        should_include_author│
     │                    │        (commit.author)      │
     │                    │ <───────────────────────────│
     │                    │        True/False           │
     │                    │                             │
     │                    │  [If True] Include commit   │
     │                    │  [If False] Skip commit     │
     │                    │                             │
     │ <──────────────────│                             │
     │ GitHubPRData       │                             │
     │ (filtered commits) │                             │
     │                    │                             │
```

### 8.5 Usage Example

```python
config = FileChangesFetchConfig(
    fetch_file_changes=True,
    exclude_authors=('dependabot[bot]', 'github-actions[bot]', 'renovate[bot]')
)

# Filter commits by author
for commit in commits:
    if config.should_include_author(commit.author):
        # Include this commit
        ...
```

### 8.6 Unit Tests Required

Add the following tests to `test_github_activity_fetching.py` within `TestFileChangesFetchConfig`:

| Test Name | Description |
|-----------|-------------|
| `test_exclude_authors_default_empty` | Verify default config has empty `exclude_authors` tuple |
| `test_should_include_author_with_empty_exclude_list` | All authors included when `exclude_authors` is empty |
| `test_should_include_author_excludes_bot_accounts` | Bot accounts in exclude list are properly filtered |
| `test_should_include_author_case_insensitive` | Matching is case-insensitive (`Dependabot[bot]` == `dependabot[bot]`) |
| `test_should_include_author_with_none_author` | Handle `None` author gracefully (return `True`) |
| `test_should_include_author_includes_non_excluded` | Regular authors not in exclude list are included |

**Example Test Implementation:**

```python
def test_exclude_authors_default_empty(self):
    """Test default config has empty exclude_authors."""
    config = FileChangesFetchConfig()
    assert config.exclude_authors == ()

def test_should_include_author_with_empty_exclude_list(self):
    """Test all authors included when exclude list is empty."""
    config = FileChangesFetchConfig()
    assert config.should_include_author("any_user") is True
    assert config.should_include_author("dependabot[bot]") is True

def test_should_include_author_excludes_bot_accounts(self):
    """Test bot accounts are excluded when in list."""
    config = FileChangesFetchConfig(
        exclude_authors=('dependabot[bot]', 'github-actions[bot]')
    )
    assert config.should_include_author("dependabot[bot]") is False
    assert config.should_include_author("github-actions[bot]") is False
    assert config.should_include_author("real_user") is True

def test_should_include_author_case_insensitive(self):
    """Test case-insensitive matching."""
    config = FileChangesFetchConfig(
        exclude_authors=('Dependabot[bot]',)
    )
    assert config.should_include_author("dependabot[bot]") is False
    assert config.should_include_author("DEPENDABOT[BOT]") is False

def test_should_include_author_with_none_author(self):
    """Test None author returns True (include by default)."""
    config = FileChangesFetchConfig(
        exclude_authors=('bot',)
    )
    assert config.should_include_author(None) is True
    assert config.should_include_author("") is True
```

---

## 9. Core Refactor Test Specifications

> **CRITICAL**: The following test cases cover the core refactoring changes (Sections 1-6).

### 9.1 Unit Tests for `_fetch_pr_commits_async`

| Test Name | Description | Priority |
|:----------|:------------|:---------|
| `test_fetch_pr_commits_returns_commit_activity_data` | Verify return type is `List[CommitActivityData]` | HIGH |
| `test_fetch_pr_commits_respects_max_limit` | Confirm `MAX_COMMITS_PER_PR=50` is enforced | CRITICAL |
| `test_fetch_pr_commits_maps_author_correctly` | Verify author username is extracted | HIGH |
| `test_fetch_pr_commits_handles_empty_commits` | Return empty list for PRs with no commits | MEDIUM |
| `test_fetch_pr_commits_uses_asyncio_to_thread` | Verify blocking `get_commits()` is offloaded | HIGH |

### 9.2 Integration Tests for `_fetch_pr_data_from_api`

| Test Name | Description | Priority |
|:----------|:------------|:---------|
| `test_fetch_pr_data_includes_commits` | Verify `GitHubPRData.commits` is populated | CRITICAL |
| `test_fetch_pr_data_includes_file_details` | Verify `GitHubPRData.file_details` includes patches | CRITICAL |
| `test_fetch_pr_data_parallel_execution` | Confirm commits and files fetched in parallel | HIGH |
| `test_fetch_pr_data_partial_failure_commits` | If commits fail, `file_details` still returned | HIGH |
| `test_fetch_pr_data_partial_failure_files` | If files fail, `commits` still returned | HIGH |
| `test_parallel_fetch_uses_semaphore` | Verify concurrency is throttled by `_semaphore` | HIGH |

### 9.3 Test Implementation Examples

```python
class TestFetchPRCommitsAsync:
    """Tests for _fetch_pr_commits_async helper."""
    
    @pytest.mark.asyncio
    async def test_fetch_pr_commits_respects_max_limit(self, mock_pr_with_100_commits):
        """Confirm MAX_COMMITS_PER_PR=50 is enforced."""
        service = GitHubPRService()
        config = FileChangesFetchConfig()
        
        commits = await service._fetch_pr_commits_async(
            mock_pr_with_100_commits, 
            config
        )
        
        assert len(commits) <= 50  # MAX_COMMITS_PER_PR
    
    @pytest.mark.asyncio
    async def test_fetch_pr_commits_returns_commit_activity_data(self, mock_pr):
        """Verify return type is List[CommitActivityData]."""
        service = GitHubPRService()
        config = FileChangesFetchConfig()
        
        commits = await service._fetch_pr_commits_async(mock_pr, config)
        
        assert all(isinstance(c, CommitActivityData) for c in commits)


class TestFetchPRDataFromApi:
    """Integration tests for _fetch_pr_data_from_api."""
    
    @pytest.mark.asyncio
    async def test_fetch_pr_data_includes_commits(self, mock_repo, mock_pr):
        """Verify GitHubPRData.commits is populated."""
        service = GitHubPRService()
        
        pr_data = await service._fetch_pr_data_from_api(
            owner="test", 
            repo="repo", 
            pr_number=1
        )
        
        assert pr_data.commits is not None
        assert len(pr_data.commits) > 0
    
    @pytest.mark.asyncio
    async def test_fetch_pr_data_partial_failure_commits(
        self, 
        mock_repo, 
        mock_pr_commits_fail
    ):
        """If commits fail, file_details should still be returned."""
        service = GitHubPRService()
        
        pr_data = await service._fetch_pr_data_from_api(
            owner="test", 
            repo="repo", 
            pr_number=1
        )
        
        assert pr_data.commits is None  # Failed
        assert pr_data.file_details is not None  # Succeeded
```

---

## 10. Downstream Impact (Context Building)

- **Prompt Enhancement**: Update the `pr_context` property (or the logic generating it) to include a summary of commit messages and key code change snippets.
- **Agent Awareness**: Agents (like QA analyst) will now have access to actual code diffs rather than just file names, enabling more precise risk assessment.

---

## 11. Debug Guide

| Item | Location |
|:-----|:---------|
| **Debug Playground** | `qm_app/services/github_service/tests/debug_github_pr_files_changes.py` |
| **Purpose** | Manual verification of `FileChangesFetchConfig` and PR fetching |
| **Run Command** | `source .venv/bin/activate && python qm_app/services/github_service/tests/debug_github_pr_files_changes.py` |

### 11.1 Known Issue

> ⚠️ **Bug**: Line 41 calls `service.fetch_multiple_prs_async(ALL_RRS)` **without `await`**. This is a synchronous call to an async function.

**Fix Required:**
```python
# Before (incorrect)
service.fetch_multiple_prs_async(ALL_RRS)

# After (correct)
import asyncio
asyncio.run(service.fetch_multiple_prs_async(ALL_RRS))
```

---

## Appendix A: Review Findings Addressed

This document has been enhanced based on the design review dated 2026-01-18. The following items have been addressed:

| Priority | Finding | Section Addressing It |
|:---------|:--------|:----------------------|
| **CRITICAL** | Missing `MAX_COMMITS_PER_PR` limit | Section 2.B |
| **CRITICAL** | Missing core refactor test specs | Section 9 |
| **MODERATE** | Concurrent API call documentation | Section 6 |
| **MODERATE** | Caching strategy clarification | Section 5 |
| **MODERATE** | Error handling tests | Section 4, Section 9.2 |
| **POLISH** | Sequence diagram for author filtering | Section 8.4 |
| **POLISH** | Full code example for refactored flow | Section 3.1 |

