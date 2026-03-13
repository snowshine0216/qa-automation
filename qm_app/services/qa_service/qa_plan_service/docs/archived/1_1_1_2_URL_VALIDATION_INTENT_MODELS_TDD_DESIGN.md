# Stage 1.1 & 1.2: URL Validation Service & Intent Classification Models - TDD Design

## 📋 Overview

**Stages**: 1.1 (URL Validation Service) + 1.2 (Intent Classification Models)  
**Objective**: Implement URL validation with whitelist checking and Pydantic models for intent classification  
**Priority**: Critical (Entry point for CREATE workflow)  
**Estimated Effort**: 1-2 days  
**Dependencies**: Stage 0.2 (Configuration Service - `URLValidationConfig`)

---

## 🎯 Requirements Analysis

### Stage 1.1: URL Validation Service

#### Functional Requirements

1. **URL Validation**: Validate URLs against configurable whitelist patterns
2. **URL Extraction**: Extract URLs from natural language text
3. **URL Categorization**: Categorize URLs by type (confluence, jira, github, figma, external)
4. **SSRF Prevention**: Block non-whitelisted domains for security

#### Non-Functional Requirements

1. **Security**: Prevent SSRF attacks via strict whitelist enforcement
2. **Performance**: URL validation < 10ms per URL
3. **Immutability**: Pure functions with no side effects (per user rule #3)

### Stage 1.2: Intent Classification Models

#### Functional Requirements

1. **MaterialReference Model**: Represent a single URL reference with type and metadata
2. **QAPlanIntent Model**: Capture classified intent with materials, instructions, focus areas
3. **Intent Types**: `CREATE_QA_PLAN`, `EDIT_QA_PLAN`, `UPDATE_TO_CONFLUENCE`, `REJECT`
4. **Validation**: Pydantic validators for URL format and required fields

#### Non-Functional Requirements

1. **Pydantic Models**: Use Pydantic for LLM structured output (per user rule #1)
2. **Immutability**: Models should be safe for concurrent access
3. **Serialization**: JSON-serializable for agent output

---

## 🏗️ Architecture Design

### Module Structure

```
qa_plan_service/
├── tools/
│   ├── __init__.py
│   └── url_validation_service.py    # Stage 1.1
│   └── debug_playground_url_validation.py  # Manual testing sandbox
├── models/
│   ├── __init__.py
│   ├── conversation_state.py        # Existing
│   └── intent.py                    # Stage 1.2
├── tests/
│   ├── test_url_validation_service.py
│   └── test_intent_models.py
```

### Dependencies

```
┌─────────────────────────────────────────────────────────────────┐
│                      QAPlanIntentAgent                          │
│                      (Stage 1.3 - Future)                       │
└───────────────────────────┬─────────────────────────────────────┘
                            │ uses
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                      models/intent.py                           │
│              (MaterialReference, QAPlanIntent)                  │
└───────────────────────────┬─────────────────────────────────────┘
                            │ uses
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              tools/url_validation_service.py                    │
│  (validate_url, extract_urls_from_text, categorize_url)         │
└───────────────────────────┬─────────────────────────────────────┘
                            │ loads
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              config/qa_plan_config.py                           │
│                   (URLValidationConfig)                         │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📝 Data Models

### Stage 1.1: URL Validation Service

```python
# tools/url_validation_service.py

"""
URL Validation Service for QA Plan Service.

Provides URL validation, extraction, and categorization functions.
All functions are pure (no side effects) per user rule #3.

Security: Validates URLs against configurable whitelist to prevent SSRF.
"""

import re
from fnmatch import fnmatch
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    URLValidationConfig,
)


# Type alias for material types
MaterialType = Literal[
    "confluence_url",
    "jira_url",
    "github_pr",
    "figma_url",
    "external_url",
]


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
    space_match = re.search(r'/wiki/spaces/([^/]+)', url)
    if space_match:
        metadata['space_key'] = space_match.group(1)

    page_match = re.search(r'/pages/(\d+)', url)
    if page_match:
        metadata['page_id'] = page_match.group(1)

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
    issue_match = re.search(r'/(?:browse|issues)/([A-Z]+-\d+)', url, re.IGNORECASE)
    if issue_match:
        metadata['issue_key'] = issue_match.group(1).upper()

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
    pr_match = re.search(r'github\.com/([^/]+)/([^/]+)/pull/(\d+)', url)
    if pr_match:
        metadata['owner'] = pr_match.group(1)
        metadata['repo'] = pr_match.group(2)
        metadata['pr_number'] = pr_match.group(3)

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
    from urllib.parse import parse_qs

    metadata: dict[str, Any] = {}

    # Pattern: figma.com/file/{file_key} or figma.com/design/{file_key}
    file_match = re.search(r'figma\.com/(?:file|design)/([^/]+)', url)
    if file_match:
        metadata['file_key'] = file_match.group(1)

    # Extract node-id from query params
    parsed = urlparse(url)
    query_params = parse_qs(parsed.query)
    if 'node-id' in query_params:
        metadata['node_id'] = query_params['node-id'][0]

    return metadata


def extract_urls_from_text(text: str) -> list[str]:
    """
    Extract all URLs from natural language text.

    Uses regex to find http/https URLs in free-form text.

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
    cleaned_urls = []
    for url in urls:
        # Remove trailing punctuation that's likely not part of URL
        url = url.rstrip('.,;:!?)\'\"')
        if url and url not in cleaned_urls:
            cleaned_urls.append(url)

    return cleaned_urls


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

    Args:
        text: User input text containing URLs

    Returns:
        List of URLValidationResult for each extracted URL
    """
    config = get_url_validation_config()
    urls = extract_urls_from_text(text)
    return validate_urls(urls, config.whitelist)
```

### Stage 1.2: Intent Classification Models

```python
# models/intent.py

"""
Intent Classification Models for QA Plan Service.

Pydantic models for LLM structured output (per user rule #1).
Used as output_type for QAPlanIntentAgent.

Design Reference: 0_OVERALL_DESIGN.md - Section 8.1
"""

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
    MaterialType,
)


# Intent type literals
IntentType = Literal[
    "CREATE_QA_PLAN",
    "EDIT_QA_PLAN",
    "UPDATE_TO_CONFLUENCE",
    "REJECT",
]


class MaterialReference(BaseModel):
    """
    Reference to user-provided material (URL only).

    Represents a validated URL with its type and optional metadata.
    Used in QAPlanIntent.materials list.

    Attributes:
        type: Material type (confluence_url, jira_url, github_pr, figma_url, external_url)
        url: Validated URL string
        metadata: Optional metadata extracted from URL (e.g., page_id, issue_key)
    """
    type: MaterialType = Field(
        ...,
        description="Type of material source",
    )
    url: str = Field(
        ...,
        description="Validated URL",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional metadata (e.g., {'page_id': '12345'} for Confluence)",
    )

    @field_validator('url')
    @classmethod
    def validate_url_format(cls, v: str) -> str:
        """Validate URL starts with http/https."""
        if not v.startswith(('http://', 'https://')):
            raise ValueError(f"Invalid URL format: must start with http:// or https://")
        return v

    def is_confluence(self) -> bool:
        """Check if material is from Confluence."""
        return self.type == "confluence_url"

    def is_jira(self) -> bool:
        """Check if material is from Jira."""
        return self.type == "jira_url"

    def is_github(self) -> bool:
        """Check if material is from GitHub."""
        return self.type == "github_pr"

    def is_figma(self) -> bool:
        """Check if material is from Figma."""
        return self.type == "figma_url"

    def is_external(self) -> bool:
        """Check if material is external URL."""
        return self.type == "external_url"


