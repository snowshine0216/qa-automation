# RCA Search for RAG Analysis - TDD Design Plan

> **Version**: 1.1  
> **Created**: 2026-02-07  
> **Updated**: 2026-02-07  
> **Status**: Draft
>
> **Change Log**:
> - **v1.1**: Restructured `rag_search` config to support subtypes. Added `output` subtype configuration. Added Migration Guide for breaking changes.

## 1. Overview

This document defines the TDD implementation plan for the **RAG Search** function that retrieves relevant RCA context from Weaviate for analysis queries.

### 1.1 Key Features

| Feature | Description |
|---------|-------------|
| **Hybrid Search** | Uses Weaviate hybrid search (vector + keyword) with `RELATIVE_SCORE` fusion |
| **Configurable Alpha** | Balance between keyword (0) and vector (1), default `0.5` |
| **Configurable Limit** | Maximum results to return, default `2` |
| **Conditional Evaluation** | Runs evaluation metrics (Precision, Recall, MRR) only when `DEBUG=True` |
| **Simple Function** | No agent architecture, no Langfuse - pure utility function |

### 1.2 Design Principles

- **Functional Style**: Pure functions, immutable data, clear I/O
- **Separation of Concerns**: Search logic separated from evaluation logic
- **Configuration-Driven**: YAML config via `ConfigurationService`
- **No Agent/Langfuse**: Simple utility function pattern
- **Fetch-or-Compute Cache**: Use cache service for repeated queries

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         RCA Search Module                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐     │
│  │                      Caller (Workflow/API/Agent)                    │     │
│  │  await search_rca_context(query, alpha=0.5, limit=2)               │     │
│  └────────────────────────────────────────────────────────────────────┘     │
│                                   │                                          │
│                                   ▼                                          │
│  ┌────────────────────────────────────────────────────────────────────┐     │
│  │                      rca_search.py                                  │     │
│  │  ├── search_rca_context()        ← Main entry point                │     │
│  │  ├── execute_hybrid_search()     ← Weaviate search wrapper         │     │
│  │  ├── extract_search_metadata()   ← Parse search results            │     │
│  │  └── evaluate_search_quality()   ← DEBUG=True only                 │     │
│  └────────────────────────────────────────────────────────────────────┘     │
│           │                                   │                              │
│           ▼                                   ▼                              │
│  ┌────────────────────┐           ┌─────────────────────────────┐           │
│  │ WeaviateService    │           │ Evaluation Metrics          │           │
│  │ search_hybrid()    │           │ (DEBUG=True only)           │           │
│  └────────────────────┘           │ - Precision                 │           │
│                                    │ - Recall                    │           │
│                                    │ - MRR                       │           │
│                                    └─────────────────────────────┘           │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Data Models

### 3.1 Pydantic Models (API/Search Boundary)

```python
# File: qm_app/services/qa_service/qa_assistant_agent/context/rca_search.py

from pydantic import BaseModel, Field
from typing import Optional
from dataclasses import dataclass


class RCASearchInput(BaseModel):
    """Input parameters for RCA search."""
    
    query: str = Field(description="Search query text")
    alpha: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Hybrid search alpha: 0=keyword, 1=vector"
    )
    limit: int = Field(
        default=2,
        ge=1,
        le=100,
        description="Maximum number of results to return"
    )
    collection_name: Optional[str] = Field(
        default=None,
        description="Weaviate collection name (defaults to config)"
    )


class RCASearchResultItem(BaseModel):
    """Single search result item with extracted metadata."""
    
    content: str = Field(description="Document content/text")
    score: Optional[float] = Field(default=None, description="Relevance score")
    category: list[str] = Field(default_factory=list, description="Category tags")
    severity: Optional[str] = Field(default=None, description="Severity level")
    related_issues: list[str] = Field(default_factory=list, description="Related Jira issues")
    source_id: Optional[str] = Field(default=None, description="Source document ID")


class RCASearchMetrics(BaseModel):
    """Evaluation metrics for search quality (DEBUG mode only)."""
    
    precision: float = Field(default=0.0, description="Precision ratio")
    recall: float = Field(default=0.0, description="Recall ratio")
    mrr: float = Field(default=0.0, description="Mean Reciprocal Rank")
    execution_time_ms: float = Field(description="Search execution time in milliseconds")


class RCASearchResult(BaseModel):
    """Complete search result with optional evaluation metrics."""
    
    success: bool = Field(description="Whether search succeeded")
    items: list[RCASearchResultItem] = Field(
        default_factory=list,
        description="Search result items"
    )
    total_count: int = Field(default=0, description="Total matching documents")
    query: str = Field(description="Original query")
    alpha: float = Field(description="Alpha value used")
    limit: int = Field(description="Limit value used")
    metrics: Optional[RCASearchMetrics] = Field(
        default=None,
        description="Evaluation metrics (only when DEBUG=True)"
    )
    error_message: Optional[str] = Field(default=None, description="Error details if failed")
```

### 3.2 Dataclass Models (Internal Configuration)

