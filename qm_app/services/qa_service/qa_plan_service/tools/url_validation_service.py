"""
URL Validation Service for QA Plan Service.

Provides URL validation, extraction, and categorization functions.
All functions are pure (no side effects) per user rule #3.

Security: Validates URLs against configurable whitelist to prevent SSRF.

Design Reference: 1_1_1_2_URL_VALIDATION_INTENT_MODELS_TDD_DESIGN.md
"""

import re
from fnmatch import fnmatch
from typing import Any, Literal
from urllib.parse import parse_qs, urlparse

from pydantic import BaseModel, Field

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    URLValidationConfig,
)


# =============================================================================
# Constants
# =============================================================================

# Default input limits (can be overridden via config)
DEFAULT_MAX_INPUT_BYTES = 100 * 1024  # 100KB
DEFAULT_MAX_URL_COUNT = 50


# Type alias for material types
MaterialType = Literal[
    "confluence_url",
    "jira_url",
    "github_pr",
    "figma_url",
    "external_url",
]


# =============================================================================
# Exceptions
# =============================================================================


class InputTooLargeError(ValueError):
    """
    Raised when user input exceeds maximum allowed size.

    Provides clear feedback on actual vs. allowed size.

    Attributes:
        input_size: Actual input size in bytes
        max_size: Maximum allowed size in bytes
    """

    def __init__(self, input_size: int, max_size: int):
        self.input_size = input_size
        self.max_size = max_size
        super().__init__(
            f"Input size ({input_size:,} bytes) exceeds maximum allowed "
            f"({max_size:,} bytes / {max_size // 1024}KB). "
            f"Please reduce the input size."
        )


# =============================================================================
# Models
# =============================================================================


class URLValidationResult(BaseModel):
    """Result of URL validation."""

    url: str
    is_valid: bool
    domain: str | None = None
    material_type: MaterialType | None = None
    rejection_reason: str | None = None
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Extracted metadata from URL (e.g., page_id, issue_key)",
    )


# =============================================================================
# Pure Functions (No Side Effects)
# =============================================================================


def extract_domain(url: str) -> str | None:
    """
    Extract domain from URL.

    Args:
        url: URL string to parse

    Returns:
        Domain string or None if invalid URL

    Example:
        >>> extract_domain("https://company.atlassian.net/wiki/spaces/QA")
        'company.atlassian.net'
    """
    try:
        parsed = urlparse(url)
        return parsed.netloc.lower() if parsed.netloc else None
    except Exception:
        return None


def match_domain_pattern(domain: str, pattern: str) -> bool:
    """
    Check if domain matches a glob-style pattern.

    Args:
        domain: Domain to check (e.g., "company.atlassian.net")
        pattern: Glob pattern (e.g., "*.atlassian.net")

    Returns:
        True if domain matches pattern
    """
    return fnmatch(domain.lower(), pattern.lower())


def is_domain_whitelisted(domain: str, whitelist: tuple[str, ...]) -> bool:
    """
    Check if domain is in whitelist.

    Args:
        domain: Domain to validate
        whitelist: Tuple of allowed domain patterns

    Returns:
        True if domain matches any whitelist pattern
    """
    return any(match_domain_pattern(domain, pattern) for pattern in whitelist)


def categorize_url_by_domain(url: str) -> MaterialType:
    """
    Categorize URL by its domain pattern.

    Pure function that determines material type based on URL structure.

    Args:
        url: URL to categorize

    Returns:
        MaterialType literal

    Examples:
        >>> categorize_url_by_domain("https://company.atlassian.net/wiki/spaces/QA")
        'confluence_url'
        >>> categorize_url_by_domain("https://company.atlassian.net/browse/ABC-123")
        'jira_url'
        >>> categorize_url_by_domain("https://github.com/org/repo/pull/123")
        'github_pr'
        >>> categorize_url_by_domain("https://figma.com/file/abc123")
        'figma_url'
    """
    url_lower = url.lower()

    # Confluence: contains /wiki/ in path
    if ".atlassian.net/wiki/" in url_lower or "/confluence/" in url_lower:
        return "confluence_url"

    # Jira: contains /browse/ or /issues/ in path
    if "/browse/" in url_lower or "/issues/" in url_lower:
        return "jira_url"

    # GitHub PR: github.com with /pull/ in path
    if "github.com" in url_lower and "/pull/" in url_lower:
        return "github_pr"

    # Figma: figma.com domain
    if "figma.com" in url_lower:
        return "figma_url"

    # Default to external
    return "external_url"


