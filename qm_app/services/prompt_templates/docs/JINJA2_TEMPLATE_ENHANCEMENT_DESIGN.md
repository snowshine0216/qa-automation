# Jinja2 Template Enhancement Design

## Overview

This design document describes the enhancement of the `PromptTemplateService` to support **Jinja2 templating**, enabling:

1. **Conditional Prompt Rendering**: Dynamic prompt content based on available images
2. **Template Consolidation**: Merge multiple related templates into a single file with conditional logic
3. **Dynamic User Context**: Support user-provided conditions to modify prompt behavior
4. **Enhanced Loading API**: Improve `load_prompts` in `image_processor_helper.py`

## Problem Statement

### Current Issues

1. **Template Duplication**: `visual_diff_analysis.yaml` contains three similar templates (`visual-diff-comparison`, `visual-diff-mismatch-analysis`, `visual-diff-comparison-with-mismatch`) with **60%+ duplicated content**
2. **Static Templates**: No support for dynamic conditions (e.g., regression test mode vs. feature change mode)
3. **Limited Flexibility**: Cannot adapt prompts based on runtime context without creating separate templates
4. **Rigid Image Handling**: Template selection is hardcoded based on image count, not content-aware

### Desired State

- **Single Template**: One unified template with Jinja2 conditionals for image scenarios
- **Dynamic Context**: Support for user-provided context (regression mode, feature changes)
- **Extensible**: Easy to add new conditions without code changes

---

## Design

### 1. Enhanced YAML Structure with Jinja2

#### New Visual Diff Analysis Template

**File**: `prompt_template_files/visual_diff_analysis_v2.yaml`

```yaml
prompt-templates:
  description: Visual difference analysis prompt templates with Jinja2 support
  version: 2.0
  engine: jinja2  # Indicates this file uses Jinja2 templating

content:
  - name: visual-diff-unified
    description: Unified visual diff analysis with conditional rendering based on available images
    variables:
      required:
        - test_name
        - scenario
        - panel_name
      optional:
        - analysis_mode      # 'regression' | 'feature_change' | 'standard'
        - change_description # User-provided description of expected changes
        - strict_mode        # Boolean, if true all differences are failures
    content: |
      You are an expert visual QA analyst specializing in automated UI testing. Your task is to analyze visual differences between screenshots to identify and categorize test failures.

      **Test Context:**
      - Test Name: {{ test_name }}
      - Scenario: {{ scenario }}
      - Panel/Module: {{ panel_name }}
      - Expected State: Visual regression test baseline
      {% if analysis_mode == 'regression' %}
      - Analysis Mode: REGRESSION TEST - All visible differences should be considered failures unless they fall within acceptable thresholds
      {% elif analysis_mode == 'feature_change' %}
      - Analysis Mode: FEATURE CHANGE - Expected modifications are provided below
      {% endif %}

      {% if change_description %}
      **Expected Changes (User Provided):**
      {{ change_description }}
      {% if has_reference_images %}
      Note: Additional reference images are provided at the end of the image array to help you understand the expected changes. Please compare these reference images with the baseline/current screenshots to determine if the differences are expected.
      {% endif %}
      Note: Differences matching the expected changes should be categorized as PRODUCTION_EXPECTED_CHANGE with needs_human_review=true, test_likely_passed=true
      {% endif %}

      {# ========== IMAGE SECTION - Conditional based on available images ========== #}
      {% if has_baseline and has_current and has_mismatch %}
      {# Three images provided: baseline, current, and mismatch #}
      **Images Provided:**
      Image 1: Baseline screenshot (expected/reference)
      Image 2: Current screenshot (actual test result)
      Image 3: Mismatch image highlighting differences

      **Your Task:**
      1. Examine the mismatch image together with the baseline and current screenshots to identify and categorize all visual differences. 
      2. Judge whether it's a false alarm by analyzing the context and nature of these differences. 
      3. Output a structured JSON response with the following categories:

      {% elif has_baseline and has_current %}
      {# Two images provided: baseline and current only #}
      **Images Provided:**
      Image 1: Baseline screenshot (expected/reference)
      Image 2: Current screenshot (actual test result)

      **Your Task:**
      Compare the two images side-by-side and identify all visual differences. Analyze both the baseline and current screenshots to understand the context and nature of these differences. Output a structured JSON response with the following categories:

      {% elif has_mismatch %}
      {# Only mismatch image provided #}
      **Image Provided:**
      Mismatch/Difference image showing highlighted areas where baseline and current screenshots differ.
      The image has two sections side-by-side with highlighted regions indicating differences.
      Left side represents the baseline, right side represents the current screenshot.

      **Your Task:**
      Analyze this mismatch image and identify all visual differences. You should focus on the highlighted regions which indicate where the baseline and current screenshots differ.
      Infer the nature and category of differences from the visual cues in the mismatch image. Output a structured JSON response.

      {% else %}
      {# Fallback - should not happen #}
      **Error:** No valid images provided for analysis.
      {% endif %}

      {# ========== DIFFERENCE CATEGORIES - Shared across all modes ========== #}
      **Difference Categories:**
      1. **TEXT_CHANGE**: Text content modifications (labels, values, titles, headings)
      2. **NUMBER_FORMAT**: Number formatting differences (currency symbols, decimal places, thousand separators, scientific notation)
      3. **DATE_FORMAT**: Date/time formatting differences (MM/DD/YYYY vs DD/MM/YYYY, 12h vs 24h time, timezone display)
      4. **COLOR_DEVIATION**: Color scheme differences (background colors, text colors, chart colors, border colors)
      5. **LAYOUT_SHIFT**: Element position or alignment changes (spacing, margins, element positions, grid alignment)
      6. **CHART_VALUE_ANOMALY**: Chart data value differences or calculation errors (bar heights, line graph points, pie chart percentages)
      7. **INTERACTIVE_CONTROL_STATE**: Button states, checkbox states, dropdown selections, toggle states
      8. **MISSING_ELEMENT**: Elements present in baseline but missing in current (buttons, labels, icons, sections)
      9. **EXTRA_ELEMENT**: New elements in current not in baseline (new buttons, additional fields, extra labels)
      10. **RENDERING_ISSUE**: Font rendering, image quality, anti-aliasing problems, pixelation, blurriness
      11. **PRODUCTION_EXPECTED_CHANGE**: Expected production changes that are not issues

      **Acceptable Thresholds for Minor Differences (CRITICAL - MUST APPLY):**
      - **Color Deviation**: RGB difference ≤ 5 units per channel (e.g., RGB(100,150,200) vs RGB(103,152,198))
      - **Layout Shift**: Position changes ≤ 2 pixels in any direction
      - **Font Rendering**: Anti-aliasing or subpixel rendering differences affecting edges by ≤ 1 pixel
      - **Icon Smoothing**: Color smoothing variations on icon edges with RGB difference ≤ 3 units
      - **Text Smoothing**: Anti-aliasing differences on text with edge variation ≤ 1 pixel
      - **Shadow/Border**: Soft shadow or border rendering differences ≤ 2 pixels blur radius
      - **Opacity**: Transparency differences ≤ 5% (alpha channel difference ≤ 13/255)

      **MANDATORY THRESHOLD APPLICATION RULES:**
      1. **Estimate Quantitative Values**: For each difference, estimate the actual numeric deviation
      2. **Compare Against Thresholds**: Check if the estimated value is within the threshold above
      3. **Auto-Pass Logic**: If ALL differences fall within thresholds → MUST set test_likely_passed=true AND needs_human_review=false
      4. **Severity Downgrade**: Differences within thresholds MUST be marked as severity="LOW"
      5. **Category Override**: If within thresholds, prefer categorizing as PRODUCTION_EXPECTED_CHANGE or RENDERING_ISSUE


      {# ========== OUTPUT FORMAT - Shared across all modes ========== #}
      **Output Format (Strict JSON):**
      {{ '{' }}{
        "differences": [
          {{ '{' }}{
            "category": "CATEGORY_NAME",
            "confidence": 0.95,
            "location_description": "Specific location in the UI",
            "location_bounds": "x:100,y:200,w:50,h:30",
            "baseline_value": "Value in baseline",
            "current_value": "Value in current",
            "summary": "Brief description of the difference"
          {{ '}' }}}
        ],
        "total_differences": 0,
        "severity": "HIGH|MEDIUM|LOW",
        "test_likely_passed": true|false,
        "needs_human_review": true|false
      {{ '}' }}}

      {# ========== GUIDELINES - Mode-specific adjustments ========== #}
      **Important Guidelines:**
      - Be precise and specific in your observations
      {% if analysis_mode == 'regression' and strict_mode %}
      - STRICT MODE: ALL visual differences MUST be treated as failures (test_likely_passed=false)
      - Even minor cosmetic differences should be flagged for review
      {% else %}
      - Focus on factual visual differences only
      - If no differences found (negligible to human eyes), return empty differences array and test_likely_passed=true
      - If differences are minimal or not significant, return differences array and set test_likely_passed=true
      - If differences are present but not critical, set test_likely_passed=true and needs_human_review=true
      {% endif %}
      - Provide confidence score (0.0-1.0) for each finding
      - Location description should be clear (e.g., "Top-right corner of navigation bar")
      - For severity assessment:
        * HIGH: Critical visual differences that impact functionality or data accuracy
        * MEDIUM: Noticeable differences that may affect user experience
        * LOW: Minor cosmetic differences within acceptable thresholds
      - Return ONLY valid JSON, no additional text or explanations
```

