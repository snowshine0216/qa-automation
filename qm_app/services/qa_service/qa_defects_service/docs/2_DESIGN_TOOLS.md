# QA Defects Service - Phase 2 Tools Design

## Overview

This document details the design of the **Phase 2: Core Tooling (Data Fetching & Parsing)** function tools for the QA Defects Service. These are standard tools that wrap existing services to interface with Jira and GitHub.

**Design Reference**: `0_1_IMPLEMENTATION_PLAN.md` - Phase 2

**OpenAI Agents SDK Reference**: [Function Tools](https://openai.github.io/openai-agents-python/tools/)

**File Implementation**: `qm_app/services/qa_service/qa_defects_service/tools/standard_tools.py`

---

## Design Principles

### 1. OpenAI Agents SDK Function Tool Pattern

All tools follow the `@function_tool` decorator pattern from the OpenAI Agents SDK:

```python
from agents import function_tool

@function_tool
async def my_tool(param1: str, param2: int = 10) -> MyOutputModel:
    """
    Tool description used by the LLM.

    Args:
        param1: Description of param1.
        param2: Description of param2.

    Returns:
        MyOutputModel with results.
    """
    # Implementation
    return MyOutputModel(...)
```

### 2. Model Type Selection

| Boundary Type                  | Model Type    | Rationale                                         |
| ------------------------------ | ------------- | ------------------------------------------------- |
| **Tool Output (LLM consumes)** | **Pydantic**  | JSON schema generation, validation, serialization |
| **Tool Input (complex types)** | **Pydantic**  | Automatic argument parsing by SDK                 |
| **Internal Result Containers** | **dataclass** | Internal processing, not exposed to LLM           |

### 3. Error Handling Strategy

- Tools should **never raise exceptions** that crash the agent loop
- Use `success: bool` and `error_message: Optional[str]` fields in output models
- Partial results are preferred over complete failures

---

## Tool Output Models (Pydantic)

> **Location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_tool_models.py`

### `JqlSearchResult`

Output model for JQL-based issue key search.

```python
from pydantic import BaseModel, Field
from typing import List

class JqlSearchResult(BaseModel):
    """
    Result of fetch_issue_keys_by_jql_tool.

    Contains issue keys matching a JQL query with pagination metadata.
    """
    issue_keys: List[str] = Field(
        ...,
        description="List of Jira issue keys matching the query"
    )
    total: int = Field(
        ...,
        description="Total number of issues matching the query (may exceed returned count)"
    )
    truncated: bool = Field(
        False,
        description="True if results were truncated due to max limit"
    )
    jql_query: str = Field(
        ...,
        description="The JQL query that was executed"
    )
    success: bool = Field(True, description="Whether the search succeeded")
    error_message: Optional[str] = Field(None, description="Error message if search failed")
```

### `JiraContentItem`

Output model for a single Jira issue's extracted content.

```python
from pydantic import BaseModel, Field
from typing import List, Optional

class JiraContentItem(BaseModel):
    """
    Extracted content from a single Jira issue.

    Used as an element in BatchJiraContentResult.
    """
    issue_key: str = Field(..., description="Jira issue key (e.g., BCDA-7997)")
    summary: str = Field(..., description="Issue summary/title")
    description: str = Field("", description="Issue description text")
    status: str = Field("", description="Current Jira status")
    priority: str = Field("", description="Jira priority field")
    issue_link: str = Field("", description="Full Jira URL")
    comments: List[str] = Field(
        default_factory=list,
        description="List of comment texts"
    )
    pr_urls: List[str] = Field(
        default_factory=list,
        description="GitHub PR URLs extracted from description/comments"
    )
    success: bool = Field(True, description="Whether extraction succeeded for this issue")
    error_message: Optional[str] = Field(None, description="Error message if extraction failed")
```

### `BatchJiraContentResult`

Aggregated result for batch Jira content extraction.

```python
from pydantic import BaseModel, Field
from typing import List

class BatchJiraContentResult(BaseModel):
    """
    Result of batch_extract_jira_content_tool.

    Contains extracted content for multiple Jira issues with aggregated stats.
    """
    items: List[JiraContentItem] = Field(
        ...,
        description="List of extracted Jira content items"
    )
    total_requested: int = Field(
        0,
        description="Number of issues requested"
    )
    successful_count: int = Field(
        0,
        description="Number of successfully extracted issues"
    )
    failed_count: int = Field(
        0,
        description="Number of failed extractions"
    )
    all_pr_urls: List[str] = Field(
        default_factory=list,
        description="Deduplicated list of all PR URLs found across all issues"
    )
    success: bool = Field(True, description="Whether the batch operation succeeded overall")
    error_message: Optional[str] = Field(None, description="Error message if batch failed completely")

    @property
    def successful_items(self) -> List[JiraContentItem]:
        """Get only successfully extracted items."""
        return [item for item in self.items if item.success]

    @property
    def failed_items(self) -> List[JiraContentItem]:
        """Get only failed items."""
        return [item for item in self.items if not item.success]
```

### `GitHubPRItem`

Output model for a single GitHub PR's data.

**Enhanced**: Now includes detailed file change summaries and commit summaries using `FileChangeData.to_llm_summary()` and `CommitActivityData.get_llm_summary()` methods.

```python
from pydantic import BaseModel, Field
from typing import List, Optional

class GitHubPRItem(BaseModel):
    """
    Data extracted from a single GitHub Pull Request.

    Used as an element in BatchPRResult.

    Enhanced with:
    - changed_files_details: LLM-friendly file change summaries
    - commits_summary: LLM-friendly commit summaries
    """
    pr_url: str = Field(..., description="GitHub PR URL")
    title: str = Field("", description="PR title")
    body: str = Field("", description="PR description/body")
    state: str = Field("", description="PR state (open, closed, merged)")
    additions: int = Field(0, description="Lines added")
    deletions: int = Field(0, description="Lines deleted")
    changed_files: int = Field(0, description="Number of changed files")
    # NEW: Detailed file changes using FileChangeData.to_llm_summary()
    changed_files_details: List[str] = Field(
        default_factory=list,
        description="LLM-friendly summaries of each file change (from FileChangeData.to_llm_summary())"
    )
    # NEW: Commit summaries using CommitActivityData.get_llm_summary()
    commits_summary: List[str] = Field(
        default_factory=list,
        description="LLM-friendly summaries of commits (from CommitActivityData.get_llm_summary())"
    )
    comments_summary: str = Field(
        "",
        description="Summary of PR review comments"
    )
    merged: bool = Field(False, description="Whether PR was merged")
    excluded: bool = Field(False, description="Whether PR was excluded due to author filtering")
    success: bool = Field(True, description="Whether fetch succeeded for this PR")
    error_message: Optional[str] = Field(None, description="Error message if fetch failed")
```

### `BatchPRResult`

Aggregated result for batch PR fetching.

```python
from pydantic import BaseModel, Field
from typing import List, Dict, Optional

class BatchPRResult(BaseModel):
    """
    Result of fetch_multiple_prs_tool.

    Contains PR data for multiple GitHub PRs with aggregated stats.
    """
    items: List[GitHubPRItem] = Field(
        ...,
        description="List of fetched PR data items"
    )
    total_requested: int = Field(
        0,
        description="Number of PRs requested"
    )
    successful_count: int = Field(
        0,
        description="Number of successfully fetched PRs"
    )
    failed_count: int = Field(
        0,
        description="Number of failed PR fetches"
    )
    success: bool = Field(True, description="Whether the batch operation succeeded overall")
    error_message: Optional[str] = Field(None, description="Error message if batch failed completely")

    def get_pr_by_url(self, url: str) -> Optional[GitHubPRItem]:
        """Get PR data by URL."""
        return next((item for item in self.items if item.pr_url == url), None)

    def to_url_map(self) -> Dict[str, GitHubPRItem]:
        """Convert to URL -> PRItem mapping for lookup."""
        return {item.pr_url: item for item in self.items if item.success}
```

### `IssueKeyExtractResult`

Output model for URL parsing utility.

```python
from pydantic import BaseModel, Field
from typing import Optional

class IssueKeyExtractResult(BaseModel):
    """
    Result of extract_issue_key_from_jira_url_tool.

    Contains extracted issue key from a Jira URL.
    """
    issue_key: Optional[str] = Field(
        None,
        description="Extracted issue key (e.g., BCDA-7997), None if extraction failed"
    )
    original_url: str = Field(..., description="The original URL that was parsed")
    success: bool = Field(True, description="Whether extraction succeeded")
    error_message: Optional[str] = Field(None, description="Error message if extraction failed")
```

### `DefectContextItem`

**NEW**: A unified object containing the Jira issue and its resolved PR details. This object provides a self-contained "Defect Context" for the LLM.

```python
from pydantic import BaseModel, Field
from typing import List, Optional

class DefectContextItem(BaseModel):
    """
    A unified object containing the Jira issue and its resolved PR details.

    This is what the LLM should see: a complete unit of work.
    """
    issue: JiraContentItem = Field(..., description="The Jira issue content")
    related_prs: List[GitHubPRItem] = Field(
        default_factory=list,
        description="List of fully fetched GitHub PRs linked to this issue"
    )
    success: bool = Field(True, description="Whether context assembly succeeded")
    error_message: Optional[str] = Field(None, description="Error message if context assembly failed")
```

### `BatchDefectContextResult`

**NEW**: Aggregated result of `fetch_defect_context_tool`.

```python
from pydantic import BaseModel, Field
from typing import List, Optional

class BatchDefectContextResult(BaseModel):
    """
    Result of fetch_defect_context_tool.

    Contains unified defect contexts (Jira + PRs) for multiple issues.
    """
    items: List[DefectContextItem] = Field(
        default_factory=list,
        description="List of unified defect contexts"
    )
    total_requested: int = Field(0, description="Number of issues requested")
    successful_count: int = Field(0, description="Number of successfully assembled contexts")
    failed_count: int = Field(0, description="Number of failed contexts")
    success: bool = Field(True, description="Whether the batch operation succeeded overall")
    error_message: Optional[str] = Field(None, description="Error message if batch failed")
```

---

## Function Tools Implementation

> **Location**: `qm_app/services/qa_service/qa_defects_service/tools/standard_tools.py`

### Task 2.1: Jira Tools

#### `fetch_issue_keys_by_jql_tool`

Executes a JQL query to get a list of issue keys. Used for Scenario 1 (Discovery) and Scenario 3 (Custom JQL).

**Wraps**: `qm_app.services.jira_service.jira_search_service.JiraSearchService.search_issues_async`

```python
from agents import function_tool
from typing import Optional
from pydantic import Field

from qm_app.services.jira_service.jira_search_service import JiraSearchService
from ..models.qa_defects_tool_models import JqlSearchResult


@function_tool
async def fetch_issue_keys_by_jql_tool(
    jql: str = Field(..., description="JQL query to execute"),
    max_results: Optional[int] = Field(
        None,
        description="Maximum number of results to return. If None, no limit is applied."
    )
) -> JqlSearchResult:
    """
    Execute a JQL query to retrieve Jira issue keys.

    Use this tool when you need to search for issues using JQL (Jira Query Language).
    The tool returns issue keys that can be passed to batch_extract_jira_content_tool.

    Args:
        jql: JQL query string (e.g., "project = BCDA AND status = Open")
        max_results: Optional limit on results. If None, returns all matching issues.

    Returns:
        JqlSearchResult containing issue keys and metadata.
    """
    try:
        # Validate JQL length
        if len(jql) > 2000:
            return JqlSearchResult(
                issue_keys=[],
                total=0,
                truncated=False,
                jql_query=jql,
                success=False,
                error_message=f"JQL query too long: {len(jql)} chars. Max allowed: 2000"
            )

        # Execute search
        search_service = JiraSearchService()
        result = await search_service.search_issues_async(custom_jql=jql)

        issue_keys = result.issue_keys
        total = result.total
        truncated = False

        # Apply max_results cap if specified
        if max_results is not None and len(issue_keys) > max_results:
            issue_keys = issue_keys[:max_results]
            truncated = True

        return JqlSearchResult(
            issue_keys=issue_keys,
            total=total,
            truncated=truncated,
            jql_query=jql,
            success=True,
            error_message=None
        )

    except Exception as e:
        return JqlSearchResult(
            issue_keys=[],
            total=0,
            truncated=False,
            jql_query=jql,
            success=False,
            error_message=f"JQL search failed: {str(e)}"
        )
```

#### `batch_extract_jira_content_tool`

Efficiently fetches fields and parses content for a list of issues.

**Wraps**: `qm_app.services.jira_service.jira_content_service.JiraContentService.extract_jira_content_batch_async`

```python
from agents import function_tool
from typing import List
from pydantic import Field

from qm_app.services.jira_service.jira_content_service import JiraContentService
from ..models.qa_defects_tool_models import BatchJiraContentResult, JiraContentItem


@function_tool
async def batch_extract_jira_content_tool(
    issue_keys: List[str] = Field(
        ...,
        description="List of Jira issue keys to extract content from"
    )
) -> BatchJiraContentResult:
    """
    Extract content from multiple Jira issues in parallel.

    Use this tool when you have a list of issue keys and need to fetch their
    full content including description, comments, and linked PR URLs.
    This is the preferred tool when issue keys are already known.

    Args:
        issue_keys: List of Jira issue keys (e.g., ["BCDA-7997", "BCDA-7998"])

    Returns:
        BatchJiraContentResult with extracted content for each issue.
    """
    if not issue_keys:
        return BatchJiraContentResult(
            items=[],
            total_requested=0,
            successful_count=0,
            failed_count=0,
            all_pr_urls=[],
            success=True,
            error_message=None
        )

    try:
        content_service = JiraContentService()
        extractions = await content_service.extract_jira_content_batch_async(
            issue_keys=issue_keys,
            fetch_comments=True,
            extract_prs=True
        )

        # Transform to output model
        items: List[JiraContentItem] = []
        all_pr_urls: set = set()

        # Dynamically fetch Jira base URL from server info
        jira_base_url = content_service.get_jira_server_info().get('baseUrl', '')

        for extraction in extractions:
            if extraction.success:
                # Extract comment texts
                comment_texts = [c.body for c in extraction.comments] if extraction.comments else []
                pr_urls = list(extraction.pr_urls) if extraction.pr_urls else []
                all_pr_urls.update(pr_urls)

                items.append(JiraContentItem(
                    issue_key=extraction.issue_key,
                    summary=extraction.summary or "",
                    description=extraction.description or "",
                    status="",  # Status fetched separately if needed
                    priority="",  # Priority fetched separately if needed
                    issue_link=f"{jira_base_url}/browse/{extraction.issue_key}" if jira_base_url else "",
                    comments=comment_texts,
                    pr_urls=pr_urls,
                    success=True,
                    error_message=None
                ))
            else:
                items.append(JiraContentItem(
                    issue_key=extraction.issue_key,
                    summary="",
                    description="",
                    status="",
                    priority="",
                    issue_link="",
                    comments=[],
                    pr_urls=[],
                    success=False,
                    error_message=extraction.error_message
                ))

        successful_count = sum(1 for item in items if item.success)
        failed_count = len(items) - successful_count

        return BatchJiraContentResult(
            items=items,
            total_requested=len(issue_keys),
            successful_count=successful_count,
            failed_count=failed_count,
            all_pr_urls=list(all_pr_urls),
            success=True,
            error_message=None
        )

    except Exception as e:
        return BatchJiraContentResult(
            items=[],
            total_requested=len(issue_keys),
            successful_count=0,
            failed_count=len(issue_keys),
            all_pr_urls=[],
            success=False,
            error_message=f"Batch extraction failed: {str(e)}"
        )
```

#### `fetch_defect_context_tool`

**NEW**: Orchestrates the fetch-and-join workflow for defects. It fetches Jira content, extracts PR URLs, fetches PR details, and joins them into unified objects.

**Wraps**:

1. `batch_extract_jira_content_tool` (Jira fetch + URL extraction)
2. `fetch_multiple_prs_tool` (PR data fetch)
3. **Logic**: Python-side join of Jira issues and PRs by URL

```python
from agents import function_tool
from typing import List, Dict
from pydantic import Field

from ..models.qa_defects_tool_models import (
    BatchDefectContextResult,
    DefectContextItem,
    GitHubPRItem
)

@function_tool
async def fetch_defect_context_tool(
    issue_keys: List[str] = Field(..., description="List of Jira issue keys to fetch context for")
) -> BatchDefectContextResult:
    """
    Fetches Jira content AND associated PR data, returning them as unified objects.

    This tool orchestrates the complete data gathering process:
    1. Fetches Jira content for all keys
    2. Extracts all PR URLs from the Jira content
    3. Fetches details for all unique PR URLs
    4. Joins PR details back to their respective Jira issues

    Args:
        issue_keys: List of Jira issue keys (e.g., ["BCDA-7997", "BCDA-7998"])

    Returns:
        BatchDefectContextResult containing unified DefectContextItems
    """
    if not issue_keys:
        return BatchDefectContextResult(items=[])

    # 1. Fetch Jira Content
    # (In real implementation, we call the service/tool logic directly or use the tool if available)
    # For this design doc, we assume we can reuse the logic of batch_extract_jira_content_tool
    jira_result = await batch_extract_jira_content_tool(issue_keys)

    if not jira_result.success:
         return BatchDefectContextResult(
            items=[],
            success=False,
            error_message=f"Jira fetch failed: {jira_result.error_message}"
        )

    # 2. Extract ALL PR URLs from the successful Jira items
    all_pr_urls = []
    for item in jira_result.items:
        if item.success:
            all_pr_urls.extend(item.pr_urls)

    # 3. Fetch PR Data (if any)
    pr_map: Dict[str, GitHubPRItem] = {}
    if all_pr_urls:
        pr_result = await fetch_multiple_prs_tool(all_pr_urls)
        # Convert to map for O(1) lookup during join
        if pr_result.success:
            pr_map = pr_result.to_url_map()

    # 4. JOIN Logic (Python Determinism)
    unified_items = []

    for jira_item in jira_result.items:
        related_prs = []
        if jira_item.success:
            for url in jira_item.pr_urls:
                if url in pr_map:
                    related_prs.append(pr_map[url])

        unified_items.append(
            DefectContextItem(
                issue=jira_item,
                related_prs=related_prs,
                success=jira_item.success,
                error_message=jira_item.error_message
            )
        )

    successful_count = sum(1 for item in unified_items if item.success)
    failed_count = len(unified_items) - successful_count

    return BatchDefectContextResult(
        items=unified_items,
        total_requested=len(issue_keys),
        successful_count=successful_count,
        failed_count=failed_count,
        success=True,
        error_message=None
    )
```

### Task 2.2: GitHub Tools

#### `fetch_multiple_prs_tool`

Fetches PR details for a list of URLs with author filtering and detailed file/commit information.

**Wraps**: `qm_app.services.github_service.github_pr_service.GitHubPRService.fetch_multiple_prs_async`

**Enhanced**:

- Uses `FileChangesFetchConfig` to enable detailed file changes and commit fetching
- Filters out PRs from excluded authors (QA automation/infrastructure accounts)
- Includes LLM-friendly summaries via `to_llm_summary()` methods

##### Default Excluded Authors

The following authors are excluded by default (QA automation and infrastructure accounts):

```python
DEFAULT_EXCLUDE_AUTHORS = (
    "pchen_mstr",
    "bxu_mstr",
    "shuanwang_mstr",
    "yihu_mstr",
    "lizhu_mstr",
    "xuezhang_mstr",
    "sxiong_mstr",
    "yaolli_mstr",
    "jying_mstr",
)
```

##### Implementation

```python
from agents import function_tool
from typing import List
from pydantic import Field

from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import FileChangesFetchConfig
from ..models.qa_defects_tool_models import BatchPRResult, GitHubPRItem

# Default authors to exclude (QA automation/infrastructure accounts)
DEFAULT_EXCLUDE_AUTHORS = (
    "pchen_mstr",
    "bxu_mstr",
    "shuanwang_mstr",
    "yihu_mstr",
    "lizhu_mstr",
    "xuezhang_mstr",
    "sxiong_mstr",
    "yaolli_mstr",
    "jying_mstr",
)


@function_tool
async def fetch_multiple_prs_tool(
    pr_urls: List[str] = Field(
        ...,
        description="List of GitHub PR URLs to fetch"
    )
) -> BatchPRResult:
    """
    Fetch details for multiple GitHub Pull Requests with detailed file changes and commits.

    Use this tool after extracting PR URLs from Jira content to get
    the full PR details including:
    - Title, body, diff stats
    - Detailed file changes with LLM-friendly summaries
    - Commit history with LLM-friendly summaries

    Note: PRs from excluded authors (QA automation accounts) are marked as excluded
    and will not have file_details or commits fetched.

    Args:
        pr_urls: List of GitHub PR URLs (e.g., ["https://github.com/org/repo/pull/123"])

    Returns:
        BatchPRResult with PR data for each URL, including detailed file and commit summaries.
    """
    if not pr_urls:
        return BatchPRResult(
            items=[],
            total_requested=0,
            successful_count=0,
            failed_count=0,
            success=True,
            error_message=None
        )

    # Deduplicate URLs while preserving order
    unique_urls = list(dict.fromkeys(pr_urls))

    # Configure file changes fetching with author exclusion
    file_changes_config = FileChangesFetchConfig(
        fetch_file_changes=True,
        include_patch=True,
        max_preview_lines=20,
        max_files_per_item=50,
        max_commits_per_pr=50,
        exclude_authors=DEFAULT_EXCLUDE_AUTHORS,
    )

    try:
        pr_service = GitHubPRService()
        pr_data_list = await pr_service.fetch_multiple_prs_async(
            pr_urls=unique_urls,
            cache_enabled=True,
            file_changes_config=file_changes_config,
        )

        # Transform to output model with LLM-friendly summaries
        items: List[GitHubPRItem] = []
        for pr_data in pr_data_list:
            if pr_data.success:
                # Generate file change summaries using to_llm_summary()
                changed_files_details: List[str] = []
                if pr_data.file_details:
                    changed_files_details = [
                        fd.to_llm_summary(include_preview=True)
                        for fd in pr_data.file_details
                    ]

                # Generate commit summaries using get_llm_summary()
                commits_summary: List[str] = []
                if pr_data.commits:
                    commits_summary = [
                        commit.get_llm_summary(max_tokens=500)
                        for commit in pr_data.commits
                    ]

                items.append(GitHubPRItem(
                    pr_url=pr_data.pr_url,
                    title=pr_data.pr_title or "",
                    body=pr_data.pr_body or "",
                    state=pr_data.state or "",
                    additions=pr_data.additions or 0,
                    deletions=pr_data.deletions or 0,
                    changed_files=pr_data.file_count or 0,
                    changed_files_details=changed_files_details,
                    commits_summary=commits_summary,
                    comments_summary="",  # Not fetched in current implementation
                    merged=pr_data.state == "merged",
                    excluded=pr_data.excluded or False,
                    success=True,
                    error_message=None
                ))
            else:
                items.append(GitHubPRItem(
                    pr_url=pr_data.pr_url,
                    title="",
                    body="",
                    state="",
                    additions=0,
                    deletions=0,
                    changed_files=0,
                    changed_files_details=[],
                    commits_summary=[],
                    comments_summary="",
                    merged=False,
                    excluded=False,
                    success=False,
                    error_message=pr_data.error_message
                ))

        successful_count = sum(1 for item in items if item.success)
        failed_count = len(items) - successful_count

        return BatchPRResult(
            items=items,
            total_requested=len(unique_urls),
            successful_count=successful_count,
            failed_count=failed_count,
            success=True,
            error_message=None
        )

    except Exception as e:
        return BatchPRResult(
            items=[],
            total_requested=len(unique_urls),
            successful_count=0,
            failed_count=len(unique_urls),
            success=False,
            error_message=f"Batch PR fetch failed: {str(e)}"
        )
```

##### Key Behavior

| Feature                   | Description                                                                                 |
| ------------------------- | ------------------------------------------------------------------------------------------- |
| **Author Filtering**      | PRs from `DEFAULT_EXCLUDE_AUTHORS` are marked as `excluded=True` and skip detailed fetching |
| **File Change Summaries** | Uses `FileChangeData.to_llm_summary()` for each file                                        |
| **Commit Summaries**      | Uses `CommitActivityData.get_llm_summary()` for each commit                                 |
| **Deduplication**         | Duplicate URLs are automatically deduplicated                                               |
| **Graceful Degradation**  | If file/commit fetch fails, PR basic info is still returned                                 |

### Task 2.3: Utility Tools

#### `extract_issue_key_from_jira_url_tool`

Helper to parse a user-provided Jira URL.

```python
import re
from agents import function_tool
from pydantic import Field

from ..models.qa_defects_tool_models import IssueKeyExtractResult


@function_tool
def extract_issue_key_from_jira_url_tool(
    url: str = Field(..., description="Jira URL to extract issue key from")
) -> IssueKeyExtractResult:
    """
    Extract a Jira issue key from a Jira URL.

    Use this tool when you receive a Jira URL from the user and need to
    extract the issue key for further processing.

    Args:
        url: Jira URL (e.g., "https://company.atlassian.net/browse/BCDA-7997")

    Returns:
        IssueKeyExtractResult with the extracted issue key or error.
    """
    try:
        # Pattern to match issue key in various URL formats
        patterns = [
            r'/browse/([A-Z][A-Z0-9]+-\d+)',  # Standard browse URL
            r'/issues/([A-Z][A-Z0-9]+-\d+)',   # Issues URL
            r'selectedIssue=([A-Z][A-Z0-9]+-\d+)',  # Query parameter
        ]

        for pattern in patterns:
            match = re.search(pattern, url, re.IGNORECASE)
            if match:
                issue_key = match.group(1).upper()
                return IssueKeyExtractResult(
                    issue_key=issue_key,
                    original_url=url,
                    success=True,
                    error_message=None
                )

        return IssueKeyExtractResult(
            issue_key=None,
            original_url=url,
            success=False,
            error_message=f"No valid issue key found in URL: {url}"
        )

    except Exception as e:
        return IssueKeyExtractResult(
            issue_key=None,
            original_url=url,
            success=False,
            error_message=f"URL parsing failed: {str(e)}"
        )
```

---

## Usage Example - Tool Registration

All tools are registered with the `QADefectsOrchestratorAgent`:

```python
from agents import Agent
from .tools.standard_tools import (
    fetch_issue_keys_by_jql_tool,
    batch_extract_jira_content_tool,
    fetch_multiple_prs_tool,
    extract_issue_key_from_jira_url_tool,
    fetch_defect_context_tool
)

qa_defects_orchestrator = Agent(
    name="QADefectsOrchestrator",
    instructions="...",
    tools=[
        # Phase 2: Standard Tools
        fetch_issue_keys_by_jql_tool,
        batch_extract_jira_content_tool,
        fetch_multiple_prs_tool,
        extract_issue_key_from_jira_url_tool,
        fetch_defect_context_tool,
        # Phase 4: Orchestration Tools (added later)
        # ...
    ],
)
```

---

## Testing Strategy

### Unit Tests

Each tool should have unit tests that:

1. **Mock the underlying service** to avoid external API calls
2. **Test happy path** with valid inputs
3. **Test error handling** with invalid inputs and service failures
4. **Verify output model structure** matches Pydantic schema

### Example Test Structure

```python
import pytest
from unittest.mock import AsyncMock, patch

from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
    fetch_issue_keys_by_jql_tool,
)


