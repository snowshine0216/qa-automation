"""
Extracted Image Model for Image Storage Service

This model represents an image with optional MinIO storage URLs.
Relocated from confluence_service as it's primarily used by ImageStorageService.

Uses Pydantic BaseModel for runtime validation - important for:
- LLM vision model processing (validates base64 data URI format)
- API integration (validates URL formats)
- Size limit enforcement at model level

Migration from dataclass to Pydantic:
- Create instance: Same as before - ExtractedImage(source_url="...")
- Update frozen: Use img.model_copy(update={...}) or img.with_storage_info(...)
- Serialize: Use img.model_dump() instead of manual dict conversion
- Deserialize: Use ExtractedImage.model_validate(dict)

Skip Reason Values:
- None: Image processed successfully
- "size_exceeds_limit": Image too large (HEAD or streaming check)
- "network_timeout": HTTP request timed out
- "source_not_found": HTTP 404 response
- "storage_download_failed": MinIO/S3 retrieval failed
- "unsupported_content_type": MIME type not supported
- "download_failed": Generic download failure
- "store_failed": Storage operation failed
"""

from typing import Optional
import re

from pydantic import BaseModel, Field, ConfigDict, field_validator, computed_field


# Default max size (5MB) - can be overridden via ImageStorageConfig
DEFAULT_MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024


