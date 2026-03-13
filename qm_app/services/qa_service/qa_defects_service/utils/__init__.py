"""
QA Defects Service - Utility Functions

This package contains utility functions for the QA Defects Service.
These are NOT agent tools - they are called by the orchestration layer.

Utilities:
- jql_validation: Validates user-provided JQL queries
- pr_data_chunker: Chunks GitHub PR data for LLM consumption

Design Reference: docs/3_SUBAGENT_INTENT_DESIGN.md - Section 3
"""

# Re-export from jira_service/utils for backward compatibility
from qm_app.services.jira_service.utils.jql_validation import (
    validate_jql,
    validate_jql_sync,
)

# Re-export from github_service/utils for backward compatibility
from qm_app.services.github_service.utils.pr_data_chunker import (
    PRDataChunker,
    ChunkingConfig,
    OversizedLineStrategy,
    get_pr_data_chunker,
)

__all__ = [
    "validate_jql",
    "validate_jql_sync",
    "PRDataChunker",
    "ChunkingConfig",
    "OversizedLineStrategy",
    "get_pr_data_chunker",
]
