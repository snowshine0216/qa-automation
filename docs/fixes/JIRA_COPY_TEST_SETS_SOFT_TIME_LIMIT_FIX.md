# Fix: Jira Copy Test Sets Soft Time Limit Exceeded

## Issue Summary

**Error Message:**
```
[2026-01-30 06:15:51,327: WARNING/MainProcess] Soft time limit (3600s) exceeded for jira.copy_test_sets[d8b2ae4f-e278-4764-a93c-91f33a556990]
[2026-01-30 06:15:51,364: ERROR/ForkPoolWorker-4] Task failed: SoftTimeLimitExceeded()
```

**Issue Type:** Performance / Configuration  
**Severity:** High  
**Component:** `qm_app/tasks/jira_copy_tasks.py`  
**Task Name:** `jira.copy_test_sets`  
**Date Reported:** 2026-01-30  

---

## Problem Description

The `jira.copy_test_sets` Celery task is exceeding the configured soft time limit of **3600 seconds (1 hour)**, causing the task to fail with a `SoftTimeLimitExceeded` exception. This indicates that the copy operation is taking longer than expected, likely due to:

1. **Large batch size**: Copying a large number of test sets in a single task
2. **N+1 query problem**: Inefficient database/API queries during the copy process
3. **Synchronous operations**: Blocking I/O operations that could be parallelized
4. **Insufficient time limit**: The configured limit may be too restrictive for legitimate large-scale operations

---

## Root Cause Analysis

### 1. Current Task Configuration

The task is defined in `qm_app/tasks/jira_copy_tasks.py`:

```python
@shared_task(bind=True, name='jira.copy_test_sets')
def copy_test_sets_task(self, request_dict: dict) -> dict:
    # Task implementation
```

**Current Soft Time Limit:** 3600 seconds (1 hour) - configured globally in `quality_management/settings.py`

### 2. Potential Bottlenecks

Based on the task implementation, the following operations may contribute to timeout:

1. **Batch Processing**: The task calls `copy_test_sets_with_job_tracking()` which processes multiple test sets
2. **API Calls**: Each test set copy involves multiple Jira API calls:
   - Fetching source test set fields (with ADF description)
   - Creating new test set
   - Creating subtasks
   - Creating issue links
3. **Database Operations**: Job status updates and result persistence
4. **Synchronous Execution**: The task uses `asyncio.run()` but may not fully leverage concurrency

### 3. Configuration Location

The soft time limit is configured in:
- **File:** `quality_management/settings.py`
- **Setting:** `CELERY_TASK_SOFT_TIME_LIMIT = config.celery.TASK_SOFT_TIME_LIMIT`
- **Default Value:** 3600 seconds (1 hour)

---

## Solution Options

### Option 1: Increase Task-Specific Time Limit (Quick Fix)

**Approach:** Override the soft time limit for the `jira.copy_test_sets` task specifically.

**Implementation:**

```python
@shared_task(
    bind=True, 
    name='jira.copy_test_sets',
    soft_time_limit=7200,  # 2 hours
    time_limit=7800        # 2 hours 10 minutes (hard limit)
)
def copy_test_sets_task(self, request_dict: dict) -> dict:
    # Task implementation
```

**Pros:**
- Quick to implement
- Minimal code changes
- Allows larger batches to complete

**Cons:**
- Doesn't address underlying performance issues
- May mask inefficiencies
- Longer-running tasks tie up worker resources

**Recommendation:** ⚠️ Use as a **temporary fix** while implementing Option 2 or 3.

---

### Option 2: Implement Chunked Processing with Subtasks (Recommended)

**Approach:** Break large copy operations into smaller chunks using Celery's task chaining or groups.

**Implementation Strategy:**

1. **Create a coordinator task** that:
   - Searches for test sets to copy
   - Divides them into chunks (e.g., 10-20 test sets per chunk)
   - Spawns subtasks for each chunk
   - Aggregates results

2. **Create a chunk processor task** that:
   - Copies a single chunk of test sets
   - Has a shorter time limit (e.g., 30 minutes)
   - Reports progress back to the coordinator

**Example Implementation:**

