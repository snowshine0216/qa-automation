"""
ABA Test Analysis views.

This module provides views for the ABA test analysis functionality,
including the main analysis page and report viewer.
"""

import json
from pathlib import Path
from django.shortcuts import render
from django.http import HttpResponse, JsonResponse, HttpResponseNotFound
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from asgiref.sync import sync_to_async
import httpx
import datetime
from django.urls import reverse
from django.db import connection
from django.contrib.auth.decorators import login_required


from qm_app.utils.logger import app_logger as logger
from qm_app.models.aba_models import ABABuildResult


@login_required(login_url='login')
async def aba_test_analysis(request):
    """
    Render the ABA test analysis page.

    This page provides a UI for interacting with all the ABA analysis APIs.

    Args:
        request: The Django request object

    Returns:
        The rendered HTML template
    """
    logger.info("Loading ABA test analysis page")

    # Get the latest branches and builds with proper connection management
    try:
        def get_latest_branches_with_retry(max_retries=3):
            """Get latest branches with connection retry logic"""
            for attempt in range(max_retries):
                try:
                    # Ensure fresh connection
                    connection.ensure_connection()

                    # Get the 3 latest distinct branches (ordered newest first)
                    result = list(
                        ABABuildResult.objects.order_by('-branch')
                        .distinct('branch')  # Ensure uniqueness
                        .values_list('branch', flat=True)[:3]  # Limit to 3
                    )
                    return result
                except Exception as e:
                    error_str = str(e).lower()
                    is_connection_error = any(keyword in error_str for keyword in [
                        'connection already closed', 'connection', 'timeout', 'lost connection'
                    ])

                    if is_connection_error and attempt < max_retries - 1:
                        logger.warning(f"Connection error getting branches (attempt {attempt + 1}/{max_retries}): {str(e)}")
                        connection.close()  # Force new connection
                        continue
                    else:
                        raise

        def get_branch_builds_with_retry(branch, max_retries=3):
            """Get builds for a branch with connection retry logic"""
            for attempt in range(max_retries):
                try:
                    # Ensure fresh connection
                    connection.ensure_connection()

                    # Filter builds that start with this branch prefix
                    result = list(ABABuildResult.objects.filter(branch=branch)
                                  .order_by('-build_number')
                                  .distinct('build_number')
                                  .filter(level_id__in=[8, 3, 67, 66])
                                  .values_list('build_number', flat=True)[:5])
                    return result
                except Exception as e:
                    error_str = str(e).lower()
                    is_connection_error = any(keyword in error_str for keyword in [
                        'connection already closed', 'connection', 'timeout', 'lost connection'
                    ])

                    if is_connection_error and attempt < max_retries - 1:
                        logger.warning(f"Connection error getting builds for {branch} (attempt {attempt + 1}/{max_retries}): {str(e)}")
                        connection.close()  # Force new connection
                        continue
                    else:
                        raise

        # Get latest branches with retry logic
        latest_branches = await sync_to_async(get_latest_branches_with_retry)()
        logger.info(f"Latest branches: {latest_branches}")

        # Get the latest 5 builds for each branch
        grouped_builds = {}
        for branch in latest_branches:
            branch_builds = await sync_to_async(get_branch_builds_with_retry)(branch)
            grouped_builds[branch] = branch_builds

    except Exception as e:
        logger.error(f"Error fetching and grouping builds: {str(e)}")
        grouped_builds = {}

    # If there are no builds in the database, use some default examples
    if not grouped_builds:
        grouped_builds = {
            "11.5.0500": ["11.5.0500.0034", "11.5.0500.0033", "11.5.0500.0032", "11.5.0500.0031", "11.5.0500.0030"],
            "11.5.0400": ["11.5.0400.0025", "11.5.0400.0024", "11.5.0400.0023", "11.5.0400.0022", "11.5.0400.0021"]
        }

    # Get list of existing reports - show only latest for each build number
    try:
        reports_list = await sync_to_async(get_all_reports)()
    except Exception as e:
        logger.error(f"Error fetching reports list: {str(e)}")
        reports_list = []

    return await sync_to_async(render)(request, 'aba/aba_analysis.html', {
        'page_title': 'ABA Test Analysis',
        'current_section': 'aba_analysis',
        'cache_bust_version': '20241207_v8_final_clean',  # Update this when CSS changes
        'grouped_builds': grouped_builds,
        'reports': reports_list[:10],  # Show only the 10 most recent
        'api_endpoints': {
            'migration': [
                {'name': 'Sync Builds', 'endpoint': '/api/aba/sync-builds', 'description': 'Sync builds within a range'},
                {'name': 'Sync Tests', 'endpoint': '/api/aba/sync-tests', 'description': 'Sync test results for specific builds'},
                {'name': 'Sync Notes', 'endpoint': '/api/aba/sync-notes', 'description': 'Sync test notes only'},
            ],
            'analysis': [
                {'name': 'Store RAG Data', 'endpoint': '/api/aba/store-rag-data', 'description': 'Store RAG data for test results'},
                {'name': 'Prepare Analysis Data', 'endpoint': '/api/aba/prepare-analysis-data', 'description': 'Prepare analysis data using PreparationMain'},
                {'name': 'Analyze Notes', 'endpoint': '/api/aba/analyze-note', 'description': 'Analyze and categorize notes'},
                {'name': 'Analyze Build', 'endpoint': '/api/aba/analyze-build', 'description': 'Analyze a specific build'},
                {'name': 'Analyze History', 'endpoint': '/api/aba/analyze-history', 'description': 'Analyze historical data'},
            ],
            'reporting': [
                {'name': 'Prepare Report Data', 'endpoint': '/api/aba/prepare-report-data', 'description': 'Prepare report data for a build'},
                {'name': 'Generate Report (Legacy)', 'endpoint': '/api/aba/generate-report', 'description': 'Generate HTML report for a build (legacy)'},
                {'name': 'Generate Report Files', 'endpoint': '/aba/api/generate/', 'description': 'Generate and save HTML report files to disk'},
            ]
        }
    })


