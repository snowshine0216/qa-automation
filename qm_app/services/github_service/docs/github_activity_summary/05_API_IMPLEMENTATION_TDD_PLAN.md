# GitHub Activity Summary API - TDD Implementation Plan

## Overview

This document provides a comprehensive TDD (Test-Driven Development) implementation plan for the GitHub Activity Summary API with Celery task tracking. Based on the design in `GITHUB_ACTIVITY_SUMMARY_DESIGN.md` and following existing codebase patterns.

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
9. [Risk Report](#9-risk-report)
10. [Debug Playground](#10-debug-playground)
11. [Design Review Log](#11-design-review-log)

---

## 1. Design Decisions

### 1.1 Confirmed Decisions

| Decision | Value | Rationale |
|----------|-------|-----------|
| **Task State Storage** | Celery Built-in | Simpler approach using `self.update_state()` following `jira_activity_tasks.py` pattern |
| **Authentication** | None (AllowAny) | Public API, consistent with existing GitHub webhook endpoints |
| **Rate Limiting** | None | Not required for initial implementation |
| **Task Timeout** | Configurable (default: 30s) | Soft timeout per user; configured via `github_service.yaml` |

### 1.2 Task State Flow

```
POST /api/github/activity-summary/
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
GET /api/github/activity-summary/{task_id}/
    │
    ▼
AsyncResult(task_id) → state, info, result
```

---

## 2. API Design

### 2.1 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/github/activity-summary/` | Start a new activity summary task |
| `GET` | `/api/github/activity-summary/{task_id}/` | Poll for task status and results |

### 2.2 Request Model (POST)

```json
{
    "start_time": "2026-01-01T00:00:00+08:00",  // Optional, default: today 00:00
    "end_time": "2026-01-14T23:59:59+08:00",    // Optional, default: today 23:59
    "user_list": ["xuyin_mstr", "pchen_mstr"],   // Optional, default: from team_owner.yaml
    "repos": ["mstr-kiai/web-dossier"],          // Optional, default: per-user from team_owner.yaml
    "timezone": "Asia/Shanghai",                  // Optional, default: UTC
    "timeout_per_user": 45                        // Optional, default: from config (30s)
}
```

### 2.4 Response Model (POST - Task Started)

```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "STARTED",
    "message": "GitHub activity summary task started"
}
```

### 2.5 Response Model (GET - Polling)

#### In Progress

```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "FETCHING",
    "progress": {
        "percent": 35,
        "current_user": "xuyin_mstr",
        "current_user_index": 1,
        "total_users": 3,
        "message": "Fetching activity for xuyin_mstr..."
    }
}
```

#### Completed

```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "COMPLETED",
    "progress": {
        "percent": 100,
        "message": "Activity summarization completed"
    },
    "result": {
        "request_params": {...},
        "user_summaries": [...],
        "total_users": 3,
        "total_commits": 25,
        "total_prs": 8,
        "total_files_changed": 150,
        "total_additions": 2500,
        "total_deletions": 800,
        "cost_metrics": {...},
        "generated_at": "2026-01-14T10:30:00Z",
        "success": true
    }
}
```

#### Failed

```json
{
    "success": false,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "FAILED",
    "error": "GitHub API rate limit exceeded",
    "progress": {
        "percent": 25,
        "message": "Task failed during fetching stage"
    }
}
```

---

## 3. Configuration

### 3.1 Task Timeout Configuration

> **Design Review Response:** YAML configuration is the source of truth for all settings.
> Code defaults serve ONLY as safe fallbacks when YAML is unavailable.
> See Section 11 for review details.

**Configuration Consistency Guidelines:**
1. **YAML is the Source of Truth**: All configurable values MUST be defined in `github_service.yaml`
2. **Code Defaults are Fallbacks**: Dataclass defaults exist only for resilience when config loading fails
3. **No Silent Divergence**: When changing YAML defaults, update code fallbacks to match (or delete them)
4. **Documentation in YAML**: Use YAML comments to document expected ranges and behaviors

Add to `config/github_service.yaml`:

```yaml
# GitHub Activity Summary API Configuration
# SOURCE OF TRUTH: All defaults here; code fallbacks for resilience only
activity_summary_api:
  # Task timeout settings
  timeout:
    per_user_seconds: 30          # Default timeout per user processing (seconds). Range: 5-300
    total_task_seconds: 600       # Maximum total task duration (10 minutes)
  
  # Celery task settings
  celery:
    task_ttl_seconds: 7200        # Task result expiry (2 hours)
    soft_time_limit: 1800         # Celery soft time limit (30 minutes)
    time_limit: 3600              # Celery hard time limit (1 hour)
  
  # Result Storage Configuration (MinIO)
  # When result payload exceeds max_inline_size_kb, store in MinIO and return reference URL
  result_storage:
    enabled: true                 # Enable MinIO storage for large results (default: true)
    max_inline_size_kb: 512       # Maximum payload size (KB) before offloading to MinIO (default: 512KB)
    bucket: 'github-activity-results'      # MinIO bucket for result storage
    ttl_days: 7                   # Time-to-live for stored results (default: 7 days)
    presigned_url_expiry_hours: 24  # Presigned URL expiry (max: 168 hours)
```

### 3.2 Configuration Dataclass

```python
# File: qm_app/services/github_service/models/llm_summarization_models.py

@dataclass
class GitHubActivityAPIConfig:
    """
    Configuration for GitHub Activity Summary API.
    
    Loaded from config/github_service.yaml via ConfigurationService.
    """
    per_user_timeout: int = 30        # Timeout per user in seconds
    total_task_timeout: int = 600     # Total task timeout in seconds
    task_ttl: int = 7200              # Celery task result TTL
    soft_time_limit: int = 1800       # Celery soft time limit
    time_limit: int = 3600            # Celery hard time limit
    
    @classmethod
    def from_config(cls, config_service) -> 'GitHubActivityAPIConfig':
        """Load configuration from github_service.yaml."""
        config = config_service.get_config('github_service')
        api_config = config.get('activity_summary_api', {})
        timeout_config = api_config.get('timeout', {})
        celery_config = api_config.get('celery', {})
        
        return cls(
            per_user_timeout=timeout_config.get('per_user_seconds', 30),
            total_task_timeout=timeout_config.get('total_task_seconds', 600),
            task_ttl=celery_config.get('task_ttl_seconds', 7200),
            soft_time_limit=celery_config.get('soft_time_limit', 1800),
            time_limit=celery_config.get('time_limit', 3600),
        )
```

### 3.3 Request-Level Timeout Override

The API allows overriding the per-user timeout via request parameter:

```python
# Request with custom timeout
{
    "user_list": ["xuyin_mstr"],
    "timeout_per_user": 45  # Override default 30s
}
```

---

## 4. Data Models

### 4.1 Shared Progress Models (DRY Architecture)

> **Design Review Response:** To avoid code duplication between GitHub and Jira services,
> progress tracking models are moved to a shared module. See Section 11 for review details.

#### 4.1.1 Shared Core Module

Create a shared progress tracking module to be used by both GitHub and Jira services:

```python
# File: qm_app/services/shared/models/progress.py

"""
Shared Progress Tracking Models

Provides common progress tracking models for async task processing across services.
Used by both GitHub Activity Summary and Jira Activity Summary services.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Dict, Any


class ProgressStage(str, Enum):
    """
    Base stages for activity summary processing.
    
    Shared across GitHub and Jira services for consistent progress tracking.
    """
    STARTED = "STARTED"           # Task started, parameters resolved
    FETCHING = "FETCHING"         # Fetching activity from external API
    SUMMARIZING = "SUMMARIZING"   # Generating LLM summaries
    AGGREGATING = "AGGREGATING"   # Aggregating results
    COMPLETED = "COMPLETED"       # All processing completed
    FAILED = "FAILED"             # Processing failed with error
    TIMEOUT = "TIMEOUT"           # Task timed out


@dataclass
class ProgressUpdate:
    """
    Shared progress update for callback reporting.
    
    Designed for Celery task state updates and real-time progress tracking.
    Services can extend this for service-specific fields.
    
    Attributes:
        stage: Current processing stage (ProgressStage enum)
        progress_percent: Progress percentage (0-100)
        current_item: Index of current item being processed (1-based)
        total_items: Total number of items to process
        current_user: Identifier of user currently being processed
        message: Human-readable status message
        error: Error message if stage is FAILED
        metadata: Additional context data (e.g., partial results)
    """
    stage: ProgressStage
    progress_percent: float = 0.0
    current_item: int = 0
    total_items: int = 0
    current_user: Optional[str] = None
    message: Optional[str] = None
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Celery task state meta."""
        return {
            'stage': self.stage.value,
            'progress_percent': self.progress_percent,
            'current_item': self.current_item,
            'total_items': self.total_items,
            'current_user': self.current_user,
            'message': self.message,
            'error': self.error,
            'metadata': self.metadata,
        }

    @classmethod
    def started(cls, total_items: int, message: str = "Starting activity summary") -> 'ProgressUpdate':
        """Factory for STARTED stage."""
        return cls(
            stage=ProgressStage.STARTED,
            progress_percent=0.0,
            total_items=total_items,
            message=message
        )

    @classmethod
    def failed(cls, error: str, current_user: Optional[str] = None) -> 'ProgressUpdate':
        """Factory for FAILED stage."""
        return cls(
            stage=ProgressStage.FAILED,
            error=error,
            current_user=current_user,
            message=f"Failed: {error}"
        )

    @classmethod
    def completed(cls, total_items: int, metadata: Optional[Dict[str, Any]] = None) -> 'ProgressUpdate':
        """Factory for COMPLETED stage."""
        return cls(
            stage=ProgressStage.COMPLETED,
            progress_percent=100.0,
            current_item=total_items,
            total_items=total_items,
            message=f"Completed summary for {total_items} users",
            metadata=metadata
        )
```

#### 4.1.2 GitHub-Specific Progress Extension

For GitHub-specific progress tracking with Celery state mapping:

```python
# File: qm_app/services/github_service/models/activity_summary_models.py

from qm_app.core.models.progress import ProgressStage, ProgressUpdate
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from qm_app.services.github_service.models.llm_summarization_models import SummarizationProgress


class GitHubSummaryProgressStage(ProgressStage):
    """
    GitHub-specific progress stages.
    
    Inherits from shared ProgressStage. GitHub adds no extra stages currently,
    but can be extended if needed (e.g., FILE_CHANGES, RATE_LIMITED).
    """
    pass  # Inherits all stages from ProgressStage

### 4.2 Progress Update Dataclass with State Mapping Encapsulation

> **Design Review Response:** The state mapping logic is now encapsulated in the
> `from_summarization_progress` class method instead of inline in the Celery task.
> This keeps the task function clean and focused on orchestration.

```python
# File: qm_app/services/github_service/models/activity_summary_models.py

from dataclasses import dataclass
from typing import Optional, Dict, Any, TYPE_CHECKING

from qm_app.core.models.progress import ProgressStage, ProgressUpdate

if TYPE_CHECKING:
    from qm_app.services.github_service.models.llm_summarization_models import SummarizationProgress


# State mapping from internal SummarizationStage to Celery-compatible ProgressStage
# Centralized here to avoid duplication in Celery task
_STAGE_MAPPING: Dict[str, ProgressStage] = {
    'INITIALIZING': ProgressStage.STARTED,
    'FETCHING_ACTIVITY': ProgressStage.FETCHING,
    'GENERATING_SUMMARY': ProgressStage.SUMMARIZING,
    'BATCH_PROCESSING': ProgressStage.SUMMARIZING,
    'SYNTHESIZING': ProgressStage.SUMMARIZING,
    'AGGREGATING': ProgressStage.AGGREGATING,
    'COMPLETED': ProgressStage.COMPLETED,
    'FAILED': ProgressStage.FAILED,
}


@dataclass
class GitHubSummaryProgressUpdate(ProgressUpdate):
    """
    GitHub-specific progress update for Celery task state and polling API.
    
    Extends shared ProgressUpdate with GitHub-specific fields.
    Encapsulates state mapping logic for clean Celery task integration.
    
    Additional Attributes:
        current_user_index: Index of current user being processed (0-based)
        total_users: Total number of users to process
        current_batch: Current batch number in LLM processing
        total_batches: Total batches to process
        timed_out_users: List of users that timed out during processing
    """
    current_user_index: int = 0
    total_users: int = 0
    current_batch: int = 0
    total_batches: int = 0
    timed_out_users: Optional[list] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Celery meta and API response."""
        base_dict = super().to_dict()
        base_dict.update({
            'current_user_index': self.current_user_index,
            'total_users': self.total_users,
            'current_batch': self.current_batch,
            'total_batches': self.total_batches,
        })
        if self.timed_out_users:
            base_dict['timed_out_users'] = self.timed_out_users
        return base_dict
    
    @classmethod
    def from_summarization_progress(cls, progress: 'SummarizationProgress') -> 'GitHubSummaryProgressUpdate':
        """
        Factory to convert from service's SummarizationProgress.
        
        ENCAPSULATES STATE MAPPING: This is the single source of truth for
        mapping internal SummarizationStage to Celery-compatible ProgressStage.
        The Celery task should call this method instead of defining inline mappings.
        
        Args:
            progress: SummarizationProgress from the service layer
            
        Returns:
            GitHubSummaryProgressUpdate suitable for Celery state update
        """
        stage = _STAGE_MAPPING.get(
            progress.stage.value if hasattr(progress.stage, 'value') else str(progress.stage),
            ProgressStage.STARTED
        )
        return cls(
            stage=stage,
            progress_percent=progress.percent_complete,
            current_item=progress.current_user_index,
            total_items=progress.total_users,
            current_user=progress.current_user,
            current_user_index=progress.current_user_index,
            total_users=progress.total_users,
            current_batch=progress.current_batch,
            total_batches=progress.total_batches,
            message=progress.message,
            error=progress.error_message if hasattr(progress, 'error_message') else None
        )
    
    def to_celery_state(self) -> str:
        """
        Convert to Celery task state string.
        
        This method provides the state string for Celery's update_state() call.
        """
        celery_state_mapping = {
            ProgressStage.STARTED: 'STARTED',
            ProgressStage.FETCHING: 'FETCHING',
            ProgressStage.SUMMARIZING: 'SUMMARIZING',
            ProgressStage.AGGREGATING: 'AGGREGATING',
            ProgressStage.COMPLETED: 'SUCCESS',
            ProgressStage.FAILED: 'FAILURE',
            ProgressStage.TIMEOUT: 'TIMEOUT',
        }
        return celery_state_mapping.get(self.stage, 'PROGRESS')
    
    @classmethod
    def started(cls, total_users: int) -> 'GitHubSummaryProgressUpdate':
        """Factory for STARTED stage."""
        return cls(
            stage=ProgressStage.STARTED,
            progress_percent=0.0,
            total_users=total_users,
            total_items=total_users,
            message=f"Starting activity summary for {total_users} users"
        )
    
    @classmethod
    def failed(cls, error: str) -> 'GitHubSummaryProgressUpdate':
        """Factory for FAILED stage."""
        return cls(
            stage=ProgressStage.FAILED,
            error=error,
            message=f"Task failed: {error}"
        )
```

### 4.3 API Serializers

```python
# File: qm_app/serializers/github_serializers.py

from rest_framework import serializers
from datetime import datetime

class GitHubActivitySummaryRequestSerializer(serializers.Serializer):
    """
    Serializer for GitHub activity summary request validation.
    
    Follows patterns from visual_diff_serializers.py and aba_serializers.py.
    """
    start_time = serializers.DateTimeField(
        required=False,
        help_text="Start of time range (ISO format). Default: today 00:00:00"
    )
    end_time = serializers.DateTimeField(
        required=False,
        help_text="End of time range (ISO format). Default: today 23:59:59"
    )
    user_list = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        allow_empty=True,
        help_text="List of GitHub usernames. Default: from team_owner.yaml"
    )
    repos = serializers.ListField(
        child=serializers.CharField(max_length=200),
        required=False,
        allow_empty=True,
        help_text="List of repos (owner/repo format). Default: from auto_approve.yaml"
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
        help_text="Timeout per user in seconds. Default: from config (30s). Range: 5-300"
    )
    
    # Input Validation Limit: Maximum number of users per request
    # Addresses "Input Validation Limits" gap from review findings
    MAX_USER_COUNT = 50  # Configurable via github_service.yaml api.max_user_count
    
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
    
    def validate_repos(self, value):
        """Validate repo format (owner/repo)."""
        if value:
            for repo in value:
                if '/' not in repo:
                    raise serializers.ValidationError(
                        f"Invalid repo format: {repo}. Use 'owner/repo' format"
                    )
        return value
    
    def validate_user_list(self, value):
        """
        Validate user list size.
        
        Enforces MAX_USER_COUNT limit to prevent resource exhaustion.
        This addresses the "Input Validation Limits" gap from review findings.
        See: 05_API_IMPLEMENTATION_REVIEW_FINDINGS.md Section 3 - Test Verification
        """
        if value and len(value) > self.MAX_USER_COUNT:
            raise serializers.ValidationError(
                f"user_list cannot exceed {self.MAX_USER_COUNT} users. "
                f"Received: {len(value)} users. Split into multiple requests."
                    )
        return value


class GitHubActivitySummaryStartResponseSerializer(serializers.Serializer):
    """Response serializer for task start."""
    success = serializers.BooleanField()
    task_id = serializers.CharField()
    status = serializers.CharField()
    message = serializers.CharField()


class GitHubActivityProgressSerializer(serializers.Serializer):
    """Serializer for progress information."""
    percent = serializers.FloatField()
    current_user = serializers.CharField(required=False, allow_null=True)
    current_user_index = serializers.IntegerField(required=False)
    total_users = serializers.IntegerField(required=False)
    message = serializers.CharField(required=False)


class GitHubActivitySummaryStatusResponseSerializer(serializers.Serializer):
    """Response serializer for task status polling."""
    success = serializers.BooleanField()
    task_id = serializers.CharField()
    status = serializers.CharField()
    progress = GitHubActivityProgressSerializer(required=False)
    result = serializers.DictField(required=False, allow_null=True)
    result_url = serializers.URLField(required=False, allow_null=True, help_text="Presigned URL to full result (when payload is large)")
    result_inline = serializers.BooleanField(required=False, help_text="True if result is inline, False if stored in MinIO")
    error = serializers.CharField(required=False, allow_null=True)
```

### 4.4 Result Storage for Large Payloads

> **Design Review Response:** Addresses the "Celery Result Payload Size" risk from Section 2
> of the review findings. Large payloads are stored in MinIO with presigned URL references.

#### 4.4.1 Problem Statement

The `GitHubActivitySummaryResponse` includes a list of `user_summaries`. When processing a large team
or long timeframe, the JSON payload could exceed the strict size limits of Celery result backends
(e.g., Redis default limits, typically 512KB-1MB depending on configuration).

#### 4.4.2 Solution Design: Hybrid Result Storage

Implement a hybrid approach where:
1. **Small payloads** (≤ `max_inline_size_kb`): Returned inline in Celery result
2. **Large payloads** (> `max_inline_size_kb`): Stored in MinIO with presigned URL reference

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Result Storage Flow                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Celery Task Completion                                                  │
│         │                                                                │
│         ▼                                                                │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │              Serialize response to JSON                          │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│         │                                                                │
│         ▼                                                                │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │   payload_size = len(json_result)                                │   │
│  │   if payload_size > max_inline_size_kb * 1024:                   │   │
│  │       → Store in MinIO, return reference                         │   │
│  │   else:                                                          │   │
│  │       → Return inline                                            │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│         │                                                                │
│         ├──────────────────────────────────────────┐                    │
│         ▼                                          ▼                    │
│  ┌──────────────────────┐              ┌──────────────────────────┐    │
│  │  Inline Result       │              │  MinIO Reference Result  │    │
│  │  {                   │              │  {                       │    │
│  │    "result": {...},  │              │    "result": null,       │    │
│  │    "result_url": null│              │    "result_url": "...",  │    │
│  │    "result_inline":  │              │    "result_inline":      │    │
│  │       true           │              │       false              │    │
│  │  }                   │              │  }                       │    │
│  └──────────────────────┘              └──────────────────────────┘    │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 4.4.3 Result Storage Configuration

```python
# File: qm_app/services/github_service/models/llm_summarization_models.py

from dataclasses import dataclass


@dataclass
class GitHubResultStorageConfig:
    """
    Configuration for storing large Celery task results in MinIO.
    
    When result payload exceeds max_inline_size_kb, the full result is stored
    in MinIO and a presigned URL reference is returned instead.
    
    This addresses the Celery Result Payload Size risk where large
    GitHubActivitySummaryResponse payloads could exceed Redis limits.
    
    Attributes:
        enabled: Whether MinIO storage is enabled (default: True)
        max_inline_size_kb: Maximum payload size in KB before storing in MinIO
        bucket: MinIO bucket name for result storage
        ttl_days: Days to retain stored results
        presigned_url_expiry_hours: Hours until presigned URL expires
    """
    enabled: bool = True
    max_inline_size_kb: int = 512  # 512 KB default threshold
    bucket: str = 'github-activity-results'
    ttl_days: int = 7
    presigned_url_expiry_hours: int = 24
    
    @classmethod
    def from_config(cls, config_service) -> 'GitHubResultStorageConfig':
        """Load configuration from github_service.yaml."""
        config = config_service.get_config('github_service')
        api_config = config.get('activity_summary_api', {})
        storage_config = api_config.get('result_storage', {})
        
        return cls(
            enabled=storage_config.get('enabled', True),
            max_inline_size_kb=storage_config.get('max_inline_size_kb', 512),
            bucket=storage_config.get('bucket', 'github-activity-results'),
            ttl_days=storage_config.get('ttl_days', 7),
            presigned_url_expiry_hours=storage_config.get('presigned_url_expiry_hours', 24),
        )
```

#### 4.4.4 Result Storage Service

```python
# File: qm_app/services/github_service/result_storage_service.py

"""
GitHub Activity Result Storage Service

Handles storing large Celery task results in MinIO to avoid exceeding
Redis result backend size limits.

Usage:
    from qm_app.services.github_service.result_storage_service import (
        GitHubResultStorageService
    )
    
    storage = GitHubResultStorageService()
    
    # Store result and get reference (or inline result)
    stored_result = storage.store_result_if_large(
        task_id='550e8400-...',
        result_dict={...}
    )
    
    # Retrieve result from MinIO
    result_dict = storage.retrieve_result(task_id='550e8400-...')
"""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Any, Optional
from qm_app.utils.logger import app_logger as logger



@dataclass
class StoredResultReference:
    """
    Reference to a result stored in MinIO.
    
    Attributes:
        task_id: Celery task ID
        result_inline: True if result is inline, False if stored in MinIO
        result: Inline result dict (if result_inline=True)
        result_url: Presigned URL to retrieve result (if result_inline=False)
        stored_at: Timestamp when result was stored
        expires_at: Timestamp when presigned URL expires
    """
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


class GitHubResultStorageService:
    """
    Service for storing large GitHub activity summary results in MinIO.
    
    Implements hybrid storage pattern:
    - Small results (≤ max_inline_size_kb) returned inline
    - Large results stored in MinIO with presigned URL reference
    """
    
    def __init__(self, config: 'GitHubResultStorageConfig' = None):
        """
        Initialize result storage service.
        
        Args:
            config: Storage configuration (loads from YAML if not provided)
        """
        # from qm_app.services.github_service.models.llm_summarization_models import (
        #     GitHubResultStorageConfig
        # )
        # from from qm_app.services.configuration_service import ConfigurationService import ConfigurationService
        # 
        # if config is None:
        #     config = GitHubResultStorageConfig.from_config(ConfigurationService())
        # 
        # self.config = config
        # self._storage_service = None  # Lazy initialization
        pass  # Stub
    
    @property
    def storage_service(self) -> 'MinIOStorageService':
        """Lazy-load MinIO storage service."""
        # if self._storage_service is None:
        #     from qm_app.services.storage import get_storage_service
        #     self._storage_service = get_storage_service(
        #         bucket_name=self.config.bucket,
        #         ttl_days=self.config.ttl_days
        #     )
        # return self._storage_service
        pass  # Stub
    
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
        # # Serialize to JSON and check size
        # json_result = json.dumps(result_dict, default=str)
        # payload_size_kb = len(json_result.encode('utf-8')) / 1024
        # 
        # if not self.config.enabled or payload_size_kb <= self.config.max_inline_size_kb:
        #     # Return inline result
        #     logger.debug(f"Task {task_id}: Inline result ({payload_size_kb:.1f} KB)")
        #     return StoredResultReference(
        #         task_id=task_id,
        #         result_inline=True,
        #         result=result_dict
        #     )
        # 
        # # Store in MinIO
        # object_key = self._build_object_key(task_id)
        # self.storage_service.save_file(
        #     object_key=object_key,
        #     file_data=json_result.encode('utf-8'),
        #     content_type='application/json',
        #     metadata={
        #         'task_id': task_id,
        #         'stored_at': datetime.utcnow().isoformat(),
        #         'payload_size_kb': str(payload_size_kb)
        #     }
        # )
        # 
        # # Generate presigned URL
        # result_url = self.storage_service.get_presigned_url(
        #     object_key=object_key,
        #     expiry_hours=self.config.presigned_url_expiry_hours
        # )
        # 
        # stored_at = datetime.utcnow()
        # expires_at = stored_at + timedelta(hours=self.config.presigned_url_expiry_hours)
        # 
        # logger.info(
        #     f"Task {task_id}: Large result stored in MinIO ({payload_size_kb:.1f} KB), "
        #     f"URL expires at {expires_at.isoformat()}"
        # )
        # 
        # return StoredResultReference(
        #     task_id=task_id,
        #     result_inline=False,
        #     result_url=result_url,
        #     stored_at=stored_at,
        #     expires_at=expires_at
        # )
        pass  # Stub
    
    def retrieve_result(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve result from MinIO.
        
        Args:
            task_id: Celery task ID
            
        Returns:
            Result dictionary or None if not found
        """
        # object_key = self._build_object_key(task_id)
        # file_data = self.storage_service.get_file(object_key)
        # 
        # if file_data is None:
        #     logger.warning(f"Task {task_id}: Result not found in MinIO")
        #     return None
        # 
        # return json.loads(file_data.decode('utf-8'))
        pass  # Stub
    
    def _build_object_key(self, task_id: str) -> str:
        """Build MinIO object key for task result."""
        # Organize by date for easier management
        # date_prefix = datetime.utcnow().strftime('%Y/%m/%d')
        # return f"activity-results/{date_prefix}/{task_id}.json"
        pass  # Stub
```

#### 4.4.5 Integration with Celery Task

The Celery task should use the result storage service before returning:

```python
# In qm_app/tasks/github_activity_tasks.py

@shared_task(bind=True, name='github.summarize_activity', ...)
def summarize_github_activity_task(self, request_dict: dict) -> dict:
    # ... existing logic ...
    
    # Before returning, handle large payload storage
    # from qm_app.services.github_service.result_storage_service import (
    #     GitHubResultStorageService
    # )
    # 
    # result_dict = response.to_dict()
    # 
    # # Store in MinIO if large
    # storage_service = GitHubResultStorageService()
    # stored_ref = storage_service.store_result_if_large(
    #     task_id=self.request.id,
    #     result_dict=result_dict
    # )
    # 
    # return stored_ref.to_dict()
    pass  # Stub
```

#### 4.4.6 API Response Handling

The polling API view should handle both inline and stored results:

```python
# In qm_app/views/github_views/github_activity_views.py

def get_github_activity_summary_status(request, task_id):
    # ... existing logic ...
    
    # Handle result format
    # if result.state == 'SUCCESS':
    #     task_result = result.result
    #     
    #     if task_result.get('result_inline', True):
    #         # Inline result
    #         response['result'] = task_result.get('result')
    #     else:
    #         # Result stored in MinIO
    #         response['result_url'] = task_result.get('result_url')
    #         response['result_inline'] = False
    #         response['expires_at'] = task_result.get('expires_at')
    #     
    #     response['progress'] = {'percent': 100, 'message': 'Completed'}
    pass  # Stub
```

---

## 5. Test Cases

### 5.1 Unit Tests - Serializers

```python
# File: qm_app/services/github_service/tests/test_github_activity_api_serializers.py

import pytest
from datetime import datetime, timedelta
from rest_framework.exceptions import ValidationError as DRFValidationError

# Tests will import from actual implementation
# from qm_app.services.github_service.serializers import GitHubActivitySummaryRequestSerializer


class TestGitHubActivitySummaryRequestSerializer:
    """Unit tests for request serializer validation."""
    
    # ========== Happy Path Tests ==========
    
    def test_valid_request_with_all_fields(self):
        """Test valid request with all optional fields provided."""
        data = {
            'start_time': '2026-01-01T00:00:00+08:00',
            'end_time': '2026-01-14T23:59:59+08:00',
            'user_list': ['xuyin_mstr', 'pchen_mstr'],
            'repos': ['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
            'timezone': 'Asia/Shanghai'
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert serializer.is_valid(), serializer.errors
        # validated = serializer.validated_data
        # assert len(validated['user_list']) == 2
        # assert validated['timezone'] == 'Asia/Shanghai'
        pass  # Stub - implement when serializer is created
    
    def test_valid_request_with_defaults(self):
        """Test valid request using all default values (empty body)."""
        data = {}
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert serializer.is_valid(), serializer.errors
        # assert serializer.validated_data.get('timezone') == 'UTC'
        pass  # Stub
    
    def test_valid_request_partial_fields(self):
        """Test valid request with only some fields provided."""
        data = {
            'user_list': ['xuyin_mstr'],
            'timezone': 'America/New_York'
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert serializer.is_valid(), serializer.errors
        pass  # Stub
    
    # ========== Negative Path Tests ==========
    
    def test_invalid_time_range_end_before_start(self):
        """Test that end_time before start_time raises validation error."""
        data = {
            'start_time': '2026-01-14T00:00:00Z',
            'end_time': '2026-01-01T00:00:00Z'  # Before start
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert not serializer.is_valid()
        # assert 'end_time' in serializer.errors
        pass  # Stub
    
    def test_invalid_timezone(self):
        """Test that invalid timezone raises validation error."""
        data = {
            'timezone': 'Invalid/Timezone'
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert not serializer.is_valid()
        # assert 'timezone' in serializer.errors
        pass  # Stub
    
    def test_invalid_repo_format(self):
        """Test that invalid repo format (missing /) raises validation error."""
        data = {
            'repos': ['web-dossier']  # Missing owner/
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert not serializer.is_valid()
        # assert 'repos' in serializer.errors
        pass  # Stub
    
    def test_invalid_datetime_format(self):
        """Test that invalid datetime format raises validation error."""
        data = {
            'start_time': 'not-a-datetime'
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert not serializer.is_valid()
        # assert 'start_time' in serializer.errors
        pass  # Stub
    
    # ========== Edge Cases ==========
    
    def test_empty_user_list_allowed(self):
        """Test that empty user list is valid (uses defaults)."""
        data = {
            'user_list': []
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert serializer.is_valid(), serializer.errors
        pass  # Stub
    
    def test_same_start_and_end_time(self):
        """Test that same start and end time is valid."""
        data = {
            'start_time': '2026-01-14T12:00:00Z',
            'end_time': '2026-01-14T12:00:00Z'
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert serializer.is_valid(), serializer.errors
        pass  # Stub
    
    # ========== Timeout Tests ==========
    
    def test_valid_timeout_per_user(self):
        """Test that valid timeout_per_user is accepted."""
        data = {
            'timeout_per_user': 45
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert serializer.is_valid(), serializer.errors
        # assert serializer.validated_data['timeout_per_user'] == 45
        pass  # Stub
    
    def test_timeout_below_minimum_rejected(self):
        """Test that timeout below 5 seconds is rejected."""
        data = {
            'timeout_per_user': 2  # Below minimum of 5
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert not serializer.is_valid()
        # assert 'timeout_per_user' in serializer.errors
        pass  # Stub
    
    def test_timeout_above_maximum_rejected(self):
        """Test that timeout above 300 seconds is rejected."""
        data = {
            'timeout_per_user': 500  # Above maximum of 300
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert not serializer.is_valid()
        # assert 'timeout_per_user' in serializer.errors
        pass  # Stub
    
    # ========== Input Validation Limits Tests ==========
    # These tests address the "Input Validation Limits" gap from the review findings.
    # See: 05_API_IMPLEMENTATION_REVIEW_FINDINGS.md Section 3 - Test Verification
    
    def test_large_user_list_handling_rejects_over_limit(self):
        """
        Test that an excessively large user list (e.g., 1000 users) is rejected.
        
        The serializer should enforce a max_user_count limit to prevent
        resource exhaustion and ensure predictable API behavior.
        
        Expected: Validation error when user_list exceeds MAX_USER_COUNT (default: 50)
        """
        data = {
            'user_list': [f'user_{i}' for i in range(1000)]  # 1000 users
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert not serializer.is_valid()
        # assert 'user_list' in serializer.errors
        # assert 'maximum' in str(serializer.errors['user_list']).lower() or \
        #        'exceed' in str(serializer.errors['user_list']).lower()
        pass  # Stub
    
    def test_large_user_list_at_limit_accepted(self):
        """
        Test that user list at exactly the maximum limit is accepted.
        
        MAX_USER_COUNT default is 50 (configurable in github_service.yaml).
        """
        data = {
            'user_list': [f'user_{i}' for i in range(50)]  # Exactly at limit
        }
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert serializer.is_valid(), serializer.errors
        pass  # Stub
    
    def test_default_timeout_from_config(self):
        """Test that missing timeout uses config default (30s)."""
        data = {}
        # serializer = GitHubActivitySummaryRequestSerializer(data=data)
        # assert serializer.is_valid()
        # Timeout not in validated_data - will be loaded from config
        pass  # Stub
```

### 5.2 Unit Tests - Progress Models

```python
# File: qm_app/services/github_service/tests/test_github_activity_progress_models.py

import pytest
from datetime import datetime

# Tests will import from actual implementation
# from qm_app.services.github_service.models.activity_summary_models import (
#     GitHubSummaryProgressStage,
#     GitHubSummaryProgressUpdate
# )


class TestGitHubSummaryProgressStage:
    """Unit tests for progress stage enum."""
    
    def test_stage_values(self):
        """Verify all expected stage values exist."""
        # assert GitHubSummaryProgressStage.STARTED.value == "STARTED"
        # assert GitHubSummaryProgressStage.FETCHING.value == "FETCHING"
        # assert GitHubSummaryProgressStage.SUMMARIZING.value == "SUMMARIZING"
        # assert GitHubSummaryProgressStage.COMPLETED.value == "COMPLETED"
        # assert GitHubSummaryProgressStage.FAILED.value == "FAILED"
        pass  # Stub
    
    def test_stage_is_string_enum(self):
        """Verify stage enum inherits from str for JSON serialization."""
        # assert isinstance(GitHubSummaryProgressStage.STARTED, str)
        pass  # Stub


class TestGitHubSummaryProgressUpdate:
    """Unit tests for progress update dataclass."""
    
    def test_to_dict_serialization(self):
        """Test that to_dict produces correct structure."""
        # update = GitHubSummaryProgressUpdate(
        #     stage=GitHubSummaryProgressStage.FETCHING,
        #     percent=35.0,
        #     current_user='xuyin_mstr',
        #     current_user_index=1,
        #     total_users=3,
        #     message='Fetching activity...'
        # )
        # result = update.to_dict()
        # assert result['stage'] == 'FETCHING'
        # assert result['percent'] == 35.0
        # assert result['current_user'] == 'xuyin_mstr'
        pass  # Stub
    
    def test_factory_started(self):
        """Test started() factory method."""
        # update = GitHubSummaryProgressUpdate.started(total_users=5)
        # assert update.stage == GitHubSummaryProgressStage.STARTED
        # assert update.percent == 0.0
        # assert update.total_users == 5
        pass  # Stub
    
    def test_factory_failed(self):
        """Test failed() factory method."""
        # update = GitHubSummaryProgressUpdate.failed("Connection timeout")
        # assert update.stage == GitHubSummaryProgressStage.FAILED
        # assert update.error == "Connection timeout"
        pass  # Stub
```

### 5.3 Unit Tests - Result Storage Service

```python
# File: qm_app/services/github_service/tests/test_github_result_storage_service.py

import pytest
import json
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

# Tests will import from actual implementation
# from qm_app.services.github_service.result_storage_service import (
#     GitHubResultStorageService,
#     StoredResultReference
# )
# from qm_app.services.github_service.models.llm_summarization_models import (
#     GitHubResultStorageConfig
# )


class TestStoredResultReference:
    """Unit tests for StoredResultReference dataclass."""
    
    def test_to_dict_inline_result(self):
        """Test to_dict produces correct structure for inline results."""
        # ref = StoredResultReference(
        #     task_id='test-task-123',
        #     result_inline=True,
        #     result={'success': True, 'user_summaries': []}
        # )
        # result = ref.to_dict()
        # assert result['task_id'] == 'test-task-123'
        # assert result['result_inline'] is True
        # assert 'result' in result
        # assert 'result_url' not in result
        pass  # Stub
    
    def test_to_dict_minio_reference(self):
        """Test to_dict produces correct structure for MinIO-stored results."""
        # stored_at = datetime.utcnow()
        # expires_at = stored_at + timedelta(hours=24)
        # ref = StoredResultReference(
        #     task_id='test-task-456',
        #     result_inline=False,
        #     result_url='https://minio.example.com/...',
        #     stored_at=stored_at,
        #     expires_at=expires_at
        # )
        # result = ref.to_dict()
        # assert result['task_id'] == 'test-task-456'
        # assert result['result_inline'] is False
        # assert 'result_url' in result
        # assert 'result' not in result
        # assert 'stored_at' in result
        # assert 'expires_at' in result
        pass  # Stub


class TestGitHubResultStorageConfig:
    """Unit tests for result storage configuration."""
    
    def test_default_values(self):
        """Test default configuration values."""
        # config = GitHubResultStorageConfig()
        # assert config.enabled is True
        # assert config.max_inline_size_kb == 512
        # assert config.bucket == 'github-activity-results'
        # assert config.ttl_days == 7
        # assert config.presigned_url_expiry_hours == 24
        pass  # Stub
    
    def test_from_config_loads_yaml(self):
        """Test configuration loads from YAML file."""
        # mock_config_service = MagicMock()
        # mock_config_service.get_config.return_value = {
        #     'activity_summary_api': {
        #         'result_storage': {
        #             'enabled': True,
        #             'max_inline_size_kb': 256,
        #             'bucket': 'custom-bucket'
        #         }
        #     }
        # }
        # config = GitHubResultStorageConfig.from_config(mock_config_service)
        # assert config.max_inline_size_kb == 256
        # assert config.bucket == 'custom-bucket'
        pass  # Stub


class TestGitHubResultStorageService:
    """Unit tests for result storage service."""
    
    @pytest.fixture
    def mock_config(self):
        """Create mock configuration."""
        # return GitHubResultStorageConfig(
        #     enabled=True,
        #     max_inline_size_kb=1,  # 1KB for testing
        #     bucket='test-bucket',
        #     ttl_days=7,
        #     presigned_url_expiry_hours=24
        # )
        pass  # Stub
    
    @pytest.fixture
    def mock_storage_service(self):
        """Create mock MinIO storage service."""
        mock = MagicMock()
        mock.save_file.return_value = None
        mock.get_presigned_url.return_value = 'https://minio.test/result.json'
        mock.get_file.return_value = b'{"success": true}'
        return mock
    
    # ========== Happy Path Tests ==========
    
    def test_small_payload_returns_inline(self, mock_config, mock_storage_service):
        """Test that small payloads are returned inline without MinIO storage."""
        # service = GitHubResultStorageService(config=mock_config)
        # service._storage_service = mock_storage_service
        # 
        # small_result = {'success': True}  # < 1KB
        # stored_ref = service.store_result_if_large(
        #     task_id='task-small',
        #     result_dict=small_result
        # )
        # 
        # assert stored_ref.result_inline is True
        # assert stored_ref.result == small_result
        # assert stored_ref.result_url is None
        # mock_storage_service.save_file.assert_not_called()
        pass  # Stub
    
    def test_large_payload_stored_in_minio(self, mock_config, mock_storage_service):
        """Test that large payloads are stored in MinIO with URL reference."""
        # service = GitHubResultStorageService(config=mock_config)
        # service._storage_service = mock_storage_service
        # 
        # # Create payload larger than 1KB threshold
        # large_result = {
        #     'success': True,
        #     'user_summaries': [{'data': 'x' * 2000}]  # > 1KB
        # }
        # stored_ref = service.store_result_if_large(
        #     task_id='task-large',
        #     result_dict=large_result
        # )
        # 
        # assert stored_ref.result_inline is False
        # assert stored_ref.result_url is not None
        # assert stored_ref.result is None
        # mock_storage_service.save_file.assert_called_once()
        # mock_storage_service.get_presigned_url.assert_called_once()
        pass  # Stub
    
    def test_retrieve_result_from_minio(self, mock_config, mock_storage_service):
        """Test retrieving stored result from MinIO."""
        # service = GitHubResultStorageService(config=mock_config)
        # service._storage_service = mock_storage_service
        # mock_storage_service.get_file.return_value = json.dumps(
        #     {'success': True, 'total_users': 5}
        # ).encode('utf-8')
        # 
        # result = service.retrieve_result(task_id='task-123')
        # 
        # assert result is not None
        # assert result['success'] is True
        # assert result['total_users'] == 5
        pass  # Stub
    
    # ========== Negative Path Tests ==========
    
    def test_retrieve_nonexistent_returns_none(self, mock_config, mock_storage_service):
        """Test that retrieving non-existent result returns None."""
        # service = GitHubResultStorageService(config=mock_config)
        # service._storage_service = mock_storage_service
        # mock_storage_service.get_file.return_value = None
        # 
        # result = service.retrieve_result(task_id='nonexistent-task')
        # assert result is None
        pass  # Stub
    
    def test_disabled_storage_always_returns_inline(self, mock_storage_service):
        """Test that disabled storage always returns inline result."""
        # config = GitHubResultStorageConfig(enabled=False, max_inline_size_kb=0)
        # service = GitHubResultStorageService(config=config)
        # service._storage_service = mock_storage_service
        # 
        # large_result = {'data': 'x' * 10000}  # Large payload
        # stored_ref = service.store_result_if_large(
        #     task_id='task-disabled',
        #     result_dict=large_result
        # )
        # 
        # assert stored_ref.result_inline is True
        # mock_storage_service.save_file.assert_not_called()
        pass  # Stub
    
    # ========== Edge Cases ==========
    
    def test_exactly_at_threshold_returns_inline(self, mock_config, mock_storage_service):
        """Test that payload exactly at threshold is returned inline."""
        # Payload at exactly max_inline_size_kb should be inline (<=)
        # service = GitHubResultStorageService(config=mock_config)
        # service._storage_service = mock_storage_service
        # 
        # # Create payload exactly at 1KB
        # threshold_result = {'data': 'x' * 1024}
        # stored_ref = service.store_result_if_large(
        #     task_id='task-threshold',
        #     result_dict=threshold_result
        # )
        # 
        # assert stored_ref.result_inline is True
        pass  # Stub
    
    def test_object_key_includes_date_prefix(self, mock_config):
        """Test that object key includes date prefix for organization."""
        # service = GitHubResultStorageService(config=mock_config)
        # object_key = service._build_object_key('task-123')
        # 
        # # Should contain date components
        # today = datetime.utcnow().strftime('%Y/%m/%d')
        # assert today in object_key
        # assert 'task-123' in object_key
        # assert object_key.endswith('.json')
        pass  # Stub
    
    def test_presigned_url_expiry_is_set(self, mock_config, mock_storage_service):
        """Test that presigned URL has correct expiry."""
        # service = GitHubResultStorageService(config=mock_config)
        # service._storage_service = mock_storage_service
        # 
        # large_result = {'data': 'x' * 2000}
        # stored_ref = service.store_result_if_large(
        #     task_id='task-expiry',
        #     result_dict=large_result
        # )
        # 
        # # Verify expiry time calculation
        # assert stored_ref.expires_at is not None
        # expected_delta = timedelta(hours=mock_config.presigned_url_expiry_hours)
        # actual_delta = stored_ref.expires_at - stored_ref.stored_at
        # assert actual_delta == expected_delta
        pass  # Stub
```

### 5.4 Integration Tests - Celery Task

```python
# File: qm_app/services/github_service/tests/test_github_activity_celery_task.py

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from celery.result import AsyncResult

# Import after implementation
# from qm_app.tasks.github_activity_tasks import summarize_github_activity_task


class TestSummarizeGitHubActivityTask:
    """Integration tests for Celery task."""
    
    @pytest.fixture
    def mock_service(self):
        """Create mock GitHubActivitySummaryService."""
        with patch('qm_app.tasks.github_activity_tasks.GitHubActivitySummaryService') as mock:
            service_instance = MagicMock()
            mock.return_value = service_instance
            yield service_instance
    
    @pytest.fixture
    def sample_request_dict(self):
        """Sample request dictionary."""
        return {
            'start_time': '2026-01-01T00:00:00Z',
            'end_time': '2026-01-14T23:59:59Z',
            'user_list': ['xuyin_mstr'],
            'repos': ['mstr-kiai/web-dossier'],
            'timezone': 'UTC'
        }
    
    # ========== Happy Path Tests ==========
    
    def test_task_executes_successfully(self, mock_service, sample_request_dict):
        """Test task completes successfully with valid request."""
        # Mock successful response
        # mock_response = MagicMock()
        # mock_response.to_dict.return_value = {'success': True, 'user_summaries': []}
        # mock_service.summarize_activity.return_value = mock_response
        
        # result = summarize_github_activity_task(sample_request_dict)
        # assert result['success'] is True
        pass  # Stub
    
    def test_task_updates_progress_during_execution(self, mock_service, sample_request_dict):
        """Test task calls update_state with progress during execution."""
        # Verify that self.update_state is called with FETCHING, SUMMARIZING stages
        pass  # Stub
    
    def test_task_parses_datetime_strings_correctly(self, mock_service, sample_request_dict):
        """Test datetime strings in request are correctly parsed."""
        # Verify GitHubActivitySummaryRequest receives datetime objects
        pass  # Stub
    
    def test_task_uses_default_values_when_not_provided(self, mock_service):
        """Test task works with empty request (uses defaults)."""
        # request_dict = {}
        # result = summarize_github_activity_task(request_dict)
        # Verify service was called (defaults applied by service)
        pass  # Stub
    
    # ========== Negative Path Tests ==========
    
    def test_task_fails_on_service_exception(self, mock_service, sample_request_dict):
        """Test task properly handles service exceptions."""
        # mock_service.summarize_activity.side_effect = Exception("API Error")
        # with pytest.raises(Exception):
        #     summarize_github_activity_task(sample_request_dict)
        # Verify task state updated to FAILURE
        pass  # Stub
    
    def test_task_handles_invalid_datetime_format(self, mock_service):
        """Test task fails gracefully with invalid datetime format."""
        # request_dict = {'start_time': 'invalid-date'}
        # with pytest.raises(ValueError):
        #     summarize_github_activity_task(request_dict)
        pass  # Stub
    
    # ========== Edge Cases ==========
    
    def test_task_with_empty_user_list_uses_defaults(self, mock_service):
        """Test empty user_list triggers loading from config."""
        # request_dict = {'user_list': []}
        # result = summarize_github_activity_task(request_dict)
        # Verify service loads users from team_owner.yaml
        pass  # Stub
    
    def test_task_celery_task_id_is_set(self, mock_service, sample_request_dict):
        """Test Celery task ID is properly set and accessible."""
        pass  # Stub
    
    # ========== Timeout State Coverage Tests ==========
    # These tests address the "Timeout State Coverage" gap from the review findings.
    # See: 05_API_IMPLEMENTATION_REVIEW_FINDINGS.md Section 3 - Test Verification
    
    def test_task_execution_timeout(self, mock_service, sample_request_dict):
        """
        Test that if the service takes too long (simulated), the task completes
        with status TIMEOUT rather than just failing.
        
        This verifies the specific transition to the TIMEOUT state defined in
        the ProgressStage enum.
        """
        # from celery.exceptions import SoftTimeLimitExceeded
        # 
        # # Simulate SoftTimeLimitExceeded from Celery
        # mock_service.summarize_activity.side_effect = SoftTimeLimitExceeded()
        # 
        # # Call the task with mocked self
        # mock_task = MagicMock()
        # mock_task.request.id = 'timeout-task-123'
        # summarize_github_activity_task.__wrapped__(mock_task, sample_request_dict)
        # 
        # # Verify that update_state was called with TIMEOUT state
        # timeout_call = None
        # for call in mock_task.update_state.call_args_list:
        #     if call.kwargs.get('state') == 'TIMEOUT':
        #         timeout_call = call
        #         break
        # 
        # assert timeout_call is not None, "Task did not transition to TIMEOUT state"
        # meta = timeout_call.kwargs.get('meta', {})
        # assert meta.get('stage') == 'TIMEOUT'
        pass  # Stub
    
    def test_task_partial_timeout_with_some_users(self, mock_service, sample_request_dict):
        """
        Test that if processing some users times out but others succeed,
        the task returns a PARTIAL result with timed_out_users list.
        """
        # # Simulate partial success with one user timing out
        # mock_response = MagicMock()
        # mock_response.success = True
        # mock_response.to_dict.return_value = {
        #     'success': True,
        #     'user_summaries': [
        #         {'github_user': 'user1', 'activity_summary': 'Summary...'},
        #         {'github_user': 'user2_timeout', 'activity_summary': None, 'error': 'Timeout'}
        #     ],
        #     'timed_out_users': ['user2_timeout']
        # }
        # mock_service.summarize_activity.return_value = mock_response
        # 
        # sample_request_dict['user_list'] = ['user1', 'user2_timeout']
        # result = summarize_github_activity_task(sample_request_dict)
        # 
        # assert result['success'] is True  # Task completed (partially)
        # assert 'timed_out_users' in result
        # assert 'user2_timeout' in result['timed_out_users']
        pass  # Stub
    
    # ========== Partial Success Definition Tests ==========
    # These tests address the "Partial Success Definition" gap from the review findings.
    # See: 05_API_IMPLEMENTATION_REVIEW_FINDINGS.md Section 3 - Test Verification
    
    def test_task_partial_success_some_users_fail(self, mock_service, sample_request_dict):
        """
        Test that if 9/10 users are processed successfully, the task returns
        success: true (task finished) but contains error details in specific user summaries.
        
        Verifies the partial success behavior where:
        - Global success = true (task completed without crashing)
        - Individual user summaries contain error details for failed users
        - Successful users have their summaries intact
        """
        # # Simulate 9/10 success with 1 user fetch failure
        # mock_response = MagicMock()
        # mock_response.success = True  # Task completed
        # mock_response.to_dict.return_value = {
        #     'success': True,
        #     'user_summaries': [
        #         {'github_user': f'user{i}', 'activity_summary': f'Summary {i}...', 'success': True}
        #         for i in range(9)
        #     ] + [
        #         {
        #             'github_user': 'user9_failed',
        #             'activity_summary': None,
        #             'success': False,
        #             'error': 'GitHub API rate limit exceeded'
        #         }
        #     ],
        #     'total_users': 10,
        #     'failed_users': ['user9_failed']
        # }
        # mock_service.summarize_activity.return_value = mock_response
        # 
        # sample_request_dict['user_list'] = [f'user{i}' for i in range(10)]
        # result = summarize_github_activity_task(sample_request_dict)
        # 
        # # Verify global success is still true (task completed)
        # assert result['success'] is True
        # 
        # # Verify failed user has error details
        # failed_user_summary = next(
        #     (s for s in result['user_summaries'] if s['github_user'] == 'user9_failed'),
        #     None
        # )
        # assert failed_user_summary is not None
        # assert failed_user_summary.get('success') is False
        # assert 'error' in failed_user_summary
        pass  # Stub
    
    def test_task_partial_success_response_structure(self, mock_service, sample_request_dict):
        """
        Test that partial success responses include all expected fields.
        
        Expected fields:
        - success: true (global task completion status)
        - user_summaries: list with individual success/error per user
        - failed_users: list of user identifiers that failed (optional)
        - partial_result: true when not all users succeeded (optional)
        """
        # mock_response = MagicMock()
        # mock_response.success = True
        # mock_response.to_dict.return_value = {
        #     'success': True,
        #     'partial_result': True,
        #     'user_summaries': [
        #         {'github_user': 'user1', 'success': True, 'activity_summary': '...'},
        #         {'github_user': 'user2', 'success': False, 'error': 'API Error'}
        #     ],
        #     'failed_users': ['user2'],
        #     'total_users': 2,
        #     'successful_users': 1,
        # }
        # mock_service.summarize_activity.return_value = mock_response
        # 
        # result = summarize_github_activity_task(sample_request_dict)
        # 
        # assert 'success' in result
        # assert 'user_summaries' in result
        # # Verify each user summary has expected structure
        # for summary in result['user_summaries']:
        #     assert 'github_user' in summary
        #     assert 'success' in summary
        pass  # Stub
    
    def test_task_all_users_fail_returns_success_false(self, mock_service, sample_request_dict):
        """
        Test that if ALL users fail to process, the task returns success: false.
        
        This is distinct from partial success where at least one user succeeded.
        """
        # mock_response = MagicMock()
        # mock_response.success = False  # All users failed
        # mock_response.to_dict.return_value = {
        #     'success': False,
        #     'user_summaries': [
        #         {'github_user': 'user1', 'success': False, 'error': 'API Error'},
        #         {'github_user': 'user2', 'success': False, 'error': 'API Error'}
        #     ],
        #     'failed_users': ['user1', 'user2'],
        #     'error': 'All users failed to process'
        # }
        # mock_service.summarize_activity.return_value = mock_response
        # 
        # result = summarize_github_activity_task(sample_request_dict)
        # 
        # assert result['success'] is False
        # assert 'error' in result
        pass  # Stub
```

### 5.4 Integration Tests - API Views

```python
# File: qm_app/services/github_service/tests/test_github_activity_api_views.py

import pytest
import json
from unittest.mock import patch, MagicMock
from django.test import TestCase, Client
from django.urls import reverse


class TestGitHubActivitySummaryStartAPI(TestCase):
    """Integration tests for POST /api/github/activity-summary/"""
    
    def setUp(self):
        self.client = Client()
        # self.url = reverse('github_activity_summary_start')
        self.url = '/api/github/activity-summary/'
    
    # ========== Happy Path Tests ==========
    
    @patch('qm_app.views.github_views.github_activity_views.summarize_github_activity_task')
    def test_start_task_returns_task_id(self, mock_task):
        """Test POST returns task_id on successful start."""
        # mock_task.delay.return_value.id = 'test-task-id'
        # 
        # response = self.client.post(
        #     self.url,
        #     data=json.dumps({}),
        #     content_type='application/json'
        # )
        # 
        # assert response.status_code == 202
        # data = response.json()
        # assert data['success'] is True
        # assert 'task_id' in data
        # assert data['status'] == 'STARTED'
        pass  # Stub
    
    @patch('qm_app.views.github_views.github_activity_views.summarize_github_activity_task')
    def test_start_task_with_custom_params(self, mock_task):
        """Test POST with custom parameters."""
        # mock_task.delay.return_value.id = 'test-task-id'
        # 
        # request_data = {
        #     'user_list': ['xuyin_mstr'],
        #     'timezone': 'Asia/Shanghai'
        # }
        # response = self.client.post(
        #     self.url,
        #     data=json.dumps(request_data),
        #     content_type='application/json'
        # )
        # 
        # assert response.status_code == 202
        pass  # Stub
    
    # ========== Negative Path Tests ==========
    
    def test_invalid_request_returns_400(self):
        """Test POST with invalid data returns 400."""
        # request_data = {
        #     'start_time': '2026-01-14T00:00:00Z',
        #     'end_time': '2026-01-01T00:00:00Z'  # Before start
        # }
        # response = self.client.post(
        #     self.url,
        #     data=json.dumps(request_data),
        #     content_type='application/json'
        # )
        # 
        # assert response.status_code == 400
        # assert 'end_time' in response.json()
        pass  # Stub
    
    def test_invalid_json_returns_400(self):
        """Test POST with invalid JSON returns 400."""
        # response = self.client.post(
        #     self.url,
        #     data='not valid json',
        #     content_type='application/json'
        # )
        # 
        # assert response.status_code == 400
        pass  # Stub


class TestGitHubActivitySummaryStatusAPI(TestCase):
    """Integration tests for GET /api/github/activity-summary/{task_id}/"""
    
    def setUp(self):
        self.client = Client()
        self.task_id = 'test-task-id-123'
        # self.url = reverse('github_activity_summary_status', args=[self.task_id])
        self.url = f'/api/github/activity-summary/{self.task_id}/'
    
    # ========== Happy Path Tests ==========
    
    @patch('qm_app.views.github_views.github_activity_views.AsyncResult')
    def test_poll_pending_task(self, mock_async_result):
        """Test polling returns progress for pending task."""
        # mock_result = MagicMock()
        # mock_result.state = 'FETCHING'
        # mock_result.info = {
        #     'percent': 35,
        #     'current_user': 'xuyin_mstr',
        #     'message': 'Fetching activity...'
        # }
        # mock_async_result.return_value = mock_result
        # 
        # response = self.client.get(self.url)
        # 
        # assert response.status_code == 200
        # data = response.json()
        # assert data['status'] == 'FETCHING'
        # assert data['progress']['percent'] == 35
        pass  # Stub
    
    @patch('qm_app.views.github_views.github_activity_views.AsyncResult')
    def test_poll_completed_task_returns_result(self, mock_async_result):
        """Test polling completed task returns full result."""
        # mock_result = MagicMock()
        # mock_result.state = 'SUCCESS'
        # mock_result.result = {
        #     'success': True,
        #     'user_summaries': [],
        #     'total_users': 2
        # }
        # mock_async_result.return_value = mock_result
        # 
        # response = self.client.get(self.url)
        # 
        # assert response.status_code == 200
        # data = response.json()
        # assert data['status'] == 'COMPLETED'
        # assert 'result' in data
        pass  # Stub
    
    @patch('qm_app.views.github_views.github_activity_views.AsyncResult')
    def test_poll_failed_task_returns_error(self, mock_async_result):
        """Test polling failed task returns error details."""
        # mock_result = MagicMock()
        # mock_result.state = 'FAILURE'
        # mock_result.info = {
        #     'error': 'GitHub API rate limit exceeded'
        # }
        # mock_async_result.return_value = mock_result
        # 
        # response = self.client.get(self.url)
        # 
        # assert response.status_code == 200  # Still 200 but with error info
        # data = response.json()
        # assert data['status'] == 'FAILED'
        # assert 'error' in data
        pass  # Stub
    
    # ========== Edge Cases ==========
    
    @patch('qm_app.views.github_views.github_activity_views.AsyncResult')
    def test_poll_nonexistent_task(self, mock_async_result):
        """Test polling non-existent task returns appropriate status."""
        # mock_result = MagicMock()
        # mock_result.state = 'PENDING'  # Celery returns PENDING for unknown tasks
        # mock_result.info = None
        # mock_async_result.return_value = mock_result
        # 
        # response = self.client.get(self.url)
        # 
        # assert response.status_code == 200
        # data = response.json()
        # assert data['status'] in ['PENDING', 'NOT_FOUND']
        pass  # Stub
```

### 5.5 End-to-End Test

```python
# File: qm_app/services/github_service/tests/test_github_activity_e2e.py

import pytest
import time
from unittest.mock import patch, MagicMock
from django.test import TestCase, Client


class TestGitHubActivitySummaryE2E(TestCase):
    """
    End-to-end tests for the complete workflow.
    
    Tests the full cycle: POST start -> GET poll -> result
    """
    
    def setUp(self):
        self.client = Client()
        self.start_url = '/api/github/activity-summary/'
    
    @pytest.mark.integration
    @patch('qm_app.services.github_service.github_activity_summary_service.GitHubActivitySummaryService')
    def test_full_workflow_mock_service(self, mock_service_class):
        """Test complete workflow with mocked service (no real GitHub API)."""
        # This test mocks the service layer to avoid real API calls
        # but exercises the full API -> Task -> Response flow
        
        # 1. Mock the service to return a sample response
        # mock_response = create_sample_response()
        # mock_instance = MagicMock()
        # mock_instance.summarize_activity.return_value = mock_response
        # mock_service_class.return_value = mock_instance
        
        # 2. Start the task
        # start_response = self.client.post(
        #     self.start_url,
        #     data=json.dumps({'user_list': ['test_user']}),
        #     content_type='application/json'
        # )
        # assert start_response.status_code == 202
        # task_id = start_response.json()['task_id']
        
        # 3. Poll until complete (with timeout)
        # poll_url = f'{self.start_url}{task_id}/'
        # max_polls = 10
        # for _ in range(max_polls):
        #     poll_response = self.client.get(poll_url)
        #     data = poll_response.json()
        #     if data['status'] in ['COMPLETED', 'FAILED']:
        #         break
        #     time.sleep(0.5)
        
        # 4. Verify final result
        # assert data['status'] == 'COMPLETED'
        # assert data['result']['success'] is True
        pass  # Stub


class TestGitHubActivityRealWorldIntegration(TestCase):
    """
    Real-world integration tests (requires GitHub credentials).
    
    These tests are marked as skip by default and require:
    - Valid GitHub token configured
    - Network access to GitHub API
    """
    
    @pytest.mark.skip(reason="Requires real GitHub credentials")
    @pytest.mark.slow
    def test_real_github_activity_fetch(self):
        """Test with real GitHub API (integration environment only)."""
        # This test would make actual GitHub API calls
        # Only run in CI with proper credentials
        pass  # Stub
```

---

## 6. Stub Functions

### 6.1 Celery Task Stub

```python
# File: qm_app/services/github_service/tasks/github_activity_tasks.py

"""
Celery Tasks for GitHub Activity Summary

Background tasks for generating GitHub activity summaries with progress tracking.
Integrates GitHubActivitySummaryService with Celery task state management.

Task States:
    - STARTED: Task has started, parameters resolved
    - FETCHING: Fetching user activity from GitHub API
    - SUMMARIZING: Generating LLM summaries
    - SUCCESS: Task completed successfully
    - FAILURE: Task failed with error

Usage:
    # Start task
    result = summarize_github_activity_task.delay({
        'start_time': '2026-01-01T00:00:00',
        'end_time': '2026-01-14T23:59:59',
        'user_list': ['xuyin_mstr'],
        'timezone': 'Asia/Shanghai'
    })

    # Check progress
    from celery.result import AsyncResult
    task_info = AsyncResult(result.id)
    print(task_info.state)  # 'FETCHING'
    print(task_info.info)   # {'percent': 25, 'current_user': '...'}
"""

import asyncio
from datetime import datetime
from typing import Dict, Any

from celery import shared_task
from qm_app.utils.logger import app_logger as logger


@shared_task(bind=True, name='github.summarize_activity', soft_time_limit=1800, time_limit=3600)
def summarize_github_activity_task(
    self,
    request_dict: dict
) -> dict:
    """
    Celery task for generating GitHub activity summaries.

    Uses callback function to update Celery task state with progress.
    Supports configurable per-user timeout (default: 30s from config).

    Args:
        self: Celery task instance (bind=True)
        request_dict: Dictionary with request parameters:
            - start_time: ISO format datetime string (optional)
            - end_time: ISO format datetime string (optional)
            - user_list: List of GitHub usernames (optional)
            - repos: List of repos in owner/repo format (optional)
            - timezone: IANA timezone string (default: 'UTC')
            - timeout_per_user: Timeout per user in seconds (optional, default: 30)

    Returns:
        Dictionary representation of GitHubActivitySummaryResponse

    Task States:
        - STARTED: Task has started, parameters resolved
        - FETCHING: Fetching user activity from GitHub API
        - SUMMARIZING: Generating LLM summaries
        - SUCCESS: Task completed successfully
        - FAILURE: Task failed with error
        - TIMEOUT: Task or user processing timed out
    
    Timeout Handling:
        - Per-user timeout: Skips user if processing exceeds timeout_per_user
        - Soft time limit (30 min): Celery sends SoftTimeLimitExceeded, task completes gracefully
        - Hard time limit (1 hour): Celery terminates task forcefully
    """
    # Lazy imports to avoid circular dependencies
    # from qm_app.services.github_service.github_activity_summary_service import (
    #     GitHubActivitySummaryService
    # )
    # from qm_app.services.github_service.models.activity_summary_models import (
    #     GitHubActivitySummaryRequest,
    #     GitHubSummaryProgressUpdate,
    #     GitHubSummaryProgressStage
    # )
    # from qm_app.services.github_service.models.llm_summarization_models import (
    #     SummarizationProgress
    # )
    
    # def progress_callback(progress: SummarizationProgress) -> None:
    #     """
    #     Callback to update Celery task state with progress.
    #     
    #     Maps SummarizationStage to Celery task states.
    #     """
    #     update = GitHubSummaryProgressUpdate.from_summarization_progress(progress)
    #     
    #     # STATE MAPPING ENCAPSULATED: Use to_celery_state() instead of inline mapping
    #     # This ensures state mapping logic is maintained in a single location
    #     state = update.to_celery_state()
    #     
    #     self.update_state(
    #         state=state,
    #         meta=update.to_dict()
    #     )
    #     
    #     logger.debug(
    #         f"Task {self.request.id}: {update.stage.value} - "
    #         f"{update.progress_percent:.1f}% - {update.message}"
    #     )
    
    # try:
    #     # Parse request
    #     request = _parse_github_request(request_dict)
    #     
    #     # Initialize service
    #     service = GitHubActivitySummaryService()
    #     
    #     # Execute with progress callback
    #     response = service.summarize_activity(
    #         request=request,
    #         progress_callback=progress_callback
    #     )
    #     
    #     # Return serializable response
    #     return response.to_dict()
    #     
    # except Exception as e:
    #     logger.error(f"Task failed: {e}", exc_info=True)
    #     # Update state to failed
    #     self.update_state(
    #         state='FAILURE',
    #         meta=GitHubSummaryProgressUpdate.failed(str(e)).to_dict()
    #     )
    #     raise
    
    pass  # Stub - implement above logic


def _parse_github_request(request_dict: dict) -> 'GitHubActivitySummaryRequest':
    """
    Parse request dictionary to GitHubActivitySummaryRequest.

    Handles datetime string parsing and default values.

    Args:
        request_dict: Dictionary with request parameters

    Returns:
        GitHubActivitySummaryRequest instance
    """
    # from qm_app.services.github_service.models.activity_summary_models import (
    #     GitHubActivitySummaryRequest
    # )
    
    # start_time = None
    # end_time = None
    
    # # Parse datetime strings if provided
    # if request_dict.get('start_time'):
    #     start_time = datetime.fromisoformat(request_dict['start_time'])
    # if request_dict.get('end_time'):
    #     end_time = datetime.fromisoformat(request_dict['end_time'])
    
    # return GitHubActivitySummaryRequest(
    #     start_time=start_time,
    #     end_time=end_time,
    #     user_list=request_dict.get('user_list'),
    #     repos=request_dict.get('repos'),
    #     timezone=request_dict.get('timezone', 'UTC')
    # )
    
    pass  # Stub
```

### 6.2 API Views Stub

```python
# File: qm_app/views/github_views/github_activity_views.py

"""
GitHub Activity Summary API Views

REST API endpoints for GitHub activity summarization with Celery task tracking.
Follows patterns from jira_views and visual_diff_views.

Endpoints:
    POST /api/github/activity-summary/ - Start a new summary task
    GET /api/github/activity-summary/{task_id}/ - Poll task status
"""


from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from celery.result import AsyncResult

from qm_app.utils.logger import app_logger as logger




@api_view(['POST'])
@permission_classes([AllowAny])
def start_github_activity_summary(request):
    """
    Start a GitHub activity summary task.

    POST /api/github/activity-summary/

    Request Body (all optional):
        {
            "start_time": "2026-01-01T00:00:00+08:00",
            "end_time": "2026-01-14T23:59:59+08:00",
            "user_list": ["xuyin_mstr"],
            "repos": ["mstr-kiai/web-dossier"],
            "timezone": "Asia/Shanghai",
            "timeout_per_user": 45  // Per-user timeout in seconds (5-300, default: 30)
        }

    Response (202 Accepted):
        {
            "success": true,
            "task_id": "uuid-string",
            "status": "STARTED",
            "message": "GitHub activity summary task started"
        }
    """
    # from qm_app.services.github_service.serializers import (
    #     GitHubActivitySummaryRequestSerializer
    # )
    # from qm_app.tasks.github_activity_tasks import summarize_github_activity_task
    
    # try:
    #     # Validate request
    #     serializer = GitHubActivitySummaryRequestSerializer(data=request.data)
    #     if not serializer.is_valid():
    #         return JsonResponse(serializer.errors, status=400)
    #     
    #     # Convert validated data to dict for Celery
    #     request_dict = _prepare_request_dict(serializer.validated_data)
    #     
    #     # Start Celery task
    #     task = summarize_github_activity_task.delay(request_dict)
    #     
    #     return JsonResponse({
    #         'success': True,
    #         'task_id': task.id,
    #         'status': 'STARTED',
    #         'message': 'GitHub activity summary task started'
    #     }, status=202)
    #     
    # except Exception as e:
    #     logger.error(f"Failed to start task: {e}", exc_info=True)
    #     return JsonResponse({
    #         'success': False,
    #         'error': str(e)
    #     }, status=500)
    
    pass  # Stub


@api_view(['GET'])
@permission_classes([AllowAny])
def get_github_activity_summary_status(request, task_id):
    """
    Poll for task status and results.

    GET /api/github/activity-summary/{task_id}/

    Response (200 OK):
        # In Progress:
        {
            "success": true,
            "task_id": "uuid",
            "status": "FETCHING",
            "progress": {
                "percent": 35,
                "current_user": "xuyin_mstr",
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

        # Failed:
        {
            "success": false,
            "task_id": "uuid",
            "status": "FAILED",
            "error": "Error message"
        }
    """
    # try:
    #     result = AsyncResult(task_id)
    #     
    #     response = {
    #         'success': True,
    #         'task_id': task_id,
    #         'status': _map_celery_state(result.state)
    #     }
    #     
    #     # Add progress info for in-progress states
    #     if result.state in ['STARTED', 'FETCHING', 'SUMMARIZING', 'AGGREGATING', 'PROGRESS']:
    #         if result.info:
    #             response['progress'] = result.info
    #     
    #     # Add result for completed tasks
    #     elif result.state == 'SUCCESS':
    #         response['result'] = result.result
    #         response['progress'] = {'percent': 100, 'message': 'Completed'}
    #     
    #     # Add error for failed tasks
    #     elif result.state == 'FAILURE':
    #         response['success'] = False
    #         if result.info:
    #             response['error'] = result.info.get('error', str(result.info))
    #             response['progress'] = result.info
    #         else:
    #             response['error'] = 'Unknown error'
    #     
    #     return JsonResponse(response)
    #     
    # except Exception as e:
    #     logger.error(f"Error polling task {task_id}: {e}", exc_info=True)
    #     return JsonResponse({
    #         'success': False,
    #         'error': f'Failed to get task status: {str(e)}'
    #     }, status=500)
    
    pass  # Stub


def _prepare_request_dict(validated_data: dict) -> dict:
    """
    Prepare request dictionary for Celery task.

    Converts datetime objects to ISO format strings.
    Includes timeout_per_user if provided (otherwise uses config default).
    """
    # request_dict = {}
    # 
    # if validated_data.get('start_time'):
    #     request_dict['start_time'] = validated_data['start_time'].isoformat()
    # if validated_data.get('end_time'):
    #     request_dict['end_time'] = validated_data['end_time'].isoformat()
    # if validated_data.get('user_list'):
    #     request_dict['user_list'] = validated_data['user_list']
    # if validated_data.get('repos'):
    #     request_dict['repos'] = validated_data['repos']
    # if validated_data.get('timezone'):
    #     request_dict['timezone'] = validated_data['timezone']
    # if validated_data.get('timeout_per_user'):
    #     request_dict['timeout_per_user'] = validated_data['timeout_per_user']
    # 
    # return request_dict
    
    pass  # Stub


def _map_celery_state(state: str) -> str:
    """Map Celery task state to API response status."""
    # mapping = {
    #     'PENDING': 'PENDING',
    #     'STARTED': 'STARTED',
    #     'FETCHING': 'FETCHING',
    #     'SUMMARIZING': 'SUMMARIZING',
    #     'AGGREGATING': 'AGGREGATING',
    #     'PROGRESS': 'PROCESSING',
    #     'SUCCESS': 'COMPLETED',
    #     'FAILURE': 'FAILED',
    #     'REVOKED': 'CANCELLED',
    #     'TIMEOUT': 'TIMEOUT',  # New state for timeout
    # }
    # return mapping.get(state, state)
    
    pass  # Stub
```

### 6.3 URL Configuration Stub

```python
# File: qm_app/urls/github_activity_urls.py

"""
URL patterns for GitHub Activity Summary API endpoints.
"""

from django.urls import path

# Import views after implementation
# from qm_app.views.github_views.github_activity_views import (
#     start_github_activity_summary,
#     get_github_activity_summary_status
# )

urlpatterns = [
    # Start a new activity summary task
    # path(
    #     'api/github/activity-summary/',
    #     start_github_activity_summary,
    #     name='github_activity_summary_start'
    # ),
    # 
    # # Poll for task status and results
    # path(
    #     'api/github/activity-summary/<str:task_id>/',
    #     get_github_activity_summary_status,
    #     name='github_activity_summary_status'
    # ),
]
```

---

## 7. Implementation Checklist

### Phase 0: Shared Progress Module (DRY)

- [ ] Create `qm_app/core/models/__init__.py` if not exists
- [ ] Create `qm_app/core/models/progress.py` with shared `ProgressStage` and `ProgressUpdate`
- [ ] Update Jira service to import from shared module (deprecate duplicate)
- [ ] Write tests for shared progress models

### Phase 1: Data Models and Serializers

- [ ] Add `GitHubSummaryProgressStage` (extending shared) to `activity_summary_models.py`
- [ ] Add `GitHubSummaryProgressUpdate` dataclass to `activity_summary_models.py`
- [ ] Create `qm_app/services/github_service/serializers.py` with request/response serializers
- [ ] Write and run tests for serializers (`test_github_activity_api_serializers.py`)

### Phase 2: Celery Task

- [ ] Create `qm_app/tasks/github_activity_tasks.py`
- [ ] Implement `summarize_github_activity_task` with encapsulated state mapping (use `to_celery_state()`)
- [ ] Implement `_parse_github_request` helper
- [ ] Register task in `qm_app/services/github_service/tasks/__init__.py`
- [ ] Write and run tests for Celery task (`test_github_activity_celery_task.py`)

### Phase 3: API Views

- [ ] Create `qm_app/views/github_views/github_activity_views.py`
- [ ] Implement `start_github_activity_summary` view
- [ ] Implement `get_github_activity_summary_status` view
- [ ] Write and run tests for API views (`test_github_activity_api_views.py`)

### Phase 4: URL Configuration

- [ ] Create `qm_app/urls/github_activity_urls.py`
- [ ] Add include to main `qm_app/urls/__init__.py`
- [ ] Verify routes with Django URL resolver tests

### Phase 5: Result Storage (MinIO for Large Payloads)

- [ ] Add `GitHubResultStorageConfig` to `llm_summarization_models.py`
- [ ] Create `qm_app/services/github_service/result_storage_service.py`
- [ ] Implement `StoredResultReference` dataclass
- [ ] Implement `GitHubResultStorageService.store_result_if_large()`
- [ ] Implement `GitHubResultStorageService.retrieve_result()`
- [ ] Add result storage configuration to `config/github_service.yaml`
- [ ] Update Celery task to use result storage service before returning
- [ ] Update API views to handle `result_url` and `result_inline` response fields
- [ ] Write and run tests (`test_github_result_storage_service.py`)

### Phase 6: Integration Testing

- [ ] Run end-to-end tests (`test_github_activity_e2e.py`)
- [ ] Test with real Celery worker (development environment)
- [ ] Verify progress tracking works correctly
- [ ] Test large payload storage to MinIO (>512KB threshold)
- [ ] Verify presigned URL access works correctly
- [ ] Load test API with concurrent requests

---

## 8. Existing Code Reuse

### 8.1 Services to Reuse

| Service | Usage |
|---------|-------|
| `GitHubActivitySummaryService` | Core summarization logic (already implemented) |
| `GitHubActivitySummaryRequest` | Request model (already implemented) |
| `GitHubActivitySummaryResponse` | Response model (already implemented) |
| `SummarizationProgress` | Progress callback model (already implemented) |
| `SummarizationStage` | Stage enum (already implemented) |

### 8.2 Patterns to Follow

| Pattern | Reference |
|---------|-----------|
| Celery task with progress | `qm_app/tasks/jira_activity_tasks.py` |
| API serializers | `qm_app/serializers/visual_diff_serializers.py` |
| Polling API views | `qm_app/views/jira_views/customer_defect_views.py` |
| Task state management | `qm_app/services/aba_v2/task_manager/task_manager.py` |
| URL organization | `qm_app/urls/github_urls.py` |

### 8.3 Configuration Files

| Config | Purpose |
|--------|---------|
| `config/team_owner.yaml` | Default user list (github_user field) |
| `config/auto_approve.yaml` | Default repos (auto_approve_repos) |
| `config/github_service.yaml` | Service configuration (LLM, batching, etc.) |

---

## 9. Risk Report

### 9.1 Performance Considerations

| Risk | Mitigation |
|------|------------|
| GitHub API rate limits | Use existing circuit breaker and retry patterns |
| LLM token limits | Batching already implemented in service |
| Long-running tasks | Celery task with progress tracking |
| Memory usage | Semaphore concurrency control (max 5) |
| **Celery Result Payload Size** | ✅ **Store large payloads in MinIO** - See Section 4.4 |

### 9.2 Potential Issues

| Issue | Resolution |
|-------|------------|
| Task state lost if Redis unavailable | Celery stores state; add graceful fallback |
| Stale task IDs | Task TTL in Celery (2 hours) |
| Concurrent task limits | Configure Celery worker concurrency |
| **Large result payloads** | ✅ **Hybrid storage pattern** - Inline ≤512KB, MinIO >512KB |

---

## 10. Debug Playground

Create `qm_app/services/github_service/tests/debug_github_activity_api.py`:

```python
"""
Debug playground for GitHub Activity Summary API.

Run with: python -m qm_app.services.github_service.tests.debug_github_activity_api

This allows stepping through the code with a debugger.
"""

import os
import sys
from pathlib import Path

# Django setup
sys.path.append(str(Path(__file__).resolve().parents[4]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

from datetime import datetime, timedelta
from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService
)
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubActivitySummaryRequest
)
from qm_app.services.github_service.models.llm_summarization_models import (
    SummarizationProgress
)


def progress_callback(progress: SummarizationProgress) -> None:
    """Simple CLI progress display."""
    print(f"[{progress.stage.value}] {progress.percent_complete:.0f}% - {progress.message}")


def main():
    """Debug entry point."""
    # Create service
    service = GitHubActivitySummaryService()
    
    # Create request with sample data
    request = GitHubActivitySummaryRequest(
        start_time=datetime.now() - timedelta(days=7),
        end_time=datetime.now(),
        user_list=['xuyin_mstr'],  # Replace with test user
        timezone='Asia/Shanghai'
    )
    
    # Execute synchronously with progress callback
    print("=" * 60)
    print("Starting GitHub Activity Summary Debug")
    print("=" * 60)
    
    response = service.summarize_activity(request, progress_callback)
    
    print("\n" + "=" * 60)
    print("Response:")
    print("=" * 60)
    print(response.to_json())


if __name__ == "__main__":
    main()
```

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-01-14 | AI Assistant | Initial TDD implementation plan |
| 1.1 | 2026-01-14 | AI Assistant | Addressed Part 1 (Refactor Summary) review findings |
| 1.2 | 2026-01-14 | AI Assistant | Addressed Celery Result Payload Size risk - Added MinIO storage for large payloads (Section 4.4) |
| 1.3 | 2026-01-14 | AI Assistant | Addressed Part 3 (Test Verification) review findings - Added timeout state, partial success, and input validation tests |

---

## 11. Design Review Log

### Review Findings Document

See: [`05_API_IMPLEMENTATION_REVIEW_FINDINGS.md`](./05_API_IMPLEMENTATION_REVIEW_FINDINGS.md)

### Part 1: Refactor Summary (Code Quality) - ADDRESSED

| Finding | Status | Resolution |
|---------|--------|------------|
| **Shared Progress Models (DRY)** | ✅ Addressed | Section 4.1 now proposes `qm_app/core/models/progress.py` as shared module. GitHub/Jira services extend base classes. |
| **State Mapping Encapsulation** | ✅ Addressed | Section 4.2 encapsulates state mapping in `from_summarization_progress()` and `to_celery_state()` methods. Celery task no longer has inline mappings. |
| **Configuration Consistency** | ✅ Addressed | Section 3.1 now documents YAML as source of truth with explicit guidelines for maintaining consistency. |

### Part 2: Risk Report (Performance & Safety) - PARTIALLY ADDRESSED

| Finding | Status | Notes |
|---------|--------|-------|
| **Celery Result Payload Size** | ✅ Addressed | Section 4.4 implements hybrid MinIO storage. Payloads >512KB stored in MinIO with presigned URL. |
| Concurrency Control | 🔲 Pending | To be addressed in future review |
| Graceful Timeout Handling | 🔲 Pending | To be addressed in future review |

### Part 3: Test Verification (Coverage) - ADDRESSED

| Finding | Status | Resolution |
|---------|--------|------------|
| **Timeout State Coverage** | ✅ Addressed | Section 5.4 adds `test_task_execution_timeout` and `test_task_partial_timeout_with_some_users`. Verifies TIMEOUT state transition when SoftTimeLimitExceeded occurs. |
| **Partial Success Definition** | ✅ Addressed | Section 5.4 adds `test_task_partial_success_some_users_fail`, `test_task_partial_success_response_structure`, and `test_task_all_users_fail_returns_success_false`. Clarifies that partial success = global success:true + individual errors. |
| **Input Validation Limits** | ✅ Addressed | Section 4.3 (Serializers) adds MAX_USER_COUNT=50 limit and `validate_user_list()` method. Section 5.1 adds `test_large_user_list_handling_rejects_over_limit` and `test_large_user_list_at_limit_accepted`. |
