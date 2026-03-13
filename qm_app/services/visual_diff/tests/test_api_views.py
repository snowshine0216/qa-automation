"""
API Tests for Visual Diff Analysis API Views

Tests all REST API endpoints according to REFACTORING_API.md:
- POST /visual-diff/api/analyze/
- GET /visual-diff/api/task-status/<task_id>/
- GET /visual-diff/api/reports/
- GET /visual-diff/api/reports/<report_id>/

Run tests:
    pytest qm_app/services/visual_diff/tests/test_api_views.py -v
"""

import pytest
pytestmark = pytest.mark.django_db  # Mark all tests in this module as using the database
from unittest.mock import Mock, patch, MagicMock
from django.test import RequestFactory
from django.urls import reverse
from rest_framework.test import APIClient
from celery.result import AsyncResult
import json
from datetime import datetime

from qm_app.views.visual_diff_views.api_views import (
    VisualDiffAnalysisAPIView,
    VisualDiffTaskStatusAPIView,
    VisualDiffReportListAPIView,
    VisualDiffReportDetailAPIView,
)
from qm_app.models.visual_diff_models import (
    VisualDiffAnalysisReport,
    VisualDiffTestAnalysis,
    VisualDiffImage,
)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def api_client():
    """DRF API client for making requests"""
    return APIClient()


@pytest.fixture
def request_factory():
    """Django request factory"""
    return RequestFactory()


@pytest.fixture
def sample_report():
    """Create a sample analysis report in database"""
    report = VisualDiffAnalysisReport.objects.create(
        jenkins_url="http://ci-master.labs.microstrategy.com/view/TEST/",
        vision_model="qwen/qwen3-vl-8b-instruct",
        total_tests=50,
        failed_tests=5,
        passed_tests=40,
        needs_review_tests=5,
        total_differences=15,
        total_groups=10,
        category_counts={"layout": 5, "content": 10},
        severity_distribution={"high": 2, "medium": 8, "low": 5},
        group_stats={"group1": {"tests": 25, "failures": 2}}
    )
    return report


@pytest.fixture
def sample_test_analysis(sample_report):
    """Create a sample test analysis linked to report"""
    test_analysis = VisualDiffTestAnalysis.objects.create(
        report=sample_report,
        test_id="test_001",
        scenario="login_flow",
        test_url="http://ci-master.labs.microstrategy.com/job/test/123/",
        report_type="visual-diff",
        group_name="authentication",
        match_result="failed",
        compare_result="mismatch",
        total_differences=3,
        severity="high",
        test_likely_passed=False,
        needs_human_review=True,
        vision_analysis_time=1.5,
        differences=[
            {
                "category": "layout",
                "confidence": 0.95,
                "location_description": "button position changed"
            }
        ],
        image_results=[]
    )
    return test_analysis


@pytest.fixture
def sample_image(sample_test_analysis):
    """Create a sample image record linked to test analysis"""
    image = VisualDiffImage.objects.create(
        test_analysis=sample_test_analysis,
        screenshot_name="login_page",
        baseline_minio_key="baseline/test_001/login_page.png",
        current_minio_key="current/test_001/login_page.png",
        mismatch_minio_key="mismatch/test_001/login_page.png",
        original_urls={
            "baseline": "http://jenkins/baseline.png",
            "current": "http://jenkins/current.png",
            "mismatch": "http://jenkins/mismatch.png"
        }
    )
    return image


# ============================================================================
# Test VisualDiffAnalysisAPIView (POST /api/analyze/)
# ============================================================================

