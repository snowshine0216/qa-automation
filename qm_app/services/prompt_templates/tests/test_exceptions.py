"""
Unit tests for prompt template exceptions.

Tests the custom exception classes defined in exceptions.py
to ensure proper error handling and exception hierarchy.
"""

import pytest
from qm_app.services.prompt_templates.exceptions import (
    PromptTemplateError,
    TemplateNotFoundError,
    TemplateRenderError,
    InvalidYAMLError,
    TemplateValidationError
)


class TestPromptTemplateError:
    """Test base exception class."""
    
    def test_base_exception_instantiation(self):
        """Test that base exception can be instantiated."""
        error = PromptTemplateError("Test error")
        assert str(error) == "Test error"
    
    def test_base_exception_inheritance(self):
        """Test that base exception inherits from Exception."""
        error = PromptTemplateError("Test error")
        assert isinstance(error, Exception)
    
    def test_catch_all_prompt_errors(self):
        """Test that base exception can catch all derived exceptions."""
        exceptions = [
            TemplateNotFoundError("not found"),
            TemplateRenderError("render failed"),
            InvalidYAMLError("invalid yaml"),
            TemplateValidationError("validation failed")
        ]
        
        for exc in exceptions:
            try:
                raise exc
            except PromptTemplateError as e:
                assert isinstance(e, PromptTemplateError)


class TestTemplateNotFoundError:
    """Test TemplateNotFoundError exception."""
    
    def test_basic_instantiation(self):
        """Test basic error without additional attributes."""
        error = TemplateNotFoundError("Template not found")
        assert str(error) == "Template not found"
        assert error.template_name is None
        assert error.file_path is None
    
    def test_with_template_name(self):
        """Test error with template_name attribute."""
        error = TemplateNotFoundError(
            "Template 'visual-diff-unified' not found",
            template_name="visual-diff-unified"
        )
        assert error.template_name == "visual-diff-unified"
        assert error.file_path is None
    
    def test_with_file_path(self):
        """Test error with file_path attribute."""
        error = TemplateNotFoundError(
            "File not found",
            file_path="visual_diff_analysis_v2.yaml"
        )
        assert error.template_name is None
        assert error.file_path == "visual_diff_analysis_v2.yaml"
    
    def test_with_all_attributes(self):
        """Test error with both template_name and file_path."""
        error = TemplateNotFoundError(
            "Template not found in file",
            template_name="visual-diff-unified",
            file_path="visual_diff_analysis_v2.yaml"
        )
        assert error.template_name == "visual-diff-unified"
        assert error.file_path == "visual_diff_analysis_v2.yaml"
    
    def test_inheritance(self):
        """Test that TemplateNotFoundError inherits from PromptTemplateError."""
        error = TemplateNotFoundError("not found")
        assert isinstance(error, PromptTemplateError)


class TestTemplateRenderError:
    """Test TemplateRenderError exception."""
    
    def test_basic_instantiation(self):
        """Test basic error without additional attributes."""
        error = TemplateRenderError("Render failed")
        assert str(error) == "Render failed"
        assert error.template_name is None
        assert error.missing_variables == []
    
    def test_with_template_name(self):
        """Test error with template_name attribute."""
        error = TemplateRenderError(
            "Failed to render template",
            template_name="visual-diff-unified"
        )
        assert error.template_name == "visual-diff-unified"
    
    def test_with_missing_variables(self):
        """Test error with missing_variables attribute."""
        error = TemplateRenderError(
            "Missing required variables",
            missing_variables=["test_name", "scenario"]
        )
        assert error.missing_variables == ["test_name", "scenario"]
    
    def test_with_all_attributes(self):
        """Test error with both template_name and missing_variables."""
        error = TemplateRenderError(
            "Template rendering failed",
            template_name="visual-diff-unified",
            missing_variables=["panel_name"]
        )
        assert error.template_name == "visual-diff-unified"
        assert error.missing_variables == ["panel_name"]
    
    def test_empty_missing_variables_default(self):
        """Test that missing_variables defaults to empty list."""
        error = TemplateRenderError("Render failed", template_name="test")
        assert error.missing_variables == []
    
    def test_inheritance(self):
        """Test that TemplateRenderError inherits from PromptTemplateError."""
        error = TemplateRenderError("render failed")
        assert isinstance(error, PromptTemplateError)


