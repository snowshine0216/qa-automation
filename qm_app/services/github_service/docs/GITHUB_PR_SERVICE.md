# GitHub PR Service

## Overview

The **GitHub PR Service** provides functionality for fetching, extracting, and summarizing GitHub Pull Request data. It inherits from `GitHubBaseService` for GitHub API connection management and implements retry logic with exponential backoff for reliable operations.

**Key Features**:

- **Caching Strategy**: Redis-based caching to minimize GitHub API calls
- **LLM-Powered Summarization**: Generate PR summaries using `async_cached_chain_invoke` with JSON output
- **Configurable Prompts**: Customizable prompt templates via PromptTemplateService
- Fetch PR data from GitHub URLs (single and batch)
- Extract PR metadata (title, body, files changed, additions/deletions)
- Build formatted PR context for LLM processing
- Extract GitHub PR URLs from Jira comments
- Automatic retry with exponential backoff using `tenacity`
- Parallel execution with batch processing and concurrency control
- **Partial Failure Support**: Returns successful results even if some PRs fail
- **Cache-enabled Flag**: Flexible caching control per request

**Location**: `qm_app/services/github_service/github_pr_service.py`

**Design Philosophy**:

- **Functional Programming Style**: Pure functions, immutability, composability
- **Batch-First Design**: All operations support batch processing with callback functions
- **Separation of Concerns**: Clear separation between data fetching and LLM summarization
- **Reusability**: Designed for use by RCA, QA Plan, Jira Content Service, and other modules

---

## Initialization

### Service Configuration

```python
from qm_app.services.github_service.github_pr_service import GitHubPRService

# Default initialization (1 hour cache TTL)
service = GitHubPRService()

# Custom cache TTL (e.g., 30 minutes)
service = GitHubPRService(cache_ttl=1800)
```

**Parameters**:

- `cache_ttl`: Cache time-to-live in seconds (default: 3600 = 1 hour)

**Cache Key Format**: `github:pr:<sha256_hash_of_url>`

---

## Core Functionality

### 1. Single PR Data Fetching

Fetch comprehensive data for a single GitHub Pull Request with caching support.

**Method**: `fetch_pr_data_async(pr_url: str, cache_enabled: bool = True) -> GitHubPRData`

**Parameters**:

- `pr_url`: GitHub PR URL (e.g., `'https://github.com/owner/repo/pull/123'`)
- `cache_enabled`: Whether to use cache (default: `True`)

**Returns**: `GitHubPRData` object with PR information

**Retry Logic**: 3 attempts with exponential backoff (4-15 seconds)

**Caching Behavior**:

- **Cache Hit**: Returns cached data immediately (no API call)
- **Cache Miss**: Fetches from GitHub API and caches successful results
- **Cache Disabled**: Always fetches from API (use `cache_enabled=False`)

**Example 1: With Caching (Default)**:

```python
from qm_app.services.github_service.github_pr_service import GitHubPRService
import asyncio

async def fetch_single_pr():
    service = GitHubPRService()

    # First call - fetches from API and caches
    pr_data = await service.fetch_pr_data_async(
        pr_url="https://github.com/mstr-kiai/web-dossier/pull/21499"
    )

    # Second call - returns from cache (fast!)
    pr_data_cached = await service.fetch_pr_data_async(
        pr_url="https://github.com/mstr-kiai/web-dossier/pull/21499"
    )

    if pr_data.success:
        print(f"Title: {pr_data.pr_title}")
        print(f"Files changed: {pr_data.file_count}")
        print(f"Additions: {pr_data.additions}")
        print(f"Deletions: {pr_data.deletions}")
        print(f"\nContext for LLM:\n{pr_data.pr_context}")
    else:
        print(f"Error: {pr_data.error_message}")

asyncio.run(fetch_single_pr())
```

**Example 2: Without Caching**:

```python
async def fetch_pr_no_cache():
    service = GitHubPRService()

    # Always fetch fresh data from API
    pr_data = await service.fetch_pr_data_async(
        pr_url="https://github.com/mstr-kiai/web-dossier/pull/21499",
        cache_enabled=False
    )

    return pr_data
```

**What Gets Fetched**:

- PR title and body/description
- List of changed files (up to 20 files in context)
- Statistics: file count, additions, deletions
- Owner, repo, and PR number
- Formatted context string for LLM processing

**Error Handling**:

- Returns `GitHubPRData` with `success=False` on errors
- Includes `error_message` field with details
- Handles invalid URLs, network errors, and API failures gracefully

---

### 2. Batch PR Data Fetching

Fetch data for multiple PRs in parallel with intelligent caching and batch optimization.

**Method**: `fetch_multiple_prs_async(pr_urls: List[str], cache_enabled: bool = True, batch_size: int = 10) -> List[GitHubPRData]`

**Parameters**:

- `pr_urls`: List of GitHub PR URLs
- `cache_enabled`: Whether to use cache (default: `True`)
- `batch_size`: Maximum concurrent API requests (default: `10`)

