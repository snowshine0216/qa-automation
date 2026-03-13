from typing import Optional, List, Callable, Awaitable, Dict
import asyncio
import hashlib
# import sys
# from pathlib import Path
import os
import django

# # Add project root to path
# sys.path.append(str(Path(__file__).resolve().parents[3]))
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set, generate_cache_key
from qm_app.services.configuration_service.configuration_service import get_config_service
from qm_app.utils.logger import app_logger as logger
from qm_app.services.image_convert_service.image_download_service import ImageDownloadService
from qm_app.services.image_convert_service.image_encoding_service import ImageEncodingService
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService
from qm_app.services.image_convert_service.models import ImageConversionResult

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
# Cache TTL: 30 minutes
CACHE_TTL_SECONDS = 30 * 60


class ImageConvertService:
    """High-level image conversion operations"""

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
            download_service: Image download service (optional, creates default if None)
            encoding_service: Image encoding service (optional, creates default if None)
            storage_service: MinIO storage service (optional, creates default if None)
            concurrency_limit: Max concurrent conversions (optional, loads from config if None)
            cache_enabled: Enable Redis caching (optional, loads from config if None)
            use_minio: Enable MinIO storage for images (optional, loads from config if None)
            use_data_uri: Always generate data URIs (optional, loads from config if None)
        """
        # Load configuration from YAML file
        config_service = get_config_service()
        config = config_service.get_config('image_convert')

        if not config:
            logger.warning("Failed to load image_convert configuration, using defaults")
            config = {}

        image_config = config.get('image_convert', {})

        # Set instance variables from config or provided parameters
        self.concurrency_limit = (
            concurrency_limit
            if concurrency_limit is not None
            else image_config.get('concurrency_limit', 10)
        )

        self.cache_enabled = (
            cache_enabled
            if cache_enabled is not None
            else image_config.get('cache_enabled', False)
        )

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

        # Data URI generation
        self.use_data_uri = (
            use_data_uri
            if use_data_uri is not None
            else image_config.get('use_data_uri', True)
        )

        # Initialize services
        self.download_service = download_service or ImageDownloadService()
        self.encoding_service = encoding_service or ImageEncodingService()
        self.semaphore = asyncio.Semaphore(self.concurrency_limit)

        logger.info(
            f"ImageConvertService initialized: "
            f"concurrency_limit={self.concurrency_limit}, "
            f"cache_enabled={self.cache_enabled}, "
            f"use_minio={self.use_minio}, "
            f"use_data_uri={self.use_data_uri}"
        )

    def _get_cache_key(self, object_key: str) -> str:
        """
        Generate Redis cache key for MinIO object key

        Args:
            object_key: MinIO object key

        Returns:
            Redis cache key
        """
        return generate_cache_key('minio:object_key', object_key)

    async def convert_image_url_v1(
        self,
        url: str,
        use_cache: Optional[bool] = None
    ) -> Optional[str]:
        """
        Convert single image URL to data URI with optional caching

        Args:
            url: Image URL
            use_cache: Override instance-level cache setting (defaults to self.cache_enabled)

        Returns:
            Data URI or None if failed
        """
        if not url:
            return None

        # Check cache first if enabled
        if self.cache_enabled:
            cache_key = generate_cache_key('image_convert', url)
            cached_data_uri = safe_cache_get(cache_key)
            if cached_data_uri:
                logger.info(f"Cache hit for image conversion: {url}")
                return cached_data_uri
            logger.debug(f"Cache miss for image conversion: {url}")

        async with self.semaphore:
            # Check accessibility
            is_accessible = await self.download_service.check_accessibility(url)
            if not is_accessible:
                logger.warning(f"Image not accessible: {url}")
                return None

            # Download with retry
            image_bytes = await self.download_service.download_image(url)
            if not image_bytes:
                return None

            # Detect MIME type
            mime_type = self.download_service.detect_mime_type(url, image_bytes)

            # Create data URI
            data_uri = self.encoding_service.create_data_uri(
                image_bytes,
                mime_type
            )

            # Store in cache if enabled and conversion successful
            if self.cache_enabled and data_uri:
                cache_key = generate_cache_key('image_convert', url)
                safe_cache_set(cache_key, data_uri, timeout=CACHE_TTL_SECONDS)
                logger.debug(f"Cached data URI: {url} (TTL: {CACHE_TTL_SECONDS}s)")

            logger.info(f"Converted image: {len(data_uri)} chars")
            return data_uri

    async def convert_batch_images_v1(
        self,
        urls: List[str]
    ) -> List[Optional[str]]:
        """
        Convert multiple image URLs in parallel

        Args:
            urls: List of image URLs

        Returns:
            List of data URIs (None for failed conversions)
        """
        tasks = [self.convert_image_url_v1(url) for url in urls]
        results = await asyncio.gather(*tasks)
        return results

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


# async def main():
#     convert_service = ImageConvertService()
#     results = await convert_service.convert_batch_images_v1([
#         "https://gips3.baidu.com/it/u=3886271102,3123389489&fm=3028&app=3028&f=JPEG&fmt=auto?w=1280&h=960"
#     ])
#     print(results)

# if __name__ == "__main__":
#     asyncio.run(main())
