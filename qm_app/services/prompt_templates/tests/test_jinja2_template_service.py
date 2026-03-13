"""
Unit tests for Jinja2PromptTemplateService.

Tests the Jinja2-based template service including:
- Template loading and rendering
- Caching functionality
- Context validation
- Error handling
- Integration with visual diff analysis
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
    load_jinja2_template
)
from qm_app.services.prompt_templates.models import (
    VisualDiffImageContext,
    VisualDiffDynamicPromptContext,
    TemplateMetadata
)
from qm_app.services.prompt_templates.exceptions import (
    TemplateNotFoundError,
    TemplateRenderError,
    InvalidYAMLError,
    TemplateValidationError
)


@pytest.fixture
def mock_yaml_data():
    """Mock YAML data for testing."""
    return {
        'prompt-templates': {
            'description': 'Test templates',
            'version': '2.0',
            'engine': 'jinja2'
        },
        'content': [
            {
                'name': 'test-template',
                'description': 'A test template',
                'version': '1.0',
                'variables': {
                    'required': ['name', 'value'],
                    'optional': ['option']
                },
                'template': 'Hello {{ name }}, value is {{ value }}{% if option %}, option: {{ option }}{% endif %}'
            },
            {
                'name': 'visual-diff-unified',
                'description': 'Visual diff analysis template',
                'version': '2.0',
                'variables': {
                    'required': ['test_name', 'scenario', 'panel_name', 'has_baseline', 'has_current', 'has_mismatch'],
                    'optional': ['analysis_mode', 'strict_mode']
                },
                'template': '''Test: {{ test_name }}
Scenario: {{ scenario }}
Panel: {{ panel_name }}

{% if has_baseline and has_current and has_mismatch %}
THREE images provided
{% elif has_baseline and has_current %}
TWO images provided
{% elif has_mismatch %}
ONE image provided
{% endif %}

{% if analysis_mode == 'regression' %}
REGRESSION MODE
{% if strict_mode %}STRICT{% endif %}
{% endif %}'''
            }
        ]
    }


@pytest.fixture(autouse=True)
def clear_cache():
    """Clear service cache before each test."""
    Jinja2PromptTemplateService.clear_cache()
    yield
    Jinja2PromptTemplateService.clear_cache()


class TestBasicTemplateLoading:
    """Test basic template loading functionality."""

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_load_simple_template(self, mock_load_file, mock_yaml_data):
        """Test loading and rendering a simple template."""
        mock_load_file.return_value = mock_yaml_data

        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context={'name': 'World', 'value': '42'}
        )

        assert 'Hello World' in result
        assert 'value is 42' in result

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_load_template_with_optional_variable(self, mock_load_file, mock_yaml_data):
        """Test template with optional variables provided."""
        mock_load_file.return_value = mock_yaml_data

        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context={'name': 'World', 'value': '42', 'option': 'extra'}
        )

        assert 'Hello World' in result
        assert 'value is 42' in result
        assert 'option: extra' in result

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_load_template_without_optional_variable(self, mock_load_file, mock_yaml_data):
        """Test template with optional variables omitted."""
        mock_load_file.return_value = mock_yaml_data

        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context={'name': 'World', 'value': '42'}
        )

        assert 'Hello World' in result
        assert 'value is 42' in result
        assert 'option:' not in result


class TestVisualDiffTemplate:
    """Test visual diff template rendering with different image combinations."""

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_render_with_all_images(self, mock_load_file, mock_yaml_data):
        """Test rendering with baseline, current, and mismatch images."""
        mock_load_file.return_value = mock_yaml_data

        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=True)
        context = {
            'test_name': 'TEST-001',
            'scenario': 'Login',
            'panel_name': 'login_form',
            **image_ctx.to_dict()
        }

        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )

        assert 'TEST-001' in result
        assert 'Login' in result
        assert 'login_form' in result
        assert 'THREE images provided' in result

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_render_with_baseline_and_current(self, mock_load_file, mock_yaml_data):
        """Test rendering with only baseline and current images."""
        mock_load_file.return_value = mock_yaml_data

        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=False)
        context = {
            'test_name': 'TEST-002',
            'scenario': 'Dashboard',
            'panel_name': 'dashboard_view',
            **image_ctx.to_dict()
        }

        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )

        assert 'TWO images provided' in result
        assert 'THREE images provided' not in result

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_render_with_mismatch_only(self, mock_load_file, mock_yaml_data):
        """Test rendering with only mismatch image."""
        mock_load_file.return_value = mock_yaml_data

        image_ctx = VisualDiffImageContext(has_baseline=False, has_current=False, has_mismatch=True)
        context = {
            'test_name': 'TEST-003',
            'scenario': 'Chart',
            'panel_name': 'chart_panel',
            **image_ctx.to_dict()
        }

        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )

        assert 'ONE image provided' in result

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_render_regression_mode(self, mock_load_file, mock_yaml_data):
        """Test rendering with regression mode."""
        mock_load_file.return_value = mock_yaml_data

        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True)
        dynamic_ctx = VisualDiffDynamicPromptContext.create_regression_context()

        context = {
            'test_name': 'REGRESSION-001',
            'scenario': 'Regression Test',
            'panel_name': 'header',
            **image_ctx.to_dict(),
            **dynamic_ctx.to_dict()
        }

        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )

        assert 'REGRESSION MODE' in result
        assert 'STRICT' in result

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_render_regression_mode_basic(self, mock_load_file, mock_yaml_data):
        """Test rendering with regression mode."""
        mock_load_file.return_value = mock_yaml_data

        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True)
        dynamic_ctx = VisualDiffDynamicPromptContext.create_regression_context()

        context = {
            'test_name': 'REGRESSION-002',
            'scenario': 'Regression Test',
            'panel_name': 'footer',
            **image_ctx.to_dict(),
            **dynamic_ctx.to_dict()
        }

        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )

        assert 'REGRESSION MODE' in result


class TestCachingFunctionality:
    """Test template and YAML caching."""

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_yaml_caching(self, mock_load_file, mock_yaml_data):
        """Test that YAML data is cached."""
        mock_load_file.return_value = mock_yaml_data

        context = {'name': 'Test', 'value': '1'}

        # First call - should load from file
        Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context=context
        )
        assert mock_load_file.call_count == 1

        # Second call - should use cache
        Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context=context
        )
        assert mock_load_file.call_count == 1  # Still 1, not called again

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_template_caching(self, mock_load_file, mock_yaml_data):
        """Test that compiled templates are cached."""
        mock_load_file.return_value = mock_yaml_data

        # Load template twice with different contexts
        Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context={'name': 'First', 'value': '1'}
        )

        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context={'name': 'Second', 'value': '2'}
        )

        # Should render with new context
        assert 'Second' in result
        assert 'value is 2' in result
        # File should only be loaded once
        assert mock_load_file.call_count == 1

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_cache_disabled(self, mock_load_file, mock_yaml_data):
        """Test loading without cache."""
        mock_load_file.return_value = mock_yaml_data

        context = {'name': 'Test', 'value': '1'}

        # First call without cache
        Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context=context,
            cache_enabled=False
        )
        assert mock_load_file.call_count == 1

        # Second call without cache - should load again
        Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context=context,
            cache_enabled=False
        )
        assert mock_load_file.call_count == 2

    def test_clear_cache_all(self):
        """Test clearing all caches."""
        # Populate caches
        Jinja2PromptTemplateService._cache['file1.yaml'] = {'data': 'test1'}
        Jinja2PromptTemplateService._cache['file2.yaml'] = {'data': 'test2'}
        Jinja2PromptTemplateService._template_cache['file1.yaml:template1'] = Mock()

        # Clear all
        Jinja2PromptTemplateService.clear_cache()

        assert len(Jinja2PromptTemplateService._cache) == 0
        assert len(Jinja2PromptTemplateService._template_cache) == 0

    def test_clear_cache_specific_file(self):
        """Test clearing cache for specific file."""
        # Populate caches
        Jinja2PromptTemplateService._cache['file1.yaml'] = {'data': 'test1'}
        Jinja2PromptTemplateService._cache['file2.yaml'] = {'data': 'test2'}
        Jinja2PromptTemplateService._template_cache['file1.yaml:template1'] = Mock()
        Jinja2PromptTemplateService._template_cache['file2.yaml:template1'] = Mock()

        # Clear only file1
        Jinja2PromptTemplateService.clear_cache('file1.yaml')

        assert 'file1.yaml' not in Jinja2PromptTemplateService._cache
        assert 'file2.yaml' in Jinja2PromptTemplateService._cache
        assert 'file1.yaml:template1' not in Jinja2PromptTemplateService._template_cache
        assert 'file2.yaml:template1' in Jinja2PromptTemplateService._template_cache


class TestErrorHandling:
    """Test error handling and exceptions."""

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_template_not_found(self, mock_load_file, mock_yaml_data):
        """Test error when template doesn't exist."""
        mock_load_file.return_value = mock_yaml_data

        with pytest.raises(TemplateNotFoundError) as exc_info:
            Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file='test.yaml',
                template_name='nonexistent-template',
                context={}
            )

        assert 'nonexistent-template' in str(exc_info.value)

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_file_not_found(self, mock_load_file):
        """Test error when YAML file doesn't exist."""
        mock_load_file.side_effect = FileNotFoundError("File not found")

        with pytest.raises(TemplateNotFoundError) as exc_info:
            Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file='nonexistent.yaml',
                template_name='test-template',
                context={}
            )

        assert 'nonexistent.yaml' in str(exc_info.value)

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_invalid_yaml_structure(self, mock_load_file):
        """Test error when YAML structure is invalid."""
        mock_load_file.return_value = "invalid_structure"  # Not a dict

        with pytest.raises(InvalidYAMLError) as exc_info:
            Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file='invalid.yaml',
                template_name='test-template',
                context={}
            )

        assert 'Invalid YAML structure' in str(exc_info.value)

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_missing_content_key(self, mock_load_file):
        """Test error when YAML is missing 'content' key."""
        mock_load_file.return_value = {'some_key': 'value'}

        with pytest.raises(InvalidYAMLError) as exc_info:
            Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file='invalid.yaml',
                template_name='test-template',
                context={}
            )

        assert 'content' in str(exc_info.value).lower()

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_template_syntax_error(self, mock_load_file):
        """Test error when template has Jinja2 syntax errors."""
        mock_load_file.return_value = {
            'content': [{
                'name': 'bad-template',
                'template': 'Hello {{ name'  # Missing closing braces
            }]
        }

        with pytest.raises(TemplateRenderError):
            Jinja2PromptTemplateService.load_jinja2_template(
                prompt_file='test.yaml',
                template_name='bad-template',
                context={'name': 'World'}
            )


