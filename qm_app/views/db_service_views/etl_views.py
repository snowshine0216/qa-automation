"""
ETL API Views

Provides REST API endpoints for triggering ETL operations.
Supports both sync (legacy class-based views) and async (Celery) execution patterns.

Async Pattern Endpoints:
    - POST /api/etl/execute/ - Start ETL task (returns task_id)
    - GET /api/etl/execute/{task_id}/ - Poll task status and results

Legacy Endpoints (backward compatible):
    - POST /api/etl/execute - Execute ETL synchronously (class-based view)
    - GET /api/etl/health - Check database connection health

Design Reference: ETL_DECOUPLING_TDD_PLAN.md
"""

import logging
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from celery.result import AsyncResult

from qm_app.services.db_service.etl_service import EtlStoredProcService
from qm_app.utils.api_utils import map_celery_state, build_progress_response
from qm_app.utils.throttles import (
    ActivitySummaryStartThrottle,
    ActivitySummaryPollingThrottle,
)
from qm_app.utils.logger import app_logger as logger


# ==============================================================================
# Async API Endpoints (Celery-based)
# ==============================================================================

@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ActivitySummaryStartThrottle])
def start_etl_execution(request):
    """
    Start an ETL execution task.

    POST /api/etl/execute/

    Request Body:
        {
            "mode": "new",           // Optional: "legacy" or "new" (default: "new")
            "part": "all",           // Optional: "all", "build", "results" (default: "all")
            "procedure_name": null,  // Optional: override for legacy mode
            "timeout": 300           // Optional: timeout in seconds
        }

    Response (202 Accepted):
        {
            "success": true,
            "task_id": "uuid",
            "status": "PENDING",
            "message": "ETL task started"
        }
    """
    from qm_app.tasks.etl_tasks import execute_etl_task

    try:
        # Validate mode
        mode = request.data.get('mode', 'new')
        if mode not in ['legacy', 'new']:
            return Response(
                {'success': False, 'error': f"Invalid mode: {mode}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate part
        part = request.data.get('part', 'all')
        if part not in ['all', 'build', 'results']:
            return Response(
                {'success': False, 'error': f"Invalid part: {part}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Prepare request dict
        request_dict = {
            'mode': mode,
            'part': part,
            'procedure_name': request.data.get('procedure_name'),
            'timeout': request.data.get('timeout')
        }

        # Start Celery task
        result = execute_etl_task.delay(request_dict)

        return Response(
            {
                'success': True,
                'task_id': result.id,
                'status': 'PENDING',
                'message': 'ETL task started'
            },
            status=status.HTTP_202_ACCEPTED
        )

    except Exception as e:
        logger.error(f"Failed to start ETL task: {e}", exc_info=True)
        return Response(
            {'success': False, 'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([ActivitySummaryPollingThrottle])
def get_etl_execution_status(request, task_id: str):
    """
    Poll for ETL task status and results.

    GET /api/etl/execute/{task_id}/

    Response (200 OK):
        # In Progress:
        {
            "success": true,
            "task_id": "uuid",
            "status": "EXECUTING",
            "progress": {
                "stage": "build_summary",
                "percent": 50,
                "message": "Executing Part 1: Build Summary"
            }
        }

        # Completed:
        {
            "success": true,
            "task_id": "uuid",
            "status": "COMPLETED",
            "result": { ... }
        }

        # Failed:
        {
            "success": false,
            "task_id": "uuid",
            "status": "FAILED",
            "error": "Error message"
        }
    """
    # Custom state mappings for ETL
    etl_state_mappings = {
        'EXECUTING': 'IN_PROGRESS',
        'STARTED': 'STARTED',
    }

    try:
        task_result = AsyncResult(task_id)
        state = task_result.state

        if state == 'PENDING':
            return Response({
                'success': True,
                'task_id': task_id,
                'status': 'PENDING',
                'progress': {'stage': 'pending', 'percent': 0, 'message': 'Task queued'}
            })

        elif state == 'SUCCESS':
            return Response({
                'success': True,
                'task_id': task_id,
                'status': 'COMPLETED',
                'result': task_result.result
            })

        elif state == 'FAILURE':
            error_info = task_result.info or {}
            if isinstance(error_info, dict):
                error_message = error_info.get('error_message', str(task_result.result))
            else:
                error_message = str(task_result.result)
            return Response({
                'success': False,
                'task_id': task_id,
                'status': 'FAILED',
                'error': error_message
            })

        elif state == 'TIMEOUT':
            return Response({
                'success': False,
                'task_id': task_id,
                'status': 'TIMEOUT',
                'error': 'ETL execution timed out'
            })

        else:
            # In progress states: STARTED, EXECUTING
            info = task_result.info or {}
            return Response({
                'success': True,
                'task_id': task_id,
                'status': map_celery_state(state, etl_state_mappings),
                'progress': build_progress_response(info)
            })

    except Exception as e:
        logger.error(f"Failed to get ETL task status: {e}", exc_info=True)
        return Response(
            {'success': False, 'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# ==============================================================================
# Legacy Class-Based Views (Backward Compatible)
# ==============================================================================

@method_decorator(csrf_exempt, name='dispatch')
class ExecuteEtlView(View):
    """
    Legacy API endpoint to execute ETL stored procedure synchronously.

    POST /api/etl/execute

    Request Body (optional):
    {
        "procedure_name": "dbo.spExecute_ETL",  # Optional, custom procedure
        "timeout": 300                          # Optional, timeout in seconds
    }

    Response:
    {
        "success": true,
        "procedure_name": "dbo.spExecute_ETL",
        "execution_time_seconds": 45.23,
        "rows_affected": 1000,
        "started_at": "2025-12-15T10:00:00",
        "completed_at": "2025-12-15T10:00:45",
        "error_message": null
    }

    Note: This is a synchronous endpoint. For async execution, use the
    POST /api/etl/execute/ (with trailing slash) which uses Celery.
    """

    def post(self, request):
        """Execute the ETL stored procedure."""
        import json
        from qm_app.services.db_service.models import EtlExecutionMode, EtlPart

        # Parse optional parameters from request body
        procedure_name = None
        timeout = None
        mode = EtlExecutionMode.NEW
        part = EtlPart.ALL

        if request.body:
            try:
                body = json.loads(request.body)
                procedure_name = body.get('procedure_name')
                timeout = body.get('timeout')

                # Support new mode/part parameters
                mode_str = body.get('mode', 'new')
                mode = EtlExecutionMode(mode_str) if mode_str else EtlExecutionMode.NEW

                part_str = body.get('part', 'all')
                part = EtlPart(part_str) if part_str else EtlPart.ALL

            except json.JSONDecodeError:
                pass  # Use defaults

        logging.getLogger(__name__).info("ETL execution requested via API")

        try:
            with EtlStoredProcService() as service:
                result = service.execute_etl_procedure(
                    mode=mode,
                    part=part,
                    procedure_name=procedure_name,
                    timeout=timeout
                )

            status_code = 200 if result.success else 500
            return JsonResponse(result.to_dict(), status=status_code)

        except Exception as e:
            logging.getLogger(__name__).exception("Failed to execute ETL procedure")
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)

    def get(self, request):
        """Return API information for GET requests."""
        return JsonResponse({
            'endpoint': '/api/etl/execute',
            'method': 'POST',
            'description': 'Execute the ETL stored procedure',
            'parameters': {
                'mode': "Execution mode: 'new' (default) or 'legacy'",
                'part': "Part to execute: 'all' (default), 'build', or 'results'",
                'procedure_name': 'Optional custom procedure name (for legacy mode)',
                'timeout': 'Optional timeout in seconds'
            },
            'async_endpoint': {
                'start': 'POST /api/etl/execute/',
                'poll': 'GET /api/etl/execute/{task_id}/',
                'description': 'Use trailing slash endpoints for async Celery execution'
            }
        })


@method_decorator(csrf_exempt, name='dispatch')
class EtlHealthView(View):
    """
    API endpoint to check ETL service health.

    GET /api/etl/health

    Response:
    {
        "healthy": true,
        "server": "techsql2022.labs.microstrategy.com",
        "database": "POSTTESTDB",
        "timestamp": "2025-12-15T10:00:00"
    }
    """

    def get(self, request):
        """Check database connection health."""
        try:
            with EtlStoredProcService() as service:
                health = service.check_connection_health()

            status_code = 200 if health.get('healthy') else 503
            return JsonResponse(health, status=status_code)

        except Exception as e:
            logging.getLogger(__name__).exception("Failed to check ETL health")
            return JsonResponse({
                'healthy': False,
                'error': str(e)
            }, status=503)
