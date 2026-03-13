"""
Storage Service Utilities

Pure functions for image storage operations.

Usage:
    from qm_app.services.storage.utils import (
        generate_base64_data_uri,
        build_object_key,
    )

    # Generate base64 data URI
    data_uri = generate_base64_data_uri(image_bytes, 'image/png')

    # Build MinIO object key
    object_key = build_object_key(
        prefix='confluence-images',
        context_id='page-123',
        filename='screenshot.png',
    )
"""

from qm_app.services.storage.utils.image_utils import (
    generate_base64_data_uri,
    build_object_key,
)

__all__ = [
    'generate_base64_data_uri',
    'build_object_key',
]