class QAPlanIntent(BaseModel):
    """
    Output of QAPlanIntentAgent.

    Captures classified user intent with extracted materials and parameters.
    Used as structured output (output_type) for the intent classification agent.

    Attributes:
        intent_type: Classified intent (CREATE, EDIT, UPDATE, REJECT)
        materials: List of validated material references
        special_instructions: User-specified emphasis or requirements
        focus_areas: Extracted focus areas (e.g., ["performance", "security"])
        reject_reason: Reason for rejection if intent_type is REJECT

    Example:
        >>> intent = QAPlanIntent(
        ...     intent_type="CREATE_QA_PLAN",
        ...     materials=[
        ...         MaterialReference(type="confluence_url", url="https://..."),
        ...         MaterialReference(type="jira_url", url="https://..."),
        ...     ],
        ...     focus_areas=["performance", "mobile"],
        ... )
    """
    intent_type: IntentType = Field(
        ...,
        description="Primary intent type classified from user input",
    )

    materials: list[MaterialReference] = Field(
        default_factory=list,
        description="All validated material URLs with types",
    )

    special_instructions: str | None = Field(
        None,
        description="User-specified emphasis, requirements, or special notes",
    )

    focus_areas: list[str] = Field(
        default_factory=list,
        description="Extracted focus areas (e.g., 'performance', 'security', 'mobile')",
    )

    reject_reason: str | None = Field(
        None,
        description="Reason for rejection if intent_type is REJECT",
    )

    # === Validation ===

    @field_validator('reject_reason')
    @classmethod
    def validate_reject_reason(cls, v: str | None, info) -> str | None:
        """Ensure reject_reason is provided when intent is REJECT."""
        intent_type = info.data.get('intent_type')
        if intent_type == 'REJECT' and not v:
            raise ValueError("reject_reason is required when intent_type is REJECT")
        return v

    # === Helper Methods ===

    def is_valid_intent(self) -> bool:
        """Check if intent is actionable (not rejected)."""
        return self.intent_type != "REJECT"

    def is_create_intent(self) -> bool:
        """Check if intent is to create a new QA plan."""
        return self.intent_type == "CREATE_QA_PLAN"

    def is_edit_intent(self) -> bool:
        """Check if intent is to edit existing QA plan."""
        return self.intent_type == "EDIT_QA_PLAN"

    def is_update_intent(self) -> bool:
        """Check if intent is to update to Confluence."""
        return self.intent_type == "UPDATE_TO_CONFLUENCE"

    def has_materials(self) -> bool:
        """Check if any materials were provided."""
        return len(self.materials) > 0

    def get_materials_by_type(self, material_type: MaterialType) -> list[MaterialReference]:
        """Get all materials of a specific type."""
        return [m for m in self.materials if m.type == material_type]

    def get_confluence_urls(self) -> list[str]:
        """Get all Confluence URLs."""
        return [m.url for m in self.materials if m.is_confluence()]

    def get_jira_urls(self) -> list[str]:
        """Get all Jira URLs."""
        return [m.url for m in self.materials if m.is_jira()]

    def get_github_urls(self) -> list[str]:
        """Get all GitHub PR URLs."""
        return [m.url for m in self.materials if m.is_github()]

    def get_figma_urls(self) -> list[str]:
        """Get all Figma URLs."""
        return [m.url for m in self.materials if m.is_figma()]

    def get_external_urls(self) -> list[str]:
        """Get all external URLs."""
        return [m.url for m in self.materials if m.is_external()]

    @property
    def material_count(self) -> int:
        """Total number of materials."""
        return len(self.materials)

    @property
    def material_type_counts(self) -> dict[str, int]:
        """Count of materials by type."""
        counts: dict[str, int] = {}
        for material in self.materials:
            counts[material.type] = counts.get(material.type, 0) + 1
        return counts
```

---

## 🧪 Test Strategy

### Test Structure

```
tests/
├── test_url_validation_service.py    # Stage 1.1 tests
└── test_intent_models.py             # Stage 1.2 tests
```

### Stage 1.1: URL Validation Service Tests

#### Happy Path Tests

| Test ID | Test Case                              | Description                       | Expected Result                                   |
| ------- | -------------------------------------- | --------------------------------- | ------------------------------------------------- |
| UV-01   | `test_extract_domain_valid_url`        | Extract domain from valid URL     | Returns domain string                             |
| UV-02   | `test_validate_whitelisted_confluence` | Validate Confluence URL           | `is_valid=True`, `material_type="confluence_url"` |
| UV-03   | `test_validate_whitelisted_jira`       | Validate Jira URL                 | `is_valid=True`, `material_type="jira_url"`       |
| UV-04   | `test_validate_whitelisted_github`     | Validate GitHub PR URL            | `is_valid=True`, `material_type="github_pr"`      |
| UV-05   | `test_validate_whitelisted_figma`      | Validate Figma URL                | `is_valid=True`, `material_type="figma_url"`      |
| UV-06   | `test_extract_urls_from_text`          | Extract multiple URLs from text   | Returns list of URLs                              |
| UV-07   | `test_extract_and_validate_urls`       | Full pipeline: extract + validate | Returns validation results                        |

#### Negative Path Tests

| Test ID | Test Case                              | Description                    | Expected Result                    |
| ------- | -------------------------------------- | ------------------------------ | ---------------------------------- |
| UV-11   | `test_validate_non_whitelisted_domain` | Validate blocked domain        | `is_valid=False`, rejection reason |
| UV-12   | `test_extract_domain_invalid_url`      | Extract from malformed URL     | Returns None                       |
| UV-13   | `test_validate_empty_url`              | Validate empty string          | `is_valid=False`                   |
| UV-14   | `test_extract_urls_no_urls`            | Extract from text without URLs | Returns empty list                 |

#### Edge Cases

| Test ID | Test Case                            | Description                  | Expected Result                                   |
| ------- | ------------------------------------ | ---------------------------- | ------------------------------------------------- |
| UV-21   | `test_url_with_query_params`         | URL with query parameters    | Correctly parsed and validated                    |
| UV-22   | `test_url_with_trailing_punctuation` | URL followed by period/comma | Trailing punctuation stripped                     |
| UV-23   | `test_duplicate_urls_in_text`        | Same URL appears twice       | Deduplicated list                                 |
| UV-24   | `test_subdomain_matching`            | Wildcard pattern matching    | `*.atlassian.net` matches `company.atlassian.net` |

#### Metadata Extraction Tests

| Test ID | Test Case                                 | Description                         | Expected Result                                         |
| ------- | ----------------------------------------- | ----------------------------------- | ------------------------------------------------------- |
| UM-01   | `test_extract_confluence_metadata`        | Extract Confluence page_id/space    | `{'space_key': 'QA', 'page_id': '12345'}`               |
| UM-02   | `test_extract_jira_metadata`              | Extract Jira issue_key              | `{'issue_key': 'ABC-123'}`                              |
| UM-03   | `test_extract_github_pr_metadata`         | Extract GitHub PR owner/repo/number | `{'owner': 'org', 'repo': 'repo', 'pr_number': '42'}`   |
| UM-04   | `test_extract_figma_metadata`             | Extract Figma file_key              | `{'file_key': 'abc123'}`                                |
| UM-05   | `test_extract_figma_metadata_with_nodeid` | Extract Figma with node-id param    | `{'file_key': 'abc123', 'node_id': '1:2'}`              |
| UM-06   | `test_extract_external_url_no_metadata`   | External URL returns empty metadata | `{}`                                                    |
| UM-07   | `test_validate_url_includes_metadata`     | validate_url returns metadata       | `URLValidationResult.metadata` is populated             |
| UM-08   | `test_confluence_partial_metadata`        | URL with only space, no page_id     | `{'space_key': 'QA'}` (partial extraction)              |

### Stage 1.2: Intent Classification Models Tests

#### Happy Path Tests

| Test ID | Test Case                            | Description                          | Expected Result          |
| ------- | ------------------------------------ | ------------------------------------ | ------------------------ |
| IM-01   | `test_material_reference_creation`   | Create MaterialReference             | Valid model instance     |
| IM-02   | `test_qa_plan_intent_create`         | Create QAPlanIntent with CREATE type | Valid intent             |
| IM-03   | `test_qa_plan_intent_with_materials` | Intent with multiple materials       | All materials accessible |
| IM-04   | `test_get_materials_by_type`         | Filter materials by type             | Returns filtered list    |
| IM-05   | `test_intent_serialization`          | Serialize intent to JSON             | Valid JSON output        |
| IM-06   | `test_intent_deserialization`        | Deserialize from JSON                | Reconstructed model      |

#### Negative Path Tests

| Test ID | Test Case                             | Description                         | Expected Result  |
| ------- | ------------------------------------- | ----------------------------------- | ---------------- |
| IM-11   | `test_material_reference_invalid_url` | MaterialReference with invalid URL  | Validation error |
| IM-12   | `test_reject_intent_without_reason`   | REJECT intent without reject_reason | Validation error |
| IM-13   | `test_invalid_intent_type`            | Invalid intent_type value           | Validation error |

#### Edge Cases

| Test ID | Test Case                   | Description                | Expected Result                 |
| ------- | --------------------------- | -------------------------- | ------------------------------- |
| IM-21   | `test_empty_materials_list` | Intent with no materials   | `has_materials()` returns False |
| IM-22   | `test_empty_focus_areas`    | Intent with no focus areas | Empty list default              |
| IM-23   | `test_material_type_counts` | Count materials by type    | Correct counts dict             |

---

## 🧪 Test Implementation

### test_url_validation_service.py

```python
"""
Tests for URL Validation Service.

File: qa_plan_service/tests/test_url_validation_service.py
Design Reference: 1_1_1_2_URL_VALIDATION_INTENT_MODELS_TDD_DESIGN.md
"""

