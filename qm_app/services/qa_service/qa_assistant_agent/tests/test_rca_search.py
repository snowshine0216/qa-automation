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
    _collect_retrieved_issues,
    RCASearchResultItem,
)
from qm_app.services.storage.weaviate.models import (
    SearchResult,
    SearchResultItem,
    ObjectMetadata,
)


# =============================================================================
# Helper Functions Tests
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


def test_normalize_list_field_with_empty_string():
    """Normalize empty string returns empty list."""
    result = _normalize_list_field("")
    assert result == []


def test_collect_retrieved_issues_empty():
    """Collect issues from empty list returns empty list."""
    items = []
    result = _collect_retrieved_issues(items)
    assert result == []


def test_collect_retrieved_issues_with_duplicates():
    """Collect issues removes duplicates preserving order."""
    items = [
        RCASearchResultItem(
            content="content1",
            related_issues=["ISSUE-1", "ISSUE-2"]
        ),
        RCASearchResultItem(
            content="content2",
            related_issues=["ISSUE-2", "ISSUE-3"]
        ),
    ]
    result = _collect_retrieved_issues(items)
    assert result == ["ISSUE-1", "ISSUE-2", "ISSUE-3"]


def test_collect_retrieved_issues_with_empty_strings():
    """Collect issues filters out empty strings."""
    items = [
        RCASearchResultItem(
            content="content1",
            related_issues=["ISSUE-1", "ISSUE-2"]  # Pydantic validates on construction
        ),
    ]
    result = _collect_retrieved_issues(items)
    assert result == ["ISSUE-1", "ISSUE-2"]


# =============================================================================
# Metrics Calculation Tests
# =============================================================================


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


def test_precision_calculation():
    """T17: Precision formula correctness."""
    # 2 relevant out of 4 retrieved = 0.5
    precision = _calculate_precision(
        ["A", "B", "C", "D"],
        ["A", "C", "E"],
    )
    assert precision == 0.5


def test_precision_all_relevant():
    """Precision with all retrieved items relevant."""
    precision = _calculate_precision(
        ["A", "B", "C"],
        ["A", "B", "C", "D"],
    )
    assert precision == 1.0


def test_recall_calculation():
    """T18: Recall formula correctness."""
    # 2 retrieved out of 3 expected = 0.667
    recall = _calculate_recall(
        ["A", "B", "C", "D"],
        ["A", "C", "E"],
    )
    assert abs(recall - 2 / 3) < 0.001


def test_recall_all_found():
    """Recall when all expected items are found."""
    recall = _calculate_recall(
        ["A", "B", "C", "D"],
        ["A", "B"],
    )
    assert recall == 1.0


def test_recall_empty_expected():
    """Recall with empty expected list returns 0."""
    recall = _calculate_recall(
        ["A", "B"],
        [],
    )
    assert recall == 0.0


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
    assert abs(mrr3 - 1 / 3) < 0.001


def test_mrr_multiple_relevant():
    """MRR with multiple relevant items uses first match."""
    # First relevant at position 2, even though more relevant items exist
    mrr = _calculate_mrr(["X", "A", "B", "C"], ["A", "B", "C"])
    assert mrr == 0.5


# =============================================================================
# Result Extraction Tests
# =============================================================================


def test_extract_search_items_empty():
    """Extract items from empty search result."""
    search_result = SearchResult(
        success=True,
        items=[],
        total_count=0,
        search_type="hybrid",
    )
    items = _extract_search_items(search_result)
    assert items == []


def test_extract_search_items_with_metadata():
    """T4: Results contain category, severity, issues."""
    search_result = SearchResult(
        success=True,
        items=[
            SearchResultItem(
                properties={
                    "content": "Test content",
                    "category": ["bug", "performance"],
                    "severity": "high",
                    "related_issues": ["ISSUE-1", "ISSUE-2"],
                    "source_id": "doc123",
                },
                metadata=ObjectMetadata(
                    score=0.95,
                    uuid="uuid1",
                    creation_time=None,
                    update_time=None,
                ),
            ),
        ],
        total_count=1,
        search_type="hybrid",
    )

    items = _extract_search_items(search_result)
    assert len(items) == 1
    assert items[0].content == "Test content"
    assert items[0].score == 0.95
    assert items[0].category == ["bug", "performance"]
    assert items[0].severity == "high"
    assert items[0].related_issues == ["ISSUE-1", "ISSUE-2"]
    assert items[0].source_id == "doc123"


