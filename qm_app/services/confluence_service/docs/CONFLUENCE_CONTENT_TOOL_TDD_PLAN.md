# Confluence Content Tool - TDD Design Plan

> **Implementation Status**: ✅ **IMPLEMENTED** (2026-01-24)
>
> Core implementation complete. See `qm_app/services/confluence_service/tools/` and `qm_app/services/shared/text_chunker.py`.


## 1. Overview

### 1.1 Objective

Expose the Confluence service's `extract_content_async` function as OpenAI Agent SDK tools for LLM consumption, including:

1. **Single Page Tool**: `fetch_confluence_content_tool` - Fetch and extract content from a single page
2. **Batch Tool**: `fetch_confluence_contents_batch_tool` - Fetch content from multiple pages
3. **Generalized Chunker**: Create a reusable `TextContentChunker` utility that benefits both Confluence and GitHub PR services

### 1.2 Success Criteria

| Criterion | Target |
|:---|:---|
| **Tests Pass** | 100% of unit and integration tests pass |
| **Coverage** | ≥90% code coverage on new code |
| **Functional Style** | Pure functions, small chunks (10-20 lines each) |
| **Resilience** | `confluence_breaker` circuit breaker + retry with exponential backoff |
| **Reusability** | Chunker utility usable by both Confluence and PR services |

### 1.3 Design Principles

- **Re-use Existing Service**: Wrap `ConfluenceService.extract_content_async()`
- **Consistent Pattern**: Follow established pattern from `tavily_service/tools/`
- **LLM-Optimized Output**: Return content in a format easily consumable by LLMs
- **Graceful Error Handling**: Always return a result model, never crash the agent loop
- **Token-Aware Chunking**: Intelligent chunking for large pages using generalized chunker

---

## 2. Architecture

### 2.1 High-Level Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            OpenAI Agent SDK                                 │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  fetch_confluence_content_tool (single page)                        │    │
│  │  fetch_confluence_contents_batch_tool (multiple pages)              │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                     ConfluenceService                               │    │
│  │  @confluence_breaker + retry                                        │    │
│  │  extract_content_async()                                            │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │               TextContentChunker (qm_app/utils/)                    │    │
│  │  - Generic chunking logic                                           │    │
│  │  - Token-aware splitting                                            │    │
│  │  - Configurable strategies                                          │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 New Components Diagram

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                          NEW COMPONENTS                                      │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  qm_app/services/shared/                                                     │
│  └── text_chunker.py          <── NEW: Generic TextContentChunker           │
│                                                                              │
│  qm_app/utils/                                                               │
│  └── circuit_breaker.py       <── MODIFIED: Add confluence_breaker          │
│                                                                              │
│  qm_app/services/confluence_service/tools/                                   │
│  ├── __init__.py                                                             │
│  ├── models.py                <── Pydantic output models                     │
│  ├── content_adapter.py       <── ChunkableConfluenceContent adapter         │
│  ├── fetch_content_tool.py    <── Tool implementations                      │
│  └── debug_playground.py      <── Debug/testing script                      │
│                                                                              │
│  qm_app/services/qa_service/qa_defects_service/utils/                        │
│  └── pr_data_chunker.py       <── FUTURE: Refactor to use TextContentChunker │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Generalized TextContentChunker Design

### 3.1 Motivation

The existing `PRDataChunker` has well-designed chunking logic that can be generalized:

| Current (PRDataChunker) | Generalized (TextContentChunker) |
|:---|:---|
| PR-specific data types | Any text content |
| Hardcoded section names | Configurable section definitions |
| Coupled to GitHubPRData | Works with ChunkableContent protocol |
| In qa_defects_service | In qm_app/utils (shared) |

### 3.2 ChunkableContent Protocol

