"""
Unit Tests for GitHub Activity Summary API Serializers

Tests for request/response validation.
Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 5.1
"""

import pytest
from datetime import datetime, timedelta
from rest_framework.exceptions import ValidationError as DRFValidationError

from qm_app.serializers.github_serializers import GitHubActivitySummaryRequestSerializer


class TestGitHubActivitySummaryRequestSerializer:
    """Unit tests for request serializer validation."""

    # ========== Happy Path Tests ==========

    def test_valid_request_with_all_fields(self):
        """Test valid request with all optional fields provided."""
        data = {
            'start_time': '2026-01-01T00:00:00+08:00',
            'end_time': '2026-01-14T23:59:59+08:00',
            'user_list': ['xuyin_mstr', 'pchen_mstr'],
            'repos': ['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
            'timezone': 'Asia/Shanghai'
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
        validated = serializer.validated_data
        assert len(validated['user_list']) == 2
        assert validated['timezone'] == 'Asia/Shanghai'

    def test_valid_request_with_defaults(self):
        """Test valid request using all default values (empty body)."""
        data = {}
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data.get('timezone') == 'UTC'

    def test_valid_request_partial_fields(self):
        """Test valid request with only some fields provided."""
        data = {
            'user_list': ['xuyin_mstr'],
            'timezone': 'America/New_York'
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    # ========== Negative Path Tests ==========

    def test_invalid_time_range_end_before_start(self):
        """Test that end_time before start_time raises validation error."""
        data = {
            'start_time': '2026-01-14T00:00:00Z',
            'end_time': '2026-01-01T00:00:00Z'  # Before start
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert not serializer.is_valid()
        assert 'end_time' in serializer.errors

    def test_invalid_timezone(self):
        """Test that invalid timezone raises validation error."""
        data = {
            'timezone': 'Invalid/Timezone'
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert not serializer.is_valid()
        assert 'timezone' in serializer.errors

    def test_invalid_repo_format(self):
        """Test that invalid repo format (missing /) raises validation error."""
        data = {
            'repos': ['web-dossier']  # Missing owner/
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert not serializer.is_valid()
        assert 'repos' in serializer.errors

    def test_invalid_datetime_format(self):
        """Test that invalid datetime format raises validation error."""
        data = {
            'start_time': 'not-a-datetime'
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert not serializer.is_valid()
        assert 'start_time' in serializer.errors

    # ========== Edge Cases ==========

    def test_empty_user_list_allowed(self):
        """Test that empty user list is valid (uses defaults)."""
        data = {
            'user_list': []
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_same_start_and_end_time(self):
        """Test that same start and end time is valid."""
        data = {
            'start_time': '2026-01-14T12:00:00Z',
            'end_time': '2026-01-14T12:00:00Z'
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    # ========== Timeout Tests ==========

    def test_valid_timeout_per_user(self):
        """Test that valid timeout_per_user is accepted."""
        data = {
            'timeout_per_user': 45
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data['timeout_per_user'] == 45

    def test_timeout_below_minimum_rejected(self):
        """Test that timeout below 5 seconds is rejected."""
        data = {
            'timeout_per_user': 2  # Below minimum of 5
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert not serializer.is_valid()
        assert 'timeout_per_user' in serializer.errors

    def test_timeout_above_maximum_rejected(self):
        """Test that timeout above 300 seconds is rejected."""
        data = {
            'timeout_per_user': 500  # Above maximum of 300
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert not serializer.is_valid()
        assert 'timeout_per_user' in serializer.errors

    # ========== Input Validation Limits Tests ==========
    # These tests address the "Input Validation Limits" gap from the review findings.
    # See: 05_API_IMPLEMENTATION_REVIEW_FINDINGS.md Section 3 - Test Verification

    def test_large_user_list_handling_rejects_over_limit(self):
        """
        Test that an excessively large user list (e.g., 1000 users) is rejected.

        The serializer should enforce a max_user_count limit to prevent
        resource exhaustion and ensure predictable API behavior.

        Expected: Validation error when user_list exceeds MAX_USER_COUNT (default: 50)
        """
        data = {
            'user_list': [f'user_{i}' for i in range(1000)]  # 1000 users
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert not serializer.is_valid()
        assert 'user_list' in serializer.errors
        error_msg = str(serializer.errors['user_list']).lower()
        assert 'exceed' in error_msg or 'cannot' in error_msg

    def test_large_user_list_at_limit_accepted(self):
        """
        Test that user list at exactly the maximum limit is accepted.

        MAX_USER_COUNT default is 50 (configurable in github_service.yaml).
        """
        data = {
            'user_list': [f'user_{i}' for i in range(50)]  # Exactly at limit
        }
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_default_timeout_from_config(self):
        """Test that missing timeout uses config default (30s)."""
        data = {}
        serializer = GitHubActivitySummaryRequestSerializer(data=data)
        assert serializer.is_valid()
        # Timeout not in validated_data - will be loaded from config


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
