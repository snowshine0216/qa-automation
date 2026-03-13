"""
Figma Image Cache - Cache-first image handling.

Implements aggressive caching strategy:
1. Check Redis for cached MinIO object_key (batch MGET)
2. If Redis miss, check MinIO directly in parallel (asyncio.gather)
3. If MinIO miss, fetch from Figma API
4. Store in MinIO and cache object_keys in Redis (batch MSET)

Cache Key Format:
    {prefix}:{hash}
    Hash: sha256("{file_key}:{node_id}:{version}:{scale}:{format}")[:16]
    Example: figma_img:a1b2c3d4e5f6g7h8

Uses ImageStorageService.store_images_batch() for efficient bulk caching.

Performance Optimizations (from code review):
- Redis MGET: Single round-trip for all cache checks
- asyncio.gather: Parallel MinIO HEAD requests for fallback
- Redis MSET/pipeline: Batch cache updates after storage

Usage:
    from qm_app.services.figma_service.figma_image_cache import FigmaImageCache, ExportContext
    from qm_app.services.figma_service.models import FigmaImageCacheConfig

    cache = FigmaImageCache(config, storage_service)
    context = ExportContext(file_key="abc", version="v1", scale=2.0, format="png")

    # Check what's already cached (single Redis round-trip)
    cached, missing = await cache.check_cache(context, node_ids)

    # Fetch only missing images from Figma API
    fetched_images = await figma_api.export_images(context.file_key, missing)

    # Store newly fetched images (batch Redis update)
    await cache.store_images(fetched_images, context)
"""

import asyncio
import hashlib
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, TYPE_CHECKING

from django.core.cache import cache as django_cache

from qm_app.utils.logger import app_logger as logger
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.services.figma_service.models.figma_config_models import FigmaImageCacheConfig

if TYPE_CHECKING:
    from qm_app.services.storage.image_storage_service import ImageStorageService
    from qm_app.services.figma_service.models.figma_response_models import FigmaImage


@dataclass(frozen=True)
class ExportContext:
    """
    Groups export parameters to reduce method signature noise.

    Review Note: Added per review recommendation to consolidate
    file_key, version, scale, format parameters.

    Attributes:
        file_key: Figma file key
        version: File version (for version-aware caching)
        scale: Image scale (1x, 2x, etc.)
        format: Image format (png, jpg, svg)
    """

    file_key: str
    version: str
    scale: float
    format: str


@dataclass
class FigmaCacheKey:
    """
    Represents a cache key for a Figma image.

    Attributes:
        file_key: Figma file key
        node_id: Node ID within the file
        version: File version (for version-aware caching)
        scale: Image scale (1x, 2x, etc.)
        format: Image format (png, jpg, svg)
    """

    file_key: str
    node_id: str
    version: str
    scale: float
    format: str

    def to_string(self, prefix: str) -> str:
        """Generate cache key string."""
        # Create deterministic hash for long values
        key_parts = f"{self.file_key}:{self.node_id}:{self.version}:{self.scale}:{self.format}"
        key_hash = hashlib.sha256(key_parts.encode()).hexdigest()[:16]
        return f"{prefix}:{key_hash}"

    def to_object_key_prefix(self) -> str:
        """Generate MinIO object key prefix."""
        safe_file_key = self.file_key.replace("/", "_")
        safe_node_id = self.node_id.replace(":", "-")
        return f"figma/{safe_file_key}/{safe_node_id}"

    def to_potential_object_key(self) -> str:
        """Generate potential MinIO object key for existence check."""
        prefix = self.to_object_key_prefix()
        return f"{prefix}/{self.scale}x.{self.format}"

    @classmethod
    def from_context(
        cls,
        context: ExportContext,
        node_id: str,
        version_aware: bool = True,
    ) -> "FigmaCacheKey":
        """Create cache key from ExportContext."""
        effective_version = context.version if version_aware else ""
        return cls(
            file_key=context.file_key,
            node_id=node_id,
            version=effective_version,
            scale=context.scale,
            format=context.format,
        )


