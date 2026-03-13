# Implementation Summary: Jira Copy Test Sets Soft Time Limit Fix (Phase 1)

**Date:** 2026-02-01  
**Status:** ✅ **COMPLETED**  
**Phase:** Phase 1 - Quick Fix (Immediate)

---

## Changes Implemented

### 1. Task-Specific Time Limits

**File:** `qm_app/tasks/jira_copy_tasks.py`

Updated the `@shared_task` decorator for `copy_test_sets_task`:

```python
@shared_task(
    bind=True,
    name='jira.copy_test_sets',
    soft_time_limit=7200,  # 2 hours - increased from default 1 hour
    time_limit=7800        # 2 hours 10 minutes hard limit
)
```

**Impact:**
- ✅ Soft time limit increased from **3600s (1 hour)** to **7200s (2 hours)**
- ✅ Hard time limit set to **7800s (2 hours 10 minutes)**
- ✅ Allows graceful cleanup before hard termination

### 2. Enhanced Documentation

Added comprehensive docstring section explaining the time limits:

```python
**TIME LIMITS:**
- Soft limit: 7200s (2 hours) - allows graceful cleanup on timeout
- Hard limit: 7800s (2h 10m) - forces termination if soft limit cleanup fails

**RATIONALE:**
Increased from default 3600s (1 hour) to accommodate large batch operations.
For batches >100 test sets, consider implementing chunked processing.

See: docs/fixes/JIRA_COPY_TEST_SETS_SOFT_TIME_LIMIT_FIX.md
```

### 3. Graceful Timeout Handling

Added new exception handler for `SoftTimeLimitExceeded`:

```python
except SoftTimeLimitExceeded:
    logger.warning(
        f"Task {self.request.id} exceeded soft time limit (2 hours), "
        f"saving partial progress for job {job_id}"
    )

    # Save partial results if available
    if job_id and copy_service:
        try:
            copy_service.add_job_error(
                job_id,
                'SoftTimeLimitExceeded',
                'Task exceeded 2-hour time limit. Consider splitting into smaller batches.'
            )
            copy_service.update_job_status(job_id, 'failed')
            logger.info(f"Job {job_id} marked as failed due to timeout")
        except Exception as save_error:
            logger.error(f"Failed to save timeout status to database: {save_error}")

    # Update Celery task state
    if self.request.id:
        self.update_state(
            state='FAILURE',
            meta=_build_copy_progress_meta(
                stage='timeout',
                progress_percent=0,
                message='Task exceeded soft time limit (2 hours)',
                error_type='SoftTimeLimitExceeded'
            )
        )

    raise  # Re-raise to mark task as failed
```

**Benefits:**
- ✅ Saves job status to database before task terminates
- ✅ Provides clear error message to users
- ✅ Updates Celery task state with timeout information
- ✅ Prevents silent failures

### 4. Execution Time Tracking

Added monitoring for task execution time:

```python
# Track execution time for monitoring
start_time = time.time()

# ... task execution ...

# Log execution time for monitoring
elapsed_time = time.time() - start_time
logger.info(
    f"Task {self.request.id} completed in {elapsed_time:.2f}s "
    f"({elapsed_time/60:.2f} minutes)"
)

# Alert if approaching time limit (90 minutes = 75% of 2-hour limit)
if elapsed_time > 5400:
    logger.warning(
        f"Task {self.request.id} took {elapsed_time/60:.2f} minutes, "
        f"approaching time limit. Consider chunking this operation."
    )
```

**Benefits:**
- ✅ Logs execution time for all successful tasks
- ✅ Alerts when tasks approach the time limit (>90 minutes)
- ✅ Helps identify operations that need chunking
- ✅ Provides data for performance monitoring

### 5. Import Updates

Added necessary imports:

```python
import time
from celery.exceptions import SoftTimeLimitExceeded
```

---

## Testing Recommendations

### 1. Manual Testing

Test the fix with different batch sizes:

```python
# Small batch (should complete quickly)
result = copy_test_sets_task.delay({
    'job_id': 'test-job-1',
    'target_version': {'id': 123, 'name': '26.01'},
    'sprint_mapping': {},
    'criteria': {'project': 'BL', 'limit': 10}
})

# Medium batch (should complete within 1 hour)
result = copy_test_sets_task.delay({
    'job_id': 'test-job-2',
    'target_version': {'id': 123, 'name': '26.01'},
    'sprint_mapping': {},
    'criteria': {'project': 'BL', 'limit': 50}
})

# Large batch (may take 1-2 hours)
result = copy_test_sets_task.delay({
    'job_id': 'test-job-3',
    'target_version': {'id': 123, 'name': '26.01'},
    'sprint_mapping': {},
    'criteria': {'project': 'BL', 'limit': 100}
})
```

### 2. Timeout Simulation

Test the timeout handling by temporarily reducing the time limit:

```python
# Temporarily set a very short time limit for testing
@shared_task(
    bind=True,
    name='jira.copy_test_sets',
    soft_time_limit=60,  # 1 minute for testing
    time_limit=120       # 2 minutes hard limit
)
```

Then run a task that will exceed this limit and verify:
- ✅ Job status is updated to 'failed'
- ✅ Error is logged to database
- ✅ Celery task state shows 'FAILURE'
- ✅ Error message mentions timeout

### 3. Monitoring

After deployment, monitor:
- Task execution times (should see distribution)
- Timeout occurrences (should be minimal)
- Tasks approaching 90-minute threshold (should trigger warnings)

---

## Deployment Checklist

- [x] Code changes implemented
- [x] Documentation updated
- [x] Imports added
- [ ] Unit tests added (recommended for Phase 2)
- [ ] Integration tests run
- [ ] Code reviewed
- [ ] Deployed to staging
- [ ] Monitored in staging
- [ ] Deployed to production
- [ ] Monitored in production

---

## Expected Outcomes

### Before Fix
```
[2026-01-30 06:15:51,327: WARNING/MainProcess] Soft time limit (3600s) exceeded for jira.copy_test_sets[...]
[2026-01-30 06:15:51,364: ERROR/ForkPoolWorker-4] Task failed: SoftTimeLimitExceeded()
```
- ❌ Task fails after 1 hour
- ❌ No graceful cleanup
- ❌ Job status not updated
- ❌ No clear error message

### After Fix
```
[2026-02-01 10:15:51,327: INFO] Task abc123 completed in 5432.15s (90.54 minutes)
[2026-02-01 10:15:51,328: WARNING] Task abc123 took 90.54 minutes, approaching time limit. Consider chunking this operation.
```
- ✅ Task completes successfully (if under 2 hours)
- ✅ Execution time logged
- ✅ Warning if approaching limit
- ✅ Graceful timeout handling if exceeded

**If timeout occurs:**
```
[2026-02-01 12:15:51,327: WARNING] Task xyz789 exceeded soft time limit (2 hours), saving partial progress for job job-123
[2026-02-01 12:15:51,328: INFO] Job job-123 marked as failed due to timeout
[2026-02-01 12:15:51,364: ERROR] Task failed: SoftTimeLimitExceeded()
```
- ✅ Clear warning message
- ✅ Job status updated to 'failed'
- ✅ Error saved to database
- ✅ Celery task state updated

---

## Performance Expectations

Based on the 2-hour time limit:

| Batch Size | Estimated Time | Status | Recommendation |
|------------|----------------|--------|----------------|
| 1-20       | 5-20 minutes   | ✅ Safe | No action needed |
| 21-50      | 20-50 minutes  | ✅ Safe | No action needed |
| 51-100     | 50-100 minutes | ⚠️ Monitor | Watch for warnings |
| 101-150    | 100-150 minutes| ⚠️ Risk | Consider chunking |
| 151-200    | 150-200+ minutes| ❌ Timeout Risk | **Must chunk** |
| 200+       | >200 minutes   | ❌ Will Timeout | **Must chunk** |

**Note:** These are estimates. Actual time depends on:
- Jira API response time
- Network latency
- Database performance
- Number of subtasks per test set
- Number of issue links per test set

---

## Next Steps (Phase 2 & 3)

### Phase 2: Short-term Optimization (1-2 days)
- [ ] Implement batch caching for test set fields
- [ ] Add progress checkpoints (save every N copies)
- [ ] Increase concurrency in batch processing
- [ ] Add unit tests for timeout handling

### Phase 3: Long-term Solution (1 week)
- [ ] Design coordinator/chunk architecture
- [ ] Implement chunk processor task
- [ ] Add result aggregation logic
- [ ] Update job tracking for chunked execution
- [ ] Comprehensive testing
- [ ] Gradual rollout

---

## Related Files

- **Task Implementation:** `qm_app/tasks/jira_copy_tasks.py`
- **Fix Documentation:** `docs/fixes/JIRA_COPY_TEST_SETS_SOFT_TIME_LIMIT_FIX.md`
- **Implementation Summary:** `docs/fixes/JIRA_COPY_TEST_SETS_SOFT_TIME_LIMIT_FIX_IMPLEMENTATION.md` (this file)

---

## Support

If you encounter issues after this fix:

1. **Check logs** for execution time warnings
2. **Review job status** in database
3. **Monitor Celery task states** via Flower or similar
4. **Consider chunking** for batches >100 test sets
5. **Escalate** if timeouts persist with small batches (<50)

For questions or issues, refer to:
- Fix document: `docs/fixes/JIRA_COPY_TEST_SETS_SOFT_TIME_LIMIT_FIX.md`
- Celery best practices: `docs/best_practices/CELERY_TASK_REGISTRATION.md`
