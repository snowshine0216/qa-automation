# Confluence Service

## Overview

The Confluence Service module provides a comprehensive framework for interacting with Atlassian Confluence Cloud/Server. It offers:

- **Page Operations** - Create, read, update, and delete Confluence pages
- **Content Management** - Fetch and modify page content in various formats
- **Batch Operations** - Efficiently fetch multiple pages with concurrency control
- **URL Support** - Work with both page IDs and URLs interchangeably
- **Caching** - Redis-based caching with graceful fallback
- **Search** - CQL-based search functionality
- **Image Extraction** - Extract images from page content

All services offer a layered architecture with robust error handling, retry mechanisms, and singleton pattern for connection management.

---

## Architecture

### Service Hierarchy

```mermaid
graph TD
    A[ConfluenceService] --> B[ConfluenceBaseService]
    A --> C[ConfluenceCacheService]
    A --> D[URL Parser Utils]
    A --> E[Image Extractor Utils]
    
    F[ConfluenceSearchService] --> B
    
    B --> G[Atlassian SDK]
    B --> H[Retry Logic]
    
    C --> I[Redis Cache]
    
    style A fill:#e1f5ff
    style B fill:#fff3e0
    style C fill:#f3e5f5
    style F fill:#c8e6c9
    style G fill:#ffccbc
```

**Service Layers:**

1. **[ConfluenceBaseService](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/confluence_base_service.py)** - Foundation layer
   - Singleton pattern for connection management
   - Token-based authentication
   - Exponential backoff retry logic
   - Connection reuse for performance
   - Usage statistics tracking

2. **[ConfluenceService](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/confluence_service.py)** - Main service layer
   - Page CRUD operations (create, read, update, delete)
   - Content operations (get, append, update)
   - Batch operations with concurrency control
   - Image extraction from pages
   - Automatic caching integration

3. **[ConfluenceCacheService](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/confluence_cache_service.py)** - Caching layer
   - Redis-based page caching
   - Cache invalidation
   - Graceful fallback on cache failures

4. **[ConfluenceSearchService](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/confluence_search_service.py)** - Search operations
   - CQL (Confluence Query Language) search
   - Pagination support
   - Advanced filtering

---

## Configuration

### Django Settings

Configuration is set in `quality_management/settings.py`:

```python
# Confluence Configuration
CONFLUENCE_URL = "https://your-domain.atlassian.net/wiki"
CONFLUENCE_TOKEN = "your-api-token"
CONFLUENCE_USERNAME = "your-email@example.com"  # Required for Cloud
```

### YAML Configuration (Optional)

Advanced configuration in `config/confluence_config.yaml`:

```yaml
confluence_config:
  performance:
    batch_size: 50          # Pages per batch
    max_concurrent: 10      # Max concurrent requests
    retry_max_attempts: 3   # Max retry attempts
    retry_base_delay: 1.0   # Base delay in seconds
    retry_max_delay: 60.0   # Max delay in seconds
  
  cache:
    enabled: true
    ttl: 3600              # Cache TTL in seconds (1 hour)
```

### Environment Variables

Set these in your environment or `.env` file:

```bash
CONFLUENCE_URL="https://your-domain.atlassian.net/wiki"
CONFLUENCE_TOKEN="your-api-token"
CONFLUENCE_USERNAME="your-email@example.com"
```

---

## Usage Examples

### Basic Page Operations

#### Get Page by ID

```python
from qm_app.services.confluence_service.confluence_service import ConfluenceService

# Initialize service (singleton)
service = ConfluenceService()

# Get page by ID
page = await service.get_page_by_id_async(
    page_id="123456",
    expand=["body.storage", "version"]
)

if page:
    print(f"Title: {page.title}")
    print(f"Content: {page.body_storage}")
    print(f"Version: {page.version_number}")
```

#### Get Page by URL

```python
# Supports both modern and legacy Confluence URLs
url = "https://confluence.example.com/wiki/spaces/TEAM/pages/123456/Page+Title"

page = await service.get_page_by_url_async(
    url=url,
    expand=["body.storage", "version"]
)

# Also supports legacy URLs
legacy_url = "https://confluence.example.com/pages/viewpage.action?pageId=123456"
page = await service.get_page_by_url_async(legacy_url)
```

#### Get Page by Title

```python
# Get page by space key and title
page = await service.get_page_by_title_async(
    space_key="TEAM",
    title="My Page Title",
    expand=["body.storage"]
)
```

### Page Creation and Updates

#### Create New Page

```python
# Create a new page
new_page = await service.create_page_async(
    space_key="TEAM",
    title="My New Page",
    body="<p>This is the page content in storage format</p>",
    parent_id="789012",  # Optional parent page
    representation="storage"
)

if new_page:
    print(f"Created page ID: {new_page.id}")
    print(f"Page URL: {new_page.web_ui_url}")
```

