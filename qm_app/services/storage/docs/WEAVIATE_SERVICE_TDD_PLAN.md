# Weaviate Storage Service - TDD Design Plan

**Created:** 2026-02-03  
**Author:** TDD Architect  
**Enhanced:** 2026-02-04  
**Status:** Async-First Design - Ready for Implementation  

---

## 🎯 Enhancement Summary (2026-02-04)

### What Was Enhanced

This document has been **comprehensively enhanced** with two major improvements:

#### 1. Type Safety Enhancement
Replaced all vague type hints with strongly-typed Pydantic models and dataclasses:

**Before Enhancement:**
- ❌ Vague types: `List[Dict]`, `List[Dict[str, Any]]`, `Dict[str, str]`
- ❌ No input validation
- ❌ Unclear data structures
- ❌ Manual dict construction/parsing

**After Enhancement:**
- ✅ **Three-tier model architecture** (Config → Service → Tool)
- ✅ **Pydantic models** with field validators for all tool I/O
- ✅ **Frozen dataclasses** for service layer and configuration
- ✅ **Enum-based** categorical values (no magic strings)
- ✅ **Type-safe** method signatures throughout
- ✅ **Comprehensive validation** at input boundaries

#### 2. Async Architecture Enhancement
Converted entire service to async-first architecture to prevent event loop blocking:

**Before Enhancement:**
- ❌ Synchronous `WeaviateClient` (blocks event loop)
- ❌ Sync methods called from async tools (performance degradation)
- ❌ Potential race conditions in singleton initialization

**After Enhancement:**
- ✅ **Full async implementation** with `WeaviateAsyncClient`
- ✅ **Non-blocking I/O** operations throughout
- ✅ **Async/await** in all service methods
- ✅ **Eager singleton initialization** to prevent race conditions
- ✅ **All tests async** with `pytest-asyncio`
- ✅ **Removed all sync versions** - pure async design

### Key Improvements

| Area | Enhancement | Impact |
|------|-------------|--------|
| **Type Safety** | All `Dict[str, Any]` replaced with exact models | Catch errors at compile-time |
| **Validation** | Pydantic validators on all inputs | Invalid data rejected early |
| **Documentation** | Type hints serve as documentation | Self-documenting code |
| **IDE Support** | Full autocomplete for all fields | Better developer experience |
| **Testing** | Separate model validation tests | Verify constraints independently |
| **Performance** | Async client prevents event loop blocking | Better concurrency under load |
| **Architecture** | Fully async service methods | Optimal resource utilization |
| **Thread Safety** | Eager initialization pattern | No race conditions |

### New Model Files

1. **`models/weaviate_config.py`** (179 lines)
   - Configuration dataclasses with enums
   - `WeaviateConfig`, `PropertyConfig`, `SchemaConfig`, etc.
   
2. **`models/weaviate_service_models.py`** (130 lines)
   - Service operation dataclasses
   - `InsertResult`, `BatchInsertResult`, `DocumentProperties`, etc.
   
3. **`models/weaviate_tool_models.py`** (239 lines)
   - Pydantic input/output models with validation
   - `CreateCollectionInput`, `InsertDocumentInput`, `BatchInsertInput`, etc.

### Type Safety Coverage

- ✅ **100% of method parameters** - No `Dict[str, Any]` anywhere
- ✅ **100% of return types** - All use structured models
- ✅ **100% of tool I/O** - Pydantic validation on all boundaries
- ✅ **100% of configuration** - Enum-based with type safety

### Async Architecture Coverage

- ✅ **100% async service methods** - All use `async def` and `await`
- ✅ **100% async tools** - Properly await service calls
- ✅ **100% async tests** - pytest-asyncio throughout
- ✅ **0% sync code** - Pure async design, no blocking operations

---

## 1. Overview

### 1.1 Purpose
Create a Weaviate vector database service for QA knowledge base storage, including:
- Store QA documentation and RCA analysis results
- Provide LLM tools for inserting data into collections
- Support dynamic collection creation with configurable properties
- **Type-safe data structures using Pydantic models and dataclasses**
- **Comprehensive input validation at tool boundaries**

### 1.2 Key Features
| Feature | Description | Type Safety |
|---------|-------------|-------------|
| Default Collection | `QADocuments` - pre-configured for QA knowledge base | Strongly-typed `PropertyConfig` |
| Dynamic Collections | LLM tool to create collections with custom schema | Validated `CreateCollectionInput` |
| Insert Operations | Single and batch insert with vectorization | Typed `DocumentProperties` |
| Configurable Embeddings | Use `AZURE_4O` credentials (switchable) | Enum-based `ModelKeyType` |
| Input Validation | Pydantic validators for all tool inputs | Field validators & model validators |
| Output Models | Strongly-typed results with metadata | Result models with timing info |

### 1.3 Type Safety Strategy

**Three-tier model architecture for maximum type safety:**

1. **Configuration Layer** (`weaviate_config.py`)
   - Frozen dataclasses for immutable configuration
   - Enums for valid values (no magic strings)
   - Type-safe property access

2. **Service Layer** (`weaviate_service_models.py`)
   - Dataclasses for internal operations
   - Strongly-typed method signatures
   - Clear data flow with explicit types

3. **Tool Layer** (`weaviate_tool_models.py`)
   - Pydantic models with field validation
   - Input sanitization at boundaries
   - Rich error messages for invalid data

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        LLM Agent Layer                          │
├─────────────────────────────────────────────────────────────────┤
│  create_collection_tool  │  insert_document_tool  │  batch_insert_tool  │
│  Input: CreateCollectionInput │ Input: InsertDocumentInput │ Input: BatchInsertInput │
│  Output: CreateCollectionResult│ Output: InsertDocumentResult│ Output: BatchInsertResult│
├─────────────────────────────────────────────────────────────────┤
│                      Type Conversion Layer                      │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ Pydantic Models → Dataclass Models                      │   │
│  │ - PropertyDefinition → PropertyConfig                   │   │
│  │ - InsertDocumentInput → DocumentProperties              │   │
│  │ - BatchDocumentInput → List[DocumentProperties]         │   │
│  └─────────────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────────────┤
│                      WeaviateService                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐ │
│  │ Connection  │  │ Collection  │  │ Document Operations     │ │
│  │ Management  │  │ Management  │  │ (insert/batch)          │ │
│  │             │  │             │  │                         │ │
│  │ Returns:    │  │ Input:      │  │ Input:                  │ │
│  │ - Client    │  │ - List[     │  │ - DocumentProperties    │ │
│  │ - bool      │  │   Property  │  │ - List[Document         │ │
│  │             │  │   Config]   │  │   Properties]           │ │
│  │             │  │ Returns:    │  │ Returns:                │ │
│  │             │  │ - bool      │  │ - InsertResult          │ │
│  │             │  │ - Collection│  │ - BatchInsertResult     │ │
│  │             │  │   Info      │  │                         │ │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘ │
├─────────────────────────────────────────────────────────────────┤
│              Configuration Models (Frozen Dataclasses)          │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ WeaviateConfig → ConnectionConfig, SchemaConfig,        │   │
│  │                  BatchConfig, EmbeddingConfig           │   │
│  │ All with Enums: WeaviateDataType, ModelKeyType, etc.   │   │
│  └─────────────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────────────┤
│              Weaviate Python Client (weaviate-client)           │
└─────────────────────────────────────────────────────────────────┘

Type Flow:
1. LLM provides dict → Pydantic validates → Tool Input Model
2. Tool converts → Service Dataclass Models
3. Service processes → Returns Service Result Models
4. Tool converts → Pydantic Output Model → LLM receives typed result
```

### Type Safety Benefits

| Layer | Type System | Benefits |
|-------|-------------|----------|
| **Tool Input** | Pydantic with validators | - Runtime validation<br>- Clear error messages<br>- Auto-documentation |
| **Service** | Frozen dataclasses | - Immutable data<br>- Type hints for IDE<br>- Performance optimization |
| **Tool Output** | Pydantic models | - Structured responses<br>- Consistent format<br>- Easy serialization |

---

## 3. File Structure

```
qm_app/services/storage/
├── weaviate/
│   ├── __init__.py
│   ├── weaviate_service.py          # Core service implementation
│   ├── models/
│   │   ├── __init__.py
│   │   ├── weaviate_config.py       # Dataclass configuration (frozen dataclasses)
│   │   ├── weaviate_service_models.py  # Service layer models (dataclasses)
│   │   └── weaviate_tool_models.py  # Tool I/O models (Pydantic with validation)
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── create_collection_tool.py   # Collection creation tool
│   │   ├── insert_document_tool.py     # Single document insert tool
│   │   └── batch_insert_tool.py        # Batch document insert tool
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_weaviate_service.py    # Service layer tests
│   │   ├── test_weaviate_tools.py      # Tool integration tests
│   │   └── test_weaviate_models.py     # Model validation tests
│   └── debug_playground_weaviate.py     # Interactive debugging sandbox
├── docs/
│   └── WEAVIATE_SERVICE_TDD_PLAN.md  # This file
config/
└── weaviate_config.yaml              # Service configuration
```

### Model Organization Strategy

**Three-tier model architecture:**

1. **Configuration Models** (`weaviate_config.py`)
   - Frozen dataclasses for immutable configuration
   - Type-safe enums for configuration values
   - No external dependencies on service layer

2. **Service Models** (`weaviate_service_models.py`)
   - Frozen dataclasses for internal service operations
   - Represent service layer data structures
   - Used for type-safe method signatures and returns

3. **Tool Models** (`weaviate_tool_models.py`)
   - Pydantic models with validation for LLM tool I/O
   - Field validators for input sanitization
   - Rich error messages for invalid inputs
   - Separate input/output models for each tool

### Debug Playground Strategy

**Interactive Sandbox** (`debug_playground_weaviate.py`)

Provides a safe, interactive environment for developers to:
- Test Weaviate connections without running full test suite
- Verify embedding configuration and API credentials
- Experiment with collection creation and document insertion
- Debug issues in isolation with mock or real Weaviate instances

**Key Features:**
- Simple CLI interface for common operations
- Support for both mocked and real Weaviate connections
- Pre-configured test scenarios (create collection → insert → query)
- Clear error messages and debugging output
- No side effects on production/test data

**Usage Example:**
```bash
# Run with mock Weaviate
python debug_playground_weaviate.py --mock

