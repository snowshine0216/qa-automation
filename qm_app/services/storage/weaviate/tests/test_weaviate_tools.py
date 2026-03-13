"""Test Weaviate tools integration."""

import pytest
from unittest.mock import AsyncMock, patch

from qm_app.services.storage.weaviate.tools import (
    create_collection,
    insert_document,
    batch_insert_documents,
)
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    CreateCollectionInput,
    PropertyDefinition,
    PropertyDataType,
    InsertDocumentInput,
    BatchInsertInput,
    BatchDocumentInput,
    SourceType,
)


class TestCreateCollectionTool:
    """Test create_collection tool."""

    @pytest.mark.asyncio
    async def test_create_collection_tool_valid(self):
        """Happy: Creates collection successfully."""
        input_data = CreateCollectionInput(
            collection_name="RCAReports",
            properties=[
                PropertyDefinition(name="title", data_type=PropertyDataType.TEXT),
                PropertyDefinition(name="content", data_type=PropertyDataType.TEXT),
            ],
        )

        with patch(
            "qm_app.services.storage.weaviate.tools.create_collection_tool.get_weaviate_service"
        ) as mock_get_service:
            mock_service = AsyncMock()
            mock_service.create_collection = AsyncMock(return_value=True)
            mock_get_service.return_value = mock_service

            result = await create_collection(input_data)

            assert result.success is True
            assert result.created is True
            assert result.collection_name == "RCAReports"
            assert result.property_count == 2

    @pytest.mark.asyncio
    async def test_create_collection_already_exists(self):
        """Edge: Collection already exists."""
        input_data = CreateCollectionInput(
            collection_name="ExistingCollection",
            properties=[
                PropertyDefinition(name="field", data_type=PropertyDataType.TEXT),
            ],
        )

        with patch(
            "qm_app.services.storage.weaviate.tools.create_collection_tool.get_weaviate_service"
        ) as mock_get_service:
            mock_service = AsyncMock()
            mock_service.create_collection = AsyncMock(return_value=False)
            mock_get_service.return_value = mock_service

            result = await create_collection(input_data)

            assert result.success is True
            assert result.created is False


class TestInsertDocumentTool:
    """Test insert_document tool."""

    @pytest.mark.asyncio
    async def test_insert_tool_success(self):
        """Happy: Insert document successfully."""
        input_data = InsertDocumentInput(
            title="Test Document",
            content="Test content",
            source_type=SourceType.TEST_CASE,
            source_id="TC-001",
            collection_name="QADocuments",
        )

        with patch(
            "qm_app.services.storage.weaviate.tools.insert_document_tool.get_weaviate_service"
        ) as mock_get_service:
            mock_service = AsyncMock()
            mock_service.collection_exists = AsyncMock(return_value=True)

            from qm_app.services.storage.weaviate.models.weaviate_service_models import (
                InsertResult,
            )

            mock_service.insert_document = AsyncMock(
                return_value=InsertResult(
                    success=True,
                    collection_name="QADocuments",
                    uuid="test-uuid-123",
                    operation_time_ms=50.0,
                )
            )
            mock_get_service.return_value = mock_service

            result = await insert_document(input_data)

            assert result.success is True
            assert result.uuid == "test-uuid-123"
            assert result.collection_name == "QADocuments"

    @pytest.mark.asyncio
    async def test_insert_tool_auto_creates_default(self):
        """Edge: Auto-creates QADocuments if missing."""
        input_data = InsertDocumentInput(
            title="Test",
            content="Content",
            source_type=SourceType.RCA,
            source_id="RCA-001",
            collection_name="QADocuments",
        )

        with patch(
            "qm_app.services.storage.weaviate.tools.insert_document_tool.get_weaviate_service"
        ) as mock_get_service:
            mock_service = AsyncMock()
            mock_service.collection_exists = AsyncMock(return_value=False)
            mock_service.ensure_default_collection = AsyncMock()

            from qm_app.services.storage.weaviate.models.weaviate_service_models import (
                InsertResult,
            )

            mock_service.insert_document = AsyncMock(
                return_value=InsertResult(
                    success=True,
                    collection_name="QADocuments",
                    uuid="test-uuid-456",
                )
            )
            mock_get_service.return_value = mock_service

            result = await insert_document(input_data)

            assert result.success is True
            mock_service.ensure_default_collection.assert_called_once()

    @pytest.mark.asyncio
    async def test_insert_tool_missing_collection_error(self):
        """Negative: Error for non-existent custom collection."""
        input_data = InsertDocumentInput(
            title="Test",
            content="Content",
            source_type=SourceType.RCA,
            source_id="RCA-001",
            collection_name="NonExistentCollection",
        )

        with patch(
            "qm_app.services.storage.weaviate.tools.insert_document_tool.get_weaviate_service"
        ) as mock_get_service:
            mock_service = AsyncMock()
            mock_service.collection_exists = AsyncMock(return_value=False)
            mock_get_service.return_value = mock_service

            result = await insert_document(input_data)

            assert result.success is False
            assert "does not exist" in result.error_message


