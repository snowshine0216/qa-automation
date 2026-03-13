"""
Integration Tests for GitHub Activity Celery Task

Tests for the Celery task with progress tracking.
Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 5.4
"""

import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime


class TestSummarizeGitHubActivityTask:
    """Integration tests for Celery task."""

    @pytest.fixture
    def sample_request_dict(self):
        """Sample request dictionary."""
        return {
            'start_time': '2026-01-01T00:00:00Z',
            'end_time': '2026-01-14T23:59:59Z',
            'user_list': ['xuyin_mstr'],
            'repos': ['mstr-kiai/web-dossier'],
            'timezone': 'UTC'
        }

    # ========== Happy Path Tests ==========

    def test_task_parses_datetime_strings_correctly(self, sample_request_dict):
        """Test datetime strings in request are correctly parsed."""
        from qm_app.tasks.github_activity_tasks import _parse_github_request

        result = _parse_github_request(sample_request_dict)

        assert result.start_time is not None
        assert isinstance(result.start_time, datetime)
        assert result.timezone == 'UTC'

    def test_parse_request_handles_missing_fields(self):
        """Test _parse_github_request handles missing optional fields."""
        from qm_app.tasks.github_activity_tasks import _parse_github_request

        request_dict = {'timezone': 'Asia/Shanghai'}
        result = _parse_github_request(request_dict)

        assert result.start_time is None
        assert result.end_time is None
        assert result.user_list is None
        assert result.repos is None
        assert result.timezone == 'Asia/Shanghai'

    def test_task_handles_invalid_datetime_format(self):
        """Test task fails gracefully with invalid datetime format."""
        from qm_app.tasks.github_activity_tasks import _parse_github_request

        request_dict = {'start_time': 'invalid-date'}
        with pytest.raises(ValueError):
            _parse_github_request(request_dict)

    def test_task_with_empty_user_list_uses_defaults(self):
        """Test empty user_list triggers loading from config."""
        from qm_app.tasks.github_activity_tasks import _parse_github_request

        request_dict = {'user_list': []}
        result = _parse_github_request(request_dict)

        # Empty list should pass through to service
        assert result.user_list == []

    @patch('qm_app.services.storage.result_storage_service.get_github_result_storage')
    @patch('qm_app.services.github_service.github_activity_summary_service.GitHubActivitySummaryService')
    def test_task_executes_successfully(self, mock_service_class, mock_storage_func, sample_request_dict):
        """Test task completes successfully with valid request."""
        from qm_app.tasks.github_activity_tasks import summarize_github_activity_task
        from qm_app.services.storage.result_storage_service import StoredResultReference

        # Setup mock service
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        response_data = {'success': True, 'user_summaries': []}
        mock_response = MagicMock()
        mock_response.to_dict.return_value = response_data
        mock_service.summarize_activity.return_value = mock_response

        # Setup mock storage - returns inline result
        mock_storage = MagicMock()
        mock_storage.store_result_if_large.return_value = StoredResultReference(
            task_id='test-task-id',
            result_inline=True,
            result=response_data
        )
        mock_storage_func.return_value = mock_storage

        # Call using .run() which passes self correctly for bound tasks
        with patch.object(summarize_github_activity_task, 'update_state'):
            result = summarize_github_activity_task.run(sample_request_dict)

        # Result is now wrapped in StoredResultReference format
        assert result['result_inline'] is True
        assert result['result']['success'] is True
        mock_service.summarize_activity.assert_called_once()

    @patch('qm_app.services.github_service.github_activity_summary_service.GitHubActivitySummaryService')
    def test_task_updates_progress_during_execution(self, mock_service_class, sample_request_dict):
        """Test task calls update_state with progress during execution."""
        from qm_app.tasks.github_activity_tasks import summarize_github_activity_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_response = MagicMock()
        mock_response.to_dict.return_value = {'success': True, 'user_summaries': []}
        mock_service.summarize_activity.return_value = mock_response

        with patch.object(summarize_github_activity_task, 'update_state') as mock_update:
            summarize_github_activity_task.run(sample_request_dict)

        # Verify update_state was called at least once (for STARTED)
        assert mock_update.called
        # First call should be for STARTED state
        first_call = mock_update.call_args_list[0]
        assert first_call.kwargs.get('state') == 'STARTED'

    @patch('qm_app.services.github_service.github_activity_summary_service.GitHubActivitySummaryService')
    def test_task_fails_on_service_exception(self, mock_service_class, sample_request_dict):
        """Test task properly handles service exceptions."""
        from qm_app.tasks.github_activity_tasks import summarize_github_activity_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.summarize_activity.side_effect = Exception("API Error")

        with patch.object(summarize_github_activity_task, 'update_state') as mock_update:
            with pytest.raises(Exception):
                summarize_github_activity_task.run(sample_request_dict)

        # Verify task state updated to FAILURE
        failure_call = None
        for call in mock_update.call_args_list:
            if call.kwargs.get('state') == 'FAILURE':
                failure_call = call
                break
        assert failure_call is not None, "Task did not update state to FAILURE"

    # ========== Timeout State Coverage Tests ==========
    # These tests address the "Timeout State Coverage" gap from the review findings.

    @patch('qm_app.services.github_service.github_activity_summary_service.GitHubActivitySummaryService')
    def test_task_execution_timeout(self, mock_service_class, sample_request_dict):
        """
        Test that if Celery soft time limit is exceeded, the task updates
        state to TIMEOUT rather than just failing.
        """
        from celery.exceptions import SoftTimeLimitExceeded
        from qm_app.tasks.github_activity_tasks import summarize_github_activity_task

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.summarize_activity.side_effect = SoftTimeLimitExceeded()

        with patch.object(summarize_github_activity_task, 'update_state') as mock_update:
            with pytest.raises(SoftTimeLimitExceeded):
                summarize_github_activity_task.run(sample_request_dict)

        # Verify that update_state was called with TIMEOUT state
        timeout_call = None
        for call in mock_update.call_args_list:
            if call.kwargs.get('state') == 'TIMEOUT':
                timeout_call = call
                break

        assert timeout_call is not None, "Task did not transition to TIMEOUT state"
        meta = timeout_call.kwargs.get('meta', {})
        assert meta.get('stage') == 'TIMEOUT'

    @patch('qm_app.services.storage.result_storage_service.get_github_result_storage')
    @patch('qm_app.services.github_service.github_activity_summary_service.GitHubActivitySummaryService')
    def test_task_partial_timeout_with_some_users(self, mock_service_class, mock_storage_func, sample_request_dict):
        """
        Test that if processing some users times out but others succeed,
        the task returns a result with timed_out_users list.
        """
        from qm_app.tasks.github_activity_tasks import summarize_github_activity_task
        from qm_app.services.storage.result_storage_service import StoredResultReference

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        response_data = {
            'success': True,
            'user_summaries': [
                {'github_user': 'user1', 'activity_summary': 'Summary...'},
                {'github_user': 'user2_timeout', 'activity_summary': None, 'error': 'Timeout'}
            ],
            'timed_out_users': ['user2_timeout']
        }
        mock_response = MagicMock()
        mock_response.to_dict.return_value = response_data
        mock_service.summarize_activity.return_value = mock_response

        # Setup mock storage
        mock_storage = MagicMock()
        mock_storage.store_result_if_large.return_value = StoredResultReference(
            task_id='test-task-id',
            result_inline=True,
            result=response_data
        )
        mock_storage_func.return_value = mock_storage

        sample_request_dict['user_list'] = ['user1', 'user2_timeout']

        with patch.object(summarize_github_activity_task, 'update_state'):
            result = summarize_github_activity_task.run(sample_request_dict)

        actual_result = result['result']
        assert actual_result['success'] is True  # Task completed (partially)
        assert 'timed_out_users' in actual_result
        assert 'user2_timeout' in actual_result['timed_out_users']

    # ========== Partial Success Definition Tests ==========
    # These tests address the "Partial Success Definition" gap from the review findings.

    @patch('qm_app.services.storage.result_storage_service.get_github_result_storage')
    @patch('qm_app.services.github_service.github_activity_summary_service.GitHubActivitySummaryService')
    def test_task_partial_success_some_users_fail(self, mock_service_class, mock_storage_func, sample_request_dict):
        """
        Test that if 9/10 users are processed successfully, the task returns
        success: true (task finished) but contains error details in specific user summaries.
        """
        from qm_app.tasks.github_activity_tasks import summarize_github_activity_task
        from qm_app.services.storage.result_storage_service import StoredResultReference

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        response_data = {
            'success': True,
            'user_summaries': [
                {'github_user': f'user{i}', 'activity_summary': f'Summary {i}...', 'success': True}
                for i in range(9)
            ] + [
                {
                    'github_user': 'user9_failed',
                    'activity_summary': None,
                    'success': False,
                    'error': 'GitHub API rate limit exceeded'
                }
            ],
            'total_users': 10,
            'failed_users': ['user9_failed']
        }
        mock_response = MagicMock()
        mock_response.to_dict.return_value = response_data
        mock_service.summarize_activity.return_value = mock_response

        # Setup mock storage
        mock_storage = MagicMock()
        mock_storage.store_result_if_large.return_value = StoredResultReference(
            task_id='test-task-id',
            result_inline=True,
            result=response_data
        )
        mock_storage_func.return_value = mock_storage

        sample_request_dict['user_list'] = [f'user{i}' for i in range(10)]

        with patch.object(summarize_github_activity_task, 'update_state'):
            result = summarize_github_activity_task.run(sample_request_dict)

        actual_result = result['result']
        # Verify global success is still true (task completed)
        assert actual_result['success'] is True

        # Verify failed user has error details
        failed_user_summary = next(
            (s for s in actual_result['user_summaries'] if s['github_user'] == 'user9_failed'),
            None
        )
        assert failed_user_summary is not None
        assert failed_user_summary.get('success') is False
        assert 'error' in failed_user_summary

    @patch('qm_app.services.storage.result_storage_service.get_github_result_storage')
    @patch('qm_app.services.github_service.github_activity_summary_service.GitHubActivitySummaryService')
    def test_task_all_users_fail_returns_success_false(self, mock_service_class, mock_storage_func, sample_request_dict):
        """
        Test that if ALL users fail to process, the task returns success: false.
        """
        from qm_app.tasks.github_activity_tasks import summarize_github_activity_task
        from qm_app.services.storage.result_storage_service import StoredResultReference

        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        response_data = {
            'success': False,
            'user_summaries': [
                {'github_user': 'user1', 'success': False, 'error': 'API Error'},
                {'github_user': 'user2', 'success': False, 'error': 'API Error'}
            ],
            'failed_users': ['user1', 'user2'],
            'errors': ['All users failed to process']
        }
        mock_response = MagicMock()
        mock_response.to_dict.return_value = response_data
        mock_service.summarize_activity.return_value = mock_response

        # Setup mock storage
        mock_storage = MagicMock()
        mock_storage.store_result_if_large.return_value = StoredResultReference(
            task_id='test-task-id',
            result_inline=True,
            result=response_data
        )
        mock_storage_func.return_value = mock_storage

        with patch.object(summarize_github_activity_task, 'update_state'):
            result = summarize_github_activity_task.run(sample_request_dict)

        assert result['result']['success'] is False


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
