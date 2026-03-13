"""
Figma Service - High-level API for fetching Figma designs.

REFACTORED with:
- Adaptive batch size control (AIMD algorithm)
- Proactive inter-batch throttling
- Cache-first image handling (Redis + MinIO)
- Lazy (on-demand) image fetching

Orchestrates file fetching, image export, and base64 conversion.
Uses ImageStorageService as the single abstraction layer for:
- Image downloading (via ImageStorageService.download_service)
- Base64 data URI generation (via generate_base64_data_uri)
"""

import asyncio
import time
from datetime import datetime
from typing import Optional, List, Dict, Any

from qm_app.utils.logger import app_logger as logger

from qm_app.services.figma_service.figma_base_service import FigmaBaseService
from qm_app.services.figma_service.url_parser import parse_figma_url
from qm_app.services.figma_service.adaptive_batch_controller import AdaptiveBatchController
from qm_app.services.figma_service.figma_image_cache import FigmaImageCache
from qm_app.services.figma_service.figma_metadata_cache import FigmaMetadataCache
from qm_app.services.figma_service.models.figma_config_models import (
    FigmaConfig,
    FigmaAdaptiveBatchingConfig,
    FigmaThrottlingConfig,
    FigmaImageCacheConfig,
    FigmaLazyFetchingConfig,
    FigmaMetadataCacheConfig,
)
from qm_app.services.figma_service.models.figma_response_models import (
    FigmaDesignResult,
    FigmaNode,
    FigmaImage,
)
from qm_app.services.figma_service.exceptions import FigmaRateLimitError


# Renderable node types (can be exported as images)
RENDERABLE_TYPES = {"FRAME", "COMPONENT", "COMPONENT_SET", "GROUP", "INSTANCE", "VECTOR"}


