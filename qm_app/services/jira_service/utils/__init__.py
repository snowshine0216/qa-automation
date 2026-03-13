# qm_app/services/jira_service/utils/__init__.py
"""
Jira service utility functions.

This package provides:
- Label utilities for parsing and validating Jira labels
- ADF (Atlassian Document Format) parser for extracting content from rich text fields
- Timezone utilities for handling time-based queries
- Issue accessor utilities for safely accessing issue fields
- JQL validation utilities for validating user-provided JQL queries
"""

from qm_app.services.jira_service.utils.label_utils import (
    parse_labels,
    validate_single_label,
    validate_labels,
)

from qm_app.services.jira_service.utils.adf_parser import (
    # Module-level functions (preferred)
    safe_get_field,
    extract_text_from_adf,
    extract_text_flat,
    parse_adf_description,
    property_holder_to_dict,
    # Class-based parser
    ADFParser,
    ADFParseOptions,
    # Constants
    ADF_BLOCK_TYPES,
    ADF_INLINE_TYPES,
)

from qm_app.services.jira_service.utils.jql_validation import (
    validate_jql,
    validate_jql_sync,
)

__all__ = [
    # Label utilities
    'parse_labels',
    'validate_single_label',
    'validate_labels',

    # ADF parser utilities (module-level functions)
    'safe_get_field',
    'extract_text_from_adf',
    'extract_text_flat',
    'parse_adf_description',
    'property_holder_to_dict',

    # ADF parser class and options
    'ADFParser',
    'ADFParseOptions',

    # ADF constants
    'ADF_BLOCK_TYPES',
    'ADF_INLINE_TYPES',

    # JQL validation utilities
    'validate_jql',
    'validate_jql_sync',
]
