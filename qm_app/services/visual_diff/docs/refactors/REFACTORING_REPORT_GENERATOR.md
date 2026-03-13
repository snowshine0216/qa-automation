# Visual Diff Service - Report Generator Refactoring Design

**Related**: [Refactoring Design](./REFACTORING_DESIGN.md) | [Database Design](./REFACTORING_DATABASE.md)

## Table of Contents

1. [Overview](#overview)
2. [Current State Analysis](#current-state-analysis)
3. [Refactoring Goals](#refactoring-goals)
4. [Database Model Simplification](#database-model-simplification)
5. [Enhanced Data Model](#enhanced-data-model)
6. [Report Generator Refactoring](#report-generator-refactoring)
7. [Database Utilities Refactoring](#database-utilities-refactoring)
8. [API Design](#api-design)
9. [Frontend Updates](#frontend-updates)
10. [Migration Plan](#migration-plan)

---

## Overview

This document describes the refactoring plan for the Visual Diff Report Generator to:

1. **Remove unused GPT summary components** - `gpt_summary_generator.py` and `grouped_summary_generator.py` are not used
2. **Simplify database models** - Consolidate 7 tables to 3 essential tables
3. **Add image persistence** - Store MinIO object keys with proper references for historical report rendering
4. **Enable historical report viewing** - Add `VisualDiffAnalysisReport` model with full data persistence

---

## Current State Analysis

### Database Models (7 Tables - Only 1 Used)

| Model | Table Name | Status | Notes |
|-------|------------|--------|-------|
| `VisualDiffTestAnalysis` | `qm_app_visual_diff_test_analysis` | ✅ **USED** | Main model for test analysis results |
| `VisualDiffReport` | `qm_app_visual_diff_reports` | ❌ Legacy | Not used in current workflow |
| `VisualDiffTestCase` | `qm_app_visual_diff_test_cases` | ❌ Legacy | Not used in current workflow |
| `VisualDiffDifference` | `qm_app_visual_diff_differences` | ❌ Legacy | Not used in current workflow |
| `VisualDiffAnalysisResult` | `qm_app_visual_diff_analysis_results` | ❌ Legacy | Not used in current workflow |
| `VisualDiffSummaryAnalysis` | `qm_app_visual_diff_summary_analysis` | ❌ Legacy | Not used in current workflow |
| `VisualDiffGeneratedReport` | `qm_app_visual_diff_generated_reports` | ❌ Legacy | Not used in current workflow |

### Report Generator Components

| File | Status | Notes |
|------|--------|-------|
| `report_generator.py` | ✅ Keep | Main service, but uses unused GPT generators |
| `statistics_calculator.py` | ✅ Keep | Core statistics calculation logic |
| `serialization_utils.py` |❌ **REMOVE** | Serialization for caching, not used |
| `gpt_summary_generator.py` | ❌ **REMOVE** | GPT-4o summary - not used |
| `grouped_summary_generator.py` | ❌ **REMOVE** | Grouped GPT summary - not used |

### Current Issues

1. **No Image Persistence**: Images are not saved with MinIO keys when `save_analysis_result_to_db()` is called
2. **No Report History**: Cannot view previous analysis runs
3. **Unused Code**: GPT summary generators are initialized but never called
4. **Complex Models**: 7 tables but only 1 is actually used

---

## Refactoring Goals

### Primary Objectives

1. ✅ **Remove GPT Summary Components**: Delete unused generators
2. ✅ **Remove Serialization Utils**: Remove unused serialization utils
2. ✅ **Simplify Database Models**: 7 tables → 3 tables
3. ✅ **Add Image Persistence**: Store MinIO keys for image retrieval
4. ✅ **Enable Historical Reports**: New `VisualDiffAnalysisReport` model
5. ✅ **Maintain Backward Compatibility**: Keep `VisualDiffTestAnalysis` structure

### Design Principles

- Follow Django conventions from `.cursor/rules/django-conventions.mdc`
- Use DRY principle - no duplicated code
- Keep files modular (< 600 lines for Python)
- Use English for all comments

---

## Database Model Simplification

### New Model Structure (3 Tables)

```
┌─────────────────────────────────────┐
│     VisualDiffAnalysisReport        │  NEW - Report-level summary
│  - jenkins_url                      │
│  - vision_model                     │
│  - total_tests, failed_tests, etc   │
│  - category_counts (JSON)           │
│  - report_data (JSON)               │
│  - analyzed_at                      │
└─────────────────────────────────────┘
                 │
                 │ 1:N (via report_id FK)
                 ▼
┌─────────────────────────────────────┐
│      VisualDiffTestAnalysis         │  UPDATED - Test-level results
│  - report (FK to Report)            │  NEW FIELD
│  - test_id, scenario                │
│  - differences (JSON)               │
│  - image_results (JSON) - ENHANCED  │  Store MinIO keys
│  - severity, test_likely_passed     │
│  - analyzed_at                      │
└─────────────────────────────────────┘
                 │
                 │ Embedded in image_results JSON
                 ▼
┌─────────────────────────────────────┐
│         VisualDiffImage             │  NEW - Image storage references
│  - test_analysis (FK)               │
│  - screenshot_name                  │
│  - baseline_minio_key               │
│  - current_minio_key                │
│  - mismatch_minio_key               │
│  - original_urls (JSON)             │
│  - created_at                       │
└─────────────────────────────────────┘
```

### File: `qm_app/models/visual_diff_models.py` (REFACTORED)

```python
from django.db import models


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
    
    class Meta:
        db_table = 'qm_app_visual_diff_analysis_reports'
        ordering = ['-analyzed_at']
        verbose_name = 'Visual Diff Analysis Report'
        verbose_name_plural = 'Visual Diff Analysis Reports'
        indexes = [
             models.Index(fields=['jenkins_url', 'vision_model', '-analyzed_at']),
            models.Index(fields=['jenkins_url', '-analyzed_at']),
            models.Index(fields=['-analyzed_at']),
        ]
    
    def __str__(self):
        return f"Report {self.id} - {self.jenkins_url} ({self.analyzed_at})"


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
```

### Legacy Models (TO BE REMOVED)

The following models should be removed in a separate migration:

- `VisualDiffReport`
- `VisualDiffTestCase`
- `VisualDiffDifference`
- `VisualDiffAnalysisResult`
- `VisualDiffSummaryAnalysis`
- `VisualDiffGeneratedReport`

---

## Enhanced Data Model

### Updated `image_results` JSON Structure

**Current Structure** (missing MinIO keys):
```json
{
  "screenshot_name": "screenshot1.png",
  "total_differences": 2,
  "severity": "MEDIUM",
  "test_likely_passed": false,
  "differences": [...]
}
```

**New Structure** (with MinIO keys):
```json
{
  "screenshot_name": "screenshot1.png",
  "total_differences": 2,
  "severity": "MEDIUM",
  "test_likely_passed": false,
  "needs_human_review": false,
  "vision_analysis_time": 1500,
  "differences": [...],
  "image_data": {
    "baseline_minio_key": "viz-diff-analyze/2025/12/06/abc123_baseline.png",
    "current_minio_key": "viz-diff-analyze/2025/12/06/abc123_current.png",
    "mismatch_minio_key": "viz-diff-analyze/2025/12/06/abc123_mismatch.png",
    "original_urls": {
      "baseline": "http://jenkins/job/123/artifact/baseline.png",
      "current": "http://jenkins/job/123/artifact/current.png",
      "mismatch": "http://jenkins/job/123/artifact/mismatch.png"
    }
  }
}
```

---

## Report Generator Refactoring

### Files to Remove

```bash
# Remove unused GPT summary generators
rm qm_app/services/visual_diff/report_generator/gpt_summary_generator.py
rm qm_app/services/visual_diff/report_generator/grouped_summary_generator.py
rm qm_app/services/visual_diff/report_generator/serialization_utils.py
```

### File: `report_generator.py` (REFACTORED)

```python
"""
Visual Diff Analyzer - Report Generator Service
Main orchestrator for generating visual diff analysis reports
"""

from datetime import datetime
from typing import List, Optional

from django.utils import timezone

from qm_app.services.visual_diff.data_model import (
    GroupAnalysisResult,
    GroupedStatistics,
)
from qm_app.services.visual_diff.report_generator.statistics_calculator import StatisticsCalculator
from qm_app.utils.logger import visual_diff_logger

logger = visual_diff_logger


class ReportGeneratorService:
    """Main service for generating visual diff analysis reports"""

    def __init__(self):
        # No LLM service needed - removed GPT summary
        pass

    async def generate_grouped_statistics(
        self,
        group_analysis_results: List[GroupAnalysisResult],
        report_url: str,
        report_date: Optional[datetime] = None,
        progress_callback=None,
    ) -> GroupedStatistics:
        """
        Generate statistics for grouped visual diff analysis results.

        Args:
            group_analysis_results: List of grouped analysis results from vision AI
            report_url: URL of the test report
            report_date: Date of the test report (defaults to now)
            progress_callback: Optional async callback to send progress updates

        Returns:
            GroupedStatistics containing overall and per-group statistics
        """
        try:
            logger.info(
                f"Starting grouped statistics for {len(group_analysis_results)} test groups")

            if not report_date:
                report_date = timezone.now()

            # Flatten all analysis results for overall statistics
            all_analysis_results = []
            for group_result in group_analysis_results:
                all_analysis_results.extend(group_result.analysis_results)

            # Calculate statistics (overall and per-group)
            logger.info("Calculating grouped statistics...")
            if progress_callback:
                await progress_callback("Calculating grouped statistics...")

            statistics = await StatisticsCalculator.calculate_grouped_statistics(
                group_analysis_results, all_analysis_results, progress_callback
            )

            logger.info("Successfully generated grouped statistics")
            return statistics

        except Exception as e:
            logger.error(
                f"Error in generate_grouped_statistics: {str(e)}", exc_info=True)
            raise

    async def close(self):
        """Close resources - no-op after removing LLM service"""
        logger.info("ReportGeneratorService closed")


# Backward compatibility alias
async def summarize_and_classify_grouped_results(*args, **kwargs):
    """Backward compatibility wrapper"""
    service = ReportGeneratorService()
    try:
        return await service.generate_grouped_statistics(*args, **kwargs)
    finally:
        await service.close()
```

---

## Database Utilities Refactoring

### Design Decisions & Problem Fixes

#### Problem 1: `get_analysis_result_from_db` Missing Image Data

**Issue**: The original design only retrieved analysis results from the JSON fields in `VisualDiffTestAnalysis`, 
but did not populate `TestCase.images` with `ImageModel` objects from the `VisualDiffImage` table.

**Impact**: When `image_processor.process_test_case()` retrieved cached results, it had no image data to work with,
breaking the cache mechanism.

**Solution**: Updated `get_analysis_result_from_db()` to:
1. Use `.prefetch_related('images')` to fetch related `VisualDiffImage` records
2. Reconstruct `ImageModel` objects from the `VisualDiffImage` table with MinIO keys
3. Populate `TestCase.images` list with these reconstructed objects
4. Note: `image_element` and `data_uri` fields remain `None` - they must be regenerated from MinIO if needed

#### Problem 2: API View Contains Database Logic

**Issue**: `VisualDiffReportDetailView` had 50+ lines of database query logic mixed with API response handling,
violating the service layer pattern and making code harder to test and reuse.

**Solution**: Extracted database logic into `get_report_with_details()` function:
- Handles all database queries (report, test analyses, images)
- Optionally generates MinIO presigned URLs
- Returns structured dictionary ready for API serialization
- API view becomes thin wrapper: call function + return response
- Enables reuse in other contexts (CLI tools, background tasks, etc.)

### File: `db_utils.py` (REFACTORED)

```python
"""
Visual Diff Analyzer - Database Utilities
Handle persistence of analysis results to Django models with image references
"""

from typing import Optional, List
from django.db import transaction

from .data_model import AnalysisResult, GroupAnalysisResult, GroupedStatistics
from qm_app.utils.logger import scraping_logger as logger


def save_analysis_result_to_db(
    analysis_result: AnalysisResult,
    report_id: Optional[int] = None
) -> bool:
    """
    Save AnalysisResult to database with image references.

    Args:
        analysis_result: AnalysisResult object to persist
        report_id: Optional parent report ID for linking

    Returns:
        bool: True if saved successfully, False otherwise
    """
    from django.db import connection

    try:
        from qm_app.models.visual_diff_models import (
            VisualDiffTestAnalysis,
            VisualDiffImage,
            VisualDiffAnalysisReport
        )

        test_case = analysis_result.test_case

        # Convert differences to JSON-serializable format
        differences_json = [
            {
                'category': diff.category.value,
                'confidence': diff.confidence,
                'location_description': diff.location_description,
                'screenshot_name': diff.screenshot_name,
                'location_bounds': diff.location_bounds,
                'baseline_value': diff.baseline_value,
                'current_value': diff.current_value,
                'summary': diff.summary,
            }
            for diff in analysis_result.differences
        ]

        # Convert image_results to JSON with MinIO keys
        image_results_json = []
        for img_result in analysis_result.image_results:
            image_model = img_result.image_model
            
            img_result_dict = {
                'screenshot_name': image_model.screenshot_name,
                'total_differences': img_result.total_differences,
                'severity': img_result.severity.value if img_result.severity else None,
                'test_likely_passed': img_result.test_likely_passed,
                'needs_human_review': img_result.needs_human_review,
                'vision_analysis_time': img_result.vision_analysis_time,
                'error_message': img_result.error_message,
                'differences': [
                    {
                        'category': diff.category.value,
                        'confidence': diff.confidence,
                        'location_description': diff.location_description,
                        'screenshot_name': diff.screenshot_name,
                        'location_bounds': diff.location_bounds,
                        'baseline_value': diff.baseline_value,
                        'current_value': diff.current_value,
                        'summary': diff.summary,
                    }
                    for diff in img_result.differences
                ],
                # NEW: Include MinIO keys for image retrieval
                'image_data': {
                    'baseline_minio_key': image_model.baseline_minio_key,
                    'current_minio_key': image_model.current_minio_key,
                    'mismatch_minio_key': image_model.mismatch_minio_key,
                    'original_urls': {
                        'baseline': image_model.baseline_image_url,
                        'current': image_model.current_image_url,
                        'mismatch': image_model.mismatch_image_url,
                    }
                }
            }
            image_results_json.append(img_result_dict)

        # Get parent report if report_id provided
        parent_report = None
        if report_id:
            try:
                parent_report = VisualDiffAnalysisReport.objects.get(id=report_id)
            except VisualDiffAnalysisReport.DoesNotExist:
                logger.warning(f"Report {report_id} not found, saving without parent")

        with transaction.atomic():
            # Create or update test analysis record
            db_record, created = VisualDiffTestAnalysis.objects.update_or_create(
                test_id=test_case.test_id,
                scenario=test_case.scenario,
                vision_model=analysis_result.vision_model,
                defaults={
                    'report': parent_report,
                    'test_url': test_case.test_url,
                    'report_type': test_case.report_type.value,
                    'group_name': test_case.group_name,
                    'match_result': test_case.match_result,
                    'compare_result': test_case.compare_result,
                    'total_differences': analysis_result.total_differences,
                    'severity': analysis_result.severity.value if analysis_result.severity else None,
                    'test_likely_passed': analysis_result.test_likely_passed,
                    'needs_human_review': analysis_result.needs_human_review,
                    'vision_analysis_time': analysis_result.vision_analysis_time,
                    'differences': differences_json,
                    'image_results': image_results_json,
                    'raw_response': analysis_result.raw_response,
                }
            )

            # Save image references to separate table
            if created or not db_record.images.exists():
                for img_result in analysis_result.image_results:
                    image_model = img_result.image_model
                    VisualDiffImage.objects.create(
                        test_analysis=db_record,
                        screenshot_name=image_model.screenshot_name,
                        baseline_minio_key=image_model.baseline_minio_key,
                        current_minio_key=image_model.current_minio_key,
                        mismatch_minio_key=image_model.mismatch_minio_key,
                        original_urls={
                            'baseline': image_model.baseline_image_url,
                            'current': image_model.current_image_url,
                            'mismatch': image_model.mismatch_image_url,
                        }
                    )

        action = "Created" if created else "Updated"
        logger.info(
            f"{action} DB record for test_id={test_case.test_id}, "
            f"scenario={test_case.scenario}, "
            f"differences={analysis_result.total_differences}, "
            f"images={len(analysis_result.image_results)}"
        )
        return True

    except Exception as e:
        logger.error(f"Failed to save analysis result to database: {e}", exc_info=True)
        return False
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")


def save_analysis_report_to_db(
    jenkins_url: str,
    statistics: GroupedStatistics,
    vision_model: str = "qwen/qwen3-vl-8b-instruct"
) -> Optional[int]:
    """
    Save analysis report summary to database.

    Args:
        jenkins_url: Jenkins URL that was analyzed
        statistics: GroupedStatistics from analysis
        vision_model: Vision model used

    Returns:
        Report ID if saved successfully, None otherwise
    """
    from django.db import connection

    try:
        from qm_app.models.visual_diff_models import VisualDiffAnalysisReport

        # Calculate needs_review count
        needs_review_tests = sum(
            1 for gs in statistics.group_stats
            if gs.get('needs_human_review', False)
        )

        report = VisualDiffAnalysisReport.objects.create(
            jenkins_url=jenkins_url,
            vision_model=vision_model,
            total_tests=statistics.total_tests,
            failed_tests=statistics.failed_tests,
            passed_tests=statistics.passed_tests,
            needs_review_tests=needs_review_tests,
            total_differences=statistics.total_differences,
            total_groups=statistics.total_groups,
            category_counts=statistics.category_counts,
            severity_distribution=statistics.severity_distribution,
            group_stats=statistics.group_stats,
        )

        logger.info(
            f"Created analysis report {report.id} for {jenkins_url}: "
            f"{statistics.total_tests} tests, {statistics.failed_tests} failed"
        )
        return report.id

    except Exception as e:
        logger.error(f"Failed to save analysis report to database: {e}", exc_info=True)
        return None
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")


def get_analysis_result_from_db(
    test_id: str,
    scenario: str,
    vision_model: str = None
) -> Optional[AnalysisResult]:
    """
    Query existing analysis result from database with image data.
    Retrieves both analysis data and associated images from VisualDiffImage table.
    
    **IMPORTANT**: This function reconstructs ImageModel objects from the VisualDiffImage table,
    populating MinIO keys but NOT image_element or data_uri fields (those must be regenerated
    from MinIO if needed for display/analysis).
    
    Used by:
    - image_processor.process_test_case() for cache retrieval
    - Any service that needs to retrieve historical analysis with image references

    Args:
        test_id: Test case ID
        scenario: Test scenario
        vision_model: Vision model name (if None, retrieves the most recent record)

    Returns:
        AnalysisResult object with ImageModel objects populated from VisualDiffImage table, None otherwise
    """
    from django.db import connection

    try:
        from qm_app.models.visual_diff_models import VisualDiffTestAnalysis, VisualDiffImage
        from .data_model import (
            AnalysisResult, TestCase, DifferenceDetail, ImageAnalysisResult,
            DifferenceCategory, SeverityLevel, ReportType, ImageModel
        )

        query = VisualDiffTestAnalysis.objects.filter(
            test_id=test_id,
            scenario=scenario
        )

        if vision_model:
            query = query.filter(vision_model=vision_model)

        # Prefetch related images to avoid N+1 queries
        db_record = query.prefetch_related('images').order_by('-analyzed_at').first()

        if not db_record:
            model_info = f", vision_model={vision_model}" if vision_model else ""
            logger.debug(f"No DB record found for test_id={test_id}, scenario={scenario}{model_info}")
            return None

        logger.info(
            f"Found DB record for test_id={test_id}, scenario={scenario}, "
            f"vision_model={db_record.vision_model}, analyzed_at={db_record.analyzed_at}"
        )

        # Reconstruct ImageModel objects from VisualDiffImage table
        image_models = []
        for img in db_record.images.all():
            image_model = ImageModel(
                screenshot_name=img.screenshot_name,
                baseline_image_url=img.original_urls.get('baseline'),
                current_image_url=img.original_urls.get('current'),
                mismatch_image_url=img.original_urls.get('mismatch'),
                baseline_minio_key=img.baseline_minio_key,
                current_minio_key=img.current_minio_key,
                mismatch_minio_key=img.mismatch_minio_key,
                # Note: image_element and data_uri fields are None - will be regenerated if needed
            )
            image_models.append(image_model)

        # Reconstruct TestCase with images
        test_case = TestCase(
            test_id=db_record.test_id,
            scenario=db_record.scenario,
            test_url=db_record.test_url or '',
            match_result=db_record.match_result or '',
            compare_result=db_record.compare_result or '',
            images=image_models,
            report_type=ReportType(db_record.report_type) if db_record.report_type else ReportType.UNKNOWN,
            timestamp=db_record.analyzed_at,
            group_name=db_record.group_name or '',
        )

        # Reconstruct differences
        differences = _parse_differences(db_record.differences)

        # Reconstruct image_results with MinIO keys
        image_results = _parse_image_results(db_record.image_results)

        # Reconstruct AnalysisResult
        analysis_result = AnalysisResult(
            test_case=test_case,
            image_results=image_results,
            differences=differences,
            total_differences=db_record.total_differences,
            severity=SeverityLevel(db_record.severity) if db_record.severity else None,
            test_likely_passed=db_record.test_likely_passed,
            needs_human_review=db_record.needs_human_review,
            vision_model=db_record.vision_model,
            vision_analysis_time=db_record.vision_analysis_time,
            raw_response=db_record.raw_response or '',
            analyzed_at=db_record.analyzed_at,
        )

        return analysis_result

    except Exception as e:
        logger.error(
            f"Failed to retrieve analysis result from database for "
            f"test_id={test_id}, scenario={scenario}: {e}",
            exc_info=True
        )
        return None
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")


def _parse_differences(differences_json: List[dict]) -> List:
    """Parse differences JSON to DifferenceDetail objects."""
    from .data_model import DifferenceDetail, DifferenceCategory

    differences = []
    if not differences_json:
        return differences

    for diff_dict in differences_json:
        try:
            differences.append(DifferenceDetail(
                category=DifferenceCategory(diff_dict['category']),
                confidence=diff_dict.get('confidence', 0.0),
                location_description=diff_dict.get('location_description', ''),
                screenshot_name=diff_dict.get('screenshot_name', ''),
                location_bounds=diff_dict.get('location_bounds'),
                baseline_value=diff_dict.get('baseline_value'),
                current_value=diff_dict.get('current_value'),
                summary=diff_dict.get('summary', ''),
            ))
        except (KeyError, ValueError) as e:
            logger.warning(f"Failed to parse difference: {e}")
            continue

    return differences


def _parse_image_results(image_results_json: List[dict]) -> List:
    """Parse image_results JSON to ImageAnalysisResult objects with MinIO keys."""
    from .data_model import (
        ImageAnalysisResult, ImageModel, DifferenceDetail,
        DifferenceCategory, SeverityLevel
    )

    image_results = []
    if not image_results_json:
        return image_results

    for img_result_dict in image_results_json:
        try:
            # Parse differences for this image
            img_differences = _parse_differences(img_result_dict.get('differences', []))

            # Extract image data with MinIO keys
            image_data = img_result_dict.get('image_data', {})
            original_urls = image_data.get('original_urls', {})

            # Create ImageModel with MinIO keys
            image_model = ImageModel(
                screenshot_name=img_result_dict.get('screenshot_name', 'unknown'),
                baseline_image_url=original_urls.get('baseline'),
                current_image_url=original_urls.get('current'),
                mismatch_image_url=original_urls.get('mismatch'),
                baseline_minio_key=image_data.get('baseline_minio_key'),
                current_minio_key=image_data.get('current_minio_key'),
                mismatch_minio_key=image_data.get('mismatch_minio_key'),
            )

            # Create ImageAnalysisResult
            image_results.append(ImageAnalysisResult(
                image_model=image_model,
                differences=img_differences,
                total_differences=img_result_dict.get('total_differences', 0),
                severity=SeverityLevel(img_result_dict['severity']) if img_result_dict.get('severity') else None,
                test_likely_passed=img_result_dict.get('test_likely_passed'),
                needs_human_review=img_result_dict.get('needs_human_review'),
                vision_analysis_time=img_result_dict.get('vision_analysis_time'),
                error_message=img_result_dict.get('error_message'),
            ))
        except (KeyError, ValueError) as e:
            logger.warning(f"Failed to parse image result: {e}")
            continue

    return image_results


def get_report_with_details(
    report_id: int,
    generate_presigned_urls: bool = True,
    presigned_url_expiry: int = 3600
) -> Optional[dict]:
    """
    Get detailed report with test analyses and optionally generate presigned URLs for images.
    
    **KEY DESIGN DECISION**: This function separates database query logic from API views,
    following the service layer pattern. The API view (VisualDiffReportDetailView) simply
    calls this function and returns the result.
    
    This function retrieves:
    1. Report summary from VisualDiffAnalysisReport
    2. All test analyses linked to this report
    3. All images for each test analysis
    4. Optionally generates MinIO presigned URLs for image viewing
    
    Args:
        report_id: Report ID to retrieve
        generate_presigned_urls: Whether to generate presigned URLs for MinIO images (default: True)
        presigned_url_expiry: Presigned URL expiry time in seconds (default: 3600 = 1 hour)
    
    Returns:
        Dictionary with report details and test analyses, None if report not found
    """
    from django.db import connection
    
    try:
        from qm_app.models.visual_diff_models import (
            VisualDiffAnalysisReport,
            VisualDiffTestAnalysis
        )
        
        # Get report
        try:
            report = VisualDiffAnalysisReport.objects.get(id=report_id)
        except VisualDiffAnalysisReport.DoesNotExist:
            logger.warning(f"Report {report_id} not found")
            return None
        
        # Get test analyses with images prefetched
        test_analyses = VisualDiffTestAnalysis.objects.filter(
            report=report
        ).prefetch_related('images').order_by('-analyzed_at')
        
        # Build response data
        analyses_data = []
        for analysis in test_analyses:
            analysis_dict = {
                'id': analysis.id,
                'test_id': analysis.test_id,
                'scenario': analysis.scenario,
                'test_url': analysis.test_url,
                'total_differences': analysis.total_differences,
                'severity': analysis.severity,
                'test_likely_passed': analysis.test_likely_passed,
                'needs_human_review': analysis.needs_human_review,
                'differences': analysis.differences,
                'image_results': analysis.image_results,
                'analyzed_at': analysis.analyzed_at,
                'images': []
            }
            
            # Add image data
            for image in analysis.images.all():
                image_dict = {
                    'screenshot_name': image.screenshot_name,
                    'baseline_minio_key': image.baseline_minio_key,
                    'current_minio_key': image.current_minio_key,
                    'mismatch_minio_key': image.mismatch_minio_key,
                    'original_urls': image.original_urls,
                }
                
                # Generate presigned URLs if requested
                if generate_presigned_urls:
                    from qm_app.services.minio_service import MinioService
                    minio_service = MinioService()
                    
                    image_dict['baseline_url'] = minio_service.get_presigned_url(
                        image.baseline_minio_key, expiry=presigned_url_expiry
                    ) if image.baseline_minio_key else None
                    
                    image_dict['current_url'] = minio_service.get_presigned_url(
                        image.current_minio_key, expiry=presigned_url_expiry
                    ) if image.current_minio_key else None
                    
                    image_dict['mismatch_url'] = minio_service.get_presigned_url(
                        image.mismatch_minio_key, expiry=presigned_url_expiry
                    ) if image.mismatch_minio_key else None
                
                analysis_dict['images'].append(image_dict)
            
            analyses_data.append(analysis_dict)
        
        report_data = {
            'id': report.id,
            'jenkins_url': report.jenkins_url,
            'vision_model': report.vision_model,
            'total_tests': report.total_tests,
            'failed_tests': report.failed_tests,
            'passed_tests': report.passed_tests,
            'needs_review_tests': report.needs_review_tests,
            'total_differences': report.total_differences,
            'total_groups': report.total_groups,
            'category_counts': report.category_counts,
            'severity_distribution': report.severity_distribution,
            'group_stats': report.group_stats,
            'analyzed_at': report.analyzed_at,
            'test_analyses': analyses_data
        }
        
        logger.info(
            f"Retrieved report {report_id} with {len(analyses_data)} test analyses, "
            f"presigned_urls={generate_presigned_urls}"
        )
        return report_data
    
    except Exception as e:
        logger.error(f"Failed to retrieve report {report_id}: {e}", exc_info=True)
        return None
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")
```

---

## Two-Phase Save Workflow

### Problem Statement

**Current Issue**: Test analyses are saved to the database during processing, but the parent report doesn't exist yet. This results in:
- Test analyses have no `report_id` (orphaned records)
- Cannot query historical reports with their test analyses
- Breaks the intended parent-child relationship

**Root Cause**: The workflow saves test analyses immediately when `image_processor.process_test_case()` completes, but the report summary is only created after all tests are processed.

### Solution: Two-Phase Save

Separate analysis processing from database persistence:

#### Phase 1: Analysis Without DB Save

**Process test cases but don't save to database yet:**

```python
# In image_processor.py
async def process_test_case(
    self,
    test_case: TestCase,
    cache_enabled: Optional[bool] = None
) -> AnalysisResult:
    """
    Process single test case for visual difference analysis
    
    Args:
        test_case: Test case with image models populated
        cache_enabled: Enable caching (both Redis and DB)

    
    Returns:
        AnalysisResult with aggregated differences from all images
    """
    # ... existing cache check and processing logic ...
    
    return result


async def process_test_groups(
    self,
    test_groups: List[TestGroup],
    cache_enabled: Optional[bool] = None,
    progress_callback: Optional[callable] = None
) -> List[GroupAnalysisResult]:
    """
    Process multiple test groups in parallel
    
    Args:
        test_groups: List of test groups with image_element data
        cache_enabled: Enable caching (both Redis and DB)
        progress_callback: Optional callback for progress updates
    """
    # ... implementation details ...
```

#### Phase 2: Batch Save With Report ID

**Add batch save utility to db_utils.py:**

```python
def batch_save_analysis_results(
    analysis_results: List[AnalysisResult],
    report_id: int
) -> int:
    """
    Batch save analysis results with parent report ID.
    
    This function is called AFTER the report summary is created,
    ensuring all test analyses have a valid parent report reference.
    
    Args:
        analysis_results: List of AnalysisResult objects to save
        report_id: Parent report ID to link all results to
    
    Returns:
        Number of successfully saved results
    """
    from django.db import connection
    
    try:
        from qm_app.models.visual_diff_models import VisualDiffAnalysisReport
        
        # Verify report exists
        try:
            parent_report = VisualDiffAnalysisReport.objects.get(id=report_id)
        except VisualDiffAnalysisReport.DoesNotExist:
            logger.error(f"Report {report_id} not found, cannot save analysis results")
            return 0
        
        saved_count = 0
        for analysis_result in analysis_results:
            success = save_analysis_result_to_db(
                analysis_result,
                report_id=report_id
            )
            if success:
                saved_count += 1
        
        logger.info(
            f"Batch saved {saved_count}/{len(analysis_results)} analysis results "
            f"to report {report_id}"
        )
        return saved_count
    
    except Exception as e:
        logger.error(f"Failed to batch save analysis results: {e}", exc_info=True)
        return 0
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")
```

#### Main Workflow Integration

**Update main.py (or wherever orchestration happens):**

```python
async def run_visual_diff_analysis(
    jenkins_url: str,
    vision_model: str = 'qwen/qwen3-vl-8b-instruct',
    cache_enabled: bool = True,
    progress_callback: Optional[callable] = None
) -> dict:
    """
    Main workflow for visual diff analysis with proper report-test linkage.
    
    Workflow:
    1. Parse Jenkins report and extract test groups
    3. Generate statistics and save report summary FIRST
    4. Batch save all test analyses with report_id
    
    Returns:
        dict with report_id, statistics, and saved_count
    """
    # Step 1: Parse Jenkins report
    from qm_app.services.visual_diff.jenkins_parser import JenkinsReportParser
    parser = JenkinsReportParser()
    test_groups = await parser.parse_jenkins_report(jenkins_url)
    
    # Step 2: Process test groups WITHOUT saving to DB yet
    from qm_app.services.visual_diff.image_analyzer.image_processor import ImageProcessor
    processor = ImageProcessor(
        vision_model=vision_model,
        cache_enabled=cache_enabled
    )
    
    # Process but DON'T save yet
    group_results = await processor.process_test_groups(
        test_groups,
        cache_enabled=cache_enabled,
        progress_callback=progress_callback
    )
    
    # Step 3: Generate statistics and save report summary FIRST
    from qm_app.services.visual_diff.report_generator.report_generator import ReportGeneratorService
    report_service = ReportGeneratorService()
    
    statistics = await report_service.generate_grouped_statistics(
        group_results,
        jenkins_url,
        progress_callback=progress_callback
    )
    
    # Save report summary to get report_id
    from qm_app.services.visual_diff.db_utils import save_analysis_report_to_db
    report_id = save_analysis_report_to_db(
        jenkins_url=jenkins_url,
        statistics=statistics,
        vision_model=vision_model
    )
    
    if not report_id:
        logger.error("Failed to create report summary, cannot save test analyses")
        return {'error': 'Failed to create report', 'statistics': statistics}
    
    # Step 4: NOW save all test analyses with report_id
    from qm_app.services.visual_diff.db_utils import batch_save_analysis_results
    
    # Flatten all analysis results from all groups
    all_analysis_results = []
    for group_result in group_results:
        all_analysis_results.extend(group_result.analysis_results)
    
    saved_count = batch_save_analysis_results(all_analysis_results, report_id)
    logger.info(f"Saved {saved_count} test analyses to report {report_id}")
    
    return {
        'report_id': report_id,
        'statistics': statistics,
        'saved_count': saved_count
    }
```

### Benefits of Two-Phase Save

1. ✅ **Proper Parent-Child Relationship**: All test analyses have valid `report_id`
2. ✅ **Atomic Report Creation**: Report and all test analyses are saved together
3. ✅ **Better Error Handling**: If report creation fails, no orphaned test analyses
4. ✅ **Cache-Friendly**: Test analyses can still use cached results without DB saves
5. ✅ **Clean Separation**: Analysis logic doesn't need to know about report creation

### Alternative Approach: Report Stub (Not Recommended)

Create report stub before processing:

```python
# Create report stub with minimal data
report = VisualDiffAnalysisReport.objects.create(
    jenkins_url=jenkins_url,
    vision_model=vision_model,
    total_tests=0,  # Will update later
    # ... other fields with placeholder values
)
report_id = report.id

# Process with report_id
# ... process test groups with save_to_db=True ...

# Update report with final statistics
report.total_tests = statistics.total_tests
report.failed_tests = statistics.failed_tests
report.save()
```

**Why Not Recommended**:
- ❌ Creates partial state in database
- ❌ Report exists with incorrect statistics during processing
- ❌ More complex error handling (need to delete stub on failure)
- ❌ Database pollution if processing fails mid-way

---

## API Design

### Report History Endpoints

For detailed API endpoint implementation including serializers, views, and URL configuration, see [REFACTORING_API.md](./REFACTORING_API.md).

**Summary of Endpoints**:
- `GET /visual-diff/reports/` - List historical analysis reports with pagination
- `GET /visual-diff/reports/<report_id>/` - Get detailed report with test analyses and presigned image URLs

---

## Frontend Updates

### Report History Page

See [REFACTORING_FRONTEND.md](./REFACTORING_FRONTEND.md) for detailed frontend design.

Key features:
- Report list with pagination
- Filter by Jenkins URL
- View detailed report with images
- Re-analyze from history

---

## Migration Plan

### Phase 1: Add New Models

```bash
# Create migration for new models
python manage.py makemigrations qm_app --name add_visual_diff_report_and_image

# Apply migration
python manage.py migrate qm_app
```

### Phase 2: Update Code

1. Remove GPT summary generators:
   ```bash
   rm qm_app/services/visual_diff/report_generator/gpt_summary_generator.py
   rm qm_app/services/visual_diff/report_generator/grouped_summary_generator.py
   ```

2. Update `report_generator.py` as shown above

3. Update `db_utils.py` to save images with MinIO keys

4. Update `main.py` to save report after analysis

### Phase 3: Remove Legacy Models

After verifying the new system works:

```bash
# Create migration to remove legacy models
python manage.py makemigrations qm_app --name remove_legacy_visual_diff_models

# Apply migration
python manage.py migrate qm_app
```

### Phase 4: Data Migration (Optional)

If historical data exists in legacy tables, create a data migration to move it to the new structure.

---

## Summary

| Component | Action | Benefit |
|-----------|--------|---------|
| GPT Summary Generators | **REMOVE** | Eliminate unused code |
| Database Models | **SIMPLIFY** 7→3 | Cleaner schema |
| Image Persistence | **ADD** MinIO keys | Enable historical report viewing |
| Report Model | **NEW** | Track analysis runs |
| Image Model | **NEW** | Store image references |
| db_utils.py | **REFACTOR** | Save images with MinIO keys |

### Files Changed

| File | Change |
|------|--------|
| `models/visual_diff_models.py` | Add 2 new models, keep 1, remove 6 legacy |
| `report_generator/report_generator.py` | Remove GPT dependencies |
| `report_generator/gpt_summary_generator.py` | **DELETE** |
| `report_generator/grouped_summary_generator.py` | **DELETE** |
| `db_utils.py` | Add image persistence with MinIO keys |
| `views/visual_diff_views/` | Add report history endpoints |
| `urls/visual_diff_urls.py` | Add report history routes |