# =============================================================================
# Metadata Extraction Functions (Pure, No Side Effects)
# =============================================================================


def extract_metadata(url: str, material_type: MaterialType) -> dict[str, Any]:
    """
    Extract metadata from URL based on material type.

    Extracts identifiers like page_id, issue_key, pr_number, etc. from URLs.
    This addresses the Metadata Extraction Gap identified in code review.

    Args:
        url: URL to extract metadata from
        material_type: Type of material (determines extraction logic)

    Returns:
        Dictionary of extracted metadata (empty if no metadata extracted)

    Examples:
        >>> extract_metadata("https://company.atlassian.net/wiki/spaces/QA/pages/12345", "confluence_url")
        {'page_id': '12345', 'space_key': 'QA'}
        >>> extract_metadata("https://company.atlassian.net/browse/ABC-123", "jira_url")
        {'issue_key': 'ABC-123'}
        >>> extract_metadata("https://github.com/org/repo/pull/42", "github_pr")
        {'owner': 'org', 'repo': 'repo', 'pr_number': '42'}
        >>> extract_metadata("https://figma.com/file/abc123/Design?node-id=1:2", "figma_url")
        {'file_key': 'abc123', 'node_id': '1:2'}
    """
    metadata: dict[str, Any] = {}

    if material_type == "confluence_url":
        metadata = _extract_confluence_metadata(url)
    elif material_type == "jira_url":
        metadata = _extract_jira_metadata(url)
    elif material_type == "github_pr":
        metadata = _extract_github_pr_metadata(url)
    elif material_type == "figma_url":
        metadata = _extract_figma_metadata(url)
    # external_url has no standard metadata to extract

    return metadata


def _extract_confluence_metadata(url: str) -> dict[str, Any]:
    """
    Extract Confluence-specific metadata from URL.

    Patterns supported:
    - /wiki/spaces/{space_key}/pages/{page_id}
    - /wiki/spaces/{space_key}/pages/{page_id}/{page_title}

    Returns:
        Dict with 'space_key' and/or 'page_id' if found
    """
    metadata: dict[str, Any] = {}

    # Pattern: /wiki/spaces/{space_key}/pages/{page_id}
    space_match = re.search(r"/wiki/spaces/([^/]+)", url)
    if space_match:
        metadata["space_key"] = space_match.group(1)

    page_match = re.search(r"/pages/(\d+)", url)
    if page_match:
        metadata["page_id"] = page_match.group(1)

    return metadata


def _extract_jira_metadata(url: str) -> dict[str, Any]:
    """
    Extract Jira-specific metadata from URL.

    Patterns supported:
    - /browse/{issue_key}
    - /issues/{issue_key}

    Returns:
        Dict with 'issue_key' if found
    """
    metadata: dict[str, Any] = {}

    # Pattern: /browse/{issue_key} or /issues/{issue_key}
    issue_match = re.search(r"/(?:browse|issues)/([A-Z]+-\d+)", url, re.IGNORECASE)
    if issue_match:
        metadata["issue_key"] = issue_match.group(1).upper()

    return metadata


