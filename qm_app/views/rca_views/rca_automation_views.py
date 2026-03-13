"""
RCA Automation API Views

Provides REST API endpoints for generating and updating RCA content.
"""

from django.http import JsonResponse
from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework import serializers

import uuid
import asyncio
import threading

from qm_app.utils.logger import app_logger as logger
from qm_app.services.rca_automation_service.rca_automation_service import RCAAutomationService


# Task status TTL in seconds (1 hour)
TASK_STATUS_TTL = 3600


# =============================================================================
# DRF Serializers for Input Validation
# =============================================================================

class GenerateRCASingleSerializer(serializers.Serializer):
    """Serializer for single RCA generation request."""
    issue_key = serializers.CharField(
        required=True,
        min_length=1,
        max_length=50,
        help_text="Jira issue key (e.g., BCVE-5106)"
    )

    def validate_issue_key(self, value):
        """Validate issue key format."""
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Issue key cannot be empty")
        return value


class GenerateRCABatchSerializer(serializers.Serializer):
    """Serializer for batch RCA generation request."""
    issue_keys = serializers.ListField(
        child=serializers.CharField(min_length=1, max_length=50),
        required=True,
        min_length=1,
        max_length=100,
        help_text="List of Jira issue keys"
    )

    def validate_issue_keys(self, value):
        """Validate and normalize issue keys."""
        if not value:
            raise serializers.ValidationError("Issue keys list cannot be empty")
        # Normalize: strip whitespace and convert to uppercase
        normalized = [key.strip().upper() for key in value if key.strip()]
        # Verify we have at least one valid key after filtering whitespace-only entries
        if not normalized:
            raise serializers.ValidationError(
                "Issue keys list cannot be empty (all provided keys were whitespace-only)"
            )
        return normalized


class RCAUpdateItemSerializer(serializers.Serializer):
    """Serializer for a single RCA update item."""
    issue_key = serializers.CharField(
        required=True,
        min_length=1,
        max_length=50
    )
    rca_content = serializers.CharField(
        required=True,
        min_length=1,
        help_text="RCA content to update"
    )
    # NEW: Optional labels field (comma-separated)
    labels = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=1000,
        help_text="Optional comma-separated labels to add to the Jira issue (e.g., 'label1, label2')"
    )

    def validate_labels(self, value):
        """Validate labels format: each label must be alphanumeric, underscore, hyphen only."""
        from qm_app.services.jira_service.utils.label_utils import (
            parse_labels,
            validate_single_label
        )

        if not value:
            return None

        labels = parse_labels(value)
        if not labels:
            return None

        invalid_labels = [label for label in labels if not validate_single_label(label)]
        if invalid_labels:
            raise serializers.ValidationError(
                f"Invalid labels: {invalid_labels}. Each label must contain only letters, numbers, underscores, or hyphens"
            )
        return value  # Return original string, parsing done in view


class UpdateJiraIssuesSerializer(serializers.Serializer):
    """Serializer for updating Jira issues with RCA content."""
    updates = serializers.ListField(
        child=RCAUpdateItemSerializer(),
        required=True,
        min_length=1,
        max_length=100,
        help_text="List of issue updates"
    )
    # NEW: Global labels field (applies to all issues if item-level not provided)
    labels = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=1000,
        help_text="Optional comma-separated labels to apply to all issues"
    )

    def validate_labels(self, value):
        """Validate global labels format."""
        from qm_app.services.jira_service.utils.label_utils import (
            parse_labels,
            validate_single_label
        )

        if not value:
            return None

        labels = parse_labels(value)
        if not labels:
            return None

        invalid_labels = [label for label in labels if not validate_single_label(label)]
        if invalid_labels:
            raise serializers.ValidationError(
                f"Invalid labels: {invalid_labels}. Each label must contain only letters, numbers, underscores, or hyphens"
            )
        return value


# =============================================================================
# Task Status Management (Redis/Cache-backed)
# =============================================================================

def _store_task_status(task_id, status, progress=0, message='', error=None):
    """Store task status in cache with TTL."""
    status_data = {
        'status': status,
        'progress': progress,
        'message': message,
        'error': error
    }
    cache.set(f'rca_task_status:{task_id}', status_data, timeout=TASK_STATUS_TTL)


def _store_task_result(task_id, result_data):
    """Store task result in cache with TTL."""
    cache.set(f'rca_task_result:{task_id}', result_data, timeout=TASK_STATUS_TTL)


def _get_task_status(task_id):
    """Retrieve task status from cache."""
    return cache.get(f'rca_task_status:{task_id}')


def _get_task_result(task_id):
    """Retrieve task result from cache."""
    return cache.get(f'rca_task_result:{task_id}')