```python
# qm_app/utils/text_chunker.py
"""
Generic Text Content Chunker - Token-aware chunking for LLM consumption.

Implements a hierarchical chunking strategy that can be reused by:
- Confluence page extraction
- GitHub PR data processing
- Any text content that needs LLM-friendly chunking
"""

from typing import Protocol, List, Optional, Tuple, runtime_checkable
from dataclasses import dataclass
from enum import Enum


class OversizedContentStrategy(Enum):
    """Strategy for handling content that exceeds max_chunk_tokens."""
    TRUNCATE = "truncate"       # Truncate with "[truncated: X tokens]" suffix
    FORCE_SPLIT = "force_split" # Split mid-content into multiple chunks
    PLACEHOLDER = "placeholder" # Replace entire content with placeholder


@dataclass(frozen=True)
class ChunkingConfig:
    """
    Configuration for text content chunking.
    
    Attributes:
        max_chunk_tokens: Maximum tokens per chunk (default: 8000)
        overlap_tokens: Overlap between chunks for context (default: 200)
        include_header_in_each_chunk: Repeat header in each chunk (default: True)
        oversized_strategy: How to handle oversized content (default: TRUNCATE)
        oversized_context_chars: Characters to preserve when truncating (default: 500)
    """
    max_chunk_tokens: int = 8000
    overlap_tokens: int = 200
    include_header_in_each_chunk: bool = True
    oversized_strategy: OversizedContentStrategy = OversizedContentStrategy.TRUNCATE
    oversized_context_chars: int = 500


@dataclass(frozen=True)
class ContentSection:
    """
    A section of content to be chunked.
    
    Represents a logical unit (e.g., a file, a table, a paragraph block)
    that should ideally stay together but can be split if too large.
    """
    name: str              # Section identifier (e.g., "file:main.py", "table:1")
    content: str           # The actual content
    priority: int = 0      # Higher priority sections placed first
    splittable: bool = True  # Whether this section can be split


@runtime_checkable
class ChunkableContent(Protocol):
    """
    Protocol for content that can be chunked.
    
    Any class implementing this protocol can be chunked by TextContentChunker.
    This allows both Confluence pages and GitHub PRs to use the same chunker.
    """
    
    def get_header(self) -> str:
        """Return the header/context that should appear in each chunk."""
        ...
    
    def get_sections(self) -> List[ContentSection]:
        """Return the content divided into logical sections."""
        ...
    
    def get_identifier(self) -> str:
        """Return a unique identifier for this content (for logging/continuation)."""
        ...
```

### 3.3 TextContentChunker Class

```python
class TextContentChunker:
    """
    Generic token-aware content chunker.
    
    Implements hierarchical chunking strategy:
    1. If total content fits in limit, return as single chunk
    2. If not, chunk by sections (preserving section boundaries)
    3. If individual sections are too large, split them
    4. Handle oversized lines using configurable strategy
    
    Usage:
        >>> chunker = TextContentChunker(config=ChunkingConfig(max_chunk_tokens=8000))
        >>> chunks, total = chunker.chunk(content)
        >>> for chunk in chunks:
        ...     result = await llm.analyze(chunk)
    """
    
    def __init__(
        self,
        config: Optional[ChunkingConfig] = None,
        token_counter: Optional[Callable[[str], int]] = None,
    ):
        """
        Initialize TextContentChunker.
        
        Args:
            config: Chunking configuration (uses defaults if None)
            token_counter: Function to count tokens (uses LLMService if None)
        """
        self.config = config or ChunkingConfig()
        self._token_counter = token_counter
    
    @property
    def token_counter(self) -> Callable[[str], int]:
        """Lazy-load token counter from LLMService."""
        if self._token_counter is None:
            from qm_app.services.llm.llm_service import get_llm_service
            self._token_counter = get_llm_service().count_tokens
        return self._token_counter
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return self.token_counter(text)
    
    def chunk(self, content: ChunkableContent) -> Tuple[List[str], int]:
        """
        Chunk content into LLM-digestible pieces.
        
        Args:
            content: Any object implementing ChunkableContent protocol
            
        Returns:
            Tuple of (list of text chunks, total token count)
        """
        # Implementation follows _build_hierarchical_chunks pattern
        ...
    
    def chunk_text(
        self,
        text: str,
        header: str = "",
        identifier: str = "",
    ) -> Tuple[List[str], int]:
        """
        Simple text chunking without section awareness.
        
        Args:
            text: Plain text to chunk
            header: Optional header for chunks
            identifier: Optional identifier for continuation headers
            
        Returns:
            Tuple of (list of text chunks, total token count)
        """
        ...
```

