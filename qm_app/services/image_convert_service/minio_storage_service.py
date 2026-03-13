from minio import Minio
from minio.error import S3Error
from minio.lifecycleconfig import LifecycleConfig, Rule, Expiration
from datetime import timedelta
from typing import Optional, Dict, List
import io
from django.conf import settings
from qm_app.utils.logger import app_logger as logger


class MinIOStorageService:
    """
    Generic MinIO S3-compatible storage service for file management

    Features:
    - Automatic bucket creation and lifecycle management
    - Presigned URL generation for secure access
    - Flexible object key generation
    - Support for any file type (images, documents, etc.)
    - Automatic cleanup after TTL expiration
    - Batch operations support
    """

    def __init__(
        self,
        endpoint: Optional[str] = None,
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None,
        bucket_name: Optional[str] = None,
        ttl_days: Optional[int] = None,
        secure: Optional[bool] = None
    ):
        """
        Initialize MinIO storage service

        Configuration priority:
        1. Explicit parameters passed to __init__
        2. Django settings (MINIO_*)
        3. Default values

        Args:
            endpoint: MinIO server endpoint (default: from settings.MINIO_ENDPOINT)
            access_key: MinIO access key (default: from settings.MINIO_ACCESS_KEY)
            secret_key: MinIO secret key (default: from settings.MINIO_SECRET_KEY)
            bucket_name: S3 bucket name (default: from settings.MINIO_BUCKET_NAME)
            ttl_days: Days before files are auto-deleted (default: from settings.MINIO_TTL_DAYS)
            secure: Use HTTPS for connections (default: from settings.MINIO_SECURE)
        """
        # Load from Django settings with fallback defaults
        self.endpoint = endpoint or getattr(settings, 'MINIO_ENDPOINT', 'minio:9000')
        self.access_key = access_key or getattr(settings, 'MINIO_ACCESS_KEY', 'minioadmin')
        self.secret_key = secret_key or getattr(settings, 'MINIO_SECRET_KEY', 'minioadmin')
        self.bucket_name = bucket_name or getattr(settings, 'MINIO_BUCKET_NAME', 'qanalyst-storage')
        self.ttl_days = ttl_days if ttl_days is not None else getattr(settings, 'MINIO_TTL_DAYS', 7)
        self.secure = secure if secure is not None else getattr(settings, 'MINIO_SECURE', False)

        # Initialize MinIO client
        self.client = Minio(
            self.endpoint,
            access_key=self.access_key,
            secret_key=self.secret_key,
            secure=self.secure
        )

        # Ensure bucket exists with lifecycle policy
        self._ensure_bucket_with_lifecycle()

        logger.info(
            f"MinIOStorageService initialized: endpoint={self.endpoint}, "
            f"bucket={self.bucket_name}, ttl={self.ttl_days} days"
        )

    def _ensure_bucket_with_lifecycle(self):
        """Create bucket if it doesn't exist and set lifecycle policy"""
        try:
            # Check if bucket exists
            if not self.client.bucket_exists(self.bucket_name):
                logger.info(f"Creating bucket: {self.bucket_name}")
                self.client.make_bucket(self.bucket_name)

            # Set lifecycle policy for automatic cleanup (if TTL > 0)
            if self.ttl_days > 0:
                lifecycle_config = LifecycleConfig(
                    [
                        Rule(
                            rule_id="auto-delete-old-files",
                            status="Enabled",
                            expiration=Expiration(days=self.ttl_days)
                        )
                    ]
                )

                self.client.set_bucket_lifecycle(self.bucket_name, lifecycle_config)
                logger.info(f"Lifecycle policy set: auto-delete after {self.ttl_days} days")

        except S3Error as e:
            logger.error(f"Failed to setup bucket: {e}")
            raise

    def save_file(
        self,
        object_key: str,
        file_data: bytes,
        content_type: str = 'application/octet-stream',
        metadata: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Save file to MinIO and return object key

        Args:
            object_key: S3 object key (path) for the file
            file_data: Raw file bytes
            content_type: MIME type of the file (default: application/octet-stream)
            metadata: Optional metadata dict to attach to the object

        Returns:
            S3 object key for the uploaded file

        Raises:
            S3Error: If upload fails
        """
        try:
            # Upload file to MinIO
            self.client.put_object(
                bucket_name=self.bucket_name,
                object_name=object_key,
                data=io.BytesIO(file_data),
                length=len(file_data),
                content_type=content_type,
                metadata=metadata or {}
            )

            logger.info(
                f"Uploaded file to MinIO: {object_key} "
                f"({len(file_data)} bytes, type: {content_type})"
            )

            return object_key

        except S3Error as e:
            logger.error(f"Failed to upload file to MinIO: {e}")
            raise

    def get_file(self, object_key: str) -> Optional[bytes]:
        """
        Retrieve file from MinIO

        Args:
            object_key: S3 object key

        Returns:
            File bytes or None if not found
        """
        try:
            response = self.client.get_object(self.bucket_name, object_key)
            file_data = response.read()
            response.close()
            response.release_conn()

            logger.info(f"Retrieved file from MinIO: {object_key}")
            return file_data

        except S3Error as e:
            if e.code == 'NoSuchKey':
                logger.warning(f"File not found in MinIO: {object_key}")
                return None
            logger.error(f"Failed to retrieve file from MinIO: {e}")
            raise

    def get_presigned_url(
        self,
        object_key: str,
        expiry_hours: int = 24
    ) -> Optional[str]:
        """
        Generate presigned URL for file access

        Args:
            object_key: S3 object key
            expiry_hours: URL expiration time in hours

        Returns:
            Presigned URL or None if object doesn't exist
        """
        try:
            # Check if object exists
            self.client.stat_object(self.bucket_name, object_key)

            # Generate presigned URL
            url = self.client.presigned_get_object(
                bucket_name=self.bucket_name,
                object_name=object_key,
                expires=timedelta(hours=expiry_hours)
            )

            logger.info(
                f"Generated presigned URL for {object_key} "
                f"(expires in {expiry_hours}h)"
            )

            return url

        except S3Error as e:
            if e.code == 'NoSuchKey':
                logger.warning(f"Object not found for presigned URL: {object_key}")
                return None
            logger.error(f"Failed to generate presigned URL: {e}")
            raise

    def get_data_uri(
        self,
        object_key: str,
        content_type: str = None
    ) -> Optional[str]:
        """
        Fetch file from MinIO and return as data URI.

        Args:
            object_key: S3 object key
            content_type: MIME type (auto-detected if not provided)

        Returns:
            Data URI string or None if not found
        """
        import base64

        try:
            response = self.client.get_object(self.bucket_name, object_key)
            file_data = response.read()

            # Get content type from response or use provided/default
            detected_type = response.headers.get('Content-Type', 'image/png')
            mime_type = content_type or detected_type

            response.close()
            response.release_conn()

            # Encode as base64 data URI
            encoded = base64.b64encode(file_data).decode('utf-8')
            data_uri = f"data:{mime_type};base64,{encoded}"

            logger.info(f"Generated data URI for {object_key} ({len(file_data)} bytes)")
            return data_uri

        except S3Error as e:
            if e.code == 'NoSuchKey':
                logger.warning(f"Object not found for data URI: {object_key}")
                return None
            logger.error(f"Failed to generate data URI: {e}")
            raise

    def delete_file(self, object_key: str) -> bool:
        """
        Delete file from MinIO

        Args:
            object_key: S3 object key

        Returns:
            True if deleted successfully, False otherwise
        """
        try:
            self.client.remove_object(self.bucket_name, object_key)
            logger.info(f"Deleted file from MinIO: {object_key}")
            return True

        except S3Error as e:
            logger.error(f"Failed to delete file from MinIO: {e}")
            return False

    def delete_by_prefix(self, prefix: str) -> int:
        """
        Delete all files with a specific prefix

        Args:
            prefix: Object key prefix (e.g., 'visual-diff/TEST-001/')

        Returns:
            Number of files deleted
        """
        deleted_count = 0

        try:
            # List all objects with the prefix
            objects = self.client.list_objects(
                self.bucket_name,
                prefix=prefix,
                recursive=True
            )

            # Delete each object
            for obj in objects:
                if self.delete_file(obj.object_name):
                    deleted_count += 1

            logger.info(
                f"Deleted {deleted_count} files with prefix '{prefix}'"
            )

            return deleted_count

        except S3Error as e:
            logger.error(f"Failed to delete files by prefix: {e}")
            return deleted_count

    def list_files(self, prefix: str = '', recursive: bool = True) -> List[Dict[str, any]]:
        """
        List files in bucket with optional prefix filter

        Args:
            prefix: Object key prefix filter (default: '' = all files)
            recursive: List recursively (default: True)

        Returns:
            List of dicts with file info: {object_name, size, last_modified}
        """
        try:
            objects = self.client.list_objects(
                self.bucket_name,
                prefix=prefix,
                recursive=recursive
            )

            files = []
            for obj in objects:
                files.append({
                    'object_name': obj.object_name,
                    'size': obj.size,
                    'last_modified': obj.last_modified,
                    'etag': obj.etag
                })

            logger.info(f"Listed {len(files)} files with prefix '{prefix}'")
            return files

        except S3Error as e:
            logger.error(f"Failed to list files: {e}")
            return []

    def file_exists(self, object_key: str) -> bool:
        """
        Check if file exists in MinIO

        Args:
            object_key: S3 object key

        Returns:
            True if file exists, False otherwise
        """
        try:
            self.client.stat_object(self.bucket_name, object_key)
            return True
        except S3Error as e:
            if e.code == 'NoSuchKey':
                return False
            logger.error(f"Error checking file existence: {e}")
            raise

    @staticmethod
    def sanitize_path_component(component: str) -> str:
        """
        Sanitize a path component for use in object keys

        Args:
            component: Path component to sanitize

        Returns:
            Sanitized component safe for S3 object keys
        """
        # Replace problematic characters
        safe = component.replace('/', '_').replace('\\', '_').replace(' ', '_')
        # Remove any other potentially problematic characters
        safe = ''.join(c for c in safe if c.isalnum() or c in '-_.')
        return safe

    @staticmethod
    def build_object_key(*parts: str, extension: str = None) -> str:
        """
        Build an object key from path components

        Args:
            *parts: Path components (will be sanitized)
            extension: Optional file extension (e.g., 'png', 'json')

        Returns:
            Complete object key path

        Example:
            build_object_key('visual-diff', 'TEST-001', 'baseline', extension='png')
            # Returns: 'visual-diff/TEST-001/baseline.png'
        """
        sanitized_parts = [MinIOStorageService.sanitize_path_component(p) for p in parts if p]
        key = '/'.join(sanitized_parts)

        if extension:
            # Remove leading dot if present
            ext = extension.lstrip('.')
            key = f"{key}.{ext}"

        return key
