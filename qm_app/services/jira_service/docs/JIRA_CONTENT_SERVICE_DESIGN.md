# Jira Content Service - Design Document

## Overview

The **Jira Content Service** is a specialized service class that extends `JiraService` to provide content extraction and summarization capabilities for Jira issues, including descriptions, comments, and associated GitHub PRs. This service modularizes functionality currently embedded in `RCAAutomationService`, making it reusable across multiple modules.

**Location**: `qm_app/services/jira_service/jira_content_service.py`

**Design Philosophy**: 
- **Inheritance-Based Design**: Extends `JiraService` to inherit all base Jira API functionality
- **Batch-First Design**: All operations support batch processing with callback functions
- **Separation of Concerns**: Clear separation between extraction and summarization
- **Reusability**: Designed for use by RCA, QA Plan, and other services
- **Service Pattern**: Follows Django service pattern with class-based methods

---

## Architecture

### Service Structure

```
qm_app/services/jira_service/
├── jira_content_service.py          # Main service (NEW)
├── models/
│   ├── jira_content_models.py       # Data models (NEW)
│   └── __init__.py                  # Export models
├── docs/
│   └── JIRA_CONTENT_SERVICE_DESIGN.md  # This document
└── tests/
    └── test_jira_content_service.py    # Unit tests (NEW)
```

### Core Principles

1. **Inheritance-Based Architecture**
   - Extends `JiraService` to inherit all base Jira API methods
   - Adds specialized content extraction and summarization methods
   - Maintains singleton pattern from parent class
   - Reuses parent's cache configuration and connection management

2. **Batch Operations**
   - All operations support single and batch modes
   - Progress callbacks for long-running batch operations
   - Parallel execution with concurrency control
   - Graceful error handling with partial success support

3. **Immutable Data Models**
   - Frozen dataclasses for all result objects
   - Clear input/output contracts using type hints
   - Separation between extraction and summarization results

---

## Data Models

### Location
`qm_app/services/jira_service/models/jira_content_models.py`

### Model Definitions

```python
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime

@dataclass(frozen=True)
class JiraContentExtraction:
    """
    Immutable result of Jira content extraction.
    
    Contains raw content extracted from a Jira issue including
    description, comments, and associated GitHub PR URLs.
    """
    issue_key: str
    summary: str
    description: str
    comments: List['JiraComment']  # From existing jira_service models
    pr_urls: List[str]
    success: bool
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class JiraContentSummary:
    """
    Immutable result of Jira content summarization.
    
    Contains LLM-generated summaries of Jira issue content.
    """
    issue_key: str
    issue_summary: str
    description_summary: Optional[str] = None
    comment_count: int = 0
    key_points: List[str] = field(default_factory=list)
    success: bool = False
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)



@dataclass(frozen=True)
class BatchExtractionResult:
    """
    Immutable result of batch content extraction.
    
    Contains results for multiple Jira issues.
    """
    total_issues: int
    successful_count: int
    failed_count: int
    results: List[JiraContentExtraction]
    processing_time_seconds: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class BatchSummarizationResult:
    """
    Immutable result of batch content summarization.
    
    Contains summaries for multiple Jira issues.
    """
    total_issues: int
    successful_count: int
    failed_count: int
    results: List[JiraContentSummary]
    processing_time_seconds: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)
```

---

## Functional API Design

### Class Structure

The service is implemented as a class that inherits from `JiraService`:

```python
# jira_content_service.py

from typing import List, Optional, Callable, Awaitable
import asyncio
from datetime import datetime
from qm_app.services.jira_service.jira_service import JiraService
from qm_app.services.jira_service.models.jira_content_models import (
    JiraContentExtraction,
    JiraContentSummary,
    BatchExtractionResult,
    BatchSummarizationResult
)

# Type aliases for callbacks
ProgressCallback = Callable[[int, int, str], None]
AsyncProgressCallback = Callable[[int, int, str], Awaitable[None]]


class JiraContentService(JiraService):
    """
    Specialized Jira service for content extraction and summarization.
    
    Inherits all base Jira API functionality from JiraService and adds
    specialized methods for extracting and summarizing Jira issue content,
    including descriptions, comments, and associated GitHub PRs.
    
    Attributes:
        Inherits all attributes from JiraService including:
        - cache_config: Cache configuration
        - jira_client: Jira API client connection
    
    Example:
        >>> from qm_app.services.jira_service.jira_content_service import JiraContentService
        >>> service = JiraContentService()
        >>> result = await service.extract_jira_content_async("BCVE-5106")
    """
    
    def __init__(self, cache_key_prefix: str = "jira:content:v0", cache_config=None, 
                 llm_service=None, prompt_service=None):
        """
        Initialize JiraContentService.
        
        Args:
            cache_key_prefix: Cache key prefix for content-specific caching
            cache_config: Optional cache configuration (inherits from parent if None)
            llm_service: Optional LLMService instance (created if None)
            prompt_service: Optional PromptTemplateService instance (created if None)
        """
        super().__init__(cache_key_prefix=cache_key_prefix, cache_config=cache_config)
        
        # Initialize LLM and prompt services for summarization
        from qm_app.services.llm.llm_service import LLMService
        from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService
        
        self.llm_service = llm_service or LLMService()
        self.prompt_service = prompt_service or PromptTemplateService()
```


---

## Core Functions

### 1. Content Extraction Functions

