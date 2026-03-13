"""
Visual Diff Analyzer - Image Processor (V2 REFACTORED)
AI-powered visual difference analysis with analysis mode support

Changes from V1:
- Uses prepare_image_prompt_v2 instead of legacy prepare_image_prompt
- Supports analysis modes: standard, regression, feature_change
- Uses ConfigurationService for template configuration
- Maintains backward compatibility with use_jinja_template toggle
"""
import os
import asyncio
import json
import time
from typing import List, Optional
from pathlib import Path
import sys
import django
from django.conf import settings


sys.path.append(
    str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.visual_diff.data_model import (
    TestCase,
    TestGroup,
    ImageModel,
    ImageAnalysisResult,
    AnalysisResult,
    GroupAnalysisResult,
    SeverityLevel,
    FeatureChangeContext,
)
from qm_app.utils.logger import app_logger as logger
from qm_app.services.llm.vision_api_service import VisionAPIService

# Django setup
if not settings.configured:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE',
                          'quality_management.settings')
    django.setup()

from .image_processor_helper import (
    # V2 functions (preferred)
    get_template_config,
    prepare_image_prompt_v2,
    create_regression_context,
    create_feature_change_context,
    # Legacy functions (fallback)
    load_prompts,
    prepare_image_prompt,
    # Common helpers
    parse_analysis_response,
    convert_to_image_analysis_result,
    aggregate_image_results,
    calculate_group_statistics
)