@pytest.fixture
def mock_search_service():
    with patch('qm_app.services.jira_service.jira_search_service.JiraSearchService') as mock:
        mock_instance = AsyncMock()
        mock.return_value = mock_instance
        yield mock_instance


@pytest.mark.asyncio
async def test_fetch_issue_keys_by_jql_tool_success(mock_search_service):
    """Test successful JQL search."""
    # Arrange
    mock_search_service.search_issues_async.return_value = MockJiraSearchResult(
        issue_keys=["BCDA-001", "BCDA-002"],
        total=2,
        has_more=False
    )

    # Act
    result = await fetch_issue_keys_by_jql_tool.on_invoke_tool(
        ctx=None,
        input='{"jql": "project = BCDA"}'
    )

    # Assert
    assert result.success is True
    assert result.issue_keys == ["BCDA-001", "BCDA-002"]
    assert result.total == 2


@pytest.mark.asyncio
async def test_fetch_issue_keys_by_jql_tool_jql_too_long(mock_search_service):
    """Test JQL length validation."""
    # Act
    long_jql = "x" * 2001
    result = await fetch_issue_keys_by_jql_tool.on_invoke_tool(
        ctx=None,
        input=f'{{"jql": "{long_jql}"}}'
    )

    # Assert
    assert result.success is False
    assert "too long" in result.error_message
