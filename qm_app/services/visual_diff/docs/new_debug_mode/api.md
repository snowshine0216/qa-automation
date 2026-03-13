# Debug Mode - API Design

## Table of Contents
1. [Overview](#overview)
2. [Endpoints Summary](#endpoints-summary)
3. [Debug Analysis Endpoint](#debug-analysis-endpoint)
4. [Report Endpoints](#report-endpoints)
5. [Serializers](#serializers)
6. [Error Handling](#error-handling)
7. [API View Implementation](#api-view-implementation)
8. [Data Model Integration](#data-model-integration)
9. [Implementation Checklist](#implementation-checklist)


---

## Overview

This document details the API layer implementation for Debug Mode, including:
- New debug analysis endpoint (`POST /api/debug-analyze/`)
- Updated report endpoints for debug mode support with cost metrics
- Request/Response serializers
- Error handling patterns

> **Phase 1 Scope**: Only URL input is supported for baseline/actual/mismatch images. File upload will be added in future phases.

---

## Endpoints Summary

| Endpoint | Method | Description | Auth |
|----------|--------|-------------|------|
| `/visual-diff/api/debug-analyze/` | POST | Start debug mode analysis | AllowAny |
| `/visual-diff/api/reports/` | GET | List reports (filter by `analysis_mode`, includes `cost_metrics`) | AllowAny |
| `/visual-diff/api/reports/<id>/` | GET | Get report detail with debug metrics and `cost_metrics` | AllowAny |
| `/visual-diff/task-status/<task_id>/` | GET | Get analysis task status | AllowAny |

---

## Debug Analysis Endpoint

### `POST /visual-diff/api/debug-analyze/`

Start debug mode analysis with image URLs. No Jenkins URL required.

#### Request Headers

```
Content-Type: application/json
X-CSRFToken: <csrf_token>
```

#### Request Body (Phase 1 - URL Only)

```json
{
    "analysis_mode": "debug",
    "baseline_image_url": "https://jenkins.example.com/baseline.png",
    "actual_image_url": "https://jenkins.example.com/actual.png",
    "mismatch_image_url": null,
    "feature_context": {
        "change_description": "UI redesign verification",
        "reference_image_urls": ["dataruis"], // should be data uri format
        "minio_object_keys": []
    },
    "test_name": "My Debug Test",
    "vision_model": "openai/gpt-5.1-codex-mini"
}
```

#### Field Descriptions

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `analysis_mode` | string | Yes | Must be `"debug"` |
| `baseline_image_url` | string | Conditional | URL for baseline image (required if no mismatch) |
| `actual_image_url` | string | Conditional | URL for actual/current image (required if no mismatch) |
| `mismatch_image_url` | string | Conditional | URL for mismatch/diff image (required if no baseline+actual) |
| `feature_context` | object | No | Optional context (see Feature Context Object) |
| `test_name` | string | No | Test case name (default: `"Debug Analysis"`) |
| `vision_model` | string | No | Vision model to use (default: `"openai/gpt-5.1-codex-mini"`) |

#### Feature Context Object

| Field | Type | Description |
|-------|------|-------------|
| `change_description` | string | Description of expected changes |
| `reference_image_urls` | array[string] | Reference image data uris (from existing upload) |
| `minio_object_keys` | array[string] | Reference image MinIO keys (from existing upload) |

#### Validation Rules

```
Valid combinations:
✓ baseline_image_url + actual_image_url
✓ mismatch_image_url only

Invalid combinations:
✗ baseline only (no actual)
✗ actual only (no baseline)
✗ no images at all
```

#### Response (202 Accepted)

```json
{
    "status": "started",
    "task_id": "abc123-def456-ghi789",
    "message": "Debug analysis started"
}
```

#### Response (400 Bad Request)

```json
{
    "error": "Validation failed",
    "details": {
        "non_field_errors": [
            "Either (baseline + actual) or mismatch image URL is required."
        ]
    }
}
```

#### Response (500 Internal Server Error)

```json
{
    "error": "Failed to start debug analysis",
    "details": "Connection failed"
}
```

---

## Report Endpoints

### `GET /visual-diff/api/reports/`

List analysis reports with optional filtering by analysis mode. **Includes cost metrics for each report.**

#### Query Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `analysis_mode` | string | Filter by mode: `"standard"`, `"regression"`, `"feature_change"`, `"debug"` |
| `page` | int | Page number for pagination |
| `page_size` | int | Items per page (default: 20) |

#### Example Request

```
GET /visual-diff/api/reports/?analysis_mode=debug&page=1&page_size=10
```

#### Response (with cost_metrics)

```json
{
    "count": 42,
    "next": "/visual-diff/api/reports/?analysis_mode=debug&page=2",
    "previous": null,
    "results": [
        {
            "id": 123,
            "analysis_mode": "debug",
            "analysis_mode_display": "Debug",
            "test_name": "My Debug Test",
            "created_at": "2025-12-17T10:30:00Z",
            "vision_model": "openai/gpt-5.1-codex-mini",
            "total_tests": 1,
            "passed_tests": 0,
            "failed_tests": 1,
            "total_differences": 3,
            "has_feature_context": true,
            "cost_metrics": {
                "test_count": 1,
                "prompt_tokens": 2870,
                "completion_tokens": 2922,
                "total_tokens": 5792,
                "response_time_ms": 3086,
                "model_used": "openai/gpt-5.1-codex-mini",
                "estimated_cost_usd": 0.0065615
            }
        }
    ]
}
```

### `GET /visual-diff/api/reports/<id>/`

Get detailed report with debug metrics and cost information.

#### Response (Debug Mode Report with cost_metrics)

```json
{
    "id": 123,
    "analysis_mode": "debug",
    "analysis_mode_display": "Debug",
    "test_name": "My Debug Test",
    "created_at": "2025-12-17T10:30:00Z",
    "vision_model": "openai/gpt-5.1-codex-mini",
    "statistics": {
        "total_tests": 1,
        "total_differences": 3,
        "tests_with_issues": 1,
        "tests_passed": 0
    },
    "feature_context": {
        "change_description": "Testing button style changes",
        "minio_object_keys": ["ref-abc123/reference.png"],
        "reference_image_urls": ["https://minio.example.com/signed-url..."]
    },
    "cost_metrics": {
       "test_count": 1,
       "prompt_tokens": 2870,
       "completion_tokens": 2922,
       "total_tokens": 5792,
       "response_time_ms": 3086,
       "model_used": "openai/gpt-5.1-codex-mini",
       "estimated_cost_usd": 0.0065615
    },
    "test_analyses": [
        {
            "id": 456,
            "test_id": "debug-abc123-def456",
            "scenario": "My Debug Test",
            "test_url": "debug://abc123-def456",
            "total_differences": 3,
            "severity": "high",
            "test_likely_passed": false,
            "needs_human_review": true,
            "cost_metrics": {
                "prompt_tokens": 2870,
                "completion_tokens": 2922,
                "total_tokens": 5792,
                "response_time_ms": 3086,
                "model_used": "openai/gpt-5.1-codex-mini",
                "estimated_cost_usd": 0.0065615,
                "image_count": 2
            },
            "differences": [
                {
                    "type": "LAYOUT",
                    "description": "Button position shifted 10px to the right",
                    "severity": "high"
                }
            ],
            "images": [...]
        }
    ]
}
```

---

## Serializers

### File: `qm_app/serializers/visual_diff_serializers.py`

#### VisualDiffFeatureContextSerializer

```python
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
        child=serializers.URLField(),
        required=False,
        default=list,
        help_text="Reference image URLs"
    )
    minio_object_keys = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list,
        help_text="Reference image MinIO keys (from existing upload)"
    )
```

#### VisualDiffDebugAnalysisRequestSerializer

```python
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
```

#### CostMetricsSerializer

```python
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
```

---

## Error Handling

### Error Response Format

All API errors follow a consistent format:

```json
{
    "error": "Short error description",
    "details": "Detailed error message or validation errors object"
}
```

### HTTP Status Codes

| Status | Description | Use Case |
|--------|-------------|----------|
| 200 | OK | Successful GET request |
| 202 | Accepted | Analysis task started successfully |
| 400 | Bad Request | Validation failed |
| 404 | Not Found | Resource not found |
| 500 | Internal Server Error | Server-side error |

### Common Error Scenarios

| Scenario | Status | Error Message |
|----------|--------|---------------|
| Missing images | 400 | "Either (baseline + actual) or mismatch image URL is required" |
| Invalid URL | 400 | "Enter a valid URL." |
| Image download failed | 500 | "Failed to download image from URL" |

---

## API View Implementation

### File: `qm_app/views/visual_diff_views/api_views.py`

#### DebugAnalysisAPIView

```python
class DebugAnalysisAPIView(APIView):
    """
    POST /visual-diff/api/debug-analyze/
    
    Start debug mode analysis with image URLs (Phase 1).
    
    Request:
        Uses DebugAnalysisRequest which contains:
        - baseline_image_url, actual_image_url, mismatch_image_url
        - feature_context: Optional FeatureChangeContext for reference images
        - test_name: Name for the test case
        - vision_model: Vision model to use
    
    Response:
        {
            "status": "started",
            "task_id": "abc123-def456",
            "message": "Debug analysis started"
        }
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        """Start debug mode analysis."""
        try:
            data = request.data
            
            # Use serializer for validation
            serializer = VisualDiffDebugAnalysisRequestSerializer(data=data)
            if not serializer.is_valid():
                return Response({
                    'error': 'Validation failed',
                    'details': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            validated_data = serializer.validated_data
            
            # Build DebugAnalysisRequest from validated data
            from qm_app.services.visual_diff.data_model import (
                DebugAnalysisRequest,
                FeatureChangeContext,
            )
            
            debug_request = DebugAnalysisRequest.from_dict(validated_data)
            
            # Additional validation
            if not debug_request.is_valid():
                return Response({
                    'error': 'Validation failed',
                    'details': debug_request.get_validation_error()
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Start Celery task for debug analysis
            from qm_app.services.visual_diff.tasks import debug_analysis_task
            task = debug_analysis_task.delay(
                baseline_image_url=validated_data.get('baseline_image_url'),
                actual_image_url=validated_data.get('actual_image_url'),
                mismatch_image_url=validated_data.get('mismatch_image_url'),
                feature_context=validated_data.get('feature_context', {}),
                test_name=validated_data.get('test_name', 'Debug Analysis'),
                vision_model=validated_data.get('vision_model', 'openai/gpt-5.1-codex-mini'),
            )
            
            logger.info(f"Started debug analysis task: {task.id}")
            
            return Response({
                'status': 'started',
                'task_id': task.id,
                'message': 'Debug analysis started'
            }, status=status.HTTP_202_ACCEPTED)
            
        except Exception as e:
            logger.error(f"Failed to start debug analysis: {e}", exc_info=True)
            return Response({
                'error': 'Failed to start debug analysis',
                'details': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
```

### URL Configuration

Update `qm_app/urls/visual_diff_urls.py`:

```python
from qm_app.views.visual_diff_views.api_views import (
    VisualDiffAnalysisAPIView,
    DebugAnalysisAPIView,  # NEW
    # ... other imports
)

urlpatterns = [
    # Existing endpoints
    path('api/analyze/', VisualDiffAnalysisAPIView.as_view(), name='vd-api-analyze'),
    
    # New debug endpoint
    path('api/debug-analyze/', DebugAnalysisAPIView.as_view(), name='vd-api-debug-analyze'),
    
    # ... other patterns
]
```

---

## Implementation Checklist

### Phase 1: Serializers
- [ ] Create `VisualDiffFeatureContextSerializer`  
- [ ] Create `VisualDiffDebugAnalysisRequestSerializer` (URL-only)
- [ ] Create `CostMetricsSerializer`
- [ ] Add validation tests for serializers

### Phase 2: Debug Analysis Endpoint
- [ ] Create `DebugAnalysisAPIView` class
- [ ] Implement request validation using serializer
- [ ] Build `DebugAnalysisRequest` from validated data
- [ ] Integrate with `debug_analysis_task` Celery task
- [ ] Add error handling and logging

### Phase 3: Report Endpoints with Cost Metrics
- [ ] Update `get_reports_list` to include `cost_metrics` (per be-cost-track-3.md)
- [ ] Update `get_report_with_details` to include `cost_metrics` at report and test level
- [ ] Ensure `cost_metrics` is returned in API responses

### Phase 4: URL Configuration
- [ ] Add `path('api/debug-analyze/', ...)` to `visual_diff_urls.py`
- [ ] Update Swagger/OpenAPI documentation (if applicable)

### Phase 5: Testing
- [ ] Unit tests for all serializers
- [ ] Integration tests for debug analysis endpoint
- [ ] Verify cost_metrics in report list and detail responses
- [ ] End-to-end test with real images

---

## Data Model Integration

**Note**: The API layer uses data models from `qm_app/services/visual_diff/data_model.py`.

Key models reused:
- `FeatureChangeContext` - Contains reference images and change description
- `DebugAnalysisRequest` - URL-based request for debug mode (Phase 1)
- `OpenRouterUsageMetrics` - Cost metrics from be-cost-track.md

See **[backend.md](./backend.md)** for full data model documentation.
See **[be-cost-track-3.md](./be-cost-track-3.md)** for cost metrics retrieval implementation.

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-17 | AI Assistant | Initial API design document |
| 1.1 | 2025-12-17 | AI Assistant | Added API View implementations, URL configuration |
| 1.2 | 2025-12-17 | AI Assistant | Phase 1 simplification: URL-only input for baseline/actual/mismatch, added cost_metrics to reports, removed file upload endpoint |

