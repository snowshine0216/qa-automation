# Image Processor V2 - Backend Design

**Related Documents**:
- [Jinja2 Template Enhancement Design](../../../prompt_templates/docs/JINJA2_TEMPLATE_ENHANCEMENT_DESIGN.md)
- [Frontend Design](./REFACTORING_IMAGE_PROCESSOR_V2_FRONTEND.md)
- [MinIO Storage](../../image_convert_service/docs/MINIOS3.md)
- [API, Celery ]

## Overview

This document describes the backend enhancements for the Image Processor V2, integrating Jinja2 template support and dynamic analysis modes.

**Key Features**:
1. Jinja2 template integration with configurable toggle
2. Analysis mode support (standard, regression, feature)
3. Feature mode with reference image upload via MinIO
4. Enhanced prompt loading with dynamic context

---

## 1. Configuration Updates

### 1.1 Visual Model Configuration

**File**: `config/visual_model.yaml`

Add Jinja2 template configuration:

```yaml
base_url: "https://openrouter.ai/api/v1" 
models:
- name: "openai/gpt-5.1-codex-mini"
  price: "0.25"

# Jinja2 Template Configuration (NEW)
template:
  use_jinja_template: true  # Default: use Jinja2 unified template
  template_file: "visual_diff_analysis_v2.yaml"
  template_name: "visual-diff-unified"
  fallback_enabled: true  # Fall back to legacy templates if Jinja2 fails

# Analysis Mode Configuration (NEW)
analysis:
  default_mode: "standard"  # 'standard' | 'regression' | 'feature_change'
  modes:
    - name: "standard"
      label: "Standard Analysis"
      description: "Normal visual diff analysis with threshold tolerance"
    - name: "regression"
      label: "Regression Testing"
      description: "Strict mode - all human detectable differences are potential failures"
    - name: "feature_change"
      label: "Feature Change"
      description: "Expected changes mode - provide description and reference images"
```

### 1.2 Django Settings Integration

**File**: `quality_management/settings.py`

```python
# MinIO Configuration for Feature Mode Reference Images
MINIO_REFERENCE_IMAGES_BUCKET = os.environ.get('MINIO_REFERENCE_IMAGES_BUCKET', 'visual-diff-reference')
MINIO_REFERENCE_IMAGES_TTL_DAYS = int(os.environ.get('MINIO_REFERENCE_IMAGES_TTL_DAYS', '30'))
```

---

## 2. Data Models

### 2.1 Analysis Request Model

**File**: `qm_app/services/visual_diff/data_model.py`

```python
from dataclasses import dataclass, field
from typing import List, Optional

# Import VisualDiffAnalysisMode from prompt_templates (reuse existing enum)
from qm_app.services.prompt_templates.models import VisualDiffAnalysisMode

# Note: VisualDiffAnalysisMode is defined in prompt_templates/models.py as:
# class VisualDiffAnalysisMode(str, Enum):
#     STANDARD = 'standard'
#     REGRESSION = 'regression'
#     FEATURE_CHANGE = 'feature_change'


@dataclass
class FeatureChangeContext:
    """
    Context data for feature change analysis mode.
    
    When analysis_mode is 'feature_change', this provides additional context
    about expected changes and reference images.
    
    Attributes:
        change_description: User-provided description of expected changes
        reference_image_urls: List of reference image data URIs (for API call)
        minio_object_keys: List of MinIO object keys (for database storage)
    """
    change_description: str = ""
    reference_image_urls: List[str] = field(default_factory=list)  # Data URIs for vision API
    minio_object_keys: List[str] = field(default_factory=list)     # MinIO keys for DB storage
    
    def is_valid(self) -> bool:
        """Check if feature context has required data."""
        return bool(self.change_description.strip())
    
    def to_dict(self) -> dict:
        """Convert to dict for API response/request (includes data URIs)."""
        return {
            'change_description': self.change_description,
            'reference_image_urls': self.reference_image_urls,
            'minio_object_keys': self.minio_object_keys
        }
    
    def to_db_dict(self) -> dict:
        """
        Convert to dict for database storage.
        
        Note: Only stores minio_object_keys, not data URIs (which are large).
        Data URIs can be regenerated from MinIO when needed.
        """
        return {
            'change_description': self.change_description,
            'minio_object_keys': self.minio_object_keys
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'FeatureChangeContext':
        """Create from API request dict."""
        return cls(
            change_description=data.get('change_description', ''),
            reference_image_urls=data.get('reference_image_urls', []),
            minio_object_keys=data.get('minio_object_keys', [])
        )
    
    @classmethod
    def from_db_dict(cls, data: dict) -> 'FeatureChangeContext':
        """
        Create from database record.
        
        Note: reference_image_urls will be empty; use get_presigned_urls()
        to regenerate displayable URLs from minio_object_keys.
        """
        return cls(
            change_description=data.get('change_description', ''),
            reference_image_urls=[],  # Not stored in DB
            minio_object_keys=data.get('minio_object_keys', [])
        )
    
    def get_presigned_urls(self, storage_service) -> List[str]:
        """
        Generate presigned URLs for reference images from MinIO keys.
        
        Args:
            storage_service: MinIOStorageService instance
            
        Returns:
            List of presigned URLs for display
        """
        urls = []
        for key in self.minio_object_keys:
            url = storage_service.get_presigned_url(key, expiry_hours=24)
            if url:
                urls.append(url)
        return urls


@dataclass
class AnalysisRequest:
    """
    Enhanced analysis request with mode support.
    """
    jenkins_url: str
    analysis_mode: VisualDiffAnalysisMode = VisualDiffAnalysisMode.STANDARD
    vision_model: str = ""
    cache_enabled: bool = True
    username: str = ""
    api_token: str = ""
    max_jobs: Optional[int] = None
    feature_context: Optional[FeatureChangeContext] = None
    
    def __post_init__(self):
        # Convert string to enum if needed
        if isinstance(self.analysis_mode, str):
            self.analysis_mode = VisualDiffAnalysisMode(self.analysis_mode)
    
    def to_dict(self) -> dict:
        """Convert to dict for Celery task."""
        result = {
            'jenkins_url': self.jenkins_url,
            'analysis_mode': self.analysis_mode.value,
            'vision_model': self.vision_model,
            'cache_enabled': self.cache_enabled,
            'username': self.username,
            'api_token': self.api_token,
        }
        if self.max_jobs:
            result['max_jobs'] = self.max_jobs
        if self.feature_context:
            result['feature_context'] = self.feature_context.to_dict()
        return result
    
    def to_db_dict(self) -> dict:
        """Convert to dict for database storage (excludes sensitive data)."""
        result = {
            'jenkins_url': self.jenkins_url,
            'analysis_mode': self.analysis_mode.value,
            'vision_model': self.vision_model,
        }
        if self.feature_context:
            result['feature_context'] = self.feature_context.to_db_dict()
        return result
```

