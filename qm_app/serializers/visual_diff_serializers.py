"""
DRF Serializers for Visual Diff API request/response validation.
"""

from rest_framework import serializers
from urllib.parse import urlparse


class VisualDiffAnalysisRequestSerializer(serializers.Serializer):
    """Serializer for visual diff analysis request validation"""

    jenkins_url = serializers.URLField(
        required=True,
        help_text="Jenkins view or job URL to analyze"
    )
    username = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Jenkins username (optional)"
    )
    api_token = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Jenkins API token (optional)"
    )
    max_jobs = serializers.IntegerField(
        required=False,
        min_value=1,
        max_value=1000,
        default=1000,
        help_text="Maximum number of jobs to analyze"
    )
    cache_enabled = serializers.BooleanField(
        default=True,
        help_text="Enable database caching for analysis results"
    )
    vision_model = serializers.CharField(
        default='qwen/qwen3-vl-8b-instruct',
        help_text="Vision model to use for analysis"
    )
    analysis_mode = serializers.CharField(
        default='standard',
        help_text="Analysis mode: 'standard', 'regression', or 'feature_change'"
    )
    feature_context = serializers.DictField(
        required=False,
        allow_null=True,
        help_text="Feature change context (only for 'feature_change' mode) with 'change_description', 'reference_image_urls', 'minio_object_keys'"
    )

    def validate_jenkins_url(self, value):
        """Validate Jenkins URL for SSRF prevention"""
        parsed = urlparse(value)

        # Check for valid scheme
        if parsed.scheme not in ['http', 'https']:
            raise serializers.ValidationError("Invalid URL scheme. Only HTTP and HTTPS are allowed.")

        # Whitelist Jenkins domains (configurable via settings)
        allowed_domains = [
            'ci-master.labs.microstrategy.com',
            'jenkins.microstrategy.com',
            'tec-l-1081462.labs.microstrategy.com',
            'localhost',
            '127.0.0.1',
        ]

        # Check if domain is whitelisted
        if not any(domain in parsed.netloc for domain in allowed_domains):
            raise serializers.ValidationError(
                f"Domain not whitelisted. Allowed domains: {', '.join(allowed_domains)}"
            )

        return value


class VisualDiffAnalysisResponseSerializer(serializers.Serializer):
    """Serializer for visual diff analysis response"""

    status = serializers.CharField(help_text="Task status: started, pending, running, completed, failed")
    task_id = serializers.CharField(help_text="Celery task ID for polling status")
    message = serializers.CharField(help_text="Human-readable status message")


class VisualDiffTaskStatusSerializer(serializers.Serializer):
    """Serializer for task status response"""

    status = serializers.CharField(help_text="Task status: pending, running, completed, failed")
    progress = serializers.IntegerField(help_text="Progress percentage (0-100)")
    message = serializers.CharField(help_text="Current task message")
    error = serializers.CharField(required=False, allow_null=True, help_text="Error message if failed")
    report = serializers.DictField(required=False, allow_null=True, help_text="Analysis report if completed")


class VisualDiffReportListSerializer(serializers.Serializer):
    """Serializer for report list response"""

    id = serializers.IntegerField(help_text="Report ID")
    jenkins_url = serializers.CharField(help_text="Jenkins URL analyzed")
    vision_model = serializers.CharField(help_text="Vision model used")
    total_tests = serializers.IntegerField(help_text="Total number of tests")
    failed_tests = serializers.IntegerField(help_text="Number of failed tests")
    passed_tests = serializers.IntegerField(help_text="Number of passed tests")
    needs_review_tests = serializers.IntegerField(help_text="Number of tests needing review")
    total_differences = serializers.IntegerField(help_text="Total differences found")
    total_groups = serializers.IntegerField(help_text="Number of test groups")
    analyzed_at = serializers.DateTimeField(help_text="Analysis timestamp")
    analysis_mode = serializers.CharField(help_text="Analysis mode: standard, regression, or feature_change")
    analysis_mode_display = serializers.CharField(required=False, help_text="Human-readable analysis mode name")
    has_feature_context = serializers.BooleanField(required=False, help_text="Whether report has feature context")
    cost_metrics = serializers.JSONField(required=False, allow_null=True, help_text="Cost and usage metrics from vision API call")


class VisualDiffImageSerializer(serializers.Serializer):
    """Serializer for image data in test analysis"""

    screenshot_name = serializers.CharField(help_text="Screenshot identifier")
    expected_url = serializers.URLField(required=False, allow_null=True, help_text="Expected/baseline image URL")
    actual_url = serializers.URLField(required=False, allow_null=True, help_text="Actual/current image URL")
    mismatch_url = serializers.URLField(required=False, allow_null=True, help_text="Mismatch/diff image URL")
    baseline_minio_key = serializers.CharField(required=False, allow_null=True, help_text="MinIO key for baseline")
    current_minio_key = serializers.CharField(required=False, allow_null=True, help_text="MinIO key for current")
    mismatch_minio_key = serializers.CharField(required=False, allow_null=True, help_text="MinIO key for mismatch")


