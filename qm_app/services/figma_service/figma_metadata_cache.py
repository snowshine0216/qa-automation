"""
Figma Metadata Cache - Cache file/node metadata to avoid API calls.

This is critical when Figma quota is exhausted - without metadata caching,
every call to fetch_design_complete() hits the API even with lazy_mode=True.

Cache Strategy:
1. Generate deterministic cache key from file_key + node_ids
2. Check Redis for cached metadata (FigmaDesignResult as JSON)
3. If hit: Deserialize and return (zero API calls)
4. If miss: Fetch from API, serialize and cache

Cache Key Format:
    {prefix}:{hash}
    Hash: sha256("{file_key}:{sorted_node_ids}")[:16]
    Example: figma_meta:a1b2c3d4e5f6g7h8

Version-Aware Caching:
    - version_aware=True: Include version in key (cache invalidates on file update)
    - version_aware=False: Ignore version (useful when quota exhausted)

Usage:
    from qm_app.services.figma_service.figma_metadata_cache import FigmaMetadataCache

    cache = FigmaMetadataCache(config)

    # Check cache before API call
    cached_result = await cache.get(file_key, node_ids)
    if cached_result:
        return cached_result  # Skip API call

    # Fetch from API
    result = await self._get_file_nodes(file_key, node_ids)

    # Store in cache
    await cache.set(file_key, node_ids, result)
"""

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, TYPE_CHECKING

from qm_app.utils.logger import app_logger as logger
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set

if TYPE_CHECKING:
    from qm_app.services.figma_service.models.figma_config_models import FigmaMetadataCacheConfig
    from qm_app.services.figma_service.models.figma_response_models import FigmaDesignResult, FigmaNode


@dataclass(frozen=True)
class MetadataCacheKey:
    """
    Represents a cache key for Figma file/node metadata.

    Attributes:
        file_key: Figma file key
        node_ids: Sorted list of node IDs (empty list = full file)
        version: File version (optional, for version-aware caching)
    """

    file_key: str
    node_ids: tuple  # Tuple for hashability
    version: str

    def to_string(self, prefix: str) -> str:
        """Generate cache key string."""
        # Create deterministic hash
        node_ids_str = ",".join(sorted(self.node_ids)) if self.node_ids else "full"
        key_parts = f"{self.file_key}:{node_ids_str}:{self.version}"
        key_hash = hashlib.sha256(key_parts.encode()).hexdigest()[:16]
        return f"{prefix}:{key_hash}"


