"""
Customer Defect Processing API Views

This module provides REST API endpoints for managing customer defect processing workflow.
Includes endpoints for processing jobs, team owner management, and reporting.
"""

from django.http import JsonResponse, Http404, HttpResponse
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from django.conf import settings
from asgiref.sync import async_to_sync

import json
import uuid
import asyncio
import threading
from datetime import timedelta, datetime
from typing import Dict, Any
from pathlib import Path

from qm_app.utils.logger import app_logger as logger
from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_service import CustomerDefectProcessingService
from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_models import DefectCategory
from qm_app.services.jira_service.customer_defect_service.customer_defect_db_service import CustomerDefectDBService


# In-memory storage for task results (fallback if cache is not available)
try:
    from django.core.cache import cache
    CACHE_AVAILABLE = True
except Exception:
    CACHE_AVAILABLE = False
    cache = None

_task_results = {}
_task_status = {}


def _store_task_status(task_id, status, progress=0, message='', error=None):
    """Store task status in both cache and memory"""
    status_data = {
        'status': status,
        'progress': progress,
        'message': message,
        'error': error
    }
    _task_status[task_id] = status_data
    if CACHE_AVAILABLE and cache:
        try:
            cache.set(f'task_status_{task_id}', status_data, 3600)  # 1 hour timeout
        except Exception as e:
            logger.warning(f"Failed to store task status in cache: {e}")


def _store_task_result(task_id, result_data):
    """Store task result in both cache and memory"""
    _task_results[task_id] = result_data
    if CACHE_AVAILABLE and cache:
        try:
            cache.set(f'task_result_{task_id}', result_data, 3600)  # 1 hour timeout
        except Exception as e:
            logger.warning(f"Failed to store task result in cache: {e}")


def _get_task_status(task_id):
    """Retrieve task status from cache or memory"""
    if CACHE_AVAILABLE and cache:
        try:
            status = cache.get(f'task_status_{task_id}')
            if status:
                return status
        except Exception as e:
            logger.warning(f"Failed to get task status from cache: {e}")
    return _task_status.get(task_id)


def _get_task_result(task_id):
    """Retrieve task result from cache or memory"""
    if CACHE_AVAILABLE and cache:
        try:
            result = cache.get(f'task_result_{task_id}')
            if result:
                return result
        except Exception as e:
            logger.warning(f"Failed to get task result from cache: {e}")
    return _task_results.get(task_id)


# ============================================================================
# Helper Functions
# ============================================================================

def validate_json_body(request) -> Dict[str, Any]:
    """
    Validate and parse JSON request body.

    Args:
        request: Django REST Framework request object

    Returns:
        Parsed JSON data

    Raises:
        ValidationError: If JSON is invalid
    """
    try:
        # Use request.data for DRF requests (already parsed)
        # This avoids the "cannot access body after reading" error
        if hasattr(request, 'data'):
            # DRF request - data is already parsed
            return dict(request.data) if request.data else {}

        # Fallback for raw Django requests
        if not request.body:
            return {}
        return json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, ValueError) as e:
        logger.error(f"Invalid JSON in request body: {e}")
        raise ValidationError(f"Invalid JSON: {str(e)}")


def create_error_response(message: str, status_code: int = 400) -> JsonResponse:
    """Create standardized error response."""
    return JsonResponse({
        'success': False,
        'error': message
    }, status=status_code)


def create_success_response(data: Dict[str, Any], status_code: int = 200) -> JsonResponse:
    """Create standardized success response."""
    response_data = {'success': True}
    response_data.update(data)
    return JsonResponse(response_data, status=status_code)


# ============================================================================
# Processing Job Endpoints
# ============================================================================

