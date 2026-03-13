"""
TDD Test Cases for Shared API Utilities.

Run: python -m pytest qm_app/utils/tests/test_api_utils.py -v
"""

from qm_app.utils.api_utils import (
    map_celery_state,
    build_progress_response,
    build_task_response,
)


class TestMapCeleryState:
    """Test cases for map_celery_state function."""

    # === Happy Path Tests ===

    def test_success_maps_to_completed(self):
        """Test SUCCESS state maps to COMPLETED."""
        assert map_celery_state('SUCCESS') == 'COMPLETED'

    def test_failure_maps_to_failed(self):
        """Test FAILURE state maps to FAILED."""
        assert map_celery_state('FAILURE') == 'FAILED'

    def test_pending_maps_to_pending(self):
        """Test PENDING state passes through."""
        assert map_celery_state('PENDING') == 'PENDING'

    def test_custom_states_pass_through(self):
        """Test FETCHING, SUMMARIZING custom states pass through."""
        assert map_celery_state('FETCHING') == 'FETCHING'
        assert map_celery_state('SUMMARIZING') == 'SUMMARIZING'
        assert map_celery_state('AGGREGATING') == 'AGGREGATING'

    def test_progress_maps_to_processing(self):
        """Test PROGRESS state maps to PROCESSING."""
        assert map_celery_state('PROGRESS') == 'PROCESSING'

    def test_timeout_maps_to_timeout(self):
        """Test TIMEOUT state maps to TIMEOUT."""
        assert map_celery_state('TIMEOUT') == 'TIMEOUT'

    def test_revoked_maps_to_cancelled(self):
        """Test REVOKED state maps to CANCELLED."""
        assert map_celery_state('REVOKED') == 'CANCELLED'

    # === Custom Mapping Tests ===

    def test_custom_mapping_overrides_default(self):
        """Test custom_mappings parameter overrides defaults."""
        custom = {'SUCCESS': 'DONE', 'MY_STATE': 'CUSTOM'}
        assert map_celery_state('SUCCESS', custom) == 'DONE'
        assert map_celery_state('MY_STATE', custom) == 'CUSTOM'

    def test_custom_mapping_preserves_unaffected_defaults(self):
        """Test custom mapping doesn't affect unmapped defaults."""
        custom = {'MY_STATE': 'CUSTOM'}
        assert map_celery_state('SUCCESS', custom) == 'COMPLETED'
        assert map_celery_state('FAILURE', custom) == 'FAILED'

    # === Edge Cases ===

    def test_unknown_state_passthrough(self):
        """Test unknown state passes through unchanged."""
        assert map_celery_state('UNKNOWN_STATE') == 'UNKNOWN_STATE'
        assert map_celery_state('CUSTOM_123') == 'CUSTOM_123'

    def test_empty_custom_mapping(self):
        """Test empty custom_mappings dict works."""
        assert map_celery_state('SUCCESS', {}) == 'COMPLETED'

    def test_none_custom_mapping(self):
        """Test None custom_mappings works."""
        assert map_celery_state('SUCCESS', None) == 'COMPLETED'


class TestBuildProgressResponse:
    """Test cases for build_progress_response function."""

    # === Happy Path Tests ===

    def test_full_info_dict(self):
        """Test progress response with all fields populated."""
        info = {
            'progress_percent': 75.5,
            'current_user': 'user@example.com',
            'current_user_index': 3,
            'total_users': 5,
            'current_batch': 2,
            'total_batches': 4,
            'message': 'Processing user 3 of 5'
        }
        result = build_progress_response(info)

        assert result['percent'] == 75.5
        assert result['current_user'] == 'user@example.com'
        assert result['current_user_index'] == 3
        assert result['total_users'] == 5
        assert result['current_batch'] == 2
        assert result['total_batches'] == 4
        assert result['message'] == 'Processing user 3 of 5'

    def test_minimal_info_dict(self):
        """Test progress response with minimal fields."""
        info = {'progress_percent': 50, 'message': 'Working...'}
        result = build_progress_response(info)

        assert result['percent'] == 50
        assert result['message'] == 'Working...'
        assert result['current_user'] is None

    def test_empty_dict(self):
        """Test progress response with empty dict."""
        result = build_progress_response({})

        assert result['percent'] == 0
        assert result['current_user'] is None
        assert result['message'] is None

    # === Non-Dict Input Tests ===

    def test_string_info(self):
        """Test progress response for string info."""
        result = build_progress_response("Simple status message")

        assert result['percent'] == 0
        assert result['message'] == 'Simple status message'

    def test_none_info(self):
        """Test progress response for None info."""
        result = build_progress_response(None)

        assert result['percent'] == 0
        assert result['message'] is None

    def test_exception_info(self):
        """Test progress response for exception as info."""
        exc = Exception("Task failed unexpectedly")
        result = build_progress_response(exc)

        assert result['percent'] == 0
        assert 'Task failed unexpectedly' in result['message']


class TestBuildTaskResponse:
    """Test cases for build_task_response function."""

    def test_success_with_inline_result(self):
        """Test completed task with inline result."""
        result = build_task_response(
            task_id='task-123',
            state='SUCCESS',
            result={'result_inline': True, 'result': {'data': 'value'}}
        )

        assert result['success'] is True
        assert result['status'] == 'COMPLETED'
        assert result['result'] == {'data': 'value'}
        assert result['progress']['percent'] == 100

    def test_success_with_minio_result(self):
        """Test completed task with MinIO URL result."""
        result = build_task_response(
            task_id='task-456',
            state='SUCCESS',
            result={
                'result_inline': False,
                'result_url': 'https://minio.example.com/result.json',
                'expires_at': '2026-01-15T00:00:00Z'
            }
        )

        assert result['success'] is True
        assert result['status'] == 'COMPLETED'
        assert result['result_url'] == 'https://minio.example.com/result.json'
        assert result['result_inline'] is False
        assert result['expires_at'] == '2026-01-15T00:00:00Z'

    def test_in_progress_state(self):
        """Test in-progress state returns progress."""
        result = build_task_response(
            task_id='task-789',
            state='FETCHING',
            info={'progress_percent': 50, 'message': 'Fetching...'}
        )

        assert result['success'] is True
        assert result['status'] == 'FETCHING'
        assert result['progress']['percent'] == 50

    def test_failure_state(self):
        """Test failed state returns error."""
        result = build_task_response(
            task_id='task-fail',
            state='FAILURE',
            info={'error': 'API rate limit exceeded'}
        )

        assert result['success'] is False
        assert result['status'] == 'FAILED'
        assert result['error'] == 'API rate limit exceeded'

    def test_timeout_state(self):
        """Test timeout state."""
        result = build_task_response(
            task_id='task-timeout',
            state='TIMEOUT',
            info={'progress_percent': 75}
        )

        assert result['success'] is False
        assert result['status'] == 'TIMEOUT'
        assert result['error'] == 'Task timed out'
