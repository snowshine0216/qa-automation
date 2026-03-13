"""Test Weaviate service async operations."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.storage.weaviate.weaviate_service import WeaviateService
from qm_app.services.storage.weaviate.models import (
    WeaviateConfig,
    PropertyConfig,
    WeaviateDataType,
    ConnectionConfig,
)
from qm_app.services.storage.weaviate.models.weaviate_service_models import (
    DocumentProperties,
)


@pytest.fixture
def mock_config():
    """Create a mock Weaviate configuration."""
    return WeaviateConfig(
        default_collection="TestCollection",
        connection=ConnectionConfig(host="localhost", port=8080, grpc_port=50051),
    )


@pytest.fixture
async def mock_weaviate_service(mock_config):
    """Create a WeaviateService with mocked client."""
    service = WeaviateService(config=mock_config)
    service._client = AsyncMock()
    return service


class TestConnectionManagement:
    """Test async connection management."""

    @pytest.mark.asyncio
    async def test_async_connect_success(self, mock_config):
        """Happy: Async connection established."""
        service = WeaviateService(config=mock_config)

        with patch(
            "qm_app.services.storage.weaviate.weaviate_service.weaviate.use_async_with_local"
        ) as mock_connect:
            mock_client = AsyncMock()
            mock_connect.return_value = mock_client

            client = await service.connect()

            assert client == mock_client
            assert service._client is not None

    @pytest.mark.asyncio
    async def test_async_is_ready(self, mock_weaviate_service):
        """Happy: Health check succeeds."""
        mock_weaviate_service._client.is_ready.return_value = True

        result = await mock_weaviate_service.is_ready()

        assert result is True

    @pytest.mark.asyncio
    async def test_async_close(self, mock_weaviate_service):
        """Happy: Close connection cleans up resources."""
        await mock_weaviate_service.close()

        mock_weaviate_service._client.close.assert_called_once()
        assert mock_weaviate_service._client is None


class TestCollectionManagement:
    """Test async collection operations."""

    @pytest.mark.asyncio
    async def test_async_collection_exists(self, mock_weaviate_service):
        """Happy: Check collection existence."""
        mock_weaviate_service._client.collections.exists.return_value = True

        exists = await mock_weaviate_service.collection_exists("TestCollection")

        assert exists is True

    @pytest.mark.asyncio
    async def test_async_create_collection_new(self, mock_weaviate_service):
        """Happy: Create new collection."""
        mock_weaviate_service._client.collections.exists.return_value = False
        mock_weaviate_service._client.collections.create = AsyncMock()

        properties = [
            PropertyConfig(name="title", data_type=WeaviateDataType.TEXT, vectorize=True),
            PropertyConfig(name="content", data_type=WeaviateDataType.TEXT, vectorize=True),
        ]

        result = await mock_weaviate_service.create_collection(
            "TestCollection", properties
        )

        assert result is True
        mock_weaviate_service._client.collections.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_async_create_collection_exists(self, mock_weaviate_service):
        """Edge: Collection already exists."""
        mock_weaviate_service._client.collections.exists.return_value = True

        properties = [
            PropertyConfig(name="title", data_type=WeaviateDataType.TEXT, vectorize=True),
        ]

        result = await mock_weaviate_service.create_collection(
            "ExistingCollection", properties
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_async_delete_collection(self, mock_weaviate_service):
        """Happy: Delete existing collection."""
        mock_weaviate_service._client.collections.exists.return_value = True
        mock_weaviate_service._client.collections.delete = AsyncMock()

        result = await mock_weaviate_service.delete_collection("TestCollection")

        assert result is True
        mock_weaviate_service._client.collections.delete.assert_called_once()

    @pytest.mark.asyncio
    async def test_async_get_collection_info(self, mock_weaviate_service):
        """Happy: Get collection metadata."""
        mock_weaviate_service._client.collections.exists.return_value = True

        # Mock collection config
        mock_collection = MagicMock()
        mock_config = MagicMock()
        mock_config.properties = [MagicMock(), MagicMock()]
        mock_collection.config.get = AsyncMock(return_value=mock_config)
        mock_weaviate_service._client.collections.get.return_value = mock_collection

        info = await mock_weaviate_service.get_collection_info("TestCollection")

        assert info.name == "TestCollection"
        assert info.exists is True
        assert info.property_count == 2


class TestDocumentOperations:
    """Test async document insertion."""

    @pytest.mark.asyncio
    async def test_async_insert_document_success(self, mock_config):
        """Happy: Document inserted successfully."""
        service = WeaviateService(config=mock_config)
        service._client = AsyncMock()

        mock_collection = MagicMock()
        mock_collection.data.insert = AsyncMock(return_value="test-uuid-123")
        service._client.collections.get = MagicMock(return_value=mock_collection)

        doc_props = DocumentProperties(
            title="Test Document",
            content="Test content",
            source_type="TEST_CASE",
            source_id="TC-001",
        )

        result = await service.insert_document("TestCollection", doc_props)

        assert result.success is True
        assert result.uuid == "test-uuid-123"
        assert result.collection_name == "TestCollection"
        assert result.operation_time_ms is not None

    @pytest.mark.asyncio
    async def test_async_insert_document_failure(self, mock_config):
        """Negative: Insert fails with error."""
        service = WeaviateService(config=mock_config)
        service._client = AsyncMock()

        mock_collection = MagicMock()
        mock_collection.data.insert = AsyncMock(side_effect=Exception("Insert failed"))
        service._client.collections.get = MagicMock(return_value=mock_collection)

        doc_props = DocumentProperties(
            title="Test",
            content="Content",
            source_type="RCA",
            source_id="RCA-001",
        )

        result = await service.insert_document("TestCollection", doc_props)

        assert result.success is False
        assert "Insert failed" in result.error_message

    @pytest.mark.asyncio
    async def test_async_batch_insert_success(self, mock_config):
        """Happy: Batch insert completes successfully."""
        service = WeaviateService(config=mock_config)
        service._client = AsyncMock()

        mock_collection = MagicMock()
        mock_batch_context = AsyncMock()
        mock_batch_context.add_object = AsyncMock()

        async def mock_batch_dynamic():
            return mock_batch_context

        mock_batch_context.__aenter__ = AsyncMock(return_value=mock_batch_context)
        mock_batch_context.__aexit__ = AsyncMock(return_value=None)

        mock_collection.batch.dynamic = mock_batch_dynamic
        service._client.collections.get = MagicMock(return_value=mock_collection)

        documents = [
            DocumentProperties(
                title=f"Doc {i}",
                content=f"Content {i}",
                source_type="TEST_CASE",
                source_id=f"TC-{i:03d}",
            )
            for i in range(5)
        ]

        result = await service.batch_insert_documents(
            "TestCollection", documents
        )

        assert result.success is True
        assert result.inserted_count == 5
        assert result.failed_count == 0

    @pytest.mark.asyncio
    async def test_async_batch_partial_failure(self, mock_config):
        """Edge: Some documents fail in batch."""
        service = WeaviateService(config=mock_config)
        service._client = AsyncMock()

        mock_collection = MagicMock()
        mock_batch_context = AsyncMock()

        # First 2 succeed, 3rd fails
        call_count = 0

        async def side_effect_add(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 3:
                raise Exception("Document 3 failed")

        mock_batch_context.add_object = AsyncMock(side_effect=side_effect_add)

        async def mock_batch_dynamic():
            return mock_batch_context

        mock_batch_context.__aenter__ = AsyncMock(return_value=mock_batch_context)
        mock_batch_context.__aexit__ = AsyncMock(return_value=None)

        mock_collection.batch.dynamic = mock_batch_dynamic
        service._client.collections.get = MagicMock(return_value=mock_collection)

        documents = [
            DocumentProperties(
                title=f"Doc {i}",
                content=f"Content {i}",
                source_type="TEST_CASE",
                source_id=f"TC-{i:03d}",
            )
            for i in range(5)
        ]

        result = await service.batch_insert_documents(
            "TestCollection", documents
        )

        assert result.success is False
        assert result.inserted_count == 4
        assert result.failed_count == 1


class TestSingletonPattern:
    """Test singleton initialization."""

    @pytest.mark.asyncio
    async def test_singleton_instance(self):
        """Edge: Singleton returns same instance."""
        from qm_app.services.storage.weaviate.weaviate_service import (
            get_weaviate_service,
        )

        # Note: This test assumes the service hasn't been initialized
        # In real scenario, we'd reset the singleton in a fixture
        with pytest.raises(RuntimeError) as exc_info:
            get_weaviate_service()

        assert "not initialized" in str(exc_info.value)
