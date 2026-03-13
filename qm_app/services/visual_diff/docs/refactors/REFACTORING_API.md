# Visual Diff Service - API Design

**Related**: [Refactoring DESIGN](./REFACTORING_DESIGN.md)

## Overview

This document describes the API endpoints for the Visual Diff Service, including the updated analysis endpoint and new report history endpoints.

## API Endpoints

### 1. Start Analysis (Updated)

**Endpoint**: `POST /visual-diff/analyze/`

#### Request Serializer

```python
from rest_framework import serializers

class VisualDiffAnalysisRequestSerializer(serializers.Serializer):
    jenkins_url = serializers.URLField(required=True)
    username = serializers.CharField(required=False, allow_blank=True)
    api_token = serializers.CharField(required=False, allow_blank=True)
    max_jobs = serializers.IntegerField(
        required=False,
        min_value=1,
        max_value=100,
        default=10
    )
    cache_enabled = serializers.BooleanField(default=True)  # Single toggle
    vision_model = serializers.CharField(
        default='qwen/qwen3-vl-8b-instruct'
    )
    
    def validate_jenkins_url(self, value):
        """Validate Jenkins URL for SSRF prevention"""
        from urllib.parse import urlparse
        
        parsed = urlparse(value)
        if parsed.scheme not in ['http', 'https']:
            raise serializers.ValidationError("Invalid URL scheme")
        
        # Whitelist Jenkins domains
        allowed_domains = ['ci-master.labs.microstrategy.com']
        if not any(domain in parsed.netloc for domain in allowed_domains):
            raise serializers.ValidationError("Domain not whitelisted")
        
        return value
```

#### View Implementation

```python
from rest_framework.views import APIView
from rest_framework.response import Response
from qm_app.services.visual_diff.tasks import visual_diff_analysis_task

class VisualDiffAnalysisView(APIView):
    def post(self, request):
        """Start visual diff analysis task"""
        serializer = VisualDiffAnalysisRequestSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)
        
        data = serializer.validated_data
        
        # Start Celery task
        task = visual_diff_analysis_task.delay(
            jenkins_url=data['jenkins_url'],
            username=data.get('username'),
            api_token=data.get('api_token'),
            max_jobs=data.get('max_jobs'),
            cache_enabled=data['cache_enabled'],
            vision_model=data['vision_model']
        )
        
        return Response({
            'status': 'started',
            'task_id': task.id,
            'message': 'Visual diff analysis started'
        })
```

#### Request Example

```json
{
  "jenkins_url": "http://ci-master.labs.microstrategy.com/view/TEST/",
  "username": "user",
  "api_token": "token123",
  "max_jobs": 10,
  "cache_enabled": true,
  "vision_model": "qwen/qwen3-vl-8b-instruct"
}
```

#### Response Example

```json
{
  "status": "started",
  "task_id": "abc123-def456-ghi789",
  "message": "Visual diff analysis started"
}
```

---

### 2. Task Status (Updated)

**Endpoint**: `GET /visual-diff/task-status/<task_id>/`

#### View Implementation

```python
from celery.result import AsyncResult

class VisualDiffTaskStatusView(APIView):
    def get(self, request, task_id):
        """Get task status from Celery"""
        task = AsyncResult(task_id)
        
        if task.state == 'PENDING':
            response = {
                'status': 'pending',
                'progress': 0,
                'message': 'Task is waiting to start...'
            }
        elif task.state == 'PROGRESS':
            response = {
                'status': 'running',
                'progress': task.info.get('progress', 0),
                'message': task.info.get('message', '')
            }
        elif task.state == 'SUCCESS':
            # Get result from cache
            from qm_app.services.cache_service.cache_utils import safe_cache_get
            result = safe_cache_get(f'visual_diff_result:{task_id}')
            
            response = {
                'status': 'completed',
                'progress': 100,
                'message': 'Analysis completed',
                'report': result or task.result
            }
        elif task.state == 'FAILURE':
            response = {
                'status': 'failed',
                'progress': 0,
                'message': 'Analysis failed',
                'error': str(task.info)
            }
        else:
            response = {
                'status': task.state.lower(),
                'progress': 0,
                'message': f'Task state: {task.state}'
            }
        
        return Response(response)
```

#### Response Examples

**Pending**:
```json
{
  "status": "pending",
  "progress": 0,
  "message": "Task is waiting to start..."
}
```

**Running**:
```json
{
  "status": "running",
  "progress": 55,
  "message": "Analyzing with AI..."
}
```

**Completed**:
```json
{
  "status": "completed",
  "progress": 100,
  "message": "Analysis completed",
  "report": {
    "report_id": 123,
    "total_tests": 50,
    "failed_tests": 5,
    ...
  }
}
```

---

### 3. Report History List (NEW)

**Endpoint**: `GET /visual-diff/reports/`

#### Request Parameters

- `page` (optional): Page number (default: 1)
- `page_size` (optional): Results per page (default: 20)
- `jenkins_url` (optional): Filter by Jenkins URL (partial match)

#### Serializer