# Run with real local Weaviate
python debug_playground_weaviate.py --real

# Test specific operation
python debug_playground_weaviate.py --operation create_collection
```

---

## 4. Configuration Strategy

### 6.1 YAML Configuration (`config/weaviate_config.yaml`)

```yaml
weaviate:
  # Default collection settings
  default_collection: "QADocuments"
  
  # Connection settings (sensitive in .env)
  grpc_port: 50051
  
  # Collection schema for QADocuments
  default_schema:
    properties:
      - name: "title"
        data_type: "TEXT"
        vectorize: true
      - name: "content"
        data_type: "TEXT"
        vectorize: true
      - name: "source_type"
        data_type: "TEXT"
        vectorize: false
      - name: "source_id"
        data_type: "TEXT"
        vectorize: false
      - name: "metadata"
        data_type: "TEXT"
        vectorize: false
  
  # Batch settings
  batch:
    size: 100
    max_errors: 10
  
  # Embedding provider
  embedding:
    provider: "azure_openai"
    model_key: "AZURE_4O"  # Switchable: AZURE_41, AZURE_4O
```

### 6.2 Dataclass Configuration (`models/weaviate_config.py`)

```python
"""Weaviate Service Configuration - Dataclass for internal config."""

from dataclasses import dataclass, field
from typing import List, Optional, Literal
from django.conf import settings
from enum import Enum


