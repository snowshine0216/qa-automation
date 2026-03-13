"""
ABA Async Views for long-running operations with progress tracking.
Follows Django conventions for task queues, validation, and rate limiting.
"""

# Standard library
import json

# Third-party
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

# Local
from qm_app.serializers.aba_serializers import (
    WorkflowRequestSerializer,
    StoreRagDataRequestSerializer,
    AnalyzeResultsRequestSerializer
)
from qm_app.services.aba_v2.task_manager import ABATaskManager, TaskStatus
from qm_app.tasks.aba_tasks import (
    run_full_workflow_task,
    run_store_rag_data_task,
    run_analyze_results_task
)
from qm_app.utils.decorators import rate_limit
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


@rate_limit(max_requests=5, window=300)  # 5 requests per 5 minutes
@csrf_exempt
@require_http_methods(["POST"])
def start_full_workflow(request):
    """
    Start the full ABA workflow as a Celery background task.
    Returns immediately with a task_id for polling.

    Rate limited to 5 requests per 5 minutes per IP.
    """
    try:
        # Parse request body
        data = json.loads(request.body) if request.body else {}

        # Validate input using DRF serializer
        serializer = WorkflowRequestSerializer(data=data)
        if not serializer.is_valid():
            logger.warning("Invalid workflow request", extra={
                'errors': serializer.errors,
                'ip': request.META.get('REMOTE_ADDR')
            })
            return JsonResponse({
                'status': 'error',
                'message': 'Validation failed',
                'errors': serializer.errors
            }, status=400)

        validated_data = serializer.validated_data
        build_number = validated_data['build_number']
        consolidate_status = validated_data.get('consolidate_status', 0)

        # Dispatch Celery task (proper task queue pattern)
        task = run_full_workflow_task.delay(
            build_number=build_number,
            consolidate_status=consolidate_status
        )

        # Initialize task in cache immediately to prevent 404 on first poll
        # The Celery task will update this once it starts executing
        ABATaskManager.create_task(task.id, 'full_workflow')

        logger.info("Workflow task dispatched", extra={
            'task_id': task.id,
            'build_number': build_number,
            'consolidate_status': consolidate_status,
            'ip': request.META.get('REMOTE_ADDR')
        })

        return JsonResponse({
            'status': 'started',
            'task_id': task.id,
            'message': f'Full workflow started for build {build_number}'
        })

    except json.JSONDecodeError:
        logger.warning("Invalid JSON in request body")
        return JsonResponse({
            'status': 'error',
            'message': 'Invalid JSON in request body'
        }, status=400)

    except Exception as e:
        logger.error(f"Failed to start workflow: {e}", exc_info=True)
        return JsonResponse({
            'status': 'error',
            'message': 'Internal server error'
        }, status=500)


@require_http_methods(["GET"])
def get_task_status(request, task_id):
    """
    Get the current status of an async task.
    Used for polling progress updates.

    Args:
        task_id: UUID of the task to check
    """
    try:
        # Basic task_id validation (UUID format)
        if not task_id or len(task_id) < 32:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid task ID format'
            }, status=400)

        progress = ABATaskManager.get_status(task_id)

        if not progress:
            logger.debug("Task not found", extra={'task_id': task_id})
            return JsonResponse({
                'status': 'not_found',
                'message': 'Task not found or expired'
            }, status=404)

        response = {
            'status': progress.status.value if isinstance(progress.status, TaskStatus) else progress.status,
            'progress': progress.progress,
            'message': progress.message,
            'current_stage': progress.current_stage,
            'stage_number': progress.stage_number,
            'total_stages': progress.total_stages,
            'logs': progress.logs or []
        }

        if progress.error:
            response['error'] = progress.error

        if progress.result:
            response['result'] = progress.result

        return JsonResponse(response)

    except Exception as e:
        logger.error(f"Failed to get task status: {e}", extra={'task_id': task_id}, exc_info=True)
        return JsonResponse({
            'status': 'error',
            'message': 'Failed to retrieve task status'
        }, status=500)