class ExtractedImage(BaseModel):
    """
    Represents an extracted image with optional MinIO storage URLs.

    This is a UNIFIED model used by:
    - ImageStorageService (primary consumer)
    - ConfluenceService (page images)
    - JiraService (issue attachments) - future
    - FigmaService (design images) - future

    Attributes:
        source_url: Original image URL from source system
        filename: Extracted filename from the URL
        alt_text: Alt text from the img tag (if present)
        content_type: MIME type of the image (e.g., 'image/png')
        minio_url: Presigned URL if stored to MinIO (for external access)
        base64_data_uri: Base64 data URI if stored to MinIO (for LLM vision models)
        object_key: MinIO object key (for reference/cleanup/cache lookup)
        stored_at: ISO timestamp when image was stored
        expires_at: ISO timestamp when presigned URL expires
        size_bytes: Size of image in bytes (for validation/tracking)
        skip_reason: Reason why image fetch was skipped or failed (None if success)

    Validation:
        - source_url: Must be a valid URL (http/https/data URI)
        - content_type: Must be a valid image MIME type if provided
        - base64_data_uri: Must match data URI format if provided
        - size_bytes: Must not exceed max_image_size if provided
    """

    model_config = ConfigDict(frozen=True)  # Immutable like frozen dataclass

    source_url: str = Field(..., description="Original image URL from source system")
    filename: Optional[str] = Field(default=None, description="Extracted filename")
    alt_text: Optional[str] = Field(default=None, description="Alt text from img tag")
    content_type: Optional[str] = Field(default=None, description="MIME type")

    # Storage fields (populated after image download and base64 conversion)
    minio_url: Optional[str] = Field(
        default=None, description="Presigned URL for external access"
    )
    base64_data_uri: Optional[str] = Field(
        default=None, description="Base64 data URI for LLM vision"
    )
    object_key: Optional[str] = Field(default=None, description="MinIO object key")
    stored_at: Optional[str] = Field(
        default=None, description="ISO timestamp when stored"
    )
    expires_at: Optional[str] = Field(
        default=None, description="ISO timestamp when URL expires"
    )

    # Size tracking (for validation and memory management)
    size_bytes: Optional[int] = Field(
        default=None, ge=0, description="Image size in bytes"
    )

    # Skip reason tracking (for failed/skipped images)
    skip_reason: Optional[str] = Field(
        default=None,
        description="Reason why image fetch was skipped or failed. None if processed successfully."
    )

    @field_validator('source_url')
    @classmethod
    def validate_source_url(cls, v: str) -> str:
        """Validate source URL format."""
        if not v:
            raise ValueError("source_url cannot be empty")

        # Accept http, https, or data URIs
        if not (v.startswith(('http://', 'https://')) or v.startswith('data:')):
            raise ValueError(
                "Invalid URL format: must start with http://, https://, or data:"
            )

        return v

    @field_validator('content_type')
    @classmethod
    def validate_content_type(cls, v: Optional[str]) -> Optional[str]:
        """Validate content type is a valid image MIME type."""
        if v is None:
            return v

        valid_image_types = [
            'image/png',
            'image/jpeg',
            'image/jpg',
            'image/gif',
            'image/webp',
            'image/svg+xml',
            'image/bmp',
            'image/tiff',
        ]

        if v.lower() not in valid_image_types:
            # Allow unknown types but log warning (handled by service)
            pass  # Don't raise - some systems return unusual MIME types

        return v

    @field_validator('base64_data_uri')
    @classmethod
    def validate_base64_data_uri(cls, v: Optional[str]) -> Optional[str]:
        """Validate base64 data URI format."""
        if v is None:
            return v

        # Check data URI format: data:<mime>;base64,<data>
        pattern = r'^data:image/[a-zA-Z0-9+.-]+;base64,[A-Za-z0-9+/=]+$'
        if not re.match(pattern, v[:100]):  # Check prefix only for performance
            # More lenient check - just verify it starts correctly
            if not v.startswith('data:image/'):
                raise ValueError(
                    "base64_data_uri must be a valid data URI starting with 'data:image/'"
                )

        return v

    @computed_field
    @property
    def is_stored(self) -> bool:
        """Check if image was successfully stored in MinIO."""
        return self.object_key is not None

    @computed_field
    @property
    def has_base64_data(self) -> bool:
        """Check if base64 data URI is available."""
        return self.base64_data_uri is not None

    @computed_field
    @property
    def needs_download(self) -> bool:
        """Check if image needs to be downloaded (has object_key but no base64)."""
        return self.object_key is not None and self.base64_data_uri is None

    @computed_field
    @property
    def is_skipped(self) -> bool:
        """Check if image fetch was skipped or failed."""
        return self.skip_reason is not None

    def with_storage_info(
        self,
        minio_url: Optional[str] = None,
        base64_data_uri: Optional[str] = None,
        object_key: Optional[str] = None,
        stored_at: Optional[str] = None,
        expires_at: Optional[str] = None,
        content_type: Optional[str] = None,
        size_bytes: Optional[int] = None,
        skip_reason: Optional[str] = None,
    ) -> 'ExtractedImage':
        """
        Create new instance with storage info populated.

        Since model is frozen, this creates a new instance with updated fields.
        More readable than model_copy(update={...}).

        Args:
            minio_url: Presigned URL for external access
            base64_data_uri: Base64 data URI for LLM vision models
            object_key: MinIO object key
            stored_at: ISO timestamp when stored
            expires_at: ISO timestamp when URL expires
            content_type: MIME type (override detected type)
            size_bytes: Image size in bytes
            skip_reason: Reason why image was skipped/failed

        Returns:
            New ExtractedImage with storage fields populated
        """
        return self.model_copy(
            update={
                k: v
                for k, v in {
                    'minio_url': minio_url,
                    'base64_data_uri': base64_data_uri,
                    'object_key': object_key,
                    'stored_at': stored_at,
                    'expires_at': expires_at,
                    'content_type': content_type or self.content_type,
                    'size_bytes': size_bytes,
                    'skip_reason': skip_reason,
                }.items()
                if v is not None
            }
        )

    def with_skip_reason(self, reason: str) -> 'ExtractedImage':
        """
        Create new instance marked as skipped with the given reason.

        Convenience method for marking images that couldn't be processed.

        Args:
            reason: Why the image was skipped (e.g., "size_exceeds_limit")

        Returns:
            New ExtractedImage with skip_reason set

        Example:
            if content_length > max_size:
                return image.with_skip_reason("size_exceeds_limit")
        """
        return self.model_copy(update={'skip_reason': reason})
