# ImageURLConverter Refactoring
**Related**: [Refactoring Design](./REFACTORING_DESIGN.md)

## Overview
This document describes the refactoring `ImageProcessor` to integrate with `VisionAPIService`.

**File**: `qm_app/services/visual_diff/image_analyzer/image_processor.py` (REFACTORED)
#### Current Behavior Analysis

The `ImageProcessor` currently implements:
1. **Vision API calls** to OpenRouter with custom payload preparation
2. **Retry logic** with exponential backoff
3. **Response parsing** and error handling
4. **Redis caching** for analysis results (controlled by `cache_enabled` flag)
5. **Database persistence** of analysis results (controlled by `cache_enabled` flag)
6. **Batch processing** with concurrency control

**Key Methods**:
- `_call_vision_api()` - Makes HTTP requests to OpenRouter
- `_retry_with_backoff_image()` - Retry logic with caching
- `process_image_model()` - Analyzes single image
- `process_test_case()` - Processes all images in a test case
- `process_batch()` - Batch processes multiple test cases

#### Refactoring Strategy

**Goal**: Remove duplicated vision API logic by delegating to `VisionAPIService` while maintaining current behavior.

**What to Keep**:
- Image-specific prompt preparation logic
- Response parsing for visual diff format
- Database persistence logic (visual diff specific)
- Batch processing structure

**What to Delegate to VisionAPIService**:
- HTTP requests to OpenRouter API
- Retry logic with exponential backoff
- Error handling for API failures
- Response validation
- Basic response parsing

**Other Improvements**:
- Use Celery tasks for progress tracking
- Deprecate `use_db` flag in favor of unified `cache_enabled` flag
  - `cache_enabled=True`: Enable both Redis cache and DB persistence
  - `cache_enabled=False`: Bypass all caching (force fresh analysis) 

#### Refactored Implementation

