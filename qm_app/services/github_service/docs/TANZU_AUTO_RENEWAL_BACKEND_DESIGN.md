# Tanzu Auto-Renewal Service - Backend Design

> **Status**: ✅ COMPLETED
> 
> **Created**: December 24, 2025
> 
> **Author**: Quality Analyst Team
> 
> **Related**: [Overview Design](./TANZU_ENVIRONMENT_AUTO_RENEWAL_DESIGN.md)

---

## Table of Contents

1. [Database Models](#database-models)
2. [Pydantic Settings](#pydantic-settings)
3. [API Endpoints](#api-endpoints)
4. [DRF Serializers](#drf-serializers)
5. [Service Layer](#service-layer)
6. [Batch Renewal Strategy](#batch-renewal-strategy)
7. [Pending Renewal Flow](#pending-renewal-flow)
8. [Encoding Considerations](#encoding-considerations)
9. [Views](#views)
10. [Error Handling](#error-handling)
11. [Testing Approach](#testing-approach)

---

## Database Models

**File**: `qm_app/models/tanzu_models.py`

```python
"""
Tanzu environment auto-renewal database models.
"""
import uuid
from django.db import models
from django.utils import timezone


class TanzuRegistrationStatus(models.TextChoices):
    """Status choices for Tanzu registrations."""
    ACTIVE = 'active', 'Active'
    INACTIVE = 'inactive', 'Inactive'
    PENDING_RENEWAL = 'pending_renewal', 'Pending Renewal'
    RENEWAL_FAILED = 'renewal_failed', 'Renewal Failed'


class TanzuRenewalStatus(models.TextChoices):
    """Status choices for renewal history."""
    PENDING = 'pending', 'Pending'
    PR_CREATED = 'pr_created', 'PR Created'
    PR_MERGED = 'pr_merged', 'PR Merged'
    PR_CLOSED = 'pr_closed', 'PR Closed'
    FAILED = 'failed', 'Failed'


class TanzuRegistration(models.Model):
    """
    Model to track Tanzu environment registrations for auto-renewal.
    
    Each registration represents a Tanzu environment that should be
    automatically renewed before its expiration date.
    """
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Unique identifier for the registration"
    )
    environment_name = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
        help_text="Full environment name (e.g., mci-u6btx-dev)"
    )
    environment_id = models.CharField(
        max_length=20,
        help_text="Short environment ID (e.g., u6btx)"
    )
    owner_name = models.CharField(
        max_length=255,
        help_text="Environment owner name from whitelist JSON"
    )
    owner_email = models.EmailField(
        help_text="Environment owner email for notifications"
    )
    owner_team = models.CharField(
        max_length=255,
        blank=True,
        help_text="Team that owns this environment"
    )
    description = models.TextField(
        blank=True,
        help_text="Environment description from whitelist JSON"
    )
    current_expiry = models.DateField(
        help_text="Current expiration date from whitelist JSON"
    )
    status = models.CharField(
        max_length=20,
        choices=TanzuRegistrationStatus.choices,
        default=TanzuRegistrationStatus.ACTIVE,
        db_index=True,
        help_text="Current registration status"
    )
    registered_by_ip = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text="IP address of user who registered this environment"
    )
    registered_by_email = models.EmailField(
        null=True,
        blank=True,
        help_text="Email of user who registered this environment"
    )
    last_renewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the last renewal PR was created"
    )
    last_pr_url = models.URLField(
        max_length=500,
        null=True,
        blank=True,
        help_text="URL of the most recent renewal PR"
    )
    renewal_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of auto-renewals performed"
    )
    created_at = models.DateTimeField(
        default=timezone.now,
        help_text="When this registration was created"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When this registration was last updated"
    )

    class Meta:
        db_table = 'qm_app_tanzu_registration'
        verbose_name = 'Tanzu Registration'
        verbose_name_plural = 'Tanzu Registrations'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'current_expiry']),
            models.Index(fields=['owner_email']),
            models.Index(fields=['current_expiry']),
        ]

    def __str__(self):
        return f"{self.environment_name} ({self.status})"

    def mark_renewal_pending(self):
        """Mark registration as pending renewal."""
        self.status = TanzuRegistrationStatus.PENDING_RENEWAL
        self.save(update_fields=['status', 'updated_at'])

    def mark_renewed(self, pr_url: str, new_expiry):
        """Mark registration as successfully renewed."""
        self.status = TanzuRegistrationStatus.ACTIVE
        self.last_renewed_at = timezone.now()
        self.last_pr_url = pr_url
        self.current_expiry = new_expiry
        self.renewal_count += 1
        self.save(update_fields=[
            'status', 'last_renewed_at', 'last_pr_url',
            'current_expiry', 'renewal_count', 'updated_at'
        ])

    def mark_renewal_failed(self):
        """Mark registration as failed renewal."""
        self.status = TanzuRegistrationStatus.RENEWAL_FAILED
        self.save(update_fields=['status', 'updated_at'])

    def deactivate(self):
        """Deactivate this registration."""
        self.status = TanzuRegistrationStatus.INACTIVE
        self.save(update_fields=['status', 'updated_at'])


class TanzuRenewalHistory(models.Model):
    """
    Model to track renewal attempt history for audit purposes.
    """
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )
    registration = models.ForeignKey(
        TanzuRegistration,
        on_delete=models.CASCADE,
        related_name='renewal_history',
        help_text="Reference to the registration"
    )
    status = models.CharField(
        max_length=20,
        choices=TanzuRenewalStatus.choices,
        default=TanzuRenewalStatus.PENDING,
        help_text="Status of this renewal attempt"
    )
    previous_expiry = models.DateField(
        help_text="Expiration date before renewal"
    )
    new_expiry = models.DateField(
        null=True,
        blank=True,
        help_text="New expiration date after renewal"
    )
    pr_url = models.URLField(
        max_length=500,
        null=True,
        blank=True,
        help_text="URL of the created PR"
    )
    pr_number = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="PR number in the target repository"
    )
    branch_name = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text="Branch name created for this renewal"
    )
    error_message = models.TextField(
        null=True,
        blank=True,
        help_text="Error message if renewal failed"
    )
    triggered_by = models.CharField(
        max_length=50,
        default='scheduled',
        help_text="How this renewal was triggered (scheduled/manual/api)"
    )
    created_at = models.DateTimeField(
        default=timezone.now,
        help_text="When this renewal was attempted"
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this renewal completed"
    )

    class Meta:
        db_table = 'qm_app_tanzu_renewal_history'
        verbose_name = 'Tanzu Renewal History'
        verbose_name_plural = 'Tanzu Renewal Histories'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['registration', 'status']),
            models.Index(fields=['created_at']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"Renewal {self.id} - {self.registration.environment_name} ({self.status})"

    def mark_completed(self, pr_url: str, pr_number: int, new_expiry):
        """Mark renewal as completed with PR details."""
        self.status = TanzuRenewalStatus.PR_CREATED
        self.pr_url = pr_url
        self.pr_number = pr_number
        self.new_expiry = new_expiry
        self.completed_at = timezone.now()
        self.save(update_fields=[
            'status', 'pr_url', 'pr_number', 'new_expiry', 'completed_at'
        ])

    def mark_failed(self, error_message: str):
        """Mark renewal as failed."""
        self.status = TanzuRenewalStatus.FAILED
        self.error_message = error_message
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'error_message', 'completed_at'])
```

**Update `qm_app/models/__init__.py`**:

```python
# Add to existing imports
from qm_app.models.tanzu_models import (
    TanzuRegistration,
    TanzuRenewalHistory,
    TanzuRegistrationStatus,
    TanzuRenewalStatus,
)
```

---

## Pydantic Settings

**Add to `quality_management/config.py`**:

```python
class TanzuRenewalSettings(BaseSettings):
    """Tanzu environment auto-renewal configuration."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='TANZU_',
        extra='ignore',
    )

    TARGET_REPO: str = 'mstr-kiai/tanzu-whitelist'
    TARGET_BRANCH: str = 'm2021'
    TARGET_FILE_PATH: str = 'production/Tanzu_whitelist.json'
    RENEWAL_OFFSET_DAYS: int = 7
    RENEWAL_EXTENSION_DAYS: int = 60
    ENVIRONMENT_PREFIX: str = 'mci-'
    ENVIRONMENT_SUFFIX: str = '-dev'

    @field_validator('RENEWAL_OFFSET_DAYS', 'RENEWAL_EXTENSION_DAYS')
    @classmethod
    def validate_positive_days(cls, v):
        if v < 1:
            raise ValueError('Days must be at least 1')
        return v


# Instantiate at module level
tanzu_renewal = TanzuRenewalSettings()
```

**Add to `quality_management/settings.py`**:

```python
# =============================================================================
# Tanzu Auto-Renewal Settings
# =============================================================================
TANZU_TARGET_REPO = config.tanzu_renewal.TARGET_REPO
TANZU_TARGET_BRANCH = config.tanzu_renewal.TARGET_BRANCH
TANZU_TARGET_FILE_PATH = config.tanzu_renewal.TARGET_FILE_PATH
TANZU_RENEWAL_OFFSET_DAYS = config.tanzu_renewal.RENEWAL_OFFSET_DAYS
TANZU_RENEWAL_EXTENSION_DAYS = config.tanzu_renewal.RENEWAL_EXTENSION_DAYS
TANZU_ENVIRONMENT_PREFIX = config.tanzu_renewal.ENVIRONMENT_PREFIX
TANZU_ENVIRONMENT_SUFFIX = config.tanzu_renewal.ENVIRONMENT_SUFFIX
```

---

## API Endpoints

**File**: `qm_app/urls/tanzu_renewal_urls.py`

```python
"""
URL patterns for Tanzu Auto-Renewal API endpoints.
"""
from django.urls import path
from qm_app.views.tanzu_renewal_views import (
    TanzuRegistrationListCreateView,
    TanzuRegistrationDetailView,
    TanzuRenewalTriggerView,
    TanzuWhitelistEnvironmentsView,
    TanzuRenewalHistoryView,
)

app_name = 'tanzu_renewal'

urlpatterns = [
    # Registration management
    path(
        'api/tanzu-renewal/registrations',
        TanzuRegistrationListCreateView.as_view(),
        name='registration_list_create'
    ),
    path(
        'api/tanzu-renewal/registrations/<uuid:pk>',
        TanzuRegistrationDetailView.as_view(),
        name='registration_detail'
    ),
    # Jenkins trigger endpoint
    path(
        'api/tanzu-renewal/trigger',
        TanzuRenewalTriggerView.as_view(),
        name='trigger_renewal'
    ),
    # Whitelist query
    path(
        'api/tanzu-renewal/whitelist',
        TanzuWhitelistEnvironmentsView.as_view(),
        name='whitelist_environments'
    ),
    # Renewal history
    path(
        'api/tanzu-renewal/history',
        TanzuRenewalHistoryView.as_view(),
        name='renewal_history'
    ),
]
```

**Add to `qm_app/urls/__init__.py`**:

```python
from qm_app.urls import tanzu_renewal_urls

urlpatterns += [
    path('', include(tanzu_renewal_urls, namespace='tanzu_renewal')),
]
```

### API Endpoint Summary

| Endpoint | Method | Description | Auth |
|----------|--------|-------------|------|
| `/api/tanzu-renewal/registrations` | GET | List all registrations | None |
| `/api/tanzu-renewal/registrations` | POST | Register environments (batch) | None |
| `/api/tanzu-renewal/registrations/<id>` | GET | Get registration detail | None |
| `/api/tanzu-renewal/registrations/<id>` | DELETE | Deactivate registration | None |
| `/api/tanzu-renewal/trigger` | POST | Trigger renewal check (Jenkins) | None |
| `/api/tanzu-renewal/whitelist` | GET | Query whitelist environments | None |
| `/api/tanzu-renewal/history` | GET | View renewal history | None |

### API Examples

#### 1. List All Registrations

**Request:**
```bash
curl -X GET "http://localhost:8000/api/tanzu-renewal/registrations" \
  -H "Content-Type: application/json"
```

**Response:**
```json
{
  "registrations": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "environment_name": "mci-u6btx-dev",
      "environment_id": "u6btx",
      "owner_name": "John Doe",
      "owner_email": "john.doe@example.com",
      "owner_team": "BI-Integrations CTC",
      "description": "Development environment for testing",
      "current_expiry": "2026-02-21",
      "status": "active",
      "last_renewed_at": "2025-12-20T10:30:00Z",
      "last_pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/123",
      "renewal_count": 3,
      "days_until_expiry": 59,
      "created_at": "2025-10-01T08:00:00Z",
      "updated_at": "2025-12-20T10:30:00Z"
    }
  ]
}
```

**Python Example:**
```python
import requests

response = requests.get("http://localhost:8000/api/tanzu-renewal/registrations")
registrations = response.json()["registrations"]

for reg in registrations:
    print(f"{reg['environment_name']}: expires in {reg['days_until_expiry']} days")
```

---

#### 2. Register Environments (Batch)

**Request:**
```bash
curl -X POST "http://localhost:8000/api/tanzu-renewal/registrations" \
  -H "Content-Type: application/json" \
  -d '{
    "environment_ids": ["u6btx", "ac4b2", "xyz99"]
  }'
```

**Response (Success):**
```json
{
  "success": true,
  "successful": [
    {
      "environment_id": "u6btx",
      "environment_name": "mci-u6btx-dev",
      "action": "registered",
      "expires": "2026-02-21"
    },
    {
      "environment_id": "ac4b2",
      "environment_name": "mci-ac4b2-dev",
      "action": "reactivated"
    }
  ],
  "failed": [
    {
      "environment_id": "xyz99",
      "environment_name": "mci-xyz99-dev",
      "reason": "Not found in whitelist"
    }
  ]
}
```

**Python Example:**
```python
import requests

payload = {
    "environment_ids": ["u6btx", "ac4b2", "xyz99"]
}

response = requests.post(
    "http://localhost:8000/api/tanzu-renewal/registrations",
    json=payload
)
result = response.json()

print(f"Successfully registered: {len(result['successful'])}")
print(f"Failed: {len(result['failed'])}")

for failed in result['failed']:
    print(f"  - {failed['environment_id']}: {failed['reason']}")
```

---

#### 3. Get Registration Detail

**Request:**
```bash
curl -X GET "http://localhost:8000/api/tanzu-renewal/registrations/550e8400-e29b-41d4-a716-446655440000" \
  -H "Content-Type: application/json"
```

**Response:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "environment_name": "mci-u6btx-dev",
  "environment_id": "u6btx",
  "owner_name": "John Doe",
  "owner_email": "john.doe@example.com",
  "owner_team": "BI-Integrations CTC",
  "description": "Development environment for testing",
  "current_expiry": "2026-02-21",
  "status": "active",
  "last_renewed_at": "2025-12-20T10:30:00Z",
  "last_pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/123",
  "renewal_count": 3,
  "days_until_expiry": 59,
  "created_at": "2025-10-01T08:00:00Z",
  "updated_at": "2025-12-20T10:30:00Z"
}
```

**Error Response (Not Found):**
```json
{
  "error": "Not found"
}
```

**Python Example:**
```python
import requests

registration_id = "550e8400-e29b-41d4-a716-446655440000"
response = requests.get(
    f"http://localhost:8000/api/tanzu-renewal/registrations/{registration_id}"
)

if response.status_code == 200:
    reg = response.json()
    print(f"Environment: {reg['environment_name']}")
    print(f"Status: {reg['status']}")
    print(f"Expires: {reg['current_expiry']} ({reg['days_until_expiry']} days)")
else:
    print(f"Error: {response.json()['error']}")
```

---

#### 4. Deactivate Registration

**Request:**
```bash
curl -X DELETE "http://localhost:8000/api/tanzu-renewal/registrations/550e8400-e29b-41d4-a716-446655440000" \
  -H "Content-Type: application/json"
```

**Response:**
```json
{
  "success": true
}
```

**Python Example:**
```python
import requests

registration_id = "550e8400-e29b-41d4-a716-446655440000"
response = requests.delete(
    f"http://localhost:8000/api/tanzu-renewal/registrations/{registration_id}"
)

if response.json().get("success"):
    print("Registration deactivated successfully")
```

---

#### 5. Trigger Renewal Check (Jenkins Integration)

This endpoint is designed to be called by Jenkins on a schedule to automatically renew environments approaching expiration.

**Request (Normal Mode):**
```bash
curl -X POST "http://localhost:8000/api/tanzu-renewal/trigger" \
  -H "Content-Type: application/json" \
  -d '{}'
```

**Request (Dry Run Mode):**
```bash
curl -X POST "http://localhost:8000/api/tanzu-renewal/trigger" \
  -H "Content-Type: application/json" \
  -d '{
    "dry_run": true
  }'
```

**Request (Filter Specific Environments):**
```bash
curl -X POST "http://localhost:8000/api/tanzu-renewal/trigger" \
  -H "Content-Type: application/json" \
  -d '{
    "dry_run": false,
    "environment_filter": ["mci-u6btx-dev", "mci-ac4b2-dev"]
  }'
```

**Response:**
```json
{
  "success": true,
  "triggered_at": "2025-12-24T05:00:00Z",
  "environments_checked": 3,
  "renewals_triggered": 2,
  "details": [
    {
      "environment_name": "mci-u6btx-dev",
      "success": true,
      "status": "pr_created",
      "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/124",
      "pr_number": 124,
      "new_expiry": "2026-02-21",
      "error_message": null,
      "skipped": false,
      "skip_reason": null
    },
    {
      "environment_name": "mci-ac4b2-dev",
      "success": false,
      "status": "failed",
      "pr_url": null,
      "pr_number": null,
      "new_expiry": null,
      "error_message": "GitHub API rate limit exceeded",
      "skipped": false,
      "skip_reason": null
    },
    {
      "environment_name": "mci-xyz99-dev",
      "success": true,
      "status": "dry_run",
      "pr_url": null,
      "pr_number": null,
      "new_expiry": null,
      "error_message": null,
      "skipped": true,
      "skip_reason": "Dry run mode"
    }
  ]
}
```

**Python Example (Jenkins Script):**
```python
import requests
import sys

# Trigger renewal check
response = requests.post(
    "http://qanalyst.example.com/api/tanzu-renewal/trigger",
    json={"dry_run": False}
)
result = response.json()

print(f"Triggered at: {result['triggered_at']}")
print(f"Environments checked: {result['environments_checked']}")
print(f"Renewals triggered: {result['renewals_triggered']}")

# Check for failures
failures = [d for d in result['details'] if not d['success']]
if failures:
    print("\nFailed renewals:")
    for f in failures:
        print(f"  - {f['environment_name']}: {f['error_message']}")
    sys.exit(1)  # Fail Jenkins job

print("\nAll renewals successful!")
```

---

#### 6. Query Whitelist Environments

**Request:**
```bash
curl -X GET "http://localhost:8000/api/tanzu-renewal/whitelist" \
  -H "Content-Type: application/json"
```

**Response:**
```json
{
  "environments": [
    {
      "environment_name": "mci-u6btx-dev",
      "owner": "John Doe",
      "email": "john.doe@example.com",
      "owner_team": "BI-Integrations CTC",
      "expires": "2026-02-21",
      "description": "Development environment for testing"
    },
    {
      "environment_name": "mci-ac4b2-dev",
      "owner": "Jane Smith",
      "email": "jane.smith@example.com",
      "owner_team": "Platform Engineering",
      "expires": "2026-01-15",
      "description": "Staging environment"
    }
  ]
}
```

**Python Example:**
```python
import requests
from datetime import datetime, timedelta

response = requests.get("http://localhost:8000/api/tanzu-renewal/whitelist")
environments = response.json()["environments"]

# Find environments expiring within 30 days
today = datetime.now().date()
expiring_soon = []

for env in environments:
    expiry = datetime.strptime(env['expires'], '%Y-%m-%d').date()
    days_left = (expiry - today).days
    if days_left <= 30:
        expiring_soon.append({
            **env,
            'days_left': days_left
        })

print(f"Environments expiring within 30 days: {len(expiring_soon)}")
for env in expiring_soon:
    print(f"  - {env['environment_name']}: {env['days_left']} days left")
```

---

#### 7. View Renewal History

**Request:**
```bash
curl -X GET "http://localhost:8000/api/tanzu-renewal/history?limit=10" \
  -H "Content-Type: application/json"
```

**Response:**
```json
{
  "history": [
    {
      "id": "660e8400-e29b-41d4-a716-446655440001",
      "environment_name": "mci-u6btx-dev",
      "status": "pr_created",
      "previous_expiry": "2025-12-21",
      "new_expiry": "2026-02-21",
      "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/124",
      "pr_number": 124,
      "branch_name": "auto-renewal/mci-u6btx-dev/20251220-103000",
      "error_message": null,
      "triggered_by": "scheduled",
      "created_at": "2025-12-20T10:30:00Z",
      "completed_at": "2025-12-20T10:30:15Z"
    },
    {
      "id": "660e8400-e29b-41d4-a716-446655440002",
      "environment_name": "mci-ac4b2-dev",
      "status": "failed",
      "previous_expiry": "2025-12-15",
      "new_expiry": null,
      "pr_url": null,
      "pr_number": null,
      "branch_name": null,
      "error_message": "GitHub API rate limit exceeded",
      "triggered_by": "scheduled",
      "created_at": "2025-12-14T10:30:00Z",
      "completed_at": "2025-12-14T10:30:05Z"
    }
  ]
}
```

**Python Example:**
```python
import requests

# Get last 50 renewal attempts
response = requests.get(
    "http://localhost:8000/api/tanzu-renewal/history",
    params={"limit": 50}
)
history = response.json()["history"]

# Analyze success rate
total = len(history)
successful = sum(1 for h in history if h['status'] == 'pr_created')
failed = sum(1 for h in history if h['status'] == 'failed')

print(f"Total attempts: {total}")
print(f"Successful: {successful} ({successful/total*100:.1f}%)")
print(f"Failed: {failed} ({failed/total*100:.1f}%)")

# List recent failures
print("\nRecent failures:")
for h in history:
    if h['status'] == 'failed':
        print(f"  - {h['environment_name']}: {h['error_message']}")
```

---

## DRF Serializers

**File**: `qm_app/views/tanzu_renewal_views/serializers.py`

```python
"""
DRF Serializers for Tanzu Auto-Renewal API.
"""
from rest_framework import serializers
from qm_app.models import TanzuRegistration, TanzuRenewalHistory


class TanzuRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for TanzuRegistration model."""
    days_until_expiry = serializers.SerializerMethodField()

    class Meta:
        model = TanzuRegistration
        fields = [
            'id', 'environment_name', 'environment_id',
            'owner_name', 'owner_email', 'owner_team',
            'description', 'current_expiry', 'status',
            'last_renewed_at', 'last_pr_url', 'renewal_count',
            'days_until_expiry', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'environment_name', 'owner_name', 'owner_email',
            'owner_team', 'description', 'current_expiry',
            'last_renewed_at', 'last_pr_url', 'renewal_count',
            'created_at', 'updated_at',
        ]

    def get_days_until_expiry(self, obj) -> int:
        from datetime import date
        delta = obj.current_expiry - date.today()
        return delta.days


class TanzuRegistrationCreateSerializer(serializers.Serializer):
    """Serializer for batch registration request."""
    environment_ids = serializers.ListField(
        child=serializers.CharField(max_length=20, min_length=3),
        min_length=1,
        max_length=50,
        help_text="List of environment IDs (e.g., ['u6btx', 'ac4b2'])"
    )

    def validate_environment_ids(self, value):
        """Validate and deduplicate environment IDs."""
        seen = set()
        unique_ids = []
        for env_id in value:
            env_id_lower = env_id.strip().lower()
            if env_id_lower and env_id_lower not in seen:
                seen.add(env_id_lower)
                unique_ids.append(env_id_lower)
        return unique_ids


class TanzuRenewalTriggerSerializer(serializers.Serializer):
    """Serializer for renewal trigger request."""
    dry_run = serializers.BooleanField(
        default=False,
        help_text="If true, only check which environments need renewal"
    )
    environment_filter = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_null=True,
        help_text="Optional list of environment names to check"
    )


class TanzuRenewalHistorySerializer(serializers.ModelSerializer):
    """Serializer for TanzuRenewalHistory model."""
    environment_name = serializers.CharField(
        source='registration.environment_name',
        read_only=True
    )

    class Meta:
        model = TanzuRenewalHistory
        fields = [
            'id', 'environment_name', 'status',
            'previous_expiry', 'new_expiry',
            'pr_url', 'pr_number', 'branch_name',
            'error_message', 'triggered_by',
            'created_at', 'completed_at',
        ]


class TanzuRenewalResultSerializer(serializers.Serializer):
    """Serializer for renewal trigger response."""
    success = serializers.BooleanField()
    triggered_at = serializers.DateTimeField()
    environments_checked = serializers.IntegerField()
    renewals_triggered = serializers.IntegerField()
    details = serializers.ListField(child=serializers.DictField())
```

---

## Service Layer

**File**: `qm_app/services/github_service/tanzu_auto_renewal_service.py`

```python
"""
Tanzu Auto-Renewal Service

Service for automatically renewing Tanzu environment registrations
by creating PRs to extend expiration dates.
"""
import json
from datetime import date, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict

from django.conf import settings
from django.utils import timezone
from asgiref.sync import sync_to_async

from qm_app.services.github_service.github_base_service import GitHubBaseService
from qm_app.models import (
    TanzuRegistration,
    TanzuRenewalHistory,
    TanzuRegistrationStatus,
    TanzuRenewalStatus,
)
from qm_app.utils.logger import app_logger as logger
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_cache_key,
)


@dataclass
class RenewalResult:
    """Result of a single renewal attempt."""
    environment_name: str
    success: bool
    status: str
    pr_url: Optional[str] = None
    pr_number: Optional[int] = None
    new_expiry: Optional[str] = None
    error_message: Optional[str] = None
    skipped: bool = False
    skip_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class WhitelistEnvironment:
    """Environment data from whitelist JSON."""
    environment_name: str
    owner_team: str
    owner: str
    email: str
    expires: str
    description: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WhitelistEnvironment':
        return cls(
            environment_name=data.get('environmentName', ''),
            owner_team=data.get('ownerTeam', ''),
            owner=data.get('owner', ''),
            email=data.get('email', ''),
            expires=data.get('expires', ''),
            description=data.get('description', ''),
        )


class TanzuAutoRenewalService(GitHubBaseService):
    """
    Service for Tanzu environment auto-renewal.
    
    Responsibilities:
    - Fetch and parse whitelist JSON from GitHub
    - Register environments for auto-renewal
    - Create PRs to extend environment expiration
    - Track renewal history
    """

    CACHE_TTL = 300  # 5 minutes for whitelist cache

    def __init__(self):
        super().__init__()
        self.forked_repo = settings.TANZU_FORKED_REPO
        self.target_repo = settings.TANZU_TARGET_REPO
        self.target_branch = settings.TANZU_TARGET_BRANCH
        self.target_file_path = settings.TANZU_TARGET_FILE_PATH
        self.offset_days = settings.TANZU_RENEWAL_OFFSET_DAYS
        self.extension_days = settings.TANZU_RENEWAL_EXTENSION_DAYS
        self.env_prefix = settings.TANZU_ENVIRONMENT_PREFIX
        self.env_suffix = settings.TANZU_ENVIRONMENT_SUFFIX

    # -------------------------------------------------------------------------
    # Whitelist Operations
    # -------------------------------------------------------------------------

    def _get_whitelist_cache_key(self) -> str:
        """Generate cache key for whitelist."""
        return generate_cache_key('tanzu', 'whitelist', self.target_repo)

    async def fetch_whitelist_async(
        self,
        use_cache: bool = True
    ) -> List[WhitelistEnvironment]:
        """Fetch and parse whitelist JSON from GitHub."""
        cache_key = self._get_whitelist_cache_key()

        if use_cache:
            cached = safe_cache_get(cache_key)
            if cached:
                logger.debug("Returning cached whitelist")
                return [WhitelistEnvironment.from_dict(e) for e in cached]

        try:
            content = await self._fetch_file_content_async(
                self.target_repo,
                self.target_file_path,
                self.target_branch
            )
            data = json.loads(content)
            environments = data.get('environments', [])
            safe_cache_set(cache_key, environments, self.CACHE_TTL)
            return [WhitelistEnvironment.from_dict(e) for e in environments]
        except Exception as e:
            logger.error(f"Failed to fetch whitelist: {e}")
            raise

    async def _fetch_file_content_async(
        self, repo_name: str, file_path: str, branch: str
    ) -> str:
        """Fetch file content from GitHub repository."""
        @sync_to_async
        def _fetch():
            repo = self.github_client.get_repo(repo_name)
            content = repo.get_contents(file_path, ref=branch)
            return content.decoded_content.decode('utf-8')
        return await _fetch()

    def build_environment_name(self, env_id: str) -> str:
        """Build full environment name from ID."""
        return f"{self.env_prefix}{env_id}{self.env_suffix}"

    async def find_environment_in_whitelist(
        self, env_name: str
    ) -> Optional[WhitelistEnvironment]:
        """Find environment in whitelist by name."""
        environments = await self.fetch_whitelist_async()
        for env in environments:
            if env.environment_name == env_name:
                return env
        return None

    # -------------------------------------------------------------------------
    # Registration Operations
    # -------------------------------------------------------------------------

    async def register_environments(
        self,
        environment_ids: List[str],
        registered_by_ip: Optional[str] = None,
        registered_by_email: Optional[str] = None
    ) -> Dict[str, Any]:
        """Register multiple environments for auto-renewal."""
        successful = []
        failed = []

        for env_id in environment_ids:
            env_name = self.build_environment_name(env_id)
            try:
                existing = await sync_to_async(
                    TanzuRegistration.objects.filter(
                        environment_name=env_name
                    ).first
                )()

                if existing:
                    if existing.status == TanzuRegistrationStatus.INACTIVE:
                        existing.status = TanzuRegistrationStatus.ACTIVE
                        await sync_to_async(existing.save)()
                        successful.append({
                            'environment_id': env_id,
                            'environment_name': env_name,
                            'action': 'reactivated',
                        })
                    else:
                        failed.append({
                            'environment_id': env_id,
                            'environment_name': env_name,
                            'reason': 'Already registered',
                        })
                    continue

                env_data = await self.find_environment_in_whitelist(env_name)
                if not env_data:
                    failed.append({
                        'environment_id': env_id,
                        'environment_name': env_name,
                        'reason': 'Not found in whitelist',
                    })
                    continue

                registration = TanzuRegistration(
                    environment_name=env_name,
                    environment_id=env_id,
                    owner_name=env_data.owner,
                    owner_email=env_data.email,
                    owner_team=env_data.owner_team,
                    description=env_data.description,
                    current_expiry=date.fromisoformat(env_data.expires),
                    registered_by_ip=registered_by_ip,
                    registered_by_email=registered_by_email,
                )
                await sync_to_async(registration.save)()
                successful.append({
                    'environment_id': env_id,
                    'environment_name': env_name,
                    'action': 'registered',
                    'expires': env_data.expires,
                })
            except Exception as e:
                logger.error(f"Failed to register {env_name}: {e}")
                failed.append({
                    'environment_id': env_id,
                    'environment_name': env_name,
                    'reason': str(e),
                })

        return {'successful': successful, 'failed': failed}

    # -------------------------------------------------------------------------
    # Renewal Operations
    # -------------------------------------------------------------------------

    async def check_renewals_needed(self) -> List[TanzuRegistration]:
        """
        Get registrations that need renewal based on offset.
        
        Only fetches registrations with status:
        - ACTIVE: Ready for renewal
        - RENEWAL_FAILED: Previous renewal failed, retry
        
        Excludes:
        - INACTIVE: User opted out of auto-renewal
        - PENDING_RENEWAL: PR already open, handled separately
        """
        threshold_date = date.today() + timedelta(days=self.offset_days)

        @sync_to_async
        def _query():
            return list(
                TanzuRegistration.objects.filter(
                    status__in=[
                        TanzuRegistrationStatus.ACTIVE,
                        TanzuRegistrationStatus.RENEWAL_FAILED,
                    ],
                    current_expiry__lte=threshold_date
                )
            )
        return await _query()

    async def trigger_renewals(
        self,
        dry_run: bool = False,
        environment_filter: Optional[List[str]] = None
    ) -> List[RenewalResult]:
        """
        Trigger renewal process for eligible environments.

        Creates a SINGLE PR containing all environments that need renewal,
        rather than individual PRs per environment.

        For environments in PENDING_RENEWAL status, first checks the PR status:
        - If merged: Skip (no need for new PR)
        - If closed: Include in batch renewal
        - If still open: Update the existing PR content (handled separately)
        """
        results = []
        registrations = await self.check_renewals_needed()

        if environment_filter:
            registrations = [
                r for r in registrations
                if r.environment_name in environment_filter
            ]

        logger.info(f"Found {len(registrations)} environments needing renewal")

        if not registrations:
            return results

        # Handle dry run mode
        if dry_run:
            for registration in registrations:
                results.append(RenewalResult(
                    environment_name=registration.environment_name,
                    success=True,
                    status='dry_run',
                    skipped=True,
                    skip_reason='Dry run mode',
                ))
            return results

        # Separate environments by handling strategy
        pending_renewals = []
        new_renewals = []

        for registration in registrations:
            if registration.status == TanzuRegistrationStatus.PENDING_RENEWAL:
                pending_renewals.append(registration)
            else:
                new_renewals.append(registration)

        # Handle pending renewals individually (they have existing PRs)
        for registration in pending_renewals:
            result = await self._handle_pending_renewal(registration)
            results.append(result)

        # Batch new renewals into a single PR
        if new_renewals:
            batch_results = await self._renew_multiple_environments(new_renewals)
            results.extend(batch_results)

        return results

    async def _handle_pending_renewal(
        self, registration: TanzuRegistration
    ) -> RenewalResult:
        """
        Handle renewal for an environment that's already in pending status.

        Checks the existing PR status and takes appropriate action:
        - If merged: Skip (already renewed)
        - If closed: Create new renewal PR
        - If still open: Update the PR content with new expiry date
        """
        try:
            pr_status = await self.sync_pr_status(registration)
            
            if pr_status == 'merged':
                # PR was merged, no need for new renewal
                logger.info(
                    f"PR already merged for {registration.environment_name}, skipping"
                )
                return RenewalResult(
                    environment_name=registration.environment_name,
                    success=True,
                    status='already_renewed',
                    skipped=True,
                    skip_reason='PR already merged',
                )
            elif pr_status == 'closed':
                # PR was closed without merge, create a new one
                logger.info(
                    f"Previous PR closed for {registration.environment_name}, creating new PR"
                )
                # Reset status to active before creating new PR
                await sync_to_async(self._reset_registration_status)(registration)
                return await self._renew_single_environment(registration)
            elif pr_status == 'open':
                # PR is still open, update the content
                logger.info(
                    f"PR still open for {registration.environment_name}, updating content"
                )
                return await self._update_existing_pr(registration)
            else:
                # 'not_found' - no history found, create new PR
                logger.warning(
                    f"No PR history found for pending {registration.environment_name}, "
                    "creating new PR"
                )
                return await self._renew_single_environment(registration)
        except Exception as e:
            error_msg = str(e)
            logger.error(
                f"Failed to handle pending renewal for "
                f"{registration.environment_name}: {error_msg}"
            )
            return RenewalResult(
                environment_name=registration.environment_name,
                success=False,
                status='failed',
                error_message=error_msg,
            )

    def _reset_registration_status(self, registration: TanzuRegistration) -> None:
        """Reset registration status to ACTIVE so it can be retried."""
        registration.status = TanzuRegistrationStatus.ACTIVE
        registration.save(update_fields=['status', 'updated_at'])

    async def _update_existing_pr(
        self, registration: TanzuRegistration
    ) -> RenewalResult:
        """
        Update the content of an existing open PR with new expiry date.

        This handles the case where a PR is still pending review but we need
        to update the expiry date (e.g., environment was already extended manually).
        """
        @sync_to_async
        def _get_latest_history():
            return registration.renewal_history.filter(
                status=TanzuRenewalStatus.PR_CREATED
            ).first()

        history = await _get_latest_history()
        if not history or not history.branch_name:
            logger.warning(
                f"No active PR history with branch found for "
                f"{registration.environment_name}"
            )
            return await self._renew_single_environment(registration)

        new_expiry = date.today() + timedelta(
            days=self.extension_days
        )

        @sync_to_async
        def _update_pr_content():
            repo = self.github_client.get_repo(self.target_repo)

            # Get current file content from the PR branch
            content_file = repo.get_contents(
                self.target_file_path, ref=history.branch_name
            )
            content = json.loads(content_file.decoded_content.decode('utf-8'))

            # Update expiry date for the environment
            for env in content.get('environments', []):
                if env.get('environmentName') == registration.environment_name:
                    env['expires'] = new_expiry.isoformat()
                    break

            # Update the file in the existing branch
            # Use ensure_ascii=False to preserve Unicode characters (e.g., ó, ę, ż)
            repo.update_file(
                self.target_file_path,
                f"QAC-439; Update {registration.environment_name} "
                f"expiration to {new_expiry}",
                json.dumps(content, indent=4, ensure_ascii=False),
                content_file.sha,
                branch=history.branch_name
            )
            return history.pr_url, history.pr_number

        try:
            pr_url, pr_number = await _update_pr_content()

            # Update history with new expiry
            @sync_to_async
            def _update_history():
                history.new_expiry = new_expiry
                history.save(update_fields=['new_expiry'])
            await _update_history()

            logger.info(
                f"Updated existing PR for {registration.environment_name}: {pr_url}"
            )
            return RenewalResult(
                environment_name=registration.environment_name,
                success=True,
                status='pr_updated',
                pr_url=pr_url,
                pr_number=pr_number,
                new_expiry=new_expiry.isoformat(),
            )
        except Exception as e:
            error_msg = str(e)
            logger.error(
                f"Failed to update PR for {registration.environment_name}: {error_msg}"
            )
            return RenewalResult(
                environment_name=registration.environment_name,
                success=False,
                status='update_failed',
                error_message=error_msg,
            )

    async def _renew_single_environment(
        self, registration: TanzuRegistration
    ) -> RenewalResult:
        """Renew a single environment."""
        history = TanzuRenewalHistory(
            registration=registration,
            previous_expiry=registration.current_expiry,
            triggered_by='scheduled',
        )
        await sync_to_async(history.save)()

        try:
            await sync_to_async(registration.mark_renewal_pending)()
            new_expiry = date.today() + timedelta(
                days=self.extension_days
            )
            pr_url, pr_number, branch = await self._create_renewal_pr(
                registration, new_expiry
            )
            await sync_to_async(history.mark_completed)(
                pr_url, pr_number, new_expiry
            )

            logger.info(
                f"Created renewal PR for {registration.environment_name}: {pr_url}"
            )
            return RenewalResult(
                environment_name=registration.environment_name,
                success=True,
                status='pr_created',
                pr_url=pr_url,
                pr_number=pr_number,
                new_expiry=new_expiry.isoformat(),
            )
        except Exception as e:
            error_msg = str(e)
            logger.error(
                f"Failed to renew {registration.environment_name}: {error_msg}"
            )
            await sync_to_async(history.mark_failed)(error_msg)
            await sync_to_async(registration.mark_renewal_failed)()
            return RenewalResult(
                environment_name=registration.environment_name,
                success=False,
                status='failed',
                error_message=error_msg,
            )

    async def sync_pending_renewals(self) -> Dict[str, Any]:
        """Sync status of all registrations currently pending renewal."""
        @sync_to_async
        def _get_pending():
            return list(TanzuRegistration.objects.filter(
                status=TanzuRegistrationStatus.PENDING_RENEWAL
            ))
        
        pending_registrations = await _get_pending()
        
        results = {'checked': len(pending_registrations), 'merged': 0, 'closed': 0, 'still_open': 0, 'errors': 0}
        
        for reg in pending_registrations:
            try:
                status = await self.sync_pr_status(reg)
                if status == 'merged': results['merged'] += 1
                elif status == 'closed': results['closed'] += 1
                elif status == 'open': results['still_open'] += 1
            except Exception as e:
                results['errors'] += 1
                
        return results

    async def sync_pr_status(self, registration: TanzuRegistration) -> str:
        """
        Check and update the status of a pending renewal PR.
        
        When a PR is merged, fetches the actual expiry date from the GitHub
        repository to ensure the database reflects the committed value.
        """
        @sync_to_async
        def _get_latest_history():
            return registration.renewal_history.filter(
                status=TanzuRenewalStatus.PR_CREATED
            ).first()
            
        history = await _get_latest_history()
        if not history or not history.pr_number: return 'not_found'

        @sync_to_async
        def _check_github():
            repo = self.github_client.get_repo(self.target_repo)
            pr = repo.get_pull(history.pr_number)
            return pr.merged, pr.state

        merged, state = await _check_github()
        
        if merged:
            await sync_to_async(history.mark_merged)()
            
            # Fetch the actual expiry date from GitHub repo (source of truth)
            new_expiry = await self._fetch_expiry_from_repo(registration.environment_name)
            if new_expiry:
                await sync_to_async(registration.mark_renewed)(
                    history.pr_url, new_expiry
                )
                # Also update history with the actual merged expiry
                @sync_to_async
                def _update_history_expiry():
                    history.new_expiry = new_expiry
                    history.save(update_fields=['new_expiry'])
                await _update_history_expiry()
            else:
                # Fallback to stored value if fetch fails
                logger.warning(
                    f"Could not fetch expiry from repo for {registration.environment_name}, "
                    f"using stored value: {history.new_expiry}"
                )
                await sync_to_async(registration.mark_renewed)(
                    history.pr_url, history.new_expiry
                )
            return 'merged'
        elif state == 'closed':
            await sync_to_async(history.mark_closed)()
            await sync_to_async(registration.mark_renewal_failed)()
            return 'closed'
        
        return 'open'

    async def _fetch_expiry_from_repo(self, environment_name: str) -> Optional[date]:
        """
        Fetch the current expiry date for an environment from the GitHub repository.
        
        This is used after a PR is merged to get the actual committed value.
        """
        try:
            # Force refresh without cache
            content = await self._fetch_file_content_async(
                self.target_repo,
                self.target_file_path,
                self.target_branch
            )
            data = json.loads(content)
            for env in data.get('environments', []):
                if env.get('environmentName') == environment_name:
                    return date.fromisoformat(env.get('expires', ''))
        except Exception as e:
            logger.error(f"Failed to fetch expiry from repo for {environment_name}: {e}")
        return None

    async def _create_renewal_pr(
        self, registration: TanzuRegistration, new_expiry: date
    ) -> Tuple[str, int, str]:
        """Create a PR directly in the target repository."""
        branch_name = f"auto-renewal/{registration.environment_name}/{timezone.now().strftime('%Y%m%d-%H%M%S')}"

        @sync_to_async
        def _create_pr():
            repo = self.github_client.get_repo(self.target_repo)
            content_file = repo.get_contents(self.target_file_path, ref=self.target_branch)
            content = json.loads(content_file.decoded_content.decode('utf-8'))

            for env in content.get('environments', []):
                if env.get('environmentName') == registration.environment_name:
                    env['expires'] = new_expiry.isoformat()
                    break

            base_ref = repo.get_git_ref(f"heads/{self.target_branch}")
            repo.create_git_ref(f"refs/heads/{branch_name}", base_ref.object.sha)

            # Use ensure_ascii=False to preserve Unicode characters (e.g., ó, ę, ż)
            repo.update_file(
                self.target_file_path,
                f"QAC-439; Extend {registration.environment_name} expiration to {new_expiry}",
                json.dumps(content, indent=4, ensure_ascii=False),
                content_file.sha,
                branch=branch_name
            )

            pr = repo.create_pull(
                title=f"QAC-439; Extend {registration.environment_name} expiration to {new_expiry}",
                body=self._generate_pr_body(registration, new_expiry),
                head=branch_name,
                base=self.target_branch
            )
            return pr.html_url, pr.number, branch_name

        return await _create_pr()

    def _generate_pr_body(
        self, registration: TanzuRegistration, new_expiry: date
    ) -> str:
        """Generate PR body content."""
        return f"""## Tanzu Environment Auto-Renewal

This PR was automatically generated by the Quality Analyst Auto-Renewal Service.

### Environment Details
- **Name**: {registration.environment_name}
- **Owner**: {registration.owner_name} ({registration.owner_email})
- **Team**: {registration.owner_team}
- **Previous Expiration**: {registration.current_expiry}
- **New Expiration**: {new_expiry} (+{self.extension_days} days)

### Reason
Environment was registered for auto-renewal and is approaching its expiration date (within {self.offset_days} days).

### Owner Notification
cc: @{registration.owner_email.split('@')[0]} ({registration.owner_email})

Please review this auto-renewal request. If you no longer need this environment, please close this PR and cancel the auto-renewal registration.

---
*This PR was generated automatically. Please review and merge to extend the environment.*
"""
```

---

## Batch Renewal Strategy

When multiple environments need renewal simultaneously, the service creates a **single PR** that includes all environments rather than individual PRs for each. This approach:

- **Reduces PR noise**: Fewer PRs for reviewers to process
- **Improves efficiency**: Single GitHub API call for multiple environments
- **Consolidates notifications**: All owners notified in one PR

### Batch Renewal Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    trigger_renewals()                            │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
               ┌──────────────────────────────┐
               │ check_renewals_needed()      │
               │ Get all eligible environments│
               └──────────────┬───────────────┘
                              │
                              ▼
               ┌──────────────────────────────┐
               │ Separate by status           │
               └──────────────┬───────────────┘
                              │
          ┌───────────────────┴───────────────────┐
          │                                       │
          ▼                                       ▼
┌─────────────────────┐             ┌─────────────────────────────┐
│ PENDING_RENEWAL     │             │ ACTIVE or RENEWAL_FAILED    │
│ (has existing PR)   │             │ (needs new PR)              │
└─────────┬───────────┘             └─────────────┬───────────────┘
          │                                       │
          ▼                                       ▼
┌─────────────────────┐             ┌─────────────────────────────┐
│ Handle individually │             │ _renew_multiple_environments│
│ via existing logic  │             │ (Batch into SINGLE PR)     │
└─────────────────────┘             └─────────────────────────────┘
```

### Key Batch Methods

| Method | Description |
|--------|-------------|
| `_renew_multiple_environments()` | Renews all provided registrations in a single PR |
| `_create_batch_renewal_pr()` | Creates one PR that updates ALL environment expiry dates |
| `_generate_batch_pr_body()` | Generates PR body with table of all environments |

### Batch PR Content Examples

**Branch Name Format:**
```
auto-renewal/batch-3-envs/20251224-145600
```

**PR Title:**
```
QAC-439; Extend 3 environments expiration to 2026-02-22
```

**PR Body (Batch):**

```markdown
## Tanzu Environment Auto-Renewal (Batch)

This PR was automatically generated by the Quality Analyst Auto-Renewal Service.

### Summary
- **Environments Renewed**: 3
- **New Expiration Date**: 2026-02-22 (+60 days)

### Environment Details

| Environment Name | Owner | Team | Previous Expiry | New Expiry |
|------------------|-------|------|-----------------|------------|
| mci-u6btx-dev | John Doe | BI-Integrations CTC | 2025-12-25 | 2026-02-22 |
| mci-ac4b2-dev | Jane Smith | Platform Engineering | 2025-12-26 | 2026-02-22 |
| mci-xyz99-dev | Bob Wilson | Quality CTC | 2025-12-27 | 2026-02-22 |

### Reason
These environments were registered for auto-renewal and are approaching their expiration dates (within 7 days).

### Owner Notifications
- @bob.wilson (bob.wilson@example.com)
- @jane.smith (jane.smith@example.com)
- @john.doe (john.doe@example.com)

Please review this auto-renewal request. If you no longer need an environment, please close this PR for that specific environment or cancel its auto-renewal registration.

---
*This PR was generated automatically. Please review and merge to extend the environments.*
```

### Implementation in Service

```python
async def _renew_multiple_environments(
    self, registrations: List[TanzuRegistration]
) -> List[RenewalResult]:
    """
    Renew multiple environments in a single PR.

    Creates one PR that updates the expiry dates for all provided
    registrations, reducing PR noise and reviewer burden.
    """
    results = []
    new_expiry = date.today() + timedelta(days=self.extension_days)

    # Create history records for all registrations
    histories = []
    for registration in registrations:
        history = TanzuRenewalHistory(
            registration=registration,
            previous_expiry=registration.current_expiry,
            triggered_by='scheduled',
        )
        await sync_to_async(history.save)()
        histories.append(history)
        await sync_to_async(registration.mark_renewal_pending)()

    try:
        # Create a single batch PR for all environments
        pr_url, pr_number, branch = await self._create_batch_renewal_pr(
            registrations, new_expiry
        )

        # Update all histories and registrations with PR info
        for i, registration in enumerate(registrations):
            # ... update registration and history with PR details
            results.append(RenewalResult(
                environment_name=registration.environment_name,
                success=True,
                status='pr_created',
                pr_url=pr_url,  # Same PR URL for all environments
                pr_number=pr_number,
                new_expiry=new_expiry.isoformat(),
            ))

    except Exception as e:
        # Mark all as failed if batch PR creation fails
        for registration in registrations:
            results.append(RenewalResult(
                environment_name=registration.environment_name,
                success=False,
                status='failed',
                error_message=str(e),
            ))

    return results
```

### API Response with Batch Renewal

When multiple environments are renewed in a batch, the trigger API response shows the same PR URL for all environments:

```json
{
  "success": true,
  "triggered_at": "2025-12-24T05:00:00Z",
  "environments_checked": 3,
  "renewals_triggered": 3,
  "details": [
    {
      "environment_name": "mci-u6btx-dev",
      "success": true,
      "status": "pr_created",
      "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/130",
      "pr_number": 130,
      "new_expiry": "2026-02-22",
      "skipped": false
    },
    {
      "environment_name": "mci-ac4b2-dev",
      "success": true,
      "status": "pr_created",
      "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/130",
      "pr_number": 130,
      "new_expiry": "2026-02-22",
      "skipped": false
    },
    {
      "environment_name": "mci-xyz99-dev",
      "success": true,
      "status": "pr_created",
      "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/130",
      "pr_number": 130,
      "new_expiry": "2026-02-22",
      "skipped": false
    }
  ]
}
```

Note that all three environments share the same `pr_url` and `pr_number` since they were batched into a single PR.

---

## Pending Renewal Flow

When triggering renewals, the service first checks if an environment is already in `PENDING_RENEWAL` status. This indicates that a previous renewal PR was created but hasn't been processed yet. The service uses `sync_pr_status()` to check the GitHub PR status and handles each case appropriately:

### Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    trigger_renewals()                            │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
                   ┌──────────────────┐
                   │ Is environment    │
                   │ PENDING_RENEWAL?  │
                   └────────┬─────────┘
                           │
              ┌────────────┴────────────┐
              │                         │
              ▼ Yes                     ▼ No
    ┌────────────────────┐    ┌────────────────────┐
    │ _handle_pending_   │    │ _renew_single_     │
    │ renewal()          │    │ environment()      │
    └────────┬───────────┘    └────────────────────┘
             │
             ▼
    ┌────────────────────┐
    │ sync_pr_status()   │
    │ Check GitHub PR    │
    └────────┬───────────┘
             │
    ┌────────┴────────┬──────────┬──────────┐
    │                 │          │          │
    ▼ merged          ▼ closed   ▼ open     ▼ not_found
┌──────────┐   ┌───────────┐  ┌─────────┐  ┌───────────┐
│ SKIP     │   │ Create    │  │ Update  │  │ Create    │
│ Already  │   │ NEW PR    │  │ existing│  │ NEW PR    │
│ renewed  │   │           │  │ PR      │  │           │
└──────────┘   └───────────┘  └─────────┘  └───────────┘
```

### PR Status Handling

| PR Status | Action | RenewalResult Status |
|-----------|--------|---------------------|
| `merged` | Skip renewal, mark as already renewed | `already_renewed` |
| `closed` | Reset to ACTIVE, create new PR | `pr_created` |
| `open` | Update existing PR content with new expiry | `pr_updated` |
| `not_found` | Create new PR | `pr_created` |

### Key Methods

- **`_handle_pending_renewal()`**: Entry point for handling pending environments
- **`sync_pr_status()`**: Checks GitHub API for PR state (merged/closed/open)
- **`_update_existing_pr()`**: Updates the file content on an existing branch
- **`_reset_registration_status()`**: Resets registration to ACTIVE for retry

---

## Encoding Considerations

When writing JSON content to GitHub, special care must be taken with Unicode characters to avoid encoding issues.

### Problem

The whitelist JSON contains owner names with international characters (e.g., Polish names like "Artur Górski"). By default, Python's `json.dumps()` uses `ensure_ascii=True`, which escapes non-ASCII characters:

```json
// Before (incorrect - uses escape sequences)
{
    "owner": "Artur G\u00f3rski"
}

// After (correct - preserves Unicode)
{
    "owner": "Artur Górski"
}
```

### Solution

Use `ensure_ascii=False` when serializing JSON content:

```python
# CORRECT: Preserves Unicode characters
json.dumps(content, indent=4, ensure_ascii=False)

# INCORRECT: Converts to escape sequences
json.dumps(content, indent=4)  # Default: ensure_ascii=True
```

### Implementation

The fix is applied in two locations:

1. **`_create_renewal_pr()`** - When creating a new PR
2. **`_update_existing_pr()`** - When updating an existing PR

Both use:
```python
repo.update_file(
    self.target_file_path,
    commit_message,
    json.dumps(content, indent=4, ensure_ascii=False),  # Preserve Unicode
    content_file.sha,
    branch=branch_name
)
```

### Affected Characters

Common international characters that benefit from this fix:

| Character | Escaped Form | Language |
|-----------|--------------|----------|
| ó | `\u00f3` | Polish, Spanish |
| ę | `\u0119` | Polish |
| ż | `\u017c` | Polish |
| ñ | `\u00f1` | Spanish |
| ü | `\u00fc` | German |
| è | `\u00e8` | French, Italian |

---

## Views

**File**: `qm_app/views/tanzu_renewal_views/__init__.py`

```python
"""
Tanzu Auto-Renewal Views.
"""
from django.http import JsonResponse
from django.views import View
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from asgiref.sync import async_to_sync

from qm_app.utils.logger import app_logger as logger
from qm_app.models import TanzuRegistration, TanzuRenewalHistory
from qm_app.services.github_service.tanzu_auto_renewal_service import (
    TanzuAutoRenewalService
)
from .serializers import (
    TanzuRegistrationSerializer,
    TanzuRegistrationCreateSerializer,
    TanzuRenewalTriggerSerializer,
    TanzuRenewalHistorySerializer,
)


@method_decorator(csrf_exempt, name='dispatch')
class TanzuRegistrationListCreateView(View):
    """List and create Tanzu registrations."""

    async def get(self, request):
        """List all registrations."""
        registrations = await sync_to_async(list)(
            TanzuRegistration.objects.all()
        )
        serializer = TanzuRegistrationSerializer(registrations, many=True)
        return JsonResponse({'registrations': serializer.data})

    async def post(self, request):
        """Register environments for auto-renewal."""
        import json
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

        serializer = TanzuRegistrationCreateSerializer(data=data)
        if not serializer.is_valid():
            return JsonResponse(serializer.errors, status=400)

        service = TanzuAutoRenewalService()
        client_ip = request.META.get('REMOTE_ADDR')
        result = await service.register_environments(
            serializer.validated_data['environment_ids'],
            registered_by_ip=client_ip,
        )

        return JsonResponse({
            'success': True,
            **result
        })


@method_decorator(csrf_exempt, name='dispatch')
class TanzuRegistrationDetailView(View):
    """Get or deactivate a single registration."""

    async def get(self, request, pk):
        """Get registration detail."""
        try:
            registration = await sync_to_async(
                TanzuRegistration.objects.get
            )(pk=pk)
            serializer = TanzuRegistrationSerializer(registration)
            return JsonResponse(serializer.data)
        except TanzuRegistration.DoesNotExist:
            return JsonResponse({'error': 'Not found'}, status=404)

    async def delete(self, request, pk):
        """Deactivate registration."""
        try:
            registration = await sync_to_async(
                TanzuRegistration.objects.get
            )(pk=pk)
            await sync_to_async(registration.deactivate)()
            return JsonResponse({'success': True})
        except TanzuRegistration.DoesNotExist:
            return JsonResponse({'error': 'Not found'}, status=404)


@method_decorator(csrf_exempt, name='dispatch')
class TanzuRenewalTriggerView(View):
    """Jenkins trigger endpoint for renewal checks."""

    async def post(self, request):
        """Trigger renewal check."""
        import json
        from django.utils import timezone

        try:
            data = json.loads(request.body) if request.body else {}
        except json.JSONDecodeError:
            data = {}

        serializer = TanzuRenewalTriggerSerializer(data=data)
        if not serializer.is_valid():
            return JsonResponse(serializer.errors, status=400)

        service = TanzuAutoRenewalService()
        results = await service.trigger_renewals(
            dry_run=serializer.validated_data.get('dry_run', False),
            environment_filter=serializer.validated_data.get('environment_filter'),
        )

        renewals_triggered = sum(1 for r in results if r.success and not r.skipped)

        return JsonResponse({
            'success': True,
            'triggered_at': timezone.now().isoformat(),
            'environments_checked': len(results),
            'renewals_triggered': renewals_triggered,
            'details': [r.to_dict() for r in results],
        })


class TanzuWhitelistEnvironmentsView(View):
    """Query whitelist environments."""

    async def get(self, request):
        """Get all environments from whitelist."""
        service = TanzuAutoRenewalService()
        environments = await service.fetch_whitelist_async()
        return JsonResponse({
            'environments': [
                {
                    'environment_name': e.environment_name,
                    'owner': e.owner,
                    'email': e.email,
                    'owner_team': e.owner_team,
                    'expires': e.expires,
                    'description': e.description,
                }
                for e in environments
            ]
        })


class TanzuRenewalHistoryView(View):
    """View renewal history."""

    async def get(self, request):
        """Get renewal history."""
        limit = int(request.GET.get('limit', 50))
        history = await sync_to_async(list)(
            TanzuRenewalHistory.objects.select_related('registration')[:limit]
        )
        serializer = TanzuRenewalHistorySerializer(history, many=True)
        return JsonResponse({'history': serializer.data})
```

---

## Error Handling

The service implements comprehensive error handling:

1. **API Layer**: DRF serializers validate input; views return appropriate HTTP status codes
2. **Service Layer**: Try/except blocks with logging; errors stored in history
3. **Database Layer**: Status tracking for recovery (pending → success/failed)
4. **GitHub API**: Errors caught and recorded for debugging

### Error Response Structure

```json
{
    "success": false,
    "error": "Failed to register environment",
    "details": [
        {
            "environment_id": "xyz12",
            "reason": "Not found in whitelist"
        }
    ]
}
```

### HTTP Status Codes

| Code | Meaning |
|------|---------|
| 200 | Success |
| 400 | Bad Request (validation error) |
| 404 | Not Found |
| 500 | Internal Server Error |

---

## Testing Approach

**File**: `qm_app/services/github_service/tests/test_tanzu_auto_renewal_service.py`

```python
"""
Tests for Tanzu Auto-Renewal Service.
"""
import pytest
from datetime import date, timedelta
from unittest.mock import patch, AsyncMock

from django.test import TestCase
from asgiref.sync import async_to_sync

from qm_app.models import TanzuRegistration, TanzuRenewalHistory
from qm_app.services.github_service.tanzu_auto_renewal_service import (
    TanzuAutoRenewalService,
    WhitelistEnvironment,
)


class TestTanzuAutoRenewalService(TestCase):
    """Test cases for TanzuAutoRenewalService."""

    def setUp(self):
        self.service = TanzuAutoRenewalService()

    def test_build_environment_name(self):
        """Test environment name construction."""
        result = self.service.build_environment_name('u6btx')
        self.assertEqual(result, 'mci-u6btx-dev')

    @patch.object(TanzuAutoRenewalService, 'fetch_whitelist_async')
    def test_find_environment_in_whitelist_found(self, mock_fetch):
        """Test finding environment in whitelist."""
        mock_fetch.return_value = [
            WhitelistEnvironment(
                environment_name='mci-u6btx-dev',
                owner_team='BI-Integrations CTC',
                owner='Test User',
                email='test@example.com',
                expires='2026-02-21',
                description='Test environment',
            )
        ]
        result = async_to_sync(
            self.service.find_environment_in_whitelist
        )('mci-u6btx-dev')
        self.assertIsNotNone(result)
        self.assertEqual(result.environment_name, 'mci-u6btx-dev')

    def test_check_renewals_needed_filters_by_offset(self):
        """Test that only environments within offset are returned."""
        TanzuRegistration.objects.create(
            environment_name='mci-expiring-dev',
            environment_id='expiring',
            owner_name='Test',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=5),
        )
        TanzuRegistration.objects.create(
            environment_name='mci-notexpiring-dev',
            environment_id='notexpiring',
            owner_name='Test',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=30),
        )
        result = async_to_sync(self.service.check_renewals_needed)()
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].environment_name, 'mci-expiring-dev')
```

### Test Categories

1. **Unit Tests**: Service methods, serializer validation, model methods
2. **Integration Tests**: API endpoints with database
3. **Mock Tests**: GitHub API interactions with mocked responses

### Running Tests

```bash
# Run all Tanzu tests
python manage.py test qm_app.services.github_service.tests.test_tanzu_auto_renewal_service

# Run with coverage
pytest --cov=qm_app.services.github_service.tanzu_auto_renewal_service
```

---

## Implementation Checklist

- [x] Create `qm_app/models/tanzu_models.py`
- [x] Update `qm_app/models/__init__.py`
- [x] Add `TanzuRenewalSettings` to `quality_management/config.py`
- [x] Add settings to `quality_management/settings.py`
- [x] Create `qm_app/urls/tanzu_renewal_urls.py`
- [x] Update `qm_app/urls/__init__.py`
- [x] Create `qm_app/views/tanzu_renewal_views/` folder
- [x] Create `qm_app/views/tanzu_renewal_views/__init__.py`
- [x] Create `qm_app/views/tanzu_renewal_views/serializers.py`
- [x] Create `qm_app/services/github_service/tanzu_auto_renewal_service.py`
- [x] Run migrations: `python manage.py makemigrations && python manage.py migrate`
- [x] Add tests
- [ ] Update environment variables in `.env` (optional - uses sensible defaults)

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-24 | QA Team | Initial backend design |
| 1.1 | 2025-12-24 | Antigravity | Backend implementation complete |
| 1.2 | 2025-12-24 | Antigravity | Added pending renewal flow (check PR status before creating new PR) and fixed Unicode encoding with ensure_ascii=False |
| 1.3 | 2025-12-24 | Antigravity | Changed new_expiry calculation to use current date; after PR merge, fetch actual expiry from GitHub repo (source of truth) |

