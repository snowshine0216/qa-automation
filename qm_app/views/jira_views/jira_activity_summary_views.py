"""
Jira Activity Summary API Views

REST API endpoints for Jira activity summarization with Celery task tracking.
Follows patterns from github_activity_views.py.

Endpoints:
    POST /api/jira/activity-summary/ - Start a new summary task
    GET /api/jira/activity-summary/{task_id}/ - Poll task status

Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 6.1
"""

from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from celery.result import AsyncResult

from qm_app.utils.logger import app_logger as logger
from qm_app.utils.throttles import (
    ActivitySummaryStartThrottle,
    ActivitySummaryPollingThrottle
)
from qm_app.utils.api_utils import map_celery_state, build_progress_response


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ActivitySummaryStartThrottle])
def start_jira_activity_summary(request):
    """
    Start a Jira activity summary task.

    POST /api/jira/activity-summary/

    Request Body (all optional):
        {
            "start_time": "2026-01-01T00:00:00+08:00",
            "end_time": "2026-01-14T23:59:59+08:00",
            "user_list": ["user@example.com"],
            "timezone": "Asia/Shanghai",
            "timeout_per_user": 45  // Per-user timeout in seconds (5-300, default: 30)
        }

    Response (202 Accepted):
        {
            "success": true,
            "task_id": "uuid-string",
            "status": "STARTED",
            "message": "Jira activity summary task started"
        }

    Response (400 Bad Request):
        {
            "success": false,
            "error": {"field_name": ["error message"]}
        }
    """
    from qm_app.serializers.jira_serializers import (
        JiraActivitySummaryRequestSerializer
    )
    from qm_app.tasks.jira_activity_tasks import summarize_jira_activity_task

    try:
        # Validate request
        serializer = JiraActivitySummaryRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return JsonResponse({
                'success': False,
                'error': serializer.errors
            }, status=400)

        # Convert validated data to dict for Celery
        request_dict = _prepare_request_dict(serializer.validated_data)

        # Start Celery task
        task = summarize_jira_activity_task.delay(request_dict)

        logger.info(
            f"Jira activity summary task started: {task.id}, "
            f"users: {request_dict.get('user_list', 'default')}"
        )

        return JsonResponse({
            'success': True,
            'task_id': task.id,
            'status': 'STARTED',
            'message': 'Jira activity summary task started'
        }, status=202)

    except Exception as e:
        logger.error(f"Failed to start task: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([ActivitySummaryPollingThrottle])
def get_jira_activity_summary_status(request, task_id):
    """
    Poll for task status and results.

    GET /api/jira/activity-summary/{task_id}/

    Response (200 OK):
        # In Progress:
        {
            "success": true,
            "task_id": "uuid",
            "status": "FETCHING",
            "progress": {
                "percent": 35,
                "current_user": "user@example.com",
                "message": "Fetching activity..."
            }
        }

        # Completed:
        {
            "success": true,
            "task_id": "uuid",
            "status": "COMPLETED",
            "result": { ... full response ... }
        }

        # Completed with large payload (stored in MinIO):
        {
            "success": true,
            "task_id": "uuid",
            "status": "COMPLETED",
            "result_url": "https://minio.../...",
            "result_inline": false
        }

        # Failed:
        {
            "success": false,
            "task_id": "uuid",
            "status": "FAILED",
            "error": "Error message"
        }
    """
    try:
        result = AsyncResult(task_id)

        response = {
            'success': True,
            'task_id': task_id,
            'status': map_celery_state(result.state)
        }

        # Add progress info for in-progress states
        if result.state in ['STARTED', 'FETCHING', 'SUMMARIZING', 'PROGRESS']:
            if result.info:
                response['progress'] = build_progress_response(result.info)

        # Add result for completed tasks
        elif result.state == 'SUCCESS':
            task_result = result.result

            # Check if result is wrapped in StoredResultReference format
            # This occurs when using SharedResultStorageService
            if isinstance(task_result, dict) and 'result_inline' in task_result:
                if task_result.get('result_inline') is False:
                    # Large payload stored in MinIO - return URL reference
                    response['result_url'] = task_result.get('result_url')
                    response['result_inline'] = False
                    if task_result.get('expires_at'):
                        response['expires_at'] = task_result.get('expires_at')
                else:
                    # Inline result - unwrap the actual result from the wrapper
                    response['result'] = task_result.get('result', task_result)
                    response['result_inline'] = True
            else:
                # Direct result (legacy format or direct task return)
                response['result'] = task_result
                response['result_inline'] = True

            response['progress'] = {'percent': 100, 'message': 'Completed'}

        # Add error for failed tasks
        elif result.state == 'FAILURE':
            response['success'] = False
            if result.info:
                if isinstance(result.info, dict):
                    response['error'] = result.info.get('error', str(result.info))
                    response['progress'] = build_progress_response(result.info)
                else:
                    response['error'] = str(result.info)
            else:
                response['error'] = 'Unknown error'

        # Handle timeout state
        elif result.state == 'TIMEOUT':
            response['success'] = False
            response['status'] = 'TIMEOUT'
            if result.info:
                response['error'] = result.info.get('error', 'Task timed out')
                if result.info.get('timed_out_users'):
                    response['timed_out_users'] = result.info['timed_out_users']

        # Handle pending (task not started or unknown)
        elif result.state == 'PENDING':
            response['status'] = 'PENDING'
            response['progress'] = {
                'percent': 0,
                'message': 'Task pending or not found'
            }

        return JsonResponse(response)

    except Exception as e:
        logger.error(f"Error polling task {task_id}: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': f'Failed to get task status: {str(e)}'
        }, status=500)


def _prepare_request_dict(validated_data: dict) -> dict:
    """
    Prepare request dictionary for Celery task.

    Converts datetime objects to ISO format strings.
    Includes timeout_per_user if provided (otherwise uses config default).
    """
    request_dict = {}

    if validated_data.get('start_time'):
        request_dict['start_time'] = validated_data['start_time'].isoformat()
    if validated_data.get('end_time'):
        request_dict['end_time'] = validated_data['end_time'].isoformat()
    if validated_data.get('user_list'):
        request_dict['user_list'] = validated_data['user_list']
    if validated_data.get('timezone'):
        request_dict['timezone'] = validated_data['timezone']
    if validated_data.get('timeout_per_user'):
        request_dict['timeout_per_user'] = validated_data['timeout_per_user']

    return request_dict
