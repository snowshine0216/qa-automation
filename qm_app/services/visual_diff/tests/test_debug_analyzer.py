# Add project root to path
import asyncio
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from qm_app.services.visual_diff.debug_analyzer import DebugModeAnalyzer
from qm_app.services.visual_diff.data_model import DebugAnalysisRequest


async def main():
    """Example usage of DebugModeAnalyzer with real test case"""

    # Create feature context (optional but recommended)
    # feature_context = FeatureChangeContext(
    #     change_description=""
    # )

    # Create debug analysis request with placeholder URLs
    # In real usage, these would be actual MinIO URLs or file paths
    debug_request = DebugAnalysisRequest(
        test_name="Snowtest",
        baseline_image_url="http://tec-l-1081462.labs.microstrategy.com:8080/job/testGM.T013_GM_ContextMenu_Element_Bubble/361/HTML_20Report/baselines/T03_ElementContextMenue/030_Calculation%20Absolute.png",
        actual_image_url="http://tec-l-1081462.labs.microstrategy.com:8080/job/testGM.T013_GM_ContextMenu_Element_Bubble/361/HTML_20Report/output/T03_ElementContextMenue/030_Calculation%20Absolute.png",
        # mismatch_url="https://example.com/mismatch/login-screen-diff.png",
        vision_model="openai/gpt-5.1-codex-mini",
        # feature_context=feature_context
    )

    # Create analyzer
    analyzer = DebugModeAnalyzer(debug_request=debug_request)

    try:
        # Run analysis
        print("Starting visual diff analysis...")
        print(f"Test Name: {debug_request.test_name}")
        print(f"Vision Model: {debug_request.vision_model}")
        print()

        result = await analyzer.analyze()

        print("\n" + "=" * 80)
        print("Analysis Result")
        print("=" * 80)
        print(f"Status: {result['status']}")
        print(f"Report ID: {result.get('report_id')}")
        print("=" * 80)

        # # Display usage metrics (cost tracking)
        # if 'usage_metrics' in result and result['usage_metrics']:
        #     metrics = result['usage_metrics']
        #     print("\nCost Metrics:")
        #     print(f"  Total Cost: ${metrics.get('total_cost', 0):.4f}")
        #     print(f"  Input Tokens: {metrics.get('prompt_tokens', 0):,}")
        #     print(f"  Output Tokens: {metrics.get('completion_tokens', 0):,}")
        #     print(f"  Total Tokens: {metrics.get('total_tokens', 0):,}")

        # # Display debug metrics (timing)
        # if 'debug_metrics' in result:
        #     debug = result['debug_metrics']
        #     print("\nTiming Metrics:")
        #     print(f"  Total Time: {debug.get('total_time_ms', 0):,} ms")
        #     print(f"  Image Load: {debug.get('image_load_time_ms', 0):,} ms")
        #     print(f"  Report Generation: {debug.get('report_generation_time_ms', 0):,} ms")

        # # Access summary report
        # if 'summary_report' in result:
        #     summary = result['summary_report']
        #     print("\nTest Results:")
        #     print(f"  Failed Tests: {summary.failed_tests}")
        #     print(f"  Passed Tests: {summary.passed_tests}")
        #     print(f"  Total Differences: {summary.total_differences}")

        #     if summary.category_counts:
        #         print("\n  Top Difference Categories:")
        #         for category, count in list(summary.category_counts.items())[:5]:
        #             print(f"    - {category}: {count} occurrence(s)")

        # # Display individual analysis result
        # if 'analysis_result' in result:
        #     analysis = result['analysis_result']
        #     print(f"\nTest Case: {analysis.test_case.scenario}")
        #     print(f"Total Differences Found: {analysis.total_differences}")

        #     if analysis.screenshot_analyses:
        #         print("\nScreenshot Analysis:")
        #         for img_analysis in analysis.screenshot_analyses:
        #             print(f"  Image: {img_analysis.screenshot_name}")
        #             if img_analysis.differences:
        #                 for diff in img_analysis.differences[:3]:  # Show first 3
        #                     print(f"    - [{diff.category}] {diff.description}")

    except Exception as e:
        print(f"\nError during analysis: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