```python
# File: qm_app/services/qa_service/qa_assistant_agent/models/config_models.py
# (Add to existing file)

from typing import List, Optional
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RCARAGSearchSubtypeConfig:
    """Subtype configuration for RCA RAG search."""
    
    type: str                     # Subtype identifier (e.g., "rca_rag_search")
    collection_name: str          # Weaviate collection (default: RCAReports)
    default_alpha: float          # Default hybrid alpha (0.5)
    default_limit: int            # Default result limit (2)
    fusion_type: str              # Fusion algorithm (relative_score)


@dataclass(frozen=True)
class RCASearchConfig:
    """RAG Search configuration for RCA analysis.
    
    Supports subtype-based configuration for extensibility.
    Global settings (cache, evaluation) apply to all subtypes.
    """
    
    # Global settings
    cache_ttl_seconds: int        # Cache TTL for search results
    enable_evaluation_on_debug: bool  # Run metrics when DEBUG=True
    
    # Subtypes (list of typed search configurations)
    subtypes: List[RCARAGSearchSubtypeConfig] = field(default_factory=list)
    
    def get_subtype(self, type_name: str) -> Optional[RCARAGSearchSubtypeConfig]:
        """Get a specific subtype configuration by type name."""
        for subtype in self.subtypes:
            if subtype.type == type_name:
                return subtype
        return None
    
    def get_rca_rag_search_config(self) -> Optional[RCARAGSearchSubtypeConfig]:
        """Convenience method to get the RCA RAG search subtype."""
        return self.get_subtype("rca_rag_search")
    
    @classmethod
    def from_config(cls, config_service) -> 'RCASearchConfig':
        """Load RCA search configuration from YAML.
        
        Expected YAML structure:
            rag_search:
              cache_ttl_seconds: 300
              enable_evaluation_on_debug: true
              subtypes:
                - type: rca_rag_search
                  collection_name: RCAReports
                  default_alpha: 0.5
                  default_limit: 2
                  fusion_type: relative_score
        """
        config = config_service.get_config("qa_assistant_service")
        search = config.get("qa_assistant", {}).get("rag_search", {})
        
        # Parse subtypes
        subtypes_data = search.get("subtypes", [])
        subtypes = [
            RCARAGSearchSubtypeConfig(
                type=s.get("type", "rca_rag_search"),
                collection_name=s.get("collection_name", "RCAReports"),
                default_alpha=s.get("default_alpha", 0.5),
                default_limit=s.get("default_limit", 2),
                fusion_type=s.get("fusion_type", "relative_score"),
            )
            for s in subtypes_data
        ]
        
        # Provide default subtype if none defined
        if not subtypes:
            subtypes = [
                RCARAGSearchSubtypeConfig(
                    type="rca_rag_search",
                    collection_name="RCAReports",
                    default_alpha=0.5,
                    default_limit=2,
                    fusion_type="relative_score",
                )
            ]
        
        return cls(
            cache_ttl_seconds=search.get("cache_ttl_seconds", 300),
            enable_evaluation_on_debug=search.get("enable_evaluation_on_debug", True),
            subtypes=subtypes,
        )


@dataclass(frozen=True)
class OutputSubtypeConfig:
    """Subtype configuration for output destinations."""
    
    type: str                     # Output type identifier
    filename_prefix: str          # Filename prefix for reports
    weaviate_collection_name: Optional[str] = None  # Weaviate collection (for storage types)


@dataclass(frozen=True)
class QAAssistantOutputConfigV2:
    """Output configuration with typed output destinations.
    
    BREAKING CHANGE from QAAssistantOutputConfig:
    - output_directory remains at top level
    - filename_prefix and weaviate_collection_name moved to subtypes
    
    Migration Guide:
    - Old: output.filename_prefix -> use get_subtype("rca_analysis").filename_prefix
    - Old: output.weaviate_collection_name -> use get_subtype("rca_analysis").weaviate_collection_name
    """
    
    output_directory: Path
    subtypes: List[OutputSubtypeConfig] = field(default_factory=list)
    
    def get_subtype(self, type_name: str) -> Optional[OutputSubtypeConfig]:
        """Get a specific output subtype configuration by type name."""
        for subtype in self.subtypes:
            if subtype.type == type_name:
                return subtype
        return None
    
    def get_rca_analysis_config(self) -> Optional[OutputSubtypeConfig]:
        """Convenience method to get the RCA analysis output config."""
        return self.get_subtype("rca_analysis")
    
    def get_rca_rag_search_config(self) -> Optional[OutputSubtypeConfig]:
        """Convenience method to get the RCA RAG search output config."""
        return self.get_subtype("rca_rag_search")
    
    @classmethod
    def from_config(cls, config_service) -> 'QAAssistantOutputConfigV2':
        """Load output configuration from YAML.
        
        Expected YAML structure:
            output:
              output_directory: "outputs"
              subtypes:
                - type: rca_analysis
                  filename_prefix: "qa_assistant_analysis"
                  weaviate_collection_name: "RCAReports"
                - type: rca_rag_search
                  filename_prefix: "rca_rag_search"
        """
        config = config_service.get_config("qa_assistant_service")
        output = config.get("qa_assistant", {}).get("output", {})
        
        # Construct dynamic default path
        base_dir = Path(__file__).resolve().parent.parent
        default_dir = base_dir / "outputs"
        
        configured_dir = output.get("output_directory")
        output_dir = Path(configured_dir) if configured_dir else default_dir
        
        # Parse subtypes
        subtypes_data = output.get("subtypes", [])
        subtypes = [
            OutputSubtypeConfig(
                type=s.get("type", "rca_analysis"),
                filename_prefix=s.get("filename_prefix", "qa_assistant_analysis"),
                weaviate_collection_name=s.get("weaviate_collection_name"),
            )
            for s in subtypes_data
        ]
        
        # Provide default subtypes if none defined (backward compatibility)
        if not subtypes:
            subtypes = [
                OutputSubtypeConfig(
                    type="rca_analysis",
                    filename_prefix="qa_assistant_analysis",
                    weaviate_collection_name="RCAReports",
                ),
                OutputSubtypeConfig(
                    type="rca_rag_search",
                    filename_prefix="rca_rag_search",
                    weaviate_collection_name=None,
                ),
            ]
        
        return cls(
            output_directory=output_dir,
            subtypes=subtypes,
        )
```

