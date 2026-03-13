# Debug Mode - Design Overview

## Table of Contents
1. [Overview](#overview)
2. [Purpose & Motivation](#purpose--motivation)
3. [Feature Summary](#feature-summary)
4. [User Workflow](#user-workflow)
5. [Validation Rules](#validation-rules)
6. [Comparison with Feature Change Mode](#comparison-with-feature-change-mode)
7. [Architecture Overview](#architecture-overview)
8. [Cost & Performance Tracking](#cost--performance-tracking)
9. [Dependencies](#dependencies)

---

## Overview

The **Debug Mode** is a new analysis mode for the Visual Diff service that allows users to manually upload images (baseline, actual, mismatch, and optional reference images) for analysis **without requiring a Jenkins job/view URL**. This mode is designed for debugging, testing, and ad-hoc image comparison scenarios where Jenkins integration is not needed.

### Analysis Modes Summary

| Mode | Jenkins Required | Image Source | Use Case |
|------|-----------------|--------------|----------|
| Standard | ✅ Yes | Scraped from Jenkins | Normal CI/CD visual regression |
| Regression | ✅ Yes | Scraped from Jenkins | Strict regression testing |
| Feature Change | ✅ Yes | Scraped + Reference uploads | Intentional UI changes |
| **Debug** (NEW) | ❌ No | **All manually uploaded** | Debugging, testing, ad-hoc comparison |

---

## Purpose & Motivation

### Problem Statement
Currently, all visual diff analysis modes require a valid Jenkins job/view URL to scrape test images. This limitation prevents users from:
1. **Debugging** - Testing the analysis pipeline with specific images
2. **Ad-hoc Comparison** - Comparing arbitrary images without a Jenkins setup
3. **Troubleshooting** - Diagnosing analysis issues without re-running CI pipelines
4. **Demo/Training** - Demonstrating the tool without Jenkins access

### Solution
Debug Mode allows users to:
- Upload baseline, actual, mismatch, and reference images directly
- Skip Jenkins scraping entirely
- Get detailed cost/performance metrics for the analysis
- Re-run analysis on previously uploaded images

---

## Feature Summary

### Image Input Methods

**Phase 1 Scope**: Users provide images via **URL input only**.

> **Future Enhancement**: In future phases, we will add file upload functionality, allowing users to upload images directly from their local machine.

| Input Method | Description | Phase | Status |
|--------------|-------------|-------|--------|
| **URL** | Enter image URL directly | Phase 1 | ✅ Supported |
| **File Upload** | Upload image file from local machine | Future | 🔜 Planned |

### Image Requirements

| Image Type | Required | Max Count | Input Method | Notes |
|------------|----------|-----------|--------------|-------|
| Baseline | Conditional* | 1 | URL | Required if no mismatch |
| Actual | Conditional* | 1 | URL | Required if no mismatch |
| Mismatch | Conditional* | 1 | URL | Required if no baseline+actual |
| Reference | Optional | Multiple | URL | Additional context images |

*Validation Rule: Either (baseline + actual) OR (mismatch) must be provided.

### Input Fields (Phase 1 - URL Only)

```
┌─────────────────────────────────────────────────────────────────────┐
│  Debug Mode Analysis                                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Baseline Image URL:                                                 │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ https://jenkins.example.com/baseline.png   [Validate ✓]     │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  Actual Image URL:                                                   │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ https://jenkins.example.com/actual.png     [Validate ✓]     │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  Mismatch Image URL: (Optional if baseline + actual provided)       │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ (Leave empty if not applicable)                             │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  Reference Image URLs: (Optional - multiple allowed)                 │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ https://example.com/reference1.png                          │    │
│  │ https://example.com/reference2.png                          │    │
│  │ [+ Add Reference URL]                                       │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  Expected Changes Description: (Optional)                            │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ Describe expected visual differences...                     │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  Test Name: [My Debug Test_________________________]                 │
│                                                                      │
│                │
│                                                                      │
│  [🚀 Start Analysis]                                                 │
└─────────────────────────────────────────────────────────────────────┘
```

### URL Validation

When URL input mode is selected:
- Frontend validates URL accessibility via image load test
- Shows validation status: `[Validate ✓]` or `[✗ Not accessible]`
- Backend uses `ImageConvertService` to convert and store in MinIO

---

## User Workflow

### Step 1: Mode Selection
1. User navigates to `/visual-diff/` page
2. User selects **"Debug"** from the analysis mode dropdown
3. UI updates to show debug-specific form (hides Jenkins URL field)

### Step 2: Image URL Input
1. For each image type (baseline, actual, mismatch), user enters the image URL directly
2. Frontend validates URL accessibility via image load test
3. Shows validation status: `[Validate ✓]` or `[✗ Not accessible]`

4. **Image Combination Rules** (shown via tooltip on info icon ⓘ):
   - **Option A**: Provide baseline + actual image URLs
   - **Option B**: Provide mismatch image URL only
   - **Optional**: Add reference image URLs and expected change description

5. **Validation**:
   - If image combination rules not met → toast message appears
   - Submit button disabled until valid combination is provided

### Step 3: Analysis Request
1. User clicks "Start Analysis"
2. Frontend validates:
   - Either (baseline + actual) OR (mismatch) URL is provided
   - Validates all provided URLs are accessible
3. Frontend sends analysis request to **new debug API endpoint**

#### New Debug Analysis API Endpoint

**Endpoint**: `POST /visual-diff/api/debug-analyze/`

This is a new dedicated endpoint for debug mode analysis. Unlike the standard analyze endpoint, it does not require `jenkins_url`.

#### Request Body Structure (Phase 1 - URL Only)

**Request Body**:
```json
{
    "analysis_mode": "debug",
    "baseline_image_url": "https://jenkins.example.com/baseline.png",
    "actual_image_url": "https://jenkins.example.com/actual.png",
    "mismatch_image_url": null,
    "feature_context": {
        "change_description": "Optional description of expected changes",
        "reference_image_urls": ["https://example.com/reference.png"]
    },
    "test_name": "My Debug Test",
    "vision_model": "qwen/qwen3-vl-8b-instruct"
}
```

**Request Fields**:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `analysis_mode` | string | Yes | Should be "debug" |
| `baseline_image_url` | string | Conditional* | URL for baseline image |
| `actual_image_url` | string | Conditional* | URL for actual image |
| `mismatch_image_url` | string | Conditional* | URL for mismatch image |
| `feature_context` | object | No | Optional context (see below) |
| `test_name` | string | No | Name for the test case |
| `vision_model` | string | No | Vision model to use |

*Either (baseline_image_url + actual_image_url) OR mismatch_image_url must be provided.

**FeatureChangeContext Fields** (reused from feature change mode):

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `change_description` | string | No | Description of expected changes |
| `reference_image_urls` | array | No | URLs to reference images |

**Backend Processing Flow (Phase 1 - URL Only)**:

```
┌─────────────────┐
│ Receive Request │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    For each image URL:                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  Has URL?  ──Yes──▶  Call ImageConvertService.convert_and_store()  │
│     │                         │                                     │
│     │                         ▼                                     │
│     │               Store in MinIO, get minio_key & data_uri        │
│     │                                                               │
│    No                                                               │
│     │                                                               │
│     ▼                                                               │
│  Skip this image (not provided)                                     │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────┐
│ Create ImageModel with populated data_uri fields                    │
│ Continue to Vision API analysis                                     │
└─────────────────┘
```

**Response (202 Accepted)**:
```json
{
    "status": "started",
    "task_id": "abc123-def456-ghi789",
    "message": "Debug analysis started"
}
```

**Backend Data Model**: The API request is parsed into a `DebugAnalysisRequest` class which:
- Uses direct URL fields (`baseline_image_url`, `actual_image_url`, `mismatch_image_url`)
- Reuses `FeatureChangeContext` for reference images and change description
- `test_name`, `vision_model` → Direct fields on `DebugAnalysisRequest`

See [backend.md](./backend.md) for full `DebugAnalysisRequest` implementation.

#### New Serializer: `VisualDiffDebugAnalysisRequestSerializer`

**File**: `qm_app/serializers/visual_diff_serializers.py`

```python
class VisualDiffFeatureContextSerializer(serializers.Serializer):
    """
    Serializer for feature context (maps to FeatureChangeContext).
    Uses URL input only for Phase 1.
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


class VisualDiffDebugAnalysisRequestSerializer(serializers.Serializer):
    """Serializer for debug mode analysis request (Phase 1 - URL only)"""
    
    analysis_mode = serializers.CharField(
        default='debug',
        help_text="Analysis mode (should be 'debug' for this endpoint)"
    )
    baseline_image_url = serializers.URLField(
        required=False,
        allow_null=True,
        allow_blank=True,
        help_text="URL for baseline image"
    )
    actual_image_url = serializers.URLField(
        required=False,
        allow_null=True,
        allow_blank=True,
        help_text="URL for actual/current image"
    )
    mismatch_image_url = serializers.URLField(
        required=False,
        allow_null=True,
        allow_blank=True,
        help_text="URL for mismatch image"
    )
    feature_context = VisualDiffFeatureContextSerializer(
        required=False,
        help_text="Feature context with reference images (maps to FeatureChangeContext)"
    )
    test_name = serializers.CharField(
        required=False,
        default="Debug Analysis",
        help_text="Name for the debug test case"
    )
    vision_model = serializers.CharField(
        default='qwen/qwen3-vl-8b-instruct',
        help_text="Vision model to use for analysis"
    )
    
    def validate(self, data):
        """
        Validate that either (baseline + actual) OR mismatch URL is provided.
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

#### New API View: `DebugAnalysisAPIView`

**File**: `qm_app/views/visual_diff_views/api_views.py`

```python
class DebugAnalysisAPIView(APIView):
    """
    POST /visual-diff/api/debug-analyze/
    
    Start debug mode analysis with manually uploaded images.
    No Jenkins URL required.
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        """Start debug mode analysis."""
        serializer = VisualDiffDebugAnalysisRequestSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'error': 'Validation failed',
                'details': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        try:
            # Start Celery task for debug analysis
            task = debug_analysis_task.delay(
                debug_context=data['debug_context'],
                vision_model=data['vision_model']
            )
            
            return Response({
                'status': 'started',
                'task_id': task.id,
                'message': 'Debug analysis started'
            }, status=status.HTTP_202_ACCEPTED)
            
        except Exception as e:
            return Response({
                'error': 'Failed to start debug analysis',
                'details': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
```

#### URL Configuration Update

**File**: `qm_app/urls/visual_diff_urls.py`

```python
urlpatterns = [
    # Existing endpoints...
    path('api/analyze/', VisualDiffAnalysisAPIView.as_view(), name='vd-api-analyze'),
    
    # NEW: Debug mode endpoint
    path('api/debug-analyze/', DebugAnalysisAPIView.as_view(), name='vd-api-debug-analyze'),
]
```

### Step 4: Analysis Execution (Backend)
1. Backend receives request via `POST /visual-diff/api/debug-analyze/`
2. `debug_analysis_task` Celery task is triggered
3. **Skips Jenkins scraping step** entirely
4. Loads images from MinIO using object keys from `debug_context`
5. Creates synthetic test case from uploaded images
6. Passes images directly to vision AI for analysis
7. Extracts cost metrics from raw OpenRouter response using `OpenRouterUsageMetrics`
8. Generates report and saves to database

### Step 5: Report Display
1. Analysis results displayed with:
   - AI analysis findings
   - Difference categories
   - **Detailed cost metrics** (time, tokens, etc.) - displayed in dedicated section
2. Report saved to database with `analysis_mode: "debug"`
3. `debug_metrics` field stores `OpenRouterUsageMetrics` data (may need to update db to save this )

### Step 6: Report Reload (View History)
1. User views report from history list (filtered by `analysis_mode: "debug"`)
2. Previous images loaded via MinIO object keys → presigned URLs regenerated
3. Previous description and test_name pre-filled from stored `debug_context`
4. User can re-run analysis with same or modified inputs

---

## Validation Rules

### Frontend Validation (Phase 1 - URL Only)
```javascript
function validateDebugMode() {
    // Check baseline URL is valid
    const hasBaseline = baselineUrl && baselineUrlValid;
    
    // Check actual URL is valid
    const hasActual = actualUrl && actualUrlValid;
    
    // Check mismatch URL is valid
    const hasMismatch = mismatchUrl && mismatchUrlValid;
    
    // Rule: (baseline AND actual) OR (mismatch) must be provided
    if ((hasBaseline && hasActual) || hasMismatch) {
        return { valid: true };
    }
    
    return {
        valid: false,
        error: "Please provide either (Baseline + Actual) image URLs OR a Mismatch image URL."
    };
}

// URL validation helper
async function validateImageUrl(url) {
    return new Promise((resolve) => {
        const img = new Image();
        img.onload = () => resolve({ valid: true });
        img.onerror = () => resolve({ valid: false, error: 'Image load failed' });
        img.src = url;
        // Timeout after 5 seconds
        setTimeout(() => resolve({ valid: false, error: 'Timeout' }), 5000);
    });
}
```

### Backend Validation (Phase 1 - URL Only)
```python
def validate_debug_image_urls(data: dict) -> tuple[bool, str]:
    """
    Validate debug mode image URLs.
    """
    has_baseline = bool(data.get('baseline_image_url'))
    has_actual = bool(data.get('actual_image_url'))
    has_mismatch = bool(data.get('mismatch_image_url'))
    
    # Rule: (baseline AND actual) OR (mismatch)
    if (has_baseline and has_actual) or has_mismatch:
        return True, None
        
    return False, "Either (baseline + actual) or mismatch image URL is required"
```

---

## Comparison with Feature Change Mode

Debug Mode extends the concepts from Feature Change mode with key differences:

| Feature | Feature Change Mode | Debug Mode |
|---------|-------------------|------------|
| Jenkins URL | Required | **Not Required** |
| Test Images | Scraped from Jenkins | **Manually Uploaded** |
| Reference Images | Optional uploads | Optional uploads |
| Change Description | Optional | Optional |
| Cost Metrics | Standard | **Detailed** |
| Use Case | Intentional UI changes | Debugging/Testing |

### Reusable Components from Feature Change Mode
1. **Image Upload API** - refactored
2. **MinIO Storage Service** - For image persistence
3. **FeatureChangeContext** - Extended for debug mode

---

## Architecture Overview

### High-Level Flow (Phase 1 - URL Only)

```
                      ┌─────────────────────────────────────────────────────────────┐
                      │                      FRONTEND                               │
                      │  ┌─────────────────────────────────────────────────────┐    │
                      │  │  User enters image URLs directly                    │    │
                      │  │  - baseline_image_url                               │    │
                      │  │  - actual_image_url                                 │    │
                      │  │  - mismatch_image_url (optional)                    │    │
                      │  └─────────────────────────────────────────────────────┘    │
                      └─────────────────────────────────────────────────────────────┘
                                │
                                │ Validate URLs via image load test
                                ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           URL INPUT PATH                                             │
│                                                                                      │
│  1. Frontend validates URL accessible                                                │
│  2. Frontend stores URL in request                                                   │
│  3. On analysis start:                                                               │
│     → Backend calls ImageConvertService                                              │
│     → Download, convert, store in MinIO                                              │
│     → Get data_uri for AI analysis                                                   │
└─────────────────────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
                ┌───────────────────────────────┐
                │   POST /api/debug-analyze/    │
                │   {                           │
                │     baseline_image_url,       │
                │     actual_image_url,         │
                │     feature_context           │
                │   }                           │
                └───────────────────────────────┘
                                │
                                ▼
                ┌───────────────────────────────┐
                │      Debug Mode Analyzer      │
                │   - Process URLs via          │
                │     ImageConvertService       │
                │   - Skip Jenkins scraping     │
                └───────────────────────────────┘
                                │
                                ▼
                ┌───────────────────────────────┐
                │      Vision AI API            │
                │      (OpenRouter)             │
                │   - Analyze images            │
                │   - Return token usage        │
                └───────────────────────────────┘
                                │
                                ▼
                ┌───────────────────────────────┐
                │   Report Generator            │
                │   + OpenRouterUsageMetrics    │
                │   - Generate analysis report  │
                │   - Calculate cost metrics    │
                └───────────────────────────────┘
                                │
                                ▼
                ┌───────────────────────────────┐
                │   Save to Database            │
                │   - analysis_mode: "debug"    │
                │   - debug_metrics stored      │
                └───────────────────────────────┘
```

> **Future Enhancement**: In future phases, we will add a parallel "FILE UPLOAD PATH" to support direct image upload from users' local machines. The MinIO infrastructure is already in place to support this.

### Generalized Upload API

> **Note**: The upload endpoint is planned for **Phase 2** (future enhancement). Phase 1 uses URL input only.

**Future Endpoint**: `POST /api/uploads`

This endpoint will handle file uploads to MinIO storage for users who want to upload images from their local machine. For image files, it will automatically return presigned URLs.

### MinIO Storage Service Initialization

To simplify storage service usage across the codebase, we need to create a centralized initialization module.

**File**: `qm_app/services/storage/__init__.py`

```python
"""
Centralized MinIO Storage Service Module

Provides pre-initialized storage service instances for common use cases.
Callers can directly use these instances without manual initialization.

Usage:
    from qm_app.services.storage import visual_diff_storage, reference_image_storage
    
    # Direct usage without manual init
    visual_diff_storage.save_file(object_key, file_data, content_type)
"""

from functools import lru_cache
from django.conf import settings
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService


# IMPORTANT: Two different TTL concepts
# 1. ttl_days = Bucket lifecycle (file auto-deletion) - can be any positive int
# 2. presigned URL expiry = MUST be max 7 days (168 hours) - MinIO constraint!
MAX_PRESIGNED_URL_EXPIRY_HOURS = 168  # 7 days - MinIO maximum


@lru_cache(maxsize=4)
def get_storage_service(
    bucket_name: str = None,
    ttl_days: int = 7
) -> MinIOStorageService:
    """
    Get cached MinIO storage service instance.
    
    Uses lru_cache to avoid creating multiple instances for the same bucket.
    
    Note:
        ttl_days is for bucket lifecycle (file auto-deletion), NOT for presigned URLs.
        For presigned URL expiry, use max 168 hours (7 days) - MinIO constraint!
    """
    if bucket_name is None:
        bucket_name = getattr(settings, 'MINIO_REFERENCE_IMAGES_BUCKET', 'visual-diff-reference')
    
    return MinIOStorageService(
        bucket_name=bucket_name,
        ttl_days=ttl_days
    )


# Pre-configured instances (lazy initialization via property)
def get_visual_diff_storage() -> MinIOStorageService:
    """Get storage service for visual diff test images."""
    return get_storage_service(
        bucket_name=getattr(settings, 'MINIO_VISUAL_DIFF_BUCKET', 'visual-diff'),
        ttl_days=getattr(settings, 'MINIO_VISUAL_DIFF_TTL_DAYS', 30)
    )


def get_reference_image_storage() -> MinIOStorageService:
    """Get storage service for reference images."""
    return get_storage_service(
        bucket_name=getattr(settings, 'MINIO_REFERENCE_IMAGES_BUCKET', 'visual-diff-reference'),
        ttl_days=getattr(settings, 'MINIO_REFERENCE_IMAGES_TTL_DAYS', 30)
    )


# Convenience: Direct access to common storage instances
visual_diff_storage = get_visual_diff_storage()
reference_image_storage = get_reference_image_storage()
```

**Migration from scattered initialization**:

```python
# Before (scattered pattern)
if storage_service is None:
    from qm_app.services.image_convert_service import MinIOStorageService
    storage_service = MinIOStorageService(
        bucket_name='visual-diff-reference'
    )

# After (centralized)
from qm_app.services.storage import reference_image_storage
storage_service = reference_image_storage
```

### Modified Components

| Component | Modification | Document |
|-----------|-------------|----------|
| `main.py` | New `DebugModeAnalyzer` class | backend.md |
| `api_views.py` | New `/api/uploads` endpoint | backend.md |
| `storage/__init__.py` | Centralized MinIO storage init | backend.md |
| `data_model.py` | Extended `FeatureChangeContext` for debug mode | backend.md |
| `open_router_model.py` | New `OpenRouterUsageMetrics` dataclass | backend.md |
| `main.js` | Debug mode UI logic | frontend.md |
| `analysis-mode.js` | Mode-specific form handling | frontend.md |

---

## Cost & Performance Tracking

Debug Mode provides **detailed cost metrics** for each analysis, extracted from the raw OpenRouter API response.

### OpenRouterUsageMetrics Dataclass

Cost metrics are captured using a new dataclass in `qm_app/services/llm/models/open_router_model.py`:

```python
@dataclass
class OpenRouterUsageMetrics:
    """
    Usage metrics extracted from OpenRouter API response.
    
    Used by debug mode to track detailed cost and performance metrics.
    Extracted from the raw response 'usage' field.
    """
    # Token usage
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    
    # Timing
    response_time_ms: int = 0
    
    # Model info
    model_used: str = ""
    
    # Cost estimation (calculated based on model pricing)
    estimated_cost_usd: float = 0.0
    
    def to_dict(self) -> dict:
        """Convert to dict for API response."""
        return {
            'prompt_tokens': self.prompt_tokens,
            'completion_tokens': self.completion_tokens,
            'total_tokens': self.total_tokens,
            'response_time_ms': self.response_time_ms,
            'model_used': self.model_used,
            'estimated_cost_usd': self.estimated_cost_usd,
        }
    
    @classmethod
    def from_response(cls, response: dict, model: str = "") -> 'OpenRouterUsageMetrics':
        """
        Extract metrics from OpenRouter API response.
        
        Args:
            response: Raw API response containing 'usage' field
            model: Model name used for the request
        """
        usage = response.get('usage', {})
        return cls(
            prompt_tokens=usage.get('prompt_tokens', 0),
            completion_tokens=usage.get('completion_tokens', 0),
            total_tokens=usage.get('total_tokens', 0),
            model_used=model or response.get('model', ''),
        )
    
    def calculate_cost(self, pricing: dict = None) -> 'OpenRouterUsageMetrics':
        """
        Calculate estimated cost based on token usage and pricing.
        
        Args:
            pricing: Optional dict with 'input_per_1k' and 'output_per_1k' in USD
                    Defaults to approximate pricing if not provided.
        
        Returns:
            self (for method chaining)
        """
        if pricing is None:
            pricing = {'input_per_1k': 0.005, 'output_per_1k': 0.015}
        
        input_cost = (self.prompt_tokens / 1000) * pricing.get('input_per_1k', 0.005)
        output_cost = (self.completion_tokens / 1000) * pricing.get('output_per_1k', 0.015)
        self.estimated_cost_usd = round(input_cost + output_cost, 6)
        
        return self
```

### Metrics Tracked

| Metric | Description | Source |
|--------|-------------|--------|
| `prompt_tokens` | Input tokens used | OpenRouter response `usage.prompt_tokens` |
| `completion_tokens` | Output tokens generated | OpenRouter response `usage.completion_tokens` |
| `total_tokens` | Total token usage | OpenRouter response `usage.total_tokens` |
| `response_time_ms` | Vision API call time (ms) | Timer around API call |
| `model_used` | Vision model name | Request model parameter |
| `estimated_cost_usd` | Estimated API cost | Calculated from token pricing |

### Additional Debug Metrics

For debug mode, additional timing metrics are tracked:

| Metric | Description | Source |
|--------|-------------|--------|
| `total_time_ms` | Total analysis time (ms) | Timer |
| `image_load_time_ms` | Time to load images from MinIO | Timer |
| `report_generation_time_ms` | Time to generate report | Timer |
| `image_count` | Number of images analyzed | Input count |

### Sample Cost Output
```json
{
    "debug_metrics": {
        "total_time_ms": 3245,
        "image_load_time_ms": 258,
        "report_generation_time_ms": 150,
        "vision_api_metrics": {
            "prompt_tokens": 1523,
            "completion_tokens": 456,
            "total_tokens": 1979,
            "response_time_ms": 2987,
            "model_used": "qwen/qwen3-vl-8b-instruct",
            "estimated_cost_usd": 0.0142
        },
        "image_count": 3,
        "images_analyzed": [
            {"type": "baseline", "size_kb": 245},
            {"type": "actual", "size_kb": 248},
            {"type": "reference", "size_kb": 156}
        ]
    }
}
```

---

## Dependencies

### Backend Dependencies
- `django` - Web framework
- `celery` - Task queue (optional for sync debug mode)
- `minio` - Object storage client
- `openrouter` - Vision AI API

### Frontend Dependencies
- Vanilla JavaScript (no frameworks)
- Existing CSS design system

### Existing Services Reused
1. **MinIOStorageService** → extracted to `qm_app/services/storage/__init__.py`
2. **ReferenceImageService** → refactored to use generalized `/api/uploads` endpoint
3. **VisionAPIService** → extended to return `OpenRouterUsageMetrics`
4. **ReportGeneratorService** → unchanged
5. **FeatureChangeContext** → reused for debug mode context

---

## Next Steps

1. **Review this document** - Confirm requirements and workflow
2. **Backend Implementation** - See [backend.md](./backend.md)
3. **Frontend Implementation** - See [frontend.md](./frontend.md)

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-17 | AI Assistant | Initial design document |
| 1.1 | 2025-12-17 | AI Assistant | Phase 1 simplification: URL-only input, removed file upload UI, kept FeatureChangeContext for reference images |