class TestInvalidYAMLError:
    """Test InvalidYAMLError exception."""
    
    def test_basic_instantiation(self):
        """Test basic error without additional attributes."""
        error = InvalidYAMLError("Invalid YAML")
        assert str(error) == "Invalid YAML"
        assert error.file_path is None
        assert error.validation_error is None
    
    def test_with_file_path(self):
        """Test error with file_path attribute."""
        error = InvalidYAMLError(
            "YAML file is invalid",
            file_path="visual_diff_analysis_v2.yaml"
        )
        assert error.file_path == "visual_diff_analysis_v2.yaml"
    
    def test_with_validation_error(self):
        """Test error with validation_error attribute."""
        error = InvalidYAMLError(
            "YAML validation failed",
            validation_error="Missing 'content' key"
        )
        assert error.validation_error == "Missing 'content' key"
    
    def test_with_all_attributes(self):
        """Test error with both file_path and validation_error."""
        error = InvalidYAMLError(
            "YAML structure is invalid",
            file_path="test.yaml",
            validation_error="Expected dict, got list"
        )
        assert error.file_path == "test.yaml"
        assert error.validation_error == "Expected dict, got list"
    
    def test_inheritance(self):
        """Test that InvalidYAMLError inherits from PromptTemplateError."""
        error = InvalidYAMLError("invalid yaml")
        assert isinstance(error, PromptTemplateError)


class TestTemplateValidationError:
    """Test TemplateValidationError exception."""
    
    def test_basic_instantiation(self):
        """Test basic error without additional attributes."""
        error = TemplateValidationError("Validation failed")
        assert str(error) == "Validation failed"
        assert error.template_name is None
        assert error.validation_errors == {}
    
    def test_with_template_name(self):
        """Test error with template_name attribute."""
        error = TemplateValidationError(
            "Template validation failed",
            template_name="visual-diff-unified"
        )
        assert error.template_name == "visual-diff-unified"
    
    def test_with_validation_errors(self):
        """Test error with validation_errors attribute."""
        validation_errors = {
            "test_name": "Required field missing",
            "scenario": "Invalid type"
        }
        error = TemplateValidationError(
            "Validation failed",
            validation_errors=validation_errors
        )
        assert error.validation_errors == validation_errors
    
    def test_with_all_attributes(self):
        """Test error with both template_name and validation_errors."""
        validation_errors = {"panel_name": "Required field"}
        error = TemplateValidationError(
            "Context validation failed",
            template_name="visual-diff-unified",
            validation_errors=validation_errors
        )
        assert error.template_name == "visual-diff-unified"
        assert error.validation_errors == validation_errors
    
    def test_empty_validation_errors_default(self):
        """Test that validation_errors defaults to empty dict."""
        error = TemplateValidationError("Validation failed", template_name="test")
        assert error.validation_errors == {}
    
    def test_inheritance(self):
        """Test that TemplateValidationError inherits from PromptTemplateError."""
        error = TemplateValidationError("validation failed")
        assert isinstance(error, PromptTemplateError)


class TestExceptionHierarchy:
    """Test exception hierarchy and inheritance chain."""
    
    def test_all_exceptions_inherit_from_base(self):
        """Test that all custom exceptions inherit from PromptTemplateError."""
        exceptions = [
            TemplateNotFoundError("test"),
            TemplateRenderError("test"),
            InvalidYAMLError("test"),
            TemplateValidationError("test")
        ]
        
        for exc in exceptions:
            assert isinstance(exc, PromptTemplateError)
            assert isinstance(exc, Exception)
    
    def test_catch_specific_exception(self):
        """Test catching specific exception types."""
        def raise_template_not_found():
            raise TemplateNotFoundError("Template not found", template_name="test")
        
        with pytest.raises(TemplateNotFoundError) as exc_info:
            raise_template_not_found()
        
        assert exc_info.value.template_name == "test"
    
    def test_catch_base_exception(self):
        """Test catching base exception type catches all derived exceptions."""
        def raise_various_exceptions(exc_type):
            if exc_type == "not_found":
                raise TemplateNotFoundError("not found")
            elif exc_type == "render":
                raise TemplateRenderError("render failed")
            elif exc_type == "yaml":
                raise InvalidYAMLError("invalid yaml")
            else:
                raise TemplateValidationError("validation failed")
        
        for exc_type in ["not_found", "render", "yaml", "validation"]:
            with pytest.raises(PromptTemplateError):
                raise_various_exceptions(exc_type)
