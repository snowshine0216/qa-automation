"""
Storage Service Data Models

Models for image storage operations with Pydantic validation.

Usage:
    from qm_app.services.storage.models import ExtractedImage, ImageStorageConfig

    # Create image with validation
    image = ExtractedImage(source_url="https://example.com/image.png")

    # Update with storage info (immutable)
    stored = image.with_storage_info(
        object_key="images/page-123/image.png",
        base64_data_uri="data:image/png;base64,iVBOR..."
    )

    # Serialize for API/cache
    data = image.model_dump()
    restored = ExtractedImage.model_validate(data)

    # Service-specific configurations
    config = ImageStorageConfig.for_confluence()
    config = ImageStorageConfig.for_jira()
"""

from qm_app.services.storage.models.extracted_image import (
    ExtractedImage,
    DEFAULT_MAX_IMAGE_SIZE_BYTES,
)
from qm_app.services.storage.models.image_storage_config import (
    ImageStorageConfig,
)

__all__ = [
    'ExtractedImage',
    'DEFAULT_MAX_IMAGE_SIZE_BYTES',
    'ImageStorageConfig',
]