class VisualDiffTestAnalysisSerializer(serializers.Serializer):
    """Serializer for individual test analysis"""

    id = serializers.IntegerField(help_text="Test analysis ID")
    test_id = serializers.CharField(help_text="Test identifier")
    scenario = serializers.CharField(help_text="Test scenario name")
    test_url = serializers.CharField(required=False, allow_null=True, allow_blank=True, help_text="Jenkins test URL or debug mode identifier")
    report_type = serializers.CharField(help_text="Report type")
    group_name = serializers.CharField(required=False, allow_null=True, help_text="Test group name")
    match_result = serializers.CharField(required=False, allow_null=True, help_text="Match result")
    compare_result = serializers.CharField(required=False, allow_null=True, help_text="Compare result")
    total_differences = serializers.IntegerField(help_text="Total differences found")
    severity = serializers.CharField(required=False, allow_null=True, help_text="Severity level")
    test_likely_passed = serializers.BooleanField(required=False, allow_null=True, default=False, help_text="Whether test likely passed")
    needs_human_review = serializers.BooleanField(required=False, allow_null=True, default=False, help_text="Whether needs human review")
    vision_analysis_time = serializers.FloatField(required=False, allow_null=True, help_text="Analysis time in seconds")
    differences = serializers.JSONField(help_text="List of differences found")
    image_results = serializers.JSONField(help_text="Image analysis results")
    analyzed_at = serializers.DateTimeField(help_text="Analysis timestamp")
    cost_metrics = serializers.JSONField(required=False, allow_null=True, help_text="Per-test cost and usage metrics from vision API calls")
    images = VisualDiffImageSerializer(many=True, help_text="Image URLs")


class VisualDiffReportDetailSerializer(serializers.Serializer):
    """Serializer for detailed report response"""

    id = serializers.IntegerField(help_text="Report ID")
    jenkins_url = serializers.CharField(help_text="Jenkins URL analyzed")
    vision_model = serializers.CharField(help_text="Vision model used")
    total_tests = serializers.IntegerField(help_text="Total number of tests")
    failed_tests = serializers.IntegerField(help_text="Number of failed tests")
    passed_tests = serializers.IntegerField(help_text="Number of passed tests")
    needs_review_tests = serializers.IntegerField(help_text="Number of tests needing review")
    total_differences = serializers.IntegerField(help_text="Total differences found")
    total_groups = serializers.IntegerField(help_text="Number of test groups")
    category_counts = serializers.JSONField(help_text="Category distribution")
    severity_distribution = serializers.JSONField(help_text="Severity distribution")
    group_stats = serializers.JSONField(help_text="Group statistics")
    analyzed_at = serializers.DateTimeField(help_text="Analysis timestamp")
    analysis_mode = serializers.CharField(help_text="Analysis mode: standard, regression, or feature_change")
    analysis_mode_display = serializers.CharField(required=False, help_text="Human-readable analysis mode name")
    feature_context = serializers.JSONField(required=False, allow_null=True, help_text="Feature change context with presigned URLs")
    cost_metrics = serializers.JSONField(required=False, allow_null=True, help_text="Cost and usage metrics from vision API call")
    test_analyses = VisualDiffTestAnalysisSerializer(many=True, help_text="Individual test analyses")


class VisualDiffFeatureContextSerializer(serializers.Serializer):
    """
    Serializer for feature context (maps to FeatureChangeContext).

    Reference images can be provided via URL or MinIO keys (from existing upload).
    """

    change_description = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text="Description of expected changes"
    )
    reference_image_urls = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list,
        help_text="Reference image data URIs (from existing upload)"
    )
    minio_object_keys = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list,
        help_text="Reference image MinIO keys (from existing upload)"
    )


class VisualDiffDebugAnalysisRequestSerializer(serializers.Serializer):
    """
    Serializer for debug mode analysis request (Phase 1 - URL only).

    Accepts image URLs directly without file upload support for
    baseline/actual/mismatch images.
    """

    analysis_mode = serializers.CharField(
        default='debug',
        help_text="Analysis mode (should be 'debug' for this endpoint)"
    )

    # Phase 1: URL input only for main images
    baseline_image_url = serializers.URLField(
        required=False,
        allow_null=True,
        help_text="URL for baseline image"
    )
    actual_image_url = serializers.URLField(
        required=False,
        allow_null=True,
        help_text="URL for actual/current image"
    )
    mismatch_image_url = serializers.URLField(
        required=False,
        allow_null=True,
        help_text="URL for mismatch/diff image"
    )

    feature_context = VisualDiffFeatureContextSerializer(
        required=False,
        help_text="Feature context with reference images"
    )
    test_name = serializers.CharField(
        required=False,
        default="Debug Analysis",
        help_text="Name for the debug test case"
    )
    vision_model = serializers.CharField(
        default='openai/gpt-5.1-codex-mini',
        help_text="Vision model to use for analysis"
    )

    def validate_analysis_mode(self, value):
        """Ensure analysis mode is 'debug' for this endpoint."""
        if value != 'debug':
            raise serializers.ValidationError(
                "This endpoint only accepts analysis_mode='debug'"
            )
        return value

    def validate(self, data):
        """
        Validate that either (baseline + actual) OR mismatch is provided.
        """
        has_baseline = bool(data.get('baseline_image_url'))
        has_actual = bool(data.get('actual_image_url'))
        has_mismatch = bool(data.get('mismatch_image_url'))

        has_baseline_actual = has_baseline and has_actual

        if not (has_baseline_actual or has_mismatch):
            raise serializers.ValidationError(
                "Either (baseline + actual) or mismatch image URL is required."
            )

        return data


class CostMetricsSerializer(serializers.Serializer):
    """Serializer for cost metrics (response only)"""

    prompt_tokens = serializers.IntegerField()
    completion_tokens = serializers.IntegerField()
    total_tokens = serializers.IntegerField()
    response_time_ms = serializers.IntegerField()
    model_used = serializers.CharField()
    input_price_per_m = serializers.FloatField(required=False)
    output_price_per_m = serializers.FloatField(required=False)
    input_cost_usd = serializers.FloatField(required=False)
    output_cost_usd = serializers.FloatField(required=False)
    estimated_cost_usd = serializers.FloatField()
    test_count = serializers.IntegerField(required=False)
    image_count = serializers.IntegerField(required=False)
