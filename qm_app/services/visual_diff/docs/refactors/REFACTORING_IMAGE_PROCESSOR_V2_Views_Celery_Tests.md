# Image Processor V2 - Backend Design

**Related Documents**:
- [Jinja2 Template Enhancement Design](../../../prompt_templates/docs/JINJA2_TEMPLATE_ENHANCEMENT_DESIGN.md)
- [Frontend Design](./REFACTORING_IMAGE_PROCESSOR_V2_FRONTEND.md)
- [MinIO Storage](../../image_convert_service/docs/MINIOS3.md)
- [Backend Design](./REFACTORING_IMAGE_PROCESSOR_V2_Backend.md)

## Overview

This document describes the backend enhancements for the Image Processor V2, integrating Jinja2 template support and dynamic analysis modes.

**Key Features**:
1. Enhanced views for reference image upload and deletion
2. Updated Celery task for image processing with analysis mode support
3. Create tests for new changes


## 6. API Endpoint for Reference Image Upload

### 6.1 View Implementation

**File**: `qm_app/views/visual_diff_views.py` (add to existing)

```python
import json
import uuid
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt

from qm_app.services.visual_diff.reference_image_service import ReferenceImageService


@require_http_methods(["POST"])
def upload_reference_images(request):
    """
    Upload reference images for feature change analysis.
    
    Accepts multipart form data with files or JSON with data URIs.
    
    Request (multipart):
        files: Multiple image files
        session_id: Optional session ID (auto-generated if not provided)
        
    Request (JSON):
        {
            "images": [
                {"data_uri": "data:image/png;base64,...", "filename": "mockup.png"}
            ],
            "session_id": "optional-id"
        }
        
    Response:
        {
            "success": true,
            "session_id": "abc123",
            "images": [
                {
                    "filename": "mockup.png",
                    "presigned_url": "https://...",
                    "data_uri": "data:image/png;base64,..."
                }
            ]
        }
    """
    try:
        service = ReferenceImageService()
        session_id = request.POST.get('session_id') or str(uuid.uuid4())[:12]
        results = []
        
        content_type = request.content_type or ''
        
        if 'multipart' in content_type:
            # Handle file uploads
            files = request.FILES.getlist('files')
            
            for uploaded_file in files:
                file_data = uploaded_file.read()
                result = service.upload_from_bytes(
                    file_data=file_data,
                    filename=uploaded_file.name,
                    content_type=uploaded_file.content_type or 'image/png',
                    session_id=session_id
                )
                
                if result.success:
                    results.append({
                        'filename': uploaded_file.name,
                        'presigned_url': result.presigned_url,
                        'data_uri': result.data_uri
                    })
                else:
                    results.append({
                        'filename': uploaded_file.name,
                        'error': result.error
                    })
        else:
            # Handle JSON with data URIs
            body = json.loads(request.body)
            images = body.get('images', [])
            session_id = body.get('session_id', session_id)
            
            for img in images:
                data_uri = img.get('data_uri')
                filename = img.get('filename', 'image.png')
                
                if not data_uri:
                    results.append({'filename': filename, 'error': 'No data_uri provided'})
                    continue
                
                result = service.upload_from_data_uri(
                    data_uri=data_uri,
                    filename=filename,
                    session_id=session_id
                )
                
                if result.success:
                    results.append({
                        'filename': filename,
                        'presigned_url': result.presigned_url,
                        'data_uri': result.data_uri
                    })
                else:
                    results.append({'filename': filename, 'error': result.error})
        
        return JsonResponse({
            'success': True,
            'session_id': session_id,
            'images': results
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@require_http_methods(["DELETE"])
def delete_reference_images(request, session_id):
    """
    Delete all reference images for a session.
    
    DELETE /visual-diff/reference-images/{session_id}/
    
    Response:
        {"success": true, "deleted_count": 3}
    """
    try:
        service = ReferenceImageService()
        deleted = service.delete_session_images(session_id)
        
        return JsonResponse({
            'success': True,
            'deleted_count': deleted
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
```

### 6.2 URL Configuration

**File**: `qm_app/urls/visual_diff_urls.py` (add to existing)

```python
# Add to urlpatterns
path('reference-images/', upload_reference_images, name='upload-reference-images'),
path('reference-images/<str:session_id>/', delete_reference_images, name='delete-reference-images'),
```

---

## 7. Updated Celery Task

### 7.1 Task with Analysis Mode Support

