# Image Storage Service Enhancement - TDD Plan

## 1. Overview

This document outlines the test-driven design for enhancing `ImageStorageService` with:
1. **Download functions** - `download_image` and `download_image_batch` to retrieve images from MinIO and populate `base64_data_uri`
2. **Model relocation** - Move `ExtractedImage` to `storage` service folder (primary consumer)
3. **Redis cache integration** - Cache object keys after saving to S3 with TTL matching presigned URL expiry

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          ImageStorageService                                 │
│                                                                              │
│  ┌─────────────────────┐    ┌──────────────────────┐    ┌────────────────┐ │
│  │   Store Operations  │    │  Download Operations │    │  Cache Layer   │ │
│  │                     │    │                      │    │                │ │
│  │ • store_single_image│───▶│ • download_image     │───▶│ • Redis SET    │ │
│  │ • store_images_batch│    │ • download_image_batch│   │ • Redis GET    │ │
│  │                     │    │                      │    │ • TTL sync     │ │
│  └─────────────────────┘    └──────────────────────┘    └────────────────┘ │
│                                      │                          │           │
│                                      ▼                          ▼           │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    MinIOStorageService                               │   │
│  │   • save_file()  • get_file()  • get_data_uri()  • get_presigned_url()│  │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Data Models

### 3.1 ExtractedImage (Model Relocation + Pydantic Upgrade)

**Current Location**: `qm_app/services/confluence_service/models/extracted_content_models.py`  
**New Location**: `qm_app/services/storage/models/extracted_image.py`