class TestBatchInsertTool:
    """Test batch_insert_documents tool."""

    @pytest.mark.asyncio
    async def test_batch_tool_success(self):
        """Happy: Batch insert succeeds."""
        input_data = BatchInsertInput(
            collection_name="QADocuments",
            documents=[
                BatchDocumentInput(
                    title=f"Doc {i}",
                    content=f"Content {i}",
                    source_type=SourceType.TEST_CASE,
                    source_id=f"TC-{i:03d}",
                )
                for i in range(5)
            ],
        )

        with patch(
            "qm_app.services.storage.weaviate.tools.batch_insert_tool.get_weaviate_service"
        ) as mock_get_service:
            mock_service = AsyncMock()
            mock_service.collection_exists = AsyncMock(return_value=True)

            from qm_app.services.storage.weaviate.models.weaviate_service_models import (
                BatchInsertResult as ServiceBatchResult,
            )

            mock_service.batch_insert_documents = AsyncMock(
                return_value=ServiceBatchResult(
                    success=True,
                    collection_name="QADocuments",
                    inserted_count=5,
                    failed_count=0,
                    failed_documents=[],
                    operation_time_ms=200.0,
                )
            )
            mock_get_service.return_value = mock_service

            result = await batch_insert_documents(input_data)

            assert result.success is True
            assert result.inserted_count == 5
            assert result.failed_count == 0
            assert result.success_rate == 100.0

    @pytest.mark.asyncio
    async def test_batch_tool_partial_failure(self):
        """Edge: Partial batch failure."""
        input_data = BatchInsertInput(
            collection_name="QADocuments",
            documents=[
                BatchDocumentInput(
                    title=f"Doc {i}",
                    content=f"Content {i}",
                    source_type=SourceType.TEST_CASE,
                    source_id=f"TC-{i:03d}",
                )
                for i in range(10)
            ],
        )

        with patch(
            "qm_app.services.storage.weaviate.tools.batch_insert_tool.get_weaviate_service"
        ) as mock_get_service:
            mock_service = AsyncMock()
            mock_service.collection_exists = AsyncMock(return_value=True)

            from qm_app.services.storage.weaviate.models.weaviate_service_models import (
                BatchInsertResult as ServiceBatchResult,
                FailedDocument,
            )

            mock_service.batch_insert_documents = AsyncMock(
                return_value=ServiceBatchResult(
                    success=False,
                    collection_name="QADocuments",
                    inserted_count=8,
                    failed_count=2,
                    failed_documents=[
                        FailedDocument(index=3, error_message="Error 1"),
                        FailedDocument(index=7, error_message="Error 2"),
                    ],
                    operation_time_ms=250.0,
                )
            )
            mock_get_service.return_value = mock_service

            result = await batch_insert_documents(input_data)

            assert result.success is False
            assert result.inserted_count == 8
            assert result.failed_count == 2
            assert result.success_rate == 80.0