class TestVisualDiffAnalysisAPIView:
    """Test suite for analysis endpoint"""

    def test_start_analysis_success(self, api_client):
        """Test successful analysis start"""
        with patch('qm_app.views.visual_diff_views.api_views.visual_diff_analysis_task') as mock_task:
            # Mock Celery task
            mock_result = Mock()
            mock_result.id = 'task-123-abc'
            mock_task.delay.return_value = mock_result

            # Make request
            response = api_client.post(
                '/visual-diff/api/analyze/',
                data={
                    'jenkins_url': 'http://ci-master.labs.microstrategy.com/view/TEST/',
                    'username': 'testuser',
                    'api_token': 'testtoken',
                    'max_jobs': 10,
                    'cache_enabled': True,
                    'vision_model': 'qwen/qwen3-vl-8b-instruct'
                },
                format='json'
            )

            # Assertions
            assert response.status_code == 202
            assert response.data['status'] == 'started'
            assert response.data['task_id'] == 'task-123-abc'
            assert 'message' in response.data

            # Verify task was called
            mock_task.delay.assert_called_once_with(
                jenkins_url='http://ci-master.labs.microstrategy.com/view/TEST/',
                username='testuser',
                api_token='testtoken',
                max_jobs=10,
                cache_enabled=True,
                vision_model='qwen/qwen3-vl-8b-instruct'
            )

    def test_start_analysis_minimal_params(self, api_client):
        """Test analysis with minimal required parameters"""
        with patch('qm_app.views.visual_diff_views.api_views.visual_diff_analysis_task') as mock_task:
            mock_result = Mock()
            mock_result.id = 'task-456-def'
            mock_task.delay.return_value = mock_result

            response = api_client.post(
                '/visual-diff/api/analyze/',
                data={
                    'jenkins_url': 'http://ci-master.labs.microstrategy.com/view/TEST/',
                },
                format='json'
            )

            assert response.status_code == 202
            assert response.data['task_id'] == 'task-456-def'

    def test_start_analysis_invalid_url_scheme(self, api_client):
        """Test validation failure for invalid URL scheme"""
        response = api_client.post(
            '/visual-diff/api/analyze/',
            data={
                'jenkins_url': 'ftp://invalid.com/view/TEST/',
            },
            format='json'
        )

        assert response.status_code == 400
        assert 'error' in response.data
        assert 'jenkins_url' in response.data['details']

    def test_start_analysis_domain_not_whitelisted(self, api_client):
        """Test validation failure for non-whitelisted domain"""
        response = api_client.post(
            '/visual-diff/api/analyze/',
            data={
                'jenkins_url': 'http://malicious.com/view/TEST/',
            },
            format='json'
        )

        assert response.status_code == 400
        assert 'error' in response.data
        assert 'jenkins_url' in response.data['details']

    def test_start_analysis_invalid_max_jobs(self, api_client):
        """Test validation failure for invalid max_jobs"""
        response = api_client.post(
            '/visual-diff/api/analyze/',
            data={
                'jenkins_url': 'http://ci-master.labs.microstrategy.com/view/TEST/',
                'max_jobs': 150,  # Exceeds max of 100
            },
            format='json'
        )

        assert response.status_code == 400
        assert 'error' in response.data
        assert 'max_jobs' in response.data['details']

    def test_start_analysis_missing_required_field(self, api_client):
        """Test validation failure when required field is missing"""
        response = api_client.post(
            '/visual-diff/api/analyze/',
            data={
                'username': 'testuser',
            },
            format='json'
        )

        assert response.status_code == 400
        assert 'error' in response.data
        assert 'jenkins_url' in response.data['details']

    def test_start_analysis_task_exception(self, api_client):
        """Test error handling when task creation fails"""
        with patch('qm_app.views.visual_diff_views.api_views.visual_diff_analysis_task') as mock_task:
            mock_task.delay.side_effect = Exception('Celery connection failed')

            response = api_client.post(
                '/visual-diff/api/analyze/',
                data={
                    'jenkins_url': 'http://ci-master.labs.microstrategy.com/view/TEST/',
                },
                format='json'
            )

            assert response.status_code == 500
            assert 'error' in response.data


# ============================================================================
# Test VisualDiffTaskStatusAPIView (GET /api/task-status/<task_id>/)
# ============================================================================

