"""
Image Storage Utility Functions

Pure functions (no side effects) for image storage operations.

Usage:
    from qm_app.services.storage.utils import (
        generate_base64_data_uri,
        build_object_key,
    )
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from typing import Optional


def generate_base64_data_uri(image_bytes: bytes, content_type: str) -> str:
    """
    Generate base64 data URI from image bytes.

    Args:
        image_bytes: Raw image bytes
        content_type: MIME type (e.g., 'image/png')

    Returns:
        Data URI string (e.g., 'data:image/png;base64,iVBORw0KGgo...')
    """
    encoded = base64.b64encode(image_bytes).decode('utf-8')
    return f"data:{content_type};base64,{encoded}"


def build_object_key(
    prefix: str,
    context_id: str,
    filename: str,
    timestamp: Optional[datetime] = None
) -> str:
    """
    Build MinIO object key for image.

    Format: {prefix}/{context_id}/{timestamp}_{filename}
    Example: confluence-images/page-123/20260123_120000_screenshot.png

    Args:
        prefix: Object key prefix (e.g., 'confluence-images')
        context_id: Context identifier (page_id, issue_key, etc.)
        filename: Image filename
        timestamp: Optional timestamp (uses current UTC if None)

    Returns:
        Object key string
    """
    from qm_app.services.image_convert_service.minio_storage_service import (
        MinIOStorageService,
    )

    ts = timestamp or datetime.now(timezone.utc)
    # Include microseconds for uniqueness
    ts_str = ts.strftime('%Y%m%d_%H%M%S_%f')[:20]
    safe_filename = filename or 'image'

    # Sanitize components
    safe_context = MinIOStorageService.sanitize_path_component(context_id)
    safe_filename = MinIOStorageService.sanitize_path_component(safe_filename)

    return f"{prefix}/{safe_context}/{ts_str}_{safe_filename}"
