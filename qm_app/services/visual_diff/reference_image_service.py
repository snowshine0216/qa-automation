"""
Reference Image Upload Service for Feature Change Mode.

This service handles uploading reference images (mockups, design specs)
to MinIO storage for use in feature change analysis.
"""

import uuid
import base64
from typing import Optional, Tuple, List
from dataclasses import dataclass

from qm_app.services.storage import get_reference_image_storage
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService
from qm_app.utils.logger import app_logger as logger


@dataclass
class UploadResult:
    """Result of a reference image upload."""
    success: bool
    object_key: Optional[str] = None
    presigned_url: Optional[str] = None
    data_uri: Optional[str] = None
    error: Optional[str] = None


class ReferenceImageService:
    """
    Service for managing reference images in feature change mode.

    Reference images are uploaded to a dedicated MinIO bucket with
    longer TTL (30 days default) since they may be referenced by
    multiple analyses.

    Example:
        service = ReferenceImageService()

        # Upload from base64 data URI
        result = service.upload_from_data_uri(
            data_uri="data:image/png;base64,iVBORw0...",
            filename="mockup.png",
            session_id="abc123"
        )

        # Upload from file bytes
        result = service.upload_from_bytes(
            file_data=image_bytes,
            filename="design_spec.png",
            content_type="image/png",
            session_id="abc123"
        )
    """

    def __init__(
        self,
        bucket_name: Optional[str] = None,
        ttl_days: Optional[int] = None
    ):
        """
        Initialize reference image service.

        Args:
            bucket_name: MinIO bucket for reference images (deprecated, uses centralized config)
            ttl_days: Days to retain reference images (deprecated, uses centralized config)
        """
        # Use centralized storage service (bucket_name and ttl_days are now managed centrally)
        self.storage_service = get_reference_image_storage()

    def upload_from_data_uri(
        self,
        data_uri: str,
        filename: str,
        session_id: str
    ) -> UploadResult:
        """
        Upload a reference image from a data URI.

        Args:
            data_uri: Base64 data URI (data:image/png;base64,...)
            filename: Original filename
            session_id: Unique session/analysis ID for grouping

        Returns:
            UploadResult with presigned URL or error
        """
        try:
            # Parse data URI
            file_data, content_type = self._parse_data_uri(data_uri)

            return self.upload_from_bytes(
                file_data=file_data,
                filename=filename,
                content_type=content_type,
                session_id=session_id
            )

        except ValueError as e:
            logger.error(f"Invalid data URI: {e}")
            return UploadResult(success=False, error=str(e))
        except Exception as e:
            logger.error(f"Failed to upload from data URI: {e}")
            return UploadResult(success=False, error=str(e))

    def upload_from_bytes(
        self,
        file_data: bytes,
        filename: str,
        content_type: str,
        session_id: str
    ) -> UploadResult:
        """
        Upload a reference image from raw bytes.

        Args:
            file_data: Raw image bytes
            filename: Original filename
            content_type: MIME type
            session_id: Unique session/analysis ID

        Returns:
            UploadResult with presigned URL and data URI
        """
        try:
            # Build object key: reference/{session_id}/{uuid}_{filename}
            unique_id = str(uuid.uuid4())[:8]
            safe_filename = MinIOStorageService.sanitize_path_component(filename)
            object_key = MinIOStorageService.build_object_key(
                'reference',
                session_id,
                f"{unique_id}_{safe_filename}"
            )

            # Upload to MinIO
            self.storage_service.save_file(
                object_key=object_key,
                file_data=file_data,
                content_type=content_type,
                metadata={
                    'session_id': session_id,
                    'original_filename': filename
                }
            )

            # Generate presigned URL (capped at 7 days - MinIO's maximum)
            # Use 24 hours as default since TTL is now managed centrally
            expiry_hours = 24
            presigned_url = self.storage_service.get_presigned_url(
                object_key, expiry_hours=expiry_hours
            )

            # Generate data URI for vision API
            encoded = base64.b64encode(file_data).decode('utf-8')
            data_uri = f"data:{content_type};base64,{encoded}"

            logger.info(f"Uploaded reference image: {object_key}")

            return UploadResult(
                success=True,
                object_key=object_key,
                presigned_url=presigned_url,
                data_uri=data_uri
            )

        except Exception as e:
            logger.error(f"Failed to upload reference image: {e}")
            return UploadResult(success=False, error=str(e))

    def upload_multiple(
        self,
        files: List[Tuple[bytes, str, str]],
        session_id: str
    ) -> List[UploadResult]:
        """
        Upload multiple reference images.

        Args:
            files: List of (file_data, filename, content_type) tuples
            session_id: Unique session ID

        Returns:
            List of UploadResults
        """
        results = []
        for file_data, filename, content_type in files:
            result = self.upload_from_bytes(
                file_data=file_data,
                filename=filename,
                content_type=content_type,
                session_id=session_id
            )
            results.append(result)
        return results

    def delete_session_images(self, session_id: str) -> int:
        """
        Delete all reference images for a session.

        Args:
            session_id: Session ID to clean up

        Returns:
            Number of files deleted
        """
        prefix = f"reference/{session_id}/"
        return self.storage_service.delete_by_prefix(prefix)

    def _parse_data_uri(self, data_uri: str) -> Tuple[bytes, str]:
        """
        Parse a data URI into bytes and content type.

        Args:
            data_uri: Data URI string

        Returns:
            Tuple of (bytes, content_type)

        Raises:
            ValueError: If data URI is malformed
        """
        if not data_uri.startswith('data:'):
            raise ValueError("Invalid data URI: must start with 'data:'")

        # Format: data:[<mediatype>][;base64],<data>
        header, encoded = data_uri.split(',', 1)

        # Extract content type
        parts = header[5:].split(';')  # Remove 'data:' prefix
        content_type = parts[0] or 'application/octet-stream'

        # Check for base64 encoding
        is_base64 = 'base64' in parts

        if is_base64:
            file_data = base64.b64decode(encoded)
        else:
            file_data = encoded.encode('utf-8')

        return file_data, content_type
