"""
Data models for Image Convert Service
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class ImageConversionResult:
    """
    Result of image conversion operation

    Attributes:
        data_uri: Base64 data URI (None if use_data_uri=False)
        presigned_url: MinIO presigned URL (None if MinIO disabled or not publicly accessible)
        minio_object_key: MinIO object key (None if MinIO disabled)
        success: Whether the conversion was successful
        error: Error message if conversion failed
    """
    data_uri: Optional[str] = None
    presigned_url: Optional[str] = None
    minio_object_key: Optional[str] = None
    success: bool = True
    error: Optional[str] = None

    @property
    def image_url(self) -> Optional[str]:
        """
        Get the best available image URL

        Priority: presigned_url > data_uri

        Returns:
            Presigned URL if available, otherwise data URI
        """
        return self.presigned_url or self.data_uri

    def get_image_url(self) -> Optional[str]:
        """
        Get the best available image URL (method version)

        This method is provided for compatibility. Use the image_url property
        for cleaner code.

        Priority: presigned_url > data_uri

        Returns:
            Presigned URL if available, otherwise data URI
        """
        return self.image_url

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            'data_uri': self.data_uri,
            'presigned_url': self.presigned_url,
            'minio_object_key': self.minio_object_key,
            'success': self.success,
            'error': self.error,
            'image_url': self.image_url
        }