import pytest


class TestExtractDomain:
    """Tests for extract_domain function."""

    def test_extract_domain_valid_https(self):
        """UV-01: Extract domain from valid HTTPS URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_domain,
        )

        result = extract_domain("https://company.atlassian.net/wiki/spaces/QA")
        assert result == "company.atlassian.net"

    def test_extract_domain_valid_http(self):
        """Extract domain from HTTP URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_domain,
        )

        result = extract_domain("http://github.com/org/repo/pull/123")
        assert result == "github.com"

    def test_extract_domain_invalid_url(self):
        """UV-12: Extract from malformed URL returns None."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_domain,
        )

        result = extract_domain("not-a-url")
        assert result is None

    def test_extract_domain_empty_string(self):
        """Extract from empty string returns None."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_domain,
        )

        result = extract_domain("")
        assert result is None


class TestMatchDomainPattern:
    """Tests for match_domain_pattern function."""

    def test_wildcard_subdomain_match(self):
        """UV-24: Wildcard pattern matches subdomain."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            match_domain_pattern,
        )

        assert match_domain_pattern("company.atlassian.net", "*.atlassian.net") is True

    def test_exact_match(self):
        """Exact domain matches exact pattern."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            match_domain_pattern,
        )

        assert match_domain_pattern("github.com", "github.com") is True

    def test_case_insensitive_match(self):
        """Pattern matching is case insensitive."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            match_domain_pattern,
        )

        assert match_domain_pattern("GITHUB.COM", "github.com") is True

    def test_no_match(self):
        """Non-matching domain returns False."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            match_domain_pattern,
        )

        assert match_domain_pattern("evil.com", "*.atlassian.net") is False


class TestCategorizeUrl:
    """Tests for categorize_url_by_domain function."""

    def test_categorize_confluence_url(self):
        """UV-02: Confluence URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://company.atlassian.net/wiki/spaces/QA/pages/123")
        assert result == "confluence_url"

    def test_categorize_jira_browse_url(self):
        """UV-03: Jira browse URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://company.atlassian.net/browse/ABC-123")
        assert result == "jira_url"

    def test_categorize_jira_issues_url(self):
        """Jira issues URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://company.atlassian.net/issues/ABC-123")
        assert result == "jira_url"

    def test_categorize_github_pr_url(self):
        """UV-04: GitHub PR URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://github.com/org/repo/pull/123")
        assert result == "github_pr"

    def test_categorize_figma_url(self):
        """UV-05: Figma URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://www.figma.com/file/abc123/Design")
        assert result == "figma_url"

    def test_categorize_external_url(self):
        """Unknown URL categorized as external."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://docs.python.org/3/library/re.html")
        assert result == "external_url"


class TestExtractUrlsFromText:
    """Tests for extract_urls_from_text function."""

    def test_extract_single_url(self):
        """Extract single URL from text."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        result = extract_urls_from_text("Check out https://github.com/org/repo")
        assert result == ["https://github.com/org/repo"]

    def test_extract_multiple_urls(self):
        """UV-06: Extract multiple URLs from text."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        text = "See https://jira.com/browse/ABC-123 and https://figma.com/file/xyz"
        result = extract_urls_from_text(text)
        assert len(result) == 2
        assert "https://jira.com/browse/ABC-123" in result
        assert "https://figma.com/file/xyz" in result

    def test_extract_no_urls(self):
        """UV-14: Extract from text without URLs returns empty."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        result = extract_urls_from_text("No URLs here, just plain text.")
        assert result == []

    def test_extract_url_with_trailing_punctuation(self):
        """UV-22: Trailing punctuation stripped from URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        result = extract_urls_from_text("Visit https://example.com.")
        assert result == ["https://example.com"]

    def test_extract_deduplicated(self):
        """UV-23: Duplicate URLs deduplicated."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        text = "See https://example.com and also https://example.com again"
        result = extract_urls_from_text(text)
        assert result == ["https://example.com"]


class TestValidateUrl:
    """Tests for validate_url function."""

    def test_validate_whitelisted_url(self):
        """Whitelisted URL validated successfully."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_url,
        )

        whitelist = ("*.atlassian.net", "github.com", "figma.com")
        result = validate_url("https://company.atlassian.net/wiki/page", whitelist)

        assert result.is_valid is True
        assert result.domain == "company.atlassian.net"
        assert result.material_type == "confluence_url"
        assert result.rejection_reason is None

    def test_validate_non_whitelisted_url(self):
        """UV-11: Non-whitelisted URL rejected."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_url,
        )

        whitelist = ("*.atlassian.net",)
        result = validate_url("https://evil.com/malicious", whitelist)

        assert result.is_valid is False
        assert result.domain == "evil.com"
        assert result.material_type is None
        assert "not in allowed whitelist" in result.rejection_reason

    def test_validate_invalid_url_format(self):
        """Invalid URL format rejected."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_url,
        )

        whitelist = ("*.atlassian.net",)
        result = validate_url("not-a-url", whitelist)

        assert result.is_valid is False
        assert "could not extract domain" in result.rejection_reason