@api_view(['POST'])
@permission_classes([AllowAny])
def trigger_defect_processing(request):
    """
    Manually trigger customer defect processing with report generation.

    POST /api/jira/customer-defects/process/

    Request Body:
    {
        "categories": ["unscheduled", "urgent_research"],  // Optional, all if not provided
        "force_refresh": false,  // Optional, bypass cache (default: false)
        "assign_owners": true,  // Optional, assign owners using LLM (default: true)
        "generate_excel": true,  // Optional, generate Excel report (default: true)
        "generate_json": true  // Optional, generate JSON report (default: true)
    }

    Response:
    {
        "success": true,
        "task_id": "uuid",
        "status": "started",
        "message": "Processing started",
        "categories": ["unscheduled", "urgent_research"]
    }
    """
    try:
        data = validate_json_body(request)

        # Extract parameters
        categories_input = data.get('categories', None)
        force_refresh = data.get('force_refresh', False)
        assign_owners = data.get('assign_owners', True)
        generate_excel = data.get('generate_excel', True)
        generate_json = data.get('generate_json', True)

        # Validate and convert categories if provided
        valid_category_names = ['unscheduled', 'urgent_research', 'future_release', 'requires_rca']
        category_map = {
            'unscheduled': DefectCategory.UNSCHEDULED,
            'urgent_research': DefectCategory.URGENT_RESEARCH,
            'future_release': DefectCategory.FUTURE_RELEASE,
            'requires_rca': DefectCategory.REQUIRES_RCA
        }

        categories = None
        if categories_input:
            invalid = [c for c in categories_input if c not in valid_category_names]
            if invalid:
                return create_error_response(
                    f"Invalid categories: {invalid}. Valid options: {valid_category_names}"
                )
            categories = [category_map[c] for c in categories_input]

        # Generate task ID
        task_id = str(uuid.uuid4())

        def run_processing():
            try:
                # Initialize task status
                _store_task_status(task_id, 'running', 0, 'Starting defect processing...')

                # Create event loop for async execution
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

                try:
                    # Create processing service
                    processing_service = CustomerDefectProcessingService()

                    # Define progress callback
                    def progress_callback(status, progress, message):
                        _store_task_status(task_id, status, progress, message)

                    # Run the processing
                    async def run():
                        # Process all categories with progress tracking
                        batch_result = await processing_service.process_all_categories_async(
                            categories=categories,
                            assign_owners=assign_owners,
                            use_cache=not force_refresh,
                            progress_callback=progress_callback
                        )

                        # Determine category name for report filename
                        # If single category requested, use that category name
                        # Otherwise use "all"
                        if categories and len(categories) == 1:
                            category_name = categories[0].value
                        else:
                            category_name = "all"

                        # Generate reports with progress tracking
                        if batch_result.total_defects > 0:
                            report = await processing_service.generate_processing_report_async(
                                job_id=task_id,
                                batch_result=batch_result,
                                category=category_name,
                                generate_excel=generate_excel,
                                generate_json=generate_json,
                                progress_callback=progress_callback
                            )
                            return batch_result, report
                        else:
                            return batch_result, None

                    batch_result, report = loop.run_until_complete(run())

                    # Prepare result data
                    result_data = {
                        'task_id': task_id,
                        'total_defects': batch_result.total_defects,
                        'total_assigned': batch_result.total_assigned,
                        'total_unassigned': batch_result.total_unassigned,
                        'categories_processed': batch_result.categories_processed,
                        'processing_time': batch_result.total_processing_time_seconds,
                        'errors': batch_result.errors,
                        'warnings': [],
                        'reports': {}
                    }

                    # Add report file paths if generated
                    if report:
                        if report.excel_file_path:
                            result_data['reports']['excel'] = report.excel_file_path
                        if report.json_file_path:
                            result_data['reports']['json'] = report.json_file_path

                    # Add category breakdown
                    result_data['category_results'] = {}
                    for category, cat_result in batch_result.results_by_category.items():
                        result_data['category_results'][category.value] = {
                            'total_count': cat_result.total_count,
                            'assigned_count': cat_result.assigned_count,
                            'unassigned_count': cat_result.unassigned_count,
                            'processing_time': cat_result.processing_time_seconds,
                            'errors': cat_result.errors,
                            'warnings': cat_result.warnings
                        }

                    # Store result and mark as completed
                    _store_task_result(task_id, result_data)
                    _store_task_status(task_id, 'completed', 100, 'Processing completed successfully')

                    logger.info(f"Defect processing completed for task {task_id}")

                finally:
                    loop.close()

            except Exception as e:
                logger.error(f"Defect processing failed: {str(e)}", exc_info=True)
                _store_task_status(task_id, 'failed', 0, 'Processing failed', str(e))

        # Start processing in background thread
        thread = threading.Thread(target=run_processing)
        thread.daemon = True
        thread.start()

        return JsonResponse({
            'success': True,
            'status': 'started',
            'task_id': task_id,
            'message': 'Defect processing started',
            'categories': categories_input or valid_category_names
        }, status=202)

    except ValidationError as e:
        return create_error_response(str(e))
    except Exception as e:
        logger.error(f"Error triggering defect processing: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_processing_status(request, job_id):
    """
    Poll for task status and results (similar to visual diff pattern).

    GET /api/jira/customer-defects/jobs/{job_id}

    Response:
    {
        "success": true,
        "status": "running|completed|failed",
        "progress": 50,
        "message": "Processing category: unscheduled",
        "result": {  // Only included when status is "completed"
            "total_defects": 40,
            "total_assigned": 35,
            "total_unassigned": 5,
            "categories_processed": 2,
            "category_results": {...},
            "reports": {...}
        },
        "error": "Error message"  // Only included when status is "failed"
    }
    """
    try:
        # Get task status
        status_data = _get_task_status(job_id)

        if not status_data:
            return JsonResponse({
                'success': False,
                'status': 'not_found',
                'message': 'Task not found'
            }, status=404)

        # Build response with status
        response = {
            'success': True,
            'status': status_data['status'],
            'progress': status_data.get('progress', 0),
            'message': status_data.get('message', ''),
        }

        # If there's an error, include it
        if status_data.get('error'):
            response['error'] = status_data['error']

        # If task is completed, include the result
        if status_data['status'] == 'completed':
            result_data = _get_task_result(job_id)
            if result_data:
                response['result'] = result_data
            else:
                logger.warning(f"Task {job_id} marked as completed but no result found")
                response['status'] = 'error'
                response['message'] = 'Result data not available'

        return JsonResponse(response)

    except Exception as e:
        logger.error(f"Error getting processing status: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'status': 'error',
            'message': str(e)
        }, status=500)


