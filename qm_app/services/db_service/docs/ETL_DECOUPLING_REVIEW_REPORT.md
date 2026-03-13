# ETL Decoupling Design Review Report

## 1. Refactor Summary
The design outlined in `ETL_DECOUPLING_TDD_PLAN.md` effectively adheres to principles of modularity and DRY (Don't Repeat Yourself).

*   **Logic Extraction**:
    *   **SQL Refactoring**: The extraction of shared logic into `etl_utility.sql` (specifically the creation of `TEMP_Test_GRP`) is a strong design choice. It eliminates the duplication found in the legacy monolithic procedure (lines 14-29 and 142-157).
    *   **Service Layer**: The `EtlStoredProcService` effectively separates the "Strategy" for execution (Legacy vs. New) and encapsulates the complexity of loading SQL files.
*   **Simplification**:
    *   Splitting the 300+ line stored procedure into focused files (`etl_build_summary.sql`, `etl_test_results.sql`) significantly improves maintainability and readability.
    *   The `models/etl_models.py` clarification ensures data structures are well-defined and typed, avoiding "primitive obsession" (passing raw dicts/strings around).

## 2. Risk Report
*   **Performance Analysis**:
    *   **Long-Running Tasks**: The ETL process is acknowledged as long-running (minutes). The decision to offload this to Celery with a dedicated queue (`aba`) and generous timeouts (Soft: 15m, Hard: 20m) is correct and necessary to prevent blocking the main web server.
    *   **Async Overhead**: The overhead of Celery is negligible compared to the ETL execution time.
*   **Resource Management**:
    *   **Database Connections**: The plan mentions `SqlServerConn`. **Critical:** Ensure that the implementation uses the context manager pattern (`with SqlServerConn() as conn:`) to guarantee connection closure, especially in the event of SQL errors or timeouts. The TDD plan stubs reference `self.db_conn`, which implies a persistent connection in the class instance; ensuring `__exit__` or explicit close logic is vital.
*   **Security**:
    *   **SQL Injection**: Since SQL is loaded from static files on disk (`_load_sql_file`), the risk of injection is minimal, provided no user input is directly concatenated into these SQL strings.

## 3. Test Verification
The TDD Plan includes a robust testing strategy:
*   **Coverage**:
    *   **Unit Tests**: effectively cover the file loading, model serialization, and service logic switching.
    *   **Integration Tests**: `TestEtlApiDecoupling` covers the API surface well.
*   **Scenarios**:
    *   **Happy Path**: Both New and Legacy modes are covered.
    *   **Edge Cases**: Invalid modes, missing files, and timeouts are addressed.
*   **Gaps Identified**:
    *   **Partial Failures**: While `test_partial_failure_handling` is defined, the *retry* strategy for a partial failure (e.g., Part 1 succeeded, Part 2 failed) is not explicitly detailed. Should the user be able to retry *just* Part 2? The current plan supports `part='results'`, so this is implicitly handled, but explicit test cases for "Resume/Retry" flows would be beneficial.

## 4. Debug Guide & Playground
The "Sandbox" requirement from the `test-review` workflow was found missing in the original plan. Below is the design for a `debug_playground.py` to facilitate manual debugging and verification.

### Proposed File: `qm_app/services/db_service/debug_playground.py`

```python
"""
Debug Playground for ETL Decoupling
Run this script to manually trigger ETL parts and inspect results without going through the API/Celery.
Usage: python qm_app/services/db_service/debug_playground.py
"""
import os
import sys
import django
from pprint import pprint

# Setup Django Environment
sys.path.append(os.path.join(os.path.dirname(__file__), '../../../../'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.db_service.etl_service import EtlStoredProcService
from qm_app.services.db_service.models import EtlExecutionMode, EtlPart

def run_debug_session():
    print("--- Starting ETL Debug Session ---")
    service = EtlStoredProcService()

    # 1. Test SQL Loading
    print("\n[1] Check SQL Loading...")
    try:
        sql = service._load_sql_file('etl_utility.sql')
        print(f"✓ etl_utility.sql loaded ({len(sql)} chars)")
    except Exception as e:
        print(f"✗ Failed to load SQL: {e}")
        return

    # 2. Execute Utility Only (if possible, or via internal method)
    # This assumes _execute_utility_sql is accessible or we test via part execution
    
    # 3. Dry Run / Execution (New Mode - Build Summary)
    print("\n[2] Executing Part 1: Build Summary (New Mode)...")
    try:
        # Mocking progress callback for visual feedback
        def print_progress(update):
            print(f"   >> Progress: {update.stage.value} - {update.progress_percent}% - {update.message}")

        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            part=EtlPart.BUILD_SUMMARY,
            progress_callback=print_progress
        )
        
        print("\nResult:")
        pprint(result.to_dict())
        
        if not result.success:
             print(f"Error: {result.error_message}")

    except Exception as e:
        print(f"✗ Execution Exception: {e}")

if __name__ == '__main__':
    run_debug_session()
```
