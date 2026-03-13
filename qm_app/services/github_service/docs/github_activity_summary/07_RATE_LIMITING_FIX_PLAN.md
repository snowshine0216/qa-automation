# GitHub Activity Summary API - Rate Limiting Fix Plan

## Document Information

| Field | Value |
|-------|-------|
| **Created** | 2026-01-14 |
| **Status** | Proposed |
| **Priority** | Medium |
| **Related Documents** | `05_API_IMPLEMENTATION_TDD_PLAN.md`, `05_API_IMPLEMENTATION_REVIEW_FINDINGS.md` |

---

## 1. Executive Summary

This document outlines a fix plan for implementing rate limiting on the GitHub Activity Summary API endpoints. Currently, both the POST (task creation) and GET (polling) endpoints have **no rate limiting**, which poses risks for aggressive polling and resource exhaustion.

---

## 2. Current State Analysis

### 2.1 Rate Limiting Status: ❌ NOT IMPLEMENTED

The TDD plan (`05_API_IMPLEMENTATION_TDD_PLAN.md`) explicitly states:

| Decision | Value | Rationale |
|----------|-------|-----------|
| **Rate Limiting** | None | Not required for initial implementation |

### 2.2 Current Implementation

```python
# qm_app/views/github_activity_views/github_activity_views.py

@api_view(['POST'])
@permission_classes([AllowAny])  # No rate limiting
def start_github_activity_summary(request):
    ...

@api_view(['GET'])  
@permission_classes([AllowAny])  # No rate limiting
def get_github_activity_summary_status(request, task_id):
    ...
```

### 2.3 Existing Rate Limiting Patterns in Codebase

| Component | Location | Type | Suitable? |
|-----------|----------|------|-----------|
| `RateLimiter` | `qm_app/services/teams_service/rate_limiter.py` | Token bucket (async, service-level) | ❌ Not for HTTP views |
| `django-ratelimit` | Not installed | Decorator-based | ❌ Not in project |
| DRF Throttling | Built into DRF | `@throttle_classes` decorator | ✅ **Recommended** |

---

## 3. Risk Assessment

### 3.1 Identified Risks

| Risk | Severity | Impact | Likelihood |
|------|----------|--------|------------|
| **Aggressive GET Polling** | Medium | Redis/RabbitMQ overload from rapid status checks | High |
| **POST Abuse** | Low-Medium | Unlimited Celery task creation | Medium |
| **Resource Exhaustion** | Medium | Celery queue flooded with concurrent summaries | Medium |
| **Memory Spike on Serialization** | Moderate | Large `json.dumps(result_dict)` in `store_result_if_large` | Low (MAX_USER_COUNT=50 enforced) |

### 3.2 Mitigations Already in Place

- ✅ `MAX_USER_COUNT = 50` enforced in serializer validation
- ✅ Per-user timeout limits (5-300 seconds)
- ✅ Large payload offloading to MinIO (>512KB)
- ❌ **No API-level rate limiting**

---

## 4. Proposed Solution: DRF Throttling

### 4.1 Approach Selection

**Recommendation: Django REST Framework Throttling**

| Option | Pros | Cons | Decision |
|--------|------|------|----------|
| DRF Throttling | Built-in, idiomatic, easy | Requires DRF | ✅ **Selected** |
| `django-ratelimit` | Flexible | New dependency | ❌ |
| Nginx-level | Infrastructure-based | Harder to customize | ❌ |
| Custom middleware | Full control | Maintenance overhead | ❌ |

### 4.2 Proposed Throttle Rates

| Endpoint | Rate | Rationale |
|----------|------|-----------|
| `POST /api/github/activity-summary/` | **10/min** | Each request spawns Celery task (expensive) |
| `GET /api/github/activity-summary/{task_id}/` | **60/min** | Allows 1 poll/second (reasonable for UI) |

---

## 5. Implementation Plan

### Phase 1: Create Throttle Classes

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

### Phase 2: Update Django Settings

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

### Phase 3: Apply Throttles to Views

**File:** `qm_app/views/github_activity_views/github_activity_views.py`

```python
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from qm_app.utils.throttles import (
    ActivitySummaryStartThrottle,
    ActivitySummaryPollingThrottle
)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ActivitySummaryStartThrottle])  # ADD THIS
def start_github_activity_summary(request):
    """Start a GitHub activity summary task."""
    # ... existing implementation ...


@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([ActivitySummaryPollingThrottle])  # ADD THIS
def get_github_activity_summary_status(request, task_id):
    """Poll for task status and results."""
    # ... existing implementation ...
```

### Phase 4: Configuration Integration (Optional)

**File:** `config/github_service.yaml`

