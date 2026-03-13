# Jira Job Views - Celery Integration TDD Design

## 1. Requirement Analysis

### 1.1 Objective

Migrate `jira_job_views.py` from using the synchronous `jira_background_service` (threading-based) to a Celery-based approach for job submission and execution, following the established patterns in `jira_activity_summary_views.py`.

### 1.2 Current State Analysis

**Current Implementation (`jira_job_views.py`)**:

- Uses `JiraBackgroundJobService` (threading-based) from `jira_background_service.py`
- `JiraJobSubmissionView`: Creates job, calls `_async_prepare_copy_job()` directly
- `JiraJobConfirmView`: Calls `background_service.execute_copy_job()` which spawns a thread
- Polling via `JiraJobPollingView` checks `background_service.get_running_jobs()`

**Target Implementation**:

- Use Celery task `copy_test_sets_task` from `jira_copy_tasks.py`
- Follow patterns from `jira_activity_summary_views.py`:
  - REST Framework decorators
  - DRF serializers for validation
  - Celery `AsyncResult` for status polling
  - `api_utils` for consistent response building

### 1.3 Functional Requirements

1. **Job Submission Endpoint** (`POST /api/jira/copy-test-sets/`)
   - Accept request with filter_criteria, sprint_mapping, target_release
   - Create `JiraJobStatus` record in database
   - Dispatch Celery task `copy_test_sets_task`
   - Return task_id for polling

2. **Job Confirmation Endpoint** (NEW approach: merged into submission)
   - Option A: Keep two-step workflow (preview → confirm → execute)
   - Option B: Single-step (validate → dispatch immediately)
   - **Decision: Keep two-step** for backward compatibility with UI

3. **Job Status Polling Endpoint** (`GET /api/jira/copy-test-sets/{task_id}/`)
   - Use `AsyncResult` to get Celery task state
   - Map Celery states to API statuses using `api_utils.map_celery_state()`
   - Return progress information

4. **Job Cancellation** (`POST /api/jira/copy-test-sets/{job_id}/cancel/`)
   - Revoke Celery task if running
   - Update database status to 'cancelled'

### 1.4 Non-Functional Requirements

1. **Performance**: Celery workers handle background processing
2. **Scalability**: Horizontal scaling via multiple workers
3. **Resilience**: Celery retry mechanisms, job status preserved in DB
4. **Observability**: Task states, progress tracking, logging
5. **Reliability**:
   - **Zombie Job Handling**: Polling logic should detect if a task is 'running' in DB but Celery result is gone/unknown (timeout check).
   - **Task Validation**: Serializer used before dispatch.

---

## 2. Architecture Overview

### 2.1 Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         API Layer (Views)                                │
│                                                                          │
│  ┌─────────────────────┐    ┌──────────────────────┐                    │
│  │ CeleryJobSubmitView │    │ CeleryJobStatusView  │                    │
│  │ POST /submit/       │    │ GET /{task_id}/      │                    │
│  └─────────┬───────────┘    └──────────┬───────────┘                    │
│            │                           │                                 │
│      ┌─────▼─────────────────┐    ┌────▼────────────────┐               │
│      │ JiraCopyTestSetRequest│    │ AsyncResult(task_id)│               │
│      │ Serializer (validate) │    │ (Celery Result)     │               │
│      └─────────┬─────────────┘    └─────────────────────┘               │
└────────────────┼────────────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                       Celery Task Layer                                  │
│                                                                          │
│  ┌───────────────────────────────────────────────────────┐              │
│  │              copy_test_sets_task                       │              │
│  │  - Task states: STARTED → SEARCHING → COPYING → SUCCESS│             │
│  │  - Progress callbacks via self.update_state()          │             │
│  └────────────────────────────────────────────────────────┘             │
│                              │                                           │
└──────────────────────────────┼──────────────────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     Service Layer (JiraCopyTestSet)                      │
│                                                                          │
│  - copy_test_sets_with_job_tracking()                                    │
│  - Search test sets (JiraSearchService)                                  │
│  - Batch copy operations                                                 │
│  - Job tracking (JiraJobStatus updates)                                  │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Data Flow

```
1. User Request → CeleryJobSubmitView
2. Serializer validates request
3. Create JiraJobStatus record (status='queued')
4. Dispatch copy_test_sets_task.delay(request_dict)
5. Return {task_id, job_id, status='STARTED'}
6. Celery worker picks up task
7. Task → JiraCopyTestSet.copy_test_sets_with_job_tracking()
8. Task updates Celery state: SEARCHING → COPYING → SUCCESS
9. User polls CeleryJobStatusView with task_id
10. View returns progress from AsyncResult(task_id)
```

### 2.3 Two-Step vs Single-Step Decision

To maintain backward compatibility with the existing UI which shows a "preview" before confirmation:

**Option: Hybrid Approach**

1. **Preview Phase** (unchanged): Keep existing `JiraJobSubmissionView` for preview
2. **Execution Phase** (Celery): Modify `JiraJobConfirmView` to use Celery instead of threading

This minimizes changes while gaining Celery benefits.

---

## 3. Detailed Design

### 3.1 New Serializers

**File**: `qm_app/serializers/jira_serializers.py` (extend existing)

```python
class JiraCopyTestSetRequestSerializer(serializers.Serializer):
    """Serializer for Jira test set copy request validation."""

    filter_criteria = serializers.DictField(
        required=True,
        help_text="Search criteria for test sets (project, sprint, etc.)"
    )
    sprint_mapping = serializers.DictField(
        required=True,
        child=serializers.IntegerField(min_value=1),
        help_text="Mapping from sprint name to target sprint ID"
    )
    target_release = serializers.DictField(
        required=True,
        help_text="Target release version dict with 'id' and 'name'"
    )

    def validate_target_release(self, value):
        """Validate target_release has required keys."""
        if 'name' not in value:
            raise serializers.ValidationError(
                "target_release must contain 'name' key"
            )
        return value

    def validate_sprint_mapping(self, value):
        """Validate sprint_mapping is not empty."""
        if not value:
            raise serializers.ValidationError(
                "sprint_mapping cannot be empty"
            )
        return value


class JiraCopyProgressSerializer(serializers.Serializer):
    """Serializer for copy progress information."""

    percent = serializers.FloatField()
    stage = serializers.CharField(required=False)
    copied_count = serializers.IntegerField(required=False)
    total_count = serializers.IntegerField(required=False)
    message = serializers.CharField(required=False)


class JiraCopyTaskStatusResponseSerializer(serializers.Serializer):
    """Response serializer for task status polling."""

    success = serializers.BooleanField()
    task_id = serializers.CharField()
    job_id = serializers.CharField(required=False)
    status = serializers.CharField()
    progress = JiraCopyProgressSerializer(required=False)
    result = serializers.DictField(required=False, allow_null=True)
    error = serializers.CharField(required=False, allow_null=True)
```

### 3.2 Updated Views

**File**: `qm_app/views/jira_views/jira_job_views.py`

#### 3.2.1 New Celery-based Confirm View

