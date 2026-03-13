# Image Storage Service - TDD Design Plan

## Overview

This document outlines the design for a **generic `ImageStorageService`** that downloads images from any source (Confluence, Jira, etc.), stores them in MinIO, and provides both **presigned URLs** and **base64 data URIs** for LLM vision model processing.

**Primary Use Case**: LLM processing with vision models (GPT-4V, Claude Vision, etc.) where base64 data URLs are required.

**Key Design Decisions**:
1. **Generic Service** - Located in `qm_app/services/storage/` for reuse by Confluence, Jira, GitHub, etc.
2. **No Intermediate Model** - Uses `ExtractedImage` directly (no redundant `StoredImageInfo`)
3. **Factory Pattern** - Service-specific factory functions for different configurations

**Design Reference**:
- `qm_app/services/storage/result_storage_service.py` - Pattern to follow
- `qm_app/services/image_convert_service/minio_storage_service.py` - MinIO service to reuse
- `qm_app/services/image_convert_service/image_download_service.py` - Download service to reuse

---

## 1. Architecture Overview

### 1.1 Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    Consumer Services (Confluence, Jira, etc.)               │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ ConfluenceService.extract_content_async()                            │   │
│  │ JiraService.extract_attachments_async()                              │   │
│  │   └─> if store_images_to_minio:                                     │   │
│  │         ImageStorageService.store_images_batch(images)              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│              ImageStorageService (qm_app/services/storage/)                 │
│  ┌────────────────────┐  ┌─────────────────────────────────────────────┐   │
│  │ ImageStorageConfig │  │ Methods:                                    │   │
│  │ - bucket_name      │  │   store_images_batch(images) -> images      │   │
│  │ - ttl_minutes      │  │   store_single_image(image) -> image        │   │
│  │ - presigned_expiry │  │                                             │   │
│  │ - max_concurrent   │  │ Input/Output: ExtractedImage (enriched)     │   │
│  │ - object_key_prefix│  │   - No intermediate StoredImageInfo needed  │   │
│  └────────────────────┘  └─────────────────────────────────────────────┘   │
│                                                                             │
│  Factory Functions:                                                         │
│    get_confluence_image_storage() -> ImageStorageService                    │
│    get_jira_image_storage() -> ImageStorageService                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    ▼                               ▼
    ┌───────────────────────────┐   ┌───────────────────────────────┐
    │   MinIOStorageService     │   │   ImageDownloadService        │
    │   (Reused from            │   │   (Reused from                │
    │    image_convert_service) │   │    image_convert_service)     │
    │                           │   │                               │
    │   - save_file()           │   │   - download_image()          │
    │   - get_presigned_url()   │   │   - detect_mime_type()        │
    │   - get_data_uri()        │   │   - auth support              │
    └───────────────────────────┘   └───────────────────────────────┘
```

### 1.2 Data Flow

```
1. Any Service (Confluence, Jira, etc.)
   │
   ├─> Extract image metadata (List[ExtractedImage])
   │
   └─> if store_images_to_minio=True:
       │
       ├─> ImageStorageService.store_images_batch(images, context_id, prefix)
       │   │
       │   ├─> For each image (concurrently, with semaphore):
       │   │   │
       │   │   ├─> ImageDownloadService.download_image(source_url)
       │   │   │
       │   │   ├─> MinIOStorageService.save_file(object_key, bytes)
       │   │   │
       │   │   └─> Create NEW ExtractedImage with enriched fields:
       │   │       ├─> minio_url (presigned URL for external access)
       │   │       ├─> base64_data_uri (for LLM vision models)
       │   │       ├─> object_key, stored_at, expires_at
       │   │       └─> (original fields preserved)
       │   │
       │   └─> Return List[ExtractedImage] (enriched)
       │
       └─> No mapping needed - ExtractedImage used throughout!
