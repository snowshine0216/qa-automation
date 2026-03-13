"""
ABA Test Analysis API endpoints.

This module provides async API endpoints for ABA test result analysis functions,
allowing clients to trigger data synchronization, content processing, analysis,
and report generation.
"""

import json
import asyncio

from django.http import JsonResponse, FileResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from pathlib import Path

from qm_app.services.aba_v2.aba_analyze.analzye_history import AnalyzeHistory
from qm_app.utils.logger import app_logger as logger
from qm_app.services.aba_v2.aba_migration.init_sync import run_initial_sync
from qm_app.services.aba_v2.aba_migration.inc_sync import incremental_sync_test_result_item, incremental_sync_taba_exe_build, incremental_sync_test_result_note
from qm_app.services.aba_v2.ana_prepare.preparation_main import PreparationMain
from qm_app.services.aba_v2.aba_analyze.analyze_build import AnalyzeBuild
from qm_app.services.aba_v2.aba_analyze.analyze_note import AnalyzeNote
from qm_app.services.aba_v2.aba_analyze.prepare_report_data import PrepareReportData
from qm_app.utils.generate_test_summary_report import generate_test_summary_report


async def _run_sync_task(sync_func, **kwargs):
    """Run a synchronous function in a separate thread to avoid blocking the event loop.

    Args:
        sync_func: The synchronous function to run
        **kwargs: Arguments to pass to the function

    Returns:
        The result of the function
    """
    return await asyncio.to_thread(sync_func, **kwargs)


