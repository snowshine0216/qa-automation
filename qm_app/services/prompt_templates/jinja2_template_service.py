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
from qm_app.utils.logger import app_logger as logger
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
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context={'test_name': 'Test1', 'has_baseline': True}
        )

        # With Visual Diff specific contexts
        from .models import VisualDiffImageContext, VisualDiffDynamicPromptContext

        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True)
        dynamic_ctx = VisualDiffDynamicPromptContext.create_regression_context()

        # Merge contexts into single dict
        context = {
            'test_name': 'Test1',
            'scenario': 'Login',
            'panel_name': 'login_form',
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
        autoescape=False,  # Don't escape HTML in prompts
        trim_blocks=True,  # Remove first newline after block
        lstrip_blocks=True,  # Strip leading whitespace from block tags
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
        Load and render a Jinja2 template from YAML file.

        This method loads a template from a YAML file, compiles it with Jinja2,
        and renders it with the provided context. Both YAML data and compiled
        templates are cached by default for performance.

        Args:
            prompt_file: Name of YAML file (e.g., 'visual_diff_analysis_v2.yaml')
            template_name: Name of template within the YAML file
            context: Dictionary of variables to pass to the template
            cache_enabled: If True, use cached YAML and template data

        Returns:
            Rendered prompt string

        Raises:
            TemplateNotFoundError: If template or YAML file not found
            TemplateRenderError: If rendering fails (missing vars, syntax errors)
            InvalidYAMLError: If YAML structure is invalid

        Example:
            # Standard usage
            prompt = Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file='visual_diff_analysis_v2.yaml',
                template_name='visual-diff-unified',
                context={
                    'test_name': 'TEST-001',
                    'scenario': 'Login Flow',
                    'panel_name': 'login_form',
                    'has_baseline': True,
                    'has_current': True,
                    'has_mismatch': False
                }
            )

            # With Visual Diff contexts (convert to dict first)
            from .models import VisualDiffImageContext, VisualDiffDynamicPromptContext

            image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True)
            dynamic_ctx = VisualDiffDynamicPromptContext.create_regression_context()

            context = {
                'test_name': 'TEST-001',
                'scenario': 'Regression Test',
                'panel_name': 'dashboard',
                **image_ctx.to_dict(),
                **dynamic_ctx.to_dict()
            }

            prompt = cls.load_jinja2_template(
                prompt_file='visual_diff_analysis_v2.yaml',
                template_name='visual-diff-unified',
                context=context
            )
        """
        context = context or {}

        try:
            # Get raw template content
            template_content = cls._get_template_content(prompt_file, template_name, cache_enabled)

            # Get compiled Jinja2 template
            template = cls._get_compiled_template(prompt_file, template_name, template_content, cache_enabled)

            # Render template with context
            rendered = template.render(**context)

            return rendered.strip()

        except UndefinedError as e:
            # Extract missing variable name from error message
            missing_var = str(e).split("'")[1] if "'" in str(e) else "unknown"
            raise TemplateRenderError(
                f"Missing required variable in template '{template_name}': {missing_var}",
                template_name=template_name,
                missing_variables=[missing_var]
            )
        except TemplateSyntaxError as e:
            raise TemplateRenderError(
                f"Jinja2 syntax error in template '{template_name}': {e}",
                template_name=template_name
            )
        except Exception as e:
            if isinstance(e, PromptTemplateError):
                raise
            raise TemplateRenderError(
                f"Failed to render template '{template_name}': {e}",
                template_name=template_name
            )

    @classmethod
    def get_template_metadata(cls, prompt_file: str, template_name: str) -> TemplateMetadata:
        """
        Get metadata about a template without rendering it.

        Args:
            prompt_file: Name of YAML file
            template_name: Name of template within the YAML file

        Returns:
            TemplateMetadata with name, description, version, and variables

        Raises:
            TemplateNotFoundError: If template not found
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
        Get the list of required and optional variables for a template.

        Args:
            prompt_file: Name of YAML file
            template_name: Name of template within the YAML file

        Returns:
            Dict with 'required' and 'optional' keys containing variable name lists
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
        Validate that all required variables are present in context.

        Args:
            prompt_file: Name of YAML file
            template_name: Name of template within the YAML file
            context: Context dict to validate

        Returns:
            True if validation passes

        Raises:
            TemplateValidationError: If required variables are missing
        """
        metadata = cls.get_template_metadata(prompt_file, template_name)
        missing = [var for var in metadata.required_variables if var not in context]

        if missing:
            raise TemplateValidationError(
                f"Missing required variables for template '{template_name}': {missing}",
                template_name=template_name,
                validation_errors={var: "Required variable not provided" for var in missing}
            )

        return True

    @classmethod
    def clear_cache(cls, prompt_file: Optional[str] = None):
        """
        Clear cached YAML data and compiled templates.

        Args:
            prompt_file: If provided, clear only cache for this file. Otherwise clear all.
        """
        if prompt_file:
            cls._cache.pop(prompt_file, None)
            # Clear template cache entries for this file
            keys_to_remove = [k for k in cls._template_cache.keys() if k.startswith(f"{prompt_file}:")]
            for key in keys_to_remove:
                cls._template_cache.pop(key, None)
        else:
            cls._cache.clear()
            cls._template_cache.clear()

    @classmethod
    def list_templates(cls, prompt_file: str) -> List[str]:
        """
        List all template names available in a YAML file.

        Args:
            prompt_file: Name of YAML file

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

        for template in yaml_data.get('content', []):
            if template.get('name') == template_name:
                template_content = template.get('template', '')
                if not template_content:
                    raise TemplateNotFoundError(
                        f"Template '{template_name}' has no content",
                        template_name=template_name,
                        file_path=prompt_file
                    )
                return template_content

        raise TemplateNotFoundError(
            f"Template '{template_name}' not found in {prompt_file}",
            template_name=template_name,
            file_path=prompt_file
        )

    @classmethod
    def _get_yaml_data(cls, prompt_file: str, cache_enabled: bool = True) -> Dict[str, Any]:
        """Load YAML data with optional caching."""
        if cache_enabled and prompt_file in cls._cache:
            return cls._cache[prompt_file]

        try:
            # Resolve file path
            file_path = Path(prompt_file)
            if not file_path.is_absolute():
                # Try to find it in the prompt_template_files directory relative to this service
                base_dir = Path(__file__).parent / 'prompt_template_files'
                resolved_path = base_dir / prompt_file
                if resolved_path.exists():
                    file_path = resolved_path

            yaml_data = load_file(file_path)

            if not isinstance(yaml_data, dict):
                raise InvalidYAMLError(
                    f"Invalid YAML structure in {prompt_file}: expected dict, got {type(yaml_data)}",
                    file_path=prompt_file
                )

            if 'content' not in yaml_data:
                raise InvalidYAMLError(
                    f"Missing 'content' key in {prompt_file}",
                    file_path=prompt_file,
                    validation_error="YAML must have 'content' key with list of templates"
                )

            if cache_enabled:
                cls._cache[prompt_file] = yaml_data

        except FileNotFoundError:
            raise TemplateNotFoundError(
                f"Prompt file not found: {prompt_file}",
                file_path=prompt_file
            )
        except Exception as e:
            if isinstance(e, PromptTemplateError):
                raise
            raise InvalidYAMLError(
                f"Failed to load YAML file {prompt_file}: {e}",
                file_path=prompt_file
            )

        return yaml_data

    @classmethod
    def _get_compiled_template(
        cls,
        prompt_file: str,
        template_name: str,
        template_content: str,
        cache_enabled: bool
    ) -> Template:
        """Get compiled Jinja2 template with optional caching."""
        cache_key = f"{prompt_file}:{template_name}"

        if cache_enabled and cache_key in cls._template_cache:
            return cls._template_cache[cache_key]

        try:
            template = cls._env.from_string(template_content)

            if cache_enabled:
                cls._template_cache[cache_key] = template

            return template

        except TemplateSyntaxError as e:
            raise TemplateRenderError(
                f"Jinja2 syntax error in template '{template_name}': {e}",
                template_name=template_name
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
    dynamic_ctx = VisualDiffDynamicPromptContext.create_regression_context()

    # Merge all contexts into a single dict for the generic service
    context = {
        'test_name': 'Test1',
        'scenario': 'Regression Test',
        'panel_name': 'dashboard',
        **image_ctx.to_dict(),
        **dynamic_ctx.to_dict()
    }

    rendered = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file='visual_diff_analysis_v2.yaml',
        template_name='visual-diff-unified',
        context=context
    )
    print(rendered)