def _extract_github_pr_metadata(url: str) -> dict[str, Any]:
    """
    Extract GitHub PR-specific metadata from URL.

    Pattern supported:
    - github.com/{owner}/{repo}/pull/{pr_number}

    Returns:
        Dict with 'owner', 'repo', and 'pr_number' if found
    """
    metadata: dict[str, Any] = {}

    # Pattern: github.com/{owner}/{repo}/pull/{pr_number}
    pr_match = re.search(r"github\.com/([^/]+)/([^/]+)/pull/(\d+)", url)
    if pr_match:
        metadata["owner"] = pr_match.group(1)
        metadata["repo"] = pr_match.group(2)
        metadata["pr_number"] = pr_match.group(3)

    return metadata


def _extract_figma_metadata(url: str) -> dict[str, Any]:
    """
    Extract Figma-specific metadata from URL.

    Patterns supported:
    - figma.com/file/{file_key}/{file_name}
    - figma.com/design/{file_key}/{file_name}
    - ?node-id={node_id} query parameter

    Returns:
        Dict with 'file_key' and optionally 'node_id' if found
    """
    metadata: dict[str, Any] = {}

    # Pattern: figma.com/file/{file_key} or figma.com/design/{file_key}
    file_match = re.search(r"figma\.com/(?:file|design)/([^/]+)", url)
    if file_match:
        metadata["file_key"] = file_match.group(1)

    # Extract node-id from query params
    parsed = urlparse(url)
    query_params = parse_qs(parsed.query)
    if "node-id" in query_params:
        metadata["node_id"] = query_params["node-id"][0]

    return metadata


# =============================================================================
# Input Validation Functions (Pure, No Side Effects)
# =============================================================================


def validate_input_size(
    text: str,
    max_bytes: int = DEFAULT_MAX_INPUT_BYTES,
) -> None:
    """
    Validate input text size.

    Calculates size in UTF-8 bytes to handle unicode correctly.

    Args:
        text: Input text to validate
        max_bytes: Maximum allowed size in bytes (default: 100KB)

    Raises:
        InputTooLargeError: If input exceeds maximum size

    Example:
        >>> validate_input_size("small text")  # No error
        >>> validate_input_size("x" * 200_000)  # Raises InputTooLargeError
    """
    input_size = len(text.encode("utf-8"))
    if input_size > max_bytes:
        raise InputTooLargeError(input_size, max_bytes)


# =============================================================================
# URL Extraction Functions (Pure, No Side Effects)
# =============================================================================


def extract_urls_from_text(text: str) -> list[str]:
    """
    Extract all URLs from natural language text.

    Uses regex to find http/https URLs in free-form text.
    NOTE: Does NOT validate input size. Use extract_urls_from_text_safe()
    for production code that processes untrusted user input.

    Args:
        text: Free-form text that may contain URLs

    Returns:
        List of extracted URL strings (deduplicated, order preserved)

    Example:
        >>> extract_urls_from_text("Check https://jira.com/browse/ABC-123 and https://figma.com/file/xyz")
        ['https://jira.com/browse/ABC-123', 'https://figma.com/file/xyz']
    """
    # URL pattern: matches http/https URLs
    url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'

    # Find all matches
    urls = re.findall(url_pattern, text)

    # Clean trailing punctuation that may be captured
    cleaned_urls: list[str] = []
    for url in urls:
        # Remove trailing punctuation that's likely not part of URL
        url = url.rstrip(".,;:!?)'\"")
        if url and url not in cleaned_urls:
            cleaned_urls.append(url)

    return cleaned_urls


def extract_urls_from_text_safe(
    text: str,
    max_bytes: int = DEFAULT_MAX_INPUT_BYTES,
    max_urls: int = DEFAULT_MAX_URL_COUNT,
) -> list[str]:
    """
    Extract URLs from text with size and count limits.

    Safe version of extract_urls_from_text that enforces input limits
    to prevent memory issues from large user inputs.

    Args:
        text: Free-form text that may contain URLs
        max_bytes: Maximum input size in bytes (default: 100KB)
        max_urls: Maximum URLs to return (default: 50)

    Returns:
        List of extracted URLs (limited to max_urls)

    Raises:
        InputTooLargeError: If input exceeds max_bytes

    Example:
        >>> extract_urls_from_text_safe("See https://example.com")
        ['https://example.com']
        >>> extract_urls_from_text_safe("x" * 200_000)  # 200KB
        InputTooLargeError: Input size (200,000 bytes) exceeds maximum...
    """
    # Validate size first (fail fast)
    validate_input_size(text, max_bytes)

    # Extract URLs using existing pure function
    urls = extract_urls_from_text(text)

    # Limit URL count to prevent downstream issues
    return urls[:max_urls]


