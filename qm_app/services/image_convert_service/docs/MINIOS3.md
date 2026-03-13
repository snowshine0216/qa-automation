# MinIO S3 Storage Service Design

## Overview

This document describes a generic MinIO S3-based storage solution for the QAnalyst application. MinIO provides S3-compatible object storage that enables efficient, scalable storage of any file type with automatic lifecycle management.

**Use Cases:**
- Visual Diff images (PNG, JPEG)
- Test reports (JSON, PDF, HTML)
- Confluence page screenshots
- ABA test results
- Any other file storage needs across the application

## Architecture

### Three-Tier Storage Strategy

```
┌─────────────────────────────────────────────────┐
│ Tier 1: Redis Cache (Metadata Only)            │
│ - Store: MinIO object keys/URLs                │
│ - TTL: 30 minutes                               │
│ - Purpose: Fast lookup of file locations       │
└─────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────┐
│ Tier 2: MinIO S3 (File Storage)                │
│ - Store: Any file type (images, docs, etc.)    │
│ - TTL: Configurable (default: 7 days)          │
│ - Access: Presigned URLs for retrieval         │
└─────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────┐
│ Tier 3: PostgreSQL (Metadata & References)     │
│ - Store: File metadata + MinIO keys            │
│ - Retention: Long-term (30+ days)               │
│ - Purpose: Historical tracking & indexing      │
└─────────────────────────────────────────────────┘
```

## Components

### 1. MinIO Storage Service

**File**: `qm_app/services/image_convert_service/minio_storage_service.py`

#### Purpose
- Generic file upload/download to MinIO S3
- Generate presigned URLs for secure file access
- Manage bucket lifecycle policies
- Support for any file type (images, documents, JSON, etc.)
- Flexible object key generation with helper methods

#### Class: `MinIOStorageService`

