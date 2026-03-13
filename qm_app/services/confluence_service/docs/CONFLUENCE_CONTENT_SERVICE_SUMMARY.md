# Confluence Content Service - Design Summary

## Quick Overview

The **Confluence Content Service** refactors and extends the functionality from `QA_CONFLUENCE_SERVICE_DESIGN.md` into a comprehensive, production-ready service that:

1. ✅ Extracts Confluence page content
2. ✅ Analyzes images using Vision API
3. ✅ Analyzes text content using LLM with `async_cached_chain_invoke`
4. ✅ Groups all analysis results together
5. ✅ Supports both single and batch operations
6. ✅ Adheres to project conventions and best practices

## Key Design Decisions

### 1. Architecture

```
ConfluenceBaseService
    ↓
ConfluenceService
    ↓
ConfluenceContentService (NEW)
```

- **Inheritance**: Extends `ConfluenceService` for page operations
- **Composition**: Uses `LLMService`, `VisionAPIService`, `ImageConvertService`
- **Location**: `qm_app/services/confluence_service/confluence_content_service.py`

### 2. Core Functionality

#### Single Page Processing
```python
enriched_content = await service.extract_and_analyze_page_async(
    url="https://confluence.example.com/...",
    analyze_content=True,   # LLM analysis
    analyze_images=True     # Vision API analysis
)
```

#### Batch Processing
```python
enriched_pages = await service.batch_extract_and_analyze_pages_async(
    urls=[url1, url2, url3],
    max_concurrent=10,
    batch_size=50
)
```

### 3. LLM Integration (Requirement #4)

Uses `LLMService.async_cached_chain_invoke()` for content analysis:

```python
# Create LangChain chain
chain = prompt | llm | parser

# Invoke with automatic caching and retry
result = await self.llm_service.async_cached_chain_invoke(
    chain=chain,
    input_data={"title": title, "content": content},
    cache_prefix="confluence_content_analysis",
    cache_enabled=True,
    ttl=3600
)
```

**Benefits**:
- ✅ Automatic caching via Redis
- ✅ Retry logic for rate limits (429)
- ✅ Exponential backoff
- ✅ No retry on client errors (400)

### 4. Vision API Integration (Requirement #2)

Analyzes images when present:

```python
image_analysis = await self.vision_api_service.analyze_images(
    prompt="Describe this image in detail...",
    images=[base64_image],
    temperature=0.3,
    max_tokens=500
)
```

### 5. Grouped Analysis Results (Requirement #3)

All analysis results are grouped in `EnrichedConfluenceContent`:

```python
@dataclass
class EnrichedConfluenceContent:
    # Page metadata
    id: str
    title: str
    url: str
    
    # Content
    original_content: str
    text_content: str  # With image descriptions
    
    # Analysis results (GROUPED)
    images: List[ImageAnalysis]
    content_analysis: Optional[ContentAnalysis]
    
    # Metadata
    processing_timestamp: str
    cache_hit: bool
```

### 6. Single + Batch Functions (Requirement #5)

Both operation modes supported:

| Function | Purpose |
|----------|---------|
| `extract_and_analyze_page_async()` | Single page processing |
| `batch_extract_and_analyze_pages_async()` | Batch processing with concurrency control |

### 7. Adherence to Conventions (Requirement #6)

#### Development Workflow Compliance

✅ **Service Layer Pattern**: Business logic in service class  
✅ **Async/Await**: All I/O operations are async  
✅ **Caching**: Uses `cache_utils.py` (safe_cache_get, safe_cache_set, generate_cache_key)  
✅ **Retry Logic**: Uses `tenacity` for retry (NOT custom retry service)  
✅ **Error Handling**: Proper exception handling and logging  
✅ **Concurrency Control**: Uses `asyncio.Semaphore` for rate limiting  

#### Project Overview Compliance

✅ **Documentation**: Comprehensive design doc in `docs/` folder  
✅ **Testing**: Unit and integration test strategy defined  
✅ **Configuration**: Uses `ConfigurationService` for settings  
✅ **Logging**: Uses `confluence_logger` for all logging  
✅ **Modular Design**: Clear separation of concerns  

## Processing Pipeline

### Single Page Flow

```
1. Check Cache
   ↓
2. Fetch Page (ConfluenceService)
   ↓
3. Extract Images
   ↓
4. Process Images (Parallel)
   ├─ Download → Convert → Analyze (Vision API)
   ↓
5. Replace Images with Descriptions
   ↓
6. Analyze Content (LLM with async_cached_chain_invoke)
   ↓
7. Group Results → EnrichedConfluenceContent
   ↓
8. Cache Result
```