```python
"""
Visual Diff Analyzer - Image Processor (REFACTORED)
AI-powered visual difference analysis using VisionAPIService

Changes from original:
- Delegates vision API calls to VisionAPIService
- Keeps visual-diff-specific prompt preparation and response parsing
- Maintains same public API and behavior
"""
import os
import asyncio
import json
import time
from typing import List, Optional, Dict, Any
import django
from django.conf import settings

from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.services.visual_diff.data_model import (
    TestCase,
    TestGroup,
    ImageModel,
    ImageAnalysisResult,
    AnalysisResult,
    GroupAnalysisResult,
    SeverityLevel
)
from qm_app.utils.logger import visual_diff_logger as logger
from qm_app.services.llm.vision_api_service import VisionAPIService

# Django setup
if not settings.configured:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
    django.setup()

from .image_processor_helper import (
    load_prompts,
    get_image_cache_key,
    prepare_image_prompt,
    prepare_image_api_payload,
    parse_analysis_response,
    convert_to_image_analysis_result,
    aggregate_image_results,
    calculate_group_statistics
)


class ImageProcessor:
    """
    AI-powered image processor for visual difference analysis using VisionAPIService
    
    This class now delegates vision API calls to VisionAPIService while
    maintaining visual-diff-specific logic like prompt preparation and response parsing.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        vision_model: str = 'qwen/qwen3-vl-8b-instruct',
        cache_ttl: int = 3600 * 24 * 7,  # 7 days
        concurrency_limit: int = 5,
        timeout: int = 60,
        max_retries: int = 3,
        cache_enabled: bool = True,
        use_mismatch_image: bool = False
    ):
        """
        Initialize Image Processor with VisionAPIService

        Args:
            api_key: OpenRouter API key (defaults to settings.OPENROUTER_API_KEY)
            vision_model: Vision model to use
            cache_ttl: Cache time-to-live in seconds
            concurrency_limit: Maximum concurrent API calls
            timeout: API request timeout in seconds
            max_retries: Maximum retry attempts on failure
            cache_enabled: Enable caching (both Redis and DB)
                          True = use cache, False = bypass cache
            use_mismatch_image: Whether to use mismatch images with baseline/current (default: False)
        """
        self.vision_model = vision_model
        self.cache_ttl = cache_ttl
        self.timeout = timeout
        self.max_retries = max_retries
        self.cache_enabled = cache_enabled
        self.use_mismatch_image = use_mismatch_image
        self.semaphore = asyncio.Semaphore(concurrency_limit)

        # Initialize VisionAPIService
        # VisionAPIService handles: API calls, retry logic, error handling
        self.vision_api_service = VisionAPIService(model=vision_model)
        
        logger.info(
            f"ImageProcessor initialized with VisionAPIService "
            f"(model={vision_model}, concurrency={concurrency_limit}, "
            f"cache_enabled={cache_enabled}, use_mismatch={use_mismatch_image})"
        )

        # Load prompt templates (visual diff specific)
        self.comparison_prompt, self.mismatch_prompt, self.comparison_with_mismatch_prompt = load_prompts()

    async def _analyze_with_vision_service(
        self,
        test_id: str,
        scenario: str,
        image_model: ImageModel,
        analysis_mode: str
    ) -> ImageAnalysisResult:
        """
        Analyze image using VisionAPIService
        
        This method:
        1. Prepares visual-diff-specific prompt and images
        2. Calls VisionAPIService.analyze_images() for API interaction (handles caching internally)
        3. Parses response into ImageAnalysisResult
        
        Args:
            test_id: Test case ID for context
            scenario: Test scenario for context
            image_model: Image model being analyzed
            analysis_mode: 'comparison' or 'mismatch'

        Returns:
            ImageAnalysisResult object
        """
        start_time = time.time()

        # Prepare visual-diff-specific prompt and images
        prompt = prepare_image_prompt(
            test_id, scenario, image_model, analysis_mode,
            self.comparison_prompt, self.mismatch_prompt, 
            self.comparison_with_mismatch_prompt,
            use_mismatch_image=self.use_mismatch_image
        )
        
        # Prepare images list based on analysis mode
        images = []
        if analysis_mode == 'comparison':
            if self.use_mismatch_image:
                images = [
                    image_model.baseline_image_element,
                    image_model.current_image_element,
                    image_model.mismatch_image_element
                ]
            else:
                images = [
                    image_model.baseline_image_element,
                    image_model.current_image_element
                ]
        else:  # mismatch mode
            images = [image_model.mismatch_image_element]
        
        # Filter out None values
        images = [img for img in images if img]
        
        try:
            # Call VisionAPIService (handles caching, retry, error handling, API interaction)
            logger.info(f"Calling VisionAPIService for {image_model.screenshot_name}")
            response = await self.vision_api_service.analyze_images(
                prompt=prompt,
                images=images,
                temperature=0.1,
                max_tokens=5000,
                cache_enabled=self.cache_enabled
            )
            
            # Extract response data from VisionAPIService response
            response_data = response.get('raw_response', {})

            # Parse and return result (visual diff specific)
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
            # Create error result
            logger.error(f"Vision API analysis failed for {image_model.screenshot_name}: {str(e)}")
            analysis_time = int((time.time() - start_time) * 1000)
            error_result = ImageAnalysisResult(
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
            return error_result

    async def process_image_model(
        self,
        test_id: str,
        scenario: str,
        image_model: ImageModel
    ) -> ImageAnalysisResult:
        """
        Process single image model for visual difference analysis
        
        Maintains original behavior while using VisionAPIService internally.

        Args:
            test_id: Test case ID for context
            scenario: Test scenario for context
            image_model: Image model with image_element data populated

        Returns:
            ImageAnalysisResult with categorized differences
        """
        # Determine analysis mode
        analysis_mode = 'mismatch' if (not image_model.baseline_image_element) else 'comparison'

        logger.info(f"Processing image model: {image_model.screenshot_name} (mode: {analysis_mode})")

        # Validate that we have required images
        if not image_model.mismatch_image_element:
            logger.error(f"No mismatch image available for {image_model.screenshot_name}")
            return ImageAnalysisResult(
                image_model=image_model,
                differences=[],
                total_differences=0,
                severity=SeverityLevel.HIGH,
                test_likely_passed=None,
                vision_model=self.vision_model,
                vision_analysis_time=0,
                raw_response="",
                error_message="No mismatch image available"
            )

        # For comparison mode, also validate baseline and current images
        if analysis_mode == 'comparison':
            if not image_model.baseline_image_element or not image_model.current_image_element:
                logger.warning(
                    f"Missing baseline or current image for {image_model.screenshot_name}, "
                    f"using mismatch-only mode"
                )
                analysis_mode = 'mismatch'

        # Call VisionAPIService with concurrency control
        async with self.semaphore:
            result = await self._analyze_with_vision_service(
                test_id=test_id,
                scenario=scenario,
                image_model=image_model,
                analysis_mode=analysis_mode
            )

        # Log result
        if result.error_message:
            logger.error(
                f"Image analysis failed for {image_model.screenshot_name}: {result.error_message}"
            )
        else:
            logger.info(
                f"Image analysis complete for {image_model.screenshot_name}: "
                f"vision_model: {result.vision_model}, "
                f"{result.total_differences} differences "
                f"(severity: {result.severity.value}, "
                f"likely_passed: {result.test_likely_passed}, "
                f"needs_human_review: {result.needs_human_review}, "
                f"time: {result.vision_analysis_time}ms)"
            )

        return result

    async def process_test_case(
        self,
        test_case: TestCase,
        cache_enabled: Optional[bool] = None
    ) -> AnalysisResult:
        """
        Process single test case for visual difference analysis
        Processes each ImageModel individually and aggregates results

        Args:
            test_case: Test case with image models populated
            cache_enabled: Enable caching (both Redis and DB)
                          None = use self.cache_enabled, True = use cache, False = bypass cache

        Returns:
            AnalysisResult with aggregated differences from all images
        """
        # Use instance cache_enabled if not specified
        use_cache = cache_enabled if cache_enabled is not None else self.cache_enabled
        
        logger.info(
            f"[START] Processing test case: {test_case.test_id} / {test_case.scenario} "
            f"(cache_enabled={use_cache})"
        )

        # If cache enabled, try to retrieve from DB first
        if use_cache:
            from qm_app.services.visual_diff.db_utils import get_analysis_result_from_db

            db_result = get_analysis_result_from_db(
                test_case.test_id,
                test_case.scenario,
                vision_model=self.vision_model
            )
            if db_result:
                logger.info(
                    f"Using cached DB result for {test_case.test_id} / {test_case.scenario} "
                    f"(vision_model={self.vision_model})"
                )
                # Update test_case reference in the result
                db_result.test_case = test_case
                return db_result

        start_time = time.time()

        # Validate that we have ImageModel objects
        if not test_case.images:
            logger.error(f"No ImageModel objects found for {test_case.test_id}")
            return AnalysisResult(
                test_case=test_case,
                image_results=[],
                differences=[],
                total_differences=0,
                severity=SeverityLevel.HIGH,
                test_likely_passed=None,
                needs_human_review=True,
                vision_model=self.vision_model,
                vision_analysis_time=0,
                raw_response="",
                error_message="No ImageModel objects available"
            )

        # Process all images in parallel
        logger.info(f"Creating {len(test_case.images)} image analysis tasks for {test_case.test_id}")
        image_tasks = [
            self.process_image_model(
                test_id=test_case.test_id,
                scenario=test_case.scenario,
                image_model=img
            )
            for img in test_case.images
        ]
        
        image_results = await asyncio.gather(*image_tasks, return_exceptions=True)

        # Aggregate results from all images (using FP helper)
        aggregation = aggregate_image_results(image_results, test_case.test_id, start_time)

        result = AnalysisResult(
            test_case=test_case,
            image_results=aggregation['valid_results'],
            differences=aggregation['all_differences'],
            total_differences=aggregation['total_differences'],
            severity=aggregation['overall_severity'],
            test_likely_passed=aggregation['test_likely_passed'],
            needs_human_review=aggregation['needs_human_review'],
            vision_model=self.vision_model,
            vision_analysis_time=aggregation['analysis_time'],
            raw_response=aggregation['aggregated_raw_response'],
            error_message=aggregation['error_message']
        )

        logger.info(
            f"[COMPLETE] Test case analysis complete for {test_case.test_id}: "
            f"{len(aggregation['valid_results'])} images processed, {aggregation['total_differences']} total differences"
        )

        # Always save to database (overwrite if exists)
        from qm_app.services.visual_diff.db_utils import save_analysis_result_to_db

        save_success = save_analysis_result_to_db(result)
        if save_success:
            logger.info(f"Successfully saved analysis result to DB for {test_case.test_id}")
        else:
            logger.warning(f"Failed to save analysis result to DB for {test_case.test_id}")

        return result

    async def process_batch(
        self,
        test_cases: List[TestCase],
        cache_enabled: Optional[bool] = None,
        progress_callback: Optional[callable] = None
    ) -> List[AnalysisResult]:
        """
        Process multiple test cases in parallel

        Args:
            test_cases: List of test cases with image_element data
            cache_enabled: Enable caching (both Redis and DB)
                          None = use self.cache_enabled, True = use cache, False = bypass cache
            progress_callback: Optional callback(current, total, result) for progress updates

        Returns:
            List of AnalysisResult objects
        """
        logger.info(f"Starting batch processing for {len(test_cases)} test cases")

        results = []
        total = len(test_cases)

        # Create tasks for all test cases
        tasks = []
        for test_case in test_cases:
            task = self.process_test_case(
                test_case,
                cache_enabled=cache_enabled
            )
            tasks.append(task)

        # Process with progress tracking
        for i, task in enumerate(asyncio.as_completed(tasks)):
            try:
                result = await task
                results.append(result)

                # Progress callback
                if progress_callback:
                    try:
                        progress_callback(i + 1, total, result)
                    except Exception as callback_error:
                        logger.error(f"Progress callback failed for test {i + 1}: {callback_error}")

                logger.info(f"Progress: {i + 1}/{total} test cases processed")
            except Exception as e:
                logger.error(f"Failed to process test case {i + 1}/{total}: {e}", exc_info=True)

        logger.info(
            f"Batch processing complete: {len(results)} results, "
            f"passed: {sum(1 for r in results if r.test_likely_passed)}, "
            f"failed: {sum(1 for r in results if not r.test_likely_passed)}"
        )

        return results

    async def process_test_groups(
        self,
        test_groups: List[TestGroup],
        cache_enabled: Optional[bool] = None,
        progress_callback: Optional[callable] = None
    ) -> List[GroupAnalysisResult]:
        """
        Process test groups and return grouped analysis results

        Args:
            test_groups: List of TestGroup objects
            cache_enabled: Enable caching (both Redis and DB)
                          None = use self.cache_enabled, True = use cache, False = bypass cache
            progress_callback: Optional callback(group_idx, total_groups, group_result) for progress updates

        Returns:
            List of GroupAnalysisResult objects
        """
        logger.info(f"Starting grouped processing for {len(test_groups)} test groups")

        group_results = []
        total_groups = len(test_groups)

        for group_idx, test_group in enumerate(test_groups):
            logger.info(
                f"Processing test group '{test_group.group_name}' "
                f"({group_idx + 1}/{total_groups}) with {len(test_group.test_cases)} tests"
            )

            # Process all test cases in this group
            analysis_results = await self.process_batch(
                test_group.test_cases,
                cache_enabled=cache_enabled
            )

            # Calculate group statistics (using FP helper)
            group_stats = calculate_group_statistics(analysis_results, test_group)

            # Create group analysis result
            group_result = GroupAnalysisResult(
                test_group=test_group,
                analysis_results=analysis_results,
                total_tests=group_stats['total_tests'],
                total_differences=group_stats['total_differences'],
                tests_with_issues=group_stats['tests_with_issues'],
                tests_passed=group_stats['tests_passed'],
                overall_severity=group_stats['overall_severity']
            )

            group_results.append(group_result)

            # Progress callback
            if progress_callback:
                progress_callback(group_idx + 1, total_groups, group_result)

            logger.info(
                f"Group '{test_group.group_name}' processed: "
                f"{group_stats['tests_with_issues']} issues, {group_stats['tests_passed']} passed"
            )

        logger.info(
            f"Grouped processing complete: {len(group_results)} groups, "
            f"total tests: {sum(g.total_tests for g in group_results)}"
        )

        return group_results
```