```python
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from celery.result import AsyncResult
from typing import Any

from qm_app.utils.api_utils import (
    map_celery_state,
    build_progress_response,
    build_task_response
)
from qm_app.tasks.jira_copy_tasks import copy_test_sets_task


@method_decorator(csrf_exempt, name='dispatch')
class JiraJobConfirmView(View):
    """
    API endpoint for confirming and executing a Jira test set copy job.

    Refactored to use Celery task dispatch instead of threading.
    """

    def post(self, request, job_id):
        """
        Confirm and execute a pending job via Celery.

        POST /api/jira/jobs/{job_id}/confirm/
        """
        try:
            # Verify job exists and is in pending_confirmation status
            try:
                job = JiraJobStatus.objects.get(job_id=job_id)
            except JiraJobStatus.DoesNotExist:
                return JsonResponse({
                    'success': False,
                    'error': 'Job not found'
                }, status=404)

            if job.status != 'pending_confirmation':
                return JsonResponse({
                    'success': False,
                    'error': f'Job cannot be confirmed in current status: {job.status}'
                }, status=400)

            # Construct payload from stored job data
            # Note: The data was saved during submission, but we re-validate here
            # to ensure strict contract compliance for the Celery task.
            payload = {
                'filter_criteria': job.filter_criteria,
                'sprint_mapping': job.sprint_mapping,
                'target_release': job.target_release
            }

            # wrapper for serializer validation
            serializer = JiraCopyTestSetRequestSerializer(data=payload)
            if not serializer.is_valid():
                 logger.error(f"Invalid job data for job {job_id}: {serializer.errors}")
                 return JsonResponse({
                     'success': False,
                     'error': 'Invalid saved job data',
                     'details': serializer.errors
                 }, status=400)

            # Update job status to queued
            job.status = 'queued'
            job.save()

            # Prepare request dict for Celery task (using validated data)
            task_payload = {
                'job_id': str(job.job_id),
                'target_version': payload['target_release'],
                'sprint_mapping': payload['sprint_mapping'],
                'criteria': payload['filter_criteria']
            }

            # Dispatch Celery task
            task = copy_test_sets_task.delay(task_payload)

            # Store task_id in job for later reference
            job.task_id = task.id
            job.save()

            logger.info(
                f"Confirmed job {job.job_id}, dispatched Celery task {task.id}"
            )

            return JsonResponse({
                'success': True,
                'job_id': str(job.job_id),
                'task_id': task.id,
                'status': 'STARTED',
                'message': 'Job confirmed and dispatched to Celery worker'
            })

        except Exception as e:
            logger.error(f"Error confirming job {job_id}: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': f'Failed to confirm job: {str(e)}'
            }, status=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_celery_task_status(request, task_id):
    """
    Poll for Celery task status.

    GET /api/jira/copy-test-sets/task/{task_id}/

    Uses shared api_utils for consistent response building:
        - map_celery_state() with JIRA_COPY_STATE_MAPPING for state mapping
        - build_progress_response() for progress structure
        - build_task_response() for complete response building

    Response (200 OK):
        # In Progress:
        {
            "success": true,
            "task_id": "uuid",
            "status": "COPYING",
            "progress": {
                "percent": 50,
                "current_user": null,
                "current_user_index": null,
                "total_users": null,
                "current_batch": null,
                "total_batches": null,
                "message": "Copying test sets..."
            }
        }

        # Completed:
        {
            "success": true,
            "task_id": "uuid",
            "status": "COMPLETED",
            "result": {
                "total_processed": 10,
                "successful_copies": 8,
                "failed_copies": 2,
                ...
            }
        }
    """
    from qm_app.tasks.jira_copy_tasks import JIRA_COPY_STATE_MAPPING

    try:
        result = AsyncResult(task_id)

        # Use shared build_task_response for consistent response structure
        # Pass copy-specific state mappings to handle SEARCHING/COPYING states
        response = build_task_response(
            task_id=task_id,
            state=result.state,
            info=result.info,
            result=result.result if result.state == 'SUCCESS' else None,
            success=result.state not in ['FAILURE', 'TIMEOUT'],
            custom_state_mappings=JIRA_COPY_STATE_MAPPING
        )

        # Enhance progress with copy-specific fields if available
        if result.state in ['STARTED', 'SEARCHING', 'COPYING', 'PROGRESS'] and result.info:
            if isinstance(result.info, dict):
                # Add copy-specific fields to progress
                if 'progress' in response:
                    response['progress']['stage'] = result.info.get('stage')
                    response['progress']['copied_count'] = result.info.get('copied_count')
                    response['progress']['total_count'] = result.info.get('total_count')

        return JsonResponse(response)

    except Exception as e:
        logger.error(f"Error polling task {task_id}: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': f'Failed to get task status: {str(e)}'
        }, status=500)


def _build_copy_progress(info: Any) -> dict:
    """
    Build copy-specific progress response from Celery task info.

    DEPRECATED: Use api_utils.build_progress_response() for standard fields,
    then extend with copy-specific fields as shown in get_celery_task_status().

    This function is kept for backward compatibility but new code should use
    the shared api_utils pattern.
    """
    from qm_app.utils.api_utils import build_progress_response

    # Get standard progress structure
    progress = build_progress_response(info)

    # Add copy-specific fields
    if isinstance(info, dict):
        progress['stage'] = info.get('stage')
        progress['copied_count'] = info.get('copied_count')
        progress['total_count'] = info.get('total_count')

    return progress
```

#### 3.2.2 Updated Polling View

```python
class JiraJobPollingCeleryView(View):
    """
    API endpoint for polling job status (Celery-aware).
    """

    def get(self, request, job_id):
        """Get job status with Celery task awareness."""
        try:
            job = JiraJobStatus.objects.get(job_id=job_id)

            response = {
                'job_id': str(job.job_id),
                'status': job.status,
                'progress_percentage': job.progress_percentage,
                'total_items_num': job.total_items_num,
                'processed_items_num': job.processed_items_num,
                'successful_items_num': job.successful_items_num,
                'failed_items_num': job.failed_items_num,
                'updated_at': job.updated_at.isoformat(),
                'is_complete': job.status in ['completed', 'failed', 'partial_pass', 'cancelled']
            }

            # If job has task_id, get Celery task status
            if hasattr(job, 'task_id') and job.task_id:
                result = AsyncResult(job.task_id)
                response['task_status'] = map_celery_state(result.state)
                if result.info and isinstance(result.info, dict):
                    response['task_progress'] = _build_copy_progress(result.info)

            return JsonResponse(response)

        except JiraJobStatus.DoesNotExist:
            return JsonResponse({
                'error': 'Job not found'
            }, status=404)
        except Exception as e:
            logger.error(f"Error polling job {job_id}: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get job status: {str(e)}'
            }, status=500)
```

#### 3.2.3 Updated Cancel View

```python
class JiraJobCancelCeleryView(View):
    """
    API endpoint for cancelling running jobs with Celery support.
    """

    def post(self, request, job_id):
        """Cancel a job and revoke Celery task if running."""
        try:
            job = JiraJobStatus.objects.get(job_id=job_id)

            if job.status not in ['pending_confirmation', 'queued', 'running']:
                return JsonResponse({
                    'error': f'Job cannot be cancelled in current status: {job.status}'
                }, status=400)

            # If job has a Celery task, revoke it
            if hasattr(job, 'task_id') and job.task_id:
                from celery_app import app  # or however celery app is imported
                app.control.revoke(job.task_id, terminate=True)
                logger.info(f"Revoked Celery task {job.task_id} for job {job_id}")

            # Update job status
            job.status = 'cancelled'
            job.save()

            return JsonResponse({
                'job_id': str(job.job_id),
                'status': 'cancelled',
                'message': 'Job cancelled successfully'
            })

        except JiraJobStatus.DoesNotExist:
            return JsonResponse({
                'error': 'Job not found'
            }, status=404)
        except Exception as e:
            logger.error(f"Error cancelling job {job_id}: {str(e)}")
            return JsonResponse({
                'error': f'Failed to cancel job: {str(e)}'
            }, status=500)
```

### 3.3 Model Update

**File**: `qm_app/models/jira_models.py`

Add `task_id` field to `JiraJobStatus` for Celery task tracking:

```python
class JiraJobStatus(models.Model):
    """Track status of Jira job operations."""

    job_id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    # ... existing fields ...

    # NEW: Celery task tracking
    task_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text="Celery task ID for progress tracking"
    )
```

Migration:

```bash
python manage.py makemigrations qm_app --name add_task_id_to_jira_job_status
python manage.py migrate
```

### 3.4 URL Configuration

**File**: `qm_app/views/jira_views/__init__.py` (or urls.py)