**Returns**: List of `GitHubPRData` objects (includes both successful and failed)

**Key Features**:

1. **Cache Optimization**: Checks cache for all URLs first, only fetches uncached PRs
2. **Batch Processing**: Controls concurrency to avoid rate limits
3. **Partial Failure Support**: Returns successful results even if some PRs fail
4. **Detailed Logging**: Reports cache hits, batch progress, and success/failure counts

**Example 1: Default Behavior (With Caching)**:

```python
async def fetch_multiple_prs():
    service = GitHubPRService()

    pr_urls = [
        "https://github.com/owner/repo/pull/123",
        "https://github.com/owner/repo/pull/124",
        "https://github.com/owner/repo/pull/125",
    ]

    # First call - some may be cached, others fetched from API
    pr_data_list = await service.fetch_multiple_prs_async(pr_urls)

    # Second call - all returned from cache (very fast!)
    pr_data_list_cached = await service.fetch_multiple_prs_async(pr_urls)

    successful = [pr for pr in pr_data_list if pr.success]
    failed = [pr for pr in pr_data_list if not pr.success]

    print(f"Successfully fetched: {len(successful)}/{len(pr_data_list)}")
    print(f"Failed: {len(failed)}")

    for pr_data in successful:
        print(f"  - {pr_data.pr_title} ({pr_data.file_count} files)")

asyncio.run(fetch_multiple_prs())
```

**Example 2: Custom Batch Size and No Caching**:

```python
async def fetch_many_prs_no_cache():
    service = GitHubPRService()

    # Large list of PR URLs
    pr_urls = [f"https://github.com/owner/repo/pull/{i}" for i in range(1, 51)]

    # Fetch with custom batch size and no caching
    pr_data_list = await service.fetch_multiple_prs_async(
        pr_urls,
        cache_enabled=False,
        batch_size=5  # Process 5 at a time
    )

    return pr_data_list
```

**Example 3: Handling Partial Failures**:

```python
async def fetch_with_error_handling():
    service = GitHubPRService()

    pr_urls = [
        "https://github.com/owner/repo/pull/123",  # Valid
        "https://github.com/owner/repo/pull/999999",  # May not exist
        "invalid-url",  # Invalid URL
        "https://github.com/owner/repo/pull/124",  # Valid
    ]

    pr_data_list = await service.fetch_multiple_prs_async(pr_urls)

    # Separate successful and failed
    successful = [pr for pr in pr_data_list if pr.success]
    failed = [pr for pr in pr_data_list if not pr.success]

    # Process successful PRs
    for pr_data in successful:
        process_pr(pr_data)

    # Log failures
    for pr_data in failed:
        logger.warning(f"Failed to fetch {pr_data.pr_url}: {pr_data.error_message}")

    # Continue processing even with partial failures
    return successful
```

**Performance Benefits**:

- **Cache Optimization**: Eliminates redundant API calls for previously fetched PRs
- **Batch Processing**: Controls concurrency to avoid GitHub API rate limits
- **Parallel Execution**: Processes multiple PRs concurrently within each batch
- **Partial Success**: Returns successful results immediately, doesn't fail entire batch

**Performance Example**:

- **Without Cache**: 50 PRs, batch_size=10 → ~25-40 seconds (5 batches × 5-8s each)
- **With Cache (100% hit)**: 50 PRs → ~0.5-1 second (all from cache)
- **With Cache (50% hit)**: 50 PRs → ~12-20 seconds (25 from cache, 25 from API)

---

### 3. Extract PR URLs from Jira Comments

Extract GitHub PR URLs from Jira comment text.

**Method**: `extract_github_prs_from_comments(comments: List[JiraComment]) -> List[str]` (Static)

**Parameters**:

- `comments`: List of `JiraComment` objects from `jira_service.models`

**Returns**: List of unique GitHub PR URLs found in comments

**Example**:

```python
from qm_app.services.jira_service.jira_service import JiraService
from qm_app.services.github_service.github_pr_service import GitHubPRService

async def extract_prs_from_issue():
    jira_service = JiraService()

    # Fetch Jira issue with comments
    issue = await jira_service.get_issue_data_async(
        issue_key="BCVE-5106",
        fetch_comments=True
    )

    # Extract PR URLs from comments
    pr_urls = GitHubPRService.extract_github_prs_from_comments(
        issue.comments
    )

    print(f"Found {len(pr_urls)} PR URLs:")
    for url in pr_urls:
        print(f"  - {url}")

asyncio.run(extract_prs_from_issue())
```

**Supported URL Patterns**:

- `https://github.com/owner/repo/pull/123`
- `github.com/owner/repo/pull/123` (without protocol)

**Features**:

- Case-insensitive matching
- Returns unique URLs (duplicates removed)
- Handles malformed or partial URLs gracefully

---

### 4. Extract PR URL Parts

Parse a GitHub PR URL to extract owner, repo, and PR number.

**Method**: `extract_pr_url_parts(pr_url: str) -> Optional[Dict[str, str]]` (Static)

**Parameters**:

