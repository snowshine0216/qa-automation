from django.shortcuts import render
from django.http import JsonResponse, Http404
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from asgiref.sync import sync_to_async

import json
import asyncio
from datetime import datetime
from typing import Dict, Any, List
from collections import defaultdict
from pathlib import Path

# Import your existing functions and classes
from qm_app.services.aba_v2.aba_analyze.prepare_report_data import PrepareReportData
from qm_app.utils.helper import get_attr
from qm_app.utils.report_generator import generate_standalone_html


# Level ID mappings (from your original script)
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


def get_color_class(ratio, is_pass=True):
    """Determine color class based on ratio thresholds"""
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


def prepare_report_context(build_summary: List[Any], report_data: Dict[int, Dict[str, Any]], level_id: int, consolidate_status: int = 0) -> Dict[str, Any]:
    """
    Prepare template context for a specific level
    """
    level_name = get_level_name(level_id)

    # Extract build summary data by level from build_summary list
    build_summary_by_level = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(int))))
    for summary in build_summary:
        summary_level_id = get_attr(summary, 'level_id', 0)
        failure_type = get_attr(summary, 'failure_type', 0)

        # Only use failure_type 0 for overall build summary (same logic as in ReportData)
        if failure_type == 0:
            # Normalize level_id based on LEVEL_ID mappings
            if summary_level_id in LEVEL_ID_REGRESSION:
                normalized_level_id = min(LEVEL_ID_REGRESSION)
            elif summary_level_id in LEVEL_ID_ACCEPTANCE:
                normalized_level_id = min(LEVEL_ID_ACCEPTANCE)
            else:
                normalized_level_id = summary_level_id

            build_summary_by_level[normalized_level_id]['build_summary'] = summary

    # Get level data
    level_data = report_data.get(level_id, {})
    build_summary_level_obj = build_summary_by_level.get(level_id)
    build_summary_obj = build_summary_level_obj.get('build_summary', {}) if build_summary_level_obj else {}

    if not build_summary_level_obj:
        raise Http404(f"No build summary found for level_id {level_id}")

    # Extract failure data
    new_failures_data = level_data.get(1, {})
    recurring_failures_data = level_data.get(2, {})
    recurring_similar_failures_data = level_data.get(3, {})
    not_run_data = level_data.get(4, {})

    # Extract and process failures from the test data structure

    def extract_and_process_failures(tests_dict):
        all_failures = []
        for test_data in tests_dict.values():
            # Group failures by test name and sort by OS
            if isinstance(test_data, list):
                # Sort each test group by OS
                sorted_group = sorted(test_data, key=lambda x: get_attr(x, 'os', 'N/A'))
                all_failures.append(sorted_group)

                # Debug: Check the first failure object structure
                if sorted_group and not hasattr(extract_and_process_failures, '_debug_logged'):
                    first_failure = sorted_group[0]
                    print(f"DEBUG: First failure type: {type(first_failure)}")
                    if hasattr(first_failure, '__dict__'):
                        sample_attrs = list(first_failure.__dict__.keys())[:10]
                        print(f"DEBUG: Sample ORM attrs: {sample_attrs}")
                    elif isinstance(first_failure, dict):
                        sample_keys = list(first_failure.keys())[:10]
                        print(f"DEBUG: Sample dict keys: {sample_keys}")

                    # Check specific attributes we need
                    for attr in ['os', 'tot_nbr', 'tot_nbr_passed']:
                        value = get_attr(first_failure, attr, 'NOT_FOUND')
                        print(f"DEBUG: {attr} = {value} (type: {type(value)})")

                    extract_and_process_failures._debug_logged = False
            else:
                all_failures.append([test_data])
        return all_failures

    new_failures = extract_and_process_failures(new_failures_data)
    recurring_failures = extract_and_process_failures(recurring_failures_data)
    similar_recurring_failures = extract_and_process_failures(recurring_similar_failures_data)
    history_recurring_failures = extract_and_process_failures(not_run_data)

    # Calculate metrics
    passed_ratio = get_attr(build_summary_obj, 'passed_ratio', 0)
    failed_ratio = get_attr(build_summary_obj, 'failed_ratio', 0)
    mismatched_ratio = get_attr(build_summary_obj, 'mismatched_ratio', 0)
    total_failed_ratio = failed_ratio + mismatched_ratio
    build_number = get_attr(build_summary_obj, 'build_number', 'unknown')
    planned_tests = get_attr(build_summary_obj, 'planned_tests', 0)
    completed_tests = get_attr(build_summary_obj, 'completed_tests', 0)

    # Calculate failure counts
    total_failures = get_attr(build_summary_obj, 'total_failures', 0)
    new_failures_count = get_attr(build_summary_obj, 'newly_occurred_failures_num', 0)
    recurring_failures_count = get_attr(build_summary_obj, 'old_failures_num', 0)
    history_recurring_failures_count = get_attr(build_summary_obj, 'history_recurring_failures_num', 0)
    similar_recurring_failures_count = total_failures - new_failures_count - recurring_failures_count - history_recurring_failures_count

    # Determine color classes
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
        "history_recurring_failures": history_recurring_failures,  # actually not run data
    }

    return context


