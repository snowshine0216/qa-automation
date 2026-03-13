"""
Agent Tools

Provides tools for agent interactions with external systems:
- URLValidationService: URL whitelist validation
- TavilyTools: Tavily search & crawl tools
- FigmaTools: Figma REST API tools
- ConfluenceTools: Confluence read/write tools
- GitHubTools: GitHub PR tools
- JiraTools: Jira issue tools
- PlanLoaderTool: QA Plan loading utility
"""

from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
    # Constants
    DEFAULT_MAX_INPUT_BYTES,
    DEFAULT_MAX_URL_COUNT,
    # Exceptions
    InputTooLargeError,
    # Types
    MaterialType,
    URLValidationResult,
    # Pure functions
    extract_domain,
    match_domain_pattern,
    is_domain_whitelisted,
    categorize_url_by_domain,
    extract_metadata,
    extract_urls_from_text,
    validate_url,
    validate_urls,
    validate_input_size,
    extract_urls_from_text_safe,
    # Service functions
    get_url_validation_config,
    validate_url_with_config,
    extract_and_validate_urls,
    extract_and_validate_urls_safe,
)

__all__ = [
    # Constants
    "DEFAULT_MAX_INPUT_BYTES",
    "DEFAULT_MAX_URL_COUNT",
    # Exceptions
    "InputTooLargeError",
    # URL Validation Service
    "MaterialType",
    "URLValidationResult",
    "extract_domain",
    "match_domain_pattern",
    "is_domain_whitelisted",
    "categorize_url_by_domain",
    "extract_metadata",
    "extract_urls_from_text",
    "validate_url",
    "validate_urls",
    "validate_input_size",
    "extract_urls_from_text_safe",
    "get_url_validation_config",
    "validate_url_with_config",
    "extract_and_validate_urls",
    "extract_and_validate_urls_safe",
]

# Additional tool implementations will be added in later stages