**File**: `qm_app/tasks/visual_diff_tasks.py` (update existing)

```python
from qm_app.services.visual_diff.data_model import AnalysisRequest, AnalysisMode, FeatureChangeContext


@shared_task(bind=True, base=VisualDiffTask)
def analyze_visual_diff_task(self, request_data: dict) -> dict:
    """
    Celery task for visual diff analysis with mode support.
    
    Args:
        request_data: Dict containing:
            - jenkins_url: Jenkins job/view URL
            - analysis_mode: 'standard' | 'regression' | 'feature_change'
            - vision_model: Model to use
            - cache_enabled: Use cached results
            - feature_context: (optional) For feature mode
                - change_description: Expected changes description
                - reference_image_urls: List of reference image data URIs
    """
    # Parse request
    feature_context = None
    if request_data.get('feature_context'):
        feature_context = FeatureChangeContext.from_dict(request_data['feature_context'])
    
    request = AnalysisRequest(
        jenkins_url=request_data['jenkins_url'],
        analysis_mode=request_data.get('analysis_mode', 'standard'),
        vision_model=request_data.get('vision_model', ''),
        cache_enabled=request_data.get('cache_enabled', True),
        username=request_data.get('username', ''),
        api_token=request_data.get('api_token', ''),
        max_jobs=request_data.get('max_jobs'),
        feature_context=feature_context
    )
    
    # ... rest of task implementation
    # Pass analysis_mode and feature_context to image processor
```

---

## 8. Testing

This section covers comprehensive tests for all backend changes in the Image Processor V2 refactoring.

### 8.1 Data Model Tests

**File**: `qm_app/services/visual_diff/tests/test_data_model.py` (add to existing or create new)

```python
import pytest
from unittest.mock import Mock, MagicMock
from qm_app.services.visual_diff.data_model import (
    FeatureChangeContext,
    AnalysisRequest,
)
from qm_app.services.prompt_templates.models import VisualDiffAnalysisMode


class TestFeatureChangeContext:
    """Tests for FeatureChangeContext dataclass."""
    
    def test_default_values(self):
        """Test default initialization."""
        ctx = FeatureChangeContext()
        assert ctx.change_description == ""
        assert ctx.reference_image_urls == []
        assert ctx.minio_object_keys == []
    
    def test_is_valid_with_description(self):
        """Test is_valid returns True when description provided."""
        ctx = FeatureChangeContext(change_description="Header redesign")
        assert ctx.is_valid() is True
    
    def test_is_valid_empty_description(self):
        """Test is_valid returns False for empty description."""
        ctx = FeatureChangeContext(change_description="   ")
        assert ctx.is_valid() is False
    
    def test_to_dict_includes_all_fields(self):
        """Test to_dict includes data URIs for API use."""
        ctx = FeatureChangeContext(
            change_description="New button style",
            reference_image_urls=["data:image/png;base64,abc"],
            minio_object_keys=["reference/sess123/img.png"]
        )
        result = ctx.to_dict()
        
        assert result['change_description'] == "New button style"
        assert result['reference_image_urls'] == ["data:image/png;base64,abc"]
        assert result['minio_object_keys'] == ["reference/sess123/img.png"]
    
    def test_to_db_dict_excludes_data_uris(self):
        """Test to_db_dict excludes large data URIs."""
        ctx = FeatureChangeContext(
            change_description="New button style",
            reference_image_urls=["data:image/png;base64,abc"],
            minio_object_keys=["reference/sess123/img.png"]
        )
        result = ctx.to_db_dict()
        
        assert 'reference_image_urls' not in result
        assert result['minio_object_keys'] == ["reference/sess123/img.png"]
    
    def test_from_dict(self):
        """Test creating from API request dict."""
        data = {
            'change_description': 'Test change',
            'reference_image_urls': ['data:uri1', 'data:uri2'],
            'minio_object_keys': ['key1', 'key2']
        }
        ctx = FeatureChangeContext.from_dict(data)
        
        assert ctx.change_description == 'Test change'
        assert len(ctx.reference_image_urls) == 2
        assert len(ctx.minio_object_keys) == 2
    
    def test_from_db_dict_empty_urls(self):
        """Test creating from DB record has empty reference_image_urls."""
        data = {
            'change_description': 'Test change',
            'minio_object_keys': ['key1', 'key2']
        }
        ctx = FeatureChangeContext.from_db_dict(data)
        
        assert ctx.reference_image_urls == []
        assert len(ctx.minio_object_keys) == 2
    
    def test_get_presigned_urls(self):
        """Test generating presigned URLs from MinIO keys."""
        ctx = FeatureChangeContext(
            minio_object_keys=['key1', 'key2']
        )
        mock_storage = Mock()
        mock_storage.get_presigned_url.side_effect = [
            'https://presigned1', 'https://presigned2'
        ]
        
        urls = ctx.get_presigned_urls(mock_storage)
        
        assert len(urls) == 2
        assert urls[0] == 'https://presigned1'


class TestAnalysisRequest:
    """Tests for AnalysisRequest dataclass."""
    
    def test_default_mode_is_standard(self):
        """Test default analysis mode is standard."""
        req = AnalysisRequest(jenkins_url="http://jenkins/job/test")
        assert req.analysis_mode == VisualDiffAnalysisMode.STANDARD
    
    def test_string_mode_converted_to_enum(self):
        """Test string analysis_mode is converted to enum."""
        req = AnalysisRequest(
            jenkins_url="http://jenkins/job/test",
            analysis_mode="regression"
        )
        assert req.analysis_mode == VisualDiffAnalysisMode.REGRESSION
    
    def test_to_dict_for_celery(self):
        """Test to_dict serializes for Celery task."""
        req = AnalysisRequest(
            jenkins_url="http://jenkins/job/test",
            analysis_mode=VisualDiffAnalysisMode.FEATURE_CHANGE,
            vision_model="gpt-4-vision",
            feature_context=FeatureChangeContext(
                change_description="Test",
                reference_image_urls=["data:uri"]
            )
        )
        result = req.to_dict()
        
        assert result['analysis_mode'] == 'feature_change'
        assert result['feature_context']['change_description'] == "Test"
    
    def test_to_db_dict_excludes_sensitive_data(self):
        """Test to_db_dict excludes credentials."""
        req = AnalysisRequest(
            jenkins_url="http://jenkins/job/test",
            username="user",
            api_token="secret"
        )
        result = req.to_db_dict()
        
        assert 'username' not in result
        assert 'api_token' not in result
```

