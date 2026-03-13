"""Unit tests for Weaviate search operations."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime

from qm_app.services.storage.weaviate.weaviate_service import WeaviateService
from qm_app.services.storage.weaviate.models import (
    FilterCondition,
    FilterGroup,
    FilterOperator,
    LogicalOperator,
    FetchObjectsInput,
    NearTextSearchInput,
    BM25SearchInput,
    HybridSearchInput,
    SearchType,
    HybridFusionType,
)


@pytest.mark.asyncio
async def test_fetch_objects_basic():
    """Test basic fetch_objects without filters."""
    service = WeaviateService()
    service._client = AsyncMock()
    service.connect = AsyncMock(return_value=service._client)

    # Mock collection and response
    mock_collection = MagicMock()
    mock_obj = MagicMock()
    mock_obj.uuid = "test-uuid-1"
    mock_obj.properties = {"title": "Test Document", "content": "Test content"}
    mock_obj.metadata = MagicMock(
        creation_time=datetime.now(),
        update_time=None,
        distance=None,
        score=None,
    )

    mock_response = MagicMock()
    mock_response.objects = [mock_obj]
    mock_collection.query.fetch_objects = AsyncMock(return_value=mock_response)
    service._client.collections.get.return_value = mock_collection

    # Execute
    input_data = FetchObjectsInput(collection_name="TestCollection", limit=10)
    result = await service.fetch_objects(input_data)

    # Assert
    assert result.success is True
    assert result.search_type == SearchType.FETCH
    assert len(result.items) == 1
    assert result.items[0].properties["title"] == "Test Document"
    assert result.items[0].metadata.uuid == "test-uuid-1"


@pytest.mark.asyncio
async def test_fetch_objects_with_filters():
    """Test fetch_objects with filter conditions."""
    service = WeaviateService()
    service._client = AsyncMock()
    service.connect = AsyncMock(return_value=service._client)

    mock_collection = MagicMock()
    mock_response = MagicMock()
    mock_response.objects = []
    mock_collection.query.fetch_objects = AsyncMock(return_value=mock_response)
    service._client.collections.get.return_value = mock_collection

    # Create filter
    filter_group = FilterGroup(
        conditions=[
            FilterCondition("status", FilterOperator.EQUAL, "active"),
            FilterCondition("priority", FilterOperator.GREATER_THAN, 5),
        ],
        logical_operator=LogicalOperator.AND,
    )

    input_data = FetchObjectsInput(
        collection_name="TestCollection",
        limit=20,
        filters=filter_group,
    )

    result = await service.fetch_objects(input_data)

    assert result.success is True
    assert mock_collection.query.fetch_objects.called


@pytest.mark.asyncio
async def test_fetch_objects_with_cursor_pagination():
    """Test fetch_objects with cursor-based pagination."""
    service = WeaviateService()
    service._client = AsyncMock()
    service.connect = AsyncMock(return_value=service._client)

    mock_collection = MagicMock()
    mock_obj = MagicMock()
    mock_obj.uuid = "cursor-uuid"
    mock_obj.properties = {"title": "Page 2"}
    mock_obj.metadata = MagicMock(
        creation_time=None,
        update_time=None,
    )

    mock_response = MagicMock()
    mock_response.objects = [mock_obj]
    mock_collection.query.fetch_objects = AsyncMock(return_value=mock_response)
    service._client.collections.get.return_value = mock_collection

    input_data = FetchObjectsInput(
        collection_name="TestCollection",
        limit=10,
        cursor="previous-uuid",
    )

    result = await service.fetch_objects(input_data)

    assert result.success is True
    assert result.cursor == "cursor-uuid"
    # Verify cursor was used (not offset)
    call_args = mock_collection.query.fetch_objects.call_args
    assert "after" in call_args.kwargs
    assert call_args.kwargs["after"] == "previous-uuid"


@pytest.mark.asyncio
async def test_search_near_text_basic():
    """Test semantic search with near_text."""
    service = WeaviateService()
    service._client = AsyncMock()
    service.connect = AsyncMock(return_value=service._client)

    mock_collection = MagicMock()
    mock_obj = MagicMock()
    mock_obj.uuid = "search-uuid-1"
    mock_obj.properties = {"title": "Relevant Document", "content": "Similar content"}
    mock_obj.metadata = MagicMock(
        creation_time=None,
        update_time=None,
        distance=0.15,
    )

    mock_response = MagicMock()
    mock_response.objects = [mock_obj]
    mock_collection.query.near_text = AsyncMock(return_value=mock_response)
    service._client.collections.get.return_value = mock_collection

    input_data = NearTextSearchInput(
        collection_name="TestCollection",
        query="semantic search test",
        limit=5,
        distance=0.7,
    )

    result = await service.search_near_text(input_data)

    assert result.success is True
    assert result.search_type == SearchType.NEAR_TEXT
    assert len(result.items) == 1
    assert result.items[0].metadata.distance == 0.15


@pytest.mark.asyncio
async def test_search_bm25_with_properties():
    """Test BM25 keyword search with specific properties."""
    service = WeaviateService()
    service._client = AsyncMock()

    service.connect = AsyncMock(return_value=service._client)
    mock_collection = MagicMock()
    mock_obj = MagicMock()
    mock_obj.uuid = "bm25-uuid-1"
    mock_obj.properties = {"title": "Keyword Match", "content": "Contains keyword"}
    mock_obj.metadata = MagicMock(
        creation_time=None,
        update_time=None,
        score=2.5,
    )

    mock_response = MagicMock()
    mock_response.objects = [mock_obj]
    mock_collection.query.bm25 = AsyncMock(return_value=mock_response)
    service._client.collections.get.return_value = mock_collection

    input_data = BM25SearchInput(
        collection_name="TestCollection",
        query="keyword test",
        limit=10,
        properties=["title", "content"],
    )

    result = await service.search_bm25(input_data)

    assert result.success is True
    assert result.search_type == SearchType.BM25
    assert result.items[0].metadata.score == 2.5
    # Verify properties were passed
    call_args = mock_collection.query.bm25.call_args
    assert call_args.kwargs["query_properties"] == ["title", "content"]


@pytest.mark.asyncio
async def test_search_hybrid_with_alpha():
    """Test hybrid search with custom alpha value."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    service.connect = AsyncMock(return_value=service._client)
    mock_obj = MagicMock()
    mock_obj.uuid = "hybrid-uuid-1"
    mock_obj.properties = {"title": "Hybrid Result"}
    mock_obj.metadata = MagicMock(
        creation_time=None,
        update_time=None,
        score=0.85,
        explain_score="Fusion score details",
    )

    mock_response = MagicMock()
    mock_response.objects = [mock_obj]
    mock_collection.query.hybrid = AsyncMock(return_value=mock_response)
    service._client.collections.get.return_value = mock_collection

    input_data = HybridSearchInput(
        collection_name="TestCollection",
        query="hybrid search",
        alpha=0.7,  # Favor vector search
        limit=10,
        fusion_type=HybridFusionType.RELATIVE_SCORE,
    )

    result = await service.search_hybrid(input_data)

    assert result.success is True
    assert result.search_type == SearchType.HYBRID
    assert result.items[0].metadata.score == 0.85
    assert result.items[0].metadata.explain_score == "Fusion score details"
    # Verify alpha was passed
    call_args = mock_collection.query.hybrid.call_args
    assert call_args.kwargs["alpha"] == 0.7


