"""
ABA Consolidation views.

This module provides views for the ABA consolidation analysis functionality,
including comprehensive reports with QE consolidation, defective tests, and unstable tests analysis.
"""

import os
import tempfile
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from asgiref.sync import sync_to_async
import base64

from qm_app.utils.logger import app_logger as logger
from qm_app.services.aba_v2.aba_tests_pattern.reporter import generate_comprehensive_report


async def async_render(request, template_name, context=None):
    """Async wrapper for Django's render function"""
    return await sync_to_async(render)(request, template_name, context)


@login_required(login_url='login')
async def aba_consolidation_home(request):
    """
    Render the ABA Consolidation analysis home page.

    This page displays comprehensive reports including:
    - QE consolidation analysis
    - Most defective tests
    - Most unstable tests by QE

    Args:
        request: The Django request object

    Returns:
        The rendered HTML template with consolidation report data
    """
    logger.info("Loading ABA Consolidation analysis page")

    try:
        # Create temporary directory for chart outputs
        with tempfile.TemporaryDirectory() as temp_dir:
            # Generate comprehensive report (no top_n limit, filtered by ratios)
            comprehensive_result = await sync_to_async(generate_comprehensive_report)(temp_dir, top_n=50)

            # Convert chart files to base64 for embedding in HTML
            chart_data = {}

            # QE Consolidation charts
            qe_consolidation = comprehensive_result.get("qe_consolidation", {})
            if isinstance(qe_consolidation, dict):
                bar_chart_path = qe_consolidation.get("bar_chart")
                heatmap_path = qe_consolidation.get("heatmap")

                if bar_chart_path and os.path.exists(bar_chart_path):
                    with open(bar_chart_path, "rb") as f:
                        chart_data["qe_bar_chart"] = base64.b64encode(f.read()).decode()

                # Heatmap generation has been disabled, so skip loading heatmap
                if heatmap_path and os.path.exists(heatmap_path):
                    with open(heatmap_path, "rb") as f:
                        chart_data["qe_heatmap"] = base64.b64encode(f.read()).decode()

            # Defective Tests chart
            defective_tests = comprehensive_result.get("defective_tests", {})
            if isinstance(defective_tests, dict):
                defective_chart_path = defective_tests.get("bar_chart")
                if defective_chart_path and os.path.exists(defective_chart_path):
                    with open(defective_chart_path, "rb") as f:
                        chart_data["defective_tests_chart"] = base64.b64encode(f.read()).decode()

            # Unstable Tests by QE chart
            unstable_tests = comprehensive_result.get("unstable_tests_by_qe", {})
            if isinstance(unstable_tests, dict):
                unstable_chart_path = unstable_tests.get("bar_chart")
                if unstable_chart_path and os.path.exists(unstable_chart_path):
                    with open(unstable_chart_path, "rb") as f:
                        chart_data["unstable_tests_chart"] = base64.b64encode(f.read()).decode()

        context = {
            'current_section': 'aba_consolidation',
            'page_title': 'ABA Consolidation Analysis',
            'comprehensive_result': comprehensive_result,
            'chart_data': chart_data,
        }

        return await async_render(request, 'aba/aba_consolidation.html', context)

    except Exception as e:
        logger.error(f"Error loading ABA Consolidation analysis: {str(e)}")
        context = {
            'current_section': 'aba_consolidation',
            'page_title': 'ABA Consolidation Analysis - Error',
            'error_message': f'Failed to load consolidation analysis: {str(e)}',
        }
        return await async_render(request, 'aba/aba_consolidation.html', context)


@require_http_methods(["GET"])
async def aba_consolidation_api(request):
    """
    API endpoint to get ABA consolidation data as JSON.

    Query Parameters:
        top_n (int): Not used anymore, filtering is done by ratios (>30%)

    Returns:
        JsonResponse: Comprehensive consolidation report data
    """
    logger.info("ABA Consolidation API called")

    try:
        # Get top_n parameter from query string (legacy parameter, not used for filtering)
        top_n = int(request.GET.get('top_n', 50))
        if top_n <= 0 or top_n > 100:
            top_n = 50  # Default fallback

        # Create temporary directory for chart outputs
        with tempfile.TemporaryDirectory() as temp_dir:
            # Generate comprehensive report (filtered by ratios, not top_n)
            comprehensive_result = await sync_to_async(generate_comprehensive_report)(temp_dir, top_n=top_n)

            # Remove file paths from response for API
            qe_consolidation = comprehensive_result.get("qe_consolidation")
            if isinstance(qe_consolidation, dict):
                qe_consolidation.pop("bar_chart", None)
                qe_consolidation.pop("heatmap", None)

            defective_tests = comprehensive_result.get("defective_tests")
            if isinstance(defective_tests, dict):
                defective_tests.pop("bar_chart", None)

            unstable_tests_by_qe = comprehensive_result.get("unstable_tests_by_qe")
            if isinstance(unstable_tests_by_qe, dict):
                unstable_tests_by_qe.pop("bar_chart", None)

        return JsonResponse({
            'status': 'success',
            'data': comprehensive_result,
            'top_n': top_n
        })

    except ValueError as ve:
        logger.error(f"Invalid parameter in ABA Consolidation API: {str(ve)}")
        return JsonResponse({
            'status': 'error',
            'message': f'Invalid parameter: {str(ve)}'
        }, status=400)

    except Exception as e:
        logger.error(f"Error in ABA Consolidation API: {str(e)}")
        return JsonResponse({
            'status': 'error',
            'message': f'Failed to generate consolidation report: {str(e)}'
        }, status=500)