---

### 2. Enhanced PromptTemplateService (Modular Structure)

The enhanced service is split into **3 separate files** for better maintainability:

```
qm_app/services/prompt_templates/
├── __init__.py                    # Updated exports
├── exceptions.py                  # Custom exceptions
├── models.py                      # Data classes
├── jinja2_template_service.py     # Jinja2 service
├── prompt_template_service.py     # Original service (unchanged)
└── prompt_template_files/
    ├── visual_diff_analysis.yaml      # Original (v1)
    └── visual_diff_analysis_v2.yaml   # New Jinja2 template
```

---

#### 2.1 Custom Exceptions

**File**: `exceptions.py`

```python
"""
Custom exceptions for prompt template operations.

This module defines exception classes for handling errors in prompt template
loading, rendering, and validation.
"""


class PromptTemplateError(Exception):
    """
    Base exception for all prompt template errors.
    
    All custom exceptions in this module inherit from this class,
    allowing callers to catch all prompt-related errors with a single except clause.
    
    Example:
        try:
            template = Jinja2PromptTemplateService.load_jinja2_template(...)
        except PromptTemplateError as e:
            logger.error(f"Template operation failed: {e}")
    """
    pass


class TemplateNotFoundError(PromptTemplateError):
    """
    Raised when a requested template cannot be found.
    
    This error occurs when:
    - The template name doesn't exist in the YAML file
    - The YAML file doesn't exist at the expected path
    
    Attributes:
        template_name: Name of the template that was requested
        file_path: Path to the YAML file where the template was expected
    """
    
    def __init__(self, message: str, template_name: str = None, file_path: str = None):
        super().__init__(message)
        self.template_name = template_name
        self.file_path = file_path


class TemplateRenderError(PromptTemplateError):
    """
    Raised when template rendering fails.
    
    This error occurs when:
    - A required variable is missing from the context
    - Jinja2 fails to render the template due to syntax issues
    - Template output validation fails
    
    Attributes:
        template_name: Name of the template that failed to render
        missing_variables: List of variables that were missing (if applicable)
    """
    
    def __init__(self, message: str, template_name: str = None, missing_variables: list = None):
        super().__init__(message)
        self.template_name = template_name
        self.missing_variables = missing_variables or []


class InvalidYAMLError(PromptTemplateError):
    """
    Raised when YAML file structure is invalid.
    
    This error occurs when:
    - The YAML file cannot be parsed
    - Required keys are missing (e.g., 'content')
    - The YAML structure doesn't match the expected schema
    
    Attributes:
        file_path: Path to the invalid YAML file
        validation_error: Specific validation error message
    """
    
    def __init__(self, message: str, file_path: str = None, validation_error: str = None):
        super().__init__(message)
        self.file_path = file_path
        self.validation_error = validation_error


class TemplateValidationError(PromptTemplateError):
    """
    Raised when template content validation fails.
    
    This error occurs when:
    - Required variables declared in YAML are not provided
    - Variable types don't match expected types
    - Custom validation rules fail
    
    Attributes:
        template_name: Name of the template that failed validation
        validation_errors: Dict mapping field names to error messages
    """
    
    def __init__(self, message: str, template_name: str = None, validation_errors: dict = None):
        super().__init__(message)
        self.template_name = template_name
        self.validation_errors = validation_errors or {}
```