```

### Required Test Updates for `fetch_multiple_prs_tool` Enhancements

The following updates are required for `test_standard_tools.py` to support the enhanced `fetch_multiple_prs_tool`:

#### 1. Update `MockGitHubPRData` Dataclass

```python
@dataclass
class MockGitHubPRData:
    """Mock for GitHubPRData from github_pr_service."""

    success: bool
    pr_url: str
    pr_title: Optional[str] = None
    pr_body: Optional[str] = None
    file_count: int = 0
    additions: int = 0
    deletions: int = 0
    error_message: Optional[str] = None
    # NEW: Enhanced fields for file changes and commits
    state: Optional[str] = None
    excluded: bool = False
    file_details: Optional[List] = None  # List[FileChangeData]
    commits: Optional[List] = None  # List[CommitActivityData]
```

#### 2. Add Mock for FileChangeData and CommitActivityData

```python
@dataclass
class MockFileChangeData:
    """Mock for FileChangeData."""
    filename: str
    status: str
    additions: int = 0
    deletions: int = 0

    def to_llm_summary(self, include_preview: bool = True) -> str:
        return f"- {self.filename} ({self.status}): +{self.additions}/-{self.deletions}"


@dataclass
class MockCommitActivityData:
    """Mock for CommitActivityData."""
    sha: str
    message: str
    date: str
    repo: str
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0

    def get_llm_summary(self, max_tokens: int = 2000) -> str:
        return f"Commit {self.sha}: {self.message}"
