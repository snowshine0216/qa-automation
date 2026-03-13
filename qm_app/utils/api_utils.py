"""
Shared API utility functions for async task endpoints.

These functions are reused across GitHub and Jira Activity Summary APIs
to ensure consistent behavior for Celery task polling and progress reporting.

Usage:
    from qm_app.utils.api_utils import map_celery_state, build_progress_response
    
    # In polling view
    status = map_celery_state(async_result.state)
    progress = build_progress_response(async_result.info)

Design Reference:
    - qm_app/services/github_service/docs/github_activity_summary/08_SHARED_COMPONENTS_REFACTOR_PLAN.md
    - qm_app/services/github_service/docs/github_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md
    - qm_app/services/jira_service/docs/jira_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md Section 1.3.1
"""

from typing import Dict, Any, Optional


# Default Celery state to API status mapping
# Can be extended per-service via custom_mappings parameter
DEFAULT_CELERY_STATE_MAPPING: Dict[str, str] = {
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


def map_celery_state(state: str, custom_mappings: Optional[Dict[str, str]] = None) -> str:
    """
    Map Celery task state to API response status.

    This function provides a consistent mapping from Celery's internal state strings
    to user-facing API status values. Services can extend the default mapping
    via the custom_mappings parameter.

    Args:
        state: Celery task state string (e.g., 'SUCCESS', 'FAILURE', 'FETCHING')
        custom_mappings: Optional additional state mappings to merge with defaults.
                        Custom mappings take precedence over defaults.

    Returns:
        Mapped API status string (e.g., 'COMPLETED', 'FAILED', 'FETCHING')

    Example:
        >>> map_celery_state('SUCCESS')
        'COMPLETED'
        >>> map_celery_state('MY_CUSTOM_STATE', {'MY_CUSTOM_STATE': 'CUSTOM'})
        'CUSTOM'
        >>> map_celery_state('UNKNOWN_STATE')
        'UNKNOWN_STATE'  # Passthrough for unknown states
    """
    mapping = DEFAULT_CELERY_STATE_MAPPING.copy()
    if custom_mappings:
        mapping.update(custom_mappings)
    return mapping.get(state, state)


def build_progress_response(info: Any) -> Dict[str, Any]:
    """
    Build progress response dict from Celery task info.

    Normalizes the task's meta/info payload into a consistent structure
    suitable for API responses. Handles both dict-based info and fallback
    for string/exception info.

    Args:
        info: Celery task info (typically a dict from update_state meta,
              but could be a string or exception in error cases)

    Returns:
        Progress dictionary with consistent structure:
        {
            'percent': float,          # Progress percentage (0-100)
            'current_user': str|None,  # User currently being processed
            'current_user_index': int|None,
            'total_users': int|None,
            'current_batch': int|None,  # For batch processing
            'total_batches': int|None,
            'message': str|None,        # Human-readable status message
        }

    Example:
        >>> build_progress_response({'progress_percent': 50, 'message': 'Processing...'})
        {'percent': 50, 'current_user': None, ..., 'message': 'Processing...'}
        >>> build_progress_response("Simple message")
        {'percent': 0, 'message': 'Simple message', ...}
    """
    if not isinstance(info, dict):
        return {
            'percent': 0,
            'current_user': None,
            'current_user_index': None,
            'total_users': None,
            'current_batch': None,
            'total_batches': None,
            'message': str(info) if info else None,
        }

    return {
        'percent': info.get('progress_percent', 0),
        'current_user': info.get('current_user'),
        'current_user_index': info.get('current_user_index'),
        'total_users': info.get('total_users'),
        'current_batch': info.get('current_batch'),
        'total_batches': info.get('total_batches'),
        'message': info.get('message'),
    }


def build_task_response(
    task_id: str,
    state: str,
    info: Any = None,
    result: Any = None,
    success: bool = True,
    custom_state_mappings: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Build a complete task status response for polling endpoints.

    This is a higher-level utility that combines state mapping and progress
    building into a single consistent response structure.

    Args:
        task_id: Celery task ID
        state: Celery task state
        info: Celery task info/meta (for progress states)
        result: Celery task result (for SUCCESS state)
        success: Whether the overall operation succeeded
        custom_state_mappings: Optional custom state mappings

    Returns:
        Complete response dict ready for JSON serialization
    """
    response: Dict[str, Any] = {
        'success': success,
        'task_id': task_id,
        'status': map_celery_state(state, custom_state_mappings),
    }

    # Add progress for in-progress states
    if state in ['STARTED', 'FETCHING', 'SUMMARIZING', 'AGGREGATING', 'PROGRESS', 'PENDING']:
        if info:
            response['progress'] = build_progress_response(info)

    # Add result for completed states
    elif state == 'SUCCESS':
        if result:
            # Handle hybrid storage: check if result is a reference or inline
            if isinstance(result, dict):
                if result.get('result_inline', True):
                    response['result'] = result.get('result', result)
                else:
                    response['result_url'] = result.get('result_url')
                    response['result_inline'] = False
                    if result.get('expires_at'):
                        response['expires_at'] = result['expires_at']
            else:
                response['result'] = result
        response['progress'] = {'percent': 100, 'message': 'Completed'}

    # Add error for failed states
    elif state == 'FAILURE':
        response['success'] = False
        if info:
            if isinstance(info, dict):
                response['error'] = info.get('error', str(info))
                response['progress'] = build_progress_response(info)
            else:
                response['error'] = str(info)

    # Handle timeout state
    elif state == 'TIMEOUT':
        response['success'] = False
        response['error'] = 'Task timed out'
        if info:
            response['progress'] = build_progress_response(info)

    return response