### 3.4 Confluence Content Adapter

```python
# qm_app/services/confluence_service/tools/content_adapter.py
"""
Adapter to make ExtractedPageContent compatible with TextContentChunker.
"""

from typing import List
from dataclasses import dataclass

from qm_app.utils.text_chunker import ChunkableContent, ContentSection
from qm_app.services.confluence_service.models.extracted_content_models import (
    ExtractedPageContent,
)


@dataclass
class ChunkableConfluenceContent:
    """
    Adapter to make Confluence page content chunkable.
    
    Implements ChunkableContent protocol.
    """
    page_id: str
    page_title: str
    page_url: str
    space_key: str
    extracted: ExtractedPageContent
    
    def get_header(self) -> str:
        """Return page header for context."""
        return (
            f"# Confluence Page: {self.page_title}\n"
            f"URL: {self.page_url}\n"
            f"Space: {self.space_key}\n"
            f"Page ID: {self.page_id}"
        )
    
    def get_sections(self) -> List[ContentSection]:
        """Divide content into logical sections."""
        sections = []
        
        # Main text content (highest priority)
        if self.extracted.plain_text:
            sections.append(ContentSection(
                name="content",
                content=self.extracted.plain_text,
                priority=0,
                splittable=True,
            ))
        
        # Tables (medium priority)
        for i, table in enumerate(self.extracted.tables):
            sections.append(ContentSection(
                name=f"table:{i+1}",
                content=f"## Table {i+1}\n{table.raw_json}",
                priority=1,
                splittable=False,  # Tables should stay together
            ))
        
        # URLs (low priority, small)
        if self.extracted.urls:
            url_content = "## Links\n" + "\n".join(
                f"- [{url.text}]({url.url}) ({url.url_type})"
                for url in self.extracted.urls
            )
            sections.append(ContentSection(
                name="urls",
                content=url_content,
                priority=2,
                splittable=False,
            ))
        
        return sections
    
    def get_identifier(self) -> str:
        """Return page URL for continuation references."""
        return self.page_url or self.page_id
```

### 3.5 PRDataChunker Refactor Plan

After `TextContentChunker` is implemented, `PRDataChunker` can be refactored to use it:

```python
# Future refactor of pr_data_chunker.py
from qm_app.utils.text_chunker import TextContentChunker, ChunkableContent, ContentSection


@dataclass
class ChunkableGitHubPR:
    """Adapter for GitHub PR data."""
    pr_data: GitHubPRData
    
    def get_header(self) -> str:
        return (
            f"# Pull Request: {self.pr_data.pr_title or '(No title)'}\n"
            f"URL: {self.pr_data.pr_url}\n"
            f"Author: {self.pr_data.author or 'Unknown'}\n"
            f"State: {self.pr_data.state or 'unknown'}\n"
            f"Stats: {self.pr_data.file_count} files, {len(self.pr_data.commits or [])} commits, "
            f"+{self.pr_data.additions}/-{self.pr_data.deletions}\n\n"
            f"## Description\n{self.pr_data.pr_body or '(No description)'}"
        )
    
    def get_sections(self) -> List[ContentSection]:
        sections = []
        # Files as sections
        for fc in (self.pr_data.file_details or []):
            sections.append(ContentSection(
                name=f"file:{fc.filename}",
                content=fc.to_text(include_patch=True),
                priority=0,
                splittable=True,
            ))
        # Commits as sections
        for commit in (self.pr_data.commits or []):
            sections.append(ContentSection(
                name=f"commit:{commit.sha[:7]}",
                content=commit.to_text(),
                priority=1,
                splittable=False,
            ))
        return sections
    
    def get_identifier(self) -> str:
        return self.pr_data.pr_url


class PRDataChunker:
    """Refactored to use TextContentChunker internally."""
    
    def __init__(self, config: Optional[ChunkingConfig] = None):
        self._chunker = TextContentChunker(config=config)
    
    def chunk(self, pr_data: GitHubPRData) -> Tuple[List[str], int]:
        chunkable = ChunkableGitHubPR(pr_data=pr_data)
        return self._chunker.chunk(chunkable)
```

