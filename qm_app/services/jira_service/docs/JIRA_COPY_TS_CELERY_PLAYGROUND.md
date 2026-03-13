## 11. Playgrounds

### 11.1 Task 1: copy_test_sets_task Playground

**File**: `qm_app/tasks/playgrounds/playground_copy_test_sets_task.py`

```python
"""
Playground for testing copy_test_sets_task (Main Orchestrator).

Usage:
    Run/Debug this script directly from your IDE.
    Adjust variables in the __main__ block to toggle between sync/async or change parameters.
"""
import os
import sys
import uuid

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))

import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.tasks.jira_copy_tasks import copy_test_sets_task


def test_copy_test_sets_task_sync():
    """Test synchronous execution (without Celery worker)."""
    job_id = str(uuid.uuid4())
    target_version = {
        'id': '10001',
        'name': 'Sprint 25.03'
    }
    sprint_mapping = {
        'source_sprint_id': '100',
        'target_sprint_id': '101'
    }
    criteria = {
        'project_key': 'PROJ',
        'sprint_id': '100',
        'status': 'Open'
    }
    
    print(f"[Playground] Starting copy_test_sets_task")
    print(f"  job_id: {job_id}")
    print(f"  target_version: {target_version}")
    print(f"  criteria: {criteria}")
    
    try:
        result = copy_test_sets_task(
            job_id=job_id,
            target_version=target_version,
            sprint_mapping=sprint_mapping,
            criteria=criteria
        )
        print(f"\n[Playground] Result: {result}")
    except NotImplementedError as e:
        print(f"\n[Playground] Expected NotImplementedError: {e}")
    except Exception as e:
        print(f"\n[Playground] Error: {type(e).__name__}: {e}")


def test_copy_test_sets_task_async():
    """Test async execution (with Celery worker)."""
    from celery.result import AsyncResult
    
    job_id = str(uuid.uuid4())
    target_version = {'id': '10001', 'name': 'Sprint 25.03'}
    sprint_mapping = {'source_sprint_id': '100', 'target_sprint_id': '101'}
    criteria = {'project_key': 'PROJ', 'sprint_id': '100'}
    
    print(f"[Playground] Dispatching copy_test_sets_task.delay()")
    
    task = copy_test_sets_task.delay(
        job_id=job_id,
        target_version=target_version,
        sprint_mapping=sprint_mapping,
        criteria=criteria
    )
    
    print(f"  task_id: {task.id}")
    print(f"  status: {task.status}")
    
    # Poll for result (with timeout)
    try:
        result = task.get(timeout=60)
        print(f"\n[Playground] Result: {result}")
    except Exception as e:
        print(f"\n[Playground] Error: {type(e).__name__}: {e}")


if __name__ == '__main__':
    # Configuration
    USE_ASYNC = False  # Set to True to test with Celery worker
    
    if USE_ASYNC:
        test_copy_test_sets_task_async()
    else:
        test_copy_test_sets_task_sync()
```

---

### 11.1.1 Performance Optimization Note: Single API Call for ADF Description

**Background**: The initial design had a performance issue (N+1 query problem) where fetching test set fields with ADF descriptions required TWO separate API calls per test set:

```python
# ❌ BEFORE (N+1 Problem - 2 API calls per test set)
async def get_jira_test_set_fields_with_adf_async(self, source_test_set_key: str):
    # Call 1: Get base fields
    result = await self.get_jira_test_set_fields_async_cached(source_test_set_key)
    
    # Call 2: Get ADF description (redundant!)
    raw_issue = self.get_issue_data_by_key(source_test_set_key)
    description_field = self._safe_get_field(raw_issue.fields, 'description')
    # ...
```

**Optimization**: Consolidated into a SINGLE API call that fetches ALL required fields including the ADF description:

```python
# ✅ AFTER (Optimized - 1 API call per test set)
async def get_jira_test_set_fields_with_adf_async(self, source_test_set_key: str):
    # Single call fetches EVERYTHING
    raw_issue = self.get_issue_data_by_key(source_test_set_key)
    
    # Extract base fields from same response
    result = self._extract_test_set_fields_from_raw_issue(raw_issue)
    
    # Extract ADF description from SAME response (no second call!)
    description_field = self._safe_get_field(raw_issue.fields, 'description')
    # ...
```

**Performance Impact**:
- **Before**: Copying 100 test sets = 200 API calls (100 base + 100 description)
- **After**: Copying 100 test sets = 100 API calls (1 per test set)
- **Result**: 50% reduction in API calls, lower latency, better scalability

**How to Verify**:
1. Add logging to count API calls in `get_issue_data_by_key`
2. Run the playground with a batch of test sets
3. Check logs to confirm only 1 API call per test set (not 2)

```python
# Add to JiraService.get_issue_data_by_key for debugging
def get_issue_data_by_key(self, issue_key: str):
    logger.info(f"[API CALL] Fetching issue data for {issue_key}")  # Count these!
    # ... existing code
```





### 11.2 Integration Playground: Full Copy Workflow

**File**: `qm_app/tasks/playgrounds/playground_full_copy_integration.py`