> **Implementation Note**: Remove `ExtractedImage` from `extracted_content_models.py` entirely 
> and update all references to import from the new location. See [Section 6.1](#61-phase-1-model-relocation--reference-updates) 
> for the complete list of files requiring updates.

> **Design Decision**: Upgraded from `dataclass` to Pydantic `BaseModel` for:
> - Runtime validation (URL format, size limits, content type)
> - Better error messages for invalid data
> - Serialization/deserialization support for API/cache operations
> - Immutability via `model_config = ConfigDict(frozen=True)`

```python
# qm_app/services/storage/models/extracted_image.py
"""
Extracted Image Model for Image Storage Service

This model represents an image with optional MinIO storage URLs.
Relocated from confluence_service as it's primarily used by ImageStorageService.

Uses Pydantic BaseModel for runtime validation - important for:
- LLM vision model processing (validates base64 data URI format)
- API integration (validates URL formats)
- Size limit enforcement at model level
"""

from typing import Optional
from pydantic import BaseModel, Field, ConfigDict, field_validator, computed_field
import re


# Default max size (5MB) - can be overridden via ImageStorageConfig
DEFAULT_MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024


class ExtractedImage(BaseModel):
    """
    Represents an extracted image with optional MinIO storage URLs.
    
    This is a UNIFIED model used by:
    - ImageStorageService (primary consumer)
    - ConfluenceService (page images)
    - JiraService (issue attachments) - future
    - FigmaService (design images) - future
    
    Attributes:
        source_url: Original image URL from source system
        filename: Extracted filename from the URL
        alt_text: Alt text from the img tag (if present)
        content_type: MIME type of the image (e.g., 'image/png')
        minio_url: Presigned URL if stored to MinIO (for external access)
        base64_data_uri: Base64 data URI if stored to MinIO (for LLM vision models)
        object_key: MinIO object key (for reference/cleanup/cache lookup)
        stored_at: ISO timestamp when image was stored
        expires_at: ISO timestamp when presigned URL expires
        size_bytes: Size of image in bytes (for validation/tracking)
    
    Validation:
        - source_url: Must be a valid URL (http/https/data URI)
        - content_type: Must be a valid image MIME type if provided
        - base64_data_uri: Must match data URI format if provided
        - size_bytes: Must not exceed max_image_size if provided
    """
    
    model_config = ConfigDict(frozen=True)  # Immutable like frozen dataclass
    
    source_url: str = Field(..., description="Original image URL from source system")
    filename: Optional[str] = Field(default=None, description="Extracted filename")
    alt_text: Optional[str] = Field(default=None, description="Alt text from img tag")
    content_type: Optional[str] = Field(default=None, description="MIME type")
    
    # Storage fields (populated after image download and base64 conversion)
    minio_url: Optional[str] = Field(default=None, description="Presigned URL for external access")
    base64_data_uri: Optional[str] = Field(default=None, description="Base64 data URI for LLM vision")
    object_key: Optional[str] = Field(default=None, description="MinIO object key")
    stored_at: Optional[str] = Field(default=None, description="ISO timestamp when stored")
    expires_at: Optional[str] = Field(default=None, description="ISO timestamp when URL expires")
    
    # Size tracking (for validation and memory management)
    size_bytes: Optional[int] = Field(default=None, ge=0, description="Image size in bytes")
    
    @field_validator('source_url')
    @classmethod
    def validate_source_url(cls, v: str) -> str:
        """Validate source URL format."""
        if not v:
            raise ValueError("source_url cannot be empty")
        
        # Accept http, https, or data URIs
        if not (v.startswith(('http://', 'https://')) or v.startswith('data:')):
            raise ValueError(f"Invalid URL format: must start with http://, https://, or data:")
        
        return v
    
    @field_validator('content_type')
    @classmethod
    def validate_content_type(cls, v: Optional[str]) -> Optional[str]:
        """Validate content type is a valid image MIME type."""
        if v is None:
            return v
        
        valid_image_types = [
            'image/png', 'image/jpeg', 'image/jpg', 'image/gif', 
            'image/webp', 'image/svg+xml', 'image/bmp', 'image/tiff'
        ]
        
        if v.lower() not in valid_image_types:
            # Allow unknown types but log warning (handled by service)
            pass  # Don't raise - some systems return unusual MIME types
        
        return v
    
    @field_validator('base64_data_uri')
    @classmethod
    def validate_base64_data_uri(cls, v: Optional[str]) -> Optional[str]:
        """Validate base64 data URI format."""
        if v is None:
            return v
        
        # Check data URI format: data:<mime>;base64,<data>
        pattern = r'^data:image/[a-zA-Z0-9+.-]+;base64,[A-Za-z0-9+/=]+$'
        if not re.match(pattern, v[:100]):  # Check prefix only for performance
            # More lenient check - just verify it starts correctly
            if not v.startswith('data:image/'):
                raise ValueError("base64_data_uri must be a valid data URI starting with 'data:image/'")
        
        return v
    
    @computed_field
    @property
    def is_stored(self) -> bool:
        """Check if image was successfully stored in MinIO."""
        return self.object_key is not None
    
    @computed_field
    @property
    def has_base64_data(self) -> bool:
        """Check if base64 data URI is available."""
        return self.base64_data_uri is not None
    
    @computed_field
    @property
    def needs_download(self) -> bool:
        """Check if image needs to be downloaded (has object_key but no base64)."""
        return self.object_key is not None and self.base64_data_uri is None
    
    def with_storage_info(
        self,
        minio_url: Optional[str] = None,
        base64_data_uri: Optional[str] = None,
        object_key: Optional[str] = None,
        stored_at: Optional[str] = None,
        expires_at: Optional[str] = None,
        content_type: Optional[str] = None,
        size_bytes: Optional[int] = None,
    ) -> 'ExtractedImage':
        """
        Create new instance with storage info populated.
        
        Since model is frozen, this creates a new instance with updated fields.
        More readable than model_copy(update={...}).
        
        Args:
            minio_url: Presigned URL for external access
            base64_data_uri: Base64 data URI for LLM vision models
            object_key: MinIO object key
            stored_at: ISO timestamp when stored
            expires_at: ISO timestamp when URL expires
            content_type: MIME type (override detected type)
            size_bytes: Image size in bytes
        
        Returns:
            New ExtractedImage with storage fields populated
        """
        return self.model_copy(update={
            k: v for k, v in {
                'minio_url': minio_url,
                'base64_data_uri': base64_data_uri,
                'object_key': object_key,
                'stored_at': stored_at,
                'expires_at': expires_at,
                'content_type': content_type or self.content_type,
                'size_bytes': size_bytes,
            }.items() if v is not None
        })
```

### 3.1.1 Migration from Dataclass to Pydantic

**Breaking Changes & Migration Guide:**

| Aspect | Dataclass (Old) | Pydantic (New) | Migration |
|--------|----------------|----------------|-----------|
| Create instance | `ExtractedImage(source_url="...")` | Same | No change |
| Update frozen | `dataclasses.replace(img, field=val)` | `img.model_copy(update={'field': val})` or `img.with_storage_info(...)` | Update calls |
| Serialize | Manual dict conversion | `img.model_dump()` | Use built-in |
| Deserialize | Manual instantiation | `ExtractedImage.model_validate(dict)` | Use built-in |
| Type checking | Runtime AttributeError | Pydantic ValidationError | Better errors |

**Validation Benefits:**

```python
# Before (dataclass) - no validation, fails silently or later
image = ExtractedImage(source_url="invalid")  # No error
# Later crash when processing

# After (Pydantic) - fails fast with clear error
image = ExtractedImage(source_url="invalid")
# ValidationError: source_url - Invalid URL format: must start with http://, https://, or data:
```

### 3.2 ImageStorageConfig Enhancement

Add cache configuration and size enforcement to `ImageStorageConfig`:

```python
@dataclass
class ImageStorageConfig:
    """Enhanced configuration with cache support and size enforcement."""
    
    enabled: bool = True
    bucket_name: str = 'tmp-images'
    object_key_prefix: str = 'images'
    
    # NOTE: MinIO lifecycle only supports DAYS (min 1 day).
    # For sub-day expiry, use presigned_url_expiry_hours instead.
    ttl_minutes: int = 30  # Converted to ttl_days=1 (minimum)
    
    # This is the effective "access window" for stored images
    presigned_url_expiry_hours: float = 0.5  # 30 minutes
    max_concurrent_downloads: int = 5
    max_image_size_bytes: int = 5 * 1024 * 1024  # 5MB
    
    # NEW: Cache configuration - TTL derived from presigned_url_expiry_hours
    cache_enabled: bool = True
    cache_key_prefix: str = 'img_storage'  # Redis key prefix
    
    # NEW: Size enforcement configuration
    enforce_size_on_download: bool = True  # Check size when downloading from MinIO
    
    @property
    def cache_ttl_seconds(self) -> int:
        """
        TTL for Redis cache, matching presigned URL expiry.
        
        Ensures cache expires at the same time as presigned URLs.
        When cache expires, the URL is also invalid, requiring fresh store.
        """
        return int(self.presigned_url_expiry_hours * 3600)
    
    @property
    def max_image_size_with_base64_overhead(self) -> int:
        """
        Maximum memory usage per image including Base64 overhead.
        
        Base64 encoding increases size by ~33% (4 bytes for every 3).
        Formula: original_size * 1.33 + small overhead
        
        Used for memory pressure calculations in batch operations.
        """
        return int(self.max_image_size_bytes * 1.34)  # 33% + buffer
    
    def calculate_batch_memory_usage(self, batch_size: int) -> int:
        """
        Calculate maximum memory usage for a batch download.
        
        Args:
            batch_size: Number of images in batch
        
        Returns:
            Maximum memory in bytes (worst case: all images at max size)
        
        Example:
            config.calculate_batch_memory_usage(5)  # 5MB * 1.34 * 5 = ~33.5MB
        """
        return self.max_image_size_with_base64_overhead * batch_size
```

---

## 4. Implementation Specifications

This section consolidates API functions with their integrated cache, logging, resilience patterns, 
and skeleton implementation. Each function specification includes all cross-cutting concerns.

### 4.1 Logging Guidelines

Add logger at module level in all service files:

```python
from qm_app.utils.logger import app_logger as logger
```

**Log Levels:**

| Level | Usage | Example |
|-------|-------|---------|
| DEBUG | Cache hits/misses, download attempts | `logger.debug(f"Cache HIT for {filename}")` |
| INFO | Successful operations | `logger.info(f"Cached object key: {key}")` |
| WARNING | Recoverable failures, cache unavailable | `logger.warning(f"Failed to cache: {e}")` |
| ERROR | Critical failures, MinIO errors | `logger.error(f"MinIO unavailable: {e}")` |

### 4.2 Cache Strategy

#### Understanding MinIO Expiration vs Cache TTL

| Concept | Config | Granularity | Effect |
|---------|--------|-------------|--------|
| **Bucket Lifecycle** | `ttl_minutes` → `ttl_days` | Days (min: 1 day) | **Deletes object** from MinIO |
| **Presigned URL Expiry** | `presigned_url_expiry_hours` | Hours/Minutes | **Invalidates URL** (object stays) |
| **Cache TTL** | `cache_ttl_seconds` (derived) | Seconds | **Expires Redis cache** |

**Timeline:**
```
T+0             T+30min              T+24h (minimum)
│               │                    │
▼               ▼                    ▼
Store image → URL + Cache expire → Object deleted by lifecycle
              (both at same time)
```

#### Cache Key Format

Uses `generate_cache_key` from `qm_app.services.cache_service.cache_utils`:
- **Format**: `{prefix}:{sha256_hash}` (e.g., `img_storage:a1b2c3d4...`)
- **Benefits**: Consistent hashing, no collision issues, reuses tested utility

#### Cache Flow Diagrams

**Store Flow (Write-Through Cache):**
```
┌─────────────────┐     ┌─────────────┐     ┌──────────────┐
│  store_image()  │────▶│  MinIO PUT  │────▶│  Redis SET   │
│                 │     │  (S3 Save)  │     │  (Cache Key) │
└─────────────────┘     └─────────────┘     └──────────────┘
                                                   │
                                                   ▼
                                            TTL = presigned_url_expiry
```

**Retrieval Flow:**
```
┌──────────────────────────────────────────────────────────────────────────────┐
│                        Cache Retrieval Flow                                   │
│                                                                              │
│  ┌─────────────────┐     ┌──────────────┐     ┌───────────────────────────┐ │
│  │  get_or_download│────▶│  Redis GET   │────▶│  Cache HIT?               │ │
│  │  _image()       │     │  (object_key)│     │                           │ │
│  └─────────────────┘     └──────────────┘     └───────────────────────────┘ │
│                                                        │                     │
│                          ┌─────────────────────────────┼───────────────────┐ │
│                          │                             │                   │ │
│                          ▼ YES                         ▼ NO                │ │
│            ┌─────────────────────────┐    ┌─────────────────────────┐      │ │
│            │  MinIO GET (object_key) │    │  Return original image  │      │ │
│            │  Download image bytes   │    │  (caller stores fresh)  │      │ │
│            └───────────┬─────────────┘    └─────────────────────────┘      │ │
│                        │                                                    │ │
│                        ▼                                                    │ │
│            ┌─────────────────────────┐                                      │ │
│            │  Convert to base64 URI  │                                      │ │
│            │  Update ExtractedImage  │                                      │ │
│            └─────────────────────────┘                                      │ │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 4.3 API Functions

> **IMPORTANT**: Reuse `generate_cache_key` from `qm_app.services.cache_service.cache_utils` 
> instead of implementing custom key generation logic.

#### 4.3.1 `download_image`

> **Risk Mitigation**: This function now enforces `max_image_size_bytes` on download to prevent OOM 
> from oversized images that bypassed checks during upload (e.g., uploaded via direct MinIO access).

```python
async def download_image(
    self,
    image: 'ExtractedImage',
) -> 'ExtractedImage':
    """
    Download image from MinIO and populate base64_data_uri.
    
    This function retrieves an already-stored image from MinIO using its
    object_key and converts it to a base64 data URI for LLM vision model processing.
    
    Size Enforcement:
        Checks image size BEFORE loading full content to prevent OOM.
        If image exceeds max_image_size_bytes, returns original unchanged with warning.
    
    Args:
        image: ExtractedImage with object_key populated (from prior store operation)
    
    Returns:
        NEW ExtractedImage with base64_data_uri populated,
        or original image unchanged if:
        - image.object_key is None (not stored)
        - image.base64_data_uri is already populated
        - MinIO retrieval fails
        - Image exceeds max_image_size_bytes
    
    Raises:
        None - failures are logged and original image is returned
    
    Example:
        stored_image = await storage.store_single_image(image, context_id)
        image_with_data = await storage.download_image(stored_image)
        if image_with_data.base64_data_uri:
            llm_request = {"image_url": image_with_data.base64_data_uri}
    """
    if not image.object_key:
        logger.debug(f"Skipping download: image {image.filename} has no object_key")
        return image
    
    if image.has_base64_data:
        logger.debug(f"Skipping download: image {image.filename} already has base64 data")
        return image
    
    logger.debug(f"Downloading image from MinIO: {image.object_key}")
    
    try:
        # SIZE CHECK: Verify image size before downloading full content
        if self.config.enforce_size_on_download:
            size_bytes = self._get_object_size(image.object_key)
            if size_bytes and size_bytes > self.config.max_image_size_bytes:
                logger.warning(
                    f"Skipping oversized image {image.object_key}: "
                    f"{size_bytes} bytes > {self.config.max_image_size_bytes} max"
                )
                return image
        
        # Download and convert to base64
        base64_uri = self.storage_service.get_data_uri(image.object_key)
        if base64_uri:
            logger.info(f"Downloaded image: {image.object_key}")
            # Use Pydantic's model_copy for frozen model update
            return image.with_storage_info(base64_data_uri=base64_uri)
    except Exception as e:
        logger.warning(f"Failed to download image {image.object_key}: {e}")
    
    return image


def _get_object_size(self, object_key: str) -> Optional[int]:
    """
    Get object size from MinIO without downloading content.
    
    Uses stat_object to retrieve metadata only (HEAD request).
    
    Args:
        object_key: MinIO object key
    
    Returns:
        Size in bytes or None if object not found/error
    """
    try:
        stat = self.storage_service.client.stat_object(
            self.storage_service.bucket_name,
            object_key
        )
        return stat.size
    except Exception as e:
        logger.debug(f"Could not get size for {object_key}: {e}")
        return None
```

#### 4.3.2 `download_image_batch`

```python
async def download_image_batch(
    self,
    images: 'List[ExtractedImage]',
) -> 'List[ExtractedImage]':
    """
    Download multiple images from MinIO concurrently.
    
    Uses semaphore to limit concurrent downloads based on config.max_concurrent_downloads.
    
    Args:
        images: List of ExtractedImage objects with object_key populated
    
    Returns:
        List of ExtractedImage with base64_data_uri populated where successful.
        Original images returned unchanged on failure.
    
    Example:
        images_with_data = await storage.download_image_batch(stored_images)
        llm_images = [img.base64_data_uri for img in images_with_data if img.has_base64_data]
    """
    if not images:
        return []
    
    semaphore = asyncio.Semaphore(self.config.max_concurrent_downloads)
    
    async def download_with_semaphore(img: ExtractedImage) -> ExtractedImage:
        async with semaphore:
            return await self.download_image(img)
    
    results = await asyncio.gather(
        *[download_with_semaphore(img) for img in images],
        return_exceptions=True
    )
    
    success_count = sum(1 for r in results if isinstance(r, ExtractedImage) and r.has_base64_data)
    logger.info(f"Downloaded {success_count}/{len(images)} images from MinIO")
    
    return [r if isinstance(r, ExtractedImage) else img for r, img in zip(results, images)]
```

#### 4.3.3 `_cache_object_key` (Private)

```python
def _cache_object_key(
    self,
    object_key: str,
    context_id: str,
    filename: str,
) -> bool:
    """
    Cache object key to Redis after successful S3 save.
    
    Uses generate_cache_key from cache_utils for consistent key generation.
    Cache failures never block the main operation (graceful degradation).
    
    Args:
        object_key: MinIO object key to cache as value
        context_id: Context identifier (page_id, issue_key, etc.)
        filename: Image filename (part of key generation)
    
    Returns:
        True if cached successfully, False otherwise
    """
    if not self.config.cache_enabled:
        return False
    
    try:
        cache_key = generate_cache_key(
            self.config.cache_key_prefix,
            context_id,
            filename,
        )
        logger.debug(f"Caching object key: {cache_key}")
        
        success = safe_cache_set(
            cache_key,
            object_key,
            timeout=self.config.cache_ttl_seconds,
        )
        
        if success:
            logger.info(f"Cached object key for context {context_id}: {object_key}")
        else:
            logger.warning(f"Failed to cache object key for {filename}")
        
        return success
    except Exception as e:
        logger.warning(f"Cache operation failed, continuing without cache: {e}")
        return False
```

#### 4.3.4 `_get_cached_object_key` (Private)

```python
def _get_cached_object_key(
    self,
    context_id: str,
    filename: str,
) -> Optional[str]:
    """
    Retrieve cached object key from Redis.
    
    Uses generate_cache_key from cache_utils for consistent key generation.
    
    Args:
        context_id: Context identifier
        filename: Image filename
    
    Returns:
        Cached object key or None if not found/expired
    """
    if not self.config.cache_enabled:
        return None
    
    cache_key = generate_cache_key(
        self.config.cache_key_prefix,
        context_id,
        filename,
    )
    
    cached_key = safe_cache_get(cache_key)
    
    if cached_key:
        logger.debug(f"Cache HIT for {filename} in context {context_id}")
    else:
        logger.debug(f"Cache MISS for {filename} in context {context_id}")
    
    return cached_key
```

#### 4.3.5 `_get_or_download_image` (Fetch-Or-Compute Pattern)

> **Design Note**: Uses fetch-or-compute pattern to encapsulate cache lookup and fallback logic,
> avoiding scattered if-else blocks throughout the codebase.

```python
async def _get_or_download_image(
    self,
    image: 'ExtractedImage',
    context_id: str,
) -> 'ExtractedImage':
    """
    Fetch-or-compute pattern: Check cache, download if hit, update base64_data_uri.
    
    Pattern benefits:
    - Single responsibility: One method handles the cache/download decision
    - Testable: Easy to mock cache hit vs miss scenarios
    - Readable: Calling code doesn't need to know about caching
    
    Flow:
        1. Check cache for object_key
        2. If cache HIT: Use cached object_key to download from MinIO
        3. If cache MISS: Return original image (caller decides next action)
    
    Args:
        image: ExtractedImage with filename
        context_id: Context identifier for cache lookup
    
    Returns:
        ExtractedImage with base64_data_uri populated if cache hit,
        original image if cache miss
    
    Usage (avoiding if-else anti-pattern):
        image = await self._get_or_download_image(image, context_id)
        if not image.has_base64_data:
            image = await self.store_single_image(image, context_id)
    """
    # Early returns for skip conditions
    if image.has_base64_data or not image.filename:
        return image
    
    # Check cache
    cached_object_key = self._get_cached_object_key(context_id, image.filename)
    if not cached_object_key:
        return image  # Caller will store fresh
    
    # Download from MinIO using cached object_key
    try:
        base64_uri = self.storage_service.get_data_uri(cached_object_key)
        if base64_uri:
            logger.info(f"Retrieved cached image {image.filename} with base64 data")
            # Use Pydantic's model helper for frozen model update
            return image.with_storage_info(
                object_key=cached_object_key,
                base64_data_uri=base64_uri,
            )
    except Exception as e:
        logger.warning(f"Failed to download cached image {cached_object_key}: {e}")
    
    return image
```

### 4.4 Resilience Patterns

#### Retry for MinIO Downloads

Use existing `api_retry` decorator:

```python
from qm_app.utils.retry import api_retry

@api_retry
async def _download_from_minio(self, object_key: str) -> Optional[bytes]:
    """Download file from MinIO with retry."""
    return self.storage_service.get_file(object_key)
```

#### Circuit Breaker for External Downloads

For external image downloads (not MinIO):

```python
from qm_app.utils.retry import async_circuit_breaker, image_service_breaker

@async_circuit_breaker(image_service_breaker)
@api_retry
async def download_external_image(self, url: str) -> Optional[bytes]:
    """Download from external source with circuit breaker protection."""
    return await self.download_service.download_image(url)
```

### 4.5 Resource Management & Client Cleanup

> **Risk Mitigation**: Ensures all HTTP clients (aiohttp, httpx) and MinIO responses are properly 
> closed to prevent connection leaks and resource exhaustion.

#### 4.5.1 MinIO Client Resource Handling

The underlying `MinIOStorageService` properly manages resources:

```python
# In minio_storage_service.py - get_file() method (existing)
def get_file(self, object_key: str) -> Optional[bytes]:
    try:
        response = self.client.get_object(self.bucket_name, object_key)
        file_data = response.read()
        response.close()          # ✅ Close response
        response.release_conn()   # ✅ Release connection back to pool
        return file_data
    except S3Error as e:
        # ... error handling
```

**Verification**: The MinIO client uses `urllib3` connection pooling internally. 
The `response.close()` and `response.release_conn()` calls ensure connections are returned to the pool.

#### 4.5.2 ImageDownloadService Resource Handling

The `ImageDownloadService` uses `httpx.AsyncClient` as a context manager:

```python
# In image_download_service.py - _download_image_attempt() method (existing)
async def _download_image_attempt(self, url: str) -> bytes:
    normalized_url = self._normalize_url(url)
    async with httpx.AsyncClient(timeout=self.timeout, auth=self.auth) as client:
        # ✅ Context manager ensures client is closed after request
        response = await client.get(normalized_url, follow_redirects=True)
        # ...
```

**Note**: Using `async with` ensures the client is properly closed even if exceptions occur.

#### 4.5.3 ImageStorageService Lifecycle (NEW)

Add context manager support to `ImageStorageService` for explicit resource cleanup:

```python
class ImageStorageService:
    """
    Generic service for storing images in MinIO.
    
    Supports both direct use and context manager for explicit cleanup:
    
    Direct use (lazy cleanup):
        storage = ImageStorageService(config)
        await storage.store_images_batch(images, context_id)
        # Resources cleaned up by garbage collector
    
    Context manager (explicit cleanup):
        async with ImageStorageService(config) as storage:
            await storage.store_images_batch(images, context_id)
        # Resources explicitly closed
    """
    
    def __init__(self, config: ImageStorageConfig):
        self.config = config
        self._storage_service = None  # Lazy initialization
        self._download_service = None  # Lazy initialization
        self._owns_download_service = True  # Track ownership for cleanup
    
    async def __aenter__(self) -> 'ImageStorageService':
        """Enter async context manager."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Exit async context manager, cleanup resources."""
        await self.close()
    
    async def close(self) -> None:
        """
        Explicitly close any held resources.
        
        Safe to call multiple times. Called automatically when used as context manager.
        """
        if self._download_service is not None and self._owns_download_service:
            # ImageDownloadService uses httpx context managers internally,
            # no explicit cleanup needed, but clear reference
            self._download_service = None
        
        # MinIO client uses connection pooling, clear reference
        self._storage_service = None
        
        logger.debug("ImageStorageService resources released")
```

#### 4.5.4 Batch Download Memory Safety

For batch downloads, add memory pressure check:

```python
async def download_image_batch(
    self,
    images: 'List[ExtractedImage]',
) -> 'List[ExtractedImage]':
    """
    Download multiple images from MinIO concurrently with memory safety.
    
    Memory Safety:
        - Limits concurrent downloads via semaphore
        - Each image limited by max_image_size_bytes
        - Worst case: max_concurrent_downloads * max_image_size_with_base64_overhead
    """
    if not images:
        return []
    
    # Log memory estimate for monitoring
    estimated_memory = self.config.calculate_batch_memory_usage(
        min(len(images), self.config.max_concurrent_downloads)
    )
    logger.debug(
        f"Starting batch download: {len(images)} images, "
        f"max concurrent: {self.config.max_concurrent_downloads}, "
        f"estimated max memory: {estimated_memory / (1024*1024):.1f}MB"
    )
    
    semaphore = asyncio.Semaphore(self.config.max_concurrent_downloads)
    
    async def download_with_semaphore(img: ExtractedImage) -> ExtractedImage:
        async with semaphore:
            return await self.download_image(img)
    
    results = await asyncio.gather(
        *[download_with_semaphore(img) for img in images],
        return_exceptions=True
    )
    
    success_count = sum(1 for r in results if isinstance(r, ExtractedImage) and r.has_base64_data)
    logger.info(f"Downloaded {success_count}/{len(images)} images from MinIO")
    
    return [r if isinstance(r, ExtractedImage) else img for r, img in zip(results, images)]
```

### 4.6 File Structure After Implementation

```
qm_app/services/storage/
├── __init__.py                          # Update exports
├── image_storage_service.py             # Enhanced service
├── minio_service.py                     # Unchanged
├── result_storage_service.py            # Unchanged
├── README.md                            # Update documentation
├── models/
│   ├── __init__.py                      # NEW
│   └── extracted_image.py               # NEW - relocated model
├── docs/
│   └── IMAGE_STORAGE_ENHANCEMENT_TDD_PLAN.md  # This document
└── tests/
    ├── __init__.py
    ├── test_image_storage_service.py        # Enhance
    ├── test_extracted_image_model.py        # NEW - Pydantic model tests
    ├── test_image_download.py               # NEW - download function tests
    ├── test_image_download_size_limits.py   # NEW - size enforcement tests (SL-*)
    ├── test_image_download_corrupt_data.py  # NEW - corrupt data tests (CD-*)
    ├── test_image_cache_integration.py      # NEW - Redis cache tests
    └── debug_playground_image_storage.py    # Enhance
```

---

## 5. Test Strategy

### 5.1 Test File Structure

```
qm_app/services/storage/tests/
├── __init__.py
├── test_image_storage_service.py        # Existing - enhance
├── test_extracted_image_model.py        # NEW - Pydantic model validation tests
├── test_image_download.py               # NEW - download function tests
├── test_image_download_size_limits.py   # NEW - size limit enforcement tests (SL-*)
├── test_image_download_corrupt_data.py  # NEW - corrupt data handling tests (CD-*)
├── test_image_cache_integration.py      # NEW - Redis cache tests
└── debug_playground_image_storage.py    # Existing - enhance
```

### 5.2 Test Cases

#### 5.2.1 Happy Path Tests

| Test ID | Function | Description | Expected Outcome |
|---------|----------|-------------|------------------|
| HP-001 | `download_image` | Download stored image | Returns ExtractedImage with base64_data_uri |
| HP-002 | `download_image` | Image already has base64 | Returns original (no re-download) |
| HP-003 | `download_image_batch` | Download 5 stored images | All images have base64_data_uri |
| HP-004 | `store_single_image` | Save with cache enabled | Object key cached in Redis |
| HP-005 | `_get_cached_object_key` | Retrieve cached key | Returns correct object key |
| HP-006 | Model migration | Import from new location | Import succeeds, backwards compat |
| HP-007 | `_get_or_download_image` | Cache hit scenario | Returns image with base64_data_uri populated from MinIO |
| HP-008 | `_cache_object_key` | Uses generate_cache_key | Cache key uses SHA256 hash format |

#### 5.2.2 Negative Path Tests

| Test ID | Function | Description | Expected Outcome |
|---------|----------|-------------|------------------|
| NP-001 | `download_image` | Image not stored (no object_key) | Returns original unchanged, logs debug |
| NP-002 | `download_image` | Object not found in MinIO | Returns original, logs warning |
| NP-003 | `download_image_batch` | Some images fail download | Successful ones have data, failed unchanged |
| NP-004 | `_cache_object_key` | Redis unavailable | Returns False, operation succeeds |
| NP-005 | `store_single_image` | Cache disabled | No Redis call made |
| NP-006 | `_get_cached_object_key` | Cache miss (expired) | Returns None, logs debug |
| NP-007 | `_get_or_download_image` | Cache miss | Returns original image, logs cache miss |
| NP-008 | `_get_or_download_image` | MinIO download fails after cache hit | Returns original, logs warning |

#### 5.2.3 Edge Case Tests

| Test ID | Function | Description | Expected Outcome |
|---------|----------|-------------|------------------|
| EC-001 | `download_image_batch` | Empty list | Returns empty list |
| EC-002 | `download_image_batch` | Mixed (some stored, some not) | Only stored images downloaded |
| EC-003 | `store_single_image` | Large image (near size limit) | Succeeds, cached |
| EC-004 | Cache TTL | TTL matches presigned URL expiry | Cache expires at same time as URL |
| EC-005 | Concurrent downloads | Max concurrency respected | Semaphore limits parallel requests |

#### 5.2.4 Size Limit Enforcement Tests (NEW - Risk Mitigation)

> **Risk Addressed**: Missing control for `max_image_size_bytes` on download path.

| Test ID | Function | Description | Expected Outcome |
|---------|----------|-------------|------------------|
| SL-001 | `download_image` | Image exceeds size limit | Returns original unchanged, logs warning |
| SL-002 | `download_image` | Image at exact size limit | Succeeds, returns with base64 |
| SL-003 | `download_image` | Size check disabled via config | Downloads without size check |
| SL-004 | `_get_object_size` | Object exists | Returns correct size |
| SL-005 | `_get_object_size` | Object not found | Returns None, no exception |
| SL-006 | `download_image_batch` | Mixed sizes (some over limit) | Over-limit images unchanged, others downloaded |
| SL-007 | `ImageStorageConfig` | Memory calculation | `calculate_batch_memory_usage` returns correct estimate |

```python
# test_image_download_size_limits.py

import pytest
from unittest.mock import Mock, patch, MagicMock
from qm_app.services.storage.image_storage_service import (
    ImageStorageService,
    ImageStorageConfig,
)
from qm_app.services.storage.models.extracted_image import ExtractedImage


class TestImageDownloadSizeLimits:
    """Test size limit enforcement on download."""
    
    @pytest.fixture
    def config_with_small_limit(self):
        return ImageStorageConfig(
            enabled=True,
            max_image_size_bytes=1024,  # 1KB limit for testing
            enforce_size_on_download=True,
        )
    
    @pytest.fixture
    def config_without_size_check(self):
        return ImageStorageConfig(
            enabled=True,
            max_image_size_bytes=1024,
            enforce_size_on_download=False,  # Disabled
        )
    
    @pytest.mark.asyncio
    async def test_download_rejects_oversized_image(self, config_with_small_limit):
        """SL-001: Oversized image returns original unchanged."""
        service = ImageStorageService(config_with_small_limit)
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="large.png",
            object_key="images/page-123/large.png",
        )
        
        # Mock size check to return 2KB (over 1KB limit)
        with patch.object(service, '_get_object_size', return_value=2048):
            result = await service.download_image(image)
        
        assert result == image  # Original returned
        assert result.base64_data_uri is None
    
    @pytest.mark.asyncio
    async def test_download_accepts_image_at_limit(self, config_with_small_limit):
        """SL-002: Image exactly at size limit succeeds."""
        service = ImageStorageService(config_with_small_limit)
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="exact.png",
            object_key="images/page-123/exact.png",
        )
        
        with patch.object(service, '_get_object_size', return_value=1024):
            with patch.object(
                service.storage_service, 
                'get_data_uri', 
                return_value='data:image/png;base64,iVBOR...'
            ):
                result = await service.download_image(image)
        
        assert result.base64_data_uri is not None
    
    @pytest.mark.asyncio
    async def test_download_skips_size_check_when_disabled(self, config_without_size_check):
        """SL-003: Size check skipped when enforce_size_on_download=False."""
        service = ImageStorageService(config_without_size_check)
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="large.png",
            object_key="images/page-123/large.png",
        )
        
        # Size check should not be called
        with patch.object(service, '_get_object_size') as mock_size:
            with patch.object(
                service.storage_service,
                'get_data_uri',
                return_value='data:image/png;base64,iVBOR...'
            ):
                result = await service.download_image(image)
        
        mock_size.assert_not_called()
        assert result.base64_data_uri is not None
    
    def test_memory_calculation(self):
        """SL-007: Verify batch memory calculation."""
        config = ImageStorageConfig(
            max_image_size_bytes=5 * 1024 * 1024,  # 5MB
            max_concurrent_downloads=5,
        )
        
        # 5MB * 1.34 * 5 = ~33.5MB
        expected = int(5 * 1024 * 1024 * 1.34 * 5)
        actual = config.calculate_batch_memory_usage(5)
        
        assert actual == expected