@api_view(['POST'])
@permission_classes([AllowAny])
def generate_rca_single(request):
    """
    Generate RCA for a single issue.

    POST /api/jira/rca/generate

    Request Body:
    {
        "issue_key": "BCVE-5106"
    }

    Response:
    {
        "success": true,
        "issue_key": "BCVE-5106",
        "rca_content": "RCA: ...",
        "pr_urls": ["https://github.com/..."],
        "processing_time_seconds": 3.5
    }
    """
    try:
        # Use DRF serializer for input validation
        serializer = GenerateRCASingleSerializer(data=request.data)
        if not serializer.is_valid():
            return JsonResponse({
                'success': False,
                'error': 'Validation error',
                'details': serializer.errors
            }, status=400)

        issue_key = serializer.validated_data['issue_key']

        # Run async code in a new thread with its own event loop
        # This avoids the CurrentThreadExecutor error
        result_container = {}
        error_container = {}

        def run_async_in_thread():
            try:
                # Create new event loop for this thread
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    rca_service = RCAAutomationService()
                    result = loop.run_until_complete(
                        rca_service.generate_rca_for_issue_async(issue_key)
                    )
                    result_container['result'] = result
                finally:
                    loop.close()
            except Exception as e:
                error_container['error'] = e

        # Run in thread and wait for completion
        thread = threading.Thread(target=run_async_in_thread)
        thread.start()
        thread.join()

        # Check for errors
        if 'error' in error_container:
            raise error_container['error']

        result = result_container.get('result')
        if not result:
            raise Exception("No result returned from RCA generation")

        if result.success:
            return JsonResponse({
                'success': True,
                'issue_key': result.issue_key,
                'rca_content': result.rca_content,
                'pr_urls': result.pr_urls,
                'processing_time_seconds': result.processing_time_seconds
            })
        else:
            return JsonResponse({
                'success': False,
                'issue_key': result.issue_key,
                'error': result.error_message
            }, status=500)

    except Exception as e:
        logger.error(f"Error generating RCA: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@api_view(['POST'])
@permission_classes([AllowAny])
def generate_rca_batch(request):
    """
    Generate RCA for multiple issues (batch).

    POST /api/jira/rca/generate-batch

    Request Body:
    {
        "issue_keys": ["BCVE-5106", "BCED-1559", ...]
    }

    Response:
    {
        "success": true,
        "task_id": "uuid",
        "status": "started",
        "message": "Processing started",
        "total_issues": 10
    }
    """
    try:
        # Use DRF serializer for input validation
        serializer = GenerateRCABatchSerializer(data=request.data)
        if not serializer.is_valid():
            return JsonResponse({
                'success': False,
                'error': 'Validation error',
                'details': serializer.errors
            }, status=400)

        issue_keys = serializer.validated_data['issue_keys']

        # Generate task ID
        task_id = str(uuid.uuid4())
        logger.info(f"Generated batch task_id: {task_id} for {len(issue_keys)} issues")

        def run_batch_processing():
            try:
                logger.info(f"Starting batch processing for task_id: {task_id}")
                _store_task_status(
                    task_id,
                    'running',
                    0,
                    'Starting batch RCA generation...'
                )
                logger.info(f"Stored initial status for task_id: {task_id}")

                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

                try:
                    rca_service = RCAAutomationService()

                    # Progress callback
                    def progress_callback(processed, total, current_key):
                        progress = int((processed / total) * 100)
                        _store_task_status(
                            task_id,
                            'running',
                            progress,
                            f'Processing {current_key} ({processed}/{total})'
                        )

                    # Run batch generation
                    async def run():
                        return await rca_service.generate_rca_for_issues_async(
                            issue_keys,
                            progress_callback=progress_callback
                        )

                    batch_result = loop.run_until_complete(run())

                    # Prepare result data
                    result_data = {
                        'task_id': task_id,
                        'total_issues': batch_result.total_issues,
                        'successful_count': batch_result.successful_count,
                        'failed_count': batch_result.failed_count,
                        'processing_time_seconds': batch_result.processing_time_seconds,
                        'results': [
                            {
                                'issue_key': r.issue_key,
                                'success': r.success,
                                'rca_content': r.rca_content,
                                'pr_urls': r.pr_urls,
                                'error_message': r.error_message
                            }
                            for r in batch_result.results
                        ]
                    }

                    _store_task_result(task_id, result_data)
                    _store_task_status(
                        task_id,
                        'completed',
                        100,
                        'Batch processing completed'
                    )

                finally:
                    loop.close()

            except Exception as e:
                logger.error(f"Batch processing failed: {str(e)}", exc_info=True)
                _store_task_status(
                    task_id,
                    'failed',
                    0,
                    'Processing failed',
                    str(e)
                )

        # Start processing in background thread
        thread = threading.Thread(target=run_batch_processing)
        thread.daemon = True
        thread.start()

        return JsonResponse({
            'success': True,
            'status': 'started',
            'task_id': task_id,
            'message': 'Batch RCA generation started',
            'total_issues': len(issue_keys)
        }, status=202)

    except Exception as e:
        logger.error(f"Error starting batch RCA generation: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_batch_status(request, task_id):
    """
    Get batch processing status.

    GET /api/jira/rca/batch-status/{task_id}

    Response:
    {
        "success": true,
        "status": "running|completed|failed",
        "progress": 50,
        "message": "Processing BCVE-5106 (5/10)",
        "result": {...}  // Only when completed
    }
    """
    try:
        logger.info(f"Checking batch status for task_id: {task_id}")

        status_data = _get_task_status(task_id)

        if not status_data:
            logger.warning(f"Task not found: {task_id}")
            return JsonResponse({
                'success': False,
                'status': 'not_found',
                'message': 'Task not found'
            }, status=404)

        response = {
            'success': True,
            'status': status_data['status'],
            'progress': status_data.get('progress', 0),
            'message': status_data.get('message', ''),
        }

        if status_data.get('error'):
            response['error'] = status_data['error']

        if status_data['status'] == 'completed':
            result_data = _get_task_result(task_id)
            if result_data:
                response['result'] = result_data

        return JsonResponse(response)

    except Exception as e:
        logger.error(f"Error getting batch status: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'status': 'error',
            'message': str(e)
        }, status=500)


@api_view(['POST'])
@permission_classes([AllowAny])
def update_jira_issues(request):
    """
    Update Jira issues with RCA content and optional labels.

    POST /api/jira/rca/update

    Request Body:
    {
        "updates": [
            {
                "issue_key": "BCVE-5106",
                "rca_content": "RCA: ...",
                "labels": "xuyin_q1_rca, high_priority"  // Optional
            },
            ...
        ],
        "labels": "global_label"  // Optional, applies to all if item-level not set
    }

    Response:
    {
        "success": true,
        "updated_count": 8,
        "failed_count": 2,
        "results": [
            {
                "issue_key": "BCVE-5106",
                "success": true,
                "labels_added": ["xuyin_q1_rca", "high_priority"]
            },
            ...
        ]
    }
    """
    try:
        from qm_app.services.jira_service.utils.label_utils import parse_labels

        # Use DRF serializer for input validation
        serializer = UpdateJiraIssuesSerializer(data=request.data)
        if not serializer.is_valid():
            return JsonResponse({
                'success': False,
                'error': 'Validation error',
                'details': serializer.errors
            }, status=400)

        updates = serializer.validated_data['updates']
        global_labels_str = serializer.validated_data.get('labels')
        global_labels = parse_labels(global_labels_str) if global_labels_str else []

        # Build update tuples with labels
        # Format: (issue_key, rca_content, labels_list)
        update_tuples = []
        for u in updates:
            issue_key = u['issue_key']
            rca_content = u['rca_content']
            # Use item-level labels if provided, else fall back to global labels
            item_labels_str = u.get('labels')
            if item_labels_str:
                labels = parse_labels(item_labels_str)
            else:
                labels = global_labels
            update_tuples.append((issue_key, rca_content, labels))

        # Run async code in a new thread with its own event loop
        result_container = {}
        error_container = {}

        def run_async_in_thread():
            try:
                # Create new event loop for this thread
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    rca_service = RCAAutomationService()
                    batch_results = loop.run_until_complete(
                        rca_service.update_jira_issues_with_labels_batch_async(
                            update_tuples
                        )
                    )
                    result_container['batch_results'] = batch_results
                finally:
                    loop.close()
            except Exception as e:
                error_container['error'] = e

        # Run in thread and wait for completion
        thread = threading.Thread(target=run_async_in_thread)
        thread.start()
        thread.join()

        # Check for errors
        if 'error' in error_container:
            raise error_container['error']

        batch_results = result_container.get('batch_results', {})

        # Format results
        results = []
        for issue_key, rca_content, labels in update_tuples:
            result = batch_results.get(issue_key, {})
            results.append({
                'issue_key': issue_key,
                'success': result.get('rca_success', False),
                'labels_added': result.get('labels_added', []) if labels else []
            })

        updated_count = sum(1 for r in results if r['success'])
        failed_count = len(results) - updated_count

        return JsonResponse({
            'success': True,
            'updated_count': updated_count,
            'failed_count': failed_count,
            'results': results
        })

    except Exception as e:
        logger.error(f"Error updating Jira issues: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