---

### 2.2 Database Schema Updates

**File**: `qm_app/models/visual_diff_models.py`

Update `VisualDiffAnalysisReport` to store analysis mode and feature context:

```python
from django.db import models
from qm_app.services.prompt_templates.models import VisualDiffAnalysisMode


class VisualDiffAnalysisReport(models.Model):
    """
    Stores visual diff analysis report with analysis mode and feature context.
    """
    # Existing fields
    jenkins_url = models.URLField(max_length=500)
    vision_model = models.CharField(max_length=100)
    analyzed_at = models.DateTimeField(auto_now_add=True)
    
    total_tests = models.IntegerField(default=0)
    passed_tests = models.IntegerField(default=0)
    failed_tests = models.IntegerField(default=0)
    needs_review_tests = models.IntegerField(default=0)
    
    # NEW: Analysis mode field
    analysis_mode = models.CharField(
        max_length=20,
        choices=[(mode.value, mode.name) for mode in VisualDiffAnalysisMode],
        default=VisualDiffAnalysisMode.STANDARD.value,
        help_text="Analysis mode: standard, regression, or feature_change"
    )
    
    # NEW: Feature context (JSON field for feature_change mode)
    feature_context = models.JSONField(
        null=True,
        blank=True,
        help_text="Feature change context: change_description and minio_object_keys"
    )
    # Example structure:
    # {
    #     "change_description": "Header redesign with new color scheme",
    #     "minio_object_keys": [
    #         "reference/abc123/mockup1.png",
    #         "reference/abc123/mockup2.png"
    #     ]
    # }
    
    class Meta:
        ordering = ['-analyzed_at']
        indexes = [
            models.Index(fields=['jenkins_url']),
            models.Index(fields=['analyzed_at']),
            models.Index(fields=['analysis_mode']),
        ]
    
    def get_analysis_mode_display_name(self) -> str:
        """Get human-readable analysis mode name."""
        mode_names = {
            'standard': 'Standard Analysis',
            'regression': 'Regression Testing',
            'feature_change': 'Feature Change'
        }
        return mode_names.get(self.analysis_mode, self.analysis_mode)
    
    def get_feature_context(self) -> Optional['FeatureChangeContext']:
        """
        Get FeatureChangeContext from stored JSON.
        
        Returns:
            FeatureChangeContext if feature_context exists, None otherwise
        """
        if self.feature_context:
            from qm_app.services.visual_diff.data_model import FeatureChangeContext
            return FeatureChangeContext.from_db_dict(self.feature_context)
        return None
    
    def get_reference_image_urls(self, storage_service=None) -> List[str]:
        """
        Get presigned URLs for reference images.
        
        Args:
            storage_service: MinIOStorageService instance (optional, creates one if not provided)
            
        Returns:
            List of presigned URLs for reference images
        """
        feature_ctx = self.get_feature_context()
        if not feature_ctx or not feature_ctx.minio_object_keys:
            return []
        
        if storage_service is None:
            from qm_app.services.image_convert_service import MinIOStorageService
            storage_service = MinIOStorageService(
                bucket_name='visual-diff-reference'
            )
        
        return feature_ctx.get_presigned_urls(storage_service)
```

### 2.3 Database Migration

```bash
# dev mode
python manage.py makemigrations qm_app
python manage.py migrate --run-syncdb

# prod mode
# docker compose exec web python manage.py makemigrations qm_app
docker compose exec web python manage.py migrate --run-syncdb
```

---

### 2.4 Report Save/Load Utilities

> **Design Note**: This section extends the existing `db_utils.py` to avoid code duplication. 
> Database operations are centralized in `db_utils.py`, while `VisualDiffReportService` 
> provides a higher-level service interface that calls these utility functions.

### 2.4.1 Update db_utils.py

**File**: `qm_app/services/visual_diff/db_utils.py`

Extend existing `save_analysis_report_to_db` function to support `analysis_mode` and `feature_context`:

```python
def save_analysis_report_to_db(
    jenkins_url: str,
    statistics: GroupedStatistics,
    vision_model: str = "qwen/qwen3-vl-8b-instruct",
    analysis_mode: str = "standard",  # NEW PARAMETER
    feature_context: Optional[dict] = None  # NEW PARAMETER
) -> Optional[int]:
    """
    Save analysis report summary to database.

    Args:
        jenkins_url: Jenkins URL that was analyzed
        statistics: GroupedStatistics from analysis
        vision_model: Vision model used
        analysis_mode: Analysis mode ('standard', 'regression', 'feature_change')
        feature_context: Feature context dict for feature_change mode
            {
                'change_description': str,
                'minio_object_keys': List[str]
            }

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
            analysis_mode=analysis_mode,  # NEW FIELD
            feature_context=feature_context,  # NEW FIELD
        )

        logger.info(
            f"Created analysis report {report.id} for {jenkins_url}: "
            f"{statistics.total_tests} tests, {statistics.failed_tests} failed, "
            f"mode={analysis_mode}"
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
```