```python
from minio import Minio
from minio.error import S3Error
from minio.lifecycleconfig import LifecycleConfig, Rule, Expiration
from datetime import timedelta
from typing import Optional, Dict, List
import io
import os
from pathlib import Path
from django.conf import settings
from qm_app.utils.logger import image_service_logger as logger

class MinIOStorageService:
    """
    Generic MinIO S3-compatible storage service for file management
    
    Features:
    - Automatic bucket creation and lifecycle management
    - Presigned URL generation for secure access
    - Flexible object key generation
    - Support for any file type (images, documents, etc.)
    - Automatic cleanup after TTL expiration
    - Batch operations support
    """
    
    def __init__(
        self,
        endpoint: Optional[str] = None,
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None,
        bucket_name: Optional[str] = None,
        ttl_days: Optional[int] = None,
        secure: Optional[bool] = None
    ):
        """
        Initialize MinIO storage service
        
        Configuration priority:
        1. Explicit parameters passed to __init__
        2. Django settings (MINIO_*)
        3. Default values
        
        Args:
            endpoint: MinIO server endpoint (default: from settings.MINIO_ENDPOINT)
            access_key: MinIO access key (default: from settings.MINIO_ACCESS_KEY)
            secret_key: MinIO secret key (default: from settings.MINIO_SECRET_KEY)
            bucket_name: S3 bucket name (default: from settings.MINIO_BUCKET_NAME)
            ttl_days: Days before files are auto-deleted (default: from settings.MINIO_TTL_DAYS)
            secure: Use HTTPS for connections (default: from settings.MINIO_SECURE)
        """
        # Load from Django settings with fallback defaults
        self.endpoint = endpoint or getattr(settings, 'MINIO_ENDPOINT', 'minio:9000')
        self.access_key = access_key or getattr(settings, 'MINIO_ACCESS_KEY', 'minioadmin')
        self.secret_key = secret_key or getattr(settings, 'MINIO_SECRET_KEY', 'minioadmin')
        self.bucket_name = bucket_name or getattr(settings, 'MINIO_BUCKET_NAME', 'qanalyst-storage')
        self.ttl_days = ttl_days if ttl_days is not None else getattr(settings, 'MINIO_TTL_DAYS', 7)
        self.secure = secure if secure is not None else getattr(settings, 'MINIO_SECURE', False)
        
        # Initialize MinIO client
        self.client = Minio(
            self.endpoint,
            access_key=self.access_key,
            secret_key=self.secret_key,
            secure=self.secure
        )
        
        # Ensure bucket exists with lifecycle policy
        self._ensure_bucket_with_lifecycle()
        
        logger.info(
            f"MinIOStorageService initialized: endpoint={self.endpoint}, "
            f"bucket={self.bucket_name}, ttl={self.ttl_days} days"
        )
    
    def _ensure_bucket_with_lifecycle(self):
        """Create bucket if it doesn't exist and set lifecycle policy"""
        try:
            # Check if bucket exists
            if not self.client.bucket_exists(self.bucket_name):
                logger.info(f"Creating bucket: {self.bucket_name}")
                self.client.make_bucket(self.bucket_name)
            
            # Set lifecycle policy for automatic cleanup (if TTL > 0)
            if self.ttl_days > 0:
                lifecycle_config = LifecycleConfig(
                    [
                        Rule(
                            rule_id="auto-delete-old-files",
                            status="Enabled",
                            expiration=Expiration(days=self.ttl_days)
                        )
                    ]
                )
                
                self.client.set_bucket_lifecycle(self.bucket_name, lifecycle_config)
                logger.info(f"Lifecycle policy set: auto-delete after {self.ttl_days} days")
            
        except S3Error as e:
            logger.error(f"Failed to setup bucket: {e}")
            raise
    
    def save_file(
        self,
        object_key: str,
        file_data: bytes,
        content_type: str = 'application/octet-stream',
        metadata: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Save file to MinIO and return object key
        
        Args:
            object_key: S3 object key (path) for the file
            file_data: Raw file bytes
            content_type: MIME type of the file (default: application/octet-stream)
            metadata: Optional metadata dict to attach to the object
        
        Returns:
            S3 object key for the uploaded file
        
        Raises:
            S3Error: If upload fails
        """
        try:
            # Upload file to MinIO
            self.client.put_object(
                bucket_name=self.bucket_name,
                object_name=object_key,
                data=io.BytesIO(file_data),
                length=len(file_data),
                content_type=content_type,
                metadata=metadata or {}
            )
            
            logger.info(
                f"Uploaded file to MinIO: {object_key} "
                f"({len(file_data)} bytes, type: {content_type})"
            )
            
            return object_key
            
        except S3Error as e:
            logger.error(f"Failed to upload file to MinIO: {e}")
            raise
    
    def get_file(self, object_key: str) -> Optional[bytes]:
        """
        Retrieve file from MinIO
        
        Args:
            object_key: S3 object key
        
        Returns:
            File bytes or None if not found
        """
        try:
            response = self.client.get_object(self.bucket_name, object_key)
            file_data = response.read()
            response.close()
            response.release_conn()
            
            logger.info(f"Retrieved file from MinIO: {object_key}")
            return file_data
            
        except S3Error as e:
            if e.code == 'NoSuchKey':
                logger.warning(f"File not found in MinIO: {object_key}")
                return None
            logger.error(f"Failed to retrieve file from MinIO: {e}")
            raise
    
    def get_presigned_url(
        self,
        object_key: str,
        expiry_hours: int = 24
    ) -> Optional[str]:
        """
        Generate presigned URL for file access
        
        Args:
            object_key: S3 object key
            expiry_hours: URL expiration time in hours
        
        Returns:
            Presigned URL or None if object doesn't exist
        """
        try:
            # Check if object exists
            self.client.stat_object(self.bucket_name, object_key)
            
            # Generate presigned URL
            url = self.client.presigned_get_object(
                bucket_name=self.bucket_name,
                object_name=object_key,
                expires=timedelta(hours=expiry_hours)
            )
            
            logger.info(
                f"Generated presigned URL for {object_key} "
                f"(expires in {expiry_hours}h)"
            )
            
            return url
            
        except S3Error as e:
            if e.code == 'NoSuchKey':
                logger.warning(f"Object not found for presigned URL: {object_key}")
                return None
            logger.error(f"Failed to generate presigned URL: {e}")
            raise
    
    def delete_file(self, object_key: str) -> bool:
        """
        Delete file from MinIO
        
        Args:
            object_key: S3 object key
        
        Returns:
            True if deleted successfully, False otherwise
        """
        try:
            self.client.remove_object(self.bucket_name, object_key)
            logger.info(f"Deleted file from MinIO: {object_key}")
            return True
            
        except S3Error as e:
            logger.error(f"Failed to delete file from MinIO: {e}")
            return False
    
    def delete_by_prefix(self, prefix: str) -> int:
        """
        Delete all files with a specific prefix
        
        Args:
            prefix: Object key prefix (e.g., 'visual-diff/TEST-001/')
        
        Returns:
            Number of files deleted
        """
        deleted_count = 0
        
        try:
            # List all objects with the prefix
            objects = self.client.list_objects(
                self.bucket_name,
                prefix=prefix,
                recursive=True
            )
            
            # Delete each object
            for obj in objects:
                if self.delete_file(obj.object_name):
                    deleted_count += 1
            
            logger.info(
                f"Deleted {deleted_count} files with prefix '{prefix}'"
            )
            
            return deleted_count
            
        except S3Error as e:
            logger.error(f"Failed to delete files by prefix: {e}")
            return deleted_count
    
    def list_files(self, prefix: str = '', recursive: bool = True) -> List[Dict[str, any]]:
        """
        List files in bucket with optional prefix filter
        
        Args:
            prefix: Object key prefix filter (default: '' = all files)
            recursive: List recursively (default: True)
        
        Returns:
            List of dicts with file info: {object_name, size, last_modified}
        """
        try:
            objects = self.client.list_objects(
                self.bucket_name,
                prefix=prefix,
                recursive=recursive
            )
            
            files = []
            for obj in objects:
                files.append({
                    'object_name': obj.object_name,
                    'size': obj.size,
                    'last_modified': obj.last_modified,
                    'etag': obj.etag
                })
            
            logger.info(f"Listed {len(files)} files with prefix '{prefix}'")
            return files
            
        except S3Error as e:
            logger.error(f"Failed to list files: {e}")
            return []
    
    def file_exists(self, object_key: str) -> bool:
        """
        Check if file exists in MinIO
        
        Args:
            object_key: S3 object key
        
        Returns:
            True if file exists, False otherwise
        """
        try:
            self.client.stat_object(self.bucket_name, object_key)
            return True
        except S3Error as e:
            if e.code == 'NoSuchKey':
                return False
            logger.error(f"Error checking file existence: {e}")
            raise
    
    @staticmethod
    def sanitize_path_component(component: str) -> str:
        """
        Sanitize a path component for use in object keys
        
        Args:
            component: Path component to sanitize
        
        Returns:
            Sanitized component safe for S3 object keys
        """
        # Replace problematic characters
        safe = component.replace('/', '_').replace('\\', '_').replace(' ', '_')
        # Remove any other potentially problematic characters
        safe = ''.join(c for c in safe if c.isalnum() or c in '-_.')
        return safe
    
    @staticmethod
    def build_object_key(*parts: str, extension: str = None) -> str:
        """
        Build an object key from path components
        
        Args:
            *parts: Path components (will be sanitized)
            extension: Optional file extension (e.g., 'png', 'json')
        
        Returns:
            Complete object key path
        
        Example:
            build_object_key('visual-diff', 'TEST-001', 'baseline', extension='png')
            # Returns: 'visual-diff/TEST-001/baseline.png'
        """
        sanitized_parts = [MinIOStorageService.sanitize_path_component(p) for p in parts if p]
        key = '/'.join(sanitized_parts)
        
        if extension:
            # Remove leading dot if present
            ext = extension.lstrip('.')
            key = f"{key}.{ext}"
        
        return key
```

### 2. Data Models

**File**: `qm_app/services/image_convert_service/models.py` (NEW)

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class ImageConversionResult:
    """
    Result of image conversion operation
    
    Attributes:
        data_uri: Base64 data URI (None if not requested or failed)
        presigned_url: MinIO presigned URL (None if MinIO disabled or failed)
        minio_object_key: MinIO object key (None if MinIO disabled or failed)
        success: Whether the conversion was successful
        error: Error message if conversion failed
    """
    data_uri: Optional[str] = None
    presigned_url: Optional[str] = None
    minio_object_key: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    
    def get_image_url(self) -> Optional[str]:
        """
        Get the best available image URL
        
        Priority:
        1. Presigned URL (most efficient for external APIs)
        2. Data URI (fallback)
        
        Returns:
            Image URL or None if no image available
        """
        return self.presigned_url or self.data_uri
