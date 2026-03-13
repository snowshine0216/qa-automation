# Celery Corrupted Task Cleanup Script

## Problem

When Celery tasks manually set `FAILURE` state with custom metadata (instead of letting Celery handle exceptions naturally), it corrupts the exception metadata format. This causes the error:

```
ValueError: Exception information must include the exception type
```

This error occurs because Celery expects exception data with specific keys (`exc_type`, `exc_module`, `exc_message`), but manual `update_state(state='FAILURE', meta={...})` stores a plain dictionary instead.

## Solution

### 1. Prevention (Already Fixed)

The task code now:
- ✅ **Never manually sets FAILURE state**
- ✅ **Clears any existing corrupted metadata on task start** via `self.backend.forget(self.request.id)`
- ✅ **Lets Celery automatically handle FAILURE state** when exceptions occur

### 2. Cleanup (One-Time)

If you have corrupted tasks from the old code, run the cleanup script:

```bash
# Activate environment
source .venv/bin/activate

# Navigate to project root
cd /path/to/qanalyst

# Run cleanup script
python scripts/clear_corrupted_celery_tasks.py
```

This will:
1. Scan all Celery task metadata in Redis
2. Identify corrupted tasks (those that raise ValueError on state access)
3. Remove corrupted metadata using `task.forget()`
4. Print a summary report

### 3. Verification

After running the cleanup:

1. **Restart Celery workers:**
   ```bash
   celery -A quality_management worker --loglevel=info --concurrency=4 -Q default,aba,visual_diff
   ```

2. **Check for errors:**
   - Look for "Exception information must include the exception type" in logs
   - Should be gone after cleanup

3. **Test with new task:**
   - Submit a new visual diff analysis
   - Monitor Celery worker logs for any errors

## How It Works

### Before Fix (Caused Corruption)

```python
# ❌ WRONG - Corrupts metadata
try:
    result = do_work()
    return result
except Exception as exc:
    self.update_state(  # ← This corrupts metadata!
        state='FAILURE',
        meta={'error': str(exc)}
    )
    raise self.retry(exc=exc)
```

**Problem:** Custom FAILURE metadata doesn't match Celery's expected exception format.

### After Fix (Clean)

```python
# ✅ CORRECT - Let Celery handle it
try:
    result = do_work()
    return result
except Exception as exc:
    logger.error(f"Task failed: {exc}", exc_info=True)
    raise self.retry(exc=exc)  # Celery auto-sets proper FAILURE state
```

**Benefits:**
- Celery serializes exceptions correctly
- No metadata corruption
- Retries work properly
- Failure information is preserved correctly

### Startup Cleanup (Prevention)

```python
# At start of every task - clear any old corrupted data
try:
    self.backend.forget(self.request.id)
    logger.debug("Cleared any existing task metadata")
except Exception as e:
    logger.debug(f"Could not clear existing metadata: {e}")
```

This ensures even if old corrupted data exists, it won't interfere with the new task run.

## Files Modified

1. **`qm_app/services/visual_diff/tasks.py`**
   - Removed manual FAILURE state update
   - Added startup metadata cleanup
   - Added detailed comments explaining the issue

2. **`qm_app/views/visual_diff_views/api_views.py`**
   - Added protection when reading task state
   - Handles ValueError/KeyError from corrupted metadata
   - Attempts cleanup and cache fallback

3. **`qm_app/views/visual_diff_views/views.py`**
   - Same protections for legacy endpoint

4. **`scripts/clear_corrupted_celery_tasks.py`** (NEW)
   - One-time cleanup utility
   - Scans and removes all corrupted task metadata

## Best Practices

### ✅ DO

```python
@shared_task(bind=True)
def my_task(self):
    try:
        result = do_work()
        return result
    except Exception as exc:
        logger.error(f"Failed: {exc}", exc_info=True)
        raise self.retry(exc=exc)  # Let Celery handle FAILURE
```

### ❌ DON'T

```python
@shared_task(bind=True)
def my_task(self):
    try:
        result = do_work()
        return result
    except Exception as exc:
        # DON'T do this - corrupts metadata
        self.update_state(
            state='FAILURE',
            meta={'error': str(exc)}
        )
        raise self.retry(exc=exc)
```

## References

- Celery Backend Exception Serialization: https://docs.celeryq.dev/en/stable/internals/reference/celery.backends.base.html
- Task State Management: https://docs.celeryq.dev/en/stable/userguide/tasks.html#states
