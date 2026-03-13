# Review Results: Jira Job Views Celery Integration TDD Design

## 1. Refactor Summary (Logic & Maintainability)

The design provides a solid plan for migrating from threading to Celery. The separation of concerns is clear, and the use of existing `api_utils` ensures consistency.

### Observations & Recommendations

- **View Naming & Strategy**: The design introduces `JiraJobConfirmCeleryView` (`3.2.1`).
  - _Critique_: Adding a separate "Celery" view class might lead to code duplication or route confusion if the old one remains.
  - **Recommendation**: Instead of creating a new class, **refactor the existing `JiraJobConfirmView`** to use the Celery logic. Use a feature flag if gradual rollout is needed, otherwise replace the implementation to keep the API surface clean.
- **Serializer Usage**: A new `JiraCopyTestSetRequestSerializer` is defined (`3.1`) but the View implementation (`3.2.1`) constructs the `request_dict` manually from the `job` model data without explicitly using this serializer for validation before dispatch.
  - **Recommendation**: Use the serializer in the View to validate the `request_dict` payload _before_ passing it to `copy_test_sets_task.delay()`. This ensures invalid data doesn't reach the worker.
- **Deprecation**: The plan to deprecate `_build_copy_progress` in favor of `api_utils` is clean and aligned with DRY principles.

## 2. Risk Report (Performance & Scalability)

### Critical

- **Zombie Jobs (State Desynchronization)**:
  - _Issue_: If a Celery worker dies (OOM, hard crash) while a task is running, the `AsyncResult` state might be lost (depending on backend) or never updated to 'FAILURE'. The `JiraJobStatus` in the DB will remain `running` forever.
  - **Mitigation**: Implement a "Timeout" or "Staleness" check. When polling, if the task has been running for >X time with no status update, double-check or mark as failed. Alternatively, rely on Celery's `acks_late` and retry mechanisms, but ensuring the DB reflects the final failure is crucial.

### Build/Polish

- **Polling Overhead**: The `JiraJobPollingCeleryView` hits the Database (`JiraJobStatus.objects.get`) _every time_ it is polled.
  - _Mitigation_: For high-frequency polling, consider returning the Celery `AsyncResult` status directly if `task_id` is provided in the URL, minimizing DB hits. However, checking strict ownership via the DB is safer.
- **Race Condition**: There is a tiny window between `task = copy_test_sets_task.delay()` and `job.save()` where the task ID is not yet in the DB. If the tasks finishes _extremely_ fast (or fails immediately), the poll might miss it. This is generally handled well by Celery's result persistence, but logical ordering is correct.

## 3. Test Verification

### Coverage Analysis

- **Happy Path**: Tests for `confirm_job` and `poll_status` are well defined.
- **Negative Path**: Handling of 404s, invalid states, and cancel requests is covered.
- **Integration Gap**: The current test design relies heavily on mocking `copy_test_sets_task`.
  - **Recommendation**: Add an integration test using `CELERY_TASK_ALWAYS_EAGER=True` (or `celery_worker` fixture) to verify that the **View -> Task -> Service** chain actually executes without argument mismatch errors. Mocking the boundary hides signature incompatibilities.

### Test Scenarios

| Scenario             | Status | Note                                                                                             |
| :------------------- | :----- | :----------------------------------------------------------------------------------------------- |
| Submit Job           | ✅     | Covered in previous design/code                                                                  |
| Confirm Job (Celery) | ✅     | Fully Mocked                                                                                     |
| Poll Progress        | ✅     | Checks AsyncResult mapping                                                                       |
| Cancel Job           | ✅     | Checks Revocation                                                                                |
| **Worker Failure**   | ⚠️     | **Missing**: Test case mimicking an `AsyncResult` returning generic failure or connection error. |

## 4. Debug Guide

The design is missing a dedicated "Sandbox" for interactive debugging as required by Phase 3.

### Debug Playground (`debug_playground.py`)

Create a file `qm_app/views/jira_views/debug_playground.py` to manually trigger the flow without the full server:

```python
import os
import django
import sys

# Setup Django source
sys.path.append('.../qanalyst')
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from qm_app.tasks.jira_copy_tasks import copy_test_sets_task
from celery.result import AsyncResult
import time

def simulate_job_flow():
    print("--- Simulating Job Flow ---")

    # 1. Hardware payload
    payload = {
        'job_id': 'debug-uuid-123',
        'target_version': {'name': 'Debug Release'},
        'sprint_mapping': {'Sprint A': 1},
        'criteria': {'project': 'TEST'}
    }

    # 2. Dispatch
    print(f"Dispatching with payload: {payload}")
    # Note: Requires Redis to be running for async execution
    task = copy_test_sets_task.delay(payload)
    print(f"Task ID: {task.id}")

    # 3. Poll
    for _ in range(5):
        res = AsyncResult(task.id)
        print(f"State: {res.state}, Info: {res.info}")
        if res.state in ['SUCCESS', 'FAILURE']:
            break
        time.sleep(1)

if __name__ == '__main__':
    try:
        simulate_job_flow()
    except Exception as e:
        print(f"Error: {e}")
```
