"""
Confluence Image Storage Service

Service for downloading images from Confluence and storing them to MinIO
with presigned URL generation.

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 5.1
"""

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService
from qm_app.services.image_convert_service.image_download_service import ImageDownloadService
from qm_app.utils.retry import create_retry_decorator
from qm_app.utils.logger import app_logger as logger


# Retry decorator for image operations
image_retry = create_retry_decorator(
    max_attempts=3,
    min_wait=1.0,
    max_wait=10.0,
    exception_types=(ConnectionError, TimeoutError),
)


# =============================================================================
# Data Models
# =============================================================================


@dataclass(frozen=True)
class StoredImage:
    """
    Result of storing an image to MinIO.

    Attributes:
        source_url: Original image URL
        object_key: MinIO object key (path)
        presigned_url: Presigned URL for temporary access
        content_type: MIME type of the image
    """

    source_url: str
    object_key: str
    presigned_url: str
    content_type: str


# =============================================================================
# Pure Helper Functions
# =============================================================================


def create_object_key(source_url: str, page_id: str) -> str:
    """
    Generate unique object key for image storage.

    Pure function: Deterministic output for same inputs (except timestamp).

    Args:
        source_url: Original image URL
        page_id: Confluence page ID

    Returns:
        Unique object key in format: confluence/{page_id}/{timestamp}_{url_hash}

    Examples:
        >>> key = create_object_key('https://example.com/img.png', '123')
        >>> key.startswith('confluence/123/')
        True
    """
    url_hash = hashlib.sha256(source_url.encode()).hexdigest()[:16]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"confluence/{page_id}/{timestamp}_{url_hash}"


# =============================================================================
# Image Storage Operations
# =============================================================================


@image_retry
async def download_and_store_image(
    source_url: str,
    page_id: str,
    download_service: ImageDownloadService,
    storage_service: MinIOStorageService,
    presigned_url_expiry_hours: float = 0.5,
) -> Optional[StoredImage]:
    """
    Download image and store to MinIO.

    Decorated with @image_retry to ensure network resilience.

    Pipeline: Source URL -> Download -> MinIO Storage -> Presigned URL

    Args:
        source_url: Original image URL
        page_id: Confluence page ID
        download_service: ImageDownloadService instance
        storage_service: MinIOStorageService instance
        presigned_url_expiry_hours: Presigned URL expiry (default 0.5hr)

    Returns:
        StoredImage or None if failed

    Examples:
        >>> result = await download_and_store_image(
        ...     'https://example.com/img.png',
        ...     '123',
        ...     download_service,
        ...     storage_service
        ... )
        >>> result.presigned_url.startswith('http')
        True
    """
    try:
        # Download image
        image_bytes = await download_service.download_image(source_url)
        if not image_bytes:
            logger.warning(f"Failed to download image: {source_url}")
            return None

        # Detect content type
        content_type = download_service.detect_mime_type(source_url, image_bytes)

        # Generate object key
        object_key = create_object_key(source_url, page_id)

        # Store to MinIO
        storage_service.save_file(
            object_key=object_key,
            file_data=image_bytes,
            content_type=content_type,
        )

        # Generate presigned URL
        presigned_url = storage_service.get_presigned_url(
            object_key=object_key,
            expiry_hours=presigned_url_expiry_hours,
        )

        return StoredImage(
            source_url=source_url,
            object_key=object_key,
            presigned_url=presigned_url or "",
            content_type=content_type,
        )

    except Exception as e:
        logger.error(f"Failed to store image {source_url}: {e}")
        return None