---

## 4. Circuit Breaker: confluence_breaker

### 4.1 Configuration

Add to `qm_app/utils/circuit_breaker.py`:

```python
# Confluence API circuit breaker
# Opens after 5 failures, resets after 60 seconds
# Confluence API can be slow, similar to JIRA
confluence_breaker = create_circuit_breaker(
    name="confluence_api",
    fail_max=5,
    reset_timeout=60,
)

# Update registry
_BREAKER_REGISTRY["confluence_api"] = confluence_breaker

# Update __all__
__all__ = [
    # ... existing exports ...
    "confluence_breaker",
]
```

### 4.2 Integration with ConfluenceService

The `confluence_breaker` can be applied at the tool level or service level:

```python
# Option 1: At tool level (recommended for tools)
from qm_app.utils.circuit_breaker import confluence_breaker, async_circuit_breaker
from qm_app.utils.retry import api_retry

@async_circuit_breaker(confluence_breaker)
@api_retry
async def fetch_confluence_content_tool(...):
    ...

# Option 2: At service level (for internal use)
# Would require modifying ConfluenceService methods
```

---

## 5. Output Models (Pydantic)
location: `qm_app/services/confluence_service/tools/models.py`

### 5.1 ConfluenceUrlInfo

```python
class ConfluenceUrlInfo(BaseModel):
    """URL extracted from Confluence page content."""
    url: str
    text: str
    url_type: str  # 'external', 'confluence', 'attachment'
```

### 5.2 ConfluenceTableInfo

```python
class ConfluenceTableInfo(BaseModel):
    """Table extracted from Confluence page."""
    headers: List[str]
    row_count: int
    raw_json: str
```

### 5.3 ConfluenceContentChunk

```python
class ConfluenceContentChunk(BaseModel):
    """
    A single chunk of Confluence page content.
    
    Used when page content is too large for a single response.
    """
    chunk_index: int
    total_chunks: int
    content: str
    token_count: int
```

### 5.4 ConfluenceContentResult

```python
class ConfluenceContentResult(BaseModel):
    """
    Result from fetch_confluence_content_tool.
    
    Contains extracted content optimized for LLM consumption.
    Large pages are automatically chunked.
    """
    # Page identification
    page_id: str
    page_title: Optional[str] = None
    page_url: Optional[str] = None
    space_key: Optional[str] = None
    
    # Content (for single chunk or small pages)
    plain_text: str = ""
    tables: List[ConfluenceTableInfo] = []
    urls: List[ConfluenceUrlInfo] = []
    
    # Chunking info (for large pages)
    is_chunked: bool = False
    chunks: List[ConfluenceContentChunk] = []
    total_tokens: int = 0
    
    # Metadata
    extraction_timestamp: str = ""
    char_count: int = 0
    table_count: int = 0
    url_count: int = 0
    
    # Error handling
    success: bool = True
    error_message: Optional[str] = None
    
    class Config:
        extra = "ignore"
```

### 5.5 ConfluenceBatchContentResult

```python
class ConfluenceBatchContentResult(BaseModel):
    """
    Result from fetch_confluence_contents_batch_tool.
    
    Contains results for multiple pages in a single response.
    """
    # Summary
    total_requested: int
    successful: int
    failed: int
    
    # Results
    results: List[ConfluenceContentResult] = []
    
    # Aggregated stats
    total_tokens: int = 0
    total_chars: int = 0
    
    # Error handling
    success: bool = True
    error_message: Optional[str] = None
    
    class Config:
        extra = "ignore"
```

---

## 6. Tool Implementation

### 6.1 Single Page Tool