Update existing `get_report_with_details` function to include `analysis_mode` and `feature_context`:

```python
def get_report_with_details(
    report_id: int,
    generate_presigned_urls: bool = True,
    presigned_url_expiry: int = 3600,
    include_feature_context_urls: bool = True  # NEW PARAMETER
) -> Optional[Dict]:
    """
    Get analysis report with all test analyses and image data.
    Optionally generates MinIO presigned URLs for images.

    Args:
        report_id: Report ID to retrieve
        generate_presigned_urls: Whether to generate MinIO presigned URLs
        presigned_url_expiry: Presigned URL expiry time in seconds (default 1 hour)
        include_feature_context_urls: Whether to generate presigned URLs for feature context images

    Returns:
        Dictionary with report data, test analyses, and images, or None if not found
    """
    from django.db import connection

    try:
        from qm_app.models.visual_diff_models import (
            VisualDiffAnalysisReport,
            VisualDiffTestAnalysis,
            VisualDiffImage
        )

        # Query report with prefetched test analyses and images
        report = (
            VisualDiffAnalysisReport.objects
            .prefetch_related('test_analyses__images')
            .filter(id=report_id)
            .first()
        )

        if not report:
            logger.warning(f"Report {report_id} not found")
            return None

        # Build report dictionary with NEW analysis_mode and feature_context fields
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
            'analyzed_at': report.analyzed_at.isoformat(),
            'analysis_mode': getattr(report, 'analysis_mode', 'standard'),  # NEW
            'analysis_mode_display': _get_analysis_mode_display(
                getattr(report, 'analysis_mode', 'standard')
            ),  # NEW
            'feature_context': None,  # NEW
            'test_analyses': []
        }

        # Generate presigned URLs if requested
        presigned_url_func = None
        if generate_presigned_urls:
            try:
                from qm_app.services.minio_service import generate_presigned_url
                presigned_url_func = lambda key: generate_presigned_url(key, expiry=presigned_url_expiry)
            except ImportError:
                logger.warning("MinIO service not available, skipping presigned URL generation")

        # NEW: Handle feature_context with presigned URLs
        if hasattr(report, 'feature_context') and report.feature_context:
            feature_ctx = report.feature_context
            feature_context_data = {
                'change_description': feature_ctx.get('change_description', ''),
                'minio_object_keys': feature_ctx.get('minio_object_keys', []),
            }
            
            # Generate presigned URLs for reference images
            if include_feature_context_urls and presigned_url_func:
                reference_urls = []
                for key in feature_ctx.get('minio_object_keys', []):
                    url = presigned_url_func(key)
                    if url:
                        reference_urls.append(url)
                feature_context_data['reference_image_urls'] = reference_urls
            
            report_data['feature_context'] = feature_context_data

        # ... rest of existing implementation for test_analyses ...
        # (unchanged from existing code)

        return report_data

    except Exception as e:
        logger.error(f"Failed to retrieve report {report_id}: {e}", exc_info=True)
        return None
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")


def _get_analysis_mode_display(mode: str) -> str:
    """Get human-readable display name for analysis mode."""
    mode_names = {
        'standard': 'Standard Analysis',
        'regression': 'Regression Testing',
        'feature_change': 'Feature Change'
    }
    return mode_names.get(mode, mode)
```

Update existing `get_reports_list` function to support `analysis_mode_filter`:

```python
def get_reports_list(
    jenkins_url_filter: Optional[str] = None,
    analysis_mode_filter: Optional[str] = None,  # NEW PARAMETER
    days_limit: int = 7
):
    """
    Get list of analysis reports with intelligent filtering.

    Rules:
    1. Only fetch reports from last N days (default 7)
    2. For same jenkins_url + vision_model combination, only return the latest report
    3. Apply optional jenkins_url filter (case-insensitive partial match)
    4. Apply optional analysis_mode filter

    Args:
        jenkins_url_filter: Optional partial match filter for jenkins_url
        analysis_mode_filter: Optional exact match filter for analysis_mode
        days_limit: Number of days to look back (default 7)

    Returns:
        QuerySet of VisualDiffAnalysisReport objects, ordered by analyzed_at desc
    """
    from django.db import connection
    from django.utils import timezone
    from datetime import timedelta
    from django.db.models import Max

    try:
        from qm_app.models.visual_diff_models import VisualDiffAnalysisReport

        # Calculate cutoff date (last N days)
        cutoff_date = timezone.now() - timedelta(days=days_limit)

        # Base query: reports within date range
        queryset = VisualDiffAnalysisReport.objects.filter(
            analyzed_at__gte=cutoff_date
        )

        # Apply jenkins_url filter if provided
        if jenkins_url_filter:
            queryset = queryset.filter(jenkins_url__icontains=jenkins_url_filter)

        # NEW: Apply analysis_mode filter if provided
        if analysis_mode_filter:
            queryset = queryset.filter(analysis_mode=analysis_mode_filter)

        # ... rest of existing implementation (deduplication logic) ...

        return queryset

    except Exception as e:
        logger.error(f"Failed to fetch reports list: {e}", exc_info=True)
        from qm_app.models.visual_diff_models import VisualDiffAnalysisReport
        return VisualDiffAnalysisReport.objects.none()
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")
```

### 2.4.2 VisualDiffReportService (Service Layer)

