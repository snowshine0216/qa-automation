"""
Unit tests for prompt template data models.

Tests the data classes defined in models.py including:
- VisualDiffImageContext
- VisualDiffDynamicPromptContext
- TemplateMetadata
- VisualDiffAnalysisMode
"""

import pytest
from qm_app.services.prompt_templates.models import (
    VisualDiffImageContext,
    VisualDiffDynamicPromptContext,
    TemplateMetadata,
    VisualDiffAnalysisMode
)


class TestVisualDiffAnalysisMode:
    """Test VisualDiffAnalysisMode enum."""

    def test_enum_values(self):
        """Test that enum has expected values."""
        assert VisualDiffAnalysisMode.STANDARD == 'standard'
        assert VisualDiffAnalysisMode.REGRESSION == 'regression'
        assert VisualDiffAnalysisMode.FEATURE_CHANGE == 'feature_change'

    def test_enum_membership(self):
        """Test enum membership checks."""
        assert 'standard' in VisualDiffAnalysisMode._value2member_map_
        assert 'regression' in VisualDiffAnalysisMode._value2member_map_
        assert 'feature_change' in VisualDiffAnalysisMode._value2member_map_


class TestVisualDiffImageContext:
    """Test VisualDiffImageContext data class."""

    def test_default_instantiation(self):
        """Test default instantiation with all False."""
        ctx = VisualDiffImageContext()
        assert ctx.has_baseline is False
        assert ctx.has_current is False
        assert ctx.has_mismatch is False

    def test_with_specific_values(self):
        """Test instantiation with specific values."""
        ctx = VisualDiffImageContext(
            has_baseline=True,
            has_current=True,
            has_mismatch=False
        )
        assert ctx.has_baseline is True
        assert ctx.has_current is True
        assert ctx.has_mismatch is False

    def test_from_dict(self):
        """Test from_dict class method."""
        data = {
            'has_baseline': True,
            'has_current': False,
            'has_mismatch': True
        }
        ctx = VisualDiffImageContext.from_dict(data)
        assert ctx.has_baseline is True
        assert ctx.has_current is False
        assert ctx.has_mismatch is True

    def test_from_dict_with_missing_keys(self):
        """Test from_dict with missing keys defaults to False."""
        data = {'has_baseline': True}
        ctx = VisualDiffImageContext.from_dict(data)
        assert ctx.has_baseline is True
        assert ctx.has_current is False
        assert ctx.has_mismatch is False

    def test_to_dict(self):
        """Test to_dict method."""
        ctx = VisualDiffImageContext(
            has_baseline=True,
            has_current=False,
            has_mismatch=True
        )
        result = ctx.to_dict()
        assert result == {
            'has_baseline': True,
            'has_current': False,
            'has_mismatch': True
        }

    def test_get_image_count(self):
        """Test get_image_count method."""
        # Zero images
        ctx = VisualDiffImageContext()
        assert ctx.get_image_count() == 0

        # One image
        ctx = VisualDiffImageContext(has_baseline=True)
        assert ctx.get_image_count() == 1

        # Two images
        ctx = VisualDiffImageContext(has_baseline=True, has_current=True)
        assert ctx.get_image_count() == 2

        # Three images
        ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=True)
        assert ctx.get_image_count() == 3

    def test_get_analysis_type(self):
        """Test get_analysis_type method."""
        # Full analysis (all three images)
        ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=True)
        assert ctx.get_analysis_type() == 'full'

        # Comparison analysis (baseline + current)
        ctx = VisualDiffImageContext(has_baseline=True, has_current=True, has_mismatch=False)
        assert ctx.get_analysis_type() == 'comparison'

        # Mismatch only
        ctx = VisualDiffImageContext(has_baseline=False, has_current=False, has_mismatch=True)
        assert ctx.get_analysis_type() == 'mismatch'

        # Unknown (no images)
        ctx = VisualDiffImageContext()
        assert ctx.get_analysis_type() == 'unknown'

        # Unknown (only baseline)
        ctx = VisualDiffImageContext(has_baseline=True)
        assert ctx.get_analysis_type() == 'unknown'


class MockImageModel:
    """Mock ImageModel for testing."""

    def __init__(self, baseline=None, current=None, mismatch=None):
        self.baseline_image_element = baseline
        self.current_image_element = current
        self.mismatch_image_element = mismatch


class TestVisualDiffImageContextFromImageModel:
    """Test VisualDiffImageContext.from_image_model method."""

    def test_from_image_model_all_images(self):
        """Test from_image_model with all images present."""
        mock_model = MockImageModel(
            baseline='data:image/png;base64,abc',
            current='data:image/png;base64,def',
            mismatch='data:image/png;base64,ghi'
        )
        ctx = VisualDiffImageContext.from_image_model(mock_model)
        assert ctx.has_baseline is True
        assert ctx.has_current is True
        assert ctx.has_mismatch is True

    def test_from_image_model_no_images(self):
        """Test from_image_model with no images."""
        mock_model = MockImageModel()
        ctx = VisualDiffImageContext.from_image_model(mock_model)
        assert ctx.has_baseline is False
        assert ctx.has_current is False
        assert ctx.has_mismatch is False

    def test_from_image_model_partial_images(self):
        """Test from_image_model with partial images."""
        mock_model = MockImageModel(
            baseline='data:image/png;base64,abc',
            current='data:image/png;base64,def'
        )
        ctx = VisualDiffImageContext.from_image_model(mock_model)
        assert ctx.has_baseline is True
        assert ctx.has_current is True
        assert ctx.has_mismatch is False


