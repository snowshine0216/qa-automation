# Debug Mode - Backend Design

## Table of Contents
1. [Overview](#overview)
2. [MinIO Storage Service Extraction](#minio-storage-service-extraction)
3. [Data Models](#data-models)
4. [API Changes](#api-changes)
5. [Debug Mode Analyzer](#debug-mode-analyzer)
6. [Cost Tracking](#cost-tracking) *(See [be-cost-track.md](./be-cost-track.md))*


---

## Overview

This document details the backend implementation for Debug Mode, including:
- Extracting MinIO storage service to a shared service
- Extending the reference image upload API
- Creating a dedicated debug mode analyzer
- Implementing detailed cost/performance tracking

---

## MinIO Storage Service Extraction
Refer to [be-storage.md](be-storage.md)
---

## Data Models

### Design Philosophy: URL-Based Input with FeatureChangeContext

**Phase 1 Scope**: Debug mode accepts image URLs directly (no file upload in Phase 1) and reuses `FeatureChangeContext` for reference images and change description.

> **Future Enhancement**: In future phases, we can extend this to support file upload functionality, allowing users to upload images directly from their local machine. The backend already has MinIO infrastructure in place for this.

```
┌──────────────────────────────────────────────────────────────────────┐
│                         DebugAnalysisRequest                          │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────────┐ │
│  │  Image URLs (Phase 1 - URL input only)                          │ │
│  │  - baseline_image_url: str (required if no mismatch)            │ │
│  │  - actual_image_url: str (required if no mismatch)              │ │
│  │  - mismatch_image_url: str (required if no baseline+actual)     │ │
│  └─────────────────────────────────────────────────────────────────┘ │
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────────┐ │
│  │  FeatureChangeContext (REUSED)                                  │ │
│  │  - change_description                                           │ │
│  │  - reference_image_urls                                         │ │
│  └─────────────────────────────────────────────────────────────────┘ │
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────────┐ │
│  │  OpenRouterUsageMetrics (from be-cost-track.md)                 │ │
│  │  - token usage (prompt_tokens, completion_tokens)               │ │
│  │  - cost estimation (input_cost_usd, output_cost_usd)            │ │
│  │  - response timing                                              │ │
│  └─────────────────────────────────────────────────────────────────┘ │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

### New DataClass: `DebugAnalysisRequest`

Add to `qm_app/services/visual_diff/data_model.py`:

```python
@dataclass
class DebugAnalysisRequest:
    """
    Request for debug mode analysis (Phase 1 - URL input only for baseline / actual / mismatch image. **For reference image, we still support upload since it's existing behavior**).
    
    Uses direct image URLs instead of ImageModel for simplicity.
    Reuses FeatureChangeContext for reference images and change description.
    
    Key differences from AnalysisRequest:
    - No jenkins_url required
    - Direct image URLs (no file upload in Phase 1)
    - Always uses analysis_mode = DEBUG
    
    Future Enhancement:
        Phase 2+ can add file upload support by introducing MinIO key fields
        alongside URL fields, similar to the existing ImageModel pattern.
    
    Attributes:
        baseline_image_url: URL for the baseline/expected image
        actual_image_url: URL for the actual/current image
        mismatch_image_url: URL for the mismatch/diff image
        feature_context: Optional FeatureChangeContext for reference images
        test_name: Name for the debug test case
        vision_model: Vision model to use
    """
    baseline_image_url: Optional[str] = None
    actual_image_url: Optional[str] = None
    mismatch_image_url: Optional[str] = None
    feature_context: Optional['FeatureChangeContext'] = None
    test_name: str = "Debug Analysis"
    vision_model: str = "openai/gpt-5.1-codex-mini"
    analysis_mode: 'VisualDiffAnalysisMode' = None  # Always DEBUG for this request type
    
    def __post_init__(self):
        # Set analysis_mode to DEBUG (import and convert if needed)
        from qm_app.services.prompt_templates.models import VisualDiffAnalysisMode
        self.analysis_mode = VisualDiffAnalysisMode.DEBUG
    
    def is_valid(self) -> bool:
        """
        Validate debug request.
        
        Rule: Either (baseline AND actual) OR (mismatch) must be provided.
        """
        has_baseline = bool(self.baseline_image_url)
        has_actual = bool(self.actual_image_url)
        has_mismatch = bool(self.mismatch_image_url)
        
        return (has_baseline and has_actual) or has_mismatch
    
    def get_validation_error(self) -> Optional[str]:
        """Get validation error message if invalid."""
        if not self.is_valid():
            return (
                "Either (baseline + actual) or mismatch image URL is required."
            )
        return None
    
    def to_dict(self) -> dict:
        """Convert to dict for Celery task."""
        result = {
            'baseline_image_url': self.baseline_image_url,
            'actual_image_url': self.actual_image_url,
            'mismatch_image_url': self.mismatch_image_url,
            'test_name': self.test_name,
            'vision_model': self.vision_model,
        }
        
        if self.feature_context:
            result['feature_context'] = self.feature_context.to_dict()
        
        return result
    
    def to_db_dict(self) -> dict:
        """Convert to dict for database storage."""
        result = {
            'baseline_image_url': self.baseline_image_url,
            'actual_image_url': self.actual_image_url,
            'mismatch_image_url': self.mismatch_image_url,
            'test_name': self.test_name,
            'vision_model': self.vision_model,
        }
        
        if self.feature_context:
            result['feature_context'] = self.feature_context.to_db_dict()
        
        return result
    
    @classmethod
    def from_dict(cls, data: dict) -> 'DebugAnalysisRequest':
        """Create from API request dict."""
        feature_context = None
        if data.get('feature_context'):
            feature_context = FeatureChangeContext.from_dict(data['feature_context'])
        
        return cls(
            baseline_image_url=data.get('baseline_image_url'),
            actual_image_url=data.get('actual_image_url'),
            mismatch_image_url=data.get('mismatch_image_url'),
            feature_context=feature_context,
            test_name=data.get('test_name', 'Debug Analysis'),
            vision_model=data.get('vision_model', 'openai/gpt-5.1-codex-mini'),
        )
    
    async def process_image_urls(self) -> dict:
        """
        Process image URLs and convert to data URIs for vision API.
        
        Uses convert_batch_images for efficient batch processing.
        Downloads images from URLs, converts them, and stores in MinIO.
        
        Returns:
            dict with 'baseline_data_uri', 'actual_data_uri', 'mismatch_data_uri'
                  and corresponding minio_key fields
        """
        from qm_app.services.image_convert_service import ImageConvertService
        from qm_app.utils.logger import visual_diff_logger as logger
        import uuid
        
        convert_service = ImageConvertService(use_minio=True, use_data_uri=True)
        session_id = str(uuid.uuid4())[:12]
        
        result = {
            'baseline_data_uri': None,
            'actual_data_uri': None,
            'mismatch_data_uri': None,
            'baseline_minio_key': None,
            'actual_minio_key': None,
            'mismatch_minio_key': None,
        }
        
        # Build image specs for batch processing
        image_specs = []
        url_mapping = [
            ('baseline_image_url', 'baseline'),
            ('actual_image_url', 'actual'),
            ('mismatch_image_url', 'mismatch'),
        ]
        
        for url_attr, img_type in url_mapping:
            url = getattr(self, url_attr)
            if url:
                image_specs.append({
                    'url': url,
                    'object_key': f"debug/{session_id}/{img_type}.png",
                    'metadata': {'image_type': img_type, 'session_id': session_id}
                })
        
        if not image_specs:
            logger.warning("No image URLs provided for processing")
            return result
        
        # Batch convert all images
        try:
            batch_results = await convert_service.convert_batch_images(image_specs)
            
            # Map results back to result dict
            for spec, conv_result in zip(image_specs, batch_results):
                img_type = spec['metadata']['image_type']
                if conv_result.success:
                    result[f'{img_type}_data_uri'] = conv_result.data_uri
                    result[f'{img_type}_minio_key'] = conv_result.minio_object_key
                else:
                    logger.error(f"Failed to convert {img_type} image: {conv_result.error}")
        except Exception as e:
            logger.error(f"Error in batch image conversion: {e}")
        
        return result
```

> **Note**: Cost tracking uses `OpenRouterUsageMetrics` from `be-cost-track.md`. 
> See [be-cost-track.md](./be-cost-track.md) for the full implementation.

### Update AnalysisMode Enum

Add `DEBUG` to `VisualDiffAnalysisMode` in `qm_app/services/prompt_templates/models.py`:

```python
class VisualDiffAnalysisMode(Enum):
    """Analysis modes for visual diff."""
    STANDARD = "standard"
    REGRESSION = "regression"
    FEATURE_CHANGE = "feature_change"
    DEBUG = "debug"  # NEW
```

---

## API Layer

**Note**: Full API documentation including endpoints, request/response formats, serializers, and error handling is available in **[api.md](./api.md)**.

Key API endpoints for debug mode:
- `POST /visual-diff/api/debug-analyze/` - Start debug analysis (see `DebugAnalysisAPIView`)

> **Phase 1 Scope**: Only URL input is supported. File upload endpoint (`POST /visual-diff/api/uploads/`) will be added in future phases.

---

## Debug Mode Analyzer

### New File: `qm_app/services/visual_diff/debug_analyzer.py`

```python
"""
Debug Mode Analyzer

Provides visual diff analysis with manually uploaded images,
bypassing Jenkins scraping entirely.
"""

import time
from typing import Optional, Dict
from dataclasses import asdict

from qm_app.services.visual_diff.data_model import (
    DebugAnalysisRequest,
    ImageModel,
    TestCase,
    TestGroup,
    AnalysisResult,
    GroupAnalysisResult,
    ReportType,
)
from qm_app.services.visual_diff.image_analyzer.image_processor import ImageProcessor
from qm_app.services.visual_diff.report_generator.report_generator import ReportGeneratorService
from qm_app.services.storage import get_debug_image_storage
from qm_app.utils.logger import visual_diff_logger as logger


class DebugModeAnalyzer:
    """
    Analyzer for debug mode - manual image upload without Jenkins.
    
    Key Differences from VisualDiffAnalyzer:
    - No Jenkins URL required
    - No web scraping step
    - Accepts pre-uploaded images via object keys
    - Provides detailed cost tracking
    
    Usage:
        analyzer = DebugModeAnalyzer(debug_request=debug_request)
        result = await analyzer.analyze()
    """
    
    def __init__(
        self,
        debug_request: DebugAnalysisRequest,
        celery_task: Optional[any] = None,
        task_id: Optional[str] = None,
    ):
        """
        Initialize Debug Mode Analyzer.
        
        Args:
            debug_request: DebugAnalysisRequest with image URLs, feature context, and vision_model
            celery_task: Optional Celery task for progress updates
            task_id: Optional task ID for tracking
        """
        self.debug_request = debug_request
        self.vision_model = debug_request.vision_model  # Use vision_model from request
        self.celery_task = celery_task
        self.task_id = task_id or str(__import__('uuid').uuid4())
        
        # Cost tracking (uses OpenRouterUsageMetrics from be-cost-track.md)
        self.usage_metrics = None  # Will be populated from analysis results
        self._start_time = None
        self._image_load_time_ms = 0
        self._report_generation_time_ms = 0
        
        # Components
        self.storage_service = get_debug_image_storage()
        self.report_generator = ReportGeneratorService()
        
        logger.info(
            f"DebugModeAnalyzer initialized - "
            f"task_id={self.task_id}, "
            f"vision_model={vision_model}"
        )
    
    def _update_progress(self, message: str, progress: int, state: str = 'PROGRESS'):
        """Update Celery task progress."""
        logger.info(f"[{self.task_id}] {message} ({progress}%)")
        if self.celery_task:
            self.celery_task.update_state(
                state=state,
                meta={'progress': progress, 'message': message}
            )
    
    async def analyze(self) -> Dict:
        """
        Execute debug mode analysis workflow.
        
        Workflow:
        1. Load images from MinIO (0-20%)
        2. Build synthetic test case (20-30%)
        3. Run vision analysis (30-80%)
        4. Generate report and save (80-100%)
        
        Returns:
            Dict with analysis results and usage_metrics (OpenRouterUsageMetrics)
        """
        self._start_time = time.time()
        
        try:
            # Step 1: Load images from MinIO
            self._update_progress("Loading images from storage...", 10)
            image_load_start = time.time()
            
            # Process image URLs to get data URIs
            image_data = await self.debug_request.process_image_urls()
            
            self._image_load_time_ms = int((time.time() - image_load_start) * 1000)
            
            # Step 2: Build synthetic test case
            self._update_progress("Preparing analysis...", 25)
            test_case, image_model = self._build_test_case(image_data)
            test_group = self._build_test_group(test_case)
            
            # Step 3: Run vision analysis
            self._update_progress("Analyzing with AI...", 35)
            
            processor = ImageProcessor(
                vision_model=self.vision_model,
                cache_enabled=False,  # No caching for debug mode
                analysis_mode='debug',
                feature_context=self.debug_request.feature_context
            )
            
            # Process with token tracking (usage_metrics populated by ImageProcessor)
            analysis_result = await processor.process_test_case(
                test_case=test_case,
                cache_enabled=False
            )
            
            # Extract usage_metrics from analysis_result (needs to double check according to ./be-cost-track-2.md)
            self.usage_metrics = analysis_result.get_aggregated_usage_metrics()
            
            # Step 4: Generate report
            self._update_progress("Generating report...", 80)
            report_start = time.time()
            
            group_result = GroupAnalysisResult(
                test_group=test_group,
                analysis_results=[analysis_result],
                total_tests=1,
                total_differences=analysis_result.total_differences,
                tests_with_issues=1 if analysis_result.total_differences > 0 else 0,
                tests_passed=0 if analysis_result.total_differences > 0 else 1,
            )
            
            summary_report = await self.report_generator.generate_grouped_statistics(
                group_analysis_results=[group_result],
                report_url=f"debug://{self.task_id}"
            )
            
            self._report_generation_time_ms = int((time.time() - report_start) * 1000)
            
            # Step 5: Save to database
            self._update_progress("Saving report...", 90)
            
            from qm_app.services.visual_diff.db_utils import (
                save_analysis_report_to_db,
                batch_save_analysis_results
            )
            
            report_id = save_analysis_report_to_db(
                jenkins_url=f"debug://{self.task_id}",
                statistics=summary_report,
                vision_model=self.vision_model,
                analysis_mode='debug',
                feature_context=self.debug_request.feature_context.to_db_dict() if self.debug_request.feature_context else None,
                cost_metrics=self.usage_metrics  # Pass usage metrics for storage
            )
            
            if report_id:
                batch_save_analysis_results(
                    [analysis_result],
                    report_id,
                    analysis_mode='debug'
                )
            
            # Finalize timing metrics
            total_time_ms = int((time.time() - self._start_time) * 1000)
            
            self._update_progress("Analysis completed", 100)
            
            # Build response with usage_metrics
            debug_metrics = {
                'total_time_ms': total_time_ms,
                'image_load_time_ms': self._image_load_time_ms,
                'report_generation_time_ms': self._report_generation_time_ms,
            }
            if self.usage_metrics:
                debug_metrics.update(self.usage_metrics)
            
            return {
                'status': 'success',
                'summary_report': summary_report,
                'analysis_result': analysis_result,
                'report_id': report_id,
                'usage_metrics': self.usage_metrics,
                'debug_metrics': debug_metrics,
            }
            
        except Exception as e:
            logger.error(f"Debug analysis failed: {e}", exc_info=True)
            self._update_progress(f"Analysis failed: {str(e)}", 0, state='FAILURE')
            raise
        
        finally:
            await self.report_generator.close()
    
    def _build_test_case(self, image_data: dict) -> tuple:
        """Build synthetic test case from debug request and processed image data."""
        req = self.debug_request
        
        # Create ImageModel from processed images
        # Note: Include original URLs for database storage (used by db_utils to save original_urls)
        image_model = ImageModel(
            screenshot_name=req.test_name,
            # Original URLs (for database storage)
            baseline_image_url=req.baseline_image_url,
            current_image_url=req.actual_image_url,
            mismatch_image_url=req.mismatch_image_url,
            # Data URIs (for vision API)
            baseline_data_uri=image_data.get('baseline_data_uri'),
            current_data_uri=image_data.get('actual_data_uri'),
            mismatch_data_uri=image_data.get('mismatch_data_uri'),
            # MinIO keys (for presigned URL generation)
            baseline_minio_key=image_data.get('baseline_minio_key'),
            current_minio_key=image_data.get('actual_minio_key'),
            mismatch_minio_key=image_data.get('mismatch_minio_key'),
        )
        
        test_case = TestCase(
            test_id=f"debug-{self.task_id}",
            scenario=req.test_name,
            test_url=f"debug://{self.task_id}",
            match_result="Unknown",
            compare_result="Unknown",
            images=[image_model],
            report_type=ReportType.UNKNOWN,
            group_name="Debug Analysis",
        )
        
        return test_case, image_model
    
    def _build_test_group(self, test_case: TestCase) -> TestGroup:
        """Build synthetic test group."""
        return TestGroup(
            group_name="Debug Analysis",
            group_url=f"debug://{self.task_id}",
            test_cases=[test_case],
            report_type=ReportType.UNKNOWN,
        )
```

> **Note**: Token usage extraction and cost calculation is handled by `OpenRouterUsageMetrics` 
> in the `ImageProcessor`. See [be-cost-track.md](./be-cost-track.md) and [be-cost-track-2.md](./be-cost-track-2.md) for details on:
> - `OpenRouterUsageMetrics.from_response()` - extracts token counts from API response
> - `OpenRouterUsageMetrics.calculate_cost_from_config()` - calculates cost using pricing from `visual_model.yaml`
> - `AnalysisResult.get_aggregated_usage_metrics()` - aggregates metrics across multiple image analyses

---

## Cost Tracking

Cost tracking implementation is detailed in a separate document: **[be-cost-track.md](./be-cost-track.md)** and **[be-cost-track-2.md](./be-cost-track-2.md)**

Key components covered in that document:
- `OpenRouterUsageMetrics` dataclass for token usage and cost calculation
- OpenRouter service integration to return usage metrics
- Cost calculation formula: `(tokens / 1M) × price`
- Database schema updates for `cost_metrics` field
- Image analyzer updates to capture and persist cost data

---


### Benefits of Integrated Design

| Aspect | Separate Class | Integrated Method |
|--------|---------------|-------------------|
| **Complexity** | Two classes to maintain | Single dataclass with method |
| **Testability** | Requires mocking separate class | Can test dataclass directly |
| **Data Flow** | Data passed between classes | Data stays within request object |
| **Reusability** | `DebugImageProcessor` only for debug mode | Method can be extended later |


---

## Celery Tasks

### Debug Analysis Task

Add to `qm_app/services/visual_diff/tasks.py`:

```python
@shared_task(bind=True, max_retries=3)
def debug_analysis_task(
    self,
    baseline_image_url: str = None,
    actual_image_url: str = None,
    mismatch_image_url: str = None,
    feature_context: dict = None,
    test_name: str = "Debug Analysis",
    vision_model: str = "openai/gpt-5.1-codex-mini",
):
    """
    Celery task for debug mode analysis (Phase 1 - URL input only).
    
    Unlike the standard visual diff task, this task:
    - Does NOT require Jenkins URL
    - Accepts image URLs directly
    - Tracks detailed cost metrics
    
    Args:
        baseline_image_url: URL for baseline image
        actual_image_url: URL for actual image
        mismatch_image_url: URL for mismatch image
        feature_context: Optional feature context with references (already uploaded)
        test_name: Test case name
        vision_model: Vision model to use
    """
    import asyncio
    from qm_app.services.visual_diff.data_model import DebugAnalysisRequest, FeatureChangeContext
    from qm_app.services.visual_diff.debug_analyzer import DebugModeAnalyzer
    from qm_app.utils.logger import visual_diff_logger as logger
    
    task_id = self.request.id
    logger.info(f"Starting debug analysis task: {task_id}")
    
    try:
        # Update progress
        self.update_state(
            state='PROGRESS',
            meta={'progress': 5, 'message': 'Initializing debug analysis...'}
        )
        
        # Process images based on input mode
        session_id = task_id[:12]
        
        async def process_and_analyze():
            # Build FeatureChangeContext if provided
            fc = None
            if feature_context:
                fc = FeatureChangeContext.from_dict(feature_context)
            
            # Build DebugAnalysisRequest
            debug_request = DebugAnalysisRequest(
                baseline_image_url=baseline_image_url,
                actual_image_url=actual_image_url,
                mismatch_image_url=mismatch_image_url,
                feature_context=fc,
                test_name=test_name,
                vision_model=vision_model,
            )
            
            # Validate
            if not debug_request.is_valid():
                raise ValueError(debug_request.get_validation_error())
            
            # Run debug analyzer (vision_model is in debug_request)
            analyzer = DebugModeAnalyzer(
                debug_request=debug_request,
                celery_task=self,
                task_id=task_id,
            )
            
            return await analyzer.analyze()
        
        # Run async function
        result = asyncio.get_event_loop().run_until_complete(process_and_analyze())
        
        logger.info(f"Debug analysis completed: {task_id}")
        
        return {
            'status': 'success',
            'task_id': task_id,
            'report_id': result.get('report_id'),
            'debug_metrics': result.get('debug_metrics'),
        }
        
    except Exception as e:
        logger.error(f"Debug analysis task failed: {e}", exc_info=True)
        self.update_state(
            state='FAILURE',
            meta={'progress': 0, 'message': str(e)}
        )
        raise


@shared_task
def cleanup_debug_images_task(session_id: str, delay_hours: int = 24):
    """
    Cleanup debug images after a delay.
    
    Called after analysis completes to schedule cleanup of temporary images.
    """
    from qm_app.services.storage import get_debug_image_storage
    from qm_app.utils.logger import visual_diff_logger as logger
    
    try:
        storage = get_debug_image_storage()
        prefix = f"debug/{session_id}/"
        
        # List and delete objects with prefix
        deleted_count = storage.delete_objects_with_prefix(prefix)
        
        logger.info(f"Cleaned up {deleted_count} debug images for session {session_id}")
        
        return {'deleted_count': deleted_count}
        
    except Exception as e:
        logger.error(f"Failed to cleanup debug images: {e}")
        raise
```

### Task Registration

Ensure tasks are registered in Celery:

```python
# qm_app/services/visual_diff/tasks.py

from celery import shared_task

__all__ = [
    'visual_diff_analysis_task',
    'debug_analysis_task',          # NEW
    'cleanup_debug_images_task',    # NEW
]
```

---

## Database Schema

### Update `analysis_mode` Choices

In `qm_app/models/visual_diff_models.py`:

```python
class VisualDiffAnalysisReport(models.Model):
    analysis_mode = models.CharField(
        max_length=20,
        choices=[
            ('standard', 'STANDARD'),
            ('regression', 'REGRESSION'),
            ('feature_change', 'FEATURE_CHANGE'),
            ('debug', 'DEBUG'),  # NEW
        ],
        default='standard',
    )
    
    # Cost tracking field (see be-cost-track.md for schema)
    cost_metrics = models.JSONField(
        null=True,
        blank=True,
        help_text="Cost and usage metrics from vision API call (OpenRouterUsageMetrics)"
    )
    # Example stored data:
    # {
    #     "prompt_tokens": 2870,
    #     "completion_tokens": 2922,
    #     "total_tokens": 5792,
    #     "response_time_ms": 3245,
    #     "model_used": "openai/gpt-5.1-codex-mini",
    #     "input_price_per_m": 0.25,
    #     "output_price_per_m": 2.0,
    #     "input_cost_usd": 0.0007175,
    #     "output_cost_usd": 0.005844,
    #     "estimated_cost_usd": 0.0065615
    # }
```

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-17 | AI Assistant | Initial backend design |
| 1.1 | 2025-12-17 | AI Assistant | Added URL Processing and Celery Tasks sections |
| 1.2 | 2025-12-17 | AI Assistant | Phase 1 simplification: URL-only input, removed ImageModel dependency for main images, kept FeatureChangeContext |
| 1.3 | 2025-12-17 | AI Assistant | Bugfix: Added original image URLs to ImageModel in `_build_test_case()` to ensure URLs are saved to database |