**File**: `qm_app/services/visual_diff/report_service.py`

The `VisualDiffReportService` is a thin service layer that calls `db_utils.py` functions. 
It provides a higher-level interface for views and handles business logic like converting 
`AnalysisRequest` to the parameters expected by `db_utils.py`.

```python
from typing import Optional, Dict, Any, List
from qm_app.services.visual_diff.data_model import AnalysisRequest, FeatureChangeContext, GroupedStatistics
from qm_app.services.visual_diff import db_utils
from qm_app.services.image_convert_service import MinIOStorageService
from qm_app.utils.logger import visual_diff_logger as logger


class VisualDiffReportService:
    """
    Service for managing visual diff analysis reports.
    
    This service provides a higher-level interface for views and tasks,
    internally calling db_utils.py functions for all database operations.
    
    Usage:
        service = VisualDiffReportService()
        
        # Save a new report
        report_id = service.save_report(request, statistics)
        
        # Get report with images
        report_data = service.get_report_with_images(report_id)
        
        # List reports
        reports = service.get_reports_list(page=1, analysis_mode_filter='regression')
    """
    
    def __init__(self, storage_service: Optional[MinIOStorageService] = None):
        """
        Initialize report service.
        
        Args:
            storage_service: Optional MinIO storage service for reference images
        """
        self.storage_service = storage_service or MinIOStorageService(
            bucket_name='visual-diff-reference'
        )
    
    def save_report(
        self,
        request: AnalysisRequest,
        statistics: GroupedStatistics
    ) -> Optional[int]:
        """
        Save analysis report to database with mode and feature context.
        
        Converts AnalysisRequest to parameters and calls db_utils.save_analysis_report_to_db().
        
        Args:
            request: AnalysisRequest with mode and feature context
            statistics: GroupedStatistics from analysis
            
        Returns:
            Report ID if saved successfully, None otherwise
        """
        # Convert feature_context to db-storable dict
        feature_context_dict = None
        if request.feature_context:
            feature_context_dict = request.feature_context.to_db_dict()
        
        # Call db_utils function
        report_id = db_utils.save_analysis_report_to_db(
            jenkins_url=request.jenkins_url,
            statistics=statistics,
            vision_model=request.vision_model,
            analysis_mode=request.analysis_mode.value,
            feature_context=feature_context_dict
        )
        
        if report_id:
            logger.info(
                f"Saved report {report_id}: mode={request.analysis_mode.value}, "
                f"has_feature_context={request.feature_context is not None}"
            )
        
        return report_id
    
    def get_report_with_images(
        self,
        report_id: int,
        presigned_url_expiry: int = 3600
    ) -> Optional[Dict[str, Any]]:
        """
        Get report data with regenerated presigned URLs for all images.
        
        Calls db_utils.get_report_with_details() with feature context URL generation.
        
        Args:
            report_id: Report ID
            presigned_url_expiry: Expiry time for presigned URLs in seconds
            
        Returns:
            Dict with report data and all image URLs, None if not found
        """
        return db_utils.get_report_with_details(
            report_id=report_id,
            generate_presigned_urls=True,
            presigned_url_expiry=presigned_url_expiry,
            include_feature_context_urls=True
        )
    
    def get_reports_list(
        self,
        page: int = 1,
        page_size: int = 20,
        jenkins_url_filter: Optional[str] = None,
        analysis_mode_filter: Optional[str] = None,
        days_limit: int = 7
    ) -> Dict[str, Any]:
        """
        Get paginated list of reports with optional filtering.
        
        Calls db_utils.get_reports_list() and applies pagination.
        
        Args:
            page: Page number (1-indexed)
            page_size: Number of items per page
            jenkins_url_filter: Filter by Jenkins URL (partial match)
            analysis_mode_filter: Filter by analysis mode
            days_limit: Number of days to look back
            
        Returns:
            Dict with reports list, pagination info
        """
        # Get queryset from db_utils
        queryset = db_utils.get_reports_list(
            jenkins_url_filter=jenkins_url_filter,
            analysis_mode_filter=analysis_mode_filter,
            days_limit=days_limit
        )
        
        # Apply pagination
        total = queryset.count()
        total_pages = (total + page_size - 1) // page_size
        
        start = (page - 1) * page_size
        end = start + page_size
        reports = queryset[start:end]
        
        return {
            'reports': [
                {
                    'id': r.id,
                    'jenkins_url': r.jenkins_url,
                    'vision_model': r.vision_model,
                    'analyzed_at': r.analyzed_at.isoformat(),
                    'total_tests': r.total_tests,
                    'passed_tests': r.passed_tests,
                    'failed_tests': r.failed_tests,
                    'needs_review_tests': getattr(r, 'needs_review_tests', 0),
                    'analysis_mode': getattr(r, 'analysis_mode', 'standard'),
                    'analysis_mode_display': db_utils._get_analysis_mode_display(
                        getattr(r, 'analysis_mode', 'standard')
                    ),
                    'has_feature_context': bool(getattr(r, 'feature_context', None))
                }
                for r in reports
            ],
            'page': page,
            'page_size': page_size,
            'total': total,
            'total_pages': total_pages
        }
    
    def batch_save_test_analyses(
        self,
        analysis_results: List,
        report_id: int
    ) -> int:
        """
        Batch save test analysis results to a report.
        
        Args:
            analysis_results: List of AnalysisResult objects
            report_id: Parent report ID
            
        Returns:
            Number of successfully saved results
        """
        return db_utils.batch_save_analysis_results(analysis_results, report_id)
```

### 2.4.3 View Updates

**File**: `qm_app/views/visual_diff_views.py`

Views should call `VisualDiffReportService` methods, which internally use `db_utils.py`:

```python
from qm_app.services.visual_diff.report_service import VisualDiffReportService


def get_analysis_reports(request):
    """Get paginated list of analysis reports."""
    service = VisualDiffReportService()
    
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    jenkins_url_filter = request.GET.get('jenkins_url')
    analysis_mode_filter = request.GET.get('analysis_mode')
    
    result = service.get_reports_list(
        page=page,
        page_size=page_size,
        jenkins_url_filter=jenkins_url_filter,
        analysis_mode_filter=analysis_mode_filter
    )
    
    return JsonResponse(result)


def get_analysis_report_detail(request, report_id):
    """Get detailed report with all images and presigned URLs."""
    service = VisualDiffReportService()
    
    report_data = service.get_report_with_images(report_id)
    
    if report_data is None:
        return JsonResponse({'error': 'Report not found'}, status=404)
    
    return JsonResponse(report_data)
```



## 3. Reference Image Service

### 3.1 Service Implementation

**File**: `qm_app/services/visual_diff/reference_image_service.py` (NEW)

```python
"""
Reference Image Upload Service for Feature Change Mode.

This service handles uploading reference images (mockups, design specs)
to MinIO storage for use in feature change analysis.
"""

import uuid
import base64
from typing import Optional, Tuple, List
from dataclasses import dataclass
from django.conf import settings

from qm_app.services.image_convert_service import MinIOStorageService
from qm_app.utils.logger import visual_diff_logger as logger


@dataclass
class UploadResult:
    """Result of a reference image upload."""
    success: bool
    object_key: Optional[str] = None
    presigned_url: Optional[str] = None
    data_uri: Optional[str] = None
    error: Optional[str] = None


class ReferenceImageService:
    """
    Service for managing reference images in feature change mode.
    
    Reference images are uploaded to a dedicated MinIO bucket with
    longer TTL (30 days default) since they may be referenced by
    multiple analyses.
    
    Example:
        service = ReferenceImageService()
        
        # Upload from base64 data URI
        result = service.upload_from_data_uri(
            data_uri="data:image/png;base64,iVBORw0...",
            filename="mockup.png",
            session_id="abc123"
        )
        
        # Upload from file bytes
        result = service.upload_from_bytes(
            file_data=image_bytes,
            filename="design_spec.png",
            content_type="image/png",
            session_id="abc123"
        )
    """
    
    def __init__(
        self,
        bucket_name: Optional[str] = None,
        ttl_days: Optional[int] = None
    ):
        """
        Initialize reference image service.
        
        Args:
            bucket_name: MinIO bucket for reference images
            ttl_days: Days to retain reference images
        """
        self.bucket_name = bucket_name or getattr(
            settings, 'MINIO_REFERENCE_IMAGES_BUCKET', 'visual-diff-reference'
        )
        self.ttl_days = ttl_days or getattr(
            settings, 'MINIO_REFERENCE_IMAGES_TTL_DAYS', 30
        )
        
        self.storage_service = MinIOStorageService(
            bucket_name=self.bucket_name,
            ttl_days=self.ttl_days
        )
    
    def upload_from_data_uri(
        self,
        data_uri: str,
        filename: str,
        session_id: str
    ) -> UploadResult:
        """
        Upload a reference image from a data URI.
        
        Args:
            data_uri: Base64 data URI (data:image/png;base64,...)
            filename: Original filename
            session_id: Unique session/analysis ID for grouping
            
        Returns:
            UploadResult with presigned URL or error
        """
        try:
            # Parse data URI
            file_data, content_type = self._parse_data_uri(data_uri)
            
            return self.upload_from_bytes(
                file_data=file_data,
                filename=filename,
                content_type=content_type,
                session_id=session_id
            )
            
        except ValueError as e:
            logger.error(f"Invalid data URI: {e}")
            return UploadResult(success=False, error=str(e))
        except Exception as e:
            logger.error(f"Failed to upload from data URI: {e}")
            return UploadResult(success=False, error=str(e))
    
    def upload_from_bytes(
        self,
        file_data: bytes,
        filename: str,
        content_type: str,
        session_id: str
    ) -> UploadResult:
        """
        Upload a reference image from raw bytes.
        
        Args:
            file_data: Raw image bytes
            filename: Original filename
            content_type: MIME type
            session_id: Unique session/analysis ID
            
        Returns:
            UploadResult with presigned URL and data URI
        """
        try:
            # Build object key: reference/{session_id}/{uuid}_{filename}
            unique_id = str(uuid.uuid4())[:8]
            safe_filename = MinIOStorageService.sanitize_path_component(filename)
            object_key = MinIOStorageService.build_object_key(
                'reference',
                session_id,
                f"{unique_id}_{safe_filename}"
            )
            
            # Upload to MinIO
            self.storage_service.save_file(
                object_key=object_key,
                file_data=file_data,
                content_type=content_type,
                metadata={
                    'session_id': session_id,
                    'original_filename': filename
                }
            )
            
            # Generate presigned URL
            presigned_url = self.storage_service.get_presigned_url(
                object_key, expiry_hours=24 * self.ttl_days
            )
            
            # Generate data URI for vision API
            encoded = base64.b64encode(file_data).decode('utf-8')
            data_uri = f"data:{content_type};base64,{encoded}"
            
            logger.info(f"Uploaded reference image: {object_key}")
            
            return UploadResult(
                success=True,
                object_key=object_key,
                presigned_url=presigned_url,
                data_uri=data_uri
            )
            
        except Exception as e:
            logger.error(f"Failed to upload reference image: {e}")
            return UploadResult(success=False, error=str(e))
    
    def upload_multiple(
        self,
        files: List[Tuple[bytes, str, str]],
        session_id: str
    ) -> List[UploadResult]:
        """
        Upload multiple reference images.
        
        Args:
            files: List of (file_data, filename, content_type) tuples
            session_id: Unique session ID
            
        Returns:
            List of UploadResults
        """
        results = []
        for file_data, filename, content_type in files:
            result = self.upload_from_bytes(
                file_data=file_data,
                filename=filename,
                content_type=content_type,
                session_id=session_id
            )
            results.append(result)
        return results
    
    def delete_session_images(self, session_id: str) -> int:
        """
        Delete all reference images for a session.
        
        Args:
            session_id: Session ID to clean up
            
        Returns:
            Number of files deleted
        """
        prefix = f"reference/{session_id}/"
        return self.storage_service.delete_by_prefix(prefix)
    
    def _parse_data_uri(self, data_uri: str) -> Tuple[bytes, str]:
        """
        Parse a data URI into bytes and content type.
        
        Args:
            data_uri: Data URI string
            
        Returns:
            Tuple of (bytes, content_type)
            
        Raises:
            ValueError: If data URI is malformed
        """
        if not data_uri.startswith('data:'):
            raise ValueError("Invalid data URI: must start with 'data:'")
        
        # Format: data:[<mediatype>][;base64],<data>
        header, encoded = data_uri.split(',', 1)
        
        # Extract content type
        parts = header[5:].split(';')  # Remove 'data:' prefix
        content_type = parts[0] or 'application/octet-stream'
        
        # Check for base64 encoding
        is_base64 = 'base64' in parts
        
        if is_base64:
            file_data = base64.b64decode(encoded)
        else:
            file_data = encoded.encode('utf-8')
        
        return file_data, content_type
```

