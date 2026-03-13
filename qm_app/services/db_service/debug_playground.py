"""
Debug Playground for ETL Decoupling
Run this script to manually trigger ETL parts and inspect results without going through the API/Celery.
Usage: python qm_app/services/db_service/debug_playground.py
"""
import os
import sys
from pprint import pprint

# Setup Django Environment
# Assuming this script is located at qm_app/services/db_service/debug_playground.py
# We need to add the project root to sys.path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../../'))
sys.path.append(project_root)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

from qm_app.services.db_service.etl_service import EtlStoredProcService
# Note: EtlExecutionMode/EtlPart will be available once the TDD plan is implemented.
# For now, we import them or mock them if they don't exist yet to make this file 'ready'
try:
    from qm_app.services.db_service.models import EtlExecutionMode, EtlPart
except ImportError:
    print("Warning: Models EtlExecutionMode/EtlPart not found. Ensure TDD implementation is complete.")
    # Mock for pre-implementation testing

    class EtlExecutionMode:
        NEW = 'new'
        LEGACY = 'legacy'

    class EtlPart:
        ALL = 'all'
        BUILD_SUMMARY = 'build'
        TEST_RESULTS = 'results'


def run_debug_session():
    print("--- Starting ETL Debug Session ---")

    # Initialize Service
    try:
        service = EtlStoredProcService()
        print("✓ Service initialized")
    except Exception as e:
        print(f"✗ Failed to initialize service: {e}")
        return

    # 1. Test Connection Health
    print("\n[1] Checking Connection Health...")
    health = service.check_connection_health()
    pprint(health)
    if not health.get('healthy'):
        print("✗ Connection unhealthy, aborting.")
        return

    # 2. Test SQL Loading (only works if implementation adheres to plan)
    print("\n[2] Check SQL Loading (Internal Method)...")
    if hasattr(service, '_load_sql_file'):
        try:
            sql = service._load_sql_file('etl_utility.sql')
            print(f"✓ etl_utility.sql loaded ({len(sql)} chars)")
        except Exception as e:
            print(f"✗ Failed to load SQL: {e}")
            print("  (This is expected if SQL files haven't been created yet)")
    else:
        print("! _load_sql_file method not implemented yet.")

    # 3. Dry Run / Execution
    print("\n[3] Executing ETL (New Mode - Build Summary)...")
    try:
        # Mocking progress callback for visual feedback
        def print_progress(update):
            # Handle both object and dict updates depending on implementation stage
            if hasattr(update, 'stage'):
                print(f"   >> Progress: {update.stage.value} - {update.progress_percent:.1f}% - {update.message}")
            else:
                print(f"   >> Progress: {update}")

        # Check if execute_etl_procedure accepts mode/part yet (it might not in current version)
        import inspect
        sig = inspect.signature(service.execute_etl_procedure)
        if 'mode' in sig.parameters:
            print("  > Calling with mode='new', part='build'...")
            result = service.execute_etl_procedure(
                mode=EtlExecutionMode.NEW,
                part=EtlPart.BUILD_SUMMARY,
                progress_callback=print_progress
            )
        else:
            print("  ! execute_etl_procedure signature does not support 'mode' yet.")
            print("  > Calling legacy execute_etl_procedure()...")
            result = service.execute_etl_procedure()

        print("\nResult:")
        if hasattr(result, 'to_dict'):
            pprint(result.to_dict())
        else:
            pprint(result)

        if hasattr(result, 'success') and not result.success:
            # handle error msg access safely
            msg = getattr(result, 'error_message', 'Unknown error')
            print(f"Error: {msg}")

    except Exception as e:
        print(f"✗ Execution Exception: {e}")


if __name__ == '__main__':
    run_debug_session()