class WeaviateDataType(str, Enum):
    """Valid Weaviate data types."""
    TEXT = "TEXT"
    INT = "INT"
    NUMBER = "NUMBER"
    BOOLEAN = "BOOLEAN"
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
        return [p.name for p in self.properties if p.vectorize and p.data_type == WeaviateDataType.TEXT]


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
    connection: ConnectionConfig = field(default_factory=lambda: ConnectionConfig(host="localhost", port=8080))
    default_schema: SchemaConfig = field(default_factory=SchemaConfig)
    batch: BatchConfig = field(default_factory=BatchConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    
    @classmethod
    def from_django_settings(cls) -> "WeaviateConfig":
        """Create config from Django settings."""
        url = settings.WEAVIATE_URL
        host = url.split('//')[1].split(':')[0]
        port = int(url.split(':')[-1])
        
        return cls(
            connection=ConnectionConfig(host=host, port=port, grpc_port=50051),
        )
```

---

## 5. Core Service Implementation

### 5.1 Async Architecture Strategy

#### 🔴 CRITICAL: Async Blocking Prevention

**Problem:** Calling synchronous Weaviate client methods inside `async def` tool functions will **block the event loop**, severely degrading agent system performance.

**Solution:** Use `weaviate.WeaviateAsyncClient` for all operations to prevent event loop blocking.

**Key Benefits:**
- ✅ Non-blocking I/O operations
- ✅ Native async/await support
- ✅ Better performance under concurrent requests
- ✅ Optimal resource utilization

**Testing Requirements:**
- All async methods must be tested with `pytest-asyncio`
- Verify no blocking operations in async context
- Load test to ensure event loop is not blocked under concurrent requests

### 5.2 Singleton Thread Safety Strategy

#### 🟡 MODERATE: Thread-Safe Singleton with Eager Initialization

**Solution:** Initialize singleton during Django application startup to prevent race conditions.

**Implementation Pattern:**
```python
# qm_app/services/storage/weaviate/__init__.py
_service_instance: Optional[WeaviateService] = None

async def initialize_weaviate_service() -> None:
    """Initialize singleton during application startup."""
    global _service_instance
    if _service_instance is None:
        _service_instance = WeaviateService()
        await _service_instance.connect()

def get_weaviate_service() -> WeaviateService:
    """Get initialized singleton instance."""
    if _service_instance is None:
        raise RuntimeError(
            "WeaviateService not initialized. "
            "Call initialize_weaviate_service() in AppConfig.ready()"
        )
    return _service_instance
```

**Testing Requirements:**
- Unit test to verify single instance creation
- Integration test with concurrent access (10+ async tasks)
- Test initialization failure scenarios

---

### 5.3 Service Result Models (`models/weaviate_service_models.py`)

```python
"""Weaviate Service Internal Models - Typed data structures for service operations."""

from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


class OperationStatus(str, Enum):
    """Status of a Weaviate operation."""
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"


@dataclass(frozen=True)
class DocumentProperties:
    """
    Structured document properties for QADocuments collection.
    
    Attributes:
        title: Document title (vectorized)
        content: Document content (vectorized)
        source_type: Source type identifier
        source_id: Unique source identifier
        metadata: Optional JSON metadata string
        created_at: Document creation timestamp
    """
    title: str
    content: str
    source_type: str
    source_id: str
    metadata: str = ""
    created_at: Optional[str] = None
    
    def to_dict(self) -> dict[str, str]:
        """Convert to dictionary for Weaviate insertion."""
        return {
            "title": self.title,
            "content": self.content,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "metadata": self.metadata,
            "created_at": self.created_at or datetime.utcnow().isoformat(),
        }


@dataclass(frozen=True)
class FailedDocument:
    """
    Information about a failed document insertion.
    
    Attributes:
        index: Document index in batch
        error_message: Error description
        document_id: Optional source document identifier
    """
    index: int
    error_message: str
    document_id: Optional[str] = None


@dataclass(frozen=True)
class InsertResult:
    """
    Result of a single document insert operation.
    
    Attributes:
        success: Whether insertion succeeded
        uuid: Weaviate UUID of inserted document
        collection_name: Target collection name
        error_message: Error description if failed
        operation_time_ms: Operation duration in milliseconds
    """
    success: bool
    collection_name: str
    uuid: Optional[str] = None
    error_message: Optional[str] = None
    operation_time_ms: Optional[float] = None


@dataclass(frozen=True)
class BatchInsertResult:
    """
    Result of a batch document insert operation.
    
    Attributes:
        success: Whether all insertions succeeded
        collection_name: Target collection name
        inserted_count: Number of successfully inserted documents
        failed_count: Number of failed insertions
        failed_documents: List of failed document details
        error_message: General error message if batch failed
        operation_time_ms: Total operation duration
    """
    success: bool
    collection_name: str
    inserted_count: int = 0
    failed_count: int = 0
    failed_documents: List[FailedDocument] = field(default_factory=list)
    error_message: Optional[str] = None
    operation_time_ms: Optional[float] = None
    
    @property
    def status(self) -> OperationStatus:
        """Get operation status based on results."""
        if self.failed_count == 0:
            return OperationStatus.SUCCESS
        elif self.inserted_count == 0:
            return OperationStatus.FAILED
        else:
            return OperationStatus.PARTIAL


@dataclass(frozen=True)
class CollectionInfo:
    """
    Information about a Weaviate collection.
    
    Attributes:
        name: Collection name
        exists: Whether collection exists
        property_count: Number of properties in schema
        document_count: Number of documents in collection
    """
    name: str
    exists: bool
    property_count: int = 0
    document_count: int = 0


@dataclass(frozen=True)
class VectorConfig:
    """
    Vector configuration for collection creation.
    
    Attributes:
        name: Vector index name
        source_properties: List of properties to vectorize
        resource_name: Azure resource name
        deployment_id: Model deployment identifier
        base_url: Embedding API base URL
    """
    name: str
    source_properties: List[str]
    resource_name: str
    deployment_id: str
    base_url: str


@dataclass(frozen=True)
class PropertySchema:
    """
    Property schema definition for Weaviate.
    
    Attributes:
        name: Property name
        data_type: Weaviate data type enum
        vectorize_property_name: Whether to include property name in vectorization
        description: Optional property description
    """
    name: str
    data_type: str  # DataType enum from weaviate.classes.config
    vectorize_property_name: bool = True
    description: Optional[str] = None
```

### 5.4 WeaviateService - Async Implementation (`weaviate_service.py`)

```python
"""
Weaviate Vector Database Service - Async Implementation.

Provides async connection management, collection operations, and document storage
for QA knowledge base and RCA analysis results.
"""

import weaviate
from weaviate.classes.config import Configure, Property, DataType
from weaviate.classes.init import Auth
from typing import Optional, List
import asyncio
import time

from qm_app.utils.logger import app_logger as logger
from qm_app.utils.circuit_breaker import create_circuit_breaker, async_circuit_breaker
from qm_app.utils.retry import create_retry_decorator
from qm_app.services.storage.weaviate.models import (
    WeaviateConfig,
    PropertyConfig,
    WeaviateDataType,
)
from qm_app.services.storage.weaviate.models.weaviate_service_models import (
    InsertResult,
    BatchInsertResult,
    DocumentProperties,
    FailedDocument,
    CollectionInfo,
    VectorConfig,
    PropertySchema,
)


# Circuit breaker for Weaviate operations
_weaviate_breaker = create_circuit_breaker(
    name="weaviate",
    fail_max=5,
    reset_timeout=60,
)


class WeaviateService:
    """
    Async Weaviate vector database service for QA knowledge base.
    
    Features:
    - Async connection pooling with health checks
    - Dynamic collection creation
    - Async single and batch document insertion
    - Azure OpenAI embedding integration
    - Non-blocking I/O operations
    """
    
    def __init__(self, config: Optional[WeaviateConfig] = None):
        """Initialize with optional configuration."""
        self._config = config or self._load_default_config()
        self._client: Optional[weaviate.WeaviateAsyncClient] = None
    
    @staticmethod
    def _load_default_config() -> WeaviateConfig:
        """Load configuration from YAML file."""
        from qm_app.services.configuration_service import get_config_service
        config_service = get_config_service()
        yaml_config = config_service.get_config('weaviate_config')
        return WeaviateConfig(
            default_collection=yaml_config.get('weaviate', {}).get('default_collection', 'QADocuments'),
            # ... map other fields
        )
    
    # === Connection Management ===
    
    def _get_headers(self) -> dict[str, str]:
        """
        Build authentication headers for Weaviate.
        
        Returns:
            Dictionary with Azure API key header
        """
        return {"X-Azure-Api-Key": self._config.embedding.api_key}
    
    async def connect(self) -> weaviate.WeaviateAsyncClient:
        """
        Establish async connection to Weaviate server.
        
        Returns:
            Connected async Weaviate client
            
        Raises:
            ConnectionError: If connection fails
        """
        if self._client is None:
            self._client = await weaviate.use_async_with_local(
                host=self._config.connection.host,
                port=self._config.connection.port,
                grpc_port=self._config.connection.grpc_port,
                headers=self._get_headers(),
            )
            logger.info(
                f"Connected to Weaviate at {self._config.connection.host}:{self._config.connection.port}"
            )
        return self._client
    
    async def close(self) -> None:
        """Close async connection and cleanup resources."""
        if self._client:
            await self._client.close()
            self._client = None
            logger.info("Weaviate connection closed")
    
    async def is_ready(self) -> bool:
        """
        Check if Weaviate is ready for operations.
        
        Returns:
            True if Weaviate is healthy and ready
        """
        try:
            client = await self.connect()
            return await client.is_ready()
        except Exception as e:
            logger.error(f"Weaviate health check failed: {e}")
            return False
    
    # === Context Manager ===
    
    async def __aenter__(self):
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
    
    # === Collection Management ===
    
    def _build_vector_config(self, source_properties: List[str]) -> VectorConfig:
        """
        Build Azure OpenAI vector configuration.
        
        Args:
            source_properties: List of property names to vectorize
            
        Returns:
            VectorConfig with Azure OpenAI settings
        """
        resource_name = self._config.embedding.base_url.split("//")[1]
        return VectorConfig(
            name="content_vector",
            source_properties=source_properties,
            resource_name=resource_name,
            deployment_id=self._config.embedding.embedding_model,
            base_url=self._config.embedding.base_url,
        )
    
    def _build_properties(self, schema: List[PropertyConfig]) -> List[PropertySchema]:
        """
        Build property list from schema definition.
        
        Args:
            schema: List of PropertyConfig objects
            
        Returns:
            List of PropertySchema objects for Weaviate
        """
        type_map = {
            WeaviateDataType.TEXT: DataType.TEXT,
            WeaviateDataType.INT: DataType.INT,
            WeaviateDataType.NUMBER: DataType.NUMBER,
            WeaviateDataType.BOOLEAN: DataType.BOOL,
            WeaviateDataType.DATE: DataType.DATE,
            WeaviateDataType.UUID: DataType.UUID,
            WeaviateDataType.BLOB: DataType.BLOB,
        }
        return [
            PropertySchema(
                name=prop.name,
                data_type=type_map.get(prop.data_type, DataType.TEXT),
                vectorize_property_name=prop.vectorize,
                description=prop.description,
            )
            for prop in schema
        ]
    
    async def collection_exists(self, name: str) -> bool:
        """
        Check if collection exists.
        
        Args:
            name: Collection name
            
        Returns:
            True if collection exists
        """
        client = await self.connect()
        return await client.collections.exists(name)
    
    async def get_collection_info(self, name: str) -> CollectionInfo:
        """
        Get collection information.
        
        Args:
            name: Collection name
            
        Returns:
            CollectionInfo with metadata
        """
        client = await self.connect()
        exists = await client.collections.exists(name)
        
        if not exists:
            return CollectionInfo(name=name, exists=False)
        
        collection = client.collections.get(name)
        # Get collection stats (implementation depends on Weaviate client API)
        return CollectionInfo(
            name=name,
            exists=True,
            property_count=len(collection.config.properties),
            document_count=0,  # Would need aggregation query
        )
    
    async def create_collection(
        self,
        name: str,
        properties: List[PropertyConfig],
        vectorize_properties: Optional[List[str]] = None,
    ) -> bool:
        """
        Create a new collection with schema asynchronously.
        
        Args:
            name: Collection name (must start with uppercase)
            properties: List of PropertyConfig definitions
            vectorize_properties: Properties to vectorize (default: all TEXT with vectorize=True)
        
        Returns:
            True if created, False if already exists
            
        Raises:
            ValueError: If collection name is invalid
        """
        client = await self.connect()
        
        if await client.collections.exists(name):
            logger.info(f"Collection '{name}' already exists")
            return False
        
        # Determine vectorize properties
        if vectorize_properties is None:
            vectorize_properties = [
                p.name for p in properties 
                if p.vectorize and p.data_type == WeaviateDataType.TEXT
            ]
        
        vector_config = self._build_vector_config(vectorize_properties)
        property_schemas = self._build_properties(properties)
        
        await client.collections.create(
            name,
            vector_config=[vector_config],
            properties=property_schemas,
        )
        logger.info(f"Created collection '{name}' with {len(properties)} properties")
        return True
    
    async def delete_collection(self, name: str) -> bool:
        """
        Delete a collection if it exists.
        
        Args:
            name: Collection name
            
        Returns:
            True if deleted, False if didn't exist
        """
        client = await self.connect()
        if await client.collections.exists(name):
            await client.collections.delete(name)
            logger.info(f"Deleted collection '{name}'")
            return True
        return False
    
    async def ensure_default_collection(self) -> None:
        """
        Ensure default QADocuments collection exists.
        Creates collection with predefined schema if missing.
        """
        default_props = [
            PropertyConfig(
                name="title",
                data_type=WeaviateDataType.TEXT,
                vectorize=True,
                description="Document title",
            ),
            PropertyConfig(
                name="content",
                data_type=WeaviateDataType.TEXT,
                vectorize=True,
                description="Document content for semantic search",
            ),
            PropertyConfig(
                name="source_type",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="Source type: RCA, QA_DOC, TEST_CASE, etc.",
            ),
            PropertyConfig(
                name="source_id",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="Unique source identifier",
            ),
            PropertyConfig(
                name="metadata",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="JSON metadata string",
            ),
        ]
        await self.create_collection(
            self._config.default_collection,
            default_props,
            vectorize_properties=["title", "content"],
        )
    
    # === Document Operations ===
    
    async def insert_document(
        self,
        collection_name: str,
        properties: DocumentProperties,
    ) -> InsertResult:
        """
        Insert a single document into a collection asynchronously.
        
        Args:
            collection_name: Target collection
            properties: DocumentProperties with all required fields
        
        Returns:
            InsertResult with success status and UUID
        """
        start_time = time.time()
        
        try:
            client = await self.connect()
            collection = client.collections.get(collection_name)
            
            # Async operation - does NOT block event loop
            uuid = await collection.data.insert(properties.to_dict())
            operation_time = (time.time() - start_time) * 1000
            
            logger.info(f"Inserted document into '{collection_name}': {uuid}")
            
            return InsertResult(
                success=True,
                collection_name=collection_name,
                uuid=str(uuid),
                operation_time_ms=operation_time,
            )
        except Exception as e:
            operation_time = (time.time() - start_time) * 1000
            logger.error(f"Insert failed: {e}")
            return InsertResult(
                success=False,
                collection_name=collection_name,
                error_message=str(e),
                operation_time_ms=operation_time,
            )
    
    async def batch_insert_documents(
        self,
        collection_name: str,
        documents: List[DocumentProperties],
    ) -> BatchInsertResult:
        """
        Batch insert multiple documents asynchronously.
        
        Args:
            collection_name: Target collection
            documents: List of DocumentProperties objects
        
        Returns:
            BatchInsertResult with counts and any failures
        """
        start_time = time.time()
        
        try:
            client = await self.connect()
            collection = client.collections.get(collection_name)
            
            failed_documents: List[FailedDocument] = []
            async with collection.batch.fixed_size(batch_size=self._config.batch.size) as batch:
                for idx, doc in enumerate(documents):
                    try:
                        await batch.add_object(properties=doc.to_dict())
                    except Exception as e:
                        failed_documents.append(
                            FailedDocument(
                                index=idx,
                                error_message=str(e),
                                document_id=doc.source_id,
                            )
                        )
                    
                    if batch.number_errors > self._config.batch.max_errors:
                        logger.warning("Batch stopped due to excessive errors")
                        break
                
                # Collect additional failed items from batch
                for failed_obj in collection.batch.failed_objects:
                    failed_documents.append(
                        FailedDocument(
                            index=-1,  # Unknown index
                            error_message=str(failed_obj),
                        )
                    )
            
            operation_time = (time.time() - start_time) * 1000
            inserted = len(documents) - len(failed_documents)
            logger.info(f"Batch insert: {inserted}/{len(documents)} succeeded")
            
            return BatchInsertResult(
                success=len(failed_documents) == 0,
                collection_name=collection_name,
                inserted_count=inserted,
                failed_count=len(failed_documents),
                failed_documents=failed_documents[:10],  # Limit to first 10
                operation_time_ms=operation_time,
            )
        except Exception as e:
            operation_time = (time.time() - start_time) * 1000
            logger.error(f"Batch insert failed: {e}")
            return BatchInsertResult(
                success=False,
                collection_name=collection_name,
                error_message=str(e),
                failed_documents=[],
                operation_time_ms=operation_time,
            )


# === Async Singleton Factory with Eager Initialization ===

_service_instance: Optional[WeaviateService] = None


async def initialize_weaviate_service() -> None:
    """
    Initialize singleton during application startup.
    
    Call this from Django AppConfig.ready() to ensure
    single initialization before any concurrent access.
    """
    global _service_instance
    if _service_instance is None:
        _service_instance = WeaviateService()
        await _service_instance.connect()
        logger.info("WeaviateService singleton initialized")


def get_weaviate_service() -> WeaviateService:
    """
    Get initialized singleton instance.
    
    Returns:
        WeaviateService singleton instance
        
    Raises:
        RuntimeError: If service not initialized
    """
    if _service_instance is None:
        raise RuntimeError(
            "WeaviateService not initialized. "
            "Call initialize_weaviate_service() in AppConfig.ready()"
        )
    return _service_instance
```

---

## 6. Pydantic Models for Tools (`models/weaviate_tool_models.py`)

```python
"""Weaviate Tool I/O Models - Pydantic models for LLM tools."""

from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List, Optional, Literal
from enum import Enum


# === Enums for Input Validation ===

class SourceType(str, Enum):
    """Valid source types for documents."""
    RCA = "RCA"
    QA_DOC = "QA_DOC"
    TEST_CASE = "TEST_CASE"
    DEFECT_PATTERN = "DEFECT_PATTERN"
    CONFLUENCE_PAGE = "CONFLUENCE_PAGE"
    JIRA_ISSUE = "JIRA_ISSUE"
    CUSTOM = "CUSTOM"


class PropertyDataType(str, Enum):
    """Valid Weaviate property data types."""
    TEXT = "TEXT"
    INT = "INT"
    NUMBER = "NUMBER"
    BOOLEAN = "BOOLEAN"
    DATE = "DATE"
    UUID = "UUID"
    BLOB = "BLOB"


# === Input Models ===

class PropertyDefinition(BaseModel):
    """
    Property definition for collection creation.
    
    Attributes:
        name: Property name (alphanumeric, no spaces)
        data_type: Weaviate data type
        vectorize: Whether to vectorize this property for semantic search
        description: Optional human-readable description
    """
    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Property name (alphanumeric, no spaces)",
    )
    data_type: PropertyDataType = Field(
        default=PropertyDataType.TEXT,
        description="Data type: TEXT, INT, NUMBER, BOOLEAN, DATE, UUID, BLOB",
    )
    vectorize: bool = Field(
        default=True,
        description="Whether to vectorize this property for semantic search",
    )
    description: Optional[str] = Field(
        None,
        max_length=500,
        description="Optional property description",
    )
    
    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate property name format."""
        if not v.replace("_", "").isalnum():
            raise ValueError("Property name must be alphanumeric (underscores allowed)")
        if v[0].isdigit():
            raise ValueError("Property name cannot start with a digit")
        return v


class CreateCollectionInput(BaseModel):
    """
    Input for create_collection tool.
    
    Attributes:
        collection_name: Name of collection to create (must start with uppercase)
        properties: List of property definitions for the schema
        description: Optional collection description
    """
    collection_name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Name of the collection to create (must start with uppercase)",
    )
    properties: List[PropertyDefinition] = Field(
        ...,
        min_length=1,
        max_length=50,
        description="List of property definitions for the schema",
    )
    description: Optional[str] = Field(
        None,
        max_length=500,
        description="Optional collection description",
    )
    
    @field_validator("collection_name")
    @classmethod
    def validate_collection_name(cls, v: str) -> str:
        """Validate collection name format."""
        if not v[0].isupper():
            raise ValueError("Collection name must start with uppercase letter")
        if not v.isalnum():
            raise ValueError("Collection name must be alphanumeric")
        return v
    
    @model_validator(mode="after")
    def validate_properties(self):
        """Ensure at least one TEXT property for vectorization."""
        text_props = [p for p in self.properties if p.data_type == PropertyDataType.TEXT]
        if not text_props:
            raise ValueError("At least one TEXT property is required for vectorization")
        return self


class InsertDocumentInput(BaseModel):
    """
    Input for insert_document tool.
    
    Attributes:
        title: Document title (required, vectorized)
        content: Document content (required, vectorized)
        source_type: Source type identifier
        source_id: Unique source identifier
        collection_name: Target collection name
        metadata: Optional JSON metadata string
    """
    title: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Document title (will be vectorized)",
    )
    content: str = Field(
        ...,
        min_length=1,
        max_length=50000,
        description="Document content (will be vectorized for semantic search)",
    )
    source_type: SourceType = Field(
        ...,
        description="Source type: RCA, QA_DOC, TEST_CASE, DEFECT_PATTERN, etc.",
    )
    source_id: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Source identifier (e.g., JIRA-123, confluence-page-id)",
    )
    collection_name: str = Field(
        default="QADocuments",
        description="Target collection name",
    )
    metadata: Optional[str] = Field(
        None,
        max_length=10000,
        description="Additional JSON metadata string",
    )
    
    @field_validator("metadata")
    @classmethod
    def validate_metadata_json(cls, v: Optional[str]) -> Optional[str]:
        """Validate metadata is valid JSON if provided."""
        if v is not None:
            import json
            try:
                json.loads(v)
            except json.JSONDecodeError:
                raise ValueError("Metadata must be a valid JSON string")
        return v


class BatchDocumentInput(BaseModel):
    """
    Single document for batch insertion.
    
    Attributes:
        title: Document title
        content: Document content
        source_type: Source type identifier
        source_id: Unique source identifier
        metadata: Optional JSON metadata
    """
    title: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., min_length=1, max_length=50000)
    source_type: SourceType = Field(...)
    source_id: str = Field(..., min_length=1, max_length=200)
    metadata: Optional[str] = Field(None, max_length=10000)


class BatchInsertInput(BaseModel):
    """
    Input for batch_insert tool.
    
    Attributes:
        collection_name: Target collection name
        documents: List of documents to insert
    """
    collection_name: str = Field(
        default="QADocuments",
        description="Target collection",
    )
    documents: List[BatchDocumentInput] = Field(
        ...,
        min_length=1,
        max_length=500,
        description="List of documents to insert (max 500)",
    )


# === Output Models ===

class FailedDocumentInfo(BaseModel):
    """
    Information about a failed document insertion.
    
    Attributes:
        index: Document index in batch
        error_message: Error description
        document_id: Source document identifier if available
    """
    index: int = Field(..., ge=0, description="Document index in batch")
    error_message: str = Field(..., description="Error description")
    document_id: Optional[str] = Field(None, description="Source document identifier")


class CreateCollectionResult(BaseModel):
    """
    Result of create_collection tool.
    
    Attributes:
        success: Whether operation succeeded
        collection_name: Name of the collection
        created: True if newly created, False if already existed
        property_count: Number of properties in schema
        error_message: Error description if failed
    """
    success: bool = Field(..., description="Whether collection was created successfully")
    collection_name: str = Field(..., description="Name of the collection")
    created: bool = Field(..., description="True if created, False if already existed")
    property_count: int = Field(0, ge=0, description="Number of properties in schema")
    error_message: Optional[str] = Field(None, description="Error message if failed")


class InsertDocumentResult(BaseModel):
    """
    Result of insert_document tool.
    
    Attributes:
        success: Whether insertion succeeded
        uuid: Weaviate UUID of inserted document
        collection_name: Target collection name
        operation_time_ms: Operation duration in milliseconds
        error_message: Error description if failed
    """
    success: bool = Field(..., description="Whether insert succeeded")
    uuid: Optional[str] = Field(None, description="UUID of inserted document")
    collection_name: str = Field(..., description="Target collection")
    operation_time_ms: Optional[float] = Field(
        None,
        ge=0,
        description="Operation duration in milliseconds",
    )
    error_message: Optional[str] = Field(None, description="Error message if failed")


class BatchInsertResult(BaseModel):
    """
    Result of batch_insert tool.
    
    Attributes:
        success: Whether all insertions succeeded
        inserted_count: Number of successfully inserted documents
        failed_count: Number of failed insertions
        collection_name: Target collection name
        failed_documents: List of failed document details (max 10)
        operation_time_ms: Total operation duration
        error_message: General error message if batch failed
    """
    success: bool = Field(..., description="Whether all inserts succeeded")
    inserted_count: int = Field(0, ge=0, description="Number of documents inserted")
    failed_count: int = Field(0, ge=0, description="Number of failed inserts")
    collection_name: str = Field(..., description="Target collection")
    failed_documents: List[FailedDocumentInfo] = Field(
        default_factory=list,
        description="List of failed document details (max 10 shown)",
    )
    operation_time_ms: Optional[float] = Field(
        None,
        ge=0,
        description="Total operation duration in milliseconds",
    )
    error_message: Optional[str] = Field(None, description="Error message if batch failed")
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage."""
        total = self.inserted_count + self.failed_count
        if total == 0:
            return 0.0
        return (self.inserted_count / total) * 100.0