def get_all_reports():
    """
    Get all available ABA test reports with metadata.

    Returns:
        List of report dictionaries with metadata
    """
    reports_dir = Path(__file__).parent.parent.parent / "reports"

    def get_reports_with_retry(max_retries=2):
        """Get reports list with file system access"""
        try:
            # Get today's date for template
            today = datetime.datetime.now().date()
            today_str = today.strftime("%Y%m%d")

            # Scan the reports directory for both old and new format files
            old_pattern_files = list(reports_dir.glob("test_summary_*.html"))
            new_pattern_files = list(reports_dir.glob("aba_summary_*.html"))

            all_reports = []

            # Process old format files (test_summary_*)
            for f in old_pattern_files:
                if f.is_file():
                    parts = f.name.split('_')
                    all_reports.append({
                        "path": str(f.absolute()),
                        "name": f.name,
                        "build": parts[2] if len(parts) > 2 else "Unknown",
                        "date": datetime.datetime.fromtimestamp(f.stat().st_mtime),
                        "has_timestamp": len(parts) > 3 and parts[3].replace('.html', '').isdigit(),
                        "datetime_str": parts[2] + "_" + parts[3].split('.')[0]
                        if len(parts) > 3 and parts[3].replace('.html', '').isdigit() else "",
                        "level_name": parts[3].replace('.html', '') if len(parts) == 4 and not parts[3].replace('.html', '').isdigit() else
                        parts[3] + "_" + parts[4].replace('.html', '') if len(parts) == 5 and parts[4].replace('.html', '') == 'level' else "",
                        "is_today": parts[3].startswith(today_str) if len(parts) > 3 and parts[3].replace('.html', '').isdigit() else False
                    })

            # Process new format files (aba_summary_build_level.html)
            for f in new_pattern_files:
                if f.is_file():
                    parts = f.name.split('_')
                    all_reports.append({
                        "path": str(f.absolute()),
                        "name": f.name,
                        "build": parts[2] if len(parts) > 2 else "Unknown",
                        "date": datetime.datetime.fromtimestamp(f.stat().st_mtime),
                        "has_timestamp": False,  # New format doesn't use timestamps
                        "datetime_str": "",
                        "level_name": parts[3].replace('.html', '') if len(parts) > 3 else "",
                        "is_today": f.stat().st_mtime > (datetime.datetime.now() - datetime.timedelta(days=1)).timestamp()
                    })

            # Debug to help understand the structure of reports
            logger.info(f"Found {len(all_reports)} total reports")

            # Separate timestamped and non-timestamped reports
            timestamped_reports = [r for r in all_reports if r["has_timestamp"]]
            non_timestamped_reports = [r for r in all_reports if not r["has_timestamp"]]

            logger.info(f"Timestamped reports: {len(timestamped_reports)}, Non-timestamped reports: {len(non_timestamped_reports)}")

            # For timestamped reports, group by build number and keep only the latest
            build_reports = {}
            for report in timestamped_reports:
                build = report["build"]
                # Use datetime string from filename for more accurate sorting
                if build not in build_reports or report["datetime_str"] > build_reports[build]["datetime_str"]:
                    build_reports[build] = report

            # Combine latest timestamped reports with all non-timestamped reports
            reports_list = list(build_reports.values()) + non_timestamped_reports

            # Sort by creation timestamp (date) first, then by build number, newest first
            reports_list.sort(key=lambda x: (x["date"], x["build"]), reverse=True)

            logger.info(f"Found {len(reports_list)} distinct build reports")
            return reports_list
        except Exception as e:
            logger.error(f"Error reading reports directory: {str(e)}")
            return []

    return get_reports_with_retry()


