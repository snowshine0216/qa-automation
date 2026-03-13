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