```

### 3. Integration with ImageConvertService

**File**: `qm_app/services/image_convert_service/image_convert_service.py` (UPDATED)

#### Data Models

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class ImageConversionResult:
    """
    Result of image conversion operation
    
    Attributes:
        data_uri: Base64 data URI (None if not requested or failed)
        presigned_url: MinIO presigned URL (None if MinIO disabled or failed)
        minio_object_key: MinIO object key (None if MinIO disabled or failed)
        success: Whether the conversion was successful
        error: Error message if conversion failed
    """
    data_uri: Optional[str] = None
    presigned_url: Optional[str] = None
    minio_object_key: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    
    def get_image_url(self) -> Optional[str]:
        """
        Get the best available image URL
        
        Priority:
        1. Presigned URL (most efficient for external APIs)
        2. Data URI (fallback)
        
        Returns:
            Image URL or None if no image available
        """
        return self.presigned_url or self.data_uri
```

#### Updated Implementation

```python
from typing import Optional, List, Callable, Awaitable
import asyncio
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set, generate_cache_key
from qm_app.services.image_convert_service.models import ImageConversionResult

class ImageConvertService:
    """
    High-level image conversion operations with MinIO storage
    """
    
    def __init__(
        self,
        download_service: Optional[ImageDownloadService] = None,
        encoding_service: Optional[ImageEncodingService] = None,
        storage_service: Optional[MinIOStorageService] = None,
        concurrency_limit: Optional[int] = None,
        cache_enabled: Optional[bool] = None,
        use_minio: Optional[bool] = None,
        use_data_uri: Optional[bool] = None,
    ):
        """
        Initialize conversion service with MinIO storage
        
        Args:
            download_service: Image download service (optional)
            encoding_service: Image encoding service (optional)
            storage_service: MinIO storage service (optional, creates default if None)
            concurrency_limit: Max concurrent downloads (optional, loads from config if None)
            cache_enabled: Enable Redis caching (optional, loads from config if None)
            use_minio: Enable MinIO storage for images (optional, loads from config if None)
            use_data_uri: Always generate data URIs (optional, loads from config if None)
        """
        # Load configuration
        config_service = get_config_service()
        config = config_service.get_config('image_convert')
        image_config = config.get('image_convert', {})
        
        # Initialize services
        self.download_service = download_service or ImageDownloadService()
        self.encoding_service = encoding_service or ImageEncodingService()
        
        # MinIO storage (optional)
        self.use_minio = (
            use_minio
            if use_minio is not None
            else image_config.get('use_minio', False)
        )
        
        if self.use_minio:
            self.storage_service = storage_service or MinIOStorageService()
        else:
            self.storage_service = None
        
        # Configuration options
        self.cache_enabled = (
            cache_enabled
            if cache_enabled is not None
            else image_config.get('cache_enabled', False)
        )
        
        self.use_data_uri = (
            use_data_uri
            if use_data_uri is not None
            else image_config.get('use_data_uri', True)
        )
        
        self.concurrency_limit = (
            concurrency_limit
            if concurrency_limit is not None
            else image_config.get('concurrency_limit', 10)
        )
        
        self.semaphore = asyncio.Semaphore(self.concurrency_limit)
        
        logger.info(
            f"ImageConvertService initialized: "
            f"concurrency_limit={self.concurrency_limit}, "
            f"cache_enabled={self.cache_enabled}, "
            f"use_minio={self.use_minio}, "
            f"use_data_uri={self.use_data_uri}"
        )
    
    async def convert_and_store_image(
        self,
        url: str,
        object_key: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None,
        mime_type: Optional[str] = None
    ) -> ImageConversionResult:
        """
        Convert image URL and optionally store in MinIO
        
        Args:
            url: Image URL to convert
            object_key: Optional MinIO object key. If None and use_minio=True,
                       a key will be auto-generated using URL hash.
                       Example: 'visual-diff/TEST-001/baseline.png'
                              'confluence/page-123/screenshot.png'
                              'reports/2024-12-04/summary.png'
            metadata: Optional metadata dict to attach to MinIO object
                     Example: {'test_id': 'TEST-001', 'type': 'baseline'}
                             {'page_id': '123', 'captured_at': '2024-12-04'}
            mime_type: Optional MIME type override (auto-detected if None)
        
        Returns:
            ImageConversionResult with:
            - data_uri: Base64 data URI (if use_data_uri=True)
            - presigned_url: MinIO presigned URL (if use_minio=True)
            - minio_object_key: MinIO object key (if use_minio=True)
            - success: True if conversion succeeded
            - error: Error message if failed
        
        Example:
            # Visual diff use case
            result = await service.convert_and_store_image(
                url='http://example.com/image.png',
                object_key='visual-diff/TEST-001/baseline.png',
                metadata={'test_id': 'TEST-001', 'type': 'baseline'}
            )
            
            # Confluence screenshot use case
            result = await service.convert_and_store_image(
                url='http://confluence.com/page.png',
                object_key='confluence/page-123/screenshot.png',
                metadata={'page_id': '123', 'captured_at': '2024-12-04'}
            )
            
            # Simple conversion (auto-generated key)
            result = await service.convert_and_store_image(
                url='http://example.com/image.png'
            )
        """
        if not url:
            return ImageConversionResult(
                success=False,
                error="No URL provided"
            )
        
        # Check Redis cache for MinIO object key
        if self.cache_enabled and self.use_minio and object_key:
            cache_key = self._get_cache_key(object_key)
            cached_object_key = safe_cache_get(cache_key)
            
            if cached_object_key:
                logger.info(f"Cache hit for MinIO object key: {cached_object_key}")
                
                # Build result from cache
                result = ImageConversionResult(
                    minio_object_key=cached_object_key,
                    success=True
                )
                
                # Generate presigned URL if MinIO enabled
                if self.use_minio:
                    result.presigned_url = self.storage_service.get_presigned_url(
                        cached_object_key
                    )
                
                # Generate data URI if requested
                if self.use_data_uri:
                    image_bytes = self.storage_service.get_file(cached_object_key)
                    if image_bytes:
                        result.data_uri = self.encoding_service.create_data_uri(
                            image_bytes, 'image/png'
                        )
                
                return result
        
        async with self.semaphore:
            try:
                # Download image
                is_accessible = await self.download_service.check_accessibility(url)
                if not is_accessible:
                    logger.warning(f"Image not accessible: {url}")
                    return ImageConversionResult(
                        success=False,
                        error=f"Image not accessible: {url}"
                    )
                
                image_bytes = await self.download_service.download_image(url)
                if not image_bytes:
                    return ImageConversionResult(
                        success=False,
                        error="Failed to download image"
                    )
                
                # Detect MIME type (use provided or auto-detect)
                if mime_type is None:
                    mime_type = self.download_service.detect_mime_type(url, image_bytes)
                
                # Initialize result
                result = ImageConversionResult(success=True)
                
                # Store in MinIO if enabled
                if self.use_minio:
                    try:
                        # Use provided object key or auto-generate from URL hash
                        if object_key:
                            minio_object_key = object_key
                        else:
                            # Auto-generate key using URL hash
                            import hashlib
                            url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
                            extension = mime_type.split('/')[-1] if '/' in mime_type else 'png'
                            minio_object_key = f"images/{url_hash}.{extension}"
                        
                        # Save to MinIO
                        self.storage_service.save_file(
                            object_key=minio_object_key,
                            file_data=image_bytes,
                            content_type=mime_type,
                            metadata=metadata or {}
                        )
                        
                        result.minio_object_key = minio_object_key
                        
                        # Cache the MinIO object key
                        if self.cache_enabled:
                            cache_key = self._get_cache_key(minio_object_key)
                            safe_cache_set(cache_key, minio_object_key, timeout=1800)  # 30 min
                        
                        # Generate presigned URL
                        result.presigned_url = self.storage_service.get_presigned_url(
                            minio_object_key
                        )
                        
                        logger.info(f"Stored image in MinIO: {minio_object_key}")
                        
                    except Exception as e:
                        logger.error(f"Failed to store image in MinIO: {e}")
                        # Continue to generate data URI as fallback
                
                # Create data URI if requested or as fallback
                if self.use_data_uri or not result.presigned_url:
                    result.data_uri = self.encoding_service.create_data_uri(
                        image_bytes, mime_type
                    )
                    logger.info(f"Created data URI: {len(result.data_uri)} chars")
                
                return result
                
            except Exception as e:
                logger.error(f"Image conversion failed: {e}")
                return ImageConversionResult(
                    success=False,
                    error=str(e)
                )
    
    async def convert_batch_images(
        self,
        image_specs: List[dict],
        progress_callback: Optional[Callable[[int, int, ImageConversionResult], Awaitable[None]]] = None
    ) -> List[ImageConversionResult]:
        """
        Convert multiple images in batch with optional progress callback
        
        Args:
            image_specs: List of image specifications, each containing:
                - url: Image URL (required)
                - object_key: MinIO object key (optional)
                - metadata: Metadata dict (optional)
                - mime_type: MIME type override (optional)
            progress_callback: Optional async callback function called after each image
                               Signature: async def callback(current: int, total: int, result: ImageConversionResult)
        
        Returns:
            List of ImageConversionResult objects
        
        Example:
            # Visual diff use case
            image_specs = [
                {
                    'url': 'http://example.com/baseline.png',
                    'object_key': 'visual-diff/TEST-001/baseline.png',
                    'metadata': {'test_id': 'TEST-001', 'type': 'baseline'}
                },
                {
                    'url': 'http://example.com/current.png',
                    'object_key': 'visual-diff/TEST-001/current.png',
                    'metadata': {'test_id': 'TEST-001', 'type': 'current'}
                }
            ]
            
            # Simple use case (auto-generated keys)
            image_specs = [
                {'url': 'http://example.com/image1.png'},
                {'url': 'http://example.com/image2.png'}
            ]
            
            async def on_progress(current, total, result):
                print(f"Processed {current}/{total}: {result.success}")
            
            results = await service.convert_batch_images(image_specs, on_progress)
        """
        total = len(image_specs)
        results = []
        
        logger.info(f"Starting batch conversion of {total} images")
        
        # Create tasks for all images
        tasks = []
        for spec in image_specs:
            task = self.convert_and_store_image(
                url=spec['url'],
                object_key=spec.get('object_key'),
                metadata=spec.get('metadata'),
                mime_type=spec.get('mime_type')
            )
            tasks.append(task)
        
        # Process with progress tracking
        for i, task in enumerate(asyncio.as_completed(tasks), 1):
            result = await task
            results.append(result)
            
            # Call progress callback if provided
            if progress_callback:
                try:
                    await progress_callback(i, total, result)
                except Exception as e:
                    logger.error(f"Progress callback error: {e}")
        
        successful = sum(1 for r in results if r.success)
        logger.info(
            f"Batch conversion complete: {successful}/{total} successful"
        )
        
        return results
    
    def _get_cache_key(self, object_key: str) -> str:
        """
        Generate Redis cache key for MinIO object key
        
        Args:
            object_key: MinIO object key
        
        Returns:
            Redis cache key
        """
        return generate_cache_key('minio:object_key', object_key)
```