class FigmaMetadataCache:
    """
    Cache-first metadata handling for Figma files.

    This cache stores serialized FigmaDesignResult objects in Redis.
    When quota is exhausted, this allows the service to return cached
    metadata without making any API calls.

    Example:
        cache = FigmaMetadataCache(config)

        # Try cache first
        result = await cache.get(file_key, node_ids)
        if result:
            logger.info("Metadata cache hit - no API call needed")
            return result

        # Cache miss - fetch from API
        result = await self._get_file_nodes(file_key, node_ids)

        # Store for next time
        await cache.set(file_key, node_ids, result)
    """

    def __init__(self, config: "FigmaMetadataCacheConfig"):
        """
        Initialize the metadata cache.

        Args:
            config: Metadata cache configuration
        """
        self.config = config

    def _generate_cache_key(
        self,
        file_key: str,
        node_ids: Optional[List[str]] = None,
        version: str = "",
    ) -> MetadataCacheKey:
        """
        Generate a cache key for file/node metadata.

        Args:
            file_key: Figma file key
            node_ids: Optional list of node IDs (None = full file)
            version: File version (used only if version_aware=True)

        Returns:
            MetadataCacheKey instance
        """
        effective_version = version if self.config.version_aware else ""
        sorted_node_ids = tuple(sorted(node_ids)) if node_ids else ()
        return MetadataCacheKey(
            file_key=file_key,
            node_ids=sorted_node_ids,
            version=effective_version,
        )

    async def get(
        self,
        file_key: str,
        node_ids: Optional[List[str]] = None,
    ) -> Optional["FigmaDesignResult"]:
        """
        Get cached metadata for a file/nodes.

        Args:
            file_key: Figma file key
            node_ids: Optional list of node IDs (None = full file)

        Returns:
            FigmaDesignResult if cached, None if cache miss
        """
        if not self.config.enabled:
            return None

        cache_key = self._generate_cache_key(file_key, node_ids)
        redis_key = cache_key.to_string(self.config.cache_key_prefix)

        try:
            cached_data = safe_cache_get(redis_key)
            if cached_data is None:
                logger.debug(f"Metadata cache MISS: {redis_key}")
                return None

            # Deserialize from JSON
            result = self._deserialize(cached_data)
            if result:
                logger.info(
                    f"Metadata cache HIT: file_key={file_key[:8]}..., "
                    f"nodes={len(node_ids) if node_ids else 'full'}"
                )
            return result

        except Exception as e:
            logger.warning(f"Metadata cache get error: {e}")
            return None

    async def set(
        self,
        file_key: str,
        node_ids: Optional[List[str]],
        result: "FigmaDesignResult",
    ) -> bool:
        """
        Cache metadata for a file/nodes.

        Args:
            file_key: Figma file key
            node_ids: Optional list of node IDs (None = full file)
            result: FigmaDesignResult to cache

        Returns:
            True if cached successfully, False otherwise
        """
        if not self.config.enabled:
            return False

        # Use version from result for version-aware caching
        cache_key = self._generate_cache_key(
            file_key, node_ids, result.version if self.config.version_aware else ""
        )
        redis_key = cache_key.to_string(self.config.cache_key_prefix)

        try:
            # Serialize to JSON (without images - those are cached separately)
            serialized = self._serialize(result)
            if serialized is None:
                return False

            success = safe_cache_set(redis_key, serialized, timeout=self.config.ttl_seconds)
            if success:
                logger.info(
                    f"Metadata cached: file_key={file_key[:8]}..., "
                    f"nodes={len(node_ids) if node_ids else 'full'}, "
                    f"ttl={self.config.ttl_seconds}s"
                )
            return success

        except Exception as e:
            logger.warning(f"Metadata cache set error: {e}")
            return False

    def _serialize(self, result: "FigmaDesignResult") -> Optional[str]:
        """
        Serialize FigmaDesignResult to JSON string.

        Excludes images (they are cached separately in image cache).
        """
        try:
            # Convert to dict, excluding images
            data = {
                "file_key": result.file_key,
                "file_name": result.file_name,
                "last_modified": result.last_modified.isoformat() if result.last_modified else None,
                "version": result.version,
                "thumbnail_url": result.thumbnail_url,
                "total_nodes": result.total_nodes,
                "renderable_nodes": result.renderable_nodes,
                "renderable_node_ids": result.renderable_node_ids,
                "lazy_images_enabled": result.lazy_images_enabled,
                # Serialize node tree
                "nodes": [self._serialize_node(n) for n in result.nodes],
            }
            return json.dumps(data)
        except Exception as e:
            logger.warning(f"Failed to serialize metadata: {e}")
            return None

    def _serialize_node(self, node) -> dict:
        """Recursively serialize a FigmaNode."""
        return {
            "id": node.id,
            "name": node.name,
            "type": node.type,
            "visible": node.visible,
            "children": [self._serialize_node(c) for c in node.children],
        }

    def _deserialize(self, json_str: str) -> Optional["FigmaDesignResult"]:
        """
        Deserialize JSON string to FigmaDesignResult.
        """
        from qm_app.services.figma_service.models.figma_response_models import (
            FigmaDesignResult,
        )

        try:
            data = json.loads(json_str)

            # Parse datetime
            last_modified = None
            if data.get("last_modified"):
                last_modified = datetime.fromisoformat(data["last_modified"])

            # Deserialize node tree
            nodes = [self._deserialize_node(n) for n in data.get("nodes", [])]

            result = FigmaDesignResult(
                file_key=data["file_key"],
                file_name=data.get("file_name", ""),
                last_modified=last_modified or datetime.now(),
                version=data.get("version", ""),
                thumbnail_url=data.get("thumbnail_url"),
                total_nodes=data.get("total_nodes", 0),
                renderable_nodes=data.get("renderable_nodes", 0),
                renderable_node_ids=data.get("renderable_node_ids", []),
                lazy_images_enabled=data.get("lazy_images_enabled", True),
                nodes=nodes,
                images=[],  # Images are not cached in metadata cache
            )
            # Mark as from cache
            result._from_cache = True
            return result
        except Exception as e:
            logger.warning(f"Failed to deserialize metadata: {e}")
            return None

    def _deserialize_node(self, data: dict) -> "FigmaNode":
        """Recursively deserialize a FigmaNode."""
        from qm_app.services.figma_service.models.figma_response_models import FigmaNode

        children = [self._deserialize_node(c) for c in data.get("children", [])]
        return FigmaNode(
            id=data["id"],
            name=data.get("name", ""),
            type=data.get("type", ""),
            visible=data.get("visible", True),
            children=children,
        )

    async def invalidate(
        self,
        file_key: str,
        node_ids: Optional[List[str]] = None,
    ) -> bool:
        """
        Invalidate cached metadata for a file/nodes.

        Args:
            file_key: Figma file key
            node_ids: Optional list of node IDs (None = full file)

        Returns:
            True if invalidated successfully
        """
        from qm_app.services.cache_service.cache_utils import safe_cache_delete

        cache_key = self._generate_cache_key(file_key, node_ids)
        redis_key = cache_key.to_string(self.config.cache_key_prefix)

        try:
            safe_cache_delete(redis_key)
            logger.info(f"Metadata cache invalidated: {redis_key}")
            return True
        except Exception as e:
            logger.warning(f"Metadata cache invalidate error: {e}")
            return False