```

### 1.3 Why No StoredImageInfo?

The original design had a redundant intermediate model. Here's why we removed it:

| Aspect | With StoredImageInfo (❌) | Direct ExtractedImage (✅) |
|--------|---------------------------|----------------------------|
| Models | 2 models to maintain | 1 model |
| Mapping | Requires mapping logic | No mapping needed |
| Type safety | Two different types | Consistent type throughout |
| Complexity | Higher | Lower |

Since `ExtractedImage` is frozen (immutable), we simply create a NEW instance with enriched fields when storing succeeds, or return the original instance unchanged on failure.

---

## 2. Data Models

### 2.1 Enhanced ExtractedImage Model

**File**: `qm_app/services/confluence_service/models/extracted_content_models.py`

> **Note**: This model is in the confluence_service for now, but could be moved to a shared location if Jira/GitHub services need the same model.

```python
@dataclass(frozen=True)
class ExtractedImage:
    """
    Represents an extracted image with optional MinIO storage URLs.

    This is a UNIFIED model used by:
    - ConfluenceService (page images)
    - JiraService (issue attachments) - future
    - Any service that needs image extraction with optional MinIO storage

    Attributes:
        source_url: Original image URL from source system
        filename: Extracted filename from the URL
        alt_text: Alt text from the img tag (if present)
        content_type: MIME type of the image (e.g., 'image/png')
        minio_url: Presigned URL if stored to MinIO (for external access)
        base64_data_uri: Base64 data URI if stored to MinIO (for LLM vision models)
        object_key: MinIO object key (for reference/cleanup)
        stored_at: ISO timestamp when image was stored
        expires_at: ISO timestamp when presigned URL expires

    Usage:
        # For LLM vision model processing
        if image.base64_data_uri:
            llm_request = {"image_url": image.base64_data_uri}

        # For external/browser access
        if image.minio_url:
            html_img = f'<img src="{image.minio_url}" />'
    """

    source_url: str
    filename: Optional[str] = None
    alt_text: Optional[str] = None
    content_type: Optional[str] = None

    # MinIO storage fields (populated when store_images_to_minio=True)
    minio_url: Optional[str] = None
    base64_data_uri: Optional[str] = None
    object_key: Optional[str] = None
    stored_at: Optional[str] = None
    expires_at: Optional[str] = None

    @property
    def is_stored(self) -> bool:
        """Check if image was successfully stored in MinIO."""
        return self.minio_url is not None or self.base64_data_uri is not None
```

### 2.2 ImageStorageConfig (Generic)

**File**: `qm_app/services/storage/image_storage_service.py`

```python
@dataclass
class ImageStorageConfig:
    """
    Generic configuration for storing images in MinIO.

    This config is service-agnostic. Use factory classmethods to load
    service-specific configurations from YAML.

    Attributes:
        enabled: Whether MinIO storage is enabled
        bucket_name: MinIO bucket name for image storage
        object_key_prefix: Prefix for object keys (e.g., 'confluence-images', 'jira-images')
        ttl_minutes: Minutes before images are auto-deleted (bucket lifecycle)
        presigned_url_expiry_hours: Hours until presigned URL expires (max: 168)
        max_concurrent_downloads: Maximum concurrent image downloads
        max_image_size_bytes: Maximum image size in bytes
    """

    enabled: bool = True
    bucket_name: str = 'tmp-images'
    object_key_prefix: str = 'images'
    ttl_minutes: int = 30
    presigned_url_expiry_hours: float = 0.5  # 30 minutes
    max_concurrent_downloads: int = 5
    max_image_size_bytes: int = 5 * 1024 * 1024  # 5MB

    @classmethod
    def from_yaml_section(
        cls,
        storage_config: Dict[str, Any],
        prefix: str = 'images'
    ) -> 'ImageStorageConfig':
        """
        Load configuration from YAML config section.

        Args:
            storage_config: Dict from YAML config (e.g., config['image_storage'])
            prefix: Object key prefix for this service (e.g., 'confluence-images')

        Returns:
            ImageStorageConfig instance
        """
        return cls(
            enabled=storage_config.get('enabled', True),
            bucket_name=storage_config.get('bucket_name', 'tmp-images'),
            object_key_prefix=prefix,
            ttl_minutes=storage_config.get('ttl_minutes', 30),
            presigned_url_expiry_hours=min(
                storage_config.get('presigned_url_expiry_hours', 0.5),
                168  # Cap at 7 days per MinIO constraint
            ),
            max_concurrent_downloads=storage_config.get('max_concurrent_downloads', 5),
            max_image_size_bytes=storage_config.get('max_image_size_bytes', 5 * 1024 * 1024),
        )

    @classmethod
    def for_confluence(cls, config_service=None) -> 'ImageStorageConfig':
        """
        Factory for Confluence image storage.

        Args:
            config_service: ConfigurationService instance

        Returns:
            ImageStorageConfig configured for Confluence service
        """
        if config_service is None:
            from qm_app.services.configuration_service import ConfigurationService
            config_service = ConfigurationService()

        config = config_service.get_config('confluence_config')
        storage_config = config.get('image_storage', {})
        return cls.from_yaml_section(storage_config, 'confluence-images')

    @classmethod
    def for_jira(cls, config_service=None) -> 'ImageStorageConfig':
        """
        Factory for Jira image storage.

        Args:
            config_service: ConfigurationService instance

        Returns:
            ImageStorageConfig configured for Jira service
        """
        if config_service is None:
            from qm_app.services.configuration_service import ConfigurationService
            config_service = ConfigurationService()

        config = config_service.get_config('jira_service')
        storage_config = config.get('image_storage', {})
        return cls.from_yaml_section(storage_config, 'jira-images')