### 4. Configuration

**File**: `qm_app/services/image_convert_service/config/image_convert_config.yaml`

```yaml
image_convert:
  # Concurrency settings
  concurrency_limit: 10
  
  # Cache settings
  cache_enabled: true  # Enable Redis caching for MinIO object keys
  cache_ttl_seconds: 1800  # 30 minutes
  
  # MinIO storage settings
  use_minio: true  # Enable MinIO storage for images
  
  # Data URI settings
  use_data_uri: true  # Always generate base64 data URIs
                      # Set to false if MinIO is publicly accessible and you only need presigned URLs
                      # Set to true if you need data URIs for AI APIs (when MinIO is local/private)
  
  minio:
    endpoint: "minio:9000"  # MinIO server endpoint
    bucket_name: "visual-diff-images"
    ttl_days: 7  # Auto-delete images after 7 days
    secure: false  # Use HTTPS (set to true in production)
    presigned_url_expiry_hours: 24  # Presigned URL validity
```

**Configuration Guidelines:**

| Scenario | use_minio | use_data_uri | Result |
|----------|-----------|--------------|--------|
| **Local MinIO + AI Analysis** | `true` | `true` | Both presigned URL (for local use) and data URI (for AI APIs) |
| **Public MinIO + AI Analysis** | `true` | `false` | Only presigned URL (AI can access it directly) |
| **No MinIO** | `false` | `true` | Only data URI (traditional approach) |
| **Maximum Compatibility** | `true` | `true` | Both formats available (recommended for development) |

### 5. Django Settings Configuration

**File**: `quality_management/settings.py` (add these settings)

```python
# MinIO S3 Storage Configuration
MINIO_ENDPOINT = os.environ.get('MINIO_ENDPOINT', 'minio:9000')
MINIO_ACCESS_KEY = os.environ.get('MINIO_ACCESS_KEY', 'minioadmin')
MINIO_SECRET_KEY = os.environ.get('MINIO_SECRET_KEY', 'minioadmin')
MINIO_BUCKET_NAME = os.environ.get('MINIO_BUCKET_NAME', 'qanalyst-storage')
MINIO_TTL_DAYS = int(os.environ.get('MINIO_TTL_DAYS', '7'))
MINIO_SECURE = os.environ.get('MINIO_SECURE', 'false').lower() == 'true'

# Optional: MinIO-specific bucket names for different services
MINIO_VISUAL_DIFF_BUCKET = os.environ.get('MINIO_VISUAL_DIFF_BUCKET', 'visual-diff-images')
MINIO_TEST_REPORTS_BUCKET = os.environ.get('MINIO_TEST_REPORTS_BUCKET', 'test-reports')
MINIO_CONFLUENCE_BUCKET = os.environ.get('MINIO_CONFLUENCE_BUCKET', 'confluence-screenshots')
```

