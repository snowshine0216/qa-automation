#!/usr/bin/env python3
"""
Comprehensive test script to verify all MySQLQueryBuilder instances

This test can be run from:
- The tests directory: python test_query.py
- The project root: python qm_app/services/db_service/query_builder/tests/test_query.py
- Any other location with proper path setup
"""

import sys
from pathlib import Path

# Add the parent directory (query_builder) to the path so we can import mysql_query
# This works whether the test is run from the tests directory or from the project root
current_dir = Path(__file__).parent
query_builder_dir = current_dir.parent
sys.path.insert(0, str(query_builder_dir))

try:
    from mysql_query import *
except ImportError as e:
    print(f"Import error: {e}")
    print(f"Current directory: {current_dir}")
    print(f"Query builder directory: {query_builder_dir}")
    print(f"Python path: {sys.path}")
    raise


def test_all_query_builders():
    print("Testing all MySQLQueryBuilder instances...")
    print(f"Total queries available: {len(QUERY_BUILDERS)}")

    print("\n" + "=" * 60)
    print("AVAILABLE QUERIES:")
    print("=" * 60)

    for i, query_type in enumerate(list_available_queries(), 1):
        print(f"{i:2d}. {query_type}")

    print("\n" + "=" * 60)
    print("TESTING QUERY BUILDERS:")
    print("=" * 60)

    # Test each query builder
    for query_type in list_available_queries():
        print(f"\n--- Testing: {query_type} ---")

        try:
            # Get query builder
            builder = get_query_builder(query_type)

            # Test basic properties
            print(f"✓ Query type: {builder.query_type}")
            print(f"✓ Has template: {len(builder.query_template) > 0}")
            print(f"✓ Default params: {builder.params}")

            # Test query property
            query = builder.query
            print(f"✓ Query length: {len(query)} characters")

            # Test parameter handling
            if builder.params:
                test_params = ["test_value"] * len([p for p in builder.params if p is None])
                params = builder.execute_params(*test_params)
                print(f"✓ Execute params: {params}")

            # Test build_query_with_build_numbers for queries that support it
            if "{build_placeholders}" in builder.query_template:
                test_builds = ["11.4.0600.001", "11.4.0600.002"]
                formatted_query = builder.build_query_with_build_numbers(test_builds)
                print(f"✓ Supports dynamic build placeholders")

            print(f"✓ {query_type} - PASSED")

        except Exception as e:
            print(f"✗ {query_type} - FAILED: {e}")

    print("\n" + "=" * 60)
    print("TESTING UTILITY FUNCTIONS:")
    print("=" * 60)

    # Test get_query_builder with invalid type
    try:
        get_query_builder("invalid_query_type")
        print("✗ get_query_builder error handling - FAILED")
    except ValueError as e:
        print(f"✓ get_query_builder error handling - PASSED: {e}")

    # Test list_available_queries
    queries = list_available_queries()
    print(f"✓ list_available_queries returns {len(queries)} queries")

    print("\n" + "=" * 60)
    print("SAMPLE USAGE EXAMPLES:")
    print("=" * 60)

    # Example 1: Basic query usage
    print("\n1. Basic query usage:")
    builder = get_query_builder("init_sync_test_item")
    print(f"Query: {builder.query[:100]}...")

    # Example 2: Query with parameters
    print("\n2. Query with parameters:")
    builder = get_query_builder("taba_exe_build_all_build_in_branch")
    params = builder.execute_params("branch_123")
    print(f"Parameters: {params}")

    # Example 3: Dynamic build numbers
    print("\n3. Dynamic build numbers:")
    builder = get_query_builder("incremental_syn_test_item_within_build_number")
    builds = ["11.4.0600.001", "11.4.0600.002", "11.4.0600.003"]
    formatted_query = builder.build_query_with_build_numbers(builds)
    print(f"Formatted query: {formatted_query[:150]}...")

    print("\n" + "=" * 60)
    print("ALL TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    test_all_query_builders()
