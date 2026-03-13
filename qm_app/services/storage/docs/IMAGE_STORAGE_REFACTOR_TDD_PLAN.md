# Image Storage Service Refactoring - TDD Plan

## 1. Overview

This document outlines the test-driven design for refactoring `ImageStorageService` to provide clearer separation of concerns between downloading from source vs. downloading from storage, and implementing a "fetch-from-storage-first" pattern for store operations.

### 1.1 Objectives

1. **Clear function separation**:
   - `download_from_source(url)` - Download from original source URL (no cache, pure HTTP fetch)
   - `download_from_storage(image)` - Download from MinIO storage (replaces `download_image`)

2. **Store-with-storage-check pattern**:
   - Generate deterministic object key FIRST before any downloads
   - Try to fetch from storage (S3/MinIO) first
   - Only download from source if not in storage 
   - Cache object key (with deterministic hash) after successful store

3. **Breaking Changes** (No backward compatibility):
   - `download_image` → replaced by `download_from_storage`
   - `download_image_batch` → replaced by `download_from_storage_batch`
   - Callers must update to new function names

### 1.2 Current vs. New Workflow

**Current Store Workflow:**
```
store_single_image:
  1. Download from source URL
  2. Detect content type
  3. Build object key (timestamp-based, non-deterministic)
  4. Save to MinIO
  5. Generate presigned URL and base64
  6. Cache object key
  7. Return ExtractedImage
```

**New Store Workflow (Optimized with Fallback):**
```
store_single_image:
  1. Generate deterministic object_key FIRST (hash-based)
  2. Check cache for existing object key (using same hash)
  3. If cache HIT:
     - Try download from storage (S3)
     - If base64_data_uri populated → Return ExtractedImage ✓
     - If base64_data_uri NOT populated → FALLBACK to Step 5 (source download)
  4. If cache MISS, check storage directly:
     - If exists in storage → try download from storage
       - If base64_data_uri populated → cache key, Return ✓
       - If base64_data_uri NOT populated → FALLBACK to Step 5
     - If NOT exists → go to Step 5
  5. FALLBACK: Download from source (with size check)
     - Check size BEFORE downloading full content (HEAD request if supported)
     - Download image bytes
     - Save to MinIO, cache key
     - Return ExtractedImage
```

### 1.3 Key Enhancement: Fallback to Source Download

**Problem**: Storage download can fail for various reasons:
- Object corrupted or deleted outside our control
- MinIO temporary unavailability
- Network issues during download
- Size check rejection (but source may have been re-uploaded smaller)

**Solution**: After `download_from_storage`, if `base64_data_uri` is still not populated, fall back to downloading from source:

```python
# Fallback pattern
result = await self.download_from_storage(image_with_key)
if not result.has_base64_data:
    # Storage download failed, fallback to source
    logger.info(f"Storage download failed for {filename}, falling back to source")
    image_bytes = await self.download_from_source(image.source_url)
    # ... save and return
```

### 1.4 Key Enhancement: Size Check for Source Downloads

**Problem**: Downloading large images from source can:
- Exhaust memory (OOM)
- Block other operations
- Waste bandwidth for images that will be rejected later

**Solution**: Enforce size limits BEFORE downloading full content:

```python
# Size check pattern for source downloads
async def download_from_source(self, url, credentials=None):
    # SIZE CHECK: Use HEAD request to check Content-Length if available
    if self.config.enforce_size_on_download:
        content_length = await self._get_source_content_length(url)
        if content_length and content_length > self.config.max_image_size_bytes:
            logger.warning(f"Skipping oversized source image: {content_length} bytes")
            return None
    
    # Proceed with download
    return await self.download_service.download_image(url)
```

---

## 1.5 Model Enhancement: Skip Reason Tracking

**Problem**: When an image fetch is skipped (too large) or fails (network error), callers need to know WHY the image wasn't processed. Currently, they can only check if `base64_data_uri` is `None`, but don't know the reason.

**Solution**: Add `skip_reason` field to `ExtractedImage` model.

### 1.5.1 New Field: `skip_reason`

```python
skip_reason: Optional[str] = Field(
    default=None,
    description="Reason why image fetch was skipped or failed. None if processed successfully."
)
```

### 1.5.2 New Computed Property: `is_skipped`

```python
@computed_field
@property
def is_skipped(self) -> bool:
    """Check if image fetch was skipped or failed."""
    return self.skip_reason is not None
```

### 1.5.3 Skip Reason Values

| Scenario | `skip_reason` Value | Description |
|----------|---------------------|-------------|
| Processed successfully | `None` | Image fetched and stored |
| Size exceeds limit (HEAD check) | `"size_exceeds_limit"` | Pre-download HEAD request showed image too large |
| Size exceeds limit (during download) | `"size_exceeds_limit"` | Image exceeded limit during streaming download |
| Network timeout | `"network_timeout"` | HTTP request timed out |
| Source not found | `"source_not_found"` | HTTP 404 response |
| Storage download failed | `"storage_download_failed"` | MinIO/S3 retrieval failed |
| Unsupported format | `"unsupported_content_type"` | MIME type not supported |
| Download failed (generic) | `"download_failed"` | Generic download failure |

### 1.5.4 Updated `with_storage_info` Method

```python
def with_storage_info(
    self,
    minio_url: Optional[str] = None,
    base64_data_uri: Optional[str] = None,
    object_key: Optional[str] = None,
    stored_at: Optional[str] = None,
    expires_at: Optional[str] = None,
    content_type: Optional[str] = None,
    size_bytes: Optional[int] = None,
    skip_reason: Optional[str] = None,  # NEW
) -> 'ExtractedImage':
    """Create new instance with storage info populated."""
    return self.model_copy(
        update={
            k: v
            for k, v in {
                'minio_url': minio_url,
                'base64_data_uri': base64_data_uri,
                'object_key': object_key,
                'stored_at': stored_at,
                'expires_at': expires_at,
                'content_type': content_type or self.content_type,
                'size_bytes': size_bytes,
                'skip_reason': skip_reason,  # NEW
            }.items()
            if v is not None
        }
    )
```

### 1.5.5 New Factory Method: `with_skip_reason`

```python
def with_skip_reason(self, reason: str) -> 'ExtractedImage':
    """
    Create new instance marked as skipped with the given reason.
    
    Convenience method for marking images that couldn't be processed.
    
    Args:
        reason: Why the image was skipped (e.g., "size_exceeds_limit")
    
    Returns:
        New ExtractedImage with skip_reason set
    
    Example:
        if content_length > max_size:
            return image.with_skip_reason("size_exceeds_limit")
    """
    return self.model_copy(update={'skip_reason': reason})
```

### 1.5.6 Usage in Store Operation

```python
# In store_single_image - when source download returns None due to size
image_bytes = await self.download_from_source(image.source_url)
if image_bytes is None:
    # Check if it was a size issue
    content_length = await self._get_source_content_length(image.source_url)
    if content_length and content_length > self.config.max_image_size_bytes:
        logger.warning(f"Image skipped: size {content_length} exceeds limit")
        return image.with_skip_reason("size_exceeds_limit")
    else:
        logger.warning(f"Image download failed: {image.source_url}")
        return image.with_skip_reason("download_failed")
```

### 1.5.7 Caller Usage Example

```python
# After store operation
result = await storage.store_single_image(image, context_id)

if result.is_skipped:
    logger.warning(f"Image not processed: {result.skip_reason}")
    # Handle skipped image (e.g., show placeholder, log for review)
elif result.has_base64_data:
    # Use the image data
    llm_request = {"image_url": result.base64_data_uri}
```

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          ImageStorageService (Refactored)                        │
│                                                                                  │
│  ┌─────────────────────────┐    ┌──────────────────────────┐                    │
│  │   Source Operations     │    │   Storage Operations     │                    │
│  │                         │    │                          │                    │
│  │ • download_from_source  │    │ • download_from_storage  │                    │
│  │   (HTTP → bytes)        │    │   (S3 → base64)          │                    │
│  │                         │    │                          │                    │
│  └──────────┬──────────────┘    └──────────┬───────────────┘                    │
│             │                              │                                     │
│             └───────────────┬──────────────┘                                     │
│                             ▼                                                    │
│  ┌─────────────────────────────────────────────────────────────────────────────┐│
│  │                     Unified Store Operation                                 ││
│  │                                                                             ││
│  │  store_single_image / store_images_batch                                    ││
│  │  ┌───────────────────────────────────────────────────────────────────────┐ ││
│  │  │ 1. Generate deterministic object_key (hash-based)                     │ ││
│  │  │ 2. Check cache (using same hash) → download_from_storage if HIT       │ ││
│  │  │ 3. Check S3 directly if cache MISS                                    │ ││
│  │  │ 4. download_from_source + save if NOT in S3                           │ ││
│  │  │ 5. Cache object_key (with hash) after save                            │ ││
│  │  └───────────────────────────────────────────────────────────────────────┘ ││
│  └─────────────────────────────────────────────────────────────────────────────┘│
│                                      │                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────┐│
│  │                         Cache Layer (Redis)                                 ││
│  │  Key Format: {prefix}:{deterministic_hash}                                  ││
│  │  Value: object_key                                                          ││
│  │  • _cache_object_key()     - Cache after S3 save (uses hash)               ││
│  │  • _get_cached_object_key() - Lookup before S3 check (uses same hash)       ││
│  └─────────────────────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 2.1 Key Design: Deterministic Hash

Both **object_key** and **cache_key** use the same deterministic hash:

```
Input: (context_id, filename) → hash = sha256(f"{context_id}:{filename}")[:12]

Object Key: {prefix}/{context_id}/{hash}_{filename}
Cache Key:  {cache_prefix}:{hash}

Example:
  context_id = "page-123"
  filename = "screenshot.png"
  hash = "a1b2c3d4e5f6"
  
  Object Key: confluence-images/page-123/a1b2c3d4e5f6_screenshot.png
  Cache Key:  confluence_img:a1b2c3d4e5f6
```

This ensures:
- Same inputs always produce same keys
- Cache lookups directly map to S3 objects
- Deduplication of identical images

### 2.2 Data Flow Diagram (New Store Operation with Fallback)

```
┌───────────────────────────────────────────────────────────────────────────────────────┐
│                    store_single_image (Refactored Flow with Fallback)                 │
│                                                                                       │
│  Input: ExtractedImage(source_url, filename)                                          │
│                                                                                       │
│  ┌───────────────────────────────────────────────────────────────────────────────┐   │
│  │ Step 1: Generate deterministic hash and object_key                            │   │
│  │         hash = sha256(f"{context_id}:{filename}")[:12]                        │   │
│  │         object_key = f"{prefix}/{context_id}/{hash}_{filename}"               │   │
│  └───────────────────────────────────────────────────────────────────────────────┘   │
│                               │                                                       │
│                               ▼                                                       │
│  ┌───────────────────────────────────────────────────────────────────────────────┐   │
│  │ Step 2: Check Redis cache using same hash                                     │   │
│  │         cache_key = f"{cache_prefix}:{hash}"                                  │   │
│  │         cached_object_key = safe_cache_get(cache_key)                         │   │
│  └───────────────────────────────────────────────────────────────────────────────┘   │
│                               │                                                       │
│              ┌────────────────┴────────────────┐                                      │
│              │ Cache HIT?                      │                                      │
│              ▼ YES                             ▼ NO                                   │
│  ┌───────────────────────────┐    ┌───────────────────────────────┐                  │
│  │ download_from_storage()   │    │ Step 3: Check S3 directly     │                  │
│  └─────────────┬─────────────┘    │ storage_service.file_exists() │                  │
│                │                  └───────────────────────────────┘                  │
│                │                              │                                       │
│                │             ┌────────────────┴────────────────┐                      │
│                │             │ Exists in S3?                   │                      │
│                │             ▼ YES                             ▼ NO                   │
│                │ ┌───────────────────────────┐                 │                      │
│                │ │ download_from_storage()   │                 │                      │
│                │ │ Cache object_key (hash)   │                 │                      │
│                │ └─────────────┬─────────────┘                 │                      │
│                │               │                               │                      │
│                ▼               ▼                               │                      │
│  ┌─────────────────────────────────────────────────┐          │                      │
│  │ FALLBACK CHECK: has_base64_data?                │          │                      │
│  │                                                 │          │                      │
│  │ YES → Return ExtractedImage ✓                   │          │                      │
│  │ NO  → Continue to Step 4 (download from source) │──────────┤                      │
│  └─────────────────────────────────────────────────┘          │                      │
│                                                               │                      │
│                                                               ▼                      │
│                  ┌────────────────────────────────────────────────────────────────┐  │
│                  │ Step 4: Download from source (with SIZE CHECK)                 │  │
│                  │                                                                │  │
│                  │ 4a. SIZE CHECK: HEAD request to get Content-Length             │  │
│                  │     If size > max_image_size_bytes → Return original (skip)    │  │
│                  │                                                                │  │
│                  │ 4b. download_from_source() → get image_bytes                   │  │
│                  │                                                                │  │
│                  │ 4c. Save to S3, generate presigned URL, base64                 │  │
│                  │                                                                │  │
│                  │ 4d. Cache object_key (hash)                                    │  │
│                  │                                                                │  │
│                  │ 4e. Return ExtractedImage ✓                                    │  │
│                  └────────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. API Specifications

### 3.1 New Function: `download_from_source`

**Purpose**: Download image from original source URL (HTTP/HTTPS) with **pre-download size check**. No caching involved - this is a pure HTTP fetch operation using `ImageDownloadService`.

```python
async def download_from_source(
    self,
    url: str,
    credentials: Optional[Dict[str, str]] = None,
) -> Tuple[Optional[bytes], Optional[str]]:
    """
    Download image from original source URL with size check.
    
    This is a pure HTTP download operation with no caching.
    Uses ImageDownloadService which handles:
    - HTTP Basic Auth (if credentials provided)
    - Automatic retry with exponential backoff
    - Circuit breaker for resilience
    
    SIZE CHECK (Pre-Download):
        If config.enforce_size_on_download is True:
        - Sends HEAD request to get Content-Length BEFORE downloading
        - If Content-Length > max_image_size_bytes → returns (None, "size_exceeds_limit")
        - If Content-Length unavailable → proceeds with download (size checked during download)
    
    Args:
        url: Source image URL (http/https)
        credentials: Optional dict with 'username' and 'password' for Basic Auth
    
    Returns:
        Tuple of (image_bytes, skip_reason):
        - (bytes, None) if download successful
        - (None, "size_exceeds_limit") if image too large
        - (None, "download_failed") if download failed
        - (None, "source_not_found") if 404 response
        - (None, "network_timeout") if request timed out
    
    Note:
        - No caching: Each call makes a fresh HTTP request
        - Use download_from_storage() if image is already in S3
        - Size limited by config.max_image_size_bytes
    
    Example:
        image_bytes, skip_reason = await storage.download_from_source(
            "https://confluence.example.com/download/attachments/123/image.png",
            credentials={"username": "user", "password": "token"}
        )
        if image_bytes:
            content_type = storage.download_service.detect_mime_type(url, image_bytes)
        elif skip_reason:
            return image.with_skip_reason(skip_reason)
    """
