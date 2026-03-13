"""
Visual Diff Analysis Models

This module contains the database models for visual diff analysis:
- VisualDiffAnalysisReport: Report-level summary for historical viewing
- VisualDiffTestAnalysis: Test-level analysis results with image references
- VisualDiffImage: Image storage references with MinIO keys

Database structure (3 tables):
    VisualDiffAnalysisReport (1) -> (N) VisualDiffTestAnalysis (1) -> (N) VisualDiffImage
"""

from django.db import models
from qm_app.services.prompt_templates.models import VisualDiffAnalysisMode


class VisualDiffAnalysisReport(models.Model):
    """
    Report-level summary for visual diff analysis.
    Enables historical report viewing and comparison.
    """
    # Analysis metadata
    jenkins_url = models.CharField(
        max_length=1000,
        db_index=True,
        help_text="Jenkins view/job URL analyzed"
    )
    vision_model = models.CharField(
        max_length=100,
        default='qwen/qwen3-vl-8b-instruct',
        help_text="Vision model used for analysis"
    )

    # Summary statistics
    total_tests = models.IntegerField(
        default=0,
        help_text="Total number of tests analyzed"
    )
    failed_tests = models.IntegerField(
        default=0,
        help_text="Number of failed tests"
    )
    passed_tests = models.IntegerField(
        default=0,
        help_text="Number of passed tests"
    )
    needs_review_tests = models.IntegerField(
        default=0,
        help_text="Number of tests needing human review"
    )
    total_differences = models.IntegerField(
        default=0,
        help_text="Total differences found across all tests"
    )
    total_groups = models.IntegerField(
        default=0,
        help_text="Number of test groups (CI jobs)"
    )

    # Detailed results (JSON)
    category_counts = models.JSONField(
        default=dict,
        help_text="Count of differences by category"
    )
    severity_distribution = models.JSONField(
        default=dict,
        help_text="Distribution of severity levels"
    )
    group_stats = models.JSONField(
        default=list,
        help_text="Per-group statistics"
    )

    # Timestamps
    analyzed_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text="When analysis was performed"
    )

    # Analysis mode field
    analysis_mode = models.CharField(
        max_length=20,
        choices=[(mode.value, mode.name) for mode in VisualDiffAnalysisMode],
        default=VisualDiffAnalysisMode.STANDARD.value,
        help_text="Analysis mode: standard, regression, feature_change, or debug"
    )

    # Feature context (JSON field for feature_change mode)
    feature_context = models.JSONField(
        null=True,
        blank=True,
        help_text="Feature change context: change_description and minio_object_keys"
    )

    # Cost tracking field
    cost_metrics = models.JSONField(
        null=True,
        blank=True,
        help_text="Cost and usage metrics from vision API call"
    )

    class Meta:
        db_table = 'qm_app_visual_diff_analysis_reports'
        ordering = ['-analyzed_at']
        verbose_name = 'Visual Diff Analysis Report'
        verbose_name_plural = 'Visual Diff Analysis Reports'
        indexes = [
            models.Index(fields=['jenkins_url', 'vision_model', '-analyzed_at']),
            models.Index(fields=['jenkins_url', '-analyzed_at']),
            models.Index(fields=['-analyzed_at']),
            models.Index(fields=['analysis_mode']),
        ]

    def __str__(self):
        return f"Report {self.id} - {self.jenkins_url} ({self.analyzed_at})"

    def get_analysis_mode_display_name(self) -> str:
        """Get human-readable analysis mode name."""
        mode_names = {
            'standard': 'Standard Analysis',
            'regression': 'Regression Testing',
            'feature_change': 'Feature Change'
        }
        return mode_names.get(self.analysis_mode, self.analysis_mode)

    def get_feature_context(self):
        """
        Get FeatureChangeContext from stored JSON.

        Returns:
            FeatureChangeContext if feature_context exists, None otherwise
        """
        if self.feature_context:
            from qm_app.services.visual_diff.data_model import FeatureChangeContext
            return FeatureChangeContext.from_db_dict(self.feature_context)
        return None

    def get_reference_image_urls(self):
        """
        Get presigned URLs for reference images.

        Returns:
            List of presigned URLs for reference images
        """
        feature_ctx = self.get_feature_context()
        if not feature_ctx or not feature_ctx.minio_object_keys:
            return []

        # Use centralized storage service
        return feature_ctx.get_presigned_urls().reference_image_presigned_urls


