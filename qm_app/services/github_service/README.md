# GitHub Service

Complete GitHub integration for pull request analysis, automated approval, activity tracking, and Tanzu renewal automation.

## Overview

The GitHub Service provides seamless integration with GitHub for:

- **PR Analysis**: Fetch and analyze pull request content
- **PR Summarization**: Use LLM to generate PR summaries
- **Auto-Approval**: Automated PR approval based on rules
- **Activity Tracking**: Fetch user commits and PRs across repositories (NEW)
- **Tanzu Renewal**: Track and automate Tanzu license renewals
- **Caching**: Intelligent caching of PR data

## Quick Start

### Installation

Configured as part of QAnalyst. Set GitHub credentials:

```bash
# In your .env file
GITHUB_TOKEN=your-github-personal-access-token
GITHUB_ORG=your-organization
GITHUB_REPOS=repo1,repo2,repo3
```

### Basic Usage

```python
from qm_app.services.github_service import GitHubService

github = GitHubService()

# Fetch PR information
pr_info = await github.get_pull_request('org/repo', 123)

print(f"Title: {pr_info['title']}")
print(f"Author: {pr_info['author']}")
print(f"Files changed: {pr_info['files_changed']}")

# Get PR summary via LLM
summary = await github.summarize_pr('org/repo', 123)
print(f"Summary: {summary}")
```

## Core Components

### 1. GitHubService (Main Facade)

**File**: `github_service.py`

High-level GitHub operations:

```python
github = GitHubService()

# Get PR details
pr = await github.get_pull_request('owner/repo', 456)

# List PRs
prs = await github.list_pull_requests(
    repo='owner/repo',
    state='open',
    per_page=50
)

# Update PR status
await github.update_pr(
    repo='owner/repo',
    pr_number=456,
    state='closed'
)
```

### 2. GitHub PR Service

**File**: `github_pr_service.py`

Detailed PR operations:

```python
from qm_app.services.github_service.github_pr_service import GitHubPRService

pr_service = GitHubPRService()

# Get PR with comments
pr_with_comments = await pr_service.get_pr_with_comments('owner/repo', 123)

# Get diff
diff = await pr_service.get_pr_diff('owner/repo', 123)

# Get files changed
files = await pr_service.get_changed_files('owner/repo', 123)

```

### 3. PR Summarization Service

**File**: `github_pr_summarization_service.py`

LLM-powered PR analysis:

```python
from qm_app.services.github_service.github_pr_summarization_service import PRSummarizationService

summarizer = PRSummarizationService()

# Generate PR summary
summary = await summarizer.summarize_pr('owner/repo', 123)

print(f"Summary: {summary['summary']}")
print(f"Changes: {summary['changes']}")
print(f"Risk level: {summary['risk_level']}")
```

### 4. Auto-Approve Service

**File**: `github_auto_approve_service.py`

Automated PR approval:

```python
from qm_app.services.github_service.github_auto_approve_service import AutoApproveService

approver = AutoApproveService()

# Check if PR qualifies for auto-approval
can_approve = await approver.can_approve_pr('owner/repo', 123)

if can_approve:
    await approver.approve_pr('owner/repo', 123)
    print("PR approved automatically")
else:
    print("PR requires manual review")
```

### 5. Tanzu Renewal Service

**File**: `tanzu_auto_renewal_service.py`

Tanzu license renewal automation:

```python
from qm_app.services.github_service.tanzu_auto_renewal_service import TanzuRenewalService

renewal = TanzuRenewalService()

# Check for renewal PRs
renewal_prs = await renewal.find_renewal_prs()

# Process renewal
for pr in renewal_prs:
    result = await renewal.process_renewal(pr['repo'], pr['number'])
    print(f"Processed {pr['repo']}: {result['status']}")
```

### 6. GitHub Activity Tracking (NEW)

**Files**: `github_pr_service.py`, `github_activity_summary_service.py`

Track user activity (commits and PRs) across repositories:

```python
from datetime import datetime
from zoneinfo import ZoneInfo
from qm_app.services.github_service.github_pr_service import GitHubPRService

pr_service = GitHubPRService()

# Define time range
start_time = datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC'))
end_time = datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))

# Fetch commits for a user in a repo
commits = await pr_service.fetch_user_commits_async(
    github_user='xuyin_mstr',
    repo='mstr-kiai/web-dossier',
    start_time=start_time,
    end_time=end_time
)

# Fetch PRs for a user in a repo
prs = await pr_service.fetch_user_prs_async(
    github_user='xuyin_mstr',
    repo='mstr-kiai/web-dossier',
    start_time=start_time,
    end_time=end_time
)

# Fetch aggregated activity across multiple repos
activity = await pr_service.fetch_user_activity_async(
    github_user='xuyin_mstr',
    repos=['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
    start_time=start_time,
    end_time=end_time,
    max_concurrent=5,
    check_rate_limit=True
)

print(f"Total commits: {activity.commit_count}")
print(f"Total PRs: {activity.pr_count}")
print(f"Active repos: {', '.join(activity.repos_with_activity)}")
```