```

#### 3. Update Existing Tests

Update `test_fetch_deduplicate_urls` to expect `file_changes_config` parameter:

```python
@pytest.mark.asyncio
async def test_fetch_deduplicate_urls(self):
    """Test that duplicate URLs are deduplicated."""
    # ... (arrange as before)

    # Assert - update expected call signature
    mock_instance.fetch_multiple_prs_async.assert_called_once()
    call_args = mock_instance.fetch_multiple_prs_async.call_args
    assert call_args.kwargs['pr_urls'] == ["https://github.com/org/repo/pull/123"]
    assert call_args.kwargs['cache_enabled'] is True
    assert call_args.kwargs['file_changes_config'] is not None
```

#### 4. Add New Test Cases

##### Test File Change Summaries

```python
@pytest.mark.asyncio
async def test_fetch_with_file_details(self):
    """Test that file change summaries are generated using to_llm_summary()."""
    with patch("...GitHubPRService") as MockService:
        mock_file = MockFileChangeData(
            filename="src/api.py",
            status="modified",
            additions=25,
            deletions=10
        )
        mock_pr_data = MockGitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/123",
            pr_title="Fix bug",
            state="open",
            file_count=1,
            file_details=[mock_file],
        )
        # ... setup and invoke

        # Assert
        assert len(result.items[0].changed_files_details) == 1
        assert "src/api.py" in result.items[0].changed_files_details[0]
