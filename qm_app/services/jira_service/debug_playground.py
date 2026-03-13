"""
Debug Playground for Jira Copy Test Set with Celery

This script provides manual real-world verification of the Jira copy test set feature with Celery integration.
It tests the complete workflow including:
1. ADF description extraction from test sets
2. Test set copying with ADF description preservation
3. Celery task execution and progress tracking

NO MOCKS - Real Jira API calls for authentic testing.

Usage:
    # Make sure to activate your Python virtual environment first:
    # source .venv/bin/activate
    
    # Run from project root:
    python qm_app/services/jira_service/debug_playground.py
"""

import asyncio
import sys
from pathlib import Path


# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.append(str(project_root))

# Initialize Django settings BEFORE importing any Django models
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()

# Now safe to import Django-dependent modules

from qm_app.services.jira_service.jira_operation_service import JiraOperationService
from qm_app.services.jira_service.jira_copy_ts import JiraCopyTestSet
from qm_app.services.jira_service.models import JiraCopyRequest


async def test_adf_description_extraction():
    """
    Test 1: Verify ADF description extraction from a test set.

    This test validates the enhanced _raw_issue_to_jira_test_set_fields method
    that extracts ADF description in the same API call as other fields.
    """
    print("\n" + "=" * 80)
    print("TEST 1: ADF Description Extraction")
    print("=" * 80)

    # Use a known test set with description
    test_set_key = "BCEN-3968"  # Replace with actual test set key from your Jira

    print(f"\n📥 Fetching test set: {test_set_key}")

    service = JiraOperationService()
    test_set_fields = await service.get_jira_test_set_fields_async_cached(test_set_key)

    if test_set_fields:
        print(f"✅ Successfully fetched test set fields")
        print(f"   - Summary: {test_set_fields.summary}")
        print(f"   - Sprint: {test_set_fields.sprint}")
        print(f"   - Assignee: {test_set_fields.assignee}")

        # Check ADF description
        if hasattr(test_set_fields, 'description_adf') and test_set_fields.description_adf:
            print(f"   - ✅ ADF Description: EXTRACTED ({len(str(test_set_fields.description_adf))} chars)")
            print(f"   - ADF Type: {test_set_fields.description_adf.get('type', 'N/A')}")
            print(f"   - ADF Version: {test_set_fields.description_adf.get('version', 'N/A')}")

            # Check plain text extraction
            if hasattr(test_set_fields, 'description_text'):
                print(f"   - Plain Text: {test_set_fields.description_text[:100]}...")
        else:
            print(f"   - ⚠️  No ADF description found (may be empty)")

        return test_set_fields
    else:
        print(f"❌ Failed to fetch test set: {test_set_key}")
        return None


async def test_single_copy_with_adf():
    """
    Test 2: Copy a single test set and verify ADF description is preserved.

    This test validates the complete copy workflow including:
    - Fetching source test set with ADF description
    - Preparing fields with ADF description
    - Creating new test set with ADF description
    """
    print("\n" + "=" * 80)
    print("TEST 2: Single Test Set Copy with ADF Description")
    print("=" * 80)

    # Configuration - Update these values for your environment
    source_test_set_key = "BCEN-3968"  # Replace with actual test set key
    target_version = {"id": "11212", "name": "26.03"}  # Replace with actual version
    sprint_mapping = {
        # "S-49-2025 (12/21 - 12/28)": 126,  # Replace with actual sprint mapping
        "None": 470
    }

    print(f"\n📋 Copy Configuration:")
    print(f"   - Source: {source_test_set_key}")
    print(f"   - Target Version: {target_version['name']}")
    print(f"   - Sprint Mapping: {sprint_mapping}")

    # Create copy request
    request = JiraCopyRequest(
        source_test_set_key=source_test_set_key,
        target_version=target_version,
        sprint_mapping=sprint_mapping
    )

    print(f"\n🔄 Starting copy operation...")

    service = JiraOperationService()
    response = await service.copy_data_async(request)

    print(f"\n📊 Copy Operation Results:")
    print(f"   - Status: {response.status.value}")
    print(f"   - New Test Set: {response.new_test_set_key}")
    print(f"   - Warnings: {len(response.warnings)}")
    print(f"   - Errors: {len(response.errors)}")

    if response.warnings:
        print(f"\n⚠️  Warnings:")
        for warning in response.warnings:
            print(f"     - {warning}")

    if response.errors:
        print(f"\n❌ Errors:")
        for error in response.errors:
            print(f"     - {error}")

    if response.is_successful():
        print(f"\n✅ Copy completed successfully!")
        print(f"   - New test set: {response.new_test_set_key}")
        print(f"   - Visit: https://strategyagile.atlassian.net/browse/{response.new_test_set_key}")

        # Verify description was copied by fetching the new test set
        print(f"\n🔍 Verifying ADF description in new test set...")
        new_fields = await service.get_jira_test_set_fields_async_cached(response.new_test_set_key)
        if new_fields and hasattr(new_fields, 'description_adf') and new_fields.description_adf:
            print(f"   - ✅ ADF Description preserved in new test set!")
        else:
            print(f"   - ⚠️  ADF Description not found in new test set")
    else:
        print(f"\n❌ Copy failed")

    return response