#### 1.1 Single Issue Extraction

```python
async def extract_jira_content_async(
    self,
    issue_key: str,
    fetch_comments: bool = True,
    extract_prs: bool = True
) -> JiraContentExtraction:
    """
    Extract content from a single Jira issue.
    
    Instance method that fetches Jira issue data and extracts
    relevant content including description, comments, and PR URLs.
    Uses inherited get_issue_data_async() method from JiraService.
    
    Args:
        issue_key: Jira issue key (e.g., 'BCVE-5106')
        fetch_comments: Whether to fetch comments
        extract_prs: Whether to extract GitHub PR URLs from comments
    
    Returns:
        JiraContentExtraction with extracted content
        
    Example:
        >>> from qm_app.services.jira_service.jira_content_service import JiraContentService
        >>> service = JiraContentService()
        >>> result = await service.extract_jira_content_async(
        ...     issue_key="BCVE-5106"
        ... )
        >>> print(f"Extracted {len(result.comments)} comments")
    """
    pass  # Implementation details below
```

**Implementation Strategy**:
1. Use `self.get_issue_data_async()` (inherited from JiraService) to fetch issue data
2. Extract description, comments, and summary
3. If `extract_prs=True`, use `GitHubPRService.extract_github_prs_from_comments()`
4. Return immutable `JiraContentExtraction` dataclass
5. Handle errors gracefully, returning error state in result

#### 1.2 Batch Issue Extraction

```python
async def extract_jira_content_batch_async(
    self,
    issue_keys: List[str],
    fetch_comments: bool = True,
    extract_prs: bool = True,
    progress_callback: Optional[AsyncProgressCallback] = None,
    concurrency_limit: int = 5
) -> BatchExtractionResult:
    """
    Extract content from multiple Jira issues in parallel.
    
    Instance method that processes multiple issues concurrently
    with progress tracking and error handling.
    
    Args:
        issue_keys: List of Jira issue keys
        fetch_comments: Whether to fetch comments for each issue
        extract_prs: Whether to extract GitHub PR URLs
        progress_callback: Optional async callback(processed, total, current_key)
        concurrency_limit: Maximum concurrent operations (default: 5)
    
    Returns:
        BatchExtractionResult with all extraction results
        
    Example:
        >>> async def on_progress(processed, total, key):
        ...     print(f"Progress: {processed}/{total} - {key}")
        >>> 
        >>> service = JiraContentService()
        >>> result = await service.extract_jira_content_batch_async(
        ...     issue_keys=["BCVE-5106", "BCVE-5107", "BCVE-5108"],
        ...     progress_callback=on_progress
        ... )
        >>> print(f"Extracted {result.successful_count}/{result.total_issues}")
    """
    pass  # Implementation details below
```

**Implementation Strategy**:
1. Create semaphore for concurrency control
2. Process issues in batches using `asyncio.gather()`
3. Call `self.extract_jira_content_async()` for each issue
4. Call `progress_callback` after each issue if provided
5. Collect all results (successful and failed)
6. Calculate statistics and return `BatchExtractionResult`
7. Use `return_exceptions=True` to handle partial failures

---

### 2. Content Summarization Functions

#### 2.1 Single Issue Summarization

```python
async def summarize_jira_content_async(
    self,
    content: JiraContentExtraction,
    prompt_name: str = "jira_issue_summarization"
) -> JiraContentSummary:
    """
    Summarize Jira issue content using LLM.
    
    Instance method that generates a concise summary of Jira
    issue description and comments using LLM.
    Uses self.llm_service and self.prompt_service initialized in __init__.
    
    Args:
        content: JiraContentExtraction with raw content
        prompt_name: Name of prompt template to use
    
    Returns:
        JiraContentSummary with LLM-generated summary
        
    Example:
        >>> from qm_app.services.jira_service.jira_content_service import JiraContentService
        >>> 
        >>> service = JiraContentService()
        >>> summary = await service.summarize_jira_content_async(
        ...     content=extracted_content
        ... )
        >>> print(summary.description_summary)
    """
    pass  # Implementation details below
```

**Implementation Strategy**:
1. Build prompt using `self.prompt_service.get_prompt(prompt_name)`
2. Combine description and comments into context dictionary
3. Create LangChain chain with JSON output parser:
   ```python
   from langchain_core.output_parsers import JsonOutputParser
   from langchain_core.prompts import ChatPromptTemplate
   
   # Define output schema
   parser = JsonOutputParser()
   
   # Create chain: prompt | llm | parser
   chain = prompt_template | self.llm_service.llm | parser
   ```
4. Call LLM using `self.llm_service.async_cached_chain_invoke()`:
   ```python
   result = await self.llm_service.async_cached_chain_invoke(
       chain=chain,
       input_data={"issue_key": content.issue_key, "description": content.description, ...},
       cache_prefix="jira_content_summary",
       cache_enabled=True,
       ttl=3600  # 1 hour cache
   )
   ```
5. Parse JSON response to extract structured fields (summary, key_points, etc.)
6. Return immutable `JiraContentSummary` dataclass
7. Handle LLM errors gracefully (return error state in result)

**Note**: `async_cached_chain_invoke` provides:
- Automatic caching with Redis (cache key generated from input_data)
- Retry logic with exponential backoff for rate limits (429 errors)
- JSON output parsing for structured data
- Async execution with proper error handling

#### 2.2 Batch Issue Summarization