#### Update Existing Page

```python
# Update page content
updated_page = await service.update_page_async(
    page_id="123456",
    title="Updated Title",  # Optional, uses current title if not provided
    body="<p>Updated content</p>",
    representation="storage"
)

if updated_page:
    print(f"Updated to version: {updated_page.version_number}")
```

### Batch Operations

#### Batch Fetch Pages (Functional Style)

The `batch_get_pages_async` method supports functional programming style - it accepts either page IDs or URLs and automatically detects the input type:

```python
# Fetch by page IDs
pages = await service.batch_get_pages_async(
    page_identifiers=["123456", "789012", "345678"],
    expand=["body.storage", "version"],
    batch_size=50
)

# Fetch by page URLs
pages = await service.batch_get_pages_async(
    page_identifiers=[
        "https://confluence.example.com/wiki/spaces/TEAM/pages/123456",
        "https://confluence.example.com/pages/viewpage.action?pageId=789012",
        "https://confluence.example.com/wiki/spaces/TEAM/pages/345678"
    ]
)

# Mixed IDs and URLs (automatically detected)
pages = await service.batch_get_pages_async(
    page_identifiers=[
        "123456",  # ID
        "https://confluence.example.com/wiki/spaces/TEAM/pages/789012",  # URL
        "345678"   # ID
    ],
    expand=["body.storage"]
)

print(f"Successfully fetched {len(pages)} pages")
for page in pages:
    print(f"- {page.title} (ID: {page.id})")
```

#### Batch Processing with Custom Logic

```python
import asyncio

async def process_pages_in_batches(page_ids, process_fn):
    """Process pages in batches with custom logic"""
    service = ConfluenceService()
    
    # Fetch pages in batches
    pages = await service.batch_get_pages_async(
        page_identifiers=page_ids,
        expand=["body.storage"],
        batch_size=50
    )
    
    # Process each page
    tasks = [process_fn(page) for page in pages]
    results = await asyncio.gather(*tasks)
    
    return results

# Example usage
async def analyze_page(page):
    """Custom page analysis logic"""
    return {
        "id": page.id,
        "title": page.title,
        "word_count": len(page.body_storage.split()) if page.body_storage else 0
    }

results = await process_pages_in_batches(
    page_ids=["123456", "789012"],
    process_fn=analyze_page
)
```

### Image Extraction

#### Extract Images from Page

```python
# Extract all image attachments from a page using Confluence API
images = await service.extract_images_from_page_async(
    page_id="123456",
    start=0,   # Starting index for pagination
    limit=50   # Maximum number of attachments to fetch
)

for image in images:
    print(f"Image URL: {image.url}")
    print(f"Filename: {image.filename}")
    print(f"Alt text: {image.alt_text}")
    print(f"Content type: {image.content_type}")
```

### Search Operations

```python
from qm_app.services.confluence_service.confluence_search_service import ConfluenceSearchService

# Initialize search service
search_service = ConfluenceSearchService()

# Search using CQL
results = await search_service.search_async(
    cql="space = TEAM AND type = page AND title ~ 'documentation'",
    limit=50,
    expand=["body.storage"]
)

for page in results:
    print(f"Found: {page.title}")
```

### Delete Page

```python
# Delete a page
success = await service.delete_page_async(page_id="123456")

if success:
    print("Page deleted successfully")
```

---

## Caching Strategy

### Automatic Caching

The service automatically caches page data in Redis to improve performance:

```python
# First call - fetches from API and caches
page = await service.get_page_by_id_async("123456", use_cache=True)

# Second call - returns from cache (much faster)
page = await service.get_page_by_id_async("123456", use_cache=True)

# Bypass cache if needed
page = await service.get_page_by_id_async("123456", use_cache=False)
```

### Cache Invalidation

Cache is automatically invalidated on updates:

```python
# Update page - automatically invalidates cache
updated_page = await service.update_page_async(
    page_id="123456",
    body="<p>New content</p>"
)

# Next fetch will get fresh data from API
page = await service.get_page_by_id_async("123456")
```

### Manual Cache Control

```python
from qm_app.services.confluence_service.confluence_cache_service import ConfluenceCacheService

cache_service = ConfluenceCacheService()

# Get from cache
cached_page = cache_service.get_page("123456")

# Set cache manually
cache_service.set_page(page)

# Invalidate cache
cache_service.invalidate_page("123456")
```

### Cache Fallback

Cache operations gracefully handle Redis failures:

```python
# If Redis is down, operations continue without caching
# No application crashes or errors
page = await service.get_page_by_id_async("123456")  # Works even if Redis is down
```

---

## Error Handling

### Common Exceptions