```

---

## 7. LLM Tools Implementation

### 7.1 Create Collection Tool (`tools/create_collection_tool.py`)

```python
"""Create Collection Tool - Dynamic collection creation for LLM agents."""

from typing import List
from agents import function_tool

from qm_app.services.storage.weaviate.weaviate_service import get_weaviate_service
from qm_app.services.storage.weaviate.models import PropertyConfig, WeaviateDataType
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    CreateCollectionInput,
    CreateCollectionResult,
    PropertyDefinition,
)
from qm_app.utils.logger import app_logger as logger


def _convert_to_property_configs(properties: List[PropertyDefinition]) -> List[PropertyConfig]:
    """
    Convert PropertyDefinition Pydantic models to PropertyConfig dataclasses.
    
    Args:
        properties: List of PropertyDefinition from tool input
        
    Returns:
        List of PropertyConfig for service layer
    """
    return [
        PropertyConfig(
            name=p.name,
            data_type=WeaviateDataType(p.data_type.value),
            vectorize=p.vectorize,
            description=p.description,
        )
        for p in properties
    ]


async def create_collection(input_data: CreateCollectionInput) -> CreateCollectionResult:
    """
    Create a new Weaviate collection with custom schema.
    
    Use this tool when you need to create a new collection for storing
    specific types of documents (e.g., RCA reports, test documentation).
    
    Args:
        input_data: CreateCollectionInput with collection name and properties
    
    Returns:
        CreateCollectionResult with success status and metadata
        
    Example:
        >>> from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
        ...     CreateCollectionInput, PropertyDefinition, PropertyDataType
        ... )
        >>> input_data = CreateCollectionInput(
        ...     collection_name="RCAReports",
        ...     properties=[
        ...         PropertyDefinition(name="title", data_type=PropertyDataType.TEXT, vectorize=True),
        ...         PropertyDefinition(name="analysis", data_type=PropertyDataType.TEXT, vectorize=True),
        ...         PropertyDefinition(name="severity", data_type=PropertyDataType.TEXT, vectorize=False),
        ...     ]
        ... )
        >>> result = await create_collection(input_data)
    """
    try:
        service = get_weaviate_service()
        property_configs = _convert_to_property_configs(input_data.properties)
        
        created = await service.create_collection(
            input_data.collection_name,
            property_configs,
        )
        
        return CreateCollectionResult(
            success=True,
            collection_name=input_data.collection_name,
            created=created,
            property_count=len(input_data.properties),
            error_message=None,
        )
    except ValueError as e:
        # Validation errors
        logger.warning(f"Collection validation failed: {e}")
        return CreateCollectionResult(
            success=False,
            collection_name=input_data.collection_name,
            created=False,
            property_count=0,
            error_message=str(e),
        )
    except Exception as e:
        logger.error(f"Create collection failed: {e}", exc_info=True)
        return CreateCollectionResult(
            success=False,
            collection_name=input_data.collection_name,
            created=False,
            property_count=0,
            error_message=str(e),
        )