```

### 2.3 No StoredImageInfo Needed! ✅

The original design had a redundant `StoredImageInfo` model. We removed it because:

1. **`ExtractedImage` is frozen (immutable)** - When storage succeeds, we create a NEW instance with enriched fields
2. **No mapping needed** - The same type flows through the entire pipeline
3. **Simpler code** - Less models = less complexity

---

## 3. Service Implementation

### 3.1 ImageStorageService (Generic)

**File**: `qm_app/services/storage/image_storage_service.py`

```python
"""
Generic Image Storage Service for storing images in MinIO.

This service can be used by any component that needs to:
1. Download images from authenticated sources
2. Store them in MinIO
3. Generate presigned URLs and base64 data URIs for LLM processing

Usage:
    from qm_app.services.storage.image_storage_service import (
        ImageStorageService,
        ImageStorageConfig,
        get_confluence_image_storage,
        get_jira_image_storage,
    )

    # Confluence usage
    storage = get_confluence_image_storage()
    stored_images = await storage.store_images_batch(images, context_id="page-123")

    # Jira usage
    storage = get_jira_image_storage()
    stored_images = await storage.store_images_batch(images, context_id="PROJ-456")

    # Custom config
    config = ImageStorageConfig(bucket_name='custom-bucket', object_key_prefix='custom')
    storage = ImageStorageService(config)

Design Reference:
    - qm_app/services/storage/result_storage_service.py (pattern to follow)
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List

from qm_app.services.confluence_service.models.extracted_content_models import ExtractedImage
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService
from qm_app.utils.logger import app_logger as logger


class ImageStorageService:
    """
    Generic service for storing images in MinIO with both
    presigned URLs and base64 data URIs for LLM vision model processing.

    Follows the pattern from result_storage_service.py.
    Can be used by Confluence, Jira, or any service that needs image storage.
    """

    def __init__(
        self,
        config: ImageStorageConfig,
    ):
        """
        Initialize image storage service.

        Args:
            config: Storage configuration (use factory methods for service-specific configs)
        """
        self.config = config
        self._storage_service = None  # Lazy initialization
        self._download_service = None  # Lazy initialization

    @property
    def storage_service(self) -> MinIOStorageService:
        """Lazy-load MinIO storage service."""
        if self._storage_service is None:
            from qm_app.services.storage import get_storage_service
            # Convert minutes to days for bucket lifecycle (minimum 1 day)
            ttl_days = max(1, self.config.ttl_minutes // (24 * 60)) or 1
            self._storage_service = get_storage_service(
                bucket_name=self.config.bucket_name,
                ttl_days=ttl_days
            )
        return self._storage_service

    @property
    def download_service(self):
        """Lazy-load image download service."""
        if self._download_service is None:
            from qm_app.services.image_convert_service.image_download_service import (
                ImageDownloadService
            )
            self._download_service = ImageDownloadService(
                max_image_size=self.config.max_image_size_bytes,
            )
        return self._download_service

    async def store_images_batch(
        self,
        images: List[ExtractedImage],
        context_id: str,
    ) -> List[ExtractedImage]:
        """
        Download and store multiple images to MinIO concurrently.

        Args:
            images: List of ExtractedImage objects to store
            context_id: Context identifier for object key prefix
                        (e.g., page_id for Confluence, issue_key for Jira)

        Returns:
            List of ExtractedImage with minio_url and base64_data_uri populated.
            Original images returned unchanged on failure.
        """
        if not self.config.enabled or not images:
            return images

        semaphore = asyncio.Semaphore(self.config.max_concurrent_downloads)

        async def store_with_semaphore(image: ExtractedImage) -> ExtractedImage:
            async with semaphore:
                return await self.store_single_image(image, context_id)

        tasks = [store_with_semaphore(img) for img in images]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle results - return original on failure
        stored_images = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning(f"Failed to store image {images[i].source_url}: {result}")
                stored_images.append(images[i])  # Return original on failure
            else:
                stored_images.append(result)

        logger.info(
            f"Stored {sum(1 for img in stored_images if img.is_stored)}/{len(images)} "
            f"images to MinIO for context {context_id}"
        )

        return stored_images

    async def store_single_image(
        self,
        image: ExtractedImage,
        context_id: str,
    ) -> ExtractedImage:
        """
        Download and store a single image to MinIO.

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
            # Download image
            image_bytes = await self.download_service.download_image(image.source_url)
            if not image_bytes:
                logger.warning(f"Failed to download image: {image.source_url}")
                return image

            # Detect content type
            content_type = self.download_service.detect_mime_type(
                image.source_url, image_bytes
            )

            # Build object key using config prefix
            object_key = self._build_object_key(context_id, image)

            # Save to MinIO
            self.storage_service.save_file(
                object_key=object_key,
                file_data=image_bytes,
                content_type=content_type,
                metadata={
                    'source_url': image.source_url,
                    'context_id': context_id,
                    'stored_at': datetime.utcnow().isoformat(),
                }
            )

            # Generate presigned URL
            minio_url = self.storage_service.get_presigned_url(
                object_key=object_key,
                expiry_hours=self.config.presigned_url_expiry_hours
            )

            # Generate base64 data URI (for LLM vision models)
            base64_data_uri = self._generate_base64_data_uri(image_bytes, content_type)

            stored_at = datetime.utcnow()
            expires_at = stored_at + timedelta(
                hours=self.config.presigned_url_expiry_hours
            )

            logger.debug(
                f"Stored image to MinIO: {object_key} "
                f"({len(image_bytes)} bytes, {content_type})"
            )

            # Return NEW ExtractedImage with storage fields
            # Note: ExtractedImage is frozen, so we create a new instance
            return ExtractedImage(
                source_url=image.source_url,
                filename=image.filename,
                alt_text=image.alt_text,
                content_type=content_type,
                minio_url=minio_url,
                base64_data_uri=base64_data_uri,
                object_key=object_key,
                stored_at=stored_at.isoformat(),
                expires_at=expires_at.isoformat(),
            )

        except Exception as e:
            logger.error(f"Failed to store image {image.source_url}: {e}")
            return image  # Return original on failure

    def _build_object_key(self, context_id: str, image: ExtractedImage) -> str:
        """
        Build MinIO object key for image.

        Format: {prefix}/{context_id}/{timestamp}_{filename}
        Example: confluence-images/page-123/20260123_120000_screenshot.png

        Args:
            context_id: Context identifier (page_id, issue_key, etc.)
            image: ExtractedImage object

        Returns:
            Object key string
        """
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S_%f')[:20]  # Include microseconds for uniqueness
        filename = image.filename or 'image'

        # Sanitize components
        safe_context = MinIOStorageService.sanitize_path_component(context_id)
        safe_filename = MinIOStorageService.sanitize_path_component(filename)

        return f"{self.config.object_key_prefix}/{safe_context}/{timestamp}_{safe_filename}"

    @staticmethod
    def _generate_base64_data_uri(image_bytes: bytes, content_type: str) -> str:
        """
        Generate base64 data URI from image bytes.

        Args:
            image_bytes: Raw image bytes
            content_type: MIME type (e.g., 'image/png')

        Returns:
            Data URI string (e.g., 'data:image/png;base64,iVBORw0KGgo...')
        """
        import base64
        encoded = base64.b64encode(image_bytes).decode('utf-8')
        return f"data:{content_type};base64,{encoded}"
