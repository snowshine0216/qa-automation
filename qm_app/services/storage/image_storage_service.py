"""
Generic Image Storage Service for storing images in MinIO.

This service can be used by any component that needs to:
1. Download images from authenticated sources
2. Store them in MinIO
3. Generate presigned URLs and base64 data URIs for LLM processing
4. Download previously stored images from MinIO
5. Cache object keys in Redis for fast retrieval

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

    # Download stored images for LLM processing
    images_with_data = await storage.download_image_batch(stored_images)

    # Context manager for explicit cleanup
    async with ImageStorageService(config) as storage:
        images = await storage.store_images_batch(images, context_id)

Design Reference:
    - qm_app/services/storage/docs/IMAGE_STORAGE_ENHANCEMENT_TDD_PLAN.md
"""

from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple, TYPE_CHECKING

from qm_app.utils.logger import app_logger as logger

# Import configuration from models
from qm_app.services.storage.models import ImageStorageConfig

# Import pure functions from utils
from qm_app.services.storage.utils import (
    generate_base64_data_uri,
    build_object_key,
)

if TYPE_CHECKING:
    from qm_app.services.storage.models import ExtractedImage


# =============================================================================
# Service Implementation
# =============================================================================


class ImageStorageService:
    """
    Generic service for storing images in MinIO with both
    presigned URLs and base64 data URIs for LLM vision model processing.

    Features:
    - Store images to MinIO with presigned URLs and base64 data URIs
    - Download stored images from MinIO
    - Redis cache integration for object key lookups
    - Size limit enforcement on download
    - Context manager support for explicit cleanup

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
        """
        Initialize image storage service.

        Args:
            config: Storage configuration (use factory methods for service-specific configs)
        """
        self.config = config
        self._storage_service = None  # Lazy initialization
        self._download_service = None  # Lazy initialization
        self._owns_download_service = True  # Track ownership for cleanup
        self._default_context_id = 'image_v1'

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

    @property
    def storage_service(self):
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

    def set_credentials(self, credentials: Optional[Dict[str, str]]) -> None:
        """
        Set credentials for image download service.

        Args:
            credentials: Dict with 'username' and 'password' keys
        """
        if self._download_service is not None:
            self._download_service.credentials = credentials
            self._download_service.auth = self._download_service._build_auth()

    # =========================================================================
    # Deterministic Hash and Key Generation
    # =========================================================================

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
        key_input = f"{context_id}:{filename}"
        return hashlib.sha256(key_input.encode()).hexdigest()[:12]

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

    # =========================================================================
    # Source Download Operations (HTTP)
    # =========================================================================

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
        """
        try:
            import httpx

            async with httpx.AsyncClient(timeout=10.0) as client:
                # Use same auth as download service if available
                if self._download_service and self._download_service.auth:
                    response = await client.head(
                        url,
                        auth=self._download_service.auth,
                        follow_redirects=True
                    )
                else:
                    response = await client.head(url, follow_redirects=True)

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

    async def download_from_source(
        self,
        url: str,
        credentials: Optional[Dict[str, str]] = None,
    ) -> Tuple[Optional[bytes], Optional[str]]:
        """
        Download image from original source URL with pre-download size check.

        This is a pure HTTP download operation with no caching.
        Uses ImageDownloadService which handles:
        - HTTP Basic Auth (if credentials provided)
        - Automatic retry with exponential backoff
        - Circuit breaker for resilience

        SIZE CHECK (Pre-Download):
            If config.enforce_size_on_download is True:
            - Sends HEAD request to get Content-Length BEFORE downloading
            - If Content-Length > max_image_size_bytes -> returns (None, "size_exceeds_limit")
            - If Content-Length unavailable -> proceeds with download (size checked during download)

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
        """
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

        # Process results - map URL to (bytes, skip_reason)
        result_dict: Dict[str, Tuple[Optional[bytes], Optional[str]]] = {}
        for result in results:
            if isinstance(result, BaseException):
                # Exception occurred during download
                continue  # Skip - we don't have the URL to map
            elif isinstance(result, tuple) and len(result) == 2:
                url_key, data = result
                result_dict[url_key] = data

        return result_dict

    # =========================================================================
    # Storage Download Operations (S3/MinIO)
    # =========================================================================

    async def _try_storage_download_with_fallback(
        self,
        image: 'ExtractedImage',
        object_key: str,
        context_id: str,
        filename: str,
        source: str,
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
        # Import here to avoid circular imports
        from qm_app.services.storage.models import ExtractedImage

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

        async def download_with_semaphore(img: ExtractedImage) -> ExtractedImage:
            async with semaphore:
                return await self.download_from_storage(img)

        results = await asyncio.gather(
            *[download_with_semaphore(img) for img in images],
            return_exceptions=True
        )

        # Handle results - return original on exception
        processed: List[ExtractedImage] = []
        for r, img in zip(results, images):
            if isinstance(r, ExtractedImage):
                processed.append(r)
            else:
                logger.warning(f"Download failed for {img.object_key}: {r}")
                processed.append(img)

        success_count = sum(1 for r in processed if r.has_base64_data)
        logger.info(f"Downloaded {success_count}/{len(images)} images from MinIO")

        return processed

    # =========================================================================
    # Store Operations
    # =========================================================================

    async def store_images_batch(
        self,
        images: 'List[ExtractedImage]',
        context_id: str,
        credentials: Optional[Dict[str, str]] = None,
    ) -> 'List[ExtractedImage]':
        """
        Store multiple images to MinIO with concurrency control.

        CRITICAL: Uses semaphore to prevent flooding MinIO/Redis/Source.

        Each image goes through the full store_single_image flow:
        1. Check cache -> try storage download (with fallback)
        2. Check S3 -> try storage download (with fallback)
        3. Download from source -> save to S3 -> cache

        Args:
            images: List of ExtractedImage to store
            context_id: Context identifier (page_id, issue_key, etc.)
            credentials: Optional credentials for authenticated downloads

        Returns:
            List of ExtractedImage with storage fields populated

        Concurrency Control:
            - Semaphore limits concurrent operations to max_concurrent_downloads
            - Prevents overwhelming MinIO with simultaneous uploads
            - Prevents Redis cache operations from becoming bottleneck
            - Prevents source server from rate limiting

        Memory Management:
            - Peak memory = max_concurrent_downloads x max_image_size_bytes
            - With defaults (5 concurrent, 5MB max): ~25MB peak memory
            - Adjust max_concurrent_downloads based on available memory

        Example:
            results = await storage.store_images_batch(
                images=[img1, img2, img3],
                context_id="page-123"
            )
            stored = [r for r in results if r.has_base64_data]
            skipped = [r for r in results if r.is_skipped]
        """
        # Import here to avoid circular imports
        from qm_app.services.storage.models import ExtractedImage

        if not images:
            return []

        if not self.config.enabled:
            logger.debug("Storage disabled, returning images unchanged")
            return images

        # Set credentials if provided
        if credentials:
            self.set_credentials(credentials)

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

        async def store_with_semaphore(img: ExtractedImage) -> ExtractedImage:
            async with semaphore:
                return await self.store_single_image(img, context_id)

        results = await asyncio.gather(
            *[store_with_semaphore(img) for img in images],
            return_exceptions=True
        )

        # Handle results - return original on exception with skip_reason
        processed: List[ExtractedImage] = []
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
            3. If cache HIT -> try download from storage (via helper)
               - If base64_data_uri populated -> return
               - If base64_data_uri NOT populated -> FALLBACK to Step 5
            4. If cache MISS -> check S3 directly
               - If exists in S3 -> try download from storage (via helper)
                 - If base64_data_uri populated -> cache key, return
                 - If base64_data_uri NOT populated -> FALLBACK to Step 5
               - If NOT exists -> go to Step 5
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
            or image with skip_reason on failure.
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
                if not should_fallback and result is not None:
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
                if not should_fallback and result is not None:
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
            return image  # Return original on failure

    # =========================================================================
    # Helper Functions
    # =========================================================================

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

    # =========================================================================
    # Cache Operations
    # =========================================================================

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


# =============================================================================
# Factory Functions for Service-Specific Configurations
# =============================================================================


def get_confluence_image_storage(config_service=None) -> ImageStorageService:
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


def get_jira_image_storage(config_service=None) -> ImageStorageService:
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


def get_figma_image_storage(config_service=None) -> ImageStorageService:
    """
    Get image storage service configured for Figma.

    Args:
        config_service: Optional ConfigurationService (uses default if None)

    Returns:
        ImageStorageService for Figma images

    Example:
        storage = get_figma_image_storage()
        # Use storage.download_service for downloading
        image_bytes = await storage.download_service.download_image(url)
        # Use generate_base64_data_uri for conversion
        data_uri = generate_base64_data_uri(image_bytes, content_type)
    """
    config = ImageStorageConfig.for_figma(config_service)
    return ImageStorageService(config)
