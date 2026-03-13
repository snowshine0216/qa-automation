"""
DRF Serializers for ABA API request validation.
"""

import re

from rest_framework import serializers


# Common build number pattern
BUILD_NUMBER_PATTERN = r'^\d+\.\d+\.\d{4}\.\d{4}$'


def validate_build_number_format(value: str) -> str:
    """
    Validate build number format.
    Expected format: X.Y.ZZZZ.WWWW (e.g., 11.5.0100.0057)
    """
    if not re.match(BUILD_NUMBER_PATTERN, value):
        raise serializers.ValidationError(
            f"Invalid build number format: '{value}'. "
            "Expected format: X.Y.ZZZZ.WWWW (e.g., 11.5.0100.0057)"
        )
    return value


class WorkflowRequestSerializer(serializers.Serializer):
    """Validates workflow start request."""
    build_number = serializers.CharField(
        required=True,
        max_length=50,
        help_text="Build number in format like '11.5.0100.0057'"
    )
    consolidate_status = serializers.IntegerField(
        required=False,
        default=0,
        min_value=0,
        help_text="Consolidation status flag (0=none, 1=consolidated)"
    )

    def validate_build_number(self, value):
        return validate_build_number_format(value)


class SyncBuildsRequestSerializer(serializers.Serializer):
    """Validates sync builds request."""
    start_build_number = serializers.CharField(
        required=True,
        max_length=50,
        help_text="Start build number (e.g., 11.5.0100.0057)"
    )
    end_build_number = serializers.CharField(
        required=False,
        max_length=50,
        help_text="End build number (e.g., 11.5.0100.0060)"
    )

    def _validate_build_format(self, value, field_name):
        """Validate build number format."""
        if not re.match(BUILD_NUMBER_PATTERN, value):
            raise serializers.ValidationError({
                field_name: f"Invalid format: '{value}'. Expected: X.Y.ZZZZ.WWWW"
            })
        return value

    def validate_start_build_number(self, value):
        return self._validate_build_format(value, 'start_build_number')

    def validate_end_build_number(self, value):
        return self._validate_build_format(value, 'end_build_number')

    def validate(self, data):
        """Cross-field validation: compare build versions."""
        if 'end_build_number' in data and data.get('end_build_number'):
            # Parse version tuples for comparison
            start_parts = tuple(map(int, data['start_build_number'].split('.')))
            end_parts = tuple(map(int, data['end_build_number'].split('.')))

            if end_parts < start_parts:
                raise serializers.ValidationError(
                    "end_build_number must be >= start_build_number"
                )
        return data


class StoreRagDataRequestSerializer(serializers.Serializer):
    """Validates store RAG data request."""
    build_number = serializers.CharField(
        required=False,
        max_length=50,
        allow_blank=True,
        allow_null=True,
        help_text="Optional build number to filter (e.g., 11.5.0100.0057). If not provided, processes all pending."
    )
    save_value = serializers.IntegerField(
        required=False,
        default=0,
        min_value=0,
        max_value=2,
        help_text="Save value filter (0=unprocessed, 1=processed, 2=failed)"
    )

    def validate_build_number(self, value):
        """Validate build number format if provided."""
        if value and value.strip():
            return validate_build_number_format(value.strip())
        return None


class AnalyzeResultsRequestSerializer(serializers.Serializer):
    """Validates analyze results request."""
    build_number = serializers.CharField(
        required=True,
        max_length=50,
        help_text="Build number in format like '11.5.0100.0057'"
    )
    consolidate_status = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=0,
        max_value=2,
        help_text="Consolidation status flag (0=unconsolidated, 1=consolidating, 2=consolidated)"
    )
    debug = serializers.BooleanField(
        required=False,
        default=False,
        help_text="Enable debug mode for detailed logging"
    )

    def validate_build_number(self, value):
        return validate_build_number_format(value)