```

### 3.2 Factory Functions

```python
# =============================================================================
# Factory Functions for Service-Specific Configurations
# =============================================================================

def get_confluence_image_storage(
    config_service=None,
) -> ImageStorageService:
    """
    Get image storage service configured for Confluence.

    Args:
        config_service: Optional ConfigurationService (uses default if None)

    Returns:
        ImageStorageService for Confluence images

    Example:
        storage = get_confluence_image_storage()
        images = await storage.store_images_batch(images, context_id="page-123456")
    """
    config = ImageStorageConfig.for_confluence(config_service)
    return ImageStorageService(config)


def get_jira_image_storage(
    config_service=None,
) -> ImageStorageService:
    """
    Get image storage service configured for Jira.

    Args:
        config_service: Optional ConfigurationService (uses default if None)

    Returns:
        ImageStorageService for Jira images

    Example:
        storage = get_jira_image_storage()
        images = await storage.store_images_batch(images, context_id="PROJ-123")
    """
    config = ImageStorageConfig.for_jira(config_service)
    return ImageStorageService(config)
```

### 3.3 Module Exports

**File**: `qm_app/services/storage/__init__.py` (update)

```python
# Add to existing exports
from .image_storage_service import (
    ImageStorageService,
    ImageStorageConfig,
    get_confluence_image_storage,
    get_jira_image_storage,
)