**Features:**

- Fetch commits and PRs by user, repo, and time range
- Aggregate activity across multiple repositories
- Concurrency control (default: 5 parallel API calls)
- Rate limit checking before batch operations
- Caching with 1-hour TTL
- Immutable data models for type safety

**See also:** `docs/github_activity_summary/01_IMPLEMENTATION_README.md` for detailed usage

### 7. GitHub Activity Summary API (NEW)

**Files**: `views/github_activity_views/`, `tasks/github_activity_tasks.py`

REST API for generating GitHub activity summaries with Celery background task processing.

#### Endpoints

| Method | Endpoint                                  | Description                  |
| ------ | ----------------------------------------- | ---------------------------- |
| POST   | `/api/github/activity-summary/`           | Start a new summary task     |
| GET    | `/api/github/activity-summary/{task_id}/` | Poll task status and results |

#### Start Task Request

```bash
curl -X POST http://localhost:8000/api/github/activity-summary/ \
    -H "Content-Type: application/json" \
    -d '{
        "start_time": "2026-01-01T00:00:00+08:00",
        "end_time": "2026-01-14T23:59:59+08:00",
        "user_list": ["xuyin_mstr"],
        "repos": ["mstr-kiai/web-dossier"],
        "timezone": "UTC",
        "timeout_per_user": 45
    }'
```

All fields are optional—defaults are loaded from `team_owner.yaml` (users), `auto_approve.yaml` (repos), and today's date range.

#### Task States

| State                | Description                 |
| -------------------- | --------------------------- |
| `PENDING`            | Task is queued              |
| `STARTED`            | Task initialized            |
| `FETCHING`           | Fetching from GitHub API    |
| `SUMMARIZING`        | Generating LLM summaries    |
| `AGGREGATING`        | Aggregating results         |
| `COMPLETED`          | Task completed successfully |
| `FAILED` / `TIMEOUT` | Task failed or timed out    |

#### Python Usage Example

```python
import requests
import time

# Start task
response = requests.post(
    'http://localhost:8000/api/github/activity-summary/',
    json={'user_list': ['xuyin_mstr'], 'timezone': 'UTC'}
)
task_id = response.json()['task_id']

# Poll for completion
while True:
    status = requests.get(
        f'http://localhost:8000/api/github/activity-summary/{task_id}/'
    ).json()

    if status['status'] in ['COMPLETED', 'FAILED', 'TIMEOUT']:
        break
    time.sleep(2)

# Get result
if status['status'] == 'COMPLETED':
    result = status.get('result') or requests.get(status['result_url']).json()
```

**Configuration**: See `config/github_service.yaml` for API settings (max users, timeouts, result storage).

**See also:** `docs/github_activity_summary/06_API_README.md` for full API documentation

## Running Tests

### Run All Tests

```bash
pytest qm_app/services/github_service/tests/ -v
```

### Run Specific Components

```bash
# PR service tests
pytest qm_app/services/github_service/tests/test_github_pr_service.py -v

# Summarization tests
pytest qm_app/services/github_service/tests/test_github_pr_summarization_service.py -v

# Auto-approve tests
pytest qm_app/services/github_service/tests/test_github_auto_approve_service.py -v
```

## Configuration

### GitHub Settings

```python
GITHUB_CONFIG = {
    'token': 'your-token',
    'org': 'your-org',
    'cache_enabled': True,
    'cache_ttl': 3600,  # 1 hour
}
```

### Auto-Approval Rules

```yaml
auto_approve_rules:
  - path_pattern: "docs/**"
    approval: true
  - path_pattern: "*.md"
    approval: true
  - size_threshold: 50 # Lines changed
    approval: true
```

## Advanced Usage

### Batch PR Processing

```python
repos = ['org/repo1', 'org/repo2', 'org/repo3']

for repo in repos:
    prs = await github.list_pull_requests(repo, state='open')

    for pr in prs:
        # Summarize
        summary = await github.summarize_pr(repo, pr['number'])

        # Auto-approve if eligible
        if summary['risk_level'] == 'low':
            await github.approve_pr(repo, pr['number'])
```

### PR Analytics

```python
# Get PR statistics
stats = await github.get_pr_statistics(
    repo='owner/repo',
    days=30
)

print(f"Total PRs: {stats['total']}")
print(f"Avg review time: {stats['avg_review_time']}")
print(f"Approval rate: {stats['approval_rate']}")
```

## Troubleshooting

### Authentication Issues

```bash
# Verify token
curl -H "Authorization: token YOUR_TOKEN" https://api.github.com/user
```

### Rate Limiting

```python
# Check rate limit
rate_limit = await github.get_rate_limit()
print(f"Remaining: {rate_limit['remaining']}/{rate_limit['limit']}")
```

