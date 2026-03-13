"""
Visual Diff Analysis Views - Django implementation with polling support
Handles Jenkins CI job/view analysis with status polling updates
"""

import json
import logging
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from qm_app.services.visual_diff.vision_model_service import VisionModelService

try:
    from django.core.cache import cache
    CACHE_AVAILABLE = True
except Exception:
    CACHE_AVAILABLE = False
    cache = None

logger = logging.getLogger(__name__)

# In-memory storage for task results (fallback if cache is not available)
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


def _convert_to_proxy_url(image_url, request, username=None, api_token=None):
    """
    Convert a Jenkins image URL to a proxy URL to bypass CORS restrictions

    Args:
        image_url: Original Jenkins image URL
        request: Django request object (to build absolute URL)
        username: Optional Jenkins username
        api_token: Optional Jenkins API token

    Returns:
        Proxied URL that goes through our server
    """
    if not image_url:
        return None

    # Import quote here to avoid unused import warning
    from urllib.parse import quote

    # Build the proxy URL
    # The proxy endpoint is at /visual-diff/image-proxy/
    proxy_base = request.build_absolute_uri('/visual-diff/image-proxy/')

    # URL encode the image URL
    encoded_url = quote(image_url, safe='')

    # Build the full proxy URL with the image URL as a query parameter
    proxy_url = f"{proxy_base}?url={encoded_url}"

    # Add authentication parameters if provided
    if username and api_token:
        proxy_url += f"&username={quote(username, safe='')}&token={quote(api_token, safe='')}"

    return proxy_url


def visual_diff_dashboard(request):
    """Main Visual Diff Analysis dashboard"""
    # Get available vision models from config
    vision_models = VisionModelService.get_vision_models()
    default_model = VisionModelService.get_default_model()

    context = {
        'current_section': 'visual_diff',
        'vision_models': vision_models,
        'default_vision_model': default_model,
    }
    return render(request, 'visual_diff_ui/analysis.html', context)


def visual_diff_reports(request):
    """Visual Diff Report History page"""
    context = {
        'current_section': 'visual_diff',
    }
    return render(request, 'visual_diff_ui/reports.html', context)