async def test_batch_copy_with_job_tracking():
    """
    Test 3: Copy multiple test sets using batch operation with job tracking.

    This test validates the complete workflow including:
    - Search for test sets based on criteria
    - Batch copy with job tracking
    - Progress monitoring
    """
    print("\n" + "=" * 80)
    print("TEST 3: Batch Copy with Job Tracking")
    print("=" * 80)

    # Configuration
    target_version = {"id": "15507", "name": "26.01"}
    sprint_mapping = {
        "26.01 Sprint 1": 177,
        "None": 177
    }

    # Search criteria (update for your environment)
    criteria = {
        "project": "BCIN",
        "fixVersion": "26.01",
        "issuetype": "Test Set",
        "limit": 2  # Limit for testing
    }

    print(f"\n📋 Batch Copy Configuration:")
    print(f"   - Criteria: {criteria}")
    print(f"   - Target Version: {target_version['name']}")

    # Create job record
    copy_service = JiraCopyTestSet()
    job = copy_service.create_job_record(
        ip_address="127.0.0.1",
        filter_criteria=criteria,
        sprint_mapping=sprint_mapping,
        target_release=target_version
    )

    if not job:
        print("⚠️  Job tracking disabled (running without job record)")
        job_id = "test-job-id"
    else:
        job_id = str(job.job_id)
        print(f"   - Job ID: {job_id}")

    print(f"\n🔄 Starting batch copy...")

    formatted_results, batch_result = await copy_service.copy_test_sets_with_job_tracking(
        job_id=job_id,
        target_version=target_version,
        sprint_mapping=sprint_mapping,
        criteria=criteria
    )

    print(f"\n📊 Batch Copy Results:")
    print(f"   - Total Processed: {batch_result.total_processed}")
    print(f"   - Successful: {batch_result.successful_copies}")
    print(f"   - Failed: {batch_result.failed_copies}")
    print(f"   - Test Set Keys: {batch_result.test_set_keys}")

    if batch_result.warnings:
        print(f"\n⚠️  Warnings:")
        for warning in batch_result.warnings:
            print(f"     - {warning}")

    if batch_result.errors:
        print(f"\n❌ Errors:")
        for error in batch_result.errors:
            print(f"     - {error}")

    return batch_result


async def test_celery_task_integration():
    """
    Test 4: Test Celery task integration (requires Celery worker running).

    This test validates:
    - Task dispatching
    - Progress tracking via Celery states
    - Result retrieval
    """
    print("\n" + "=" * 80)
    print("TEST 4: Celery Task Integration")
    print("=" * 80)

    try:
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task
        from celery.result import AsyncResult
    except ImportError as e:
        print(f"⚠️  Celery import failed: {e}")
        print("   Skipping Celery integration test")
        return

    # Configuration
    target_version = {"id": "15507", "name": "26.01"}
    sprint_mapping = {
        "26.01 Sprint 1": 177,
        "None": 177
    }
    criteria = {
        "project": "BCIN",
        "fixVersion": "26.01",
        "issuetype": "Test Set",
        "limit": 1
    }

    # Create job record
    copy_service = JiraCopyTestSet()
    job = copy_service.create_job_record(
        ip_address="127.0.0.1",
        filter_criteria=criteria,
        sprint_mapping=sprint_mapping,
        target_release=target_version
    )

    job_id = str(job.job_id) if job else "test-celery-job"

    print(f"\n📤 Dispatching Celery task...")
    print(f"   - Job ID: {job_id}")

    request_dict = {
        'job_id': job_id,
        'target_version': target_version,
        'sprint_mapping': sprint_mapping,
        'criteria': criteria
    }

    try:
        result = copy_test_sets_task.delay(request_dict)
        print(f"   - Task ID: {result.id}")
        print(f"\n⏳ Waiting for task completion...")

        # Poll for result (with timeout)
        try:
            task_result = result.get(timeout=300)  # 5 minutes timeout
            print(f"\n✅ Task completed successfully!")
            print(f"   - Total Processed: {task_result.get('total_processed', 0)}")
            print(f"   - Successful: {task_result.get('successful_copies', 0)}")
            print(f"   - Failed: {task_result.get('failed_copies', 0)}")
        except Exception as e:
            print(f"\n❌ Task failed or timed out: {e}")

            # Check task state
            task_info = AsyncResult(result.id)
            print(f"   - State: {task_info.state}")
            if task_info.info:
                print(f"   - Info: {task_info.info}")

    except Exception as e:
        print(f"\n❌ Error dispatching task: {e}")
        print("   Make sure Celery worker is running:")
        print("   celery -A quality_management worker --loglevel=info")


async def main():
    """
    Main entry point for the debug playground.
    Runs all tests in sequence.
    """
    print("\n")
    print("=" * 80)
    print("🚀 JIRA COPY TEST SET - DEBUG PLAYGROUND")
    print("=" * 80)
    print("\nThis playground tests the Jira copy test set feature with Celery integration.")
    print("It includes:")
    print("  1. ADF description extraction")
    print("  2. Single test set copy with ADF")
    print("  3. Batch copy with job tracking")
    print("  4. Celery task integration (optional)")
    print("\nNOTE: This uses REAL Jira API calls - NO MOCKS!")
    print("=" * 80)

    try:
        # Test 1: ADF Description Extraction
        await test_adf_description_extraction()
        #
        # Test 2: Single Copy with ADF
        # Uncomment to test (will create a real test set):
        await test_single_copy_with_adf()

        # Test 3: Batch Copy with Job Tracking
        # Uncomment to test (will create real test sets):
        # await test_batch_copy_with_job_tracking()

        # Test 4: Celery Task Integration
        # Uncomment to test (requires Celery worker):
        # await test_celery_task_integration()

        print("\n" + "=" * 80)
        print("✅ DEBUG PLAYGROUND COMPLETED")
        print("=" * 80 + "\n")

    except Exception as e:
        print(f"\n❌ Error in debug playground: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