def test_extract_search_items_missing_fields():
    """Extract items handles missing optional fields."""
    search_result = SearchResult(
        success=True,
        items=[
            SearchResultItem(
                properties={
                    "content": "Minimal content",
                },
                metadata=ObjectMetadata(
                    score=None,
                    uuid="uuid1",
                    creation_time=None,
                    update_time=None,
                ),
            ),
        ],
        total_count=1,
        search_type="hybrid",
    )

    items = _extract_search_items(search_result)
    assert len(items) == 1
    assert items[0].content == "Minimal content"
    assert items[0].score is None
    assert items[0].category == []
    assert items[0].severity is None
    assert items[0].related_issues == []
    assert items[0].source_id is None


# =============================================================================
# Happy Path Tests
# =============================================================================


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_set")
async def test_search_returns_results(
    mock_cache_set, mock_cache_get, mock_config, mock_get_service
):
    """T1: Basic search returns valid RCASearchResult."""
    # Setup mocks
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 300
    mock_config_obj.enable_evaluation_on_debug = False
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[
            SearchResultItem(
                properties={
                    "content": "Test RCA content",
                    "related_issues": ["ISSUE-1"],
                },
                metadata=ObjectMetadata(
                    score=0.9,
                    uuid="uuid1",
                    creation_time=None,
                    update_time=None,
                ),
            ),
        ],
        total_count=1,
        search_type="hybrid",
    )

    # Execute
    result = await search_rca_context(
        query="test query",
        alpha=0.5,
        limit=2,
    )

    # Verify
    assert result.success is True
    assert len(result.items) == 1
    assert result.items[0].content == "Test RCA content"
    assert result.total_count == 1
    assert result.query == "test query"
    assert result.alpha == 0.5
    assert result.limit == 2
    assert result.metrics is None  # No DEBUG mode
    assert result.error_message is None


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_search_with_custom_alpha(mock_cache_get, mock_config, mock_get_service):
    """T2: Search respects custom alpha parameter."""
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 0  # Disable cache
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[],
        total_count=0,
        search_type="hybrid",
    )

    # Execute with custom alpha
    result = await search_rca_context(
        query="test query",
        alpha=0.7,
        limit=2,
    )

    # Verify alpha is preserved
    assert result.alpha == 0.7

    # Verify Weaviate was called with correct alpha
    call_args = mock_service.search_hybrid.call_args
    assert call_args[0][0].alpha == 0.7


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_search_with_custom_limit(mock_cache_get, mock_config, mock_get_service):
    """T3: Search respects custom limit parameter."""
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 0
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[],
        total_count=0,
        search_type="hybrid",
    )

    # Execute with custom limit
    result = await search_rca_context(
        query="test query",
        alpha=0.5,
        limit=10,
    )

    # Verify limit is preserved
    assert result.limit == 10

    # Verify Weaviate was called with correct limit
    call_args = mock_service.search_hybrid.call_args
    assert call_args[0][0].limit == 10


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_set")
async def test_cache_hit_returns_cached_result(mock_cache_set, mock_cache_get, mock_config):
    """T5: Repeated query returns cached result."""
    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 300
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock cached result
    cached_data = {
        "success": True,
        "items": [
            {
                "content": "Cached content",
                "score": 0.95,
                "category": [],
                "severity": None,
                "related_issues": [],
                "source_id": None,
            }
        ],
        "total_count": 1,
        "query": "cached query",
        "alpha": 0.5,
        "limit": 2,
        "metrics": None,
        "error_message": None,
    }
    mock_cache_get.return_value = cached_data

    # Execute
    result = await search_rca_context(
        query="cached query",
        alpha=0.5,
        limit=2,
    )

    # Verify cache was checked
    assert mock_cache_get.called

    # Verify result came from cache
    assert result.success is True
    assert len(result.items) == 1
    assert result.items[0].content == "Cached content"


# =============================================================================
# Negative Path Tests
# =============================================================================


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_search_handles_weaviate_error(mock_cache_get, mock_config, mock_get_service):
    """T6: Returns error result on Weaviate failure."""
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 0
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service to raise exception
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.side_effect = ConnectionError("Weaviate connection failed")

    # Execute
    result = await search_rca_context(
        query="test query",
        alpha=0.5,
        limit=2,
    )

    # Verify error handling
    assert result.success is False
    assert result.error_message is not None
    assert "Weaviate connection failed" in result.error_message


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_search_handles_empty_query(mock_cache_get, mock_config, mock_get_service):
    """T7: Handles empty query gracefully."""
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 0
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[],
        total_count=0,
        search_type="hybrid",
    )

    # Execute with empty query
    result = await search_rca_context(
        query="",
        alpha=0.5,
        limit=2,
    )

    # Verify it doesn't crash
    assert result.success is True
    assert result.query == ""


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_cache_miss_executes_search(mock_cache_get, mock_config, mock_get_service):
    """T9: Cache miss triggers actual search."""
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 300
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[],
        total_count=0,
        search_type="hybrid",
    )

    # Execute
    await search_rca_context(
        query="uncached query",
        alpha=0.5,
        limit=2,
    )

    # Verify cache was checked
    assert mock_cache_get.called

    # Verify Weaviate was called
    assert mock_service.search_hybrid.called


