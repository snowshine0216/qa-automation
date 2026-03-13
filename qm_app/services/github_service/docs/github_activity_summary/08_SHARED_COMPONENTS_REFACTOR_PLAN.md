# GitHub Activity Summary API - Shared Components Refactor Plan

## Overview

This document outlines the refactoring plan to extract shared components from the GitHub Activity Summary API implementation for reuse across services (GitHub, Jira, and future activity summary APIs). This refactor follows DRY principles and addresses findings from the TDD implementation review.

**Reference Documents:**
- `05_API_IMPLEMENTATION_TDD_PLAN.md` - Original TDD plan with shared component proposals
- `05_API_IMPLEMENTATION_REVIEW_FINDINGS.md` - Review findings driving this refactor
- Jira Activity Summary `05_API_IMPLEMENTATION_TDD_PLAN.md` - Sections 1.3.1 & 1.3.2 defining shared patterns

---

## Table of Contents

1. [Refactor Goals](#1-refactor-goals)
2. [Component 1: Shared API Utilities](#2-component-1-shared-api-utilities)
3. [Component 2: Shared Result Storage Service](#3-component-2-shared-result-storage-service)
4. [Test Cases](#4-test-cases)
5. [Migration Plan](#5-migration-plan)
6. [Implementation Checklist](#6-implementation-checklist)

---

## 1. Refactor Goals

### 1.1 Current State Problems

| Problem | Current Location | Impact |
|---------|------------------|--------|
| Duplicated Celery state mapping | `github_activity_views.py`, `jira_activity_views.py` | Code duplication, inconsistent behavior |
| Duplicated progress response building | View files for each service | Maintenance burden |
| Separate result storage implementations | `github_service/result_storage_service.py` | Duplicated MinIO logic |
| Service-specific storage configs | Each service has own dataclass | Configuration drift |

### 1.2 Target State

| Component | New Location | Benefits |
|-----------|--------------|----------|
| `map_celery_state()` | `qm_app/utils/api_utils.py` | Single source of truth for Celery→API state mapping |
| `build_progress_response()` | `qm_app/utils/api_utils.py` | Consistent progress response format |
| `SharedResultStorageService` | `qm_app/services/storage/result_storage_service.py` | Generic result storage for all services |
| `ResultStorageConfig` | `qm_app/services/storage/result_storage_service.py` | Centralized configuration dataclass |
| `StoredResultReference` | `qm_app/services/storage/result_storage_service.py` | Shared result reference model |

---

## 2. Component 1: Shared API Utilities

### 2.1 File Location

**File:** `qm_app/utils/api_utils.py`

### 2.2 Implementation

```python
"""
Shared API utility functions for async task endpoints.

These functions are reused across GitHub and Jira Activity Summary APIs
to ensure consistent behavior for Celery task polling and progress reporting.

Usage:
    from qm_app.utils.api_utils import map_celery_state, build_progress_response
    
    # In polling view
    status = map_celery_state(async_result.state)
    progress = build_progress_response(async_result.info)
"""

from typing import Dict, Any, Optional


# Default Celery state to API status mapping
# Can be extended per-service via custom_mappings parameter
DEFAULT_CELERY_STATE_MAPPING: Dict[str, str] = {
    'PENDING': 'PENDING',
    'STARTED': 'STARTED',
    'FETCHING': 'FETCHING',
    'SUMMARIZING': 'SUMMARIZING',
    'AGGREGATING': 'AGGREGATING',
    'PROGRESS': 'PROCESSING',
    'SUCCESS': 'COMPLETED',
    'FAILURE': 'FAILED',
    'REVOKED': 'CANCELLED',
    'TIMEOUT': 'TIMEOUT',
}


def map_celery_state(state: str, custom_mappings: Optional[Dict[str, str]] = None) -> str:
    """
    Map Celery task state to API response status.
    
    This function provides a consistent mapping from Celery's internal state strings
    to user-facing API status values. Services can extend the default mapping
    via the custom_mappings parameter.
    
    Args:
        state: Celery task state string (e.g., 'SUCCESS', 'FAILURE', 'FETCHING')
        custom_mappings: Optional additional state mappings to merge with defaults.
                        Custom mappings take precedence over defaults.
        
    Returns:
        Mapped API status string (e.g., 'COMPLETED', 'FAILED', 'FETCHING')
        
    Example:
        >>> map_celery_state('SUCCESS')
        'COMPLETED'
        >>> map_celery_state('MY_CUSTOM_STATE', {'MY_CUSTOM_STATE': 'CUSTOM'})
        'CUSTOM'
        >>> map_celery_state('UNKNOWN_STATE')
        'UNKNOWN_STATE'  # Passthrough for unknown states
    """
    mapping = DEFAULT_CELERY_STATE_MAPPING.copy()
    if custom_mappings:
        mapping.update(custom_mappings)
    return mapping.get(state, state)


def build_progress_response(info: Any) -> Dict[str, Any]:
    """
    Build progress response dict from Celery task info.
    
    Normalizes the task's meta/info payload into a consistent structure
    suitable for API responses. Handles both dict-based info and fallback
    for string/exception info.
    
    Args:
        info: Celery task info (typically a dict from update_state meta,
              but could be a string or exception in error cases)
        
    Returns:
        Progress dictionary with consistent structure:
        {
            'percent': float,          # Progress percentage (0-100)
            'current_user': str|None,  # User currently being processed
            'current_user_index': int|None,
            'total_users': int|None,
            'current_batch': int|None,  # For batch processing
            'total_batches': int|None,
            'message': str|None,        # Human-readable status message
        }
        
    Example:
        >>> build_progress_response({'progress_percent': 50, 'message': 'Processing...'})
        {'percent': 50, 'current_user': None, ..., 'message': 'Processing...'}
        >>> build_progress_response("Simple message")
        {'percent': 0, 'message': 'Simple message', ...}
    """
    if not isinstance(info, dict):
        return {
            'percent': 0,
            'current_user': None,
            'current_user_index': None,
            'total_users': None,
            'current_batch': None,
            'total_batches': None,
            'message': str(info) if info else None,
        }
    
    return {
        'percent': info.get('progress_percent', 0),
        'current_user': info.get('current_user'),
        'current_user_index': info.get('current_user_index'),
        'total_users': info.get('total_users'),
        'current_batch': info.get('current_batch'),
        'total_batches': info.get('total_batches'),
        'message': info.get('message'),
    }


def build_task_response(
    task_id: str,
    state: str,
    info: Any = None,
    result: Any = None,
    success: bool = True,
    custom_state_mappings: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Build a complete task status response for polling endpoints.
    
    This is a higher-level utility that combines state mapping and progress
    building into a single consistent response structure.
    
    Args:
        task_id: Celery task ID
        state: Celery task state
        info: Celery task info/meta (for progress states)
        result: Celery task result (for SUCCESS state)
        success: Whether the overall operation succeeded
        custom_state_mappings: Optional custom state mappings
        
    Returns:
        Complete response dict ready for JSON serialization
    """
    response: Dict[str, Any] = {
        'success': success,
        'task_id': task_id,
        'status': map_celery_state(state, custom_state_mappings),
    }
    
    # Add progress for in-progress states
    if state in ['STARTED', 'FETCHING', 'SUMMARIZING', 'AGGREGATING', 'PROGRESS', 'PENDING']:
        if info:
            response['progress'] = build_progress_response(info)
    
    # Add result for completed states
    elif state == 'SUCCESS':
        if result:
            # Handle hybrid storage: check if result is a reference or inline
            if isinstance(result, dict):
                if result.get('result_inline', True):
                    response['result'] = result.get('result', result)
                else:
                    response['result_url'] = result.get('result_url')
                    response['result_inline'] = False
                    if result.get('expires_at'):
                        response['expires_at'] = result['expires_at']
            else:
                response['result'] = result
        response['progress'] = {'percent': 100, 'message': 'Completed'}
    
    # Add error for failed states
    elif state == 'FAILURE':
        response['success'] = False
        if info:
            if isinstance(info, dict):
                response['error'] = info.get('error', str(info))
                response['progress'] = build_progress_response(info)
            else:
                response['error'] = str(info)
    
    # Handle timeout state
    elif state == 'TIMEOUT':
        response['success'] = False
        response['error'] = 'Task timed out'
        if info:
            response['progress'] = build_progress_response(info)
    
    return response
```

### 2.3 Usage Example

```python
# File: qm_app/views/github_activity_views/github_activity_views.py

from qm_app.utils.api_utils import map_celery_state, build_progress_response, build_task_response

@api_view(['GET'])
def get_github_activity_summary_status(request, task_id):
    """Poll for task status and results."""
    result = AsyncResult(task_id)
    
    # Option 1: Use build_task_response for complete response
    response = build_task_response(
        task_id=task_id,
        state=result.state,
        info=result.info,
        result=result.result
    )
    return JsonResponse(response)
    
    # Option 2: Build manually with utilities
    # status = map_celery_state(result.state)
    # progress = build_progress_response(result.info)
    # ...
```

---

## 3. Component 2: Shared Result Storage Service

### 3.1 File Location

**File:** `qm_app/services/storage/result_storage_service.py`

### 3.2 Implementation

```python
"""
Shared Result Storage Service for Celery Task Results.

Generic service for storing large task results in MinIO.
Used by both GitHub and Jira Activity Summary APIs.

This module implements the Hybrid Result Storage pattern:
- Small results (≤ max_inline_size_kb): Returned inline in Celery result
- Large results (> max_inline_size_kb): Stored in MinIO with presigned URL reference

Usage:
    from qm_app.services.storage.result_storage_service import (
        SharedResultStorageService,
        ResultStorageConfig,
        StoredResultReference
    )
    
    # Create config for your service
    config = ResultStorageConfig(
        bucket='github-activity-results',
        object_key_prefix='activity-results',
        ttl_days=7,
        presigned_url_expiry_hours=24
    )
    
    # Initialize storage service
    storage = SharedResultStorageService(config)
    
    # Store result (auto-detects if MinIO storage is needed)
    stored_ref = storage.store_result_if_large(task_id, result_dict)
    
    # Return stored_ref.to_dict() as Celery task result
"""

import json
from dataclasses import dataclass, field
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
    
    Thread-safe: Storage service is lazily initialized and cached.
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
        """
        Lazy-load MinIO storage service.
        
        Returns:
            MinIOStorageService instance
        """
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
        from from qm_app.services.configuration_service import ConfigurationService import ConfigurationService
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
        from from qm_app.services.configuration_service import ConfigurationService import ConfigurationService
        config_service = ConfigurationService()
    
    config = ResultStorageConfig.for_jira(config_service)
    return SharedResultStorageService(config)
```

### 3.3 Usage Example

```python
# File: qm_app/tasks/github_activity_tasks.py

from qm_app.services.storage.result_storage_service import get_github_result_storage

@shared_task(bind=True, name='github.summarize_activity')
def summarize_github_activity_task(self, request_dict: dict) -> dict:
    # ... process activity ...
    
    result_dict = response.to_dict()
    
    # Store result (handles large payload storage automatically)
    storage = get_github_result_storage()
    stored_ref = storage.store_result_if_large(
        task_id=self.request.id,
        result_dict=result_dict
    )
    
    return stored_ref.to_dict()
```

---

## 4. Test Cases

### 4.1 API Utilities Tests

**File:** `qm_app/utils/tests/test_api_utils.py`

```python
"""
TDD Test Cases for Shared API Utilities.

Run: python -m pytest qm_app/utils/tests/test_api_utils.py -v
"""

import pytest
from qm_app.utils.api_utils import (
    map_celery_state,
    build_progress_response,
    build_task_response,
    DEFAULT_CELERY_STATE_MAPPING
)


class TestMapCeleryState:
    """Test cases for map_celery_state function."""
    
    # === Happy Path Tests ===
    
    def test_success_maps_to_completed(self):
        """Test SUCCESS state maps to COMPLETED."""
        assert map_celery_state('SUCCESS') == 'COMPLETED'
    
    def test_failure_maps_to_failed(self):
        """Test FAILURE state maps to FAILED."""
        assert map_celery_state('FAILURE') == 'FAILED'
    
    def test_pending_maps_to_pending(self):
        """Test PENDING state passes through."""
        assert map_celery_state('PENDING') == 'PENDING'
    
    def test_custom_states_pass_through(self):
        """Test FETCHING, SUMMARIZING custom states pass through."""
        assert map_celery_state('FETCHING') == 'FETCHING'
        assert map_celery_state('SUMMARIZING') == 'SUMMARIZING'
        assert map_celery_state('AGGREGATING') == 'AGGREGATING'
    
    def test_progress_maps_to_processing(self):
        """Test PROGRESS state maps to PROCESSING."""
        assert map_celery_state('PROGRESS') == 'PROCESSING'
    
    def test_timeout_maps_to_timeout(self):
        """Test TIMEOUT state maps to TIMEOUT."""
        assert map_celery_state('TIMEOUT') == 'TIMEOUT'
    
    def test_revoked_maps_to_cancelled(self):
        """Test REVOKED state maps to CANCELLED."""
        assert map_celery_state('REVOKED') == 'CANCELLED'
    
    # === Custom Mapping Tests ===
    
    def test_custom_mapping_overrides_default(self):
        """Test custom_mappings parameter overrides defaults."""
        custom = {'SUCCESS': 'DONE', 'MY_STATE': 'CUSTOM'}
        assert map_celery_state('SUCCESS', custom) == 'DONE'
        assert map_celery_state('MY_STATE', custom) == 'CUSTOM'
    
    def test_custom_mapping_preserves_unaffected_defaults(self):
        """Test custom mapping doesn't affect unmapped defaults."""
        custom = {'MY_STATE': 'CUSTOM'}
        assert map_celery_state('SUCCESS', custom) == 'COMPLETED'
        assert map_celery_state('FAILURE', custom) == 'FAILED'
    
    # === Edge Cases ===
    
    def test_unknown_state_passthrough(self):
        """Test unknown state passes through unchanged."""
        assert map_celery_state('UNKNOWN_STATE') == 'UNKNOWN_STATE'
        assert map_celery_state('CUSTOM_123') == 'CUSTOM_123'
    
    def test_empty_custom_mapping(self):
        """Test empty custom_mappings dict works."""
        assert map_celery_state('SUCCESS', {}) == 'COMPLETED'
    
    def test_none_custom_mapping(self):
        """Test None custom_mappings works."""
        assert map_celery_state('SUCCESS', None) == 'COMPLETED'


class TestBuildProgressResponse:
    """Test cases for build_progress_response function."""
    
    # === Happy Path Tests ===
    
    def test_full_info_dict(self):
        """Test progress response with all fields populated."""
        info = {
            'progress_percent': 75.5,
            'current_user': 'user@example.com',
            'current_user_index': 3,
            'total_users': 5,
            'current_batch': 2,
            'total_batches': 4,
            'message': 'Processing user 3 of 5'
        }
        result = build_progress_response(info)
        
        assert result['percent'] == 75.5
        assert result['current_user'] == 'user@example.com'
        assert result['current_user_index'] == 3
        assert result['total_users'] == 5
        assert result['current_batch'] == 2
        assert result['total_batches'] == 4
        assert result['message'] == 'Processing user 3 of 5'
    
    def test_minimal_info_dict(self):
        """Test progress response with minimal fields."""
        info = {'progress_percent': 50, 'message': 'Working...'}
        result = build_progress_response(info)
        
        assert result['percent'] == 50
        assert result['message'] == 'Working...'
        assert result['current_user'] is None
    
    def test_empty_dict(self):
        """Test progress response with empty dict."""
        result = build_progress_response({})
        
        assert result['percent'] == 0
        assert result['current_user'] is None
        assert result['message'] is None
    
    # === Non-Dict Input Tests ===
    
    def test_string_info(self):
        """Test progress response for string info."""
        result = build_progress_response("Simple status message")
        
        assert result['percent'] == 0
        assert result['message'] == 'Simple status message'
    
    def test_none_info(self):
        """Test progress response for None info."""
        result = build_progress_response(None)
        
        assert result['percent'] == 0
        assert result['message'] is None
    
    def test_exception_info(self):
        """Test progress response for exception as info."""
        exc = Exception("Task failed unexpectedly")
        result = build_progress_response(exc)
        
        assert result['percent'] == 0
        assert 'Task failed unexpectedly' in result['message']


class TestBuildTaskResponse:
    """Test cases for build_task_response function."""
    
    def test_success_with_inline_result(self):
        """Test completed task with inline result."""
        result = build_task_response(
            task_id='task-123',
            state='SUCCESS',
            result={'result_inline': True, 'result': {'data': 'value'}}
        )
        
        assert result['success'] is True
        assert result['status'] == 'COMPLETED'
        assert result['result'] == {'data': 'value'}
        assert result['progress']['percent'] == 100
    
    def test_success_with_minio_result(self):
        """Test completed task with MinIO URL result."""
        result = build_task_response(
            task_id='task-456',
            state='SUCCESS',
            result={
                'result_inline': False,
                'result_url': 'https://minio.example.com/result.json',
                'expires_at': '2026-01-15T00:00:00Z'
            }
        )
        
        assert result['success'] is True
        assert result['status'] == 'COMPLETED'
        assert result['result_url'] == 'https://minio.example.com/result.json'
        assert result['result_inline'] is False
        assert result['expires_at'] == '2026-01-15T00:00:00Z'
    
    def test_in_progress_state(self):
        """Test in-progress state returns progress."""
        result = build_task_response(
            task_id='task-789',
            state='FETCHING',
            info={'progress_percent': 50, 'message': 'Fetching...'}
        )
        
        assert result['success'] is True
        assert result['status'] == 'FETCHING'
        assert result['progress']['percent'] == 50
    
    def test_failure_state(self):
        """Test failed state returns error."""
        result = build_task_response(
            task_id='task-fail',
            state='FAILURE',
            info={'error': 'API rate limit exceeded'}
        )
        
        assert result['success'] is False
        assert result['status'] == 'FAILED'
        assert result['error'] == 'API rate limit exceeded'
    
    def test_timeout_state(self):
        """Test timeout state."""
        result = build_task_response(
            task_id='task-timeout',
            state='TIMEOUT',
            info={'progress_percent': 75}
        )
        
        assert result['success'] is False
        assert result['status'] == 'TIMEOUT'
        assert result['error'] == 'Task timed out'
```

### 4.2 Result Storage Service Tests

**File:** `qm_app/services/storage/tests/test_result_storage_service.py`

```python
"""
TDD Test Cases for Shared Result Storage Service.

Run: python -m pytest qm_app/services/storage/tests/test_result_storage_service.py -v
"""

import pytest
import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from qm_app.services.storage.result_storage_service import (
    ResultStorageConfig,
    StoredResultReference,
    SharedResultStorageService,
)


class TestResultStorageConfig:
    """Test cases for ResultStorageConfig dataclass."""
    
    def test_default_values(self):
        """Test default configuration values."""
        config = ResultStorageConfig()
        
        assert config.enabled is True
        assert config.max_inline_size_kb == 512
        assert config.bucket == 'task-results'
        assert config.object_key_prefix == 'results'
        assert config.ttl_days == 7
        assert config.presigned_url_expiry_hours == 24
    
    def test_from_yaml_section(self):
        """Test loading from YAML config section."""
        yaml_config = {
            'enabled': True,
            'max_inline_size_kb': 256,
            'bucket': 'custom-bucket',
            'ttl_days': 14,
            'presigned_url_expiry_hours': 48
        }
        config = ResultStorageConfig.from_yaml_section(yaml_config, 'my-prefix')
        
        assert config.max_inline_size_kb == 256
        assert config.bucket == 'custom-bucket'
        assert config.object_key_prefix == 'my-prefix'
        assert config.ttl_days == 14
        assert config.presigned_url_expiry_hours == 48
    
    def test_presigned_url_expiry_capped_at_168_hours(self):
        """Test presigned URL expiry is capped at 168 hours (7 days)."""
        yaml_config = {'presigned_url_expiry_hours': 500}  # Exceeds limit
        config = ResultStorageConfig.from_yaml_section(yaml_config, 'test')
        
        assert config.presigned_url_expiry_hours == 168  # Capped at 7 days
    
    @patch('qm_app.services.storage.result_storage_service.ConfigurationService')
    def test_for_github_factory(self, mock_config_service):
        """Test for_github factory method."""
        mock_config_service.return_value.get_config.return_value = {
            'activity_summary_api': {
                'result_storage': {
                    'bucket': 'github-results',
                    'max_inline_size_kb': 512
                }
            }
        }
        config = ResultStorageConfig.for_github(mock_config_service.return_value)
        
        assert config.bucket == 'github-results'
        assert 'github' in config.object_key_prefix


class TestStoredResultReference:
    """Test cases for StoredResultReference dataclass."""
    
    def test_to_dict_inline_result(self):
        """Test to_dict for inline results."""
        ref = StoredResultReference(
            task_id='task-123',
            result_inline=True,
            result={'success': True, 'data': 'value'},
            payload_size_kb=1.5
        )
        result = ref.to_dict()
        
        assert result['task_id'] == 'task-123'
        assert result['result_inline'] is True
        assert result['result'] == {'success': True, 'data': 'value'}
        assert 'result_url' not in result
        assert result['payload_size_kb'] == 1.5
    
    def test_to_dict_minio_result(self):
        """Test to_dict for MinIO-stored results."""
        stored_at = datetime(2026, 1, 14, 10, 0, 0)
        expires_at = datetime(2026, 1, 15, 10, 0, 0)
        
        ref = StoredResultReference(
            task_id='task-456',
            result_inline=False,
            result_url='https://minio.example.com/result.json',
            stored_at=stored_at,
            expires_at=expires_at,
            payload_size_kb=1024.5
        )
        result = ref.to_dict()
        
        assert result['task_id'] == 'task-456'
        assert result['result_inline'] is False
        assert result['result_url'] == 'https://minio.example.com/result.json'
        assert result['stored_at'] == '2026-01-14T10:00:00'
        assert result['expires_at'] == '2026-01-15T10:00:00'
        assert 'result' not in result
    
    def test_from_dict_roundtrip(self):
        """Test from_dict recreates equivalent object."""
        original = StoredResultReference(
            task_id='task-789',
            result_inline=True,
            result={'key': 'value'},
            payload_size_kb=0.5
        )
        recreated = StoredResultReference.from_dict(original.to_dict())
        
        assert recreated.task_id == original.task_id
        assert recreated.result_inline == original.result_inline
        assert recreated.result == original.result


class TestSharedResultStorageService:
    """Test cases for SharedResultStorageService."""
    
    @pytest.fixture
    def small_config(self):
        """Configuration with 1KB threshold for testing."""
        return ResultStorageConfig(
            enabled=True,
            max_inline_size_kb=1,  # 1KB threshold
            bucket='test-bucket',
            object_key_prefix='test-results',
            presigned_url_expiry_hours=24
        )
    
    @pytest.fixture
    def mock_storage(self):
        """Mock MinIO storage service."""
        mock = MagicMock()
        mock.save_file.return_value = None
        mock.get_presigned_url.return_value = 'https://minio.test/result.json'
        mock.get_file.return_value = b'{"success": true}'
        return mock
    
    # === Happy Path Tests ===
    
    def test_small_payload_returns_inline(self, small_config, mock_storage):
        """Test small payload is returned inline without MinIO storage."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage
        
        small_result = {'success': True}  # Under 1KB
        stored_ref = service.store_result_if_large('task-small', small_result)
        
        assert stored_ref.result_inline is True
        assert stored_ref.result == small_result
        assert stored_ref.result_url is None
        mock_storage.save_file.assert_not_called()
    
    def test_large_payload_stored_in_minio(self, small_config, mock_storage):
        """Test large payload is stored in MinIO with URL reference."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage
        
        large_result = {'data': 'x' * 2000}  # Over 1KB
        stored_ref = service.store_result_if_large('task-large', large_result)
        
        assert stored_ref.result_inline is False
        assert stored_ref.result_url == 'https://minio.test/result.json'
        assert stored_ref.result is None
        mock_storage.save_file.assert_called_once()
        mock_storage.get_presigned_url.assert_called_once()
    
    def test_retrieve_result_success(self, small_config, mock_storage):
        """Test retrieving stored result from MinIO."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage
        
        result = service.retrieve_result('task-123')
        
        assert result is not None
        assert result['success'] is True
    
    # === Negative Path Tests ===
    
    def test_retrieve_nonexistent_returns_none(self, small_config, mock_storage):
        """Test retrieving non-existent result returns None."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage
        mock_storage.get_file.return_value = None
        
        result = service.retrieve_result('nonexistent-task')
        
        assert result is None
    
    def test_disabled_storage_always_returns_inline(self, mock_storage):
        """Test disabled storage always returns inline result."""
        config = ResultStorageConfig(enabled=False, max_inline_size_kb=0)
        service = SharedResultStorageService(config)
        service._storage_service = mock_storage
        
        large_result = {'data': 'x' * 10000}
        stored_ref = service.store_result_if_large('task-disabled', large_result)
        
        assert stored_ref.result_inline is True
        mock_storage.save_file.assert_not_called()
    
    def test_minio_failure_falls_back_to_inline(self, small_config, mock_storage):
        """Test MinIO failure falls back to inline result."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage
        mock_storage.save_file.side_effect = Exception("MinIO connection failed")
        
        large_result = {'data': 'x' * 2000}
        stored_ref = service.store_result_if_large('task-fallback', large_result)
        
        assert stored_ref.result_inline is True
        assert stored_ref.result == large_result
    
    # === Edge Cases ===
    
    def test_exactly_at_threshold_returns_inline(self, small_config, mock_storage):
        """Test payload exactly at threshold is returned inline (<=)."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage
        
        # Create payload at exactly threshold
        threshold_result = {'d': 'x' * 1000}  # Approximately 1KB
        stored_ref = service.store_result_if_large('task-threshold', threshold_result)
        
        # Should be inline since it's <= threshold
        if stored_ref.payload_size_kb <= 1.0:
            assert stored_ref.result_inline is True
    
    def test_object_key_includes_date_prefix(self, small_config):
        """Test object key includes date prefix for organization."""
        service = SharedResultStorageService(small_config)
        object_key = service._build_object_key('task-123')
        
        today = datetime.utcnow().strftime('%Y/%m/%d')
        assert today in object_key
        assert 'task-123' in object_key
        assert object_key.endswith('.json')
        assert object_key.startswith(small_config.object_key_prefix)
    
    def test_payload_size_tracked(self, small_config, mock_storage):
        """Test payload size is tracked in reference."""
        service = SharedResultStorageService(small_config)
        service._storage_service = mock_storage
        
        result = {'data': 'test'}
        stored_ref = service.store_result_if_large('task-size', result)
        
        assert stored_ref.payload_size_kb is not None
        assert stored_ref.payload_size_kb > 0
```

---

## 5. Migration Plan

### 5.1 GitHub API Migration Steps

1. **Create shared modules:**
   - Create `qm_app/utils/api_utils.py`
   - Create `qm_app/services/storage/result_storage_service.py`

2. **Update GitHub API views:**
   ```python
   # Before (in github_activity_views.py)
   def _map_celery_state(state: str) -> str:
       mapping = {...}  # Duplicated logic
       return mapping.get(state, state)
   
   # After
   from qm_app.utils.api_utils import map_celery_state, build_task_response
   ```

3. **Update GitHub result storage:**
   ```python
   # Before (in result_storage_service.py - GitHub specific)
   class GitHubResultStorageService: ...
   
   # After
   from qm_app.services.storage.result_storage_service import (
       SharedResultStorageService,
       get_github_result_storage
   )
   ```

4. **Deprecate old modules:**
   - Mark `qm_app/services/github_service/result_storage_service.py` as deprecated
   - Add deprecation warning with migration guide

### 5.2 Jira API Migration Steps

1. **Update Jira API views:**
   - Import from `qm_app.utils.api_utils`
   - Use `build_task_response()` for consistent responses

2. **Update Jira result storage:**
   - Use `get_jira_result_storage()` factory

3. **Remove duplicated code:**
   - Delete service-specific storage implementations

### 5.3 Backward Compatibility

- Old import paths will work for 1 release cycle
- Deprecation warnings logged when using old paths
- Documentation updated with migration examples

---

## 6. Implementation Checklist

### Phase 1: Create Shared Modules

- [ ] Create `qm_app/utils/api_utils.py` with:
  - [ ] `map_celery_state()` function
  - [ ] `build_progress_response()` function
  - [ ] `build_task_response()` function
  - [ ] `DEFAULT_CELERY_STATE_MAPPING` constant

- [ ] Create `qm_app/utils/tests/__init__.py` if not exists
- [ ] Create `qm_app/utils/tests/test_api_utils.py` with tests

- [ ] Create `qm_app/services/storage/result_storage_service.py` with:
  - [ ] `ResultStorageConfig` dataclass
  - [ ] `StoredResultReference` dataclass
  - [ ] `SharedResultStorageService` class
  - [ ] `get_github_result_storage()` factory
  - [ ] `get_jira_result_storage()` factory

- [ ] Create `qm_app/services/storage/tests/__init__.py` if not exists
- [ ] Create `qm_app/services/storage/tests/test_result_storage_service.py` with tests

### Phase 2: Update GitHub API

- [ ] Update `qm_app/views/github_activity_views/github_activity_views.py`:
  - [ ] Import from `qm_app.utils.api_utils`
  - [ ] Replace `_map_celery_state()` with `map_celery_state()`
  - [ ] Use `build_task_response()` for status endpoint

- [ ] Update `qm_app/tasks/github_activity_tasks.py`:
  - [ ] Import from `qm_app.services.storage.result_storage_service`
  - [ ] Use `get_github_result_storage()` for result storage

- [ ] Deprecate `qm_app/services/github_service/result_storage_service.py`

- [ ] Run GitHub API tests to verify no regression

### Phase 3: Update Jira API (when implemented)

- [ ] Apply same updates to Jira views and tasks
- [ ] Run Jira API tests

### Phase 4: Update Exports

- [ ] Update `qm_app/services/storage/__init__.py`:
  - [ ] Add new exports for result storage
  
- [ ] Update `qm_app/utils/__init__.py`:
  - [ ] Add exports for api_utils if not exists

### Phase 5: Documentation

- [ ] Update `05_API_IMPLEMENTATION_TDD_PLAN.md` with refactor complete status
- [ ] Update `06_API_README.md` with new shared component info
- [ ] Add migration guide for future services

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-01-14 | AI Assistant | Initial refactor plan based on TDD review findings |

---

## References

- [GitHub TDD Plan - Section 4.4](./05_API_IMPLEMENTATION_TDD_PLAN.md#44-result-storage-for-large-payloads)
- [Jira TDD Plan - Section 1.3](../../../jira_service/docs/jira_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md#13-shared-components-dry-principles)
- [MinIO Storage Service](../../storage/minio_service.py)
- [Review Findings](./05_API_IMPLEMENTATION_REVIEW_FINDINGS.md)