---

#### 2.2 Data Classes

**File**: `models.py`

```python
"""
Data models for prompt template context and configuration.

This module contains dataclasses used to structure context data
for Jinja2 template rendering, particularly for visual diff analysis.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum


class VisualDiffAnalysisMode(str, Enum):
    """Analysis modes for visual diff comparison."""
    STANDARD = 'standard'
    REGRESSION = 'regression'
    FEATURE_CHANGE = 'feature_change'


@dataclass
class VisualDiffImageContext:
    """
    Context for image availability in visual diff analysis.
    
    This class tracks which images are available for analysis,
    enabling the Jinja2 template to conditionally render appropriate
    prompt sections based on the available image types.
    
    Note: This class is specific to Visual Diff service and should be used
    only with visual diff related templates.
    
    Attributes:
        has_baseline: True if baseline (reference) image is available
        has_current: True if current (actual) screenshot is available
        has_mismatch: True if mismatch/diff image is available
        
    Example:
        # Create from boolean flags
        ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=False)
        
        # Create from ImageModel
        ctx = VisualDiffImageContext.from_image_model(image_model)
    """
    has_baseline: bool = False
    has_current: bool = False
    has_mismatch: bool = False
    
    @classmethod
    def from_image_model(cls, image_model) -> 'VisualDiffImageContext':
        """
        Create VisualDiffImageContext from an ImageModel instance.
        
        Args:
            image_model: An ImageModel object with image element attributes
            
        Returns:
            VisualDiffImageContext with boolean flags based on image availability
        """
        return cls(
            has_baseline=bool(getattr(image_model, 'baseline_image_element', None)),
            has_current=bool(getattr(image_model, 'current_image_element', None)),
            has_mismatch=bool(getattr(image_model, 'mismatch_image_element', None))
        )
    
    @classmethod
    def from_dict(cls, data: Dict[str, bool]) -> 'VisualDiffImageContext':
        """
        Create VisualDiffImageContext from a dictionary.
        
        Args:
            data: Dict with 'has_baseline', 'has_current', 'has_mismatch' keys
            
        Returns:
            VisualDiffImageContext instance
        """
        return cls(
            has_baseline=data.get('has_baseline', False),
            has_current=data.get('has_current', False),
            has_mismatch=data.get('has_mismatch', False)
        )
    
    def to_dict(self) -> Dict[str, bool]:
        """Convert to dictionary for template rendering."""
        return {
            'has_baseline': self.has_baseline,
            'has_current': self.has_current,
            'has_mismatch': self.has_mismatch
        }
    
    def get_image_count(self) -> int:
        """Return the number of available images."""
        return sum([self.has_baseline, self.has_current, self.has_mismatch])
    
    def get_analysis_type(self) -> str:
        """
        Determine the analysis type based on available images.
        
        Returns:
            'three_images': baseline + current + mismatch
            'two_images': baseline + current
            'mismatch_only': only mismatch
            'none': no images
        """
        if self.has_baseline and self.has_current and self.has_mismatch:
            return 'three_images'
        elif self.has_baseline and self.has_current:
            return 'two_images'
        elif self.has_mismatch:
            return 'mismatch_only'
        else:
            return 'none'


@dataclass 
class VisualDiffDynamicPromptContext:
    """
    Dynamic context for Visual Diff prompt customization.
    
    This class allows runtime customization of visual diff prompt templates,
    enabling different analysis modes (regression vs feature change)
    and user-provided context that influences how the AI interprets
    visual differences.
    
    Note: This class is specific to Visual Diff service and should be used
    only with visual diff related templates.
    
    IMPORTANT: Reference Images Handling
    ------------------------------------
    Reference images (e.g., mockups, design specs) should NOT be embedded in the prompt.
    Instead, they should be passed to the Vision API service call via the `images_url` array.
    
    When reference images are provided:
    1. The `reference_images` list contains URLs/data URIs for reference images
    2. These images should be appended to the vision API's `images_url` array
       (placed AFTER the baseline/current/mismatch images)
    3. The `has_reference_images` flag will be True in the template context,
       enabling the prompt to inform the AI about the additional reference images
    
    Attributes:
        analysis_mode: The type of analysis to perform
            - 'standard': Normal visual diff analysis
            - 'regression': Strict mode where all differences are potential failures
            - 'feature_change': Expected changes are provided and should be ignored
        change_description: User-provided description of expected changes
            (only used in 'feature_change' mode)
        strict_mode: If True, all differences are treated as failures
            regardless of severity
        additional_context: Key-value pairs for custom template variables
        reference_images: List of reference image URLs/data URIs for feature change context.
            These images are NOT embedded in the prompt. Instead, they should be passed
            to the Vision API service call's `images_url` array (appended after
            baseline/current/mismatch images).
        
    Example:
        # Regression test mode
        ctx = VisualDiffDynamicPromptContext(
            analysis_mode='regression',
            strict_mode=True
        )
        
        # Feature change mode with description
        ctx = VisualDiffDynamicPromptContext(
            analysis_mode='feature_change',
            change_description='Header redesign: new blue color scheme'
        )
        
        # Feature change mode with reference images
        ctx = VisualDiffDynamicPromptContext(
            analysis_mode='feature_change',
            change_description='Header redesign per new mockup',
            reference_images=['https://example.com/mockup.png', 'data:image/png;base64,...']
        )
        # When calling Vision API:
        # images_url = [baseline_url, current_url, mismatch_url] + ctx.reference_images
        
        # Custom context with additional variables
        ctx = VisualDiffDynamicPromptContext(
            additional_context={
                'ignore_regions': ['footer', 'sidebar'],
                'tolerance_percent': 5
            }
        )
    """
    analysis_mode: str = 'standard'
    change_description: Optional[str] = None
    strict_mode: bool = False
    additional_context: Dict[str, Any] = field(default_factory=dict)
    reference_images: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        """Validate analysis_mode after initialization."""
        valid_modes = {'standard', 'regression', 'feature_change'}
        if self.analysis_mode not in valid_modes:
            raise ValueError(
                f"Invalid analysis_mode '{self.analysis_mode}'. "
                f"Must be one of: {valid_modes}"
            )
    
    @property
    def has_reference_images(self) -> bool:
        """Check if reference images are available for the analysis."""
        return bool(self.reference_images)
    
    def get_images_for_vision_api(self, baseline_url: str = None, current_url: str = None, mismatch_url: str = None) -> List[str]:
        """
        Get the complete list of image URLs for the Vision API call.
        
        Baseline/current/mismatch images come first, followed by
        reference images appended at the end.
        
        Args:
            baseline_url: URL/data URI of the baseline image
            current_url: URL/data URI of the current image  
            mismatch_url: URL/data URI of the mismatch/diff image
            
        Returns:
            List of image URLs with reference images at the end
        """
        images = []
        if baseline_url:
            images.append(baseline_url)
        if current_url:
            images.append(current_url)
        if mismatch_url:
            images.append(mismatch_url)
        images.extend(self.reference_images)  # Append reference images at the end
        return images
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for template rendering.
        
        Note: The `reference_images` list is NOT included in the dict
        since images should be passed to the Vision API, not the prompt.
        The `has_reference_images` boolean is included for template conditionals.
        
        Returns:
            Dict containing all context variables for Jinja2
        """
        result = {
            'analysis_mode': self.analysis_mode,
            'strict_mode': self.strict_mode,
            'has_reference_images': self.has_reference_images,
        }
        if self.change_description:
            result['change_description'] = self.change_description
        result.update(self.additional_context)
        return result
    
    @classmethod
    def create_regression_context(cls, strict: bool = True) -> 'VisualDiffDynamicPromptContext':
        """
        Factory method for regression test context.
        
        Args:
            strict: If True, all differences are failures
            
        Returns:
            VisualDiffDynamicPromptContext configured for regression testing
        """
        return cls(
            analysis_mode='regression',
            strict_mode=strict
        )
    
    @classmethod
    def create_feature_change_context(
        cls,
        change_description: str,
        reference_images: Optional[List[str]] = None
    ) -> 'VisualDiffDynamicPromptContext':
        """
        Factory method for feature change validation context.
        
        Args:
            change_description: Description of expected changes
            reference_images: Optional list of reference image URLs/data URIs.
                These images will be passed to the Vision API service call
                (appended to the images_url array), NOT embedded in the prompt.
            
        Returns:
            VisualDiffDynamicPromptContext configured for feature change validation
            
        Example:
            ctx = VisualDiffDynamicPromptContext.create_feature_change_context(
                change_description='Updated header per new design',
                reference_images=['https://example.com/new_design.png']
            )
            
            # When calling Vision API:
            images_for_api = ctx.get_images_for_vision_api(
                baseline_url=baseline,
                current_url=current,
                mismatch_url=mismatch
            )
            # images_for_api = [reference_image, baseline, current, mismatch]
        """
        return cls(
            analysis_mode='feature_change',
            change_description=change_description,
            reference_images=reference_images or []
        )


@dataclass
class TemplateMetadata:
    """
    Metadata about a prompt template.
    
    Contains information extracted from the YAML template definition,
    useful for validation and documentation.
    
    Attributes:
        name: Template name (e.g., 'visual-diff-unified')
        description: Human-readable description
        version: Template version string
        required_variables: List of required variable names
        optional_variables: List of optional variable names 
        engine: Template engine ('jinja2' or 'normal') (if normal, use existing PromptTemplateService)
    """
    name: str
    description: str = ''
    version: str = '1.0'
    required_variables: List[str] = field(default_factory=list)
    optional_variables: List[str] = field(default_factory=list)
    engine: str = 'normal'
    
    @classmethod
    def from_yaml_dict(cls, template_dict: Dict[str, Any]) -> 'TemplateMetadata':
        """
        Create TemplateMetadata from a template dictionary in YAML.
        
        Args:
            template_dict: Dict containing template definition from YAML
            
        Returns:
            TemplateMetadata instance
        """
        variables = template_dict.get('variables', {})
        return cls(
            name=template_dict.get('name', ''),
            description=template_dict.get('description', ''),
            version=template_dict.get('version', '1.0'),
            required_variables=variables.get('required', []),
            optional_variables=variables.get('optional', []),
            engine=template_dict.get('engine', 'normal')
        )
```