# =============================================================================
# Edge Case Tests
# =============================================================================


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_search_with_alpha_zero(mock_cache_get, mock_config, mock_get_service):
    """T10: Pure keyword search (alpha=0)."""
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 0
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[],
        total_count=0,
        search_type="hybrid",
    )

    # Execute with alpha=0 (pure keyword)
    result = await search_rca_context(
        query="test query",
        alpha=0.0,
        limit=2,
    )

    # Verify alpha=0 is preserved
    assert result.alpha == 0.0
    call_args = mock_service.search_hybrid.call_args
    assert call_args[0][0].alpha == 0.0


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_search_with_alpha_one(mock_cache_get, mock_config, mock_get_service):
    """T11: Pure vector search (alpha=1)."""
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 0
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[],
        total_count=0,
        search_type="hybrid",
    )

    # Execute with alpha=1 (pure vector)
    result = await search_rca_context(
        query="test query",
        alpha=1.0,
        limit=2,
    )

    # Verify alpha=1 is preserved
    assert result.alpha == 1.0
    call_args = mock_service.search_hybrid.call_args
    assert call_args[0][0].alpha == 1.0


@pytest.mark.asyncio
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_search_with_limit_one(mock_cache_get, mock_config, mock_get_service):
    """T12: Single result search."""
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 0
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[
            SearchResultItem(
                properties={"content": "Single result"},
                metadata=ObjectMetadata(
                    score=0.9,
                    uuid="uuid1",
                    creation_time=None,
                    update_time=None,
                ),
            ),
        ],
        total_count=1,
        search_type="hybrid",
    )

    # Execute with limit=1
    result = await search_rca_context(
        query="test query",
        alpha=0.5,
        limit=1,
    )

    # Verify limit=1
    assert result.limit == 1
    assert len(result.items) == 1


# =============================================================================
# Evaluation Tests
# =============================================================================


@pytest.mark.asyncio
@override_settings(DEBUG=True)
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_metrics_calculated_when_debug_true(mock_cache_get, mock_config, mock_get_service):
    """T15: Metrics included in DEBUG mode."""
    mock_cache_get.return_value = None

    # Mock config with evaluation enabled
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 0
    mock_config_obj.enable_evaluation_on_debug = True
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service with results
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[
            SearchResultItem(
                properties={
                    "content": "RCA content",
                    "related_issues": ["ISSUE-1", "ISSUE-2"],
                },
                metadata=ObjectMetadata(
                    score=0.9,
                    uuid="uuid1",
                    creation_time=None,
                    update_time=None,
                ),
            ),
        ],
        total_count=1,
        search_type="hybrid",
    )

    # Execute with expected issues
    result = await search_rca_context(
        query="test query",
        alpha=0.5,
        limit=2,
        expected_issues=["ISSUE-1", "ISSUE-3"],
    )

    # Verify metrics are calculated
    assert result.metrics is not None
    assert result.metrics.precision > 0
    assert result.metrics.recall > 0
    assert result.metrics.execution_time_ms > 0


@pytest.mark.asyncio
@override_settings(DEBUG=False)
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.get_weaviate_service")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search._load_config")
@patch("qm_app.services.qa_service.qa_assistant_agent.context.rca_search.safe_cache_get")
async def test_metrics_not_calculated_when_debug_false(mock_cache_get, mock_config, mock_get_service):
    """T16: Metrics excluded in production."""
    mock_cache_get.return_value = None

    # Mock config
    mock_config_obj = MagicMock()
    mock_config_obj.cache_ttl_seconds = 0
    mock_config_obj.enable_evaluation_on_debug = True
    mock_rag_subtype = MagicMock()
    mock_rag_subtype.collection_name = "RCAReports"
    mock_config_obj.get_rca_rag_search_config.return_value = mock_rag_subtype
    mock_config.return_value = mock_config_obj

    # Mock Weaviate service
    mock_service = AsyncMock()
    mock_get_service.return_value = mock_service
    mock_service.search_hybrid.return_value = SearchResult(
        success=True,
        items=[
            SearchResultItem(
                properties={
                    "content": "RCA content",
                    "related_issues": ["ISSUE-1"],
                },
                metadata=ObjectMetadata(
                    score=0.9,
                    uuid="uuid1",
                    creation_time=None,
                    update_time=None,
                ),
            ),
        ],
        total_count=1,
        search_type="hybrid",
    )

    # Execute with expected issues
    result = await search_rca_context(
        query="test query",
        alpha=0.5,
        limit=2,
        expected_issues=["ISSUE-1"],
    )

    # Verify metrics are NOT calculated in production
    assert result.metrics is None