---

## 4. Configuration Strategy

### 4.1 YAML Configuration Addition

```yaml
# File: config/qa_assistant_service.yaml
# Add to existing qa_assistant section:

qa_assistant:
  # ... existing config ...

  # RAG Search Configuration (NEW)
  rag_search:
    # Cache TTL for search results (seconds)
    # Set to 0 to disable caching
    cache_ttl_seconds: 300
    
    # Enable evaluation metrics when DEBUG=True
    enable_evaluation_on_debug: true
    
    # Typed search configurations
    subtypes:
      - type: rca_rag_search
        collection_name: RCAReports
        # Default hybrid alpha: 0 = pure keyword, 1 = pure vector
        default_alpha: 0.5
        # Default number of results to return
        default_limit: 2
        # Fusion algorithm for hybrid search
        fusion_type: "relative_score"

  # Output Configuration (UPDATED - Breaking Change)
  output:
    # Directory for generated MD reports (relative to project root)
    output_directory: "outputs"
    
    # Typed output configurations
    subtypes:
      - type: rca_analysis
        # Filename prefix for RCA analysis reports
        # Final format: {prefix}_{timestamp}.md
        filename_prefix: "qa_assistant_analysis"
        # Weaviate collection name for storing categorized results
        weaviate_collection_name: "RCAReports"
        
      - type: rca_rag_search
        # Filename prefix for RAG search evaluation reports
        # Final format: {prefix}_{timestamp}.md
        filename_prefix: "rca_rag_search"
```
---

## 5. Implementation

### 5.1 Main Entry Point

```python
# File: qm_app/services/qa_service/qa_assistant_agent/context/rca_search.py

"""
RCA Search - RAG search for RCA analysis context retrieval.

Provides hybrid search (vector + keyword) for retrieving relevant RCA
context from Weaviate. Includes optional evaluation metrics when DEBUG=True.

Usage:
    from qm_app.services.qa_service.qa_assistant_agent.context.rca_search import (
        search_rca_context,
    )
    
    result = await search_rca_context(
        query="How to fix memory leaks in dashboard widgets?",
        alpha=0.5,
        limit=2,
    )
"""

from typing import Optional
from django.conf import settings

from qm_app.services.storage.weaviate import get_weaviate_service
from qm_app.services.storage.weaviate.models import (
    HybridSearchInput,
    HybridFusionType,
    SearchResult,
)
from qm_app.services.configuration_service import ConfigurationService
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_cache_key,
)
from qm_app.utils.logger import LoggerManager
from qm_app.utils.retry import create_retry_decorator

from .models import (
    RCASearchInput,
    RCASearchResult,
    RCASearchResultItem,
    RCASearchMetrics,
    RCASearchConfig,
)

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Public API
# =============================================================================


async def search_rca_context(
    query: str,
    alpha: float = 0.5,
    limit: int = 2,
    collection_name: Optional[str] = None,
    expected_issues: Optional[list[str]] = None,
) -> RCASearchResult:
    """
    Search for relevant RCA context using hybrid search.
    
    Main entry point for RAG-based RCA context retrieval. Uses Weaviate
    hybrid search with configurable alpha for keyword/vector balance.
    
    When Django DEBUG=True and expected_issues is provided, calculates
    evaluation metrics (Precision, Recall, MRR).
    
    Args:
        query: Search query text
        alpha: Hybrid alpha (0=keyword, 1=vector). Default: 0.5
        limit: Maximum results to return. Default: 2
        collection_name: Weaviate collection (defaults to config)
        expected_issues: Expected issue keys for evaluation (DEBUG mode)
    
    Returns:
        RCASearchResult with items and optional metrics
    
    Example:
        >>> result = await search_rca_context(
        ...     query="Dashboard widget memory leak",
        ...     alpha=0.5,
        ...     limit=2,
        ... )
        >>> for item in result.items:
        ...     print(item.content[:100])
    """
    # Load configuration
    config = _load_config()
    rag_search_subtype = config.get_rca_rag_search_config()
    
    # Determine collection name from subtype config or override
    effective_collection = collection_name or (
        rag_search_subtype.collection_name if rag_search_subtype else "RCAReports"
    )
    
    # Build search input
    search_input = RCASearchInput(
        query=query,
        alpha=alpha,
        limit=limit,
        collection_name=effective_collection,
    )
    
    # Try cache first (fetch-or-compute pattern)
    cached_result = _get_cached_result(search_input, config)
    if cached_result is not None:
        logger.debug(f"Cache hit for RCA search: {query[:50]}...")
        return cached_result
    
    # Execute search
    search_result = await _execute_hybrid_search(search_input)
    
    if not search_result.success:
        return RCASearchResult(
            success=False,
            query=query,
            alpha=alpha,
            limit=limit,
            error_message=search_result.error_message,
        )
    
    # Extract structured results
    items = _extract_search_items(search_result)
    
    # Calculate metrics if DEBUG=True and expected_issues provided
    metrics = None
    if settings.DEBUG and config.enable_evaluation_on_debug and expected_issues:
        retrieved_issues = _collect_retrieved_issues(items)
        metrics = _calculate_metrics(
            retrieved_issues=retrieved_issues,
            expected_issues=expected_issues,
            execution_time_ms=search_result.operation_time_ms or 0.0,
        )
    
    result = RCASearchResult(
        success=True,
        items=items,
        total_count=len(items),
        query=query,
        alpha=alpha,
        limit=limit,
        metrics=metrics,
    )
    
    # Cache result
    _cache_result(search_input, result, config)
    
    return result
```

