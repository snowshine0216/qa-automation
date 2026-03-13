"""
Debug Playground for RCA Search

Real-world testing sandbox for RCA search functionality.
NO MOCKS - uses actual Weaviate service.

Usage:
    python qm_app/services/qa_service/qa_assistant_agent/debug_playground_rca_search.py
"""

import asyncio
import sys
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Django setup
import django
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.qa_service.qa_assistant_agent.context.rca_search import (
    search_rca_context,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Test Scenarios
# =============================================================================


async def test_basic_search():
    """Test basic RCA search with default parameters."""
    print("\n" + "=" * 80)
    print("TEST 1: Basic Search")
    print("=" * 80)

    result = await search_rca_context(
        query="Dashboard widget memory leak"
    )

    print(f"\nSuccess: {result.success}")
    print(f"Query: {result.query}")
    print(f"Alpha: {result.alpha}")
    print(f"Limit: {result.limit}")
    print(f"Total Count: {result.total_count}")

    if result.error_message:
        print(f"\n❌ Error: {result.error_message}")
    else:
        print(f"\n✅ Found {len(result.items)} items:")
        for i, item in enumerate(result.items, 1):
            score_display = f"{float(item.score):.4f}" if item.score is not None else "N/A"
            print(f"\n  [{i}] Score: {score_display}")
            print(f"      Content: {item.content[:200]}...")
            print(f"      Category: {item.category}")
            print(f"      Severity: {item.severity}")
            print(f"      Related Issues: {item.related_issues}")

    if result.metrics:
        print(f"\n📊 Metrics:")
        print(f"  Precision: {result.metrics.precision:.2%}")
        print(f"  Recall: {result.metrics.recall:.2%}")
        print(f"  MRR: {result.metrics.mrr:.4f}")
        print(f"  Execution Time: {result.metrics.execution_time_ms:.2f}ms")


async def test_with_evaluation():
    """Test search with evaluation metrics using data from test cases."""
    print("\n" + "=" * 80)
    print("TEST 2: Search Evaluation against Test Cases")
    print("=" * 80)

    from django.conf import settings
    print(f"DEBUG mode: {settings.DEBUG}")

    # Load test cases
    json_path = project_root / "qm_app/services/shared/spikes/rca_query_test_cases.json"
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
            test_cases = data.get("test_cases", [])
    except FileNotFoundError:
        print(f"❌ Error: Test data file not found at {json_path}")
        return

    print(f"Loaded {len(test_cases)} test cases.")

    for case in test_cases:
        case_id = case.get("id")
        query = case.get("query")
        expected = case.get("expected_results", {})
        expected_issues = expected.get("expected_issues", [])

        print(f"\n🔹 Case {case_id}: {query[:80]}..." if len(query) > 80 else f"\n🔹 Case {case_id}: {query}")

        result = await search_rca_context(
            query=query,
            expected_issues=expected_issues,
        )

        print(f"  Success: {result.success}")
        print(f"  Found {len(result.items)} items")

        if result.metrics:
            print("  ✅ Metrics:")
            print(f"    Precision: {result.metrics.precision:.2%}")
            print(f"    Recall: {result.metrics.recall:.2%}")
            print(f"    MRR: {result.metrics.mrr:.4f}")
        else:
            print("  ⚠️ Metrics not available (DEBUG might be False)")
            # Manual check if metrics unavailable
            found_issues = []
            for item in result.items:
                if item.related_issues:
                    found_issues.extend(item.related_issues)

            matches = set(expected_issues).intersection(set(found_issues))
            print(f"    Manual Check: Found {len(matches)}/{len(expected_issues)} expected issues.")


# =============================================================================
# Main Entry Point
# =============================================================================


async def main():
    """Run all test scenarios."""
    print("\n" + "#" * 80)
    print("# RCA Search Debug Playground")
    print("# Real-world testing with actual Weaviate service")
    print("#" * 80)

    try:
        # Run tests
        await test_basic_search()
        await test_with_evaluation()

        print("\n" + "=" * 80)
        print("✅ All tests completed!")
        print("=" * 80)

    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
