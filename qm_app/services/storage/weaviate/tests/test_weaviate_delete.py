"""Unit tests for Weaviate delete operations."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from qm_app.services.storage.weaviate.weaviate_service import WeaviateService
from qm_app.services.storage.weaviate.models import (
    FilterCondition,
    FilterGroup,
    FilterOperator,
    LogicalOperator,
    DeleteByIdInput,
    DeleteManyInput,
)


@pytest.mark.asyncio
async def test_delete_by_id_success():
    """Test successful delete_by_id operation."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    mock_collection.data.exists = AsyncMock(return_value=True)
    mock_collection.data.delete_by_id = AsyncMock()
    service._client.collections.get.return_value = mock_collection

    input_data = DeleteByIdInput(
        collection_name="TestCollection",
        uuid_to_delete="test-uuid-123",
    )

    result = await service.delete_by_id(input_data)

    assert result.deleted is True
    assert result.uuid == "test-uuid-123"
    assert result.error_message is None
    assert result.operation_time_ms is not None
    mock_collection.data.delete_by_id.assert_called_once_with("test-uuid-123")


@pytest.mark.asyncio
async def test_delete_by_id_not_found():
    """Test delete_by_id when object doesn't exist."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    mock_collection.data.exists = AsyncMock(return_value=False)
    service._client.collections.get.return_value = mock_collection

    input_data = DeleteByIdInput(
        collection_name="TestCollection",
        uuid_to_delete="nonexistent-uuid",
    )

    result = await service.delete_by_id(input_data)

    assert result.deleted is False
    assert result.uuid == "nonexistent-uuid"
    assert "not found" in result.error_message.lower()


@pytest.mark.asyncio
async def test_delete_by_id_error():
    """Test delete_by_id error handling."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    mock_collection.data.exists = AsyncMock(return_value=True)
    mock_collection.data.delete_by_id = AsyncMock(side_effect=Exception("Delete failed"))
    service._client.collections.get.return_value = mock_collection

    input_data = DeleteByIdInput(
        collection_name="TestCollection",
        uuid_to_delete="error-uuid",
    )

    result = await service.delete_by_id(input_data)

    assert result.deleted is False
    assert "Delete failed" in result.error_message


@pytest.mark.asyncio
async def test_delete_many_dry_run():
    """Test delete_many with dry_run mode."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    mock_result = MagicMock(matches=15)
    mock_collection.data.delete_many = AsyncMock(return_value=mock_result)
    service._client.collections.get.return_value = mock_collection

    filter_group = FilterGroup(
        conditions=[
            FilterCondition("status", FilterOperator.EQUAL, "archived"),
        ],
    )

    input_data = DeleteManyInput(
        collection_name="TestCollection",
        filters=filter_group,
        dry_run=True,
    )

    result = await service.delete_many(input_data)

    assert result.success is True
    assert result.dry_run is True
    assert result.matches == 15
    assert result.deleted_count == 0


@pytest.mark.asyncio
async def test_delete_many_actual_deletion():
    """Test delete_many with actual deletion."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    mock_result = MagicMock(successful=10, failed=2)
    mock_collection.data.delete_many = AsyncMock(return_value=mock_result)
    service._client.collections.get.return_value = mock_collection

    filter_group = FilterGroup(
        conditions=[
            FilterCondition("created_at", FilterOperator.LESS_THAN, "2023-01-01"),
        ],
    )

    input_data = DeleteManyInput(
        collection_name="TestCollection",
        filters=filter_group,
        dry_run=False,
    )

    result = await service.delete_many(input_data)

    assert result.success is True
    assert result.dry_run is False
    assert result.deleted_count == 10
    assert result.failed_count == 2


@pytest.mark.asyncio
async def test_delete_many_complex_filter():
    """Test delete_many with complex filter conditions."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    mock_result = MagicMock(successful=5, failed=0)
    mock_collection.data.delete_many = AsyncMock(return_value=mock_result)
    service._client.collections.get.return_value = mock_collection

    # Complex filter: (status=archived OR priority=low) AND created_at < date
    archived_or_low = FilterGroup(
        conditions=[
            FilterCondition("status", FilterOperator.EQUAL, "archived"),
            FilterCondition("priority", FilterOperator.EQUAL, "low"),
        ],
        logical_operator=LogicalOperator.OR,
    )

    complex_filter = FilterGroup(
        conditions=[
            archived_or_low,
            FilterCondition("created_at", FilterOperator.LESS_THAN, "2023-06-01"),
        ],
        logical_operator=LogicalOperator.AND,
    )

    input_data = DeleteManyInput(
        collection_name="TestCollection",
        filters=complex_filter,
        dry_run=False,
    )

    result = await service.delete_many(input_data)

    assert result.success is True
    assert result.deleted_count == 5


@pytest.mark.asyncio
async def test_delete_many_no_matches_dry_run():
    """Test delete_many dry_run with no matching objects."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    mock_result = MagicMock(matches=0)
    mock_collection.data.delete_many = AsyncMock(return_value=mock_result)
    service._client.collections.get.return_value = mock_collection

    filter_group = FilterGroup(
        conditions=[
            FilterCondition("nonexistent_field", FilterOperator.EQUAL, "value"),
        ],
    )

    input_data = DeleteManyInput(
        collection_name="TestCollection",
        filters=filter_group,
        dry_run=True,
    )

    result = await service.delete_many(input_data)

    assert result.success is True
    assert result.matches == 0


@pytest.mark.asyncio
async def test_delete_many_error_handling():
    """Test delete_many error handling."""
    service = WeaviateService()
    service._client = AsyncMock()

    mock_collection = MagicMock()
    mock_collection.data.delete_many = AsyncMock(side_effect=Exception("Deletion error"))
    service._client.collections.get.return_value = mock_collection

    filter_group = FilterGroup(
        conditions=[
            FilterCondition("status", FilterOperator.EQUAL, "test"),
        ],
    )

    input_data = DeleteManyInput(
        collection_name="TestCollection",
        filters=filter_group,
    )

    result = await service.delete_many(input_data)

    assert result.success is False
    assert "Deletion error" in result.error_message