### 5.2 Private Helper Functions

```python
# =============================================================================
# Configuration
# =============================================================================


def _load_config() -> RCASearchConfig:
    """Load RCA search configuration from ConfigurationService."""
    config_service = ConfigurationService()
    return RCASearchConfig.from_config(config_service)


# =============================================================================
# Cache Operations (Fetch-or-Compute Pattern)
# =============================================================================


def _generate_search_cache_key(search_input: RCASearchInput) -> str:
    """Generate cache key for search input."""
    return generate_cache_key(
        "rca_search",
        search_input.query,
        alpha=search_input.alpha,
        limit=search_input.limit,
        collection=search_input.collection_name,
    )


def _get_cached_result(
    search_input: RCASearchInput,
    config: RCASearchConfig,
) -> Optional[RCASearchResult]:
    """Get cached search result if available."""
    if config.cache_ttl_seconds <= 0:
        return None
    
    cache_key = _generate_search_cache_key(search_input)
    cached_data = safe_cache_get(cache_key)
    
    if cached_data is not None:
        return RCASearchResult.model_validate(cached_data)
    return None


def _cache_result(
    search_input: RCASearchInput,
    result: RCASearchResult,
    config: RCASearchConfig,
) -> None:
    """Cache search result for future use."""
    if config.cache_ttl_seconds <= 0 or not result.success:
        return
    
    cache_key = _generate_search_cache_key(search_input)
    safe_cache_set(
        cache_key,
        result.model_dump(),
        timeout=config.cache_ttl_seconds,
    )


# =============================================================================
# Search Execution
# =============================================================================


async def _execute_hybrid_search(search_input: RCASearchInput) -> SearchResult:
    """
    Execute hybrid search via WeaviateService.
    
    Retries automatically on transient network errors.
    """
    service = await get_weaviate_service()
    
    # Define retryable wrapper
    @create_retry_decorator(
        max_attempts=3,
        delay=1.0,
        backoff=2.0,
        exceptions=(ConnectionError, TimeoutError),
    )
    async def _search_with_retry():
        return await service.search_hybrid(input_data)

    input_data = HybridSearchInput(
        collection_name=search_input.collection_name,
        query=search_input.query,
        alpha=search_input.alpha,
        limit=search_input.limit,
        fusion_type=HybridFusionType.RELATIVE_SCORE,
        filters=None,
    )
    
    logger.info(
        f"Executing RCA hybrid search",
        extra={
            "query": search_input.query[:100],
            "alpha": search_input.alpha,
            "limit": search_input.limit,
            "collection": search_input.collection_name,
        }
    )
    
    return await _search_with_retry()



# =============================================================================
# Result Extraction
# =============================================================================


def _extract_search_items(search_result: SearchResult) -> list[RCASearchResultItem]:
    """
    Extract structured items from raw search result.
    
    Pure function that transforms Weaviate SearchResult into
    domain-specific RCASearchResultItem list.
    """
    items: list[RCASearchResultItem] = []
    
    for item in search_result.items:
        props = item.properties
        meta = item.metadata
        
        extracted = RCASearchResultItem(
            content=props.get("content", ""),
            score=meta.score,
            category=_normalize_list_field(props.get("category")),
            severity=props.get("severity"),
            related_issues=_normalize_list_field(props.get("related_issues")),
            source_id=props.get("source_id"),
        )
        items.append(extracted)
    
    return items


def _normalize_list_field(value) -> list[str]:
    """Normalize field that may be list or single value."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value if v]
    return [str(value)] if value else []


def _collect_retrieved_issues(items: list[RCASearchResultItem]) -> list[str]:
    """Collect all unique issue keys from search results in order."""
    seen: set[str] = set()
    issues: list[str] = []
    
    for item in items:
        for issue in item.related_issues:
            if issue and issue not in seen:
                issues.append(issue)
                seen.add(issue)
    
    return issues


# =============================================================================
# Evaluation Metrics (DEBUG Mode Only)
# =============================================================================


def _calculate_metrics(
    retrieved_issues: list[str],
    expected_issues: list[str],
    execution_time_ms: float,
) -> RCASearchMetrics:
    """
    Calculate search quality metrics.
    
    Only called when DEBUG=True and expected_issues is provided.
    
    Args:
        retrieved_issues: Issues found in search results (in order)
        expected_issues: Ground truth expected issues
        execution_time_ms: Search execution time
    
    Returns:
        RCASearchMetrics with Precision, Recall, MRR
    """
    precision = _calculate_precision(retrieved_issues, expected_issues)
    recall = _calculate_recall(retrieved_issues, expected_issues)
    mrr = _calculate_mrr(retrieved_issues, expected_issues)
    
    return RCASearchMetrics(
        precision=precision,
        recall=recall,
        mrr=mrr,
        execution_time_ms=execution_time_ms,
    )


def _calculate_precision(retrieved: list[str], expected: list[str]) -> float:
    """
    Calculate Precision: relevant retrieved / total retrieved.
    
    Args:
        retrieved: Retrieved issue keys
        expected: Expected (ground truth) issue keys
    
    Returns:
        Precision ratio (0.0 to 1.0)
    """
    if not retrieved:
        return 0.0
    
    expected_set = set(expected)
    relevant_count = sum(1 for r in retrieved if r in expected_set)
    
    return relevant_count / len(retrieved)


def _calculate_recall(retrieved: list[str], expected: list[str]) -> float:
    """
    Calculate Recall: relevant retrieved / total expected.
    
    Args:
        retrieved: Retrieved issue keys
        expected: Expected (ground truth) issue keys
    
    Returns:
        Recall ratio (0.0 to 1.0)
    """
    if not expected:
        return 0.0
    
    retrieved_set = set(retrieved)
    relevant_count = sum(1 for e in expected if e in retrieved_set)
    
    return relevant_count / len(expected)


def _calculate_mrr(retrieved: list[str], expected: list[str]) -> float:
    """
    Calculate Mean Reciprocal Rank.
    
    MRR = 1 / rank of first relevant item (1-indexed).
    
    Args:
        retrieved: Retrieved issue keys (in order)
        expected: Expected (ground truth) issue keys
    
    Returns:
        MRR value (0.0 to 1.0)
    """
    if not retrieved or not expected:
        return 0.0
    
    expected_set = set(expected)
    
    for i, issue in enumerate(retrieved):
        if issue in expected_set:
            return 1.0 / (i + 1)
    
    return 0.0
```

