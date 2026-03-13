# Jira Job Views - Celery Integration Implementation

## Overview

This document describes the refactored Jira test set copy job views that now use Celery for asynchronous task processing instead of threading. This implementation provides better scalability, reliability, and observability for background job execution.

**Design Reference**: `JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md`

**Date Implemented**: 2026-01-30

## What Changed

### 1. **Database Model Updates**

**File**: `qm_app/models/jira_models.py`

- Added `task_id` field to `JiraJobStatus` model for Celery task tracking
- Added `pending_confirmation` and `cancelled` statuses to `STATUS_CHOICES`

```python
class JiraJobStatus(models.Model):
    # ... existing fields ...

    task_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text="Celery task ID for progress tracking and cancellation"
    )

    STATUS_CHOICES = [
        ('pending_confirmation', 'Pending Confirmation'),
        ('queued', 'Queued'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('partial_pass', 'Partial Pass'),
        ('cancelled', 'Cancelled'),
    ]
```

**Migration**: `0036_add_celery_task_support_to_jira_job.py`

### 2. **New Serializers**

**File**: `qm_app/serializers/jira_serializers.py`

Added three new serializers for request validation and response formatting:

- `JiraCopyTestSetRequestSerializer`: Validates copy request data before Celery dispatch
- `JiraCopyProgressSerializer`: Structures progress information
- `JiraCopyTaskStatusResponseSerializer`: Formats task status responses

### 3. **Updated Celery Task**

**File**: `qm_app/tasks/jira_copy_tasks.py`

Enhanced `copy_test_sets_task` with critical database persistence steps:

1. **Update job status to 'running'** at task start
2. **Format results from batch** after copy completion
3. **Call `complete_job()`** to persist final results to database
4. **Add error handling** with `add_job_error()` and status update to 'failed'
5. **Proper cleanup** in finally block to close HTTP client

**Key Features**:

- Uses shared `api_utils` for consistent progress tracking
- Compatible with `JIRA_COPY_STATE_MAPPING` for copy-specific states (SEARCHING, COPYING)
- Builds progress meta using `_build_copy_progress_meta()` function

### 4. **Refactored Job Confirmation View**

**File**: `qm_app/views/jira_views/jira_job_views.py` - `JiraJobConfirmView`

**Before** (Threading):

```python
success = background_service.execute_copy_job(job_id=str(job.job_id))
```

**After** (Celery):

```python
# Validate data
serializer = JiraCopyTestSetRequestSerializer(data=payload)
if not serializer.is_valid():
    return JsonResponse({'error': 'Invalid data'}, status=400)

# Update job status
job.status = 'queued'
job.save()

# Dispatch Celery task
task = copy_test_sets_task.delay(task_payload)

# Store task_id
job.task_id = task.id
job.save()

# Return task_id for polling
return JsonResponse({
    'success': True,
    'job_id': str(job.job_id),
    'task_id': task.id,
    'status': 'STARTED'
})
```

### 5. **New Celery Task Status View**

**File**: `qm_app/views/jira_views/jira_job_views.py` - `get_celery_task_status()`

New function view for polling Celery task status:

```python
@csrf_exempt
@require_http_methods(["GET"])
def get_celery_task_status(request, task_id):
    """
    Poll for Celery task status.
    GET /api/jira/jobs/task/{task_id}/
    """
    result = AsyncResult(task_id)

    response = build_task_response(
        task_id=task_id,
        state=result.state,
        info=result.info,
        result=result.result if result.state == 'SUCCESS' else None,
        custom_state_mappings=JIRA_COPY_STATE_MAPPING
    )

    # Enhance with copy-specific fields
    if 'progress' in response:
        response['progress']['stage'] = result.info.get('stage')
        response['progress']['copied_count'] = result.info.get('copied_count')
        response['progress']['total_count'] = result.info.get('total_count')

    return JsonResponse(response)
```

### 6. **URL Configuration**

**File**: `qm_app/urls/jira_job_urls.py`

Added new endpoint for Celery task polling:

```python
path('task/<str:task_id>/', get_celery_task_status, name='jira_celery_task_status'),
```

## API Usage

### Workflow

1. **Submit Job** (unchanged):

   ```bash
   POST /api/jira/jobs/submit/
   {
     "filter_criteria": {"project": "BL"},
     "sprint_mapping": {"Sprint 1": 123},
     "target_release": {"name": "26.01"}
   }

   Response:
   {
     "job_id": "uuid",
     "status": "pending_confirmation",
     "preview": { ... }
   }
   ```

2. **Confirm Job** (now uses Celery):

   ```bash
   POST /api/jira/jobs/{job_id}/confirm/

   Response:
   {
     "success": true,
     "job_id": "uuid",
     "task_id": "celery-task-uuid",
     "status": "STARTED",
     "message": "Job confirmed and dispatched to Celery worker"
   }
   ```