---

#### 2.3 Jinja2 Template Service

**File**: `jinja2_template_service.py`

```python
"""
Jinja2-based prompt template service.

This module provides enhanced template loading with Jinja2 support,
enabling conditional rendering based on runtime context.
"""

from typing import Dict, Any, Optional, List
import sys
from pathlib import Path
from jinja2 import Environment, BaseLoader, Template, TemplateSyntaxError, UndefinedError

# Module setup
current_dir = Path(__file__).parent
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

# Local imports
from qm_app.utils.file_io import load_file
from qm_app.utils.logger import visual_diff_logger as logger
from .exceptions import (
    PromptTemplateError,
    TemplateNotFoundError,
    TemplateRenderError,
    InvalidYAMLError,
    TemplateValidationError
)
from .models import TemplateMetadata


class Jinja2PromptTemplateService:
    """
    Generic Jinja2-based prompt template service.
    
    This service provides template loading with Jinja2 support,
    enabling conditional rendering based on runtime context.
    It is designed to be generic and can be used with any template
    that requires Jinja2 rendering.
    
    For service-specific contexts (e.g., VisualDiffImageContext,
    VisualDiffDynamicPromptContext), convert them to dict using
    their to_dict() method before passing to load_jinja2_template.
    
    Class Attributes:
        _cache: Dictionary cache for loaded YAML data
        _template_cache: Dictionary cache for compiled Jinja2 templates
        _env: Jinja2 Environment with safe defaults
        
    Example:
        # Basic usage with plain dict context
        prompt = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='my_template.yaml',
            template_name='my-template',
            context={'var1': 'value1', 'var2': 'value2'}
        )
        
        # Usage with Visual Diff specific contexts
        from .models import VisualDiffImageContext, VisualDiffDynamicPromptContext
        
        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True)
        dynamic_ctx = VisualDiffDynamicPromptContext.create_regression_context(strict=True)
        
        # Merge contexts into a single dict
        context = {
            'test_name': 'Test1', 
            'scenario': 'Login', 
            'panel_name': 'Header',
            **image_ctx.to_dict(),
            **dynamic_ctx.to_dict()
        }
        prompt = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )
    """
    
    # Class-level caches
    _cache: Dict[str, Dict[str, Any]] = {}
    _template_cache: Dict[str, Template] = {}
    
    # Custom Jinja2 environment with safe defaults
    _env = Environment(
        loader=BaseLoader(),
        autoescape=False,  # Prompts don't need HTML escaping
        trim_blocks=True,   # Remove first newline after block tags
        lstrip_blocks=True, # Strip leading whitespace from block tags
    )
    
    # =========================================================================
    # Public API
    # =========================================================================
    
    @classmethod
    def load_jinja2_template(
        cls,
        prompt_file: str,
        template_name: str,
        context: Optional[Dict[str, Any]] = None,
        cache_enabled: bool = True
    ) -> str:
        """
        Load and render a Jinja2 template with the given context.
        
        This is a generic method that loads a template from a YAML file,
        compiles it with Jinja2, and renders it with the provided context.
        
        For service-specific contexts (e.g., VisualDiffImageContext),
        convert them to dict and merge into the context before calling.
        
        Args:
            prompt_file: Name of the YAML file (e.g., 'my_template.yaml')
            template_name: Name of the template within the file
            context: Dict containing all template variables for rendering
            cache_enabled: Whether to use template caching (default: True)
            
        Returns:
            Rendered prompt string
            
        Raises:
            TemplateNotFoundError: If template doesn't exist
            TemplateRenderError: If rendering fails due to missing variables
            InvalidYAMLError: If YAML structure is invalid
            
        Example:
            # Simple usage
            prompt = Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file='greeting.yaml',
                template_name='welcome',
                context={'name': 'John', 'role': 'admin'}
            )
            
            # With service-specific contexts merged
            from .models import VisualDiffImageContext
            image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True)
            context = {
                'test_name': 'Test1',
                **image_ctx.to_dict()  # Merges has_baseline, has_current, has_mismatch
            }
            prompt = Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file='visual_diff_analysis_v2.yaml',
                template_name='visual-diff-unified',
                context=context
            )
        """
        # Load template content
        template_content = cls._get_template_content(prompt_file, template_name, cache_enabled)
        
        # Build render context
        render_context = context.copy() if context else {}
        
        # Render template
        try:
            template = cls._get_compiled_template(prompt_file, template_name, template_content, cache_enabled)
            rendered = template.render(**render_context)
            logger.debug(f"Rendered template '{template_name}' with context keys: {list(render_context.keys())}")
            return rendered.strip()
        except UndefinedError as e:
            raise TemplateRenderError(
                f"Missing required variable in template: {e}",
                template_name=template_name
            )
        except Exception as e:
            raise TemplateRenderError(
                f"Failed to render template '{template_name}': {e}",
                template_name=template_name
            )
    
    @classmethod
    def get_template_metadata(cls, prompt_file: str, template_name: str) -> TemplateMetadata:
        """
        Get metadata about a template.
        
        Args:
            prompt_file: Name of the YAML file
            template_name: Name of the template
            
        Returns:
            TemplateMetadata object with template information
            
        Raises:
            TemplateNotFoundError: If template doesn't exist
        """
        yaml_data = cls._get_yaml_data(prompt_file)
        
        for template in yaml_data.get('content', []):
            if template.get('name') == template_name:
                return TemplateMetadata.from_yaml_dict(template)
        
        raise TemplateNotFoundError(
            f"Template '{template_name}' not found in {prompt_file}",
            template_name=template_name,
            file_path=prompt_file
        )
    
    @classmethod
    def get_template_variables(cls, prompt_file: str, template_name: str) -> Dict[str, List[str]]:
        """
        Get template variable information from YAML metadata.
        
        Args:
            prompt_file: Name of the YAML file
            template_name: Name of the template
            
        Returns:
            Dict with 'required' and 'optional' variable lists
        """
        metadata = cls.get_template_metadata(prompt_file, template_name)
        return {
            'required': metadata.required_variables,
            'optional': metadata.optional_variables
        }
    
    @classmethod
    def validate_context(
        cls,
        prompt_file: str,
        template_name: str,
        context: Dict[str, Any]
    ) -> bool:
        """
        Validate that context contains all required variables.
        
        Args:
            prompt_file: Name of the YAML file
            template_name: Name of the template
            context: Context dict to validate
            
        Returns:
            True if valid
            
        Raises:
            TemplateValidationError: If required variables are missing
        """
        metadata = cls.get_template_metadata(prompt_file, template_name)
        missing = [var for var in metadata.required_variables if var not in context]
        
        if missing:
            raise TemplateValidationError(
                f"Missing required variables: {missing}",
                template_name=template_name,
                validation_errors={'missing_variables': missing}
            )
        
        return True
    
    @classmethod
    def clear_cache(cls, prompt_file: Optional[str] = None):
        """
        Clear template cache.
        
        Args:
            prompt_file: If provided, only clear cache for this file.
                        If None, clear all caches.
        """
        if prompt_file:
            # Clear specific file
            if prompt_file in cls._cache:
                del cls._cache[prompt_file]
            # Clear compiled templates for this file
            keys_to_remove = [k for k in cls._template_cache if k.startswith(prompt_file)]
            for key in keys_to_remove:
                del cls._template_cache[key]
            logger.debug(f"Cleared cache for {prompt_file}")
        else:
            # Clear all
            cls._cache.clear()
            cls._template_cache.clear()
            logger.debug("Cleared all template caches")
    
    @classmethod
    def list_templates(cls, prompt_file: str) -> List[str]:
        """
        List all template names in a YAML file.
        
        Args:
            prompt_file: Name of the YAML file
            
        Returns:
            List of template names
        """
        yaml_data = cls._get_yaml_data(prompt_file)
        return [t.get('name') for t in yaml_data.get('content', []) if t.get('name')]
    
    # =========================================================================
    # Private Methods
    # =========================================================================
    
    @classmethod
    def _get_template_content(cls, prompt_file: str, template_name: str, cache_enabled: bool) -> str:
        """Get raw template content from YAML file."""
        yaml_data = cls._get_yaml_data(prompt_file, cache_enabled)
        
        # Find template by name
        content = yaml_data.get('content')
        if not content:
            raise InvalidYAMLError(
                f"No 'content' key found in YAML file: {prompt_file}",
                file_path=prompt_file
            )
        
        for template in content:
            if template.get('name') == template_name:
                return template.get('content', '')
        
        raise TemplateNotFoundError(
            f"Template '{template_name}' not found in {prompt_file}",
            template_name=template_name,
            file_path=prompt_file
        )
    
    @classmethod
    def _get_yaml_data(cls, prompt_file: str, cache_enabled: bool = True) -> Dict[str, Any]:
        """Load YAML data with optional caching."""
        cache_key = prompt_file
        
        # Try cache first
        if cache_enabled and cache_key in cls._cache:
            return cls._cache[cache_key]
        
        # Load from file
        prompt_file_path = current_dir / 'prompt_template_files' / prompt_file
        yaml_data = load_file(prompt_file_path)
        
        if not yaml_data:
            raise InvalidYAMLError(
                f"Failed to load YAML file: {prompt_file}",
                file_path=str(prompt_file_path)
            )
        
        # Cache the data
        if cache_enabled:
            cls._cache[cache_key] = yaml_data
        
        return yaml_data
    
    @classmethod
    def _get_compiled_template(
        cls, 
        prompt_file: str, 
        template_name: str, 
        content: str,
        cache_enabled: bool
    ) -> Template:
        """Get compiled Jinja2 template with optional caching."""
        cache_key = f"{prompt_file}::{template_name}"
        
        if cache_enabled and cache_key in cls._template_cache:
            return cls._template_cache[cache_key]
        
        try:
            template = cls._env.from_string(content)
            if cache_enabled:
                cls._template_cache[cache_key] = template
            return template
        except TemplateSyntaxError as e:
            raise InvalidYAMLError(
                f"Invalid Jinja2 syntax in template '{template_name}': {e}",
                file_path=prompt_file,
                validation_error=str(e)
            )


# =============================================================================
# Module-level convenience functions
# =============================================================================

def load_jinja2_template(
    prompt_file: str,
    template_name: str,
    context: Optional[Dict[str, Any]] = None
) -> str:
    """
    Convenience function to load and render a Jinja2 template.
    
    See Jinja2PromptTemplateService.load_jinja2_template for full documentation.
    """
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=prompt_file,
        template_name=template_name,
        context=context
    )


# =============================================================================
# Test / Example
# =============================================================================

if __name__ == '__main__':
    # Import Visual Diff specific contexts for the example
    from .models import VisualDiffImageContext, VisualDiffDynamicPromptContext
    
    # Test Jinja2 service with Visual Diff contexts
    image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=False)
    dynamic_ctx = VisualDiffDynamicPromptContext.create_regression_context(strict=True)
    
    # Merge all contexts into a single dict for the generic service
    context = {
        'test_name': 'Test1', 
        'scenario': 'Login', 
        'panel_name': 'Header',
        **image_ctx.to_dict(),
        **dynamic_ctx.to_dict()
    }
    
    rendered = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file='visual_diff_analysis_v2.yaml',
        template_name='visual-diff-unified',
        context=context
    )
    print(rendered)
```

