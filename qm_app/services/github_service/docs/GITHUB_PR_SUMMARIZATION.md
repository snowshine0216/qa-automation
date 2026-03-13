# GitHub PR Summarization Service

## Overview

The **GitHubPRSummarizationService** is a specialized service that extends `GitHubPRService` to provide LLM-powered summarization of GitHub Pull Requests. It combines PR data fetching capabilities with intelligent content analysis using Large Language Models (LLMs).

**Class Hierarchy**:
```
GitHubBaseService
    ↓
GitHubPRService (PR data fetching)
    ↓
GitHubPRSummarizationService (LLM-powered summarization)
```

**Key Features**:
- **Inherits PR Fetching**: All `GitHubPRService` methods available (fetch_pr_data_async, fetch_multiple_prs_async, etc.)
- **LLM-Powered Summarization**: Generate PR summaries using `async_cached_chain_invoke` with JSON output
- **Configurable Prompts**: Customizable prompt templates via PromptTemplateService
- **Batch Processing**: Parallel summarization with progress tracking
- **Dual Caching**: PR data caching (from parent) + LLM response caching
- **Structured Output**: JSON-formatted responses for reliable parsing

**Location**: `qm_app/services/github_service/github_pr_summarization_service.py`

**Related Documentation**: 
- [GitHub PR Service](GITHUB_PR_SERVICE.md) - Parent class with core PR data fetching functionality
- [Jira Content Service Design](../../jira_service/docs/JIRA_CONTENT_SERVICE_DESIGN.md) - Integration patterns

---

## Data Models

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
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

service = GitHubPRSummarizationService()
pr_summary = await service.summarize_pr_async(
    pr_url="https://github.com/org/repo/pull/123"
)

if pr_summary.success:
    print(f"PR: {pr_summary.title}")
    print(f"Summary: {pr_summary.summary}")
    print(f"Key Changes:")
    for change in pr_summary.key_changes:
        print(f"  - {change}")
```

---

## Service Initialization

### GitHubPRSummarizationService Class

```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

# Initialize with default settings
service = GitHubPRSummarizationService()

# Initialize with custom cache TTL and LLM/prompt services
service = GitHubPRSummarizationService(
    cache_ttl=3600,  # PR data cache (inherited from GitHubPRService)
    llm_service=custom_llm_service,
    prompt_service=custom_prompt_service
)
```

**Constructor Parameters**:
- `cache_ttl`: Cache time-to-live for PR data in seconds (default: 3600 = 1 hour)
- `llm_service`: Optional LLMService instance (creates default if not provided)
- `prompt_service`: Optional PromptTemplateService instance (creates default if not provided)

**Inherited Methods** (from `GitHubPRService`):
- `fetch_pr_data_async()` - Fetch single PR data with caching
- `fetch_multiple_prs_async()` - Batch PR fetching with parallel execution
- `extract_github_prs_from_comments()` - Extract PR URLs from Jira comments (static)
- `extract_pr_url_parts()` - Parse PR URL components (static)

---

## Core Summarization Methods

### 1. Single PR Extraction and Summarization

Extract and summarize a single GitHub PR using LLM.

**Method**: `summarize_pr_async(pr_url: str, prompt_name: str = "github_pr_summarization") -> GitHubPRContentSummary`

**Parameters**:
- `pr_url`: GitHub PR URL (e.g., `'https://github.com/owner/repo/pull/123'`)
- `prompt_name`: Name of prompt template to use (default: `"github_pr_summarization"`)

**Returns**: `GitHubPRContentSummary` object with LLM-generated summary

**LLM Integration**:
- Uses `async_cached_chain_invoke` for cached LLM calls
- Output format: **JSON** for structured parsing
- Configurable prompts via `PromptTemplateService`

**Example**:
```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