- `pr_url`: GitHub PR URL

**Returns**: Dictionary with `'owner'`, `'repo'`, `'pr_number'` or `None` if invalid

**Example**:

```python
from qm_app.services.github_service.github_pr_service import GitHubPRService

url = "https://github.com/mstr-kiai/web-dossier/pull/21499"
parts = GitHubPRService.extract_pr_url_parts(url)

if parts:
    print(f"Owner: {parts['owner']}")       # mstr-kiai
    print(f"Repo: {parts['repo']}")         # web-dossier
    print(f"PR Number: {parts['pr_number']}") # 21499
else:
    print("Invalid URL")
```

---

## Data Models

### GitHubPRData

Comprehensive data model for GitHub Pull Request information.

**Location**: `qm_app/services/github_service/models/models.py`

**Fields**:

```python
@dataclass
class GitHubPRData:
    success: bool                      # Whether fetch was successful
    pr_url: str                        # Original PR URL
    pr_title: Optional[str] = None     # PR title
    pr_body: Optional[str] = None      # PR description/body
    pr_files: Optional[List] = None    # List of file objects
    file_count: int = 0                # Number of files changed
    additions: int = 0                 # Total lines added
    deletions: int = 0                 # Total lines deleted
    pr_context: Optional[str] = None   # Formatted context for LLM
    owner: Optional[str] = None        # Repository owner
    repo: Optional[str] = None         # Repository name
    pr_number: Optional[str] = None    # PR number
    error_message: Optional[str] = None # Error details if failed
    fetched_at: datetime = field(default_factory=datetime.now)
```

**Methods**:

- `to_dict()`: Convert to dictionary for JSON serialization
- `is_valid()`: Check if PR data was successfully fetched

**Example Usage**:

```python
pr_data = await service.fetch_pr_data_async(url)

# Check validity
if pr_data.is_valid():
    # Convert to dict for API response
    response_data = pr_data.to_dict()

    # Access fields
    print(f"PR: {pr_data.pr_title}")
    print(f"Changes: +{pr_data.additions} -{pr_data.deletions}")
```

---

### GitHubPRContentSummary

Immutable result of GitHub PR LLM summarization.

**Location**: `qm_app/services/github_service/models/models.py`

**Fields**:

```python
@dataclass(frozen=True)
class GitHubPRContentSummary:
    """
    Immutable result of GitHub PR summarization.

    Contains LLM-generated summary of PR content.
    """
    url: str                                    # Original PR URL
    title: Optional[str] = None                 # PR title
    summary: Optional[str] = None               # LLM-generated summary
    key_changes: List[str] = field(default_factory=list)  # Key changes identified by LLM
    files_changed: int = 0                      # Number of files changed
    additions: int = 0                          # Total lines added
    deletions: int = 0                          # Total lines deleted
    success: bool = False                       # Whether summarization was successful
    error_message: Optional[str] = None         # Error details if failed
```

**Example Usage**:

```python
pr_summary = await extract_and_summarize_pr_async(
    pr_url="https://github.com/org/repo/pull/123",
    github_service=github_service,
    llm_service=llm_service,
    prompt_service=prompt_service
)

if pr_summary.success:
    print(f"PR: {pr_summary.title}")
    print(f"Summary: {pr_summary.summary}")
    print(f"Key Changes:")
    for change in pr_summary.key_changes:
        print(f"  - {change}")
```

---

## PR Context Format

The `pr_context` field contains a formatted string optimized for LLM processing:

```
Pull Request: <PR Title>

Description:
<PR Body (truncated to 1000 chars)>

File Changes (<N> files):
- file1.py (+10 -5)
- file2.js (+20 -3)
...
(up to 20 files)
```

This format provides:

- Clear structure for LLM parsing
- Concise summary of changes
- File-level change statistics
- Truncation to prevent token overflow

---

## Integration Patterns

### Pattern 1: Fetch and Process PRs from Jira Issue

```python
async def process_jira_issue_prs(issue_key: str):
    jira_service = JiraService()
    github_service = GitHubPRService()

    # Step 1: Fetch Jira issue with comments
    issue = await jira_service.get_issue_data_async(
        issue_key=issue_key,
        fetch_comments=True
    )

    # Step 2: Extract PR URLs from comments
    pr_urls = GitHubPRService.extract_github_prs_from_comments(
        issue.comments
    )

    if not pr_urls:
        print("No PRs found in comments")
        return

    # Step 3: Fetch PR data in parallel
    pr_data_list = await github_service.fetch_multiple_prs_async(pr_urls)

    # Step 4: Process successful PRs
    for pr_data in pr_data_list:
        if pr_data.success:
            print(f"Processing: {pr_data.pr_title}")
            # Use pr_data.pr_context for LLM processing
```

### Pattern 2: Build PR Summary for RCA