```python
# Add new endpoints for Celery-based operations
# Add new endpoints for Celery-based operations
urlpatterns = [
    # Existing endpoints
    path('jobs/', JiraJobSubmissionView.as_view(), name='jira-job-submission'),
    path('jobs/<uuid:job_id>/', JiraJobDetailView.as_view(), name='jira-job-detail'),
    path('jobs/<uuid:job_id>/cancel/', JiraJobCancelView.as_view(), name='jira-job-cancel'),

    # REFACTOR: Direct replacement of the confirm view
    path('jobs/<uuid:job_id>/confirm/', JiraJobConfirmView.as_view(), name='jira-job-confirm'),

    # New: Celery task polling
    path('jobs/task/<str:task_id>/', get_celery_task_status, name='jira-task-status'),

    # Updated: Celery-aware polling (optional, if we want to poll by job_id)
    path('jobs/<uuid:job_id>/poll/', JiraJobPollingCeleryView.as_view(), name='jira-job-poll-celery'),
]
```

---

## 4. Test Strategy

### 4.1 Test File Structure

```
qm_app/views/jira_views/tests/
├── test_jira_job_views_celery.py          # Celery integration tests (Unit)
├── test_jira_job_views_integration.py     # Integration tests (Eager mode)
├── test_jira_job_views_celery_edge.py     # Edge cases and error handling
├── debug_playground.py                    # Interactive debugging sandbox
└── conftest.py                            # Shared fixtures
```

### 4.2 Test Cases

#### 4.2.1 Happy Path Tests

````python
# File: qm_app/views/jira_views/tests/test_jira_job_views_celery.py

import pytest
from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch, MagicMock, AsyncMock
from uuid import uuid4