---

## 6. Logging Strategy

```python
# Logging is integrated into the main functions using LoggerManager

from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)

# Log levels used:
# - logger.debug: Cache hit/miss, detailed execution info
# - logger.info: Search execution, parameters
# - logger.warning: Degraded performance, fallback behavior
# - logger.error: Search failures, unexpected errors
```

---

## 7. Resilience Strategy

The search function relies on WeaviateService's built-in error handling:

```python
# WeaviateService.search_hybrid already handles:
# - WeaviateConnectionError
# - UnexpectedStatusCodeException
# - Generic exceptions

# Additional resilience via cache:
# - Cache provides fallback for repeated queries
# - safe_cache_get/set handle Redis failures gracefully
```

# Retry logic is implemented to handle transient Weaviate failures:

```python
from qm_app.utils.retry import create_retry_decorator

# The _execute_hybrid_search function uses an internal retry wrapper:
@create_retry_decorator(
    max_attempts=3,
    delay=1.0,
    backoff=2.0,
    exceptions=(ConnectionError, TimeoutError),
)
async def _search_with_retry():
    ...
```

---

## 8. Cache Strategy

Uses fetch-or-compute pattern:

```python
# 1. Generate consistent cache key from search parameters
cache_key = generate_cache_key(
    "rca_search",
    query,
    alpha=alpha,
    limit=limit,
    collection=collection_name,
)

# 2. Check cache first (fetch)
cached = safe_cache_get(cache_key)
if cached:
    return RCASearchResult.model_validate(cached)

# 3. Execute search (compute)
result = await _execute_hybrid_search(...)

# 4. Cache successful results
if result.success:
    safe_cache_set(cache_key, result.model_dump(), timeout=300)
```

---

## 9. Test Strategy

### 9.1 Test File Structure

```
qm_app/services/qa_service/qa_assistant_agent/tests/
├── test_rca_search.py          # Unit tests for rca_search.py
└── test_rca_search_integration.py  # Integration tests
```

### 9.2 Test Cases