---

#### 2.4 Updated `__init__.py`

**File**: `__init__.py`

```python
"""
Prompt Templates Service

This module provides services for loading and rendering prompt templates
for LLM-based analysis operations.

Main Components:
- PromptTemplateService: Original service for basic LangChain templates
- Jinja2PromptTemplateService: Generic Jinja2 template service
- VisualDiffImageContext: Data class for visual diff image availability context
- VisualDiffDynamicPromptContext: Data class for visual diff analysis mode context
"""

# Original service (backward compatibility)
from .prompt_template_service import PromptTemplateService

# New Jinja2 service (generic)
from .jinja2_template_service import (
    Jinja2PromptTemplateService,
    load_jinja2_template
)

# Data models
from .models import (
    VisualDiffImageContext,
    VisualDiffDynamicPromptContext,
    TemplateMetadata,
    VisualDiffAnalysisMode
)

# Exceptions
from .exceptions import (
    PromptTemplateError,
    TemplateNotFoundError,
    TemplateRenderError,
    InvalidYAMLError,
    TemplateValidationError
)

__all__ = [
    # Services
    'PromptTemplateService',
    'Jinja2PromptTemplateService',
    'load_jinja2_template',
    
    # Models (Visual Diff specific)
    'VisualDiffImageContext',
    'VisualDiffDynamicPromptContext',
    'TemplateMetadata',
    'VisualDiffAnalysisMode',
    
    # Exceptions
    'PromptTemplateError',
    'TemplateNotFoundError',
    'TemplateRenderError',
    'InvalidYAMLError',
    'TemplateValidationError',
]
```

