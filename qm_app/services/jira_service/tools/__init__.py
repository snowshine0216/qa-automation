"""
Jira Service Tools.

OpenAI Agent SDK function tools for interacting with Jira.

This module exports raw functions that can be:
1. Called directly in Python code
2. Wrapped with @function_tool decorator when used with OpenAI Agent SDK
3. Tested directly without needing to invoke through the agent framework

Exported Functions:
- fetch_issue_keys_by_jql: Execute JQL queries to retrieve issue keys
- batch_extract_jira_content: Extract content from multiple Jira issues
- extract_issue_key_from_jira_url: Extract issue key from Jira URL

Exported Models:
- JqlSearchResult
- JiraContentItem
- BatchJiraContentResult
- IssueKeyExtractResult

Usage:
    # Direct usage
    from qm_app.services.jira_service.tools import fetch_issue_keys_by_jql
    result = await fetch_issue_keys_by_jql("project = PROJ")

    # With Agent SDK (wrap with function_tool)
    from agents import function_tool
    from qm_app.services.jira_service.tools import fetch_issue_keys_by_jql
"""


from qm_app.services.jira_service.tools.models import (
    JqlSearchResult,
    JiraContentItem,
    BatchJiraContentResult,
    IssueKeyExtractResult,
)

from qm_app.services.jira_service.tools.jql_search_tool import (
    fetch_issue_keys_by_jql,
    fetch_issue_keys_by_jql_tool,
)

from qm_app.services.jira_service.tools.content_extract_tool import (
    batch_extract_jira_content,
    batch_extract_jira_content_tool,
)

from qm_app.services.jira_service.tools.url_extract_tool import (
    extract_issue_key_from_jira_url,
    extract_issue_key_from_jira_url_tool,
)


__all__ = [
    # Functions
    "fetch_issue_keys_by_jql",
    "batch_extract_jira_content",
    "extract_issue_key_from_jira_url",
    # Tools
    "fetch_issue_keys_by_jql_tool",
    "batch_extract_jira_content_tool",
    "extract_issue_key_from_jira_url_tool",
    # Models
    "JqlSearchResult",
    "JiraContentItem",
    "BatchJiraContentResult",
    "IssueKeyExtractResult",
]
