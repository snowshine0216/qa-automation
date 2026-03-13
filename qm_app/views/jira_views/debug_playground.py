"""
Debug Playground for Jira Job Views - Celery Integration

Manual testing and debugging script for the Celery-based job processing.
Use this to verify the integration works correctly in a real environment.

Usage:
    1. Start Celery worker:
       celery -A quality_management worker -l info

    2. Run this script:
       python qm_app/views/jira_views/debug_playground.py

    3. Follow the interactive prompts

Design Reference:
    - qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md
"""

import os
import sys
import django
import time
import json
from uuid import uuid4

# Setup Django environment
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.models.jira_models import JiraJobStatus
from qm_app.tasks.jira_copy_tasks import copy_test_sets_task, JIRA_COPY_STATE_MAPPING
from qm_app.serializers.jira_serializers import JiraCopyTestSetRequestSerializer
from celery.result import AsyncResult
from qm_app.utils.api_utils import build_task_response


def print_banner(text):
    """Print a formatted banner."""
    print("\n" + "=" * 80)
    print(f"  {text}")
    print("=" * 80 + "\n")


def create_test_job():
    """Create a test job in pending_confirmation status."""
    print_banner("Creating Test Job")

    job = JiraJobStatus.objects.create(
        ip_address='127.0.0.1',
        status='pending_confirmation',
        filter_criteria={
            'project': 'PLAYGROUND',
            'sprint': 'Debug Sprint'
        },
        sprint_mapping={
            'Debug Sprint': 999
        },
        target_release={
            'id': 100,
            'name': 'Debug Release 1.0'
        }
    )

    print(f"✅ Created job: {job.job_id}")
    print(f"   Status: {job.status}")
    print(f"   Filter: {json.dumps(job.filter_criteria, indent=2)}")

    return job


def validate_with_serializer(job):
    """Validate job data using the serializer."""
    print_banner("Validating Job Data")

    payload = {
        'filter_criteria': job.filter_criteria,
        'sprint_mapping': job.sprint_mapping,
        'target_release': job.target_release
    }

    serializer = JiraCopyTestSetRequestSerializer(data=payload)

    if serializer.is_valid():
        print("✅ Serializer validation PASSED")
        print(f"   Validated data:")
        print(f"   {json.dumps(serializer.validated_data, indent=2)}")
        return True
    else:
        print("❌ Serializer validation FAILED")
        print(f"   Errors: {serializer.errors}")
        return False


def dispatch_celery_task(job):
    """Dispatch the Celery task for the job."""
    print_banner("Dispatching Celery Task")

    task_payload = {
        'job_id': str(job.job_id),
        'target_version': job.target_release,
        'sprint_mapping': job.sprint_mapping,
        'criteria': job.filter_criteria
    }

    print(f"📤 Dispatching task with payload:")
    print(f"   {json.dumps(task_payload, indent=2)}")

    try:
        task = copy_test_sets_task.delay(task_payload)

        # Update job
        job.status = 'queued'
        job.task_id = task.id
        job.save()

        print(f"✅ Task dispatched successfully")
        print(f"   Task ID: {task.id}")
        print(f"   Job status updated to: {job.status}")

        return task.id

    except Exception as e:
        print(f"❌ Failed to dispatch task: {e}")
        return None


def poll_task_status(task_id, job_id, max_polls=20, interval=2):
    """
    Poll task status until completion or max_polls reached.

    Args:
        task_id: Celery task ID
        job_id: Job UUID
        max_polls: Maximum number of poll attempts
        interval: Seconds between polls
    """
    print_banner("Polling Task Status")

    for i in range(max_polls):
        print(f"\n📊 Poll #{i + 1}/{max_polls} (waiting {interval}s)...")
        time.sleep(interval)

        try:
            # Use AsyncResult to check task status
            result = AsyncResult(task_id)

            # Build response using shared utils
            response = build_task_response(
                task_id=task_id,
                state=result.state,
                info=result.info,
                result=result.result if result.state == 'SUCCESS' else None,
                success=result.state not in ['FAILURE', 'TIMEOUT'],
                custom_state_mappings=JIRA_COPY_STATE_MAPPING
            )

            # Add copy-specific progress fields
            if result.state in ['STARTED', 'SEARCHING', 'COPYING', 'PROGRESS'] and result.info:
                if isinstance(result.info, dict):
                    if 'progress' not in response:
                        response['progress'] = {}
                    response['progress']['stage'] = result.info.get('stage')
                    response['progress']['copied_count'] = result.info.get('copied_count')
                    response['progress']['total_count'] = result.info.get('total_count')

            # Print status
            print(f"   Status: {response['status']}")

            if 'progress' in response:
                prog = response['progress']
                print(f"   Progress: {prog.get('percent', 0):.1f}%")
                if 'stage' in prog:
                    print(f"   Stage: {prog['stage']}")
                if 'message' in prog:
                    print(f"   Message: {prog['message']}")
                if 'copied_count' in prog and prog['copied_count'] is not None:
                    print(f"   Copied: {prog['copied_count']}/{prog.get('total_count', '?')}")

            # Check if complete
            if result.state in ['SUCCESS', 'FAILURE']:
                print(f"\n✅ Task completed with state: {result.state}")

                if result.state == 'SUCCESS':
                    print(f"\n📋 Final Result:")
                    print(f"   {json.dumps(response.get('result', {}), indent=2)}")
                else:
                    print(f"\n❌ Task failed:")
                    print(f"   Error: {response.get('error', 'Unknown error')}")

                break

        except Exception as e:
            print(f"❌ Error polling task: {e}")
            import traceback
            traceback.print_exc()

    # Check final job status from database
    print_banner("Final Job Status from Database")
    job = JiraJobStatus.objects.get(job_id=job_id)
    print(f"   Job ID: {job.job_id}")
    print(f"   Status: {job.status}")
    print(f"   Task ID: {job.task_id}")
    print(f"   Progress: {job.progress_percentage}%")
    print(f"   Processed: {job.processed_items_num}/{job.total_items_num}")
    print(f"   Successful: {job.successful_items_num}")
    print(f"   Failed: {job.failed_items_num}")


def cleanup_test_job(job_id):
    """Clean up the test job."""
    print_banner("Cleanup")

    try:
        job = JiraJobStatus.objects.get(job_id=job_id)
        job.delete()
        print(f"✅ Deleted test job: {job_id}")
    except Exception as e:
        print(f"⚠️  Could not delete job: {e}")


def main():
    """Main debug workflow."""
    print_banner("Jira Job Views - Celery Integration Debug Playground")

    # Step 1: Create test job
    job = create_test_job()

    # Step 2: Validate with serializer
    if not validate_with_serializer(job):
        print("\n❌ Aborting due to validation failure")
        cleanup_test_job(job.job_id)
        return

    # Step 3: Dispatch Celery task
    task_id = dispatch_celery_task(job)
    if not task_id:
        print("\n❌ Aborting due to task dispatch failure")
        cleanup_test_job(job.job_id)
        return

    # Step 4: Poll task status
    try:
        poll_task_status(task_id, job.job_id, max_polls=30, interval=2)
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")

    # Step 5: Cleanup
    response = input("\n🗑️  Delete test job? (y/n): ")
    if response.lower() == 'y':
        cleanup_test_job(job.job_id)
    else:
        print(f"   Job {job.job_id} retained for inspection")

    print_banner("Debug Session Complete")


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
