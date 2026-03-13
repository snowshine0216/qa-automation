from collections import defaultdict
import os
from typing import Dict, Any, List
from datetime import datetime
from pathlib import Path
import json

# append sys path to use get_attr function
import sys
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from qm_app.services.aba_v2.aba_analyze.prepare_report_data import PrepareReportData
from qm_app.utils.helper import get_attr

# Level ID mappings
LEVEL_ID_REGRESSION = [8, 67]
LEVEL_ID_ACCEPTANCE = [3, 66]


def get_level_name(level_id: int) -> str:
    """Get level name based on level_id"""
    if level_id in LEVEL_ID_REGRESSION:
        return "Regression"
    elif level_id in LEVEL_ID_ACCEPTANCE:
        return "Acceptance"
    else:
        return f"Level_{level_id}"


def format_scenario(scenario_data):
    """Custom Jinja2 filter to format scenario data properly"""
    if not scenario_data:
        return "N/A"

    try:
        # If it's already a string, try to parse it as JSON
        if isinstance(scenario_data, str):
            try:
                parsed = json.loads(scenario_data)
                if isinstance(parsed, list):
                    # Join list items with commas and limit length for display
                    formatted = ", ".join(str(item) for item in parsed)
                    if len(formatted) > 100:
                        return formatted[:97] + "..."
                    return formatted
                else:
                    # If it's not a list, convert to string
                    return str(parsed)[:100]
            except json.JSONDecodeError:
                # If it's not valid JSON, treat as plain string
                return str(scenario_data)[:100]
        elif isinstance(scenario_data, list):
            # Join list items with commas
            formatted = ", ".join(str(item) for item in scenario_data)
            if len(formatted) > 100:
                return formatted[:97] + "..."
            return formatted
        else:
            # Convert other types to string
            return str(scenario_data)[:100]
    except Exception:
        return str(scenario_data)[:100] if scenario_data else "N/A"


def format_scenario_for_modal(scenario_data):
    """Format scenario data for modal display"""
    if not scenario_data:
        return "No scenario data available"

    try:
        if isinstance(scenario_data, str):
            try:
                # Try to parse as JSON first
                parsed = json.loads(scenario_data)
                if isinstance(parsed, list):
                    # Join list items with newlines for better readability
                    return "\n".join(str(item) for item in parsed if item)
                else:
                    return str(parsed)
            except json.JSONDecodeError:
                # If it's not valid JSON, return as-is
                return scenario_data
        elif isinstance(scenario_data, list):
            # Join list items with newlines
            return "\n".join(str(item) for item in scenario_data if item)
        else:
            # Convert other types to string
            return str(scenario_data)
    except Exception as e:
        print(f"Error in format_scenario_for_modal: {e}")
        return str(scenario_data) if scenario_data else "No scenario data available"