async def summarize_single_pr():
    service = GitHubPRSummarizationService()
    
    pr_summary = await service.summarize_pr_async(
        pr_url="https://github.com/org/repo/pull/123",
        prompt_name="github_pr_summarization"  # Configurable prompt
    )
    
    if pr_summary.success:
        print(f"Title: {pr_summary.title}")
        print(f"Summary: {pr_summary.summary}")
        print(f"Key Changes:")
        for change in pr_summary.key_changes:
            print(f"  - {change}")
    else:
        print(f"Error: {pr_summary.error_message}")

asyncio.run(summarize_single_pr())
```

**Implementation Strategy**:
1. Use `self.fetch_pr_data_async(pr_url)` to get `GitHubPRData` (inherited method)
2. Extract PR context from `GitHubPRData.pr_context` (pre-formatted for LLM)
3. Build prompt using `self.prompt_service.get_prompt(prompt_name)`
4. Call LLM using `self.llm_service.async_cached_chain_invoke()` with JSON output format
5. Parse LLM JSON response to extract summary and key changes
6. Return `GitHubPRContentSummary` with results
7. Handle errors gracefully (return error state if PR fetch or LLM fails)

---

### 2. Batch PR Extraction and Summarization

Extract and summarize multiple GitHub PRs in parallel with progress tracking.

**Method**: `summarize_prs_batch_async(pr_urls: List[str], prompt_name: str = "github_pr_summarization", progress_callback: Optional[AsyncProgressCallback] = None, concurrency_limit: int = 3) -> List[GitHubPRContentSummary]`

**Parameters**:
- `pr_urls`: List of GitHub PR URLs
- `prompt_name`: Name of prompt template to use (default: `"github_pr_summarization"`)
- `progress_callback`: Optional async callback `(processed, total, pr_url) -> Awaitable[None]`
- `concurrency_limit`: Maximum concurrent LLM operations (default: `3`)

**Returns**: List of `GitHubPRContentSummary` objects

**Type Alias**:
```python
AsyncProgressCallback = Callable[[int, int, str], Awaitable[None]]
```

**Example 1: Basic Batch Summarization**:
```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

async def summarize_multiple_prs():
    service = GitHubPRSummarizationService()
    
    pr_urls = [
        "https://github.com/org/repo/pull/123",
        "https://github.com/org/repo/pull/124",
        "https://github.com/org/repo/pull/125",
    ]
    
    pr_summaries = await service.summarize_prs_batch_async(pr_urls)
    
    successful = [s for s in pr_summaries if s.success]
    print(f"Summarized {len(successful)}/{len(pr_summaries)} PRs")
    
    for summary in successful:
        print(f"  - {summary.title}: {summary.summary[:100]}...")

asyncio.run(summarize_multiple_prs())
```

**Example 2: With Progress Callback**:
```python
async def summarize_with_progress():
    service = GitHubPRSummarizationService()
    
    async def on_progress(processed: int, total: int, pr_url: str):
        print(f"Progress: {processed}/{total} - {pr_url}")
    
    pr_summaries = await service.summarize_prs_batch_async(
        pr_urls=pr_urls,
        progress_callback=on_progress,
        concurrency_limit=3  # Limit concurrent LLM calls
    )
    
    return pr_summaries
```

**Example 3: Custom Prompt Template**:
```python
async def summarize_with_custom_prompt():
    service = GitHubPRSummarizationService()
    
    # Use a different prompt template for specific use cases
    pr_summaries = await service.summarize_prs_batch_async(
        pr_urls=pr_urls,
        prompt_name="github_pr_security_review"  # Custom prompt for security review
    )
    
    return pr_summaries