# Decorated tool for OpenAI Agent SDK
create_collection_tool = function_tool(create_collection)

__all__ = ["create_collection", "create_collection_tool"]
```

### 7.2 Insert Document Tool (`tools/insert_document_tool.py`)

```python
"""Insert Document Tool - Single document insertion for LLM agents."""

from agents import function_tool

from qm_app.services.storage.weaviate.weaviate_service import get_weaviate_service
from qm_app.services.storage.weaviate.models.weaviate_service_models import DocumentProperties
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    InsertDocumentInput,
    InsertDocumentResult,
)
from qm_app.utils.logger import app_logger as logger


def _convert_to_document_properties(input_data: InsertDocumentInput) -> DocumentProperties:
    """
    Convert InsertDocumentInput to DocumentProperties.
    
    Args:
        input_data: Pydantic input model from tool
        
    Returns:
        DocumentProperties dataclass for service layer
    """
    return DocumentProperties(
        title=input_data.title,
        content=input_data.content,
        source_type=input_data.source_type.value,
        source_id=input_data.source_id,
        metadata=input_data.metadata or "",
    )


async def insert_document(input_data: InsertDocumentInput) -> InsertDocumentResult:
    """
    Insert a document into a Weaviate collection.
    
    Use this tool to store QA documentation, RCA analysis results,
    or other knowledge base content for semantic search.
    
    Args:
        input_data: InsertDocumentInput with document properties
    
    Returns:
        InsertDocumentResult with success status and document UUID
        
    Example:
        >>> from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
        ...     InsertDocumentInput, SourceType
        ... )
        >>> input_data = InsertDocumentInput(
        ...     title="RCA: Dashboard Loading Issue",
        ...     content="Root cause analysis found memory leak...",
        ...     source_type=SourceType.RCA,
        ...     source_id="BCDA-1234",
        ...     collection_name="QADocuments",
        ...     metadata='{"severity": "high"}',
        ... )
        >>> result = await insert_document(input_data)
    """
    try:
        service = get_weaviate_service()
        
        # Ensure collection exists
        if not await service.collection_exists(input_data.collection_name):
            if input_data.collection_name == "QADocuments":
                await service.ensure_default_collection()
            else:
                return InsertDocumentResult(
                    success=False,
                    collection_name=input_data.collection_name,
                    error_message=f"Collection '{input_data.collection_name}' does not exist",
                )
        
        document_props = _convert_to_document_properties(input_data)
        result = await service.insert_document(input_data.collection_name, document_props)
        
        return InsertDocumentResult(
            success=result.success,
            uuid=result.uuid,
            collection_name=input_data.collection_name,
            operation_time_ms=result.operation_time_ms,
            error_message=result.error_message,
        )
    except Exception as e:
        logger.error(f"Insert document failed: {e}", exc_info=True)
        return InsertDocumentResult(
            success=False,
            collection_name=input_data.collection_name,
            error_message=str(e),
        )


# Decorated tool for OpenAI Agent SDK
insert_document_tool = function_tool(insert_document)

__all__ = ["insert_document", "insert_document_tool"]
```

### 7.3 Batch Insert Tool (`tools/batch_insert_tool.py`)

```python
"""Batch Insert Tool - Bulk document insertion for LLM agents."""

from typing import List
from agents import function_tool

from qm_app.services.storage.weaviate.weaviate_service import get_weaviate_service
from qm_app.services.storage.weaviate.models.weaviate_service_models import DocumentProperties
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    BatchInsertInput,
    BatchInsertResult,
    BatchDocumentInput,
    FailedDocumentInfo,
)
from qm_app.utils.logger import app_logger as logger


def _convert_to_document_properties_list(
    documents: List[BatchDocumentInput],
) -> List[DocumentProperties]:
    """
    Convert list of BatchDocumentInput to DocumentProperties.
    
    Args:
        documents: List of Pydantic input models
        
    Returns:
        List of DocumentProperties dataclasses
    """
    return [
        DocumentProperties(
            title=doc.title,
            content=doc.content,
            source_type=doc.source_type.value,
            source_id=doc.source_id,
            metadata=doc.metadata or "",
        )
        for doc in documents
    ]


def _convert_failed_documents(
    service_result,
) -> List[FailedDocumentInfo]:
    """
    Convert service layer failed documents to tool output model.
    
    Args:
        service_result: BatchInsertResult from service layer
        
    Returns:
        List of FailedDocumentInfo for tool output
    """
    return [
        FailedDocumentInfo(
            index=failed.index,
            error_message=failed.error_message,
            document_id=failed.document_id,
        )
        for failed in service_result.failed_documents
    ]


async def batch_insert_documents(input_data: BatchInsertInput) -> BatchInsertResult:
    """
    Batch insert multiple documents into a Weaviate collection.
    
    Use this tool for bulk ingestion of QA documents, RCA reports,
    or other knowledge base content. More efficient than individual inserts.
    
    Args:
        input_data: BatchInsertInput with collection name and documents
    
    Returns:
        BatchInsertResult with insert counts and any failures
        
    Example:
        >>> from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
        ...     BatchInsertInput, BatchDocumentInput, SourceType
        ... )
        >>> input_data = BatchInsertInput(
        ...     collection_name="QADocuments",
        ...     documents=[
        ...         BatchDocumentInput(
        ...             title="Test Case 1",
        ...             content="Login flow test scenarios...",
        ...             source_type=SourceType.TEST_CASE,
        ...             source_id="TC-001",
        ...         ),
        ...         BatchDocumentInput(
        ...             title="Test Case 2",
        ...             content="Logout flow test scenarios...",
        ...             source_type=SourceType.TEST_CASE,
        ...             source_id="TC-002",
        ...         ),
        ...     ]
        ... )
        >>> result = await batch_insert_documents(input_data)
    """
    try:
        service = get_weaviate_service()
        
        # Ensure collection exists
        if not await service.collection_exists(input_data.collection_name):
            if input_data.collection_name == "QADocuments":
                await service.ensure_default_collection()
            else:
                return BatchInsertResult(
                    success=False,
                    collection_name=input_data.collection_name,
                    error_message=f"Collection '{input_data.collection_name}' does not exist",
                )
        
        document_props_list = _convert_to_document_properties_list(input_data.documents)
        service_result = await service.batch_insert_documents(
            input_data.collection_name,
            document_props_list,
        )
        
        return BatchInsertResult(
            success=service_result.success,
            inserted_count=service_result.inserted_count,
            failed_count=service_result.failed_count,
            collection_name=input_data.collection_name,
            failed_documents=_convert_failed_documents(service_result),
            operation_time_ms=service_result.operation_time_ms,
            error_message=service_result.error_message,
        )
    except Exception as e:
        logger.error(f"Batch insert failed: {e}", exc_info=True)
        return BatchInsertResult(
            success=False,
            collection_name=input_data.collection_name,
            error_message=str(e),
        )


# Decorated tool for OpenAI Agent SDK
batch_insert_documents_tool = function_tool(batch_insert_documents)

__all__ = ["batch_insert_documents", "batch_insert_documents_tool"]
```

---

## 8. Test Strategy

### 8.1 Model Validation Tests (`tests/test_weaviate_models.py`)

```python
"""Test model validation and type safety."""

import pytest
from pydantic import ValidationError

from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    PropertyDefinition,
    PropertyDataType,
    CreateCollectionInput,
    InsertDocumentInput,
    BatchInsertInput,
    BatchDocumentInput,
    SourceType,
)


class TestPropertyDefinition:
    """Test PropertyDefinition validation."""
    
    def test_valid_property(self):
        """Happy: Valid property definition."""
        prop = PropertyDefinition(
            name="test_field",
            data_type=PropertyDataType.TEXT,
            vectorize=True,
            description="Test field",
        )
        assert prop.name == "test_field"
        assert prop.data_type == PropertyDataType.TEXT
    
    def test_invalid_name_with_spaces(self):
        """Negative: Property name cannot contain spaces."""
        with pytest.raises(ValidationError) as exc_info:
            PropertyDefinition(name="test field", data_type=PropertyDataType.TEXT)
        assert "alphanumeric" in str(exc_info.value)
    
    def test_invalid_name_starts_with_digit(self):
        """Negative: Property name cannot start with digit."""
        with pytest.raises(ValidationError):
            PropertyDefinition(name="1test", data_type=PropertyDataType.TEXT)
    
    def test_valid_name_with_underscore(self):
        """Edge: Underscores are allowed in property names."""
        prop = PropertyDefinition(name="test_field_name", data_type=PropertyDataType.TEXT)
        assert prop.name == "test_field_name"


