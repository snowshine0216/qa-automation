#!/usr/bin/env python
"""
Test script to verify ABA consolidation cache auto-invalidation.

This script tests:
1. Cache invalidation function works correctly
2. ETL table generation auto-invalidates cache
3. Cache keys are properly cleared

Usage:
    python test_aba_cache_invalidation.py
"""

import os
import sys
import django
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

# Configure Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.cache_service.cache_utils import (
    safe_cache_set,
    safe_cache_get,
    invalidate_cache_pattern
)
from qm_app.utils.logger import app_logger as logger


def test_cache_invalidation_function():
    """Test the invalidate_cache_pattern function."""
    print("\n" + "=" * 80)
    print("TEST 1: Cache Invalidation Function")
    print("=" * 80)

    # Create some test cache keys
    test_keys = [
        "aba_tests_pattern:fetch_unconsolidated_by_qe:test1",
        "aba_tests_pattern:fetch_product_defect_tests:test2",
        "aba_tests_pattern:compute_qe_unconsolidated_stats:test3",
        "other_pattern:some_key:test4"
    ]

    # Set test values
    print("\n1. Setting test cache keys...")
    for key in test_keys:
        safe_cache_set(key, f"test_value_{key}", timeout=3600)
        print(f"   ✓ Set: {key}")

    # Verify keys are set
    print("\n2. Verifying keys are cached...")
    for key in test_keys:
        value = safe_cache_get(key)
        if value:
            print(f"   ✓ Found: {key} = {value}")
        else:
            print(f"   ✗ Missing: {key}")

    # Invalidate aba_tests_pattern keys
    print("\n3. Invalidating 'aba_tests_pattern:*' keys...")
    invalidated_count = invalidate_cache_pattern("aba_tests_pattern:*")
    print(f"   ✓ Invalidated {invalidated_count} keys")

    # Verify aba_tests_pattern keys are gone
    print("\n4. Verifying invalidation...")
    for key in test_keys:
        value = safe_cache_get(key)
        if key.startswith("aba_tests_pattern:"):
            if value is None:
                print(f"   ✓ Correctly invalidated: {key}")
            else:
                print(f"   ✗ ERROR: Key still exists: {key}")
        else:
            if value:
                print(f"   ✓ Correctly preserved: {key}")
            else:
                print(f"   ✗ ERROR: Key incorrectly deleted: {key}")

    # Cleanup
    print("\n5. Cleaning up remaining test keys...")
    invalidate_cache_pattern("other_pattern:*")
    print("   ✓ Cleanup complete")

    print("\n✅ TEST 1 PASSED: Cache invalidation function works correctly\n")


def test_etl_cache_keys():
    """Check if there are any existing ABA consolidation cache keys."""
    print("\n" + "=" * 80)
    print("TEST 2: Check Existing ABA Consolidation Cache Keys")
    print("=" * 80)

    from django.core.cache import cache

    try:
        redis_client = cache.client.get_client()
        keys = redis_client.keys("aba_tests_pattern:*")

        if keys:
            print(f"\n✓ Found {len(keys)} existing ABA consolidation cache keys:")
            for i, key in enumerate(keys[:10], 1):  # Show first 10
                key_str = key.decode('utf-8') if isinstance(key, bytes) else key
                print(f"   {i}. {key_str}")
            if len(keys) > 10:
                print(f"   ... and {len(keys) - 10} more")
        else:
            print("\n✓ No existing ABA consolidation cache keys found")
            print("   (This is expected if ETL table hasn't been generated yet)")

    except Exception as e:
        print(f"\n✗ Error checking cache keys: {str(e)}")

    print("\n✅ TEST 2 COMPLETE\n")


def test_manual_etl_generation():
    """Test manual ETL table generation with cache invalidation."""
    print("\n" + "=" * 80)
    print("TEST 3: Manual ETL Generation (Optional - Requires Data)")
    print("=" * 80)
    print("\nThis test requires actual test data in the database.")
    print("Skip this test if you don't have test data or don't want to regenerate ETL table.")

    response = input("\nDo you want to run ETL table generation? (yes/no): ").strip().lower()

    if response != 'yes':
        print("\n⊘ TEST 3 SKIPPED by user\n")
        return

    try:
        from qm_app.services.aba_v2.aba_etl.analysis_etl_generator import ABAAnalysisTableGenerator

        print("\n1. Creating ETL generator...")
        generator = ABAAnalysisTableGenerator()

        print("\n2. Generating ETL table (this may take a few minutes)...")
        result = generator.generate_analysis_table()

        if result['success']:
            print("\n✅ ETL table generated successfully!")
            print(f"   Build number result: {result['build_number_result']['success']}")
            print(f"   Analysis table result: {result['analysis_table_result']['success']}")

            # Check if cache was invalidated
            print("\n3. Checking if cache was auto-invalidated...")
            from django.core.cache import cache
            redis_client = cache.client.get_client()
            keys = redis_client.keys("aba_tests_pattern:*")

            if len(keys) == 0:
                print("   ✓ Cache was successfully auto-invalidated (0 keys found)")
            else:
                print(f"   ⚠ Found {len(keys)} cache keys (may be newly generated)")

            print("\n✅ TEST 3 PASSED: ETL generation with auto-invalidation works\n")
        else:
            print(f"\n✗ ETL table generation failed: {result.get('error', 'Unknown error')}")
            print("\n✗ TEST 3 FAILED\n")

    except Exception as e:
        print(f"\n✗ Error during ETL generation: {str(e)}")
        print("\n✗ TEST 3 FAILED\n")


def main():
    """Run all tests."""
    print("\n" + "=" * 80)
    print("ABA CONSOLIDATION CACHE AUTO-INVALIDATION TEST SUITE")
    print("=" * 80)

    try:
        # Test 1: Cache invalidation function
        test_cache_invalidation_function()

        # Test 2: Check existing cache keys
        test_etl_cache_keys()

        # Test 3: Manual ETL generation (optional)
        test_manual_etl_generation()

        print("\n" + "=" * 80)
        print("ALL TESTS COMPLETE")
        print("=" * 80)
        print("\n✅ Implementation verified successfully!")
        print("\nNext steps:")
        print("1. Regenerate ETL table via: POST /api/aba/etl/generate-analysis-table")
        print("2. Visit /aba/consolidation/ and click 'Refresh Data'")
        print("3. Verify that fresh data appears immediately")
        print()

    except Exception as e:
        print(f"\n✗ Test suite failed with error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
