"""
Tests for VisualDiffReportService

Tests for managing visual diff analysis reports.
"""

import pytest
from unittest.mock import MagicMock, patch
from qm_app.services.visual_diff.report_service import VisualDiffReportService
from qm_app.services.visual_diff.data_model import (
    AnalysisRequest, FeatureChangeContext, GroupedStatistics
)
from qm_app.services.prompt_templates.models import VisualDiffAnalysisMode


class TestVisualDiffReportService:
    """Tests for VisualDiffReportService."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.visual_diff.report_service.MinIOStorageService'):
            return VisualDiffReportService()

    @pytest.fixture
    def sample_statistics(self):
        return GroupedStatistics(
            total_tests=10,
            failed_tests=2,
            passed_tests=8,
            total_differences=5,
            total_groups=1,
            category_counts={},
            severity_distribution={},
            group_stats=[]
        )

    @patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db')
    def test_save_report_calls_db_utils(self, mock_save, service, sample_statistics):
        """Test save_report delegates to db_utils."""
        mock_save.return_value = 123

        request = AnalysisRequest(
            jenkins_url="http://jenkins/job/test",
            analysis_mode=VisualDiffAnalysisMode.REGRESSION,
            vision_model="gpt-4-vision"
        )

        report_id = service.save_report(request, sample_statistics)

        assert report_id == 123
        mock_save.assert_called_once()
        call_kwargs = mock_save.call_args[1]
        assert call_kwargs['analysis_mode'] == 'regression'

    @patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db')
    def test_save_report_with_feature_context(self, mock_save, service, sample_statistics):
        """Test save_report converts feature_context to db dict."""
        mock_save.return_value = 456

        feature_ctx = FeatureChangeContext(
            change_description="New header",
            reference_image_urls=["data:image/png;base64,abc"],
            minio_object_keys=["ref/sess/img.png"]
        )
        request = AnalysisRequest(
            jenkins_url="http://jenkins/job/test",
            analysis_mode=VisualDiffAnalysisMode.FEATURE_CHANGE,
            vision_model="gpt-4",
            feature_context=feature_ctx
        )

        service.save_report(request, sample_statistics)

        call_kwargs = mock_save.call_args[1]
        # Should use to_db_dict which excludes data URIs
        assert 'reference_image_urls' not in call_kwargs['feature_context']
        assert call_kwargs['feature_context']['minio_object_keys'] == ["ref/sess/img.png"]

    @patch('qm_app.services.visual_diff.db_utils.get_report_with_details')
    def test_get_report_with_images(self, mock_get, service):
        """Test get_report_with_images calls db_utils with correct params."""
        mock_get.return_value = {'id': 1, 'test_analyses': []}

        result = service.get_report_with_images(1, presigned_url_expiry=7200)
        assert result is not None

        mock_get.assert_called_once_with(
            report_id=1,
            generate_presigned_urls=True,
            presigned_url_expiry=7200,
            include_feature_context_urls=True
        )

    @patch('qm_app.services.visual_diff.db_utils.get_reports_list')
    def test_get_reports_list_pagination(self, mock_list, service):
        """Test get_reports_list applies pagination."""
        mock_queryset = MagicMock()
        mock_queryset.count.return_value = 50
        mock_queryset.__getitem__ = lambda s, k: []
        mock_list.return_value = mock_queryset

        result = service.get_reports_list(page=2, page_size=10)

        assert result['page'] == 2
        assert result['page_size'] == 10
        assert result['total'] == 50
        assert result['total_pages'] == 5

    @patch('qm_app.services.visual_diff.db_utils.get_reports_list')
    def test_get_reports_list_with_mode_filter(self, mock_list, service):
        """Test get_reports_list passes analysis_mode_filter."""
        mock_queryset = MagicMock()
        mock_queryset.count.return_value = 0
        mock_queryset.__getitem__ = lambda s, k: []
        mock_list.return_value = mock_queryset

        service.get_reports_list(analysis_mode_filter='feature_change')

        mock_list.assert_called_once()
        call_kwargs = mock_list.call_args[1]
        assert call_kwargs['analysis_mode_filter'] == 'feature_change'
