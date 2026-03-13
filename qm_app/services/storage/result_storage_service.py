"""
Shared Result Storage Service for Celery Task Results.

Generic service for storing large task results in MinIO.
Used by both GitHub and Jira Activity Summary APIs.

Usage:
    from qm_app.services.storage.result_storage_service import (
        SharedResultStorageService,
        ResultStorageConfig
    )
    
    config = ResultStorageConfig(
        bucket='jira-activity-results',
        ttl_days=7,
        presigned_url_expiry_hours=24
    )
    storage = SharedResultStorageService(config)
    
    stored_ref = storage.store_result_if_large(task_id, result_dict)

Design Reference:
    - qm_app/services/github_service/docs/github_activity_summary/08_SHARED_COMPONENTS_REFACTOR_PLAN.md
    - qm_app/services/jira_service/docs/jira_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md Section 1.3.2
    - qm_app/services/github_service/docs/github_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md
"""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Any, Optional

from qm_app.utils.logger import app_logger as logger


@dataclass
class ResultStorageConfig:
    """
    Configuration for storing task results in MinIO.

    This configuration controls the hybrid storage behavior where small results
    are returned inline and large results are stored in MinIO.

    Attributes:
        enabled: Whether MinIO storage is enabled (default: True)
        max_inline_size_kb: Maximum payload size in KB before storing in MinIO (default: 512)
        bucket: MinIO bucket name for result storage
        object_key_prefix: Prefix for object keys (e.g., 'github-activity-results')
        ttl_days: Days to retain stored results (bucket lifecycle)
        presigned_url_expiry_hours: Hours until presigned URL expires (max: 168 = 7 days)
    """
    enabled: bool = True
    max_inline_size_kb: int = 512
    bucket: str = 'task-results'
    object_key_prefix: str = 'results'
    ttl_days: int = 7
    presigned_url_expiry_hours: int = 24  # Max 168 hours (7 days) per MinIO constraint

    @classmethod
    def from_yaml_section(
        cls,
        storage_config: Dict[str, Any],
        prefix: str = 'results'
    ) -> 'ResultStorageConfig':
        """
        Load configuration from YAML config section.

        Args:
            storage_config: Dict from YAML config (e.g., config['result_storage'])
            prefix: Object key prefix for this service (e.g., 'github-activity-results')

        Returns:
            ResultStorageConfig instance

        Example:
            >>> yaml_section = {'enabled': True, 'bucket': 'my-bucket', 'max_inline_size_kb': 256}
            >>> config = ResultStorageConfig.from_yaml_section(yaml_section, 'github')
        """
        return cls(
            enabled=storage_config.get('enabled', True),
            max_inline_size_kb=storage_config.get('max_inline_size_kb', 512),
            bucket=storage_config.get('bucket', 'task-results'),
            ttl_days=storage_config.get('ttl_days', 7),
            presigned_url_expiry_hours=min(
                storage_config.get('presigned_url_expiry_hours', 24),
                168  # Cap at 7 days per MinIO constraint
            ),
            object_key_prefix=prefix
        )

    @classmethod
    def for_github(cls, config_service) -> 'ResultStorageConfig':
        """
        Factory for GitHub Activity Summary result storage.

        Args:
            config_service: ConfigurationService instance

        Returns:
            ResultStorageConfig configured for GitHub service
        """
        config = config_service.get_config('github_service')
        api_config = config.get('activity_summary_api', {})
        storage_config = api_config.get('result_storage', {})
        return cls.from_yaml_section(storage_config, 'github-activity-results')

    @classmethod
    def for_jira(cls, config_service) -> 'ResultStorageConfig':
        """
        Factory for Jira Activity Summary result storage.

        Args:
            config_service: ConfigurationService instance

        Returns:
            ResultStorageConfig configured for Jira service
        """
        config = config_service.get_config('jira_service')
        api_config = config.get('activity_summary_api', {})
        storage_config = api_config.get('result_storage', {})
        return cls.from_yaml_section(storage_config, 'jira-activity-results')