```

**Implementation:**
```python
async def download_from_source(
    self,
    url: str,
    credentials: Optional[Dict[str, str]] = None,
) -> Tuple[Optional[bytes], Optional[str]]:
    """Download image from original source URL with pre-download size check."""
    if not url:
        logger.debug("download_from_source: No URL provided")
        return None, "download_failed"
    
    # Set credentials if provided
    if credentials:
        self.set_credentials(credentials)
    
    try:
        # SIZE CHECK: Verify image size BEFORE downloading full content
        if self.config.enforce_size_on_download:
            content_length = await self._get_source_content_length(url)
            if content_length and content_length > self.config.max_image_size_bytes:
                logger.warning(
                    f"Skipping oversized source image {url[:100]}...: "
                    f"{content_length} bytes > {self.config.max_image_size_bytes} max"
                )
                return None, "size_exceeds_limit"
        
        # Proceed with download (ImageDownloadService also enforces size during download)
        image_bytes = await self.download_service.download_image(url)
        if image_bytes:
            logger.info(
                f"Downloaded image from source: {url[:100]}... "
                f"({len(image_bytes)} bytes)"
            )
            return image_bytes, None
        
        # Download returned None (could be size limit during streaming)
        return None, "download_failed"
        
    except TimeoutError:
        logger.error(f"Timeout downloading from source {url}")
        return None, "network_timeout"
    except Exception as e:
        error_str = str(e).lower()
        if "404" in error_str or "not found" in error_str:
            logger.warning(f"Source not found: {url}")
            return None, "source_not_found"
        logger.error(f"Failed to download from source {url}: {e}")
        return None, "download_failed"
```

### 3.1.1 New Helper: `_get_source_content_length`

**Purpose**: Get content length from source URL via HEAD request before downloading.

```python
async def _get_source_content_length(
    self,
    url: str,
) -> Optional[int]:
    """
    Get Content-Length from source URL via HEAD request.
    
    Used for pre-download size check to avoid downloading oversized images.
    
    Args:
        url: Source image URL
    
    Returns:
        Content-Length in bytes or None if:
        - HEAD request failed
        - Server doesn't return Content-Length header
        - URL is invalid
    
    Note:
        - Uses same credentials as download_service
        - Failure returns None (allows download to proceed with streaming size check)
        - This is a lightweight check - only fetches headers, not content
    
    Example:
        size = await self._get_source_content_length("https://example.com/image.png")
        if size and size > self.config.max_image_size_bytes:
            logger.warning(f"Image too large: {size} bytes")
            return None
    """
    try:
        import httpx
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Use same auth as download service if available
            auth = None
            if self._download_service and self._download_service.auth:
                auth = self._download_service.auth
            
            response = await client.head(url, auth=auth, follow_redirects=True)
            
            if response.status_code == 200:
                content_length = response.headers.get('content-length')
                if content_length:
                    size = int(content_length)
                    logger.debug(f"Source content length for {url[:80]}...: {size} bytes")
                    return size
            
            # HEAD not supported or no Content-Length - allow download to proceed
            logger.debug(f"Could not get content length for {url[:80]}...")
            return None
            
    except Exception as e:
        logger.debug(f"HEAD request failed for {url[:80]}...: {e}")
        return None
```

### 3.2 Renamed Function: `download_from_storage` (replaces `download_image`)

**Purpose**: Download image from MinIO storage (S3) and return as base64 data URI. This function retrieves already-stored images.

> **Breaking Change**: This replaces `download_image()`. No backward compatibility alias provided.

```python
async def download_from_storage(
    self,
    image: 'ExtractedImage',
) -> 'ExtractedImage':
    """
    Download image from MinIO storage and populate base64_data_uri.
    
    This function retrieves an already-stored image from MinIO using its
    object_key and converts it to a base64 data URI for LLM vision model processing.
    
    REPLACES download_image() - callers must update to new name.
    
    Function naming clarity:
    - download_from_source(): HTTP fetch from original URL
    - download_from_storage(): S3 fetch from MinIO
    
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
    
    Example:
        stored_image = await storage.store_single_image(image, context_id)
        image_with_data = await storage.download_from_storage(stored_image)
        if image_with_data.base64_data_uri:
            llm_request = {"image_url": image_with_data.base64_data_uri}
    """
```

**Implementation:**
```python
async def download_from_storage(
    self,
    image: 'ExtractedImage',
) -> 'ExtractedImage':
    """Download image from MinIO storage and populate base64_data_uri."""
    if not image.object_key:
        logger.debug(f"download_from_storage: image {image.filename} has no object_key")
        return image
    
    if image.has_base64_data:
        logger.debug(f"download_from_storage: image {image.filename} already has base64 data")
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
            logger.info(f"Downloaded from storage: {image.object_key}")
            return image.with_storage_info(base64_data_uri=base64_uri)
    
    except Exception as e:
        logger.warning(f"Failed to download image {image.object_key}: {e}")
    
    return image
```

### 3.3 New Helper: `_generate_deterministic_hash`

**Purpose**: Generate deterministic hash for both object keys and cache keys.

```python
def _generate_deterministic_hash(
    self,
    context_id: str,
    filename: str,
) -> str:
    """
    Generate deterministic hash for object key and cache key.
    
    This hash is used for:
    1. Object key generation: {prefix}/{context_id}/{hash}_{filename}
    2. Cache key generation: {cache_prefix}:{hash}
    
    Using the same hash ensures cache lookups directly map to S3 objects.
    
    Args:
        context_id: Context identifier (page_id, issue_key)
        filename: Image filename
    
    Returns:
        12-character hex hash string
    
    Example:
        hash = self._generate_deterministic_hash("page-123", "image.png")
        # Returns: "a1b2c3d4e5f6"
    """
    import hashlib
    
    key_input = f"{context_id}:{filename}"
    return hashlib.sha256(key_input.encode()).hexdigest()[:12]
```

### 3.4 Updated Helper: `_generate_object_key`

**Purpose**: Generate deterministic object key using the hash.

```python
def _generate_object_key(
    self,
    context_id: str,
    filename: str,
) -> str:
    """
    Generate deterministic object key for image storage.
    
    Key Format: {prefix}/{context_id}/{hash}_{filename}
    
    Uses _generate_deterministic_hash for consistency with cache keys.
    
    Args:
        context_id: Context identifier (page_id, issue_key)
        filename: Image filename
    
    Returns:
        Object key string
    
    Example:
        key = self._generate_object_key("page-123", "image.png")
        # Returns: "confluence-images/page-123/a1b2c3d4e5f6_image.png"
    """
    from qm_app.services.image_convert_service.minio_storage_service import (
        MinIOStorageService,
    )
    
    key_hash = self._generate_deterministic_hash(context_id, filename)
    safe_context = MinIOStorageService.sanitize_path_component(context_id)
    safe_filename = MinIOStorageService.sanitize_path_component(filename)
    
    return f"{self.config.object_key_prefix}/{safe_context}/{key_hash}_{safe_filename}"
```

### 3.5 Updated Cache Functions (Using Deterministic Hash)

```python
def _cache_object_key(
    self,
    object_key: str,
    context_id: str,
    filename: str,
) -> bool:
    """
    Cache object key to Redis after successful S3 save.
    
    Cache key uses deterministic hash for consistent lookups:
    - cache_key = {cache_prefix}:{hash}
    - hash = sha256(f"{context_id}:{filename}")[:12]
    
    Args:
        object_key: MinIO object key to cache as value
        context_id: Context identifier (page_id, issue_key, etc.)
        filename: Image filename (used for hash generation)
    
    Returns:
        True if cached successfully, False otherwise
    """
    if not self.config.cache_enabled:
        return False
    
    try:
        from qm_app.services.cache_service.cache_utils import safe_cache_set
        
        # Generate cache key using deterministic hash
        key_hash = self._generate_deterministic_hash(context_id, filename)
        cache_key = f"{self.config.cache_key_prefix}:{key_hash}"
        
        logger.debug(f"Caching object key: {cache_key} -> {object_key}")
        
        success = safe_cache_set(
            cache_key,
            object_key,
            timeout=self.config.cache_ttl_seconds,
        )
        
        if success:
            logger.info(f"Cached object key for {filename} (hash: {key_hash})")
        else:
            logger.warning(f"Failed to cache object key for {filename}")
        
        return success
    
    except Exception as e:
        logger.warning(f"Cache operation failed, continuing without cache: {e}")
        return False


def _get_cached_object_key(
    self,
    context_id: str,
    filename: str,
) -> Optional[str]:
    """
    Retrieve cached object key from Redis using deterministic hash.
    
    Cache key format: {cache_prefix}:{hash}
    
    Args:
        context_id: Context identifier
        filename: Image filename
    
    Returns:
        Cached object key or None if not found/expired
    """
    if not self.config.cache_enabled:
        return None
    
    try:
        from qm_app.services.cache_service.cache_utils import safe_cache_get
        
        # Generate cache key using deterministic hash
        key_hash = self._generate_deterministic_hash(context_id, filename)
        cache_key = f"{self.config.cache_key_prefix}:{key_hash}"
        
        cached_key = safe_cache_get(cache_key)
        
        if cached_key:
            logger.debug(f"Cache HIT for {filename} (hash: {key_hash})")
        else:
            logger.debug(f"Cache MISS for {filename} (hash: {key_hash})")
        
        return cached_key
    
    except Exception as e:
        logger.warning(f"Cache retrieval failed: {e}")
        return None