class TestCreateCollectionInput:
    """Test CreateCollectionInput validation."""
    
    def test_valid_collection_input(self):
        """Happy: Valid collection creation input."""
        input_data = CreateCollectionInput(
            collection_name="TestCollection",
            properties=[
                PropertyDefinition(name="title", data_type=PropertyDataType.TEXT),
                PropertyDefinition(name="content", data_type=PropertyDataType.TEXT),
            ]
        )
        assert input_data.collection_name == "TestCollection"
        assert len(input_data.properties) == 2
    
    def test_collection_name_must_start_uppercase(self):
        """Negative: Collection name must start with uppercase."""
        with pytest.raises(ValidationError) as exc_info:
            CreateCollectionInput(
                collection_name="testCollection",
                properties=[PropertyDefinition(name="field", data_type=PropertyDataType.TEXT)]
            )
        assert "uppercase" in str(exc_info.value)
    
    def test_collection_name_too_short(self):
        """Negative: Collection name must be at least 2 characters."""
        with pytest.raises(ValidationError):
            CreateCollectionInput(
                collection_name="T",
                properties=[PropertyDefinition(name="field", data_type=PropertyDataType.TEXT)]
            )
    
    def test_requires_at_least_one_text_property(self):
        """Negative: Must have at least one TEXT property for vectorization."""
        with pytest.raises(ValidationError) as exc_info:
            CreateCollectionInput(
                collection_name="TestCollection",
                properties=[
                    PropertyDefinition(name="count", data_type=PropertyDataType.INT),
                ]
            )
        assert "TEXT property" in str(exc_info.value)


class TestInsertDocumentInput:
    """Test InsertDocumentInput validation."""
    
    def test_valid_document_input(self):
        """Happy: Valid document insert input."""
        input_data = InsertDocumentInput(
            title="Test Document",
            content="Document content",
            source_type=SourceType.TEST_CASE,
            source_id="TC-001",
            metadata='{"key": "value"}',
        )
        assert input_data.title == "Test Document"
        assert input_data.source_type == SourceType.TEST_CASE
    
    def test_invalid_json_metadata(self):
        """Negative: Metadata must be valid JSON."""
        with pytest.raises(ValidationError) as exc_info:
            InsertDocumentInput(
                title="Test",
                content="Content",
                source_type=SourceType.RCA,
                source_id="RCA-001",
                metadata="invalid json",
            )
        assert "JSON" in str(exc_info.value)
    
    def test_content_length_limits(self):
        """Edge: Content has maximum length."""
        with pytest.raises(ValidationError):
            InsertDocumentInput(
                title="Test",
                content="x" * 60000,  # Exceeds 50000 limit
                source_type=SourceType.RCA,
                source_id="RCA-001",
            )


class TestBatchInsertInput:
    """Test BatchInsertInput validation."""
    
    def test_valid_batch_input(self):
        """Happy: Valid batch insert input."""
        input_data = BatchInsertInput(
            collection_name="TestCollection",
            documents=[
                BatchDocumentInput(
                    title="Doc 1",
                    content="Content 1",
                    source_type=SourceType.TEST_CASE,
                    source_id="TC-001",
                ),
                BatchDocumentInput(
                    title="Doc 2",
                    content="Content 2",
                    source_type=SourceType.RCA,
                    source_id="RCA-001",
                ),
            ]
        )
        assert len(input_data.documents) == 2
    
    def test_batch_size_limit(self):
        """Negative: Batch size cannot exceed 500."""
        with pytest.raises(ValidationError):
            BatchInsertInput(
                documents=[
                    BatchDocumentInput(
                        title=f"Doc {i}",
                        content=f"Content {i}",
                        source_type=SourceType.TEST_CASE,
                        source_id=f"TC-{i:03d}",
                    )
                    for i in range(501)
                ]
            )
    
    def test_empty_batch_not_allowed(self):
        """Negative: Batch cannot be empty."""
        with pytest.raises(ValidationError):
            BatchInsertInput(documents=[])
```

### 8.2 Async Service Unit Tests (`tests/test_weaviate_service.py`)

**All service tests use `pytest-asyncio` and `async def` to test async methods:**

| Test Case | Type | Description | Input Types | Output Types |
|-----------|------|-------------|-------------|--------------|
| `test_config_loads_from_yaml` | Happy | Config loads correctly | N/A | `WeaviateConfig` |
| `test_config_extracts_host_port` | Happy | URL parsing works | N/A | `ConnectionConfig` |
| `test_async_connect_success` | Happy | Async connection established | N/A | `WeaviateAsyncClient` |
| `test_async_connect_failure` | Negative | Handle async connection failure | N/A | `bool` (False) |
| `test_async_create_collection_new` | Happy | Async collection created | `List[PropertyConfig]` | `bool` (True) |
| `test_async_create_collection_exists` | Edge | Returns False if exists | `List[PropertyConfig]` | `bool` (False) |
| `test_async_get_collection_info` | Happy | Get collection metadata async | `str` | `CollectionInfo` |
| `test_async_insert_document_success` | Happy | Async document insertion | `DocumentProperties` | `InsertResult` |
| `test_async_insert_missing_collection` | Negative | Error for missing collection | `DocumentProperties` | `InsertResult` (failed) |
| `test_async_batch_insert_success` | Happy | Async batch completes | `List[DocumentProperties]` | `BatchInsertResult` |
| `test_async_batch_partial_failure` | Edge | Some docs fail async | `List[DocumentProperties]` | `BatchInsertResult` (partial) |
| `test_async_batch_exceeds_max_errors` | Edge | Stops on errors async | `List[DocumentProperties]` | `BatchInsertResult` (failed) |
| `test_async_singleton_concurrency` | Edge | Singleton safe with async tasks | N/A | Single instance |
| `test_async_context_manager` | Happy | Async context manager works | N/A | Connected service |

### 8.3 Async Tool Tests (`tests/test_weaviate_tools.py`)

**All tool tests use `pytest-asyncio` and `async def` to test async tool functions:**

| Test Case | Type | Description | Input Types | Output Types |
|-----------|------|-------------|-------------|--------------|
| `test_config_loads_from_yaml` | Happy | Config loads correctly | N/A | `WeaviateConfig` |
| `test_config_extracts_host_port` | Happy | URL parsing works | N/A | `ConnectionConfig` |
| `test_connect_success` | Happy | Connection established | N/A | `WeaviateClient` |
| `test_connect_unhealthy_server` | Negative | Handle connection failure | N/A | `bool` (False) |
| `test_create_collection_new` | Happy | Collection created | `List[PropertyConfig]` | `bool` (True) |
| `test_create_collection_exists` | Edge | Returns False if exists | `List[PropertyConfig]` | `bool` (False) |
| `test_get_collection_info` | Happy | Get collection metadata | `str` | `CollectionInfo` |
| `test_insert_document_success` | Happy | Document inserted | `DocumentProperties` | `InsertResult` |
| `test_insert_missing_collection` | Negative | Error for missing collection | `DocumentProperties` | `InsertResult` (failed) |
| `test_batch_insert_success` | Happy | Batch completes | `List[DocumentProperties]` | `BatchInsertResult` |
| `test_batch_insert_partial_failure` | Edge | Some docs fail | `List[DocumentProperties]` | `BatchInsertResult` (partial) |
| `test_batch_exceeds_max_errors` | Edge | Stops on errors | `List[DocumentProperties]` | `BatchInsertResult` (failed) |

### 10.3 Tool Tests (`tests/test_weaviate_tools.py`)

| Test Case | Type | Description | Input Model | Output Model |
|-----------|------|-------------|-------------|--------------|
| `test_create_collection_tool_valid` | Happy | Creates collection | `CreateCollectionInput` | `CreateCollectionResult` |
| `test_create_collection_invalid_name` | Negative | Validation error | `CreateCollectionInput` (invalid) | `CreateCollectionResult` (failed) |
| `test_insert_tool_default_collection` | Happy | Uses QADocuments | `InsertDocumentInput` | `InsertDocumentResult` |
| `test_insert_tool_auto_creates_default` | Edge | Creates if missing | `InsertDocumentInput` | `InsertDocumentResult` |
| `test_insert_tool_invalid_metadata` | Negative | Rejects invalid JSON | `InsertDocumentInput` (bad JSON) | Validation error |
| `test_batch_tool_empty_list` | Negative | Validation error | `BatchInsertInput` (empty) | Validation error |
| `test_batch_tool_exceeds_max` | Negative | Size limit error | `BatchInsertInput` (>500) | Validation error |
| `test_batch_tool_success_rate` | Happy | Calculate success rate | `BatchInsertInput` | `BatchInsertResult.success_rate` |

### 8.4 Async Integration Tests

```python
"""Integration tests with type-safe workflows."""

import pytest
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


@pytest.mark.asyncio
async def test_end_to_end_workflow():
    """Test complete workflow with type safety."""
    # 1. Create collection
    collection_input = CreateCollectionInput(
        collection_name="IntegrationTest",
        properties=[
            PropertyDefinition(name="title", data_type=PropertyDataType.TEXT),
            PropertyDefinition(name="content", data_type=PropertyDataType.TEXT),
            PropertyDefinition(name="category", data_type=PropertyDataType.TEXT, vectorize=False),
        ]
    )
    
    create_result = await create_collection(collection_input)
    assert create_result.success
    assert create_result.property_count == 3
    
    # 2. Insert single document
    insert_input = InsertDocumentInput(
        title="Test Document",
        content="Test content for integration",
        source_type=SourceType.TEST_CASE,
        source_id="INT-001",
        collection_name="IntegrationTest",
    )
    
    insert_result = await insert_document(insert_input)
    assert insert_result.success
    assert insert_result.uuid is not None
    assert insert_result.operation_time_ms > 0
    
    # 3. Batch insert
    batch_input = BatchInsertInput(
        collection_name="IntegrationTest",
        documents=[
            BatchDocumentInput(
                title=f"Batch Doc {i}",
                content=f"Batch content {i}",
                source_type=SourceType.QA_DOC,
                source_id=f"INT-{i:03d}",
            )
            for i in range(10)
        ]
    )
    
    batch_result = await batch_insert_documents(batch_input)
    assert batch_result.success
    assert batch_result.inserted_count == 10
    assert batch_result.failed_count == 0
    assert batch_result.success_rate == 100.0