```yaml
activity_summary_api:
  # ... existing config ...
  
  # API Rate Limiting Configuration
  # Controls request throttling to prevent abuse
  rate_limiting:
    enabled: true
    start_requests_per_minute: 10    # POST /activity-summary/
    polling_requests_per_minute: 60  # GET /activity-summary/{task_id}/
```

---

## 6. Test Cases

### 6.1 Unit Tests for Throttling

**File:** `qm_app/services/github_service/tests/test_throttling.py`

```python
"""
Test cases for Activity Summary API rate limiting.
"""

import pytest
from django.test import override_settings
from rest_framework.test import APIClient
from rest_framework import status


class TestActivitySummaryThrottling:
    """Test rate limiting on Activity Summary endpoints."""
    
    @pytest.fixture
    def client(self):
        return APIClient()
    
    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '2/min',  # Low limit for testing
            }
        }
    )
    def test_post_throttle_limits_requests(self, client):
        """Test that POST endpoint is throttled after limit exceeded."""
        url = '/api/github/activity-summary/'
        
        # First 2 requests should succeed (or return 202)
        for _ in range(2):
            response = client.post(url, {}, format='json')
            assert response.status_code in [202, 400]  # 400 if validation fails
        
        # Third request should be throttled
        response = client.post(url, {}, format='json')
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    
    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_polling': '3/min',  # Low limit for testing
            }
        }
    )
    def test_get_throttle_limits_polling(self, client):
        """Test that GET endpoint is throttled after limit exceeded."""
        url = '/api/github/activity-summary/test-task-id/'
        
        # First 3 requests should succeed (return 200 with PENDING status)
        for _ in range(3):
            response = client.get(url)
            assert response.status_code == status.HTTP_200_OK
        
        # Fourth request should be throttled
        response = client.get(url)
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    
    def test_throttle_response_includes_retry_after(self, client):
        """Test that 429 response includes Retry-After header."""
        # Implementation test
        pass
```

---

## 7. Documentation Updates

### 7.1 Update 06_API_README.md

Add Rate Limiting section:

```markdown
## Rate Limiting

The API implements rate limiting to prevent abuse:

| Endpoint | Limit | Response on Exceed |
|----------|-------|-------------------|
| `POST /api/github/activity-summary/` | 10 requests/min | 429 Too Many Requests |
| `GET /api/github/activity-summary/{task_id}/` | 60 requests/min | 429 Too Many Requests |

### Handling Rate Limits

When rate limited, the API returns:

```json
{
    "detail": "Request was throttled. Expected available in X seconds."
}
```

Clients should:
1. Check for HTTP 429 status code
2. Read `Retry-After` header for backoff duration
3. Implement exponential backoff for retries
```

---

## 8. Rollout Plan

| Phase | Task | Effort | Owner |
|-------|------|--------|-------|
| 1 | Create `qm_app/utils/throttles.py` | 0.5 hr | - |
| 2 | Update `settings.py` with throttle rates | 0.25 hr | - |
| 3 | Apply decorators to GitHub views | 0.25 hr | - |
| 4 | Apply decorators to Jira views (when implemented) | 0.25 hr | - |
| 5 | Add unit tests | 1 hr | - |
| 6 | Update API documentation | 0.5 hr | - |

**Total Estimated Effort:** ~3 hours

---

## 9. Future Considerations

### 9.1 Per-User vs Per-IP Throttling

Current implementation throttles by IP address. Consider:
- **Per-user throttling** if authentication is added later
- **API key throttling** for programmatic access

### 9.2 Dynamic Rate Adjustment

For production, consider:
- Redis-backed throttle cache (already using Redis for Celery)
- Configurable rates via YAML (Phase 4)
- Monitoring/alerting on throttle events

### 9.3 Jira API Consistency

When implementing Jira Activity Summary API, reuse the same throttle classes:

```python
# qm_app/views/jira_activity_views/jira_activity_views.py

@throttle_classes([ActivitySummaryStartThrottle])
def start_jira_activity_summary(request):
    ...

@throttle_classes([ActivitySummaryPollingThrottle])
def get_jira_activity_summary_status(request, task_id):
    ...
```

---

## 10. Approval

| Reviewer | Status | Date |
|----------|--------|------|
| - | Pending | - |

---

## Appendix: Related Code References

- **Existing Rate Limiter (Teams Service):** `qm_app/services/teams_service/rate_limiter.py`
- **GitHub Activity Views:** `qm_app/views/github_activity_views/github_activity_views.py`
- **TDD Plan:** `qm_app/services/github_service/docs/github_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md`
- **Review Findings:** `qm_app/services/jira_service/docs/jira_activity_summary/05_API_IMPLEMENTATION_REVIEW_FINDINGS.md`