---

### 3. Enhanced Image Processor Helper

**File**: `image_processor_helper.py` (updated `load_prompts` function)

```python
import json
import sys
from typing import Any, Dict, List, Optional, Tuple, Union
from pathlib import Path
from dataclasses import dataclass

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from qm_app.services.visual_diff.data_model import (
    ImageModel,
    ImageAnalysisResult,
    AnalysisResult,
    DifferenceDetail,
    DifferenceCategory,
    SeverityLevel
)
from qm_app.services.prompt_templates import (
    PromptTemplateService,
    Jinja2PromptTemplateService,
    VisualDiffImageContext,
    VisualDiffDynamicPromptContext
)
from qm_app.utils.logger import visual_diff_logger as logger


# ============================================================================
# Prompt Loading - New Jinja2-based Implementation
# ============================================================================

def load_prompts_v2(
    image_model: ImageModel,
    dynamic_context: Optional[VisualDiffDynamicPromptContext] = None,
    use_unified_template: bool = True
) -> Union[str, Tuple[str, str, str]]:
    """
    Load prompt templates using Jinja2 with context-aware rendering.
    
    This function automatically determines which prompt variation to use
    based on the available images in the ImageModel.
    
    Args:
        image_model: ImageModel containing image availability info
        dynamic_context: Optional user-provided context for analysis mode
        use_unified_template: If True, use new unified Jinja2 template. 
                              If False, fall back to original templates.
    
    Returns:
        If use_unified_template=True: Single rendered prompt string
        If use_unified_template=False: Tuple of (comparison, mismatch, comparison_with_mismatch) prompts
    
    Example:
        # Standard usage with unified template
        prompt = load_prompts_v2(image_model)
        
        # With regression mode
        dynamic_ctx = VisualDiffDynamicPromptContext(
            analysis_mode='regression',
            strict_mode=True
        )
        prompt = load_prompts_v2(image_model, dynamic_context=dynamic_ctx)
        
        # With feature change description
        dynamic_ctx = VisualDiffDynamicPromptContext(
            analysis_mode='feature_change',
            change_description='Updated header color from blue to green'
        )
        prompt = load_prompts_v2(image_model, dynamic_context=dynamic_ctx)
    """
    if use_unified_template:
        try:
            # Create image context from model
            image_context = VisualDiffImageContext.from_image_model(image_model)
            
            # Build merged context for the generic service
            context = {
                'test_name': '{test_name}',      # Keep as placeholder for later formatting
                'scenario': '{scenario}',
                'panel_name': '{panel_name}',
                **image_context.to_dict()
            }
            if dynamic_context:
                context.update(dynamic_context.to_dict())
            
            # Load unified template with conditional rendering
            prompt = Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file='visual_diff_analysis_v2.yaml',
                template_name='visual-diff-unified',
                context=context
            )
            
            logger.info(f"Loaded unified Jinja2 prompt (images: baseline={image_context.has_baseline}, "
                       f"current={image_context.has_current}, mismatch={image_context.has_mismatch})")
            return prompt
            
        except Exception as e:
            logger.warning(f"Failed to load Jinja2 template, falling back to original: {e}")
            return load_prompts()  # Fall back to original
    else:
        return load_prompts()


def load_prompts():
    """Load prompt templates from YAML (original implementation)"""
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


# ============================================================================
# Prompt Preparation - New Unified Implementation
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
        image_model: ImageModel with image availability
        dynamic_context: Optional user-provided analysis context
        
    Returns:
        Fully rendered prompt string ready for API call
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
        # Fall back to original method
        comparison, mismatch, comparison_with_mismatch = load_prompts()
        return prepare_image_prompt(
            test_id, scenario, image_model, 'comparison',
            comparison, mismatch, comparison_with_mismatch,
            use_mismatch_image=bool(image_model.mismatch_image_element)
        )


def prepare_image_prompt(
    test_id: str,
    scenario: str,
    image_model: ImageModel,
    analysis_mode: str,
    comparison_prompt,
    mismatch_prompt,
    comparison_with_mismatch_prompt,
    use_mismatch_image: bool = True
) -> str:
    """Original implementation - maintained for backward compatibility"""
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


# ============================================================================
# Dynamic Context Builders
# ============================================================================

def create_regression_context(strict: bool = True) -> VisualDiffDynamicPromptContext:
    """
    Create a VisualDiffDynamicPromptContext configured for regression testing.
    
    In regression mode, all visible differences are considered failures
    unless they fall within acceptable thresholds.
    
    Args:
        strict: If True, even minor differences are failures
        
    Returns:
        VisualDiffDynamicPromptContext configured for regression testing
    """
    return VisualDiffDynamicPromptContext(
        analysis_mode='regression',
        strict_mode=strict
    )


def create_feature_change_context(
    change_description: str,
    change_images: Optional[List[str]] = None
) -> VisualDiffDynamicPromptContext:
    """
    Create a VisualDiffDynamicPromptContext for feature change validation.
    
    In feature change mode, expected changes (as described by the user)
    are not flagged as failures. Only unexpected differences are reported.
    
    Args:
        change_description: Text description of expected changes
        change_images: Optional list of image paths showing expected changes
        
    Returns:
        VisualDiffDynamicPromptContext configured for feature change validation
        
    Example:
        ctx = create_feature_change_context(
            change_description="Header color changed from #336699 to #4488AA. "
                              "Login button moved 10px to the right.",
            change_images=['/path/to/change_mockup.png']
        )
    """
    return VisualDiffDynamicPromptContext(
        analysis_mode='feature_change',
        change_description=change_description,
        images=change_images or []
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
            strict_mode=False,
            additional_context={
                'custom_threshold': 10,
                'ignore_colors': ['#FFFFFF', '#000000']
            }
        )
    """
    known_fields = {'analysis_mode', 'change_description', 'strict_mode', 'images'}
    
    main_fields = {k: v for k, v in kwargs.items() if k in known_fields}
    additional = {k: v for k, v in kwargs.items() if k not in known_fields}
    
    if additional:
        main_fields['additional_context'] = additional
    
    return VisualDiffDynamicPromptContext(**main_fields)


# ============================================================================
# Rest of original implementation remains unchanged...
# ============================================================================

# ... (keep all existing functions: get_image_cache_key, prepare_image_api_payload,
#      parse_analysis_response, convert_to_image_analysis_result, 
#      aggregate_image_results, calculate_group_statistics)
```

