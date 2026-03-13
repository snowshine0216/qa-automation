"""Weaviate Service Configuration - Dataclass for internal config."""

from dataclasses import dataclass, field
from typing import List, Optional
from django.conf import settings
from enum import Enum


class WeaviateDataType(str, Enum):
    """Valid Weaviate data types."""

    TEXT = "TEXT"
    TEXT_ARRAY = "TEXT_ARRAY"
    INT = "INT"
    INT_ARRAY = "INT_ARRAY"
    NUMBER = "NUMBER"
    NUMBER_ARRAY = "NUMBER_ARRAY"
    BOOLEAN = "BOOLEAN"
    BOOLEAN_ARRAY = "BOOLEAN_ARRAY"
    DATE = "DATE"
    UUID = "UUID"
    BLOB = "BLOB"


class EmbeddingProviderType(str, Enum):
    """Supported embedding providers."""

    AZURE_OPENAI = "azure_openai"
    OPENAI = "openai"
    COHERE = "cohere"


class ModelKeyType(str, Enum):
    """Azure OpenAI model key identifiers."""

    AZURE_41 = "AZURE_41"
    AZURE_4O = "AZURE_4O"


@dataclass(frozen=True)
class PropertyConfig:
    """
    Single property definition for a Weaviate collection.

    Attributes:
        name: Property name (must be alphanumeric, no spaces)
        data_type: Weaviate data type (TEXT, INT, NUMBER, BOOLEAN, DATE, UUID, BLOB)
        vectorize: Whether to vectorize this property for semantic search
        description: Optional human-readable description
    """

    name: str
    data_type: WeaviateDataType
    vectorize: bool = True
    description: Optional[str] = None

    def to_dict(self) -> dict[str, str | bool]:
        """Convert to dictionary for service methods."""
        return {
            "name": self.name,
            "data_type": self.data_type.value,
            "vectorize": self.vectorize,
        }


@dataclass(frozen=True)
class SchemaConfig:
    """
    Collection schema configuration.

    Attributes:
        properties: List of property definitions for the collection schema
        description: Optional schema description
    """

    properties: List[PropertyConfig] = field(default_factory=list)
    description: Optional[str] = None

    def get_vectorized_properties(self) -> List[str]:
        """Get list of property names that should be vectorized."""
        return [
            p.name
            for p in self.properties
            if p.vectorize and p.data_type == WeaviateDataType.TEXT
        ]


@dataclass(frozen=True)
class BatchConfig:
    """
    Batch operation configuration.

    Attributes:
        size: Number of documents per batch operation
        max_errors: Maximum errors before stopping batch operation
        retry_attempts: Number of retry attempts for failed batches
        timeout_seconds: Timeout for batch operations
    """

    size: int = 100
    max_errors: int = 10
    retry_attempts: int = 3
    timeout_seconds: int = 300


@dataclass(frozen=True)
class EmbeddingConfig:
    """
    Embedding provider configuration.

    Attributes:
        provider: Embedding provider type
        model_key: Model key identifier for Azure OpenAI
    """

    provider: EmbeddingProviderType = EmbeddingProviderType.AZURE_OPENAI
    model_key: ModelKeyType = ModelKeyType.AZURE_4O

    @property
    def api_key(self) -> str:
        """Get API key based on model_key."""
        key_map = {
            ModelKeyType.AZURE_41: settings.AZURE_41_OPENAI_KEY,
            ModelKeyType.AZURE_4O: settings.AZURE_4O_OPENAI_KEY,
        }
        return key_map.get(self.model_key, settings.AZURE_41_OPENAI_KEY)

    @property
    def base_url(self) -> str:
        """Get base URL based on model_key."""
        url_map = {
            ModelKeyType.AZURE_41: settings.AZURE_41_BASE_URL,
            ModelKeyType.AZURE_4O: settings.AZURE_4O_BASE_URL,
        }
        return url_map.get(self.model_key, settings.AZURE_41_BASE_URL)

    @property
    def embedding_model(self) -> str:
        """Get embedding model name."""
        model_map = {
            ModelKeyType.AZURE_41: settings.AZURE_EMBEDDING_MODEL_SMALL,
            ModelKeyType.AZURE_4O: settings.AZURE_EMBEDDING_MODEL,
        }
        return model_map.get(self.model_key, settings.AZURE_EMBEDDING_MODEL_SMALL)


@dataclass(frozen=True)
class ConnectionConfig:
    """
    Weaviate connection configuration.

    Attributes:
        host: Weaviate server hostname
        port: HTTP port
        grpc_port: gRPC port for high-performance operations
        use_ssl: Whether to use SSL/TLS
        timeout_seconds: Connection timeout
    """

    host: str
    port: int
    grpc_port: int = 50051
    use_ssl: bool = False
    timeout_seconds: int = 30


@dataclass(frozen=True)
class WeaviateConfig:
    """
    Complete Weaviate service configuration.

    Attributes:
        default_collection: Default collection name for QA documents
        connection: Connection configuration
        default_schema: Default schema for QADocuments collection
        batch: Batch operation settings
        embedding: Embedding provider configuration
    """

    default_collection: str = "QADocuments"
    connection: ConnectionConfig = field(
        default_factory=lambda: ConnectionConfig(host="localhost", port=8080)
    )
    default_schema: SchemaConfig = field(default_factory=SchemaConfig)
    batch: BatchConfig = field(default_factory=BatchConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)

    @classmethod
    def from_django_settings(cls) -> "WeaviateConfig":
        """Create config from Django settings."""
        url = settings.WEAVIATE_URL
        host = url.split("//")[1].split(":")[0]
        port = int(url.split(":")[-1])

        return cls(
            connection=ConnectionConfig(host=host, port=port, grpc_port=50051),
        )
