"""
AWS Management Views - Django implementation
Includes WebSocket-based views and Celery-based API endpoints
"""

import json
import uuid
import logging
from functools import wraps

from celery.result import AsyncResult
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
from django.views import View
from django.core.cache import cache

from qm_app.services.aws_service.aws_helper import AWSHelperService
from qm_app.services.aws_service.config import (
    RATE_LIMIT_MAX_REQUESTS,
    RATE_LIMIT_WINDOW
)
from qm_app.services.aws_service.serializers import (
    AWSUpdateHostsRequestSerializer,
    AWSUpgradeRequestSerializer
)
from qm_app.services.aws_service.tasks import (
    aws_update_hosts_task,
    aws_upgrade_library_task,
    aws_upgrade_collaboration_task
)
from qm_app.utils.logger import app_logger as logger
import threading

logger = logging.getLogger(__name__)


def aws_dashboard(request):
    """Main AWS management dashboard - uses Celery-based operations with HTTP polling"""
    context = {
        'current_section': 'aws',
    }
    return render(request, 'aws_ui/aws_operations.html', context)


@method_decorator(csrf_exempt, name='dispatch')
class AWSHostsView(View):
    """Handle hosts file update requests"""

    def post(self, request):
        try:
            data = json.loads(request.body)
            env_id = data.get('env_id')
            user = data.get('user', 'mstr')
            pwd = data.get('pwd', 'dZ3kV2aOTfVi')
            restapi_key = data.get('restapi_key')

            if not env_id:
                return JsonResponse({'error': 'env_id is required'}, status=400)

            task_id = str(uuid.uuid4())

            def run_task():
                try:
                    secret = restapi_key or ''  # Use empty string to fallback to settings.AWS_API_KEY
                    aws_helper = AWSHelperService(
                        env_id=env_id, user=user, pwd=pwd,
                        secret=secret, task_id=task_id
                    )
                    aws_helper.update_hosts()
                    aws_helper.close_session()
                except Exception as e:
                    logger.error(f"Hosts update failed: {str(e)}")

            thread = threading.Thread(target=run_task)
            thread.daemon = True
            thread.start()

            return JsonResponse({
                'status': 'started',
                'task_id': task_id,
                'message': 'Hosts file update started'
            })

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)


@method_decorator(csrf_exempt, name='dispatch')
class AWSVersionBranchView(View):
    """Handle version upgrade from branch requests"""

    def post(self, request):
        try:
            data = json.loads(request.body)
            env_id = data.get('env_id')
            user = data.get('user', 'mstr')
            pwd = data.get('pwd', 'dZ3kV2aOTfVi')
            restapi_key = data.get('restapi_key')
            branch = data.get('branch', 'm2021')
            service = data.get('service')

            if not env_id:
                return JsonResponse({'error': 'env_id is required'}, status=400)
            if not service or service not in ['library', 'collaboration']:
                return JsonResponse({'error': 'service must be library or collaboration'}, status=400)

            task_id = str(uuid.uuid4())

            def run_task():
                try:
                    secret = restapi_key or ''  # Use empty string to fallback to settings.AWS_API_KEY
                    aws_helper = AWSHelperService(
                        env_id=env_id, user=user, pwd=pwd,
                        secret=secret, task_id=task_id
                    )

                    if service == 'library':
                        aws_helper.upgrade_library_with_latest_version(branch)
                    elif service == 'collaboration':
                        aws_helper.upgrade_collaboration_with_latest_version(branch)

                    aws_helper.close_session()
                except Exception as e:
                    # Error should already be sent by aws_helper, just log here
                    logger.error(f"Version upgrade failed: {str(e)}")

            thread = threading.Thread(target=run_task)
            thread.daemon = True
            thread.start()

            return JsonResponse({
                'status': 'started',
                'task_id': task_id,
                'message': f'{service.title()} upgrade from branch {branch} started'
            })

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)


@method_decorator(csrf_exempt, name='dispatch')
class AWSVersionLinkView(View):
    """Handle version upgrade from URL requests"""

    def post(self, request):
        try:
            data = json.loads(request.body)
            env_id = data.get('env_id')
            user = data.get('user', 'mstr')
            pwd = data.get('pwd', 'dZ3kV2aOTfVi')
            restapi_key = data.get('restapi_key')
            service = data.get('service')
            url = data.get('url')

            if not env_id:
                return JsonResponse({'error': 'env_id is required'}, status=400)
            if not service or service not in ['library', 'collaboration']:
                return JsonResponse({'error': 'service must be library or collaboration'}, status=400)
            if not url:
                return JsonResponse({'error': 'url is required'}, status=400)

            task_id = str(uuid.uuid4())

            def run_task():
                try:
                    secret = restapi_key or ''  # Use empty string to fallback to settings.AWS_API_KEY
                    aws_helper = AWSHelperService(
                        env_id=env_id, user=user, pwd=pwd,
                        secret=secret, task_id=task_id
                    )

                    if service == 'library':
                        aws_helper.upgrade_library_with_link(url)
                    elif service == 'collaboration':
                        aws_helper.upgrade_collaboration_with_link(url)

                    aws_helper.close_session()
                except Exception as e:
                    # Error should already be sent by aws_helper, just log here
                    logger.error(f"Version upgrade from URL failed: {str(e)}")

            thread = threading.Thread(target=run_task)
            thread.daemon = True
            thread.start()

            return JsonResponse({
                'status': 'started',
                'task_id': task_id,
                'message': f'{service.title()} upgrade from URL started'
            })

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)