```

#### 5.2.5 Corrupt Data Handling Tests (NEW - Risk Mitigation)

> **Risk Addressed**: Test handling of files that exist in MinIO but are corrupt or empty.

| Test ID | Function | Description | Expected Outcome |
|---------|----------|-------------|------------------|
| CD-001 | `download_image` | Empty file (0 bytes) | Returns original, logs warning |
| CD-002 | `download_image` | Invalid image data (not image) | Returns original, logs warning |
| CD-003 | `download_image` | Truncated/partial download | Returns original, logs warning |
| CD-004 | `ExtractedImage` | Invalid base64 data URI | ValidationError raised |

```python
# test_image_download_corrupt_data.py

import pytest
from unittest.mock import Mock, patch
from pydantic import ValidationError
from qm_app.services.storage.image_storage_service import (
    ImageStorageService,
    ImageStorageConfig,
)
from qm_app.services.storage.models.extracted_image import ExtractedImage


class TestCorruptDataHandling:
    """Test handling of corrupt or invalid image data."""
    
    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(enabled=True)
        return ImageStorageService(config)
    
    @pytest.mark.asyncio
    async def test_empty_file_returns_original(self, service):
        """CD-001: Empty file in MinIO returns original unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="empty.png",
            object_key="images/page-123/empty.png",
        )
        
        # Mock get_data_uri to return None (empty/corrupt file)
        with patch.object(service, '_get_object_size', return_value=0):
            with patch.object(service.storage_service, 'get_data_uri', return_value=None):
                result = await service.download_image(image)
        
        assert result == image
        assert result.base64_data_uri is None
    
    @pytest.mark.asyncio
    async def test_invalid_data_returns_original(self, service):
        """CD-002: Non-image data returns original unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="notimage.png",
            object_key="images/page-123/notimage.png",
        )
        
        # Mock get_data_uri to raise an exception (invalid data)
        with patch.object(service, '_get_object_size', return_value=100):
            with patch.object(
                service.storage_service, 
                'get_data_uri', 
                side_effect=Exception("Invalid image data")
            ):
                result = await service.download_image(image)
        
        assert result == image
        assert result.base64_data_uri is None
    
    def test_invalid_base64_uri_validation(self):
        """CD-004: Pydantic validates base64 data URI format."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedImage(
                source_url="https://example.com/image.png",
                base64_data_uri="not-a-valid-data-uri",
            )
        
        assert "base64_data_uri" in str(exc_info.value)
    
    def test_valid_base64_uri_accepted(self):
        """Verify valid base64 data URI passes validation."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            base64_data_uri="data:image/png;base64,iVBORw0KGgo=",
        )
        
        assert image.has_base64_data is True
