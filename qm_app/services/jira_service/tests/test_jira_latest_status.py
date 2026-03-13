"""
Test script for Jira Service - Latest Status Functionality

This script demonstrates how to use the fetch_latest_status feature
to retrieve and work with the Latest Status field (with ADF preservation).

Usage:
    python test_jira_latest_status.py
"""

import os
import sys
import django
import asyncio
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parents[4]
sys.path.append(str(project_root))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.jira_service.jira_service import JiraService
from qm_app.services.jira_service.models import JiraLatestStatus
from qm_app.services.jira_service.models.jira_search_model import JiraFetchOptions

issue_keys = ["BCDA-5991", "BCDA-5668", "BCED-3909"]


async def test_single_issue_with_latest_status():
    """Test fetching a single issue with latest status."""
    print("\n" + "=" * 60)
    print("TEST 1: Single Issue with Latest Status")
    print("=" * 60)

    service = JiraService()

    # issue_key = input("Enter a valid Jira issue key (e.g., BCVE-5106): ").strip()
    issue_key = issue_keys[0]

    if not issue_key:
        print("❌ No issue key provided, skipping test")
        return False

    print(f"\n📝 Fetching issue {issue_key} with latest_status...")

    try:
        issue = await service.get_issue_data_async(
            issue_key,
            options=JiraFetchOptions(latest_status=True)
        )

        if not issue:
            print(f"❌ Could not fetch issue {issue_key}")
            return False

        print(f"✅ Successfully fetched issue: {issue.key}")
        print(f"   Summary: {issue.summary}")
        print(f"   Status: {issue.status}")

        if issue.latest_status and issue.latest_status.has_content():
            print(f"\n📋 Latest Status Field:")
            print(f"   Text: {issue.latest_status.text[:200]}..." if len(issue.latest_status.text) > 200 else f"   Text: {issue.latest_status.text}")
            print(f"   ADF Type: {issue.latest_status.type}")
            print(f"   ADF Version: {issue.latest_status.version}")
            print(f"   Has Raw ADF: {issue.latest_status.raw_adf is not None}")

            if issue.latest_status.raw_adf:
                content_count = len(issue.latest_status.raw_adf.get('content', []))
                print(f"   ADF Content Blocks: {content_count}")
        else:
            print(f"\n📋 Latest Status: Empty or not set")

        return True

    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_single_issue_with_comments_and_latest_status():
    """Test fetching a single issue with both comments and latest status."""
    print("\n" + "=" * 60)
    print("TEST 2: Single Issue with Comments AND Latest Status")
    print("=" * 60)

    service = JiraService()

    # issue_key = input("Enter a valid Jira issue key (e.g., BCVE-5106): ").strip()

    # if not issue_key:
    #     print("❌ No issue key provided, skipping test")
    #     return False
    issue_key = issue_keys[0]

    print(f"\n📝 Fetching issue {issue_key} with comments and latest_status...")

    try:
        issue = await service.get_issue_data_async(
            issue_key,
            options=JiraFetchOptions(comments=True, latest_status=True)
        )

        if not issue:
            print(f"❌ Could not fetch issue {issue_key}")
            return False

        print(f"✅ Successfully fetched issue: {issue.key}")
        print(f"   Summary: {issue.summary}")
        print(f"   Status: {issue.status}")
        print(f"   Comments Count: {len(issue.comments)}")

        if issue.latest_status and issue.latest_status.has_content():
            print(f"\n📋 Latest Status Field:")
            print(f"   Text Preview: {issue.latest_status.text[:100]}..." if len(issue.latest_status.text) > 100 else f"   Text: {issue.latest_status.text}")
        else:
            print(f"\n📋 Latest Status: Empty or not set")

        if issue.comments:
            print(f"\n💬 Latest Comment:")
            latest_comment = issue.get_latest_comment()
            if latest_comment:
                print(f"   Author: {latest_comment.author}")
                print(f"   Created: {latest_comment.created}")
                body_preview = latest_comment.body[:100] + "..." if len(latest_comment.body) > 100 else latest_comment.body
                print(f"   Body: {body_preview}")

        return True

    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_batch_fetch_with_latest_status():
    """Test batch fetching multiple issues with latest status."""
    print("\n" + "=" * 60)
    print("TEST 3: Batch Fetch with Latest Status")
    print("=" * 60)

    service = JiraService()

    # print("\nEnter Jira issue keys (comma-separated, e.g., BCVE-5106,BCVE-5107):")
    # issue_keys_input = input("> ").strip()

    # if not issue_keys_input:
    #     print("❌ No issue keys provided, skipping test")
    #     return False

    print(f"\n📝 Batch fetching {len(issue_keys)} issues with latest_status...")

    try:
        issues = await service.batch_get_data_async(
            issue_keys=issue_keys,
            options=JiraFetchOptions(latest_status=True)
        )

        successful = [issue for issue in issues if issue is not None]
        failed_count = len(issue_keys) - len(successful)

        print(f"\n📊 Results:")
        print(f"   Total Requested: {len(issue_keys)}")
        print(f"   ✅ Successful: {len(successful)}")
        print(f"   ❌ Failed: {failed_count}")

        print(f"\n📋 Issue Details:")
        for issue in successful:
            has_latest_status = issue.latest_status and issue.latest_status.has_content()
            status_indicator = "✅" if has_latest_status else "⚪"
            print(f"   {status_indicator} {issue.key}: {issue.summary[:50]}...")
            if has_latest_status:
                text_preview = issue.latest_status.text[:80].replace('\n', ' ')
                print(f"      Latest Status: {text_preview}...")

        return failed_count == 0

    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_latest_status_adf_structure():
    """Test examining the raw ADF structure of Latest Status."""
    print("\n" + "=" * 60)
    print("TEST 4: Examine ADF Structure")
    print("=" * 60)

    service = JiraService()

    # issue_key = input("Enter a valid Jira issue key with Latest Status content: ").strip()

    # if not issue_key:
    #     print("❌ No issue key provided, skipping test")
    #     return False

    # print(f"\n📝 Fetching ADF structure for {issue_key}...")
    issue_key = issue_keys[0]

    try:
        issue = await service.get_issue_data_async(
            issue_key,
            options=JiraFetchOptions(latest_status=True)
        )

        if not issue:
            print(f"❌ Could not fetch issue {issue_key}")
            return False

        if not issue.latest_status or not issue.latest_status.raw_adf:
            print(f"⚪ Issue {issue_key} has no Latest Status content")
            return True

        adf = issue.latest_status.raw_adf
        print(f"\n✅ Raw ADF Structure for {issue_key}:")
        print(f"   Document Type: {adf.get('type', 'N/A')}")
        print(f"   Version: {adf.get('version', 'N/A')}")

        content = adf.get('content', [])
        print(f"   Content Blocks: {len(content)}")

        print(f"\n📋 Content Block Types:")
        for i, block in enumerate(content[:10]):  # Show first 10 blocks
            block_type = block.get('type', 'unknown')
            inner_content = block.get('content', [])
            text_preview = ""

            for inner in inner_content[:3]:
                if isinstance(inner, dict) and 'text' in inner:
                    text_preview = inner.get('text', '')[:50]
                    break

            print(f"   [{i}] {block_type}: {text_preview}...")

            # Show marks if any
            for inner in inner_content:
                if isinstance(inner, dict) and 'marks' in inner:
                    marks = inner.get('marks', [])
                    mark_types = [m.get('type', 'unknown') for m in marks]
                    if mark_types:
                        print(f"       Marks: {', '.join(mark_types)}")

        if len(content) > 10:
            print(f"   ... and {len(content) - 10} more blocks")

        # Demonstrate get_adf_for_update
        adf_for_update = issue.latest_status.get_adf_for_update()
        print(f"\n🔧 ADF ready for update: {adf_for_update is not None}")

        return True

    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_issue_with_retry():
    """Test fetching with retry mechanism."""
    print("\n" + "=" * 60)
    print("TEST 5: Fetch with Retry (Resilient Fetching)")
    print("=" * 60)

    service = JiraService()

    # issue_key = input("Enter a valid Jira issue key: ").strip()

    # if not issue_key:
    #     print("❌ No issue key provided, skipping test")
    #     return False
    issue_key = issue_keys[0]
    print(f"\n📝 Fetching {issue_key} with retry mechanism...")

    try:
        issue = await service.get_issue_with_retry(
            issue_key,
            options=JiraFetchOptions(comments=True, latest_status=True)
        )

        if not issue:
            print(f"❌ Could not fetch issue {issue_key} after retries")
            return False

        print(f"✅ Successfully fetched issue: {issue.key}")
        print(f"   Summary: {issue.summary}")
        print(f"   Comments: {len(issue.comments)}")
        print(f"   Has Latest Status: {issue.latest_status is not None and issue.latest_status.has_content()}")

        return True

    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_model_serialization():
    """Test JiraLatestStatus model serialization."""
    print("\n" + "=" * 60)
    print("TEST 6: Model Serialization (to_dict / from_dict)")
    print("=" * 60)

    service = JiraService()

    # issue_key = input("Enter a valid Jira issue key with Latest Status: ").strip()

    # if not issue_key:
    #     print("❌ No issue key provided, skipping test")
    #     return False
    issue_key = issue_keys[0]

    print(f"\n📝 Testing serialization for {issue_key}...")

    try:
        issue = await service.get_issue_data_async(
            issue_key,
            options=JiraFetchOptions(latest_status=True)
        )

        if not issue:
            print(f"❌ Could not fetch issue {issue_key}")
            return False

        # Test to_dict
        issue_dict = issue.to_dict()
        print(f"✅ Successfully converted issue to dict")
        print(f"   Keys: {list(issue_dict.keys())}")

        if 'latest_status' in issue_dict and issue_dict['latest_status']:
            print(f"   latest_status keys: {list(issue_dict['latest_status'].keys())}")

        # Test from_dict round-trip
        from qm_app.services.jira_service.models import JiraIssue
        reconstructed = JiraIssue.from_dict(issue_dict)
        print(f"✅ Successfully reconstructed issue from dict")
        print(f"   Key matches: {issue.key == reconstructed.key}")

        if issue.latest_status and reconstructed.latest_status:
            text_matches = issue.latest_status.text == reconstructed.latest_status.text
            print(f"   Latest Status text matches: {text_matches}")
            print(f"   Latest Status has_content: {reconstructed.latest_status.has_content()}")

        return True

    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("JIRA SERVICE - LATEST STATUS FUNCTIONALITY TESTS")
    print("=" * 60)
    print("\nThis script tests the fetch_latest_status feature.")
    print("You will need to provide valid Jira issue keys from your instance.")
    print("\nNote: These tests are read-only and won't modify any issues.")

    # proceed = input("\nDo you want to proceed? (y/n): ").strip().lower()
    # if proceed != 'y':
    #     print("\n❌ Tests cancelled by user")
    #     return

    results = []

    # Test 1: Single issue with latest status
    results.append(("Single Issue with Latest Status", await test_single_issue_with_latest_status()))

    # Test 2: Single issue with comments and latest status
    results.append(("Comments AND Latest Status", await test_single_issue_with_comments_and_latest_status()))

    # Test 3: Batch fetch
    results.append(("Batch Fetch with Latest Status", await test_batch_fetch_with_latest_status()))

    # Test 4: ADF structure examination
    results.append(("ADF Structure Examination", await test_latest_status_adf_structure()))

    # Test 5: Fetch with retry
    results.append(("Fetch with Retry", await test_issue_with_retry()))

    # Test 6: Model serialization
    results.append(("Model Serialization", await test_model_serialization()))

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    print(f"\nTests Passed: {passed}/{total}")
    for name, result in results:
        status = "✅" if result else "❌"
        print(f"   {status} {name}")

    if passed == total:
        print("\n✅ All tests passed!")
    else:
        print(f"\n❌ {total - passed} test(s) failed")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