@dataclass
class StoredResultReference:
    """
    Reference to a Celery task result, either inline or stored in MinIO.

    This dataclass represents the hybrid storage approach where small results
    are stored inline (in Celery result backend) and large results are stored
    in MinIO with a presigned URL reference.

    Attributes:
        task_id: Celery task ID
        result_inline: True if result is inline, False if stored in MinIO
        result: Inline result dict (if result_inline=True)
        result_url: Presigned URL to retrieve result (if result_inline=False)
        stored_at: Timestamp when result was stored in MinIO
        expires_at: Timestamp when presigned URL expires
        payload_size_kb: Size of result payload in KB (for monitoring)
    """
    task_id: str
    result_inline: bool
    result: Optional[Dict[str, Any]] = None
    result_url: Optional[str] = None
    stored_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    payload_size_kb: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for Celery result storage.

        Returns:
            Dict suitable for Celery task return value
        """
        data: Dict[str, Any] = {
            'task_id': self.task_id,
            'result_inline': self.result_inline,
        }

        if self.result_inline:
            data['result'] = self.result
        else:
            data['result_url'] = self.result_url
            data['stored_at'] = self.stored_at.isoformat() if self.stored_at else None
            data['expires_at'] = self.expires_at.isoformat() if self.expires_at else None

        if self.payload_size_kb is not None:
            data['payload_size_kb'] = self.payload_size_kb

        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'StoredResultReference':
        """
        Create from dictionary (e.g., from Celery result).

        Args:
            data: Dict from Celery task result

        Returns:
            StoredResultReference instance
        """
        stored_at = data.get('stored_at')
        expires_at = data.get('expires_at')

        return cls(
            task_id=data['task_id'],
            result_inline=data['result_inline'],
            result=data.get('result'),
            result_url=data.get('result_url'),
            stored_at=datetime.fromisoformat(stored_at) if stored_at else None,
            expires_at=datetime.fromisoformat(expires_at) if expires_at else None,
            payload_size_kb=data.get('payload_size_kb')
        )


class SharedResultStorageService:
    """
    Shared service for storing large Celery task results in MinIO.

    Implements hybrid storage pattern:
    - Small results (≤ max_inline_size_kb) returned inline
    - Large results stored in MinIO with presigned URL reference
    """

    def __init__(self, config: ResultStorageConfig):
        """
        Initialize result storage service.

        Args:
            config: Storage configuration
        """
        self.config = config
        self._storage_service = None  # Lazy initialization

    @property
    def storage_service(self):
        """Lazy-load MinIO storage service."""
        if self._storage_service is None:
            from qm_app.services.storage import get_storage_service
            self._storage_service = get_storage_service(
                bucket_name=self.config.bucket,
                ttl_days=self.config.ttl_days
            )
        return self._storage_service

    def store_result_if_large(
        self,
        task_id: str,
        result_dict: Dict[str, Any]
    ) -> StoredResultReference:
        """
        Store result in MinIO if it exceeds size threshold.

        This is the main entry point for hybrid storage. Call this method
        with your Celery task result dict and it will:
        1. Serialize the result to JSON
        2. Check if size exceeds threshold
        3. If small: return inline reference
        4. If large: store in MinIO and return URL reference

        Args:
            task_id: Celery task ID (used as object key)
            result_dict: Result dictionary to store

        Returns:
            StoredResultReference with either inline result or MinIO URL

        Note:
            If MinIO storage fails, falls back to inline result with warning log.
        """
        # Serialize to JSON and check size
        json_result = json.dumps(result_dict, default=str)
        payload_size_kb = len(json_result.encode('utf-8')) / 1024

        # Return inline if storage disabled or under threshold
        if not self.config.enabled or payload_size_kb <= self.config.max_inline_size_kb:
            logger.debug(
                f"Task {task_id}: Returning inline result ({payload_size_kb:.1f} KB <= {self.config.max_inline_size_kb} KB threshold)"
            )
            return StoredResultReference(
                task_id=task_id,
                result_inline=True,
                result=result_dict,
                payload_size_kb=payload_size_kb
            )

        # Store in MinIO
        try:
            object_key = self._build_object_key(task_id)

            self.storage_service.save_file(
                object_key=object_key,
                file_data=json_result.encode('utf-8'),
                content_type='application/json',
                metadata={
                    'task_id': task_id,
                    'stored_at': datetime.utcnow().isoformat(),
                    'payload_size_kb': str(round(payload_size_kb, 2))
                }
            )

            # Generate presigned URL
            result_url = self.storage_service.get_presigned_url(
                object_key=object_key,
                expiry_hours=self.config.presigned_url_expiry_hours
            )

            stored_at = datetime.utcnow()
            expires_at = stored_at + timedelta(hours=self.config.presigned_url_expiry_hours)

            logger.info(
                f"Task {task_id}: Large result stored in MinIO "
                f"({payload_size_kb:.1f} KB > {self.config.max_inline_size_kb} KB threshold), "
                f"URL expires at {expires_at.isoformat()}"
            )

            return StoredResultReference(
                task_id=task_id,
                result_inline=False,
                result_url=result_url,
                stored_at=stored_at,
                expires_at=expires_at,
                payload_size_kb=payload_size_kb
            )
        except Exception as e:
            # Fallback to inline on storage failure
            logger.warning(
                f"Task {task_id}: MinIO upload failed, falling back to inline result. "
                f"Error: {e}"
            )
            return StoredResultReference(
                task_id=task_id,
                result_inline=True,
                result=result_dict,
                payload_size_kb=payload_size_kb
            )

    def retrieve_result(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve result from MinIO by task ID.

        Args:
            task_id: Celery task ID

        Returns:
            Result dictionary or None if not found
        """
        try:
            object_key = self._build_object_key(task_id)
            file_data = self.storage_service.get_file(object_key)

            if file_data is None:
                logger.warning(f"Task {task_id}: Result not found in MinIO")
                return None

            return json.loads(file_data.decode('utf-8'))

        except Exception as e:
            logger.error(f"Task {task_id}: Failed to retrieve result from MinIO. Error: {e}")
            return None

    def _build_object_key(self, task_id: str) -> str:
        """
        Build MinIO object key for task result.

        Uses date-based prefix for easier bucket management and cleanup.

        Args:
            task_id: Celery task ID

        Returns:
            Object key string (e.g., 'github-activity-results/2026/01/14/task-123.json')
        """
        date_prefix = datetime.utcnow().strftime('%Y/%m/%d')
        return f"{self.config.object_key_prefix}/{date_prefix}/{task_id}.json"


# Factory functions for common service configurations
def get_github_result_storage(config_service=None) -> SharedResultStorageService:
    """
    Get result storage service configured for GitHub Activity Summary.

    Args:
        config_service: Optional ConfigurationService (uses default if None)

    Returns:
        SharedResultStorageService for GitHub results
    """
    if config_service is None:
        from qm_app.services.configuration_service import ConfigurationService
        config_service = ConfigurationService()

    config = ResultStorageConfig.for_github(config_service)
    return SharedResultStorageService(config)


def get_jira_result_storage(config_service=None) -> SharedResultStorageService:
    """
    Get result storage service configured for Jira Activity Summary.

    Args:
        config_service: Optional ConfigurationService (uses default if None)

    Returns:
        SharedResultStorageService for Jira results
    """
    if config_service is None:
        from qm_app.services.configuration_service import ConfigurationService
        config_service = ConfigurationService()

    config = ResultStorageConfig.for_jira(config_service)
    return SharedResultStorageService(config)