@rate_limit(max_requests=5, window=300)  # 5 requests per 5 minutes
@csrf_exempt
@require_http_methods(["POST"])
def start_store_rag_data(request):
    """
    Start the Store RAG Data operation as a Celery background task.
    Returns immediately with a task_id for polling.

    Rate limited to 5 requests per 5 minutes per IP.
    """
    try:
        # Parse request body
        data = json.loads(request.body) if request.body else {}

        # Validate input using DRF serializer
        serializer = StoreRagDataRequestSerializer(data=data)
        if not serializer.is_valid():
            logger.warning("Invalid store RAG data request", extra={
                'errors': serializer.errors,
                'ip': request.META.get('REMOTE_ADDR')
            })
            return JsonResponse({
                'status': 'error',
                'message': 'Validation failed',
                'errors': serializer.errors
            }, status=400)

        validated_data = serializer.validated_data
        build_number = validated_data.get('build_number')
        save_value = validated_data.get('save_value', 0)

        # Dispatch Celery task
        task = run_store_rag_data_task.delay(
            build_number=build_number,
            save_value=save_value
        )

        # Initialize task in cache immediately to prevent 404 on first poll
        ABATaskManager.create_task(task.id, 'store_rag_data')

        build_info = f"for build {build_number}" if build_number else "for all pending builds"
        logger.info("Store RAG data task dispatched", extra={
            'task_id': task.id,
            'build_number': build_number,
            'save_value': save_value,
            'ip': request.META.get('REMOTE_ADDR')
        })

        return JsonResponse({
            'status': 'started',
            'task_id': task.id,
            'message': f'Store RAG data started {build_info}'
        })

    except json.JSONDecodeError:
        logger.warning("Invalid JSON in request body")
        return JsonResponse({
            'status': 'error',
            'message': 'Invalid JSON in request body'
        }, status=400)

    except Exception as e:
        logger.error(f"Failed to start store RAG data: {e}", exc_info=True)
        return JsonResponse({
            'status': 'error',
            'message': 'Internal server error'
        }, status=500)


@rate_limit(max_requests=5, window=300)  # 5 requests per 5 minutes
@csrf_exempt
@require_http_methods(["POST"])
def start_analyze_results(request):
    """
    Start the Analyze Results operation as a Celery background task.
    Returns immediately with a task_id for polling.

    Rate limited to 5 requests per 5 minutes per IP.
    """
    try:
        # Parse request body
        data = json.loads(request.body) if request.body else {}

        # Validate input using DRF serializer
        serializer = AnalyzeResultsRequestSerializer(data=data)
        if not serializer.is_valid():
            logger.warning("Invalid analyze results request", extra={
                'errors': serializer.errors,
                'ip': request.META.get('REMOTE_ADDR')
            })
            return JsonResponse({
                'status': 'error',
                'message': 'Validation failed',
                'errors': serializer.errors
            }, status=400)

        validated_data = serializer.validated_data
        build_number = validated_data['build_number']
        consolidate_status = validated_data.get('consolidate_status')
        debug = validated_data.get('debug', False)

        # Dispatch Celery task
        task = run_analyze_results_task.delay(
            build_number=build_number,
            consolidate_status=consolidate_status,
            debug=debug
        )

        # Initialize task in cache immediately to prevent 404 on first poll
        ABATaskManager.create_task(task.id, 'analyze_results')

        logger.info("Analyze results task dispatched", extra={
            'task_id': task.id,
            'build_number': build_number,
            'consolidate_status': consolidate_status,
            'debug': debug,
            'ip': request.META.get('REMOTE_ADDR')
        })

        return JsonResponse({
            'status': 'started',
            'task_id': task.id,
            'message': f'Analyze results started for build {build_number}'
        })

    except json.JSONDecodeError:
        logger.warning("Invalid JSON in request body")
        return JsonResponse({
            'status': 'error',
            'message': 'Invalid JSON in request body'
        }, status=400)

    except Exception as e:
        logger.error(f"Failed to start analyze results: {e}", exc_info=True)
        return JsonResponse({
            'status': 'error',
            'message': 'Internal server error'
        }, status=500)