## Integration Examples

### With JIRA Service

```python
from qm_app.services.github_service import GitHubService
from qm_app.services.jira_service import JiraService

github = GitHubService()
jira = JiraService()

# Monitor PRs and create JIRA issues
prs = await github.list_pull_requests('org/repo', state='open')

for pr in prs:
    if pr['review_comments'] > 5:
        # Create JIRA issue
        await jira.create_issue(
            project='DEV',
            summary=f"PR review required: {pr['title']}",
            description=f"PR: {pr['html_url']}"
        )
```

### With LLM Service

```python
from qm_app.services.github_service import GitHubService
from qm_app.services.llm import LLMService

github = GitHubService()
llm = LLMService()

# Get PR and generate smart review comment
pr = await github.get_pull_request('org/repo', 123)
diff = await github.get_pr_diff('org/repo', 123)

# Use LLM to generate review
review_comment = await llm.invoke(
    prompt=f"Code review for:\n{diff}\n\nProvide specific feedback"
)

# Post comment
await github.add_pr_comment('org/repo', 123, review_comment)
```

## Documentation

For details:

- `docs/` - Design documentation
- Test files for usage examples

## Contributing

1. Add tests for new PR operations
2. Document auto-approval rules
3. Run tests: `pytest qm_app/services/github_service/`

### 8. File Change Configuration (Two-Tier Filtering)

**File**: `models/models.py`

Control which files include patch content vs. metadata only:

```python
from qm_app.services.github_service.models.models import FileChangesFetchConfig
from qm_app.services.github_service.github_pr_service import GitHubPRService

# Configure two-tier filtering
config = FileChangesFetchConfig(
    fetch_file_changes=True,
    # Tier 1: Completely exclude these files (not in results)
    exclude_patterns=(
        '*.lock',
        'package-lock.json',
        'yarn.lock',
        '*.min.js',
        '*.min.css',
        '*.map'
    ),
    # Tier 2: Include metadata only (no patch content)
    skip_details_patterns=(
        '*.md',
        '*.txt',
        '*.css',
        'docs/*',
        'LICENSE*',
        'CHANGELOG*'
    )
)

# Use with fetch_multiple_prs_async
pr_service = GitHubPRService()
results = await pr_service.fetch_multiple_prs_async(
    pr_urls=['https://github.com/owner/repo/pull/123'],
    file_changes_config=config
)

# Results:
# - Python files: Full patch content
# - Markdown files: Filename, status, +/- lines (no patch)
# - Lock files: Completely excluded
```

**File Inclusion Modes:**

| Mode          | Description                              | Use Case                           |
|---------------|------------------------------------------|------------------------------------|
| `full`        | Include file with complete patch content | Code files (.py, .ts, .tsx)        |
| `metadata_only` | Include stats but skip patch          | Docs, styling (.md, .css)          |
| `exclude`     | Completely omit from results             | Generated files (.lock, .min.js)   |

**Configuration Methods:**

```python
config = FileChangesFetchConfig(
    skip_details_patterns=('*.md', '*.css')
)

# Check a single file
config.should_skip_file_details("README.md")  # True
config.should_include_file("package-lock.json")  # False (uses exclude_patterns)
config.get_file_inclusion_mode("main.py")  # 'full'
config.get_file_inclusion_mode("docs/api.md")  # 'metadata_only'
```

**Benefits:**
- Reduces token usage for LLM processing
- Tracks file changes without fetching large diffs
- Improves performance for PRs with many docs/config files
- Memory-efficient when processing many PRs

**See also:** `docs/FETCH_MULTIPLE_PRS_EXCLUDE_PATTERNS_TDD_PLAN.md` for design details

## Changelog

### 2026-01-24

- **Two-Tier File Filtering**: Added `skip_details_patterns` to `FileChangesFetchConfig` for including files with metadata only (no patch content). This enables:
  - `skip_details_patterns`: Glob patterns for files to include without patch (e.g., `*.md`, `docs/*`)
  - `should_skip_file_details(filename)`: Check if file should skip patch fetching
  - `get_file_inclusion_mode(filename)`: Returns `'exclude'`, `'metadata_only'`, or `'full'`
  - **Benefit**: Reduces token usage and memory when processing PRs with many documentation files

### 2026-01-18

- **FETCH_COMMITS Feature Flag**: Added `FETCH_COMMITS` feature flag (default: `False`) to `github_pr_service.py` that controls whether commit data is fetched from the GitHub API. When disabled:
  - `_fetch_pr_commits_async()` returns empty list
  - `fetch_user_commits_async()` returns empty list
  - `_fetch_commits_for_single_repo()` returns empty list
  - **Benefit**: Reduces API rate limit usage since PR metadata already contains file changes, additions, and deletions

## Support

For issues:

1. Check troubleshooting section
2. Review test files
3. Check GitHub API docs
4. Open an issue in the repository