| ID | Category | Test Case | Description |
|----|----------|-----------|-------------|
| T1 | Happy Path | `test_search_returns_results` | Basic search returns valid RCASearchResult |
| T2 | Happy Path | `test_search_with_custom_alpha` | Search respects custom alpha parameter |
| T3 | Happy Path | `test_search_with_custom_limit` | Search respects custom limit parameter |
| T4 | Happy Path | `test_search_extracts_metadata` | Results contain category, severity, issues |
| T5 | Happy Path | `test_cache_hit_returns_cached_result` | Repeated query returns cached result |
| T6 | Negative Path | `test_search_handles_weaviate_error` | Returns error result on Weaviate failure |
| T7 | Negative Path | `test_search_handles_empty_query` | Handles empty query gracefully |
| T8 | Negative Path | `test_search_handles_invalid_collection` | Handles missing collection |
| T9 | Negative Path | `test_cache_miss_executes_search` | Cache miss triggers actual search |
| T10 | Edge Case | `test_search_with_alpha_zero` | Pure keyword search (alpha=0) |
| T11 | Edge Case | `test_search_with_alpha_one` | Pure vector search (alpha=1) |
| T12 | Edge Case | `test_search_with_limit_one` | Single result search |
| T13 | Edge Case | `test_metrics_with_empty_results` | Metrics handle empty results |
| T14 | Edge Case | `test_metrics_with_no_matches` | Metrics when no expected issues match |
| T15 | Evaluation | `test_metrics_calculated_when_debug_true` | Metrics included in DEBUG mode |
| T16 | Evaluation | `test_metrics_not_calculated_when_debug_false` | Metrics excluded in production |
| T17 | Evaluation | `test_precision_calculation` | Precision formula correctness |
| T18 | Evaluation | `test_recall_calculation` | Recall formula correctness |
| T19 | Evaluation | `test_mrr_calculation` | MRR formula correctness |

### 9.3 Test Skeleton

```python
# File: qm_app/services/qa_service/qa_assistant_agent/tests/test_rca_search.py

"""Unit tests for RCA Search module."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from django.test import override_settings

from qm_app.services.qa_service.qa_assistant_agent.context.rca_search import (
    search_rca_context,
    _calculate_precision,
    _calculate_recall,
    _calculate_mrr,
    _extract_search_items,
    _normalize_list_field,
)
from qm_app.services.qa_service.qa_assistant_agent.context.models import (
    RCASearchResult,
    RCASearchResultItem,
)


# =============================================================================
# Happy Path Tests
# =============================================================================


@pytest.mark.asyncio
async def test_search_returns_results():
    """T1: Basic search returns valid RCASearchResult."""
    # TODO: Implement
    pass


@pytest.mark.asyncio
async def test_search_with_custom_alpha():
    """T2: Search respects custom alpha parameter."""
    # TODO: Implement
    pass


@pytest.mark.asyncio
async def test_search_with_custom_limit():
    """T3: Search respects custom limit parameter."""
    # TODO: Implement
    pass


@pytest.mark.asyncio
async def test_search_extracts_metadata():
    """T4: Results contain category, severity, issues."""
    # TODO: Implement
    pass


@pytest.mark.asyncio
async def test_cache_hit_returns_cached_result():
    """T5: Repeated query returns cached result."""
    # TODO: Implement
    pass


# =============================================================================
# Negative Path Tests
# =============================================================================


@pytest.mark.asyncio
async def test_search_handles_weaviate_error():
    """T6: Returns error result on Weaviate failure."""
    # TODO: Implement
    pass


@pytest.mark.asyncio
async def test_search_handles_empty_query():
    """T7: Handles empty query gracefully."""
    # TODO: Implement
    pass


@pytest.mark.asyncio
async def test_search_handles_invalid_collection():
    """T8: Handles missing collection."""
    # TODO: Implement
    pass


@pytest.mark.asyncio
async def test_cache_miss_executes_search():
    """T9: Cache miss triggers actual search."""
    # TODO: Implement
    pass


# =============================================================================
# Edge Case Tests
# =============================================================================


@pytest.mark.asyncio
async def test_search_with_alpha_zero():
    """T10: Pure keyword search (alpha=0)."""
    # TODO: Implement
    pass


@pytest.mark.asyncio
async def test_search_with_alpha_one():
    """T11: Pure vector search (alpha=1)."""
    # TODO: Implement
    pass


@pytest.mark.asyncio
async def test_search_with_limit_one():
    """T12: Single result search."""
    # TODO: Implement
    pass


def test_metrics_with_empty_results():
    """T13: Metrics handle empty results."""
    precision = _calculate_precision([], ["ISSUE-1"])
    recall = _calculate_recall([], ["ISSUE-1"])
    mrr = _calculate_mrr([], ["ISSUE-1"])
    
    assert precision == 0.0
    assert recall == 0.0
    assert mrr == 0.0


def test_metrics_with_no_matches():
    """T14: Metrics when no expected issues match."""
    precision = _calculate_precision(["ISSUE-1"], ["ISSUE-2"])
    recall = _calculate_recall(["ISSUE-1"], ["ISSUE-2"])
    mrr = _calculate_mrr(["ISSUE-1"], ["ISSUE-2"])
    
    assert precision == 0.0
    assert recall == 0.0
    assert mrr == 0.0


# =============================================================================
# Evaluation Tests
# =============================================================================


@pytest.mark.asyncio
@override_settings(DEBUG=True)
async def test_metrics_calculated_when_debug_true():
    """T15: Metrics included in DEBUG mode."""
    # TODO: Implement with expected_issues
    pass


@pytest.mark.asyncio
@override_settings(DEBUG=False)
async def test_metrics_not_calculated_when_debug_false():
    """T16: Metrics excluded in production."""
    # TODO: Implement
    pass


def test_precision_calculation():
    """T17: Precision formula correctness."""
    # 2 relevant out of 4 retrieved = 0.5
    precision = _calculate_precision(
        ["A", "B", "C", "D"],
        ["A", "C", "E"],
    )
    assert precision == 0.5


def test_recall_calculation():
    """T18: Recall formula correctness."""
    # 2 retrieved out of 3 expected = 0.667
    recall = _calculate_recall(
        ["A", "B", "C", "D"],
        ["A", "C", "E"],
    )
    assert abs(recall - 2/3) < 0.001


def test_mrr_calculation():
    """T19: MRR formula correctness."""
    # First relevant at position 1 = 1.0
    mrr1 = _calculate_mrr(["A", "B", "C"], ["A"])
    assert mrr1 == 1.0
    
    # First relevant at position 2 = 0.5
    mrr2 = _calculate_mrr(["A", "B", "C"], ["B"])
    assert mrr2 == 0.5
    
    # First relevant at position 3 = 0.333
    mrr3 = _calculate_mrr(["A", "B", "C"], ["C"])
    assert abs(mrr3 - 1/3) < 0.001


# =============================================================================
# Helper Function Tests
# =============================================================================


def test_normalize_list_field_with_list():
    """Normalize list input returns list."""
    result = _normalize_list_field(["a", "b", None, "c"])
    assert result == ["a", "b", "c"]


def test_normalize_list_field_with_string():
    """Normalize string input returns single-item list."""
    result = _normalize_list_field("single")
    assert result == ["single"]


def test_normalize_list_field_with_none():
    """Normalize None returns empty list."""
    result = _normalize_list_field(None)
    assert result == []
```