```python
async def build_pr_summary_for_rca(pr_urls: List[str]) -> str:
    github_service = GitHubPRService()

    # Fetch all PRs
    pr_data_list = await github_service.fetch_multiple_prs_async(pr_urls)

    # Build summary
    summary_parts = []
    for pr_data in pr_data_list:
        if pr_data.success:
            summary_parts.append(f"""
PR: {pr_data.pr_title}
URL: {pr_data.pr_url}
Changes: {pr_data.file_count} files (+{pr_data.additions} -{pr_data.deletions})

{pr_data.pr_context}
---
""")

    return "\n".join(summary_parts)
```

### Pattern 3: Validate PR URLs Before Processing

```python
def validate_and_parse_pr_urls(urls: List[str]) -> List[Dict[str, str]]:
    """Validate and parse PR URLs before fetching."""
    valid_prs = []

    for url in urls:
        parts = GitHubPRService.extract_pr_url_parts(url)
        if parts:
            valid_prs.append(parts)
        else:
            print(f"Invalid URL: {url}")

    return valid_prs
```

---

## PR Summarization Functions (LLM-Powered)

> **📖 For detailed documentation on LLM-powered PR summarization**, see:  
> **[GitHub PR Summarization Documentation](GITHUB_PR_SUMMARIZATION.md)**

The GitHub PR Service includes **LLM-powered summarization functions** that combine PR data fetching with intelligent content analysis using Large Language Models.

**Key Features**:

- ✅ Single and batch PR summarization
- ✅ Configurable prompts via `PromptTemplateService`
- ✅ Cached LLM calls with `async_cached_chain_invoke`
- ✅ JSON output format for structured responses
- ✅ Progress callbacks for batch operations
- ✅ Concurrency control for LLM API rate management

**Quick Example**:

```python
from qm_app.services.github_service.github_pr_service import (
    extract_and_summarize_pr_async,
    extract_and_summarize_prs_batch_async
)

# Single PR summarization
pr_summary = await extract_and_summarize_pr_async(
    pr_url="https://github.com/org/repo/pull/123",
    github_service=github_service,
    llm_service=llm_service,
    prompt_service=prompt_service
)

# Batch PR summarization
pr_summaries = await extract_and_summarize_prs_batch_async(
    pr_urls=pr_urls,
    github_service=github_service,
    llm_service=llm_service,
    prompt_service=prompt_service,
    progress_callback=on_progress
)
```

**See [GITHUB_PR_SUMMARIZATION.md](GITHUB_PR_SUMMARIZATION.md) for**:

- Complete API documentation
- Data models (`GitHubPRContentSummary`)
- LLM integration details
- Prompt template examples
- Integration patterns
- Performance considerations
- Best practices

---

## Technical Details

### Retry Configuration

The `fetch_pr_data_async` method uses `@retry` decorator from `tenacity`:

```python
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=15)
)
```

**Retry Behavior**:

- **Attempts**: 3 total attempts (1 initial + 2 retries)
- **Wait Strategy**: Exponential backoff
- **Wait Times**: 4s, 8s, 15s (capped at 15s)
- **Retries On**: All exceptions (network errors, API errors, etc.)

### Async/Await Patterns

The service uses `asyncio.to_thread()` to call synchronous PyGithub methods:

```python
# Get repository (synchronous PyGithub call)
repository = await asyncio.to_thread(
    github_client.get_repo,
    f"{owner}/{repo}"
)

# Get PR (synchronous PyGithub call)
pr = await asyncio.to_thread(
    repository.get_pull,
    int(pr_number)
)

# Get files (synchronous PyGithub call)
pr_files = await asyncio.to_thread(lambda: list(pr.get_files()))
```

**Benefits**:

- Non-blocking I/O for GitHub API calls
- Compatible with async workflows
- Prevents blocking the event loop

### Parallel Execution

Batch method uses `asyncio.gather()` for parallel execution:

```python
tasks = [self.fetch_pr_data_async(url) for url in pr_urls]
results = await asyncio.gather(*tasks, return_exceptions=True)
```

**Benefits**:

- Processes multiple PRs concurrently
- Significantly faster than sequential processing
- Handles individual failures gracefully

**Performance Example**:

- 5 PRs sequentially: ~15-25 seconds
- 5 PRs in parallel: ~5-8 seconds

---

## Error Handling

### Error Types

1. **Invalid URL**: Returns `GitHubPRData` with `success=False` and error message
2. **Network Errors**: Retried automatically (up to 3 attempts)
3. **API Errors**: Retried automatically (rate limits, timeouts)
4. **Repository/PR Not Found**: Returns error state

### Error Response Example

```python
pr_data = await service.fetch_pr_data_async("invalid-url")

# pr_data.success == False
# pr_data.error_message == "Invalid GitHub PR URL: invalid-url"
```

### Batch Error Handling

```python
pr_data_list = await service.fetch_multiple_prs_async(pr_urls)

# Separate successful and failed
successful = [pr for pr in pr_data_list if pr.success]
failed = [pr for pr in pr_data_list if not pr.success]

# Log failures
for pr_data in failed:
    print(f"Failed to fetch {pr_data.pr_url}: {pr_data.error_message}")

# Process successful
for pr_data in successful:
    # Process PR data
    pass
```