```

### 3.6 New Helper: `_try_storage_download_with_fallback`

**Purpose**: Extract repeated fallback logic into a DRY helper method.

> **Design Decision**: This helper resolves the DRY violation identified in review, where the "attempt storage download with fallback check" pattern was repeated in both Cache HIT and S3 Direct HIT scenarios.

```python
async def _try_storage_download_with_fallback(
    self,
    image: 'ExtractedImage',
    object_key: str,
    context_id: str,
    filename: str,
    source: str,  # "cache" or "s3" for logging
    should_cache_on_success: bool = False,
) -> Tuple[Optional['ExtractedImage'], bool]:
    """
    Attempt storage download with fallback check.
    
    This helper extracts the repeated "try storage download, check if successful,
    return or fallback" pattern used in both Cache HIT and S3 HIT scenarios.
    
    Args:
        image: Original ExtractedImage to populate
        object_key: MinIO object key to download from
        context_id: Context identifier for caching
        filename: Filename for caching and logging
        source: Source of the object_key ("cache" or "s3") for logging
        should_cache_on_success: If True, cache the object_key on successful download
    
    Returns:
        Tuple of (result, should_fallback):
        - (ExtractedImage with base64, False) if storage download succeeded
        - (None, True) if storage download failed and should fallback to source
    
    Example:
        result, should_fallback = await self._try_storage_download_with_fallback(
            image, cached_key, context_id, filename, source="cache"
        )
        if not should_fallback:
            return result  # Success, return immediately
        # Otherwise, continue to fallback path...
    """
    logger.info(f"{source.upper()} HIT for {filename}, trying download from storage")
    image_with_key = image.with_storage_info(object_key=object_key)
    result = await self.download_from_storage(image_with_key)
    
    if result.has_base64_data:
        # Success - optionally cache and return
        if should_cache_on_success:
            self._cache_object_key(object_key, context_id, filename)
        return result, False  # No fallback needed
    else:
        # Storage download failed - signal fallback
        logger.info(
            f"Storage download failed for {filename} ({source} HIT), "
            "falling back to source download"
        )
        return None, True  # Trigger fallback
```

### 3.7 Refactored Function: `store_single_image`

**Purpose**: Store image with storage-first check pattern **and fallback to source**.

> **DRY Principle Applied**: Uses `_try_storage_download_with_fallback` helper to avoid repeating the fallback check logic.

```python
async def store_single_image(
    self,
    image: 'ExtractedImage',
    context_id: str,
) -> 'ExtractedImage':
    """
    Download and store a single image to MinIO with storage-first check and fallback.
    
    New Optimized Flow with Fallback:
        1. Generate deterministic hash and object_key FIRST
        2. Check cache for existing object_key (using same hash)
        3. If cache HIT → try download from storage (via helper)
           - If base64_data_uri populated → return
           - If base64_data_uri NOT populated → FALLBACK to Step 5
        4. If cache MISS → check S3 directly
           - If exists in S3 → try download from storage (via helper)
             - If base64_data_uri populated → cache key, return
             - If base64_data_uri NOT populated → FALLBACK to Step 5
           - If NOT exists → go to Step 5
        5. FALLBACK: Download from source (with pre-download size check)
           - SIZE CHECK via HEAD request
           - Download, save to S3, cache key, return
    
    Fallback Scenarios:
        - Storage download returns image without base64_data_uri
        - S3 object corrupted or deleted
        - MinIO temporarily unavailable
        - Network issues during storage download
    
    Benefits:
        - Avoids redundant downloads if image already stored AND retrievable
        - Falls back gracefully if storage retrieval fails
        - Pre-download size check prevents OOM from large images
        - Deterministic hash ensures cache and S3 keys match
        - DRY: Uses _try_storage_download_with_fallback helper
    
    Args:
        image: ExtractedImage to store
        context_id: Context identifier (page_id, issue_key, etc.)
    
    Returns:
        NEW ExtractedImage with storage fields populated,
        or original image unchanged on failure.
    """
    if not self.config.enabled or not image.source_url:
        return image
    
    try:
        filename = image.filename or 'image'
        
        # STEP 1: Generate deterministic object_key FIRST
        object_key = self._generate_object_key(context_id, filename)
        logger.debug(f"Generated object_key: {object_key}")
        
        # STEP 2: Check cache for existing object_key (uses same hash)
        cached_key = self._get_cached_object_key(context_id, filename)
        if cached_key:
            # DRY: Use helper for storage download with fallback check
            result, should_fallback = await self._try_storage_download_with_fallback(
                image=image,
                object_key=cached_key,
                context_id=context_id,
                filename=filename,
                source="cache",
                should_cache_on_success=False,  # Already cached
            )
            if not should_fallback:
                return result  # Success, return immediately
            # Fall through to Step 5 (fallback)
        
        # STEP 3: Check S3 directly (cache MISS or storage download failed)
        if not cached_key and self.storage_service.file_exists(object_key):
            # DRY: Use helper for storage download with fallback check
            result, should_fallback = await self._try_storage_download_with_fallback(
                image=image,
                object_key=object_key,
                context_id=context_id,
                filename=filename,
                source="s3",
                should_cache_on_success=True,  # Cache for next time
            )
            if not should_fallback:
                return result  # Success, return immediately
            # Fall through to Step 5 (fallback)
        
        # STEP 4/5: Download from source (with SIZE CHECK) and save
        # This is reached when:
        # - Cache MISS and S3 MISS (normal path)
        # - Cache HIT but storage download failed (fallback)
        # - S3 HIT but storage download failed (fallback)
        logger.info(f"Downloading from source: {image.source_url[:100]}...")
        
        # download_from_source includes pre-download size check
        image_bytes, skip_reason = await self.download_from_source(image.source_url)
        if not image_bytes:
            logger.warning(f"Failed to download from source: {image.source_url} ({skip_reason})")
            return image.with_skip_reason(skip_reason or "download_failed")
        
        # Detect content type
        content_type = self.download_service.detect_mime_type(
            image.source_url, image_bytes
        )
        
        # Save to MinIO (may overwrite corrupted file)
        self.storage_service.save_file(
            object_key=object_key,
            file_data=image_bytes,
            content_type=content_type,
            metadata={
                'source_url': image.source_url,
                'context_id': context_id,
                'stored_at': datetime.now(timezone.utc).isoformat(),
            }
        )
        
        # Generate presigned URL
        minio_url = self.storage_service.get_presigned_url(
            object_key=object_key,
            expiry_hours=max(1, int(self.config.presigned_url_expiry_hours))
        )
        
        # Generate base64 data URI
        base64_data_uri = generate_base64_data_uri(image_bytes, content_type)
        
        stored_at = datetime.now(timezone.utc)
        expires_at = stored_at + timedelta(hours=self.config.presigned_url_expiry_hours)
        
        # Cache the object key (uses same hash as object_key)
        self._cache_object_key(object_key, context_id, filename)
        
        logger.info(
            f"Stored image to MinIO: {object_key} "
            f"({len(image_bytes)} bytes, {content_type})"
        )
        
        return image.with_storage_info(
            minio_url=minio_url,
            base64_data_uri=base64_data_uri,
            object_key=object_key,
            stored_at=stored_at.isoformat(),
            expires_at=expires_at.isoformat(),
            content_type=content_type,
            size_bytes=len(image_bytes),
        )
        
    except Exception as e:
        logger.error(f"Failed to store image {image.source_url}: {e}")
        return image
```

### 3.8 Batch Operations

> **IMPORTANT (Per Review)**: All batch operations MUST use `asyncio.Semaphore` to prevent flooding MinIO/Redis/Source. This applies to `download_from_source_batch`, `download_from_storage_batch`, AND `store_images_batch`.

```python
async def download_from_source_batch(
    self,
    urls: List[str],
    credentials: Optional[Dict[str, str]] = None,
) -> Dict[str, Tuple[Optional[bytes], Optional[str]]]:
    """
    Download multiple images from source URLs concurrently.
    
    Args:
        urls: List of source URLs
        credentials: Optional credentials for authenticated downloads
    
    Returns:
        Dict mapping URL to (image_bytes, skip_reason) tuple:
        - (bytes, None) if successful
        - (None, "size_exceeds_limit") if too large
        - (None, "download_failed") if failed
        - etc.
    
    Concurrency Control:
        Uses asyncio.Semaphore(config.max_concurrent_downloads) to prevent
        overwhelming source servers with too many simultaneous requests.
    """
    if credentials:
        self.set_credentials(credentials)
    
    semaphore = asyncio.Semaphore(self.config.max_concurrent_downloads)
    
    async def download_with_semaphore(
        url: str
    ) -> Tuple[str, Tuple[Optional[bytes], Optional[str]]]:
        async with semaphore:
            result = await self.download_from_source(url)
            return (url, result)
    
    tasks = [download_with_semaphore(url) for url in urls]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    return {
        url: data if not isinstance(data, BaseException) else (None, "download_failed")
        for url, data in results
    }


