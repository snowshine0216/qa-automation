# GitHub PR Service - User Guide

> 🚀 **Fetch, cache, and summarize GitHub Pull Requests with ease**

A high-performance service for retrieving GitHub PR data with intelligent caching, LLM-powered summarization, and seamless Jira integration.

---

## Table of Contents

- [Overview](#overview)
- [Quick Start](#quick-start)
- [Installation & Setup](#installation--setup)
- [Usage Examples](#usage-examples)
  - [Fetch a Single PR](#fetch-a-single-pr)
  - [Fetch Multiple PRs](#fetch-multiple-prs)
  - [Extract PRs from Jira Comments](#extract-prs-from-jira-comments)
  - [PR Summarization with LLM](#pr-summarization-with-llm)
- [API Reference](#api-reference)
- [Configuration](#configuration)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)

---

## Overview

The **GitHub PR Service** provides:

| Feature | Description |
|---------|-------------|
| 📥 **PR Fetching** | Fetch single or multiple PRs with full metadata |
| 📋 **Commit History** | Retrieve commit history for each PR |
| 📄 **File Details** | Structured file changes with patches (diffs) |
| 💾 **Smart Caching** | Redis-based caching with configurable TTL |
| 🤖 **LLM Summarization** | AI-powered PR summaries with key changes |
| 🔗 **Jira Integration** | Extract PR URLs from Jira comments automatically |
| ⚡ **Parallel Execution** | Batch processing with concurrency control |
| 🔄 **Auto-Retry** | Exponential backoff for reliable operations |
| 🚫 **Author Filtering** | Exclude bot/automated accounts from activity data |

---

## Quick Start

```python
import asyncio
from qm_app.services.github_service.github_pr_service import GitHubPRService

async def main():
    # Initialize service
    service = GitHubPRService()
    
    # Fetch a PR with enhanced details
    pr_data = await service.fetch_pr_data_async(
        "https://github.com/owner/repo/pull/123"
    )
    
    if pr_data.success:
        print(f"📋 Title: {pr_data.pr_title}")
        print(f"👤 Author: {pr_data.author}")
        print(f"📁 Files changed: {pr_data.file_count}")
        print(f"➕ Additions: {pr_data.additions}")
        print(f"➖ Deletions: {pr_data.deletions}")
        
        # NEW: Access commit history
        if pr_data.commits:
            print(f"📦 Commits: {len(pr_data.commits)}")
        
        # NEW: Access file details with patches
        if pr_data.file_details:
            print(f"📄 File details: {len(pr_data.file_details)} files")

asyncio.run(main())
```

---

## Installation & Setup

### Prerequisites

1. **Environment Variables** - Set up your GitHub token in `.env`:

```bash
# .env file
GITHUB_TOKEN=your_github_personal_access_token
GITHUB_ORG=your_organization
```

2. **Redis** - Required for caching (configured via Django settings)

### Import the Service

```python
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import GitHubPRData, GitHubPRContentSummary
```

---

## Usage Examples

### Fetch a Single PR

Retrieve comprehensive data for a single Pull Request:

```python
import asyncio
from qm_app.services.github_service.github_pr_service import GitHubPRService

async def fetch_single_pr():
    service = GitHubPRService()
    
    # Fetch with caching (default)
    pr_data = await service.fetch_pr_data_async(
        pr_url="https://github.com/mstr-kiai/web-dossier/pull/21499"
    )
    
    if pr_data.success:
        print(f"Title: {pr_data.pr_title}")
        print(f"Description: {pr_data.pr_body[:200]}...")
        print(f"Files: {pr_data.file_count}")
        print(f"Changes: +{pr_data.additions} -{pr_data.deletions}")
        
        # Use pr_context for LLM processing
        print(f"\nContext for LLM:\n{pr_data.pr_context}")
    else:
        print(f"❌ Error: {pr_data.error_message}")

asyncio.run(fetch_single_pr())
```

**Bypass Cache for Fresh Data:**

```python
# Always fetch from GitHub API
pr_data = await service.fetch_pr_data_async(
    pr_url="https://github.com/owner/repo/pull/123",
    cache_enabled=False
)
```

### Fetch Multiple PRs

Process multiple PRs in parallel with batch optimization:

```python
async def fetch_multiple_prs():
    service = GitHubPRService()
    
    pr_urls = [
        "https://github.com/owner/repo/pull/123",
        "https://github.com/owner/repo/pull/124",
        "https://github.com/owner/repo/pull/125",
    ]
    
    # Fetch all PRs (uses caching by default)
    pr_data_list = await service.fetch_multiple_prs_async(
        pr_urls,
        batch_size=10  # Control concurrency
    )
    
    # Separate successful and failed
    successful = [pr for pr in pr_data_list if pr.success]
    failed = [pr for pr in pr_data_list if not pr.success]
    
    print(f"✅ Successful: {len(successful)}/{len(pr_data_list)}")
    print(f"❌ Failed: {len(failed)}")
    
    for pr in successful:
        print(f"  - {pr.pr_title} ({pr.file_count} files)")

asyncio.run(fetch_multiple_prs())
```

### Enhanced PR Fetching with File Details and Commits

Fetch PRs with detailed file changes (patches) and commit history:

```python
import asyncio
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import FileChangesFetchConfig

async def fetch_with_details():
    service = GitHubPRService()
    
    # Configure enhanced fetching with author filtering
    config = FileChangesFetchConfig(
        fetch_file_changes=True,
        max_files_per_item=30,
        max_commits_per_pr=50,
        exclude_authors=(
            'dependabot[bot]',
            'github-actions[bot]',
            'renovate[bot]'
        )
    )
    
    pr_urls = [
        "https://github.com/owner/repo/pull/123",
        "https://github.com/owner/repo/pull/124",
    ]
    
    # Fetch with enhanced config
    pr_data_list = await service.fetch_multiple_prs_async(
        pr_urls,
        file_changes_config=config
    )
    
    for pr_data in pr_data_list:
        if pr_data.success and not pr_data.excluded:
            print(f"\n📋 PR #{pr_data.pr_number}: {pr_data.pr_title}")
            print(f"   👤 Author: {pr_data.author}")
            print(f"   📊 State: {pr_data.state}")
            
            # Access commit history
            if pr_data.commits:
                print(f"   📦 Commits: {len(pr_data.commits)}")
                for commit in pr_data.commits[:3]:  # First 3 commits
                    print(f"      - {commit.sha}: {commit.message}")
            
            # Access file details with patches
            if pr_data.file_details:
                print(f"   📄 Files: {len(pr_data.file_details)}")
                for file in pr_data.file_details[:5]:  # First 5 files
                    print(f"      - {file.filename} (+{file.additions}/-{file.deletions})")
        elif pr_data.excluded:
            print(f"\n⏭️  PR #{pr_data.pr_number} excluded (author: {pr_data.author})")

asyncio.run(fetch_with_details())
```

### Extract PRs from Jira Comments

Automatically find PR URLs mentioned in Jira issue comments:

```python
from qm_app.services.jira_service.jira_service import JiraService
from qm_app.services.github_service.github_pr_service import GitHubPRService

async def extract_prs_from_jira():
    jira_service = JiraService()
    github_service = GitHubPRService()
    
    # Step 1: Fetch Jira issue with comments
    issue = await jira_service.get_issue_data_async(
        issue_key="BCVE-5106",
        fetch_comments=True
    )
    
    # Step 2: Extract PR URLs from comments
    pr_urls = GitHubPRService.extract_github_prs_from_comments(
        issue.comments
    )
    
    print(f"Found {len(pr_urls)} PR URLs:")
    for url in pr_urls:
        print(f"  - {url}")
    
    # Step 3: Fetch PR data
    if pr_urls:
        pr_data_list = await github_service.fetch_multiple_prs_async(pr_urls)
        
        for pr_data in pr_data_list:
            if pr_data.success:
                print(f"\n📋 {pr_data.pr_title}")
                print(f"   Files: {pr_data.file_count}, +{pr_data.additions} -{pr_data.deletions}")

asyncio.run(extract_prs_from_jira())
```

### PR Summarization with LLM

Generate AI-powered summaries of Pull Requests:

```python
from qm_app.services.github_service.github_pr_service import (
    GitHubPRService,
    extract_and_summarize_pr_async,
    extract_and_summarize_prs_batch_async
)
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService

async def summarize_prs():
    # Initialize services
    github_service = GitHubPRService()
    llm_service = LLMService()
    prompt_service = PromptTemplateService()
    
    # Single PR summarization
    pr_summary = await extract_and_summarize_pr_async(
        pr_url="https://github.com/org/repo/pull/123",
        github_service=github_service,
        llm_service=llm_service,
        prompt_service=prompt_service
    )
    
    if pr_summary.success:
        print(f"📋 {pr_summary.title}")
        print(f"📝 Summary: {pr_summary.summary}")
        print(f"🔑 Key Changes:")
        for change in pr_summary.key_changes:
            print(f"  - {change}")

asyncio.run(summarize_prs())
```

**Batch Summarization with Progress Tracking:**

```python
async def on_progress(processed: int, total: int, pr_url: str):
    print(f"Progress: {processed}/{total} - {pr_url}")

async def batch_summarize():
    github_service = GitHubPRService()
    llm_service = LLMService()
    prompt_service = PromptTemplateService()
    
    pr_urls = [
        "https://github.com/org/repo/pull/123",
        "https://github.com/org/repo/pull/124",
        "https://github.com/org/repo/pull/125",
    ]
    
    summaries = await extract_and_summarize_prs_batch_async(
        pr_urls=pr_urls,
        github_service=github_service,
        llm_service=llm_service,
        prompt_service=prompt_service,
        progress_callback=on_progress,
        concurrency_limit=3
    )
    
    for summary in summaries:
        if summary.success:
            print(f"✅ {summary.title}: {summary.summary[:100]}...")

asyncio.run(batch_summarize())
```

---

## API Reference

### GitHubPRService

| Method | Description | Parameters |
|--------|-------------|------------|
| `fetch_pr_data_async()` | Fetch single PR | `pr_url`, `cache_enabled=True`, `file_changes_config=None` |
| `fetch_multiple_prs_async()` | Fetch multiple PRs | `pr_urls`, `cache_enabled=True`, `batch_size=10`, `file_changes_config=None` |
| `extract_github_prs_from_comments()` | Extract PR URLs from Jira comments | `comments` (static) |
| `extract_pr_url_parts()` | Parse PR URL to components | `pr_url` (static) |

### Data Models

**GitHubPRData** - PR information container:

```python
@dataclass
class GitHubPRData:
    success: bool           # Fetch successful?
    pr_url: str             # Original URL
    pr_title: str           # PR title
    pr_body: str            # PR description
    file_count: int         # Files changed
    additions: int          # Lines added
    deletions: int          # Lines deleted
    pr_context: str         # Formatted context for LLM
    owner: str              # Repo owner
    repo: str               # Repo name
    pr_number: str          # PR number
    error_message: str      # Error details (if failed)
    # Enhanced fields (v1.2+)
    author: str             # PR author username
    state: str              # PR state ('open', 'closed', 'merged')
    excluded: bool          # True if PR was excluded (e.g., author filtering)
    commits: List[CommitActivityData]   # Commit history for the PR
    file_details: List[FileChangeData]  # Structured file changes with patches
```

**GitHubPRContentSummary** - LLM summary result:

```python
@dataclass(frozen=True)
class GitHubPRContentSummary:
    url: str                # PR URL
    title: str              # PR title
    summary: str            # LLM-generated summary
    key_changes: List[str]  # Key changes identified
    files_changed: int      # Files changed
    additions: int          # Lines added
    deletions: int          # Lines deleted
    success: bool           # Summarization successful?
    error_message: str      # Error details (if failed)
```

**FileChangesFetchConfig** - File changes fetch configuration:

```python
@dataclass(frozen=True)
class FileChangesFetchConfig:
    fetch_file_changes: bool = False  # Opt-in to avoid N+1 by default
    include_patch: bool = True
    max_preview_lines: int = 20
    max_files_per_item: int = 50      # Safety limit
    max_commits_per_pr: int = 50      # Safety limit: Cap commits fetched per PR
    max_patch_size_bytes: int = 50000 # Safety limit: Skip large patches
    priority_extensions: tuple = ('.py', '.ts', '.tsx', '.js', '.jsx', '.java', '.go')
    exclude_patterns: tuple = ('*.lock', 'package-lock.json', ...)
    exclude_authors: tuple = ()       # Author usernames to exclude (case-insensitive)
    max_llm_tokens_per_item: int = 2000
```

**Usage with Author Filtering:**

```python
# Filter out bot accounts from activity fetching
config = FileChangesFetchConfig(
    fetch_file_changes=True,
    exclude_authors=('dependabot[bot]', 'github-actions[bot]', 'renovate[bot]')
)

# Check if an author should be included
if config.should_include_author(commit.author):
    # Process this commit
    ...
```

---

## Configuration

### Service Initialization

```python
# Default (1 hour cache TTL)
service = GitHubPRService()

# Custom cache TTL (30 minutes)
service = GitHubPRService(cache_ttl=1800)

# Custom concurrency
service = GitHubPRService(cache_ttl=3600, max_concurrent=10)
```

### Cache Configuration

| Setting | Default | Description |
|---------|---------|-------------|
| `cache_ttl` | 3600 (1 hour) | Cache time-to-live in seconds |
| Cache key format | `github:pr:<sha256>` | URL-hashed cache keys |

---

## Testing

### Run Unit Tests

```bash
# Activate virtual environment
source .venv/bin/activate

# Run all GitHub service tests
pytest qm_app/services/github_service/tests/ -v

# Run specific test file
pytest qm_app/services/github_service/tests/test_github_integration.py -v

# Run with coverage
pytest qm_app/services/github_service/tests/ --cov=qm_app.services.github_service -v

# Run specifically the FileChangesFetchConfig tests (includes author filtering)
pytest qm_app/services/github_service/tests/test_github_activity_fetching.py::TestFileChangesFetchConfig -v
```


### Manual Testing via Django Shell

```python
# Start Django shell
python manage.py shell_plus

# In the shell:
import asyncio
from qm_app.services.github_service.github_pr_service import GitHubPRService

async def test():
    service = GitHubPRService()
    pr_data = await service.fetch_pr_data_async(
        "https://github.com/owner/repo/pull/123"
    )
    print(f"Success: {pr_data.success}")
    print(f"Title: {pr_data.pr_title}")
    return pr_data

result = asyncio.run(test())
```

---

## Troubleshooting

### Common Issues

| Issue | Solution |
|-------|----------|
| `Invalid GitHub PR URL` | Ensure URL format: `https://github.com/owner/repo/pull/NUMBER` |
| `Rate limit exceeded` | Use caching (`cache_enabled=True`) or reduce batch size |
| `Connection timeout` | Service auto-retries 3 times with exponential backoff |
| `Cache not working` | Verify Redis is running and configured in Django settings |

### Debugging Tips

```python
# Enable verbose logging
import logging
logging.getLogger('github_service').setLevel(logging.DEBUG)

# Check cache status
from django.core.cache import cache
cache_key = service._generate_pr_cache_key(pr_url)
cached_data = cache.get(cache_key)
print(f"Cache hit: {cached_data is not None}")

# Check rate limit
github_client = service.get_github_client()
rate = github_client.get_rate_limit()
print(f"Remaining: {rate.core.remaining}/{rate.core.limit}")
```

### GitHub Token Verification

```bash
# Verify your token works
curl -H "Authorization: token YOUR_TOKEN" https://api.github.com/user
```

---

## Related Documentation

- **[GitHub PR Service Technical Doc](GITHUB_PR_SERVICE.md)** - In-depth technical documentation
- **[GitHub PR Summarization](GITHUB_PR_SUMMARIZATION.md)** - LLM summarization details
- **[Auto Approve Service](AUTO_APPROVE_PR_DESIGN.md)** - PR auto-approval rules
- **[Main GitHub README](../README.md)** - Overall GitHub service documentation

---

## Support

For issues or questions:

1. Check the [Troubleshooting](#troubleshooting) section
2. Review the [technical documentation](GITHUB_PR_SERVICE.md)
3. Run tests to verify your setup
4. Open an issue in the repository

---

**Last Updated**: 2026-01-18  
**Version**: 1.2

### Changelog (v1.2)

- Added `commits` field to `GitHubPRData` for PR commit history
- Added `file_details` field to `GitHubPRData` for structured file changes with patches
- Added `author`, `state`, and `excluded` fields to `GitHubPRData`
- Added `max_commits_per_pr` and `max_patch_size_bytes` safety limits to `FileChangesFetchConfig`
- Implemented author filtering with early exit for excluded PRs
- Implemented parallel fetching of commits and file details with graceful degradation
- State-based caching: only cache closed/merged PRs (open PRs may change)
- See [PR_DETAILS_FETCHING_REFACTOR.md](PR_DETAILS_FETCHING_REFACTOR.md) for design details