### Batch Processing Flow

```
1. Split into Batches (batch_size=50)
   ↓
2. For Each Batch:
   ├─ Semaphore Control (max_concurrent=10)
   ├─ Process Pages in Parallel
   ├─ Gather Results
   ↓
3. Aggregate All Results
   ↓
4. Return List[EnrichedConfluenceContent]
```

## Caching Strategy

| Cache Type | TTL | Key Pattern |
|------------|-----|-------------|
| Enriched Content | 1 hour | `confluence_content:enriched:{page_id}:{options}` |
| Image Analysis | 24 hours | `confluence_content:image_analysis:{image_hash}` |
| Content Analysis | 1 hour | `confluence_content:content_analysis:{page_id}:{hash}` |

**Cache Utils Integration**:
```python
from qm_app.utils.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_cache_key
)

# Generate cache key
cache_key = generate_cache_key(
    "confluence_content",
    "enriched",
    page_id,
    f"analyze_content_{analyze_content}"
)

# Get from cache
cached = safe_cache_get(cache_key)

# Set to cache
safe_cache_set(cache_key, enriched_content, ttl=3600)
```

## Retry Strategy (Tenacity)

```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((RateLimitError, ConnectionError))
)
async def _download_and_analyze_image(self, image):
    # Implementation
```

**Retry Rules**:
- ✅ Retry on: Rate limits (429), Connection errors
- ❌ No retry on: Client errors (400)
- ⏱️ Backoff: 1s → 2s → 4s (exponential, max 10s)
- 🔄 Max attempts: 3

## Error Handling

**Graceful Degradation**:
- Image processing fails → Continue with empty image list
- Content analysis fails → Continue without analysis
- Individual page fails in batch → Continue with other pages

**Exception Hierarchy**:
```python
ConfluenceContentError (Base)
    ├─ ImageProcessingError
    └─ ContentAnalysisError
```

## Migration from QA Service

### What Changes?

| Aspect | Old (QA Service) | New (Content Service) |
|--------|------------------|----------------------|
| Location | `qa_service/` | `confluence_service/` |
| Parent Class | `ConfluenceService` | `ConfluenceContentService` |
| LLM Invocation | Direct call | `async_cached_chain_invoke` |
| Batch Support | ❌ No | ✅ Yes |
| Caching | Manual | `cache_utils.py` |
| Retry | Manual | Tenacity |
| Output Model | `QAPageData` | `EnrichedConfluenceContent` |

### Backward Compatibility

Old QA service usage can be maintained:

```python
# Convert new output to old format
qa_data = QAPageData(
    id=enriched_content.id,
    title=enriched_content.title,
    content=enriched_content.text_content,
    space_key=enriched_content.space_key,
    version=enriched_content.version,
    url=enriched_content.url,
    parent_id=enriched_content.parent_id
)
```

## Performance Targets

| Operation | Target Time | Notes |
|-----------|-------------|-------|
| Single page (cached) | 100-200ms | Cache hit |
| Single page (uncached) | 2-5s | Full analysis |
| Batch (10 pages) | 10-15s | With concurrency |
| Image analysis | 1-2s | Per image |
| Content analysis | 2-3s | Per page |

## Next Steps

1. ✅ **Design Complete** - This document
2. ⏭️ **Implementation** - Code the service
3. ⏭️ **Testing** - Unit and integration tests
4. ⏭️ **Documentation** - Update API docs
5. ⏭️ **Migration** - Update QA service to use new service

## File Structure

```
qm_app/services/confluence_service/
├── confluence_content_service.py (NEW - Implementation)
├── docs/
│   ├── CONFLUENCE_CONTENT_SERVICE_DESIGN.md (NEW - Full design)
│   └── CONFLUENCE_CONTENT_SERVICE_SUMMARY.md (NEW - This file)
└── tests/
    └── test_confluence_content_service.py (NEW - Tests)
```

## References

- 📄 [Full Design Document](./CONFLUENCE_CONTENT_SERVICE_DESIGN.md)
- 📄 [Confluence Service Design](./CONFLUENCE_SERVICE_DESIGN.md)
- 📄 [Development Workflow](../../../.cursor/rules/development-workflow.mdc)
- 📄 [Project Overview](../../../.cursor/rules/project-overview.mdc)
- 📄 [Original QA Service Design](../../qa_service/docs/QA_CONFLUENCE_SERVICE_DESIGN.md)