---

## 4. Enhanced Image Processor Helper

> **Design Note**: This section describes updates to the existing helper functions to support 
> analysis modes. The key insight is that we should **reuse existing functions** 
> (`prepare_image_prompt_v2`, `create_regression_context`, `create_feature_change_context`) 
> rather than creating new ones with duplicate functionality.

### 4.1 Function Comparison and Design Decision

The following table compares existing functions with the proposed additions:

| Function | Status | Purpose |
|----------|--------|---------|
| `load_prompts()` | **Existing** | Legacy prompt loading (returns 3 template strings) |
| `prepare_image_prompt()` | **Existing** | Legacy prompt preparation with template selection |
| `load_prompts_v2()` | **Existing** | Jinja2 prompt loading with dynamic context |
| `prepare_image_prompt_v2()` | **Existing** | Jinja2 prompt preparation with full context |
| `create_regression_context()` | **Existing** | Creates dynamic context for regression mode |
| `create_feature_change_context()` | **Existing** | Creates dynamic context for feature change mode |
| `get_template_config()` | **NEW** | Loads template config from `ConfigurationService` |

**Key Decision**: Instead of adding a new `load_prompts_with_mode()` function, we will:
1. Add `get_template_config()` to centralize configuration loading
2. Use existing `prepare_image_prompt_v2()` with existing context builders
3. Update `image_processor.py` to use these existing functions

### 4.2 New: get_template_config Function

**File**: `qm_app/services/visual_diff/image_analyzer/image_processor_helper.py`

Add this new function to centralize template configuration loading:

```python
def get_template_config() -> dict:
    """
    Get template configuration from visual_model.yaml using ConfigurationService.
    
    Returns:
        Dict with use_jinja_template, template_file, template_name
        
    Example:
        config = get_template_config()
        if config['use_jinja_template']:
            # Use Jinja2 template
            template_file = config['template_file']
            template_name = config['template_name']
    """
    from qm_app.services.configuration_service.configuration_service import ConfigurationService
    
    config_service = ConfigurationService()
    
    # Load template configuration from visual_model.yaml
    return {
        'use_jinja_template': config_service.get_value(
            'visual_model', 'template.use_jinja_template', default=True
        ),
        'template_file': config_service.get_value(
            'visual_model', 'template.template_file', default='visual_diff_analysis_v2.yaml'
        ),
        'template_name': config_service.get_value(
            'visual_model', 'template.template_name', default='visual-diff-unified'
        ),
    }
```

### 4.3 Existing Functions to Reuse

The following functions already exist in `image_processor_helper.py` and should be reused:

```python
# Already exists - use this for preparing prompts with Jinja2
def prepare_image_prompt_v2(
    test_id: str,
    scenario: str,
    image_model: ImageModel,
    dynamic_context: Optional[VisualDiffDynamicPromptContext] = None
) -> str:
    """
    Prepare a fully rendered prompt using the unified Jinja2 template.
    
    This is the PRIMARY function to use for prompt preparation in V2.
    """
    ...

# Already exists - use for regression mode
def create_regression_context(strict: bool = True) -> VisualDiffDynamicPromptContext:
    """Create context for regression testing mode."""
    ...

# Already exists - use for feature change mode  
def create_feature_change_context(
    change_description: str,
    reference_images: Optional[List[str]] = None
) -> VisualDiffDynamicPromptContext:
    """Create context for feature change validation mode."""
    ...
```

---

## 5. ImageProcessor Refactoring

> **Design Note**: This section describes how to refactor `image_processor.py` to use 
> the existing helper functions with analysis mode support.


### 5.1 Refactored ImageProcessor Class

**File**: `qm_app/services/visual_diff/image_analyzer/image_processor.py`