```python
from atlassian.errors import ApiError

try:
    page = await service.get_page_by_id_async("123456")
except ApiError as e:
    # Confluence API errors (404, 403, etc.)
    print(f"API Error: {e}")
except ValueError as e:
    # Invalid URL or parameters
    print(f"Validation Error: {e}")
except Exception as e:
    # Other errors
    print(f"Unexpected Error: {e}")
```

### Retry Logic

The service automatically retries failed operations with exponential backoff:

```python
# Automatic retry on transient failures
# - Max retries: 3 (configurable)
# - Base delay: 1 second
# - Max delay: 60 seconds
# - Exponential backoff: 2x multiplier

page = await service.get_page_by_id_async("123456")
# Retries automatically on network errors, timeouts, etc.
```

### Custom Retry Configuration

```python
from qm_app.services.confluence_service.confluence_base_service import ConfluenceBaseService

base_service = ConfluenceBaseService()

# Use custom retry logic
result = await base_service.retry_operation_async(
    operation_func=some_async_function,
    max_retries=5,
    base_delay=2.0,
    max_delay=120.0,
    exponential_base=2.0,
    operation_name="custom_operation"
)
```

---

## Best Practices

### 1. Use Async Methods for I/O Operations

```python
# ✅ Good - Non-blocking
async def fetch_multiple_pages():
    service = ConfluenceService()
    tasks = [
        service.get_page_by_id_async("123456"),
        service.get_page_by_id_async("789012")
    ]
    pages = await asyncio.gather(*tasks)
    return pages

# ❌ Bad - Would block if using sync methods
```

### 2. Enable Caching for Repeated Queries

```python
# ✅ Good - Cache enabled (default)
page = await service.get_page_by_id_async("123456")

# ⚠️ Use case - Disable for real-time data
page = await service.get_page_by_id_async("123456", use_cache=False)
```

### 3. Use Batch Operations for Multiple Pages

```python
# ✅ Good - Batch fetch with concurrency control
pages = await service.batch_get_pages_async(
    page_identifiers=["123456", "789012", "345678"],
    batch_size=50
)

# ❌ Bad - Sequential fetching
pages = []
for page_id in ["123456", "789012", "345678"]:
    page = await service.get_page_by_id_async(page_id)
    pages.append(page)
```

### 4. Use Functional Style with Mixed Identifiers

```python
# ✅ Good - Mix IDs and URLs freely
identifiers = [
    "123456",  # ID
    "https://confluence.example.com/wiki/spaces/TEAM/pages/789012",  # URL
    "345678"   # ID
]
pages = await service.batch_get_pages_async(page_identifiers=identifiers)

# The service automatically detects and handles each type
```

### 5. Expand Only Needed Fields

```python
# ✅ Good - Only expand what you need
page = await service.get_page_by_id_async(
    page_id="123456",
    expand=["body.storage"]  # Only get storage content
)

# ❌ Bad - Expanding unnecessary fields
page = await service.get_page_by_id_async(
    page_id="123456",
    expand=["body.storage", "body.view", "body.export_view", "history", "children"]
)
```

### 6. Handle None Returns Gracefully

```python
# ✅ Good - Check for None
page = await service.get_page_by_id_async("123456")
if page:
    print(page.title)
else:
    print("Page not found")

# ❌ Bad - Assuming page exists
page = await service.get_page_by_id_async("123456")
print(page.title)  # May raise AttributeError if page is None
```

### 7. Use Singleton Pattern Correctly

```python
# ✅ Good - Let singleton handle instance management
service1 = ConfluenceService()
service2 = ConfluenceService()
# service1 and service2 are the same instance

# ❌ Bad - Don't try to manage instances manually
```

### 8. Close Connections When Done

```python
# ✅ Good - Close connection and log stats
service = ConfluenceService()
# ... use service ...
service.close()

# View usage statistics
stats = service.get_usage_stats()
print(f"Operations: {stats['operations_count']}")
print(f"Duration: {stats['duration_seconds']}s")
```

---

## Common Pitfalls

### ❌ Don't Fetch Pages Sequentially

```python
# ❌ Bad - Slow sequential fetching
pages = []
for page_id in page_ids:
    page = await service.get_page_by_id_async(page_id)
    pages.append(page)

# ✅ Good - Use batch operations
pages = await service.batch_get_pages_async(page_identifiers=page_ids)
```

### ❌ Don't Ignore Cache for Repeated Queries

```python
# ❌ Bad - Disabling cache unnecessarily
for i in range(10):
    page = await service.get_page_by_id_async("123456", use_cache=False)

# ✅ Good - Use cache for repeated queries
for i in range(10):
    page = await service.get_page_by_id_async("123456", use_cache=True)
```

### ❌ Don't Manually Parse URLs

