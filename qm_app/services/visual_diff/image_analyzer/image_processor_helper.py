import json
import sys
from typing import Any, Dict, List, Optional
from pathlib import Path


sys.path.append(
    str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from qm_app.services.visual_diff.data_model import (
    ImageModel,
    ImageAnalysisResult,
    AnalysisResult,
    DifferenceDetail,
    DifferenceCategory,
    SeverityLevel
)
from qm_app.services.prompt_templates import (
    Jinja2PromptTemplateService,
    VisualDiffImageContext,
    VisualDiffDynamicPromptContext,
    PromptTemplateService
)
from qm_app.utils.logger import app_logger as logger


# ============================================================================
# Template Configuration
# ============================================================================

def get_template_config() -> dict:
    """
    Get template configuration from visual_model.yaml using ConfigurationService.

    Returns:
        Dict with use_jinja_template, template_file, template_name

    Example:
        config = get_template_config()
        if config['use_jinja_template']:
            # Use Jinja2 template
            template_file = config['template_file']
            template_name = config['template_name']
    """
    from qm_app.services.configuration_service.configuration_service import ConfigurationService

    config_service = ConfigurationService()

    # Load template configuration from visual_model.yaml
    return {
        'use_jinja_template': config_service.get_value(
            'visual_model', 'template.use_jinja_template', default=True
        ),
        'template_file': config_service.get_value(
            'visual_model', 'template.template_file', default='visual_diff_analysis_v2.yaml'
        ),
        'template_name': config_service.get_value(
            'visual_model', 'template.template_name', default='visual-diff-unified'
        ),
    }


# ============================================================================
# Prompt Loading - New Jinja2-based Implementation (Phase 1)
# ============================================================================

def prepare_image_prompt_v2(
    test_id: str,
    scenario: str,
    image_model: ImageModel,
    dynamic_context: Optional[VisualDiffDynamicPromptContext] = None
) -> str:
    """
    Prepare a fully rendered prompt using the unified Jinja2 template.

    This replaces the complexity of choosing between multiple prompt templates
    with a single unified template that adapts based on available images.

    Args:
        test_id: Test identifier
        scenario: Test scenario name
        image_model: ImageModel with image availability info
        dynamic_context: Optional user-provided analysis context

    Returns:
        Fully rendered prompt string ready for API call

    Example:
        # Standard analysis
        prompt = prepare_image_prompt_v2('TEST-001', 'Login Flow', image_model)

        # Regression testing
        dynamic_ctx = create_regression_context()
        prompt = prepare_image_prompt_v2('TEST-001', 'Regression', image_model, dynamic_ctx)
    """
    panel_name = image_model.screenshot_name
    image_context = VisualDiffImageContext.from_image_model(image_model)
    # Build merged context for the generic service
    context = {
        'test_name': test_id,
        'scenario': scenario,
        'panel_name': panel_name,
        **image_context.to_dict()
    }

    if dynamic_context:
        context.update(dynamic_context.to_dict())

    try:
        prompt = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )
        return prompt

    except Exception as e:
        logger.error(f"Failed to prepare Jinja2 prompt: {e}")
        # Fallback to original implementation
        logger.info("Falling back to original prepare_image_prompt")
        comparison_prompt, mismatch_prompt, comparison_with_mismatch_prompt = load_prompts()
        return prepare_image_prompt(
            test_id, scenario, image_model, 'comparison',
            comparison_prompt, mismatch_prompt, comparison_with_mismatch_prompt
        )


# ============================================================================
# Dynamic Context Builders (Phase 1)
# ============================================================================

def create_regression_context() -> VisualDiffDynamicPromptContext:
    """
    Create a VisualDiffDynamicPromptContext configured for regression testing.

    In regression mode, all visible differences are considered failures
    unless they fall within acceptable thresholds.

    Returns:
        VisualDiffDynamicPromptContext configured for regression testing

    Example:
        ctx = create_regression_context()
        prompt = prepare_image_prompt_v2('TEST-001', 'Regression', image_model, ctx)
    """
    return VisualDiffDynamicPromptContext(
        analysis_mode='regression'
    )


def create_feature_change_context(
    change_description: str,
    reference_images: Optional[List[str]] = None
) -> VisualDiffDynamicPromptContext:
    """
    Create a VisualDiffDynamicPromptContext for feature change validation.

    In feature change mode, expected changes (as described by the user)
    are not flagged as failures. Only unexpected differences are reported.

    Args:
        change_description: Text description of expected changes
        reference_images: Optional list of reference image URLs (mockups, designs)

    Returns:
        VisualDiffDynamicPromptContext configured for feature change validation

    Example:
        ctx = create_feature_change_context(
            change_description='Header redesign: new logo and blue color scheme',
            reference_images=['data:image/png;base64,...']
        )
        prompt = prepare_image_prompt_v2('FEAT-001', 'Header Update', image_model, ctx)
    """
    return VisualDiffDynamicPromptContext(
        analysis_mode='feature_change',
        change_description=change_description,
        reference_images=reference_images or []
    )