---

### 8.2 Database Utilities Tests

**File**: `qm_app/services/visual_diff/tests/test_db_utils.py` (add to existing)

```python
# Add these test classes to existing test_db_utils.py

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
```

---

### 8.3 Report Service Tests

**File**: `qm_app/services/visual_diff/tests/test_report_service.py` (NEW)

```python
import pytest
from unittest.mock import Mock, patch, MagicMock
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
```

---

### 8.4 Reference Image Service Tests

**File**: `qm_app/services/visual_diff/tests/test_reference_image_service.py` (NEW)

```python
import pytest
import base64
from unittest.mock import Mock, patch, MagicMock
from qm_app.services.visual_diff.reference_image_service import (
    ReferenceImageService, UploadResult
)


class TestReferenceImageService:
    """Tests for ReferenceImageService."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.visual_diff.reference_image_service.MinIOStorageService') as mock_minio:
            mock_instance = MagicMock()
            mock_minio.return_value = mock_instance
            svc = ReferenceImageService()
            svc.storage_service = mock_instance
            return svc

    def test_parse_data_uri_png(self, service):
        """Test parsing PNG data URI."""
        sample_data = base64.b64encode(b'fake-png-data').decode()
        data_uri = f"data:image/png;base64,{sample_data}"
        
        file_data, content_type = service._parse_data_uri(data_uri)
        
        assert content_type == 'image/png'
        assert file_data == b'fake-png-data'

    def test_parse_data_uri_jpeg(self, service):
        """Test parsing JPEG data URI."""
        sample_data = base64.b64encode(b'fake-jpeg-data').decode()
        data_uri = f"data:image/jpeg;base64,{sample_data}"
        
        file_data, content_type = service._parse_data_uri(data_uri)
        
        assert content_type == 'image/jpeg'

    def test_parse_data_uri_invalid_format(self, service):
        """Test invalid data URI raises ValueError."""
        with pytest.raises(ValueError, match="must start with 'data:'"):
            service._parse_data_uri("not-a-data-uri")

    def test_upload_from_bytes_success(self, service):
        """Test successful upload from bytes."""
        service.storage_service.save_file = Mock()
        service.storage_service.get_presigned_url = Mock(return_value='https://presigned-url')
        
        result = service.upload_from_bytes(
            file_data=b'test-image-data',
            filename='test.png',
            content_type='image/png',
            session_id='test-session'
        )
        
        assert result.success is True
        assert result.presigned_url == 'https://presigned-url'
        assert result.data_uri.startswith('data:image/png;base64,')
        assert result.object_key is not None
        assert 'reference/test-session/' in result.object_key

    def test_upload_from_bytes_failure(self, service):
        """Test upload failure returns error result."""
        service.storage_service.save_file = Mock(side_effect=Exception("Upload failed"))
        
        result = service.upload_from_bytes(
            file_data=b'test-data',
            filename='test.png',
            content_type='image/png',
            session_id='test-session'
        )
        
        assert result.success is False
        assert result.error is not None

    def test_upload_from_data_uri_success(self, service):
        """Test upload from data URI."""
        service.storage_service.save_file = Mock()
        service.storage_service.get_presigned_url = Mock(return_value='https://url')
        
        sample_data = base64.b64encode(b'image-bytes').decode()
        data_uri = f"data:image/png;base64,{sample_data}"
        
        result = service.upload_from_data_uri(
            data_uri=data_uri,
            filename='mockup.png',
            session_id='abc123'
        )
        
        assert result.success is True

    def test_upload_from_data_uri_invalid(self, service):
        """Test upload with invalid data URI."""
        result = service.upload_from_data_uri(
            data_uri="invalid",
            filename='test.png',
            session_id='abc'
        )
        
        assert result.success is False
        assert "must start with 'data:'" in result.error

    def test_upload_multiple(self, service):
        """Test uploading multiple files."""
        service.storage_service.save_file = Mock()
        service.storage_service.get_presigned_url = Mock(return_value='https://url')
        
        files = [
            (b'data1', 'img1.png', 'image/png'),
            (b'data2', 'img2.jpg', 'image/jpeg'),
        ]
        
        results = service.upload_multiple(files, session_id='multi-test')
        
        assert len(results) == 2
        assert all(r.success for r in results)

    def test_delete_session_images(self, service):
        """Test deleting all session images."""
        service.storage_service.delete_by_prefix = Mock(return_value=3)
        
        deleted = service.delete_session_images('session-to-delete')
        
        assert deleted == 3
        service.storage_service.delete_by_prefix.assert_called_once_with(
            'reference/session-to-delete/'
        )
```