```python
# ❌ Bad - Manual URL parsing
url = "https://confluence.example.com/wiki/spaces/TEAM/pages/123456"
page_id = url.split("/")[-1]  # Fragile and error-prone

# ✅ Good - Use get_page_by_url_async
page = await service.get_page_by_url_async(url)
```

### ❌ Don't Update Without Checking Current State

```python
# ❌ Bad - Update without checking
await service.update_page_async(
    page_id="123456",
    body="<p>New content</p>"
    # Missing title - may fail
)

# ✅ Good - Service handles this automatically
# The update_page_async method fetches current page and uses existing title if not provided
await service.update_page_async(
    page_id="123456",
    body="<p>New content</p>"
)
```

---

## Testing

### Unit Tests

Run tests for Confluence service:

```bash
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
source .venv/bin/activate
python -m pytest qm_app/services/confluence_service/tests/ -v
```

### Specific Test Files

```bash
# Test main service
python -m pytest qm_app/services/confluence_service/tests/test_confluence_service.py -v

# Test cache service
python -m pytest qm_app/services/confluence_service/tests/test_confluence_cache_service.py -v

# Test URL parser
python -m pytest qm_app/services/confluence_service/tests/test_url_parser.py -v

# Test image extractor
python -m pytest qm_app/services/confluence_service/tests/test_image_extractor.py -v
```

### Integration Tests

**Requires Confluence credentials:**

```bash
# Set environment variables
export CONFLUENCE_URL="https://your-domain.atlassian.net/wiki"
export CONFLUENCE_TOKEN="your-api-token"
export CONFLUENCE_USERNAME="your-email@example.com"

# Run integration tests
python qm_app/services/confluence_service/confluence_service.py
```

### Manual Testing

```python
import asyncio
from qm_app.services.confluence_service.confluence_service import ConfluenceService

async def test_service():
    service = ConfluenceService()
    
    # Test get page by ID
    page = await service.get_page_by_id_async("123456")
    print(f"Page: {page.title if page else 'Not found'}")
    
    # Test batch fetch
    pages = await service.batch_get_pages_async(
        page_identifiers=["123456", "789012"]
    )
    print(f"Fetched {len(pages)} pages")
    
    # View stats
    stats = service.get_usage_stats()
    print(f"Stats: {stats}")

# Run test
asyncio.run(test_service())
```

---

## Models

### ConfluencePage

The main data model for Confluence pages:

```python
from qm_app.services.confluence_service.models.confluence_page_model import ConfluencePage

# ConfluencePage attributes:
page.id                 # Page ID (str)
page.title              # Page title (str)
page.type               # Page type (str, usually "page")
page.space_key          # Space key (str)
page.version_number     # Version number (int)
page.body_storage       # Content in storage format (str)
page.body_view          # Content in view format (str)
page.web_ui_url         # Web URL to page (str)
page.created_at         # Creation timestamp (str)
page.created_by         # Creator username (str)
page.updated_at         # Last update timestamp (str)
page.updated_by         # Last updater username (str)
```

### ConfluenceImage

Model for extracted images:

```python
from qm_app.services.confluence_service.models.confluence_operation_model import ConfluenceImage

# ConfluenceImage attributes:
image.url               # Image URL (str)
image.filename          # Filename (str)
image.alt_text          # Alt text (str)
image.format            # Image format (str, e.g., "png", "jpg")
image.source            # Source format (str, "storage" or "view")
```

---

## Utilities

### URL Parser

```python
from qm_app.services.confluence_service.utils.url_parser import (
    extract_page_id_from_url,
    validate_confluence_url
)

# Validate URL
is_valid = validate_confluence_url("https://confluence.example.com/wiki/spaces/TEAM/pages/123456")

# Extract page ID
page_id = extract_page_id_from_url("https://confluence.example.com/wiki/spaces/TEAM/pages/123456")
# Returns: "123456"

# Supports legacy URLs
page_id = extract_page_id_from_url("https://confluence.example.com/pages/viewpage.action?pageId=123456")
# Returns: "123456"
```

### Image Extractor

```python
from qm_app.services.confluence_service.utils.image_extractor import extract_all_images

# Extract images from HTML content
images = extract_all_images(
    storage_content="<p><img src='/download/attachments/123/image.png' /></p>",
    view_content=None,
    base_url="https://confluence.example.com"
)
```

---

## Related Documentation

- [Confluence Base Service](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/confluence_base_service.py)
- [Confluence Cache Service](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/confluence_cache_service.py)
- [Confluence Search Service](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/confluence_search_service.py)
- [URL Parser Utils](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/utils/url_parser.py)
- [Image Extractor Utils](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/utils/image_extractor.py)
- [Confluence Page Model](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/confluence_service/models/confluence_page_model.py)