---

## Best Practices

### 1. Always Check Success Flag

```python
pr_data = await service.fetch_pr_data_async(url)

if pr_data.success:
    # Safe to use pr_title, pr_body, etc.
    process_pr(pr_data)
else:
    # Handle error
    log_error(pr_data.error_message)
```

### 2. Use Batch Methods for Multiple PRs

```python
# ❌ Don't do this (sequential)
pr_data_list = []
for url in pr_urls:
    pr_data = await service.fetch_pr_data_async(url)
    pr_data_list.append(pr_data)

# ✅ Do this (parallel)
pr_data_list = await service.fetch_multiple_prs_async(pr_urls)
```

### 3. Handle Partial Success in Batches

```python
pr_data_list = await service.fetch_multiple_prs_async(pr_urls)

# Don't fail the entire operation if some PRs fail
successful_prs = [pr for pr in pr_data_list if pr.success]

if successful_prs:
    # Process what we have
    process_prs(successful_prs)
else:
    # All failed
    handle_complete_failure()
```

### 4. Use Static Methods for Validation

```python
# Validate URLs before fetching
valid_urls = []
for url in candidate_urls:
    if GitHubPRService.extract_pr_url_parts(url):
        valid_urls.append(url)

# Only fetch valid URLs
if valid_urls:
    pr_data_list = await service.fetch_multiple_prs_async(valid_urls)
```

---

## Usage in Other Services

### RCA Automation Service

```python
# In RCAAutomationService
from qm_app.services.github_service.github_pr_service import GitHubPRService

async def generate_rca_for_issue_async(self, issue_key: str):
    # Fetch Jira issue
    jira_issue = await self.jira_service.get_issue_data_async(
        issue_key, fetch_comments=True
    )

    # Extract PR URLs using GitHubPRService
    pr_urls = GitHubPRService.extract_github_prs_from_comments(
        jira_issue.comments
    )

    # Fetch PR data
    if pr_urls:
        github_service = GitHubPRService()
        pr_data_list = await github_service.fetch_multiple_prs_async(pr_urls)

        # Use pr_context for LLM processing
        for pr_data in pr_data_list:
            if pr_data.success:
                # Process pr_data.pr_context with LLM
                pass
```

### Jira Content Service (Proposed)

```python
# In jira_content_service.py (functional style)
from qm_app.services.github_service.github_pr_service import GitHubPRService

async def extract_and_fetch_prs_async(
    comments: List[JiraComment],
    github_service: GitHubPRService
) -> List[GitHubPRData]:
    """Extract PR URLs from comments and fetch PR data."""
    # Extract URLs
    pr_urls = GitHubPRService.extract_github_prs_from_comments(comments)

    if not pr_urls:
        return []

    # Fetch PR data
    return await github_service.fetch_multiple_prs_async(pr_urls)
```

---

## Testing

### Unit Test Example

```python
import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.github_service.github_pr_service import GitHubPRService

class TestGitHubPRService:

    @pytest.mark.asyncio
    async def test_fetch_pr_data_success(self):
        """Test successful PR data fetching."""
        service = GitHubPRService()

        # Mock GitHub API
        with patch.object(service, 'get_github_client') as mock_client:
            # Setup mock
            mock_pr = Mock()
            mock_pr.title = "Test PR"
            mock_pr.body = "Test description"
            mock_pr.get_files.return_value = []

            mock_repo = Mock()
            mock_repo.get_pull.return_value = mock_pr

            mock_client.return_value.get_repo.return_value = mock_repo

            # Test
            result = await service.fetch_pr_data_async(
                "https://github.com/owner/repo/pull/123"
            )

            assert result.success is True
            assert result.pr_title == "Test PR"

    @pytest.mark.asyncio
    async def test_fetch_pr_data_invalid_url(self):
        """Test handling of invalid URL."""
        service = GitHubPRService()

        result = await service.fetch_pr_data_async("invalid-url")

        assert result.success is False
        assert "Invalid GitHub PR URL" in result.error_message

    def test_extract_pr_url_parts_valid(self):
        """Test PR URL parsing."""
        url = "https://github.com/owner/repo/pull/123"
        parts = GitHubPRService.extract_pr_url_parts(url)

        assert parts is not None
        assert parts['owner'] == 'owner'
        assert parts['repo'] == 'repo'
        assert parts['pr_number'] == '123'

    def test_extract_github_prs_from_comments(self):
        """Test PR URL extraction from comments."""
        from qm_app.services.jira_service.models import JiraComment

        comments = [
            JiraComment(
                id="1",
                author="user1",
                body="Check this PR: https://github.com/owner/repo/pull/123",
                created="2024-01-01"
            ),
            JiraComment(
                id="2",
                author="user2",
                body="Also see github.com/owner/repo/pull/456",
                created="2024-01-02"
            )
        ]

        pr_urls = GitHubPRService.extract_github_prs_from_comments(comments)

        assert len(pr_urls) == 2
        assert any("pull/123" in url for url in pr_urls)
        assert any("pull/456" in url for url in pr_urls)
```