__all__ = [
    # Existing exports...
    'get_visual_diff_storage',
    'get_reference_image_storage',
    'get_debug_image_storage',
    'get_storage_service',
    'get_presigned_url_safe',
    'StorageServiceConfig',
    # New exports
    'ImageStorageService',
    'ImageStorageConfig',
    'get_confluence_image_storage',
    'get_jira_image_storage',
]
```

---

## 4. Integration Examples

### 4.1 Confluence Service Integration

**File**: `qm_app/services/confluence_service/confluence_service.py`

```python
async def extract_content_async(
    self,
    request: ContentExtractionRequest,
    page: Optional[ConfluencePage] = None,
) -> Optional[ExtractedPageContent]:
    """
    Extract content from a Confluence page using pure extraction functions.

    ... existing docstring ...
    """
    try:
        # ... existing code for fetching page ...

        # Extract images via Confluence Attachments API
        if request.extract_images:
            confluence_images = await self.extract_images_from_page_async(request.page_id)
            images = [
                ExtractedImage(
                    source_url=img.url,
                    filename=img.filename,
                    alt_text=img.alt_text,
                    content_type=img.content_type,
                )
                for img in confluence_images
            ]

            # NEW: Store images to MinIO if requested
            if request.store_images_to_minio and images:
                from qm_app.services.storage import get_confluence_image_storage
                storage = get_confluence_image_storage()
                images = await storage.store_images_batch(
                    images=images,
                    context_id=request.page_id
                )

        # ... rest of extraction ...

        return ExtractedPageContent(
            plain_text=plain_text,
            images=images,
            urls=urls,
            tables=tables,
            extraction_timestamp=datetime.now(timezone.utc).isoformat(),
        )
