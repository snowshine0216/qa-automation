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
    DEBUG = 'debug'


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
        has_current: True if current (test result) image is available
        has_mismatch: True if mismatch/diff image is available

    Example:
        # Create from boolean flags
        ctx = VisualDiffImageContext(has_baseline=True, has_current=True)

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
            image_model: ImageModel with baseline_image_element, current_image_element, mismatch_image_element

        Returns:
            VisualDiffImageContext with availability flags set based on ImageModel
        """
        return cls(
            has_baseline=bool(image_model.baseline_image_element),
            has_current=bool(image_model.current_image_element),
            has_mismatch=bool(image_model.mismatch_image_element)
        )

    @classmethod
    def from_dict(cls, data: Dict[str, bool]) -> 'VisualDiffImageContext':
        """
        Create VisualDiffImageContext from dictionary.

        Args:
            data: Dict with has_baseline, has_current, has_mismatch keys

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
            'full' if all three images are available
            'comparison' if baseline and current are available
            'mismatch' if only mismatch is available
            'unknown' otherwise
        """
        if self.has_baseline and self.has_current and self.has_mismatch:
            return 'full'
        elif self.has_baseline and self.has_current:
            return 'comparison'
        elif self.has_mismatch:
            return 'mismatch'
        return 'unknown'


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
        change_description: Optional description of expected changes (for feature_change mode)
        additional_context: Additional user-provided context as key-value pairs
        reference_images: List of reference image URLs/data URIs

    Example:
        # Regression test mode
        ctx = VisualDiffDynamicPromptContext(
            analysis_mode='regression'
        )

        # Feature change mode with reference images
        ctx = VisualDiffDynamicPromptContext(
            analysis_mode='feature_change',
            change_description='Header redesign with new logo',
            reference_images=['data:image/png;base64,...']
        )

        # Custom context
        ctx = VisualDiffDynamicPromptContext(
            analysis_mode='standard',
            additional_context={'focus_area': 'navigation_bar', 'ignore_ads': True}
        )
    """
    analysis_mode: str = 'standard'
    change_description: Optional[str] = None
    additional_context: Dict[str, Any] = field(default_factory=dict)
    reference_images: List[str] = field(default_factory=list)

    def __post_init__(self):
        """Validate analysis_mode after initialization."""
        valid_modes = ['standard', 'regression', 'feature_change']
        if self.analysis_mode not in valid_modes:
            raise ValueError(f"Invalid analysis_mode '{self.analysis_mode}'. Must be one of {valid_modes}")

    @property
    def has_reference_images(self) -> bool:
        """Check if reference images are available for the analysis."""
        return bool(self.reference_images)

    def get_images_for_vision_api(self, baseline_url: str = None, current_url: str = None, mismatch_url: str = None) -> List[str]:
        """
        Build the complete images list for vision API call.

        This method combines the main images (baseline/current/mismatch) with
        any reference images, in the correct order for the vision API.

        Args:
            baseline_url: URL or data URI of baseline image
            current_url: URL or data URI of current image
            mismatch_url: URL or data URI of mismatch image

        Returns:
            List of image URLs in the order: [baseline, current, mismatch, reference1, reference2, ...]

        Example:
            images = ctx.get_images_for_vision_api(
                baseline_url='data:image/png;base64,...',
                current_url='data:image/png;base64,...'
            )
            # Result: ['data:image/png;base64,...', 'data:image/png;base64,...', 'mockup.png']
        """
        images = []
        if baseline_url:
            images.append(baseline_url)
        if current_url:
            images.append(current_url)
        if mismatch_url:
            images.append(mismatch_url)
        images.extend(self.reference_images)
        return images

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for template rendering.

        Returns:
            Dict containing all context fields, with additional_context merged at top level

        Example:
            ctx = VisualDiffDynamicPromptContext(
                analysis_mode='regression',
                additional_context={'focus': 'header'}
            )
            result = ctx.to_dict()
            # result = {
            #   'analysis_mode': 'regression',
            #   'has_reference_images': False,
            #   'focus': 'header'  # Merged from additional_context
            # }
        """
        result = {
            'analysis_mode': self.analysis_mode,
            'change_description': self.change_description,
            'has_reference_images': self.has_reference_images
        }
        # Merge additional_context at top level for easier template access
        result.update(self.additional_context)
        return result

    @classmethod
    def create_regression_context(cls) -> 'VisualDiffDynamicPromptContext':
        """
        Factory method to create a regression testing context.

        In regression mode, all visible differences are considered failures.

        Returns:
            VisualDiffDynamicPromptContext configured for regression testing
        """
        return cls(
            analysis_mode='regression'
        )

    @classmethod
    def create_feature_change_context(
        cls,
        change_description: str,
        reference_images: Optional[List[str]] = None
    ) -> 'VisualDiffDynamicPromptContext':
        """
        Factory method to create a feature change validation context.

        Args:
            change_description: Description of expected changes
            reference_images: Optional list of reference image URLs (mockups, designs)

        Returns:
            VisualDiffDynamicPromptContext configured for feature change validation

        Example:
            ctx = VisualDiffDynamicPromptContext.create_feature_change_context(
                change_description='Header redesign: new logo and color scheme',
                reference_images=['data:image/png;base64,iVBORw...']
            )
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
        description: Human-readable description of the template
        version: Template version (e.g., '2.0')
        required_variables: List of variable names that must be provided
        optional_variables: List of variable names that are optional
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
        Create TemplateMetadata from a YAML template dictionary.

        Args:
            template_dict: Dict from YAML with 'name', 'description', 'variables', etc.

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
