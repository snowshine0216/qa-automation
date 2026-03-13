"""
Example usage of DefectOwnerAssignmentService with JiraIssue list.

This script demonstrates how to:
1. Create JiraIssue objects from Jira data
2. Use DefectOwnerAssignmentService to assign owners
3. Get results in JSON format
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from qm_app.services.jira_service.models.jira_issue_model import JiraIssue
from qm_app.services.jira_service.customer_defect_service.defect_owner_assignment_service import (
    DefectOwnerAssignmentService
)


async def main():
    """Example usage of DefectOwnerAssignmentService."""

    # Example 1: Create sample JiraIssue objects
    sample_issues = [
        JiraIssue(
            key="BI-12345",
            id="12345",
            summary="Dashboard rendering fails in Chrome browser",
            description=("Users report that dashboards are not rendering properly in Chrome. "
                         "Charts appear blank and filters don't work."),
            status="Open",
            priority="High",
            project="BI-Dashboards CTC",
            components=["Dashboard Engine", "Chart Rendering"],
            labels=["qa-john-doe", "customer-defect", "browser-issue"],
            url="https://jira.example.com/browse/BI-12345"
        ),
        JiraIssue(
            key="BI-12346",
            id="12346",
            summary="SQL query timeout in report generation",
            description=("Large reports are timing out during SQL query execution. "
                         "Affects customers with datasets over 1M rows."),
            status="Open",
            priority="Critical",
            project="BI-Engine CTC",
            components=["Query Engine", "Performance"],
            labels=["customer-defect", "performance", "database"],
            url="https://jira.example.com/browse/BI-12346"
        ),
        JiraIssue(
            key="BI-12347",
            id="12347",
            summary="Data modeling tool crashes on large schemas",
            description="The data modeling editor crashes when loading schemas with 500+ tables.",
            status="Open",
            priority="High",
            project="BI-Modeling Editors CTC",
            components=["Schema Editor", "Memory Management"],
            labels=["qa-jane-smith", "customer-defect", "stability"],
            url="https://jira.example.com/browse/BI-12347"
        )
    ]

    # Example 2: Initialize assignment service
    print("Initializing DefectOwnerAssignmentService...")
    assignment_service = DefectOwnerAssignmentService()

    try:
        # Example 3: Batch assign owners
        print(f"\nProcessing {len(sample_issues)} defects for owner assignment...\n")
        updated_issues = await assignment_service.batch_assign_owners_async(
            jira_issues=sample_issues,
            use_cache=True
        )

        # Example 4: Display results
        print("\n" + "=" * 80)
        print("ASSIGNMENT RESULTS")
        print("=" * 80)

        for issue in updated_issues:
            print(f"\nIssue: {issue.key}")
            print(f"  Summary: {issue.summary}")
            print(f"  Project: {issue.project}")
            print(f"  Components: {', '.join(issue.components)}")
            print(f"  Labels: {', '.join(issue.labels)}")
            print(f"  Proposed Owner: {issue.proposed_owner or 'NOT ASSIGNED'}")

        # Example 5: Get JSON output
        print("\n" + "=" * 80)
        print("JSON OUTPUT")
        print("=" * 80)
        json_output = assignment_service.get_assignment_results_json(updated_issues)
        print(json_output)

        # Example 6: Get cache statistics
        print("\n" + "=" * 80)
        print("CACHE STATISTICS")
        print("=" * 80)
        cache_stats = await assignment_service.get_cache_stats()
        for key, value in cache_stats.items():
            print(f"  {key}: {value}")

    finally:
        # Example 7: Clean up
        print("\nClosing connections...")
        await assignment_service.close()
        print("Done!")


if __name__ == "__main__":
    print("=" * 80)
    print("DefectOwnerAssignmentService - Example Usage")
    print("=" * 80)
    asyncio.run(main())
