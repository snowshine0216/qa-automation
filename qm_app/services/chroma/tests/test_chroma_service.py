import os
import sys
from pathlib import Path
import pytest
from unittest.mock import MagicMock, patch

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models
import django
django.setup()

from qm_app.services.chroma.chroma_service import ChromaService, ChromaEmbeddingFunction


@pytest.fixture
def mock_settings():
    """Mock Django settings."""
    with patch('django.conf.settings') as mock_settings:
        mock_settings.CHROMA_HOST = 'localhost'
        mock_settings.CHROMA_PORT = 8000
        yield mock_settings


@pytest.fixture
def mock_logger():
    """Mock chroma logger."""
    with patch('qm_app.services.chroma.chroma_service.logger') as mock_logger:
        yield mock_logger


@pytest.fixture
def mock_llm_service():
    """Mock LLMService."""
    with patch('qm_app.services.chroma.chroma_service.LLMService') as mock_llm_service:
        mock_instance = MagicMock()
        mock_instance.generate_embeddings.return_value = [0.1, 0.2, 0.3, 0.4]
        mock_instance.get_embeddings.return_value = MagicMock()
        mock_llm_service.return_value = mock_instance
        yield mock_llm_service


@pytest.fixture
def mock_chroma_client():
    """Mock ChromaDB HTTP client."""
    with patch('qm_app.services.chroma.chroma_service.HttpClient') as mock_client:
        mock_instance = MagicMock()
        mock_collection = MagicMock()
        mock_instance.get_or_create_collection.return_value = mock_collection
        mock_instance.heartbeat.return_value = True
        mock_client.return_value = mock_instance
        yield mock_client, mock_collection


class TestChromaEmbeddingFunction:
    """Test the ChromaEmbeddingFunction class."""

    def test_call(self, mock_llm_service):
        """Test the __call__ method."""
        # Arrange
        embedding_function = ChromaEmbeddingFunction()
        documents = ["test document 1", "test document 2"]

        # Act
        result = embedding_function(documents)

        # Assert
        assert len(result) == 2
        # Don't directly compare lists as they might be numpy arrays
        assert mock_llm_service.return_value.generate_embeddings.call_count == 2
        mock_llm_service.return_value.generate_embeddings.assert_any_call("test document 1")
        mock_llm_service.return_value.generate_embeddings.assert_any_call("test document 2")


class TestChromaService:
    """Test the ChromaService class."""

    def test_init_with_default_params(self, mock_settings, mock_chroma_client):
        """Test initialization with default parameters."""
        # Arrange
        mock_client, mock_collection = mock_chroma_client

        # Act
        with patch('qm_app.services.chroma.chroma_service.settings', mock_settings):
            service = ChromaService()

        # Assert
        assert mock_client.called
        assert service.collection == mock_collection

    def test_init_with_configuration(self, mock_settings, mock_chroma_client):
        """Test initialization with custom configuration."""
        # Arrange
        mock_client, mock_collection = mock_chroma_client
        config = {"hnsw:space": "cosine"}

        # Act
        with patch('qm_app.services.chroma.chroma_service.settings', mock_settings):
            service = ChromaService(collection_name="test_collection", configuration=config)

        # Assert
        assert mock_client.called
        assert service.collection == mock_collection

    def test_store_document_success(self, mock_settings, mock_chroma_client, mock_logger):
        """Test successful document storage."""
        # Arrange
        mock_client, mock_collection = mock_chroma_client
        with patch('qm_app.services.chroma.chroma_service.settings', mock_settings):
            service = ChromaService()
        ids = ["id1", "id2"]
        documents = ["doc1", "doc2"]
        metadata = [{"chapter": "1"}, {"chapter": "2"}]

        # Act
        service.store_document(ids, documents, metadata)

        # Assert
        mock_collection.upsert.assert_called_once_with(
            ids=ids,
            metadatas=metadata,
            documents=documents
        )
        mock_logger.error.assert_not_called()

    def test_store_document_missing_metadata(self, mock_settings, mock_chroma_client):
        """Test document storage with missing metadata."""
        # Arrange
        mock_client, mock_collection = mock_chroma_client
        with patch('qm_app.services.chroma.chroma_service.settings', mock_settings):
            service = ChromaService()
        ids = ["id1", "id2"]
        documents = ["doc1", "doc2"]

        # Act/Assert
        with pytest.raises(AssertionError):
            service.store_document(ids, documents, None)
        mock_collection.upsert.assert_not_called()

    def test_store_document_missing_documents(self, mock_settings, mock_chroma_client):
        """Test document storage with missing documents."""
        # Arrange
        mock_client, mock_collection = mock_chroma_client
        with patch('qm_app.services.chroma.chroma_service.settings', mock_settings):
            service = ChromaService()
        ids = ["id1", "id2"]
        metadata = [{"chapter": "1"}, {"chapter": "2"}]

        # Act/Assert
        with pytest.raises(AssertionError):
            service.store_document(ids, None, metadata)
        mock_collection.upsert.assert_not_called()

    def test_store_document_length_mismatch(self, mock_settings, mock_chroma_client):
        """Test document storage with length mismatch."""
        # Arrange
        mock_client, mock_collection = mock_chroma_client
        with patch('qm_app.services.chroma.chroma_service.settings', mock_settings):
            service = ChromaService()
        ids = ["id1", "id2"]
        documents = ["doc1"]
        metadata = [{"chapter": "1"}, {"chapter": "2"}]

        # Act/Assert
        with pytest.raises(AssertionError):
            service.store_document(ids, documents, metadata)
        mock_collection.upsert.assert_not_called()

    def test_store_document_exception(self, mock_settings, mock_chroma_client, mock_logger):
        """Test document storage with exception."""
        # Arrange
        mock_client, mock_collection = mock_chroma_client
        mock_collection.upsert.side_effect = Exception("Database error")
        with patch('qm_app.services.chroma.chroma_service.settings', mock_settings):
            service = ChromaService()
        ids = ["id1", "id2"]
        documents = ["doc1", "doc2"]
        metadata = [{"chapter": "1"}, {"chapter": "2"}]

        # Act/Assert
        with pytest.raises(Exception):
            service.store_document(ids, documents, metadata)
        mock_logger.error.assert_called_once()

    def test_search_similar(self, mock_settings, mock_chroma_client):
        """Test searching for similar documents."""
        # Arrange
        mock_client, mock_collection = mock_chroma_client
        mock_collection.query.return_value = {
            "ids": [["id1"], ["id2"]],
            "distances": [[0.1], [0.2]],
            "metadatas": [[{"chapter": "1"}], [{"chapter": "2"}]],
            "documents": [["doc1"], ["doc2"]]
        }
        with patch('qm_app.services.chroma.chroma_service.settings', mock_settings):
            service = ChromaService()
        query_texts = ["test query"]
        metadata_filter = {"metadata_field": "value"}
        document_filter = {"$contains": "keyword"}

        # Act
        result = service.search_documents(
            query_texts=query_texts,
            metadata_filter=metadata_filter,
            document_filter=document_filter,
            k=3
        )

        # Assert
        mock_collection.query.assert_called_once_with(
            query_texts=query_texts,
            n_results=3,
            where=metadata_filter,
            where_document=document_filter
        )
        assert result == mock_collection.query.return_value