---

### 4. Usage Examples

#### Example 1: Standard Analysis (Auto-detect Images)

```python
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    prepare_image_prompt_v2,
    load_prompts_v2
)

# Image model with baseline and current (no mismatch)
image_model = ImageModel(
    screenshot_name='login_form',
    baseline_image_element='data:image/png;base64,...',
    current_image_element='data:image/png;base64,...',
    mismatch_image_element=None
)

# Prompt automatically uses "baseline + current" variation
prompt = prepare_image_prompt_v2(
    test_id='TEST-001',
    scenario='Login Flow',
    image_model=image_model
)
```

#### Example 2: Regression Test Mode (Strict)

```python
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    prepare_image_prompt_v2,
    create_regression_context
)

# Create strict regression context
dynamic_ctx = create_regression_context(strict=True)

prompt = prepare_image_prompt_v2(
    test_id='REGRESSION-001',
    scenario='Dashboard Regression',
    image_model=image_model,
    dynamic_context=dynamic_ctx
)
# Prompt will include: "STRICT MODE: ALL visual differences MUST be treated as failures"
```

#### Example 3: Feature Change Validation

```python
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    prepare_image_prompt_v2,
    create_feature_change_context
)

# Describe expected changes
dynamic_ctx = create_feature_change_context(
    change_description="""
    The following changes are expected and should NOT be flagged:
    1. Header background color changed from #336699 to #4488AA
    2. Login button text changed from "Sign In" to "Login"
    3. Footer logo updated to new version
    """,
    change_images=['/path/to/design_mockup.png']
)

prompt = prepare_image_prompt_v2(
    test_id='FEATURE-001',
    scenario='Header Redesign',
    image_model=image_model,
    dynamic_context=dynamic_ctx
)
# Prompt will include expected changes and skip flagging them
```