class TestVisualDiffTaskStatusAPIView:
    """Test suite for task status endpoint"""

    def test_task_status_pending(self, api_client):
        """Test status for pending task"""
        with patch('qm_app.views.visual_diff_views.api_views.AsyncResult') as mock_async:
            mock_task = Mock()
            mock_task.state = 'PENDING'
            mock_async.return_value = mock_task

            response = api_client.get('/visual-diff/api/task-status/task-123/')

            assert response.status_code == 200
            assert response.data['status'] == 'pending'
            assert response.data['progress'] == 0
            assert 'waiting' in response.data['message'].lower()

    def test_task_status_running(self, api_client):
        """Test status for running task"""
        with patch('qm_app.views.visual_diff_views.api_views.AsyncResult') as mock_async:
            mock_task = Mock()
            mock_task.state = 'PROGRESS'
            mock_task.info = {'progress': 55, 'message': 'Analyzing with AI...'}
            mock_async.return_value = mock_task

            response = api_client.get('/visual-diff/api/task-status/task-123/')

            assert response.status_code == 200
            assert response.data['status'] == 'running'
            assert response.data['progress'] == 55
            assert response.data['message'] == 'Analyzing with AI...'

    def test_task_status_success_with_result(self, api_client):
        """Test status for successful task with result"""
        with patch('qm_app.views.visual_diff_views.api_views.AsyncResult') as mock_async:
            mock_task = Mock()
            mock_task.state = 'SUCCESS'
            mock_task.result = {
                'status': 'success',
                'report_id': 123,
                'summary_report': {'total_tests': 50}
            }
            mock_async.return_value = mock_task

            with patch('qm_app.views.visual_diff_views.api_views.safe_cache_get', return_value=None):
                response = api_client.get('/visual-diff/api/task-status/task-123/')

            assert response.status_code == 200
            assert response.data['status'] == 'completed'
            assert response.data['progress'] == 100
            assert response.data['report'] is not None
            assert response.data['report']['report_id'] == 123

    def test_task_status_success_with_cached_result(self, api_client):
        """Test status retrieves result from cache"""
        cached_result = {
            'status': 'success',
            'report_id': 456,
            'summary_report': {'total_tests': 100}
        }

        with patch('qm_app.views.visual_diff_views.api_views.AsyncResult') as mock_async:
            mock_task = Mock()
            mock_task.state = 'SUCCESS'
            mock_async.return_value = mock_task

            with patch('qm_app.views.visual_diff_views.api_views.safe_cache_get', return_value=cached_result):
                response = api_client.get('/visual-diff/api/task-status/task-123/')

            assert response.status_code == 200
            assert response.data['report']['report_id'] == 456

    def test_task_status_failure(self, api_client):
        """Test status for failed task"""
        with patch('qm_app.views.visual_diff_views.api_views.AsyncResult') as mock_async:
            mock_task = Mock()
            mock_task.state = 'FAILURE'
            mock_task.info = Exception('Analysis failed: timeout')
            mock_async.return_value = mock_task

            response = api_client.get('/visual-diff/api/task-status/task-123/')

            assert response.status_code == 200
            assert response.data['status'] == 'failed'
            assert response.data['progress'] == 0
            assert response.data['error'] is not None

    def test_task_status_unknown_state(self, api_client):
        """Test status for unknown/other task states"""
        with patch('qm_app.views.visual_diff_views.api_views.AsyncResult') as mock_async:
            mock_task = Mock()
            mock_task.state = 'RETRY'
            mock_async.return_value = mock_task

            response = api_client.get('/visual-diff/api/task-status/task-123/')

            assert response.status_code == 200
            assert response.data['status'] == 'retry'


# ============================================================================
# Test VisualDiffReportListAPIView (GET /api/reports/)
# ============================================================================