```

**Implementation Strategy**:
1. Use `self.fetch_multiple_prs_async(pr_urls)` to fetch all PRs in parallel (inherited method)
2. Filter successful PR fetches (where `GitHubPRData.success == True`)
3. For each successful PR, extract `pr_context` for LLM processing
4. Create semaphore for LLM concurrency control (limit concurrent LLM calls)
5. Process summaries in parallel using `asyncio.gather()`
6. Call `progress_callback` after each summary if provided
7. Use `self.llm_service.async_cached_chain_invoke()` for each LLM call with JSON output
8. Return list of `GitHubPRContentSummary` objects (including failed ones with error messages)

---

## LLM Integration Details

### async_cached_chain_invoke

The summarization functions use `async_cached_chain_invoke` from `LLMService` for efficient, cached LLM calls.

**Key Features**:
- **Caching**: Results are cached to avoid redundant LLM calls
- **JSON Output**: Responses are parsed as JSON for structured data extraction
- **Retry Logic**: Built-in retry with exponential backoff using `tenacity`
- **Async**: Non-blocking async/await pattern

**Example LLM Call**:
```python
from qm_app.services.llm.llm_service import LLMService

async def call_llm_for_summary(pr_context: str, prompt_name: str):
    llm_service = LLMService()
    prompt_service = PromptTemplateService()
    
    # Get prompt template
    prompt = prompt_service.get_prompt(prompt_name)
    
    # Call LLM with JSON output format
    response = await llm_service.async_cached_chain_invoke(
        prompt=prompt,
        context={"pr_context": pr_context},
        output_format="json"  # Ensures JSON response
    )
    
    # Parse JSON response
    summary_data = response  # Already parsed as dict
    return GitHubPRContentSummary(
        url=pr_url,
        summary=summary_data.get("summary"),
        key_changes=summary_data.get("key_changes", []),
        success=True
    )
```

### JSON Output Format

The LLM is configured to output structured JSON for reliable parsing:

**Expected LLM Response Format**:
```json
{
  "summary": "A concise 1-2 sentence summary of the PR purpose and impact.",
  "key_changes": [
    "Added new authentication middleware",
    "Refactored database connection pooling",
    "Updated unit tests for user service"
  ],
  "impact_areas": [
    "authentication",
    "database",
    "testing"
  ]
}
```

---

## Prompt Templates

### Required Prompt Template

Create the prompt template in `qm_app/services/prompt_templates/prompt_template_files/`

#### `github_pr_summarization.yaml`

```yaml
name: github_pr_summarization
description: Summarize GitHub Pull Request content
version: "1.0"

system_prompt: |
  You are a code review expert. Analyze GitHub Pull Requests and provide
  clear, technical summaries of the changes and their impact.
  
  Always respond with valid JSON in the specified format.

user_prompt: |
  Analyze the following GitHub Pull Request:
  
  **PR URL**: {pr_url}
  **Title**: {title}
  
  **Description**:
  {body}
  
  **Changes**:
  - Files changed: {files_changed}
  - Additions: {additions}
  - Deletions: {deletions}
  
  Please provide a JSON response with:
  1. A concise summary of the PR purpose (1-2 sentences)
  2. Key changes made (bullet points)
  3. Potential impact or areas affected
  
  Response format:
  {
    "summary": "<concise summary>",
    "key_changes": ["<change 1>", "<change 2>", ...],
    "impact_areas": ["<area 1>", "<area 2>", ...]
  }

output_format: json
temperature: 0.3
max_tokens: 800
```

### Custom Prompt Examples

#### Security-Focused Review (`github_pr_security_review.yaml`)

```yaml
name: github_pr_security_review
description: Security-focused GitHub PR analysis
version: "1.0"

system_prompt: |
  You are a security expert analyzing GitHub Pull Requests for potential
  security issues, vulnerabilities, and best practices.
  
  Always respond with valid JSON.

user_prompt: |
  Analyze the following PR for security implications:
  
  {pr_context}
  
  Provide a JSON response with:
  {
    "summary": "<security-focused summary>",
    "security_concerns": ["<concern 1>", ...],
    "recommendations": ["<recommendation 1>", ...],
    "risk_level": "low|medium|high"
  }

output_format: json
temperature: 0.2
max_tokens: 1000
```

---

## Integration Patterns

### Pattern 1: Integration with Jira Content Service

```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService
from qm_app.services.jira_service.jira_service import JiraService