def generate_test_summary_report(build_summary: List[Any], report_data: Dict[int, Dict[str, Any]], output_path: str = None, consolidate_status: int = 0) -> List[str]:
    """
    Generate HTML test summary reports from the new report_data structure and build_summary list.

    Args:
        build_summary: List of ABATestAnalysisSummary (raw build summary data)
        report_data: Output of ReportData.get_formatted_report_with_build_summary(build_summary)
        output_path: Optional path to save the HTML reports

    Returns:
        List[str]: The paths to the generated HTML reports
    """
    if not report_data:
        raise ValueError("Invalid report_data: empty or None")

    # Ensure reports directory exists
    output_dir = os.path.join(Path(__file__).parent.parent.parent, "reports")
    os.makedirs(output_dir, exist_ok=True)

    generated_reports = []

    # step 1. extract build summary data by level from build_summary list
    build_summary_by_level = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(int))))
    for summary in build_summary:
        level_id = get_attr(summary, 'level_id', 0)
        failure_type = get_attr(summary, 'failure_type', 0)

        # Only use failure_type 0 for overall build summary (same logic as in ReportData)
        if failure_type == 0:
            # Normalize level_id based on LEVEL_ID mappings
            if level_id in LEVEL_ID_REGRESSION:
                normalized_level_id = min(LEVEL_ID_REGRESSION)
            elif level_id in LEVEL_ID_ACCEPTANCE:
                normalized_level_id = min(LEVEL_ID_ACCEPTANCE)
            else:
                normalized_level_id = level_id

            build_summary_by_level[normalized_level_id]['build_summary'] = summary

        else:
            # retrive product_defect_num, automation_defect_num, others_num, need_manual_check_num for other level_id for build_summary_by_level
            build_summary_by_level[level_id][failure_type]['product_defect_num'] = get_attr(summary, 'product_defect_num', 0)
            build_summary_by_level[level_id][failure_type]['automation_defect_num'] = get_attr(summary, 'automation_defect_num', 0)
            build_summary_by_level[level_id][failure_type]['others_num'] = get_attr(summary, 'others_num', 0)
            build_summary_by_level[level_id][failure_type]['need_manual_check_num'] = get_attr(summary, 'need_manual_check_num', 0)

    # Generate a report for each level
    for level_id, level_data in report_data.items():
        level_name = get_level_name(level_id)

        # Extract build summary data for this level from the build_summary list
        build_summary_level_obj = build_summary_by_level.get(level_id)
        build_summary = build_summary_level_obj.get('build_summary', {})
        if not build_summary_level_obj:
            print(f"Warning: No build summary found for level_id {level_id}")
            continue
        new_failures_data = level_data.get(1, {})
        recurring_failures_data = level_data.get(2, {})
        recurring_similar_failures_data = level_data.get(3, {})
        history_recurring_failures_data = level_data.get(4, {})

        # Extract all failures from the test data structure
        def extract_all_failures(tests_dict):
            return [test_data for test_data in tests_dict.values()]

        new_failures = extract_all_failures(new_failures_data)
        recurring_failures = extract_all_failures(recurring_failures_data)
        similar_recurring_failures = extract_all_failures(recurring_similar_failures_data)
        history_recurring_failures = extract_all_failures(history_recurring_failures_data)

        # Calculate metrics
        passed_ratio = get_attr(build_summary, 'passed_ratio', 0)
        failed_ratio = get_attr(build_summary, 'failed_ratio', 0)
        mismatched_ratio = get_attr(build_summary, 'mismatched_ratio', 0)
        total_failed_ratio = failed_ratio + mismatched_ratio
        build_number = get_attr(build_summary, 'build_number', 'unknown')
        planned_tests = get_attr(build_summary, 'planned_tests', 0)
        completed_tests = get_attr(build_summary, 'completed_tests', 0)

        # Calculate failure counts
        total_failures = get_attr(build_summary, 'total_failures', 0)
        new_failures_count = get_attr(build_summary, 'newly_occurred_failures_num', 0)
        recurring_failures_count = get_attr(build_summary, 'old_failures_num', 0)
        history_recurring_failures_count = get_attr(build_summary, 'history_recurring_failures_num', 0)
        similar_recurring_failures_count = total_failures - new_failures_count - recurring_failures_count - history_recurring_failures_count

        # Determine color classes based on thresholds

        def get_color_class(ratio, is_pass=True):
            if is_pass:
                if ratio >= 90:
                    return "success"
                elif ratio >= 80:
                    return "warning"
                else:
                    return "danger"
            else:  # For failure metrics, invert the logic
                if ratio <= 10:
                    return "warning"
                else:
                    return "danger"

        pass_rate_color = get_color_class(passed_ratio, True)
        fail_rate_color = get_color_class(total_failed_ratio, False)

        # Prepare the template context
        context = {
            "consolidate_status": 'not consolidated' if consolidate_status == 0 else 'consolidated',
            "report_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "build_number": build_number,
            "level_name": level_name,
            "level_id": level_id,
            "planned_tests": planned_tests,
            "completed_tests": completed_tests,
            "passed_ratio": f"{passed_ratio:.2f}%",
            "passed_ratio_value": passed_ratio,
            "failed_ratio": f"{total_failed_ratio:.2f}%",
            "failed_ratio_value": total_failed_ratio,
            "pass_rate_color": pass_rate_color,
            "fail_rate_color": fail_rate_color,

            # Updated failure metrics to show 4 types
            "total_failures": total_failures,
            "newly_occurred_failures": new_failures_count,
            "recurring_failures_num": recurring_failures_count,
            "similar_recurring_failures_num": similar_recurring_failures_count,
            "history_recurring_failures_num": history_recurring_failures_count,

            # Add failure data for tables
            "new_failures": new_failures,
            "recurring_failures": recurring_failures,
            "similar_recurring_failures": similar_recurring_failures,
            "history_recurring_failures": history_recurring_failures,
        }

        # Use Django template rendering with standalone HTML generation
        from qm_app.utils.report_generator import generate_standalone_html

        # Render the HTML content using Django template system
        html_content = generate_standalone_html('aba/aba_report_standalone.html', context)

        # Save the HTML file - override previous report by using fixed filename
        if output_path is None:
            # build_number = get_attr(build_summary_level_obj, 'build_number', 'unknown')
            filename = f"aba_summary_{build_number}_{level_name}.html"
            level_output_path = os.path.join(output_dir, filename)
        else:
            level_output_path = output_path

        with open(level_output_path, "w") as f:
            f.write(html_content)

        generated_reports.append(level_output_path)

    return generated_reports


if __name__ == "__main__":
    # Example usage
    import sys
    import asyncio
    sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
    # from qm_app.services.aba.analysis_main import AnalysisMain

    async def generate_report_example():
        build_number = '11.5.0600.0105'
        consolidate_status = 0
        # use_existing_analysis = False
        # cache_key_prefix = 'aba_analysis_main_v1'
        prepare_report_data = PrepareReportData(build_number, consolidate_status)
        build_summary, analysis_result = await prepare_report_data.prepare()
        if not analysis_result:
            raise ValueError("No analysis result found")

        report_paths = generate_test_summary_report(build_summary, analysis_result, consolidate_status=consolidate_status)
        print(f"Test summary reports generated at: {report_paths}")

    asyncio.run(generate_report_example())