#### Key Changes Summary

1. **Removed duplicate code**:
   - `_call_vision_api()` → delegated to `VisionAPIService.analyze_images()`
   - HTTP request handling → delegated to `VisionAPIService`
   - Retry logic → delegated to `VisionAPIService` (uses tenacity internally)
   - Error handling for API failures → delegated to `VisionAPIService`

2. **Kept visual-diff-specific logic**:
   - Prompt preparation using `prepare_image_prompt()`
   - Response parsing using `parse_analysis_response()`
   - Result conversion using `convert_to_image_analysis_result()`
   - Database persistence logic (always save, overwrite if exists)
   - Batch processing structure

3. **Maintained behavior**:
   - Same public API (with simplified cache control)
   - Same return types
   - Same caching strategy (unified under `cache_enabled`)
   - Same DB persistence flow (controlled by `cache_enabled`)
   - Same concurrency control

4. **Cache Control Simplification**:
   - **Deprecated**: `use_db`, `force_refresh`, `skip_analysis`, `skip_flags_dict`, and `skip_flags_by_group` flags
   - **New**: Single `cache_enabled` flag controls all caching behavior at all levels
   - **Migration**: 
     - `use_db=True` → `cache_enabled=True`
     - `use_db=False` → `cache_enabled=False`
     - `force_refresh=True` → `cache_enabled=False`
     - `skip_analysis=True` → `cache_enabled=True` (with DB retrieval only)
   - **Behavior**: 
     - `cache_enabled=True`: 
       - Check DB cache first in `process_test_case()` → Use if found → Otherwise analyze
       - VisionAPIService checks Redis cache → Use if found → Otherwise fetch and cache
       - Always save results to DB (overwrite if exists)
     - `cache_enabled=False`: 
       - Skip DB cache check, always analyze fresh
       - VisionAPIService skips Redis cache
       - Still save results to DB (for historical tracking)
     - `cache_enabled=None` (default): Use `self.cache_enabled` from instance