@csrf_exempt
@require_http_methods(["GET"])
async def aba_report_view(request, build_number: str, level_id: int):
    """
    Django view to generate and display ABA test report for a specific build and level
    """
    try:
        # Get consolidate status from query params (default to 0)
        consolidate_status = int(request.GET.get('consolidate_status', 0))

        # Prepare report data
        prepare_report_data = PrepareReportData(build_number, consolidate_status)

        # Run async function
        build_summary, analysis_result = await prepare_report_data.prepare()

        if not analysis_result:
            raise Http404("No analysis result found")

        # Check if level_id exists in the report data
        if level_id not in analysis_result:
            available_levels = list(analysis_result.keys())
            raise Http404(f"Level {level_id} not found. Available levels: {available_levels}")

        # Prepare context for the specific level
        context = prepare_report_context(build_summary, analysis_result, level_id, consolidate_status)
        context['current_section'] = 'aba_reports'

        # Render the template
        return await sync_to_async(render)(request, 'aba/aba_report_template_final.html', context)

    except Exception as e:
        return JsonResponse({
            'error': str(e),
            'build_number': build_number,
            'level_id': level_id
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
async def aba_report_list_view(request, build_number: str):
    """
    Django view to list all available reports for a build
    """
    try:
        # Get consolidate status from query params (default to 0)
        consolidate_status = int(request.GET.get('consolidate_status', 0))

        # Prepare report data
        prepare_report_data = PrepareReportData(build_number, consolidate_status)

        # Run async function
        build_summary, analysis_result = await prepare_report_data.prepare()

        if not analysis_result:
            raise Http404("No analysis result found")

        # Prepare list of available reports
        reports = []
        for level_id in analysis_result.keys():
            level_name = get_level_name(level_id)
            reports.append({
                'level_id': level_id,
                'level_name': level_name,
                'url': f'/aba/reports/{build_number}/{level_id}/?consolidate_status={consolidate_status}'
            })

        context = {
            'build_number': build_number,
            'consolidate_status': consolidate_status,
            'reports': reports,
            'report_time': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'current_section': 'aba_reports'
        }

        return await sync_to_async(render)(request, 'aba/aba_report_list.html', context)

    except Exception as e:
        return JsonResponse({
            'error': str(e),
            'build_number': build_number
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def generate_aba_report_api(request):
    """
    API endpoint to generate ABA reports programmatically and save them as HTML files
    """
    try:
        data = json.loads(request.body)
        build_number = data.get('build_number')
        consolidate_status = data.get('consolidate_status', 0)
        level_ids = data.get('level_ids', [])  # Optional: specific levels to generate

        if not build_number:
            return JsonResponse({'error': 'build_number is required'}, status=400)

        # Prepare report data
        prepare_report_data = PrepareReportData(build_number, consolidate_status)

        # Run async function
        build_summary, analysis_result = await prepare_report_data.prepare()

        if not analysis_result:
            return JsonResponse({'error': 'No analysis result found'}, status=404)

        # Create reports directory if it doesn't exist
        reports_dir = Path(__file__).parent.parent.parent / "reports"
        reports_dir.mkdir(exist_ok=True)

        # Generate reports for specified levels or all available levels
        target_levels = level_ids if level_ids else list(analysis_result.keys())
        generated_reports = []
        report_paths = []

        consolidate_suffix = "consolidated" if consolidate_status == 1 else "not_consolidated"

        for level_id in target_levels:
            if level_id not in analysis_result:
                continue

            # Prepare context for the specific level
            context = prepare_report_context(build_summary, analysis_result, level_id, consolidate_status)

            # Generate standalone HTML with embedded CSS/JS from static files
            html_content = generate_standalone_html('aba/aba_report_standalone.html', context)

            # Generate filename: aba_summary_build_number_level_name.html (simplified naming)
            # New format removes level_id and consolidation status for cleaner names
            # Examples: aba_summary_11.5.0700.0074_Regression.html, aba_summary_11.5.0700.0074_Acceptance.html
            level_name = get_level_name(level_id)
            filename = f"aba_summary_{build_number}_{level_name}.html"
            file_path = reports_dir / filename

            # Save the HTML file
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(html_content)

            report_url = f'/aba/reports/{build_number}/{level_id}/?consolidate_status={consolidate_status}'

            generated_reports.append({
                'level_id': level_id,
                'level_name': level_name,
                'url': report_url,
                'file_path': str(file_path),
                'filename': filename
            })

            report_paths.append(str(file_path))

        return JsonResponse({
            'success': True,
            'status': 'success',
            'message': f'Generated {len(generated_reports)} reports for build {build_number}',
            'build_number': build_number,
            'consolidate_status': consolidate_status,
            'generated_reports': generated_reports,
            'report_paths': report_paths,
            'report_count': len(generated_reports),
            'report_files': report_paths  # Add this for frontend compatibility
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
            'status': 'error'
        }, status=500)