async def download_from_storage_batch(
    self,
    images: 'List[ExtractedImage]',
) -> 'List[ExtractedImage]':
    """
    Download multiple images from MinIO storage concurrently.
    
    REPLACES download_image_batch() - callers must update.
    
    Args:
        images: List of ExtractedImage with object_key populated
    
    Returns:
        List of ExtractedImage with base64_data_uri populated
    
    Memory Management:
        - Uses calculate_batch_memory_usage to estimate peak memory
        - Logs memory estimate before starting batch
        - Semaphore limits concurrent downloads to prevent memory spikes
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
        f"estimated max memory: {estimated_memory / (1024 * 1024):.1f}MB"
    )
    
    semaphore = asyncio.Semaphore(self.config.max_concurrent_downloads)
    
    async def download_with_semaphore(img: 'ExtractedImage') -> 'ExtractedImage':
        async with semaphore:
            return await self.download_from_storage(img)
    
    results = await asyncio.gather(
        *[download_with_semaphore(img) for img in images],
        return_exceptions=True
    )
    
    # Handle results - return original on exception
    processed: List['ExtractedImage'] = []
    for r, img in zip(results, images):
        if isinstance(r, ExtractedImage):
            processed.append(r)
        else:
            logger.warning(f"Download failed for {img.object_key}: {r}")
            processed.append(img)
    
    success_count = sum(1 for r in processed if r.has_base64_data)
    logger.info(f"Downloaded {success_count}/{len(images)} images from MinIO")
    
    return processed


async def store_images_batch(
    self,
    images: 'List[ExtractedImage]',
    context_id: str,
) -> 'List[ExtractedImage]':
    """
    Store multiple images to MinIO with concurrency control.
    
    CRITICAL: Uses semaphore to prevent flooding MinIO/Redis/Source.
    
    Each image goes through the full store_single_image flow:
    1. Check cache → try storage download (with fallback)
    2. Check S3 → try storage download (with fallback)  
    3. Download from source → save to S3 → cache
    
    Args:
        images: List of ExtractedImage to store
        context_id: Context identifier (page_id, issue_key, etc.)
    
    Returns:
        List of ExtractedImage with storage fields populated
    
    Concurrency Control:
        - Semaphore limits concurrent operations to max_concurrent_downloads
        - Prevents overwhelming MinIO with simultaneous uploads
        - Prevents Redis cache operations from becoming bottleneck
        - Prevents source server from rate limiting
    
    Memory Management:
        - Peak memory = max_concurrent_downloads × max_image_size_bytes
        - With defaults (10 concurrent, 5MB max): ~50MB peak memory
        - Adjust max_concurrent_downloads based on available memory
    
    Example:
        results = await storage.store_images_batch(
            images=[img1, img2, img3],
            context_id="page-123"
        )
        stored = [r for r in results if r.has_base64_data]
        skipped = [r for r in results if r.is_skipped]
    """
    if not images:
        return []
    
    if not self.config.enabled:
        logger.debug("Storage disabled, returning images unchanged")
        return images
    
    # Log memory estimate for monitoring
    concurrent_count = min(len(images), self.config.max_concurrent_downloads)
    estimated_memory = self.config.calculate_batch_memory_usage(concurrent_count)
    logger.info(
        f"Starting batch store: {len(images)} images, "
        f"max concurrent: {self.config.max_concurrent_downloads}, "
        f"estimated peak memory: {estimated_memory / (1024 * 1024):.1f}MB"
    )
    
    # CRITICAL: Use semaphore to prevent flooding services
    semaphore = asyncio.Semaphore(self.config.max_concurrent_downloads)
    
    async def store_with_semaphore(img: 'ExtractedImage') -> 'ExtractedImage':
        async with semaphore:
            return await self.store_single_image(img, context_id)
    
    results = await asyncio.gather(
        *[store_with_semaphore(img) for img in images],
        return_exceptions=True
    )
    
    # Handle results - return original on exception
    processed: List['ExtractedImage'] = []
    for r, img in zip(results, images):
        if isinstance(r, ExtractedImage):
            processed.append(r)
        else:
            logger.warning(f"Store failed for {img.source_url}: {r}")
            processed.append(img.with_skip_reason("store_failed"))
    
    # Log summary statistics
    success_count = sum(1 for r in processed if r.has_base64_data)
    skipped_count = sum(1 for r in processed if r.is_skipped)
    logger.info(
        f"Batch store complete: {success_count}/{len(images)} stored, "
        f"{skipped_count} skipped"
    )
    
    return processed
```

---

## 4. Logging Strategy

### 4.1 Log Levels

| Level | Usage | Example |
|-------|-------|---------|
| DEBUG | Cache hits/misses, hash generation | `logger.debug(f"Cache HIT for {filename} (hash: {key_hash})")` |
| INFO | Successful operations, storage decisions | `logger.info(f"Found in S3 (cache MISS): {object_key}")` |
| WARNING | Recoverable failures, oversized images | `logger.warning(f"Download failed: {e}")` |
| ERROR | Critical failures requiring attention | `logger.error(f"Storage service unavailable: {e}")` |

### 4.2 Log Messages for New Functions

```python
# download_from_source (with size check)
logger.debug("download_from_source: No URL provided")
logger.debug(f"Source content length for {url[:80]}...: {size} bytes")
logger.warning(f"Skipping oversized source image {url[:100]}...: {content_length} bytes > {max} max")
logger.info(f"Downloaded image from source: {url[:100]}... ({len(image_bytes)} bytes)")
logger.error(f"Failed to download from source {url}: {e}")

# _get_source_content_length
logger.debug(f"Source content length for {url[:80]}...: {size} bytes")
logger.debug(f"Could not get content length for {url[:80]}...")
logger.debug(f"HEAD request failed for {url[:80]}...: {e}")

# download_from_storage
logger.debug(f"download_from_storage: image {image.filename} has no object_key")
logger.debug(f"download_from_storage: image {image.filename} already has base64 data")
logger.info(f"Downloaded from storage: {image.object_key}")
logger.warning(f"Skipping oversized image {image.object_key}: {size_bytes} bytes")

# store_single_image (refactored with fallback and skip_reason)
logger.debug(f"Generated object_key: {object_key}")
logger.info(f"Cache HIT for {filename}, trying download from storage")
logger.info(f"Found in S3 (cache MISS): {object_key}")
logger.info(f"Downloading from source: {image.source_url[:100]}...")
logger.info(f"Stored image to MinIO: {object_key} ({len(image_bytes)} bytes, {content_type})")
logger.warning(f"Failed to download from source: {image.source_url} (skip_reason: {skip_reason})")
logger.error(f"Failed to store image {image.source_url}: {e}")

# skip_reason related
logger.warning(f"Image skipped: {filename} - {skip_reason}")
logger.info(f"Returning image with skip_reason: {skip_reason}")

# Fallback helper log messages (_try_storage_download_with_fallback)
logger.info(f"{source.upper()} HIT for {filename}, trying download from storage")
logger.info(f"Storage download failed for {filename} ({source} HIT), falling back to source download")

# store_images_batch log messages
logger.debug("Storage disabled, returning images unchanged")
logger.info(f"Starting batch store: {len(images)} images, max concurrent: {max_concurrent}, estimated peak memory: {memory_mb:.1f}MB")
logger.warning(f"Store failed for {img.source_url}: {r}")
logger.info(f"Batch store complete: {success_count}/{len(images)} stored, {skipped_count} skipped")

# Cache operations
logger.debug(f"Caching object key: {cache_key} -> {object_key}")
logger.info(f"Cached object key for {filename} (hash: {key_hash})")
logger.debug(f"Cache HIT for {filename} (hash: {key_hash})")
logger.debug(f"Cache MISS for {filename} (hash: {key_hash})")
```

---

## 5. Cache Strategy

### 5.1 Deterministic Cache Key Format

**Key Format**: `{cache_prefix}:{deterministic_hash}`

```python
# Hash generation
hash = sha256(f"{context_id}:{filename}").hexdigest()[:12]

# Cache key
cache_key = f"{config.cache_key_prefix}:{hash}"

# Example
context_id = "page-12345"
filename = "screenshot.png"
hash = "a1b2c3d4e5f6"
cache_key = "confluence_img:a1b2c3d4e5f6"
```

### 5.2 Object Key ↔ Cache Key Relationship

```
Context ID: page-12345
Filename: screenshot.png

Hash: sha256("page-12345:screenshot.png")[:12] = "a1b2c3d4e5f6"

Object Key: confluence-images/page-12345/a1b2c3d4e5f6_screenshot.png
Cache Key:  confluence_img:a1b2c3d4e5f6
Cache Value: "confluence-images/page-12345/a1b2c3d4e5f6_screenshot.png"
```

**Benefits:**
- Cache lookup directly maps to S3 object
- No need to store or regenerate object key format
- Same hash used everywhere ensures consistency

### 5.3 Cache Flow (Updated for Storage-First Pattern with Fallback)

```
┌───────────────────────────────────────────────────────────────────────────────────────┐
│                    store_single_image Cache Flow (with Fallback)                      │
│                                                                                       │
│  ┌───────────────────────────────────────────────────────────────┐                   │
│  │ 1. Generate hash = sha256(f"{context_id}:{filename}")[:12]    │                   │
│  │    Generate object_key using hash                             │                   │
│  │    Generate cache_key using same hash                         │                   │
│  └───────────────────────────────────────────────────────────────┘                   │
│              │                                                                        │
│              ▼                                                                        │
│  ┌───────────────────────┐     ┌──────────────────────────────────────────────────┐  │
│  │ 2. Redis GET          │────▶│ Cache HIT?                                       │  │
│  │    cache_key={prefix}:{hash}│                                                  │  │
│  └───────────────────────┘     │  YES → download_from_storage()                   │  │
│                                │        ├─ has_base64_data? YES → RETURN ✓        │  │
│                                │        └─ has_base64_data? NO  → FALLBACK ↓      │  │
│                                │  NO  → Continue to Step 3                        │  │
│                                └──────────────────────────────────────────────────┘  │
│              │ NO                                                                     │
│              ▼                                                                        │
│  ┌───────────────────────┐     ┌──────────────────────────────────────────────────┐  │
│  │ 3. S3 file_exists()   │────▶│ Exists in S3?                                    │  │
│  │    (uses object_key)  │     │                                                  │  │
│  └───────────────────────┘     │  YES → download_from_storage()                   │  │
│                                │        ├─ has_base64_data? YES → Cache, RETURN ✓ │  │
│                                │        └─ has_base64_data? NO  → FALLBACK ↓      │  │
│                                │  NO  → Continue to Step 4                        │  │
│                                └──────────────────────────────────────────────────┘  │
│              │ NO or FALLBACK                                                         │
│              ▼                                                                        │
│  ┌────────────────────────────────────────────────────────────────────────────────┐  │
│  │ 4. FALLBACK: Download from source (with SIZE CHECK)                            │  │
│  │    ┌─────────────────────────────────────────────────────────────────────────┐ │  │
│  │    │ 4a. HEAD request to get Content-Length                                  │ │  │
│  │    │     If size > max_image_size_bytes → Return original unchanged          │ │  │
│  │    └─────────────────────────────────────────────────────────────────────────┘ │  │
│  │    ┌─────────────────────────────────────────────────────────────────────────┐ │  │
│  │    │ 4b. download_from_source() → get image_bytes                            │ │  │
│  │    │     If None → Return original unchanged                                 │ │  │
│  │    └─────────────────────────────────────────────────────────────────────────┘ │  │
│  │    ┌─────────────────────────────────────────────────────────────────────────┐ │  │
│  │    │ 4c. Save to S3 (may overwrite corrupted file)                           │ │  │
│  │    │     Redis SET (hash key)                                                │ │  │
│  │    │     RETURN ✓                                                            │ │  │
│  │    └─────────────────────────────────────────────────────────────────────────┘ │  │
│  └────────────────────────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

### 5.4 TTL Synchronization

| Component | TTL | Purpose |
|-----------|-----|---------|
| **Redis Cache** | `cache_ttl_seconds` | Match presigned URL expiry |
| **Presigned URL** | `presigned_url_expiry_hours` | Access window for URLs |
| **S3 Lifecycle** | `ttl_days` (min: 1 day) | Auto-delete old objects |

---

## 6. Resilience Strategy

### 6.1 Retry Pattern

`download_from_source` uses `ImageDownloadService` which has built-in:
- `@api_retry` decorator (5 attempts, 0.5-60s exponential backoff)
- `@async_circuit_breaker` for external service protection

### 6.2 Circuit Breaker

For external downloads (not MinIO):

```python
from qm_app.utils.retry import async_circuit_breaker, image_service_breaker

# ImageDownloadService already has circuit breaker
@async_circuit_breaker(image_service_breaker)
@api_retry
async def _download_image_attempt(self, url: str) -> bytes:
    ...
```

### 6.3 Graceful Degradation

All cache operations use `safe_cache_get`/`safe_cache_set` which:
- Never block main operations on Redis failure
- Return `None`/`False` on errors
- Log warnings but don't raise exceptions

---

## 7. Test Strategy

### 7.1 Test File Structure

```
qm_app/services/storage/tests/
├── test_image_storage_service.py       # Update - remove old function tests
├── test_download_from_source.py        # NEW - download_from_source tests (with size check & skip_reason)
├── test_download_from_storage.py       # NEW - download_from_storage tests
├── test_store_with_storage_check.py    # NEW - storage-first pattern tests (with fallback & skip_reason)
├── test_storage_download_fallback.py   # NEW - fallback helper tests (_try_storage_download_with_fallback)
├── test_store_images_batch.py          # NEW - batch store tests (with semaphore verification)
├── test_deterministic_hash.py          # NEW - hash consistency tests
├── test_source_content_length.py       # NEW - HEAD request size check tests
├── test_extracted_image_skip_reason.py # NEW - skip_reason field and computed property tests
└── debug_playground_image_storage.py   # Debug entry point for interactive testing
```

### 7.2 Test Cases

#### 7.2.1 download_from_source Tests

| Test ID | Description | Expected Outcome |
|---------|-------------|------------------|
| DFS-001 | Download valid HTTP URL | Returns `(bytes, None)` |
| DFS-002 | Download with credentials | Auth header sent, returns `(bytes, None)` |
| DFS-003 | Download empty URL | Returns `(None, "download_failed")` |
| DFS-004 | Download invalid URL | Returns `(None, "download_failed")` |
| DFS-005 | Download oversized image (pre-check) | Returns `(None, "size_exceeds_limit")`, no download |
| DFS-006 | Network timeout | Returns `(None, "network_timeout")` |
| DFS-007 | 404 response | Returns `(None, "source_not_found")` |
| DFS-008 | HEAD request fails, proceeds with download | Falls back to streaming, returns `(bytes, None)` |
| DFS-009 | No Content-Length header | Proceeds with download, returns `(bytes, None)` |

```python
# test_download_from_source.py

import pytest
from unittest.mock import patch, AsyncMock
from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig


class TestDownloadFromSource:
    """Tests for download_from_source function with size check and skip_reason."""
    
    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(
            enabled=True,
            enforce_size_on_download=True,
            max_image_size_bytes=5 * 1024 * 1024,  # 5MB
        )
        return ImageStorageService(config)
    
    @pytest.fixture
    def service_no_size_check(self):
        config = ImageStorageConfig(
            enabled=True,
            enforce_size_on_download=False,
        )
        return ImageStorageService(config)
    
    @pytest.mark.asyncio
    async def test_download_valid_url_returns_bytes_and_none_reason(self, service):
        """DFS-001: Valid URL returns (bytes, None)."""
        with patch.object(
            service, '_get_source_content_length',
            return_value=1024  # Small file
        ):
            with patch.object(
                service.download_service, 
                'download_image',
                return_value=b'image_bytes'
            ):
                image_bytes, skip_reason = await service.download_from_source(
                    "https://example.com/image.png"
                )
        
        assert image_bytes == b'image_bytes'
        assert skip_reason is None
    
    @pytest.mark.asyncio
    async def test_download_with_credentials(self, service):
        """DFS-002: Credentials are passed to download service."""
        creds = {"username": "user", "password": "pass"}
        
        with patch.object(service, 'set_credentials') as mock_set_creds:
            with patch.object(service, '_get_source_content_length', return_value=1024):
                with patch.object(
                    service.download_service,
                    'download_image',
                    return_value=b'image_bytes'
                ):
                    image_bytes, skip_reason = await service.download_from_source(
                        "https://example.com/image.png",
                        credentials=creds
                    )
        
        mock_set_creds.assert_called_once_with(creds)
        assert image_bytes == b'image_bytes'
        assert skip_reason is None
    
    @pytest.mark.asyncio
    async def test_download_empty_url_returns_none_with_reason(self, service):
        """DFS-003: Empty URL returns (None, 'download_failed')."""
        with patch.object(service.download_service, 'download_image') as mock_download:
            image_bytes, skip_reason = await service.download_from_source("")
        
        assert image_bytes is None
        assert skip_reason == "download_failed"
        mock_download.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_download_failure_returns_none_with_reason(self, service):
        """DFS-004: Network failure returns (None, 'download_failed')."""
        with patch.object(service, '_get_source_content_length', return_value=1024):
            with patch.object(
                service.download_service,
                'download_image',
                side_effect=Exception("Network error")
            ):
                image_bytes, skip_reason = await service.download_from_source(
                    "https://example.com/image.png"
                )
        
        assert image_bytes is None
        assert skip_reason == "download_failed"
    
    @pytest.mark.asyncio
    async def test_oversized_image_pre_check_returns_size_exceeds_limit(self, service):
        """DFS-005: Oversized image returns (None, 'size_exceeds_limit') without downloading."""
        with patch.object(
            service, '_get_source_content_length',
            return_value=10 * 1024 * 1024  # 10MB > 5MB limit
        ):
            with patch.object(service.download_service, 'download_image') as mock_download:
                image_bytes, skip_reason = await service.download_from_source(
                    "https://example.com/large.png"
                )
        
        assert image_bytes is None
        assert skip_reason == "size_exceeds_limit"
        mock_download.assert_not_called()  # Should NOT download
    
    @pytest.mark.asyncio
    async def test_network_timeout_returns_timeout_reason(self, service):
        """DFS-006: Timeout returns (None, 'network_timeout')."""
        with patch.object(service, '_get_source_content_length', return_value=1024):
            with patch.object(
                service.download_service,
                'download_image',
                side_effect=TimeoutError("Request timed out")
            ):
                image_bytes, skip_reason = await service.download_from_source(
                    "https://example.com/image.png"
                )
        
        assert image_bytes is None
        assert skip_reason == "network_timeout"
    
    @pytest.mark.asyncio
    async def test_404_response_returns_source_not_found(self, service):
        """DFS-007: 404 response returns (None, 'source_not_found')."""
        with patch.object(service, '_get_source_content_length', return_value=1024):
            with patch.object(
                service.download_service,
                'download_image',
                side_effect=Exception("404 Not Found")
            ):
                image_bytes, skip_reason = await service.download_from_source(
                    "https://example.com/missing.png"
                )
        
        assert image_bytes is None
        assert skip_reason == "source_not_found"
    
    @pytest.mark.asyncio
    async def test_head_request_fails_proceeds_with_download(self, service):
        """DFS-008: HEAD request failure falls back to streaming download."""
        with patch.object(
            service, '_get_source_content_length',
            return_value=None  # HEAD failed
        ):
            with patch.object(
                service.download_service,
                'download_image',
                return_value=b'image_bytes'
            ) as mock_download:
                image_bytes, skip_reason = await service.download_from_source(
                    "https://example.com/image.png"
                )
        
        assert image_bytes == b'image_bytes'
        assert skip_reason is None
        mock_download.assert_called_once()  # Should proceed with download
    
    @pytest.mark.asyncio
    async def test_no_size_check_skips_head_request(self, service_no_size_check):
        """DFS-009: When enforce_size_on_download=False, skips HEAD request."""
        with patch.object(
            service_no_size_check, '_get_source_content_length'
        ) as mock_head:
            with patch.object(
                service_no_size_check.download_service,
                'download_image',
                return_value=b'image_bytes'
            ):
                image_bytes, skip_reason = await service_no_size_check.download_from_source(
                    "https://example.com/image.png"
                )
        
        assert image_bytes == b'image_bytes'
        assert skip_reason is None
        mock_head.assert_not_called()  # Should NOT call HEAD


class TestGetSourceContentLength:
    """Tests for _get_source_content_length helper."""
    
    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(enabled=True)
        return ImageStorageService(config)
    
    @pytest.mark.asyncio
    async def test_returns_content_length(self, service):
        """HEAD request returns Content-Length."""
        import httpx
        
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.headers = {'content-length': '12345'}
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.head = AsyncMock(
                return_value=mock_response
            )
            result = await service._get_source_content_length("https://example.com/image.png")
        
        assert result == 12345
    
    @pytest.mark.asyncio
    async def test_no_content_length_returns_none(self, service):
        """HEAD request without Content-Length returns None."""
        import httpx
        
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.headers = {}  # No Content-Length
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.head = AsyncMock(
                return_value=mock_response
            )
            result = await service._get_source_content_length("https://example.com/image.png")
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_head_request_error_returns_none(self, service):
        """HEAD request failure returns None (graceful degradation)."""
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.head = AsyncMock(
                side_effect=Exception("Network error")
            )
            result = await service._get_source_content_length("https://example.com/image.png")
        
        assert result is None
```

#### 7.2.2 download_from_storage Tests

| Test ID | Description | Expected Outcome |
|---------|-------------|------------------|
| DFST-001 | Download stored image | Returns ExtractedImage with base64 |
| DFST-002 | Image already has base64 | Returns original unchanged |
| DFST-003 | Image has no object_key | Returns original unchanged |
| DFST-004 | MinIO retrieval fails | Returns original, logs warning |
| DFST-005 | Image exceeds size limit | Returns original, logs warning |

```python
# test_download_from_storage.py

import pytest
from unittest.mock import patch
from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig, ExtractedImage


class TestDownloadFromStorage:
    """Tests for download_from_storage function."""
    
    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(enabled=True, enforce_size_on_download=True)
        return ImageStorageService(config)
    
    @pytest.mark.asyncio
    async def test_download_stored_image_returns_base64(self, service):
        """DFST-001: Stored image returns ExtractedImage with base64."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            object_key="images/page-123/abc123_test.png",
        )
        
        with patch.object(service, '_get_object_size', return_value=1024):
            with patch.object(
                service.storage_service,
                'get_data_uri',
                return_value='data:image/png;base64,iVBOR...'
            ):
                result = await service.download_from_storage(image)
        
        assert result.base64_data_uri == 'data:image/png;base64,iVBOR...'
    
    @pytest.mark.asyncio
    async def test_image_already_has_base64_returns_unchanged(self, service):
        """DFST-002: Image with base64 returns unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            object_key="images/page-123/test.png",
            base64_data_uri="data:image/png;base64,existing...",
        )
        
        result = await service.download_from_storage(image)
        
        assert result == image  # Unchanged
    
    @pytest.mark.asyncio
    async def test_image_no_object_key_returns_unchanged(self, service):
        """DFST-003: Image without object_key returns unchanged."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        result = await service.download_from_storage(image)
        
        assert result == image  # Unchanged