```python
from rest_framework import serializers

class VisualDiffReportListSerializer(serializers.Serializer):
    """Serializer for report list response"""
    id = serializers.IntegerField()
    jenkins_url = serializers.CharField()
    vision_model = serializers.CharField()
    total_tests = serializers.IntegerField()
    failed_tests = serializers.IntegerField()
    passed_tests = serializers.IntegerField()
    needs_review_tests = serializers.IntegerField()
    total_differences = serializers.IntegerField()
    total_groups = serializers.IntegerField()
    analyzed_at = serializers.DateTimeField()
```

#### View Implementation

```python
from rest_framework.views import APIView
from rest_framework.response import Response
from django.core.paginator import Paginator

class VisualDiffReportListView(APIView):
    """List historical analysis reports with pagination"""
    
    def get(self, request):
        from qm_app.models.visual_diff_models import VisualDiffAnalysisReport
        
        # Query parameters
        page = int(request.GET.get('page', 1))
        page_size = int(request.GET.get('page_size', 20))
        jenkins_url = request.GET.get('jenkins_url')
        
        # Build query
        queryset = VisualDiffAnalysisReport.objects.all()
        if jenkins_url:
            queryset = queryset.filter(jenkins_url__icontains=jenkins_url)
        
        # Paginate
        paginator = Paginator(queryset, page_size)
        page_obj = paginator.get_page(page)
        
        # Serialize
        serializer = VisualDiffReportListSerializer(page_obj, many=True)
        
        return Response({
            'reports': serializer.data,
            'total': paginator.count,
            'page': page,
            'total_pages': paginator.num_pages
        })
```

#### Response Example

```json
{
  "reports": [
    {
      "id": 123,
      "jenkins_url": "http://ci-master.labs.microstrategy.com/view/TEST/",
      "vision_model": "qwen/qwen3-vl-8b-instruct",
      "total_tests": 50,
      "failed_tests": 5,
      "passed_tests": 40,
      "needs_review_tests": 5,
      "total_differences": 15,
      "total_groups": 10,
      "analyzed_at": "2025-12-07T10:30:00Z"
    }
  ],
  "total": 45,
  "page": 1,
  "total_pages": 3
}
```

---

### 4. Report Detail (NEW)

**Endpoint**: `GET /visual-diff/reports/<report_id>/`

#### Request Parameters

- `expiry` (optional): Presigned URL expiry time in seconds (default: 3600 = 1 hour)

#### View Implementation

```python
from rest_framework.views import APIView
from rest_framework.response import Response

class VisualDiffReportDetailView(APIView):
    """Get detailed report with test analyses and image URLs"""
    
    def get(self, request, report_id):
        from qm_app.services.visual_diff.db_utils import get_report_with_details
        
        # Get presigned URL expiry from query params (default: 1 hour)
        expiry = int(request.GET.get('expiry', 3600))
        
        # Use db_utils function to retrieve report with all details
        report_data = get_report_with_details(
            report_id=report_id,
            generate_presigned_urls=True,
            presigned_url_expiry=expiry
        )
        
        if not report_data:
            return Response({'error': 'Report not found'}, status=404)
        
        return Response(report_data)
```

#### Response Example

```json
{
  "id": 123,
  "jenkins_url": "http://ci-master.labs.microstrategy.com/view/TEST/",
  "vision_model": "qwen/qwen3-vl-8b-instruct",
  "total_tests": 50,
  "failed_tests": 5,
  "passed_tests": 40,
  "needs_review_tests": 5,
  "total_differences": 15,
  "total_groups": 10,
  "category_counts": {...},
  "severity_distribution": {...},
  "group_stats": {...},
  "analyzed_at": "2025-12-07T10:30:00Z",
  "test_analyses": [
    {
      "id": 456,
      "test_id": "test_001",
      "scenario": "login_flow",
      "result": "failed",
      "images": [
        {
          "screenshot_name": "login_page",
          "expected_url": "https://...",
          "actual_url": "https://...",
          "mismatch_url": "https://..."
        }
      ]
    }
  ]
}
```

---

## URL Configuration

### File: `qm_app/urls/visual_diff_urls.py`

```python
from django.urls import path
from qm_app.views.visual_diff_views import (
    VisualDiffAnalysisView,
    VisualDiffTaskStatusView,
    VisualDiffReportListView,
    VisualDiffReportDetailView,
)

app_name = 'visual_diff'

urlpatterns = [
    # Analysis endpoints
    path('analyze/', VisualDiffAnalysisView.as_view(), name='analyze'),
    path('task-status/<str:task_id>/', VisualDiffTaskStatusView.as_view(), name='task-status'),
    
    # Report history endpoints
    path('reports/', VisualDiffReportListView.as_view(), name='report-list'),
    path('reports/<int:report_id>/', VisualDiffReportDetailView.as_view(), name='report-detail'),
]
```

### Integration with Main URLs

**File**: `qm_app/urls.py`

```python
from django.urls import path, include

urlpatterns = [
    # ... existing patterns ...
    
    # Visual Diff endpoints
    path('visual-diff/', include('qm_app.urls.visual_diff_urls')),
]
```

## Security Considerations

1. **SSRF Prevention**: Jenkins URL validation with domain whitelist
2. **Authentication**: Add authentication decorators as needed
3. **Rate Limiting**: Consider adding rate limiting for analysis endpoint
4. **Input Validation**: DRF serializers validate all inputs
5. **Error Handling**: Proper error responses with appropriate status codes