@pytest.mark.asyncio
async def test_complex_nested_filters():
    """Test complex nested filter logic: (A=1 OR B=2) AND C=3."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    service.connect = AsyncMock(return_value=service._client)
    mock_response = MagicMock()
    mock_response.objects = []
    mock_collection.query.fetch_objects = AsyncMock(return_value=mock_response)
    service._client.collections.get.return_value = mock_collection

    # Build nested filter
    group_or = FilterGroup(
        conditions=[
            FilterCondition("field_a", FilterOperator.EQUAL, 1),
            FilterCondition("field_b", FilterOperator.EQUAL, 2),
        ],
        logical_operator=LogicalOperator.OR,
    )

    complex_filter = FilterGroup(
        conditions=[
            group_or,
            FilterCondition("field_c", FilterOperator.EQUAL, 3),
        ],
        logical_operator=LogicalOperator.AND,
    )

    input_data = FetchObjectsInput(
        collection_name="TestCollection",
        filters=complex_filter,
    )

    result = await service.fetch_objects(input_data)

    assert result.success is True
    assert mock_collection.query.fetch_objects.called


@pytest.mark.asyncio
async def test_contains_any_filter():
    """Test CONTAINS_ANY filter operator for array fields."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    mock_response = MagicMock()
    mock_response.objects = []
    mock_collection.query.fetch_objects = AsyncMock(return_value=mock_response)
    service.connect = AsyncMock(return_value=service._client)
    service._client.collections.get.return_value = mock_collection

    filter_group = FilterGroup(
        conditions=[
            FilterCondition("tags", FilterOperator.CONTAINS_ANY, ["bug", "critical", "regression"]),
        ],
    )

    input_data = FetchObjectsInput(
        collection_name="TestCollection",
        filters=filter_group,
    )

    result = await service.fetch_objects(input_data)

    assert result.success is True


@pytest.mark.asyncio
async def test_fetch_objects_error_handling():
    """Test error handling in fetch_objects."""
    service = WeaviateService()
    service._client = AsyncMock()
    service.connect = AsyncMock(return_value=service._client)

    # Simulate connection error
    mock_collection = MagicMock()
    mock_collection.query.fetch_objects = AsyncMock(side_effect=Exception("Connection failed"))
    service._client.collections.get.return_value = mock_collection

    input_data = FetchObjectsInput(collection_name="TestCollection")

    result = await service.fetch_objects(input_data)

    assert result.success is False
    assert "Connection failed" in result.error_message
    assert result.search_type == SearchType.FETCH
