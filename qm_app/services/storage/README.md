# Storage Service

MinIO/S3-compatible object storage operations with image processing capabilities.

## Overview

The storage service provides:

- **MinIO Storage Service**: Low-level S3-compatible operations (upload, download, presigned URLs)
- **Image Storage Service**: High-level image storage with base64 conversion for LLM vision models
- **Redis Cache Integration**: Cache object keys for fast retrieval
- **ExtractedImage Model**: Pydantic model for image metadata with validation

## Quick Start

### Basic Image Storage

```python
from qm_app.services.storage import (
    get_confluence_image_storage,
    ExtractedImage,
)

# Create storage service for Confluence
storage = get_confluence_image_storage()

# Create images to store
images = [
    ExtractedImage(
        source_url="https://example.com/image.png",
        filename="image.png",
        alt_text="Example image",
    ),
]

# Store images (download -> MinIO -> base64)
stored_images = await storage.store_images_batch(images, context_id="page-123")

# Access stored image data
for img in stored_images:
    if img.is_stored:
        print(f"Object key: {img.object_key}")
        print(f"Presigned URL: {img.minio_url}")
        print(f"Base64 for LLM: {img.base64_data_uri[:50]}...")
```

### Download Stored Images

```python
# Later, download images from MinIO
images_with_data = await storage.download_image_batch(stored_images)

for img in images_with_data:
    if img.has_base64_data:
        # Use for LLM vision model
        llm_request = {"image_url": img.base64_data_uri}
```

### Context Manager Usage

```python
async with get_confluence_image_storage() as storage:
    images = await storage.store_images_batch(images, "page-123")
# Resources automatically cleaned up
```

## Configuration

### ImageStorageConfig

```python
from qm_app.services.storage import ImageStorageConfig

config = ImageStorageConfig(
    enabled=True,
    bucket_name='confluence-tmp-images',
    object_key_prefix='confluence-images',
    ttl_minutes=30,  # Bucket lifecycle (min 1 day)
    presigned_url_expiry_hours=0.5,  # 30 minutes
    max_concurrent_downloads=5,
    max_image_size_bytes=5 * 1024 * 1024,  # 5MB
    cache_enabled=True,
    cache_key_prefix='confluence_img',
    enforce_size_on_download=True,
)
```

### Factory Methods

```python
# Pre-configured for different services
config = ImageStorageConfig.for_confluence()
config = ImageStorageConfig.for_jira()
config = ImageStorageConfig.for_figma()  # 10MB limit
```

## ExtractedImage Model

Pydantic model with runtime validation for image metadata.

### Creating Images

```python
from qm_app.services.storage.models import ExtractedImage

# Basic creation
image = ExtractedImage(source_url="https://example.com/image.png")

# With metadata
image = ExtractedImage(
    source_url="https://example.com/image.png",
    filename="screenshot.png",
    alt_text="Screenshot description",
    content_type="image/png",
)

# Data URI as source
image = ExtractedImage(
    source_url="data:image/png;base64,iVBORw0KGgo="
)
```

### Validation

```python
from pydantic import ValidationError

# Invalid URL raises ValidationError
try:
    ExtractedImage(source_url="not-a-valid-url")
except ValidationError as e:
    print(f"Validation failed: {e}")

# Invalid base64 data URI raises ValidationError
try:
    ExtractedImage(
        source_url="https://example.com/image.png",
        base64_data_uri="invalid-format",
    )
except ValidationError as e:
    print(f"Validation failed: {e}")
```

### Computed Properties

```python
image = ExtractedImage(
    source_url="https://example.com/image.png",
    object_key="images/test.png",
)

print(image.is_stored)       # True (has object_key)
print(image.has_base64_data) # False (no base64_data_uri)
print(image.needs_download)  # True (stored but no base64)
```

### Updating Frozen Model

```python
# Use with_storage_info for readable updates
stored = image.with_storage_info(
    object_key="images/page-123/image.png",
    minio_url="https://minio.example.com/...",
    base64_data_uri="data:image/png;base64,...",
    stored_at="2026-01-24T10:00:00Z",
    expires_at="2026-01-24T10:30:00Z",
    size_bytes=12345,
)

# Or use Pydantic's model_copy
updated = image.model_copy(update={"object_key": "new/key"})
```

### Serialization

```python
# Serialize to dict
data = image.model_dump()

# Deserialize from dict
restored = ExtractedImage.model_validate(data)
```

## Running Tests

```bash
# Activate virtual environment
source .venv/bin/activate

# Run all storage tests
pytest qm_app/services/storage/tests/ -v

# Run specific test files
pytest qm_app/services/storage/tests/test_extracted_image_model.py -v
pytest qm_app/services/storage/tests/test_image_download.py -v
pytest qm_app/services/storage/tests/test_image_download_size_limits.py -v
pytest qm_app/services/storage/tests/test_image_download_corrupt_data.py -v
pytest qm_app/services/storage/tests/test_image_cache_integration.py -v
pytest qm_app/services/storage/tests/test_image_storage_service.py -v

# Run debug playground
python -m qm_app.services.storage.tests.debug_playground_image_storage
```

## Error Handling

### Common Errors

| Error | Cause | Solution |
|-------|-------|----------|
| `ValidationError: source_url` | Invalid URL format | Use http://, https://, or data: prefix |
| `ValidationError: base64_data_uri` | Invalid data URI format | Must start with `data:image/` |
| `ValidationError: size_bytes` | Negative size | Use non-negative integer |
| Image not stored | Download failed | Check source URL accessibility |
| No base64 after download | Image exceeds size limit | Increase `max_image_size_bytes` |

### Graceful Degradation

The service is designed for graceful degradation:

- **Cache unavailable**: Operations continue without caching
- **MinIO unavailable**: Returns original image unchanged
- **Download fails**: Returns original image unchanged
- **Size limit exceeded**: Returns original image with warning logged

## Architecture

```
qm_app/services/storage/
├── __init__.py                 # Exports
├── image_storage_service.py    # Main service
├── minio_service.py            # MinIO client wrapper
├── result_storage_service.py   # Result storage
├── README.md                   # This file
├── models/
│   ├── __init__.py
│   └── extracted_image.py      # Pydantic model
├── docs/
│   └── IMAGE_STORAGE_ENHANCEMENT_TDD_PLAN.md
└── tests/
    ├── __init__.py
    ├── test_extracted_image_model.py
    ├── test_image_download.py
    ├── test_image_download_size_limits.py
    ├── test_image_download_corrupt_data.py
    ├── test_image_cache_integration.py
    ├── test_image_storage_service.py
    └── debug_playground_image_storage.py
```

## Design Reference

See `docs/IMAGE_STORAGE_ENHANCEMENT_TDD_PLAN.md` for detailed design documentation including:

- Architecture diagrams
- Cache strategy
- API specifications
- Test cases
- Risk assessment

## Support

For issues, check documentation or open an issue.