---

## Caching Strategy

### Overview

The GitHub PR Service implements **Redis-based caching** to minimize GitHub API calls and improve performance. Caching is enabled by default but can be controlled per request.

### Cache Implementation

**Cache Storage**: Redis (via Django cache framework)  
**Cache Key Format**: `github:pr:<sha256_hash_of_url>`  
**Default TTL**: 3600 seconds (1 hour)  
**Cache Utilities**: Uses `cache_utils.py` for safe cache operations

### Cache Key Generation

```python
from qm_app.services.cache_service.cache_utils import generate_cache_key

# Automatic cache key generation
cache_key = generate_cache_key("github:pr", pr_url)
# Example: "github:pr:a1b2c3d4e5f6..."
```

**Benefits**:

- Consistent hashing using SHA256
- Handles URL variations (http/https, trailing slashes)
- Collision-resistant

### Cached Data Structure

Only essential data is cached (excludes large `pr_files` objects):

```python
cache_data = {
    'success': True,
    'pr_url': 'https://github.com/owner/repo/pull/123',
    'pr_title': 'Feature: Add new component',
    'pr_body': 'Description of changes...',
    'file_count': 15,
    'additions': 250,
    'deletions': 100,
    'pr_context': 'Formatted context for LLM...',
    'owner': 'owner',
    'repo': 'repo',
    'pr_number': '123'
}
```

### Cache Behavior

#### Single PR Fetch

```python
service = GitHubPRService(cache_ttl=3600)  # 1 hour TTL

# First call - Cache MISS
pr_data = await service.fetch_pr_data_async(url)
# → Fetches from GitHub API
# → Caches result for 1 hour

# Second call (within 1 hour) - Cache HIT
pr_data = await service.fetch_pr_data_async(url)
# → Returns from cache immediately
# → No API call
```

#### Batch PR Fetch

```python
pr_urls = [url1, url2, url3, url4, url5]

# Intelligent cache checking
pr_data_list = await service.fetch_multiple_prs_async(pr_urls)
# → Checks cache for all 5 URLs first
# → Only fetches uncached URLs from API
# → Caches newly fetched results
```

**Example Log Output**:

```
INFO: Fetching data for 5 PRs (cache_enabled=True, batch_size=10)
INFO: Cache hits: 3/5, Need to fetch: 2
INFO: Processing batch 1/1 (2 PRs)
INFO: Completed fetching 5 PRs: 5 successful, 0 failed
```

### Cache Control

#### Disable Caching for Fresh Data

```python
# Single PR - bypass cache
pr_data = await service.fetch_pr_data_async(
    url,
    cache_enabled=False  # Always fetch from API
)

# Batch - bypass cache
pr_data_list = await service.fetch_multiple_prs_async(
    pr_urls,
    cache_enabled=False  # Fetch all from API
)
```

#### Custom Cache TTL

```python
# Short-lived cache (5 minutes)
service = GitHubPRService(cache_ttl=300)

# Long-lived cache (24 hours)
service = GitHubPRService(cache_ttl=86400)

# No expiration (not recommended)
service = GitHubPRService(cache_ttl=None)
```

### Cache Invalidation

#### Manual Cache Invalidation

```python
from qm_app.services.cache_service.cache_utils import safe_cache_delete, invalidate_cache_pattern

# Invalidate specific PR
cache_key = service._generate_pr_cache_key(pr_url)
safe_cache_delete(cache_key)

# Invalidate all GitHub PR cache
invalidate_cache_pattern("github:pr:*")
```

#### Automatic Invalidation

Cache entries automatically expire after TTL:

- Default: 1 hour
- Configurable via `cache_ttl` parameter

### Best Practices

#### 1. Use Default Caching for Most Cases

```python
# ✅ Good - Uses caching
pr_data = await service.fetch_pr_data_async(url)
```

#### 2. Disable Cache for Real-time Data

```python
# ✅ Good - Fresh data when needed
pr_data = await service.fetch_pr_data_async(
    url,
    cache_enabled=False
)
```

#### 3. Adjust TTL Based on Use Case

```python
# ✅ Good - Short TTL for frequently changing data
service = GitHubPRService(cache_ttl=300)  # 5 minutes

# ✅ Good - Long TTL for stable data
service = GitHubPRService(cache_ttl=86400)  # 24 hours
```

#### 4. Monitor Cache Performance

```python
import logging
logger = logging.getLogger('github_service')

# Cache hits/misses are logged automatically
# Check logs for cache performance metrics
```

### Cache Performance Impact

**Without Caching**:

- 100 PR fetches = 100 API calls
- Time: ~500-800 seconds (with retry delays)
- Rate limit impact: High

**With Caching (50% hit rate)**:

- 100 PR fetches = 50 API calls + 50 cache hits
- Time: ~250-400 seconds
- Rate limit impact: Medium

**With Caching (90% hit rate)**:

- 100 PR fetches = 10 API calls + 90 cache hits
- Time: ~50-80 seconds
- Rate limit impact: Low