```python
@shared_task(bind=True, name='jira.copy_test_sets_coordinator')
def copy_test_sets_coordinator_task(self, request_dict: dict) -> dict:
    """Coordinator task that spawns chunk processors."""
    from celery import group
    from qm_app.services.jira_service.jira_copy_ts import JiraCopyTestSet
    
    job_id = request_dict.get('job_id')
    criteria = request_dict.get('criteria')
    
    # Initialize service
    copy_service = JiraCopyTestSet()
    copy_service.update_job_status(job_id, 'running')
    
    # Search for test sets
    test_set_keys = asyncio.run(copy_service.search_test_sets(criteria))
    
    # Chunk test sets (e.g., 10 per chunk)
    chunk_size = 10
    chunks = [test_set_keys[i:i + chunk_size] 
              for i in range(0, len(test_set_keys), chunk_size)]
    
    # Create subtasks for each chunk
    chunk_tasks = group(
        copy_test_sets_chunk_task.s({
            **request_dict,
            'test_set_keys': chunk,
            'chunk_index': idx
        })
        for idx, chunk in enumerate(chunks)
    )
    
    # Execute chunks and aggregate results
    results = chunk_tasks.apply_async()
    aggregated = results.get()  # Wait for all chunks
    
    # Complete job with aggregated results
    final_results = _aggregate_chunk_results(aggregated)
    copy_service.complete_job(job_id, final_results)
    
    return final_results


@shared_task(
    bind=True, 
    name='jira.copy_test_sets_chunk',
    soft_time_limit=1800,  # 30 minutes per chunk
    time_limit=2100        # 35 minutes hard limit
)
def copy_test_sets_chunk_task(self, request_dict: dict) -> dict:
    """Process a single chunk of test sets."""
    # Similar to current implementation but for a smaller batch
    # ...
```