---

## 10. File Structure

```
qm_app/services/qa_service/qa_assistant_agent/
├── context/
│   ├── __init__.py
│   ├── rca_search.py          # Main implementation (NEW)
│   ├── indexer.py             # (existing placeholder)
│   ├── offloader.py           # (existing placeholder)
│   └── retriever.py           # (existing placeholder)
├── models/
│   └── config_models.py       # UPDATE: Add RCASearchConfig, RCARAGSearchSubtypeConfig,
│                              #         OutputSubtypeConfig, QAAssistantOutputConfigV2
├── workflows/
│   └── rca_categorization_workflow.py  # MIGRATION: Update to use QAAssistantOutputConfigV2
├── sub_agents/
│   └── rca_categorize_agent.py         # MIGRATION: Update weaviate_collection_name access
├── tests/
│   └── test_rca_search.py     # Unit tests (NEW)
├── debug_playground_rca_search.py  # Sandbox for interactive debugging (NEW)
└── docs/
    └── 5_RCA_SEARCH_TDD_PLAN.md  # This document

config/
└── qa_assistant_service.yaml   # UPDATE: Restructure rag_search and output sections
```

---

## 11. Implementation Checklist

| Step | Task | Status |
|------|------|--------|
| 1 | Update `config/qa_assistant_service.yaml` with new `rag_search` and `output` subtype structure | ⬜ |
| 2 | Add `RCARAGSearchSubtypeConfig`, `RCASearchConfig` to `models/config_models.py` | ⬜ |
| 3 | Add `OutputSubtypeConfig`, `QAAssistantOutputConfigV2` to `models/config_models.py` | ⬜ |
| 4 | Create Pydantic models in `context/rca_search.py` | ⬜ |
| 5 | Implement `search_rca_context()` main function | ⬜ |
| 6 | Implement helper functions (cache, extract, metrics) | ⬜ |
| 7 | Write unit tests in `tests/test_rca_search.py` | ⬜ |
| 8 | Run tests and verify all pass | ⬜ |
| 9 | Integration testing with real Weaviate | ⬜ |
| 10 | **Migration**: Update `rca_categorization_workflow.py` to use `QAAssistantOutputConfigV2` | ⬜ |
| 11 | **Migration**: Update `rca_categorize_agent.py` for new config access pattern | ⬜ |
| 12 | **Sandbox**: Create `debug_playground_rca_search.py` | ⬜ |
| 13 | **Migration**: Verify all existing tests pass after migration | ⬜ |

---

## 12. Usage Example