class VisualDiffTestAnalysis(models.Model):
    """
    Test-level analysis results with image references.
    Linked to parent report for historical viewing.
    """
    SEVERITY_CHOICES = [
        ('HIGH', 'High'),
        ('MEDIUM', 'Medium'),
        ('LOW', 'Low'),
    ]

    REPORT_TYPE_CHOICES = [
        ('extent', 'Extent Report'),
        ('html', 'HTML Report'),
        ('allure', 'Allure Report'),
        ('unknown', 'Unknown'),
    ]

    # Parent report reference (optional for backward compatibility)
    report = models.ForeignKey(
        VisualDiffAnalysisReport,
        on_delete=models.CASCADE,
        related_name='test_analyses',
        null=True,
        blank=True,
        help_text="Parent analysis report"
    )

    # Test Case Information
    test_id = models.CharField(
        max_length=500,
        db_index=True,
        help_text="Test case ID"
    )
    scenario = models.CharField(
        max_length=1000,
        db_index=True,
        help_text="Test scenario path"
    )
    test_url = models.CharField(
        max_length=1000,
        blank=True,
        null=True,
        help_text="Test detail page URL for traceability"
    )
    report_type = models.CharField(
        max_length=50,
        choices=REPORT_TYPE_CHOICES,
        default='unknown',
        help_text="Type of test report"
    )
    group_name = models.CharField(
        max_length=500,
        blank=True,
        null=True,
        db_index=True,
        help_text="CI job name this test belongs to"
    )
    match_result = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="Match result from report (Fail/Pass)"
    )
    compare_result = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="Compare result from report (Fail/Pass)"
    )

    # Analysis Results
    total_differences = models.IntegerField(
        default=0,
        help_text="Total number of differences found"
    )
    severity = models.CharField(
        max_length=20,
        choices=SEVERITY_CHOICES,
        blank=True,
        null=True,
        db_index=True,
        help_text="Severity level of differences"
    )
    test_likely_passed = models.BooleanField(
        null=True,
        blank=True,
        help_text="AI judgment whether test likely passed"
    )
    needs_human_review = models.BooleanField(
        null=True,
        blank=True,
        help_text="Whether this test requires human review"
    )

    # Analysis Metadata
    vision_model = models.CharField(
        max_length=100,
        default='qwen/qwen3-vl-8b-instruct',
        help_text="Vision model used for analysis"
    )
    vision_analysis_time = models.IntegerField(
        null=True,
        blank=True,
        help_text="Analysis time in milliseconds"
    )

    # Analysis mode field
    analysis_mode = models.CharField(
        max_length=20,
        choices=[(mode.value, mode.name) for mode in VisualDiffAnalysisMode],
        default=VisualDiffAnalysisMode.STANDARD.value,
        help_text="Analysis mode: standard, regression, feature_change, or debug"
    )

    # Detailed Results (JSON format)
    differences = models.JSONField(
        null=True,
        blank=True,
        help_text="JSON array of difference details with category, confidence, location, etc."
    )
    image_results = models.JSONField(
        null=True,
        blank=True,
        help_text="JSON array of per-image analysis results with MinIO keys"
    )
    raw_response = models.TextField(
        blank=True,
        null=True,
        help_text="Original JSON response from vision model for debugging"
    )

    # Cost tracking field (similar to VisualDiffAnalysisReport)
    cost_metrics = models.JSONField(
        null=True,
        blank=True,
        help_text="Per-test cost and usage metrics from vision API calls (aggregated from all images)"
    )

    # Timestamps
    analyzed_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text="Timestamp when analysis was performed"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="Timestamp when record was last updated"
    )

    class Meta:
        db_table = 'qm_app_visual_diff_test_analysis'
        ordering = ['-analyzed_at']
        verbose_name = 'Visual Diff Test Analysis'
        verbose_name_plural = 'Visual Diff Test Analyses'
        indexes = [
            models.Index(fields=['test_id', 'scenario']),
            models.Index(fields=['group_name', 'analyzed_at']),
            models.Index(fields=['severity']),
            models.Index(fields=['report', '-analyzed_at']),
            models.Index(fields=['analysis_mode']),
        ]

    def __str__(self):
        return f"Test {self.test_id} - {self.scenario} ({self.severity})"


class VisualDiffImage(models.Model):
    """
    Image storage references for visual diff analysis.
    Stores MinIO object keys for baseline, current, and mismatch images.
    """
    # Parent test analysis reference
    test_analysis = models.ForeignKey(
        VisualDiffTestAnalysis,
        on_delete=models.CASCADE,
        related_name='images',
        help_text="Parent test analysis"
    )

    # Image identification
    screenshot_name = models.CharField(
        max_length=500,
        help_text="Screenshot filename"
    )

    # MinIO object keys (for retrieval/presigned URL generation)
    baseline_minio_key = models.CharField(
        max_length=500,
        blank=True,
        null=True,
        help_text="MinIO object key for baseline image"
    )
    current_minio_key = models.CharField(
        max_length=500,
        blank=True,
        null=True,
        help_text="MinIO object key for current image"
    )
    mismatch_minio_key = models.CharField(
        max_length=500,
        blank=True,
        null=True,
        help_text="MinIO object key for mismatch/diff image"
    )

    # Original URLs (for reference/debugging)
    original_urls = models.JSONField(
        default=dict,
        help_text="Original Jenkins image URLs"
    )

    # Timestamps
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When image was stored"
    )

    class Meta:
        db_table = 'qm_app_visual_diff_images'
        ordering = ['test_analysis', 'screenshot_name']
        verbose_name = 'Visual Diff Image'
        verbose_name_plural = 'Visual Diff Images'
        indexes = [
            models.Index(fields=['test_analysis']),
            models.Index(fields=['screenshot_name']),
        ]

    def __str__(self):
        return f"Image {self.screenshot_name} for Test {self.test_analysis_id}"