```

#### 7.2.3 ExtractedImage skip_reason Tests

| Test ID | Description | Expected Outcome |
|---------|-------------|------------------|
| EI-001 | New image has no skip_reason | `skip_reason` is `None`, `is_skipped` is `False` |
| EI-002 | Image with skip_reason set | `is_skipped` is `True` |
| EI-003 | with_skip_reason creates new instance | Original unchanged, new has reason |
| EI-004 | with_storage_info can set skip_reason | skip_reason populated |
| EI-005 | Skipped image has no base64_data_uri | `has_base64_data` is `False`, `is_skipped` is `True` |

```python
# test_extracted_image_skip_reason.py

import pytest
from qm_app.services.storage.models import ExtractedImage


class TestExtractedImageSkipReason:
    """Tests for skip_reason field and is_skipped computed property."""
    
    def test_new_image_has_no_skip_reason(self):
        """EI-001: New image has skip_reason=None and is_skipped=False."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        assert image.skip_reason is None
        assert image.is_skipped is False
    
    def test_image_with_skip_reason_is_skipped(self):
        """EI-002: Image with skip_reason set has is_skipped=True."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            skip_reason="size_exceeds_limit",
        )
        
        assert image.skip_reason == "size_exceeds_limit"
        assert image.is_skipped is True
    
    def test_with_skip_reason_creates_new_instance(self):
        """EI-003: with_skip_reason creates new instance, original unchanged."""
        original = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        skipped = original.with_skip_reason("network_timeout")
        
        # Original unchanged
        assert original.skip_reason is None
        assert original.is_skipped is False
        
        # New instance has skip_reason
        assert skipped.skip_reason == "network_timeout"
        assert skipped.is_skipped is True
        
        # Source URL preserved
        assert skipped.source_url == original.source_url
    
    def test_with_storage_info_can_set_skip_reason(self):
        """EI-004: with_storage_info can set skip_reason."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        result = image.with_storage_info(skip_reason="download_failed")
        
        assert result.skip_reason == "download_failed"
        assert result.is_skipped is True
    
    def test_skipped_image_has_no_base64_data(self):
        """EI-005: Skipped image has no base64_data_uri."""
        image = ExtractedImage(
            source_url="https://example.com/large.png",
            filename="large.png",
            skip_reason="size_exceeds_limit",
        )
        
        assert image.has_base64_data is False
        assert image.is_skipped is True
        assert image.base64_data_uri is None
    
    def test_all_skip_reason_values(self):
        """Verify all documented skip_reason values work."""
        reasons = [
            "size_exceeds_limit",
            "network_timeout",
            "source_not_found",
            "storage_download_failed",
            "unsupported_content_type",
            "download_failed",
        ]
        
        for reason in reasons:
            image = ExtractedImage(
                source_url="https://example.com/image.png",
                skip_reason=reason,
            )
            assert image.skip_reason == reason
            assert image.is_skipped is True
```

#### 7.2.4 Deterministic Hash Tests

| Test ID | Description | Expected Outcome |
|---------|-------------|------------------|
| DH-001 | Same inputs produce same hash | Deterministic output |
| DH-002 | Different inputs produce different hash | Unique hashes |
| DH-003 | Object key and cache key use same hash | Hash consistency |
| DH-004 | Hash is 12 characters | Correct length |

```python
# test_deterministic_hash.py

import pytest
from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig


class TestDeterministicHash:
    """Tests for deterministic hash generation."""
    
    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(
            enabled=True,
            cache_enabled=True,
            object_key_prefix="test-images",
            cache_key_prefix="test_img",
        )
        return ImageStorageService(config)
    
    def test_same_inputs_produce_same_hash(self, service):
        """DH-001: Deterministic - same inputs always produce same hash."""
        hash1 = service._generate_deterministic_hash("page-123", "image.png")
        hash2 = service._generate_deterministic_hash("page-123", "image.png")
        
        assert hash1 == hash2
    
    def test_different_inputs_produce_different_hash(self, service):
        """DH-002: Different inputs produce different hashes."""
        hash1 = service._generate_deterministic_hash("page-123", "image.png")
        hash2 = service._generate_deterministic_hash("page-456", "image.png")
        hash3 = service._generate_deterministic_hash("page-123", "other.png")
        
        assert hash1 != hash2
        assert hash1 != hash3
        assert hash2 != hash3
    
    def test_object_key_and_cache_key_use_same_hash(self, service):
        """DH-003: Object key and cache key contain the same hash."""
        context_id = "page-123"
        filename = "image.png"
        
        # Generate hash
        expected_hash = service._generate_deterministic_hash(context_id, filename)
        
        # Generate object key
        object_key = service._generate_object_key(context_id, filename)
        
        # Verify object key contains the hash
        assert expected_hash in object_key
        assert object_key == f"test-images/page-123/{expected_hash}_image.png"
    
    def test_hash_is_12_characters(self, service):
        """DH-004: Hash is exactly 12 hex characters."""
        hash_value = service._generate_deterministic_hash("page-123", "image.png")
        
        assert len(hash_value) == 12
        assert all(c in '0123456789abcdef' for c in hash_value)
```

#### 7.2.5 Fallback Helper Tests (`_try_storage_download_with_fallback`)

> **Per Review**: Explicit testing of the fallback helper to ensure "Cache says yes, Storage says yes, but Download fails" scenario is properly handled.

| Test ID | Description | Expected Outcome |
|---------|-------------|------------------|
| TSF-001 | Storage download succeeds with base64 | Returns `(result, False)` - no fallback |
| TSF-002 | Storage download returns image without base64 | Returns `(None, True)` - trigger fallback |
| TSF-003 | should_cache_on_success=True caches on success | Cache function called |
| TSF-004 | should_cache_on_success=False does not cache | Cache function not called |
| **TSF-005** | **Cache HIT + Storage HIT but download returns empty base64** | **Returns `(None, True)` - critical fallback scenario** |

```python
# test_storage_download_fallback.py

import pytest
from unittest.mock import patch, AsyncMock
from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig, ExtractedImage


class TestTryStorageDownloadWithFallback:
    """
    Tests for _try_storage_download_with_fallback helper.
    
    This helper is critical for the DRY refactoring and must correctly
    handle all fallback scenarios identified in the review.
    """
    
    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(enabled=True, cache_enabled=True)
        return ImageStorageService(config)
    
    @pytest.mark.asyncio
    async def test_storage_download_success_returns_no_fallback(self, service):
        """TSF-001: Successful storage download returns (result, False)."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        successful_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            base64_data_uri="data:image/png;base64,iVBOR..."
        )
        
        with patch.object(
            service, 'download_from_storage',
            return_value=successful_image
        ):
            result, should_fallback = await service._try_storage_download_with_fallback(
                image=image,
                object_key="images/page-123/abc123_test.png",
                context_id="page-123",
                filename="test.png",
                source="cache",
                should_cache_on_success=False,
            )
        
        assert should_fallback is False
        assert result.has_base64_data is True
        assert result.base64_data_uri == "data:image/png;base64,iVBOR..."
    
    @pytest.mark.asyncio
    async def test_storage_download_no_base64_triggers_fallback(self, service):
        """TSF-002: Storage download without base64 triggers fallback."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        # Storage returns image WITHOUT base64_data_uri (simulates download failure)
        failed_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            # base64_data_uri is NOT set
        )
        
        with patch.object(
            service, 'download_from_storage',
            return_value=failed_image
        ):
            result, should_fallback = await service._try_storage_download_with_fallback(
                image=image,
                object_key="images/page-123/abc123_test.png",
                context_id="page-123",
                filename="test.png",
                source="s3",
                should_cache_on_success=False,
            )
        
        assert should_fallback is True
        assert result is None
    
    @pytest.mark.asyncio
    async def test_caches_on_success_when_flag_set(self, service):
        """TSF-003: Caches object key when should_cache_on_success=True."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        successful_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            base64_data_uri="data:image/png;base64,iVBOR..."
        )
        
        with patch.object(service, 'download_from_storage', return_value=successful_image):
            with patch.object(service, '_cache_object_key') as mock_cache:
                result, should_fallback = await service._try_storage_download_with_fallback(
                    image=image,
                    object_key="images/page-123/abc123_test.png",
                    context_id="page-123",
                    filename="test.png",
                    source="s3",
                    should_cache_on_success=True,  # Should cache
                )
        
        assert should_fallback is False
        mock_cache.assert_called_once_with(
            "images/page-123/abc123_test.png",
            "page-123",
            "test.png"
        )
    
    @pytest.mark.asyncio
    async def test_does_not_cache_when_flag_not_set(self, service):
        """TSF-004: Does not cache when should_cache_on_success=False."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        successful_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            base64_data_uri="data:image/png;base64,iVBOR..."
        )
        
        with patch.object(service, 'download_from_storage', return_value=successful_image):
            with patch.object(service, '_cache_object_key') as mock_cache:
                result, should_fallback = await service._try_storage_download_with_fallback(
                    image=image,
                    object_key="images/page-123/abc123_test.png",
                    context_id="page-123",
                    filename="test.png",
                    source="cache",
                    should_cache_on_success=False,  # Should NOT cache
                )
        
        assert should_fallback is False
        mock_cache.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_cache_hit_storage_hit_but_download_empty_base64(self, service):
        """
        TSF-005: CRITICAL FALLBACK SCENARIO
        
        Per review: "Explicitly testing the 'Cache says yes, Storage says yes, 
        but Download fails' scenario requires careful mocking of 
        download_from_storage to return an image *without* base64 data."
        
        This test verifies the helper correctly signals fallback when:
        1. Cache lookup succeeded (found object_key)
        2. S3 object exists (storage_service.file_exists = True)
        3. But download_from_storage returns image WITHOUT base64_data_uri
        
        The fallback mechanism must trigger source download in this case.
        """
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        # CRITICAL: Storage download returns image with object_key but NO base64
        # This simulates: object exists in S3 but retrieval failed (corrupted, network issue, etc.)
        storage_hit_but_download_failed = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            minio_url="https://minio.example.com/...",  # URL exists
            # base64_data_uri is NOT set - this is the failure condition
        )
        
        with patch.object(
            service, 'download_from_storage',
            return_value=storage_hit_but_download_failed
        ):
            result, should_fallback = await service._try_storage_download_with_fallback(
                image=image,
                object_key="images/page-123/abc123_test.png",
                context_id="page-123",
                filename="test.png",
                source="cache",  # Simulating cache hit scenario
                should_cache_on_success=False,
            )
        
        # CRITICAL ASSERTION: Must trigger fallback
        assert should_fallback is True, (
            "Fallback should be triggered when storage download succeeds "
            "but base64_data_uri is not populated"
        )
        assert result is None
```

#### 7.2.6 store_images_batch Tests (Semaphore Verification)

> **Per Review**: Ensure `store_images_batch` implements semaphore logic to prevent flooding MinIO/Redis/Source.

| Test ID | Description | Expected Outcome |
|---------|-------------|------------------|
| SIB-001 | Empty list returns empty list | No operations performed |
| SIB-002 | Batch store with multiple images | All images processed |
| SIB-003 | Concurrency respects semaphore | Max concurrent = config value |
| SIB-004 | Exception in one image doesn't affect others | Returns `skip_reason="store_failed"` for failed |
| SIB-005 | Memory estimate logged | Log contains memory estimate |
| SIB-006 | Summary statistics logged | Log contains success/skipped counts |

```python
# test_store_images_batch.py

import pytest
import asyncio
from unittest.mock import patch, AsyncMock, MagicMock
from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig, ExtractedImage


class TestStoreImagesBatch:
    """Tests for store_images_batch with semaphore verification."""
    
    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(
            enabled=True,
            cache_enabled=True,
            max_concurrent_downloads=3,  # Low for testing
            max_image_size_bytes=5 * 1024 * 1024,
        )
        return ImageStorageService(config)
    
    @pytest.mark.asyncio
    async def test_empty_list_returns_empty(self, service):
        """SIB-001: Empty list returns empty list."""
        result = await service.store_images_batch([], "page-123")
        assert result == []
    
    @pytest.mark.asyncio
    async def test_batch_store_processes_all_images(self, service):
        """SIB-002: All images in batch are processed."""
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(5)
        ]
        
        async def mock_store(img, ctx):
            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )
        
        with patch.object(service, 'store_single_image', side_effect=mock_store):
            results = await service.store_images_batch(images, "page-123")
        
        assert len(results) == 5
        assert all(r.has_base64_data for r in results)
    
    @pytest.mark.asyncio
    async def test_concurrency_respects_semaphore(self, service):
        """SIB-003: Concurrent operations limited by semaphore."""
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(10)
        ]
        
        # Track max concurrent calls
        concurrent_count = 0
        max_concurrent = 0
        lock = asyncio.Lock()
        
        async def mock_store_with_tracking(img, ctx):
            nonlocal concurrent_count, max_concurrent
            async with lock:
                concurrent_count += 1
                max_concurrent = max(max_concurrent, concurrent_count)
            
            await asyncio.sleep(0.1)  # Simulate work
            
            async with lock:
                concurrent_count -= 1
            
            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )
        
        with patch.object(service, 'store_single_image', side_effect=mock_store_with_tracking):
            await service.store_images_batch(images, "page-123")
        
        # Max concurrent should not exceed config.max_concurrent_downloads
        assert max_concurrent <= service.config.max_concurrent_downloads, (
            f"Max concurrent ({max_concurrent}) exceeded limit ({service.config.max_concurrent_downloads})"
        )
    
    @pytest.mark.asyncio
    async def test_exception_in_one_image_doesnt_affect_others(self, service):
        """SIB-004: Exception in one image returns skip_reason, others succeed."""
        images = [
            ExtractedImage(source_url="https://example.com/img0.png", filename="img0.png"),
            ExtractedImage(source_url="https://example.com/fail.png", filename="fail.png"),  # Will fail
            ExtractedImage(source_url="https://example.com/img2.png", filename="img2.png"),
        ]
        
        async def mock_store_with_failure(img, ctx):
            if "fail" in img.filename:
                raise Exception("Simulated failure")
            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )
        
        with patch.object(service, 'store_single_image', side_effect=mock_store_with_failure):
            results = await service.store_images_batch(images, "page-123")
        
        assert len(results) == 3
        assert results[0].has_base64_data is True
        assert results[1].is_skipped is True
        assert results[1].skip_reason == "store_failed"
        assert results[2].has_base64_data is True
    
    @pytest.mark.asyncio
    async def test_memory_estimate_logged(self, service, caplog):
        """SIB-005: Memory estimate is logged before batch operation."""
        import logging
        caplog.set_level(logging.INFO)
        
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(3)
        ]
        
        async def mock_store(img, ctx):
            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )
        
        with patch.object(service, 'store_single_image', side_effect=mock_store):
            await service.store_images_batch(images, "page-123")
        
        # Verify memory estimate was logged
        assert any("estimated peak memory" in record.message.lower() for record in caplog.records)
    
    @pytest.mark.asyncio
    async def test_summary_statistics_logged(self, service, caplog):
        """SIB-006: Summary statistics logged after batch operation."""
        import logging
        caplog.set_level(logging.INFO)
        
        images = [
            ExtractedImage(source_url=f"https://example.com/img{i}.png", filename=f"img{i}.png")
            for i in range(3)
        ]
        
        async def mock_store(img, ctx):
            return img.with_storage_info(
                object_key=f"images/{ctx}/{img.filename}",
                base64_data_uri="data:image/png;base64,mock..."
            )
        
        with patch.object(service, 'store_single_image', side_effect=mock_store):
            await service.store_images_batch(images, "page-123")
        
        # Verify summary was logged
        assert any("batch store complete" in record.message.lower() for record in caplog.records)
```

#### 7.2.7 store_single_image (Storage-First Pattern with Fallback) Tests

| Test ID | Description | Expected Outcome |
|---------|-------------|------------------|
| SSI-001 | Cache HIT → download from storage succeeds | Returns image with base64, no source download |
| SSI-002 | Cache MISS, S3 HIT → download from storage succeeds | Returns image, caches key |
| SSI-003 | Cache MISS, S3 MISS → download from source | Downloads, saves, caches, returns |
| SSI-004 | Source download fails | Returns image with `skip_reason="download_failed"` |
| SSI-005 | S3 save fails | Returns original unchanged |
| **SSI-006** | **Cache HIT, storage download fails → fallback to source** | **Falls back to source, saves, returns** |
| **SSI-007** | **S3 HIT, storage download fails → fallback to source** | **Falls back to source, overwrites, returns** |
| **SSI-008** | **Fallback triggered, source oversized → returns with skip_reason** | **Returns image with `skip_reason="size_exceeds_limit"`** |
| **SSI-009** | **Source returns 404 → returns with skip_reason** | **Returns image with `skip_reason="source_not_found"`** |

```python
# test_store_with_storage_check.py

import pytest
from unittest.mock import patch, MagicMock
from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig, ExtractedImage


class TestStoreWithStorageCheck:
    """Tests for refactored store_single_image with storage-first check and fallback."""
    
    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(
            enabled=True,
            cache_enabled=True,
            enforce_size_on_download=True,
        )
        return ImageStorageService(config)
    
    @pytest.mark.asyncio
    async def test_cache_hit_downloads_from_storage_success(self, service):
        """SSI-001: Cache HIT with successful storage download bypasses source."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        with patch.object(
            service, '_get_cached_object_key',
            return_value="images/page-123/abc123_test.png"
        ):
            with patch.object(
                service, 'download_from_storage',
                return_value=image.with_storage_info(
                    object_key="images/page-123/abc123_test.png",
                    base64_data_uri="data:image/png;base64,cached..."
                )
            ) as mock_storage_download:
                with patch.object(
                    service, 'download_from_source'
                ) as mock_source_download:
                    result = await service.store_single_image(image, "page-123")
        
        # Source download should NOT be called
        mock_source_download.assert_not_called()
        # Storage download SHOULD be called
        mock_storage_download.assert_called_once()
        assert result.base64_data_uri == "data:image/png;base64,cached..."
    
    @pytest.mark.asyncio
    async def test_cache_miss_s3_hit_downloads_from_storage_success(self, service):
        """SSI-002: Cache MISS but S3 HIT with successful storage download."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        with patch.object(service, '_get_cached_object_key', return_value=None):
            with patch.object(service.storage_service, 'file_exists', return_value=True):
                with patch.object(
                    service, 'download_from_storage',
                    return_value=image.with_storage_info(
                        object_key="images/page-123/abc123_test.png",
                        base64_data_uri="data:image/png;base64,fromS3..."
                    )
                ) as mock_storage_download:
                    with patch.object(
                        service, '_cache_object_key'
                    ) as mock_cache:
                        with patch.object(
                            service, 'download_from_source'
                        ) as mock_source_download:
                            result = await service.store_single_image(image, "page-123")
        
        mock_storage_download.assert_called_once()
        mock_cache.assert_called_once()  # Should cache for next time
        mock_source_download.assert_not_called()  # No fallback needed
        assert result.base64_data_uri == "data:image/png;base64,fromS3..."
    
    @pytest.mark.asyncio
    async def test_cache_miss_s3_miss_downloads_from_source(self, service):
        """SSI-003: Cache MISS and S3 MISS downloads from source."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        with patch.object(service, '_get_cached_object_key', return_value=None):
            with patch.object(service.storage_service, 'file_exists', return_value=False):
                with patch.object(
                    service, 'download_from_source',
                    return_value=b'image_bytes'
                ) as mock_source_download:
                    with patch.object(
                        service.download_service, 'detect_mime_type',
                        return_value='image/png'
                    ):
                        with patch.object(service.storage_service, 'save_file'):
                            with patch.object(
                                service.storage_service, 'get_presigned_url',
                                return_value='https://minio.example.com/...'
                            ):
                                with patch.object(
                                    service, '_cache_object_key'
                                ) as mock_cache:
                                    result = await service.store_single_image(
                                        image, "page-123"
                                    )
        
        mock_source_download.assert_called_once_with(image.source_url)
        mock_cache.assert_called_once()
        assert result.base64_data_uri is not None
    
    @pytest.mark.asyncio
    async def test_cache_hit_storage_fails_fallback_to_source(self, service):
        """SSI-006: Cache HIT but storage download fails → fallback to source."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        # Storage download returns image WITHOUT base64_data_uri (failed)
        storage_failed_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            # base64_data_uri is NOT set - simulating storage download failure
        )
        
        with patch.object(
            service, '_get_cached_object_key',
            return_value="images/page-123/abc123_test.png"
        ):
            with patch.object(
                service, 'download_from_storage',
                return_value=storage_failed_image  # No base64_data_uri
            ) as mock_storage_download:
                with patch.object(
                    service, 'download_from_source',
                    return_value=b'image_bytes_from_source'
                ) as mock_source_download:
                    with patch.object(
                        service.download_service, 'detect_mime_type',
                        return_value='image/png'
                    ):
                        with patch.object(service.storage_service, 'save_file'):
                            with patch.object(
                                service.storage_service, 'get_presigned_url',
                                return_value='https://minio.example.com/...'
                            ):
                                with patch.object(service, '_cache_object_key'):
                                    result = await service.store_single_image(
                                        image, "page-123"
                                    )
        
        # Storage download called first
        mock_storage_download.assert_called_once()
        # FALLBACK: Source download should be called after storage failed
        mock_source_download.assert_called_once_with(image.source_url)
        # Should have base64 from source download
        assert result.base64_data_uri is not None
    
    @pytest.mark.asyncio
    async def test_s3_hit_storage_fails_fallback_to_source(self, service):
        """SSI-007: S3 HIT but storage download fails → fallback to source."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        # Storage download returns image WITHOUT base64_data_uri (failed)
        storage_failed_image = image.with_storage_info(
            object_key="images/page-123/abc123_test.png",
            # base64_data_uri is NOT set
        )
        
        with patch.object(service, '_get_cached_object_key', return_value=None):
            with patch.object(service.storage_service, 'file_exists', return_value=True):
                with patch.object(
                    service, 'download_from_storage',
                    return_value=storage_failed_image  # No base64_data_uri
                ) as mock_storage_download:
                    with patch.object(
                        service, 'download_from_source',
                        return_value=b'image_bytes_from_source'
                    ) as mock_source_download:
                        with patch.object(
                            service.download_service, 'detect_mime_type',
                            return_value='image/png'
                        ):
                            with patch.object(
                                service.storage_service, 'save_file'
                            ) as mock_save:
                                with patch.object(
                                    service.storage_service, 'get_presigned_url',
                                    return_value='https://minio.example.com/...'
                                ):
                                    with patch.object(service, '_cache_object_key'):
                                        result = await service.store_single_image(
                                            image, "page-123"
                                        )
        
        # Storage download called first
        mock_storage_download.assert_called_once()
        # FALLBACK: Source download should be called after storage failed
        mock_source_download.assert_called_once_with(image.source_url)
        # Should save (overwrite) to S3
        mock_save.assert_called_once()
        # Should have base64 from source download
        assert result.base64_data_uri is not None
    
    @pytest.mark.asyncio
    async def test_fallback_triggered_source_oversized_returns_with_skip_reason(self, service):
        """SSI-008: Fallback triggered but source image is oversized → returns with skip_reason."""
        image = ExtractedImage(
            source_url="https://example.com/large_image.png",
            filename="large.png",
        )
        
        # Storage download fails
        storage_failed_image = image.with_storage_info(
            object_key="images/page-123/abc123_large.png",
        )
        
        with patch.object(
            service, '_get_cached_object_key',
            return_value="images/page-123/abc123_large.png"
        ):
            with patch.object(
                service, 'download_from_storage',
                return_value=storage_failed_image  # No base64_data_uri
            ):
                with patch.object(
                    service, 'download_from_source',
                    return_value=(None, "size_exceeds_limit")  # Oversized
                ) as mock_source_download:
                    result = await service.store_single_image(image, "page-123")
        
        # Source download was attempted
        mock_source_download.assert_called_once()
        # Returns image with skip_reason set
        assert result.base64_data_uri is None
        assert result.skip_reason == "size_exceeds_limit"
        assert result.is_skipped is True
        assert result.source_url == image.source_url
    
    @pytest.mark.asyncio
    async def test_source_returns_404_returns_with_skip_reason(self, service):
        """SSI-009: Source returns 404 → returns image with skip_reason."""
        image = ExtractedImage(
            source_url="https://example.com/deleted_image.png",
            filename="deleted.png",
        )
        
        with patch.object(service, '_get_cached_object_key', return_value=None):
            with patch.object(service.storage_service, 'file_exists', return_value=False):
                with patch.object(
                    service, 'download_from_source',
                    return_value=(None, "source_not_found")  # 404
                ):
                    result = await service.store_single_image(image, "page-123")
        
        assert result.base64_data_uri is None
        assert result.skip_reason == "source_not_found"
        assert result.is_skipped is True
    
    @pytest.mark.asyncio
    async def test_source_download_fails_returns_with_skip_reason(self, service):
        """SSI-004: Source download fails → returns image with skip_reason."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )
        
        with patch.object(service, '_get_cached_object_key', return_value=None):
            with patch.object(service.storage_service, 'file_exists', return_value=False):
                with patch.object(
                    service, 'download_from_source',
                    return_value=(None, "download_failed")
                ):
                    result = await service.store_single_image(image, "page-123")
        
        assert result.base64_data_uri is None
        assert result.skip_reason == "download_failed"
        assert result.is_skipped is True
```

---

## 7.3 Debug Playground

> **Per Review**: A debugging entry point is mandated for interactive testing against real URLs and MinIO.

**File**: `qm_app/services/storage/tests/debug_playground_image_storage.py`

**Purpose**: A runnable script to interactively test the storage service against real URLs and MinIO.

```python
# debug_playground_image_storage.py
"""
Debug Playground for ImageStorageService.

