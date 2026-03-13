"""
Content Gathering Helpers Package.

Contains pure helper functions for content gathering orchestration.
"""

from qm_app.services.qa_service.qa_plan_service.orchestration.helpers.content_gathering_helpers import (
    categorize_urls,
    filter_unvisited_urls,
    extract_high_signal_urls,
    extract_pr_urls_from_jira_result,
    extract_urls_from_confluence_result,
    merge_discovered_urls,
    format_jira_content_as_markdown,
    format_github_content_as_markdown,
    format_confluence_content_as_markdown,
    format_confluence_content_as_structured,
    render_confluence_formatted_as_markdown,
    build_raw_material_entry,
    build_design_manifest,
    render_manifest_as_markdown,
)

__all__ = [
    "categorize_urls",
    "filter_unvisited_urls",
    "extract_high_signal_urls",
    "extract_pr_urls_from_jira_result",
    "extract_urls_from_confluence_result",
    "merge_discovered_urls",
    "format_jira_content_as_markdown",
    "format_github_content_as_markdown",
    "format_confluence_content_as_markdown",
    "format_confluence_content_as_structured",
    "render_confluence_formatted_as_markdown",
    "build_raw_material_entry",
    "build_design_manifest",
    "render_manifest_as_markdown",
]
