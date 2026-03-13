# Weaviate Storage Service

A fully async, type-safe Weaviate vector database service for storing QA documentation, RCA analysis results, and other knowledge base content with semantic search capabilities.

## ✨ Features

- **🚀 Async-First Architecture**: Non-blocking I/O using `WeaviateAsyncClient`
- **🔒 Type Safety**: Comprehensive Pydantic models and dataclasses for compile-time validation
- **🎯 LLM Tools**: Ready-to-use tools for OpenAI Agent SDK
- **📦 Batch Operations**: Efficient bulk document insertion
- **🔍 Azure OpenAI Integration**: Automatic embedding generation with Azure OpenAI
- **⚡ Thread-Safe Singleton**: Eager initialization pattern prevents race conditions

## 📁 Architecture

```
qm_app/services/storage/weaviate/
├── models/
│   ├── weaviate_config.py          # Configuration dataclasses (frozen)
│   ├── weaviate_service_models.py  # Service layer models (dataclasses)
│   └── weaviate_tool_models.py     # Tool I/O models (Pydantic with validation)
├── tools/
│   ├── create_collection_tool.py   # Dynamic collection creation
│   ├── insert_document_tool.py     # Single document insertion
│   └── batch_insert_tool.py        # Batch document insertion
├── tests/
│   ├── test_weaviate_models.py     # Model validation tests
│   ├── test_weaviate_service.py    # Async service tests
│   └── test_weaviate_tools.py      # Tool integration tests
├── weaviate_service.py             # Core async service implementation
└── debug_playground_weaviate.py    # Interactive debugging sandbox
```

## 🎯 Type Safety - Three-Tier Model Architecture

### 1. Configuration Layer (`weaviate_config.py`)
- **Frozen dataclasses** for immutable configuration
- **Enums** for valid values (no magic strings)
- **Type-safe** property access

### 2. Service Layer (`weaviate_service_models.py`)
- **Dataclasses** for internal operations
- **Strongly-typed** method signatures
- **Clear data flow** with explicit types

### 3. Tool Layer (`weaviate_tool_models.py`)
- **Pydantic models** with field validation
- **Input sanitization** at boundaries
- **Rich error messages** for invalid data

## 🚀 Quick Start

### 1. Installation

Ensure you have the required dependencies:

```bash
pip install weaviate-client pydantic agents
```

### 2. Configuration

Configure Weaviate connection in Django settings:

```python
# settings.py
WEAVIATE_URL = "http://localhost:8080"

# Azure OpenAI credentials (for embeddings)
AZURE_4O_OPENAI_KEY = "your-api-key"
AZURE_4O_BASE_URL = "https://your-resource.openai.azure.com"
AZURE_EMBEDDING_MODEL = "text-embedding-3-large"
```

### 3. Initialize Service

Initialize the singleton during Django startup:

```python
# apps.py
from django.apps import AppConfig
import asyncio

class YourAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'qm_app'

    def ready(self):
        from qm_app.services.storage.weaviate import initialize_weaviate_service
        
        # Initialize async service
        asyncio.run(initialize_weaviate_service())
```

### 4. Use in LLM Tools

```python
from qm_app.services.storage.weaviate.tools import (
    create_collection_tool,
    insert_document_tool,
    batch_insert_documents_tool,
)

# Register tools with your agent
tools = [
    create_collection_tool,
    insert_document_tool,
    batch_insert_documents_tool,
]
```

## 📖 Usage Examples

### Example 1: Create a Custom Collection

```python
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    CreateCollectionInput,
    PropertyDefinition,
    PropertyDataType,
)

# Define collection schema
collection_input = CreateCollectionInput(
    collection_name="RCAReports",
    properties=[
        PropertyDefinition(
            name="title",
            data_type=PropertyDataType.TEXT,
            vectorize=True,
            description="RCA report title",
        ),
        PropertyDefinition(
            name="analysis",
            data_type=PropertyDataType.TEXT,
            vectorize=True,
            description="Root cause analysis content",
        ),
        PropertyDefinition(
            name="severity",
            data_type=PropertyDataType.TEXT,
            vectorize=False,
            description="Severity level",
        ),
    ],
)

# Create collection
result = await create_collection(collection_input)
print(f"Created: {result.created}, Properties: {result.property_count}")
```