async def process_jira_issue_with_prs(issue_key: str):
    """Extract and summarize PRs from a Jira issue."""
    jira_service = JiraService()
    summarization_service = GitHubPRSummarizationService()
    
    # Step 1: Fetch Jira issue with comments
    issue = await jira_service.get_issue_data_async(
        issue_key=issue_key,
        fetch_comments=True
    )
    
    # Step 2: Extract PR URLs from comments (using inherited static method)
    pr_urls = GitHubPRSummarizationService.extract_github_prs_from_comments(
        issue.comments
    )
    
    if not pr_urls:
        return []
    
    # Step 3: Fetch and summarize PRs in parallel
    pr_summaries = await summarization_service.summarize_prs_batch_async(pr_urls)
    
    return pr_summaries
```

### Pattern 2: RCA Automation Integration

```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

async def generate_rca_with_pr_summaries(issue_key: str):
    """Generate RCA content including PR summaries."""
    summarization_service = GitHubPRSummarizationService()
    
    # Extract PR URLs from issue
    pr_urls = extract_pr_urls_from_issue(issue_key)
    
    # Summarize PRs
    pr_summaries = await summarization_service.summarize_prs_batch_async(pr_urls)
    
    # Build RCA content with PR summaries
    rca_content = build_rca_content(
        issue_key=issue_key,
        pr_summaries=pr_summaries
    )
    
    return rca_content
```

### Pattern 3: QA Plan Service Integration

```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

async def analyze_qa_plan_prs(qa_plan_issues: List[str]):
    """Analyze PRs across multiple QA plan issues."""
    summarization_service = GitHubPRSummarizationService()
    
    # Collect all PR URLs from issues
    all_pr_urls = []
    for issue_key in qa_plan_issues:
        pr_urls = extract_pr_urls_from_issue(issue_key)
        all_pr_urls.extend(pr_urls)
    
    # Remove duplicates
    unique_pr_urls = list(set(all_pr_urls))
    
    # Batch summarize all PRs
    pr_summaries = await summarization_service.summarize_prs_batch_async(
        pr_urls=unique_pr_urls,
        concurrency_limit=5  # Higher limit for QA plan
    )
    
    return pr_summaries
```

---

## Error Handling

### Principles

1. **Graceful Degradation**: Return partial results when some PRs fail
2. **Error State in Results**: Use `success` flag and `error_message` field
3. **No Exception Propagation**: Catch and log errors, return error states
4. **Retry Logic**: Built-in retry for transient LLM errors

### Example Error Handling

```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService
import logging

logger = logging.getLogger(__name__)

async def summarize_with_error_handling():
    service = GitHubPRSummarizationService()
    
    pr_urls = [
        "https://github.com/org/repo/pull/123",  # Valid
        "https://github.com/org/repo/pull/999999",  # May not exist
        "invalid-url",  # Invalid URL
    ]
    
    pr_summaries = await service.summarize_prs_batch_async(pr_urls)
    
    # Separate successful and failed
    successful = [s for s in pr_summaries if s.success]
    failed = [s for s in pr_summaries if not s.success]
    
    # Process successful summaries
    for summary in successful:
        process_summary(summary)
    
    # Log failures
    for summary in failed:
        logger.warning(f"Failed to summarize {summary.url}: {summary.error_message}")
    
    # Continue with partial results
    return successful
```

---

## Performance Considerations

### Caching Benefits

**LLM Caching**:
- `async_cached_chain_invoke` caches LLM responses
- Repeated summarization requests return cached results
- Significantly reduces LLM API costs and latency

**PR Data Caching**:
- GitHub PR data is cached by `GitHubPRService`
- See [GitHub PR Service - Caching Strategy](GITHUB_PR_SERVICE.md#caching-strategy)

### Concurrency Control

**Default Limits**:
- PR fetching: 10 concurrent requests (configurable via `batch_size`)
- LLM calls: 3 concurrent requests (configurable via `concurrency_limit`)

**Rationale**:
- Lower LLM concurrency to avoid rate limits
- Higher PR fetching concurrency for faster data retrieval

**Custom Configuration**:
```python
service = GitHubPRSummarizationService()