class TestJiraJobConfirmCeleryHappyPath(TestCase):
    """Happy path tests for Celery-based job confirmation."""

    def setUp(self):
        self.client = APIClient()
        self.job_id = str(uuid4())

    @patch('qm_app.views.jira_views.jira_job_views.copy_test_sets_task')
    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_job_dispatches_celery_task(self, mock_model, mock_task):
        """
        GIVEN: A job in pending_confirmation status
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: Celery task is dispatched and task_id is returned
        """
        # Setup mock job
        mock_job = MagicMock()
        mock_job.job_id = self.job_id
        mock_job.status = 'pending_confirmation'
        mock_job.filter_criteria = {'project': 'BL'}
        mock_job.sprint_mapping = {'Sprint 1': 123}
        mock_job.target_release = {'name': '26.01'}
        mock_model.objects.get.return_value = mock_job

        # Setup mock task
        mock_task.delay.return_value.id = 'celery-task-123'

        response = self.client.post(f'/api/jira/jobs/{self.job_id}/confirm/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['task_id'], 'celery-task-123')
        self.assertEqual(data['status'], 'STARTED')
        mock_task.delay.assert_called_once()

    @patch('qm_app.views.jira_views.jira_job_views.copy_test_sets_task')
    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_updates_job_status_to_queued(self, mock_model, mock_task):
        """
        GIVEN: A job in pending_confirmation status
        WHEN: Confirmation is successful
        THEN: Job status is updated to 'queued'
        """
        mock_job = MagicMock()
        mock_job.job_id = self.job_id
        mock_job.status = 'pending_confirmation'
        mock_job.filter_criteria = {}
        mock_job.sprint_mapping = {'Sprint 1': 123}
        mock_job.target_release = {'name': '26.01'}
        mock_model.objects.get.return_value = mock_job
        mock_task.delay.return_value.id = 'task-id'

        self.client.post(f'/api/jira/jobs/{self.job_id}/confirm/')

        # Verify status was updated
        self.assertEqual(mock_job.status, 'queued')
        mock_job.save.assert_called()


class TestCeleryTaskStatusHappyPath(TestCase):
    """Happy path tests for Celery task status polling."""

    def setUp(self):
        self.client = APIClient()
        self.task_id = 'celery-task-123'

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_in_progress_returns_progress(self, mock_async_result):
        """
        GIVEN: A Celery task in COPYING state
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Progress information is returned
        """
        mock_result = MagicMock()
        mock_result.state = 'COPYING'
        mock_result.info = {
            'progress_percent': 50,
            'stage': 'copying',
            'copied_count': 5,
            'total_count': 10,
            'message': 'Copying test sets...'
        }
        mock_async_result.return_value = mock_result

        response = self.client.get(f'/api/jira/jobs/task/{self.task_id}/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['status'], 'COPYING')
        self.assertEqual(data['progress']['percent'], 50)
        self.assertEqual(data['progress']['copied_count'], 5)

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_completed_returns_result(self, mock_async_result):
        """
        GIVEN: A Celery task in SUCCESS state
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Final result is returned
        """
        mock_result = MagicMock()
        mock_result.state = 'SUCCESS'
        mock_result.result = {
            'total_processed': 10,
            'successful_copies': 8,
            'failed_copies': 2,
            'test_set_keys': ['TS-1', 'TS-2']
        }
        mock_async_result.return_value = mock_result

        response = self.client.get(f'/api/jira/jobs/task/{self.task_id}/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['status'], 'COMPLETED')
        self.assertEqual(data['result']['successful_copies'], 8)
### 4.2.2 Integration Tests (Eager Mode)

```python
# File: qm_app/views/jira_views/tests/test_jira_job_views_integration.py

from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from qm_app.models.jira_models import JiraJobStatus

# Use sync Celery for integration testing
@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class TestJiraJobViewsIntegration(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.job = JiraJobStatus.objects.create(
            status='pending_confirmation',
            filter_criteria={'project': 'BL'},
            sprint_mapping={'Sprint 1': 123},
            target_release={'name': '26.01'}
        )

    def test_full_confirmation_flow(self):
        """
        Verify the full flow from View -> Task -> (Simulated) Service
        """
        # Note: We still mock the actual Service to avoid hitting Jira API
        # but we verify the Task runs locally
        with patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet') as MockService:
             # Setup service mock
             service_instance = MockService.return_value
             service_instance.copy_test_sets_with_job_tracking = AsyncMock(return_value=(
                 {'total': 1},
                 MagicMock(total_processed=1, successful_copies=1, failed_copies=0)
             ))

             response = self.client.post(f'/api/jira/jobs/{self.job.job_id}/confirm/')

             self.assertEqual(response.status_code, 200)
             self.assertEqual(response.json()['status'], 'STARTED')

             # Refetch job
             self.job.refresh_from_db()
             self.assertIsNotNone(self.job.task_id)
````

```python
# File: qm_app/views/jira_views/tests/debug_playground.py

import os
import django
import sys
from celery.result import AsyncResult
import time

# Helper to run manual tests
def run_debug_flow(job_id=None):
    if not job_id:
        print("Please provide a job_id")
        return

    print(f"Checking status for Job: {job_id}")
    # ... logic to poll status manually ...
```

#### 4.2.3 Happy Path Tests

```python
# File: qm_app/views/jira_views/tests/test_jira_job_views_celery_edge.py

class TestJiraJobConfirmCeleryNegativePath(TestCase):
    """Negative path tests for Celery-based job confirmation."""

    def setUp(self):
        self.client = APIClient()

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_nonexistent_job_returns_404(self, mock_model):
        """
        GIVEN: A job_id that doesn't exist
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: 404 error is returned
        """
        mock_model.objects.get.side_effect = JiraJobStatus.DoesNotExist

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/confirm/')

        self.assertEqual(response.status_code, 404)
        data = response.json()
        self.assertFalse(data.get('success', True))

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_already_running_job_returns_400(self, mock_model):
        """
        GIVEN: A job already in 'running' status
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: 400 error is returned
        """
        mock_job = MagicMock()
        mock_job.status = 'running'
        mock_model.objects.get.return_value = mock_job

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/confirm/')

        self.assertEqual(response.status_code, 400)

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_confirm_completed_job_returns_400(self, mock_model):
        """
        GIVEN: A job already in 'completed' status
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: 400 error is returned
        """
        mock_job = MagicMock()
        mock_job.status = 'completed'
        mock_model.objects.get.return_value = mock_job

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/confirm/')

        self.assertEqual(response.status_code, 400)


class TestCeleryTaskStatusNegativePath(TestCase):
    """Negative path tests for Celery task status polling."""

    def setUp(self):
        self.client = APIClient()

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_failed_task_returns_error(self, mock_async_result):
        """
        GIVEN: A Celery task in FAILURE state
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Error information is returned
        """
        mock_result = MagicMock()
        mock_result.state = 'FAILURE'
        mock_result.info = {'message': 'Connection timeout'}
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/jira/jobs/task/failed-task/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertEqual(data['status'], 'FAILED')
        self.assertIn('error', data)

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_unknown_task_returns_pending(self, mock_async_result):
        """
        GIVEN: A task_id that doesn't exist
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: PENDING status is returned (Celery default for unknown tasks)
        """
        mock_result = MagicMock()
        mock_result.state = 'PENDING'
        mock_result.info = None
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/jira/jobs/task/unknown-task/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'PENDING')


class TestJiraJobCancelCeleryNegativePath(TestCase):
    """Negative path tests for job cancellation."""

    def setUp(self):
        self.client = APIClient()

    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_cancel_completed_job_returns_400(self, mock_model):
        """
        GIVEN: A job in 'completed' status
        WHEN: POST /jobs/{job_id}/cancel/ is called
        THEN: 400 error is returned
        """
        mock_job = MagicMock()
        mock_job.status = 'completed'
        mock_model.objects.get.return_value = mock_job

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/cancel/')

        self.assertEqual(response.status_code, 400)
```

#### 4.2.3 Edge Case Tests

```python
class TestCeleryEdgeCases(TestCase):
    """Edge case tests for Celery integration."""

    @patch('qm_app.views.jira_views.jira_job_views.copy_test_sets_task')
    @patch('qm_app.views.jira_views.jira_job_views.JiraJobStatus')
    def test_celery_task_dispatch_failure_handled(self, mock_model, mock_task):
        """
        GIVEN: Celery broker is unavailable
        WHEN: POST /jobs/{job_id}/confirm/ is called
        THEN: Error is handled gracefully
        """
        mock_job = MagicMock()
        mock_job.status = 'pending_confirmation'
        mock_job.filter_criteria = {}
        mock_job.sprint_mapping = {'Sprint 1': 123}
        mock_job.target_release = {'name': '26.01'}
        mock_model.objects.get.return_value = mock_job

        # Simulate Celery connection failure
        mock_task.delay.side_effect = Exception("Redis connection refused")

        response = self.client.post(f'/api/jira/jobs/{uuid4()}/confirm/')

        self.assertEqual(response.status_code, 500)
        data = response.json()
        self.assertFalse(data['success'])

    @patch('qm_app.views.jira_views.jira_job_views.AsyncResult')
    def test_poll_with_exception_info_handled(self, mock_async_result):
        """
        GIVEN: Task info contains an exception object (not dict)
        WHEN: GET /jobs/task/{task_id}/ is called
        THEN: Error string is extracted properly
        """
        mock_result = MagicMock()
        mock_result.state = 'FAILURE'
        mock_result.info = ValueError("Invalid configuration")
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/jira/jobs/task/task-with-exception/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('Invalid configuration', data['error'])
```

### 4.3 Test Fixtures

```python
# File: qm_app/views/jira_views/tests/conftest.py

import pytest
from uuid import uuid4
from unittest.mock import MagicMock


@pytest.fixture
def mock_job():
    """Create a mock JiraJobStatus object."""
    job = MagicMock()
    job.job_id = uuid4()
    job.status = 'pending_confirmation'
    job.filter_criteria = {'project': 'BL'}
    job.sprint_mapping = {'Sprint 1': 123}
    job.target_release = {'id': 1, 'name': '26.01'}
    job.progress_percentage = 0
    job.total_items_num = 10
    job.processed_items_num = 0
    return job


@pytest.fixture
def mock_celery_result():
    """Create a mock AsyncResult object."""
    result = MagicMock()
    result.state = 'COPYING'
    result.info = {
        'progress_percent': 50,
        'stage': 'copying',
        'copied_count': 5,
        'total_count': 10,
        'message': 'Copying test sets...'
    }
    return result
```

---

## 5. Implementation Plan

### 5.1 Phase 1: Model Update (Optional)

1. Add `task_id` field to `JiraJobStatus` model
2. Create and run migration
3. Verify model changes

### 5.2 Phase 2: Serializer Creation

1. Add `JiraCopyTestSetRequestSerializer` to `jira_serializers.py`
2. Add `JiraCopyProgressSerializer`
3. Add `JiraCopyTaskStatusResponseSerializer`
4. Write serializer unit tests

### 5.3 Phase 3: View Updates

1. Implement `JiraJobConfirmCeleryView`
2. Implement `get_celery_task_status` function view
3. Update `JiraJobPollingView` to be Celery-aware
4. Update `JiraJobCancelView` to revoke Celery tasks
5. Write view unit tests

### 5.4 Phase 4: URL Configuration

1. Add new URL patterns
2. Verify backward compatibility

### 5.5 Phase 5: Integration Testing

1. Test full workflow with Celery
2. Test progress tracking
3. Test error handling
4. Test cancellation

---

## 6. Verification

### 6.1 Manual Verification

```bash
# Start Celery worker
celery -A quality_management worker -l info

# Submit a job (create preview)
curl -X POST http://localhost:8000/api/jira/jobs/ \
  -H "Content-Type: application/json" \
  -d '{"filter_criteria": {"project": "BL"}, "sprint_mapping": {"Sprint 1": 123}, "target_release": {"name": "26.01"}}'

# Confirm job (dispatch to Celery)
curl -X POST http://localhost:8000/api/jira/jobs/{job_id}/confirm/

# Poll task status
curl http://localhost:8000/api/jira/jobs/task/{task_id}/

# Poll job status
curl http://localhost:8000/api/jira/jobs/{job_id}/poll/
```

### 6.2 Automated Verification

```bash
# Run all Celery integration tests
pytest qm_app/views/jira_views/tests/test_jira_job_views_celery.py -v

# Run with coverage
pytest qm_app/views/jira_views/tests/test_jira_job_views_celery*.py --cov=qm_app.views.jira_views.jira_job_views --cov-report=html
```

---

## 7. Backward Compatibility Notes

1. **Existing Endpoints**: All existing endpoints remain functional
2. **Threading Fallback**: Original threading-based execution can be kept as fallback
3. **API Response Format**: Response format is consistent with existing APIs
4. **Model Compatibility**: `task_id` field is optional (null/blank allowed)

---

## 8. Risks and Mitigations

| Risk                              | Mitigation                                         |
| --------------------------------- | -------------------------------------------------- |
| Celery broker unavailable         | Implement fallback to threading-based execution    |
| Task state loss on worker restart | Use persistent result backend (database/redis)     |
| Long-running tasks timing out     | Configure appropriate task timeouts                |
| Race conditions on status updates | Use Django select_for_update for critical sections |

---

## 9. Configuration

### 9.1 Celery Configuration

Ensure `jira.copy_test_sets` task is registered:

```python
# quality_management/celery.py
app.autodiscover_tasks([
    'qm_app.tasks.jira_copy_tasks',
])
```

### 9.2 Task Timeout

```python
# quality_management/settings.py
CELERY_TASK_TIME_LIMIT = 3600  # 1 hour max for copy tasks
CELERY_TASK_SOFT_TIME_LIMIT = 3300  # Soft limit for cleanup
```

---

## 10. Celery Task Implementation Details

### 10.1 Analysis: Missing Steps in Current `jira_copy_tasks.py`

Comparing `jira_copy_tasks.py` with `jira_background_service.py` (`_execute_confirmed_copy` method), the following **critical save steps are missing**:

| Step | `jira_background_service.py`                                                 | `jira_copy_tasks.py` | Status          |
| ---- | ---------------------------------------------------------------------------- | -------------------- | --------------- |
| 1    | `update_job_status(job_id, 'running')`                                       | Not present          | ❌ Missing      |
| 2    | `update_job_progress(job_id, 0, total_items=test_set_keys)`                  | Not present          | ❌ Missing      |
| 3    | `update_job_status(job_id, 'running', total_items_num=..., total_items=...)` | Not present          | ❌ Missing      |
| 4    | `get_formatted_results_from_batch(copy_results)`                             | Not present          | ❌ Missing      |
| 5    | `complete_job(job_id, final_results)`                                        | **NOT PRESENT**      | ❌ **CRITICAL** |
| 6    | `add_job_error(job_id, ...)` on exception                                    | Not present          | ❌ Missing      |
| 7    | `update_job_status(job_id, 'failed')` on exception                           | Not present          | ❌ Missing      |

### 10.2 Updated `jira_copy_tasks.py` Implementation

#### 10.2.1 Shared Utils Integration Approach

The `jira_copy_tasks.py` should leverage the shared utilities from `qm_app/utils/api_utils.py` for consistent progress tracking and state management. This follows the DRY principle and ensures consistency with other Celery tasks (GitHub Activity Summary, Jira Activity Summary).

**Shared Utils from `api_utils.py`:**

| Utility                        | Purpose                                       | Usage in `jira_copy_tasks.py`            |
| ------------------------------ | --------------------------------------------- | ---------------------------------------- |
| `DEFAULT_CELERY_STATE_MAPPING` | Maps Celery states to API statuses            | Extended with copy-specific states       |
| `map_celery_state()`           | Map Celery task state to API response status  | Used in polling views                    |
| `build_progress_response()`    | Build progress response from Celery task info | Provides standardized progress structure |
| `build_task_response()`        | Build complete task status response           | Used in status polling endpoints         |

**Copy-Specific State Extensions:**

```python
# Custom state mappings for copy operations
JIRA_COPY_STATE_MAPPING = {
    'SEARCHING': 'SEARCHING',    # Custom: Searching for test sets
    'COPYING': 'COPYING',        # Custom: Copying test sets
}
```

**Integration Strategy:**

1. **Progress Meta Structure**: Use the same meta keys as `api_utils.build_progress_response()` expects:
   - `progress_percent` (maps to `percent`)
   - `message`
   - Custom fields: `stage`, `copied_count`, `total_count`

2. **State Consistency**: Ensure task states can be mapped using `map_celery_state()` with custom mappings

3. **Error Handling**: Use consistent error structure that `build_task_response()` can process

**File**: `qm_app/tasks/jira_copy_tasks.py`

```python
"""
Celery Tasks for Jira Test Set Copy

Background tasks for copying Jira test sets with progress tracking.
Integrates JiraCopyTestSet service with Celery task state management.

Uses shared utilities from qm_app.utils.api_utils for consistent progress
tracking and state management across all Celery tasks.

Task States:
    - STARTED: Task has started, parameters resolved
    - SEARCHING: Searching for test sets matching criteria (copy-specific)
    - COPYING: Copying test sets in batches (copy-specific)
    - SUCCESS: Task completed successfully
    - FAILURE: Task failed with error

Design Reference:
    - qm_app/utils/api_utils.py - Shared Celery state and progress utilities
    - qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md

Usage:
    # Start task
    result = copy_test_sets_task.delay({
        'job_id': 'uuid-string',
        'target_version': {'id': 123, 'name': '26.01'},
        'sprint_mapping': {'Sprint 1': 456},
        'criteria': {'project': 'BL'}
    })

    # Check progress (using shared utils)
    from celery.result import AsyncResult
    from qm_app.utils.api_utils import build_progress_response, map_celery_state

    task_info = AsyncResult(result.id)
    status = map_celery_state(task_info.state, JIRA_COPY_STATE_MAPPING)
    progress = build_progress_response(task_info.info)
"""
from __future__ import annotations

import asyncio
import logging
from typing import Dict, Any, Optional

from celery import shared_task

logger = logging.getLogger(__name__)


# ========================================
# Copy-Specific State Mapping Extension
# ========================================
# Extends DEFAULT_CELERY_STATE_MAPPING from api_utils.py with copy-specific states
JIRA_COPY_STATE_MAPPING: Dict[str, str] = {
    'SEARCHING': 'SEARCHING',    # Custom: Searching for test sets
    'COPYING': 'COPYING',        # Custom: Copying test sets in batches
}

# Stage to Celery state mapping (internal use)
_STAGE_TO_STATE: Dict[str, str] = {
    'started': 'STARTED',
    'searching': 'SEARCHING',
    'copying': 'COPYING',
    'completed': 'PROGRESS',  # Don't use SUCCESS - let return value set it
    'failed': 'FAILURE',
}


def _build_copy_progress_meta(
    stage: str,
    progress_percent: float,
    message: str,
    copied_count: Optional[int] = None,
    total_count: Optional[int] = None,
    **extra_meta
) -> Dict[str, Any]:
    """
    Build progress meta dict consistent with api_utils.build_progress_response().

    This function creates a meta dict that can be processed by the shared
    build_progress_response() utility for consistent API responses.

    The meta dict uses standard keys from api_utils:
        - progress_percent: Progress percentage (0-100)
        - message: Human-readable status message

    Plus copy-specific keys:
        - stage: Current operation stage (searching, copying, etc.)
        - copied_count: Number of items copied so far
        - total_count: Total number of items to copy

    Args:
        stage: Current operation stage
        progress_percent: Progress percentage (0-100)
        message: Human-readable status message
        copied_count: Optional count of copied items
        total_count: Optional total items to copy
        **extra_meta: Additional metadata fields

    Returns:
        Dict compatible with build_progress_response()
    """
    return {
        # Standard fields (compatible with build_progress_response)
        'progress_percent': progress_percent,
        'message': message,
        # Copy-specific fields
        'stage': stage,
        'copied_count': copied_count,
        'total_count': total_count,
        **extra_meta
    }


@shared_task(bind=True, name='jira.copy_test_sets')
def copy_test_sets_task(
    self,
    request_dict: dict
) -> dict:
    """
    Celery task for copying test sets with progress tracking.

    Uses callback function to update Celery task state with progress.
    Progress meta is structured to be compatible with api_utils.build_progress_response().

    **IMPORTANT**: This task also persists job status and results to the database.

    Args:
        self: Celery task instance (bind=True)
        request_dict: Dictionary with request parameters:
            - job_id: UUID of the job to track
            - target_version: Dict with 'id' and 'name' keys
            - sprint_mapping: Dict mapping sprint names to IDs
            - criteria: Optional search criteria dict

    Returns:
        Dictionary with copy results including:
        - total_processed: int
        - successful_copies: int
        - failed_copies: int
        - test_set_keys: List[str]
        - test_set_links: Dict[str, str]

    Task States (compatible with api_utils.map_celery_state with JIRA_COPY_STATE_MAPPING):
        - STARTED: Task has started, parameters resolved
        - SEARCHING: Searching for test sets matching criteria
        - COPYING: Copying test sets in batches
        - SUCCESS: Task completed successfully
        - FAILURE: Task failed with error
    """
    from qm_app.services.jira_service.jira_copy_ts import JiraCopyTestSet

    def update_progress(
        stage: str,
        progress_percent: float,
        message: str,
        copied_count: Optional[int] = None,
        total_count: Optional[int] = None,
        **extra_meta
    ) -> None:
        """
        Callback to update Celery task state with progress.

        Uses _build_copy_progress_meta() to ensure meta is compatible
        with api_utils.build_progress_response().

        Only updates state if task has a valid request ID.
        """
        if not self.request.id:
            logger.debug(
                f"Skipping state update (no task_id): {stage} - "
                f"{progress_percent:.1f}% - {message}"
            )
            return

        state = _STAGE_TO_STATE.get(stage.lower(), 'PROGRESS')

        # Build meta compatible with api_utils.build_progress_response()
        meta = _build_copy_progress_meta(
            stage=stage,
            progress_percent=progress_percent,
            message=message,
            copied_count=copied_count,
            total_count=total_count,
            **extra_meta
        )

        self.update_state(state=state, meta=meta)
        logger.debug(
            f"Task {self.request.id}: {stage} - {progress_percent:.1f}% - {message}"
        )

    # Initialize copy_service outside try block for error handling
    copy_service = None
    job_id = None

    try:
        # Parse request
        job_id = request_dict.get('job_id')
        target_version = request_dict.get('target_version', {})
        sprint_mapping = request_dict.get('sprint_mapping', {})
        criteria = request_dict.get('criteria')

        if not job_id:
            raise ValueError("job_id is required")

        update_progress('started', 0, f"Starting test set copy for job {job_id}")

        # Initialize service
        copy_service = JiraCopyTestSet()

        # ========================================
        # STEP 1: Update job status to 'running'
        # ========================================
        copy_service.update_job_status(job_id, 'running')
        logger.info(f"Job {job_id} status updated to 'running'")

        # Execute copy operation using asyncio
        async def run_copy():
            return await copy_service.copy_test_sets_with_job_tracking(
                job_id=job_id,
                target_version=target_version,
                sprint_mapping=sprint_mapping,
                criteria=criteria
            )

        # Run async operation
        formatted_results, batch_result = asyncio.run(run_copy())

        # ========================================
        # STEP 2: Format results from batch
        # ========================================
        formatted_results_list = copy_service.get_formatted_results_from_batch(batch_result)
        logger.info(f"Formatted {len(formatted_results_list)} results")

        # Prepare final results dict for job completion
        final_results = {
            'summary': 'Copy operation completed successfully',
            'total_processed': batch_result.total_processed,
            'successful_copies': batch_result.successful_copies,
            'failed_copies': batch_result.failed_copies,
            'test_set_links': batch_result.test_set_links
        }

        # ========================================
        # STEP 3: Complete the job (save to database)
        # ========================================
        copy_service.complete_job(job_id, final_results)
        logger.info(
            f"Job {job_id} completed: {batch_result.successful_copies}/"
            f"{batch_result.total_processed} copied successfully"
        )

        # Prepare result dict for Celery return
        result_dict = {
            'job_id': job_id,
            'total_processed': batch_result.total_processed,
            'successful_copies': batch_result.successful_copies,
            'failed_copies': batch_result.failed_copies,
            'test_set_keys': batch_result.test_set_keys,
            'test_set_links': batch_result.test_set_links,
            'formatted_results': formatted_results
        }

        update_progress(
            'completed', 100,
            f"Completed: {batch_result.successful_copies}/{batch_result.total_processed} copied",
            copied_count=batch_result.successful_copies,
            total_count=batch_result.total_processed,
            **result_dict
        )

        return result_dict

    except Exception as e:
        logger.error(f"Task failed: {e}", exc_info=True)

        # ========================================
        # STEP 4: Save error status to database
        # ========================================
        if job_id:
            try:
                if copy_service is None:
                    copy_service = JiraCopyTestSet()

                # Add error to job record
                copy_service.add_job_error(job_id, type(e).__name__, str(e))

                # Update job status to failed
                copy_service.update_job_status(job_id, 'failed')
                logger.info(f"Job {job_id} marked as failed in database")

            except Exception as db_error:
                logger.error(f"Failed to update job status in database: {db_error}")

        # Update Celery task state with error meta compatible with api_utils
        if self.request.id:
            self.update_state(
                state='FAILURE',
                meta=_build_copy_progress_meta(
                    stage='failed',
                    progress_percent=0,
                    message=str(e),
                    error_type=type(e).__name__
                )
            )
        raise

    finally:
        # ========================================
        # STEP 5: Cleanup - close service
        # ========================================
        if copy_service is not None:
            try:
                asyncio.run(copy_service.close())
            except Exception as close_error:
                logger.warning(f"Error closing copy service: {close_error}")
```

### 10.3 Key Changes from Original Implementation

| Change                                          | Description                               | Purpose                                              |
| ----------------------------------------------- | ----------------------------------------- | ---------------------------------------------------- |
| `update_job_status(running)`                    | Added at start of copy operation          | Persist running status to database for polling       |
| `get_formatted_results_from_batch()`            | Format batch results                      | Consistent result format with background service     |
| `complete_job()`                                | **NEW** - Complete job with final results | Persist success status and results to database       |
| `add_job_error()` + `update_job_status(failed)` | **NEW** - Error handling                  | Persist failure status and error message to database |
| `finally: copy_service.close()`                 | **NEW** - Cleanup                         | Ensure HTTP client is closed properly                |
| `copy_service` scope                            | Moved outside try block                   | Allow access in except/finally blocks                |

### 10.4 Test Cases for `jira_copy_tasks.py`

**File**: `qm_app/tasks/tests/test_jira_copy_tasks.py`

#### 10.4.1 Happy Path Tests

```python
"""
Test cases for jira_copy_tasks.py - Happy Path

Tests the Celery task for copying Jira test sets with proper database persistence.
"""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from uuid import uuid4


class TestCopyTestSetsTaskHappyPath:
    """Happy path tests for copy_test_sets_task."""

    @pytest.fixture
    def mock_batch_result(self):
        """Create a mock BatchCopyResult."""
        result = MagicMock()
        result.total_processed = 10
        result.successful_copies = 8
        result.failed_copies = 2
        result.test_set_keys = ['TS-1', 'TS-2', 'TS-3']
        result.test_set_links = {
            'TS-1': 'https://jira.example.com/browse/TS-NEW-1',
            'TS-2': 'https://jira.example.com/browse/TS-NEW-2'
        }
        return result

    @pytest.fixture
    def valid_request_dict(self):
        """Create a valid request dictionary."""
        return {
            'job_id': str(uuid4()),
            'target_version': {'id': 123, 'name': '26.01'},
            'sprint_mapping': {'Sprint 1': 456},
            'criteria': {'project': 'BL'}
        }

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_updates_job_status_to_running(self, mock_service_class, valid_request_dict):
        """
        GIVEN: A valid request
        WHEN: copy_test_sets_task is executed
        THEN: Job status is updated to 'running' in database
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        # Setup mocks
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            return_value=([], MagicMock(
                total_processed=0,
                successful_copies=0,
                failed_copies=0,
                test_set_keys=[],
                test_set_links={}
            ))
        )
        mock_service.get_formatted_results_from_batch.return_value = []
        mock_service.close = AsyncMock()

        # Execute task (without Celery context)
        copy_test_sets_task(valid_request_dict)

        # Verify update_job_status was called with 'running'
        mock_service.update_job_status.assert_any_call(
            valid_request_dict['job_id'], 'running'
        )

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_calls_complete_job_on_success(
        self, mock_service_class, valid_request_dict, mock_batch_result
    ):
        """
        GIVEN: A successful copy operation
        WHEN: copy_test_sets_task completes
        THEN: complete_job is called with final results
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            return_value=([], mock_batch_result)
        )
        mock_service.get_formatted_results_from_batch.return_value = []
        mock_service.close = AsyncMock()

        copy_test_sets_task(valid_request_dict)

        # Verify complete_job was called
        mock_service.complete_job.assert_called_once()
        call_args = mock_service.complete_job.call_args
        assert call_args[0][0] == valid_request_dict['job_id']
        assert 'total_processed' in call_args[0][1]
        assert call_args[0][1]['total_processed'] == 10

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_formats_results_from_batch(
        self, mock_service_class, valid_request_dict, mock_batch_result
    ):
        """
        GIVEN: A successful copy operation
        WHEN: copy_test_sets_task completes
        THEN: get_formatted_results_from_batch is called
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            return_value=([], mock_batch_result)
        )
        mock_service.get_formatted_results_from_batch.return_value = [
            {'key': 'TS-NEW-1', 'status': 'success'}
        ]
        mock_service.close = AsyncMock()

        copy_test_sets_task(valid_request_dict)

        mock_service.get_formatted_results_from_batch.assert_called_once_with(
            mock_batch_result
        )

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_closes_service_in_finally(
        self, mock_service_class, valid_request_dict, mock_batch_result
    ):
        """
        GIVEN: A task execution (success or failure)
        WHEN: Task completes
        THEN: copy_service.close() is called
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            return_value=([], mock_batch_result)
        )
        mock_service.get_formatted_results_from_batch.return_value = []
        mock_service.close = AsyncMock()

        copy_test_sets_task(valid_request_dict)

        mock_service.close.assert_called_once()

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_returns_complete_result_dict(
        self, mock_service_class, valid_request_dict, mock_batch_result
    ):
        """
        GIVEN: A successful copy operation
        WHEN: copy_test_sets_task completes
        THEN: Result dict contains all expected fields
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            return_value=(['formatted'], mock_batch_result)
        )
        mock_service.get_formatted_results_from_batch.return_value = []
        mock_service.close = AsyncMock()

        result = copy_test_sets_task(valid_request_dict)

        assert 'job_id' in result
        assert 'total_processed' in result
        assert 'successful_copies' in result
        assert 'failed_copies' in result
        assert 'test_set_keys' in result
        assert 'test_set_links' in result
        assert result['total_processed'] == 10
        assert result['successful_copies'] == 8
```

#### 10.4.2 Error Handling Tests

```python
class TestCopyTestSetsTaskErrorHandling:
    """Error handling tests for copy_test_sets_task."""

    @pytest.fixture
    def valid_request_dict(self):
        return {
            'job_id': str(uuid4()),
            'target_version': {'id': 123, 'name': '26.01'},
            'sprint_mapping': {'Sprint 1': 456},
            'criteria': {'project': 'BL'}
        }

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_saves_error_to_database_on_failure(
        self, mock_service_class, valid_request_dict
    ):
        """
        GIVEN: Copy operation fails with exception
        WHEN: Exception is raised during task execution
        THEN: add_job_error and update_job_status('failed') are called
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            side_effect=ValueError("Invalid sprint mapping")
        )
        mock_service.close = AsyncMock()

        with pytest.raises(ValueError):
            copy_test_sets_task(valid_request_dict)

        # Verify error was saved to database
        mock_service.add_job_error.assert_called_once()
        error_call_args = mock_service.add_job_error.call_args[0]
        assert error_call_args[0] == valid_request_dict['job_id']
        assert error_call_args[1] == 'ValueError'
        assert 'Invalid sprint mapping' in error_call_args[2]

        # Verify status was updated to failed
        mock_service.update_job_status.assert_called_with(
            valid_request_dict['job_id'], 'failed'
        )

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_still_closes_service_on_failure(
        self, mock_service_class, valid_request_dict
    ):
        """
        GIVEN: Copy operation fails with exception
        WHEN: Exception is raised during task execution
        THEN: copy_service.close() is still called (finally block)
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            side_effect=RuntimeError("API connection failed")
        )
        mock_service.close = AsyncMock()

        with pytest.raises(RuntimeError):
            copy_test_sets_task(valid_request_dict)

        mock_service.close.assert_called_once()

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_handles_database_error_during_failure_save(
        self, mock_service_class, valid_request_dict
    ):
        """
        GIVEN: Copy operation fails AND database save also fails
        WHEN: add_job_error raises exception
        THEN: Original exception is still raised (no masking)
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            side_effect=ValueError("Original error")
        )
        mock_service.add_job_error.side_effect = RuntimeError("DB connection lost")
        mock_service.close = AsyncMock()

        with pytest.raises(ValueError) as exc_info:
            copy_test_sets_task(valid_request_dict)

        # Original exception should be raised, not the DB error
        assert "Original error" in str(exc_info.value)

    def test_task_raises_error_without_job_id(self):
        """
        GIVEN: Request dict without job_id
        WHEN: copy_test_sets_task is called
        THEN: ValueError is raised
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        with pytest.raises(ValueError) as exc_info:
            copy_test_sets_task({'target_version': {'name': '26.01'}})

        assert "job_id is required" in str(exc_info.value)

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_creates_new_service_for_error_if_not_initialized(
        self, mock_service_class
    ):
        """
        GIVEN: Service initialization fails before any copy_service is created
        WHEN: Exception handling tries to save error
        THEN: A new service is created for error saving
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        # First call (initialization) fails, second call (for error handling) succeeds
        error_service = MagicMock()
        error_service.close = AsyncMock()
        mock_service_class.side_effect = [
            RuntimeError("Init failed"),
            error_service
        ]

        request_dict = {
            'job_id': str(uuid4()),
            'target_version': {'name': '26.01'},
            'sprint_mapping': {'Sprint 1': 456}
        }

        with pytest.raises(RuntimeError):
            copy_test_sets_task(request_dict)

        # Verify a new service was created for error handling
        assert mock_service_class.call_count == 2
        error_service.add_job_error.assert_called_once()