# ==============================================================================
# Celery-based API Endpoints (HTTP Polling)
# ==============================================================================

def rate_limit(max_requests=None, window=None):
    """
    Rate limiting decorator for AWS operations.

    Args:
        max_requests: Maximum requests allowed (default: from constants)
        window: Time window in seconds (default: from constants)
    """
    max_reqs = max_requests or RATE_LIMIT_MAX_REQUESTS
    time_window = window or RATE_LIMIT_WINDOW

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            key = f"rate_limit:aws:{request.META.get('REMOTE_ADDR')}"
            count = cache.get(key, 0)

            if count >= max_reqs:
                return JsonResponse(
                    {
                        'error': 'Rate limit exceeded. Please try again later.',
                        'retry_after': time_window
                    },
                    status=429
                )

            cache.set(key, count + 1, time_window)
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


@csrf_exempt
@require_http_methods(["POST"])
@rate_limit()
def aws_update_hosts(request):
    """
    API endpoint to start update hosts operation.

    POST /api/aws/update-hosts/
    Body: {
        "env_id": "12345",
        "username": "mstr",
        "password": "secret",
        "api_key": "optional-key"
    }

    Returns:
        JSON: {"task_id": "uuid", "status": "PENDING"}
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    serializer = AWSUpdateHostsRequestSerializer(data=data)
    if not serializer.is_valid():
        return JsonResponse({'errors': serializer.errors}, status=400)

    validated = serializer.validated_data

    # Start Celery task
    task = aws_update_hosts_task.delay(
        env_id=validated['env_id'],
        username=validated['username'],
        password=validated['password'],
        api_key=validated.get('api_key', '')
    )

    logger.info(f"Started update_hosts task {task.id} for env-{validated['env_id']}")

    return JsonResponse({
        'task_id': task.id,
        'status': 'PENDING',
        'message': 'Task queued successfully'
    })


@csrf_exempt
@require_http_methods(["POST"])
@rate_limit()
def aws_upgrade_library(request):
    """
    API endpoint to start library upgrade operation.

    POST /api/aws/upgrade-library/
    Body: {
        "env_id": "12345",
        "username": "mstr",
        "password": "secret",
        "api_key": "optional-key",
        "branch": "m2021",
        "download_link": "https://jfrog.internal.microstrategy.com/..."
    }

    Returns:
        JSON: {"task_id": "uuid", "status": "PENDING"}
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    serializer = AWSUpgradeRequestSerializer(data=data)
    if not serializer.is_valid():
        return JsonResponse({'errors': serializer.errors}, status=400)

    validated = serializer.validated_data

    task = aws_upgrade_library_task.delay(
        env_id=validated['env_id'],
        username=validated['username'],
        password=validated['password'],
        api_key=validated.get('api_key', ''),
        branch=validated.get('branch', 'm2021'),
        download_link=validated.get('download_link', '')
    )

    logger.info(f"Started upgrade_library task {task.id} for env-{validated['env_id']}")

    return JsonResponse({
        'task_id': task.id,
        'status': 'PENDING',
        'message': 'Task queued successfully'
    })


@csrf_exempt
@require_http_methods(["POST"])
@rate_limit()
def aws_upgrade_collaboration(request):
    """
    API endpoint to start collaboration upgrade operation.

    POST /api/aws/upgrade-collaboration/
    Body: {
        "env_id": "12345",
        "username": "mstr",
        "password": "secret",
        "api_key": "optional-key",
        "branch": "m2021",
        "download_link": "https://jfrog.internal.microstrategy.com/..."
    }

    Returns:
        JSON: {"task_id": "uuid", "status": "PENDING"}
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    serializer = AWSUpgradeRequestSerializer(data=data)
    if not serializer.is_valid():
        return JsonResponse({'errors': serializer.errors}, status=400)

    validated = serializer.validated_data

    task = aws_upgrade_collaboration_task.delay(
        env_id=validated['env_id'],
        username=validated['username'],
        password=validated['password'],
        api_key=validated.get('api_key', ''),
        branch=validated.get('branch', 'm2021'),
        download_link=validated.get('download_link', '')
    )

    logger.info(f"Started upgrade_collaboration task {task.id} for env-{validated['env_id']}")

    return JsonResponse({
        'task_id': task.id,
        'status': 'PENDING',
        'message': 'Task queued successfully'
    })


@require_http_methods(["GET"])
def aws_task_status(request, task_id):
    """
    Get the status of an AWS operation task.

    GET /api/aws/task-status/<task_id>/

    Returns:
        JSON: {
            "state": "PROGRESS|SUCCESS|FAILURE|PENDING",
            "progress": 0-100,
            "message": "Current operation...",
            "result": {...}  // Only on SUCCESS
        }
    """
    task = AsyncResult(task_id)

    response_data = {
        'state': task.state,
        'task_id': task_id
    }

    if task.state == 'PROGRESS':
        response_data.update({
            'progress': task.info.get('progress', 0),
            'message': task.info.get('message', ''),
            'status': task.info.get('status', 'running')
        })
    elif task.state == 'SUCCESS':
        response_data.update({
            'result': task.result,
            'progress': 100,
            'message': 'Operation completed successfully'
        })
    elif task.state == 'FAILURE':
        response_data.update({
            'error': str(task.info) if task.info else 'Unknown error',
            'progress': 0,
            'message': 'Operation failed'
        })
    else:  # PENDING
        response_data.update({
            'progress': 0,
            'message': 'Task is queued...'
        })

    return JsonResponse(response_data)
