"""
Debug Playground for GitHub Activity Summary API

Run with: python -m qm_app.services.github_service.tests.debug_github_activity_api

This allows stepping through the code with a debugger.
Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 10
"""

import os
import sys
from pathlib import Path

# Django setup
sys.path.append(str(Path(__file__).resolve().parents[4]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

from datetime import datetime, timedelta
from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService
)
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubActivitySummaryRequest,
    GitHubSummaryProgressUpdate
)
from qm_app.services.github_service.models.llm_summarization_models import (
    SummarizationProgress
)


def progress_callback(progress: SummarizationProgress) -> None:
    """Simple CLI progress display."""
    # Also test the conversion to GitHubSummaryProgressUpdate
    update = GitHubSummaryProgressUpdate.from_summarization_progress(progress)
    print(
        f"[{update.stage.value}] "
        f"{update.progress_percent:.0f}% - "
        f"{update.message}"
    )


def test_service_directly():
    """Test the service directly without Celery."""
    print("\n" + "=" * 60)
    print("Testing GitHubActivitySummaryService directly")
    print("=" * 60)

    # Create service
    service = GitHubActivitySummaryService()

    # Create request with sample data
    request = GitHubActivitySummaryRequest(
        start_time=datetime.now() - timedelta(days=7),
        end_time=datetime.now(),
        user_list=['xuyin_mstr'],  # Replace with test user
        timezone='UTC'
    )

    print(f"\nRequest: {request.to_dict()}")
    print("\nStarting activity summary...")

    # Execute synchronously with progress callback
    response = service.summarize_activity(request, progress_callback)

    print("\n" + "=" * 60)
    print("Response:")
    print("=" * 60)
    print(response.to_json())


def test_celery_task():
    """Test the Celery task (runs synchronously)."""
    print("\n" + "=" * 60)
    print("Testing Celery Task (sync mode)")
    print("=" * 60)

    from qm_app.tasks.github_activity_tasks import (
        summarize_github_activity_task,
        _parse_github_request
    )

    # Test request parsing
    request_dict = {
        'start_time': (datetime.now() - timedelta(days=7)).isoformat(),
        'end_time': datetime.now().isoformat(),
        'user_list': ['xuyin_mstr'],
        'timezone': 'UTC'
    }

    print(f"\nParsing request: {request_dict}")
    parsed = _parse_github_request(request_dict)
    print(f"Parsed: {parsed.to_dict()}")


def test_progress_models():
    """Test progress models and state mapping."""
    print("\n" + "=" * 60)
    print("Testing Progress Models")
    print("=" * 60)

    from qm_app.core.models.progress import ProgressStage, ProgressUpdate
    from qm_app.services.github_service.models.llm_summarization_models import (
        SummarizationStage
    )

    # Test basic progress update
    update = GitHubSummaryProgressUpdate.started(total_users=5)
    print(f"\nStarted update: {update.to_dict()}")
    print(f"Celery state: {update.to_celery_state()}")

    # Test from_summarization_progress
    progress = SummarizationProgress(
        stage=SummarizationStage.FETCHING_ACTIVITY,
        current_user='test_user',
        current_user_index=2,
        total_users=5,
        percent_complete=40.0,
        message='Fetching activity for test_user'
    )
    update = GitHubSummaryProgressUpdate.from_summarization_progress(progress)
    print(f"\nConverted update: {update.to_dict()}")
    print(f"Celery state: {update.to_celery_state()}")

    # Test timeout
    update = GitHubSummaryProgressUpdate.timeout(['user1', 'user2'])
    print(f"\nTimeout update: {update.to_dict()}")
    print(f"Celery state: {update.to_celery_state()}")


def main():
    """Debug entry point."""
    import argparse

    parser = argparse.ArgumentParser(description='Debug GitHub Activity Summary API')
    parser.add_argument(
        '--mode',
        choices=['service', 'task', 'models', 'all'],
        default='models',
        help='What to test (default: models)'
    )
    args = parser.parse_args()

    if args.mode in ['models', 'all']:
        test_progress_models()

    if args.mode in ['task', 'all']:
        test_celery_task()

    if args.mode in ['service', 'all']:
        test_service_directly()


if __name__ == "__main__":
    main()