### 6. Environment Variables

**File**: `.env` (add these variables)

```bash
# MinIO Configuration
MINIO_ENDPOINT=minio:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET_NAME=qanalyst-storage
MINIO_TTL_DAYS=7
MINIO_SECURE=false

# Optional: Service-specific buckets
MINIO_VISUAL_DIFF_BUCKET=visual-diff-images
MINIO_TEST_REPORTS_BUCKET=test-reports
MINIO_CONFLUENCE_BUCKET=confluence-screenshots
```

**Note**: Environment variables are loaded into Django settings, which are then used by `MinIOStorageService`. This follows Django best practices and provides a centralized configuration point.

### 7. Docker Compose Integration

**File**: `docker-compose.yaml` (add MinIO service)

```yaml
services:
  minio:
    image: minio/minio:latest
    container_name: qanalyst-minio
    ports:
      - "9000:9000"  # API
      - "9001:9001"  # Console UI
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    command: server /data --console-address ":9001"
    volumes:
      - minio_data:/data
    networks:
      - app_network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"]
      interval: 30s
      timeout: 10s
      retries: 3

volumes:
  minio_data:
    driver: local
```

## Usage Examples

### Example 1: Visual Diff Image Storage

```python
from django.conf import settings
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService

# Option 1: Use default settings from Django settings.py
# This will automatically use settings.MINIO_VISUAL_DIFF_BUCKET if configured
storage = MinIOStorageService(
    bucket_name=getattr(settings, 'MINIO_VISUAL_DIFF_BUCKET', 'visual-diff-images'),
    ttl_days=7
)

# Option 2: Let it use default settings entirely (recommended)
# This uses all values from settings.py
storage = MinIOStorageService()

# Build object key using helper method
object_key = MinIOStorageService.build_object_key(
    'visual-diff',
    'TEST-001',
    'Dossier_Automation_GM.T077',
    'dashboard_view_baseline',
    extension='png'
)
# Result: 'visual-diff/TEST-001/Dossier_Automation_GM.T077/dashboard_view_baseline.png'

# Save image
storage.save_file(
    object_key=object_key,
    file_data=image_bytes,
    content_type='image/png',
    metadata={'test_id': 'TEST-001', 'type': 'baseline'}
)

# Get presigned URL for viewing [expiry_hours should be 1hr - 7 days]
url = storage.get_presigned_url(object_key, expiry_hours=24)
print(f"Access URL: {url}")
```

### Example 2: Store Test Reports (JSON/PDF)

```python
import json

# Initialize service for test reports
storage = MinIOStorageService(
    bucket_name='test-reports',
    ttl_days=30  # Keep reports for 30 days
)

# Store JSON report
report_data = {'test_id': 'TEST-001', 'status': 'passed', 'duration': 120}
object_key = MinIOStorageService.build_object_key(
    'reports',
    '2025-12-04',
    'TEST-001',
    extension='json'
)

storage.save_file(
    object_key=object_key,
    file_data=json.dumps(report_data).encode('utf-8'),
    content_type='application/json'
)

# Store PDF report
with open('report.pdf', 'rb') as f:
    pdf_data = f.read()

pdf_key = MinIOStorageService.build_object_key(
    'reports',
    '2025-12-04',
    'TEST-001',
    extension='pdf'
)

storage.save_file(
    object_key=pdf_key,
    file_data=pdf_data,
    content_type='application/pdf'
)
```

### Example 3: Store Confluence Page Screenshots

```python
# Initialize service for Confluence screenshots
storage = MinIOStorageService(
    bucket_name='confluence-screenshots',
    ttl_days=14
)

# Build object key
object_key = MinIOStorageService.build_object_key(
    'confluence',
    'page-123456',
    'screenshot',
    extension='png'
)

# Save screenshot
storage.save_file(
    object_key=object_key,
    file_data=screenshot_bytes,
    content_type='image/png',
    metadata={'page_id': '123456', 'captured_at': '2025-12-04T11:00:00Z'}
)
```

### Example 4: List and Clean Up Files

```python
storage = MinIOStorageService()

# List all files for a specific test
files = storage.list_files(prefix='visual-diff/TEST-001/')
for file in files:
    print(f"{file['object_name']} - {file['size']} bytes - {file['last_modified']}")

# Delete all files for a test
deleted_count = storage.delete_by_prefix('visual-diff/TEST-001/')
print(f"Deleted {deleted_count} files")

# Check if specific file exists
exists = storage.file_exists('visual-diff/TEST-001/baseline.png')
print(f"File exists: {exists}")
```

### Example 5: Different Use Cases with Generalized API

**File**: `qm_app/services/image_convert_service/tests/test_use_cases.py`

