#!/usr/bin/env python
"""
Clear Visual Diff Cache Script

This script clears all Visual Diff related cache to resolve data format inconsistencies.
Run this if you're experiencing "unexpected keyword argument 'mismatch_image_url'" errors.

Usage:
    python scripts/clear_visual_diff_cache.py
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from django.core.cache import cache
from qm_app.utils.logger import app_logger as logger


def clear_visual_diff_cache():
    """Clear all Visual Diff related cache keys"""
    try:
        # Get all cache keys (if Redis backend is used)
        try:
            from django.core.cache import caches
            cache_backend = caches['default']

            if hasattr(cache_backend, 'client'):
                # Redis backend
                redis_client = cache_backend.client.get_client()

                # Find all visual_diff related keys
                visual_diff_keys = []
                for key in redis_client.scan_iter(match='*visual_diff*'):
                    visual_diff_keys.append(key)

                if visual_diff_keys:
                    logger.info(f"Found {len(visual_diff_keys)} visual_diff cache keys")
                    for key in visual_diff_keys:
                        cache.delete(key.decode() if isinstance(key, bytes) else key)
                        logger.info(f"Deleted cache key: {key}")

                    logger.info(f"Successfully cleared {len(visual_diff_keys)} visual_diff cache keys")
                else:
                    logger.info("No visual_diff cache keys found")
            else:
                logger.warning("Cache backend doesn't support key scanning, using pattern delete")
                # Fallback: try to delete common patterns
                patterns = [
                    'visual_diff_result:*',
                    'visual_diff_analysis:*',
                ]
                for pattern in patterns:
                    try:
                        cache.delete_pattern(pattern)
                        logger.info(f"Deleted cache pattern: {pattern}")
                    except AttributeError:
                        logger.warning(f"Cache backend doesn't support delete_pattern: {pattern}")

        except Exception as e:
            logger.warning(f"Could not scan cache keys: {e}")
            logger.info("Attempting to clear cache entirely...")
            cache.clear()
            logger.info("Cache cleared entirely")

        return True

    except Exception as e:
        logger.error(f"Failed to clear Visual Diff cache: {e}", exc_info=True)
        return False


def main():
    """Main entry point"""
    print("=" * 80)
    print("Visual Diff Cache Cleaner")
    print("=" * 80)
    print("\nThis script will clear all Visual Diff related cache.")
    print("This helps resolve data format inconsistencies.\n")

    response = input("Do you want to continue? (yes/no): ")
    if response.lower() not in ['yes', 'y']:
        print("Aborted.")
        return

    print("\nClearing Visual Diff cache...")
    success = clear_visual_diff_cache()

    if success:
        print("\n✓ Visual Diff cache cleared successfully!")
        print("\nYou can now restart your Celery workers:")
        print("  celery -A quality_management worker --loglevel=info --concurrency=4 -Q default,aba,visual_diff")
    else:
        print("\n✗ Failed to clear Visual Diff cache. Check logs for details.")
        sys.exit(1)


if __name__ == "__main__":
    main()
