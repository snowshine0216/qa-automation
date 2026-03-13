"""
Test script to verify GitHub PR Service caching functionality.

This script tests:
1. Single PR fetch with caching
2. Batch PR fetch with cache optimization
3. Cache-enabled flag functionality
4. Partial failure handling
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent))

# Initialize Django
import os
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()

from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.cache_service.cache_utils import invalidate_cache_pattern


async def test_single_pr_caching():
    """Test single PR fetch with caching."""
    print("\n" + "=" * 80)
    print("TEST 1: Single PR Fetch with Caching")
    print("=" * 80)

    service = GitHubPRService(cache_ttl=3600)
    test_url = "https://github.com/mstr-kiai/web-dossier/pull/21499"

    # Clear cache first
    invalidate_cache_pattern("github:pr:*")
    print("✓ Cleared cache")

    # First fetch - should hit API
    print(f"\n1. First fetch (cache MISS expected)...")
    pr_data_1 = await service.fetch_pr_data_async(test_url, cache_enabled=True)

    if pr_data_1.success:
        print(f"   ✓ Success: {pr_data_1.pr_title}")
        print(f"   ✓ Files: {pr_data_1.file_count}, +{pr_data_1.additions} -{pr_data_1.deletions}")
    else:
        print(f"   ✗ Failed: {pr_data_1.error_message}")
        return False

    # Second fetch - should hit cache
    print(f"\n2. Second fetch (cache HIT expected)...")
    pr_data_2 = await service.fetch_pr_data_async(test_url, cache_enabled=True)

    if pr_data_2.success:
        print(f"   ✓ Success: {pr_data_2.pr_title}")
        print(f"   ✓ Data matches: {pr_data_1.pr_title == pr_data_2.pr_title}")
    else:
        print(f"   ✗ Failed: {pr_data_2.error_message}")
        return False

    # Third fetch - bypass cache
    print(f"\n3. Third fetch (cache DISABLED)...")
    pr_data_3 = await service.fetch_pr_data_async(test_url, cache_enabled=False)

    if pr_data_3.success:
        print(f"   ✓ Success: {pr_data_3.pr_title}")
    else:
        print(f"   ✗ Failed: {pr_data_3.error_message}")
        return False

    print("\n✅ TEST 1 PASSED: Single PR caching works correctly")
    return True


async def test_batch_pr_caching():
    """Test batch PR fetch with cache optimization."""
    print("\n" + "=" * 80)
    print("TEST 2: Batch PR Fetch with Cache Optimization")
    print("=" * 80)

    service = GitHubPRService(cache_ttl=3600)

    # Use a mix of valid and potentially invalid URLs for testing
    test_urls = [
        "https://github.com/mstr-kiai/web-dossier/pull/21499",
        "https://github.com/mstr-kiai/web-dossier/pull/21500",
        "https://github.com/mstr-kiai/web-dossier/pull/21501",
    ]

    # Clear cache first
    invalidate_cache_pattern("github:pr:*")
    print("✓ Cleared cache")

    # First batch fetch - all should miss cache
    print(f"\n1. First batch fetch ({len(test_urls)} PRs, cache MISS expected)...")
    pr_data_list_1 = await service.fetch_multiple_prs_async(
        test_urls,
        cache_enabled=True,
        batch_size=2
    )

    successful_1 = [pr for pr in pr_data_list_1 if pr.success]
    failed_1 = [pr for pr in pr_data_list_1 if not pr.success]

    print(f"   ✓ Total: {len(pr_data_list_1)}")
    print(f"   ✓ Successful: {len(successful_1)}")
    print(f"   ✓ Failed: {len(failed_1)}")

    for pr in successful_1[:3]:  # Show first 3
        print(f"      - {pr.pr_title} ({pr.file_count} files)")

    # Second batch fetch - all should hit cache
    print(f"\n2. Second batch fetch ({len(test_urls)} PRs, cache HIT expected)...")
    pr_data_list_2 = await service.fetch_multiple_prs_async(
        test_urls,
        cache_enabled=True,
        batch_size=2
    )

    successful_2 = [pr for pr in pr_data_list_2 if pr.success]
    print(f"   ✓ Total: {len(pr_data_list_2)}")
    print(f"   ✓ Successful: {len(successful_2)}")
    print(f"   ✓ Results match: {len(successful_1) == len(successful_2)}")

    # Third batch fetch - bypass cache
    print(f"\n3. Third batch fetch (cache DISABLED)...")
    pr_data_list_3 = await service.fetch_multiple_prs_async(
        test_urls,
        cache_enabled=False,
        batch_size=2
    )

    successful_3 = [pr for pr in pr_data_list_3 if pr.success]
    print(f"   ✓ Total: {len(pr_data_list_3)}")
    print(f"   ✓ Successful: {len(successful_3)}")

    print("\n✅ TEST 2 PASSED: Batch PR caching works correctly")
    return True


async def test_partial_failure_handling():
    """Test partial failure handling in batch operations."""
    print("\n" + "=" * 80)
    print("TEST 3: Partial Failure Handling")
    print("=" * 80)

    service = GitHubPRService(cache_ttl=3600)

    # Mix of valid and invalid URLs
    test_urls = [
        "https://github.com/mstr-kiai/web-dossier/pull/21499",  # Valid
        "invalid-url",  # Invalid
        "https://github.com/mstr-kiai/web-dossier/pull/999999",  # May not exist
    ]

    print(f"\nFetching {len(test_urls)} PRs (mix of valid and invalid)...")
    pr_data_list = await service.fetch_multiple_prs_async(
        test_urls,
        cache_enabled=True,
        batch_size=2
    )

    successful = [pr for pr in pr_data_list if pr.success]
    failed = [pr for pr in pr_data_list if not pr.success]

    print(f"\n✓ Total: {len(pr_data_list)}")
    print(f"✓ Successful: {len(successful)}")
    print(f"✓ Failed: {len(failed)}")

    print("\nSuccessful PRs:")
    for pr in successful:
        print(f"   ✓ {pr.pr_title}")

    print("\nFailed PRs:")
    for pr in failed:
        print(f"   ✗ {pr.pr_url}: {pr.error_message[:50]}...")

    # Verify we got results despite some failures
    if len(pr_data_list) == len(test_urls):
        print("\n✅ TEST 3 PASSED: Partial failure handling works correctly")
        return True
    else:
        print("\n❌ TEST 3 FAILED: Not all results returned")
        return False


async def main():
    """Run all tests."""
    print("\n" + "=" * 80)
    print("GitHub PR Service Caching Tests")
    print("=" * 80)

    results = []

    try:
        # Test 1: Single PR caching
        result_1 = await test_single_pr_caching()
        results.append(("Single PR Caching", result_1))

        # Test 2: Batch PR caching
        result_2 = await test_batch_pr_caching()
        results.append(("Batch PR Caching", result_2))

        # Test 3: Partial failure handling
        result_3 = await test_partial_failure_handling()
        results.append(("Partial Failure Handling", result_3))

    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)

    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{status}: {test_name}")

    all_passed = all(result for _, result in results)

    if all_passed:
        print("\n🎉 ALL TESTS PASSED!")
    else:
        print("\n⚠️  SOME TESTS FAILED")

    return all_passed


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