```

---

## 9. Integration Example

### 9.1 Example: Store RCA Analysis Result

```python
"""Example: Store a single RCA analysis result."""

from qm_app.services.storage.weaviate.tools import insert_document_tool
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    InsertDocumentInput,
    SourceType,
)

# Create strongly-typed input
input_data = InsertDocumentInput(
    title="RCA: Dashboard Loading Performance Issue",
    content="""
    Root cause analysis found memory leak in chart rendering component.
    
    ## Issue Description
    Dashboard loading time increased from 2s to 15s after v3.2.0 release.
    
    ## Root Cause
    Chart component was creating new event listeners on every re-render
    without cleaning up previous listeners, causing memory accumulation.
    
    ## Solution
    Implemented cleanup in useEffect hook and memoized chart data.
    
    ## Impact
    Performance restored to 2s load time. Memory usage reduced by 60%.
    """,
    source_type=SourceType.RCA,
    source_id="BCDA-1234",
    collection_name="QADocuments",
    metadata='{"severity": "high", "component": "visualization", "resolution_time_hours": 8}',
)

# Insert document
result = await insert_document(input_data)

if result.success:
    print(f"✓ Document inserted with UUID: {result.uuid}")
    print(f"  Operation time: {result.operation_time_ms:.2f}ms")
else:
    print(f"✗ Insert failed: {result.error_message}")
```

### 9.2 Example: Batch Store Test Documentation

```python
"""Example: Batch insert multiple test case documents."""

from qm_app.services.storage.weaviate.tools import batch_insert_documents
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    BatchInsertInput,
    BatchDocumentInput,
    SourceType,
)

# Create strongly-typed batch input
batch_input = BatchInsertInput(
    collection_name="QADocuments",
    documents=[
        BatchDocumentInput(
            title="Login Flow Test Cases",
            content="""
            Test scenarios for SSO authentication and login flow.
            
            ## Test Cases
            1. TC-001: Valid credentials login
            2. TC-002: Invalid credentials handling
            3. TC-003: SSO redirect flow
            4. TC-004: Session timeout handling
            5. TC-005: Multi-factor authentication
            """,
            source_type=SourceType.TEST_CASE,
            source_id="TC-LOGIN-001",
            metadata='{"module": "authentication", "priority": "high", "test_count": 5}',
        ),
        BatchDocumentInput(
            title="Logout Flow Test Cases",
            content="""
            Test scenarios for user logout and session cleanup.
            
            ## Test Cases
            1. TC-101: Standard logout flow
            2. TC-102: Logout with unsaved changes
            3. TC-103: Session cleanup verification
            4. TC-104: Multiple device logout
            """,
            source_type=SourceType.TEST_CASE,
            source_id="TC-LOGOUT-001",
            metadata='{"module": "authentication", "priority": "medium", "test_count": 4}',
        ),
        BatchDocumentInput(
            title="API Error Handling Test Cases",
            content="""
            Test scenarios for API error responses and edge cases.
            
            ## Test Cases
            1. TC-201: 404 Not Found handling
            2. TC-202: 500 Server Error recovery
            3. TC-203: Network timeout handling
            4. TC-204: Rate limiting response
            5. TC-205: Malformed JSON response
            """,
            source_type=SourceType.TEST_CASE,
            source_id="TC-API-001",
            metadata='{"module": "api", "priority": "high", "test_count": 5}',
        ),
    ]
)

# Batch insert documents
result = await batch_insert_documents(batch_input)

print(f"Batch Insert Results:")
print(f"  ✓ Inserted: {result.inserted_count}")
print(f"  ✗ Failed: {result.failed_count}")
print(f"  Success Rate: {result.success_rate:.1f}%")
print(f"  Operation Time: {result.operation_time_ms:.2f}ms")

if result.failed_count > 0:
    print(f"\nFailed Documents:")
    for failed in result.failed_documents:
        print(f"  - Index {failed.index}: {failed.error_message}")
```

### 9.3 Example: Create Custom Collection for Defect Patterns

```python
"""Example: Create a custom collection for defect pattern analysis."""

from qm_app.services.storage.weaviate.tools import create_collection_tool
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    CreateCollectionInput,
    PropertyDefinition,
    PropertyDataType,
)

# Create strongly-typed collection input
collection_input = CreateCollectionInput(
    collection_name="DefectPatterns",
    description="Collection for storing recurring defect patterns and analysis",
    properties=[
        PropertyDefinition(
            name="pattern_name",
            data_type=PropertyDataType.TEXT,
            vectorize=True,
            description="Name of the defect pattern",
        ),
        PropertyDefinition(
            name="description",
            data_type=PropertyDataType.TEXT,
            vectorize=True,
            description="Detailed description of the pattern",
        ),
        PropertyDefinition(
            name="symptoms",
            data_type=PropertyDataType.TEXT,
            vectorize=True,
            description="Observable symptoms and indicators",
        ),
        PropertyDefinition(
            name="root_cause",
            data_type=PropertyDataType.TEXT,
            vectorize=True,
            description="Identified root cause",
        ),
        PropertyDefinition(
            name="solution",
            data_type=PropertyDataType.TEXT,
            vectorize=True,
            description="Recommended solution or workaround",
        ),
        PropertyDefinition(
            name="severity",
            data_type=PropertyDataType.TEXT,
            vectorize=False,
            description="Severity level: critical, high, medium, low",
        ),
        PropertyDefinition(
            name="occurrence_count",
            data_type=PropertyDataType.INT,
            vectorize=False,
            description="Number of times pattern has occurred",
        ),
        PropertyDefinition(
            name="jira_tickets",
            data_type=PropertyDataType.TEXT,
            vectorize=False,
            description="Comma-separated JIRA ticket IDs",
        ),
    ]
)

# Create collection
result = await create_collection(collection_input)

if result.success:
    if result.created:
        print(f"✓ Collection '{result.collection_name}' created successfully")
        print(f"  Properties: {result.property_count}")
    else:
        print(f"ℹ Collection '{result.collection_name}' already exists")
else:
    print(f"✗ Collection creation failed: {result.error_message}")
```

### 9.4 Example: Type-Safe Workflow for Knowledge Base Ingestion

```python
"""Example: Complete workflow with type safety throughout."""

from typing import List
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    BatchInsertInput,
    BatchDocumentInput,
    SourceType,
)


class KnowledgeBaseIngestion:
    """Type-safe knowledge base ingestion workflow."""
    
    def __init__(self, collection_name: str = "QADocuments"):
        self.collection_name = collection_name
        self.documents: List[BatchDocumentInput] = []
    
    def add_rca_document(
        self,
        title: str,
        analysis: str,
        jira_key: str,
        severity: str,
    ) -> None:
        """Add RCA document with type validation."""
        doc = BatchDocumentInput(
            title=title,
            content=analysis,
            source_type=SourceType.RCA,
            source_id=jira_key,
            metadata=f'{{"severity": "{severity}", "type": "rca"}}',
        )
        self.documents.append(doc)
    
    def add_test_case(
        self,
        title: str,
        test_scenarios: str,
        test_case_id: str,
        module: str,
    ) -> None:
        """Add test case document with type validation."""
        doc = BatchDocumentInput(
            title=title,
            content=test_scenarios,
            source_type=SourceType.TEST_CASE,
            source_id=test_case_id,
            metadata=f'{{"module": "{module}", "type": "test_case"}}',
        )
        self.documents.append(doc)
    
    async def ingest_all(self) -> None:
        """Ingest all documents with full type safety."""
        if not self.documents:
            print("No documents to ingest")
            return
        
        batch_input = BatchInsertInput(
            collection_name=self.collection_name,
            documents=self.documents,
        )
        
        result = await batch_insert_documents(batch_input)
        
        print(f"Ingestion Complete:")
        print(f"  Total: {len(self.documents)} documents")
        print(f"  Inserted: {result.inserted_count}")
        print(f"  Failed: {result.failed_count}")
        print(f"  Success Rate: {result.success_rate:.1f}%")
        
        # Clear after ingestion
        self.documents.clear()


# Usage
ingestion = KnowledgeBaseIngestion()

# Add documents with type safety
ingestion.add_rca_document(
    title="Memory Leak in Chart Component",
    analysis="Detailed root cause analysis...",
    jira_key="BCDA-1234",
    severity="high",
)

ingestion.add_test_case(
    title="Login Flow Tests",
    test_scenarios="Complete login test scenarios...",
    test_case_id="TC-001",
    module="authentication",
)