```

##### Test Commit Summaries

```python
@pytest.mark.asyncio
async def test_fetch_with_commit_summaries(self):
    """Test that commit summaries are generated using get_llm_summary()."""
    with patch("...GitHubPRService") as MockService:
        mock_commit = MockCommitActivityData(
            sha="abc1234",
            message="Fix critical bug",
            date="2026-01-18T10:00:00Z",
            repo="org/repo"
        )
        mock_pr_data = MockGitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/123",
            pr_title="Fix bug",
            commits=[mock_commit],
        )
        # ... setup and invoke

        # Assert
        assert len(result.items[0].commits_summary) == 1
        assert "abc1234" in result.items[0].commits_summary[0]
```

##### Test Author Exclusion

```python
@pytest.mark.asyncio
async def test_fetch_excluded_author(self):
    """Test that PRs from excluded authors are marked as excluded."""
    with patch("...GitHubPRService") as MockService:
        mock_pr_data = MockGitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/123",
            pr_title="Automated update",
            state="open",
            excluded=True,  # Marked as excluded by service
            file_details=None,  # Not fetched for excluded authors
            commits=None,  # Not fetched for excluded authors
        )
        # ... setup and invoke

        # Assert
        assert result.items[0].excluded is True
        assert result.items[0].changed_files_details == []
        assert result.items[0].commits_summary == []