```

#### 10.4.3 Edge Case Tests

```python
class TestCopyTestSetsTaskEdgeCases:
    """Edge case tests for copy_test_sets_task."""

    @pytest.fixture
    def empty_batch_result(self):
        """Create a mock BatchCopyResult with no items."""
        result = MagicMock()
        result.total_processed = 0
        result.successful_copies = 0
        result.failed_copies = 0
        result.test_set_keys = []
        result.test_set_links = {}
        return result

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_handles_empty_results(
        self, mock_service_class, empty_batch_result
    ):
        """
        GIVEN: No test sets match criteria
        WHEN: copy_test_sets_task completes
        THEN: complete_job is still called with zero counts
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            return_value=([], empty_batch_result)
        )
        mock_service.get_formatted_results_from_batch.return_value = []
        mock_service.close = AsyncMock()

        request_dict = {
            'job_id': str(uuid4()),
            'target_version': {'name': '26.01'},
            'sprint_mapping': {'Sprint 1': 456},
            'criteria': {'project': 'EMPTY'}
        }

        result = copy_test_sets_task(request_dict)

        assert result['total_processed'] == 0
        mock_service.complete_job.assert_called_once()

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_handles_partial_success(self, mock_service_class):
        """
        GIVEN: Some test sets copied successfully, some failed
        WHEN: copy_test_sets_task completes
        THEN: complete_job reflects partial success
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service

        partial_result = MagicMock()
        partial_result.total_processed = 5
        partial_result.successful_copies = 3
        partial_result.failed_copies = 2
        partial_result.test_set_keys = ['TS-1', 'TS-2', 'TS-3']
        partial_result.test_set_links = {'TS-1': 'link1', 'TS-2': 'link2'}

        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            return_value=([], partial_result)
        )
        mock_service.get_formatted_results_from_batch.return_value = []
        mock_service.close = AsyncMock()

        request_dict = {
            'job_id': str(uuid4()),
            'target_version': {'name': '26.01'},
            'sprint_mapping': {'Sprint 1': 456}
        }

        result = copy_test_sets_task(request_dict)

        assert result['successful_copies'] == 3
        assert result['failed_copies'] == 2
        mock_service.complete_job.assert_called_once()

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_handles_close_service_error(self, mock_service_class):
        """
        GIVEN: copy_service.close() fails
        WHEN: Task completes
        THEN: Task still returns successfully (close error is logged but ignored)
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service

        batch_result = MagicMock()
        batch_result.total_processed = 5
        batch_result.successful_copies = 5
        batch_result.failed_copies = 0
        batch_result.test_set_keys = ['TS-1']
        batch_result.test_set_links = {}

        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            return_value=([], batch_result)
        )
        mock_service.get_formatted_results_from_batch.return_value = []
        mock_service.close = AsyncMock(side_effect=RuntimeError("Close failed"))

        request_dict = {
            'job_id': str(uuid4()),
            'target_version': {'name': '26.01'},
            'sprint_mapping': {'Sprint 1': 456}
        }

        # Should not raise even though close() fails
        result = copy_test_sets_task(request_dict)
        assert result['successful_copies'] == 5

    @patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet')
    def test_task_handles_none_criteria(self, mock_service_class):
        """
        GIVEN: criteria is None
        WHEN: copy_test_sets_task is called
        THEN: Task executes normally (service handles None criteria)
        """
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service

        batch_result = MagicMock()
        batch_result.total_processed = 0
        batch_result.successful_copies = 0
        batch_result.failed_copies = 0
        batch_result.test_set_keys = []
        batch_result.test_set_links = {}

        mock_service.copy_test_sets_with_job_tracking = AsyncMock(
            return_value=([], batch_result)
        )
        mock_service.get_formatted_results_from_batch.return_value = []
        mock_service.close = AsyncMock()

        request_dict = {
            'job_id': str(uuid4()),
            'target_version': {'name': '26.01'},
            'sprint_mapping': {'Sprint 1': 456},
            'criteria': None  # Explicitly None
        }

        result = copy_test_sets_task(request_dict)
        assert result is not None
```

#### 10.4.4 Shared Utils Integration Tests

```python
"""
Test cases for jira_copy_tasks.py - Shared Utils Integration