```python
# qm_app/services/confluence_service/tools/fetch_content_tool.py
"""
Confluence Content Tool - Fetch and extract Confluence page content for LLM agents.
"""

from typing import Optional
from qm_app.utils.circuit_breaker import confluence_breaker, async_circuit_breaker
from qm_app.utils.retry import api_retry
from qm_app.utils.text_chunker import TextContentChunker, ChunkingConfig
from qm_app.services.confluence_service.confluence_service import ConfluenceService
from qm_app.services.confluence_service.tools.models import (
    ConfluenceContentResult,
    ConfluenceContentChunk,
)
from qm_app.services.confluence_service.tools.content_adapter import (
    ChunkableConfluenceContent,
)


# Default chunking config for Confluence
DEFAULT_CONFLUENCE_CHUNKING_CONFIG = ChunkingConfig(
    max_chunk_tokens=8000,
    overlap_tokens=200,
    include_header_in_each_chunk=True,
)


async def fetch_confluence_content_tool(
    page_identifier: str,
    extract_plain_text: bool = True,
    extract_tables: bool = True,
    extract_urls: bool = True,
    use_cache: bool = True,
    max_chunk_tokens: int = 8000,
) -> ConfluenceContentResult:
    """
    Fetch and extract content from a Confluence page for LLM consumption.
    
    Use this tool to get the content of a Confluence page in a format
    optimized for LLM processing. Returns plain text, tables as JSON,
    and extracted URLs. Large pages are automatically chunked.
    
    Args:
        page_identifier: Confluence page ID or full page URL
        extract_plain_text: Whether to extract plain text (default: True)
        extract_tables: Whether to extract tables as JSON (default: True)
        extract_urls: Whether to extract URLs (default: True)
        use_cache: Whether to use cached results (default: True)
        max_chunk_tokens: Maximum tokens per chunk (default: 8000)
    
    Returns:
        ConfluenceContentResult with extracted content, optionally chunked
    """
    # Implementation with chunking support
    ...
```

### 6.2 Batch Tool

```python
async def fetch_confluence_contents_batch_tool(
    page_identifiers: List[str],
    extract_plain_text: bool = True,
    extract_tables: bool = True,
    extract_urls: bool = True,
    use_cache: bool = True,
    max_chunk_tokens: int = 8000,
    max_concurrent: int = 5,
) -> ConfluenceBatchContentResult:
    """
    Fetch and extract content from multiple Confluence pages.
    
    Use this tool to batch-fetch content from multiple pages efficiently.
    Pages are fetched concurrently with rate limiting.
    
    Args:
        page_identifiers: List of page IDs or URLs (max 20)
        extract_plain_text: Whether to extract plain text (default: True)
        extract_tables: Whether to extract tables (default: True)
        extract_urls: Whether to extract URLs (default: True)
        use_cache: Whether to use cached results (default: True)
        max_chunk_tokens: Maximum tokens per chunk (default: 8000)
        max_concurrent: Maximum concurrent requests (default: 5)
    
    Returns:
        ConfluenceBatchContentResult with all page results
    """
    # Limit to prevent abuse
    limited_identifiers = page_identifiers[:20]
    
    # Fetch pages concurrently with semaphore
    semaphore = asyncio.Semaphore(max_concurrent)
    
    async def fetch_single(identifier: str) -> ConfluenceContentResult:
        async with semaphore:
            return await fetch_confluence_content_tool(
                page_identifier=identifier,
                extract_plain_text=extract_plain_text,
                extract_tables=extract_tables,
                extract_urls=extract_urls,
                use_cache=use_cache,
                max_chunk_tokens=max_chunk_tokens,
            )
    
    results = await asyncio.gather(
        *[fetch_single(id) for id in limited_identifiers],
        return_exceptions=True,
    )
    
    # Process results
    successful_results = []
    failed_count = 0
    
    for result in results:
        if isinstance(result, Exception):
            failed_count += 1
            successful_results.append(ConfluenceContentResult(
                page_id="unknown",
                success=False,
                error_message=str(result),
            ))
        elif not result.success:
            failed_count += 1
            successful_results.append(result)
        else:
            successful_results.append(result)
    
    return ConfluenceBatchContentResult(
        total_requested=len(limited_identifiers),
        successful=len(limited_identifiers) - failed_count,
        failed=failed_count,
        results=successful_results,
        total_tokens=sum(r.total_tokens for r in successful_results if r.success),
        total_chars=sum(r.char_count for r in successful_results if r.success),
        success=failed_count == 0,
        error_message=None if failed_count == 0 else f"{failed_count} pages failed",
    )
```

