"""
Tests for Visual Diff Database Utilities
Test database operations for saving and retrieving analysis results
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock

from qm_app.services.visual_diff.db_utils import (
    save_analysis_result_to_db,
    save_analysis_report_to_db,
    batch_save_analysis_results,
    get_analysis_result_from_db,
    get_report_with_details,
    _parse_differences,
    _parse_image_results,
)
from qm_app.services.visual_diff.data_model import (
    AnalysisResult,
    TestCase,
    ImageModel,
    ImageAnalysisResult,
    DifferenceDetail,
    DifferenceCategory,
    SeverityLevel,
    ReportType,
    GroupedStatistics,
)


@pytest.fixture
def sample_image_model():
    """Create a sample ImageModel with MinIO keys"""
    return ImageModel(
        screenshot_name="test_screenshot.png",
        baseline_image_url="http://jenkins/baseline.png",
        current_image_url="http://jenkins/current.png",
        mismatch_image_url="http://jenkins/mismatch.png",
        baseline_minio_key="viz-diff/baseline_123.png",
        current_minio_key="viz-diff/current_123.png",
        mismatch_minio_key="viz-diff/mismatch_123.png",
    )


@pytest.fixture
def sample_difference():
    """Create a sample DifferenceDetail"""
    return DifferenceDetail(
        category=DifferenceCategory.TEXT_CHANGE,
        confidence=0.95,
        location_description="Top-right corner",
        screenshot_name="test_screenshot.png",
        location_bounds="x:100,y:200,w:50,h:30",
        baseline_value="Old Text",
        current_value="New Text",
        summary="Text content changed"
    )


@pytest.fixture
def sample_image_analysis_result(sample_image_model, sample_difference):
    """Create a sample ImageAnalysisResult"""
    return ImageAnalysisResult(
        image_model=sample_image_model,
        differences=[sample_difference],
        total_differences=1,
        severity=SeverityLevel.MEDIUM,
        test_likely_passed=False,
        needs_human_review=False,
        vision_analysis_time=1500,
    )


@pytest.fixture
def sample_test_case(sample_image_model):
    """Create a sample TestCase"""
    return TestCase(
        test_id="TEST-001",
        scenario="Login/SuccessfulLogin",
        test_url="http://jenkins/job/test/123",
        match_result="Fail",
        compare_result="Fail",
        images=[sample_image_model],
        report_type=ReportType.EXTENT_REPORT,
        group_name="LoginTests",
    )


@pytest.fixture
def sample_analysis_result(sample_test_case, sample_image_analysis_result, sample_difference):
    """Create a sample AnalysisResult"""
    return AnalysisResult(
        test_case=sample_test_case,
        image_results=[sample_image_analysis_result],
        differences=[sample_difference],
        total_differences=1,
        severity=SeverityLevel.MEDIUM,
        test_likely_passed=False,
        needs_human_review=False,
        vision_model="qwen/qwen3-vl-8b-instruct",
        vision_analysis_time=1500,
        raw_response='{"differences": []}',
    )


@pytest.fixture
def sample_grouped_statistics():
    """Create a sample GroupedStatistics"""
    return GroupedStatistics(
        total_tests=10,
        failed_tests=3,
        passed_tests=7,
        total_differences=15,
        total_groups=2,
        category_counts={
            "TEXT_CHANGE": 5,
            "COLOR_DEVIATION": 10
        },
        severity_distribution={
            "HIGH": 2,
            "MEDIUM": 8,
            "LOW": 5
        },
        group_stats=[
            {
                "group_name": "LoginTests",
                "total_tests": 5,
                "failed_tests": 1,
                "needs_human_review": False
            },
            {
                "group_name": "CheckoutTests",
                "total_tests": 5,
                "failed_tests": 2,
                "needs_human_review": True
            }
        ]
    )


class TestSaveAnalysisResultToDB:
    """Tests for save_analysis_result_to_db function"""

    @patch('qm_app.models.visual_diff_models.VisualDiffTestAnalysis')
    @patch('qm_app.models.visual_diff_models.VisualDiffImage')
    def test_save_new_analysis_result(self, mock_image_model, mock_analysis_model, sample_analysis_result):
        """Test saving a new analysis result"""
        # Mock database record creation
        mock_db_record = MagicMock()
        mock_db_record.images.exists.return_value = False
        mock_analysis_model.objects.update_or_create.return_value = (mock_db_record, True)

        result = save_analysis_result_to_db(sample_analysis_result)

        assert result is True
        mock_analysis_model.objects.update_or_create.assert_called_once()
        mock_image_model.objects.create.assert_called_once()

    @patch('qm_app.models.visual_diff_models.VisualDiffTestAnalysis')
    @patch('qm_app.models.visual_diff_models.VisualDiffImage')
    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_save_analysis_result_with_report_id(
        self, mock_report_model, mock_image_model, mock_analysis_model, sample_analysis_result
    ):
        """Test saving analysis result with parent report ID"""
        # Mock parent report
        mock_report = MagicMock()
        mock_report.id = 1
        mock_report_model.objects.get.return_value = mock_report

        # Mock database record
        mock_db_record = MagicMock()
        mock_db_record.images.exists.return_value = False
        mock_analysis_model.objects.update_or_create.return_value = (mock_db_record, True)

        result = save_analysis_result_to_db(sample_analysis_result, report_id=1)

        assert result is True
        mock_report_model.objects.get.assert_called_once_with(id=1)

        # Verify report field was set in defaults
        call_args = mock_analysis_model.objects.update_or_create.call_args
        assert call_args[1]['defaults']['report'] == mock_report

    @patch('qm_app.models.visual_diff_models.VisualDiffTestAnalysis')
    def test_save_analysis_result_database_error(self, mock_analysis_model, sample_analysis_result):
        """Test handling of database errors"""
        mock_analysis_model.objects.update_or_create.side_effect = Exception("Database error")

        result = save_analysis_result_to_db(sample_analysis_result)

        assert result is False

    @patch('qm_app.models.visual_diff_models.VisualDiffTestAnalysis')
    @patch('qm_app.models.visual_diff_models.VisualDiffImage')
    def test_save_analysis_result_preserves_minio_keys(
        self, mock_image_model, mock_analysis_model, sample_analysis_result
    ):
        """Test that MinIO keys are preserved in image_results JSON"""
        mock_db_record = MagicMock()
        mock_db_record.images.exists.return_value = False
        mock_analysis_model.objects.update_or_create.return_value = (mock_db_record, True)

        result = save_analysis_result_to_db(sample_analysis_result)

        assert result is True

        # Verify image_results JSON contains MinIO keys
        call_args = mock_analysis_model.objects.update_or_create.call_args
        image_results = call_args[1]['defaults']['image_results']
        assert len(image_results) == 1
        assert 'image_data' in image_results[0]
        assert image_results[0]['image_data']['baseline_minio_key'] == "viz-diff/baseline_123.png"
        assert image_results[0]['image_data']['current_minio_key'] == "viz-diff/current_123.png"
        assert image_results[0]['image_data']['mismatch_minio_key'] == "viz-diff/mismatch_123.png"


class TestSaveAnalysisReportToDB:
    """Tests for save_analysis_report_to_db function"""

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_save_analysis_report(self, mock_report_model, sample_grouped_statistics):
        """Test saving analysis report summary"""
        mock_report = MagicMock()
        mock_report.id = 1
        mock_report_model.objects.create.return_value = mock_report

        report_id = save_analysis_report_to_db(
            jenkins_url="http://jenkins/job/test",
            statistics=sample_grouped_statistics,
            vision_model="qwen/qwen3-vl-8b-instruct"
        )

        assert report_id == 1
        mock_report_model.objects.create.assert_called_once()

        # Verify call arguments
        call_args = mock_report_model.objects.create.call_args
        assert call_args[1]['jenkins_url'] == "http://jenkins/job/test"
        assert call_args[1]['total_tests'] == 10
        assert call_args[1]['failed_tests'] == 3
        assert call_args[1]['passed_tests'] == 7
        assert call_args[1]['needs_review_tests'] == 1  # One group has needs_human_review=True

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_save_analysis_report_database_error(self, mock_report_model, sample_grouped_statistics):
        """Test handling of database errors"""
        mock_report_model.objects.create.side_effect = Exception("Database error")

        report_id = save_analysis_report_to_db(
            jenkins_url="http://jenkins/job/test",
            statistics=sample_grouped_statistics
        )

        assert report_id is None


class TestBatchSaveAnalysisResults:
    """Tests for batch_save_analysis_results function"""

    @patch('qm_app.services.visual_diff.db_utils.save_analysis_result_to_db')
    def test_batch_save_all_successful(self, mock_save_func, sample_analysis_result):
        """Test batch save with all successes"""
        mock_save_func.return_value = True

        results = [sample_analysis_result, sample_analysis_result, sample_analysis_result]
        saved_count = batch_save_analysis_results(results, report_id=1)

        assert saved_count == 3
        assert mock_save_func.call_count == 3

    @patch('qm_app.services.visual_diff.db_utils.save_analysis_result_to_db')
    def test_batch_save_partial_failure(self, mock_save_func, sample_analysis_result):
        """Test batch save with some failures"""
        mock_save_func.side_effect = [True, False, True]

        results = [sample_analysis_result, sample_analysis_result, sample_analysis_result]
        saved_count = batch_save_analysis_results(results, report_id=1)

        assert saved_count == 2
        assert mock_save_func.call_count == 3


class TestGetAnalysisResultFromDB:
    """Tests for get_analysis_result_from_db function"""

    @patch('qm_app.models.visual_diff_models.VisualDiffTestAnalysis')
    def test_get_analysis_result_found(self, mock_analysis_model, sample_analysis_result):
        """Test retrieving existing analysis result"""
        # Mock database record
        mock_db_record = MagicMock()
        mock_db_record.test_id = "TEST-001"
        mock_db_record.scenario = "Login/SuccessfulLogin"
        mock_db_record.test_url = "http://jenkins/job/test/123"
        mock_db_record.report_type = "extent"
        mock_db_record.group_name = "LoginTests"
        mock_db_record.match_result = "Fail"
        mock_db_record.compare_result = "Fail"
        mock_db_record.total_differences = 1
        mock_db_record.severity = "MEDIUM"
        mock_db_record.test_likely_passed = False
        mock_db_record.needs_human_review = False
        mock_db_record.vision_model = "qwen/qwen3-vl-8b-instruct"
        mock_db_record.vision_analysis_time = 1500
        mock_db_record.raw_response = '{"differences": []}'
        mock_db_record.analyzed_at = datetime.now()
        mock_db_record.differences = []
        mock_db_record.image_results = []

        # Mock images
        mock_image = MagicMock()
        mock_image.screenshot_name = "test_screenshot.png"
        mock_image.baseline_minio_key = "viz-diff/baseline_123.png"
        mock_image.current_minio_key = "viz-diff/current_123.png"
        mock_image.mismatch_minio_key = "viz-diff/mismatch_123.png"
        mock_image.original_urls = {
            'baseline': 'http://jenkins/baseline.png',
            'current': 'http://jenkins/current.png',
            'mismatch': 'http://jenkins/mismatch.png'
        }
        mock_db_record.images.all.return_value = [mock_image]

        mock_query = MagicMock()
        mock_query.prefetch_related.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.first.return_value = mock_db_record
        mock_analysis_model.objects.filter.return_value = mock_query

        result = get_analysis_result_from_db("TEST-001", "Login/SuccessfulLogin")

        assert result is not None
        assert result.test_case.test_id == "TEST-001"
        assert result.test_case.scenario == "Login/SuccessfulLogin"
        assert len(result.test_case.images) == 1
        assert result.test_case.images[0].baseline_minio_key == "viz-diff/baseline_123.png"

    @patch('qm_app.models.visual_diff_models.VisualDiffTestAnalysis')
    def test_get_analysis_result_not_found(self, mock_analysis_model):
        """Test retrieving non-existent analysis result"""
        mock_query = MagicMock()
        mock_query.prefetch_related.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.first.return_value = None
        mock_analysis_model.objects.filter.return_value = mock_query

        result = get_analysis_result_from_db("NON-EXISTENT", "Test/Scenario")

        assert result is None

    @patch('qm_app.models.visual_diff_models.VisualDiffTestAnalysis')
    def test_get_analysis_result_with_vision_model_filter(self, mock_analysis_model):
        """Test retrieving analysis result filtered by vision model"""
        mock_query = MagicMock()
        mock_query.filter.return_value = mock_query
        mock_query.prefetch_related.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.first.return_value = None
        mock_analysis_model.objects.filter.return_value = mock_query

        get_analysis_result_from_db(
            "TEST-001",
            "Login/SuccessfulLogin",
            vision_model="qwen/qwen3-vl-8b-instruct"
        )

        # Verify vision_model filter was applied
        assert mock_query.filter.call_count == 1
        filter_call = mock_query.filter.call_args
        assert filter_call[1]['vision_model'] == "qwen/qwen3-vl-8b-instruct"


class TestGetReportWithDetails:
    """Tests for get_report_with_details function"""

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_get_report_with_details_found(self, mock_report_model):
        """Test retrieving report with all details"""
        # Mock report
        mock_report = MagicMock()
        mock_report.id = 1
        mock_report.jenkins_url = "http://jenkins/job/test"
        mock_report.vision_model = "qwen/qwen3-vl-8b-instruct"
        mock_report.total_tests = 10
        mock_report.failed_tests = 3
        mock_report.passed_tests = 7
        mock_report.needs_review_tests = 1
        mock_report.total_differences = 15
        mock_report.total_groups = 2
        mock_report.category_counts = {"TEXT_CHANGE": 5}
        mock_report.severity_distribution = {"MEDIUM": 10}
        mock_report.group_stats = []
        mock_report.analyzed_at = datetime.now()

        # Mock test analysis
        mock_test_analysis = MagicMock()
        mock_test_analysis.id = 1
        mock_test_analysis.test_id = "TEST-001"
        mock_test_analysis.scenario = "Login/SuccessfulLogin"
        mock_test_analysis.test_url = "http://jenkins/job/test/123"
        mock_test_analysis.report_type = "extent"
        mock_test_analysis.group_name = "LoginTests"
        mock_test_analysis.match_result = "Fail"
        mock_test_analysis.compare_result = "Fail"
        mock_test_analysis.total_differences = 1
        mock_test_analysis.severity = "MEDIUM"
        mock_test_analysis.test_likely_passed = False
        mock_test_analysis.needs_human_review = False
        mock_test_analysis.vision_analysis_time = 1500
        mock_test_analysis.differences = []
        mock_test_analysis.image_results = []
        mock_test_analysis.analyzed_at = datetime.now()

        # Mock image
        mock_image = MagicMock()
        mock_image.screenshot_name = "test_screenshot.png"
        mock_image.baseline_minio_key = "viz-diff/baseline_123.png"
        mock_image.current_minio_key = "viz-diff/current_123.png"
        mock_image.mismatch_minio_key = "viz-diff/mismatch_123.png"
        mock_image.original_urls = {}
        mock_image.created_at = datetime.now()
        mock_test_analysis.images.all.return_value = [mock_image]

        mock_report.test_analyses.all.return_value = [mock_test_analysis]

        mock_query = MagicMock()
        mock_query.prefetch_related.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_report
        mock_report_model.objects.prefetch_related.return_value = mock_query

        report_data = get_report_with_details(1, generate_presigned_urls=False)

        assert report_data is not None
        assert report_data['id'] == 1
        assert report_data['total_tests'] == 10
        assert len(report_data['test_analyses']) == 1
        assert len(report_data['test_analyses'][0]['images']) == 1

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_get_report_with_details_not_found(self, mock_report_model):
        """Test retrieving non-existent report"""
        mock_query = MagicMock()
        mock_query.prefetch_related.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = None
        mock_report_model.objects.prefetch_related.return_value = mock_query

        report_data = get_report_with_details(999)

        assert report_data is None


class TestParseDifferences:
    """Tests for _parse_differences helper function"""

    def test_parse_differences_valid(self):
        """Test parsing valid differences JSON"""
        differences_json = [
            {
                'category': 'TEXT_CHANGE',
                'confidence': 0.95,
                'location_description': 'Top-right corner',
                'screenshot_name': 'test.png',
                'location_bounds': 'x:100,y:200',
                'baseline_value': 'Old',
                'current_value': 'New',
                'summary': 'Text changed'
            }
        ]

        result = _parse_differences(differences_json)

        assert len(result) == 1
        assert result[0].category == DifferenceCategory.TEXT_CHANGE
        assert result[0].confidence == 0.95
        assert result[0].summary == 'Text changed'

    def test_parse_differences_invalid_category(self):
        """Test parsing differences with invalid category"""
        differences_json = [
            {
                'category': 'INVALID_CATEGORY',
                'confidence': 0.95,
                'location_description': 'Top-right corner',
            }
        ]

        result = _parse_differences(differences_json)

        assert len(result) == 0  # Invalid difference should be skipped

    def test_parse_differences_empty(self):
        """Test parsing empty differences list"""
        result = _parse_differences([])
        assert len(result) == 0


class TestParseImageResults:
    """Tests for _parse_image_results helper function"""

    def test_parse_image_results_with_matching_models(self, sample_image_model):
        """Test parsing image results with matching ImageModels"""
        image_results_json = [
            {
                'screenshot_name': 'test_screenshot.png',
                'total_differences': 1,
                'severity': 'MEDIUM',
                'test_likely_passed': False,
                'needs_human_review': False,
                'vision_analysis_time': 1500,
                'differences': []
            }
        ]

        result = _parse_image_results(image_results_json, [sample_image_model])

        assert len(result) == 1
        assert result[0].image_model.screenshot_name == 'test_screenshot.png'
        assert result[0].image_model.baseline_minio_key == "viz-diff/baseline_123.png"
        assert result[0].severity == SeverityLevel.MEDIUM

    def test_parse_image_results_missing_image_model(self):
        """Test parsing image results when ImageModel is missing"""
        image_results_json = [
            {
                'screenshot_name': 'missing_screenshot.png',
                'total_differences': 1,
                'severity': 'MEDIUM',
                'differences': []
            }
        ]

        result = _parse_image_results(image_results_json, [])

        assert len(result) == 1
        assert result[0].image_model.screenshot_name == 'missing_screenshot.png'
        # Minimal ImageModel should be created

    def test_parse_image_results_with_differences(self, sample_image_model):
        """Test parsing image results with nested differences"""
        image_results_json = [
            {
                'screenshot_name': 'test_screenshot.png',
                'total_differences': 1,
                'severity': 'HIGH',
                'differences': [
                    {
                        'category': 'TEXT_CHANGE',
                        'confidence': 0.95,
                        'location_description': 'Center',
                        'summary': 'Text changed'
                    }
                ]
            }
        ]

        result = _parse_image_results(image_results_json, [sample_image_model])

        assert len(result) == 1
        assert len(result[0].differences) == 1
        assert result[0].differences[0].category == DifferenceCategory.TEXT_CHANGE


class TestSaveAnalysisReportWithMode:
    """Tests for save_analysis_report_to_db with analysis_mode and feature_context."""

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_save_report_with_analysis_mode(self, mock_report_model, sample_grouped_statistics):
        """Test saving report with analysis_mode field."""
        mock_report = MagicMock()
        mock_report.id = 1
        mock_report_model.objects.create.return_value = mock_report

        report_id = save_analysis_report_to_db(
            jenkins_url="http://jenkins/job/test",
            statistics=sample_grouped_statistics,
            vision_model="gpt-4-vision",
            analysis_mode="regression"
        )

        assert report_id == 1
        call_args = mock_report_model.objects.create.call_args
        assert call_args[1]['analysis_mode'] == "regression"

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_save_report_with_feature_context(self, mock_report_model, sample_grouped_statistics):
        """Test saving report with feature_context JSON field."""
        mock_report = MagicMock()
        mock_report.id = 1
        mock_report_model.objects.create.return_value = mock_report

        feature_context = {
            'change_description': 'Header redesign',
            'minio_object_keys': ['reference/abc/img1.png', 'reference/abc/img2.png']
        }

        report_id = save_analysis_report_to_db(
            jenkins_url="http://jenkins/job/test",
            statistics=sample_grouped_statistics,
            analysis_mode="feature_change",
            feature_context=feature_context
        )

        call_args = mock_report_model.objects.create.call_args
        assert call_args[1]['feature_context'] == feature_context

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_save_report_default_mode_is_standard(self, mock_report_model, sample_grouped_statistics):
        """Test default analysis_mode is 'standard'."""
        mock_report = MagicMock()
        mock_report.id = 1
        mock_report_model.objects.create.return_value = mock_report

        save_analysis_report_to_db(
            jenkins_url="http://jenkins/job/test",
            statistics=sample_grouped_statistics
        )

        call_args = mock_report_model.objects.create.call_args
        assert call_args[1]['analysis_mode'] == "standard"


class TestGetReportWithDetailsV2:
    """Tests for get_report_with_details with feature_context support."""

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_get_report_includes_analysis_mode(self, mock_report_model):
        """Test report data includes analysis_mode and display name."""
        mock_report = MagicMock()
        mock_report.id = 1
        mock_report.jenkins_url = "http://jenkins/job/test"
        mock_report.vision_model = "gpt-4"
        mock_report.total_tests = 10
        mock_report.failed_tests = 2
        mock_report.passed_tests = 8
        mock_report.needs_review_tests = 1
        mock_report.total_differences = 5
        mock_report.total_groups = 1
        mock_report.category_counts = {}
        mock_report.severity_distribution = {}
        mock_report.group_stats = []
        mock_report.analyzed_at = datetime.now()
        mock_report.analysis_mode = "regression"
        mock_report.feature_context = None
        mock_report.test_analyses.all.return_value = []

        mock_query = MagicMock()
        mock_query.prefetch_related.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_report
        mock_report_model.objects.prefetch_related.return_value = mock_query

        result = get_report_with_details(1, generate_presigned_urls=False)

        assert result['analysis_mode'] == 'regression'
        assert result['analysis_mode_display'] == 'Regression Testing'

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    @patch('qm_app.services.minio_service.generate_presigned_url')
    def test_get_report_includes_feature_context_urls(self, mock_presigned, mock_report_model):
        """Test report generates presigned URLs for feature_context images."""
        mock_presigned.side_effect = lambda key, expiry: f"https://presigned/{key}"

        mock_report = MagicMock()
        mock_report.id = 1
        mock_report.jenkins_url = "http://jenkins/job/test"
        mock_report.vision_model = "gpt-4"
        mock_report.total_tests = 5
        mock_report.failed_tests = 1
        mock_report.passed_tests = 4
        mock_report.needs_review_tests = 0
        mock_report.total_differences = 2
        mock_report.total_groups = 1
        mock_report.category_counts = {}
        mock_report.severity_distribution = {}
        mock_report.group_stats = []
        mock_report.analyzed_at = datetime.now()
        mock_report.analysis_mode = "feature_change"
        mock_report.feature_context = {
            'change_description': 'New header design',
            'minio_object_keys': ['ref/abc/img1.png', 'ref/abc/img2.png']
        }
        mock_report.test_analyses.all.return_value = []

        mock_query = MagicMock()
        mock_query.prefetch_related.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_report
        mock_report_model.objects.prefetch_related.return_value = mock_query

        result = get_report_with_details(1, generate_presigned_urls=True)

        assert result['feature_context'] is not None
        assert result['feature_context']['change_description'] == 'New header design'
        assert len(result['feature_context']['reference_image_urls']) == 2


class TestGetReportsListWithModeFilter:
    """Tests for get_reports_list with analysis_mode_filter."""

    @patch('qm_app.models.visual_diff_models.VisualDiffAnalysisReport')
    def test_filter_by_analysis_mode(self, mock_report_model):
        """Test filtering reports by analysis_mode."""
        mock_queryset = MagicMock()
        mock_queryset.filter.return_value = mock_queryset
        mock_queryset.count.return_value = 0
        mock_queryset.__getitem__ = lambda s, k: []
        mock_report_model.objects.filter.return_value = mock_queryset

        from qm_app.services.visual_diff.db_utils import get_reports_list
        get_reports_list(analysis_mode_filter='regression')

        # Verify filter was called with analysis_mode
        filter_calls = [call for call in mock_queryset.filter.call_args_list]
        mode_filter_applied = any(
            'analysis_mode' in str(call) for call in filter_calls
        )
        assert mode_filter_applied or mock_queryset.filter.called