#### Example 4: Mismatch-Only Analysis

```python
# Image model with only mismatch image
image_model = ImageModel(
    screenshot_name='chart_panel',
    baseline_image_element=None,
    current_image_element=None,
    mismatch_image_element='data:image/png;base64,...'
)

# Prompt automatically uses "mismatch only" variation with threshold rules
prompt = prepare_image_prompt_v2(
    test_id='MISMATCH-001',
    scenario='Chart Analysis',
    image_model=image_model
)
```

---

### 5. Migration Plan

#### Phase 1: Create New Files (No Breaking Changes)

1. Create `visual_diff_analysis_v2.yaml` with unified Jinja2 template
2. Add `Jinja2PromptTemplateService` to `prompt_template_service.py`
3. Add `load_prompts_v2` and related functions to `image_processor_helper.py`

#### Phase 2: Gradual Migration

1. Update callers to use `prepare_image_prompt_v2` with optional `dynamic_context`
2. Add feature flag to enable/disable new system
3. Monitor for issues in staging environment

#### Phase 3: Full Migration

1. Deprecate original `load_prompts` and `prepare_image_prompt`
2. Remove old templates from `visual_diff_analysis.yaml` (keep as backup)
3. Update documentation

---

### 6. Testing Strategy

```python
import pytest
from qm_app.services.prompt_templates import (
    Jinja2PromptTemplateService,
    VisualDiffImageContext,
    VisualDiffDynamicPromptContext
)


class TestJinja2PromptTemplateService:
    """Unit tests for Jinja2 template service (generic with Visual Diff specific contexts)"""
    
    def test_render_with_all_images(self):
        """Test template rendering with baseline, current, and mismatch"""
        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=True)
        
        # Merge context for the generic service
        context = {
            'test_name': 'Test1', 
            'scenario': 'Login', 
            'panel_name': 'Header',
            **image_ctx.to_dict()
        }
        
        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )
        
        assert 'Image 1: Baseline screenshot' in result
        assert 'Image 2: Current screenshot' in result
        assert 'Image 3: Mismatch image' in result
    
    def test_render_with_mismatch_only(self):
        """Test template rendering with mismatch image only"""
        image_ctx = VisualDiffImageContext(has_baseline=False, has_current=False, has_mismatch=True)
        
        # Merge context for the generic service
        context = {
            'test_name': 'Test1', 
            'scenario': 'Login', 
            'panel_name': 'Header',
            **image_ctx.to_dict()
        }
        
        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )
        
        assert 'Mismatch/Difference image' in result
        assert 'Acceptable Thresholds' in result  # Threshold section included for mismatch-only
    
    def test_regression_mode(self):
        """Test strict regression mode"""
        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=False)
        dynamic_ctx = VisualDiffDynamicPromptContext(analysis_mode='regression', strict_mode=True)
        
        # Merge all contexts for the generic service
        context = {
            'test_name': 'Test1', 
            'scenario': 'Login', 
            'panel_name': 'Header',
            **image_ctx.to_dict(),
            **dynamic_ctx.to_dict()
        }
        
        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )
        
        assert 'STRICT MODE' in result
        assert 'ALL visual differences MUST be treated as failures' in result
    
    def test_feature_change_mode(self):
        """Test feature change mode with description"""
        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=False)
        dynamic_ctx = VisualDiffDynamicPromptContext(
            analysis_mode='feature_change',
            change_description='Header color changed to blue'
        )
        
        # Merge all contexts for the generic service
        context = {
            'test_name': 'Test1', 
            'scenario': 'Login', 
            'panel_name': 'Header',
            **image_ctx.to_dict(),
            **dynamic_ctx.to_dict()
        }
        
        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )
        
        assert 'FEATURE CHANGE' in result
        assert 'Header color changed to blue' in result
        assert 'Expected changes (described above) should NOT be flagged' in result
    
    def test_cache_functionality(self):
        """Test template caching"""
        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=False)
        
        # First call - loads from file
        context1 = {
            'test_name': 'Test1', 
            'scenario': 'Login', 
            'panel_name': 'Header',
            **image_ctx.to_dict()
        }
        result1 = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context1
        )
        
        # Second call - uses cache
        context2 = {
            'test_name': 'Test2', 
            'scenario': 'Logout', 
            'panel_name': 'Footer',
            **image_ctx.to_dict()
        }
        result2 = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context2
        )
        
        # Different context values, same template structure
        assert 'Test1' in result1
        assert 'Test2' in result2
    
    def test_backward_compatibility(self):
        """Test that original PromptTemplateService still works"""
        from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService
        
        prompt = PromptTemplateService.load_prompt_template(
            prompt_file='visual_diff_analysis.yaml',
            template_name='visual-diff-comparison'
        )
        
        assert prompt is not None
        assert hasattr(prompt, 'format')
```

---

### 7. Dependencies

Add to `requirements.txt` [NO NEED: Already in requirements.txt]:

```
Jinja2>=3.1.0
```

---

### 8. Configuration

**Optional**: Add to `quality_management/settings.py`:

```python
# Prompt Template Configuration
PROMPT_TEMPLATES = {
    'BASE_DIR': BASE_DIR / 'qm_app' / 'services' / 'prompt_templates' / 'prompt_template_files',
    'CACHE_ENABLED': True,
    'USE_JINJA2': True,  # Enable Jinja2 templating
    'DEFAULT_TEMPLATE_VERSION': '2.0',
}
```

---

## Summary

This design introduces:

1. **Generic Jinja2 Template Service**: `Jinja2PromptTemplateService` is now a generic service that accepts a context dict, making it reusable across different services
2. **Visual Diff Specific Contexts**: `VisualDiffImageContext` and `VisualDiffDynamicPromptContext` are data classes specific to the Visual Diff service, converted to dict before passing to the generic service
3. **Unified Template**: Single `visual-diff-unified` template replaces three separate templates with conditional rendering
4. **Helper Functions**: `create_regression_context`, `create_feature_change_context` for common Visual Diff use cases
5. **Backward Compatibility**: Original `PromptTemplateService` and functions remain functional
6. **Caching**: Template and YAML caching for performance
7. **No LangChain Prompt Template**: Removed `load_as_langchain_template` method to avoid LangChain dependency for prompt templates
8. **Default Jinja2 Engine**: Removed `engine` field from template configuration as Jinja2 is the default