class TestValidateUrls:
    """Tests for validate_urls function (batch validation)."""

    def test_validate_multiple_urls(self):
        """Validate multiple URLs at once."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_urls,
        )

        whitelist = ("*.atlassian.net", "github.com")
        urls = [
            "https://company.atlassian.net/wiki/page",
            "https://github.com/org/repo/pull/1",
            "https://evil.com/bad",
        ]

        results = validate_urls(urls, whitelist)

        assert len(results) == 3
        assert results[0].is_valid is True
        assert results[1].is_valid is True
        assert results[2].is_valid is False


class TestExtractMetadata:
    """Tests for extract_metadata function and helpers."""

    def test_extract_confluence_metadata(self):
        """UM-01: Extract Confluence space_key and page_id."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://company.atlassian.net/wiki/spaces/QA/pages/12345/Page-Title",
            "confluence_url",
        )

        assert metadata["space_key"] == "QA"
        assert metadata["page_id"] == "12345"

    def test_extract_jira_metadata_browse(self):
        """UM-02: Extract Jira issue_key from /browse/ URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://company.atlassian.net/browse/ABC-123",
            "jira_url",
        )

        assert metadata["issue_key"] == "ABC-123"

    def test_extract_jira_metadata_issues(self):
        """Extract Jira issue_key from /issues/ URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://company.atlassian.net/issues/xyz-456",
            "jira_url",
        )

        # Should normalize to uppercase
        assert metadata["issue_key"] == "XYZ-456"

    def test_extract_github_pr_metadata(self):
        """UM-03: Extract GitHub PR owner, repo, and pr_number."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://github.com/myorg/myrepo/pull/42",
            "github_pr",
        )

        assert metadata["owner"] == "myorg"
        assert metadata["repo"] == "myrepo"
        assert metadata["pr_number"] == "42"

    def test_extract_figma_metadata_basic(self):
        """UM-04: Extract Figma file_key."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://www.figma.com/file/abc123XYZ/Design-System",
            "figma_url",
        )

        assert metadata["file_key"] == "abc123XYZ"

    def test_extract_figma_metadata_with_node_id(self):
        """UM-05: Extract Figma file_key and node-id query param."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://figma.com/design/abc123/MyDesign?node-id=1:2&mode=design",
            "figma_url",
        )

        assert metadata["file_key"] == "abc123"
        assert metadata["node_id"] == "1:2"

    def test_extract_external_url_empty_metadata(self):
        """UM-06: External URL returns empty metadata."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://docs.python.org/3/library/re.html",
            "external_url",
        )

        assert metadata == {}

    def test_validate_url_includes_metadata(self):
        """UM-07: validate_url result includes extracted metadata."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_url,
        )

        whitelist = ("*.atlassian.net",)
        result = validate_url(
            "https://company.atlassian.net/browse/TEST-999",
            whitelist,
        )

        assert result.is_valid is True
        assert result.metadata["issue_key"] == "TEST-999"

    def test_confluence_partial_metadata(self):
        """UM-08: Confluence URL with only space (no page_id)."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://company.atlassian.net/wiki/spaces/TEAM/overview",
            "confluence_url",
        )

        assert metadata["space_key"] == "TEAM"
        assert "page_id" not in metadata
```

### test_intent_models.py

```python
"""
Tests for Intent Classification Models.

File: qa_plan_service/tests/test_intent_models.py
Design Reference: 1_1_1_2_URL_VALIDATION_INTENT_MODELS_TDD_DESIGN.md
"""

import pytest
from pydantic import ValidationError


