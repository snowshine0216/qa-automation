# API Implementation Review Findings

## 1. Refactor Summary
*   **Extract Shared Result Storage:** The proposed `JiraResultStorageService` (Section 6.2) appears to duplicate logic likely present in the GitHub service (`result_storage_service.py`).
    *   *Recommendation:* Refactor this into a generic `SharedResultStorageService` located in `qm_app/services/storage/` that can be configured for different buckets/TTLs.
*   **Shared API Utilities:** The helper functions `_map_celery_state` and `_build_progress_response` (Section 6.1) are generic and likely needed by other async API endpoints.
    *   *Recommendation:* Move these to `qm_app.utils.api_utils` to strictly follow DRY principles.
*   **Configuration Reuse:** `JiraActivityAPIConfig` and `JiraResultStorageConfig` are well structured but check if `ResultStorageConfig` can be shared globally if the storage service is unified.

## 2. Risk Report
*   **Memory Spike on Serialization:** In `store_result_if_large`, `json.dumps(result_dict)` is called to verify the size. This loads the entire result object into memory as a string.
    *   *Risk:* Moderate. If `MAX_USER_COUNT` (50) is respected, this should be fine. However, if individual user activity summaries are unexpectedly large (e.g., massive JQL results), this could cause a memory spike on the worker.
    *   *Mitigation:* Ensure `MAX_USER_COUNT` is strictly enforced (which it is in the serializer).
*   **Polling Rate Limiting:** The TDD plan explicitly states "Rate Limiting: None".
    *   *Risk:* Low/Medium. Aggressive polling by clients can hammer the Redis/RabbitMQ broker.
    *   *Mitigation:* Review if `Django Ratelimit` or similar simple throttling should be applied to the `GET` endpoint.

## 3. Test Verification
*   **Path Coverage:** The TDD plan covers Happy Path, Negative Path (Validation), and Edge Cases (Timeouts, Storage Failures) comprehensively.
    *   *Confirmed:* Serializer validation logic (`end_time < start_time`, `MAX_USER_COUNT`) is well tested.
    *   *Confirmed:* View responses for all Celery states (`PENDING`, `STARTED`, `FAILURE`, `TIMEOUT`) are covered.
*   **Missing Tests:**
    *   Unit tests for `_map_celery_state` and `_build_progress_response` are implicitly covered by view tests but should probably be tested in isolation if moved to utilities.

## 4. Debug Guide
The TDD plan is missing a "Sandbox" or Playground file.

**Action Required:** Create a `debug_playground.py` to manually verify the flow.

**Path:** `qm_app/services/jira_service/docs/jira_activity_summary/debug_playground.py`

**Content Proposal:**
```python
"""
Debug Playground for Jira Activity Summary API.
Run this script to manually test the task execution and result storage flow without HTTP layer.
"""
import os
import sys
import django
from datetime import datetime, timedelta

# Setup Django environment
sys.path.append('/path/to/project_root')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.tasks.jira_activity_tasks import summarize_jira_activity_task
from qm_app.services.jira_service.jira_result_storage_service import JiraResultStorageService

def run_playground():
    print("--- Starting Playground ---")
    
    # 1. Mock Request
    request_dict = {
        'start_time': (datetime.utcnow() - timedelta(days=7)).isoformat(),
        'end_time': datetime.utcnow().isoformat(),
        'user_list': ['test_user@example.com'],
        'timeout_per_user': 10
    }
    
    print(f"Request: {request_dict}")
    
    # 2. Run Task Synchronously (if possible) or trigger async
    print("\n--- Triggering Task ---")
    # Note: executing function directly for debug instead of .delay() to see immediate output
    try:
        result = summarize_jira_activity_task(request_dict)
        print("\n--- Task Result Success ---")
        print(f"Keys: {result.keys()}")
    except Exception as e:
        print(f"\n--- Task Failed ---")
        print(e)

    # 3. Test Storage Logic
    print("\n--- Testing Storage Logic ---")
    storage = JiraResultStorageService()
    dummy_large_result = {"data": "x" * (513 * 1024)} # > 512KB
    
    stored_ref = storage.store_result_if_large("debug-task-id", dummy_large_result)
    print(f"Stored Reference: {stored_ref}")
    
    if not stored_ref.result_inline:
        print("Result stored in MinIO as expected.")
    else:
        print("WARNING: Result was inline, check size threshold.")

if __name__ == "__main__":
    run_playground()
```