---

## Performance Considerations

### Rate Limiting

GitHub API has rate limits:

- **Authenticated**: 5,000 requests/hour
- **Unauthenticated**: 60 requests/hour

**Recommendations**:

- Always use authenticated requests (configured in `GitHubBaseService`)
- Monitor rate limit headers in responses
- **Use caching to minimize API calls** (enabled by default)
- Use batch methods with appropriate `batch_size` to control concurrency

### Optimization Tips

1. **Limit File Count**: PR context includes only first 20 files
2. **Truncate Body**: PR body truncated to 1000 characters
3. **Parallel Fetching**: Use batch methods for multiple PRs
4. **Error Handling**: Don't fail entire batch on individual errors

---

## Related Documentation

- **[GitHub PR Summarization](GITHUB_PR_SUMMARIZATION.md)** - LLM-powered PR summarization functions
- [GitHub Auto Approve Service](AUTO_APPROVE_PR_DESIGN.md) - Auto-approval for GitHub PRs
- [Jira Content Service Design](../../jira_service/docs/JIRA_CONTENT_SERVICE_DESIGN.md) - **PR summarization integration point**
- [RCA Automation Service](../../rca_automation_service/README.md) - Uses PR data for root cause analysis
- [LLM Service](../../llm/llm_service.py) - LLM integration with `async_cached_chain_invoke`
- [Prompt Template Service](../../prompt_templates/prompt_template_service.py) - Configurable prompt templates
- [Cache Utils](../../cache_service/cache_utils.py) - Redis caching utilities
- [Development Workflow](../../../.cursor/rules/development-workflow.mdc)

---

## Appendix: Method Signatures

### GitHubPRService Class Methods

```python
class GitHubPRService(GitHubBaseService):
    """Service for fetching GitHub Pull Request data."""

    def __init__(self, cache_ttl: int = 3600):
        """
        Initialize GitHub PR Service.

        Args:
            cache_ttl: Cache time-to-live in seconds (default: 3600 = 1 hour)
        """
        pass

    def _generate_pr_cache_key(self, pr_url: str) -> str:
        """Generate cache key for a PR URL."""
        pass

    async def _fetch_pr_data_from_api(self, pr_url: str) -> GitHubPRData:
        """
        Internal method to fetch PR data from GitHub API without caching.
        Uses retry decorator with exponential backoff.
        """
        pass

    async def fetch_pr_data_async(
        self,
        pr_url: str,
        cache_enabled: bool = True
    ) -> GitHubPRData:
        """
        Fetch PR data from GitHub for a given PR URL with caching support.

        Args:
            pr_url: GitHub PR URL
            cache_enabled: Whether to use cache (default: True)
        """
        pass

    async def fetch_multiple_prs_async(
        self,
        pr_urls: List[str],
        cache_enabled: bool = True,
        batch_size: int = 10
    ) -> List[GitHubPRData]:
        """
        Fetch PR data for multiple PRs in parallel with caching and batch optimization.

        Args:
            pr_urls: List of GitHub PR URLs
            cache_enabled: Whether to use cache (default: True)
            batch_size: Maximum concurrent requests (default: 10)

        Returns:
            List of GitHubPRData objects (includes both successful and failed)
        """
        pass

    @staticmethod
    def extract_pr_url_parts(pr_url: str) -> Optional[Dict[str, str]]:
        """Extract owner, repo, and PR number from URL."""
        pass

    @staticmethod
    def extract_github_prs_from_comments(
        comments: List[JiraComment]
    ) -> List[str]:
        """Extract GitHub PR URLs from Jira comments."""
        pass
```

### Standalone Summarization Functions

```python
# Type aliases
AsyncProgressCallback = Callable[[int, int, str], Awaitable[None]]

async def extract_and_summarize_pr_async(
    pr_url: str,
    github_service: 'GitHubPRService',
    llm_service: 'LLMService',
    prompt_service: 'PromptTemplateService',
    prompt_name: str = "github_pr_summarization"
) -> GitHubPRContentSummary:
    """
    Extract and summarize a single GitHub PR using LLM.

    Uses async_cached_chain_invoke for cached LLM calls with JSON output.

    Args:
        pr_url: GitHub PR URL
        github_service: GitHubPRService instance (for PR data fetching)
        llm_service: LLMService instance (for summarization)
        prompt_service: PromptTemplateService instance
        prompt_name: Name of prompt template to use (configurable)

    Returns:
        GitHubPRContentSummary with LLM-generated summary
    """
    pass


async def extract_and_summarize_prs_batch_async(
    pr_urls: List[str],
    github_service: 'GitHubPRService',
    llm_service: 'LLMService',
    prompt_service: 'PromptTemplateService',
    prompt_name: str = "github_pr_summarization",
    progress_callback: Optional[AsyncProgressCallback] = None,
    concurrency_limit: int = 3
) -> List[GitHubPRContentSummary]:
    """
    Extract and summarize multiple GitHub PRs in parallel with progress tracking.

    Uses async_cached_chain_invoke for cached LLM calls with JSON output.

    Args:
        pr_urls: List of GitHub PR URLs
        github_service: GitHubPRService instance (for PR data fetching)
        llm_service: LLMService instance (for summarization)
        prompt_service: PromptTemplateService instance
        prompt_name: Name of prompt template to use (configurable)
        progress_callback: Optional async callback(processed, total, pr_url)
        concurrency_limit: Maximum concurrent LLM operations (default: 3)

    Returns:
        List of GitHubPRContentSummary objects
    """
    pass
```