### Example 2: Insert a Single Document

```python
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    InsertDocumentInput,
    SourceType,
)

# Insert RCA document
insert_input = InsertDocumentInput(
    title="Dashboard Loading Performance Issue",
    content="Root cause: Memory leak in visualization component...",
    source_type=SourceType.RCA,
    source_id="BCDA-12345",
    collection_name="QADocuments",
    metadata='{"severity": "high", "team": "dashboard"}',
)

result = await insert_document(insert_input)
print(f"Success: {result.success}, UUID: {result.uuid}")
```

### Example 3: Batch Insert Documents

```python
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    BatchInsertInput,
    BatchDocumentInput,
    SourceType,
)

# Batch insert test cases
batch_input = BatchInsertInput(
    collection_name="QADocuments",
    documents=[
        BatchDocumentInput(
            title=f"Test Case: Login Flow {i}",
            content=f"Automated test for login scenario {i}...",
            source_type=SourceType.TEST_CASE,
            source_id=f"TC-{i:04d}",
        )
        for i in range(50)
    ],
)

result = await batch_insert_documents(batch_input)
print(f"Inserted: {result.inserted_count}/{result.inserted_count + result.failed_count}")
print(f"Success rate: {result.success_rate:.1f}%")
```

### Example 4: Direct Service Usage

```python
from qm_app.services.storage.weaviate import get_weaviate_service
from qm_app.services.storage.weaviate.models.weaviate_service_models import DocumentProperties

# Get service instance
service = get_weaviate_service()

# Check collection exists
exists = await service.collection_exists("QADocuments")

# Insert document
doc = DocumentProperties(
    title="Performance Test Results",
    content="Load testing showed 99th percentile latency of 200ms...",
    source_type="TEST_CASE",
    source_id="PERF-001",
)

result = await service.insert_document("QADocuments", doc)
```

## 🧪 Testing

### Run All Tests

```bash
source .venv/bin/activate
pytest qm_app/services/storage/weaviate/tests/ -v
```

### Run Specific Test Suites

```bash
# Model validation tests
pytest qm_app/services/storage/weaviate/tests/test_weaviate_models.py -v

# Async service tests
pytest qm_app/services/storage/weaviate/tests/test_weaviate_service.py -v

# Tool integration tests
pytest qm_app/services/storage/weaviate/tests/test_weaviate_tools.py -v
```

### Debug Playground

The debug playground provides an interactive sandbox for manual testing:

```bash
# Test with mock (no Weaviate needed)
python qm_app/services/storage/weaviate/debug_playground_weaviate.py --mock

# Test with real Weaviate instance
python qm_app/services/storage/weaviate/debug_playground_weaviate.py --real

# Test specific operation
python qm_app/services/storage/weaviate/debug_playground_weaviate.py --real --operation insert
```

Available operations:
- `connection` - Test Weaviate connection health
- `create_collection` - Create test collection
- `insert` - Insert single document
- `batch` - Batch insert documents
- `service` - Test service layer operations

## 🔧 Configuration

### YAML Configuration (`config/weaviate_config.yaml`)

```yaml
weaviate:
  default_collection: "QADocuments"
  grpc_port: 50051
  
  batch:
    size: 100
    max_errors: 10
    retry_attempts: 3
    timeout_seconds: 300
  
  embedding:
    provider: "azure_openai"
    model_key: "AZURE_4O"  # Options: AZURE_41, AZURE_4O
```

### Environment Variables

Required in Django settings or `.env`:

```bash
WEAVIATE_URL=http://localhost:8080

# Azure OpenAI (AZURE_4O)
AZURE_4O_OPENAI_KEY=your-key
AZURE_4O_BASE_URL=https://your-resource.openai.azure.com
AZURE_EMBEDDING_MODEL=text-embedding-3-large

# Azure OpenAI (AZURE_41) - Alternative
AZURE_41_OPENAI_KEY=your-key
AZURE_41_BASE_URL=https://your-resource.openai.azure.com
AZURE_EMBEDDING_MODEL_SMALL=text-embedding-3-small
```

## 📊 Model Validation

All tool inputs are validated with Pydantic:

### Collection Name Rules
- Must start with uppercase letter
- Must be alphanumeric
- 2-100 characters

