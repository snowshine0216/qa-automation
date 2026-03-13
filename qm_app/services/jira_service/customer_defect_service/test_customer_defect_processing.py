"""
Test script for customer defect processing service.

Usage:
    python test_customer_defect_processing.py
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_service import (
    CustomerDefectProcessingService
)
from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_models import (
    DefectCategory
)


async def test_single_category():
    """Test processing a single category."""
    print("=" * 80)
    print("Testing Single Category Processing")
    print("=" * 80)

    service = CustomerDefectProcessingService()

    # Test unscheduled defects
    print("\nProcessing UNSCHEDULED category...")
    result = await service.identify_defects_by_category_async(
        category=DefectCategory.UNSCHEDULED,
        assign_owners=True,
        use_cache=True
    )

    print("\nResults:")
    print(f"  Category: {result.category.value}")
    print(f"  Total Defects: {result.total_count}")
    print(f"  Assigned: {result.assigned_count}")
    print(f"  Unassigned: {result.unassigned_count}")
    print(f"  Processing Time: {result.processing_time_seconds:.2f}s")

    if result.errors:
        print(f"\n  Errors: {len(result.errors)}")
        for error in result.errors:
            print(f"    - {error}")

    if result.warnings:
        print(f"\n  Warnings: {len(result.warnings)}")
        for warning in result.warnings:
            print(f"    - {warning}")

    # Show sample defects
    if result.defects:
        print("\n  Sample Defects (first 3):")
        for defect in result.defects[:3]:
            print(f"    - {defect.key}: {defect.summary[:60]}...")
            print(f"      Proposed Owner: {defect.proposed_owner or 'Not Assigned'}")

    return result


async def test_all_categories():
    """Test processing all categories."""
    print("\n" + "=" * 80)
    print("Testing All Categories Processing")
    print("=" * 80)

    service = CustomerDefectProcessingService()

    print("\nProcessing all categories...")
    batch_result = await service.process_all_categories_async(
        assign_owners=True,
        use_cache=True
    )

    print(f"\n{batch_result.get_summary()}")

    print("\nCategory Details:")
    for category, result in batch_result.results_by_category.items():
        print(f"\n  {category.value}:")
        print(f"    Total: {result.total_count}")
        print(f"    Assigned: {result.assigned_count}")
        print(f"    Unassigned: {result.unassigned_count}")
        print(f"    Processing Time: {result.processing_time_seconds:.2f}s")

        if result.errors:
            print(f"    Errors: {len(result.errors)}")
        if result.warnings:
            print(f"    Warnings: {len(result.warnings)}")

    return batch_result


async def test_report_generation(batch_result):
    """Test report generation."""
    print("\n" + "=" * 80)
    print("Testing Report Generation")
    print("=" * 80)

    service = CustomerDefectProcessingService()

    print("\nGenerating reports...")
    import uuid
    job_id = f"test_{uuid.uuid4().hex[:8]}"

    report = await service.generate_processing_report_async(
        job_id=job_id,
        batch_result=batch_result,
        generate_excel=True,
        generate_json=True
    )

    print("\nReport Generated:")
    print(f"  Job ID: {report.job_id}")
    print(f"  Generated At: {report.report_generated_at}")
    print(f"  Excel File: {report.excel_file_path}")
    print(f"  JSON File: {report.json_file_path}")

    # Verify files exist
    from pathlib import Path
    if report.excel_file_path and Path(report.excel_file_path).exists():
        print(f"  ✓ Excel file created successfully")
    else:
        print(f"  ✗ Excel file not found")

    if report.json_file_path and Path(report.json_file_path).exists():
        print(f"  ✓ JSON file created successfully")
    else:
        print(f"  ✗ JSON file not found")

    return report


async def main():
    """Run all tests."""
    try:
        # Test 1: Single category
        result = await test_single_category()

        # Test 2: All categories
        batch_result = await test_all_categories()

        # Test 3: Report generation
        if batch_result.total_defects > 0:
            report = await test_report_generation(batch_result)
        else:
            print("\nSkipping report generation (no defects found)")

        print("\n" + "=" * 80)
        print("All Tests Completed Successfully!")
        print("=" * 80)

    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
