# Jira Activity Summary API - TDD Implementation Plan

## Overview

This document provides a comprehensive TDD (Test-Driven Development) implementation plan for the Jira Activity Summary API with Celery task tracking. Based on the existing `JIRA_ACTIVITY_SUMMARY_README.md` and following patterns from the GitHub Activity Summary API implementation.

---

## Table of Contents

1. [Design Decisions](#1-design-decisions)
2. [API Design](#2-api-design)
3. [Configuration](#3-configuration)
4. [Data Models](#4-data-models)
5. [Test Cases](#5-test-cases)
6. [Stub Functions](#6-stub-functions)
7. [Implementation Checklist](#7-implementation-checklist)
8. [Existing Code Reuse](#8-existing-code-reuse)

---

## 1. Design Decisions

### 1.1 Confirmed Decisions

| Decision | Value | Rationale |
|----------|-------|-----------|
| **Task State Storage** | Celery Built-in | Using `self.update_state()` following `jira_activity_tasks.py` pattern |
| **Authentication** | None (AllowAny) | Public API, consistent with GitHub Activity Summary API |
| **Rate Limiting** | DRF Throttling (Recommended) | Use shared throttle classes from `qm_app/utils/throttles.py` |
| **Task Timeout** | Configurable (default: 30s) | Soft timeout per user; configured via `jira_service.yaml` |
| **Large Payload Storage** | MinIO | Store results > 512KB in MinIO with presigned URL |

> **Review Note (Risk):** Aggressive polling can hammer the broker. Rate limiting via DRF throttling is recommended and shared with GitHub API.

### 1.4 Rate Limiting Design

> **Reference:** `qm_app/services/github_service/docs/github_activity_summary/07_RATE_LIMITING_FIX_PLAN.md`

#### 1.4.1 Risks Without Rate Limiting

| Risk | Severity | Impact | Likelihood |
|------|----------|--------|------------|
| **Aggressive GET Polling** | Medium | Redis/RabbitMQ overload from rapid status checks | High |
| **POST Abuse** | Low-Medium | Unlimited Celery task creation | Medium |
| **Resource Exhaustion** | Medium | Celery queue flooded with concurrent summaries | Medium |

#### 1.4.2 Proposed Throttle Rates

| Endpoint | Rate | Rationale |
|----------|------|-----------|
| `POST /api/jira/activity-summary/` | **10/min** | Each request spawns Celery task (expensive) |
| `GET /api/jira/activity-summary/{task_id}/` | **60/min** | Allows 1 poll/second (reasonable for UI) |

#### 1.4.3 Shared Throttle Classes

**File:** `qm_app/utils/throttles.py`

```python
"""
Custom DRF Throttle Classes for Activity Summary APIs.

These throttles protect the GitHub/Jira Activity Summary endpoints from:
- Aggressive polling (GET endpoints)
- Task creation spam (POST endpoints)

Usage:
    from qm_app.utils.throttles import (
        ActivitySummaryStartThrottle,
        ActivitySummaryPollingThrottle
    )
    
    @api_view(['POST'])
    @throttle_classes([ActivitySummaryStartThrottle])
    def start_activity_summary(request):
        ...
"""

from rest_framework.throttling import SimpleRateThrottle


class ActivitySummaryStartThrottle(SimpleRateThrottle):
    """
    Throttle for POST requests to start activity summary tasks.
    
    More restrictive since each request spawns a Celery task.
    Default: 10 requests per minute per IP.
    
    Configure in settings.py:
        REST_FRAMEWORK = {
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '10/min',
            }
        }
    """
    scope = 'activity_summary_start'
    
    def get_cache_key(self, request, view):
        return self.cache_format % {
            'scope': self.scope,
            'ident': self.get_ident(request)
        }


class ActivitySummaryPollingThrottle(SimpleRateThrottle):
    """
    Throttle for GET polling requests.
    
    More lenient to allow reasonable polling intervals.
    Default: 60 requests per minute per IP (1 request/second).
    
    Configure in settings.py:
        REST_FRAMEWORK = {
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_polling': '60/min',
            }
        }
    """
    scope = 'activity_summary_polling'
    
    def get_cache_key(self, request, view):
        return self.cache_format % {
            'scope': self.scope,
            'ident': self.get_ident(request)
        }
```

#### 1.4.4 Django Settings Update

**File:** `quality_management/settings.py`

```python
REST_FRAMEWORK = {
    # ... existing settings ...
    
    'DEFAULT_THROTTLE_RATES': {
        'activity_summary_start': '10/min',    # 10 task creations per minute per IP
        'activity_summary_polling': '60/min',   # 1 poll per second allowed per IP
    }
}
```

#### 1.4.5 Rate Limit Response

When rate limited, the API returns:

```json
{
    "detail": "Request was throttled. Expected available in X seconds."
}
```

HTTP Status: `429 Too Many Requests`

Clients should:
1. Check for HTTP 429 status code
2. Read `Retry-After` header for backoff duration
3. Implement exponential backoff for retries

### 1.3 Shared Components (DRY Principles)

To avoid code duplication between Jira and GitHub Activity Summary APIs, the following components should be shared:

| Component | Location | Description |
|-----------|----------|-------------|
| **SharedResultStorageService** | `qm_app/services/storage/result_storage_service.py` | Generic result storage with configurable bucket/TTL |
| **API Utilities** | `qm_app/utils/api_utils.py` | `map_celery_state()`, `build_progress_response()` helpers |
| **ResultStorageConfig** | `qm_app/services/storage/result_storage_service.py` | Shared configuration dataclass |

#### 1.3.1 Shared API Utilities

**File:** `qm_app/utils/api_utils.py`

```python
"""
Shared API utility functions for async task endpoints.

These functions are reused across GitHub and Jira Activity Summary APIs.
"""

from typing import Dict, Any


def map_celery_state(state: str, custom_mappings: Dict[str, str] = None) -> str:
    """
    Map Celery task state to API response status.
    
    Args:
        state: Celery task state string
        custom_mappings: Optional additional state mappings
        
    Returns:
        Mapped API status string
    """
    default_mapping = {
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
    if custom_mappings:
        default_mapping.update(custom_mappings)
    return default_mapping.get(state, state)


def build_progress_response(info: Any) -> Dict[str, Any]:
    """
    Build progress response dict from Celery task info.
    
    Args:
        info: Celery task info (typically a dict)
        
    Returns:
        Progress dictionary for API response
    """
    if not isinstance(info, dict):
        return {'percent': 0, 'message': str(info)}
    
    return {
        'percent': info.get('progress_percent', 0),
        'current_user': info.get('current_user'),
        'current_user_index': info.get('current_user_index'),
        'total_users': info.get('total_users'),
        'current_batch': info.get('current_batch'),
        'total_batches': info.get('total_batches'),
        'message': info.get('message'),
    }
```

#### 1.3.2 Shared Result Storage Service

**File:** `qm_app/services/storage/result_storage_service.py`

```python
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
"""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Any, Optional

from qm_app.utils.logger import app_logger as logger


@dataclass
class ResultStorageConfig:
    """Configuration for storing task results in MinIO."""
    enabled: bool = True
    max_inline_size_kb: int = 512
    bucket: str = 'task-results'
    ttl_days: int = 7
    presigned_url_expiry_hours: int = 24
    object_key_prefix: str = 'results'  # e.g., 'jira-activity-results', 'github-activity-results'
    
    @classmethod
    def from_yaml_section(cls, storage_config: dict, prefix: str = 'results') -> 'ResultStorageConfig':
        """Load from YAML config section."""
        return cls(
            enabled=storage_config.get('enabled', True),
            max_inline_size_kb=storage_config.get('max_inline_size_kb', 512),
            bucket=storage_config.get('bucket', 'task-results'),
            ttl_days=storage_config.get('ttl_days', 7),
            presigned_url_expiry_hours=storage_config.get('presigned_url_expiry_hours', 24),
            object_key_prefix=prefix
        )


@dataclass
class StoredResultReference:
    """Reference to a result stored in MinIO."""
    task_id: str
    result_inline: bool
    result: Optional[Dict[str, Any]] = None
    result_url: Optional[str] = None
    stored_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Celery result storage."""
        data = {
            'task_id': self.task_id,
            'result_inline': self.result_inline,
        }
        if self.result_inline:
            data['result'] = self.result
        else:
            data['result_url'] = self.result_url
            data['stored_at'] = self.stored_at.isoformat() if self.stored_at else None
            data['expires_at'] = self.expires_at.isoformat() if self.expires_at else None
        return data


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
        
        Args:
            task_id: Celery task ID (used as object key)
            result_dict: Result dictionary to store
            
        Returns:
            StoredResultReference with either inline result or MinIO URL
        """
        # Serialize to JSON and check size
        json_result = json.dumps(result_dict, default=str)
        payload_size_kb = len(json_result.encode('utf-8')) / 1024
        
        if not self.config.enabled or payload_size_kb <= self.config.max_inline_size_kb:
            logger.debug(f"Task {task_id}: Inline result ({payload_size_kb:.1f} KB)")
            return StoredResultReference(
                task_id=task_id,
                result_inline=True,
                result=result_dict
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
                    'payload_size_kb': str(payload_size_kb)
                }
            )
            
            result_url = self.storage_service.get_presigned_url(
                object_key=object_key,
                expiry_hours=self.config.presigned_url_expiry_hours
            )
            
            stored_at = datetime.utcnow()
            expires_at = stored_at + timedelta(hours=self.config.presigned_url_expiry_hours)
            
            logger.info(
                f"Task {task_id}: Large result stored in MinIO ({payload_size_kb:.1f} KB), "
                f"URL expires at {expires_at.isoformat()}"
            )
            
            return StoredResultReference(
                task_id=task_id,
                result_inline=False,
                result_url=result_url,
                stored_at=stored_at,
                expires_at=expires_at
            )
        except Exception as e:
            logger.warning(
                f"Task {task_id}: MinIO upload failed, falling back to inline. Error: {e}"
            )
            return StoredResultReference(
                task_id=task_id,
                result_inline=True,
                result=result_dict
            )
    
    def retrieve_result(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve result from MinIO."""
        object_key = self._build_object_key(task_id)
        file_data = self.storage_service.get_file(object_key)
        
        if file_data is None:
            logger.warning(f"Task {task_id}: Result not found in MinIO")
            return None
        
        return json.loads(file_data.decode('utf-8'))
    
    def _build_object_key(self, task_id: str) -> str:
        """Build MinIO object key for task result."""
        date_prefix = datetime.utcnow().strftime('%Y/%m/%d')
        return f"{self.config.object_key_prefix}/{date_prefix}/{task_id}.json"
```

### 1.2 Task State Flow

```
POST /api/jira/activity-summary/
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│                    Celery Task                               │
│  ┌─────────┐  ┌──────────┐  ┌─────────────┐  ┌───────────┐  │
│  │ STARTED │→ │ FETCHING │→ │ SUMMARIZING │→ │ COMPLETED │  │
│  └─────────┘  └──────────┘  └─────────────┘  └───────────┘  │
│       │            │              │               │          │
│       └────────────┴──────────────┴───────────────┘          │
│                          ↓                                   │
│                   self.update_state()                        │
│                          ↓                                   │
│                 Celery Result Backend                        │
└─────────────────────────────────────────────────────────────┘
    │
    ▼
GET /api/jira/activity-summary/{task_id}/
    │
    ▼
AsyncResult(task_id) → state, info, result
```

---

## 2. API Design

### 2.1 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/jira/activity-summary/` | Start a new activity summary task |
| `GET` | `/api/jira/activity-summary/{task_id}/` | Poll for task status and results |

### 2.2 Request Model (POST)

```json
{
    "start_time": "2026-01-01T00:00:00+08:00",
    "end_time": "2026-01-14T23:59:59+08:00",
    "user_list": ["user@example.com"],
    "timezone": "Asia/Shanghai",
    "timeout_per_user": 45
}
```

### 2.3 Response Model (POST - Task Started)

```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "STARTED",
    "message": "Jira activity summary task started"
}
```

### 2.4 Response Model (GET - Polling)

#### In Progress

```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "FETCHING",
    "progress": {
        "percent": 35,
        "current_user": "user@example.com",
        "current_user_index": 1,
        "total_users": 3,
        "message": "Fetching activity for user@example.com..."
    }
}
```

#### Completed (Inline Result)

```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "COMPLETED",
    "result_inline": true,
    "result": {
        "request_params": {...},
        "user_summaries": [...],
        "total_users": 3,
        "total_non_customer_issues": 25,
        "total_customer_issues": 8,
        "cost_metrics": {...},
        "generated_at": "2026-01-14T10:30:00Z",
        "success": true
    }
}
```

#### Completed (MinIO Storage - Large Payload)

```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "COMPLETED",
    "result_inline": false,
    "result_url": "https://minio.example.com/jira-activity-results/550e8400-...",
    "expires_at": "2026-01-15T10:30:00Z"
}
```

#### Failed

```json
{
    "success": false,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "FAILED",
    "error": "Jira API connection failed",
    "progress": {
        "percent": 25,
        "message": "Task failed during fetching stage"
    }
}
```

---

## 3. Configuration

### 3.1 YAML Configuration

Add to `config/jira_service.yaml`:

```yaml
# Jira Activity Summary API Configuration
activity_summary_api:
  # Task timeout settings
  timeout:
    per_user_seconds: 30
    total_task_seconds: 600
  
  # Celery task settings
  celery:
    task_ttl_seconds: 7200
    soft_time_limit: 1800
    time_limit: 3600
  
  # Result Storage Configuration (MinIO)
  result_storage:
    enabled: true
    max_inline_size_kb: 512
    bucket: 'jira-activity-results'
    ttl_days: 7
    presigned_url_expiry_hours: 24
  
  # Input validation
  validation:
    max_user_count: 50
  
  # API Rate Limiting Configuration
  # Controls request throttling to prevent abuse
  rate_limiting:
    enabled: true
    start_requests_per_minute: 10    # POST /activity-summary/
    polling_requests_per_minute: 60  # GET /activity-summary/{task_id}/
```

### 3.2 Configuration Dataclass

```python
# File: qm_app/services/jira_service/models/jira_activity_config_models.py

@dataclass
class JiraActivityAPIConfig:
    """Configuration for Jira Activity Summary API."""
    per_user_timeout: int = 30
    total_task_timeout: int = 600
    task_ttl: int = 7200
    soft_time_limit: int = 1800
    time_limit: int = 3600
    max_user_count: int = 50
    
    @classmethod
    def from_config(cls, config_service) -> 'JiraActivityAPIConfig':
        """Load configuration from jira_service.yaml."""
        config = config_service.get_config('jira_service')
        api_config = config.get('activity_summary_api', {})
        timeout_config = api_config.get('timeout', {})
        celery_config = api_config.get('celery', {})
        validation_config = api_config.get('validation', {})
        
        return cls(
            per_user_timeout=timeout_config.get('per_user_seconds', 30),
            total_task_timeout=timeout_config.get('total_task_seconds', 600),
            task_ttl=celery_config.get('task_ttl_seconds', 7200),
            soft_time_limit=celery_config.get('soft_time_limit', 1800),
            time_limit=celery_config.get('time_limit', 3600),
            max_user_count=validation_config.get('max_user_count', 50),
        )
```

### 3.3 Result Storage Configuration

> **Review Note:** Uses shared `ResultStorageConfig` from `qm_app/services/storage/result_storage_service.py` instead of duplicating the configuration dataclass.

```python
# File: qm_app/services/jira_service/models/jira_activity_config_models.py

from qm_app.services.storage.result_storage_service import ResultStorageConfig

def get_jira_result_storage_config(config_service) -> ResultStorageConfig:
    """
    Load Jira-specific result storage configuration.
    
    Uses shared ResultStorageConfig with Jira-specific bucket/prefix.
    """
    config = config_service.get_config('jira_service')
    api_config = config.get('activity_summary_api', {})
    storage_config = api_config.get('result_storage', {})
    
    return ResultStorageConfig.from_yaml_section(
        storage_config,
        prefix='jira-activity-results'
    )
```

---

## 4. Data Models

### 4.1 API Serializers

**File:** `qm_app/serializers/jira_serializers.py`

```python
from rest_framework import serializers

class JiraActivitySummaryRequestSerializer(serializers.Serializer):
    """Serializer for Jira activity summary request validation."""
    start_time = serializers.DateTimeField(
        required=False,
        help_text="Start of time range (ISO format). Default: today 00:00:00"
    )
    end_time = serializers.DateTimeField(
        required=False,
        help_text="End of time range (ISO format). Default: today 23:59:59"
    )
    user_list = serializers.ListField(
        child=serializers.EmailField(max_length=100),
        required=False,
        allow_empty=True,
        help_text="List of user emails. Default: from team_owner.yaml"
    )
    timezone = serializers.CharField(
        required=False,
        default='UTC',
        max_length=50,
        help_text="IANA timezone string. Default: UTC"
    )
    timeout_per_user = serializers.IntegerField(
        required=False,
        min_value=5,
        max_value=300,
        help_text="Timeout per user in seconds. Default: 30. Range: 5-300"
    )
    
    MAX_USER_COUNT = 50
    
    def validate(self, data):
        """Cross-field validation."""
        start_time = data.get('start_time')
        end_time = data.get('end_time')
        
        if start_time and end_time and end_time < start_time:
            raise serializers.ValidationError({
                'end_time': 'end_time must be >= start_time'
            })
        return data
    
    def validate_timezone(self, value):
        """Validate timezone is a valid IANA timezone."""
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(value)
        except Exception:
            raise serializers.ValidationError(
                f"Invalid timezone: {value}. Use IANA format (e.g., 'UTC', 'Asia/Shanghai')"
            )
        return value
    
    def validate_user_list(self, value):
        """Validate user list size."""
        if value and len(value) > self.MAX_USER_COUNT:
            raise serializers.ValidationError(
                f"user_list cannot exceed {self.MAX_USER_COUNT} users. "
                f"Received: {len(value)} users."
            )
        return value


class JiraActivitySummaryStartResponseSerializer(serializers.Serializer):
    """Response serializer for task start."""
    success = serializers.BooleanField()
    task_id = serializers.CharField()
    status = serializers.CharField()
    message = serializers.CharField()


class JiraActivityProgressSerializer(serializers.Serializer):
    """Serializer for progress information."""
    percent = serializers.FloatField()
    current_user = serializers.CharField(required=False, allow_null=True)
    current_user_index = serializers.IntegerField(required=False)
    total_users = serializers.IntegerField(required=False)
    message = serializers.CharField(required=False)


class JiraActivitySummaryStatusResponseSerializer(serializers.Serializer):
    """Response serializer for task status polling."""
    success = serializers.BooleanField()
    task_id = serializers.CharField()
    status = serializers.CharField()
    progress = JiraActivityProgressSerializer(required=False)
    result = serializers.DictField(required=False, allow_null=True)
    result_url = serializers.URLField(
        required=False,
        allow_null=True,
        help_text="Presigned URL to full result (when payload is large)"
    )
    result_inline = serializers.BooleanField(
        required=False,
        help_text="True if result is inline, False if stored in MinIO"
    )
    error = serializers.CharField(required=False, allow_null=True)
```

### 4.2 Result Storage Reference

```python
# File: qm_app/services/jira_service/models/jira_activity_config_models.py

@dataclass
class StoredResultReference:
    """Reference to a result stored in MinIO."""
    task_id: str
    result_inline: bool
    result: Optional[Dict[str, Any]] = None
    result_url: Optional[str] = None
    stored_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Celery result."""
        result_dict = {
            'task_id': self.task_id,
            'result_inline': self.result_inline,
        }
        if self.result_inline:
            result_dict['result'] = self.result
        else:
            result_dict['result_url'] = self.result_url
            if self.expires_at:
                result_dict['expires_at'] = self.expires_at.isoformat()
        return result_dict
```

---

## 5. Test Cases

### 5.1 Serializer Tests

**File:** `qm_app/serializers/tests/test_jira_serializers.py`

```python
"""
TDD Test Cases for Jira Activity Summary API Serializers.

Run: python -m pytest qm_app/serializers/tests/test_jira_serializers.py -v
"""

import pytest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from rest_framework.exceptions import ValidationError


class TestJiraActivitySummaryRequestSerializer:
    """Test cases for request serializer."""
    
    # === Happy Path Tests ===
    
    def test_valid_request_with_all_fields(self):
        """Test valid request with all optional fields provided."""
        pass  # STUB
    
    def test_valid_request_empty_body(self):
        """Test valid request with empty body (all defaults)."""
        pass  # STUB
    
    def test_valid_request_with_user_list(self):
        """Test valid request with user_list only."""
        pass  # STUB
    
    def test_valid_request_with_timezone(self):
        """Test valid request with different timezones."""
        pass  # STUB
    
    def test_valid_request_with_timeout_per_user(self):
        """Test valid request with custom timeout."""
        pass  # STUB
    
    # === Negative Path Tests ===
    
    def test_invalid_end_time_before_start_time(self):
        """Test validation error when end_time < start_time."""
        pass  # STUB
    
    def test_invalid_timezone(self):
        """Test validation error for invalid timezone."""
        pass  # STUB
    
    def test_invalid_user_email_format(self):
        """Test validation error for invalid email format."""
        pass  # STUB
    
    def test_user_list_exceeds_max_count(self):
        """Test validation error when user_list exceeds MAX_USER_COUNT."""
        pass  # STUB
    
    def test_timeout_below_minimum(self):
        """Test validation error when timeout < 5 seconds."""
        pass  # STUB
    
    def test_timeout_above_maximum(self):
        """Test validation error when timeout > 300 seconds."""
        pass  # STUB
    
    # === Edge Cases ===
    
    def test_empty_user_list(self):
        """Test valid request with empty user_list."""
        pass  # STUB
    
    def test_user_list_at_max_count(self):
        """Test valid request with exactly MAX_USER_COUNT users."""
        pass  # STUB
    
    def test_timeout_at_boundaries(self):
        """Test valid requests with timeout at 5 and 300."""
        pass  # STUB
    
    def test_datetime_with_various_formats(self):
        """Test datetime parsing with different ISO formats."""
        pass  # STUB


class TestJiraActivityProgressSerializer:
    """Test cases for progress serializer."""
    
    def test_valid_progress_all_fields(self):
        """Test valid progress with all fields."""
        pass  # STUB
    
    def test_valid_progress_minimal_fields(self):
        """Test valid progress with only required fields."""
        pass  # STUB


class TestJiraActivitySummaryStatusResponseSerializer:
    """Test cases for status response serializer."""
    
    def test_in_progress_response(self):
        """Test serialization of in-progress response."""
        pass  # STUB
    
    def test_completed_inline_response(self):
        """Test serialization of completed response with inline result."""
        pass  # STUB
    
    def test_completed_minio_response(self):
        """Test serialization of completed response with MinIO URL."""
        pass  # STUB
    
    def test_failed_response(self):
        """Test serialization of failed response."""
        pass  # STUB


class TestSharedAPIUtilities:
    """Test cases for shared API utility functions in qm_app/utils/api_utils.py."""
    
    # === map_celery_state tests ===
    
    def test_map_celery_state_success(self):
        """Test SUCCESS state maps to COMPLETED."""
        pass  # STUB
    
    def test_map_celery_state_failure(self):
        """Test FAILURE state maps to FAILED."""
        pass  # STUB
    
    def test_map_celery_state_custom_states(self):
        """Test FETCHING, SUMMARIZING custom states pass through."""
        pass  # STUB
    
    def test_map_celery_state_unknown_passthrough(self):
        """Test unknown state passes through unchanged."""
        pass  # STUB
    
    def test_map_celery_state_custom_mapping(self):
        """Test custom_mappings parameter overrides defaults."""
        pass  # STUB
    
    # === build_progress_response tests ===
    
    def test_build_progress_response_full_info(self):
        """Test progress response with all fields populated."""
        pass  # STUB
    
    def test_build_progress_response_minimal_info(self):
        """Test progress response with minimal fields."""
        pass  # STUB
    
    def test_build_progress_response_non_dict_info(self):
        """Test progress response returns default for non-dict info."""
        pass  # STUB
    
    def test_build_progress_response_empty_dict(self):
        """Test progress response with empty dict."""
        pass  # STUB
```

### 5.2 API View Tests

**File:** `qm_app/views/jira_views/tests/test_jira_activity_api_views.py`

```python
"""
TDD Test Cases for Jira Activity Summary API Views.

Run: python -m pytest qm_app/views/jira_views/tests/test_jira_activity_api_views.py -v
"""

import pytest
from unittest.mock import patch, MagicMock
from django.test import TestCase, Client
from django.urls import reverse


class TestStartJiraActivitySummaryView(TestCase):
    """Test cases for POST /api/jira/activity-summary/"""
    
    def setUp(self):
        self.client = Client()
        self.url = reverse('jira_activity_summary_start')
    
    # === Happy Path Tests ===
    
    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_start_task_success_empty_body(self, mock_delay):
        """Test successful task start with empty request body."""
        pass  # STUB
    
    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_start_task_success_with_users(self, mock_delay):
        """Test successful task start with user_list provided."""
        pass  # STUB
    
    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_start_task_success_with_time_range(self, mock_delay):
        """Test successful task start with time range provided."""
        pass  # STUB
    
    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_start_task_returns_202_accepted(self, mock_delay):
        """Test that successful start returns HTTP 202."""
        pass  # STUB
    
    # === Negative Path Tests ===
    
    def test_invalid_json_returns_400(self):
        """Test invalid JSON request body returns 400."""
        pass  # STUB
    
    def test_invalid_end_time_returns_400(self):
        """Test end_time < start_time returns 400."""
        pass  # STUB
    
    def test_invalid_timezone_returns_400(self):
        """Test invalid timezone returns 400."""
        pass  # STUB
    
    def test_user_list_exceeds_limit_returns_400(self):
        """Test user_list > MAX_USER_COUNT returns 400."""
        pass  # STUB
    
    # === Edge Cases ===
    
    @patch('qm_app.tasks.jira_activity_tasks.summarize_jira_activity_task.delay')
    def test_celery_task_failure_returns_500(self, mock_delay):
        """Test Celery task delay failure returns 500."""
        mock_delay.side_effect = Exception("Celery connection failed")
        pass  # STUB


class TestGetJiraActivitySummaryStatusView(TestCase):
    """Test cases for GET /api/jira/activity-summary/{task_id}/"""
    
    def setUp(self):
        self.client = Client()
    
    def _get_url(self, task_id):
        return reverse('jira_activity_summary_status', kwargs={'task_id': task_id})
    
    # === Happy Path Tests ===
    
    @patch('celery.result.AsyncResult')
    def test_pending_task_status(self, mock_async_result):
        """Test polling a pending task."""
        pass  # STUB
    
    @patch('celery.result.AsyncResult')
    def test_fetching_task_status(self, mock_async_result):
        """Test polling a task in FETCHING state."""
        pass  # STUB
    
    @patch('celery.result.AsyncResult')
    def test_summarizing_task_status(self, mock_async_result):
        """Test polling a task in SUMMARIZING state."""
        pass  # STUB
    
    @patch('celery.result.AsyncResult')
    def test_completed_task_inline_result(self, mock_async_result):
        """Test polling a completed task with inline result."""
        pass  # STUB
    
    @patch('celery.result.AsyncResult')
    def test_completed_task_minio_result(self, mock_async_result):
        """Test polling a completed task with MinIO result URL."""
        pass  # STUB
    
    @patch('celery.result.AsyncResult')
    def test_failed_task_status(self, mock_async_result):
        """Test polling a failed task."""
        pass  # STUB
    
    # === Edge Cases ===
    
    @patch('celery.result.AsyncResult')
    def test_unknown_task_id(self, mock_async_result):
        """Test polling with unknown task_id returns PENDING."""
        pass  # STUB
    
    @patch('celery.result.AsyncResult')
    def test_timeout_task_status(self, mock_async_result):
        """Test polling a timed-out task."""
        pass  # STUB


class TestJiraActivitySummaryThrottling(TestCase):
    """Test rate limiting on Jira Activity Summary endpoints."""
    
    def setUp(self):
        self.client = Client()
    
    # === POST Throttle Tests ===
    
    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '2/min',  # Low limit for testing
            }
        }
    )
    def test_post_throttle_limits_requests(self):
        """Test that POST endpoint is throttled after limit exceeded."""
        pass  # STUB
    
    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '2/min',
            }
        }
    )
    def test_post_throttle_returns_429(self):
        """Test that exceeded throttle returns HTTP 429."""
        pass  # STUB
    
    # === GET Throttle Tests ===
    
    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_polling': '3/min',  # Low limit for testing
            }
        }
    )
    def test_get_throttle_limits_polling(self):
        """Test that GET endpoint is throttled after limit exceeded."""
        pass  # STUB
    
    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_polling': '3/min',
            }
        }
    )
    def test_get_throttle_returns_429(self):
        """Test that exceeded GET throttle returns HTTP 429."""
        pass  # STUB
    
    # === Edge Cases ===
    
    def test_throttle_response_includes_retry_after(self):
        """Test that 429 response includes Retry-After header."""
        pass  # STUB
    
    def test_different_ips_not_throttled_together(self):
        """Test that throttling is per-IP, not global."""
        pass  # STUB
```

### 5.3 Result Storage Tests

**File:** `qm_app/services/jira_service/tests/test_jira_result_storage.py`

```python
"""
TDD Test Cases for Jira Activity Result Storage Service.

Run: python -m pytest qm_app/services/jira_service/tests/test_jira_result_storage.py -v
"""

import pytest
import json
from unittest.mock import patch, MagicMock
from datetime import datetime


class TestJiraResultStorageService:
    """Test cases for result storage service."""
    
    # === Happy Path Tests ===
    
    def test_small_payload_returned_inline(self):
        """Test payload under threshold is returned inline."""
        pass  # STUB
    
    @patch('qm_app.services.storage.get_storage_service')
    def test_large_payload_stored_in_minio(self, mock_storage):
        """Test payload over threshold is stored in MinIO."""
        pass  # STUB
    
    @patch('qm_app.services.storage.get_storage_service')
    def test_presigned_url_generated_correctly(self, mock_storage):
        """Test presigned URL is generated with correct expiry."""
        pass  # STUB
    
    def test_result_reference_to_dict(self):
        """Test StoredResultReference.to_dict() for inline result."""
        pass  # STUB
    
    def test_result_reference_to_dict_minio(self):
        """Test StoredResultReference.to_dict() for MinIO result."""
        pass  # STUB
    
    # === Negative Path Tests ===
    
    @patch('qm_app.services.storage.get_storage_service')
    def test_minio_upload_failure_falls_back_inline(self, mock_storage):
        """Test MinIO failure falls back to inline result."""
        mock_storage.return_value.save_file.side_effect = Exception("MinIO error")
        pass  # STUB
    
    # === Edge Cases ===
    
    def test_payload_at_threshold_boundary(self):
        """Test payload exactly at threshold is returned inline."""
        pass  # STUB
    
    def test_storage_disabled_always_inline(self):
        """Test when storage disabled, always return inline."""
        pass  # STUB
```

### 5.4 Celery Task Integration Tests

**File:** `qm_app/tasks/tests/test_jira_activity_api_tasks.py`

```python
"""
TDD Test Cases for Jira Activity Summary Celery Task (API Integration).

Run: python -m pytest qm_app/tasks/tests/test_jira_activity_api_tasks.py -v
"""

import pytest
from unittest.mock import patch, MagicMock


class TestSummarizeJiraActivityAPITask:
    """Test cases for API-triggered Celery task."""
    
    # === Happy Path Tests ===
    
    @patch('qm_app.services.jira_service.jira_activity_summary_service.JiraActivitySummaryService')
    def test_task_executes_successfully(self, mock_service):
        """Test task executes and returns result dict."""
        pass  # STUB
    
    @patch('qm_app.services.jira_service.jira_activity_summary_service.JiraActivitySummaryService')
    def test_task_updates_progress_callback(self, mock_service):
        """Test task calls update_state with progress."""
        pass  # STUB
    
    @patch('qm_app.services.jira_service.jira_activity_summary_service.JiraActivitySummaryService')
    def test_task_handles_large_result_stores_minio(self, mock_service):
        """Test large result is stored in MinIO."""
        pass  # STUB
    
    # === Negative Path Tests ===
    
    @patch('qm_app.services.jira_service.jira_activity_summary_service.JiraActivitySummaryService')
    def test_task_handles_service_exception(self, mock_service):
        """Test task handles service exception gracefully."""
        mock_service.return_value.summarize_activity.side_effect = Exception("Service error")
        pass  # STUB
    
    def test_task_handles_soft_time_limit(self):
        """Test task handles SoftTimeLimitExceeded."""
        pass  # STUB
    
    # === Edge Cases ===
    
    @patch('qm_app.services.jira_service.jira_activity_summary_service.JiraActivitySummaryService')
    def test_task_partial_success_some_users_fail(self, mock_service):
        """Test task completes with partial user failures."""
        pass  # STUB
```

---

## 6. Stub Functions

### 6.1 API Views

**File:** `qm_app/views/jira_views/jira_activity_summary_views.py`

```python
"""
Jira Activity Summary API Views

REST API endpoints for Jira activity summarization with Celery task tracking.
Follows patterns from github_activity_views.py.

Endpoints:
    POST /api/jira/activity-summary/ - Start a new summary task
    GET /api/jira/activity-summary/{task_id}/ - Poll task status

Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 6.1
"""

from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from celery.result import AsyncResult

from qm_app.utils.logger import app_logger as logger
from qm_app.utils.throttles import (
    ActivitySummaryStartThrottle,
    ActivitySummaryPollingThrottle
)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ActivitySummaryStartThrottle])
def start_jira_activity_summary(request):
    """
    Start a Jira activity summary task.

    POST /api/jira/activity-summary/

    Request Body (all optional):
        {
            "start_time": "2026-01-01T00:00:00+08:00",
            "end_time": "2026-01-14T23:59:59+08:00",
            "user_list": ["user@example.com"],
            "timezone": "Asia/Shanghai",
            "timeout_per_user": 45  // Per-user timeout in seconds (5-300, default: 30)
        }

    Response (202 Accepted):
        {
            "success": true,
            "task_id": "uuid-string",
            "status": "STARTED",
            "message": "Jira activity summary task started"
        }

    Response (400 Bad Request):
        {
            "success": false,
            "error": {"field_name": ["error message"]}
        }
    """
    from qm_app.serializers.jira_serializers import (
        JiraActivitySummaryRequestSerializer
    )
    from qm_app.tasks.jira_activity_tasks import summarize_jira_activity_task

    try:
        # Validate request
        serializer = JiraActivitySummaryRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return JsonResponse({
                'success': False,
                'error': serializer.errors
            }, status=400)

        # Convert validated data to dict for Celery
        request_dict = _prepare_request_dict(serializer.validated_data)

        # Start Celery task
        task = summarize_jira_activity_task.delay(request_dict)

        logger.info(
            f"Jira activity summary task started: {task.id}, "
            f"users: {request_dict.get('user_list', 'default')}"
        )

        return JsonResponse({
            'success': True,
            'task_id': task.id,
            'status': 'STARTED',
            'message': 'Jira activity summary task started'
        }, status=202)

    except Exception as e:
        logger.error(f"Failed to start task: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([ActivitySummaryPollingThrottle])
def get_jira_activity_summary_status(request, task_id):
    """
    Poll for task status and results.

    GET /api/jira/activity-summary/{task_id}/

    Response (200 OK):
        # In Progress:
        {
            "success": true,
            "task_id": "uuid",
            "status": "FETCHING",
            "progress": {
                "percent": 35,
                "current_user": "user@example.com",
                "message": "Fetching activity..."
            }
        }

        # Completed:
        {
            "success": true,
            "task_id": "uuid",
            "status": "COMPLETED",
            "result": { ... full response ... }
        }

        # Completed with large payload (stored in MinIO):
        {
            "success": true,
            "task_id": "uuid",
            "status": "COMPLETED",
            "result_url": "https://minio.../...",
            "result_inline": false
        }

        # Failed:
        {
            "success": false,
            "task_id": "uuid",
            "status": "FAILED",
            "error": "Error message"
        }
    """
    try:
        result = AsyncResult(task_id)

        response = {
            'success': True,
            'task_id': task_id,
            'status': _map_celery_state(result.state)
        }

        # Add progress info for in-progress states
        if result.state in ['STARTED', 'FETCHING', 'SUMMARIZING', 'PROGRESS']:
            if result.info:
                response['progress'] = _build_progress_response(result.info)

        # Add result for completed tasks
        elif result.state == 'SUCCESS':
            task_result = result.result

            # Check if result is stored in MinIO (large payload)
            if isinstance(task_result, dict) and task_result.get('result_inline') is False:
                response['result_url'] = task_result.get('result_url')
                response['result_inline'] = False
                if task_result.get('expires_at'):
                    response['expires_at'] = task_result.get('expires_at')
            else:
                # Inline result
                response['result'] = task_result
                response['result_inline'] = True

            response['progress'] = {'percent': 100, 'message': 'Completed'}

        # Add error for failed tasks
        elif result.state == 'FAILURE':
            response['success'] = False
            if result.info:
                if isinstance(result.info, dict):
                    response['error'] = result.info.get('error', str(result.info))
                    response['progress'] = _build_progress_response(result.info)
                else:
                    response['error'] = str(result.info)
            else:
                response['error'] = 'Unknown error'

        # Handle timeout state
        elif result.state == 'TIMEOUT':
            response['success'] = False
            response['status'] = 'TIMEOUT'
            if result.info:
                response['error'] = result.info.get('error', 'Task timed out')
                if result.info.get('timed_out_users'):
                    response['timed_out_users'] = result.info['timed_out_users']

        # Handle pending (task not started or unknown)
        elif result.state == 'PENDING':
            response['status'] = 'PENDING'
            response['progress'] = {
                'percent': 0,
                'message': 'Task pending or not found'
            }

        return JsonResponse(response)

    except Exception as e:
        logger.error(f"Error polling task {task_id}: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': f'Failed to get task status: {str(e)}'
        }, status=500)


def _prepare_request_dict(validated_data: dict) -> dict:
    """
    Prepare request dictionary for Celery task.

    Converts datetime objects to ISO format strings.
    Includes timeout_per_user if provided (otherwise uses config default).
    """
    request_dict = {}

    if validated_data.get('start_time'):
        request_dict['start_time'] = validated_data['start_time'].isoformat()
    if validated_data.get('end_time'):
        request_dict['end_time'] = validated_data['end_time'].isoformat()
    if validated_data.get('user_list'):
        request_dict['user_list'] = validated_data['user_list']
    if validated_data.get('timezone'):
        request_dict['timezone'] = validated_data['timezone']
    if validated_data.get('timeout_per_user'):
        request_dict['timeout_per_user'] = validated_data['timeout_per_user']

    return request_dict


def _map_celery_state(state: str) -> str:
    """Map Celery task state to API response status."""
    mapping = {
        'PENDING': 'PENDING',
        'STARTED': 'STARTED',
        'FETCHING': 'FETCHING',
        'SUMMARIZING': 'SUMMARIZING',
        'PROGRESS': 'PROCESSING',
        'SUCCESS': 'COMPLETED',
        'FAILURE': 'FAILED',
        'REVOKED': 'CANCELLED',
        'TIMEOUT': 'TIMEOUT',
    }
    return mapping.get(state, state)


# Use shared utilities from qm_app.utils.api_utils
from qm_app.utils.api_utils import map_celery_state, build_progress_response


def _map_celery_state(state: str) -> str:
    """Map Celery state (wrapper for shared utility)."""
    return map_celery_state(state)


def _build_progress_response(info: dict) -> dict:
    """Build progress response (wrapper for shared utility)."""
    return build_progress_response(info)


# NOTE: Direct usage of shared utilities is preferred:
#   from qm_app.utils.api_utils import map_celery_state, build_progress_response
#   response['status'] = map_celery_state(result.state)
#   response['progress'] = build_progress_response(result.info)


# Legacy implementation kept for reference:
def _build_progress_response_legacy(info: dict) -> dict:
    """Build progress response from Celery task info (legacy)."""
    if not isinstance(info, dict):
        return {'percent': 0, 'message': str(info)}

    return {
        'percent': info.get('progress_percent', 0),
        'current_user': info.get('current_user'),
        'current_user_index': info.get('current_user_index'),
        'total_users': info.get('total_users'),
        'message': info.get('message'),
    }
```

### 6.2 Result Storage Service (Using Shared Service)

> **Review Note:** Uses shared `SharedResultStorageService` from `qm_app/services/storage/result_storage_service.py` instead of duplicating the entire service implementation.

**File:** `qm_app/services/jira_service/jira_result_storage_service.py`

```python
"""
Jira Activity Result Storage Service

Thin wrapper around SharedResultStorageService with Jira-specific configuration.
Follows DRY principles by reusing shared storage infrastructure.

Usage:
    from qm_app.services.jira_service.jira_result_storage_service import (
        get_jira_result_storage_service
    )
    
    storage = get_jira_result_storage_service()
    
    # Store result and get reference (or inline result)
    stored_ref = storage.store_result_if_large(
        task_id='550e8400-...',
        result_dict={...}
    )

Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 6.2
"""

from typing import Optional

from qm_app.services.storage.result_storage_service import (
    SharedResultStorageService,
    ResultStorageConfig,
    StoredResultReference  # Re-export for convenience
)
from qm_app.utils.logger import app_logger as logger


# Re-export for backward compatibility
__all__ = ['get_jira_result_storage_service', 'StoredResultReference']


def _get_jira_storage_config() -> ResultStorageConfig:
    """
    Load Jira-specific result storage configuration from YAML.
    
    Returns:
        ResultStorageConfig with Jira-specific settings
    """
    from from qm_app.services.configuration_service import ConfigurationService import ConfigurationService
    
    config_service = ConfigurationService()
    config = config_service.get_config('jira_service')
    api_config = config.get('activity_summary_api', {})
    storage_config = api_config.get('result_storage', {})
    
    return ResultStorageConfig.from_yaml_section(
        storage_config,
        prefix='jira-activity-results'
    )


# Singleton instance
_storage_service_instance: Optional[SharedResultStorageService] = None


def get_jira_result_storage_service() -> SharedResultStorageService:
    """
    Get singleton instance of Jira result storage service.
    
    Uses shared storage service with Jira-specific configuration.
    
    Returns:
        SharedResultStorageService configured for Jira activity results
    """
    global _storage_service_instance
    if _storage_service_instance is None:
        config = _get_jira_storage_config()
        _storage_service_instance = SharedResultStorageService(config)
        logger.info(
            f"Initialized Jira result storage: bucket={config.bucket}, "
            f"max_inline={config.max_inline_size_kb}KB"
        )
    return _storage_service_instance
```

### 6.3 URL Configuration

**File:** `qm_app/urls/jira_activity_api_urls.py`

```python
"""
URL patterns for Jira Activity Summary API endpoints.
"""

from django.urls import path
from qm_app.views.jira_views import jira_activity_summary_views

urlpatterns = [
    path(
        'activity-summary/',
        jira_activity_summary_views.start_jira_activity_summary,
        name='jira_activity_summary_start'
    ),
    path(
        'activity-summary/<str:task_id>/',
        jira_activity_summary_views.get_jira_activity_summary_status,
        name='jira_activity_summary_status'
    ),
]
```

---

## 7. Implementation Checklist

### 7.1 Phase 1: Serializers
- [ ] Create `qm_app/serializers/jira_serializers.py`
- [ ] Implement `JiraActivitySummaryRequestSerializer`
- [ ] Implement response serializers
- [ ] Write and pass all serializer tests

### 7.2 Phase 2: Configuration
- [ ] Add API config to `config/jira_service.yaml`
- [ ] Add `JiraActivityAPIConfig` dataclass
- [ ] Add `JiraResultStorageConfig` dataclass
- [ ] Add `StoredResultReference` dataclass

### 7.3 Phase 3: Result Storage
- [ ] Create `qm_app/services/jira_service/jira_result_storage_service.py`
- [ ] Implement `JiraResultStorageService`
- [ ] Write and pass all storage tests

### 7.4 Phase 4: API Views
- [ ] Create `qm_app/views/jira_views/jira_activity_summary_views.py`
- [ ] Implement `start_jira_activity_summary`
- [ ] Implement `get_jira_activity_summary_status`
- [ ] Write and pass all view tests

### 7.5 Phase 5: URL Configuration
- [ ] Create `qm_app/urls/jira_activity_api_urls.py`
- [ ] Register in `qm_app/urls/__init__.py`
- [ ] Verify endpoints accessible

### 7.6 Phase 6: Celery Integration
- [ ] Update `quality_management/celery.py` with autodiscover
- [ ] Update `CELERY_TASK_ROUTES` in `settings.py`

### 7.7 Phase 7: Rate Limiting
- [ ] Create/update `qm_app/utils/throttles.py` with shared throttle classes (if not already exists from GitHub API)
- [ ] Update `quality_management/settings.py` with `DEFAULT_THROTTLE_RATES`
- [ ] Apply `@throttle_classes` decorators to Jira views
- [ ] Write and pass all throttling tests
- [ ] Update API documentation with rate limiting info

### 7.8 Phase 8: Documentation
- [ ] Update `JIRA_ACTIVITY_SUMMARY_README.md`
- [ ] Create `06_API_README.md` with Rate Limiting section

---

## 8. Existing Code Reuse

### 8.1 Direct Reuse

| Component | Source | Usage |
|-----------|--------|-------|
| `JiraActivitySummaryService` | `jira_activity_summary_service.py` | Core service logic |
| `summarize_jira_activity_task` | `jira_activity_tasks.py` | Existing Celery task |
| `JiraActivitySummaryRequest` | `jira_activity_summary_models.py` | Request model |
| `JiraActivitySummaryResponse` | `jira_activity_summary_models.py` | Response model |
| `ProgressUpdate`, `ProgressStage` | `jira_activity_summary_models.py` | Progress tracking |
| `ActivitySummaryCostMetrics` | `shared/models/cost_metrics.py` | Cost tracking |
| `get_storage_service` | `storage/minio_service.py` | MinIO storage |
| `StorageServiceConfig` | `storage/minio_service.py` | Storage config |

### 8.2 Pattern Reference

| Pattern | Reference File |
|---------|---------------|
| API View structure | `github_activity_views.py` |
| Request serializer | `github_serializers.py` |
| Response handling | `github_activity_views.py` |
| Celery task integration | `github_activity_tasks.py` |
| MinIO result storage | `qm_app/services/storage/result_storage_service.py` (Shared) |

---

## 9. Debug Playground

> **Review Finding:** A debug playground file is needed to manually verify the flow without HTTP layer.

**File:** `qm_app/services/jira_service/docs/jira_activity_summary/debug_playground.py`

```python
"""
Debug Playground for Jira Activity Summary API.

Run this script to manually test the task execution and result storage flow
without the HTTP layer.

Usage:
    cd /path/to/project_root
    source .venv/bin/activate
    python qm_app/services/jira_service/docs/jira_activity_summary/debug_playground.py
"""

import os
import sys
import django
from datetime import datetime, timedelta

# Setup Django environment
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))))
sys.path.insert(0, project_root)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()


def test_serializer_validation():
    """Test request serializer validation."""
    print("\n=== Testing Serializer Validation ===")
    from qm_app.serializers.jira_serializers import JiraActivitySummaryRequestSerializer
    
    # Valid request
    valid_data = {
        'start_time': (datetime.utcnow() - timedelta(days=7)).isoformat(),
        'end_time': datetime.utcnow().isoformat(),
        'user_list': ['test_user@example.com'],
        'timeout_per_user': 30
    }
    serializer = JiraActivitySummaryRequestSerializer(data=valid_data)
    print(f"Valid request: {serializer.is_valid()}")
    if not serializer.is_valid():
        print(f"Errors: {serializer.errors}")
    
    # Invalid request (end_time < start_time)
    invalid_data = {
        'start_time': datetime.utcnow().isoformat(),
        'end_time': (datetime.utcnow() - timedelta(days=7)).isoformat(),
    }
    serializer = JiraActivitySummaryRequestSerializer(data=invalid_data)
    print(f"Invalid request (end < start): {serializer.is_valid()}")
    print(f"Expected errors: {serializer.errors}")


def test_storage_logic():
    """Test result storage logic."""
    print("\n=== Testing Storage Logic ===")
    from qm_app.services.jira_service.jira_result_storage_service import (
        get_jira_result_storage_service
    )
    
    storage = get_jira_result_storage_service()
    
    # Small payload (should be inline)
    small_result = {"data": "small payload"}
    stored_ref = storage.store_result_if_large("debug-task-small", small_result)
    print(f"Small payload inline: {stored_ref.result_inline}")
    
    # Large payload (should be stored in MinIO)
    large_result = {"data": "x" * (513 * 1024)}  # > 512KB
    stored_ref = storage.store_result_if_large("debug-task-large", large_result)
    print(f"Large payload inline: {stored_ref.result_inline}")
    if not stored_ref.result_inline:
        print(f"Result stored in MinIO, URL: {stored_ref.result_url[:80]}...")


def test_api_utilities():
    """Test shared API utilities."""
    print("\n=== Testing API Utilities ===")
    from qm_app.utils.api_utils import map_celery_state, build_progress_response
    
    # Test state mapping
    print(f"SUCCESS -> {map_celery_state('SUCCESS')}")
    print(f"FAILURE -> {map_celery_state('FAILURE')}")
    print(f"FETCHING -> {map_celery_state('FETCHING')}")
    print(f"UNKNOWN_STATE -> {map_celery_state('UNKNOWN_STATE')}")
    
    # Test progress response
    info = {
        'progress_percent': 50,
        'current_user': 'test@example.com',
        'current_user_index': 2,
        'total_users': 5,
        'message': 'Fetching Jira activity...'
    }
    progress = build_progress_response(info)
    print(f"Progress response: {progress}")


def test_task_sync():
    """
    Run the Celery task synchronously for debugging.
    
    WARNING: This executes the actual task, which may take time.
    """
    print("\n=== Testing Task (Synchronous) ===")
    from qm_app.tasks.jira_activity_tasks import summarize_jira_activity_task
    
    request_dict = {
        'start_time': (datetime.utcnow() - timedelta(days=1)).isoformat(),
        'end_time': datetime.utcnow().isoformat(),
        'user_list': ['test_user@example.com'],
        'timeout_per_user': 10
    }
    
    print(f"Request: {request_dict}")
    print("Executing task synchronously (this may take a while)...")
    
    try:
        # Execute task directly (not via .delay()) for debugging
        result = summarize_jira_activity_task(request_dict)
        print(f"\nTask completed successfully!")
        print(f"Result keys: {result.keys() if isinstance(result, dict) else type(result)}")
    except Exception as e:
        print(f"\nTask failed: {e}")


def run_playground():
    """Run all playground tests."""
    print("=" * 60)
    print("Jira Activity Summary API - Debug Playground")
    print("=" * 60)
    
    test_serializer_validation()
    test_api_utilities()
    
    # Uncomment to test storage (requires MinIO connection)
    # test_storage_logic()
    
    # Uncomment to run actual task (requires Jira connection)
    # test_task_sync()
    
    print("\n" + "=" * 60)
    print("Playground completed!")
    print("=" * 60)


if __name__ == "__main__":
    run_playground()
```

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0.0 | 2026-01-14 | TDD Architect | Initial TDD plan |
| 1.1.0 | 2026-01-14 | Review Integration | Applied review findings: shared components (DRY), rate limiting notes, API utility tests, debug playground |
| 1.2.0 | 2026-01-14 | Rate Limiting Design | Added comprehensive rate limiting design per GitHub 07_RATE_LIMITING_FIX_PLAN.md: DRF throttle classes, YAML config, test cases, view decorators |