**Pros:**
- Better resource utilization
- Fault tolerance (one chunk failure doesn't fail entire job)
- Progress tracking per chunk
- Easier to retry failed chunks

**Cons:**
- More complex implementation
- Requires refactoring existing code
- Need to handle result aggregation

**Recommendation:** ✅ **Best long-term solution** for scalability and reliability.

---

### Option 3: Optimize Current Implementation

**Approach:** Improve the performance of the existing task without architectural changes.

**Optimization Strategies:**

#### 3.1 Implement Batch Caching

```python
# In JiraCopyTestSet.copy_test_sets_with_job_tracking()

# Cache all source test sets in a single batch call
async def _prefetch_test_sets(self, test_set_keys: List[str]):
    """Prefetch and cache all test sets before copying."""
    from qm_app.services.jira_service.jira_service import JiraService
    
    jira_service = JiraService(cache_config=CacheConfig(enable_cache=True))
    
    # Batch fetch all test sets
    await jira_service.batch_get_data_async(
        issue_keys=test_set_keys,
        batch_size=50,
        options=JiraFetchOptions.default()
    )
    # Now all test sets are cached for subsequent copy operations
```

#### 3.2 Increase Concurrency

```python
# In batch processing, increase concurrent operations
batch_size = 100  # Increase from current value
```

#### 3.3 Add Progress Checkpoints

```python
# Save intermediate results every N copies
CHECKPOINT_INTERVAL = 10

if copied_count % CHECKPOINT_INTERVAL == 0:
    copy_service.save_partial_results(job_id, partial_results)
```

#### 3.4 Implement Graceful Timeout Handling

```python
from celery.exceptions import SoftTimeLimitExceeded

@shared_task(bind=True, name='jira.copy_test_sets')
def copy_test_sets_task(self, request_dict: dict) -> dict:
    try:
        # Existing implementation
        pass
    except SoftTimeLimitExceeded:
        logger.warning(f"Task {self.request.id} approaching time limit, saving progress...")
        
        # Save partial results
        if copy_service and job_id:
            copy_service.save_partial_results(job_id, {
                'status': 'partial',
                'message': 'Task timed out, partial results saved',
                'copied_count': copied_count,
                'total_count': total_count
            })
        
        # Re-raise to mark task as failed
        raise
```

**Pros:**
- Improves performance without major refactoring
- Can be implemented incrementally
- Maintains current architecture

**Cons:**
- May not fully solve the problem for very large batches
- Still limited by single-task execution model

**Recommendation:** ⚙️ **Implement alongside Option 1** as an intermediate solution.

---

## Recommended Implementation Plan

### Phase 1: Immediate Fix (1-2 hours)
1. ✅ **Increase task-specific time limit** (Option 1)
   - Set `soft_time_limit=7200` (2 hours)
   - Set `time_limit=7800` (2 hours 10 minutes)
   - Deploy and monitor

### Phase 2: Short-term Optimization (1-2 days)
2. ⚙️ **Implement performance optimizations** (Option 3)
   - Add batch caching (3.1)
   - Implement graceful timeout handling (3.4)
   - Add progress checkpoints (3.3)
   - Monitor and measure improvements

### Phase 3: Long-term Solution (1 week)
3. ✅ **Refactor to chunked processing** (Option 2)
   - Design coordinator/chunk architecture
   - Implement chunk processor task
   - Add result aggregation logic
   - Update job tracking to support chunked execution
   - Comprehensive testing
   - Gradual rollout

---

## Implementation Details

### Step 1: Update Task Configuration (Immediate)

**File:** `qm_app/tasks/jira_copy_tasks.py`

```python
@shared_task(
    bind=True, 
    name='jira.copy_test_sets',
    soft_time_limit=7200,  # 2 hours - increased from 1 hour
    time_limit=7800        # 2 hours 10 minutes hard limit
)
def copy_test_sets_task(self, request_dict: dict) -> dict:
    """
    Celery task for copying test sets with progress tracking.
    
    **TIME LIMITS:**
    - Soft limit: 7200s (2 hours) - allows graceful cleanup
    - Hard limit: 7800s (2h 10m) - forces termination
    
    **RATIONALE:**
    Increased from default 3600s to accommodate large batch operations.
    For batches >100 test sets, consider using chunked processing.
    
    See: docs/fixes/JIRA_COPY_TEST_SETS_SOFT_TIME_LIMIT_FIX.md
    """
    # Existing implementation
```

### Step 2: Add Graceful Timeout Handling

**File:** `qm_app/tasks/jira_copy_tasks.py`

Add import:
```python
from celery.exceptions import SoftTimeLimitExceeded
```

Wrap the main try block:
```python
try:
    # Existing implementation
    # ...
    
except SoftTimeLimitExceeded:
    logger.warning(
        f"Task {self.request.id} exceeded soft time limit, "
        f"saving partial progress for job {job_id}"
    )
    
    # Save partial results if available
    if job_id and copy_service:
        try:
            partial_results = {
                'status': 'timeout',
                'message': 'Task exceeded time limit, partial results saved',
                'error_type': 'SoftTimeLimitExceeded'
            }
            copy_service.add_job_error(
                job_id, 
                'SoftTimeLimitExceeded', 
                'Task exceeded 2-hour time limit'
            )
            copy_service.update_job_status(job_id, 'failed')
        except Exception as save_error:
            logger.error(f"Failed to save partial results: {save_error}")
    
    # Update Celery task state
    if self.request.id:
        self.update_state(
            state='FAILURE',
            meta=_build_copy_progress_meta(
                stage='timeout',
                progress_percent=0,
                message='Task exceeded soft time limit',
                error_type='SoftTimeLimitExceeded'
            )
        )
    
    raise  # Re-raise to mark task as failed

except Exception as e:
    # Existing error handling
    # ...
```

### Step 3: Add Monitoring and Alerting

**File:** `qm_app/tasks/jira_copy_tasks.py`

Add time tracking:
```python
import time

def copy_test_sets_task(self, request_dict: dict) -> dict:
    start_time = time.time()
    
    try:
        # ... existing implementation ...
        
        # Log execution time
        elapsed_time = time.time() - start_time
        logger.info(
            f"Task {self.request.id} completed in {elapsed_time:.2f}s "
            f"({elapsed_time/60:.2f} minutes)"
        )
        
        # Alert if approaching time limit
        if elapsed_time > 5400:  # 90 minutes (75% of 2-hour limit)
            logger.warning(
                f"Task {self.request.id} took {elapsed_time/60:.2f} minutes, "
                f"approaching time limit. Consider chunking this operation."
            )
```

---

## Testing Strategy

### 1. Unit Tests

Add test for timeout handling:

```python
# File: qm_app/tasks/tests/test_jira_copy_tasks.py

from celery.exceptions import SoftTimeLimitExceeded
from unittest.mock import patch, MagicMock

def test_copy_test_sets_task_soft_timeout_handling():
    """Test that soft timeout is handled gracefully."""
    from qm_app.tasks.jira_copy_tasks import copy_test_sets_task
    
    request_dict = {
        'job_id': 'test-job-123',
        'target_version': {'id': 1, 'name': 'v1.0'},
        'sprint_mapping': {},
        'criteria': {'project': 'TEST'}
    }
    
    with patch('qm_app.tasks.jira_copy_tasks.JiraCopyTestSet') as mock_service:
        # Simulate timeout during copy operation
        mock_service.return_value.copy_test_sets_with_job_tracking.side_effect = \
            SoftTimeLimitExceeded()
        
        # Execute task
        with pytest.raises(SoftTimeLimitExceeded):
            copy_test_sets_task(request_dict)
        
        # Verify partial results were saved
        mock_service.return_value.add_job_error.assert_called_once()
        mock_service.return_value.update_job_status.assert_called_with(
            'test-job-123', 'failed'
        )
```

### 2. Integration Tests

Test with realistic batch sizes:

```python
def test_copy_large_batch_within_time_limit():
    """Test copying 50 test sets completes within time limit."""
    # Create 50 test sets
    # Execute copy task
    # Assert completion within 2 hours
    # Assert all test sets copied successfully
```

### 3. Performance Tests

Monitor execution time for different batch sizes:

| Batch Size | Expected Time | Time Limit | Status |
|------------|---------------|------------|--------|
| 10         | ~5 minutes    | 2 hours    | ✅ Safe |
| 50         | ~25 minutes   | 2 hours    | ✅ Safe |
| 100        | ~50 minutes   | 2 hours    | ⚠️ Monitor |
| 200        | ~100 minutes  | 2 hours    | ⚠️ Risk |
| 500+       | >2 hours      | 2 hours    | ❌ Use chunking |

---

## Monitoring and Alerts

### Metrics to Track

1. **Task Duration**
   - Average execution time
   - 95th percentile
   - Maximum execution time

2. **Timeout Rate**
   - Number of `SoftTimeLimitExceeded` errors
   - Percentage of tasks timing out

3. **Batch Size Distribution**
   - Average number of test sets per task
   - Correlation between batch size and execution time

### Recommended Alerts

1. **Alert:** Task duration > 90 minutes (75% of limit)
   - **Action:** Review batch size, consider chunking

2. **Alert:** Timeout rate > 5%
   - **Action:** Investigate performance bottlenecks

3. **Alert:** Average execution time increasing over time
   - **Action:** Check for data growth, API performance degradation

---

## Rollback Plan

If the increased time limit causes issues:

1. **Revert task configuration:**
   ```python
   @shared_task(bind=True, name='jira.copy_test_sets')
   # Remove soft_time_limit and time_limit parameters
   ```

2. **Use global setting:**
   - Falls back to `CELERY_TASK_SOFT_TIME_LIMIT` (3600s)

3. **Implement batch size limits:**
   - Add validation to reject batches >50 test sets
   - Force users to split large operations

---

## Related Documentation

- **Task Implementation:** `qm_app/tasks/jira_copy_tasks.py`
- **Service Implementation:** `qm_app/services/jira_service/jira_copy_ts.py`
- **Design Document:** `qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md`
- **Celery Configuration:** `quality_management/celery.py`
- **Settings:** `quality_management/settings.py`
- **Celery Best Practices:** `docs/best_practices/CELERY_TASK_REGISTRATION.md`

---

## References

- [Celery Time Limits Documentation](https://docs.celeryq.dev/en/stable/userguide/workers.html#time-limits)
- [Handling SoftTimeLimitExceeded](https://docs.celeryq.dev/en/stable/userguide/tasks.html#time-limits)
- [Celery Task Chunking Patterns](https://docs.celeryq.dev/en/stable/userguide/canvas.html#groups)

---

## Changelog

| Date       | Author | Change |
|------------|--------|--------|
| 2026-02-01 | System | Initial fix document created |
| 2026-02-01 | System | ✅ **Phase 1 Implemented**: Task-specific time limits added (2h soft, 2h 10m hard) |
| 2026-02-01 | System | ✅ **Phase 1 Implemented**: Graceful SoftTimeLimitExceeded handling added |
| 2026-02-01 | System | ✅ **Phase 1 Implemented**: Execution time tracking and monitoring added |
| TBD        | TBD    | Implementation of Phase 2 (optimizations) |
| TBD        | TBD    | Implementation of Phase 3 (chunked processing) |