```python
import pytest
from qm_app.services.image_convert_service.image_convert_service import ImageConvertService

@pytest.mark.asyncio
async def test_visual_diff_use_case():
    """Visual diff testing use case"""
    service = ImageConvertService(use_minio=True, use_data_uri=True)
    
    result = await service.convert_and_store_image(
        url='http://example.com/baseline.png',
        object_key='visual-diff/TEST-001/login/dashboard_baseline.png',
        metadata={
            'test_id': 'TEST-001',
            'scenario': 'login',
            'screenshot_name': 'dashboard',
            'type': 'baseline'
        }
    )
    
    assert result.success is True
    print(f"Stored at: {result.minio_object_key}")


@pytest.mark.asyncio
async def test_confluence_screenshot_use_case():
    """Confluence page screenshot use case"""
    service = ImageConvertService(use_minio=True, use_data_uri=False)
    
    result = await service.convert_and_store_image(
        url='http://confluence.internal.com/page-screenshot.png',
        object_key='confluence/page-123456/screenshot.png',
        metadata={
            'page_id': '123456',
            'page_title': 'API Documentation',
            'captured_at': '2024-12-04T16:00:00Z',
            'captured_by': 'automation'
        }
    )
    
    assert result.success is True
    assert result.presigned_url is not None


@pytest.mark.asyncio
async def test_report_generation_use_case():
    """Test report screenshot use case"""
    service = ImageConvertService(use_minio=True)
    
    result = await service.convert_and_store_image(
        url='http://reporting.internal.com/chart.png',
        object_key='reports/2024-12-04/performance-chart.png',
        metadata={
            'report_type': 'performance',
            'date': '2024-12-04',
            'generated_by': 'report_service'
        }
    )
    
    assert result.success is True


@pytest.mark.asyncio
async def test_simple_conversion_auto_key():
    """Simple conversion with auto-generated key"""
    service = ImageConvertService(use_minio=True)
    
    # No object_key provided - will auto-generate from URL hash
    result = await service.convert_and_store_image(
        url='http://example.com/random-image.png'
    )
    
    assert result.success is True
    assert result.minio_object_key is not None
    # Auto-generated key format: images/{hash}.{extension}
    assert result.minio_object_key.startswith('images/')
    print(f"Auto-generated key: {result.minio_object_key}")


@pytest.mark.asyncio
async def test_aba_test_result_use_case():
    """ABA test result screenshot use case"""
    service = ImageConvertService(use_minio=True)
    
    result = await service.convert_and_store_image(
        url='http://aba-test.internal.com/result.png',
        object_key='aba-tests/TEST-ABA-001/result-screenshot.png',
        metadata={
            'test_id': 'TEST-ABA-001',
            'test_type': 'aba',
            'status': 'completed',
            'timestamp': '2024-12-04T16:00:00Z'
        },
        mime_type='image/png'  # Explicit MIME type
    )
    
    assert result.success is True
```

### Example 6: Single Image Conversion

**File**: `qm_app/services/image_convert_service/tests/test_convert_and_store.py`

```python
import pytest
import asyncio
from qm_app.services.image_convert_service.image_convert_service import ImageConvertService

@pytest.mark.asyncio
async def test_convert_single_image():
    """Test converting a single image with MinIO storage"""
    # Initialize service (uses config from image_convert_config.yaml)
    convert_service = ImageConvertService(
        use_minio=True,
        use_data_uri=True  # Generate both presigned URL and data URI
    )
    
    # Convert and store image (visual diff use case)
    result = await convert_service.convert_and_store_image(
        url="http://internal-server.com/images/baseline.png",
        object_key="visual-diff/TEST-001/Dossier_Automation_GM.T077/dashboard_view_baseline.png",
        metadata={
            'test_id': 'TEST-001',
            'scenario': 'Dossier_Automation/GM.T077',
            'screenshot_name': 'dashboard_view',
            'type': 'baseline'
        }
    )
    
    # Check result
    assert result.success is True
    assert result.minio_object_key is not None
    assert result.presigned_url is not None
    assert result.data_uri is not None  # Available because use_data_uri=True
    
    # Use presigned URL for local display
    print(f"View image: {result.presigned_url}")
    
    # Use data URI for AI analysis (when MinIO is not publicly accessible)
    print(f"Data URI length: {len(result.data_uri)} chars")
    
    # Get best available URL (presigned URL preferred)
    image_url = result.get_image_url()
    print(f"Best URL: {image_url}")


@pytest.mark.asyncio
async def test_convert_for_ai_analysis():
    """Test converting image for AI analysis with local MinIO"""
    from qm_app.services.llm.vision_api_service import VisionAPIService
    
    # Initialize services
    convert_service = ImageConvertService(
        use_minio=True,
        use_data_uri=True  # Required for AI when MinIO is local
    )
    vision_service = VisionAPIService()
    
    # Convert image (visual diff use case)
    result = await convert_service.convert_and_store_image(
        url="http://internal-server.com/screenshot.png",
        object_key="visual-diff/TEST-002/visual_diff/homepage_current.png",
        metadata={'test_id': 'TEST-002', 'scenario': 'visual_diff', 'type': 'current'}
    )
    
    if result.success:
        # Use data URI for AI analysis (MinIO is local, OpenRouter can't access it)
        analysis = await vision_service.analyze_images(
            prompt="Describe any visual defects in this screenshot",
            images=[result.data_uri],  # Use data URI for local MinIO
            temperature=0.7
        )
        
        print(f"AI Analysis: {analysis['content']}")
```

### Example 7: Batch Image Conversion

**File**: `qm_app/services/image_convert_service/tests/test_batch_conversion.py`