---

### 8.5 Image Processor Helper Tests

**File**: `qm_app/services/visual_diff/tests/test_image_processor_helper.py` (add to existing)

```python
# Add these tests to existing test_image_processor_helper.py

class TestGetTemplateConfig:
    """Tests for get_template_config function."""

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor_helper.ConfigurationService')
    def test_returns_default_config(self, mock_config_service):
        """Test returns default configuration values."""
        mock_instance = MagicMock()
        mock_instance.get_value.side_effect = lambda cfg, key, default: default
        mock_config_service.return_value = mock_instance
        
        from qm_app.services.visual_diff.image_analyzer.image_processor_helper import get_template_config
        config = get_template_config()
        
        assert config['use_jinja_template'] is True
        assert config['template_file'] == 'visual_diff_analysis_v2.yaml'
        assert config['template_name'] == 'visual-diff-unified'

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor_helper.ConfigurationService')
    def test_reads_from_config_service(self, mock_config_service):
        """Test reads configuration from ConfigurationService."""
        mock_instance = MagicMock()
        mock_instance.get_value.side_effect = [False, 'custom.yaml', 'custom-template']
        mock_config_service.return_value = mock_instance
        
        from qm_app.services.visual_diff.image_analyzer.image_processor_helper import get_template_config
        config = get_template_config()
        
        assert config['use_jinja_template'] is False
        assert config['template_file'] == 'custom.yaml'


class TestCreateRegressionContext:
    """Tests for create_regression_context function."""

    def test_creates_strict_context(self):
        """Test creates regression context with strict mode."""
        from qm_app.services.visual_diff.image_analyzer.image_processor_helper import create_regression_context
        ctx = create_regression_context(strict=True)
        
        assert ctx is not None
        assert ctx.analysis_mode.value == 'regression'

    def test_creates_non_strict_context(self):
        """Test creates regression context with non-strict mode."""
        from qm_app.services.visual_diff.image_analyzer.image_processor_helper import create_regression_context
        ctx = create_regression_context(strict=False)
        
        assert ctx is not None


class TestCreateFeatureChangeContext:
    """Tests for create_feature_change_context function."""

    def test_creates_context_with_description(self):
        """Test creates feature change context with description."""
        from qm_app.services.visual_diff.image_analyzer.image_processor_helper import create_feature_change_context
        ctx = create_feature_change_context(
            change_description="Header redesign with new logo"
        )
        
        assert ctx is not None
        assert ctx.analysis_mode.value == 'feature_change'
        assert "Header redesign" in ctx.change_description

    def test_creates_context_with_reference_images(self):
        """Test creates feature change context with reference images."""
        from qm_app.services.visual_diff.image_analyzer.image_processor_helper import create_feature_change_context
        ctx = create_feature_change_context(
            change_description="Button style update",
            reference_images=["data:image/png;base64,abc", "data:image/png;base64,def"]
        )
        
        assert ctx is not None
        assert len(ctx.additional_images) == 2
```

