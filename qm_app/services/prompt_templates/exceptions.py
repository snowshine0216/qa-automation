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
            template = load_template()
        except PromptTemplateError as e:
            logger.error(f"Template error: {e}")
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