```python
"""
Integration Playground for Full Test Set Copy Workflow.

Tests the complete copy workflow including:
1. Orchestrator task dispatch
2. Job status tracking

Usage:
    Run/Debug this script directly from your IDE.
    Adjust variables in the __main__ block to configure the test run.
"""
import os
import sys
import uuid
import time
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))

import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.tasks.jira_copy_tasks import copy_test_sets_task


def simulate_full_workflow_sync(
    project_key: str = 'PROJ',
    sprint_id: str = '100',
    target_version_id: str = '10001',
    target_version_name: str = 'Sprint 25.03'
):
    """
    Simulate full workflow in sync mode.
    
    This simulates what would happen when all tasks are executed.
    """
    job_id = str(uuid.uuid4())
    
    print("=" * 60)
    print("INTEGRATION PLAYGROUND: Full Copy Workflow (Sync Mode)")
    print("=" * 60)
    print(f"\nJob ID: {job_id}")
    print(f"Project: {project_key}")
    print(f"Sprint ID: {sprint_id}")
    print(f"Target Version: {target_version_name} ({target_version_id})")
    
    # Step 1: Orchestrator Task
    print("\n" + "-" * 40)
    print("STEP 1: Run Copy Task (copy_test_sets_task)")
    print("-" * 40)
    
    target_version = {'id': target_version_id, 'name': target_version_name}
    sprint_mapping = {'source_sprint_id': sprint_id, 'target_sprint_id': sprint_id}
    criteria = {'project_key': project_key, 'sprint_id': sprint_id}
    
    try:
        result = copy_test_sets_task(
            job_id=job_id,
            target_version=target_version,
            sprint_mapping=sprint_mapping,
            criteria=criteria
        )
        print(f"Result: {result}")
    except NotImplementedError:
        print("✓ Stub called successfully (NotImplementedError expected)")
        # Simulate what would be returned
        result = {
            'job_id': job_id,
            'total_processed': 3,
            'successful_copies': 3,
            'failed_copies': 0,
            'test_set_keys': ['PROJ-100', 'PROJ-101', 'PROJ-102']
        }
        print(f"Simulated result: {result}")
    
    print("\n" + "=" * 60)
    print("INTEGRATION COMPLETE")
    print("=" * 60)
    print("\nTask complete.")
    print("Implement the actual logic and re-run to test the full workflow.")


def run_full_workflow_async(
    project_key: str = 'PROJ',
    sprint_id: str = '100',
    target_version_id: str = '10001',
    target_version_name: str = 'Sprint 25.03',
    timeout: int = 300
):
    """
    Run full workflow in async mode with Celery worker.
    
    Requires: Celery worker running with 'jira' queue.
    """
    from celery.result import AsyncResult
    
    job_id = str(uuid.uuid4())
    
    print("=" * 60)
    print("INTEGRATION PLAYGROUND: Full Copy Workflow (Async Mode)")
    print("=" * 60)
    print(f"\nJob ID: {job_id}")
    print("Make sure Celery worker is running:")
    print("  celery -A quality_management worker -Q jira -l info")
    
    target_version = {'id': target_version_id, 'name': target_version_name}
    sprint_mapping = {'source_sprint_id': sprint_id, 'target_sprint_id': sprint_id}
    criteria = {'project_key': project_key, 'sprint_id': sprint_id}
    
    print("\nDispatching copy_test_sets_task.delay()...")
    
    task = copy_test_sets_task.delay(
        job_id=job_id,
        target_version=target_version,
        sprint_mapping=sprint_mapping,
        criteria=criteria
    )
    
    print(f"Task ID: {task.id}")
    print(f"Initial Status: {task.status}")
    
    # Poll for completion
    print("\nPolling for completion...")
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        if task.ready():
            if task.successful():
                print(f"\n✓ Task completed successfully!")
                print(f"Result: {task.result}")
            else:
                print(f"\n✗ Task failed!")
                print(f"Error: {task.result}")
            break
        
        print(f"  Status: {task.status} (elapsed: {int(time.time() - start_time)}s)")
        time.sleep(2)
    else:
        print(f"\n⚠ Timeout after {timeout}s")
        print(f"Final Status: {task.status}")
    
    print("\n" + "=" * 60)


def check_job_status(job_id: str):
    """Check job status from database."""
    from qm_app.services.job_status_service import get_job_status_service
    
    print(f"\nChecking job status for: {job_id}")
    
    service = get_job_status_service()
    status = service.get_job_status(job_id)
    
    if status:
        print(f"  Status: {status.status}")
        print(f"  Progress: {status.progress_percent}%")
        print(f"  Details: {status.details}")
    else:
        print("  Job not found")


if __name__ == '__main__':
    # Configuration
    USE_ASYNC = False # Set to True to test with Celery worker
    TIMEOUT = 300
    
    # Test Data
    PROJECT_KEY = 'PROJ'
    SPRINT_ID = '100'
    TARGET_VERSION_ID = '10001'
    TARGET_VERSION_NAME = 'Sprint 25.03'
    
    # Optional: Set this to a specific Job ID to check status only
    CHECK_JOB_ID: Optional[str] = None
    
    if CHECK_JOB_ID:
        check_job_status(CHECK_JOB_ID)
    elif USE_ASYNC:
        run_full_workflow_async(
            project_key=PROJECT_KEY,
            sprint_id=SPRINT_ID,
            target_version_id=TARGET_VERSION_ID,
            target_version_name=TARGET_VERSION_NAME,
            timeout=TIMEOUT
        )
    else:
        simulate_full_workflow_sync(
            project_key=PROJECT_KEY,
            sprint_id=SPRINT_ID,
            target_version_id=TARGET_VERSION_ID,
            target_version_name=TARGET_VERSION_NAME
        )
```