def create_custom_context(**kwargs) -> VisualDiffDynamicPromptContext:
    """
    Create a VisualDiffDynamicPromptContext with custom parameters.

    Args:
        **kwargs: Any valid VisualDiffDynamicPromptContext fields or additional_context

    Returns:
        VisualDiffDynamicPromptContext with provided configuration

    Example:
        ctx = create_custom_context(
            analysis_mode='standard',
            additional_context={
                'focus_area': 'navigation',
                'ignore_ads': True
            }
        )
    """
    known_fields = {'analysis_mode', 'change_description', 'reference_images'}

    main_fields = {k: v for k, v in kwargs.items() if k in known_fields}
    additional = {k: v for k, v in kwargs.items() if k not in known_fields}

    if additional:
        main_fields['additional_context'] = additional

    return VisualDiffDynamicPromptContext(**main_fields)


# ============================================================================
# Original Implementation (Backward Compatibility)
# ============================================================================


def load_prompts():
    """Load prompt templates from YAML"""
    try:
        comparison_prompt = PromptTemplateService.load_prompt_template(
            prompt_file='visual_diff_analysis.yaml',
            template_name='visual-diff-comparison'
        )

        mismatch_prompt = PromptTemplateService.load_prompt_template(
            prompt_file='visual_diff_analysis.yaml',
            template_name='visual-diff-mismatch-analysis'
        )

        comparison_with_mismatch_prompt = PromptTemplateService.load_prompt_template(
            prompt_file='visual_diff_analysis.yaml',
            template_name='visual-diff-comparison-with-mismatch'
        )

        logger.info("Successfully loaded visual diff analysis prompts")
        return comparison_prompt, mismatch_prompt, comparison_with_mismatch_prompt
    except Exception as e:
        logger.error(f"Failed to load prompt templates: {e}")
        raise


def get_image_cache_key(test_id: str, scenario: str, image_model: ImageModel, analysis_mode: str, vision_model: str = None) -> str:
    model = vision_model or image_model.vision_model
    return f"visual_diff:image_analysis:{analysis_mode}:{model}:{test_id}:{scenario}:{image_model.screenshot_name}"


def prepare_image_prompt(test_id: str, scenario: str, image_model: ImageModel, analysis_mode: str, comparison_prompt, mismatch_prompt, comparison_with_mismatch_prompt, use_mismatch_image: bool = True) -> str:
    panel_name = image_model.screenshot_name
    context = {
        'test_name': test_id,
        'scenario': scenario,
        'panel_name': panel_name
    }

    if analysis_mode == 'comparison':
        if use_mismatch_image:
            return comparison_with_mismatch_prompt.format(**context)
        else:
            return comparison_prompt.format(**context)
    else:
        return mismatch_prompt.format(**context)


def prepare_image_api_payload(image_model: ImageModel, prompt: str, analysis_mode: str, vision_model: str, use_mismatch_image: bool) -> Dict[str, Any]:
    content = [{"type": "text", "text": prompt}]
    if analysis_mode == 'comparison':
        if image_model.baseline_image_element:
            content.append({"type": "image_url", "image_url": {"url": image_model.baseline_image_element}})
        if image_model.current_image_element:
            content.append({"type": "image_url", "image_url": {"url": image_model.current_image_element}})
        if use_mismatch_image and image_model.mismatch_image_element:
            content.append({"type": "image_url", "image_url": {"url": image_model.mismatch_image_element}})
    else:
        if image_model.mismatch_image_element:
            content.append({"type": "image_url", "image_url": {"url": image_model.mismatch_image_element}})
    return {
        "model": vision_model,
        "messages": [{"role": "user", "content": content}],
        "temperature": 0.0,
        "max_tokens": 5000,
        "response_format": {"type": "json_object"}
    }


def parse_analysis_response(response_data: Dict[str, Any]) -> Dict[str, Any]:
    try:
        content = response_data.get('choices', [{}])[0].get('message', {}).get('content', '{}')
        result = json.loads(content)
        result.setdefault('differences', [])
        result.setdefault('total_differences', len(result['differences']))
        diff_count = result['total_differences']
        result.setdefault('severity', 'LOW' if diff_count <= 2 else 'MEDIUM' if diff_count <= 5 else 'HIGH')
        result.setdefault('test_likely_passed', diff_count == 0 and not result.get('error_message'))
        return result
    except json.JSONDecodeError as e:
        logger.error(f"Initial JSON parse failed: {e}.")
        # # Attempt to repair truncated JSON
        # content = response_data.get('choices', [{}])[0].get('message', {}).get('content', '{}')
        # repaired_result = _attempt_json_repair(content, e)
        # if repaired_result:
        #     logger.info("Successfully repaired malformed JSON response")
        #     return repaired_result
        # # If repair fails, log the problematic content and raise
        # logger.error(f"Failed to parse JSON response after repair attempts: {e}")
        # logger.error(f"Problematic content (first 500 chars): {content[:500]}")
        raise ValueError(f"Invalid JSON response from vision model: {e}")