# Type-safe ingestion
await ingestion.ingest_all()
```

---

## 10. Verification Checklist

### 10.1 Functionality Verification
- [ ] Weaviate service connects to `WEAVIATE_URL`
- [ ] Default `QADocuments` collection created with correct schema
- [ ] Insert tool stores document with all required properties
- [ ] Batch insert handles 100+ documents efficiently
- [ ] Circuit breaker activates on connection failures
- [ ] Logging captures all operations with proper context

### 10.2 Type Safety Verification
- [ ] All Pydantic models have field validators
- [ ] Service methods use dataclass parameters (not dicts)
- [ ] No `List[Dict[str, Any]]` or `Dict` in method signatures
- [ ] Enums used for all categorical values
- [ ] Tool input validation catches invalid data before service layer
- [ ] Output models include all relevant metadata (timing, counts, errors)

### 10.3 Model Validation Checklist
- [ ] `PropertyDefinition`: Name validation (alphanumeric + underscore)
- [ ] `CreateCollectionInput`: Collection name starts with uppercase
- [ ] `CreateCollectionInput`: At least one TEXT property for vectorization
- [ ] `InsertDocumentInput`: Metadata is valid JSON if provided
- [ ] `InsertDocumentInput`: Title and content within length limits
- [ ] `BatchInsertInput`: Document count between 1 and 500
- [ ] `BatchDocumentInput`: All required fields present

### 10.4 Integration Testing
- [ ] End-to-end workflow with type-safe models works
- [ ] Invalid input rejected with clear error messages
- [ ] Service-to-tool model conversion is correct
- [ ] All tool outputs serialize to JSON properly
- [ ] Performance metrics (operation_time_ms) are captured

### 10.5 Code Quality
- [ ] No type: ignore comments needed
- [ ] MyPy passes with strict mode
- [ ] All dataclasses are frozen (immutable)
- [ ] Pydantic models have proper field descriptions
- [ ] Tool docstrings include example usage with types

---

## 11. Next Steps

### Phase 1: Model Foundation
1. **Create configuration models** - `models/weaviate_config.py`
   - Implement all dataclasses (frozen)
   - Define enums for type safety
   - Add property methods for derived values

2. **Create service models** - `models/weaviate_service_models.py`
   - Implement result dataclasses
   - Define document properties structure
   - Add utility methods (e.g., `to_dict()`)

3. **Create tool models** - `models/weaviate_tool_models.py`
   - Implement Pydantic input models with validators
   - Implement Pydantic output models
   - Add field-level and model-level validation

### Phase 2: Service Implementation
4. **Create config file** - `config/weaviate_config.yaml`
   - Define default collection schema
   - Configure batch settings
   - Set embedding provider options

5. **Implement core service** - `weaviate_service.py`
   - Connection management with context manager
   - Collection CRUD operations
   - Document insert operations
   - Use typed method signatures throughout

### Phase 3: Tool Implementation
6. **Implement LLM tools** - `tools/*.py`
   - Create collection tool with validation
   - Insert document tool with type conversion
   - Batch insert tool with error handling

### Phase 4: Testing
7. **Write model tests** - `tests/test_weaviate_models.py`
   - Test Pydantic validation logic
   - Test invalid inputs
   - Test edge cases

8. **Write service tests** - `tests/test_weaviate_service.py`
   - Unit tests with mocked Weaviate client
   - Test all service methods
   - Test error handling

9. **Write tool tests** - `tests/test_weaviate_tools.py`
   - Integration tests with real models
   - Test tool-to-service conversion
   - Test end-to-end workflows

### Phase 5: Documentation & Review
10. **Update documentation**
    - Add type annotations to all examples
    - Document validation rules
    - Create migration guide from untyped to typed

11. **Code review checklist**
    - Verify no `Dict[str, Any]` in signatures
    - Confirm all inputs validated
    - Check immutability of dataclasses
    - Validate error messages are clear

---

## 12. Type Safety Migration Guide

### Before (Untyped)
```python
# Bad: Vague types, no validation
def insert_document(
    collection: str,
    properties: Dict[str, Any]
) -> Dict[str, Any]:
    # No validation, anything can be passed
    return {"success": True, "uuid": "..."}
```

### After (Strongly Typed)
```python
# Good: Exact types, validated input
def insert_document(
    collection_name: str,
    properties: DocumentProperties,
) -> InsertResult:
    # Input is validated, output is structured
    return InsertResult(
        success=True,
        uuid="...",
        collection_name=collection_name,
        operation_time_ms=42.5,
    )
```

### Benefits of Type Safety
1. **Catch errors early** - Pydantic validation at input boundary
2. **Better IDE support** - Autocomplete for all fields
3. **Self-documenting** - Type hints explain data structure
4. **Easier refactoring** - Type checker catches breaking changes
5. **Clear contracts** - No ambiguity about data format

---

**Status:** ⏳ Enhanced Design - Ready for Implementation

---

## Appendix A: Complete Model Reference

### A.1 Configuration Models (`weaviate_config.py`)

| Model | Type | Purpose | Key Fields |
|-------|------|---------|------------|
| `WeaviateDataType` | Enum | Valid data types | TEXT, INT, NUMBER, BOOLEAN, DATE, UUID, BLOB |
| `EmbeddingProviderType` | Enum | Embedding providers | AZURE_OPENAI, OPENAI, COHERE |
| `ModelKeyType` | Enum | Azure model keys | AZURE_41, AZURE_4O |
| `PropertyConfig` | Dataclass | Property definition | name, data_type, vectorize, description |
| `SchemaConfig` | Dataclass | Collection schema | properties, description |
| `BatchConfig` | Dataclass | Batch settings | size, max_errors, retry_attempts, timeout_seconds |
| `EmbeddingConfig` | Dataclass | Embedding config | provider, model_key + properties |
| `ConnectionConfig` | Dataclass | Connection settings | host, port, grpc_port, use_ssl, timeout_seconds |
| `WeaviateConfig` | Dataclass | Complete config | default_collection, connection, schema, batch, embedding |

### A.2 Service Models (`weaviate_service_models.py`)

| Model | Type | Purpose | Key Fields |
|-------|------|---------|------------|
| `OperationStatus` | Enum | Operation status | SUCCESS, FAILED, PARTIAL |
| `DocumentProperties` | Dataclass | Document data | title, content, source_type, source_id, metadata, created_at |
| `FailedDocument` | Dataclass | Failed insert info | index, error_message, document_id |
| `InsertResult` | Dataclass | Insert result | success, collection_name, uuid, operation_time_ms, error_message |
| `BatchInsertResult` | Dataclass | Batch result | success, inserted_count, failed_count, failed_documents, operation_time_ms |
| `CollectionInfo` | Dataclass | Collection metadata | name, exists, property_count, document_count |
| `VectorConfig` | Dataclass | Vector settings | name, source_properties, resource_name, deployment_id, base_url |
| `PropertySchema` | Dataclass | Property schema | name, data_type, vectorize_property_name, description |

### A.3 Tool Models (`weaviate_tool_models.py`)

| Model | Type | Purpose | Validation |
|-------|------|---------|------------|
| `SourceType` | Enum | Document sources | RCA, QA_DOC, TEST_CASE, DEFECT_PATTERN, etc. |
| `PropertyDataType` | Enum | Property types | TEXT, INT, NUMBER, BOOLEAN, DATE, UUID, BLOB |
| `PropertyDefinition` | Pydantic | Property input | Name format, type validation |
| `CreateCollectionInput` | Pydantic | Collection creation | Name uppercase, min 1 TEXT property |
| `InsertDocumentInput` | Pydantic | Single insert | Length limits, JSON validation |
| `BatchDocumentInput` | Pydantic | Batch document | Required fields, length limits |
| `BatchInsertInput` | Pydantic | Batch insert | Min 1, max 500 documents |
| `FailedDocumentInfo` | Pydantic | Failed doc output | Index ≥ 0 |
| `CreateCollectionResult` | Pydantic | Collection result | Success status, property count |
| `InsertDocumentResult` | Pydantic | Insert result | UUID, operation time |
| `BatchInsertResult` | Pydantic | Batch result | Counts, success rate, failed docs |

### A.4 Type Conversion Matrix

| Tool Input Model | → | Service Model | → | Tool Output Model |
|------------------|---|---------------|---|-------------------|
| `PropertyDefinition` | → | `PropertyConfig` | → | N/A |
| `CreateCollectionInput` | → | `List[PropertyConfig]` | → | `CreateCollectionResult` |
| `InsertDocumentInput` | → | `DocumentProperties` | → | `InsertDocumentResult` |
| `BatchDocumentInput` | → | `DocumentProperties` | → | N/A |
| `BatchInsertInput` | → | `List[DocumentProperties]` | → | `BatchInsertResult` |

### A.5 Validation Rules Summary

| Model | Field | Validation Rule | Error Message |
|-------|-------|----------------|---------------|
| `PropertyDefinition` | name | Alphanumeric + underscore, no leading digit | "Property name must be alphanumeric" |
| `CreateCollectionInput` | collection_name | Starts with uppercase, alphanumeric | "Collection name must start with uppercase" |
| `CreateCollectionInput` | properties | At least one TEXT property | "At least one TEXT property is required" |
| `InsertDocumentInput` | content | Max 50,000 characters | Length validation |
| `InsertDocumentInput` | metadata | Valid JSON if provided | "Metadata must be a valid JSON string" |
| `BatchInsertInput` | documents | Min 1, max 500 | "Batch size exceeds maximum of 500" |

---

## Appendix B: Quick Reference Code Snippets

### B.1 Creating a Collection (Type-Safe)
```python
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    CreateCollectionInput, PropertyDefinition, PropertyDataType
)

input_data = CreateCollectionInput(
    collection_name="MyCollection",
    properties=[
        PropertyDefinition(name="title", data_type=PropertyDataType.TEXT, vectorize=True),
        PropertyDefinition(name="count", data_type=PropertyDataType.INT, vectorize=False),
    ]
)
result = await create_collection(input_data)
```

### B.2 Inserting a Document (Type-Safe)
```python
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    InsertDocumentInput, SourceType
)

input_data = InsertDocumentInput(
    title="My Document",
    content="Document content",
    source_type=SourceType.RCA,
    source_id="RCA-001",
)
result = await insert_document(input_data)
```

### B.3 Batch Insert (Type-Safe)
```python
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    BatchInsertInput, BatchDocumentInput, SourceType
)

input_data = BatchInsertInput(
    documents=[
        BatchDocumentInput(
            title=f"Doc {i}",
            content=f"Content {i}",
            source_type=SourceType.TEST_CASE,
            source_id=f"TC-{i:03d}",
        )
        for i in range(10)
    ]
)
result = await batch_insert_documents(input_data)
```
