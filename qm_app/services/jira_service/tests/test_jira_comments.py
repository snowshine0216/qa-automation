"""
Test script for Jira Update Service - Comment Functionality

This script demonstrates how to test the new comment functionality
in JiraUpdateService both at the service layer and API layer.

Usage:
    python test_jira_comments.py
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

from qm_app.services.jira_service.jira_update_service import JiraUpdateService


async def test_single_comment():
    """Test adding a single comment to a Jira issue."""
    print("\n" + "=" * 60)
    print("TEST 1: Single Comment Addition")
    print("=" * 60)

    service = JiraUpdateService()

    # Replace with a valid issue key from your Jira instance
    issue_key = input("Enter a valid Jira issue key (e.g., BCVE-5106): ").strip()

    if not issue_key:
        print("❌ No issue key provided, skipping test")
        return False

    comment_body = "Test comment from JiraUpdateService - Single comment test"

    print(f"\n📝 Adding comment to {issue_key}...")
    print(f"Comment: {comment_body}")

    try:
        success = await service.add_comment_async(
            issue_key=issue_key,
            comment_body=comment_body
        )

        if success:
            print(f"✅ Successfully added comment to {issue_key}")
            print(f"🔗 Check the issue in Jira: https://strategyagile.atlassian.net/browse/{issue_key}")
            return True
        else:
            print(f"❌ Failed to add comment to {issue_key}")
            return False

    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        return False


async def test_batch_comments():
    """Test adding comments to multiple Jira issues."""
    print("\n" + "=" * 60)
    print("TEST 2: Batch Comment Addition")
    print("=" * 60)

    service = JiraUpdateService()

    # Get issue keys from user
    print("\nEnter Jira issue keys (comma-separated, e.g., BCVE-5106,BCVE-5107):")
    issue_keys_input = input("> ").strip()

    if not issue_keys_input:
        print("❌ No issue keys provided, skipping test")
        return False

    issue_keys = [key.strip() for key in issue_keys_input.split(',')]

    # Create comments list
    comments = [
        (issue_key, f"Test comment from JiraUpdateService - Batch test for {issue_key}")
        for issue_key in issue_keys
    ]

    print(f"\n📝 Adding comments to {len(comments)} issues...")
    for issue_key, comment in comments:
        print(f"  - {issue_key}: {comment[:50]}...")

    try:
        results = await service.add_comment_batch_async(comments)

        # Display results
        successful = sum(1 for success in results.values() if success)
        failed = len(results) - successful

        print(f"\n📊 Results:")
        print(f"  Total: {len(results)}")
        print(f"  ✅ Successful: {successful}")
        print(f"  ❌ Failed: {failed}")

        print(f"\n📋 Detailed Results:")
        for issue_key, success in results.items():
            status = "✅" if success else "❌"
            print(f"  {status} {issue_key}: {'Success' if success else 'Failed'}")

        if successful > 0:
            print(f"\n🔗 Check issues in Jira:")
            for issue_key in [k for k, v in results.items() if v]:
                print(f"  https://strategyagile.atlassian.net/browse/{issue_key}")

        return failed == 0

    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        return False


async def test_combined_operations():
    """Test combining field update and comment addition."""
    print("\n" + "=" * 60)
    print("TEST 3: Combined Field Update + Comment")
    print("=" * 60)

    service = JiraUpdateService()

    issue_key = input("\nEnter a valid Jira issue key: ").strip()

    if not issue_key:
        print("❌ No issue key provided, skipping test")
        return False

    # Update RCA field
    print(f"\n📝 Step 1: Updating RCA field for {issue_key}...")
    rca_value = "Test RCA: This is a test root cause analysis from automated testing"

    try:
        update_success = await service.update_issue_field_async(
            issue_key=issue_key,
            field_name="customfield_10050",  # RCA field
            field_value=rca_value
        )

        if update_success:
            print(f"✅ RCA field updated successfully")
        else:
            print(f"❌ Failed to update RCA field")
            return False

        # Add comment
        print(f"\n📝 Step 2: Adding comment to {issue_key}...")
        comment_body = "RCA field has been updated with test data. This is an automated test."

        comment_success = await service.add_comment_async(
            issue_key=issue_key,
            comment_body=comment_body
        )

        if comment_success:
            print(f"✅ Comment added successfully")
            print(f"\n🔗 Check the issue: https://strategyagile.atlassian.net/browse/{issue_key}")
            return True
        else:
            print(f"❌ Failed to add comment")
            return False

    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        return False


async def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("JIRA UPDATE SERVICE - COMMENT FUNCTIONALITY TESTS")
    print("=" * 60)
    print("\nThis script will test the new comment functionality.")
    print("You will need to provide valid Jira issue keys from your instance.")
    print("\nNote: Comments will be actually added to the issues you specify!")

    proceed = input("\nDo you want to proceed? (y/n): ").strip().lower()
    if proceed != 'y':
        print("\n❌ Tests cancelled by user")
        return

    results = []

    # Test 1: Single comment
    results.append(await test_single_comment())

    # Test 2: Batch comments
    results.append(await test_batch_comments())

    # Test 3: Combined operations
    results.append(await test_combined_operations())

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for r in results if r)
    total = len(results)

    print(f"\nTests Passed: {passed}/{total}")

    if passed == total:
        print("\n✅ All tests passed!")
    else:
        print(f"\n❌ {total - passed} test(s) failed")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
