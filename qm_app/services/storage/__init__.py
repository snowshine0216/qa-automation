"""
Storage Services Module

Provides centralized access to storage services (MinIO, etc.)

Usage:
    from qm_app.services.storage import get_reference_image_storage
    
    # Get cached storage service instance
    storage = get_reference_image_storage()
    
    # Use storage service
    storage.save_file(object_key, file_data, content_type)
    url = storage.get_presigned_url(object_key, expiry_hours=24)

    # Image storage for LLM vision models
    from qm_app.services.storage import get_confluence_image_storage
    
    image_storage = get_confluence_image_storage()
    stored_images = await image_storage.store_images_batch(images, context_id="page-123")
"""

from .minio_service import (
    get_visual_diff_storage,
    get_reference_image_storage,
    get_debug_image_storage,
    get_storage_service,
    get_presigned_url_safe,
    StorageServiceConfig,
)

from .image_storage_service import (
    ImageStorageService,
    get_confluence_image_storage,
    get_jira_image_storage,
    get_figma_image_storage,
)

# Export models from models subpackage
from .models import (
    ExtractedImage,
    DEFAULT_MAX_IMAGE_SIZE_BYTES,
    ImageStorageConfig,
)

# Export utility functions from utils subpackage
from .utils import (
    generate_base64_data_uri,
    build_object_key,
)

__all__ = [
    # MinIO service exports
    'get_visual_diff_storage',
    'get_reference_image_storage',
    'get_debug_image_storage',
    'get_storage_service',
    'get_presigned_url_safe',
    'StorageServiceConfig',
    # Image storage exports
    'ImageStorageService',
    'ImageStorageConfig',
    'get_confluence_image_storage',
    'get_jira_image_storage',
    'get_figma_image_storage',
    # Utility exports
    'generate_base64_data_uri',
    'build_object_key',
    # Model exports
    'ExtractedImage',
    'DEFAULT_MAX_IMAGE_SIZE_BYTES',
]