```

### 4.2 Jira Service Integration (Future)

**File**: `qm_app/services/jira_service/jira_attachment_service.py` (example)

```python
async def extract_attachments_with_storage(
    self,
    issue_key: str,
    store_to_minio: bool = False,
) -> List[ExtractedImage]:
    """
    Extract attachments from Jira issue with optional MinIO storage.
    """
    # Fetch attachments from Jira API
    attachments = await self.get_issue_attachments_async(issue_key)

    images = [
        ExtractedImage(
            source_url=att.content_url,
            filename=att.filename,
            content_type=att.mime_type,
        )
        for att in attachments
        if att.mime_type.startswith('image/')
    ]

    # Store to MinIO if requested
    if store_to_minio and images:
        from qm_app.services.storage import get_jira_image_storage
        storage = get_jira_image_storage()
        images = await storage.store_images_batch(
            images=images,
            context_id=issue_key  # e.g., "PROJ-123"
        )

    return images
```

---

## 5. Deprecation Plan

### 5.1 Files to Deprecate

| File | Action | Replacement |
|------|--------|-------------|
| `qm_app/services/confluence_service/utils/image_extractor.py` | Deprecate | Use Attachments API in `confluence_service.py` |
| `qm_app/services/confluence_service/models/confluence_operation_model.py` | Deprecate `ConfluenceImage` | Use `ExtractedImage` from `extracted_content_models.py` |

### 5.2 Deprecation Implementation

**Add deprecation warning to `image_extractor.py`**:

```python
"""
Image Extractor Utilities for Confluence

DEPRECATED: This module is deprecated and will be removed in a future version.
Use the Attachments API via ConfluenceService.extract_images_from_page_async() instead.

Migration Guide:
    # Old (deprecated)
    from qm_app.services.confluence_service.utils.image_extractor import (
        extract_images_from_storage_format,
        ConfluenceImage,
    )
    images = extract_images_from_storage_format(content)

    # New (recommended)
    from qm_app.services.confluence_service import ConfluenceService
    service = ConfluenceService()
    page = await service.get_page_by_id_async(
        page_id,
        extract_content=True,
        extraction_options=ContentExtractionOptions(
            extract_images=True,
            store_images_to_minio=True,  # Optional: store to MinIO
        )
    )
    images = page.extracted_content.images  # List[ExtractedImage]

Design Reference: IMAGE_STORAGE_SERVICE_TDD_PLAN.md
"""

import warnings

warnings.warn(
    "image_extractor.py is deprecated. Use ConfluenceService.extract_images_from_page_async() instead.",
    DeprecationWarning,
    stacklevel=2
)

# ... existing code ...
```

**Add deprecation warning to `ConfluenceImage`**:

```python
@dataclass
class ConfluenceImage:
    """
    Represents an image found in Confluence content.

    DEPRECATED: Use ExtractedImage from extracted_content_models.py instead.

    Migration:
        from qm_app.services.confluence_service.models.extracted_content_models import ExtractedImage
    """

    def __post_init__(self):
        warnings.warn(
            "ConfluenceImage is deprecated. Use ExtractedImage instead.",
            DeprecationWarning,
            stacklevel=2
        )