```python
# Basic usage
from qm_app.services.qa_service.qa_assistant_agent.context.rca_search import (
    search_rca_context,
)

# Simple search
result = await search_rca_context(
    query="Dashboard widget memory leak fix",
)

# Custom parameters
result = await search_rca_context(
    query="How to fix login timeout issues?",
    alpha=0.7,  # More semantic
    limit=5,     # More results
)

# With evaluation (DEBUG mode)
result = await search_rca_context(
    query="Data export performance",
    expected_issues=["PROJ-123", "PROJ-456"],  # Ground truth
)
if result.metrics:
    print(f"Precision: {result.metrics.precision:.2%}")
    print(f"Recall: {result.metrics.recall:.2%}")
    print(f"MRR: {result.metrics.mrr:.4f}")
```

---

## 13. Dependencies

| Dependency | Purpose |
|------------|---------|
| `pydantic` | Data models for API boundary |
| `django.conf.settings` | Access DEBUG flag |
| `qm_app.services.storage.weaviate` | Weaviate hybrid search |
| `qm_app.services.configuration_service` | YAML config loading |
| `qm_app.services.cache_service.cache_utils` | Redis caching |
| `qm_app.utils.logger` | Structured logging |

---

## 14. Migration Guide (Breaking Changes)

### 14.1 Overview

This design introduces a **breaking change** to the output configuration structure. The flat `output` configuration is replaced with a subtype-based structure to support multiple output types.

### 14.2 Configuration Changes

#### Old Structure (DEPRECATED):

```yaml
qa_assistant:
  output:
    output_directory: "outputs"
    filename_prefix: "qa_assistant_analysis"
    weaviate_collection_name: "RCAReports"
```

#### New Structure:

```yaml
qa_assistant:
  output:
    output_directory: "outputs"
    subtypes:
      - type: rca_analysis
        filename_prefix: "qa_assistant_analysis"
        weaviate_collection_name: "RCAReports"
      - type: rca_rag_search
        filename_prefix: "rca_rag_search"
```

### 14.3 Code Migration

#### Before (using `QAAssistantOutputConfig`):

```python
from qm_app.services.qa_service.qa_assistant_agent.models.config_models import (
    QAAssistantOutputConfig,
)

output_config = QAAssistantOutputConfig.from_config(config_service)

# Direct access to flat fields
prefix = output_config.filename_prefix
collection = output_config.weaviate_collection_name
```

#### After (using `QAAssistantOutputConfigV2`):

```python
from qm_app.services.qa_service.qa_assistant_agent.models.config_models import (
    QAAssistantOutputConfigV2,
)

output_config = QAAssistantOutputConfigV2.from_config(config_service)

# Access via subtype getter
rca_analysis = output_config.get_rca_analysis_config()
prefix = rca_analysis.filename_prefix if rca_analysis else "qa_assistant_analysis"
collection = rca_analysis.weaviate_collection_name if rca_analysis else "RCAReports"

# For RAG search output
rag_search = output_config.get_rca_rag_search_config()
rag_prefix = rag_search.filename_prefix if rag_search else "rca_rag_search"
```

### 14.4 Affected Files

The following files require updates to migrate to the new configuration structure:

| File | Change Required |
|------|-----------------|
| `workflows/rca_categorization_workflow.py` | Replace `QAAssistantOutputConfig` with `QAAssistantOutputConfigV2`, update field access |
| `sub_agents/rca_categorize_agent.py` | Update `weaviate_collection_name` access pattern |
| `config/qa_assistant_service.yaml` | Restructure `output` section to use `subtypes` |
| `models/config_models.py` | Add new dataclasses (keep old for backward compatibility) |

### 14.5 Backward Compatibility Strategy

1. **Keep `QAAssistantOutputConfig`** in `config_models.py` during transition
2. **Add `QAAssistantOutputConfigV2`** as the new implementation
3. **Default subtypes in `from_config()`** ensure fallback behavior if config not updated
4. **Gradual migration**: Update consumers one at a time with tests

### 14.6 Example: Updating `rca_categorization_workflow.py`

```python
# Before:
output_config = QAAssistantOutputConfig.from_config(config_service)
agent = create_rca_categorize_agent(
    weaviate_collection_name=output_config.weaviate_collection_name,
    model_name=llm_config.categorization_model,
)

# After:
output_config = QAAssistantOutputConfigV2.from_config(config_service)
rca_analysis = output_config.get_rca_analysis_config()
agent = create_rca_categorize_agent(
    weaviate_collection_name=(
        rca_analysis.weaviate_collection_name if rca_analysis else "RCAReports"
    ),
    model_name=llm_config.categorization_model,
)
```

### 14.7 Test Updates Required

| Test File | Changes |
|-----------|---------|
| `test_rca_search.py` | Add tests for subtype config loading |
| `test_config_models.py` | Add tests for `QAAssistantOutputConfigV2`, `RCASearchConfig` subtypes |
| Existing workflow tests | Mock new config structure |

### 14.8 Recommended Migration Order

1. ⬜ Update `config/qa_assistant_service.yaml` with new structure
2. ⬜ Add new dataclasses to `models/config_models.py`
3. ⬜ Write unit tests for new config loading
4. ⬜ Update `rca_categorization_workflow.py`
5. ⬜ Update `rca_categorize_agent.py`
6. ⬜ Run full test suite to verify all tests pass
7. ⬜ Remove deprecated `QAAssistantOutputConfig` after all consumers migrated
