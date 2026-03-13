"""
GitHub PR Content Adapter - Makes GitHub PR data chunkable.

This adapter implements the ChunkableContent protocol to make GitHub PR
data compatible with TextContentChunker, enabling code reuse with the
Confluence content chunker.

Design Reference: CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md - Phase 6
"""

from typing import List, TYPE_CHECKING
from dataclasses import dataclass

from qm_app.services.shared.text_chunker import ContentSection

if TYPE_CHECKING:
    from qm_app.services.github_service.models.models import GitHubPRData


@dataclass
class ChunkableGitHubPR:
    """
    Adapter to make GitHub PR data chunkable.

    Implements ChunkableContent protocol for use with TextContentChunker.

    Attributes:
        pr_data: The GitHubPRData object to chunk
    """
    pr_data: "GitHubPRData"

    def get_header(self) -> str:
        """Return PR header for context."""
        pr = self.pr_data
        lines = [
            f"# Pull Request: {pr.pr_title or '(No title)'}",
            f"URL: {pr.pr_url}",
            f"Author: {pr.author or 'Unknown'}",
            f"State: {pr.state or 'unknown'}",
            f"Stats: {pr.file_count} files, {len(pr.commits or [])} commits, "
            f"+{pr.additions}/-{pr.deletions}",
            "",
            "## Description",
            pr.pr_body or "(No description)",
        ]
        return "\n".join(lines)

    def get_sections(self) -> List[ContentSection]:
        """
        Divide PR content into logical sections.

        Sections are ordered by priority:
        - Files (priority 0, highest)
        - Commits (priority 1)
        """
        sections: List[ContentSection] = []

        # File changes (highest priority)
        if self.pr_data.file_details:
            for i, file_change in enumerate(self.pr_data.file_details):
                file_content = _format_file_section(file_change)
                sections.append(
                    ContentSection(
                        name=f"file:{file_change.filename}",
                        content=file_content,
                        priority=0,
                        splittable=True,
                    )
                )

        # Commits (lower priority)
        if self.pr_data.commits:
            for i, commit in enumerate(self.pr_data.commits):
                commit_content = _format_commit_section(commit)
                sections.append(
                    ContentSection(
                        name=f"commit:{commit.sha[:7] if commit.sha else i}",
                        content=commit_content,
                        priority=1,
                        splittable=True,
                    )
                )

        return sections

    def get_identifier(self) -> str:
        """Return PR URL for continuation references."""
        return self.pr_data.pr_url or "unknown-pr"


# =============================================================================
# Pure Helper Functions
# =============================================================================


def _format_file_section(file_change) -> str:
    """
    Format a file change as a section string.

    Pure function - no side effects.

    Args:
        file_change: FileChangeData object

    Returns:
        Formatted file section string
    """
    lines = [
        f"### File: {file_change.filename}",
        f"Status: {file_change.status} | +{file_change.additions}/-{file_change.deletions}",
    ]

    if file_change.patch:
        lines.append("")
        lines.append("```diff")
        lines.append(file_change.patch)
        lines.append("```")

    return "\n".join(lines)


def _format_commit_section(commit) -> str:
    """
    Format a commit as a section string.

    Pure function - no side effects.

    Args:
        commit: CommitActivityData object

    Returns:
        Formatted commit section string
    """
    lines = [
        f"### Commit: {commit.sha[:7] if commit.sha else 'unknown'}",
        f"Date: {commit.date or 'Unknown'}",
        f"Stats: {commit.files_changed} files, +{commit.additions}/-{commit.deletions}",
        "",
        commit.message or "(No message)",
    ]

    return "\n".join(lines)


__all__ = [
    "ChunkableGitHubPR",
]
