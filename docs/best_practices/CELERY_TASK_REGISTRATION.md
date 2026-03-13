# Celery Task Registration Best Practices

**Date**: 2026-01-30  
**Issue**: `KeyError: 'jira.copy_test_sets'` - Task not found by Celery worker

## Problem

Celery workers fail to find tasks with error:
```
KeyError: 'jira.copy_test_sets'
```

This occurs when a task is defined with `@shared_task` but not properly registered with Celery's autodiscovery mechanism.

## Root Cause

When using **package structure** for tasks (`qm_app/tasks/` directory with `__init__.py`), Celery's `autodiscover_tasks()` only finds modules **explicitly listed** or those named exactly `tasks.py` in INSTALLED_APPS.

### What Doesn't Work
- Creating `qm_app/tasks/new_tasks.py` with `@shared_task`
- Assuming Celery will auto-discover it
- Not adding it to `celery.py` or `tasks/__init__.py`

## Solution

**Two-step registration required:**

### 1. Add Module to Celery Autodiscovery

Edit [`quality_management/celery.py`](quality_management/celery.py):

```python
app.autodiscover_tasks([
    'qm_app.tasks.aba_tasks',
    'qm_app.tasks.github_activity_tasks',
    'qm_app.tasks.jira_activity_tasks',
    'qm_app.tasks.jira_copy_tasks',  # ← ADD NEW MODULE
    'qm_app.tasks.etl_tasks',
])
```

### 2. Export Task from Package

Edit [`qm_app/tasks/__init__.py`](qm_app/tasks/__init__.py):

```python
from .jira_copy_tasks import copy_test_sets_task  # ← IMPORT

__all__ = [
    # ... existing tasks ...
    'copy_test_sets_task',  # ← EXPORT
]
```

### 3. Restart Celery Worker

```bash
docker-compose restart celery
```

## Task Definition Template

When creating new Celery tasks:

```python
from celery import shared_task

@shared_task(bind=True, name='namespace.task_name')
def my_task(self, param1: str) -> dict:
    """
    Task description.
    
    Args:
        self: Celery task instance (bind=True)
        param1: Description
        
    Returns:
        Result dictionary
    """
    # Task implementation
    pass
```

**Key points:**
- Use `bind=True` to access `self` for state updates
- Use explicit `name='namespace.task_name'` for clarity
- Follow naming convention: `app_area.action` (e.g., `jira.copy_test_sets`)

## Verification Checklist

After adding a new task module:

- [ ] Task defined with `@shared_task` decorator
- [ ] Task has explicit `name='namespace.task_name'`
- [ ] Module added to `celery.py` autodiscovery list
- [ ] Task imported and exported in `tasks/__init__.py`
- [ ] Celery worker restarted
- [ ] Task can be found: `celery -A quality_management inspect registered`

## Testing Task Registration

```python
# In Django shell or debug script
from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

# Should not raise ImportError
result = copy_test_sets_task.delay({'test': 'data'})
print(f"Task ID: {result.id}")
```

## Common Mistakes

❌ **Mistake 1**: Only adding to `tasks/__init__.py`
```python
# This alone is NOT enough
from .jira_copy_tasks import copy_test_sets_task
```

❌ **Mistake 2**: Only adding to `celery.py`
```python
# This alone is NOT enough
app.autodiscover_tasks(['qm_app.tasks.jira_copy_tasks'])
```

✅ **Correct**: Both steps required + restart worker

## Related Files

- [quality_management/celery.py](quality_management/celery.py) - Celery configuration and autodiscovery
- [qm_app/tasks/__init__.py](qm_app/tasks/__init__.py) - Task package exports
- [qm_app/tasks/jira_copy_tasks.py](qm_app/tasks/jira_copy_tasks.py) - Example task module

## References

- [Celery Best Practices](https://docs.celeryq.dev/en/stable/userguide/tasks.html)
- [Django Celery Integration](https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html)
