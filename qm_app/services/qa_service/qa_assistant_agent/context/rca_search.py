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

import time
from typing import Optional
from pydantic import BaseModel, Field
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
from qm_app.services.qa_service.qa_assistant_agent.models.config_models import (
    RCASearchConfig,
)

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Pydantic Models (API/Search Boundary)
# =============================================================================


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
    start_time = time.time()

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
    try:
        search_result = await _execute_hybrid_search(search_input)
    except Exception as e:
        logger.error(
            f"RCA search failed: {str(e)}",
            extra={"query": query, "error": str(e)},
            exc_info=True
        )
        return RCASearchResult(
            success=False,
            query=query,
            alpha=alpha,
            limit=limit,
            error_message=str(e),
        )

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

    # Calculate execution time
    execution_time_ms = (time.time() - start_time) * 1000

    # Calculate metrics if DEBUG=True and expected_issues provided
    metrics = None
    if settings.DEBUG and config.enable_evaluation_on_debug and expected_issues:
        retrieved_issues = _collect_retrieved_issues(items)
        metrics = _calculate_metrics(
            retrieved_issues=retrieved_issues,
            expected_issues=expected_issues,
            execution_time_ms=execution_time_ms,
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

    # Define retryable wrapper
    @create_retry_decorator(
        max_attempts=3,
        min_wait=1.0,
        max_wait=5.0,
        jitter=1.0,
    )
    async def _search_with_retry():
        return await service.search_hybrid(input_data)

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