@require_http_methods(["GET"])
async def view_report(request):
    """
    View an existing ABA test report or show all available reports.

    Args:
        request: The Django request object

    Returns:
        The HTML content of the specific report, or a listing page of all reports
    """
    report_path = request.GET.get('path')

    # If no path is provided, show the listing of all reports
    if not report_path:
        logger.info("Loading all reports listing page")
        try:
            reports_list = get_all_reports()

            context = {
                'reports': reports_list,
                'page_title': 'All ABA Test Reports',
                'current_section': 'aba_reports'
            }

            return await sync_to_async(render)(request, 'aba/aba_report_list_all.html', context)

        except Exception as e:
            logger.error(f"Error loading reports list: {str(e)}")
            return JsonResponse({
                "status": "error",
                "message": f"Error loading reports list: {str(e)}"
            }, status=500)

    # Handle specific report path
    logger.info(f"Loading report at path: {report_path}")

    try:
        # Convert the path to a Path object
        path_obj = Path(report_path)

        # Ensure the report file exists
        if not path_obj.exists():
            logger.error(f"Report not found at path: {report_path}")
            return HttpResponseNotFound("Report not found")

        # Ensure it's an HTML file in the reports directory
        if not report_path.endswith('.html'):
            logger.warning(f"Invalid file type requested: {report_path}")
            return JsonResponse({
                "status": "error",
                "message": "Invalid file type"
            }, status=403)

        # Read and return the report content
        with open(path_obj, 'r') as f:
            report_content = f.read()

        return HttpResponse(report_content, content_type='text/html')

    except Exception as e:
        logger.error(f"Error loading report: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Error loading report: {str(e)}"
        }, status=500)


