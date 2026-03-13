#!/usr/bin/env python
"""
Clear Corrupted Celery Task Metadata from Redis

This script cleans up corrupted task metadata that causes:
"ValueError: Exception information must include the exception type"

Run this script when you see Celery errors about corrupted exception metadata.

Usage:
    python scripts/clear_corrupted_celery_tasks.py
"""

import os
import sys
import django

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from celery.result import AsyncResult
from django.conf import settings
import redis


def clear_corrupted_tasks():
    """Clear all corrupted task metadata from Redis"""

    print("Connecting to Redis...")

    # Connect to Redis
    redis_url = settings.CELERY_RESULT_BACKEND
    r = redis.from_url(redis_url)

    print(f"Connected to Redis: {redis_url}")

    # Get all celery task keys
    pattern = "celery-task-meta-*"
    keys = list(r.scan_iter(match=pattern))

    print(f"Found {len(keys)} task metadata keys")

    if not keys:
        print("No task metadata found in Redis")
        return

    # Check each task for corruption
    corrupted_count = 0
    cleared_count = 0

    for key in keys:
        try:
            # Extract task ID from key
            task_id = key.decode('utf-8').replace('celery-task-meta-', '')

            # Try to load the task result
            task = AsyncResult(task_id)

            try:
                # Try to access state - this will fail if corrupted
                _ = task.state
                # If we get here, task is OK

            except (ValueError, KeyError) as e:
                # Task is corrupted
                corrupted_count += 1
                print(f"  [CORRUPTED] {task_id}: {e}")

                # Clean it up
                try:
                    task.forget()
                    cleared_count += 1
                    print("    → Cleared")
                except Exception as cleanup_err:
                    print(f"    → Failed to clear: {cleanup_err}")

        except Exception as e:
            print(f"  [ERROR] Failed to check {key}: {e}")

    separator = "=" * 60
    print(f"\n{separator}")
    print("Summary:")
    print(f"  Total tasks checked: {len(keys)}")
    print(f"  Corrupted tasks found: {corrupted_count}")
    print(f"  Successfully cleared: {cleared_count}")
    print(f"  Failed to clear: {corrupted_count - cleared_count}")
    print(separator)


if __name__ == '__main__':
    print("Celery Task Cleanup Utility")
    print("=" * 60)

    try:
        clear_corrupted_tasks()
        print("\n✅ Cleanup completed successfully!")

    except KeyboardInterrupt:
        print("\n\n⚠️  Cleanup interrupted by user")
        sys.exit(1)

    except Exception as e:
        print(f"\n\n❌ Cleanup failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