@csrf_exempt
@require_http_methods(["POST"])
async def initial_sync(request):
    """API endpoint to run initial sync of all ABA test data.

    Args:
        request: The Django request object

    Returns:
        JsonResponse with the sync status
    """
    logger.info("API request received: Initial sync")
    try:
        # Run the synchronous function in a separate thread
        success = await _run_sync_task(run_initial_sync)

        if success:
            return JsonResponse({
                "status": "success",
                "message": "Initial sync completed successfully"
            })
        else:
            return JsonResponse({
                "status": "failed",
                "message": "Initial sync completed with errors"
            }, status=500)

    except Exception as e:
        logger.error(f"Error in initial sync API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Initial sync failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def sync_builds(request):
    """API endpoint to sync builds within a range.

    Args:
        request: The Django request object
        Expected JSON body: {
            "start_number": "optional build number",
            "end_number": "optional build number"
        }

    Returns:
        JsonResponse with synced builds count and tracker statistics
    """
    logger.info("API request received: Sync builds")
    try:
        data = json.loads(request.body) if request.body else {}
        start_number = data.get('start_number')
        end_number = data.get('end_number')

        # Prepare kwargs for the sync function - only include parameters if they are provided
        sync_kwargs = {}
        if start_number is not None:
            sync_kwargs['start_build_number'] = start_number
        if end_number is not None:
            sync_kwargs['end_build_number'] = end_number

        # Run the synchronous function in a separate thread
        synced_builds, tracker = await _run_sync_task(
            incremental_sync_taba_exe_build,
            **sync_kwargs
        )

        # synced_builds is a list of build numbers (strings), but we want to show the count and a message
        synced_count = len(synced_builds) if synced_builds else 0

        # Determine status based on tracker information
        api_status = "success"
        status_code = 200

        if tracker:
            tracker_stats = tracker.get_stats()
            job_status = tracker_stats.get('status', '').upper()

            # If job failed or has errors with no successes, mark as failed
            if job_status == 'FAILED' or (tracker_stats.get('error_count', 0) > 0 and tracker_stats.get('created_count', 0) == 0):
                api_status = "error"
                status_code = 500
                # Use actual error messages instead of generic count
                error_messages = tracker_stats.get('errors', [])
                if error_messages:
                    # Show the most recent/relevant error message
                    last_error = error_messages[-1]
                    msg = f"Build sync failed: {last_error}"
                else:
                    msg = f"Build sync failed: {tracker_stats.get('error_count', 0)} errors occurred"
            # throw error if synced_count is 0
            elif synced_count == 0:
                api_status = "error"
                status_code = 500
                msg = "No new builds to sync"
            else:
                msg = f"Successfully synced {synced_count} builds: {', '.join(synced_builds) if synced_builds else 'No new builds'}"
        else:
            msg = f"Successfully synced {synced_count} builds: {', '.join(synced_builds) if synced_builds else 'No new builds'}"

        response_data = {
            "status": api_status,
            "message": msg,
            "synced_builds": synced_builds,
            "synced_count": synced_count
        }

        # Add tracker statistics if available
        if tracker:
            response_data["tracker_stats"] = tracker.get_stats()

        return JsonResponse(response_data, status=status_code)

    except Exception as e:
        logger.error(f"Error in sync builds API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Sync builds failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def sync_tests(request):
    """API endpoint to sync test results for specific build numbers.

    Args:
        request: The Django request object
        Expected JSON body: {
            "build_numbers": ["build1", "build2", ...]
        }

    Returns:
        JsonResponse with tracker statistics
    """
    logger.info("API request received: Sync tests")
    try:
        data = json.loads(request.body) if request.body else {}
        build_numbers = data.get('build_numbers', [])

        if not build_numbers or not isinstance(build_numbers, list):
            return JsonResponse({
                "status": "error",
                "message": "build_numbers array is required"
            }, status=400)

        # Process build numbers and get tracker
        tracker = await _run_sync_task(
            incremental_sync_test_result_item,
            build_number_list=build_numbers
        )

        # Determine status based on tracker information
        api_status = "success"
        status_code = 200

        if tracker:
            tracker_stats = tracker.get_stats()
            job_status = tracker_stats.get('status', '').upper()

            # If job failed or has errors with no successes, mark as failed
            if job_status == 'FAILED' or (tracker_stats.get('error_count', 0) > 0 and tracker_stats.get('created_count', 0) == 0):
                api_status = "error"
                status_code = 500
                # Use actual error messages instead of generic count
                error_messages = tracker_stats.get('errors', [])
                if error_messages:
                    # Show the most recent/relevant error message
                    last_error = error_messages[-1]
                    msg = f"Test sync failed: {last_error}"
                else:
                    msg = f"Test sync failed: {tracker_stats.get('error_count', 0)} errors occurred"
            else:
                msg = f"Successfully synced tests for {len(build_numbers)} builds: {tracker_stats.get('created_count', 0)} created, {tracker_stats.get('updated_count', 0)} updated, {tracker_stats.get('error_count', 0)} errors"
        else:
            msg = f"Successfully synced tests for {len(build_numbers)} builds"

        response_data = {
            "status": api_status,
            "message": msg
        }

        # Add tracker statistics
        if tracker:
            response_data["tracker_stats"] = tracker.get_stats()

        return JsonResponse(response_data, status=status_code)

    except Exception as e:
        logger.error(f"Error in sync tests API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Sync tests failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def sync_test_notes(request):
    """API endpoint to sync only test notes.

    Args:
        request: The Django request object

    Returns:
        JsonResponse with the sync status and tracker statistics
    """
    logger.info("API request received: Sync test notes")
    try:
        # Run the synchronous function in a separate thread
        tracker = await _run_sync_task(incremental_sync_test_result_note)

        # Determine status based on tracker information
        api_status = "success"
        status_code = 200

        if tracker:
            tracker_stats = tracker.get_stats()
            job_status = tracker_stats.get('status', '').upper()

            # If job failed or has errors with no successes, mark as failed
            if job_status == 'FAILED' or (tracker_stats.get('error_count', 0) > 0 and tracker_stats.get('created_count', 0) == 0):
                api_status = "error"
                status_code = 500
                # Use actual error messages instead of generic count
                error_messages = tracker_stats.get('errors', [])
                if error_messages:
                    # Show the most recent/relevant error message
                    last_error = error_messages[-1]
                    msg = f"Test notes sync failed: {last_error}"
                else:
                    msg = f"Test notes sync failed: {tracker_stats.get('error_count', 0)} errors occurred"
            else:
                msg = f"Successfully synced test notes: {tracker_stats.get('created_count', 0)} created, {tracker_stats.get('updated_count', 0)} updated, {tracker_stats.get('error_count', 0)} errors"
        else:
            msg = "Test notes sync completed"

        response_data = {
            "status": api_status,
            "message": msg
        }

        # Add tracker statistics
        if tracker:
            response_data["tracker_stats"] = tracker.get_stats()

        return JsonResponse(response_data, status=status_code)

    except Exception as e:
        logger.error(f"Error in test notes sync API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Test notes sync failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def store_rag_data(request):
    """API endpoint to store RAG data for test results.

    Args:
        request: The Django request object
        Expected JSON body: {
            "batch_size": optional_int,
            "build_number": optional_string
        }

    Returns:
        JsonResponse with tracker statistics
    """
    logger.info("API request received: Store RAG data")
    try:
        # Parse request data
        data = json.loads(request.body) if request.body else {}
        batch_size = data.get('batch_size', 10)
        build_number = data.get('build_number', None)

        # Create processor and store RAG data
        processor = PreparationMain(batch_size=batch_size)
        tracker = await processor.store_rag_data(build_number)

        response_data = {
            "status": "success"
        }

        # Add tracker statistics
        if tracker:
            response_data["tracker_stats"] = tracker.get_stats()
            response_data["message"] = f"RAG data stored successfully: {tracker.created_count} created, {tracker.updated_count} updated, {tracker.error_count} errors"
        else:
            response_data["message"] = "RAG data stored successfully"

        return JsonResponse(response_data)

    except Exception as e:
        logger.error(f"Error in store RAG data API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Store RAG data failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def store_notes(request):
    """API endpoint to store notes data for analysis.

    Args:
        request: The Django request object

    Returns:
        JsonResponse with tracker statistics
    """
    logger.info("API request received: Store notes")
    try:
        # Create processor and store notes data
        processor = PreparationMain()
        tracker = await processor.store_note_data()

        response_data = {
            "status": "success"
        }

        # Add tracker statistics
        if tracker:
            response_data["tracker_stats"] = tracker.get_stats()
            response_data["message"] = f"Notes data stored successfully: {tracker.created_count} created, {tracker.updated_count} updated, {tracker.error_count} errors"
        else:
            response_data["message"] = "Notes data stored successfully"

        return JsonResponse(response_data)

    except Exception as e:
        logger.error(f"Error in store notes API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Store notes failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def prepare_analysis_data(request):
    """API endpoint to prepare analysis data using PreparationMain class.

    Args:
        request: The Django request object
        Expected JSON body: {
            "build_number": "required_string",
            "consolidate_status": optional_int,
            "debug": optional_boolean
        }

    Returns:
        JsonResponse with tracker statistics
    """
    logger.info("API request received: Prepare analysis data")
    try:
        # Parse request data
        data = json.loads(request.body) if request.body else {}
        build_number = data.get('build_number')
        consolidate_status = data.get('consolidate_status', 0)
        debug_mode = data.get('debug', False)

        if not build_number:
            return JsonResponse({
                "status": "error",
                "message": "build_number is required"
            }, status=400)

        # Create preparation instance and prepare data
        preparation = PreparationMain(batch_size=10, debug=debug_mode)
        tracker = await preparation.prepare_analysis_data(
            build_number=build_number,
            consolidate_status=consolidate_status
        )

        # Determine status based on tracker information
        api_status = "success"
        status_code = 200

        if tracker:
            tracker_stats = tracker.get_stats()
            job_status = tracker_stats.get('status', '').upper()

            # If job failed or has errors with no successes, mark as failed
            if job_status == 'FAILED' or (tracker_stats.get('error_count', 0) > 0 and tracker_stats.get('created_count', 0) == 0):
                api_status = "error"
                status_code = 500
                # Use actual error messages instead of generic count
                error_messages = tracker_stats.get('errors', [])
                if error_messages:
                    # Show the most recent/relevant error message
                    last_error = error_messages[-1]
                    msg = f"Analysis data preparation failed: {last_error}"
                else:
                    msg = f"Analysis data preparation failed: {tracker_stats.get('error_count', 0)} errors occurred"
            else:
                msg = f"Analysis data prepared successfully: {tracker_stats.get('created_count', 0)} created, {tracker_stats.get('updated_count', 0)} updated, {tracker_stats.get('error_count', 0)} errors"
        else:
            msg = "Analysis data prepared successfully"

        response_data = {
            "status": api_status,
            "message": msg
        }

        # Add tracker statistics
        if tracker:
            response_data["tracker_stats"] = tracker.get_stats()

        return JsonResponse(response_data, status=status_code)

    except Exception as e:
        logger.error(f"Error in prepare analysis data API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Analysis data preparation failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def analyze_note(request):
    """API endpoint to analyze notes and categorize them.

    Args:
        request: The Django request object
        Expected JSON body: {
            "use_existing_analysis": optional_boolean
        }

    Returns:
        JsonResponse with the analysis status
    """
    logger.info("API request received: Analyze note")
    try:
        # Parse request data
        data = json.loads(request.body) if request.body else {}
        use_existing_analysis = data.get('use_existing_analysis', True)

        # Create note analyzer and run analysis
        analyzer = AnalyzeNote(use_existing_analysis=use_existing_analysis)
        created, updated = await analyzer.categorize()

        return JsonResponse({
            "status": "success",
            "message": "Note analysis completed successfully",
            "created": created,
            "updated": updated
        })

    except Exception as e:
        logger.error(f"Error in analyze note API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Note analysis failed: {str(e)}",
            "created": 0,
            "updated": 0
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def analyze_build(request):
    """API endpoint to analyze a specific build.

    Args:
        request: The Django request object
        Expected JSON body: {
            "build_number": "required_string",
            "consolidate_status": optional_int
        }

    Returns:
        JsonResponse with the analysis result
    """
    logger.info("API request received: Analyze build")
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

        # Run build analysis
        analyzer = AnalyzeBuild(
            build_number=build_number,
            consolidate_status=consolidate_status
        )
        analysis_result = await analyzer.summarize()

        return JsonResponse({
            "status": "success",
            "message": f"Build {build_number} analyzed successfully",
            "analysis_result": analysis_result
        })

    except Exception as e:
        logger.error(f"Error in analyze build API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Build analysis failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def analyze_history(request):
    """API endpoint to analyze historical data for test results.

    Args:
        request: The Django request object
        Expected JSON body: {
            "build_number": "required_string",
            "consolidate_status": optional_int
        }

    Returns:
        JsonResponse with the history analysis result
    """
    logger.info("API request received: Analyze history")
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

        # Run history analysis
        analyzer = AnalyzeHistory(
            build_number=build_number,
            use_existing_analysis=True,
            consolidate_status=consolidate_status
        )
        history_result = await analyzer.analyze_history()

        return JsonResponse({
            "status": "success",
            "message": f"History analysis for build {build_number} completed successfully",
            "history_result": history_result
        })

    except Exception as e:
        logger.error(f"Error in analyze history API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"History analysis failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def prepare_report_data(request):
    """API endpoint to prepare report data for a specific build.

    Args:
        request: The Django request object
        Expected JSON body: {
            "build_number": "required_string",
            "consolidate_status": optional_int
        }

    Returns:
        JsonResponse with the prepared report data
    """
    logger.info("API request received: Prepare report data")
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

        # Prepare report data
        report_preparer = PrepareReportData(
            build_number=build_number,
            consolidate_status=consolidate_status
        )
        report_data = await report_preparer.prepare()

        return JsonResponse({
            "status": "success",
            "message": f"Report data prepared successfully for build {build_number}",
            "report_data": report_data
        })

    except Exception as e:
        logger.error(f"Error in prepare report data API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Report data preparation failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def generate_report(request):
    """API endpoint to generate HTML reports for a specific build.

    Args:
        request: The Django request object

    Returns:
        JsonResponse with the report paths or FileResponse with the report content
    """
    logger.info("API request received: Generate report")
    try:
        # Parse request data
        data = json.loads(request.body) if request.body else {}
        build_number = data.get('build_number')
        consolidate_status = data.get('consolidate_status', 0)
        return_file = data.get('return_file', False)

        if not build_number:
            return JsonResponse({
                "status": "error",
                "message": "build_number is required"
            }, status=400)

        # Run analysis
        report_preparer = PrepareReportData(
            build_number=build_number,
            consolidate_status=consolidate_status
        )
        build_summary, report_data = await report_preparer.prepare()

        # Generate reports
        report_paths = await _run_sync_task(
            generate_test_summary_report,
            build_summary=build_summary,
            report_data=report_data,
            consolidate_status=consolidate_status
        )

        if return_file and report_paths:
            # Return the first report file if multiple reports are generated
            first_report_path = report_paths[0] if isinstance(report_paths, list) else report_paths
            return FileResponse(
                open(first_report_path, 'rb'),
                filename=Path(first_report_path).name,
                content_type='text/html'
            )
        else:
            # Return the file paths
            return JsonResponse({
                "status": "success",
                "message": f"Reports generated successfully for build {build_number}",
                "report_paths": report_paths,
                "report_count": len(report_paths) if isinstance(report_paths, list) else 1
            })

    except Exception as e:
        logger.error(f"Error in generate report API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Report generation failed: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def full_workflow(request):
    """API endpoint to run the complete analysis workflow for a specific build.

    Args:
        request: The Django request object

    Returns:
        JsonResponse with the workflow status and report path
    """
    logger.info("API request received: Full workflow")
    try:
        # Parse request data
        data = json.loads(request.body) if request.body else {}
        build_number = data.get('build_number')
        consolidate_status = data.get('consolidate_status', 0)
        use_existing_analysis = data.get('use_existing_analysis', False)
        return_file = data.get('return_file', False)

        if not build_number:
            return JsonResponse({
                "status": "error",
                "message": "build_number is required"
            }, status=400)

        # Step 1: Sync data
        logger.info(f"Full workflow: Starting data sync for build {build_number}")
        await _run_sync_task(incremental_sync_test_result_item, build_number=build_number)
        await _run_sync_task(incremental_sync_test_result_note)

        # Step 2: Store RAG data
        logger.info(f"Full workflow: Storing RAG data for build {build_number}")
        preparation = PreparationMain(build_number=build_number)
        await preparation.store_rag_data_for_build(build_number)

        # Step 3: Prepare analysis data
        logger.info(f"Full workflow: Preparing analysis data for build {build_number}")
        await preparation.prepare_analysis_data()

        # Step 4: Analyze notes
        logger.info("Full workflow: Analyzing notes")
        note_analyzer = AnalyzeNote(use_existing_analysis=use_existing_analysis)
        await note_analyzer.categorize()

        # Step 5: Analyze build
        logger.info(f"Full workflow: Analyzing build {build_number}")
        build_analyzer = AnalyzeBuild(
            build_number=build_number,
            consolidate_status=consolidate_status,
            use_existing_analysis=use_existing_analysis
        )
        analysis_result = await build_analyzer.analyze()

        # Step 6: Generate report
        logger.info(f"Full workflow: Generating reports for build {build_number}")
        report_paths = await _run_sync_task(
            generate_test_summary_report,
            analysis_result=analysis_result
        )

        if return_file and report_paths:
            # Return the first report file if multiple reports are generated
            first_report_path = report_paths[0] if isinstance(report_paths, list) else report_paths
            return FileResponse(
                open(first_report_path, 'rb'),
                filename=Path(first_report_path).name,
                content_type='text/html'
            )
        else:
            # Return the file paths
            return JsonResponse({
                "status": "success",
                "message": f"Full workflow completed successfully for build {build_number}",
                "report_paths": report_paths,
                "report_count": len(report_paths) if isinstance(report_paths, list) else 1
            })

    except Exception as e:
        logger.error(f"Error in full workflow API: {str(e)}")
        return JsonResponse({
            "status": "error",
            "message": f"Full workflow failed: {str(e)}"
        }, status=500)