```python
"""
Visual Diff Analyzer - Image Processor (V2 REFACTORED)
AI-powered visual difference analysis with analysis mode support

Changes from V1:
- Uses prepare_image_prompt_v2 instead of legacy prepare_image_prompt
- Supports analysis modes: standard, regression, feature_change
- Uses ConfigurationService for template configuration
- Maintains backward compatibility with use_jinja_template toggle
"""

import time
import json
import asyncio
from typing import List, Optional
from dataclasses import dataclass

from django.conf import settings

from qm_app.services.visual_diff.data_model import (
    ImageModel,
    TestCase,
    TestGroup,
    ImageAnalysisResult,
    AnalysisResult,
    SeverityLevel,
    FeatureChangeContext,
)
from qm_app.services.vision_model_service import VisionAPIService
from qm_app.utils.logger import visual_diff_logger as logger

# Import helper functions
from .image_processor_helper import (
    # V2 functions (preferred)
    get_template_config,
    prepare_image_prompt_v2,
    create_regression_context,
    create_feature_change_context,
    # Legacy functions (fallback)
    load_prompts,
    prepare_image_prompt,
    # Common helpers
    parse_analysis_response,
    convert_to_image_analysis_result,
    aggregate_image_results,
    calculate_group_statistics,
)


class ImageProcessor:
    """
    AI-powered image processor for visual difference analysis with mode support.
    
    This class now supports three analysis modes:
    - standard: Normal visual diff with threshold tolerance
    - regression: Strict mode - all visible differences are potential failures
    - feature_change: Expected changes mode with reference images
    
    Example:
        # Standard analysis
        processor = ImageProcessor(vision_model='gpt-4-vision-preview')
        
        # Regression testing (strict)
        processor = ImageProcessor(
            vision_model='gpt-4-vision-preview',
            analysis_mode='regression'
        )
        
        # Feature change analysis
        feature_ctx = FeatureChangeContext(
            change_description='Header redesign with new logo',
            reference_image_urls=['data:image/png;base64,...']
        )
        processor = ImageProcessor(
            vision_model='gpt-4-vision-preview',
            analysis_mode='feature_change',
            feature_context=feature_ctx
        )
    """

    def __init__(
        self,
        api_key: str = None,
        vision_model: str = None,
        cache_ttl: int = 3600 * 24 * 7,  # 7 days
        concurrency_limit: int = 5,
        timeout: int = 60,
        max_retries: int = 3,
        cache_enabled: bool = True,
        use_mismatch_image: bool = False,
        # V2: New parameters for analysis mode
        analysis_mode: str = 'standard',
        feature_context: Optional[FeatureChangeContext] = None,
    ):
        """
        Initialize Image Processor with mode support.
        
        Args:
            api_key: OpenRouter API key (defaults to settings.OPENROUTER_API_KEY)
            vision_model: Vision model to use
            cache_ttl: Cache time-to-live in seconds
            concurrency_limit: Max concurrent API calls
            timeout: Request timeout in seconds
            max_retries: Max retry attempts
            cache_enabled: Enable caching
            use_mismatch_image: Include mismatch image in analysis
            analysis_mode: 'standard' | 'regression' | 'feature_change'
            feature_context: Context for feature_change mode
        """
        self.api_key = api_key or getattr(settings, "OPENROUTER_API_KEY", "")
        self.vision_model = vision_model
        self.cache_ttl = cache_ttl
        self.concurrency_limit = concurrency_limit
        self.cache_enabled = cache_enabled
        self.use_mismatch_image = use_mismatch_image
        
        # V2: Analysis mode configuration
        self.analysis_mode = analysis_mode
        self.feature_context = feature_context
        
        # Load template configuration
        self.template_config = get_template_config()
        self.use_jinja_templates = self.template_config.get('use_jinja_template', True)
        
        # Load legacy prompts only if Jinja2 is disabled
        if not self.use_jinja_templates:
            logger.info("Jinja2 templates disabled, loading legacy prompts")
            self.comparison_prompt, self.mismatch_prompt, self.comparison_with_mismatch_prompt = load_prompts()
        else:
            logger.info(f"Using Jinja2 templates with mode: {analysis_mode}")
        
        # Initialize VisionAPIService
        self.vision_api_service = VisionAPIService(
            api_key=self.api_key,
            model=self.vision_model,
            cache_ttl=self.cache_ttl,
            max_retries=max_retries,
            timeout=timeout
        )
        
        # Semaphore for concurrency control
        self._semaphore = asyncio.Semaphore(concurrency_limit)

    def _build_dynamic_context(self) -> Optional['VisualDiffDynamicPromptContext']:
        """
        Build dynamic context based on analysis mode.
        
        Returns:
            VisualDiffDynamicPromptContext for the current mode, or None for standard
        """
        if self.analysis_mode == 'regression':
            return create_regression_context(strict=True)
        elif self.analysis_mode == 'feature_change' and self.feature_context:
            return create_feature_change_context(
                change_description=self.feature_context.change_description,
                reference_images=self.feature_context.reference_image_urls
            )
        else:
            # Standard mode - no special context needed
            return None

    def _prepare_prompt(
        self,
        test_id: str,
        scenario: str,
        image_model: ImageModel
    ) -> str:
        """
        Prepare prompt using V2 or legacy method based on configuration.
        
        Args:
            test_id: Test case identifier
            scenario: Test scenario name
            image_model: Image model with image availability
            
        Returns:
            Rendered prompt string
        """
        if self.use_jinja_templates:
            # V2: Use Jinja2 templates with dynamic context
            dynamic_context = self._build_dynamic_context()
            return prepare_image_prompt_v2(
                test_id=test_id,
                scenario=scenario,
                image_model=image_model,
                dynamic_context=dynamic_context
            )
        else:
            # Legacy: Use old template selection logic
            # Determine analysis_mode for legacy (comparison vs mismatch)
            legacy_mode = 'comparison'  # Default to comparison for standard/regression
            return prepare_image_prompt(
                test_id, scenario, image_model, legacy_mode,
                self.comparison_prompt, self.mismatch_prompt,
                self.comparison_with_mismatch_prompt,
                use_mismatch_image=self.use_mismatch_image
            )

    def _prepare_images_list(self, image_model: ImageModel) -> List[str]:
        """
        Prepare images list for Vision API call.
        
        For feature_change mode, reference images are appended at the end.
        
        Args:
            image_model: Image model with image data URIs
            
        Returns:
            List of image data URIs for Vision API
        """
        images = []
        
        # Add test images based on configuration
        if self.use_mismatch_image:
            images = [
                image_model.baseline_data_uri,
                image_model.current_data_uri,
                image_model.mismatch_data_uri
            ]
        else:
            images = [
                image_model.baseline_data_uri,
                image_model.current_data_uri
            ]
        
        # Filter out None values
        images = [img for img in images if img]
        
        # For feature_change mode, append reference images
        if self.analysis_mode == 'feature_change' and self.feature_context:
            for ref_img in self.feature_context.reference_image_urls:
                if ref_img:
                    images.append(ref_img)
        
        return images

    async def _analyze_with_vision_service(
        self,
        test_id: str,
        scenario: str,
        image_model: ImageModel
    ) -> ImageAnalysisResult:
        """
        Analyze image using VisionAPIService with V2 prompt preparation.
        
        This method:
        1. Prepares prompt using V2 or legacy method based on config
        2. Builds images list (including reference images for feature mode)
        3. Calls VisionAPIService for API interaction
        4. Parses response into ImageAnalysisResult
        
        Args:
            test_id: Test case ID for context
            scenario: Test scenario for context
            image_model: Image model being analyzed
            
        Returns:
            ImageAnalysisResult object
        """
        start_time = time.time()
        
        # Prepare prompt using V2 or legacy method
        prompt = self._prepare_prompt(test_id, scenario, image_model)
        
        # Prepare images list (includes reference images for feature mode)
        images = self._prepare_images_list(image_model)
        
        try:
            # Call VisionAPIService
            logger.info(
                f"Analyzing {image_model.screenshot_name} "
                f"(mode={self.analysis_mode}, images={len(images)})"
            )
            response = await self.vision_api_service.analyze_images(
                prompt=prompt,
                images=images,
                temperature=0.0,
                max_tokens=5000,
                cache_enabled=self.cache_enabled
            )
            
            # Extract and parse response
            response_data = response.get('raw_response', {})
            parsed_response = parse_analysis_response(response_data)
            raw_response = json.dumps(response_data, indent=2)
            analysis_time = int((time.time() - start_time) * 1000)
            
            result = convert_to_image_analysis_result(
                image_model,
                parsed_response,
                raw_response,
                analysis_time,
                self.vision_model
            )
            
            logger.info(f"Successfully analyzed {image_model.screenshot_name}")
            return result
            
        except Exception as e:
            logger.error(f"Vision API failed for {image_model.screenshot_name}: {e}")
            analysis_time = int((time.time() - start_time) * 1000)
            return ImageAnalysisResult(
                image_model=image_model,
                differences=[],
                total_differences=0,
                severity=SeverityLevel.HIGH,
                test_likely_passed=None,
                vision_model=self.vision_model,
                vision_analysis_time=analysis_time,
                raw_response=str(e),
                error_message=f"Vision API failed: {str(e)}"
            )

    # ... rest of ImageProcessor methods remain unchanged ...
    # (process_image_model, process_test_case, process_batch, process_test_groups)
```

