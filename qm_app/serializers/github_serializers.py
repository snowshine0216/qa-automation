"""
GitHub Activity Summary API Serializers

DRF Serializers for request/response validation.
Following patterns from visual_diff_serializers.py and aba_serializers.py.

Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 4.3
"""

from rest_framework import serializers


class GitHubActivitySummaryRequestSerializer(serializers.Serializer):
    """
    Serializer for GitHub activity summary request validation.

    All fields are optional; defaults are loaded from configuration when not provided.
    """
    start_time = serializers.DateTimeField(
        required=False,
        help_text="Start of time range (ISO format). Default: today 00:00:00"
    )
    end_time = serializers.DateTimeField(
        required=False,
        help_text="End of time range (ISO format). Default: today 23:59:59"
    )
    user_list = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        allow_empty=True,
        help_text="List of GitHub usernames. Default: from team_owner.yaml"
    )
    repos = serializers.ListField(
        child=serializers.CharField(max_length=200),
        required=False,
        allow_empty=True,
        help_text="List of repos (owner/repo format). Default: from auto_approve.yaml"
    )
    timezone = serializers.CharField(
        required=False,
        default='UTC',
        max_length=50,
        help_text="IANA timezone string. Default: UTC"
    )
    timeout_per_user = serializers.IntegerField(
        required=False,
        min_value=5,
        max_value=300,
        help_text="Timeout per user in seconds. Default: from config (30s). Range: 5-300"
    )

    # Input Validation Limit: Maximum number of users per request
    # Addresses "Input Validation Limits" gap from review findings
    MAX_USER_COUNT = 50  # Configurable via github_service.yaml api.max_user_count

    def validate(self, data):
        """Cross-field validation."""
        start_time = data.get('start_time')
        end_time = data.get('end_time')

        if start_time and end_time and end_time < start_time:
            raise serializers.ValidationError({
                'end_time': 'end_time must be >= start_time'
            })

        return data

    def validate_timezone(self, value):
        """Validate timezone is a valid IANA timezone."""
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(value)
        except Exception:
            raise serializers.ValidationError(
                f"Invalid timezone: {value}. Use IANA format (e.g., 'UTC', 'Asia/Shanghai')"
            )
        return value

    def validate_repos(self, value):
        """Validate repo format (owner/repo)."""
        if value:
            for repo in value:
                if '/' not in repo:
                    raise serializers.ValidationError(
                        f"Invalid repo format: {repo}. Use 'owner/repo' format"
                    )
        return value

    def validate_user_list(self, value):
        """
        Validate user list size.

        Enforces MAX_USER_COUNT limit to prevent resource exhaustion.
        This addresses the "Input Validation Limits" gap from review findings.
        See: 05_API_IMPLEMENTATION_REVIEW_FINDINGS.md Section 3 - Test Verification
        """
        if value and len(value) > self.MAX_USER_COUNT:
            raise serializers.ValidationError(
                f"user_list cannot exceed {self.MAX_USER_COUNT} users. "
                f"Received: {len(value)} users. Split into multiple requests."
            )
        return value


class GitHubActivitySummaryStartResponseSerializer(serializers.Serializer):
    """Response serializer for task start."""
    success = serializers.BooleanField()
    task_id = serializers.CharField()
    status = serializers.CharField()
    message = serializers.CharField()


class GitHubActivityProgressSerializer(serializers.Serializer):
    """Serializer for progress information."""
    percent = serializers.FloatField()
    current_user = serializers.CharField(required=False, allow_null=True)
    current_user_index = serializers.IntegerField(required=False)
    total_users = serializers.IntegerField(required=False)
    current_batch = serializers.IntegerField(required=False)
    total_batches = serializers.IntegerField(required=False)
    message = serializers.CharField(required=False)


class GitHubActivitySummaryStatusResponseSerializer(serializers.Serializer):
    """Response serializer for task status polling."""
    success = serializers.BooleanField()
    task_id = serializers.CharField()
    status = serializers.CharField()
    progress = GitHubActivityProgressSerializer(required=False)
    result = serializers.DictField(required=False, allow_null=True)
    result_url = serializers.URLField(
        required=False,
        allow_null=True,
        help_text="Presigned URL to full result (when payload is large)"
    )
    result_inline = serializers.BooleanField(
        required=False,
        help_text="True if result is inline, False if stored in MinIO"
    )
    error = serializers.CharField(required=False, allow_null=True)
