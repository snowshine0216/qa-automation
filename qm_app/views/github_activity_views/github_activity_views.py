"""
GitHub Activity Summary API Views

REST API endpoints for GitHub activity summarization with Celery task tracking.
Follows patterns from jira_views and visual_diff_views.

Endpoints:
    POST /api/github/activity-summary/ - Start a new summary task
    GET /api/github/activity-summary/{task_id}/ - Poll task status

Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 6.2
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


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ActivitySummaryStartThrottle])
def start_github_activity_summary(request):
    """
    Start a GitHub activity summary task.

    POST /api/github/activity-summary/

    Request Body (all optional):
        {
            "start_time": "2026-01-01T00:00:00+08:00",
            "end_time": "2026-01-14T23:59:59+08:00",
            "user_list": ["xuyin_mstr"],
            "repos": ["mstr-kiai/web-dossier"],
            "timezone": "Asia/Shanghai",
            "timeout_per_user": 45  // Per-user timeout in seconds (5-300, default: 30)
        }

    Response (202 Accepted):
        {
            "success": true,
            "task_id": "uuid-string",
            "status": "STARTED",
            "message": "GitHub activity summary task started"
        }

    Response (400 Bad Request):
        {
            "success": false,
            "error": {"field_name": ["error message"]}
        }
    """
    from qm_app.serializers.github_serializers import (
        GitHubActivitySummaryRequestSerializer
    )
    from qm_app.tasks.github_activity_tasks import summarize_github_activity_task

    try:
        # Validate request
        serializer = GitHubActivitySummaryRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return JsonResponse({
                'success': False,
                'error': serializer.errors
            }, status=400)

        # Convert validated data to dict for Celery
        request_dict = _prepare_request_dict(serializer.validated_data)

        # Start Celery task
        task = summarize_github_activity_task.delay(request_dict)

        logger.info(
            f"GitHub activity summary task started: {task.id}, "
            f"users: {request_dict.get('user_list', 'default')}"
        )

        return JsonResponse({
            'success': True,
            'task_id': task.id,
            'status': 'STARTED',
            'message': 'GitHub activity summary task started'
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
def get_github_activity_summary_status(request, task_id):
    """
    Poll for task status and results.

    GET /api/github/activity-summary/{task_id}/

    Response (200 OK):
        # In Progress:
        {
            "success": true,
            "task_id": "uuid",
            "status": "FETCHING",
            "progress": {
                "percent": 35,
                "current_user": "xuyin_mstr",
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
            'status': _map_celery_state(result.state)
        }

        # Add progress info for in-progress states
        if result.state in ['STARTED', 'FETCHING', 'SUMMARIZING', 'AGGREGATING', 'PROGRESS']:
            if result.info:
                response['progress'] = _build_progress_response(result.info)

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
                    response['progress'] = _build_progress_response(result.info)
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
    if validated_data.get('repos'):
        request_dict['repos'] = validated_data['repos']
    if validated_data.get('timezone'):
        request_dict['timezone'] = validated_data['timezone']
    if validated_data.get('timeout_per_user'):
        request_dict['timeout_per_user'] = validated_data['timeout_per_user']

    return request_dict


def _map_celery_state(state: str) -> str:
    """Map Celery task state to API response status."""
    mapping = {
        'PENDING': 'PENDING',
        'STARTED': 'STARTED',
        'FETCHING': 'FETCHING',
        'SUMMARIZING': 'SUMMARIZING',
        'AGGREGATING': 'AGGREGATING',
        'PROGRESS': 'PROCESSING',
        'SUCCESS': 'COMPLETED',
        'FAILURE': 'FAILED',
        'REVOKED': 'CANCELLED',
        'TIMEOUT': 'TIMEOUT',
    }
    return mapping.get(state, state)


def _build_progress_response(info: dict) -> dict:
    """Build progress response from Celery task info."""
    if not isinstance(info, dict):
        return {'percent': 0, 'message': str(info)}

    return {
        'percent': info.get('progress_percent', 0),
        'current_user': info.get('current_user'),
        'current_user_index': info.get('current_user_index'),
        'total_users': info.get('total_users'),
        'current_batch': info.get('current_batch'),
        'total_batches': info.get('total_batches'),
        'message': info.get('message'),
    }