```

---

## 6. Test Strategy

### 6.1 Unit Tests

**File**: `qm_app/services/storage/tests/test_image_storage_service.py`

| Test Case | Type | Description |
|-----------|------|-------------|
| `test_config_from_yaml_confluence` | Happy Path | Load config from confluence_config.yaml |
| `test_config_from_yaml_jira` | Happy Path | Load config from jira_service.yaml |
| `test_config_defaults` | Happy Path | Default values when config missing |
| `test_store_single_image_success` | Happy Path | Download and store single image |
| `test_store_images_batch_success` | Happy Path | Store multiple images concurrently |
| `test_base64_data_uri_generation` | Happy Path | Verify base64 encoding is correct |
| `test_store_image_download_failure` | Negative | Return original image on download failure |
| `test_store_image_minio_failure` | Negative | Return original image on MinIO failure |
| `test_store_images_disabled` | Edge Case | Return unchanged when storage disabled |
| `test_store_images_empty_list` | Edge Case | Handle empty image list |
| `test_build_object_key_sanitization` | Edge Case | Sanitize special characters in filename |
| `test_build_object_key_uses_prefix` | Edge Case | Object key uses config prefix |
| `test_presigned_url_expiry_cap` | Edge Case | Cap presigned URL expiry at 168 hours |
| `test_concurrent_limit` | Edge Case | Respect max_concurrent_downloads |

### 6.2 Integration Tests

**File**: `qm_app/services/storage/tests/test_image_storage_service_real_world.py`

| Test Case | Type | Description |
|-----------|------|-------------|
| `test_real_confluence_page_with_images` | Integration | Extract and store real Confluence page images |
| `test_base64_data_uri_valid_format` | Integration | Verify base64 URI is valid data URL format |
| `test_presigned_url_accessible` | Integration | Verify presigned URL is accessible via HTTP |
| `test_different_image_formats` | Integration | Test PNG, JPEG, GIF images |
| `test_factory_function_confluence` | Integration | Test get_confluence_image_storage() |
| `test_factory_function_jira` | Integration | Test get_jira_image_storage() |

### 6.3 Debug Playground

**File**: `qm_app/services/storage/tests/debug_playground_image_storage.py`

```python
"""
Debug Playground for ImageStorageService

Run this file to manually test image storage functionality:
    python -m qm_app.services.storage.tests.debug_playground_image_storage

Or use debugger in IDE to step through the code.
"""

import asyncio
from qm_app.services.confluence_service import ConfluenceService
from qm_app.services.confluence_service.models.extracted_content_models import (
    ContentExtractionOptions,
)
from qm_app.services.storage import get_confluence_image_storage


async def main():
    """Main debug function."""
    # Test page ID with images (replace with actual page ID)
    TEST_PAGE_ID = "123456789"

    # =================================================================
    # Test 1: Direct ImageStorageService usage
    # =================================================================
    print("\n=== Test 1: Direct ImageStorageService usage ===")

    from qm_app.services.confluence_service.models.extracted_content_models import ExtractedImage

    # Create test image (use a real public image URL for testing)
    test_images = [
        ExtractedImage(
            source_url="https://via.placeholder.com/150",
            filename="test_image.png",
        )
    ]

    storage = get_confluence_image_storage()
    stored_images = await storage.store_images_batch(
        images=test_images,
        context_id="test-page-123"
    )

    for img in stored_images:
        print(f"Source: {img.source_url}")
        print(f"Is stored: {img.is_stored}")
        print(f"MinIO URL: {img.minio_url}")
        print(f"Base64 (first 50 chars): {img.base64_data_uri[:50] if img.base64_data_uri else 'N/A'}...")

    # =================================================================
    # Test 2: Via ConfluenceService integration
    # =================================================================
    print("\n=== Test 2: Via ConfluenceService integration ===")

    service = ConfluenceService()

    page = await service.get_page_by_id_async(
        TEST_PAGE_ID,
        extract_content=True,
        extraction_options=ContentExtractionOptions(
            extract_images=True,
            store_images_to_minio=True,
        )
    )

    if page and page.extracted_content:
        print(f"Page: {page.title}")
        print(f"Images found: {len(page.extracted_content.images)}")

        for i, img in enumerate(page.extracted_content.images):
            print(f"\nImage {i + 1}:")
            print(f"  Source URL: {img.source_url}")
            print(f"  Filename: {img.filename}")
            print(f"  Is stored: {img.is_stored}")
            print(f"  MinIO URL: {img.minio_url}")
            print(f"  Base64 (first 100 chars): {img.base64_data_uri[:100] if img.base64_data_uri else 'N/A'}...")


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 7. Configuration Reference