class TestMaterialReference:
    """Tests for MaterialReference model."""

    def test_create_valid_material_reference(self):
        """IM-01: Create valid MaterialReference."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(
            type="confluence_url",
            url="https://company.atlassian.net/wiki/spaces/QA",
        )

        assert material.type == "confluence_url"
        assert material.url == "https://company.atlassian.net/wiki/spaces/QA"
        assert material.metadata == {}

    def test_create_material_with_metadata(self):
        """Create MaterialReference with metadata."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(
            type="jira_url",
            url="https://company.atlassian.net/browse/ABC-123",
            metadata={"issue_key": "ABC-123"},
        )

        assert material.metadata == {"issue_key": "ABC-123"}

    def test_invalid_url_format(self):
        """IM-11: Invalid URL format raises ValidationError."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        with pytest.raises(ValidationError) as exc_info:
            MaterialReference(type="confluence_url", url="not-a-valid-url")

        assert "must start with http://" in str(exc_info.value)

    def test_is_confluence(self):
        """Test is_confluence helper method."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(type="confluence_url", url="https://example.com")
        assert material.is_confluence() is True
        assert material.is_jira() is False

    def test_is_jira(self):
        """Test is_jira helper method."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(type="jira_url", url="https://example.com")
        assert material.is_jira() is True
        assert material.is_confluence() is False


class TestQAPlanIntent:
    """Tests for QAPlanIntent model."""

    def test_create_valid_create_intent(self):
        """IM-02: Create valid QAPlanIntent with CREATE type."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com/page"),
            ],
            focus_areas=["performance", "security"],
        )

        assert intent.intent_type == "CREATE_QA_PLAN"
        assert intent.is_valid_intent() is True
        assert intent.is_create_intent() is True
        assert len(intent.materials) == 1

    def test_create_reject_intent_with_reason(self):
        """Create REJECT intent with required reason."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent = QAPlanIntent(
            intent_type="REJECT",
            reject_reason="Request is out of scope for QA plan generation.",
        )

        assert intent.intent_type == "REJECT"
        assert intent.is_valid_intent() is False
        assert intent.reject_reason is not None

    def test_reject_intent_without_reason_fails(self):
        """IM-12: REJECT intent without reject_reason raises ValidationError."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        with pytest.raises(ValidationError) as exc_info:
            QAPlanIntent(intent_type="REJECT")

        assert "reject_reason is required" in str(exc_info.value)

    def test_invalid_intent_type(self):
        """IM-13: Invalid intent_type raises ValidationError."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        with pytest.raises(ValidationError):
            QAPlanIntent(intent_type="INVALID_TYPE")

    def test_get_materials_by_type(self):
        """IM-04: Filter materials by type."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com/page1"),
                MaterialReference(type="jira_url", url="https://jira.example.com/ABC-123"),
                MaterialReference(type="confluence_url", url="https://wiki.example.com/page2"),
            ],
        )

        confluence_materials = intent.get_materials_by_type("confluence_url")
        assert len(confluence_materials) == 2

        jira_materials = intent.get_materials_by_type("jira_url")
        assert len(jira_materials) == 1

    def test_empty_materials_list(self):
        """IM-21: Intent with no materials."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent = QAPlanIntent(intent_type="CREATE_QA_PLAN")

        assert intent.has_materials() is False
        assert intent.material_count == 0

    def test_material_type_counts(self):
        """IM-23: Count materials by type."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com/1"),
                MaterialReference(type="confluence_url", url="https://wiki.example.com/2"),
                MaterialReference(type="jira_url", url="https://jira.example.com/ABC-1"),
                MaterialReference(type="github_pr", url="https://github.com/org/repo/pull/1"),
            ],
        )

        counts = intent.material_type_counts
        assert counts["confluence_url"] == 2
        assert counts["jira_url"] == 1
        assert counts["github_pr"] == 1

    def test_intent_serialization(self):
        """IM-05: Serialize intent to JSON."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com"),
            ],
            focus_areas=["security"],
        )

        json_str = intent.model_dump_json()
        assert "CREATE_QA_PLAN" in json_str
        assert "confluence_url" in json_str

    def test_intent_deserialization(self):
        """IM-06: Deserialize from JSON."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        json_data = {
            "intent_type": "EDIT_QA_PLAN",
            "materials": [
                {"type": "jira_url", "url": "https://jira.example.com/ABC-123", "metadata": {}}
            ],
            "focus_areas": [],
        }

        intent = QAPlanIntent.model_validate(json_data)

        assert intent.intent_type == "EDIT_QA_PLAN"
        assert intent.is_edit_intent() is True
        assert len(intent.materials) == 1

    def test_get_urls_by_type(self):
        """Test URL getter methods."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com"),
                MaterialReference(type="github_pr", url="https://github.com/org/repo/pull/1"),
                MaterialReference(type="figma_url", url="https://figma.com/file/abc"),
            ],
        )

        assert intent.get_confluence_urls() == ["https://wiki.example.com"]
        assert intent.get_github_urls() == ["https://github.com/org/repo/pull/1"]
        assert intent.get_figma_urls() == ["https://figma.com/file/abc"]
        assert intent.get_jira_urls() == []
```

---

## 📦 Skeleton Implementation

### tools/url_validation_service.py (Stub)

```python
"""URL Validation Service - Stub Implementation"""

import re
from fnmatch import fnmatch
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field

MaterialType = Literal["confluence_url", "jira_url", "github_pr", "figma_url", "external_url"]


class URLValidationResult(BaseModel):
    url: str
    is_valid: bool
    domain: str | None = None
    material_type: MaterialType | None = None
    rejection_reason: str | None = None


def extract_domain(url: str) -> str | None:
    raise NotImplementedError("TODO: Implement extract_domain")


def match_domain_pattern(domain: str, pattern: str) -> bool:
    raise NotImplementedError("TODO: Implement match_domain_pattern")


def is_domain_whitelisted(domain: str, whitelist: tuple[str, ...]) -> bool:
    raise NotImplementedError("TODO: Implement is_domain_whitelisted")


def categorize_url_by_domain(url: str) -> MaterialType:
    raise NotImplementedError("TODO: Implement categorize_url_by_domain")


def extract_urls_from_text(text: str) -> list[str]:
    raise NotImplementedError("TODO: Implement extract_urls_from_text")


def validate_url(url: str, whitelist: tuple[str, ...]) -> URLValidationResult:
    raise NotImplementedError("TODO: Implement validate_url")


def validate_urls(urls: list[str], whitelist: tuple[str, ...]) -> list[URLValidationResult]:
    raise NotImplementedError("TODO: Implement validate_urls")
```

### models/intent.py (Stub)

```python
"""Intent Classification Models - Stub Implementation"""

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator

MaterialType = Literal["confluence_url", "jira_url", "github_pr", "figma_url", "external_url"]
IntentType = Literal["CREATE_QA_PLAN", "EDIT_QA_PLAN", "UPDATE_TO_CONFLUENCE", "REJECT"]


class MaterialReference(BaseModel):
    type: MaterialType
    url: str
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator('url')
    @classmethod
    def validate_url_format(cls, v: str) -> str:
        raise NotImplementedError("TODO: Implement URL validation")


class QAPlanIntent(BaseModel):
    intent_type: IntentType
    materials: list[MaterialReference] = Field(default_factory=list)
    special_instructions: str | None = None
    focus_areas: list[str] = Field(default_factory=list)
    reject_reason: str | None = None

    def is_valid_intent(self) -> bool:
        raise NotImplementedError("TODO: Implement is_valid_intent")

    def has_materials(self) -> bool:
        raise NotImplementedError("TODO: Implement has_materials")
```

---

## ✅ Implementation Checklist

### Stage 1.1: URL Validation Service

- [x] Create `tools/url_validation_service.py`
- [x] Implement `extract_domain()` pure function
- [x] Implement `match_domain_pattern()` pure function
- [x] Implement `is_domain_whitelisted()` pure function
- [x] Implement `categorize_url_by_domain()` pure function
- [x] Implement `extract_urls_from_text()` with regex
- [x] Implement `extract_metadata()` and helper functions (Review Feedback)
- [x] Implement `_extract_confluence_metadata()`
- [x] Implement `_extract_jira_metadata()`
- [x] Implement `_extract_github_pr_metadata()`
- [x] Implement `_extract_figma_metadata()`
- [x] Implement `validate_url()` with whitelist check and metadata extraction
- [x] Implement `validate_urls()` batch validation
- [x] Implement service functions with config loading
- [x] Create `tests/test_url_validation_service.py`
- [x] Add metadata extraction tests (UM-01 through UM-08)
- [x] Run tests and verify all pass (44/44 tests)

### Stage 1.2: Intent Classification Models

- [x] Create `models/intent.py`
- [x] Implement `MaterialReference` Pydantic model
- [x] Implement `QAPlanIntent` Pydantic model
- [x] Add field validators (URL format, reject_reason)
- [x] Add helper methods (is_valid_intent, get_materials_by_type, etc.)
- [x] Create `tests/test_intent_models.py`
- [x] Run tests and verify all pass (26/26 tests)

### Documentation

- [x] Update `models/__init__.py` exports
- [x] Update `tools/__init__.py` exports
- [x] Add docstrings to all public functions

### Debug & Testing Sandbox (Review Feedback)

- [x] Create `debug_playground_url_validation.py`
- [x] Add real-world URL extraction examples
- [x] Add "messy" copy-paste test cases (mixed markdown, whitespace, rich text)
- [x] Document manual testing patterns

---

## 🎮 Debug Playground Specification

### Purpose

The `debug_playground_url_validation.py` script provides a sandbox for:
1. Manually testing regex extraction against real-world "messy" user inputs
2. Quick iteration on regex patterns without running full test suite
3. Validating edge cases discovered during manual QA

### debug_playground_url_validation.py

```python
"""
Debug Playground for URL Validation Service.

Interactive testing sandbox for:
- URL extraction from messy user copy-pastes
- Whitelist validation testing
- Metadata extraction verification

Usage:
    python -m qa_plan_service.debug_playground_url_validation