Tests that verify the task's progress meta is compatible with api_utils functions.
"""
from qm_app.utils.api_utils import (
    build_progress_response,
    map_celery_state,
    build_task_response,
    DEFAULT_CELERY_STATE_MAPPING
)
from qm_app.tasks.jira_copy_tasks import (
    JIRA_COPY_STATE_MAPPING,
    _build_copy_progress_meta,
    _STAGE_TO_STATE
)


class TestSharedUtilsIntegration:
    """Tests for integration with api_utils shared utilities."""

    def test_progress_meta_compatible_with_build_progress_response(self):
        """
        GIVEN: Progress meta built by _build_copy_progress_meta()
        WHEN: Passed to api_utils.build_progress_response()
        THEN: Returns correctly structured progress dict
        """
        meta = _build_copy_progress_meta(
            stage='copying',
            progress_percent=50.0,
            message='Copying test sets...',
            copied_count=5,
            total_count=10
        )

        # Verify standard fields are present for api_utils compatibility
        assert 'progress_percent' in meta
        assert 'message' in meta

        # Process through build_progress_response
        progress = build_progress_response(meta)

        # Verify output structure
        assert progress['percent'] == 50.0
        assert progress['message'] == 'Copying test sets...'

    def test_jira_copy_state_mapping_extends_default(self):
        """
        GIVEN: JIRA_COPY_STATE_MAPPING
        WHEN: Combined with DEFAULT_CELERY_STATE_MAPPING
        THEN: Contains all necessary states for copy operations
        """
        combined = {**DEFAULT_CELERY_STATE_MAPPING, **JIRA_COPY_STATE_MAPPING}

        # Verify default states are preserved
        assert combined['SUCCESS'] == 'COMPLETED'
        assert combined['FAILURE'] == 'FAILED'
        assert combined['PENDING'] == 'PENDING'

        # Verify copy-specific states are added
        assert combined['SEARCHING'] == 'SEARCHING'
        assert combined['COPYING'] == 'COPYING'

    def test_map_celery_state_with_custom_copy_mapping(self):
        """
        GIVEN: Celery state and JIRA_COPY_STATE_MAPPING
        WHEN: map_celery_state is called with custom mappings
        THEN: Returns correct API status
        """
        # Copy-specific states
        assert map_celery_state('SEARCHING', JIRA_COPY_STATE_MAPPING) == 'SEARCHING'
        assert map_celery_state('COPYING', JIRA_COPY_STATE_MAPPING) == 'COPYING'

        # Standard states should still work
        assert map_celery_state('SUCCESS', JIRA_COPY_STATE_MAPPING) == 'COMPLETED'
        assert map_celery_state('FAILURE', JIRA_COPY_STATE_MAPPING) == 'FAILED'

    def test_stage_to_state_mapping_consistency(self):
        """
        GIVEN: _STAGE_TO_STATE internal mapping
        WHEN: Stages are mapped to Celery states
        THEN: States are recognized by map_celery_state
        """
        for stage, state in _STAGE_TO_STATE.items():
            # All mapped states should be valid for API response
            api_status = map_celery_state(state, JIRA_COPY_STATE_MAPPING)
            assert api_status is not None
            assert isinstance(api_status, str)

    def test_build_task_response_with_copy_states(self):
        """
        GIVEN: Task in COPYING state with progress info
        WHEN: build_task_response is called with custom mappings
        THEN: Returns properly structured response
        """
        info = _build_copy_progress_meta(
            stage='copying',
            progress_percent=75.0,
            message='Copying test sets: 15/20',
            copied_count=15,
            total_count=20
        )

        response = build_task_response(
            task_id='test-task-123',
            state='COPYING',  # Note: COPYING needs to be in 'in-progress' states
            info=info,
            custom_state_mappings=JIRA_COPY_STATE_MAPPING
        )

        assert response['success'] is True
        assert response['task_id'] == 'test-task-123'
        assert response['status'] == 'COPYING'

    def test_error_meta_compatible_with_build_task_response(self):
        """
        GIVEN: Error meta built by _build_copy_progress_meta in failure case
        WHEN: Passed to build_task_response
        THEN: Error is properly extracted
        """
        error_meta = _build_copy_progress_meta(
            stage='failed',
            progress_percent=0,
            message='Connection timeout',
            error_type='TimeoutError'
        )

        response = build_task_response(
            task_id='failed-task',
            state='FAILURE',
            info=error_meta,
            success=False,
            custom_state_mappings=JIRA_COPY_STATE_MAPPING
        )

        assert response['success'] is False
        assert response['status'] == 'FAILED'
        # The error should be extracted from info
        assert 'error' in response

    def test_copy_progress_meta_includes_standard_and_custom_fields(self):
        """
        GIVEN: All fields passed to _build_copy_progress_meta
        WHEN: Meta dict is created
        THEN: Contains both standard (api_utils) and copy-specific fields
        """
        meta = _build_copy_progress_meta(
            stage='copying',
            progress_percent=33.3,
            message='Processing batch 1/3',
            copied_count=3,
            total_count=9,
            extra_field='custom_value'
        )

        # Standard fields (for build_progress_response compatibility)
        assert meta['progress_percent'] == 33.3
        assert meta['message'] == 'Processing batch 1/3'

        # Copy-specific fields
        assert meta['stage'] == 'copying'
        assert meta['copied_count'] == 3
        assert meta['total_count'] == 9

        # Extra fields should be passed through
        assert meta['extra_field'] == 'custom_value'
```

### 10.5 Test Configuration

```python
# File: qm_app/tasks/tests/conftest.py

import pytest
from unittest.mock import MagicMock
from uuid import uuid4


@pytest.fixture
def mock_celery_task():
    """Create a mock Celery task context."""
    task = MagicMock()
    task.request.id = 'test-task-id-123'
    return task


@pytest.fixture
def standard_request_dict():
    """Create a standard valid request dict for testing."""
    return {
        'job_id': str(uuid4()),
        'target_version': {'id': 123, 'name': '26.01'},
        'sprint_mapping': {'Sprint 1': 456, 'Sprint 2': 789},
        'criteria': {
            'project': 'BL',
            'sprint': 'Sprint 1',
            'labels': ['regression']
        }
    }


@pytest.fixture
def mock_successful_batch_result():
    """Create a mock successful batch result."""
    result = MagicMock()
    result.total_processed = 10
    result.successful_copies = 10
    result.failed_copies = 0
    result.test_set_keys = [f'TS-{i}' for i in range(1, 11)]
    result.test_set_links = {
        f'TS-{i}': f'https://jira.example.com/browse/TS-NEW-{i}'
        for i in range(1, 11)
    }
    return result
```