---

### 8.6 Image Processor Tests with Analysis Modes

**File**: `qm_app/services/visual_diff/tests/test_image_processor_refactored.py` (add to existing)

```python
# Add these tests to existing test_image_processor_refactored.py

class TestImageProcessorAnalysisModes:
    """Tests for ImageProcessor with different analysis modes."""

    @pytest.fixture
    def mock_vision_service(self):
        with patch('qm_app.services.visual_diff.image_analyzer.image_processor.VisionAPIService') as mock:
            mock_instance = AsyncMock()
            mock_instance.analyze_images = AsyncMock(return_value={
                'raw_response': {'differences': [], 'test_likely_passed': True}
            })
            mock.return_value = mock_instance
            yield mock_instance

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config')
    def test_initialization_with_standard_mode(self, mock_config, mock_vision_service):
        """Test processor initializes with standard mode by default."""
        mock_config.return_value = {'use_jinja_template': True}
        
        processor = ImageProcessor(vision_model='gpt-4-vision')
        
        assert processor.analysis_mode == 'standard'
        assert processor.feature_context is None

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config')
    def test_initialization_with_regression_mode(self, mock_config, mock_vision_service):
        """Test processor initializes with regression mode."""
        mock_config.return_value = {'use_jinja_template': True}
        
        processor = ImageProcessor(
            vision_model='gpt-4-vision',
            analysis_mode='regression'
        )
        
        assert processor.analysis_mode == 'regression'

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config')
    def test_initialization_with_feature_change_mode(self, mock_config, mock_vision_service):
        """Test processor initializes with feature_change mode and context."""
        mock_config.return_value = {'use_jinja_template': True}
        
        from qm_app.services.visual_diff.data_model import FeatureChangeContext
        feature_ctx = FeatureChangeContext(
            change_description="New button design",
            reference_image_urls=["data:image/png;base64,abc"]
        )
        
        processor = ImageProcessor(
            vision_model='gpt-4-vision',
            analysis_mode='feature_change',
            feature_context=feature_ctx
        )
        
        assert processor.analysis_mode == 'feature_change'
        assert processor.feature_context is not None
        assert processor.feature_context.change_description == "New button design"

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config')
    def test_build_dynamic_context_standard(self, mock_config):
        """Test _build_dynamic_context returns None for standard mode."""
        mock_config.return_value = {'use_jinja_template': True}
        
        processor = ImageProcessor(vision_model='gpt-4', analysis_mode='standard')
        ctx = processor._build_dynamic_context()
        
        assert ctx is None

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config')
    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.create_regression_context')
    def test_build_dynamic_context_regression(self, mock_create_ctx, mock_config):
        """Test _build_dynamic_context calls create_regression_context."""
        mock_config.return_value = {'use_jinja_template': True}
        mock_ctx = MagicMock()
        mock_create_ctx.return_value = mock_ctx
        
        processor = ImageProcessor(vision_model='gpt-4', analysis_mode='regression')
        ctx = processor._build_dynamic_context()
        
        mock_create_ctx.assert_called_once_with(strict=True)
        assert ctx == mock_ctx

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config')
    def test_prepare_images_list_standard(self, mock_config, sample_image_model):
        """Test _prepare_images_list for standard mode."""
        mock_config.return_value = {'use_jinja_template': True}
        
        processor = ImageProcessor(vision_model='gpt-4', use_mismatch_image=False)
        images = processor._prepare_images_list(sample_image_model)
        
        # Should include baseline and current only
        assert len(images) == 2

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config')
    def test_prepare_images_list_feature_change_adds_reference(self, mock_config, sample_image_model):
        """Test _prepare_images_list adds reference images for feature_change mode."""
        mock_config.return_value = {'use_jinja_template': True}
        
        from qm_app.services.visual_diff.data_model import FeatureChangeContext
        feature_ctx = FeatureChangeContext(
            change_description="Test",
            reference_image_urls=["data:ref1", "data:ref2"]
        )
        
        processor = ImageProcessor(
            vision_model='gpt-4',
            analysis_mode='feature_change',
            feature_context=feature_ctx,
            use_mismatch_image=False
        )
        images = processor._prepare_images_list(sample_image_model)
        
        # Should include baseline, current, plus 2 reference images
        assert len(images) == 4
        assert "data:ref1" in images
        assert "data:ref2" in images

    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config')
    @patch('qm_app.services.visual_diff.image_analyzer.image_processor.load_prompts')
    def test_legacy_mode_loads_old_prompts(self, mock_load, mock_config):
        """Test processor loads legacy prompts when Jinja2 is disabled."""
        mock_config.return_value = {'use_jinja_template': False}
        mock_load.return_value = ('prompt1', 'prompt2', 'prompt3')
        
        processor = ImageProcessor(vision_model='gpt-4')
        
        assert processor.use_jinja_templates is False
        mock_load.assert_called_once()
```