```python
import pytest
import asyncio
from qm_app.services.image_convert_service.image_convert_service import ImageConvertService
from qm_app.services.image_convert_service.models import ImageConversionResult

@pytest.mark.asyncio
async def test_batch_conversion_basic():
    """Test basic batch image conversion"""
    convert_service = ImageConvertService(
        use_minio=True,
        use_data_uri=True
    )
    
    # Prepare batch of images (visual diff use case)
    image_specs = [
        {
            'url': 'http://example.com/baseline1.png',
            'object_key': 'visual-diff/TEST-001/login/dashboard_baseline.png',
            'metadata': {'test_id': 'TEST-001', 'scenario': 'login', 'type': 'baseline'}
        },
        {
            'url': 'http://example.com/current1.png',
            'object_key': 'visual-diff/TEST-001/login/dashboard_current.png',
            'metadata': {'test_id': 'TEST-001', 'scenario': 'login', 'type': 'current'}
        },
        {
            'url': 'http://example.com/baseline2.png',
            'object_key': 'visual-diff/TEST-002/checkout/cart_baseline.png',
            'metadata': {'test_id': 'TEST-002', 'scenario': 'checkout', 'type': 'baseline'}
        },
    ]
    
    # Convert batch
    results = await convert_service.convert_batch_images(image_specs)
    
    # Verify results
    assert len(results) == 3
    successful = [r for r in results if r.success]
    assert len(successful) == 3
    
    # Check each result has required data
    for result in results:
        assert result.minio_object_key is not None
        assert result.presigned_url is not None
        assert result.data_uri is not None


@pytest.mark.asyncio
async def test_batch_conversion_with_progress():
    """Test batch conversion with progress callback"""
    convert_service = ImageConvertService(
        use_minio=True,
        use_data_uri=True
    )
    
    # Track progress
    progress_updates = []
    
    async def on_progress(current: int, total: int, result: ImageConversionResult):
        """Progress callback function"""
        progress_updates.append({
            'current': current,
            'total': total,
            'success': result.success,
            'object_key': result.minio_object_key
        })
        print(f"Progress: {current}/{total} - Success: {result.success}")
        
        # You could also:
        # - Update a progress bar
        # - Send websocket updates to frontend
        # - Update database records
        # - Log to external monitoring system
    
    # Prepare batch (generic use case - auto-generated keys)
    image_specs = [
        {
            'url': f'http://example.com/image{i}.png',
            'metadata': {'batch_id': 'TEST-BATCH', 'index': i}
        }
        for i in range(1, 11)  # 10 images
    ]
    
    # Convert with progress tracking
    results = await convert_service.convert_batch_images(
        image_specs,
        progress_callback=on_progress
    )
    
    # Verify progress was tracked
    assert len(progress_updates) == 10
    assert progress_updates[-1]['current'] == 10
    assert progress_updates[-1]['total'] == 10


@pytest.mark.asyncio
async def test_batch_conversion_for_visual_diff():
    """Test batch conversion for visual diff analysis"""
    from qm_app.services.llm.vision_api_service import VisionAPIService
    
    convert_service = ImageConvertService(
        use_minio=True,
        use_data_uri=True
    )
    vision_service = VisionAPIService()
    
    # Convert baseline, current, and mismatch images (visual diff use case)
    image_specs = [
        {
            'url': 'http://example.com/baseline.png',
            'object_key': 'visual-diff/TEST-001/login/dashboard_baseline.png',
            'metadata': {'test_id': 'TEST-001', 'scenario': 'login', 'type': 'baseline'}
        },
        {
            'url': 'http://example.com/current.png',
            'object_key': 'visual-diff/TEST-001/login/dashboard_current.png',
            'metadata': {'test_id': 'TEST-001', 'scenario': 'login', 'type': 'current'}
        },
        {
            'url': 'http://example.com/mismatch.png',
            'object_key': 'visual-diff/TEST-001/login/dashboard_mismatch.png',
            'metadata': {'test_id': 'TEST-001', 'scenario': 'login', 'type': 'mismatch'}
        },
    ]
    
    # Convert all images
    results = await convert_service.convert_batch_images(image_specs)
    
    # Extract data URIs for AI analysis
    image_uris = [r.data_uri for r in results if r.success]
    
    # Analyze with AI
    if len(image_uris) == 3:
        analysis = await vision_service.analyze_images(
            prompt="Compare these three images (baseline, current, mismatch) and describe the differences",
            images=image_uris,
            temperature=0.7
        )
        
        print(f"Visual Diff Analysis: {analysis['content']}")


@pytest.mark.asyncio
async def test_batch_conversion_with_custom_callback():
    """Test batch conversion with custom callback for database updates"""
    convert_service = ImageConvertService(
        use_minio=True,
        use_data_uri=False  # Only presigned URLs for efficiency
    )
    
    # Simulated database
    db_records = {}
    
    async def update_database(current: int, total: int, result: ImageConversionResult):
        """Custom callback to update database with conversion results"""
        if result.success:
            db_records[result.minio_object_key] = {
                'presigned_url': result.presigned_url,
                'processed_at': asyncio.get_event_loop().time(),
                'status': 'completed'
            }
            print(f"Database updated: {result.minio_object_key}")
        else:
            print(f"Conversion failed: {result.error}")
    
    # Prepare batch (with explicit object keys)
    image_specs = [
        {
            'url': f'http://example.com/test{i}.png',
            'object_key': f'batch-test/screen_{i}.png',
            'metadata': {'batch_id': 'TEST-BATCH', 'screen_index': i}
        }
        for i in range(5)
    ]
    
    # Convert with database updates
    results = await convert_service.convert_batch_images(
        image_specs,
        progress_callback=update_database
    )
    
    # Verify database was updated
    assert len(db_records) == 5
    print(f"Database records: {db_records}")
```

## Using MinIO Images with OpenRouter AI

### Network Accessibility Considerations

When using MinIO-stored images with OpenRouter's Vision API, **network accessibility is critical**:

#### ❌ **Local MinIO (Not Accessible to OpenRouter)**

If your MinIO is running locally or on a private network:

```bash
# These endpoints are NOT accessible from OpenRouter's servers
MINIO_ENDPOINT=minio:9000          # Docker internal hostname
MINIO_ENDPOINT=localhost:9000      # Your local machine
MINIO_ENDPOINT=192.168.1.100:9000  # Private network IP
```

**Solution**: Use `use_data_uri=true` to generate base64 data URIs

```python
# Configuration for local MinIO
convert_service = ImageConvertService(
    use_minio=True,
    use_data_uri=True  # Required! OpenRouter can't access local MinIO
)

result = await convert_service.convert_and_store_image(...)

# Send data URI to OpenRouter (works with local MinIO)
analysis = await vision_service.analyze_images(
    prompt="Analyze this image",
    images=[result.data_uri],  # Use data URI, not presigned URL
    temperature=0.7
)
```

#### ✅ **Public MinIO (Accessible to OpenRouter)**

If your MinIO is publicly accessible:

```bash
# These endpoints ARE accessible from OpenRouter's servers
MINIO_ENDPOINT=minio.yourdomain.com:443
MINIO_SECURE=true
```

**Solution**: Use `use_data_uri=false` to only generate presigned URLs (more efficient)

```python
# Configuration for public MinIO
convert_service = ImageConvertService(
    use_minio=True,
    use_data_uri=False  # Presigned URLs are sufficient
)

result = await convert_service.convert_and_store_image(...)

# Send presigned URL to OpenRouter (much more efficient!)
analysis = await vision_service.analyze_images(
    prompt="Analyze this image",
    images=[result.presigned_url],  # OpenRouter fetches directly from MinIO
    temperature=0.7
)
```

### Configuration Recommendations

**File**: `config/image_convert.yaml`

```yaml
# Development (Local MinIO)
image_convert:
  use_minio: true
  use_data_uri: true  # Generate both for maximum compatibility
  minio:
    endpoint: "minio:9000"
    secure: false

# Production (Public MinIO)
image_convert:
  use_minio: true
  use_data_uri: false  # Only presigned URLs (more efficient)
  minio:
    endpoint: "minio.yourdomain.com:443"
    secure: true
```

### Comparison: Presigned URL vs Data URI

| Aspect | Presigned URL | Data URI |
|--------|---------------|----------|
| **Payload Size** | ~100-200 bytes | ~100KB-1MB+ |
| **API Call Speed** | Fast (small upload) | Slow (large upload) |
| **Network Usage** | Minimal | High |
| **Works with Local MinIO** | ❌ No | ✅ Yes |
| **Works with Public MinIO** | ✅ Yes | ✅ Yes |
| **Best For** | Production with public MinIO | Development with local MinIO |

### Example: Flexible AI Analysis

**File**: `qm_app/services/image_convert_service/tests/test_ai_integration.py`