class TestVisualDiffDynamicPromptContext:
    """Test VisualDiffDynamicPromptContext data class."""

    def test_default_instantiation(self):
        """Test default instantiation."""
        ctx = VisualDiffDynamicPromptContext()
        assert ctx.analysis_mode == 'standard'
        assert ctx.change_description is None
        assert ctx.additional_context == {}
        assert ctx.reference_images == []

    def test_with_specific_values(self):
        """Test instantiation with specific values."""
        ctx = VisualDiffDynamicPromptContext(
            analysis_mode='regression',
            change_description='Test changes',
            additional_context={'key': 'value'},
            reference_images=['image1.png']
        )
        assert ctx.analysis_mode == 'regression'
        assert ctx.change_description == 'Test changes'
        assert ctx.additional_context == {'key': 'value'}
        assert ctx.reference_images == ['image1.png']

    def test_invalid_analysis_mode(self):
        """Test that invalid analysis_mode raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            VisualDiffDynamicPromptContext(analysis_mode='invalid_mode')
        assert "Invalid analysis_mode" in str(exc_info.value)

    def test_valid_analysis_modes(self):
        """Test all valid analysis modes."""
        for mode in ['standard', 'regression', 'feature_change']:
            ctx = VisualDiffDynamicPromptContext(analysis_mode=mode)
            assert ctx.analysis_mode == mode

    def test_has_reference_images_property(self):
        """Test has_reference_images property."""
        # No reference images
        ctx = VisualDiffDynamicPromptContext()
        assert ctx.has_reference_images is False

        # Empty list
        ctx = VisualDiffDynamicPromptContext(reference_images=[])
        assert ctx.has_reference_images is False

        # With reference images
        ctx = VisualDiffDynamicPromptContext(reference_images=['image1.png'])
        assert ctx.has_reference_images is True

    def test_get_images_for_vision_api(self):
        """Test get_images_for_vision_api method."""
        ctx = VisualDiffDynamicPromptContext(
            reference_images=['ref1.png', 'ref2.png']
        )

        result = ctx.get_images_for_vision_api(
            baseline_url='baseline.png',
            current_url='current.png',
            mismatch_url='mismatch.png'
        )

        assert result == ['baseline.png', 'current.png', 'mismatch.png', 'ref1.png', 'ref2.png']

    def test_get_images_for_vision_api_partial(self):
        """Test get_images_for_vision_api with partial images."""
        ctx = VisualDiffDynamicPromptContext(reference_images=['ref.png'])

        result = ctx.get_images_for_vision_api(
            baseline_url='baseline.png',
            current_url='current.png'
        )

        assert result == ['baseline.png', 'current.png', 'ref.png']

    def test_get_images_for_vision_api_no_references(self):
        """Test get_images_for_vision_api without reference images."""
        ctx = VisualDiffDynamicPromptContext()

        result = ctx.get_images_for_vision_api(
            baseline_url='baseline.png',
            current_url='current.png'
        )

        assert result == ['baseline.png', 'current.png']

    def test_to_dict(self):
        """Test to_dict method."""
        ctx = VisualDiffDynamicPromptContext(
            analysis_mode='regression',
            change_description='Test changes',
            additional_context={'focus': 'header', 'ignore_ads': True}
        )

        result = ctx.to_dict()

        assert result['analysis_mode'] == 'regression'
        assert result['change_description'] == 'Test changes'
        assert result['has_reference_images'] is False
        assert result['focus'] == 'header'
        assert result['ignore_ads'] is True

    def test_to_dict_with_reference_images(self):
        """Test to_dict includes has_reference_images flag."""
        ctx = VisualDiffDynamicPromptContext(
            reference_images=['image.png']
        )
        result = ctx.to_dict()
        assert result['has_reference_images'] is True

    def test_create_regression_context(self):
        """Test create_regression_context factory method."""
        ctx = VisualDiffDynamicPromptContext.create_regression_context()
        assert ctx.analysis_mode == 'regression'

    def test_create_feature_change_context(self):
        """Test create_feature_change_context factory method."""
        ctx = VisualDiffDynamicPromptContext.create_feature_change_context(
            change_description='Header redesign',
            reference_images=['mockup.png']
        )
        assert ctx.analysis_mode == 'feature_change'
        assert ctx.change_description == 'Header redesign'
        assert ctx.reference_images == ['mockup.png']

    def test_create_feature_change_context_without_images(self):
        """Test create_feature_change_context without reference images."""
        ctx = VisualDiffDynamicPromptContext.create_feature_change_context(
            change_description='Header redesign'
        )
        assert ctx.analysis_mode == 'feature_change'
        assert ctx.change_description == 'Header redesign'
        assert ctx.reference_images == []


class TestTemplateMetadata:
    """Test TemplateMetadata data class."""

    def test_default_instantiation(self):
        """Test default instantiation."""
        metadata = TemplateMetadata(name='test-template')
        assert metadata.name == 'test-template'
        assert metadata.description == ''
        assert metadata.version == '1.0'
        assert metadata.required_variables == []
        assert metadata.optional_variables == []
        assert metadata.engine == 'normal'

    def test_with_specific_values(self):
        """Test instantiation with specific values."""
        metadata = TemplateMetadata(
            name='visual-diff-unified',
            description='Unified visual diff template',
            version='2.0',
            required_variables=['test_name', 'scenario'],
            optional_variables=['analysis_mode'],
            engine='jinja2'
        )
        assert metadata.name == 'visual-diff-unified'
        assert metadata.description == 'Unified visual diff template'
        assert metadata.version == '2.0'
        assert metadata.required_variables == ['test_name', 'scenario']
        assert metadata.optional_variables == ['analysis_mode']
        assert metadata.engine == 'jinja2'

    def test_from_yaml_dict_complete(self):
        """Test from_yaml_dict with complete data."""
        yaml_dict = {
            'name': 'visual-diff-unified',
            'description': 'Test template',
            'version': '2.0',
            'variables': {
                'required': ['test_name', 'scenario', 'panel_name'],
                'optional': ['analysis_mode', 'strict_mode']
            },
            'engine': 'jinja2'
        }

        metadata = TemplateMetadata.from_yaml_dict(yaml_dict)
        assert metadata.name == 'visual-diff-unified'
        assert metadata.description == 'Test template'
        assert metadata.version == '2.0'
        assert metadata.required_variables == ['test_name', 'scenario', 'panel_name']
        assert metadata.optional_variables == ['analysis_mode', 'strict_mode']
        assert metadata.engine == 'jinja2'

    def test_from_yaml_dict_minimal(self):
        """Test from_yaml_dict with minimal data."""
        yaml_dict = {
            'name': 'test-template'
        }

        metadata = TemplateMetadata.from_yaml_dict(yaml_dict)
        assert metadata.name == 'test-template'
        assert metadata.description == ''
        assert metadata.version == '1.0'
        assert metadata.required_variables == []
        assert metadata.optional_variables == []
        assert metadata.engine == 'normal'

    def test_from_yaml_dict_without_variables(self):
        """Test from_yaml_dict without variables key."""
        yaml_dict = {
            'name': 'test-template',
            'description': 'Test',
            'version': '1.5'
        }

        metadata = TemplateMetadata.from_yaml_dict(yaml_dict)
        assert metadata.required_variables == []
        assert metadata.optional_variables == []

    def test_from_yaml_dict_partial_variables(self):
        """Test from_yaml_dict with only required variables."""
        yaml_dict = {
            'name': 'test-template',
            'variables': {
                'required': ['var1', 'var2']
            }
        }

        metadata = TemplateMetadata.from_yaml_dict(yaml_dict)
        assert metadata.required_variables == ['var1', 'var2']
        assert metadata.optional_variables == []


class TestDataClassIntegration:
    """Test integration between data classes."""

    def test_image_context_to_dict_in_dynamic_context(self):
        """Test that image context dict can be merged with dynamic context."""
        image_ctx = VisualDiffImageContext(has_baseline=True, has_current=True)
        dynamic_ctx = VisualDiffDynamicPromptContext(analysis_mode='regression')

        # Merge contexts as would be done in real usage
        merged = {
            **image_ctx.to_dict(),
            **dynamic_ctx.to_dict()
        }

        assert merged['has_baseline'] is True
        assert merged['has_current'] is True
        assert merged['has_mismatch'] is False
        assert merged['analysis_mode'] == 'regression'

    def test_full_context_assembly(self):
        """Test assembling full context for template rendering."""
        image_ctx = VisualDiffImageContext(
            has_baseline=True,
            has_current=True,
            has_mismatch=True
        )
        dynamic_ctx = VisualDiffDynamicPromptContext(
            analysis_mode='feature_change',
            change_description='New header',
            reference_images=['design.png']
        )

        # Assemble full context as in real usage
        context = {
            'test_name': 'TEST-001',
            'scenario': 'Header Update',
            'panel_name': 'header',
            **image_ctx.to_dict(),
            **dynamic_ctx.to_dict()
        }

        assert context['test_name'] == 'TEST-001'
        assert context['scenario'] == 'Header Update'
        assert context['panel_name'] == 'header'
        assert context['has_baseline'] is True
        assert context['has_current'] is True
        assert context['has_mismatch'] is True
        assert context['analysis_mode'] == 'feature_change'
        assert context['change_description'] == 'New header'
        assert context['has_reference_images'] is True