class ImageProcessor:
    """
    AI-powered image processor for visual difference analysis with mode support.

    This class now supports three analysis modes:
    - standard: Normal visual diff with threshold tolerance
    - regression: Strict mode - all visible differences are potential failures
    - feature_change: Expected changes mode with reference images

    Example:
        # Standard analysis
        processor = ImageProcessor(vision_model='gpt-4-vision-preview')

        # Regression testing (strict)
        processor = ImageProcessor(
            vision_model='gpt-4-vision-preview',
            analysis_mode='regression'
        )

        # Feature change analysis
        feature_ctx = FeatureChangeContext(
            change_description='Header redesign with new logo',
            reference_image_urls=['data:image/png;base64,...']
        )
        processor = ImageProcessor(
            vision_model='gpt-4-vision-preview',
            analysis_mode='feature_change',
            feature_context=feature_ctx
        )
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
        use_mismatch_image: bool = False,
        # V2: New parameters for analysis mode
        analysis_mode: str = 'standard',
        feature_context: Optional[FeatureChangeContext] = None,
    ):
        """
        Initialize Image Processor with mode support.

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
            analysis_mode: 'standard' | 'regression' | 'feature_change'
            feature_context: Context for feature_change mode
        """
        self.vision_model = vision_model
        self.cache_ttl = cache_ttl
        self.timeout = timeout
        self.max_retries = max_retries
        self.cache_enabled = cache_enabled
        self.use_mismatch_image = use_mismatch_image
        self.semaphore = asyncio.Semaphore(concurrency_limit)

        # V2: Analysis mode configuration
        self.analysis_mode = analysis_mode
        self.feature_context = feature_context

        # Load template configuration
        self.template_config = get_template_config()
        self.use_jinja_templates = self.template_config.get('use_jinja_template', True)

        # Load legacy prompts only if Jinja2 is disabled
        if not self.use_jinja_templates:
            logger.info("Jinja2 templates disabled, loading legacy prompts")
            self.comparison_prompt, self.mismatch_prompt, self.comparison_with_mismatch_prompt = load_prompts()
        else:
            logger.info(f"Using Jinja2 templates with mode: {analysis_mode}")
            # Initialize legacy prompts as None (not needed when using Jinja2)
            self.comparison_prompt = None
            self.mismatch_prompt = None
            self.comparison_with_mismatch_prompt = None

        # Initialize VisionAPIService
        # VisionAPIService handles: API calls, retry logic, error handling
        self.vision_api_service = VisionAPIService(model=vision_model)

        logger.info(
            f"ImageProcessor initialized with VisionAPIService "
            f"(model={vision_model}, concurrency={concurrency_limit}, "
            f"cache_enabled={cache_enabled}, use_mismatch={use_mismatch_image}, "
            f"analysis_mode={analysis_mode}, use_jinja={self.use_jinja_templates})"
        )

    def _build_dynamic_context(self):
        """
        Build dynamic context based on analysis mode.

        Returns:
            VisualDiffDynamicPromptContext for the current mode, or None for standard
        """
        if self.analysis_mode == 'regression':
            return create_regression_context()
        elif self.analysis_mode == 'feature_change' and self.feature_context:
            return create_feature_change_context(
                change_description=self.feature_context.change_description,
                reference_images=self.feature_context.reference_image_urls
            )
        else:
            # Standard mode - no special context needed
            return None

    def _prepare_prompt(
        self,
        test_id: str,
        scenario: str,
        image_model: ImageModel
    ) -> str:
        """
        Prepare prompt using V2 or legacy method based on configuration.

        Args:
            test_id: Test case identifier
            scenario: Test scenario name
            image_model: Image model with image availability

        Returns:
            Rendered prompt string
        """
        if self.use_jinja_templates:
            # V2: Use Jinja2 templates with dynamic context
            dynamic_context = self._build_dynamic_context()
            return prepare_image_prompt_v2(
                test_id=test_id,
                scenario=scenario,
                image_model=image_model,
                dynamic_context=dynamic_context
            )
        else:
            # Legacy: Use old template selection logic
            # Determine analysis_mode for legacy (comparison vs mismatch)
            legacy_mode = 'comparison'  # Default to comparison for standard/regression
            return prepare_image_prompt(
                test_id, scenario, image_model, legacy_mode,
                self.comparison_prompt, self.mismatch_prompt,
                self.comparison_with_mismatch_prompt,
                use_mismatch_image=self.use_mismatch_image
            )

    def _prepare_images_list(self, image_model: ImageModel) -> List[str]:
        """
        Prepare images list for Vision API call.

        For feature_change mode, reference images are appended at the end.

        Args:
            image_model: Image model with image data URIs

        Returns:
            List of image data URIs for Vision API
        """
        images = []

        # Add test images based on configuration
        if self.use_mismatch_image and image_model.mismatch_data_uri:
            images = [
                image_model.baseline_data_uri,
                image_model.current_data_uri,
                image_model.mismatch_data_uri
            ]
        elif image_model.baseline_data_uri and image_model.current_data_uri:
            images = [
                image_model.baseline_data_uri,
                image_model.current_data_uri
            ]
        elif image_model.mismatch_data_uri:
            images = [
                image_model.mismatch_data_uri
            ]
        else:
            images = []

        # Filter out None values
        images = [img for img in images if img]

        # For feature_change mode, append reference images
        if self.analysis_mode == 'feature_change' and self.feature_context:
            for ref_img in self.feature_context.reference_image_urls:
                if ref_img:
                    images.append(ref_img)

        return images

    async def _analyze_with_vision_service(
        self,
        test_id: str,
        scenario: str,
        image_model: ImageModel
        # analysis_mode: str
    ) -> ImageAnalysisResult:
        """
        Analyze image using VisionAPIService with cost tracking.

        This method:
        1. Prepares prompt using V2 or legacy method based on config
        2. Builds images list (including reference images for feature mode)
        3. Calls VisionAPIService for API interaction
        4. Extracts usage metrics from response
        5. Parses response into ImageAnalysisResult with usage_metrics

        Args:
            test_id: Test case ID for context
            scenario: Test scenario for context
            image_model: Image model being analyzed

        Returns:
            ImageAnalysisResult object with usage_metrics populated
        """
        start_time = time.time()

        # Prepare prompt using V2 or legacy method
        prompt = self._prepare_prompt(test_id, scenario, image_model)

        # Prepare images list (includes reference images for feature mode)
        images = self._prepare_images_list(image_model)

        try:
            # Call VisionAPIService (handles caching, retry, error handling, API interaction)
            logger.info(
                f"Analyzing {image_model.screenshot_name} "
                f"(mode={self.analysis_mode}, images={len(images)})"
            )
            response = await self.vision_api_service.analyze_images(
                prompt=prompt,
                images=images,
                temperature=0.0,
                max_tokens=5000,
                cache_enabled=self.cache_enabled
            )

            # Extract response data from VisionAPIService response
            response_data = response.get('raw_response', {})
            analysis_time = int((time.time() - start_time) * 1000)

            # Extract usage metrics from response
            from qm_app.services.llm.models.open_router_model import OpenRouterUsageMetrics
            usage_metrics = OpenRouterUsageMetrics.from_response(
                response=response_data,
                model=self.vision_model,
                response_time_ms=analysis_time
            )
            # Calculate cost from config
            usage_metrics.calculate_cost_from_config()

            # Parse and return result (visual diff specific)
            parsed_response = parse_analysis_response(response_data)
            raw_response = json.dumps(response_data, indent=2)

            result = convert_to_image_analysis_result(
                image_model,
                parsed_response,
                raw_response,
                analysis_time,
                self.vision_model,
                usage_metrics=usage_metrics  # Pass usage metrics
            )
            if result.total_differences > 0 or result.test_likely_passed is False:
                logger.info(f"found {result.total_differences} differences in {image_model.screenshot_name}")

            logger.info(f"Successfully analyzed {image_model.screenshot_name}")
            return result

        except Exception as e:
            # Create error result (no usage metrics on error)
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
                error_message=f"Vision API failed: {str(e)}",
                usage_metrics=None  # No metrics on error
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
        # # Determine analysis mode
        # analysis_mode = 'mismatch' if (not image_model.baseline_image_element) else 'comparison'

        # logger.info(f"Processing image model: {image_model.screenshot_name} (mode: {analysis_mode})")

        # # Validate that we have required images
        # if not image_model.mismatch_image_element:
        #     logger.error(f"No mismatch image available for {image_model.screenshot_name}")
        #     return ImageAnalysisResult(
        #         image_model=image_model,
        #         differences=[],
        #         total_differences=0,
        #         severity=SeverityLevel.HIGH,
        #         test_likely_passed=None,
        #         vision_model=self.vision_model,
        #         vision_analysis_time=0,
        #         raw_response="",
        #         error_message="No mismatch image available"
        #     )

        # # For comparison mode, also validate baseline and current images
        # if analysis_mode == 'comparison':
        #     if not image_model.baseline_image_element or not image_model.current_image_element:
        #         logger.warning(
        #             f"Missing baseline or current image for {image_model.screenshot_name}, "
        #             f"using mismatch-only mode"
        #         )
        #         analysis_mode = 'mismatch'

        # Call VisionAPIService with concurrency control
        async with self.semaphore:
            result = await self._analyze_with_vision_service(
                test_id=test_id,
                scenario=scenario,
                image_model=image_model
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
            f"[START] Processing test case: {test_case.test_id} / {test_case.scenario} with analysis mode: {self.analysis_mode}"
            f"(cache_enabled={use_cache})"
        )

        # If cache enabled, try to retrieve from DB first
        # deprecate it as no analysis_mode is used for test analysis objects
        # if use_cache:
        #     from qm_app.services.visual_diff.db_utils import get_analysis_result_from_db

        #     db_result = get_analysis_result_from_db(
        #         test_case.test_id,
        #         test_case.scenario,
        #         vision_model=self.vision_model,
        #         analysis_mode=self.analysis_mode
        #     )
        #     if db_result:
        #         logger.info(
        #             f"Using cached DB result for {test_case.test_id} / {test_case.scenario}"
        #             f"(vision_model={self.vision_model}, analysis_mode={self.analysis_mode})"
        #         )
        #         # Update test_case reference in the result
        #         db_result.test_case = test_case
        #         return db_result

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
                test_likely_passed=False,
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
            error_message=aggregation['error_message'],
            usage_metrics=None  # Don't set from aggregation
        )

        # NEW: Call method to populate usage_metrics from image_results
        # This will update result.usage_metrics internally
        result.get_aggregated_usage_metrics()

        logger.info(
            f"[COMPLETE] Test case analysis complete for {test_case.test_id}: "
            f"{len(aggregation['valid_results'])} images processed, {aggregation['total_differences']} total differences"
        )

        # from qm_app.services.visual_diff.db_utils import save_analysis_result_to_db

        # save_success = save_analysis_result_to_db(result)
        # if save_success:
        #     logger.info(f"Successfully saved analysis result to DB for {test_case.test_id}")
        # else:
        #     logger.warning(f"Failed to save analysis result to DB for {test_case.test_id}")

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
                needs_human_review=group_stats['needs_human_review'],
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


# Example usage
async def main():
    """Example usage of ImageProcessor"""
    from qm_app.services.visual_diff.data_model import ReportType

    # Sample test case with image elements populated
    test_case = TestCase(
        test_id="TEST-001",
        scenario="Dossier_Automation/GM.T077_NumberFormat",
        test_url="http://example.com/test/001",
        match_result="FAIL",
        compare_result="FAIL",
        # Populated by ImageURLConverter
        baseline_image_element=["data:image/png;base64,..."],
        current_image_element=["data:image/png;base64,..."],
        mismatch_image_element=["data:image/png;base64,..."],
        report_type=ReportType.EXTENT_REPORT
    )

    # Create processor
    processor = ImageProcessor(
        concurrency_limit=3
    )

    # Process single test case
    result = await processor.process_test_case(test_case)

    print("\nAnalysis Result:")
    print(f"  Test: {result.test_case.test_id}")
    print(f"  Differences: {result.total_differences}")
    print(f"  Severity: {result.severity.value}")
    print(f"  Likely Passed: {result.test_likely_passed}")
    print(f"  Analysis Time: {result.vision_analysis_time}ms")
    print("\nDifference Details:")
    for diff in result.differences:
        print(
            f"  - {diff.category.value}: {diff.summary} (confidence: {diff.confidence})")

    # Process batch
    test_cases = [test_case] * 3

    def progress_update(current, total, result):
        print(f"Progress: {current}/{total} - {result.test_case.test_id}")

    results = await processor.process_batch(
        test_cases,
        progress_callback=progress_update
    )

    print("\n\nBatch Processing Complete:")
    print(f"  Total: {len(results)}")
    print(f"  Passed: {sum(1 for r in results if r.test_likely_passed)}")
    print(f"  Failed: {sum(1 for r in results if not r.test_likely_passed)}")


if __name__ == "__main__":
    asyncio.run(main())
