"""
Centralized MinIO Storage Service Module

This module provides pre-configured MinIO storage service instances
for different use cases, eliminating redundant initialization code.

Usage:
    from qm_app.services.storage import visual_diff_storage, reference_image_storage
    
    # Upload to visual diff bucket
    visual_diff_storage.save_file(object_key, file_data, content_type)
    
    # Upload to reference images bucket
    reference_image_storage.save_file(object_key, file_data, content_type)
"""

from typing import Optional
from functools import lru_cache
from django.conf import settings
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService


class StorageServiceConfig:
    """
    Configuration for MinIO storage buckets.

    IMPORTANT: Two different TTL concepts:

    1. `ttl_days` (Bucket Lifecycle)
       - Controls when files are AUTO-DELETED from MinIO
       - Can be any positive integer (e.g., 7, 30, 90 days)
       - Set via bucket lifecycle policy

    2. `presigned_url_expiry_hours` (Presigned URL Expiry)
       - Controls how long presigned URLs are valid
       - MUST be between 1 second and 7 days (168 hours)
       - MinIO validates this: ('expires must be between 1 second to 7 days',)
    """

    # Visual Diff bucket for test images
    VISUAL_DIFF_BUCKET = getattr(settings, 'MINIO_VISUAL_DIFF_BUCKET', 'visual-diff')
    VISUAL_DIFF_TTL_DAYS = getattr(settings, 'MINIO_VISUAL_DIFF_TTL_DAYS', 30)

    # Reference Images bucket for user uploads
    REFERENCE_IMAGES_BUCKET = getattr(settings, 'MINIO_REFERENCE_IMAGES_BUCKET', 'visual-diff-reference')
    REFERENCE_IMAGES_TTL_DAYS = getattr(settings, 'MINIO_REFERENCE_IMAGES_TTL_DAYS', 30)

    # Debug Images bucket (uses reference bucket with different prefix)
    DEBUG_IMAGES_BUCKET = REFERENCE_IMAGES_BUCKET
    DEBUG_IMAGES_TTL_DAYS = 7  # Shorter TTL for debug images

    # Presigned URL expiry (MAXIMUM 168 hours = 7 days - MinIO constraint!)
    PRESIGNED_URL_EXPIRY_HOURS = min(
        getattr(settings, 'MINIO_PRESIGNED_URL_EXPIRY_HOURS', 24),
        168  # Cap at 7 days to avoid MinIO validation error
    )


@lru_cache(maxsize=4)
def get_storage_service(
    bucket_name: str,
    ttl_days: int = 7
) -> MinIOStorageService:
    """
    Get cached MinIO storage service instance.

    Uses lru_cache to avoid creating multiple instances for the same bucket.

    Args:
        bucket_name: MinIO bucket name
        ttl_days: Days to retain files (bucket lifecycle - NOT presigned URL expiry!)

    Returns:
        MinIOStorageService instance

    Note:
        ttl_days is for bucket lifecycle (file auto-deletion), NOT for presigned URLs.
        For presigned URL expiry, use StorageServiceConfig.PRESIGNED_URL_EXPIRY_HOURS
        when calling get_presigned_url() method (max 168 hours = 7 days).
    """
    return MinIOStorageService(
        bucket_name=bucket_name,
        ttl_days=ttl_days
    )


# Pre-configured service instances (lazy initialization)
def get_visual_diff_storage() -> MinIOStorageService:
    """Get storage service for visual diff test images."""
    return get_storage_service(
        StorageServiceConfig.VISUAL_DIFF_BUCKET,
        StorageServiceConfig.VISUAL_DIFF_TTL_DAYS
    )


def get_reference_image_storage() -> MinIOStorageService:
    """Get storage service for reference images (feature change mode)."""
    return get_storage_service(
        StorageServiceConfig.REFERENCE_IMAGES_BUCKET,
        StorageServiceConfig.REFERENCE_IMAGES_TTL_DAYS
    )


def get_debug_image_storage() -> MinIOStorageService:
    """Get storage service for debug mode images."""
    return get_storage_service(
        StorageServiceConfig.DEBUG_IMAGES_BUCKET,
        StorageServiceConfig.DEBUG_IMAGES_TTL_DAYS
    )


def get_presigned_url_safe(storage_service: MinIOStorageService, object_key: str) -> Optional[str]:
    """
    Generate presigned URL with safe expiry (max 7 days).

    This helper ensures we never exceed MinIO's 7-day limit.

    Args:
        storage_service: MinIOStorageService instance
        object_key: S3 object key

    Returns:
        Presigned URL or None if object doesn't exist
    """
    expiry_hours = StorageServiceConfig.PRESIGNED_URL_EXPIRY_HOURS
    return storage_service.get_presigned_url(object_key, expiry_hours=expiry_hours)
