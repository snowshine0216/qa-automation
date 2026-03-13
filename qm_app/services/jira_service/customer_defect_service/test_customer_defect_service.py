"""
Test script for CustomerDefectConfig and CustomerDefectSearchService

This script tests:
1. Loading configuration from YAML
2. Configuration validation
3. Search service initialization
4. Basic search operations (without actual Jira calls)
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from qm_app.services.jira_service.customer_defect_service import (
    CustomerDefectConfig,
    CustomerDefectSearchService
)


def test_config_loading():
    """Test configuration loading from YAML file."""
    print("\n" + "=" * 80)
    print("TEST 1: Configuration Loading")
    print("=" * 80)

    try:
        # Load from default location
        config = CustomerDefectConfig.from_default()
        print("✓ Configuration loaded successfully")
        print(f"\n{config}")

        # Test validation
        errors = config.validate()
        if errors:
            print(f"\n✗ Configuration validation failed:")
            for error in errors:
                print(f"  - {error}")
            return False
        else:
            print("\n✓ Configuration validation passed")

        # Test to_dict
        config_dict = config.to_dict()
        print(f"\n✓ Configuration converted to dict with {len(config_dict)} keys")
        print(f"  Project Keys: {len(config.project_keys)} projects")
        print(f"  Unscheduled Releases: {config.unscheduled_releases}")
        print(f"  Future Releases: {config.future_release_versions}")
        print(f"  RCA Tracking: {config.rca_tracking_start_date} ({config.rca_lookback_months} months)")
        print(f"  Timezone: {config.timezone}")
        print(f"  Cache TTL: {config.search_cache_ttl}s")

        return True

    except Exception as e:
        print(f"\n✗ Error loading configuration: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_search_service_init():
    """Test search service initialization."""
    print("\n" + "=" * 80)
    print("TEST 2: Search Service Initialization")
    print("=" * 80)

    try:
        # Load config
        config = CustomerDefectConfig.from_default()

        # Initialize search service
        search_service = CustomerDefectSearchService(config)
        print("✓ Search service initialized successfully")

        # Check attributes (inherited from parent JiraSearchService)
        print(f"\n  Cache Key Prefix: {search_service.cache_config.cache_key_prefix}")
        print(f"  JQL Results TTL: {search_service.cache_config.jql_results_ttl}s")
        print(f"  Cache Enabled: {search_service.cache_config.enable_cache}")

        # Close service
        search_service.close()
        print("\n✓ Search service closed successfully")

        return True

    except Exception as e:
        print(f"\n✗ Error initializing search service: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_jql_generation():
    """Test JQL query generation."""
    print("\n" + "=" * 80)
    print("TEST 3: JQL Query Generation")
    print("=" * 80)

    try:
        # Load config
        config = CustomerDefectConfig.from_default()
        search_service = CustomerDefectSearchService(config)

        # Test unscheduled JQL
        print("\n1. Unscheduled Defects JQL:")
        jql = search_service._build_base_jql()
        print(f"   Base: {jql[:100]}...")

        # Test urgent research JQL
        print("\n2. Urgent Research Defects JQL (14 days):")
        from datetime import datetime, timedelta
        cutoff_date = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
        print(f"   Cutoff Date: {cutoff_date}")

        # Test RCA required JQL with date calculation
        print("\n3. RCA Required Defects JQL:")
        import pytz
        from dateutil.relativedelta import relativedelta

        tz = pytz.timezone(config.timezone)
        current_date = datetime.now(tz)
        resolved_start = current_date - relativedelta(months=config.rca_lookback_months)

        print(f"   Tracking Start: {config.rca_tracking_start_date}")
        print(f"   Current Date: {current_date.strftime('%Y-%m-%d')}")
        print(f"   Resolved After: {resolved_start.strftime('%Y-%m-%d')} ({config.rca_lookback_months} months ago)")
        print(f"   Timezone: {config.timezone}")

        search_service.close()
        print("\n✓ JQL query generation test passed")

        return True

    except Exception as e:
        print(f"\n✗ Error generating JQL queries: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_cache_stats():
    """Test cache statistics (now using parent class functionality)."""
    print("\n" + "=" * 80)
    print("TEST 4: Cache Configuration")
    print("=" * 80)

    try:
        # Load config
        config = CustomerDefectConfig.from_default()
        search_service = CustomerDefectSearchService(config)

        # Get cache stats from parent class
        stats = search_service.get_cache_stats()
        print("✓ Cache configuration retrieved successfully")
        print(f"\n  Cache Enabled: {stats.get('cache_enabled')}")
        print(f"  Cache Key Prefix: {stats.get('cache_key_prefix')}")
        print(f"  JQL Results TTL: {stats.get('jql_results_ttl')}s")
        print(f"  Field Metadata TTL: {stats.get('field_metadata_ttl')}s")

        search_service.close()
        print("\n✓ Cache configuration test passed")

        return True

    except Exception as e:
        print(f"\n✗ Error getting cache configuration: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    print("\n" + "=" * 80)
    print("Customer Defect Service - Test Suite")
    print("=" * 80)

    results = []

    # Run tests
    results.append(("Configuration Loading", test_config_loading()))
    results.append(("Search Service Initialization", test_search_service_init()))
    results.append(("JQL Query Generation", test_jql_generation()))

    # Run async test
    try:
        result = asyncio.run(test_cache_stats())
        results.append(("Cache Configuration", result))
    except Exception as e:
        print(f"\n✗ Error running async tests: {e}")
        results.append(("Cache Configuration", False))

    # Print summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for test_name, result in results:
        status = "✓ PASSED" if result else "✗ FAILED"
        print(f"{status}: {test_name}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
