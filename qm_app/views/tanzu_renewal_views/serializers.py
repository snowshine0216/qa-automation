"""
DRF Serializers for Tanzu Auto-Renewal API.
"""
from rest_framework import serializers
from qm_app.models import TanzuRegistration, TanzuRenewalHistory


class TanzuRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for TanzuRegistration model."""
    days_until_expiry = serializers.SerializerMethodField()

    class Meta:
        model = TanzuRegistration
        fields = [
            'id', 'environment_name', 'environment_id',
            'owner_name', 'owner_email', 'owner_team',
            'description', 'current_expiry', 'status',
            'last_renewed_at', 'last_pr_url', 'renewal_count',
            'days_until_expiry', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'environment_name', 'owner_name', 'owner_email',
            'owner_team', 'description', 'current_expiry',
            'last_renewed_at', 'last_pr_url', 'renewal_count',
            'created_at', 'updated_at',
        ]

    def get_days_until_expiry(self, obj) -> int:
        from datetime import date
        delta = obj.current_expiry - date.today()
        return delta.days


class TanzuRegistrationCreateSerializer(serializers.Serializer):
    """Serializer for batch registration request."""
    environment_ids = serializers.ListField(
        child=serializers.CharField(max_length=20, min_length=3),
        min_length=1,
        max_length=50,
        help_text="List of environment IDs (e.g., ['u6btx', 'ac4b2'])"
    )

    def validate_environment_ids(self, value):
        """Validate and deduplicate environment IDs."""
        seen = set()
        unique_ids = []
        for env_id in value:
            env_id_lower = env_id.strip().lower()
            if env_id_lower and env_id_lower not in seen:
                seen.add(env_id_lower)
                unique_ids.append(env_id_lower)
        return unique_ids


class TanzuRenewalTriggerSerializer(serializers.Serializer):
    """Serializer for renewal trigger request."""
    dry_run = serializers.BooleanField(
        default=False,
        help_text="If true, only check which environments need renewal"
    )
    environment_filter = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_null=True,
        help_text="Optional list of environment names to check"
    )


class TanzuRenewalHistorySerializer(serializers.ModelSerializer):
    """Serializer for TanzuRenewalHistory model."""
    environment_name = serializers.CharField(
        source='registration.environment_name',
        read_only=True
    )

    class Meta:
        model = TanzuRenewalHistory
        fields = [
            'id', 'environment_name', 'status',
            'previous_expiry', 'new_expiry',
            'pr_url', 'pr_number', 'branch_name',
            'error_message', 'triggered_by',
            'created_at', 'completed_at',
        ]


class TanzuRenewalResultSerializer(serializers.Serializer):
    """Serializer for renewal trigger response."""
    success = serializers.BooleanField()
    triggered_at = serializers.DateTimeField()
    environments_checked = serializers.IntegerField()
    renewals_triggered = serializers.IntegerField()
    details = serializers.ListField(child=serializers.DictField())
