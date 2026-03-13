"""
Debug Playground for Weaviate Search & Delete Enhancement.

This file demonstrates real-world usage of the new search and delete features.
NO MOCKS - uses actual Weaviate connection.

Usage:
    python -m qm_app.services.storage.weaviate.debug_playground_search_delete
"""

import asyncio
from qm_app.services.storage.weaviate import get_weaviate_service
from qm_app.services.storage.weaviate.models import (
    FilterCondition,
    FilterGroup,
    FilterOperator,
    LogicalOperator,
    FetchObjectsInput,
    NearTextSearchInput,
    BM25SearchInput,
    HybridSearchInput,
    DeleteManyInput,
    HybridFusionType,
)


COLLECTION_NAME = "RCAReports"

# === Helper Functions ===


def print_section(title: str):
    """Print section header."""
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}\n")


def print_search_result(result):
    """Pretty print search result."""
    if not result.success:
        print(f"❌ Search failed: {result.error_message}")
        return

    print(f"✓ Search Type: {result.search_type.value}")
    print(f"✓ Found {result.count} items ({result.operation_time_ms:.2f}ms)")

    if result.cursor:
        print(f"✓ Next cursor: {result.cursor[:20]}...")

    for idx, item in enumerate(result.items[:3], 1):  # Show first 3
        print(f"\n  [{idx}] UUID: {item.metadata.uuid[:20]}...")
        print(f"      Title: {item.properties.get('title', 'N/A')}")
        if item.metadata.distance:
            print(f"      Distance: {item.metadata.distance:.4f}")
        if item.metadata.score:
            print(f"      Score: {item.metadata.score:.4f}")


def print_delete_result(result):
    """Pretty print delete result."""
    if isinstance(result.deleted, bool):
        # DeleteByIdResult
        if result.deleted:
            print(f"✓ Deleted object {result.uuid[:20]}... in {result.operation_time_ms:.2f}ms")
        else:
            print(f"❌ Failed: {result.error_message}")
    else:
        # DeleteManyResult
        if result.dry_run:
            print(f"🔍 DRY RUN: Would delete {result.matches} objects")
        elif result.success:
            print(f"✓ Deleted {result.deleted_count} objects (failed: {result.failed_count})")
            print(f"  Operation time: {result.operation_time_ms:.2f}ms")
        else:
            print(f"❌ Failed: {result.error_message}")


# === Demo Functions ===

async def demo_fetch_objects(service):
    """Demonstrate fetch_objects with various filters."""
    print_section("DEMO 1: Fetch Objects")

    # 1.1 Basic fetch
    print("1.1 Basic fetch (first 5 objects)")
    input_data = FetchObjectsInput(
        collection_name=COLLECTION_NAME,
        limit=5,
    )
    result = await service.fetch_objects(input_data)
    print_search_result(result)

    # 1.2 Fetch with simple filter
    print("\n1.2 Fetch with filter (source_type=RCA)")
    filter_group = FilterGroup(
        conditions=[
            FilterCondition("source_type", FilterOperator.EQUAL, "RCA"),
        ],
    )
    input_data = FetchObjectsInput(
        collection_name=COLLECTION_NAME,
        limit=5,
        filters=filter_group,
    )
    result = await service.fetch_objects(input_data)
    print_search_result(result)

    # 1.3 Fetch with complex filter
    print("\n1.3 Fetch with complex filter (high severity OR critical tag)")
    high_severity = FilterCondition("severity", FilterOperator.EQUAL, "high")
    has_critical_tag = FilterCondition("tags", FilterOperator.CONTAINS_ANY, ["critical"])

    complex_filter = FilterGroup(
        conditions=[high_severity, has_critical_tag],
        logical_operator=LogicalOperator.OR,
    )
    input_data = FetchObjectsInput(
        collection_name=COLLECTION_NAME,
        limit=10, filters=complex_filter,
    )
    result = await service.fetch_objects(input_data)
    print_search_result(result)