---

## Version History

### Version 3.1 (2026-01-18)

**Feature: FETCH_COMMITS Feature Flag**

**New Features**:

- ✅ **FETCH_COMMITS Feature Flag**: Added global feature flag (`FETCH_COMMITS = False` by default) to control commit fetching behavior
- ✅ **Performance Optimization**: When `FETCH_COMMITS` is disabled, all commit-related methods return empty results immediately, avoiding unnecessary GitHub API calls
- ✅ **Reduced API Usage**: Since PR metadata already contains all necessary information (file changes, additions, deletions), fetching individual commits is optional

**Affected Methods**:

- `_fetch_pr_commits_async()`: Returns empty list when `FETCH_COMMITS=False`
- `fetch_user_commits_async()`: Returns empty list when `FETCH_COMMITS=False`
- `_fetch_commits_for_single_repo()`: Returns empty list when `FETCH_COMMITS=False`

**Usage**:

```python
# In github_pr_service.py
FETCH_COMMITS = False  # Default: skip commit fetching

# To enable commit fetching, change to:
FETCH_COMMITS = True
```

**Rationale**: PR-level data (`file_details`, `additions`, `deletions`) provides sufficient context for most use cases. Disabling commit fetching reduces GitHub API rate limit consumption and improves response times.

---

### Version 3.0 (2025-11-27)

**Major Update: LLM-Powered PR Summarization**

**New Features**:

- ✅ **LLM Summarization**: `extract_and_summarize_pr_async()` for single PR summarization
- ✅ **Batch Summarization**: `extract_and_summarize_prs_batch_async()` for parallel summarization
- ✅ **Configurable Prompts**: Support for custom prompt templates via `PromptTemplateService`
- ✅ **JSON Output**: LLM responses parsed as structured JSON for reliable data extraction
- ✅ **async_cached_chain_invoke**: Cached LLM calls with retry logic
- ✅ **Progress Callbacks**: Async progress tracking for batch operations
- ✅ **Concurrency Control**: Configurable limits for LLM API rate management
- ✅ **GitHubPRContentSummary Model**: New immutable data model for PR summaries

**New Methods**:

```python
# Single PR summarization
pr_summary = await extract_and_summarize_pr_async(
    pr_url=url,
    github_service=github_service,
    llm_service=llm_service,
    prompt_service=prompt_service,
    prompt_name="github_pr_summarization"
)

# Batch PR summarization
pr_summaries = await extract_and_summarize_prs_batch_async(
    pr_urls=urls,
    github_service=github_service,
    llm_service=llm_service,
    prompt_service=prompt_service,
    progress_callback=on_progress,
    concurrency_limit=3
)
```

**Integration with Jira Content Service**:
These functions are designed for use with [Jira Content Service](../../jira_service/docs/JIRA_CONTENT_SERVICE_DESIGN.md) for comprehensive issue analysis including PR summarization.

---

### Version 2.0 (2025-11-27)

**Major Update: Caching Strategy Implementation**

**New Features**:

- ✅ Redis-based caching with configurable TTL
- ✅ `cache_enabled` flag for flexible cache control
- ✅ Batch optimization with intelligent cache checking
- ✅ Partial failure support in batch operations
- ✅ Batch size control for concurrency management
- ✅ Comprehensive cache management utilities
- ✅ `fetch_multiple_prs_async()` for batch PR fetching with caching

**Breaking Changes**:

- `__init__` now accepts `cache_ttl` parameter (default: 3600)
- `fetch_pr_data_async` now accepts `cache_enabled` parameter (default: True)
- `fetch_multiple_prs_async` now accepts `cache_enabled` and `batch_size` parameters

**Migration Guide**:

```python
# Old code (still works with defaults)
service = GitHubPRService()
pr_data = await service.fetch_pr_data_async(url)

# New code with caching control
service = GitHubPRService(cache_ttl=1800)  # 30 min cache
pr_data = await service.fetch_pr_data_async(url, cache_enabled=True)
pr_data_list = await service.fetch_multiple_prs_async(
    urls,
    cache_enabled=True,
    batch_size=10
)
```

---

### Version 1.0 (2025-11-27)

**Initial Implementation**

**Features**:

- Single and batch PR fetching
- Retry logic with exponential backoff
- PR URL extraction from Jira comments
- Parallel execution for batch operations

---

**Document Version**: 3.0  
**Last Updated**: 2025-11-27  
**Author**: Documentation Team  
**Status**: Complete