"""

from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
    extract_urls_from_text,
    validate_url,
    extract_metadata,
    categorize_url_by_domain,
)


def demo_extract_urls_messy_input():
    """
    Test URL extraction with messy, real-world user inputs.

    Covers:
    - Mixed markdown formatting
    - Weird whitespace characters
    - Rich text artifacts
    - URLs embedded in sentences
    """
    test_cases = [
        # Standard markdown links
        "Check [this page](https://company.atlassian.net/wiki/spaces/QA/pages/123)",

        # Multiple URLs with line breaks
        """URLs to review:
        - https://jira.atlassian.net/browse/TEAM-456
        - https://github.com/org/repo/pull/99
        """,

        # URLs with trailing punctuation (common in emails)
        "Please see https://figma.com/file/abc123. Thanks!",

        # URLs embedded in parentheses
        "Reference (see https://docs.example.com/api for details).",

        # Rich text artifacts (copy from Slack/Teams)
        "From @john: check\u00a0https://company.atlassian.net/wiki/spaces/DEV/pages/789\u00a0asap",

        # URL with query params and fragments
        "https://figma.com/design/xyz/MyDesign?node-id=10:20&mode=design#comment-12345",
    ]

    print("=" * 60)
    print("URL EXTRACTION TEST CASES")
    print("=" * 60)

    for i, text in enumerate(test_cases, 1):
        urls = extract_urls_from_text(text)
        print(f"\n[Test {i}] Input (first 60 chars): {text[:60]}...")
        print(f"  Extracted URLs: {urls}")


def demo_metadata_extraction():
    """
    Test metadata extraction from various URL types.
    """
    test_urls = [
        ("https://company.atlassian.net/wiki/spaces/QA/pages/12345/My-Page", "confluence_url"),
        ("https://jira.company.net/browse/PROJ-999", "jira_url"),
        ("https://github.com/tensorflow/tensorflow/pull/60123", "github_pr"),
        ("https://www.figma.com/file/aBcDeF123/Design?node-id=1:5", "figma_url"),
        ("https://docs.python.org/3/library/re.html", "external_url"),
    ]

    print("\n" + "=" * 60)
    print("METADATA EXTRACTION TEST")
    print("=" * 60)

    for url, material_type in test_urls:
        metadata = extract_metadata(url, material_type)
        print(f"\n[{material_type}] {url[:50]}...")
        print(f"  Metadata: {metadata}")


def demo_validation_pipeline():
    """
    Test full validation pipeline with sample whitelist.
    """
    whitelist = (
        "*.atlassian.net",
        "github.com",
        "*.figma.com",
        "figma.com",
    )

    test_urls = [
        "https://company.atlassian.net/wiki/spaces/QA/pages/111",
        "https://github.com/org/repo/pull/42",
        "https://figma.com/file/abc123/Design",
        "https://evil-site.com/malicious",
        "not-a-url",
    ]

    print("\n" + "=" * 60)
    print("VALIDATION PIPELINE TEST")
    print(f"Whitelist: {whitelist}")
    print("=" * 60)

    for url in test_urls:
        result = validate_url(url, whitelist)
        status = "✓ VALID" if result.is_valid else "✗ BLOCKED"
        print(f"\n{status}: {url[:50]}")
        if result.is_valid:
            print(f"  Type: {result.material_type}")
            print(f"  Metadata: {result.metadata}")
        else:
            print(f"  Reason: {result.rejection_reason}")


if __name__ == "__main__":
    demo_extract_urls_messy_input()
    demo_metadata_extraction()
    demo_validation_pipeline()

    print("\n" + "=" * 60)
    print("Interactive mode: Paste URLs or text below to test")
    print("Type 'quit' to exit")
    print("=" * 60)

    whitelist = ("*.atlassian.net", "github.com", "figma.com")

    while True:
        try:
            user_input = input("\n> ").strip()
            if user_input.lower() == "quit":
                break

            urls = extract_urls_from_text(user_input)
            if not urls:
                print("No URLs found in input.")
                continue

            for url in urls:
                result = validate_url(url, whitelist)
                print(f"\n  URL: {url}")
                print(f"  Valid: {result.is_valid}")
                print(f"  Type: {result.material_type}")
                print(f"  Metadata: {result.metadata}")
                if not result.is_valid:
                    print(f"  Rejection: {result.rejection_reason}")
        except EOFError:
            break
        except KeyboardInterrupt:
            break

    print("\nGoodbye!")
```

## 📝 Changelog

| Date       | Version | Changes                                                      |
| ---------- | ------- | ------------------------------------------------------------ |
| 2026-01-23 | 1.4     | Added Input Length Limit to prevent memory issues (Review Feedback) |
| 2026-01-23 | 1.3     | Addressed logic duplication (Review Feedback): URLValidationConfig delegates to pure functions |
| 2026-01-23 | 1.2     | Added OpenAI Agent Resilience Pattern (retry + circuit breaker) |
| 2026-01-23 | 1.1     | Added metadata extraction (Review Feedback), debug playground |
| 2026-01-23 | 1.0     | Initial TDD design for Stage 1.1 & 1.2                       |

---

## 🏛️ Architectural Note: Domain Validation Single Source of Truth

### Review Feedback Source

From **1_1_1_2_REVIEW_RESULTS.md** (Section 1: Logic & Maintainability, Refactor Recommendation #2):

> `URLValidationConfig` in Stage 0.2 already implements `is_domain_allowed`. Stage 1.1 re-implements this as `is_domain_whitelisted`.
> *Suggestion*: Keep the pure function in Stage 1.1 as the "source of truth" and have the Config class potentially delegate to it.

### Resolution: Delegation Pattern

The **pure functions** in `url_validation_service.py` are designated as the **Single Source of Truth** for domain matching logic. The `URLValidationConfig` dataclass delegates to these functions rather than duplicating the implementation.

#### Before (Duplicated Logic)

```python
# config/qa_plan_config.py (Stage 0.2) - OLD
def _match_domain_pattern(domain: str, pattern: str) -> bool:
    return fnmatch(domain.lower(), pattern.lower())

@dataclass(frozen=True)
class URLValidationConfig:
    whitelist: tuple[str, ...]

    def is_domain_allowed(self, domain: str) -> bool:
        return any(
            _match_domain_pattern(domain, pattern)
            for pattern in self.whitelist
        )
```

```python
# tools/url_validation_service.py (Stage 1.1) - OLD
def match_domain_pattern(domain: str, pattern: str) -> bool:
    return fnmatch(domain.lower(), pattern.lower())

def is_domain_whitelisted(domain: str, whitelist: tuple[str, ...]) -> bool:
    return any(match_domain_pattern(domain, pattern) for pattern in whitelist)
```

#### After (Delegation to Pure Function)

```python
# config/qa_plan_config.py (Stage 0.2) - UPDATED
from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
    is_domain_whitelisted,
)

@dataclass(frozen=True)
class URLValidationConfig:
    """URL validation configuration for SSRF prevention."""
    whitelist: tuple[str, ...]

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'URLValidationConfig':
        """Load from config/qa_plan_service.yaml."""
        # ... existing implementation ...

    def is_domain_allowed(self, domain: str) -> bool:
        """
        Check if domain matches any pattern in whitelist.

        Delegates to pure function is_domain_whitelisted() for DRY principle.
        The pure function is the canonical implementation (Stage 1.1).

        Args:
            domain: Domain to check (e.g., "strategyagile.atlassian.net")

        Returns:
            True if domain matches whitelist pattern, False otherwise
        """
        return is_domain_whitelisted(domain, self.whitelist)
```

### Benefits of This Approach

| Aspect | Benefit |
|--------|---------|
| **DRY Principle** | Single implementation for domain matching logic |
| **Testability** | Pure function can be tested in isolation without config loading |
| **Backward Compatibility** | `config.is_domain_allowed(domain)` continues to work |
| **Dependency Direction** | Config depends on tools, not vice versa (correct for layering) |
| **Immutability** | Pure function takes `tuple[str, ...]` explicitly, ensuring no mutation |

### Implementation Checklist Update

- [x] Update `config/qa_plan_config.py`:
  - [x] Remove `_match_domain_pattern()` helper function
  - [x] Import `is_domain_whitelisted` from `tools.url_validation_service` (deferred import)
  - [x] Update `URLValidationConfig.is_domain_allowed()` to delegate
- [x] Verify existing tests pass (no API change) — 30/30 config tests + 44/44 URL validation tests ✓
- [ ] Update Stage 0.2 implementation summary if needed

---

## 📏 Input Length Limit: Preventing Memory Issues

### Review Feedback Source

From **1_3_REVIEW_RESULTS.md** (Section 2: Risk Report - Memory Usage):

> **Memory Usage**: The `extract_urls_tool` loads the full user text into memory. For standard user prompts, this is negligible. If users paste massive logs (e.g., > 1MB), this could spike memory.
> *Mitigation*: Ensure `extract_urls_from_text` has a reasonable input length limit or operates on chunks if extremely large inputs are expected.

### Solution: Configurable Input Length Limits

Add input length validation at the entry point to prevent memory issues from extremely large user inputs.

#### 1. Configuration: InputLimitsConfig

```python
# config/qa_plan_config.py

@dataclass(frozen=True)
class InputLimitsConfig:
    """
    Input size limits for memory protection.
    
    Attributes:
        max_user_input_bytes: Maximum user input size in bytes (default: 100KB)
        max_url_count: Maximum URLs to extract per request (default: 50)
    """
    max_user_input_bytes: int
    max_url_count: int
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'InputLimitsConfig':
        """Load from config/qa_plan_service.yaml."""
        limits = _get_qa_plan_section(config_service, "input_limits")
        
        return cls(
            max_user_input_bytes=limits.get("max_user_input_bytes", 100 * 1024),  # 100KB
            max_url_count=limits.get("max_url_count", 50),
        )
    
    @property
    def max_user_input_kb(self) -> float:
        """Maximum input size in kilobytes."""
        return self.max_user_input_bytes / 1024
```

#### 2. Custom Exception: InputTooLargeError

```python
# tools/url_validation_service.py

class InputTooLargeError(ValueError):
    """
    Raised when user input exceeds maximum allowed size.
    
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
```

#### 3. Updated Function: extract_urls_from_text_safe

```python
# tools/url_validation_service.py