```python
import pytest
from qm_app.services.image_convert_service.image_convert_service import ImageConvertService
from qm_app.services.llm.vision_api_service import VisionAPIService

@pytest.mark.asyncio
async def test_ai_analysis_with_auto_format_selection():
    """Test AI analysis with automatic format selection based on configuration"""
    convert_service = ImageConvertService()  # Uses config from YAML
    vision_service = VisionAPIService()
    
    # Convert image (format determined by config)
    result = await convert_service.convert_and_store_image(
        url="http://example.com/screenshot.png",
        test_id="TEST-AI",
        scenario="visual_analysis",
        screenshot_name="homepage",
        image_type="current"
    )
    
    if result.success:
        # Use get_image_url() to automatically select best format
        # Priority: presigned_url > data_uri
        image_url = result.get_image_url()
        
        # Send to OpenRouter
        analysis = await vision_service.analyze_images(
            prompt="Identify any visual defects or anomalies",
            images=[image_url],
            temperature=0.7
        )
        
        print(f"Analysis: {analysis['content']}")


@pytest.mark.asyncio
async def test_batch_ai_analysis_local_minio():
    """Test batch AI analysis with local MinIO (requires data URIs)"""
    convert_service = ImageConvertService(
        use_minio=True,
        use_data_uri=True  # Required for local MinIO
    )
    vision_service = VisionAPIService()
    
    # Convert multiple images
    image_specs = [
        {
            'url': f'http://example.com/screen{i}.png',
            'test_id': 'TEST-BATCH-AI',
            'scenario': 'visual_diff',
            'screenshot_name': f'screen_{i}',
            'image_type': 'current'
        }
        for i in range(3)
    ]
    
    results = await convert_service.convert_batch_images(image_specs)
    
    # Extract data URIs for AI analysis
    data_uris = [r.data_uri for r in results if r.success and r.data_uri]
    
    if data_uris:
        # Analyze all images together
        analysis = await vision_service.analyze_images(
            prompt="Compare these screenshots and identify common patterns or issues",
            images=data_uris,
            temperature=0.7
        )
        
        print(f"Batch Analysis: {analysis['content']}")
```

### Making MinIO Publicly Accessible (Production)

If you want to use presigned URLs with OpenRouter in production:

#### Option 1: Direct Public Access

```yaml
# docker-compose.yaml
services:
  minio:
    image: minio/minio:latest
    ports:
      - "443:9000"  # Expose on HTTPS port
    environment:
      MINIO_ROOT_USER: ${MINIO_ACCESS_KEY}
      MINIO_ROOT_PASSWORD: ${MINIO_SECRET_KEY}
```

Configure DNS and SSL certificate for `minio.yourdomain.com`

#### Option 2: Reverse Proxy (Recommended)

```nginx
# nginx.conf
server {
    listen 443 ssl;
    server_name minio.yourdomain.com;
    
    ssl_certificate /etc/ssl/certs/minio.crt;
    ssl_certificate_key /etc/ssl/private/minio.key;
    
    location / {
        proxy_pass http://minio:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Important for presigned URLs
        proxy_buffering off;
    }
}
```

#### Option 3: Ngrok (Development/Testing)

```bash
# Temporarily expose MinIO for testing
ngrok http 9000

# Update config with ngrok URL
MINIO_ENDPOINT=abc123.ngrok.io
MINIO_SECURE=true
```

## Benefits

### Performance
- **Reduced Memory Usage**: Images stored in MinIO instead of Redis
- **Faster Access**: Presigned URLs for direct image access
- **Scalability**: Handle thousands of images without memory constraints

### Cost Efficiency
- **Lower Redis Memory**: Only store object keys (few bytes) instead of images (MB)
- **Automatic Cleanup**: Lifecycle policies delete old images automatically
- **No Cloud Costs**: Self-hosted MinIO (vs AWS S3)

### Reliability
- **Persistent Storage**: Images survive Redis cache evictions
- **Redundancy**: MinIO supports replication and erasure coding
- **Versioning**: Optional versioning for image history

## Migration Path

### Phase 1: Parallel Operation (Recommended)
1. Enable MinIO storage alongside existing data URI approach
2. Store images in both formats during transition
3. Monitor performance and reliability

### Phase 2: Gradual Migration
1. New analyses use MinIO exclusively
2. Existing analyses continue using data URIs
3. Background job migrates old data URIs to MinIO

### Phase 3: Full Migration
1. All image access goes through MinIO
2. Remove data URI generation code
3. Clean up Redis cache of old data URIs

## Monitoring and Maintenance

### Health Checks
- MinIO service availability
- Bucket accessibility
- Lifecycle policy status

### Metrics to Track
- Images stored per day
- Storage usage (GB)
- Presigned URL generation rate
- Cache hit rate for object keys

### Maintenance Tasks
- Monitor disk usage
- Review lifecycle policies
- Audit access patterns
- Clean up orphaned objects

## Security Considerations

### Access Control
- Use strong MinIO credentials
- Rotate access keys regularly
- Implement bucket policies for fine-grained access

### Network Security
- Use HTTPS in production (`secure=true`)
- Restrict MinIO access to internal network
- Use presigned URLs with short expiry times

### Data Privacy
- Images may contain sensitive test data
- Implement retention policies
- Consider encryption at rest (MinIO supports SSE)

## Troubleshooting

### Common Issues

**Issue**: Images not uploading to MinIO
- **Solution**: Check MinIO service is running, verify credentials

**Issue**: Presigned URLs returning 404
- **Solution**: Verify object exists, check URL expiry time

**Issue**: Disk space running out
- **Solution**: Verify lifecycle policy is active, reduce TTL days

**Issue**: Slow image access
- **Solution**: Check network latency, consider CDN for production

## Dependencies

```bash
# Python packages
pip install minio==7.2.20

# System requirements
# - MinIO server (Docker or standalone)
# - Network access to MinIO endpoint
```
- update requirements.txt

## Testing

### Unit Tests
- Test image upload/download
- Test presigned URL generation
- Test lifecycle policy application
- Test error handling

### Integration Tests
- Test with ImageConvertService
- Test with Visual Diff Analyzer
- Test concurrent uploads
- Test cache integration

## Future Enhancements

1. **CDN Integration**: Add CloudFront/CloudFlare for faster global access
2. **Image Optimization**: Compress images before storage
3. **Thumbnail Generation**: Create thumbnails for faster preview
4. **Multi-Region**: Replicate across multiple MinIO instances
5. **Analytics**: Track image access patterns and usage statistics