### 7.1 confluence_config.yaml (already exists)

```yaml
# -----------------------------------------------------------------------------
# Image Storage settings (MinIO)
# -----------------------------------------------------------------------------
image_storage:
  # Enable/disable MinIO storage for images
  enabled: True

  # MinIO bucket configuration
  bucket_name: "confluence-tmp-images"

  # TTL in minutes (30 = 0.5 hour) - for bucket lifecycle
  ttl_minutes: 30

  # Presigned URL expiry in hours (must be <= 168 hours per MinIO constraint)
  presigned_url_expiry_hours: 0.5

  # Maximum concurrent image downloads
  max_concurrent_downloads: 5

  # Maximum image size in bytes (5MB)
  max_image_size_bytes: 5242880
```

### 7.2 jira_service.yaml (add if needed for Jira)

```yaml
# -----------------------------------------------------------------------------
# Image Storage settings (MinIO) - for Jira attachments
# -----------------------------------------------------------------------------
image_storage:
  enabled: True
  bucket_name: "jira-tmp-images"
  ttl_minutes: 30
  presigned_url_expiry_hours: 0.5
  max_concurrent_downloads: 5
  max_image_size_bytes: 5242880
```

---

## 8. Implementation Checklist

### Phase 1: Model Enhancement
- [ ] Add new fields to `ExtractedImage` in `qm_app/services/confluence_service/models/extracted_content_models.py`:
  - [ ] `base64_data_uri: Optional[str]`
  - [ ] `object_key: Optional[str]`
  - [ ] `stored_at: Optional[str]`
  - [ ] `expires_at: Optional[str]`
- [ ] Add `is_stored` property to `ExtractedImage`

### Phase 2: Service Implementation (in `qm_app/services/storage/`)
- [ ] Create `qm_app/services/storage/image_storage_service.py` with:
  - [ ] `ImageStorageConfig` dataclass (with `for_confluence()`, `for_jira()` factory methods)
  - [ ] `ImageStorageService` class
  - [ ] `get_confluence_image_storage()` factory function
  - [ ] `get_jira_image_storage()` factory function
- [ ] Update `qm_app/services/storage/__init__.py` to export new classes

### Phase 3: Integration
- [ ] Update `confluence_service.py` to use `ImageStorageService` from `qm_app.services.storage`
- [ ] Add `_get_confluence_credentials()` helper method
- [ ] Update `extract_content_async()` to store images when `store_images_to_minio=True`

### Phase 4: Deprecation
- [ ] Add deprecation warning to `qm_app/services/confluence_service/utils/image_extractor.py`
- [ ] Add deprecation warning to `ConfluenceImage` in `confluence_operation_model.py`
- [ ] Update imports in any files using deprecated modules

### Phase 5: Testing
- [ ] Create `qm_app/services/storage/tests/test_image_storage_service.py` unit tests
- [ ] Create `qm_app/services/storage/tests/test_image_storage_service_real_world.py` integration tests
- [ ] Create `qm_app/services/storage/tests/debug_playground_image_storage.py`

### Phase 6: Documentation
- [ ] Update `qm_app/services/confluence_service/docs/QUICK_REFERENCE.md` with new usage examples
- [ ] Update `qm_app/services/storage/README.md` with ImageStorageService docs

---

## 9. Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| MinIO connection failure | Medium | High | Graceful fallback - return original image without storage |
| Image download timeout | Medium | Medium | Use retry with backoff from existing retry service |
| Large image causing OOM | Low | High | Enforce max_image_size_bytes limit |
| Presigned URL expiry | Low | Medium | Use short TTL (30 min) matching storage TTL |
| Concurrent download overload | Low | Medium | Use semaphore to limit concurrent downloads |

---

## 10. Approval

**Author**: TDD Architect (AI Assistant)
**Date**: 2026-01-23
**Status**: PENDING USER APPROVAL

Please review and confirm before implementation begins.
