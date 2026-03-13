"""
Confluence Cache Service

Redis-based caching for Confluence data using safe cache utilities.
"""

import json
import hashlib
import logging
from typing import Optional, List
from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    safe_cache_delete
)
from qm_app.services.confluence_service.models.confluence_page_model import ConfluencePage

logger = logging.getLogger(__name__)


class ConfluenceCacheService:
    """Redis-based caching for Confluence data using safe cache utilities."""

    def __init__(self):
        # Load cache TTL from configuration service
        config_service = ConfigurationService()
        self.default_ttl = config_service.get_value(
            'confluence_config',
            'cache.ttl',
            3600  # Default: 1 hour
        )
        self.cache_enabled = config_service.get_value(
            'confluence_config',
            'cache.enabled',
            True  # Default: enabled
        )

    def get_page(self, page_id: str) -> Optional[ConfluencePage]:
        """Get cached page."""
        if not self.cache_enabled:
            return None

        key = f"confluence:page:{page_id}"
        cached_data = safe_cache_get(key)

        if cached_data:
            try:
                if isinstance(cached_data, str):
                    return ConfluencePage.from_dict(json.loads(cached_data))
                elif isinstance(cached_data, dict):
                    return ConfluencePage.from_dict(cached_data)
            except (json.JSONDecodeError, KeyError) as e:
                logger.warning(f"Failed to deserialize cached page {page_id}: {e}")
                # Invalidate corrupted cache entry
                safe_cache_delete(key)

        return None

    def set_page(
        self,
        page: ConfluencePage,
        ttl: Optional[int] = None
    ) -> bool:
        """Cache page data."""
        if not self.cache_enabled:
            return False

        key = f"confluence:page:{page.id}"
        page_dict = page.to_dict()

        return safe_cache_set(
            key,
            page_dict,
            timeout=ttl or self.default_ttl
        )

    def invalidate_page(self, page_id: str) -> bool:
        """Invalidate cached page."""
        key = f"confluence:page:{page_id}"
        return safe_cache_delete(key)

    def get_search_results(self, cql: str) -> Optional[List[ConfluencePage]]:
        """Get cached search results."""
        if not self.cache_enabled:
            return None

        key = f"confluence:search:{hashlib.md5(cql.encode()).hexdigest()}"
        cached_data = safe_cache_get(key)

        if cached_data:
            try:
                if isinstance(cached_data, list):
                    return [ConfluencePage.from_dict(p) for p in cached_data]
                elif isinstance(cached_data, str):
                    pages_data = json.loads(cached_data)
                    return [ConfluencePage.from_dict(p) for p in pages_data]
            except (json.JSONDecodeError, KeyError) as e:
                logger.warning(f"Failed to deserialize cached search results: {e}")
                # Invalidate corrupted cache entry
                safe_cache_delete(key)

        return None

    def set_search_results(
        self,
        cql: str,
        pages: List[ConfluencePage],
        ttl: int = 300  # 5 minutes for search results
    ) -> bool:
        """Cache search results."""
        if not self.cache_enabled:
            return False

        key = f"confluence:search:{hashlib.md5(cql.encode()).hexdigest()}"
        pages_data = [p.to_dict() for p in pages]

        return safe_cache_set(key, pages_data, timeout=ttl)