# Default limits (can be overridden via config)
DEFAULT_MAX_INPUT_BYTES = 100 * 1024  # 100KB
DEFAULT_MAX_URL_COUNT = 50


def validate_input_size(
    text: str,
    max_bytes: int = DEFAULT_MAX_INPUT_BYTES,
) -> None:
    """
    Validate input text size.
    
    Args:
        text: Input text to validate
        max_bytes: Maximum allowed size in bytes
        
    Raises:
        InputTooLargeError: If input exceeds maximum size
    """
    input_size = len(text.encode('utf-8'))
    if input_size > max_bytes:
        raise InputTooLargeError(input_size, max_bytes)


def extract_urls_from_text_safe(
    text: str,
    max_bytes: int = DEFAULT_MAX_INPUT_BYTES,
    max_urls: int = DEFAULT_MAX_URL_COUNT,
) -> list[str]:
    """
    Extract URLs from text with size and count limits.
    
    Safe version of extract_urls_from_text that enforces limits.
    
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


def extract_and_validate_urls_safe(
    text: str,
    max_bytes: int = DEFAULT_MAX_INPUT_BYTES,
    max_urls: int = DEFAULT_MAX_URL_COUNT,
) -> list[URLValidationResult]:
    """
    Extract and validate URLs with size limits.
    
    Safe version of extract_and_validate_urls with input validation.
    
    Args:
        text: User input text
        max_bytes: Maximum input size
        max_urls: Maximum URLs to process
    
    Returns:
        List of URLValidationResult (limited to max_urls)
        
    Raises:
        InputTooLargeError: If input exceeds size limit
    """
    config = get_url_validation_config()
    urls = extract_urls_from_text_safe(text, max_bytes, max_urls)
    return validate_urls(urls, config.whitelist)
```

#### 4. Update YAML Configuration

```yaml
# config/qa_plan_service.yaml

qa_plan:
  # ...existing config...
  
  input_limits:
    # Maximum user input size in bytes (default: 100KB)
    # Prevents memory spikes from massive log pastes
    max_user_input_bytes: 102400  # 100 * 1024
    
    # Maximum URLs to extract/validate per request
    # Prevents excessive processing time
    max_url_count: 50
```

#### 5. Test Cases

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| IL-01 | `test_input_within_limit` | Input under 100KB | URLs extracted normally |
| IL-02 | `test_input_exceeds_limit` | Input over 100KB | `InputTooLargeError` raised |
| IL-03 | `test_url_count_limit` | Text with 100 URLs | Returns only first 50 |
| IL-04 | `test_custom_limits` | Override default limits | Custom limits applied |
| IL-05 | `test_unicode_size_calculation` | Text with unicode chars | Size calculated in bytes |

```python
# tests/test_url_validation_service.py

class TestInputLimits:
    """Tests for input size limits."""
    
    def test_input_within_limit(self):
        """IL-01: Input under limit extracted normally."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text_safe,
        )
        
        text = "Check https://example.com for details."
        result = extract_urls_from_text_safe(text)
        
        assert result == ["https://example.com"]
    
    def test_input_exceeds_limit(self):
        """IL-02: Large input raises InputTooLargeError."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text_safe,
            InputTooLargeError,
        )
        
        # Create 200KB of text
        large_text = "x" * (200 * 1024)
        
        with pytest.raises(InputTooLargeError) as exc_info:
            extract_urls_from_text_safe(large_text)
        
        assert exc_info.value.input_size == 200 * 1024
        assert exc_info.value.max_size == 100 * 1024
    
    def test_url_count_limit(self):
        """IL-03: URL count limited to max_urls."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text_safe,
        )
        
        # Generate 100 unique URLs
        urls = [f"https://example.com/{i}" for i in range(100)]
        text = " ".join(urls)
        
        result = extract_urls_from_text_safe(text, max_urls=50)
        
        assert len(result) == 50
        assert result[0] == "https://example.com/0"
    
    def test_custom_limits(self):
        """IL-04: Custom limits override defaults."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text_safe,
            InputTooLargeError,
        )
        
        # 10KB text should pass default but fail with 5KB limit
        text = "https://example.com " + "x" * (10 * 1024)
        
        # Default limit (100KB) - should pass
        result = extract_urls_from_text_safe(text)
        assert len(result) == 1
        
        # Custom limit (5KB) - should fail
        with pytest.raises(InputTooLargeError):
            extract_urls_from_text_safe(text, max_bytes=5 * 1024)
    
    def test_unicode_size_calculation(self):
        """IL-05: Size calculated correctly for unicode text."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_input_size,
            InputTooLargeError,
        )
        
        # Chinese characters: 3 bytes each in UTF-8
        unicode_text = "中" * 10000  # ~30KB in UTF-8
        
        # Should pass 50KB limit
        validate_input_size(unicode_text, max_bytes=50 * 1024)  # No error
        
        # Should fail 20KB limit
        with pytest.raises(InputTooLargeError):
            validate_input_size(unicode_text, max_bytes=20 * 1024)
```

#### 6. Implementation Checklist

- [x] Add `InputLimitsConfig` to `config/qa_plan_config.py`
- [x] Add `input_limits` section to `config/qa_plan_service.yaml`
- [x] Add `InputTooLargeError` to `tools/url_validation_service.py`
- [x] Add `validate_input_size()` function
- [x] Add `extract_urls_from_text_safe()` function
- [x] Add `extract_and_validate_urls_safe()` function
- [x] Update exports in `tools/__init__.py`
- [x] Add tests IL-01 through IL-05 (8 tests total)
- [ ] Update Intent Agent to use safe functions (future: Stage 1.3)

---

## 🛡️ Resilience Pattern: Retry & Circuit Breaker for OpenAI Agent Calls

### Review Feedback Source

From **1_3_REVIEW_RESULTS.md** (Section 2: Risk Report):

> **External Dependency**: The service relies on OpenAI API availability.
> *Mitigation*: Ensure the `QA_SERVICE` has a retry mechanism or circuit breaker, handled either by the SDK or a wrapping service.

### Answer: Is Retry/Circuit Breaker Required for All OpenAI Agent Calls?

**YES, RECOMMENDED** - The OpenAI Agents SDK does **not** provide built-in retry or circuit breaker mechanisms. The SDK's `Runner.run()` and `Runner.run_streamed()` make raw HTTP calls to OpenAI APIs. To ensure fault tolerance, you must wrap agent calls with the existing resilience utilities.

### Existing Utilities Available

The project already has comprehensive resilience utilities implemented:

| Module | Key Exports | Purpose |
|--------|-------------|---------|
| `qm_app/utils/retry.py` | `api_retry`, `default_retry`, `with_retry()` | Exponential backoff retry with jitter |
| `qm_app/utils/circuit_breaker.py` | `openai_breaker`, `async_circuit_breaker`, `with_resilience` | Fail-fast when OpenAI is unavailable |

### Pre-Configured OpenAI Circuit Breaker

A dedicated `openai_breaker` is already defined in `circuit_breaker.py`:

```python
# From: qm_app/utils/circuit_breaker.py

# OpenAI API circuit breaker
# Opens after 5 failures, resets after 30 seconds
# OpenAI API is expensive, so fail faster to save costs
openai_breaker = create_circuit_breaker(
    name="openai_api",
    fail_max=5,
    reset_timeout=30,
)
```

### Implementation Pattern: Wrapping Agent Calls

Since the SDK's `Runner.run()` is an async function, wrap it at the **orchestration layer** (not inside the agent):

```python
# agents/intent_agent.py (Enhanced with Resilience)