class TestTemplateMetadata:
    """Test template metadata functionality."""

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_get_template_metadata(self, mock_load_file, mock_yaml_data):
        """Test retrieving template metadata."""
        mock_load_file.return_value = mock_yaml_data

        metadata = Jinja2PromptTemplateService.get_template_metadata(
            prompt_file='test.yaml',
            template_name='test-template'
        )

        assert isinstance(metadata, TemplateMetadata)
        assert metadata.name == 'test-template'
        assert metadata.description == 'A test template'
        assert metadata.version == '1.0'
        assert 'name' in metadata.required_variables
        assert 'value' in metadata.required_variables
        assert 'option' in metadata.optional_variables

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_get_template_variables(self, mock_load_file, mock_yaml_data):
        """Test retrieving template variables."""
        mock_load_file.return_value = mock_yaml_data

        variables = Jinja2PromptTemplateService.get_template_variables(
            prompt_file='test.yaml',
            template_name='test-template'
        )

        assert 'required' in variables
        assert 'optional' in variables
        assert 'name' in variables['required']
        assert 'value' in variables['required']
        assert 'option' in variables['optional']

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_validate_context_success(self, mock_load_file, mock_yaml_data):
        """Test successful context validation."""
        mock_load_file.return_value = mock_yaml_data

        context = {'name': 'Test', 'value': '42'}
        result = Jinja2PromptTemplateService.validate_context(
            prompt_file='test.yaml',
            template_name='test-template',
            context=context
        )

        assert result is True

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_validate_context_missing_required(self, mock_load_file, mock_yaml_data):
        """Test context validation with missing required variables."""
        mock_load_file.return_value = mock_yaml_data

        context = {'name': 'Test'}  # Missing 'value'

        with pytest.raises(TemplateValidationError) as exc_info:
            Jinja2PromptTemplateService.validate_context(
                prompt_file='test.yaml',
                template_name='test-template',
                context=context
            )

        assert 'value' in str(exc_info.value)

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_list_templates(self, mock_load_file, mock_yaml_data):
        """Test listing all templates in a YAML file."""
        mock_load_file.return_value = mock_yaml_data

        templates = Jinja2PromptTemplateService.list_templates('test.yaml')

        assert 'test-template' in templates
        assert 'visual-diff-unified' in templates
        assert len(templates) == 2


