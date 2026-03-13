"""
Example usage of the summarize_and_classify_results function
"""

import asyncio
from datetime import datetime
from qm_app.services.visual_diff.data_model import (
    AnalysisResult,
    TestCase,
    DifferenceDetail,
    DifferenceCategory,
    SeverityLevel,
    ReportType,
)
from qm_app.services.visual_diff.report_generator import summarize_and_classify_results


async def example_usage():
    """Example of how to use the summarize_and_classify_results function"""

    # Create sample test cases
    test_case_1 = TestCase(
        test_id="#16",
        scenario="Dossier_Automation/GM.T077_Chapter_1",
        test_url="https://example.com/test/16",
        match_result="Fail",
        compare_result="Fail",
        baseline_image_url=["https://example.com/baseline1.png"],
        current_image_url=["https://example.com/current1.png"],
        report_type=ReportType.HTML_REPORT,
    )

    test_case_2 = TestCase(
        test_id="#17",
        scenario="Dossier_Automation/GM.T077_Chapter_2",
        test_url="https://example.com/test/17",
        match_result="Fail",
        compare_result="Fail",
        baseline_image_url=["https://example.com/baseline2.png"],
        current_image_url=["https://example.com/current2.png"],
        report_type=ReportType.HTML_REPORT,
    )

    # Create sample differences
    diff_1 = DifferenceDetail(
        category=DifferenceCategory.NUMBER_FORMAT,
        confidence=0.95,
        location_description="Top-right corner, stacked bar labels",
        screenshot_name="StackedBarTotal_NumberFormat_Chapter_1_panel_2.png",
        baseline_value="$1,234.56",
        current_value="€1.234,56",
        summary="Currency symbol and decimal separator changed",
    )

    diff_2 = DifferenceDetail(
        category=DifferenceCategory.COLOR_DEVIATION,
        confidence=0.88,
        location_description="Center area, line chart series",
        screenshot_name="LineChart_ColorDeviation_Chapter_2_panel_1.png",
        baseline_value="RGB(255, 0, 0)",
        current_value="RGB(200, 0, 0)",
        summary="Red color intensity decreased",
    )

    # Create sample analysis results
    analysis_result_1 = AnalysisResult(
        test_case=test_case_1,
        differences=[diff_1],
        total_differences=1,
        severity=SeverityLevel.HIGH,
        test_likely_passed=False,
        vision_model="nvidia/nemotron-nano-12b-v2-vl:free",
        vision_analysis_time=3500,
    )

    analysis_result_2 = AnalysisResult(
        test_case=test_case_2,
        differences=[diff_2],
        total_differences=1,
        severity=SeverityLevel.MEDIUM,
        test_likely_passed=False,
        vision_model="nvidia/nemotron-nano-12b-v2-vl:free",
        vision_analysis_time=2800,
    )

    analysis_results = [analysis_result_1, analysis_result_2]

    # Call the summarize_and_classify_results function
    print("Starting analysis and classification...")
    report_url = "https://jenkins.example.com/job/visual-regression/123/"
    report_date = datetime.now()

    try:
        visual_diff_report, summary_analysis = await summarize_and_classify_results(
            analysis_results=analysis_results,
            report_url=report_url,
            report_date=report_date,
        )

        print("\n✅ Successfully created report!")
        print(f"Report ID: {visual_diff_report.id}")
        print(f"Total Tests: {visual_diff_report.total_tests}")
        print(f"Failed Tests: {visual_diff_report.failed_tests}")
        print(f"Passed Tests: {visual_diff_report.passed_tests}")
        print(f"\nSummary Analysis ID: {summary_analysis.id}")
        print(f"Overall Severity: {summary_analysis.overall_severity}")
        print(f"Total Differences Found: {summary_analysis.total_differences_found}")
        print(f"Risk Assessment: {summary_analysis.risk_assessment[:100]}...")

    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # Run the example
    asyncio.run(example_usage())
