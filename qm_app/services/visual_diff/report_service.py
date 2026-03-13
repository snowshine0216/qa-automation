"""
Visual Diff Report Service

Service layer for managing visual diff analysis reports.
This service provides a higher-level interface for views and tasks,
internally calling db_utils.py functions for all database operations.
"""

from typing import Optional, Dict, Any, List
from qm_app.services.visual_diff.data_model import AnalysisRequest, GroupedStatistics
from qm_app.services.visual_diff import db_utils
from qm_app.services.storage import get_reference_image_storage
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService
from qm_app.utils.logger import app_logger as logger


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
            storage_service: Optional MinIO storage service for reference images (for testing)
        """
        self.storage_service = storage_service or get_reference_image_storage()

    def save_report(
        self,
        request: AnalysisRequest,
        statistics: GroupedStatistics,
        cost_metrics: Optional[dict] = None
    ) -> Optional[int]:
        """
        Save analysis report to database with mode, feature context, and cost metrics.

        Converts AnalysisRequest to parameters and calls db_utils.save_analysis_report_to_db().

        Args:
            request: AnalysisRequest with mode and feature context
            statistics: GroupedStatistics from analysis
            cost_metrics: Optional cost and usage metrics from analysis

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
            feature_context=feature_context_dict,
            cost_metrics=cost_metrics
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
a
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
                    'has_feature_context': bool(getattr(r, 'feature_context', None)),
                    'cost_metrics': getattr(r, 'cost_metrics', None),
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
        report_id: int,
        analysis_mode: str = "standard"
    ) -> int:
        """
        Batch save test analysis results to a report.

        Args:
            analysis_results: List of AnalysisResult objects
            report_id: Parent report ID
            analysis_mode: Analysis mode for filtering

        Returns:
            Number of successfully saved results
        """
        return db_utils.batch_save_analysis_results(analysis_results, report_id, analysis_mode)

    def get_aggregated_cost_stats(self, report_id: int) -> Optional[Dict[str, Any]]:
        """
        Get aggregated cost statistics for a report.

        Computes total costs across all test analyses in the report.
        Useful for cost dashboards and billing summaries.

        Args:
            report_id: Report ID

        Returns:
            Dict with aggregated cost metrics, or None if report not found
        """
        report_data = self.get_report_with_images(report_id)
        if not report_data:
            return None

        # Start with report-level metrics
        report_cost = report_data.get('cost_metrics', {}) or {}

        # If report-level cost exists, return it directly
        if report_cost:
            return {
                'report_level': report_cost,
                'test_count': len(report_data.get('test_analyses', [])),
                'total_prompt_tokens': report_cost.get('prompt_tokens', 0),
                'total_completion_tokens': report_cost.get('completion_tokens', 0),
                'total_tokens': report_cost.get('total_tokens', 0) or (
                    report_cost.get('prompt_tokens', 0) + report_cost.get('completion_tokens', 0)
                ),
                'total_cost_usd': report_cost.get('estimated_cost_usd', 0.0),
                'model_used': report_cost.get('model_used', ''),
            }

        # Otherwise, aggregate from test analyses
        total_prompt_tokens = 0
        total_completion_tokens = 0
        total_cost = 0.0
        total_response_time = 0
        model_used = ''

        test_analyses = report_data.get('test_analyses', [])
        for test in test_analyses:
            test_cost = test.get('cost_metrics', {}) or {}
            if test_cost:
                total_prompt_tokens += test_cost.get('prompt_tokens', 0)
                total_completion_tokens += test_cost.get('completion_tokens', 0)
                total_cost += test_cost.get('estimated_cost_usd', 0.0)
                total_response_time += test_cost.get('response_time_ms', 0)
                if not model_used:
                    model_used = test_cost.get('model_used', '')

        return {
            'report_level': None,  # Aggregated from tests
            'test_count': len(test_analyses),
            'total_prompt_tokens': total_prompt_tokens,
            'total_completion_tokens': total_completion_tokens,
            'total_tokens': total_prompt_tokens + total_completion_tokens,
            'total_response_time_ms': total_response_time,
            'total_cost_usd': round(total_cost, 8),
            'model_used': model_used,
        }