# High-throughput configuration
pr_summaries = await service.summarize_prs_batch_async(
    pr_urls=pr_urls,
    concurrency_limit=5  # Increase for higher throughput
)
```

### Performance Metrics

**Without Caching**:
- 10 PRs: ~60-90 seconds (fetch + LLM)
- 50 PRs: ~300-450 seconds

**With Caching (50% hit rate)**:
- 10 PRs: ~30-45 seconds
- 50 PRs: ~150-225 seconds

**With Caching (90% hit rate)**:
- 10 PRs: ~10-15 seconds
- 50 PRs: ~50-75 seconds

---

## Best Practices

### 1. Use Progress Callbacks for Long Operations

```python
service = GitHubPRSummarizationService()

async def on_progress(processed: int, total: int, pr_url: str):
    logger.info(f"Summarizing PRs: {processed}/{total}")
    # Update UI or database with progress

pr_summaries = await service.summarize_prs_batch_async(
    pr_urls=pr_urls,
    progress_callback=on_progress
)
```

### 2. Handle Partial Failures

```python
# Don't fail entire operation if some PRs fail
successful = [s for s in pr_summaries if s.success]

if successful:
    # Process what we have
    process_summaries(successful)
```

### 3. Use Custom Prompts for Specific Use Cases

```python
service = GitHubPRSummarizationService()

# Security review
security_summaries = await service.summarize_prs_batch_async(
    pr_urls=pr_urls,
    prompt_name="github_pr_security_review"
)

# Performance review
perf_summaries = await service.summarize_prs_batch_async(
    pr_urls=pr_urls,
    prompt_name="github_pr_performance_review"
)
```

### 4. Adjust Concurrency Based on Load

```python
service = GitHubPRSummarizationService()

# Low load - higher concurrency
pr_summaries = await service.summarize_prs_batch_async(
    pr_urls=pr_urls,
    concurrency_limit=5
)

# High load - lower concurrency to avoid rate limits
pr_summaries = await service.summarize_prs_batch_async(
    pr_urls=pr_urls,
    concurrency_limit=2
)
```

---

## Related Documentation

- [GitHub PR Service](GITHUB_PR_SERVICE.md) - Core PR data fetching functionality
- [Jira Content Service Design](../../jira_service/docs/JIRA_CONTENT_SERVICE_DESIGN.md) - Integration patterns
- [LLM Service](../../llm/llm_service.py) - LLM integration with `async_cached_chain_invoke`
- [Prompt Template Service](../../prompt_templates/prompt_template_service.py) - Configurable prompt templates
- [RCA Automation Service](../../rca_automation_service/README.md) - Uses PR summaries for root cause analysis

---

## Version History

### Version 2.0 (2025-11-27)
**Service Class Architecture**

**Breaking Changes**:
- Converted from standalone functions to `GitHubPRSummarizationService` class
- Inherits from `GitHubPRService` for PR data fetching capabilities
- Simplified API - no need to pass service instances to functions

**Features**:
- ✅ `GitHubPRSummarizationService` class inheriting from `GitHubPRService`
- ✅ Single PR summarization with `summarize_pr_async()`
- ✅ Batch PR summarization with `summarize_prs_batch_async()`
- ✅ Configurable prompts via `PromptTemplateService`
- ✅ JSON output format for structured responses
- ✅ Dual caching: PR data + LLM responses
- ✅ Progress callbacks for batch operations
- ✅ Concurrency control for LLM API rate management
- ✅ `GitHubPRContentSummary` data model

### Version 1.0 (2025-11-27)
**Initial Release** (Standalone Functions)

**Features**:
- ✅ Standalone functions `extract_and_summarize_pr_async()` and `extract_and_summarize_prs_batch_async()`
- ✅ Basic LLM-powered summarization

---

**Document Version**: 2.0  
**Last Updated**: 2025-11-27  
**Author**: Documentation Team  
**Status**: Complete