# =============================================================================
# Validation Functions (Pure, No Side Effects)
# =============================================================================


def validate_url(
    url: str,
    whitelist: tuple[str, ...],
) -> URLValidationResult:
    """
    Validate a single URL against whitelist.

    Args:
        url: URL to validate
        whitelist: Tuple of allowed domain patterns

    Returns:
        URLValidationResult with validation status and details
    """
    # Extract domain
    domain = extract_domain(url)

    if not domain:
        return URLValidationResult(
            url=url,
            is_valid=False,
            rejection_reason="Invalid URL format: could not extract domain",
        )

    # Check whitelist
    if not is_domain_whitelisted(domain, whitelist):
        return URLValidationResult(
            url=url,
            is_valid=False,
            domain=domain,
            rejection_reason=f"Domain '{domain}' is not in allowed whitelist",
        )

    # Valid - categorize
    material_type = categorize_url_by_domain(url)

    # Extract metadata based on material type
    metadata = extract_metadata(url, material_type)

    return URLValidationResult(
        url=url,
        is_valid=True,
        domain=domain,
        material_type=material_type,
        metadata=metadata,
    )


def validate_urls(
    urls: list[str],
    whitelist: tuple[str, ...],
) -> list[URLValidationResult]:
    """
    Validate multiple URLs against whitelist.

    Args:
        urls: List of URLs to validate
        whitelist: Tuple of allowed domain patterns

    Returns:
        List of URLValidationResult for each URL
    """
    return [validate_url(url, whitelist) for url in urls]


# =============================================================================
# Service Functions (Load Config)
# =============================================================================


def get_url_validation_config() -> URLValidationConfig:
    """Load URL validation config from configuration service."""
    config_service = get_config_service()
    return URLValidationConfig.from_config(config_service)


def validate_url_with_config(url: str) -> URLValidationResult:
    """
    Validate URL using config-loaded whitelist.

    Convenience function that loads config automatically.

    Args:
        url: URL to validate

    Returns:
        URLValidationResult
    """
    config = get_url_validation_config()
    return validate_url(url, config.whitelist)


def extract_and_validate_urls(text: str) -> list[URLValidationResult]:
    """
    Extract URLs from text and validate each against whitelist.

    Convenience function for the common pattern of:
    1. Extract URLs from user input
    2. Validate each against security whitelist
    3. Categorize by type

    NOTE: Does NOT validate input size. Use extract_and_validate_urls_safe()
    for production code that processes untrusted user input.

    Args:
        text: User input text containing URLs

    Returns:
        List of URLValidationResult for each extracted URL
    """
    config = get_url_validation_config()
    urls = extract_urls_from_text(text)
    return validate_urls(urls, config.whitelist)


def extract_and_validate_urls_safe(
    text: str,
    max_bytes: int = DEFAULT_MAX_INPUT_BYTES,
    max_urls: int = DEFAULT_MAX_URL_COUNT,
) -> list[URLValidationResult]:
    """
    Extract and validate URLs with size limits.

    Safe version of extract_and_validate_urls with input validation.
    Use this for production code processing untrusted user input.

    Args:
        text: User input text
        max_bytes: Maximum input size in bytes (default: 100KB)
        max_urls: Maximum URLs to process (default: 50)

    Returns:
        List of URLValidationResult (limited to max_urls)

    Raises:
        InputTooLargeError: If input exceeds size limit
    """
    config = get_url_validation_config()
    urls = extract_urls_from_text_safe(text, max_bytes, max_urls)
    return validate_urls(urls, config.whitelist)