```python
async def summarize_jira_content_batch_async(
    self,
    contents: List[JiraContentExtraction],
    prompt_name: str = "jira_issue_summarization",
    progress_callback: Optional[AsyncProgressCallback] = None,
    concurrency_limit: int = 3
) -> BatchSummarizationResult:
    """
    Summarize multiple Jira issues in parallel.
    
    Instance method that generates summaries for multiple issues
    concurrently with progress tracking.
    Uses self.llm_service and self.prompt_service.
    
    Args:
        contents: List of JiraContentExtraction objects
        prompt_name: Name of prompt template to use
        progress_callback: Optional async callback(processed, total, issue_key)
        concurrency_limit: Maximum concurrent LLM calls (default: 3)
    
    Returns:
        BatchSummarizationResult with all summaries
        
    Example:
        >>> service = JiraContentService()
        >>> summaries = await service.summarize_jira_content_batch_async(
        ...     contents=extraction_results,
        ...     progress_callback=on_progress,
        ...     concurrency_limit=3  # Limit concurrent LLM calls
        ... )
        >>> print(f"Summarized {summaries.successful_count} issues")
    """
    pass  # Implementation details below
```

**Implementation Strategy**:
1. Create semaphore for LLM concurrency control (lower limit than extraction, e.g., 3)
2. Define nested async function that:
   - Acquires semaphore before processing
   - Calls `self.summarize_jira_content_async()` for each content
   - Each call uses `self.llm_service.async_cached_chain_invoke()` with JSON parser
   - Updates progress counter and invokes callback after completion
3. Use `asyncio.gather()` to process all summaries in parallel
4. Semaphore ensures only `concurrency_limit` LLM calls run simultaneously
5. `async_cached_chain_invoke` handles retry logic for rate limits (429 errors)
6. Calculate statistics (successful/failed counts, processing time)
7. Return `BatchSummarizationResult` with all results

**Performance Note**: 
- LLM calls are cached by `async_cached_chain_invoke`, so repeated requests return instantly
- Concurrency limit prevents overwhelming the LLM API
- Progress callbacks fire in order of completion, not input order

---

### 3. GitHub PR Functions

> **Note**: GitHub PR data fetching and summarization is handled by the **`GitHubPRSummarizationService`** class.  
> See documentation for complete details:
>
> **Service Architecture**:
> - **[GitHub PR Summarization Documentation](../../github_service/docs/GITHUB_PR_SUMMARIZATION.md)** - Complete LLM summarization guide
>   - `GitHubPRSummarizationService` class (inherits from `GitHubPRService`)
>   - `summarize_pr_async()` - Single PR extraction and summarization
>   - `summarize_prs_batch_async()` - Batch PR summarization with progress callbacks
>   - LLM integration with `async_cached_chain_invoke`
>   - JSON output format for structured response parsing
>   - Configurable prompts via `PromptTemplateService`
>
> **Core PR Data Fetching** (inherited from `GitHubPRService`):
> - [GitHub PR Service Documentation](../../github_service/docs/GITHUB_PR_SERVICE.md) - PR data fetching methods
>   - `fetch_pr_data_async()` - Fetch single PR data with caching
>   - `fetch_multiple_prs_async()` - Batch PR fetching with parallel execution and cache optimization
>   - `extract_github_prs_from_comments()` - Extract PR URLs from Jira comments (static method)
>
> **Data Models**:
> - `GitHubPRData` - PR data structure for fetched content
> - `GitHubPRContentSummary` - Immutable result of LLM summarization
>
> The integration patterns below demonstrate how to use the **`GitHubPRSummarizationService`** class.

#### 3.1 Single PR Extraction and Summarization

**Service Method**: `GitHubPRSummarizationService.summarize_pr_async()`

```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

async def extract_and_summarize_pr_async(
    pr_url: str,
    prompt_name: str = "github_pr_summarization"
) -> GitHubPRContentSummary:
    """
    Extract and summarize a single GitHub PR using GitHubPRSummarizationService.
    
    Integration pattern that uses the GitHubPRSummarizationService class
    for combined PR fetching and LLM summarization.
    
    Args:
        pr_url: GitHub PR URL
        prompt_name: Name of prompt template to use (default: "github_pr_summarization")
    
    Returns:
        GitHubPRContentSummary with PR summary
        
    Example:
        >>> from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService
        >>> 
        >>> # Initialize service (inherits PR fetching + adds LLM summarization)
        >>> summarization_service = GitHubPRSummarizationService()
        >>> 
        >>> # Single method call handles both fetching and summarization
        >>> pr_summary = await summarization_service.summarize_pr_async(
        ...     pr_url="https://github.com/org/repo/pull/123",
        ...     prompt_name="github_pr_summarization"
        ... )
        >>> 
        >>> if pr_summary.success:
        ...     print(f"Title: {pr_summary.title}")
        ...     print(f"Summary: {pr_summary.summary}")
        ...     print(f"Key Changes: {pr_summary.key_changes}")
    """
    # Initialize service with default LLM and prompt services
    summarization_service = GitHubPRSummarizationService()
    
    # Service handles both PR fetching and LLM summarization
    return await summarization_service.summarize_pr_async(
        pr_url=pr_url,
        prompt_name=prompt_name
    )
```