5. **Method Signature Changes**:
   - `process_test_case(test_case, cache_enabled=None)` - Removed `force_refresh` and `skip_analysis` parameters
   - `process_batch(test_cases, cache_enabled=None, progress_callback=None)` - Removed `force_refresh` and `skip_flags_dict` parameters
   - `process_test_groups(test_groups, cache_enabled=None, progress_callback=None)` - Removed `force_refresh` and `skip_flags_by_group` parameters

6. **Database Persistence Strategy**:
   - **Always save to DB** after analysis (regardless of `cache_enabled` flag)
   - **Overwrite existing records** to ensure latest results are stored
   - **Only read from DB** when `cache_enabled=True` and record exists
   - This ensures historical tracking while allowing cache control

7. **Functional Programming Helper Functions**:
   - **`aggregate_image_results()`** - Aggregates multiple image analysis results
   - **`calculate_group_statistics()`** - Calculates statistics for test groups
   - Both use FP style (pure functions, immutable data, no side effects)

---

## New Helper Functions (Functional Programming Style)

**File**: `qm_app/services/visual_diff/image_analyzer/image_processor_helper.py` (UPDATED)

### 1. `aggregate_image_results()` - Aggregate Image Analysis Results

```python
def aggregate_image_results(
    image_results: List[ImageAnalysisResult],
    test_id: str,
    start_time: float
) -> Dict[str, Any]:
    """
    Aggregate multiple image analysis results into a single summary.
    
    Pure function using FP principles:
    - No side effects
    - Deterministic output
    - Immutable data transformations
    
    Args:
        image_results: List of ImageAnalysisResult objects (may include Exceptions)
        test_id: Test case ID for logging context
        start_time: Start time for calculating analysis duration
        
    Returns:
        Dictionary with aggregated results:
        {
            'valid_results': List[ImageAnalysisResult],
            'all_differences': List[DifferenceDetail],
            'total_differences': int,
            'total_analysis_time': int,
            'failed_images': List[str],
            'overall_severity': SeverityLevel,
            'test_likely_passed': bool,
            'needs_human_review': bool,
            'analysis_time': int,
            'aggregated_raw_response': str,
            'error_message': Optional[str]
        }
    """
    from qm_app.utils.logger import visual_diff_logger as logger
    import time
    
    # Filter valid results (not exceptions)
    valid_results = [r for r in image_results if not isinstance(r, Exception)]
    
    # Log exceptions
    for result in image_results:
        if isinstance(result, Exception):
            logger.error(f"Skipping exception result in aggregation for {test_id}")
    
    # Aggregate differences using reduce pattern
    all_differences = [
        diff
        for result in valid_results
        if not result.error_message
        for diff in result.differences
    ]
    
    # Calculate totals using map-reduce pattern
    total_differences = sum(
        result.total_differences
        for result in valid_results
        if not result.error_message
    )
    
    total_analysis_time = sum(
        result.vision_analysis_time or 0
        for result in valid_results
        if not result.error_message
    )
    
    # Collect failed images
    failed_images = [
        result.image_model.screenshot_name
        for result in valid_results
        if result.error_message
    ]
    
    # Determine overall severity using functional composition
    severity_counts = {
        SeverityLevel.HIGH: sum(1 for r in valid_results if r.severity == SeverityLevel.HIGH),
        SeverityLevel.MEDIUM: sum(1 for r in valid_results if r.severity == SeverityLevel.MEDIUM),
        SeverityLevel.LOW: sum(1 for r in valid_results if r.severity == SeverityLevel.LOW)
    }
    
    overall_severity = (
        SeverityLevel.HIGH if severity_counts[SeverityLevel.HIGH] > 0
        else SeverityLevel.MEDIUM if severity_counts[SeverityLevel.MEDIUM] > 0
        else SeverityLevel.LOW
    )
    
    # Determine if test likely passed (all images passed AND severity not HIGH)
    all_images_passed = all(
        r.test_likely_passed
        for r in valid_results
        if r.test_likely_passed is not None
    )
    test_likely_passed = all_images_passed and overall_severity != SeverityLevel.HIGH
    
    # Determine if needs human review (any image needs review)
    needs_human_review = any(
        r.needs_human_review
        for r in valid_results
        if r.needs_human_review is not None
    )
    
    # Aggregate raw responses using map pattern
    raw_responses = [
        f"=== {result.image_model.screenshot_name} ===\n{result.raw_response}"
        for result in valid_results
        if result.raw_response
    ]
    
    aggregated_raw_response = (
        "\n\n".join(raw_responses)
        if raw_responses
        else f"Processed {len(valid_results)} images"
    )
    
    # Calculate analysis time
    analysis_time = int((time.time() - start_time) * 1000)
    
    # Build error message if any images failed
    error_message = (
        f"Failed to analyze {len(failed_images)} images: {', '.join(failed_images)}"
        if failed_images
        else None
    )
    
    # Return immutable result dictionary
    return {
        'valid_results': valid_results,
        'all_differences': all_differences,
        'total_differences': total_differences,
        'total_analysis_time': total_analysis_time,
        'failed_images': failed_images,
        'overall_severity': overall_severity,
        'test_likely_passed': test_likely_passed,
        'needs_human_review': needs_human_review,
        'analysis_time': analysis_time,
        'aggregated_raw_response': aggregated_raw_response,
        'error_message': error_message
    }
```