async def demo_search_operations(service):
    """Demonstrate different search types."""
    print_section("DEMO 2: Search Operations")

    # 2.1 Semantic search
    print("2.1 Semantic Search (near_text)")
    input_data = NearTextSearchInput(
        collection_name=COLLECTION_NAME,
        query="database performance issues",
        limit=5,
        distance=0.8,
    )
    result = await service.search_near_text(input_data)
    print_search_result(result)

    # 2.2 Keyword search
    print("\n2.2 Keyword Search (BM25)")
    input_data = BM25SearchInput(
        collection_name=COLLECTION_NAME,
        query="authentication failure",
        limit=5,
        properties=["title", "content"],
    )
    result = await service.search_bm25(input_data)
    print_search_result(result)

    # 2.3 Hybrid search
    print("\n2.3 Hybrid Search (vector + keyword)")
    input_data = HybridSearchInput(
        collection_name=COLLECTION_NAME,
        query="login security vulnerability",
        alpha=0.7,  # Favor semantic
        limit=5,
        fusion_type=HybridFusionType.RELATIVE_SCORE,
    )
    result = await service.search_hybrid(input_data)
    print_search_result(result)


async def demo_delete_operations(service):
    """Demonstrate delete operations (CAUTION: Modifies data!)."""
    print_section("DEMO 3: Delete Operations (DRY RUN)")

    # 3.1 Delete by ID (simulated - not actually deleting)
    print("3.1 Delete by ID (simulated)")
    print("  NOTE: Skipping actual deletion - would use DeleteByIdInput()")
    print("  Example:")
    print("    input_data = DeleteByIdInput(")
    print("        collection_name='QADocuments',")
    print("        uuid_to_delete='some-uuid-here'")
    print("    )")
    print("    result = await service.delete_by_id(input_data)")

    # 3.2 Dry run batch delete
    print("\n3.2 Batch Delete DRY RUN (count matches only)")
    filter_group = FilterGroup(
        conditions=[
            FilterCondition("source_type", FilterOperator.EQUAL, "TEST_CASE"),
            FilterCondition("status", FilterOperator.EQUAL, "archived"),
        ],
        logical_operator=LogicalOperator.AND,
    )

    input_data = DeleteManyInput(
        collection_name="QADocuments",
        filters=filter_group,
        dry_run=True,  # SAFE: Only count, don't delete
    )
    result = await service.delete_many(input_data)
    print_delete_result(result)

    print("\n⚠️  To actually delete, set dry_run=False and confirm with user first!")


async def demo_pagination(service):
    """Demonstrate cursor-based pagination."""
    print_section("DEMO 4: Cursor Pagination")

    print("Fetching page 1...")
    input_data = FetchObjectsInput(
        collection_name=COLLECTION_NAME,
        limit=3,
    )
    result = await service.fetch_objects(input_data)
    print_search_result(result)

    if result.cursor:
        print("\nFetching page 2 using cursor...")
        input_data = FetchObjectsInput(
            collection_name=COLLECTION_NAME,
            limit=3,
            cursor=result.cursor,
        )
        result = await service.fetch_objects(input_data)
        print_search_result(result)


# === Main Entry Point ===

async def main():
    """Run all demos."""
    print("\n🚀 Weaviate Search & Delete Enhancement - Debug Playground")
    print("=" * 60)

    try:
        service = await get_weaviate_service()

        # Run demos
        await demo_fetch_objects(service)
        await demo_search_operations(service)
        await demo_delete_operations(service)
        await demo_pagination(service)

        print_section("COMPLETE")
        print("✓ All demos executed successfully!")
        print("\nNext steps:")
        print("  1. Review the output above")
        print("  2. Modify collection name if using different collections")
        print("  3. Adjust filters to match your data schema")
        print("  4. For actual deletes, change dry_run=False with user confirmation")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