3. **Poll Task Status** (NEW):

   ```bash
   GET /api/jira/jobs/task/{task_id}/

   # In Progress Response:
   {
     "success": true,
     "task_id": "celery-task-uuid",
     "status": "COPYING",
     "progress": {
       "percent": 50,
       "stage": "copying",
       "copied_count": 5,
       "total_count": 10,
       "message": "Copying test sets..."
     }
   }

   # Completed Response:
   {
     "success": true,
     "task_id": "celery-task-uuid",
     "status": "COMPLETED",
     "result": {
       "total_processed": 10,
       "successful_copies": 8,
       "failed_copies": 2,
       ...
     }
   }
   ```

4. **Poll Job Status** (existing, can also be used):
   ```bash
   GET /api/jira/jobs/{job_id}/poll/
   ```

## State Mapping

The implementation uses custom state mappings for copy-specific operations:

```python
JIRA_COPY_STATE_MAPPING = {
    'SEARCHING': 'SEARCHING',    # Searching for test sets
    'COPYING': 'COPYING',        # Copying test sets in batches
}
```

Combined with default mappings from `api_utils.py`:

- `STARTED` → Task has started
- `PROGRESS` → General progress
- `SUCCESS` → `COMPLETED`
- `FAILURE` → `FAILED`

## Testing

### Run Migrations

```bash
python manage.py migrate
```

### Start Celery Worker

```bash
celery -A quality_management worker -l info
```

### Run Tests (to be implemented)

```bash
# Unit tests
pytest qm_app/views/jira_views/tests/test_jira_job_views_celery.py -v

# Integration tests
pytest qm_app/views/jira_views/tests/test_jira_job_views_integration.py -v

# Edge case tests
pytest qm_app/views/jira_views/tests/test_jira_job_views_celery_edge.py -v

# Celery task tests
pytest qm_app/tasks/tests/test_jira_copy_tasks.py -v
```

## Key Benefits

1. **Scalability**: Horizontal scaling via multiple Celery workers
2. **Reliability**:
   - Celery retry mechanisms
   - Job status persisted in database
   - Proper error handling and logging
3. **Observability**:
   - Task states visible via AsyncResult
   - Progress tracking with custom states
   - Consistent logging
4. **Consistency**:
   - Uses shared `api_utils` for response building
   - Follows patterns from GitHub/Jira Activity Summary tasks
5. **Maintainability**:
   - Clean separation of concerns
   - Serializer validation before dispatch
   - Functional programming approach with minimal side effects

## Files Changed

### Core Implementation

- ✅ `qm_app/models/jira_models.py` - Added task_id field and status choices
- ✅ `qm_app/serializers/jira_serializers.py` - Added copy request/response serializers
- ✅ `qm_app/tasks/jira_copy_tasks.py` - Enhanced with database persistence
- ✅ `qm_app/views/jira_views/jira_job_views.py` - Refactored confirm view, added task status view
- ✅ `qm_app/urls/jira_job_urls.py` - Added task status URL
- ✅ `qm_app/views/jira_views/__init__.py` - Added get_celery_task_status export

### Migrations

- ✅ `qm_app/migrations/0036_add_celery_task_support_to_jira_job.py` - Database schema update

### Documentation

- ✅ `qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_README.md` - This file

### To Be Implemented

- ⏳ Unit tests for serializers
- ⏳ Unit tests for views (mocked)
- ⏳ Integration tests (eager mode)
- ⏳ Edge case tests
- ⏳ Celery task tests
- ⏳ Debug playground for manual testing

## Backward Compatibility

- ✅ Existing endpoints remain functional
- ✅ `task_id` field is optional (null/blank allowed)
- ✅ API response format is consistent
- ✅ Two-step workflow (submit → confirm) preserved

## Next Steps

1. **Write comprehensive tests** as specified in the design document
2. **Create debug playground** for manual real-world verification
3. **Update main project README** with changes
4. **Monitor in production** for any issues
5. **Consider**: Gradually deprecate old threading-based approach if Celery proves stable

## Troubleshooting

### Task appears stuck

Check Celery worker logs:

```bash
tail -f /path/to/celery/logs
```

### Task state is PENDING but never starts

- Verify Celery broker (Redis/RabbitMQ) is running
- Check worker is connected to correct broker
- Ensure task is registered in Celery app

### Database shows 'running' but Celery shows no task

This is a "zombie job" scenario:

- Task may have been revoked or worker crashed
- Future enhancement: Add timeout detection in polling logic

## References

- **Design Document**: `JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md`
- **Shared Utils**: `qm_app/utils/api_utils.py`
- **Similar Implementations**:
  - `qm_app/views/jira_views/jira_activity_summary_views.py`
  - `qm_app/tasks/github_summary_tasks.py`
  - `qm_app/tasks/jira_summary_tasks.py`
