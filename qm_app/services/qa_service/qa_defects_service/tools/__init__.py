"""
QA Defects Service - Standard Tools Package

Function tools that wrap existing services for the OpenAI Agents SDK.

Design Reference: docs/2_DESIGN_TOOLS.md
"""

# Jira Tools - migrated to jira_service/tools/
from qm_app.services.jira_service.tools import (
    fetch_issue_keys_by_jql,
    batch_extract_jira_content,
    extract_issue_key_from_jira_url,
)
from agents import function_tool

# Wrap raw functions with @function_tool decorator for agent SDK
fetch_issue_keys_by_jql_tool = function_tool(fetch_issue_keys_by_jql)
batch_extract_jira_content_tool = function_tool(batch_extract_jira_content)
extract_issue_key_from_jira_url_tool = function_tool(extract_issue_key_from_jira_url)

# GitHub Tools - migrated to github_service/tools/
from qm_app.services.github_service.tools import (
    fetch_multiple_prs_tool,  # Already wrapped with @function_tool
)

__all__ = [
    # Jira Tools
    "fetch_issue_keys_by_jql_tool",
    "batch_extract_jira_content_tool",
    # GitHub Tools
    "fetch_multiple_prs_tool",
    # Utility Tools
    "extract_issue_key_from_jira_url_tool",
]