class FigmaImageCache:
    """
    Cache-first image handling for Figma exports.

    Uses ImageStorageService for MinIO operations and Redis for fast lookups.

    Performance Characteristics:
        - Redis batch lookup: O(1) round-trip for N keys via MGET
        - MinIO fallback: O(1) time for N checks via asyncio.gather (parallel)
        - Redis batch update: O(1) round-trip for N keys via MSET

    Flow:
        1. generate_cache_keys() - Create cache keys for nodes
        2. check_cache() - Batch check Redis + parallel MinIO fallback
        3. store_images() - Store fetched images in MinIO + batch Redis update
        4. get_cached_images() - Retrieve cached images with base64 data

    Example:
        cache = FigmaImageCache(config, storage_service)
        context = ExportContext(file_key="abc", version="v1", scale=2.0, format="png")

        # Check what's already cached (single Redis round-trip)
        cached, missing = await cache.check_cache(context, node_ids)

        # Fetch only missing images from Figma API
        fetched_images = await figma_api.export_images(context.file_key, missing)

        # Store newly fetched images (batch Redis update)
        await cache.store_images(fetched_images, context)
    """

    def __init__(
        self,
        config: FigmaImageCacheConfig,
        storage_service: "ImageStorageService",
    ):
        """
        Initialize the image cache.

        Args:
            config: Cache configuration
            storage_service: ImageStorageService instance for MinIO operations
        """
        self.config = config
        self.storage = storage_service

    def generate_cache_key(
        self,
        file_key: str,
        node_id: str,
        version: str,
        scale: float,
        format: str,
    ) -> FigmaCacheKey:
        """
        Generate a cache key for a specific image.

        Args:
            file_key: Figma file key
            node_id: Node ID
            version: File version (use empty string if version-unaware)
            scale: Image scale
            format: Image format

        Returns:
            FigmaCacheKey instance
        """
        effective_version = version if self.config.version_aware else ""
        return FigmaCacheKey(
            file_key=file_key,
            node_id=node_id,
            version=effective_version,
            scale=scale,
            format=format,
        )

    def _generate_cache_keys_batch(
        self,
        context: ExportContext,
        node_ids: List[str],
    ) -> Dict[str, FigmaCacheKey]:
        """
        Generate cache keys for multiple nodes.

        Args:
            context: Export context with file_key, version, scale, format
            node_ids: List of node IDs

        Returns:
            Dict mapping node_id to FigmaCacheKey
        """
        return {
            node_id: FigmaCacheKey.from_context(
                context, node_id, self.config.version_aware
            )
            for node_id in node_ids
        }

    async def _batch_redis_get(
        self,
        redis_keys: List[str],
    ) -> Dict[str, Optional[str]]:
        """
        Batch fetch from Redis using MGET.

        Performance: Single round-trip for all keys.

        Args:
            redis_keys: List of Redis keys to fetch

        Returns:
            Dict mapping redis_key to value (None if not found)
        """
        if not redis_keys:
            return {}

        try:
            # Use Django cache's get_many for batch lookup
            # This uses MGET under the hood for Redis backend
            values = django_cache.get_many(redis_keys)
            return {key: values.get(key) for key in redis_keys}
        except Exception as e:
            logger.warning(f"Redis MGET failed, falling back to sequential: {e}")
            # Fallback to sequential (graceful degradation)
            return {key: safe_cache_get(key) for key in redis_keys}

    async def _batch_redis_set(
        self,
        key_value_pairs: Dict[str, str],
        timeout: int,
    ) -> None:
        """
        Batch set to Redis using MSET/set_many.

        Performance: Single round-trip for all keys.

        Args:
            key_value_pairs: Dict mapping redis_key to value
            timeout: TTL in seconds
        """
        if not key_value_pairs:
            return

        try:
            # Use Django cache's set_many for batch update
            # This uses MSET or pipelining under the hood for Redis backend
            django_cache.set_many(key_value_pairs, timeout=timeout)
            logger.debug(f"Batch Redis SET: {len(key_value_pairs)} keys")
        except Exception as e:
            logger.warning(f"Redis MSET failed, falling back to sequential: {e}")
            # Fallback to sequential (graceful degradation)
            for key, value in key_value_pairs.items():
                safe_cache_set(key, value, timeout=timeout)

    async def _parallel_minio_check(
        self,
        cache_keys: List[FigmaCacheKey],
    ) -> Dict[str, str]:
        """
        Check MinIO for object existence in parallel.

        Performance: O(1) time for N checks via asyncio.gather.

        Args:
            cache_keys: List of FigmaCacheKey to check

        Returns:
            Dict mapping node_id to object_key for found objects
        """
        if not cache_keys:
            return {}

        async def check_single(cache_key: FigmaCacheKey) -> Tuple[str, Optional[str]]:
            """Check if single object exists in MinIO."""
            potential_key = cache_key.to_potential_object_key()
            try:
                # file_exists is a HEAD request - lightweight
                exists = await asyncio.to_thread(
                    self.storage.storage_service.file_exists,
                    potential_key,
                )
                if exists:
                    return cache_key.node_id, potential_key
            except Exception as e:
                logger.debug(f"MinIO check failed for {cache_key.node_id}: {e}")
            return cache_key.node_id, None

        # Run all checks in parallel
        results = await asyncio.gather(
            *[check_single(ck) for ck in cache_keys],
            return_exceptions=True,
        )

        found: Dict[str, str] = {}
        for result in results:
            if isinstance(result, Exception):
                logger.debug(f"MinIO parallel check exception: {result}")
                continue
            node_id, object_key = result
            if object_key:
                found[node_id] = object_key

        return found

    async def check_cache(
        self,
        file_key: str,
        node_ids: List[str],
        version: str,
        scale: float,
        format: str,
    ) -> Tuple[Dict[str, str], List[str]]:
        """
        Check cache for existing images using batch operations.

        Strategy (optimized for N+1 prevention):
        1. Generate all cache keys upfront
        2. Batch Redis MGET for all keys (single round-trip)
        3. For Redis misses: Parallel MinIO HEAD checks (asyncio.gather)
        4. Back-fill Redis for MinIO hits (batch MSET)

        Args:
            file_key: Figma file key
            node_ids: List of node IDs to check
            version: File version
            scale: Image scale
            format: Image format

        Returns:
            Tuple of (cached_object_keys, missing_node_ids):
            - cached_object_keys: Dict mapping node_id to MinIO object_key
            - missing_node_ids: List of node_ids not found in cache
        """
        if not self.config.enabled:
            return {}, node_ids

        if not node_ids:
            return {}, []

        # Create ExportContext for cleaner code
        context = ExportContext(
            file_key=file_key,
            version=version,
            scale=scale,
            format=format,
        )

        # Step 1: Generate all cache keys
        cache_keys = self._generate_cache_keys_batch(context, node_ids)
        redis_key_to_node = {
            ck.to_string(self.config.cache_key_prefix): node_id
            for node_id, ck in cache_keys.items()
        }

        # Step 2: Batch Redis lookup (single round-trip)
        redis_results = await self._batch_redis_get(list(redis_key_to_node.keys()))

        # Separate hits and misses
        cached: Dict[str, str] = {}
        redis_misses: List[str] = []  # node_ids that missed Redis

        for redis_key, node_id in redis_key_to_node.items():
            object_key = redis_results.get(redis_key)
            if object_key:
                logger.debug(f"Cache HIT (Redis): {node_id} -> {object_key}")
                cached[node_id] = object_key
            else:
                redis_misses.append(node_id)

        # Step 3: For Redis misses, check MinIO in parallel (if configured)
        if redis_misses and self.config.check_minio_on_miss:
            miss_cache_keys = [cache_keys[nid] for nid in redis_misses]
            minio_hits = await self._parallel_minio_check(miss_cache_keys)

            if minio_hits:
                # Back-fill Redis cache (batch MSET)
                backfill_pairs: Dict[str, str] = {}
                for node_id, object_key in minio_hits.items():
                    logger.debug(f"Cache HIT (MinIO): {node_id} -> {object_key}")
                    cached[node_id] = object_key
                    redis_key = cache_keys[node_id].to_string(self.config.cache_key_prefix)
                    backfill_pairs[redis_key] = object_key

                # Batch back-fill Redis
                await self._batch_redis_set(backfill_pairs, self.config.ttl_seconds)
                logger.debug(f"Back-filled {len(backfill_pairs)} keys to Redis")

        # Determine final missing list
        missing = [nid for nid in node_ids if nid not in cached]

        logger.info(
            f"Cache check: {len(cached)} hits, {len(missing)} misses "
            f"(file_key={file_key[:8]}...)"
        )
        return cached, missing

    async def store_images(
        self,
        images: List["FigmaImage"],
        file_key: str,
        version: str,
    ) -> List["FigmaImage"]:
        """
        Store fetched images in MinIO and batch cache object_keys in Redis.

        Uses:
        - ImageStorageService.store_images_batch() for efficient bulk storage
        - Redis MSET for batch cache updates (single round-trip)

        Args:
            images: List of FigmaImage with figma_export_url populated
            file_key: Figma file key
            version: File version

        Returns:
            List of FigmaImage with object_key and base64_data_uri populated
        """
        if not self.config.enabled or not images:
            return images

        from qm_app.services.storage.models.extracted_image import ExtractedImage

        # Convert FigmaImage to ExtractedImage for storage service
        extracted_images: List[ExtractedImage] = []
        for img in images:
            cache_key = self.generate_cache_key(
                file_key, img.node_id, version, img.scale, img.format
            )
            filename = f"{img.scale}x.{img.format}"

            extracted = ExtractedImage(
                source_url=img.figma_export_url,
                filename=filename,
                alt_text=img.node_name,
            )
            extracted_images.append(extracted)

        # Use context_id that maps to the object_key_prefix structure
        safe_file_key = file_key.replace("/", "_")
        context_id = f"figma/{safe_file_key}"

        # Batch store images (downloads, stores in MinIO, generates base64)
        stored_images = await self.storage.store_images_batch(
            images=extracted_images,
            context_id=context_id,
        )

        # Collect Redis updates for batch MSET
        redis_updates: Dict[str, str] = {}
        result_images: List["FigmaImage"] = []

        for figma_img, stored in zip(images, stored_images):
            if stored.object_key:
                # Prepare Redis cache update
                cache_key = self.generate_cache_key(
                    file_key, figma_img.node_id, version, figma_img.scale, figma_img.format
                )
                redis_key = cache_key.to_string(self.config.cache_key_prefix)
                redis_updates[redis_key] = stored.object_key

                # Update FigmaImage with storage info
                updated = figma_img.model_copy(
                    update={
                        "base64_data_uri": stored.base64_data_uri,
                        "content_type": stored.content_type or figma_img.content_type,
                        "size_bytes": stored.size_bytes or figma_img.size_bytes,
                    }
                )
                result_images.append(updated)
            else:
                result_images.append(figma_img)

        # Batch Redis update (single round-trip)
        if redis_updates:
            await self._batch_redis_set(redis_updates, self.config.ttl_seconds)

        stored_count = sum(1 for img in result_images if img.base64_data_uri)
        logger.info(
            f"Stored {stored_count}/{len(images)} images in MinIO cache "
            f"(file_key={file_key[:8]}...)"
        )

        return result_images

    async def get_cached_images(
        self,
        cached_object_keys: Dict[str, str],
        original_images: List["FigmaImage"],
    ) -> List["FigmaImage"]:
        """
        Retrieve cached images from MinIO and populate base64_data_uri.

        Args:
            cached_object_keys: Dict mapping node_id to MinIO object_key
            original_images: Original FigmaImage list (for metadata)

        Returns:
            List of FigmaImage with base64_data_uri populated from cache
        """
        from qm_app.services.storage.models.extracted_image import ExtractedImage

        if not cached_object_keys:
            return []

        # Create ExtractedImage objects with object_key for download
        images_to_download: List[ExtractedImage] = []
        node_id_map: Dict[str, int] = {}  # Map node_id to index in images_to_download

        for node_id, object_key in cached_object_keys.items():
            extracted = ExtractedImage(
                source_url="",  # Not needed for storage download
                filename=node_id,
                object_key=object_key,
            )
            node_id_map[node_id] = len(images_to_download)
            images_to_download.append(extracted)

        # Batch download from MinIO
        downloaded = await self.storage.download_from_storage_batch(images_to_download)

        # Map back to FigmaImage objects
        result_images: List["FigmaImage"] = []
        for figma_img in original_images:
            if figma_img.node_id in cached_object_keys:
                idx = node_id_map[figma_img.node_id]
                stored = downloaded[idx]
                if stored.has_base64_data:
                    updated = figma_img.model_copy(
                        update={
                            "base64_data_uri": stored.base64_data_uri,
                            "content_type": stored.content_type or figma_img.content_type,
                            "size_bytes": stored.size_bytes or figma_img.size_bytes,
                        }
                    )
                    result_images.append(updated)
                else:
                    result_images.append(figma_img)
            else:
                result_images.append(figma_img)

        return result_images