class TestModuleLevelFunction:
    """Test module-level convenience function."""

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_load_jinja2_template_function(self, mock_load_file, mock_yaml_data):
        """Test module-level load_jinja2_template function."""
        mock_load_file.return_value = mock_yaml_data

        result = load_jinja2_template(
            prompt_file='test.yaml',
            template_name='test-template',
            context={'name': 'World', 'value': '42'}
        )

        assert 'Hello World' in result
        assert 'value is 42' in result


class TestIntegrationScenarios:
    """Test real-world integration scenarios."""

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_full_visual_diff_workflow(self, mock_load_file, mock_yaml_data):
        """Test complete visual diff analysis workflow."""
        mock_load_file.return_value = mock_yaml_data

        # Setup contexts
        image_ctx = VisualDiffImageContext(
            has_baseline=True,
            has_current=True,
            has_mismatch=True
        )
        dynamic_ctx = VisualDiffDynamicPromptContext.create_regression_context()

        # Merge contexts
        context = {
            'test_name': 'INTEGRATION-001',
            'scenario': 'Full Regression Test',
            'panel_name': 'main_dashboard',
            **image_ctx.to_dict(),
            **dynamic_ctx.to_dict()
        }

        # Render template
        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )

        # Verify all elements are present
        assert 'INTEGRATION-001' in result
        assert 'Full Regression Test' in result
        assert 'main_dashboard' in result
        assert 'THREE images provided' in result
        assert 'REGRESSION MODE' in result
        assert 'STRICT' in result

    @patch('qm_app.services.prompt_templates.jinja2_template_service.load_file')
    def test_context_assembly_pattern(self, mock_load_file, mock_yaml_data):
        """Test the recommended context assembly pattern."""
        mock_load_file.return_value = mock_yaml_data

        # Simulate real usage pattern from image_processor_helper
        test_id = 'TEST-123'
        scenario = 'Login Flow'
        panel_name = 'login_form'

        # Create contexts
        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True)
        dynamic_ctx = VisualDiffDynamicPromptContext(analysis_mode='standard')

        # Merge (as done in prepare_image_prompt_v2)
        context = {
            'test_name': test_id,
            'scenario': scenario,
            'panel_name': panel_name,
            **image_ctx.to_dict(),
            **dynamic_ctx.to_dict()
        }

        # Render
        result = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='visual_diff_analysis_v2.yaml',
            template_name='visual-diff-unified',
            context=context
        )

        assert 'TEST-123' in result
        assert 'Login Flow' in result
        assert 'login_form' in result
        assert 'TWO images provided' in result
