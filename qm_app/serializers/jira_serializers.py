"""
Jira Activity Summary API Serializers

Request and response serializers for Jira activity summary endpoints.

Design Reference:
    - qm_app/services/jira_service/docs/jira_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md Section 4.1
"""

from rest_framework import serializers


class JiraActivitySummaryRequestSerializer(serializers.Serializer):
    """Serializer for Jira activity summary request validation."""
    start_time = serializers.DateTimeField(
        required=False,
        help_text="Start of time range (ISO format). Default: today 00:00:00"
    )
    end_time = serializers.DateTimeField(
        required=False,
        help_text="End of time range (ISO format). Default: today 23:59:59"
    )
    user_list = serializers.ListField(
        child=serializers.EmailField(max_length=100),
        required=False,
        allow_empty=True,
        help_text="List of user emails. Default: from team_owner.yaml"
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
        help_text="Timeout per user in seconds. Default: 30. Range: 5-300"
    )

    MAX_USER_COUNT = 50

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

    def validate_user_list(self, value):
        """Validate user list size."""
        if value and len(value) > self.MAX_USER_COUNT:
            raise serializers.ValidationError(
                f"user_list cannot exceed {self.MAX_USER_COUNT} users. "
                f"Received: {len(value)} users."
            )
        return value


class JiraActivitySummaryStartResponseSerializer(serializers.Serializer):
    """Response serializer for task start."""
    success = serializers.BooleanField()
    task_id = serializers.CharField()
    status = serializers.CharField()
    message = serializers.CharField()


class JiraActivityProgressSerializer(serializers.Serializer):
    """Serializer for progress information."""
    percent = serializers.FloatField()
    current_user = serializers.CharField(required=False, allow_null=True)
    current_user_index = serializers.IntegerField(required=False)
    total_users = serializers.IntegerField(required=False)
    message = serializers.CharField(required=False)


class JiraActivitySummaryStatusResponseSerializer(serializers.Serializer):
    """Response serializer for task status polling."""
    success = serializers.BooleanField()
    task_id = serializers.CharField()
    status = serializers.CharField()
    progress = JiraActivityProgressSerializer(required=False)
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


class JiraCopyTestSetRequestSerializer(serializers.Serializer):
    """Serializer for Jira test set copy request validation."""

    filter_criteria = serializers.DictField(
        required=True,
        help_text="Search criteria for test sets (project, sprint, etc.)"
    )
    sprint_mapping = serializers.DictField(
        required=True,
        child=serializers.IntegerField(min_value=1),
        help_text="Mapping from sprint name to target sprint ID"
    )
    target_release = serializers.DictField(
        required=True,
        help_text="Target release version dict with 'id' and 'name'"
    )

    def validate_target_release(self, value):
        """Validate target_release has required keys."""
        if 'name' not in value:
            raise serializers.ValidationError(
                "target_release must contain 'name' key"
            )
        return value

    def validate_sprint_mapping(self, value):
        """Validate sprint_mapping is not empty."""
        if not value:
            raise serializers.ValidationError(
                "sprint_mapping cannot be empty"
            )
        return value


class JiraCopyProgressSerializer(serializers.Serializer):
    """Serializer for copy progress information."""

    percent = serializers.FloatField()
    stage = serializers.CharField(required=False)
    copied_count = serializers.IntegerField(required=False)
    total_count = serializers.IntegerField(required=False)
    message = serializers.CharField(required=False)


class JiraCopyTaskStatusResponseSerializer(serializers.Serializer):
    """Response serializer for task status polling."""

    success = serializers.BooleanField()
    task_id = serializers.CharField()
    job_id = serializers.CharField(required=False)
    status = serializers.CharField()
    progress = JiraCopyProgressSerializer(required=False)
    result = serializers.DictField(required=False, allow_null=True)
    error = serializers.CharField(required=False, allow_null=True)