---

## 7. File Structure

```
qm_app/
├── utils/
│   ├── text_chunker.py          # NEW: Generic TextContentChunker
│   └── circuit_breaker.py       # MODIFIED: Add confluence_breaker
│
└── services/
    └── confluence_service/
        ├── tools/
        │   ├── __init__.py      # Export tools
        │   ├── models.py        # Pydantic output models
        │   ├── fetch_content_tool.py  # Tool implementations
        │   └── content_adapter.py     # ChunkableConfluenceContent adapter
        └── tests/
            ├── test_fetch_content_tool.py
            └── test_content_adapter.py
```

---

## 8. Test Strategy

### 8.1 Test File Structure

```
qm_app/
├── utils/tests/
│   └── test_text_chunker.py             # Generic chunker tests
│
└── services/confluence_service/tests/
    ├── test_fetch_content_tool.py       # Tool tests
    ├── test_fetch_batch_tool.py         # Batch tool tests
    └── test_content_adapter.py          # Adapter tests
```

### 8.2 TextContentChunker Tests

| Test Case | Description | Input | Expected |
|:---|:---|:---|:---|
| `test_small_content_single_chunk` | Content fits in limit | 100 tokens | 1 chunk |
| `test_large_content_multiple_chunks` | Content exceeds limit | 20000 tokens | Multiple chunks |
| `test_section_boundary_preserved` | Sections stay together | Sections < limit | Sections not split |
| `test_large_section_split` | Large section is split | Section > limit | Section chunks |
| `test_oversized_line_truncate` | Truncate strategy | Line > limit | Truncated |
| `test_oversized_line_placeholder` | Placeholder strategy | Line > limit | Placeholder |
| `test_header_in_each_chunk` | Header repetition | Config enabled | Header in all |
| `test_protocol_compliance` | ChunkableContent works | Adapter class | Chunks correctly |

### 8.3 Single Page Tool Tests

#### Happy Path

| Test Case | Description | Input | Expected |
|:---|:---|:---|:---|
| `test_fetch_by_page_id` | Fetch by ID | page_id="123" | Content extracted |
| `test_fetch_by_url` | Fetch by URL | URL string | Content extracted |
| `test_fetch_with_chunking` | Large page chunked | Large page | is_chunked=True |
| `test_fetch_with_tables` | Tables extracted | Page with tables | tables populated |
| `test_fetch_with_urls` | URLs extracted | Page with links | urls populated |
| `test_fetch_cached` | Cache hit | Same page twice | Faster second call |

#### Negative Path

| Test Case | Description | Input | Expected |
|:---|:---|:---|:---|
| `test_fetch_empty_identifier` | Empty ID | page_id="" | success=False |
| `test_fetch_nonexistent` | Page not found | Invalid ID | success=False |
| `test_fetch_service_error` | API error | - | success=False |
| `test_fetch_circuit_open` | Circuit breaker open | - | error with breaker name |

#### Edge Cases

| Test Case | Description | Input | Expected |
|:---|:---|:---|:---|
| `test_fetch_whitespace_id` | Whitespace trimmed | " 123 " | Works |
| `test_fetch_empty_page` | No content | Empty page | success=True, empty text |
| `test_fetch_special_chars` | Unicode content | Content with emoji | Properly encoded |

### 8.4 Batch Tool Tests

| Test Case | Description | Input | Expected |
|:---|:---|:---|:---|
| `test_batch_multiple_pages` | Fetch multiple | 3 page IDs | 3 results |
| `test_batch_partial_failure` | Some pages fail | 2 valid, 1 invalid | 2 success, 1 fail |
| `test_batch_all_fail` | All pages fail | All invalid | failed = total |
| `test_batch_max_limit` | Limit enforced | 25 IDs | Only 20 fetched |
| `test_batch_concurrent_limit` | Concurrency controlled | 10 pages | Max 5 concurrent |
| `test_batch_empty_list` | Empty input | [] | Empty results |

