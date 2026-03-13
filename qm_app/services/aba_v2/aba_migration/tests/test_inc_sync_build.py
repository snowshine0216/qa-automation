#!/usr/bin/env python3
"""
Demonstration script for the updated inc_sync_build.py

This script shows how the updated code follows best practices:
1. Uses MySQL query builder for SQL operations
2. Uses Django query functions with compose_filters for local database operations
3. Proper error handling and logging
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))


def demo_mysql_query_builder():
    """Demonstrate MySQL query builder usage"""
    print("=== MySQL Query Builder Demo ===")

    try:
        from qm_app.services.db_service.query_builder.mysql_query import get_query_builder, list_available_queries

        print("Available query types:")
        for query_type in list_available_queries():
            print(f"  - {query_type}")

        print("\nExample: Getting distinct branch IDs query")
        query_builder = get_query_builder('get_distinct_branch_ids')
        print(f"Query type: {query_builder.query_type}")
        print(f"Query: {query_builder.query}")

        print("\nExample: TABA EXE BUILD latest build query")
        query_builder = get_query_builder('taba_exe_build_latest_build')
        print(f"Query type: {query_builder.query_type}")
        print(f"Query: {query_builder.query}")
        print(f"Parameters: {query_builder.params}")

    except Exception as e:
        print(f"Error in MySQL query builder demo: {e}")


def demo_django_query_functions():
    """Demonstrate Django query functions usage"""
    print("\n=== Django Query Functions Demo ===")

    try:
        from qm_app.services.db_service.db_query import (
            compose_filters,
            with_level_id,
            with_build_number,
            exclude_zero_record_and_passed
        )

        print("Available filter functions:")
        print("  - with_level_id([8, 3, 67, 66])")
        print("  - with_build_number(build_number)")
        print("  - exclude_zero_record_and_passed()")
        print("  - compose_filters(*filter_funcs)")

        print("\nExample: Composing filters")
        # Create a composed filter function
        composed_filter = compose_filters(
            with_level_id([8, 3, 67, 66]),
            with_build_number("11.4.0600.001"),
            exclude_zero_record_and_passed()
        )
        print("Composed filter created successfully")
        print("This filter would: filter by level_id in [8,3,67,66], build_number='11.4.0600.001', and exclude passed results with zero records")

    except Exception as e:
        print(f"Error in Django query functions demo: {e}")


def demo_inc_sync_build_structure():
    """Demonstrate the structure of inc_sync_build.py"""
    print("\n=== inc_sync_build.py Structure Demo ===")

    try:
        from qm_app.services.aba_v2.aba_migration.inc_sync import (
            _get_latest_branch_ids,
            _get_value_from_remote_db,
            _get_latest_local_build_numbers_by_branch_ids,
            incremental_sync_taba_exe_build
        )

        print("Available functions:")
        print("  - _get_latest_branch_ids(): Uses MySQL query builder for remote DB")
        print("  - _get_value_from_remote_db(): Uses MySQL query builder with parameters")
        print("  - _get_latest_local_build_numbers_by_branch_ids(): Uses Django query functions")
        print("  - incremental_sync_taba_exe_build(): Main sync function")

        print("\nTesting _get_latest_branch_ids():")
        branch_ids = _get_latest_branch_ids()
        print(f"Result: {branch_ids}")

        print("\nTesting _get_value_from_remote_db():")
        remote_values = _get_value_from_remote_db([1, 2, 3], 'taba_exe_build_latest_build')
        print(f"Result: {remote_values}")

    except Exception as e:
        print(f"Error in inc_sync_build demo: {e}")


def main():
    """Run all demonstrations"""
    print("Demonstration of Updated inc_sync_build.py")
    print("=" * 50)

    demo_mysql_query_builder()
    demo_django_query_functions()
    demo_inc_sync_build_structure()

    print("\n" + "=" * 50)
    print("Summary of Best Practices Implemented:")
    print("1. ✅ MySQL query builder for SQL operations")
    print("2. ✅ Django query functions with compose_filters")
    print("3. ✅ Proper imports and error handling")
    print("4. ✅ Separation of concerns (SQL vs Django operations)")
    print("5. ✅ Type hints and documentation")


if __name__ == "__main__":
    main()