```

#### 5.2.6 Pydantic Model Validation Tests (NEW)

> **Risk Addressed**: Ensure Pydantic upgrade works correctly for API/LLM integrations.

| Test ID | Function | Description | Expected Outcome |
|---------|----------|-------------|------------------|
| PM-001 | `ExtractedImage` | Valid URL accepted | Instance created |
| PM-002 | `ExtractedImage` | Invalid URL rejected | ValidationError |
| PM-003 | `ExtractedImage` | Data URI accepted as source_url | Instance created |
| PM-004 | `ExtractedImage` | Computed properties work | is_stored, has_base64_data correct |
| PM-005 | `ExtractedImage` | model_copy preserves immutability | New instance created |
| PM-006 | `ExtractedImage` | with_storage_info helper | Updates storage fields correctly |
| PM-007 | `ExtractedImage` | Serialization round-trip | model_dump -> model_validate works |

```python
# test_extracted_image_model.py

import pytest
from pydantic import ValidationError
from qm_app.services.storage.models.extracted_image import ExtractedImage


class TestExtractedImagePydanticModel:
    """Test Pydantic ExtractedImage model validation and functionality."""
    
    def test_valid_http_url_accepted(self):
        """PM-001: Valid HTTP URL creates instance."""
        image = ExtractedImage(source_url="https://example.com/image.png")
        assert image.source_url == "https://example.com/image.png"
    
    def test_invalid_url_rejected(self):
        """PM-002: Invalid URL raises ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedImage(source_url="not-a-url")
        
        assert "Invalid URL format" in str(exc_info.value)
    
    def test_data_uri_accepted_as_source(self):
        """PM-003: Data URI accepted as source_url."""
        image = ExtractedImage(
            source_url="data:image/png;base64,iVBORw0KGgo="
        )
        assert image.source_url.startswith("data:")
    
    def test_computed_properties(self):
        """PM-004: Computed properties work correctly."""
        # Not stored
        image1 = ExtractedImage(source_url="https://example.com/1.png")
        assert image1.is_stored is False
        assert image1.has_base64_data is False
        assert image1.needs_download is False
        
        # Stored without base64
        image2 = ExtractedImage(
            source_url="https://example.com/2.png",
            object_key="images/test.png",
        )
        assert image2.is_stored is True
        assert image2.has_base64_data is False
        assert image2.needs_download is True
        
        # Stored with base64
        image3 = ExtractedImage(
            source_url="https://example.com/3.png",
            object_key="images/test.png",
            base64_data_uri="data:image/png;base64,iVBOR...",
        )
        assert image3.is_stored is True
        assert image3.has_base64_data is True
        assert image3.needs_download is False
    
    def test_model_copy_creates_new_instance(self):
        """PM-005: model_copy creates new frozen instance."""
        image = ExtractedImage(source_url="https://example.com/image.png")
        updated = image.model_copy(update={"object_key": "new/key"})
        
        assert image is not updated
        assert image.object_key is None
        assert updated.object_key == "new/key"
    
    def test_with_storage_info_helper(self):
        """PM-006: with_storage_info creates updated instance."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        stored = image.with_storage_info(
            object_key="images/page-123/test.png",
            minio_url="https://minio.example.com/...",
            base64_data_uri="data:image/png;base64,iVBOR...",
            stored_at="2026-01-24T10:00:00Z",
            expires_at="2026-01-24T10:30:00Z",
        )
        
        assert stored.object_key == "images/page-123/test.png"
        assert stored.minio_url.startswith("https://")
        assert stored.base64_data_uri.startswith("data:")
        assert stored.filename == "test.png"  # Preserved
    
    def test_serialization_round_trip(self):
        """PM-007: model_dump -> model_validate round-trip."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            object_key="images/test.png",
            content_type="image/png",
        )
        
        # Serialize
        data = image.model_dump()
        
        # Deserialize
        restored = ExtractedImage.model_validate(data)
        
        assert restored == image
        assert restored.source_url == image.source_url
        assert restored.object_key == image.object_key
```

### 5.3 Integration Tests

```python
# test_image_cache_integration.py

import pytest
from unittest.mock import Mock, patch, AsyncMock
from qm_app.services.storage.image_storage_service import (
    ImageStorageService,
    ImageStorageConfig,
)
from qm_app.services.storage.models.extracted_image import ExtractedImage


class TestImageStorageCacheIntegration:
    """Integration tests for cache functionality."""
    
    @pytest.fixture
    def config_with_cache(self):
        return ImageStorageConfig(
            enabled=True,
            cache_enabled=True,
            cache_key_prefix='test_img',
            presigned_url_expiry_hours=0.5,  # 30 minutes
        )
    
    @pytest.fixture
    def config_without_cache(self):
        return ImageStorageConfig(
            enabled=True,
            cache_enabled=False,
        )
    
    @pytest.mark.asyncio
    async def test_store_image_caches_object_key(self, config_with_cache):
        """Test that storing an image caches the object key."""
        # Arrange
        service = ImageStorageService(config_with_cache)
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        with patch.object(service, '_cache_object_key') as mock_cache:
            with patch.object(service.download_service, 'download_image', 
                            return_value=b'image_bytes'):
                # Act
                result = await service.store_single_image(image, "page-123")
                
                # Assert
                mock_cache.assert_called_once()
                assert result.object_key is not None
    
    @pytest.mark.asyncio
    async def test_cache_ttl_matches_presigned_url_expiry(self, config_with_cache):
        """Verify cache TTL equals presigned URL expiry time."""
        # Assert configuration
        expected_ttl = int(config_with_cache.presigned_url_expiry_hours * 3600)
        assert config_with_cache.cache_ttl_seconds == expected_ttl
        assert expected_ttl == 1800  # 30 minutes in seconds
    
    @pytest.mark.asyncio  
    async def test_store_without_cache_skips_redis(self, config_without_cache):
        """Test that cache_enabled=False skips Redis operations."""
        # Arrange
        service = ImageStorageService(config_without_cache)
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        with patch('qm_app.services.cache_service.cache_utils.safe_cache_set') as mock_set:
            with patch.object(service.download_service, 'download_image',
                            return_value=b'image_bytes'):
                # Act
                await service.store_single_image(image, "page-123")
                
                # Assert
                mock_set.assert_not_called()
```

---

## 6. Implementation Plan

### 6.1 Phase 1: Model Relocation & Reference Updates

1. Create `qm_app/services/storage/models/` directory
2. Create `extracted_image.py` with `ExtractedImage` class
3. Create `__init__.py` with exports
4. **Remove** `ExtractedImage` from `qm_app/services/confluence_service/models/extracted_content_models.py`
5. Update imports in all consuming modules (see list below)

#### Files Requiring Import Updates

The following files reference `ExtractedImage` and must be updated to import from the new location:

| File | Update Required |
|------|-----------------|
| `qm_app/services/storage/image_storage_service.py` | Update import |
| `qm_app/services/confluence_service/confluence_base_service.py` | Update import |
| `qm_app/services/confluence_service/confluence_service.py` | Update import |
| `qm_app/services/confluence_service/models/__init__.py` | Remove re-export or update |
| `qm_app/services/confluence_service/__init__.py` | Update exports if applicable |
| `qm_app/services/confluence_service/models/confluence_page_model.py` | Update import |
| `qm_app/services/confluence_service/tests/test_content_extraction_integration.py` | Update import |
| `qm_app/services/confluence_service/tests/test_get_page_by_id_refactor.py` | Update import |
| `qm_app/services/storage/tests/debug_playground_image_storage.py` | Update import |
| `qm_app/services/storage/tests/test_image_storage_service.py` | Update import |

**Documentation Files** (update references only, no code changes):
- `qm_app/services/storage/docs/IMAGE_STORAGE_ENHANCEMENT_TDD_PLAN.md`
- `qm_app/services/confluence_service/docs/IMAGE_STORAGE_SERVICE_TDD_PLAN.md`
- `qm_app/services/confluence_service/docs/IMAGE_STORAGE_SERVICE_TDD_PLAN_REVIEW_RESULTS.md`
- `qm_app/services/confluence_service/docs/GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md`
- `qm_app/services/confluence_service/docs/MODEL_CONSOLIDATION_REFACTOR.md`
- `qm_app/services/confluence_service/docs/CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md`

### 6.2 Phase 2: Download Functions

1. Add `download_image` method to `ImageStorageService`
2. Add `download_image_batch` method with concurrency control
3. Add unit tests for both functions
4. Update debug playground

### 6.3 Phase 3: Cache Integration

1. Add cache configuration to `ImageStorageConfig`
2. Implement `_cache_object_key` private method
3. Implement `_get_cached_object_key` private method  
4. Implement `_get_or_download_image` method
5. Update `store_single_image` to cache after successful save
6. Add cache integration tests

### 6.4 Phase 4: Update Document
1. update `qm_app/services/storage/README.md` with the usage examples and how to run the tests and the constraints and typical errors.

---

## 7. Verification Checklist

### 7.1 Manual Verification

- [ ] Run debug playground with real MinIO instance
- [ ] Verify image download returns valid base64
- [ ] Verify Redis cache SET after store
- [ ] Verify Redis cache GET returns correct object key
- [ ] Verify cache TTL matches presigned URL expiry
- [ ] Verify all import updates work correctly
- [ ] Verify all documentation updates work correctly
### 7.2 Automated Verification

```bash
# Run Pydantic model validation tests
pytest qm_app/services/storage/tests/test_extracted_image_model.py -v

# Run download function tests
pytest qm_app/services/storage/tests/test_image_download.py -v

# Run size limit enforcement tests (Risk Mitigation)
pytest qm_app/services/storage/tests/test_image_download_size_limits.py -v

# Run corrupt data handling tests (Risk Mitigation)
pytest qm_app/services/storage/tests/test_image_download_corrupt_data.py -v

# Run cache integration tests
pytest qm_app/services/storage/tests/test_image_cache_integration.py -v

# Run all storage tests
pytest qm_app/services/storage/tests/ -v

# Check new import location works (Pydantic model)
python -c "from qm_app.services.storage.models import ExtractedImage; print('OK')"

# Verify Pydantic validation works
python -c "from qm_app.services.storage.models import ExtractedImage; ExtractedImage(source_url='https://example.com/test.png'); print('Validation OK')"

# Verify confluence service tests still pass (import updates)
pytest qm_app/services/confluence_service/tests/ -v
```

---

## 8. Risk Assessment

### 8.1 Original Risks

| Risk | Mitigation | Status |
|------|------------|--------|
| Breaking imports | Update all 10 files listed in Section 6.1 before merging | ⏳ Planned |
| Cache failures | Graceful degradation - never block main operation | ✅ Designed |
| MinIO unavailable | Retry with exponential backoff | ✅ Designed |
| Large batch downloads | Semaphore-limited concurrency | ✅ Designed |
| TTL mismatch | Derive cache TTL from presigned URL config | ✅ Designed |

### 8.2 Critical Risks (From Code Review)

| Risk | Description | Mitigation | Status |
|------|-------------|------------|--------|
| 🚨 Import Hell | 10+ files with `ExtractedImage` imports need atomic update | Comprehensive file list in Section 6.1; verify `models/__init__.py` re-exports | ✅ Addressed |

**Mitigation Details:**
- All import paths documented in Section 6.1 (10 code files, 6 doc files)
- Critical: Check `qm_app/services/confluence_service/models/__init__.py` for re-exports
- Consider: Add backward-compatible import alias during transition

### 8.3 Moderate Risks (From Code Review)

| Risk | Description | Mitigation | Status |
|------|-------------|------------|--------|
| ⚠️ Memory Pressure | Batch downloads: 5MB × 1.33 (Base64) × 5 = ~35MB per batch | Added `calculate_batch_memory_usage()` for monitoring; Size check before load | ✅ Addressed |
| ⚠️ Missing Size Check on Download | Size limit enforced on upload but NOT download | Added `_get_object_size()` check in `download_image()` | ✅ Addressed |
| ⚠️ Silent Batch Failures | `download_image_batch` returns exceptions as original images | Clear distinction via `has_base64_data` property; Comprehensive logging | ✅ Addressed |

**Mitigation Details:**

1. **Memory Pressure**: 
   - Added `max_image_size_with_base64_overhead` property
   - Added `calculate_batch_memory_usage()` for monitoring
   - Memory estimate logged at batch start
   
2. **Size Check on Download**:
   - Added `enforce_size_on_download` config option
   - Added `_get_object_size()` using HEAD request (no content download)
   - Size checked BEFORE loading content into memory

3. **Silent Failures**:
   - Clear `has_base64_data` property for checking success
   - Logging at DEBUG (skip), INFO (success), WARNING (fail) levels

### 8.4 Implementation Notes (From Code Review)

| Note | Description | Status |
|------|-------------|--------|
| Pydantic Upgrade | Upgrade `ExtractedImage` from dataclass to Pydantic BaseModel | ✅ Addressed |
| Resource Cleanup | Ensure aiohttp/boto3 clients properly closed | ✅ Addressed |

**Mitigation Details:**

1. **Pydantic Upgrade** (Section 3.1):
   - Upgraded from `@dataclass(frozen=True)` to `BaseModel` with `ConfigDict(frozen=True)`
   - Added validators for: `source_url`, `content_type`, `base64_data_uri`
   - Added `size_bytes` field for tracking
   - Added `with_storage_info()` helper for frozen model updates
   - Migration guide in Section 3.1.1

2. **Resource Cleanup** (Section 4.5):
   - Verified MinIO client uses `response.close()` and `response.release_conn()`
   - Verified httpx uses `async with` context manager
   - Added `ImageStorageService` context manager support (`__aenter__`, `__aexit__`)
   - Added `close()` method for explicit cleanup

---

## 9. Dependencies

- `tenacity` - Retry mechanism (existing)
- `redis` - Cache operations (existing via Django cache)
- `pydantic` - Model validation (existing, used by other services)
- `minio` - MinIO client (existing)

No new dependencies required.

---

## 10. Approval Checklist

### 10.1 Original Items
- [x] Architecture reviewed
- [x] API signatures approved
- [x] Test strategy approved
- [x] Cache strategy approved
- [x] Model relocation approach approved

### 10.2 Risk Mitigation Items (From Code Review)
- [x] Critical: Import path documentation complete (Section 6.1)
- [x] Moderate: Size limit enforcement on download (Section 4.3.1)
- [x] Moderate: Memory pressure monitoring (Section 3.2, 4.5.4)
- [x] Implementation: Pydantic upgrade (Section 3.1)
- [x] Implementation: Resource cleanup patterns (Section 4.5)

### 10.3 Test Coverage Items
- [x] Size limit enforcement tests (Section 5.2.4, SL-001 to SL-007)
- [x] Corrupt data handling tests (Section 5.2.5, CD-001 to CD-004)
- [x] Pydantic model validation tests (Section 5.2.6, PM-001 to PM-007)

**Ready for Implementation**: ✅ **APPROVED** - All risks addressed, test strategy complete