class FigmaService(FigmaBaseService):
    """
    High-level Figma API service with rate limit optimization.

    New Features:
    - Adaptive batching: Adjusts batch size based on API response (AIMD)
    - Proactive throttling: Delays between batches to prevent 429s
    - Cache-first: Uses MinIO cache before Figma API
    - Lazy fetching: Defers image export until explicitly requested

    Usage:
        service = FigmaService()

        # Lazy mode (default): Returns metadata only
        result = await service.fetch_design_complete(url)

        # Get specific image on demand
        image = await result.get_node_image("1-234")

        # Or get all images at once
        all_images = await result.get_all_images()
    """

    def __init__(self, *args, **kwargs):
        # Check if already initialized (singleton pattern from base class)
        if hasattr(self, "_rate_limit_initialized") and self._rate_limit_initialized:
            return

        super().__init__(*args, **kwargs)

        # Load new configuration
        self._adaptive_batch_config = self._load_adaptive_batch_config()
        self._throttle_config = self._load_throttle_config()
        self._cache_config = self._load_cache_config()
        self._lazy_config = self._load_lazy_config()
        self._metadata_cache_config = self._load_metadata_cache_config()

        # Initialize adaptive batch controller
        self._batch_controller = AdaptiveBatchController(
            batch_config=self._adaptive_batch_config,
            throttle_config=self._throttle_config,
        )

        # Lazy init for image cache
        self._image_cache: Optional[FigmaImageCache] = None

        # Initialize metadata cache
        self._metadata_cache = FigmaMetadataCache(self._metadata_cache_config)

        # Mark as initialized for singleton pattern
        self._rate_limit_initialized = True

    def _load_adaptive_batch_config(self) -> FigmaAdaptiveBatchingConfig:
        """Load adaptive batching configuration."""
        from qm_app.services.configuration_service import get_config_service
        return FigmaAdaptiveBatchingConfig.from_config(get_config_service())

    def _load_throttle_config(self) -> FigmaThrottlingConfig:
        """Load throttling configuration."""
        from qm_app.services.configuration_service import get_config_service
        return FigmaThrottlingConfig.from_config(get_config_service())

    def _load_cache_config(self) -> FigmaImageCacheConfig:
        """Load image cache configuration."""
        from qm_app.services.configuration_service import get_config_service
        return FigmaImageCacheConfig.from_config(get_config_service())

    def _load_lazy_config(self) -> FigmaLazyFetchingConfig:
        """Load lazy fetching configuration."""
        from qm_app.services.configuration_service import get_config_service
        return FigmaLazyFetchingConfig.from_config(get_config_service())

    def _load_metadata_cache_config(self) -> FigmaMetadataCacheConfig:
        """Load metadata cache configuration."""
        from qm_app.services.configuration_service import get_config_service
        return FigmaMetadataCacheConfig.from_config(get_config_service())

    @property
    def image_cache(self) -> FigmaImageCache:
        """Lazy initialize image cache."""
        if self._image_cache is None:
            from qm_app.services.storage.image_storage_service import get_figma_image_storage
            storage = get_figma_image_storage()
            self._image_cache = FigmaImageCache(self._cache_config, storage)
        return self._image_cache

    async def fetch_design_complete(
        self,
        url_or_key: str,
        node_ids: Optional[List[str]] = None,
        lazy_mode: Optional[bool] = None,
        skip_cache: bool = False,
    ) -> FigmaDesignResult:
        """
        Fetch complete Figma design with optimized rate limit handling.

        This is the main entry point for the fetch_figma_design_tool.
        Images are converted to base64 data URIs for LLM processing.

        Caching Behavior:
            - Metadata is cached in Redis to avoid API calls when quota exhausted
            - Image caching is separate (MinIO + Redis)
            - Use skip_cache=True to force fresh API fetch

        Image Fetching Behavior:
            - lazy_mode=True (default): Defers image fetching for large files.
              Small files (≤max_eager_images) are fetched eagerly for convenience.
              Use get_node_image() or get_all_images() to fetch images on demand.
            - lazy_mode=False: Fetches all images immediately with adaptive batching.

        Flow:
            1. Check metadata cache (Redis)
            2. If cache hit: Return cached metadata (skip API entirely)
            3. If cache miss: Parse URL and fetch file metadata from API
            4. Extract renderable node IDs
            5. Cache metadata for future requests
            6. If lazy_mode=True: Return metadata (small files auto-fetch images)
            7. If lazy_mode=False: Fetch all images with adaptive batching + caching

        Args:
            url_or_key: Figma URL or file key
            node_ids: Optional specific node IDs (overrides URL node-id param)
            lazy_mode: Control image fetching behavior (default: True from config)
            skip_cache: If True, bypass metadata cache and force API fetch

        Returns:
            FigmaDesignResult with lazy loading support via get_node_image()
        """
        start_time = time.monotonic()

        # Determine lazy mode (default: True)
        use_lazy = lazy_mode if lazy_mode is not None else self._lazy_config.enabled

        # Parse URL
        parsed = parse_figma_url(url_or_key)
        file_key = parsed.file_key
        effective_node_ids = node_ids or parsed.node_ids

        logger.info(
            f"Fetching Figma design: file_key={file_key}, nodes={effective_node_ids}, "
            f"lazy_mode={use_lazy}, skip_cache={skip_cache}"
        )

        # Step 1: Check metadata cache first (unless skip_cache=True)
        if not skip_cache:
            cached_result = await self._metadata_cache.get(file_key, effective_node_ids)
            if cached_result:
                logger.info(
                    f"Metadata cache HIT: Returning cached result for file_key={file_key} "
                    f"(no API call needed)"
                )
                # Set service reference for lazy image fetching
                cached_result.set_service(self)
                cached_result = cached_result.model_copy(
                    update={"fetch_duration_seconds": time.monotonic() - start_time}
                )
                return cached_result

        # Step 2: Cache miss - fetch from Figma API
        logger.info(f"Metadata cache MISS: Fetching from Figma API for file_key={file_key}")

        # Fetch file/nodes metadata
        if effective_node_ids:
            result = await self._get_file_nodes(file_key, effective_node_ids)
        else:
            result = await self._get_file(file_key)

        # Extract renderable node IDs (always needed for lazy fetching)
        renderable_ids = self._extract_renderable_node_ids(result.nodes)

        # Update result with lazy loading metadata
        result = result.model_copy(
            update={
                "renderable_node_ids": renderable_ids,
                "renderable_nodes": len(renderable_ids),
                "lazy_images_enabled": use_lazy,
            }
        )
        result.set_service(self)

        # Step 3: Cache metadata for future requests (before image fetching)
        # This ensures we can return cached metadata even if quota is exhausted
        await self._metadata_cache.set(file_key, effective_node_ids, result)

        # Export images based on mode
        if renderable_ids:
            if use_lazy:
                # Lazy mode: Small files get eager fetching for convenience
                if len(renderable_ids) <= self._lazy_config.max_eager_images:
                    logger.info(
                        f"Small file ({len(renderable_ids)} nodes), fetching all images eagerly"
                    )
                    images, size_info = await self._export_images_with_cache(
                        file_key, renderable_ids, result.version
                    )
                    result = result.model_copy(
                        update={
                            "images": images,
                            "total_image_size_bytes": size_info["total_size_bytes"],
                            "max_total_image_size_reached": size_info["limit_reached"],
                            "images_skipped_due_to_size_limit": size_info["images_skipped"],
                            "images_fetched_count": len(images),
                        }
                    )
                else:
                    # Large file: Defer image fetching
                    logger.info(
                        f"Large file ({len(renderable_ids)} nodes), deferring image fetching"
                    )
            else:
                # Eager mode: Fetch all images with adaptive batching
                images, size_info = await self._export_images_with_cache(
                    file_key, renderable_ids, result.version
                )
                result = result.model_copy(
                    update={
                        "images": images,
                        "total_image_size_bytes": size_info["total_size_bytes"],
                        "max_total_image_size_reached": size_info["limit_reached"],
                        "images_skipped_due_to_size_limit": size_info["images_skipped"],
                        "images_fetched_count": len(images),
                    }
                )

        result = result.model_copy(
            update={"fetch_duration_seconds": time.monotonic() - start_time}
        )

        # Log with size limit info
        if result.max_total_image_size_reached:
            logger.warning(
                f"Figma design fetched: {result.total_nodes} nodes, {len(result.images)} images "
                f"(SIZE LIMIT REACHED: {result.total_image_size_bytes / 1024 / 1024:.2f}MB, "
                f"{result.images_skipped_due_to_size_limit} images skipped)"
            )
        else:
            logger.info(
                f"Figma design fetched: {result.total_nodes} nodes, {len(result.images)} images, "
                f"{len(renderable_ids)} renderable"
            )

        return result

    async def fetch_single_node_image(
        self,
        file_key: str,
        node_id: str,
        version: str,
    ) -> Optional[FigmaImage]:
        """
        Fetch image for a single node (used by lazy loading).

        Implements cache-first strategy:
        1. Check cache for existing image
        2. If miss, export from Figma API
        3. Store in cache for future requests

        Args:
            file_key: Figma file key
            node_id: Node ID to export
            version: File version for cache key

        Returns:
            FigmaImage with base64_data_uri, or None on failure
        """
        # Check cache first
        cached, missing = await self.image_cache.check_cache(
            file_key=file_key,
            node_ids=[node_id],
            version=version,
            scale=self.config.image_scale,
            format=self.config.image_format,
        )

        if node_id in cached:
            # Cache hit - retrieve from MinIO
            placeholder_image = FigmaImage(
                node_id=node_id,
                node_name=node_id,
                figma_export_url="",
                format=self.config.image_format,
                scale=self.config.image_scale,
            )
            cached_images = await self.image_cache.get_cached_images(
                cached_object_keys=cached,
                original_images=[placeholder_image],
            )
            return cached_images[0] if cached_images else None

        # Cache miss - fetch from Figma API
        logger.info(f"Cache miss for {node_id}, fetching from Figma API")

        try:
            images = await self._export_images(file_key, [node_id])
            if not images:
                return None

            # Store in cache and convert to base64
            stored_images = await self.image_cache.store_images(
                images=images,
                file_key=file_key,
                version=version,
            )

            return stored_images[0] if stored_images else None

        except Exception as e:
            logger.error(f"Failed to fetch image for node {node_id}: {e}")
            return None

    async def _export_images_with_cache(
        self,
        file_key: str,
        node_ids: List[str],
        version: str,
    ) -> tuple[List[FigmaImage], Dict[str, Any]]:
        """
        Export images with cache-first strategy and adaptive batching.

        Flow:
        1. Check cache for all node_ids
        2. Retrieve cached images from MinIO
        3. Export missing images from Figma API (with adaptive batching)
        4. Store newly fetched images in cache
        5. Combine cached + fetched results

        Returns:
            Tuple of (images, size_info)
        """
        size_info = {
            "total_size_bytes": 0,
            "limit_reached": False,
            "images_skipped": 0,
            "cache_hits": 0,
            "cache_misses": 0,
        }

        if not node_ids:
            return [], size_info

        # Step 1: Check cache
        cached_keys, missing_ids = await self.image_cache.check_cache(
            file_key=file_key,
            node_ids=node_ids,
            version=version,
            scale=self.config.image_scale,
            format=self.config.image_format,
        )

        size_info["cache_hits"] = len(cached_keys)
        size_info["cache_misses"] = len(missing_ids)

        all_images: List[FigmaImage] = []

        # Step 2: Retrieve cached images
        if cached_keys:
            placeholder_images = [
                FigmaImage(
                    node_id=nid,
                    node_name=nid,
                    figma_export_url="",
                    format=self.config.image_format,
                    scale=self.config.image_scale,
                )
                for nid in cached_keys.keys()
            ]
            cached_images = await self.image_cache.get_cached_images(
                cached_object_keys=cached_keys,
                original_images=placeholder_images,
            )
            all_images.extend(cached_images)

            # Update size info
            for img in cached_images:
                if img.size_bytes:
                    size_info["total_size_bytes"] += img.size_bytes

        # Step 3: Export missing images with adaptive batching
        if missing_ids:
            fetched_images, fetch_size_info = await self._export_images_adaptive(
                file_key=file_key,
                node_ids=missing_ids,
            )

            # Step 4: Store in cache
            if fetched_images:
                cached_new = await self.image_cache.store_images(
                    images=fetched_images,
                    file_key=file_key,
                    version=version,
                )
                all_images.extend(cached_new)

            # Merge size info
            size_info["total_size_bytes"] += fetch_size_info.get("total_size_bytes", 0)
            size_info["limit_reached"] = fetch_size_info.get("limit_reached", False)
            size_info["images_skipped"] = fetch_size_info.get("images_skipped", 0)

        logger.info(
            f"Export complete: {len(all_images)} images "
            f"(cache: {size_info['cache_hits']}, API: {size_info['cache_misses']})"
        )

        return all_images, size_info

    async def _export_images_adaptive(
        self,
        file_key: str,
        node_ids: List[str],
    ) -> tuple[List[FigmaImage], Dict[str, Any]]:
        """
        Export images using adaptive batch size and inter-batch throttling.

        Algorithm:
        1. Get current batch_size from AdaptiveBatchController
        2. Process batch
        3. On success: record_success() - may increase batch_size
        4. On 429: record_failure() - halves batch_size, increases delay
        5. Wait recommended delay before next batch

        This implements TCP-style congestion control for API calls.
        """
        size_info = {
            "total_size_bytes": 0,
            "limit_reached": False,
            "images_skipped": 0,
        }

        if not node_ids:
            return [], size_info

        all_images: List[FigmaImage] = []
        remaining_ids = list(node_ids)
        max_size_bytes = self.config.max_total_image_size_mb * 1024 * 1024

        logger.info(
            f"Starting adaptive export: {len(node_ids)} nodes, "
            f"initial_batch={self._batch_controller.get_batch_size()}"
        )

        while remaining_ids and not size_info["limit_reached"]:
            # Get current adaptive batch size
            batch_size = self._batch_controller.get_batch_size()
            batch_ids = remaining_ids[:batch_size]
            remaining_ids = remaining_ids[batch_size:]

            batch_num = (len(node_ids) - len(remaining_ids) - len(batch_ids)) // batch_size + 1
            logger.debug(
                f"Processing batch {batch_num}: {len(batch_ids)} nodes "
                f"(batch_size={batch_size})"
            )

            try:
                # Export batch
                batch_images = await self._export_images(file_key, batch_ids)

                # Download and convert to base64 with size limit
                converted, batch_size_info = await self._convert_images_to_base64_with_limit(
                    batch_images,
                    max_size_bytes - size_info["total_size_bytes"],
                )

                all_images.extend(converted)
                size_info["total_size_bytes"] += batch_size_info["total_size_bytes"]

                if batch_size_info["limit_reached"]:
                    size_info["limit_reached"] = True
                    size_info["images_skipped"] = len(remaining_ids)
                    logger.warning(
                        f"Size limit reached at batch {batch_num}, "
                        f"{len(remaining_ids)} nodes skipped"
                    )
                    break

                # Record success and get delay
                delay = await self._batch_controller.record_success()

                if remaining_ids:
                    logger.debug(f"Waiting {delay:.2f}s before next batch")
                    await asyncio.sleep(delay)

            except FigmaRateLimitError as e:
                # Record failure and get increased delay
                delay = await self._batch_controller.record_failure(is_rate_limit=True)

                # Put failed batch back for retry with smaller batch size
                remaining_ids = batch_ids + remaining_ids

                logger.warning(
                    f"Rate limit at batch {batch_num}, "
                    f"new_batch_size={self._batch_controller.get_batch_size()}, "
                    f"waiting {delay:.2f}s"
                )
                await asyncio.sleep(delay)

            except Exception as e:
                # Non-rate-limit error - record failure but don't retry this batch
                await self._batch_controller.record_failure(is_rate_limit=False)
                logger.error(f"Batch {batch_num} failed: {e}")
                # Continue with remaining batches

        logger.info(
            f"Adaptive export complete: {len(all_images)}/{len(node_ids)} images, "
            f"final_batch_size={self._batch_controller.get_batch_size()}, "
            f"total_size={size_info['total_size_bytes'] / 1024 / 1024:.2f}MB"
        )

        return all_images, size_info

    async def _convert_images_to_base64_with_limit(
        self,
        images: List[FigmaImage],
        remaining_size_budget: float,
    ) -> tuple[List[FigmaImage], Dict[str, Any]]:
        """
        Convert images to base64 with size limit enforcement.

        Stops processing when remaining_size_budget is exceeded.
        """
        from qm_app.services.storage.image_storage_service import get_figma_image_storage
        from qm_app.services.storage.utils import generate_base64_data_uri

        size_info = {
            "total_size_bytes": 0,
            "limit_reached": False,
            "images_skipped": 0,
        }

        if not images:
            return [], size_info

        storage_service = get_figma_image_storage()
        processed: List[FigmaImage] = []

        for image in images:
            try:
                image_bytes = await storage_service.download_service.download_image(
                    image.figma_export_url
                )
                if not image_bytes:
                    processed.append(image)
                    continue

                image_size = len(image_bytes)

                # Check size limit
                if size_info["total_size_bytes"] + image_size > remaining_size_budget:
                    size_info["limit_reached"] = True
                    size_info["images_skipped"] = len(images) - len(processed)
                    break

                size_info["total_size_bytes"] += image_size

                content_type = storage_service.download_service.detect_mime_type(
                    image.figma_export_url, image_bytes
                )
                base64_data_uri = generate_base64_data_uri(image_bytes, content_type)

                processed.append(
                    image.model_copy(
                        update={
                            "base64_data_uri": base64_data_uri,
                            "content_type": content_type,
                            "size_bytes": image_size,
                        }
                    )
                )

            except Exception as e:
                logger.error(f"Failed to convert image {image.node_id}: {e}")
                processed.append(image)

        return processed, size_info

    async def _get_file(self, file_key: str) -> FigmaDesignResult:
        """Fetch full file with depth limit."""
        params = {"depth": self.config.max_depth}
        data = await self._get(f"/v1/files/{file_key}", params)
        return self._parse_file_response(file_key, data)

    async def _get_file_nodes(
        self, file_key: str, node_ids: List[str]
    ) -> FigmaDesignResult:
        """Fetch specific nodes."""
        ids_str = ",".join(node_ids)
        data = await self._get(f"/v1/files/{file_key}/nodes", {"ids": ids_str})
        return self._parse_nodes_response(file_key, data)

    async def _export_images(
        self,
        file_key: str,
        node_ids: List[str],
    ) -> List[FigmaImage]:
        """
        Export nodes as images via Figma API with batching.

        Figma's Images API renders images on-demand, which can timeout when
        requesting many nodes at once. This method batches requests to avoid
        the "Render timeout" error.

        Args:
            file_key: Figma file key
            node_ids: List of node IDs to export

        Returns:
            List of FigmaImage objects with export URLs
        """
        if not node_ids:
            return []

        batch_size = self.config.image_export_batch_size
        all_images: List[FigmaImage] = []
        total_batches = (len(node_ids) + batch_size - 1) // batch_size

        logger.info(
            f"Exporting {len(node_ids)} images in {total_batches} batches "
            f"(batch_size={batch_size})"
        )

        # Process in batches to avoid Figma API timeout
        for batch_idx in range(0, len(node_ids), batch_size):
            batch_ids = node_ids[batch_idx: batch_idx + batch_size]
            batch_num = batch_idx // batch_size + 1

            logger.debug(
                f"Processing image batch {batch_num}/{total_batches} "
                f"({len(batch_ids)} nodes)"
            )

            ids_str = ",".join(batch_ids)
            params = {
                "ids": ids_str,
                "format": self.config.image_format,
                "scale": self.config.image_scale,
            }

            try:
                data = await self._get(f"/v1/images/{file_key}", params)
                image_urls = data.get("images", {})

                for nid, url in image_urls.items():
                    if url:  # Skip null URLs
                        all_images.append(
                            FigmaImage(
                                node_id=nid,
                                node_name=nid,  # TODO: Map to actual names from node tree
                                figma_export_url=url,
                                format=self.config.image_format,
                                scale=self.config.image_scale,
                            )
                        )
            except Exception as e:
                logger.error(
                    f"Failed to export image batch {batch_num}/{total_batches}: {e}"
                )
                # Continue with remaining batches instead of failing entirely
                continue

        logger.info(f"Successfully exported {len(all_images)}/{len(node_ids)} images")
        return all_images

    async def _convert_images_to_base64(
        self,
        images: List[FigmaImage],
    ) -> tuple[List[FigmaImage], Dict[str, Any]]:
        """
        Download images and convert to base64 data URIs with size limit enforcement.

        Uses ImageStorageService for downloading and base64 conversion.
        This centralizes image handling through a single service abstraction.

        Returns:
            Tuple of (processed images list, size_info dict with tracking data)
            size_info contains:
            - total_size_bytes: Total size of all downloaded images
            - limit_reached: True if processing stopped due to max_total_image_size_mb
            - images_skipped: Number of images not processed due to limit
        """
        from qm_app.services.storage.image_storage_service import get_figma_image_storage
        from qm_app.services.storage.utils import generate_base64_data_uri

        size_info: Dict[str, Any] = {
            "total_size_bytes": 0,
            "limit_reached": False,
            "images_skipped": 0,
        }

        if not images:
            return images, size_info

        # Calculate max size in bytes
        max_size_bytes = self.config.max_total_image_size_mb * 1024 * 1024

        # Use Figma-specific storage service (handles download + base64 conversion)
        storage_service = get_figma_image_storage()

        # Track total size across all downloads (thread-safe with lock)
        total_size_lock = asyncio.Lock()
        total_size = 0
        limit_reached = False

        async def convert_one(image: FigmaImage) -> FigmaImage:
            nonlocal total_size, limit_reached

            # Check if limit already reached before processing
            async with total_size_lock:
                if limit_reached:
                    return image  # Return unprocessed

            try:
                # Use ImageStorageService's download_service for downloading
                image_bytes = await storage_service.download_service.download_image(
                    image.figma_export_url
                )
                if not image_bytes:
                    logger.warning(
                        f"Failed to download Figma image: {image.figma_export_url}"
                    )
                    return image

                image_size = len(image_bytes)

                # Check if adding this image would exceed the limit
                async with total_size_lock:
                    if limit_reached:
                        return image  # Return unprocessed
                    if total_size + image_size > max_size_bytes:
                        limit_reached = True
                        logger.warning(
                            f"Max total image size limit reached ({self.config.max_total_image_size_mb}MB). "
                            f"Stopping image processing at {total_size / 1024 / 1024:.2f}MB."
                        )
                        return image  # Return unprocessed

                    total_size += image_size

                # Detect content type using storage service's download service
                content_type = storage_service.download_service.detect_mime_type(
                    image.figma_export_url, image_bytes
                )

                # Generate base64 data URI using ImageStorageService pure function
                base64_data_uri = generate_base64_data_uri(image_bytes, content_type)

                return image.model_copy(
                    update={
                        "base64_data_uri": base64_data_uri,
                        "content_type": content_type,
                        "size_bytes": image_size,
                    }
                )

            except Exception as e:
                logger.error(f"Failed to convert image {image.node_id}: {e}")
                return image

        # Parallel download with concurrency limit
        semaphore = asyncio.Semaphore(self.config.max_concurrent_downloads)

        async def convert_with_semaphore(img: FigmaImage) -> FigmaImage:
            async with semaphore:
                return await convert_one(img)

        processed_images = await asyncio.gather(
            *[convert_with_semaphore(img) for img in images]
        )

        # Count skipped images (those without base64_data_uri after processing)
        images_skipped = sum(
            1 for img in processed_images if img.base64_data_uri is None
        )

        size_info = {
            "total_size_bytes": total_size,
            "limit_reached": limit_reached,
            "images_skipped": images_skipped if limit_reached else 0,
        }

        return list(processed_images), size_info

    # =========================================================================
    # Pure parsing functions
    # =========================================================================

    def _parse_file_response(self, file_key: str, data: dict) -> FigmaDesignResult:
        """Parse /v1/files response."""
        nodes = self._parse_node_tree(data.get("document", {}))
        last_modified_str = data.get("lastModified", "")

        # Handle ISO format with Z or timezone offset
        if last_modified_str:
            last_modified_str = last_modified_str.replace("Z", "+00:00")
            last_modified = datetime.fromisoformat(last_modified_str)
        else:
            last_modified = datetime.now()

        return FigmaDesignResult(
            file_key=file_key,
            file_name=data.get("name", ""),
            last_modified=last_modified,
            version=data.get("version", ""),
            thumbnail_url=data.get("thumbnailUrl"),
            nodes=nodes,
            total_nodes=self._count_nodes(nodes),
        )

    def _parse_nodes_response(self, file_key: str, data: dict) -> FigmaDesignResult:
        """Parse /v1/files/{key}/nodes response."""
        nodes_data = data.get("nodes", {})
        nodes = []
        for node_id, node_info in nodes_data.items():
            if node_info and node_info.get("document"):
                nodes.extend(self._parse_node_tree(node_info["document"]))

        last_modified_str = data.get("lastModified", "")
        if last_modified_str:
            last_modified_str = last_modified_str.replace("Z", "+00:00")
            last_modified = datetime.fromisoformat(last_modified_str)
        else:
            last_modified = datetime.now()

        return FigmaDesignResult(
            file_key=file_key,
            file_name=data.get("name", ""),
            last_modified=last_modified,
            version=data.get("version", ""),
            nodes=nodes,
            total_nodes=self._count_nodes(nodes),
        )

    def _parse_node_tree(self, node_data: dict, depth: int = 0) -> List[FigmaNode]:
        """Recursively parse node tree with depth limit."""
        if not node_data or depth > self.config.max_depth:
            return []

        node = FigmaNode(
            id=node_data.get("id", ""),
            name=node_data.get("name", ""),
            type=node_data.get("type", ""),
            visible=node_data.get("visible", True),
        )

        children_data = node_data.get("children", [])
        children: List[FigmaNode] = []
        for child_data in children_data:
            children.extend(self._parse_node_tree(child_data, depth + 1))

        node = node.model_copy(update={"children": children})
        return [node]

    def _extract_renderable_node_ids(self, nodes: List[FigmaNode]) -> List[str]:
        """Extract IDs of nodes that can be rendered as images."""
        renderable = []
        for node in self._flatten_nodes(nodes):
            if node.type in RENDERABLE_TYPES and node.visible:
                renderable.append(node.id)
        return renderable

    def _flatten_nodes(self, nodes: List[FigmaNode]) -> List[FigmaNode]:
        """Flatten node tree into list."""
        result = []
        for node in nodes:
            result.append(node)
            result.extend(self._flatten_nodes(node.children))
        return result

    def _count_nodes(self, nodes: List[FigmaNode]) -> int:
        """Count total nodes in tree."""
        return len(self._flatten_nodes(nodes))