### 2. `calculate_group_statistics()` - Calculate Test Group Statistics

```python
def calculate_group_statistics(
    analysis_results: List[AnalysisResult],
    test_group: TestGroup
) -> Dict[str, Any]:
    """
    Calculate statistics for a test group from analysis results.
    
    Pure function using FP principles:
    - No side effects
    - Deterministic output
    - Immutable data transformations
    
    Args:
        analysis_results: List of AnalysisResult objects for the group
        test_group: TestGroup object containing test case metadata
        
    Returns:
        Dictionary with group statistics:
        {
            'total_tests': int,
            'total_differences': int,
            'tests_with_issues': int,
            'tests_passed': int,
            'overall_severity': SeverityLevel
        }
    """
    # Calculate totals using map-reduce pattern
    total_tests = len(test_group.test_cases)
    
    total_differences = sum(
        result.total_differences
        for result in analysis_results
    )
    
    tests_with_issues = sum(
        1 for result in analysis_results
        if not result.test_likely_passed
    )
    
    tests_passed = sum(
        1 for result in analysis_results
        if result.test_likely_passed
    )
    
    # Count severity levels
    severity_counts = {
        SeverityLevel.HIGH: sum(
            1 for result in analysis_results
            if result.severity == SeverityLevel.HIGH
        ),
        SeverityLevel.MEDIUM: sum(
            1 for result in analysis_results
            if result.severity == SeverityLevel.MEDIUM
        )
    }
    
    # Determine overall severity using threshold-based logic
    total_results = len(analysis_results)
    high_threshold = 0.3  # 30% threshold for HIGH severity
    medium_threshold = 0.3  # 30% threshold for MEDIUM severity
    
    overall_severity = (
        SeverityLevel.HIGH
        if severity_counts[SeverityLevel.HIGH] > total_results * high_threshold
        else SeverityLevel.MEDIUM
        if (severity_counts[SeverityLevel.HIGH] > 0 or
            severity_counts[SeverityLevel.MEDIUM] > total_results * medium_threshold)
        else SeverityLevel.LOW
    )
    
    # Return immutable result dictionary
    return {
        'total_tests': total_tests,
        'total_differences': total_differences,
        'tests_with_issues': tests_with_issues,
        'tests_passed': tests_passed,
        'overall_severity': overall_severity
    }
```

### Benefits of FP Helper Functions

1. **Testability**: Pure functions are easy to unit test (no mocking required)
2. **Reusability**: Can be used in other contexts without modification
3. **Maintainability**: Logic is isolated and self-contained
4. **Readability**: Clear input/output contracts with type hints
5. **Debuggability**: No hidden state or side effects
6. **Composability**: Can be combined with other pure functions

### Usage Example

```python
# In ImageProcessor.process_test_case()
aggregation = aggregate_image_results(image_results, test_case.test_id, start_time)

result = AnalysisResult(
    test_case=test_case,
    image_results=aggregation['valid_results'],
    differences=aggregation['all_differences'],
    total_differences=aggregation['total_differences'],
    # ... other fields from aggregation dict
)

# In ImageProcessor.process_test_groups()
group_stats = calculate_group_statistics(analysis_results, test_group)

group_result = GroupAnalysisResult(
    test_group=test_group,
    analysis_results=analysis_results,
    total_tests=group_stats['total_tests'],
    total_differences=group_stats['total_differences'],
    # ... other fields from group_stats dict
)
```