@require_http_methods(["GET"])
async def get_builds(request):
    """
    Get a list of available builds for analysis.

    Args:
        request: The Django request object

    Returns:
        JsonResponse with the list of builds
    """
    try:
        def get_builds_with_retry(max_retries=3):
            """Get builds list with connection retry logic"""
            for attempt in range(max_retries):
                try:
                    # Ensure fresh connection
                    connection.ensure_connection()

                    # Get all builds from the database with their details
                    result = list(ABABuildResult.objects.order_by('-build_number').values(
                        'build_number', 'build_date', 'is_active'
                    )[:50])  # Limit to 50 most recent builds
                    return result
                except Exception as e:
                    error_str = str(e).lower()
                    is_connection_error = any(keyword in error_str for keyword in [
                        'connection already closed', 'connection', 'timeout', 'lost connection'
                    ])

                    if is_connection_error and attempt < max_retries - 1:
                        logger.warning(f"Connection error getting builds (attempt {attempt + 1}/{max_retries}): {str(e)}")
                        connection.close()  # Force new connection
                        continue
                    else:
                        raise

        # Get builds with retry logic
        builds = await sync_to_async(get_builds_with_retry)()

        # Format the response
        formatted_builds = [
            {
                "build_number": build["build_number"],
                "date": build["build_date"].strftime("%Y-%m-%d") if build["build_date"] else "N/A",
                "status": "Active" if build["is_active"] else "Inactive"
            }
            for build in builds
        ]

        return JsonResponse({
            "status": "success",
            "builds": formatted_builds
        })

    except Exception as e:
        logger.error(f"Error fetching builds: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Error fetching builds: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def run_analysis_workflow(request):
    """
    Run the full analysis workflow for a specific build.

    This is a coordinating function that calls the individual API endpoints
    in sequence and redirects to the report when done.

    Args:
        request: The Django request object

    Returns:
        Redirects to the report view or returns error as JSON
    """
    try:
        # Parse request data
        data = json.loads(request.body) if request.body else {}
        build_number = data.get('build_number')
        consolidate_status = data.get('consolidate_status', 0)

        if not build_number:
            return JsonResponse({
                "status": "error",
                "message": "build_number is required"
            }, status=400)

        # Create the base URL for API calls (same host as current request)
        host = request.get_host()
        scheme = request.scheme
        base_url = f"{scheme}://{host}"

        # Make async HTTP requests to our APIs - this is more efficient than
        # calling the functions directly because it follows the API contract
        async with httpx.AsyncClient(timeout=300.0) as client:
            # Step 1: Prepare analysis data
            logger.info(f"Workflow: Preparing analysis data for build {build_number} with consolidate_status {consolidate_status}")
            prepare_response = await client.post(
                f"{base_url}/api/aba/prepare-analysis-data",
                json={
                    "build_number": build_number,
                    "consolidate_status": consolidate_status
                },
                timeout=7200.0  # 2 hours timeout for this step,
            )

            if prepare_response.status_code != 200:
                logger.error(f"Error preparing analysis: {prepare_response.text}")
                return JsonResponse({
                    "status": "error",
                    "message": f"Error preparing analysis: {prepare_response.text}"
                }, status=500)

            # Step 2: Generate report using new ABA report API
            logger.info(f"Workflow: Generating report files for build {build_number} with consolidate_status {consolidate_status}")
            report_response = await client.post(
                f"{base_url}/aba/api/generate/",
                json={
                    "build_number": build_number,
                    "consolidate_status": consolidate_status
                },
                timeout=3600.0  # 1 hour timeout for this step,
            )

            if report_response.status_code != 200:
                logger.error(f"Error generating report: {report_response.text}")
                return JsonResponse({
                    "status": "error",
                    "message": f"Error generating report: {report_response.text}"
                }, status=500)

            # Extract the report data from the response
            report_data = report_response.json()
            report_paths = report_data.get("report_paths", [])
            generated_reports = report_data.get("generated_reports", [])

            if not report_paths:
                return JsonResponse({
                    "status": "error",
                    "message": "No report paths in response"
                }, status=500)

            # Use the first report for the view URL (user can navigate to others)
            first_report_path = report_paths[0] if isinstance(report_paths, list) else report_paths

            # Extract tracker statistics from prepare_response for display
            prepare_data = prepare_response.json()
            tracker_stats = prepare_data.get("tracker_stats")

            # Return the URL to view the first report using the named URL pattern
            response_data = {
                "status": "success",
                "message": f"Analysis completed for build {build_number} (generated {len(report_paths)} report files)",
                "report_url": f"{reverse('aba_view_report')}?path={first_report_path}",
                "report_paths": report_paths,
                "generated_reports": generated_reports,
                "report_count": len(report_paths) if isinstance(report_paths, list) else 1
            }

            # Add tracker statistics if available
            if tracker_stats:
                response_data["tracker_stats"] = tracker_stats

            return JsonResponse(response_data)

    except Exception as e:
        logger.error(f"Error in analysis workflow: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Error in analysis workflow: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def call_api_endpoint(request):
    """
    Generic handler to call any ABA API endpoint and return the result.

    Args:
        request: The Django request object

    Returns:
        The JSON response from the API endpoint
    """
    try:
        # Parse request data
        data = json.loads(request.body) if request.body else {}
        endpoint = data.get('endpoint')
        payload = data.get('payload', {})

        if not endpoint:
            return JsonResponse({
                "status": "error",
                "message": "endpoint is required"
            }, status=400)

        # Create the base URL for API calls (same host as current request)
        host = request.get_host()
        scheme = request.scheme
        base_url = f"{scheme}://{host}"

        # Make async HTTP request to the API with very long timeout for analysis endpoints
        timeout_config = httpx.Timeout(
            connect=30.0,    # 30 seconds to connect
            read=7200.0,     # 2 hours to read response (for long analysis)
            write=30.0,      # 30 seconds to write request
            pool=30.0        # 30 seconds for pool operations
        )
        async with httpx.AsyncClient(timeout=timeout_config) as client:
            logger.info(f"Calling API endpoint: {endpoint} with payload: {payload}")
            full_url = f"{base_url}{endpoint}"
            logger.info(f"Full URL: {full_url}")

            response = await client.post(
                full_url,
                json=payload,
                headers={
                    'Content-Type': 'application/json',
                    'Accept': 'application/json'
                }
            )

            logger.info(f"Response status: {response.status_code}")
            logger.info(f"Response headers: {dict(response.headers)}")
            logger.info(f"Response content type: {response.headers.get('content-type', 'unknown')}")

            # Check if response is HTML instead of JSON
            content_type = response.headers.get('content-type', '')
            if 'text/html' in content_type:
                logger.error(f"Received HTML response instead of JSON. Response text: {response.text[:500]}")
                return JsonResponse({
                    "status": "error",
                    "message": "Server returned HTML instead of JSON. Check server configuration.",
                    "debug_info": {
                        "endpoint": endpoint,
                        "status_code": response.status_code,
                        "content_type": content_type,
                        "response_preview": response.text[:200]
                    }
                }, status=500)

            try:
                response_data = response.json()
                return JsonResponse(response_data, status=response.status_code)
            except Exception as json_error:
                logger.error(f"Failed to parse JSON response: {json_error}")
                logger.error(f"Raw response: {response.text[:500]}")
                return JsonResponse({
                    "status": "error",
                    "message": f"Invalid JSON response: {str(json_error)}",
                    "debug_info": {
                        "endpoint": endpoint,
                        "raw_response": response.text[:200]
                    }
                }, status=500)

    except Exception as e:
        logger.error(f"Error calling API endpoint: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Error calling API endpoint: {str(e)}"
        }, status=500)