### Property Name Rules
- Alphanumeric with underscores allowed
- Cannot start with a digit
- 1-100 characters

### Document Constraints
- Title: 1-500 characters
- Content: 1-50,000 characters
- Source ID: 1-200 characters
- Metadata: Valid JSON, max 10,000 characters

### Batch Constraints
- Minimum: 1 document
- Maximum: 500 documents per batch

## ⚡ Performance Considerations

### Async Architecture Benefits
- **Non-blocking I/O**: All operations use `async/await`
- **Concurrent requests**: Service handles multiple async operations efficiently
- **Event loop friendly**: No blocking calls that degrade agent performance

### Batch vs Single Insert
- **Single insert**: Use for real-time operations (< 10 documents)
- **Batch insert**: Use for bulk ingestion (10-500 documents)
- **Batch efficiency**: ~10x faster than sequential single inserts

### Connection Management
- **Singleton pattern**: Reuses connection across requests
- **Eager initialization**: Prevents race conditions on startup
- **Connection pooling**: Weaviate client manages connection pool internally

## 🛡️ Error Handling

### Tool Layer
- Invalid input → Pydantic `ValidationError` with detailed message
- Service errors → Wrapped in result models with `error_message`

### Service Layer
- Connection failures → Logged, returns `InsertResult(success=False)`
- Batch partial failures → Returns counts and failed document details
- Collection not found → Auto-creates `QADocuments`, errors for custom collections

## 📝 Type Safety Examples

### Before (Unsafe)
```python
# ❌ Vague types, no validation
def insert_doc(props: Dict[str, Any]) -> Dict[str, str]:
    # Manual dict construction, prone to typos
    return {"success": "true", "id": props.get("id")}
```

### After (Type-Safe)
```python
# ✅ Strongly typed with validation
async def insert_document(
    input_data: InsertDocumentInput
) -> InsertDocumentResult:
    # Type checked at compile time
    # Validated at runtime
    # Auto-completed in IDE
    result = await service.insert_document(...)
    return InsertDocumentResult(success=True, uuid=result.uuid)
```

## 🎓 Best Practices

1. **Always use tool models for external input** - Leverage Pydantic validation
2. **Use service models internally** - Dataclasses are faster and type-safe
3. **Enable auto-creation only for QADocuments** - Explicit collection creation for custom schemas
4. **Limit batch size to 500** - Balance between efficiency and error handling
5. **Monitor operation_time_ms** - Track performance bottlenecks
6. **Handle partial batch failures** - Check `failed_documents` and `success_rate`

## 🔗 Integration with Agent System

```python
from agents import Agent

# Create agent with Weaviate tools
agent = Agent(
    name="qa_analyst",
    tools=[
        create_collection_tool,
        insert_document_tool,
        batch_insert_documents_tool,
    ],
)

# Agent can now store analysis results
response = await agent.run(
    "Store the RCA analysis for BCDA-12345 in the knowledge base"
)
```

## 📚 Additional Resources

- **Design Document**: `docs/WEAVIATE_SERVICE_TDD_PLAN.md`
- **Weaviate Docs**: https://weaviate.io/developers/weaviate
- **Azure OpenAI**: https://learn.microsoft.com/en-us/azure/ai-services/openai/

## 🐛 Troubleshooting

### Connection Issues
```python
# Check if Weaviate is running
curl http://localhost:8080/v1/.well-known/ready

# Test connection in playground
python debug_playground_weaviate.py
```

### Embedding Errors
```python
# Verify Azure OpenAI credentials
from django.conf import settings
print(settings.AZURE_4O_OPENAI_KEY[:10])  # Should not be empty

# Check base URL format
print(settings.AZURE_4O_BASE_URL)  # Should be https://xxx.openai.azure.com
```

### Import Errors
```python
# Ensure singleton is initialized
from qm_app.services.storage.weaviate import get_weaviate_service
service = get_weaviate_service()  # Will raise RuntimeError if not initialized
```

## 📧 Support

For issues or questions:
1. Check debug playground output
2. Review test failures for examples
3. Consult the TDD design document

---

**Status**: ✅ Ready for Production  
**Last Updated**: 2026-02-04  
**Test Coverage**: Model validation, async service operations, tool integration
