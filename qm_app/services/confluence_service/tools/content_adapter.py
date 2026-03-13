"""
Confluence Content Adapter - Makes Confluence content chunkable.

This adapter implements the ChunkableContent protocol to make Confluence
page content compatible with TextContentChunker.

Design Reference: CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md - Section 3.4
"""

from typing import List
from dataclasses import dataclass

from qm_app.services.shared.text_chunker import ContentSection
from qm_app.services.confluence_service.models.extracted_content_models import (
    ExtractedPageContent,
)


@dataclass
class ChunkableConfluenceContent:
    """
    Adapter to make Confluence page content chunkable.

    Implements ChunkableContent protocol for use with TextContentChunker.

    Attributes:
        page_id: Confluence page ID
        page_title: Page title
        page_url: Full page URL
        space_key: Confluence space key
        extracted: ExtractedPageContent from Confluence service
    """
    page_id: str
    page_title: str
    page_url: str
    space_key: str
    extracted: ExtractedPageContent

    def get_header(self) -> str:
        """Return page header for context."""
        return (
            f"# Confluence Page: {self.page_title}\n"
            f"URL: {self.page_url}\n"
            f"Space: {self.space_key}\n"
            f"Page ID: {self.page_id}"
        )

    def get_sections(self) -> List[ContentSection]:
        """
        Divide content into logical sections.

        Sections are ordered by priority:
        - Main text content (priority 0, highest)
        - Tables (priority 1)
        - URLs (priority 2, lowest)
        """
        sections: List[ContentSection] = []

        # Main text content (highest priority)
        if self.extracted.plain_text:
            sections.append(
                ContentSection(
                    name="content",
                    content=f"## Content\n\n{self.extracted.plain_text}",
                    priority=0,
                    splittable=True,
                )
            )

        # Tables (medium priority, not splittable)
        for i, table in enumerate(self.extracted.tables):
            table_content = _format_table_section(table, i + 1)
            sections.append(
                ContentSection(
                    name=f"table:{i + 1}",
                    content=table_content,
                    priority=1,
                    splittable=False,  # Tables should stay together
                )
            )

        # URLs (low priority, not splittable)
        if self.extracted.urls:
            url_content = _format_urls_section(self.extracted.urls)
            sections.append(
                ContentSection(
                    name="urls",
                    content=url_content,
                    priority=2,
                    splittable=False,
                )
            )

        return sections

    def get_identifier(self) -> str:
        """Return page URL for continuation references."""
        return self.page_url or self.page_id


# =============================================================================
# Pure Helper Functions
# =============================================================================


def _format_table_section(table, index: int) -> str:
    """
    Format a table as a section string.

    Pure function - no side effects.

    Args:
        table: ExtractedTable object
        index: 1-based table index

    Returns:
        Formatted table section string
    """
    return f"## Table {index}\n{table.raw_json}"


def _format_urls_section(urls) -> str:
    """
    Format URLs as a section string.

    Pure function - no side effects.

    Args:
        urls: List of ExtractedUrl objects

    Returns:
        Formatted URLs section string
    """
    url_lines = [
        f"- [{url.text}]({url.url}) ({url.url_type})"
        for url in urls
    ]
    return "## Links\n" + "\n".join(url_lines)


__all__ = [
    "ChunkableConfluenceContent",
]