@method_decorator(csrf_exempt, name='dispatch')
class VisualDiffAnalysisView(View):
    """
    Handle visual diff analysis requests using Celery tasks

    This view delegates long-running analysis to Celery workers instead of
    using threading.Thread, following best practices from BACKEND_BEST_PRACTICES.md
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            jenkins_url = data.get('jenkins_url')
            username = data.get('username', '')
            api_token = data.get('api_token', '')
            max_jobs = data.get('max_jobs')
            use_db = data.get('use_db', True)
            # Get vision model from request or use default
            vision_model = data.get('vision_model', VisionModelService.get_default_model())

            # Validate the vision model
            if not VisionModelService.is_valid_model(vision_model):
                logger.warning(f"Invalid vision model '{vision_model}', using default")
                vision_model = VisionModelService.get_default_model()

            if not jenkins_url:
                return JsonResponse({'error': 'jenkins_url is required'}, status=400)

            # Convert max_jobs to int if provided
            if max_jobs:
                try:
                    max_jobs = int(max_jobs)
                except (ValueError, TypeError):
                    max_jobs = None

            # Import Celery task
            from qm_app.services.visual_diff.tasks import visual_diff_analysis_task

            # Start Celery task instead of threading
            task = visual_diff_analysis_task.delay(
                jenkins_url=jenkins_url,
                username=username if username else None,
                api_token=api_token if api_token else None,
                max_jobs=max_jobs,
                cache_enabled=use_db,
                vision_model=vision_model,
                analysis_mode='standard',
                feature_context=None
            )

            logger.info(f"Started Celery task {task.id} for Jenkins URL: {jenkins_url}")

            return JsonResponse({
                'status': 'started',
                'task_id': task.id,
                'message': 'Visual diff analysis started'
            })

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)
        except Exception as e:
            logger.error(f"Failed to start analysis: {str(e)}", exc_info=True)
            return JsonResponse({'error': str(e)}, status=500)


class VisualDiffTaskStatusView(View):
    """Poll for task status and results without WebSocket"""

    def get(self, request, task_id):
        """Get current status and result of a task"""
        try:
            # Get task status
            status_data = _get_task_status(task_id)

            if not status_data:
                return JsonResponse({
                    'status': 'not_found',
                    'message': 'Task not found'
                }, status=404)

            # Build response with status
            response = {
                'status': status_data['status'],
                'progress': status_data.get('progress', 0),
                'message': status_data.get('message', ''),
            }

            # If there's an error, include it
            if status_data.get('error'):
                response['error'] = status_data['error']

            # If task is completed, include the result
            if status_data['status'] == 'completed':
                result_data = _get_task_result(task_id)
                if result_data:
                    response['report'] = result_data
                else:
                    logger.warning(f"Task {task_id} marked as completed but no result found")
                    response['status'] = 'error'
                    response['message'] = 'Report data not available'

            return JsonResponse(response)

        except Exception as e:
            logger.error(f"Failed to get task status: {str(e)}", exc_info=True)
            return JsonResponse({
                'status': 'error',
                'message': str(e)
            }, status=500)


class VisualDiffCeleryTaskStatusView(View):
    """
    Get the status of a Celery visual diff analysis task.

    Returns JSON response with task state and progress:
    {
        'state': 'PROGRESS' | 'SUCCESS' | 'FAILURE' | 'PENDING',
        'meta': {
            'progress': 0-100,
            'message': 'Current operation...'
        },
        'result': {...}  # Only present when state='SUCCESS'
    }
    """

    def get(self, request, task_id):
        """Get task status from Celery result backend"""
        try:
            from celery.result import AsyncResult
            from qm_app.services.cache_service.cache_utils import safe_cache_get

            task = AsyncResult(task_id)

            # Safely access task state - protect against corrupted metadata
            try:
                task_state = task.state
            except (ValueError, KeyError) as e:
                # Handle corrupted task metadata
                logger.warning(f"Corrupted task metadata for {task_id}: {e}")

                # Try cleanup
                try:
                    task.forget()
                    logger.info(f"Cleaned up corrupted task metadata for {task_id}")
                except Exception:
                    pass

                # Try cache fallback
                cached_result = safe_cache_get(f'visual_diff_result:{task_id}')
                if cached_result:
                    return JsonResponse({
                        'state': 'SUCCESS',
                        'task_id': task_id,
                        'result': cached_result,
                        'progress': 100,
                        'message': 'Analysis completed (recovered from cache)'
                    })
                else:
                    return JsonResponse({
                        'state': 'FAILURE',
                        'task_id': task_id,
                        'error': 'Task metadata corrupted',
                        'message': 'Unable to retrieve task status'
                    })

            response_data = {
                'state': task_state,
                'task_id': task_id
            }

            if task_state == 'PROGRESS':
                response_data.update({
                    'meta': task.info,
                    'progress': task.info.get('progress', 0),
                    'message': task.info.get('message', '')
                })
            elif task_state == 'SUCCESS':
                response_data.update({
                    'result': task.result,
                    'progress': 100,
                    'message': 'Analysis completed successfully'
                })
            elif task_state == 'FAILURE':
                response_data.update({
                    'meta': task.info if hasattr(task, 'info') and isinstance(task.info, dict) else {},
                    'error': str(task.info.get('error', 'Unknown error') if hasattr(task, 'info') and isinstance(task.info, dict) else task.info),
                    'message': task.info.get('message', 'Analysis failed') if hasattr(task, 'info') and isinstance(task.info, dict) else 'Analysis failed'
                })
            else:  # PENDING
                response_data.update({
                    'progress': 0,
                    'message': 'Task is queued...'
                })

            return JsonResponse(response_data)

        except Exception as e:
            logger.error(f"Failed to get Celery task status: {str(e)}", exc_info=True)
            return JsonResponse({
                'state': 'FAILURE',
                'error': str(e),
                'message': 'Failed to retrieve task status'
            }, status=500)