from qm_app.utils.retry import api_retry, async_circuit_breaker, openai_breaker


# Option 1: Combined decorator (RECOMMENDED)
@async_circuit_breaker(openai_breaker)
@api_retry
async def classify_intent(
    user_message: str,
    intent_config: IntentConfig,
    url_validation_config: URLValidationConfig,
    session: SQLAlchemySession | None = None,
) -> QAPlanIntent:
    """
    Classify user intent and extract materials.
    
    Resilience:
        - Retries up to 5 times with exponential backoff (0.5s - 60s)
        - Circuit breaker opens after 5 consecutive failures
        - Fails fast when circuit is open (saves cost, improves UX)
    """
    agent = create_intent_agent(intent_config, url_validation_config)
    
    result = await Runner.run(
        agent,
        user_message,
        session=session,
    )
    
    return result.final_output


# Option 2: Using with_resilience helper (Alternative)
from qm_app.utils.retry import with_resilience, api_retry, openai_breaker

classify_intent_resilient = with_resilience(
    circuit_breaker=openai_breaker,
    retry_decorator=api_retry,
)(classify_intent_base)
```

### Handling Circuit Breaker Open State

When the circuit is open, calls raise `CircuitBreakerOpenError`. Handle this gracefully in the orchestrator:

```python
# orchestration/qa_plan_orchestrator.py

from qm_app.utils.circuit_breaker import CircuitBreakerOpenError

async def process_qa_plan_request(user_message: str, session: SQLAlchemySession):
    """Process QA plan request with resilience handling."""
    try:
        intent = await classify_intent(user_message, config, url_config, session)
        return {"success": True, "intent": intent}
        
    except CircuitBreakerOpenError as e:
        # Fail-fast: OpenAI service is currently unavailable
        return {
            "success": False,
            "error": "service_unavailable",
            "message": f"QA Plan service is temporarily unavailable. Please try again in 30 seconds.",
            "retry_after": 30,
        }
        
    except Exception as e:
        # Other errors (validation errors, etc.)
        return {
            "success": False,
            "error": "processing_error",
            "message": str(e),
        }
```

### Streaming with Resilience

For `classify_intent_streamed()`, the pattern is slightly different since it's a generator:

```python
from qm_app.utils.retry import api_retry, async_circuit_breaker, openai_breaker


async def classify_intent_streamed(
    user_message: str,
    intent_config: IntentConfig,
    url_validation_config: URLValidationConfig,
    session: SQLAlchemySession | None = None,
):
    """
    Classify user intent with streaming events.
    
    Note: Resilience decorators cannot be directly applied to generators.
    The resilience pattern is applied to the underlying Runner call.
    """
    agent = create_intent_agent(intent_config, url_validation_config)
    
    # Wrap the initialization with resilience
    result = await _create_stream_with_resilience(agent, user_message, session)
    
    async for event in result.stream_events():
        yield event
    
    return result.final_output


@async_circuit_breaker(openai_breaker)
@api_retry
async def _create_stream_with_resilience(
    agent: Agent,
    user_message: str,
    session: SQLAlchemySession | None,
):
    """Create stream runner with resilience."""
    return Runner.run_streamed(agent, user_message, session=session)
```

### Decision Matrix: When to Apply Resilience

| Agent/Function | Apply Resilience? | Reason |
|----------------|-------------------|--------|
| `classify_intent()` | ✅ **YES** | Entry point, all API calls pass through |
| `classify_intent_streamed()` | ✅ **YES** | Production-facing, user-visible latency |
| `extract_urls_tool()` | ❌ No | Pure function, no external calls |
| `validate_url_tool()` | ❌ No | Pure function, no external calls |
| Future: `generate_qa_plan()` | ✅ **YES** | Longest-running agent, most API calls |
| Future: `publish_to_confluence()` | ⚠️ Separate | Use `external_api_breaker`, different service |

### Testing Resilience Behavior

Add integration tests to verify resilience behavior:

```python
# tests/test_intent_agent_resilience.py

import pytest
from unittest.mock import AsyncMock, patch
from httpx import HTTPStatusError

from qm_app.utils.circuit_breaker import (
    CircuitBreakerOpenError,
    openai_breaker,
    reset_breaker,
)


class TestIntentAgentResilience:
    """Tests for intent agent resilience (retry + circuit breaker)."""

    def setup_method(self):
        """Reset circuit breaker before each test."""
        reset_breaker(openai_breaker)

    @pytest.mark.asyncio
    async def test_retry_on_transient_failure(self, intent_config, url_validation_config):
        """Agent retries on 503 Service Unavailable."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        # Simulate 2 failures then success
        call_count = 0
        
        async def mock_run(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise HTTPStatusError("Service Unavailable", request=None, response=MagicMock(status_code=503))
            return MagicMock(final_output=MagicMock(intent_type="CREATE_QA_PLAN"))

        with patch("agents.Runner.run", side_effect=mock_run):
            result = await classify_intent("Create QA plan", intent_config, url_validation_config)
        
        assert call_count == 3  # 2 retries + 1 success
        assert result.intent_type == "CREATE_QA_PLAN"

    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_after_failures(self, intent_config, url_validation_config):
        """Circuit breaker opens after 5 consecutive failures."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        async def mock_run_always_fail(*args, **kwargs):
            raise Exception("OpenAI API Error")

        with patch("agents.Runner.run", side_effect=mock_run_always_fail):
            # Trigger 5 failures (considering retries, this will exhaust the breaker)
            for _ in range(5):
                try:
                    await classify_intent("Create QA plan", intent_config, url_validation_config)
                except Exception:
                    pass
            
            # Next call should fail fast with CircuitBreakerOpenError
            with pytest.raises(CircuitBreakerOpenError):
                await classify_intent("Create QA plan", intent_config, url_validation_config)

    @pytest.mark.asyncio
    async def test_circuit_breaker_error_message(self, intent_config, url_validation_config):
        """CircuitBreakerOpenError provides helpful message."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        # Force circuit open
        openai_breaker.open()  # Manually open for test

        with pytest.raises(CircuitBreakerOpenError) as exc_info:
            await classify_intent("Create QA plan", intent_config, url_validation_config)

        assert "openai_api" in str(exc_info.value)
        assert "unavailable" in str(exc_info.value).lower()
```

### Health Monitoring Integration

Use the existing health check utilities for monitoring:

```python
# api/health.py (Django view example)

from qm_app.utils.circuit_breaker import (
    circuit_breaker_health_check,
    get_breaker_status,
    openai_breaker,
)


async def circuit_health_endpoint(request):
    """
    Endpoint: GET /api/health/circuits
    
    Returns health status of all circuit breakers.
    """
    return JsonResponse(circuit_breaker_health_check())


async def openai_health_endpoint(request):
    """
    Endpoint: GET /api/health/openai
    
    Returns OpenAI-specific circuit breaker status.
    """
    status = get_breaker_status(openai_breaker)
    return JsonResponse({
        "service": "openai",
        "status": "healthy" if status["is_healthy"] else "degraded",
        "details": status,
    })
```

### Summary

| Question | Answer |
|----------|--------|
| Is retry/circuit breaker required for all OpenAI agent calls? | **YES, strongly recommended** |
| Which decorator to use? | `@async_circuit_breaker(openai_breaker)` + `@api_retry` (outer to inner) |
| Are the utilities already implemented? | **YES** - `qm_app/utils/retry.py` and `qm_app/utils/circuit_breaker.py` |
| Pre-configured breaker available? | **YES** - `openai_breaker` with fail_max=5, reset_timeout=30s |
| Apply to streaming functions? | **YES** - Wrap the initialization, not the generator itself |