```

##### Test FileChangesFetchConfig Propagation

```python
@pytest.mark.asyncio
async def test_file_changes_config_passed_to_service(self):
    """Test that FileChangesFetchConfig with exclude_authors is passed to service."""
    with patch("...GitHubPRService") as MockService:
        mock_instance = MagicMock()
        mock_instance.fetch_multiple_prs_async = AsyncMock(return_value=[])
        MockService.return_value = mock_instance

        # Act
        await invoke_tool(fetch_multiple_prs_tool, pr_urls=["https://github.com/org/repo/pull/123"])

        # Assert config is passed with correct exclude_authors
        call_args = mock_instance.fetch_multiple_prs_async.call_args
        config = call_args.kwargs.get('file_changes_config')
        assert config is not None
        assert config.fetch_file_changes is True
        assert "pchen_mstr" in config.exclude_authors
        assert "jying_mstr" in config.exclude_authors
```

---

## Dependencies

| Tool                                   | Service Dependency                                    |
| -------------------------------------- | ----------------------------------------------------- |
| `fetch_issue_keys_by_jql_tool`         | `JiraSearchService.search_issues_async`               |
| `batch_extract_jira_content_tool`      | `JiraContentService.extract_jira_content_batch_async` |
| `fetch_multiple_prs_tool`              | `GitHubPRService.fetch_multiple_prs_async`            |
| `extract_issue_key_from_jira_url_tool` | None (pure function with regex)                       |

---

## Change Log

| Date       | Change                                                                                                                                                  | Author        |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- |
| 2026-01-17 | Initial design                                                                                                                                          | TDD Architect |
| 2026-01-18 | Refactored to Phase 2 only with OpenAI Agents SDK patterns                                                                                              | TDD Architect |
| 2026-01-18 | ✅ Implementation complete - all tools and tests passing                                                                                                | Developer     |
| 2026-01-18 | Enhanced `fetch_multiple_prs_tool` with `FileChangesFetchConfig`, author exclusion, and detailed file/commit summaries using `to_llm_summary()` methods | Developer     |