# ============================================================================
# Report Management Endpoints
# ============================================================================


@api_view(['GET'])
@permission_classes([AllowAny])
def get_job_history(request):
    """
    Get job history (max 3 recent jobs).

    GET /api/jira/customer-defects/jobs/history?limit=3

    Query Parameters:
    - limit: Maximum number of jobs to return (default: 3)

    Response:
    {
        "success": true,
        "total": 3,
        "jobs": [
            {
                "job_id": "uuid",
                "category": "unscheduled",
                "status": "completed",
                "total_defects": 40,
                "processed_defects": 40,
                "created_at": "2025-11-10T10:00:00Z",
                "updated_at": "2025-11-10T10:15:00Z"
            }
        ]
    }
    """
    try:
        limit = int(request.GET.get('limit', 3))

        db_service = CustomerDefectDBService()

        # Get all jobs (run async operation synchronously)
        jobs = async_to_sync(db_service.get_all_jobs_async)()

        # Limit results
        jobs = jobs[:limit]

        # Convert to dict
        jobs_data = []
        for job in jobs:
            jobs_data.append({
                'job_id': job.job_id,
                'category': job.category,
                'status': job.status,
                'total_defects': job.total_defects,
                'processed_defects': job.processed_defects,
                'error_message': job.error_message,
                'created_at': job.created_at.isoformat() if job.created_at else None,
                'updated_at': job.updated_at.isoformat() if job.updated_at else None,
            })

        logger.info(f"Returning {len(jobs_data)} jobs from history")

        return create_success_response({
            'total': len(jobs_data),
            'jobs': jobs_data
        })

    except ValueError as e:
        logger.error(f"Invalid parameter: {e}")
        return create_error_response(f"Invalid parameter: {str(e)}")
    except Exception as e:
        logger.error(f"Error getting job history: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_defect_details(request):
    """
    Get defect details from the latest completed job.

    GET /api/jira/customer-defects/details

    Query Parameters:
    - status: Job status to filter (default: "completed")
    - category: Category filter (optional, e.g., "unscheduled", "urgent_research", "future_release", "requires_rca")
    - limit: Maximum number of results to return (optional)
    - owner_id: Filter by proposed owner name (optional)
    - incremental: If true, exclude defects already fetched today (default: false)

    Response:
    {
        "success": true,
        "total": 23,
        "job_id": "uuid",
        "incremental_info": {  // Only included when incremental=true
            "original_count": 30,
            "filtered_count": 23,
            "excluded_count": 7,
            "fetch_date": "2026-01-10"
        },
        "defects": [
            {
                "key": "PROJ-123",
                "summary": "Issue summary",
                "category": "unscheduled",
                "status": "Open",
                "proposed_owner": "Shuai",
                "new_proposed_owner": "John",
                "confidence": 0.95,
                "created": "2025-01-01T00:00:00Z",
                "updated": "2025-01-05T00:00:00Z"
            }
        ]
    }
    """
    try:
        status = request.GET.get('status', 'completed')
        category = request.GET.get('category', None)
        limit = request.GET.get('limit', None)
        owner_id = request.GET.get('owner_id', None)
        incremental_param = request.GET.get('incremental', None)

        # Parse limit parameter
        if limit:
            try:
                limit = int(limit)
            except ValueError:
                return create_error_response("Invalid limit parameter", status_code=400)

        # Parse incremental parameter
        incremental = False
        if incremental_param is not None:
            incremental_lower = incremental_param.lower()
            if incremental_lower in ('true', '1', 'yes'):
                incremental = True
            elif incremental_lower in ('false', '0', 'no'):
                incremental = False
            else:
                return create_error_response(
                    f"Invalid incremental parameter: {incremental_param}. Use 'true' or 'false'.",
                    status_code=400
                )

        db_service = CustomerDefectDBService()

        # Get latest job info
        latest_job = async_to_sync(db_service.get_latest_job_by_status_async)(status=status)

        if not latest_job:
            return create_error_response(f"No job found with status={status}", status_code=404)

        # Get defects with category filter
        defects = async_to_sync(db_service.get_defects_by_job_async)(
            job_id=latest_job.job_id,
            category=category
        )

        # Apply incremental filtering if requested
        incremental_info = None
        if incremental:
            defects, incremental_result = async_to_sync(db_service.filter_incremental_async)(
                defects=defects,
                category=category
            )
            incremental_info = {
                'original_count': incremental_result.original_count,
                'filtered_count': incremental_result.filtered_count,
                'excluded_count': incremental_result.excluded_count,
                'fetch_date': incremental_result.fetch_date.isoformat() if incremental_result.fetch_date else None
            }

            # Filter by owner if specified
        if owner_id:
            if owner_id == 'unassigned':
                defects = [d for d in defects if not d.new_proposed_owner and not d.proposed_owner]
            else:
                filtered_defects = []
                for d in defects:
                    has_new_owner = d.new_proposed_owner == owner_id
                    has_old_owner = not d.new_proposed_owner and d.proposed_owner == owner_id
                    if has_new_owner or has_old_owner:
                        filtered_defects.append(d)
                defects = filtered_defects

        # Apply limit if specified
        if limit:
            defects = defects[:limit]

        # Convert to dict
        defects_data = []
        for defect in defects:
            defects_data.append({
                'key': defect.key,
                'defect_id': defect.defect_id,
                'summary': defect.summary,
                'description': defect.description,
                'category': defect.category,
                'status': defect.status,
                'priority': defect.priority,
                'assignee': defect.assignee,
                'reporter': defect.reporter,
                'proposed_owner': defect.proposed_owner,
                'new_proposed_owner': defect.new_proposed_owner,
                'reason': defect.reason,
                'confidence': defect.confidence,
                'created': defect.defect_created.isoformat() if defect.defect_created else None,
                'updated': defect.defect_updated.isoformat() if defect.defect_updated else None,
                'issuetype': defect.issuetype,
                'project': defect.project,
                'labels': defect.labels,
                'components': defect.components,
                'fix_versions': defect.fix_versions,
                'resolution': defect.resolution,
                'url': defect.url,
                'affected_customers': defect.affected_customers_text,
            })

        logger.info(
            f"Returning {len(defects_data)} defects from job {latest_job.job_id} "
            f"(category={category}, limit={limit}, owner_id={owner_id}, incremental={incremental})"
        )

        # Build response
        response_data = {
            'total': len(defects_data),
            'job_id': latest_job.job_id,
            'defects': defects_data
        }

        # Include incremental_info only when incremental=true
        if incremental_info is not None:
            response_data['incremental_info'] = incremental_info

        return create_success_response(response_data)

    except Exception as e:
        logger.error(f"Error getting defect details: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_defect_detail(request):
    """
    Get a specific defect detail by job_id and key.

    GET /api/jira/customer-defects/defect?job_id=xxx&key=PROJ-123

    Query Parameters:
    - job_id: Job identifier (optional, defaults to latest completed job)
    - key: Jira issue key (required)

    Response:
    {
        "success": true,
        "defect": {
            "key": "PROJ-123",
            "summary": "Issue summary",
            "description": "Full description",
            "category": "unscheduled",
            "status": "Open",
            "proposed_owner": "Shuai",
            "new_proposed_owner": "John",
            "confidence": 0.95,
            "reason": "Assignment reason",
            "comments": [...],
            "labels": [...],
            "components": [...],
            ...
        }
    }
    """
    try:
        key = request.GET.get('key')
        job_id = request.GET.get('job_id')

        if not key:
            return create_error_response("Missing required parameter: key")

        db_service = CustomerDefectDBService()

        # Run async operations synchronously
        # If no job_id provided, get latest completed job
        if not job_id:
            latest_job = async_to_sync(db_service.get_latest_job_by_status_async)(status='completed')
            if not latest_job:
                return create_error_response("No completed job found", status_code=404)
            job_id = latest_job.job_id

        # Get defect detail
        defect = async_to_sync(db_service.get_defect_detail_by_job_id_and_key_async)(job_id=job_id, key=key)

        if not defect:
            return create_error_response(f"Defect not found: {key}", status_code=404)

        # Convert to dict
        defect_data = {
            'key': defect.key,
            'defect_id': defect.defect_id,
            'summary': defect.summary,
            'description': defect.description,
            'category': defect.category,
            'status': defect.status,
            'priority': defect.priority,
            'assignee': defect.assignee,
            'reporter': defect.reporter,
            'proposed_owner': defect.proposed_owner,
            'new_proposed_owner': defect.new_proposed_owner,
            'reason': defect.reason,
            'confidence': defect.confidence,
            'created': defect.defect_created.isoformat() if defect.defect_created else None,
            'updated': defect.defect_updated.isoformat() if defect.defect_updated else None,
            'issuetype': defect.issuetype,
            'project': defect.project,
            'labels': defect.labels,
            'components': defect.components,
            'fix_versions': defect.fix_versions,
            'comments': defect.comments,
            'resolution': defect.resolution,
            'url': defect.url,
        }

        logger.info(f"Returning defect detail for {key} from job {job_id}")

        return create_success_response({
            'defect': defect_data
        })

    except Exception as e:
        logger.error(f"Error getting defect detail: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['POST'])
@permission_classes([AllowAny])
def update_defect_owner(request):
    """
    Update the proposed owner for a specific defect.

    POST /api/jira/customer-defects/update-owner

    Request Body:
    {
        "job_id": "uuid",  // Optional, defaults to latest completed job
        "key": "PROJ-123",
        "new_proposed_owner": "John Doe"
    }

    Response:
    {
        "success": true,
        "key": "PROJ-123",
        "job_id": "uuid",
        "old_proposed_owner": "Jane Smith",
        "new_proposed_owner": "John Doe",
        "updated_at": "2025-11-10T10:30:00Z"
    }
    """
    try:
        # Parse request body
        data = validate_json_body(request)

        # Extract and validate required parameters
        key = data.get('key')
        new_proposed_owner = data.get('new_proposed_owner')
        job_id = data.get('job_id')

        if not key:
            return create_error_response("Missing required parameter: key")

        if not new_proposed_owner:
            return create_error_response("Missing required parameter: new_proposed_owner")

        logger.info(f"Updating owner for {key} to {new_proposed_owner}")

        db_service = CustomerDefectDBService()

        # Run async operations synchronously
        # If no job_id provided, get latest completed job
        if not job_id:
            latest_job = async_to_sync(db_service.get_latest_job_by_status_async)(status='completed')
            if not latest_job:
                return create_error_response("No completed job found", status_code=404)
            job_id = latest_job.job_id

        # Get old owner first
        old_defect = async_to_sync(db_service.get_defect_detail_by_job_id_and_key_async)(job_id=job_id, key=key)
        if not old_defect:
            return create_error_response(f"Defect not found: {key}", status_code=404)

        old_proposed_owner = old_defect.new_proposed_owner or old_defect.proposed_owner

        # Update the owner
        updated_defect = async_to_sync(db_service.update_proposed_owner_async)(
            job_id=job_id,
            key=key,
            new_proposed_owner=new_proposed_owner
        )

        if not updated_defect:
            return create_error_response(f"Failed to update owner for {key}", status_code=500)

        logger.info(f"Successfully updated owner for {key}")

        return create_success_response({
            'key': key,
            'job_id': job_id,
            'old_proposed_owner': old_proposed_owner,
            'new_proposed_owner': new_proposed_owner,
            'updated_at': timezone.now().isoformat()
        })

    except ValueError as e:
        logger.error(f"Invalid request: {e}")
        return create_error_response(str(e), status_code=400)
    except ValidationError as e:
        return create_error_response(str(e))
    except Exception as e:
        logger.error(f"Error updating defect owner: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


# ============================================================================
# Teams Notification Endpoint
# ============================================================================

@api_view(['POST'])
@permission_classes([AllowAny])
def notify_teams(request):
    """
    Send customer defect notification to Microsoft Teams.

    POST /api/jira/customer-defects/notify-teams/

    Request Body:
    {
        "category": "unscheduled",  // Required: Category to notify about
        "webhook_url": "https://...",  // Optional: Override webhook URL
        "limit": 50,  // Optional: Maximum defects to include
        "incremental": true  // Optional: If true, exclude defects already fetched today. Defaults to true.
    }

    Response:
    {
        "success": true,
        "cards_sent": 1,
        "defects_notified": 5,
        "message": "Sent 1/1 cards",
        "job_id": "...",
        "category": "unscheduled",
        "incremental_info": {  // Only included when incremental=true
            "original_count": 10,
            "filtered_count": 5,
            "excluded_count": 5,
            "fetch_date": "2026-01-10"
        }
    }

    Notes:
        - Uses latest completed job's defects
        - Notification settings from config/teams_service.yaml
        - Owner @mention can be enabled/disabled via config
        - Large defect lists are split into multiple cards
        - incremental=true filters out defects already fetched today
    """
    try:
        from qm_app.services.teams_service.customer_defect_notification_service import (
            CustomerDefectNotificationService
        )

        data = validate_json_body(request)

        # Extract parameters
        category = data.get('category', 'unscheduled')
        webhook_url = data.get('webhook_url', None)
        limit = data.get('limit', None)
        incremental_param = data.get('incremental', True)

        # Validate category
        valid_categories = ['unscheduled', 'urgent_research', 'future_release', 'requires_rca']
        if category not in valid_categories:
            return create_error_response(
                f"Invalid category: {category}. Valid options: {valid_categories}"
            )

        # Parse limit parameter
        if limit:
            try:
                limit = int(limit)
            except ValueError:
                return create_error_response("Invalid limit parameter")

        # Parse incremental parameter
        incremental = True  # Default to True
        if incremental_param is not None:
            if isinstance(incremental_param, bool):
                incremental = incremental_param
            elif isinstance(incremental_param, str):
                incremental_lower = incremental_param.lower()
                if incremental_lower in ('true', '1', 'yes'):
                    incremental = True
                elif incremental_lower in ('false', '0', 'no'):
                    incremental = False
                else:
                    return create_error_response(
                        f"Invalid incremental parameter: {incremental_param}. Use 'true' or 'false'."
                    )
            elif isinstance(incremental_param, int):
                incremental = bool(incremental_param)
            else:
                return create_error_response(
                    f"Invalid incremental parameter: {incremental_param}. Use 'true' or 'false'."
                )

        db_service = CustomerDefectDBService()

        # Get latest completed job
        latest_job = async_to_sync(db_service.get_latest_job_by_status_async)(status='completed')

        if not latest_job:
            return create_error_response("No completed job found", status_code=404)

        # Get defects for the category
        defects = async_to_sync(db_service.get_defects_by_job_async)(
            job_id=latest_job.job_id,
            category=category
        )

        # Apply incremental filtering if requested
        incremental_info = None
        if incremental:
            defects, incremental_result = async_to_sync(db_service.filter_incremental_async)(
                defects=defects,
                category=category
            )
            incremental_info = {
                'original_count': incremental_result.original_count,
                'filtered_count': incremental_result.filtered_count,
                'excluded_count': incremental_result.excluded_count,
                'fetch_date': incremental_result.fetch_date.isoformat() if incremental_result.fetch_date else None
            }

        # Apply limit if specified (after incremental filtering)
        if limit:
            defects = defects[:limit]

        # Build API response format for notification service
        api_response_data = {
            'success': True,
            'total': len(defects),
            'job_id': latest_job.job_id,
            'category': category,
            'defects': []
        }

        for defect in defects:
            api_response_data['defects'].append({
                'key': defect.key,
                'summary': defect.summary,
                'description': defect.description,
                'category': defect.category,
                'status': defect.status,
                'priority': defect.priority,
                'assignee': defect.assignee,
                'reporter': defect.reporter,
                'proposed_owner': defect.proposed_owner,
                'new_proposed_owner': defect.new_proposed_owner,
                'reason': defect.reason,
                'confidence': defect.confidence,
                'created': defect.defect_created.isoformat() if defect.defect_created else None,
                'updated': defect.defect_updated.isoformat() if defect.defect_updated else None,
                'issuetype': defect.issuetype,
                'project': defect.project,
                'labels': defect.labels,
                'components': defect.components,
                'url': defect.url,
                'affected_customers': defect.affected_customers_text,
            })

        logger.info(f"Sending Teams notification for {len(defects)} {category} defects (incremental={incremental})")

        # Send notification
        notification_service = CustomerDefectNotificationService()
        result = async_to_sync(notification_service.send_defect_notification)(
            api_response=api_response_data,
            webhook_url=webhook_url
        )

        if result.success:
            logger.info(
                f"Teams notification sent: {result.cards_sent} cards, "
                f"{result.defects_notified} defects"
            )
            response_data = {
                'cards_sent': result.cards_sent,
                'defects_notified': result.defects_notified,
                'message': result.message,
                'job_id': latest_job.job_id,
                'category': category
            }
            # Include incremental_info if incremental mode was used
            if incremental_info is not None:
                response_data['incremental_info'] = incremental_info

            return create_success_response(response_data)
        else:
            logger.error(f"Teams notification failed: {result.errors}")
            return JsonResponse({
                'success': False,
                'cards_sent': result.cards_sent,
                'defects_notified': result.defects_notified,
                'message': result.message,
                'errors': result.errors
            }, status=500)

    except ValidationError as e:
        return create_error_response(str(e))
    except Exception as e:
        logger.error(f"Error sending Teams notification: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)
