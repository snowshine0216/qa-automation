"""
DRF Serializers for AWS Helper Service API validation

This module provides Django Rest Framework serializers for validating
API request data for AWS operations.
"""

from rest_framework import serializers

from qm_app.services.aws_service.config import (
    DEFAULT_BRANCH,
    TRUSTED_DOWNLOAD_DOMAINS
)


class AWSBaseRequestSerializer(serializers.Serializer):
    """Base serializer for AWS operations with common fields."""

    env_id = serializers.CharField(
        required=True,
        max_length=50,
        help_text="AWS environment ID (e.g., '12345')"
    )
    username = serializers.CharField(
        required=True,
        max_length=100,
        help_text="SSH username for AWS servers"
    )
    password = serializers.CharField(
        required=True,
        max_length=200,
        help_text="SSH password for AWS servers"
    )
    api_key = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=200,
        help_text="Optional AWS API key (uses default if not provided)"
    )

    def validate_env_id(self, value):
        """Validate environment ID format."""
        if not value.isalnum():
            raise serializers.ValidationError(
                "Environment ID must be alphanumeric"
            )
        return value


class AWSUpdateHostsRequestSerializer(AWSBaseRequestSerializer):
    """Serializer for update hosts operation."""
    pass  # Uses base fields only


class AWSUpgradeRequestSerializer(AWSBaseRequestSerializer):
    """Serializer for upgrade operations (Library/Collaboration)."""

    branch = serializers.CharField(
        max_length=50,
        default=DEFAULT_BRANCH,
        required=False,
        help_text="Branch name for latest version (e.g., 'm2021', 'm2023', 'm2512', 'main')"
    )
    download_link = serializers.URLField(
        required=False,
        allow_blank=True,
        help_text="Direct download link (overrides branch if provided)"
    )

    def validate_download_link(self, value):
        """Validate download link is from trusted source."""
        if value:
            if not any(domain in value for domain in TRUSTED_DOWNLOAD_DOMAINS):
                raise serializers.ValidationError(
                    f"Download link must be from trusted domains: {', '.join(TRUSTED_DOWNLOAD_DOMAINS)}"
                )
        return value

    def validate(self, data):
        """Cross-field validation."""
        # If download_link is provided, branch is ignored
        if data.get('download_link'):
            data.pop('branch', None)
        return data