This script provides an interactive way to test the ImageStorageService
against real URLs and MinIO storage. Use this to:

1. Verify the store operation works end-to-end
2. Debug cache and storage behavior
3. Test fallback scenarios
4. Validate skip_reason handling

Usage:
    python -m qm_app.services.storage.tests.debug_playground_image_storage

Requirements:
    - MinIO running locally or accessible
    - Redis running for caching (optional)
    - Network access to test URLs
"""

import asyncio
import logging
import sys
from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig, ExtractedImage

# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def test_basic_store_and_retrieve():
    """
    Test 1: Basic store operation and retrieval verification.
    
    1. Sets up the service with local config.
    2. Attempts to store an image from a real URL.
    3. Attempts to retrieve it (verifying cache/storage).
    """
    print("\n" + "=" * 60)
    print("TEST 1: Basic Store and Retrieve")
    print("=" * 60)
    
    # 1. Setup
    config = ImageStorageConfig(
        enabled=True,
        enforce_size_on_download=True,
        max_image_size_bytes=5 * 1024 * 1024,  # 5MB
        cache_enabled=True
    )
    service = ImageStorageService(config)
    
    print(f"Service initialized. Config: {config}")

    # 2. Test Image
    test_url = "https://www.google.com/images/branding/googlelogo/2x/googlelogo_color_272x92dp.png"
    context_id = "debug-session-1"
    
    image = ExtractedImage(
        source_url=test_url,
        filename="google_logo.png"
    )
    
    print(f"\n--- Test 1a: Store Image (First Run - Source Download) ---")
    result = await service.store_single_image(image, context_id)
    
    if result.is_skipped:
        print(f"SKIPPED: {result.skip_reason}")
    else:
        print(f"STORED: Object Key: {result.object_key}")
        print(f"        Base64 Len: {len(result.base64_data_uri) if result.base64_data_uri else 0}")
    
    print(f"\n--- Test 1b: Store Image (Second Run - Cache/Storage Hit) ---")
    # Should hit cache and skip download
    result_cached = await service.store_single_image(image, context_id)
    print(f"RETRIEVED: Object Key: {result_cached.object_key}")
    
    # Verify deterministic hash
    if result.object_key and result_cached.object_key:
        assert result.object_key == result_cached.object_key, "Object keys should match!"
        print(f"\nSUCCESS: Keys match ({result.object_key})")
    else:
        print(f"\nWARNING: Could not verify keys")


async def test_oversized_image():
    """
    Test 2: Verify size check rejects oversized images.
    """
    print("\n" + "=" * 60)
    print("TEST 2: Oversized Image (Size Check)")
    print("=" * 60)
    
    config = ImageStorageConfig(
        enabled=True,
        enforce_size_on_download=True,
        max_image_size_bytes=1024,  # Very small: 1KB
        cache_enabled=True
    )
    service = ImageStorageService(config)
    
    # This image is likely larger than 1KB
    test_url = "https://www.google.com/images/branding/googlelogo/2x/googlelogo_color_272x92dp.png"
    context_id = "debug-session-2"
    
    image = ExtractedImage(
        source_url=test_url,
        filename="oversized_logo.png"
    )
    
    result = await service.store_single_image(image, context_id)
    
    if result.is_skipped:
        print(f"EXPECTED: Image skipped with reason: {result.skip_reason}")
        assert result.skip_reason == "size_exceeds_limit", f"Expected 'size_exceeds_limit', got '{result.skip_reason}'"
        print("SUCCESS: Size check working correctly")
    else:
        print(f"UNEXPECTED: Image was stored (size limit may not have worked)")


async def test_fallback_scenario():
    """
    Test 3: Verify fallback behavior when storage download fails.
    
    Note: This is harder to test in debug playground without mocking.
    In production, you'd corrupt an S3 object or simulate MinIO failure.
    """
    print("\n" + "=" * 60)
    print("TEST 3: Fallback Scenario (Manual Verification)")
    print("=" * 60)
    
    print("""
    To test fallback:
    1. Store an image successfully
    2. Manually delete or corrupt the S3 object in MinIO
    3. Clear the Redis cache for that key
    4. Re-run store_single_image
    5. Verify it falls back to source download
    
    The fallback is triggered when:
    - Cache HIT but download_from_storage returns no base64_data_uri
    - S3 HIT but download_from_storage returns no base64_data_uri
    
    See test_storage_download_fallback.py for automated unit tests.
    """)


async def test_404_handling():
    """
    Test 4: Verify 404 handling returns proper skip_reason.
    """
    print("\n" + "=" * 60)
    print("TEST 4: 404 Handling")
    print("=" * 60)
    
    config = ImageStorageConfig(
        enabled=True,
        enforce_size_on_download=True,
        cache_enabled=True
    )
    service = ImageStorageService(config)
    
    # Non-existent URL
    test_url = "https://www.google.com/images/this-does-not-exist-12345.png"
    context_id = "debug-session-4"
    
    image = ExtractedImage(
        source_url=test_url,
        filename="nonexistent.png"
    )
    
    result = await service.store_single_image(image, context_id)
    
    if result.is_skipped:
        print(f"EXPECTED: Image skipped with reason: {result.skip_reason}")
        if result.skip_reason in ("source_not_found", "download_failed"):
            print("SUCCESS: 404/download failure handled correctly")
        else:
            print(f"INFO: Got skip_reason '{result.skip_reason}' (may vary by server response)")
    else:
        print("UNEXPECTED: Image was somehow stored from non-existent URL")


async def test_batch_store():
    """
    Test 5: Verify batch store with semaphore control.
    """
    print("\n" + "=" * 60)
    print("TEST 5: Batch Store")
    print("=" * 60)
    
    config = ImageStorageConfig(
        enabled=True,
        enforce_size_on_download=True,
        max_image_size_bytes=5 * 1024 * 1024,
        max_concurrent_downloads=3,
        cache_enabled=True
    )
    service = ImageStorageService(config)
    
    context_id = "debug-session-5"
    
    # Multiple test images
    images = [
        ExtractedImage(
            source_url="https://www.google.com/images/branding/googlelogo/2x/googlelogo_color_272x92dp.png",
            filename="logo1.png"
        ),
        ExtractedImage(
            source_url="https://www.google.com/images/branding/googlelogo/1x/googlelogo_color_272x92dp.png",
            filename="logo2.png"
        ),
        ExtractedImage(
            source_url="https://www.google.com/favicon.ico",
            filename="favicon.ico"
        ),
    ]
    
    print(f"Storing {len(images)} images with max_concurrent_downloads={config.max_concurrent_downloads}")
    
    results = await service.store_images_batch(images, context_id)
    
    success_count = sum(1 for r in results if r.has_base64_data)
    skipped_count = sum(1 for r in results if r.is_skipped)
    
    print(f"\nResults:")
    print(f"  Stored: {success_count}/{len(images)}")
    print(f"  Skipped: {skipped_count}/{len(images)}")
    
    for i, result in enumerate(results):
        status = "✓" if result.has_base64_data else f"✗ ({result.skip_reason})"
        print(f"  [{i}] {result.filename}: {status}")


async def main():
    """Main entry point for debug playground."""
    print("\n" + "=" * 60)
    print("ImageStorageService Debug Playground")
    print("=" * 60)
    
    try:
        await test_basic_store_and_retrieve()
        await test_oversized_image()
        await test_fallback_scenario()
        await test_404_handling()
        await test_batch_store()
        
        print("\n" + "=" * 60)
        print("All tests completed. Check output for results.")
        print("=" * 60)
        
    except Exception as e:
        logger.exception(f"Test failed with error: {e}")
        raise


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
```

---

## 8. Implementation Plan

### 8.0 Phase 0: Model Enhancement

1. Add `skip_reason: Optional[str]` field to `ExtractedImage`
2. Add `@computed_field is_skipped` property
3. Add `with_skip_reason(reason)` factory method
4. Update `with_storage_info()` to accept `skip_reason` parameter
5. Add unit tests for model changes (`test_extracted_image_skip_reason.py`)

### 8.1 Phase 1: Add New Functions

1. Add `_generate_deterministic_hash()` helper
2. Add `_get_source_content_length()` helper for pre-download size check
3. Add `download_from_source()` method (returns `Tuple[Optional[bytes], Optional[str]]`)
4. Add `download_from_source_batch()` method
5. Add unit tests for new functions

### 8.2 Phase 2: Replace Old Functions (Breaking Change)

1. **Remove** `download_image()` - replace with `download_from_storage()`
2. **Remove** `download_image_batch()` - replace with `download_from_storage_batch()`
3. Update all callers to use new function names
4. Update cache functions to use deterministic hash
5. Update unit tests

### 8.3 Phase 3: Refactor Store Operation

1. Update `_generate_object_key()` to use deterministic hash
2. Update `_cache_object_key()` to use deterministic hash
3. Update `_get_cached_object_key()` to use deterministic hash
4. **Add `_try_storage_download_with_fallback()` DRY helper** (per review)
5. Refactor `store_single_image` with storage-first check pattern **using the helper**
6. Add `has_base64_data` check after `download_from_storage` calls
7. **Add `store_images_batch` with semaphore control** (per review)
8. Add comprehensive tests for storage-first pattern **including fallback scenarios**
9. Add tests for `_try_storage_download_with_fallback` helper
10. Add tests for `store_images_batch` semaphore verification

### 8.4 Phase 4: Documentation & Cleanup

1. Update `README.md` with new API documentation
2. Update existing TDD plan document with implementation notes
3. Remove old functions and deprecated code

---

## 9. File Changes Summary

| File | Change Type | Description |
|------|-------------|-------------|
| `models/extracted_image.py` | MODIFY | Add `skip_reason` field, `is_skipped` computed property, `with_skip_reason()` method |
| `image_storage_service.py` | MODIFY | Replace functions, add hash, refactor store with fallback, add size check, return `skip_reason`, add `_try_storage_download_with_fallback` helper, add `store_images_batch` with semaphore |
| `test_extracted_image_skip_reason.py` | NEW | Tests for skip_reason field and is_skipped computed property |
| `test_download_from_source.py` | NEW | Tests for download_from_source (with pre-download size check and skip_reason) |
| `test_download_from_storage.py` | NEW | Tests for download_from_storage |
| `test_store_with_storage_check.py` | NEW | Tests for storage-first pattern (with fallback and skip_reason scenarios) |
| `test_storage_download_fallback.py` | NEW | Tests for `_try_storage_download_with_fallback` helper (DRY fallback logic) |
| `test_store_images_batch.py` | NEW | Tests for `store_images_batch` with semaphore verification |
| `test_deterministic_hash.py` | NEW | Tests for hash consistency |
| `test_source_content_length.py` | NEW | Tests for _get_source_content_length helper |
| `test_image_storage_service.py` | MODIFY | Remove old function tests |
| `debug_playground_image_storage.py` | NEW | Debug entry point for interactive testing |
| `README.md` | MODIFY | Update API documentation |

### 9.1 Files Requiring Caller Updates

These files use `download_image` or `download_image_batch` and must be updated:

```bash
# Search for callers
grep -r "download_image" --include="*.py" qm_app/
```

Update all callers to use new function names:
- `download_image()` → `download_from_storage()`
- `download_image_batch()` → `download_from_storage_batch()`

---

## 10. Risk Assessment

| Risk | Mitigation | Status |
|------|------------|--------|
| **Breaking existing callers** | Update all callers in same PR | ⚠️ Required |
| Object key format change | New deterministic format | ⚠️ Document |
| Cache key format change | New hash-based format | ⚠️ Document |
| Performance (extra S3 check) | file_exists is a HEAD request (fast) | ✅ Acceptable |

### 10.1 Breaking Changes Summary

| Old API | New API | Action Required |
|---------|---------|-----------------|
| `download_image(image)` | `download_from_storage(image)` | Update callers |
| `download_image_batch(images)` | `download_from_storage_batch(images)` | Update callers |

### 10.2 Format Changes

**Object Key Format:**
- OLD: `{prefix}/{context_id}/{timestamp}_{filename}` (non-deterministic)
- NEW: `{prefix}/{context_id}/{hash}_{filename}` (deterministic)

**Cache Key Format:**
- OLD: `{prefix}:{sha256(context_id:filename)}` (full hash)
- NEW: `{prefix}:{hash}` (12-char hash, same as object key)

**Migration Impact:**
- Existing images in S3 won't be found by new deterministic keys
- First request after migration will re-download from source
- Subsequent requests will use cached storage version

---

## 11. Verification Checklist

### 11.1 Manual Verification

#### Basic Functionality
- [ ] Run debug playground with real MinIO instance
- [ ] Verify cache HIT skips source download (when storage download succeeds)
- [ ] Verify cache MISS but S3 HIT downloads from storage
- [ ] Verify cache MISS and S3 MISS downloads from source
- [ ] Verify object_key and cache_key use same hash

#### Fallback Scenarios
- [ ] **Verify fallback: cache HIT but storage download fails → downloads from source**
- [ ] **Verify fallback: S3 HIT but storage download fails → downloads from source**
- [ ] **Verify `_try_storage_download_with_fallback` helper returns `(None, True)` on failure**
- [ ] **Verify `_try_storage_download_with_fallback` helper returns `(result, False)` on success**

#### Size Check
- [ ] **Verify size check: HEAD request blocks oversized source images**
- [ ] **Verify size check: missing Content-Length proceeds with download**

#### Skip Reason Handling
- [ ] **Verify skip_reason: oversized image returns `skip_reason="size_exceeds_limit"`**
- [ ] **Verify skip_reason: 404 response returns `skip_reason="source_not_found"`**
- [ ] **Verify skip_reason: network timeout returns `skip_reason="network_timeout"`**
- [ ] **Verify is_skipped: computed property returns True when skip_reason is set**

#### Batch Operations (Per Review)
- [ ] **Verify `store_images_batch` uses semaphore for concurrency control**
- [ ] **Verify batch operations don't exceed `max_concurrent_downloads`**
- [ ] **Verify memory estimate is logged before batch operation**
- [ ] **Verify summary statistics (success/skipped counts) logged after batch**
- [ ] **Verify exception in one batch item doesn't affect others**

### 11.2 Automated Verification

```bash
# Run model tests (skip_reason field)
pytest qm_app/services/storage/tests/test_extracted_image_skip_reason.py -v

# Run new function tests (with size check and skip_reason)
pytest qm_app/services/storage/tests/test_download_from_source.py -v
pytest qm_app/services/storage/tests/test_download_from_storage.py -v

# Run source content length tests
pytest qm_app/services/storage/tests/test_source_content_length.py -v

# Run hash consistency tests
pytest qm_app/services/storage/tests/test_deterministic_hash.py -v

# Run storage-first pattern tests (with fallback and skip_reason)
pytest qm_app/services/storage/tests/test_store_with_storage_check.py -v

# NEW: Run fallback helper tests (DRY refactoring)
pytest qm_app/services/storage/tests/test_storage_download_fallback.py -v

# NEW: Run batch store tests (semaphore verification)
pytest qm_app/services/storage/tests/test_store_images_batch.py -v

# Run all storage tests
pytest qm_app/services/storage/tests/ -v

# Verify no old function names remain
grep -r "download_image\b" --include="*.py" qm_app/ | grep -v "download_from"

# Verify fallback tests exist
grep -r "fallback" --include="*.py" qm_app/services/storage/tests/ | head -10

# Verify skip_reason tests exist
grep -r "skip_reason" --include="*.py" qm_app/services/storage/tests/ | head -10

# NEW: Verify DRY helper method tests exist
grep -r "_try_storage_download_with_fallback" --include="*.py" qm_app/services/storage/tests/ | head -5

# NEW: Verify batch semaphore tests exist
grep -r "store_images_batch\|semaphore" --include="*.py" qm_app/services/storage/tests/ | head -10

# NEW: Run debug playground (interactive test)
python -m qm_app.services.storage.tests.debug_playground_image_storage
```

---

## 12. Approval Checklist

### Architecture & Design
- [x] Architecture reviewed (**APPROVED** per review)
- [x] Safety mechanisms reviewed (**APPROVED** - HEAD request check)
- [ ] API signatures approved
- [ ] Breaking changes accepted (no backward compatibility)
- [ ] Deterministic hash approach approved
- [ ] Object key format change accepted
- [ ] Cache key format change (with hash) accepted

### DRY & Code Quality (Per Review)
- [ ] **Logic Reuse approved** - `_try_storage_download_with_fallback` helper extracts repeated fallback logic
- [ ] **Batch Processing approved** - `store_images_batch` implements semaphore logic

### Feature Enhancements
- [ ] **Fallback pattern approved (storage download fails → source download)**
- [ ] **Pre-download size check via HEAD request approved**
- [ ] **Model enhancement approved (`skip_reason` field, `is_skipped` computed property)**
- [ ] **`download_from_source` return type change approved (`Tuple[Optional[bytes], Optional[str]]`)**

### Test Strategy
- [ ] Test strategy approved
- [ ] **Fallback test scenario included** - "Cache HIT + Storage HIT but download fails"
- [ ] **Batch semaphore test included** - Verifies concurrency control
- [ ] **Debug playground approved** - Interactive testing script

**Ready for Implementation**: ⏳ Awaiting approval

---

## 13. Review Response Summary

This section documents the changes made in response to the review feedback.

| Review Item | Status | Resolution |
|-------------|--------|------------|
| **DRY Violation** - Fallback logic repeated | ✅ ADDRESSED | Added `_try_storage_download_with_fallback` helper (Section 3.6) |
| **Batch Store Gap** - Missing semaphore | ✅ ADDRESSED | Added `store_images_batch` with semaphore (Section 3.8) |
| **Missing Fallback Test** - Explicit scenario | ✅ ADDRESSED | Added `test_storage_download_fallback.py` (Section 7.2.5, Test TSF-005) |
| **Debug Playground** - Entry point | ✅ ADDRESSED | Added comprehensive debug script (Section 7.3) |
| **Memory Pressure** - Batch memory | ✅ ADDRESSED | Added memory logging in batch operations |

### New Components Added

1. **Helper Method**: `_try_storage_download_with_fallback`
   - Extracts the "attempt storage download, check success, fallback" pattern
   - Used by both cache HIT and S3 HIT scenarios
   - Eliminates code duplication

2. **Batch Store Function**: `store_images_batch`
   - Uses `asyncio.Semaphore(config.max_concurrent_downloads)`
   - Prevents flooding MinIO/Redis/Source
   - Logs memory estimates and summary statistics

3. **Test Files Added**:
   - `test_storage_download_fallback.py` - Helper method tests
   - `test_store_images_batch.py` - Batch operation tests with semaphore verification

4. **Debug Playground**: `debug_playground_image_storage.py`
   - Interactive testing against real MinIO
   - Tests: basic store, oversized image, fallback, 404, batch operations