---

## 9. Implementation Checklist

### Phase 1: Generic Chunker
- [ ] Create `qm_app/utils/text_chunker.py`
- [ ] Define `ChunkingConfig`, `ContentSection`, `ChunkableContent`
- [ ] Implement `TextContentChunker` core logic
- [ ] Add tests in `qm_app/utils/tests/test_text_chunker.py`

### Phase 2: Circuit Breaker
- [ ] Add `confluence_breaker` to `qm_app/utils/circuit_breaker.py`
- [ ] Update `_BREAKER_REGISTRY`
- [ ] Update `__all__` exports

### Phase 3: Models & Adapter
- [ ] Create `qm_app/services/confluence_service/tools/models.py`
- [ ] Create `qm_app/services/confluence_service/tools/content_adapter.py`
- [ ] Add tests for content adapter

### Phase 4: Tools
- [ ] Create `qm_app/services/confluence_service/tools/fetch_content_tool.py`
- [ ] Implement `fetch_confluence_content_tool`
- [ ] Implement `fetch_confluence_contents_batch_tool`
- [ ] Create `qm_app/services/confluence_service/tools/__init__.py`

### Phase 5: Tests
- [ ] Create `test_fetch_content_tool.py`
- [ ] Create `test_fetch_batch_tool.py`
- [ ] Verify ≥90% coverage

### Phase 6: Refactor PRDataChunker
- [ ] Create `ChunkableGitHubPR` adapter
- [ ] Refactor `PRDataChunker` to use `TextContentChunker`
- [ ] Update PR chunker tests

### Phase 7: Debug PlayGround
- [ ] Create `qm_app/services/confluence_service/tools/debug_playground.py`

---

## 10. Debug PlayGround

To satisfy the **Verification & Testability** workflow, the implementation **MUST** include a debug sandbox.

**File**: `qm_app/services/confluence_service/tools/debug_playground.py`

**Proposed Content**:
```python
import asyncio
import os
import sys

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")))

from qm_app.services.confluence_service.tools.fetch_content_tool import (
    fetch_confluence_content_tool,
    fetch_confluence_contents_batch_tool
)

async def main():
    print("🚀 Starting Confluence Tool Debugger...")
    
    # 1. Test Single Page
    page_id = "12345" # REPLACE WITH REAL ID
    print(f"\nTesting Single Page Fetch: {page_id}")
    result = await fetch_confluence_content_tool(page_identifier=page_id)
    print(f"Status: {'✅ Success' if result.success else '❌ Failed'}")
    if result.success:
        print(f"Title: {result.page_title}")
        print(f"Chunks: {len(result.chunks)}")
        print(f"Verified Token Count: {result.total_tokens}")

    # 2. Test Batch
    print("\nTesting Batch Fetch...")
    ids = ["12345", "67890"] # REPLACE WITH REAL IDS
    batch_res = await fetch_confluence_contents_batch_tool(page_identifiers=ids)
    print(f"Batch Status: {batch_res.successful}/{batch_res.total_requested} successful")

if __name__ == "__main__":
    asyncio.run(main())
```

### Automated Verification

```bash
# Run all tests
source .venv/bin/activate
pytest qm_app/utils/tests/test_text_chunker.py -v
pytest qm_app/services/confluence_service/tests/test_fetch_content_tool.py -v
pytest qm_app/services/confluence_service/tests/test_fetch_batch_tool.py -v

# With coverage
pytest qm_app/services/confluence_service/tests/ -v \
    --cov=qm_app/services/confluence_service/tools \
    --cov=qm_app/utils/text_chunker \
    --cov-report=html
```

---

## 11. Open Questions (Resolved)

| Question | Resolution |
|:---|:---|
| Batch support? | ✅ Added `fetch_confluence_contents_batch_tool` |
| Token truncation for large pages? | ✅ Implemented via `TextContentChunker` |
| Circuit breaker? | ✅ Added `confluence_breaker` |
| Generalize chunker? | ✅ Created `TextContentChunker` utility |

---

**Document Status**: Ready for review. Awaiting approval before implementation.