class TestVisualDiffReportListAPIView:
    """Test suite for report list endpoint"""

    def test_list_reports_success(self, api_client, sample_report):
        """Test successful report listing"""
        response = api_client.get('/visual-diff/api/reports/')

        assert response.status_code == 200
        assert 'reports' in response.data
        assert 'total' in response.data
        assert 'page' in response.data
        assert 'total_pages' in response.data
        assert len(response.data['reports']) > 0

        # Verify report structure
        report = response.data['reports'][0]
        assert 'id' in report
        assert 'jenkins_url' in report
        assert 'vision_model' in report
        assert 'total_tests' in report

    def test_list_reports_with_pagination(self, api_client):
        """Test pagination works correctly"""
        # Create multiple reports
        for i in range(25):
            VisualDiffAnalysisReport.objects.create(
                jenkins_url=f"http://jenkins.com/view/TEST{i}/",
                vision_model="qwen/qwen3-vl-8b-instruct",
                total_tests=10 * i,
                failed_tests=i,
                passed_tests=10 * i - i,
                needs_review_tests=0,
                total_differences=i * 2,
                total_groups=5
            )

        # Test page 1
        response = api_client.get('/visual-diff/api/reports/?page=1&page_size=10')
        assert response.status_code == 200
        assert len(response.data['reports']) == 10
        assert response.data['total'] == 25
        assert response.data['total_pages'] == 3

        # Test page 2
        response = api_client.get('/visual-diff/api/reports/?page=2&page_size=10')
        assert response.status_code == 200
        assert len(response.data['reports']) == 10

    def test_list_reports_with_jenkins_url_filter(self, api_client):
        """Test filtering by jenkins_url"""
        # Create reports with different URLs
        VisualDiffAnalysisReport.objects.create(
            jenkins_url="http://jenkins.com/view/PROD/",
            vision_model="qwen/qwen3-vl-8b-instruct",
            total_tests=10,
            failed_tests=0,
            passed_tests=10,
            needs_review_tests=0,
            total_differences=0,
            total_groups=2
        )
        VisualDiffAnalysisReport.objects.create(
            jenkins_url="http://jenkins.com/view/DEV/",
            vision_model="qwen/qwen3-vl-8b-instruct",
            total_tests=5,
            failed_tests=1,
            passed_tests=4,
            needs_review_tests=0,
            total_differences=2,
            total_groups=1
        )

        # Filter for PROD
        response = api_client.get('/visual-diff/api/reports/?jenkins_url=PROD')
        assert response.status_code == 200
        assert len(response.data['reports']) == 1
        assert 'PROD' in response.data['reports'][0]['jenkins_url']

    def test_list_reports_invalid_page(self, api_client, sample_report):
        """Test invalid page number returns empty results"""
        response = api_client.get('/visual-diff/api/reports/?page=999')

        assert response.status_code == 200
        assert len(response.data['reports']) == 0

    def test_list_reports_invalid_page_size(self, api_client):
        """Test negative page_size returns error"""
        response = api_client.get('/visual-diff/api/reports/?page_size=-1')

        assert response.status_code == 400

    def test_list_reports_empty_database(self, api_client):
        """Test listing when no reports exist"""
        response = api_client.get('/visual-diff/api/reports/')

        assert response.status_code == 200
        assert response.data['total'] == 0
        assert len(response.data['reports']) == 0

    def test_list_reports_max_page_size(self, api_client):
        """Test page_size is capped at 100"""
        # Create 150 reports
        for i in range(150):
            VisualDiffAnalysisReport.objects.create(
                jenkins_url=f"http://jenkins.com/view/TEST{i}/",
                vision_model="qwen/qwen3-vl-8b-instruct",
                total_tests=1,
                failed_tests=0,
                passed_tests=1,
                needs_review_tests=0,
                total_differences=0,
                total_groups=1
            )

        # Request more than 100
        response = api_client.get('/visual-diff/api/reports/?page_size=200')
        assert response.status_code == 200
        assert len(response.data['reports']) == 100  # Should be capped at 100


# ============================================================================
# Test VisualDiffReportDetailAPIView (GET /api/reports/<report_id>/)
# ============================================================================