def convert_to_image_analysis_result(
    image_model: ImageModel,
    parsed_response: Dict[str, Any],
    raw_response: str,
    analysis_time: int,
    vision_model: str,
    usage_metrics: Optional[Any] = None
) -> ImageAnalysisResult:
    """
    Convert parsed vision API response to ImageAnalysisResult.

    Args:
        image_model: The image model being analyzed
        parsed_response: Parsed JSON response from vision API
        raw_response: Raw response string for debugging
        analysis_time: Time taken for analysis in milliseconds
        vision_model: Name of the vision model used
        usage_metrics: Optional OpenRouterUsageMetrics for cost tracking

    Returns:
        ImageAnalysisResult with all fields populated including usage_metrics
    """
    differences = [
        DifferenceDetail(
            category=DifferenceCategory[diff.get('category', 'RENDERING_ISSUE')] if 'category' in diff else DifferenceCategory.RENDERING_ISSUE,
            confidence=float(diff.get('confidence', 0.0)),
            location_description=diff.get('location_description', ''),
            screenshot_name=image_model.screenshot_name,
            location_bounds=diff.get('location_bounds'),
            baseline_value=diff.get('baseline_value'),
            current_value=diff.get('current_value'),
            summary=diff.get('summary', '')
        ) for diff in parsed_response.get('differences', [])
    ]
    severity = SeverityLevel[parsed_response.get('severity', 'MEDIUM').upper()] if 'severity' in parsed_response else SeverityLevel.MEDIUM
    total_diffs = parsed_response.get('total_differences', len(differences))
    raw_likely_passed = parsed_response.get('test_likely_passed', False)
    has_production_expected = any(diff.category == DifferenceCategory.PRODUCTION_EXPECTED_CHANGE for diff in differences)
    test_likely_passed = has_production_expected or raw_likely_passed
    needs_human_review = has_production_expected or parsed_response.get('needs_human_review', not test_likely_passed)  # If has production expected or not likely passed, needs review
    return ImageAnalysisResult(
        image_model=image_model,
        differences=differences,
        total_differences=total_diffs,
        severity=severity,
        test_likely_passed=test_likely_passed,
        needs_human_review=needs_human_review,
        vision_model=vision_model,
        vision_analysis_time=analysis_time,
        raw_response=raw_response,
        usage_metrics=usage_metrics  # Include usage metrics
    )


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
            'overall_severity': SeverityLevel,
            'test_likely_passed': bool,
            'needs_human_review': bool,
            'analysis_time': int,
            'aggregated_raw_response': str,
            'error_message': Optional[str]
        }
    """
    import time

    # Filter valid results (not exceptions)
    valid_results = [r for r in image_results if not isinstance(r, Exception)]

    # Log exceptions
    for result in image_results:
        if isinstance(result, Exception):
            logger.error(f"Skipping exception result in aggregation for {test_id}: {result}")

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

    # REMOVED: Cost calculation - let AnalysisResult handle aggregation via get_aggregated_usage_metrics()

    # Return immutable result dictionary
    return {
        'valid_results': valid_results,
        'all_differences': all_differences,
        'total_differences': total_differences,
        'overall_severity': overall_severity,
        'test_likely_passed': test_likely_passed,
        'needs_human_review': needs_human_review,
        'analysis_time': analysis_time,
        'aggregated_raw_response': aggregated_raw_response,
        'error_message': error_message
    }


def calculate_group_statistics(
    analysis_results: List[AnalysisResult],
    test_group: Any  # TestGroup type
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
            'needs_human_review': int,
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

    # Count tests that passed but need human review
    needs_human_review = sum(
        1 for result in analysis_results
        if result.test_likely_passed is True and result.needs_human_review is True
    )

    tests_passed = sum(
        1 for result in analysis_results
        if result.test_likely_passed is True and result.needs_human_review is False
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
        ),
        SeverityLevel.LOW: sum(
            1 for result in analysis_results
            if result.severity == SeverityLevel.LOW
        )
    }

    # Determine overall severity using threshold-based logic
    total_results = len(analysis_results)
    high_threshold = 0.3  # 30% threshold for HIGH severity
    medium_threshold = 0.3  # 30% threshold for MEDIUM severity

    # Determine overall severity
    has_high = severity_counts[SeverityLevel.HIGH] > 0
    has_medium = severity_counts[SeverityLevel.MEDIUM] > total_results * medium_threshold
    high_threshold_exceeded = severity_counts[SeverityLevel.HIGH] > total_results * high_threshold

    if high_threshold_exceeded:
        overall_severity = SeverityLevel.HIGH
    elif has_high or has_medium:
        overall_severity = SeverityLevel.MEDIUM
    else:
        overall_severity = SeverityLevel.LOW

    # Return immutable result dictionary
    return {
        'total_tests': total_tests,
        'total_differences': total_differences,
        'tests_with_issues': tests_with_issues,
        'tests_passed': tests_passed,
        'needs_human_review': needs_human_review,
        'overall_severity': overall_severity
    }