### 5.3 Updated Helper Exports

**File**: `qm_app/services/visual_diff/image_analyzer/image_processor_helper.py`

Ensure the new function is exported at the module level:

```python
# At the top of image_processor_helper.py, add to imports/exports:
__all__ = [
    # V2 functions
    'get_template_config',
    'load_prompts_v2',
    'prepare_image_prompt_v2',
    'create_regression_context',
    'create_feature_change_context',
    'create_custom_context',
    # Legacy functions
    'load_prompts',
    'prepare_image_prompt',
    'prepare_image_api_payload',
    # Common helpers
    'get_image_cache_key',
    'parse_analysis_response',
    'convert_to_image_analysis_result',
    'aggregate_image_results',
    'calculate_group_statistics',
]
```

---

## 6. API Endpoint for Reference Image Upload
[Reference] (./REFACTORING_IMAGE_PROCESSOR_V2_Views_Celery_Tests.md)

---

## 7. Updated Celery Task
[Reference] (./REFACTORING_IMAGE_PROCESSOR_V2_Views_Celery_Tests.md)

---

## 8. Testing
[Reference] (./REFACTORING_IMAGE_PROCESSOR_V2_Views_Celery_Tests.md)

---

## Summary

This backend design introduces:

1. **Configuration**: `use_jinja_template` setting (default: true) in config file
2. **Data Models**: Reuses `VisualDiffAnalysisMode` enum from `prompt_templates/models.py`, adds `FeatureChangeContext` and `AnalysisRequest` dataclasses
3. **Database Utilities**: Extended `db_utils.py` with `analysis_mode` and `feature_context` support (centralized DB operations to avoid duplication)
4. **Report Service Layer**: `VisualDiffReportService` as a thin service layer that calls `db_utils.py` functions
5. **Reference Image Service**: Upload/delete reference images via MinIO
6. **Enhanced Helper**: `load_prompts_with_mode()` function with Jinja2 integration
7. **API Endpoints**: Upload/delete reference images for feature_change mode
8. **Celery Task**: Updated to support analysis mode and feature context

**Architecture Pattern**:
- `db_utils.py`: All database operations (centralized, reusable)
- `VisualDiffReportService`: Higher-level service interface for views/tasks (calls db_utils.py)
- Views: Call service methods, not db_utils directly

See [Frontend Design](./REFACTORING_IMAGE_PROCESSOR_V2_FRONTEND.md) for UI changes.