**Implementation Strategy**:
1. Initialize `GitHubPRSummarizationService` (inherits from `GitHubPRService`)
   - See [GitHub PR Summarization - Service Initialization](../../github_service/docs/GITHUB_PR_SUMMARIZATION.md#service-initialization)
2. Call `summarization_service.summarize_pr_async(pr_url, prompt_name)`
   - Service internally uses `self.fetch_pr_data_async()` to get `GitHubPRData`
   - Extracts PR context from `GitHubPRData.pr_context` (pre-formatted for LLM)
   - Calls LLM using `self.llm_service.async_cached_chain_invoke()` with JSON output
   - Parses JSON response and returns `GitHubPRContentSummary`
3. Handle errors gracefully (service returns error state if PR fetch or LLM fails)

> **For complete implementation details**, see [GitHub PR Summarization - Single PR](../../github_service/docs/GITHUB_PR_SUMMARIZATION.md#1-single-pr-extraction-and-summarization)

#### 3.2 Batch PR Extraction and Summarization

**Service Method**: `GitHubPRSummarizationService.summarize_prs_batch_async()`

```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

async def extract_and_summarize_prs_batch_async(
    pr_urls: List[str],
    prompt_name: str = "github_pr_summarization",
    progress_callback: Optional[AsyncProgressCallback] = None,
    concurrency_limit: int = 3
) -> List[GitHubPRContentSummary]:
    """
    Extract and summarize multiple GitHub PRs in parallel using GitHubPRSummarizationService.
    
    Integration pattern that uses the GitHubPRSummarizationService class
    for batch PR fetching and LLM summarization.
    
    Args:
        pr_urls: List of GitHub PR URLs
        prompt_name: Name of prompt template to use (default: "github_pr_summarization")
        progress_callback: Optional async callback(processed, total, pr_url)
        concurrency_limit: Maximum concurrent LLM operations (default: 3)
    
    Returns:
        List of GitHubPRContentSummary objects
        
    Example:
        >>> from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService
        >>> 
        >>> # Initialize service
        >>> summarization_service = GitHubPRSummarizationService()
        >>> 
        >>> # Progress callback
        >>> async def on_progress(processed: int, total: int, pr_url: str):
        ...     print(f"Progress: {processed}/{total} - {pr_url}")
        >>> 
        >>> # Batch summarization with progress tracking
        >>> pr_summaries = await summarization_service.summarize_prs_batch_async(
        ...     pr_urls=["https://github.com/org/repo/pull/123", ...],
        ...     prompt_name="github_pr_summarization",
        ...     progress_callback=on_progress,
        ...     concurrency_limit=3
        ... )
        >>> 
        >>> successful = [s for s in pr_summaries if s.success]
        >>> print(f"Summarized {len(successful)}/{len(pr_summaries)} PRs")
    """
    # Initialize service with default LLM and prompt services
    summarization_service = GitHubPRSummarizationService()
    
    # Service handles batch PR fetching and LLM summarization
    return await summarization_service.summarize_prs_batch_async(
        pr_urls=pr_urls,
        prompt_name=prompt_name,
        progress_callback=progress_callback,
        concurrency_limit=concurrency_limit
    )
```

**Implementation Strategy**:
1. Initialize `GitHubPRSummarizationService`
   - See [GitHub PR Summarization - Service Initialization](../../github_service/docs/GITHUB_PR_SUMMARIZATION.md#service-initialization)
2. Call `summarization_service.summarize_prs_batch_async()`
   - Service internally uses `self.fetch_multiple_prs_async()` to fetch all PRs in parallel
   - Filters successful PR fetches (where `GitHubPRData.success == True`)
   - Creates semaphore for LLM concurrency control
   - Processes summaries in parallel using `asyncio.gather()`
   - Calls `progress_callback` after each summary if provided
   - Uses `self.llm_service.async_cached_chain_invoke()` with JSON output format
3. Returns list of `GitHubPRContentSummary` objects (including failed ones with error messages)

> **For complete implementation details**, see [GitHub PR Summarization - Batch PR](../../github_service/docs/GITHUB_PR_SUMMARIZATION.md#2-batch-pr-extraction-and-summarization)

---

### 4. Composite Functions

#### 4.1 Complete Content Pipeline

```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

async def extract_and_summarize_jira_content_async(
    self,
    issue_key: str,
    include_pr_summaries: bool = True
) -> tuple[JiraContentSummary, List[GitHubPRContentSummary]]:
    """
    Complete pipeline: extract and summarize Jira content and PRs.
    
    Instance method that orchestrates the full content processing
    pipeline for a single issue using GitHubPRSummarizationService.
    Uses self.llm_service and self.prompt_service.
    
    Args:
        issue_key: Jira issue key
        include_pr_summaries: Whether to summarize PRs
    
    Returns:
        Tuple of (JiraContentSummary, List[GitHubPRContentSummary])
        
    Example:
        >>> service = JiraContentService()
        >>> jira_summary, pr_summaries = await service.extract_and_summarize_jira_content_async(
        ...     issue_key="BCVE-5106"
        ... )
        >>> print(f"Issue: {jira_summary.description_summary}")
        >>> print(f"PRs: {len(pr_summaries)}")
    """
    # Step 1: Extract Jira content
    jira_content = await self.extract_jira_content_async(
        issue_key=issue_key,
        extract_prs=include_pr_summaries
    )
    
    # Step 2: Summarize Jira content and PRs in parallel
    if include_pr_summaries and jira_content.pr_urls:
        # Initialize PR summarization service
        pr_summarization_service = GitHubPRSummarizationService(
            llm_service=self.llm_service,
            prompt_service=self.prompt_service
        )
        
        # Run Jira and PR summarization in parallel
        jira_summary, pr_summaries = await asyncio.gather(
            self.summarize_jira_content_async(jira_content),
            pr_summarization_service.summarize_prs_batch_async(jira_content.pr_urls)
        )
    else:
        # Only summarize Jira content
        jira_summary = await self.summarize_jira_content_async(jira_content)
        pr_summaries = []
    
    return jira_summary, pr_summaries
```

**Implementation Strategy**:
1. Extract Jira content using `self.extract_jira_content_async()`
2. If PRs found and `include_pr_summaries=True`:
   - Initialize `GitHubPRSummarizationService` with `self.llm_service` and `self.prompt_service`
   - Run Jira summarization and PR summarization in parallel using `asyncio.gather()`
   - Use `pr_summarization_service.summarize_prs_batch_async()` for PR summaries
3. Return tuple of results
4. Handle errors gracefully with partial success

#### 4.2 Batch Complete Pipeline

```python
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService

async def extract_and_summarize_jira_content_batch_async(
    self,
    issue_keys: List[str],
    include_pr_summaries: bool = True,
    progress_callback: Optional[AsyncProgressCallback] = None,
    concurrency_limit: int = 3
) -> List[tuple[JiraContentSummary, List[GitHubPRContentSummary]]]:
    """
    Complete pipeline for multiple issues in parallel using asyncio.gather.
    
    Instance method that orchestrates full content processing
    for multiple issues with progress tracking using GitHubPRSummarizationService.
    Uses asyncio.gather for true parallel processing with semaphore-based concurrency control.
    
    Args:
        issue_keys: List of Jira issue keys
        include_pr_summaries: Whether to summarize PRs
        progress_callback: Optional async callback(processed, total, issue_key)
        concurrency_limit: Maximum concurrent operations (default: 3)
    
    Returns:
        List of tuples (JiraContentSummary, List[GitHubPRContentSummary])
        
    Example:
        >>> service = JiraContentService()
        >>> results = await service.extract_and_summarize_jira_content_batch_async(
        ...     issue_keys=["BCVE-5106", "BCVE-5107"],
        ...     progress_callback=on_progress,
        ...     concurrency_limit=3
        ... )
        >>> for jira_summary, pr_summaries in results:
        ...     print(f"{jira_summary.issue_key}: {len(pr_summaries)} PRs")
    """
    # Create semaphore for concurrency control
    semaphore = asyncio.Semaphore(concurrency_limit)
    processed_count = 0
    
    async def process_with_callback(issue_key: str, index: int):
        """Process single issue with semaphore and progress callback."""
        nonlocal processed_count
        
        async with semaphore:
            result = await self.extract_and_summarize_jira_content_async(
                issue_key=issue_key,
                include_pr_summaries=include_pr_summaries
            )
            
            # Update progress after processing
            processed_count += 1
            if progress_callback:
                await progress_callback(processed_count, len(issue_keys), issue_key)
            
            return result
    
    # Process all issues in parallel using asyncio.gather
    results = await asyncio.gather(
        *[process_with_callback(key, i) for i, key in enumerate(issue_keys)],
        return_exceptions=False  # Raise exceptions instead of returning them
    )
    
    return results
```

**Implementation Strategy**:
1. Create semaphore for concurrency control (limits parallel operations)
2. Define nested async function `process_with_callback` that:
   - Acquires semaphore before processing
   - Calls `self.extract_and_summarize_jira_content_async()` for each issue
   - Updates progress counter and invokes callback after each completion
3. Use `asyncio.gather()` to process all issues in parallel
4. Semaphore ensures only `concurrency_limit` issues are processed simultaneously
5. Progress callbacks are called in order of completion (not order of issue_keys)
6. Returns list of results in same order as input `issue_keys`

---

## Helper Functions

### Utility Functions

```python
def combine_comments_text(comments: List['JiraComment']) -> str:
    """
    Combine comment bodies into single text.
    
    Pure function that concatenates comment text with separators.
    
    Args:
        comments: List of JiraComment objects
    
    Returns:
        Combined comment text
    """
    pass


def filter_successful_extractions(
    results: List[JiraContentExtraction]
) -> List[JiraContentExtraction]:
    """
    Filter only successful extraction results.
    
    Pure function using filter.
    
    Args:
        results: List of extraction results
    
    Returns:
        List of successful results only
    """
    return [r for r in results if r.success]


def partition_results(
    results: List[JiraContentExtraction]
) -> tuple[List[JiraContentExtraction], List[JiraContentExtraction]]:
    """
    Partition results into successful and failed.
    
    Pure function that separates results.
    
    Args:
        results: List of extraction results
    
    Returns:
        Tuple of (successful_results, failed_results)
    """
    successful = [r for r in results if r.success]
    failed = [r for r in results if not r.success]
    return successful, failed
```

---

## Error Handling Strategy

### Principles

1. **No Exceptions for Expected Failures**
   - Use result objects with `success` flag
   - Include `error_message` in result objects
   - Return partial results when possible

2. **Graceful Degradation**
   - Batch operations continue even if individual items fail
   - Return statistics about success/failure rates
   - Log errors but don't propagate exceptions

3. **Retry Logic**
   - Use `tenacity` for LLM and API calls
   - Retry only on transient errors (429, network issues)
   - Don't retry on client errors (400, 404)

### Example Error Handling

```python
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from aiohttp import ClientError

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=15),
    retry=retry_if_exception_type((ClientError, asyncio.TimeoutError))
)
async def _call_llm_with_retry(llm_service, prompt, context):
    """Internal function with retry logic for LLM calls."""
    return await llm_service.ainvoke_async(prompt, context)
```

---

## Integration with Existing Services

### RCAAutomationService Integration

**Before** (Current Implementation):
```python
# In RCAAutomationService.generate_rca_for_issue_async()

# Step 1: Fetch Jira issue data
jira_issue = await self.jira_service.get_issue_data_async(
    issue_key, fetch_comments=True
)

# Step 2: Extract GitHub PR URLs
pr_urls = GitHubPRService.extract_github_prs_from_comments(
    jira_issue.comments
)

# Step 3 & 4: Summarize in parallel
results = await asyncio.gather(
    self._summarize_github_prs_async(pr_urls),
    self._summarize_jira_issue_async(...)
)
```

**After** (Using JiraContentService with GitHubPRSummarizationService):
```python
# In RCAAutomationService.generate_rca_for_issue_async()

from qm_app.services.jira_service.jira_content_service import JiraContentService

# Initialize JiraContentService (inherits from JiraService)
# Pass LLM and prompt services for summarization
jira_content_service = JiraContentService(
    llm_service=self.llm_service,
    prompt_service=self.prompt_service
)

# Single method call replaces Steps 1-4
# Uses GitHubPRSummarizationService internally for PR summarization
jira_summary, pr_summaries = await jira_content_service.extract_and_summarize_jira_content_async(
    issue_key=issue_key
)

# Step 5: Generate RCA content (unchanged)
rca_content = await self._generate_rca_content_async(
    issue_summary=jira_summary,
    pr_summaries=pr_summaries,
    issue_key=issue_key
)
```

**Benefits**:
- Simplified API - JiraContentService inherits all JiraService functionality
- `GitHubPRSummarizationService` is initialized internally with LLM and prompt services
- Automatic parallel execution of Jira and PR summarization
- Cleaner code with fewer dependencies to manage
- Single service instance handles both extraction and summarization

### QA Plan Service Integration

```python
# In QA Plan Service

from qm_app.services.jira_service.jira_content_service import JiraContentService

# Initialize service with LLM and prompt services
jira_content_service = JiraContentService(
    llm_service=llm_service,
    prompt_service=prompt_service
)

# Extract content from multiple issues
extraction_result = await jira_content_service.extract_jira_content_batch_async(
    issue_keys=qa_plan_issue_keys,
    progress_callback=update_progress
)

# Summarize only successful extractions
successful_extractions = filter_successful_extractions(
    extraction_result.results
)

summary_result = await jira_content_service.summarize_jira_content_batch_async(
    contents=successful_extractions,
    progress_callback=update_progress
)
```

---

## Prompt Templates

### Required Prompt Templates

Create new prompt templates in `qm_app/services/prompt_templates/prompt_template_files/`:

#### 1. `jira_issue_summarization.yaml`

```yaml
name: jira_issue_summarization
description: Summarize Jira issue description and comments
version: "1.0"

system_prompt: |
  You are a technical analyst specializing in software quality assurance.
  Your task is to analyze Jira issue content and provide concise, actionable summaries.

user_prompt: |
  Analyze the following Jira issue and provide a summary:
  
  **Issue**: {issue_key}
  **Summary**: {summary}
  
  **Description**:
  {description}
  
  **Comments** ({comment_count} total):
  {comments}
  
  Please provide:
  1. A concise summary (2-3 sentences) of the issue
  2. Key points from the description and comments (bullet points)
  3. Any action items or decisions mentioned
  
  Format your response as:
  SUMMARY: <summary>
  KEY_POINTS:
  - <point 1>
  - <point 2>
  ...

output_format: structured
temperature: 0.3
max_tokens: 1000
```


---

## Testing Strategy

### Unit Tests

Location: `qm_app/services/jira_service/tests/test_jira_content_service.py`

```python
import pytest
from unittest.mock import Mock, AsyncMock
from qm_app.services.jira_service.jira_content_service import (
    extract_jira_content_async,
    extract_jira_content_batch_async,
    summarize_jira_content_async,
    summarize_jira_content_batch_async,
    extract_and_summarize_jira_content_async
)

class TestJiraContentExtraction:
    """Test content extraction functions."""
    
    @pytest.mark.asyncio
    async def test_extract_single_issue_success(self):
        """Test successful single issue extraction."""
        pass
    
    @pytest.mark.asyncio
    async def test_extract_single_issue_not_found(self):
        """Test extraction when issue not found."""
        pass
    
    @pytest.mark.asyncio
    async def test_extract_batch_partial_success(self):
        """Test batch extraction with some failures."""
        pass
    
    @pytest.mark.asyncio
    async def test_extract_with_pr_extraction(self):
        """Test extraction with PR URL extraction."""
        pass


class TestJiraContentSummarization:
    """Test content summarization functions."""
    
    @pytest.mark.asyncio
    async def test_summarize_single_issue_success(self):
        """Test successful single issue summarization."""
        pass
    
    @pytest.mark.asyncio
    async def test_summarize_batch_with_progress_callback(self):
        """Test batch summarization with progress tracking."""
        pass
    
    @pytest.mark.asyncio
    async def test_summarize_llm_failure(self):
        """Test graceful handling of LLM failures."""
        pass


class TestCompositeFunctions:
    """Test composite pipeline functions."""
    
    @pytest.mark.asyncio
    async def test_complete_pipeline_with_prs(self):
        """Test complete extraction and summarization pipeline."""
        pass
    
    @pytest.mark.asyncio
    async def test_batch_pipeline_with_progress(self):
        """Test batch pipeline with progress callback."""
        pass
```

### Integration Tests

```python
class TestJiraContentServiceIntegration:
    """Integration tests with real services."""
    
    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_real_jira_extraction(self):
        """Test extraction with real Jira service."""
        pass
    
    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_real_llm_summarization(self):
        """Test summarization with real LLM service."""
        pass
```

---

## Performance Considerations

### Concurrency Limits

| Operation | Default Limit | Rationale |
|-----------|---------------|-----------|
| Jira Extraction | 5 | Jira API rate limits |
| LLM Summarization | 3 | LLM API rate limits and cost |
| GitHub PR Fetching | 5 | GitHub API rate limits |

### Optimization Strategies

1. **Parallel Execution**
   - Use `asyncio.gather()` for independent operations
   - Implement semaphores for concurrency control
   - Process in batches to avoid overwhelming APIs

2. **Caching**
   - Cache extraction results using Redis
   - Use cache keys: `jira:content:extraction:{issue_key}`
   - Cache summaries: `jira:content:summary:{issue_key}`
   - TTL: 1 hour for extractions, 24 hours for summaries

3. **Progress Tracking**
   - Async callbacks for real-time progress updates
   - Non-blocking progress reporting
   - Useful for long-running batch operations

---

## Migration Plan

### Phase 1: Create Service (Week 1)

1. ✅ Create design document (this document)
2. Create data models in `jira_content_models.py`
3. Implement core extraction functions
4. Implement core summarization functions
5. Add unit tests

### Phase 2: Add Composite Functions (Week 2)

1. Implement composite pipeline functions
2. Add GitHub PR functions
3. Create prompt templates
4. Add integration tests

### Phase 3: Migrate RCAAutomationService (Week 3)

1. Update RCAAutomationService to use new service
2. Remove duplicate code from RCAAutomationService
3. Update RCA tests
4. Verify RCA functionality

### Phase 4: Enable Other Services (Week 4)

1. Integrate with QA Plan Service
2. Update documentation
3. Add usage examples
4. Performance testing and optimization

---

## Usage Examples

### Example 1: Simple Extraction

```python
from qm_app.services.jira_service.jira_content_service import JiraContentService

async def extract_issue():
    service = JiraContentService()
    
    result = await service.extract_jira_content_async(
        issue_key="BCVE-5106"
    )
    
    if result.success:
        print(f"Description: {result.description}")
        print(f"Comments: {len(result.comments)}")
        print(f"PRs: {result.pr_urls}")
    else:
        print(f"Error: {result.error_message}")
```

### Example 2: Batch Extraction with Progress

```python
from qm_app.services.jira_service.jira_content_service import JiraContentService

async def extract_batch_with_progress():
    service = JiraContentService()
    
    async def on_progress(processed, total, key):
        print(f"Progress: {processed}/{total} - {key}")
    
    result = await service.extract_jira_content_batch_async(
        issue_keys=["BCVE-5106", "BCVE-5107", "BCVE-5108"],
        progress_callback=on_progress,
        concurrency_limit=5
    )
    
    print(f"Successful: {result.successful_count}/{result.total_issues}")
    print(f"Failed: {result.failed_count}")
```

### Example 3: Complete Pipeline

```python
from qm_app.services.jira_service.jira_content_service import JiraContentService
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService

async def complete_pipeline():
    # Initialize service with LLM and prompt services
    service = JiraContentService(
        llm_service=LLMService(),
        prompt_service=PromptTemplateService()
    )
    
    jira_summary, pr_summaries = await service.extract_and_summarize_jira_content_async(
        issue_key="BCVE-5106"
    )
    
    print(f"Issue Summary: {jira_summary.description_summary}")
    print(f"Key Points: {jira_summary.key_points}")
    print(f"PR Summaries: {len(pr_summaries)}")
    
    for pr in pr_summaries:
        print(f"  - {pr.title}: {pr.summary}")
```

### Example 4: Batch Processing with Service Instance

```python
from qm_app.services.jira_service.jira_content_service import JiraContentService

async def process_issues_for_rca():
    # Initialize service once
    service = JiraContentService()
    
    issue_keys = ["BCVE-5106", "BCVE-5107"]
    
    # Extract all issues in batch
    extraction_result = await service.extract_jira_content_batch_async(
        issue_keys=issue_keys
    )
    
    # Filter successful extractions
    successful = [r for r in extraction_result.results if r.success]
    
    # Summarize successful extractions in batch
    summary_result = await service.summarize_jira_content_batch_async(
        contents=successful
    )
    
    return summary_result.results
```

---

## Adherence to Project Conventions

### Inheritance-Based Service Pattern ✅

- Extends `JiraService` to inherit all base functionality
- Follows Django service pattern with class-based methods
- Maintains singleton pattern from parent class
- Reuses parent's cache configuration and connection management

### Immutable Data Models ✅

- Frozen dataclasses for all result objects
- Clear input/output contracts using type hints
- Separation between extraction and summarization results

### Batch Operations with Callbacks ✅

- All operations support batch mode
- Progress callbacks for long-running operations
- Async callbacks for non-blocking updates

### Retry Logic (Tenacity) ✅

- Use `@retry` decorator for LLM and API calls
- Exponential backoff strategy
- Retry only on transient errors

### Error Handling ✅

- Result objects with success flags
- Graceful degradation
- Partial success support
- Detailed error messages

### Code Organization ✅

- Service in `qm_app/services/jira_service/`
- Models in `models/` subdirectory
- Documentation in `docs/` subdirectory
- Tests in `tests/` subdirectory

### File Size Guidelines ✅

- Service file: ~400-500 lines (within 600 line limit)
- Model file: ~200 lines
- Test file: ~300-400 lines

---

## Related Documentation

- [Project Overview](../../../.cursor/rules/project-overview.mdc)
- [Development Workflow](../../../.cursor/rules/development-workflow.mdc)
- [Jira Service README](../README.md)
- [Jira Update Service](../../../docs/features/JIRA_UPDATE_SERVICE.md)
- [GitHub PR Service](../../github_service/docs/GITHUB_PR_SERVICE.md) - **PR data fetching, extraction, and LLM summarization**
- [LLM Service](../../llm/llm_service.py) - LLM integration with `async_cached_chain_invoke`
- [Prompt Template Service](../../prompt_templates/prompt_template_service.py) - Configurable prompt templates
- [Cache Utils](../../cache_service/cache_utils.py) - Redis caching utilities
- [LLM Services](../../../docs/features/LLM_SERVICES.md)

---

## Appendix: Class Method Signatures Summary

```python
# Type Aliases
AsyncProgressCallback = Callable[[int, int, str], Awaitable[None]]

class JiraContentService(JiraService):
    """
    Specialized Jira service for content extraction and summarization.
    Inherits all base Jira API functionality from JiraService.
    """
    
    def __init__(
        self,
        cache_key_prefix: str = "jira:content:v0",
        cache_config=None,
        llm_service=None,
        prompt_service=None
    )
    
    # Extraction Methods
    async def extract_jira_content_async(
        self,
        issue_key: str,
        fetch_comments: bool = True,
        extract_prs: bool = True
    ) -> JiraContentExtraction
    
    async def extract_jira_content_batch_async(
        self,
        issue_keys: List[str],
        fetch_comments: bool = True,
        extract_prs: bool = True,
        progress_callback: Optional[AsyncProgressCallback] = None,
        concurrency_limit: int = 5
    ) -> BatchExtractionResult
    
    # Summarization Methods (uses self.llm_service with async_cached_chain_invoke)
    async def summarize_jira_content_async(
        self,
        content: JiraContentExtraction,
        prompt_name: str = "jira_issue_summarization"
    ) -> JiraContentSummary
    
    async def summarize_jira_content_batch_async(
        self,
        contents: List[JiraContentExtraction],
        prompt_name: str = "jira_issue_summarization",
        progress_callback: Optional[AsyncProgressCallback] = None,
        concurrency_limit: int = 3
    ) -> BatchSummarizationResult
    
    # Composite Pipeline Methods
    async def extract_and_summarize_jira_content_async(
        self,
        issue_key: str,
        include_pr_summaries: bool = True
    ) -> tuple[JiraContentSummary, List[GitHubPRContentSummary]]
    
    async def extract_and_summarize_jira_content_batch_async(
        self,
        issue_keys: List[str],
        include_pr_summaries: bool = True,
        progress_callback: Optional[AsyncProgressCallback] = None,
        concurrency_limit: int = 3
    ) -> List[tuple[JiraContentSummary, List[GitHubPRContentSummary]]]

# Helper Functions (module-level utility functions)
def combine_comments_text(comments: List['JiraComment']) -> str
def filter_successful_extractions(results: List[JiraContentExtraction]) -> List[JiraContentExtraction]
def partition_results(results: List[JiraContentExtraction]) -> tuple[List[JiraContentExtraction], List[JiraContentExtraction]]
```

**LLM Integration Notes**:
- All summarization methods use `self.llm_service.async_cached_chain_invoke` for cached LLM calls
- LLM and prompt services are initialized in `__init__` and stored as instance attributes
- Output format is JSON for structured response parsing
- Prompts are configurable via `self.prompt_service` using `prompt_name` parameter
- Default prompt: `"jira_issue_summarization"` for Jira issue summaries
- GitHub PR summarization handled by `GitHubPRSummarizationService` (separate class)

---

**Document Version**: 2.1  
**Created**: 2025-11-27  
**Updated**: 2025-11-27  
**Author**: Design Team  
**Status**: Updated - Enhanced Parallel Processing

**Changelog**:
- v2.1: **Enhanced batch processing** - Updated `extract_and_summarize_jira_content_batch_async` to use `asyncio.gather` with semaphore for true parallel processing. Added detailed implementation strategy for `async_cached_chain_invoke` with JSON output parser for structured LLM responses.
- v2.0: **Major refactor** - Changed from functional programming style to class-based inheritance design. `JiraContentService` now extends `JiraService` and uses instance methods instead of standalone functions. LLM and prompt services are initialized in `__init__`.
- v1.1: Updated GitHub PR function documentation to reference `async_cached_chain_invoke` with JSON output, added configurable prompt support, updated function signatures with full parameters