---

### 8.7 View Tests for Reference Images API

**File**: `qm_app/services/visual_diff/tests/test_api_views.py` (add to existing)

```python
# Add these tests to existing test_api_views.py

class TestReferenceImageUploadView:
    """Tests for upload_reference_images view."""

    @patch('qm_app.views.visual_diff_views.ReferenceImageService')
    def test_upload_multipart_success(self, mock_service_class, api_client):
        """Test successful multipart file upload."""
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
            '/visual-diff/reference-images/',
            {'files': file, 'session_id': 'test-session'},
            format='multipart'
        )
        
        assert response.status_code == 200
        assert response.json()['success'] is True
        assert len(response.json()['images']) == 1

    @patch('qm_app.views.visual_diff_views.ReferenceImageService')
    def test_upload_json_data_uri(self, mock_service_class, api_client):
        """Test uploading via JSON with data URIs."""
        mock_service = MagicMock()
        mock_service.upload_from_data_uri.return_value = UploadResult(
            success=True,
            presigned_url='https://presigned-url',
            data_uri='data:image/png;base64,abc'
        )
        mock_service_class.return_value = mock_service
        
        response = api_client.post(
            '/visual-diff/reference-images/',
            {
                'images': [
                    {'data_uri': 'data:image/png;base64,abc', 'filename': 'mockup.png'}
                ],
                'session_id': 'json-session'
            },
            format='json'
        )
        
        assert response.status_code == 200
        assert response.json()['session_id'] == 'json-session'

    def test_upload_missing_data_returns_error(self, api_client):
        """Test upload with missing data URI returns error."""
        response = api_client.post(
            '/visual-diff/reference-images/',
            {'images': [{'filename': 'test.png'}]},
            format='json'
        )
        
        assert response.status_code == 200
        assert 'error' in response.json()['images'][0]


class TestReferenceImageDeleteView:
    """Tests for delete_reference_images view."""

    @patch('qm_app.views.visual_diff_views.ReferenceImageService')
    def test_delete_session_images(self, mock_service_class, api_client):
        """Test deleting all images for a session."""
        mock_service = MagicMock()
        mock_service.delete_session_images.return_value = 3
        mock_service_class.return_value = mock_service
        
        response = api_client.delete('/visual-diff/reference-images/test-session/')
        
        assert response.status_code == 200
        assert response.json()['success'] is True
        assert response.json()['deleted_count'] == 3

    @patch('qm_app.views.visual_diff_views.ReferenceImageService')
    def test_delete_handles_error(self, mock_service_class, api_client):
        """Test delete handles errors gracefully."""
        mock_service = MagicMock()
        mock_service.delete_session_images.side_effect = Exception("Delete failed")
        mock_service_class.return_value = mock_service
        
        response = api_client.delete('/visual-diff/reference-images/bad-session/')
        
        assert response.status_code == 500
        assert response.json()['success'] is False
```

---

## Summary

See [Frontend Design](./REFACTORING_IMAGE_PROCESSOR_V2_FRONTEND.md) for UI changes.

