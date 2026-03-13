"""
Image Storage Configuration Model

Configuration dataclass for ImageStorageService with factory methods
for service-specific configurations.

Usage:
    from qm_app.services.storage.models import ImageStorageConfig

    # Default config
    config = ImageStorageConfig()

    # Service-specific factory methods
    config = ImageStorageConfig.for_confluence()
    config = ImageStorageConfig.for_jira()
    config = ImageStorageConfig.for_figma()

    # From YAML section
    config = ImageStorageConfig.from_yaml_section(yaml_dict, 'prefix')
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class ImageStorageConfig:
    """
    Enhanced configuration for storing images in MinIO with cache support.

    This config is service-agnostic. Use factory classmethods to load
    service-specific configurations from YAML.

    Attributes:
        enabled: Whether MinIO storage is enabled
        bucket_name: MinIO bucket name for image storage
        object_key_prefix: Prefix for object keys (e.g., 'confluence-images')
        ttl_minutes: Minutes before images are auto-deleted (bucket lifecycle)
        presigned_url_expiry_hours: Hours until presigned URL expires (max: 168)
        max_concurrent_downloads: Maximum concurrent image downloads
        max_image_size_bytes: Maximum image size in bytes
        cache_enabled: Whether Redis caching is enabled
        cache_key_prefix: Redis key prefix for cached object keys
        enforce_size_on_download: Whether to check size before downloading
    """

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

    # Cache configuration - TTL derived from presigned_url_expiry_hours
    cache_enabled: bool = True
    cache_key_prefix: str = 'img_storage'  # Redis key prefix

    # Size enforcement configuration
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
            cache_enabled=storage_config.get('cache_enabled', True),
            cache_key_prefix=storage_config.get('cache_key_prefix', 'img_storage'),
            enforce_size_on_download=storage_config.get('enforce_size_on_download', True),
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
        # Return default config for Confluence images
        # Images are always downloaded and converted to base64
        return cls(
            enabled=True,
            bucket_name='confluence-tmp-images',
            object_key_prefix='confluence-images',
            ttl_minutes=30,
            presigned_url_expiry_hours=0.5,
            max_concurrent_downloads=5,
            max_image_size_bytes=5 * 1024 * 1024,
            cache_enabled=True,
            cache_key_prefix='confluence_img',
        )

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
        storage_config = config.get('image_storage', {}) if config else {}
        return cls.from_yaml_section(storage_config, 'jira-images')

    @classmethod
    def for_figma(cls, config_service=None) -> 'ImageStorageConfig':
        """
        Factory for Figma image storage.

        Figma exports can be larger than typical web images, so we use
        a higher max_image_size_bytes (10MB).

        Args:
            config_service: ConfigurationService instance (optional)

        Returns:
            ImageStorageConfig configured for Figma service
        """
        return cls(
            enabled=True,
            bucket_name='figma-tmp-images',
            object_key_prefix='figma-images',
            ttl_minutes=30,
            presigned_url_expiry_hours=0.5,
            max_concurrent_downloads=5,
            max_image_size_bytes=10 * 1024 * 1024,  # 10MB for Figma exports
            cache_enabled=True,
            cache_key_prefix='figma_img',
        )