class TestVisualDiffReportDetailAPIView:
    """Test suite for report detail endpoint"""

    def test_get_report_detail_success(self, api_client, sample_report, sample_test_analysis, sample_image):
        """Test successful report detail retrieval"""
        with patch('qm_app.views.visual_diff_views.api_views.get_report_with_details') as mock_get:
            mock_get.return_value = {
                'id': sample_report.id,
                'jenkins_url': sample_report.jenkins_url,
                'vision_model': sample_report.vision_model,
                'total_tests': sample_report.total_tests,
                'failed_tests': sample_report.failed_tests,
                'passed_tests': sample_report.passed_tests,
                'needs_review_tests': sample_report.needs_review_tests,
                'total_differences': sample_report.total_differences,
                'total_groups': sample_report.total_groups,
                'category_counts': sample_report.category_counts,
                'severity_distribution': sample_report.severity_distribution,
                'group_stats': sample_report.group_stats,
                'analyzed_at': datetime.now().isoformat(),
                'test_analyses': [
                    {
                        'id': sample_test_analysis.id,
                        'test_id': sample_test_analysis.test_id,
                        'scenario': sample_test_analysis.scenario,
                        'test_url': sample_test_analysis.test_url,
                        'report_type': sample_test_analysis.report_type,
                        'group_name': sample_test_analysis.group_name,
                        'match_result': sample_test_analysis.match_result,
                        'compare_result': sample_test_analysis.compare_result,
                        'total_differences': sample_test_analysis.total_differences,
                        'severity': sample_test_analysis.severity,
                        'test_likely_passed': sample_test_analysis.test_likely_passed,
                        'needs_human_review': sample_test_analysis.needs_human_review,
                        'vision_analysis_time': sample_test_analysis.vision_analysis_time,
                        'differences': sample_test_analysis.differences,
                        'image_results': sample_test_analysis.image_results,
                        'analyzed_at': datetime.now().isoformat(),
                        'images': [
                            {
                                'screenshot_name': sample_image.screenshot_name,
                                'expected_url': 'https://minio.com/presigned/baseline.png',
                                'actual_url': 'https://minio.com/presigned/current.png',
                                'mismatch_url': 'https://minio.com/presigned/mismatch.png',
                                'baseline_minio_key': sample_image.baseline_minio_key,
                                'current_minio_key': sample_image.current_minio_key,
                                'mismatch_minio_key': sample_image.mismatch_minio_key,
                            }
                        ]
                    }
                ]
            }

            response = api_client.get(f'/visual-diff/api/reports/{sample_report.id}/')

            assert response.status_code == 200
            assert response.data['id'] == sample_report.id
            assert 'test_analyses' in response.data
            assert len(response.data['test_analyses']) > 0

    def test_get_report_detail_with_expiry(self, api_client, sample_report):
        """Test report detail with custom expiry parameter"""
        with patch('qm_app.views.visual_diff_views.api_views.get_report_with_details') as mock_get:
            mock_get.return_value = {
                'id': sample_report.id,
                'jenkins_url': sample_report.jenkins_url,
                'vision_model': sample_report.vision_model,
                'total_tests': sample_report.total_tests,
                'failed_tests': sample_report.failed_tests,
                'passed_tests': sample_report.passed_tests,
                'needs_review_tests': sample_report.needs_review_tests,
                'total_differences': sample_report.total_differences,
                'total_groups': sample_report.total_groups,
                'category_counts': sample_report.category_counts,
                'severity_distribution': sample_report.severity_distribution,
                'group_stats': sample_report.group_stats,
                'analyzed_at': datetime.now().isoformat(),
                'test_analyses': []
            }

            response = api_client.get(f'/visual-diff/api/reports/{sample_report.id}/?expiry=7200')

            assert response.status_code == 200
            # Verify get_report_with_details was called with correct expiry
            mock_get.assert_called_once_with(
                report_id=sample_report.id,
                generate_presigned_urls=True,
                presigned_url_expiry=7200
            )

    def test_get_report_detail_not_found(self, api_client):
        """Test report detail for non-existent report"""
        with patch('qm_app.views.visual_diff_views.api_views.get_report_with_details') as mock_get:
            mock_get.return_value = None

            response = api_client.get('/visual-diff/api/reports/99999/')

            assert response.status_code == 404
            assert 'error' in response.data

    def test_get_report_detail_invalid_expiry_too_small(self, api_client, sample_report):
        """Test invalid expiry (too small)"""
        response = api_client.get(f'/visual-diff/api/reports/{sample_report.id}/?expiry=30')

        assert response.status_code == 400
        assert 'error' in response.data

    def test_get_report_detail_invalid_expiry_too_large(self, api_client, sample_report):
        """Test invalid expiry (too large)"""
        response = api_client.get(f'/visual-diff/api/reports/{sample_report.id}/?expiry=999999')

        assert response.status_code == 400
        assert 'error' in response.data

    def test_get_report_detail_invalid_expiry_format(self, api_client, sample_report):
        """Test invalid expiry format"""
        response = api_client.get(f'/visual-diff/api/reports/{sample_report.id}/?expiry=invalid')

        assert response.status_code == 400


# ============================================================================
# Integration Tests
# ============================================================================

class TestAPIIntegration:
    """Integration tests for full API workflow"""

    def test_full_workflow(self, api_client):
        """Test complete workflow: analyze -> poll status -> get report"""
        # Step 1: Start analysis
        with patch('qm_app.views.visual_diff_views.api_views.visual_diff_analysis_task') as mock_task:
            mock_result = Mock()
            mock_result.id = 'integration-task-123'
            mock_task.delay.return_value = mock_result

            response = api_client.post(
                '/visual-diff/api/analyze/',
                data={
                    'jenkins_url': 'http://ci-master.labs.microstrategy.com/view/TEST/',
                },
                format='json'
            )

            assert response.status_code == 202
            task_id = response.data['task_id']

        # Step 2: Poll status (running)
        with patch('qm_app.views.visual_diff_views.api_views.AsyncResult') as mock_async:
            mock_task = Mock()
            mock_task.state = 'PROGRESS'
            mock_task.info = {'progress': 50, 'message': 'Processing...'}
            mock_async.return_value = mock_task

            response = api_client.get(f'/visual-diff/api/task-status/{task_id}/')
            assert response.status_code == 200
            assert response.data['status'] == 'running'

        # Step 3: Poll status (completed)
        report_id = 123
        with patch('qm_app.views.visual_diff_views.api_views.AsyncResult') as mock_async:
            mock_task = Mock()
            mock_task.state = 'SUCCESS'
            mock_task.result = {
                'status': 'success',
                'report_id': report_id,
                'summary_report': {'total_tests': 50}
            }
            mock_async.return_value = mock_task

            with patch('qm_app.views.visual_diff_views.api_views.safe_cache_get', return_value=None):
                response = api_client.get(f'/visual-diff/api/task-status/{task_id}/')

            assert response.status_code == 200
            assert response.data['status'] == 'completed'
            assert response.data['report']['report_id'] == report_id

        # Step 4: Get detailed report
        with patch('qm_app.views.visual_diff_views.api_views.get_report_with_details') as mock_get:
            mock_get.return_value = {
                'id': report_id,
                'jenkins_url': 'http://ci-master.labs.microstrategy.com/view/TEST/',
                'vision_model': 'qwen/qwen3-vl-8b-instruct',
                'total_tests': 50,
                'failed_tests': 5,
                'passed_tests': 40,
                'needs_review_tests': 5,
                'total_differences': 15,
                'total_groups': 10,
                'category_counts': {},
                'severity_distribution': {},
                'group_stats': {},
                'analyzed_at': datetime.now().isoformat(),
                'test_analyses': []
            }

            response = api_client.get(f'/visual-diff/api/reports/{report_id}/')
            assert response.status_code == 200
            assert response.data['id'] == report_id


