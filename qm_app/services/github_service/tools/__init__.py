"""
GitHub Service Tools.

OpenAI Agent SDK function tools for interacting with GitHub.

This module exports:
- fetch_multiple_prs_tool: Fetch details for multiple GitHub Pull Requests

And their output models:
- GitHubPRItem
- BatchPRResult
"""

from qm_app.services.github_service.tools.models import (
    GitHubPRItem,
    BatchPRResult,
)

from qm_app.services.github_service.tools.fetch_prs_tool import (
    fetch_multiple_prs,
    fetch_multiple_prs_tool,
)


__all__ = [
    # Tools
    "fetch_multiple_prs",
    "fetch_multiple_prs_tool",
    # Models
    "GitHubPRItem",
    "BatchPRResult",
]