class TestReferenceImageUploadView:
    """Tests for upload_reference_images view."""

    @patch('qm_app.views.visual_diff_views.api_views.ReferenceImageService')
    def test_upload_multipart_success(self, mock_service_class, api_client):
        """Test successful multipart file upload."""
        from qm_app.services.visual_diff.reference_image_service import UploadResult

        mock_service = MagicMock()
        mock_service.upload_from_bytes.return_value = UploadResult(
            success=True,
            presigned_url='https://presigned-url',
            data_uri='data:image/png;base64,abc',
            object_key='reference/test/img.png'
        )
        mock_service_class.return_value = mock_service

        from io import BytesIO
        file = BytesIO(b'fake-image-data')
        file.name = 'test.png'

        response = api_client.post(
            '/visual-diff/api/reference-images/',
            {'files': file, 'session_id': 'test-session'},
            format='multipart'
        )

        assert response.status_code == 200
        assert response.data['success'] is True
        assert len(response.data['images']) == 1

    @patch('qm_app.views.visual_diff_views.api_views.ReferenceImageService')
    def test_upload_json_data_uri(self, mock_service_class, api_client):
        """Test uploading via JSON with data URIs."""
        from qm_app.services.visual_diff.reference_image_service import UploadResult

        mock_service = MagicMock()
        mock_service.upload_from_data_uri.return_value = UploadResult(
            success=True,
            presigned_url='https://presigned-url',
            data_uri='data:image/png;base64,abc'
        )
        mock_service_class.return_value = mock_service

        response = api_client.post(
            '/visual-diff/api/reference-images/',
            {
                'images': [
                    {'data_uri': 'data:image/png;base64,abc', 'filename': 'mockup.png'}
                ],
                'session_id': 'json-session'
            },
            format='json'
        )

        assert response.status_code == 200
        assert response.data['session_id'] == 'json-session'

    def test_upload_missing_data_returns_error(self, api_client):
        """Test upload with missing data URI returns error."""
        response = api_client.post(
            '/visual-diff/api/reference-images/',
            {'images': [{'filename': 'test.png'}]},
            format='json'
        )

        assert response.status_code == 200
        assert 'error' in response.data['images'][0]


class TestReferenceImageDeleteView:
    """Tests for delete_reference_images view."""

    @patch('qm_app.views.visual_diff_views.api_views.ReferenceImageService')
    def test_delete_session_images(self, mock_service_class, api_client):
        """Test deleting all images for a session."""
        mock_service = MagicMock()
        mock_service.delete_session_images.return_value = 3
        mock_service_class.return_value = mock_service

        response = api_client.delete('/visual-diff/api/reference-images/test-session/')

        assert response.status_code == 200
        assert response.data['success'] is True
        assert response.data['deleted_count'] == 3

    @patch('qm_app.views.visual_diff_views.api_views.ReferenceImageService')
    def test_delete_handles_error(self, mock_service_class, api_client):
        """Test delete handles errors gracefully."""
        mock_service = MagicMock()
        mock_service.delete_session_images.side_effect = Exception("Delete failed")
        mock_service_class.return_value = mock_service

        response = api_client.delete('/visual-diff/api/reference-images/bad-session/')

        assert response.status_code == 500
        assert response.data['success'] is False
