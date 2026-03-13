"""
ADF Builder Model - Atlassian Document Format Builder

Utility class for building Atlassian Document Format (ADF) content
with a fluent interface for constructing rich formatted documents.
"""

from datetime import datetime
from typing import List, Dict, Optional, Any


class ADFBuilder:
    """
    Utility class for building Atlassian Document Format (ADF) content.

    Provides a fluent interface for constructing ADF documents with
    proper formatting, styles, and structure.

    Example:
        adf_builder = ADFBuilder()
        adf_blocks = (
            adf_builder
            .add_rule()
            .add_timestamp()
            .add_heading("Root Cause Analysis", level=3)
            .add_paragraph("Root Cause: ", bold=True)
            .add_paragraph("Memory leak in connection pool")
            .add_bullet_list([
                "Implemented connection timeout",
                "Added cleanup on error"
            ])
            .get_blocks()
        )
    """

    def __init__(self):
        """Initialize an empty ADF document."""
        self.content: List[Dict[str, Any]] = []

    def add_paragraph(
        self,
        text: str,
        bold: bool = False,
        italic: bool = False,
        color: Optional[str] = None,
        link: Optional[str] = None
    ) -> 'ADFBuilder':
        """
        Add a paragraph with optional styling.

        Args:
            text: Paragraph text
            bold: Apply bold formatting
            italic: Apply italic formatting
            color: Text color (e.g., "#ff0000")
            link: URL for hyperlink

        Returns:
            Self for method chaining
        """
        marks: List[Dict[str, Any]] = []
        if bold:
            marks.append({"type": "strong"})
        if italic:
            marks.append({"type": "em"})
        if color:
            marks.append({"type": "textColor", "attrs": {"color": color}})
        if link:
            marks.append({"type": "link", "attrs": {"href": link}})

        text_node: Dict[str, Any] = {"type": "text", "text": text}
        if marks:
            text_node["marks"] = marks

        self.content.append({
            "type": "paragraph",
            "content": [text_node]
        })

        return self

    def add_heading(
        self,
        text: str,
        level: int = 3
    ) -> 'ADFBuilder':
        """
        Add a heading.

        Args:
            text: Heading text
            level: Heading level (1-6)

        Returns:
            Self for method chaining
        """
        self.content.append({
            "type": "heading",
            "attrs": {"level": min(max(level, 1), 6)},
            "content": [{"type": "text", "text": text}]
        })

        return self

    def add_rule(self) -> 'ADFBuilder':
        """Add a horizontal rule."""
        self.content.append({"type": "rule"})
        return self

    def add_bullet_list(self, items: List[str]) -> 'ADFBuilder':
        """
        Add a bullet list.

        Args:
            items: List of bullet point texts

        Returns:
            Self for method chaining
        """
        list_items: List[Dict[str, Any]] = []
        for item in items:
            list_items.append({
                "type": "listItem",
                "content": [{
                    "type": "paragraph",
                    "content": [{"type": "text", "text": item}]
                }]
            })

        self.content.append({
            "type": "bulletList",
            "content": list_items
        })

        return self

    def add_numbered_list(self, items: List[str]) -> 'ADFBuilder':
        """
        Add a numbered list.

        Args:
            items: List of numbered point texts

        Returns:
            Self for method chaining
        """
        list_items: List[Dict[str, Any]] = []
        for item in items:
            list_items.append({
                "type": "listItem",
                "content": [{
                    "type": "paragraph",
                    "content": [{"type": "text", "text": item}]
                }]
            })

        self.content.append({
            "type": "orderedList",
            "content": list_items
        })

        return self

    def add_code_block(
        self,
        code: str,
        language: Optional[str] = None
    ) -> 'ADFBuilder':
        """
        Add a code block.

        Args:
            code: Code content
            language: Programming language for syntax highlighting

        Returns:
            Self for method chaining
        """
        code_block: Dict[str, Any] = {
            "type": "codeBlock",
            "content": [{"type": "text", "text": code}]
        }
        if language:
            code_block["attrs"] = {"language": language}

        self.content.append(code_block)

        return self

    def add_timestamp(self) -> 'ADFBuilder':
        """Add current timestamp in italic."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return self.add_paragraph(f"[Update: {timestamp}]", italic=True)

    def add_rich_paragraph(self, content: List[Dict[str, Any]]) -> 'ADFBuilder':
        """
        Add a paragraph with mixed formatting (multiple text nodes with different styles).

        Args:
            content: List of text node dictionaries with optional marks
                     Each dict should have: {"text": "...", "bold": True/False, etc.}

        Returns:
            Self for method chaining

        Example:
            builder.add_rich_paragraph([
                {"text": "Error: ", "bold": True, "color": "#ff0000"},
                {"text": "Connection timeout"}
            ])
        """
        text_nodes: List[Dict[str, Any]] = []
        for item in content:
            marks: List[Dict[str, Any]] = []
            if item.get("bold"):
                marks.append({"type": "strong"})
            if item.get("italic"):
                marks.append({"type": "em"})
            if item.get("color"):
                marks.append({"type": "textColor", "attrs": {"color": item["color"]}})
            if item.get("link"):
                marks.append({"type": "link", "attrs": {"href": item["link"]}})

            text_node: Dict[str, Any] = {"type": "text", "text": item.get("text", "")}
            if marks:
                text_node["marks"] = marks
            text_nodes.append(text_node)

        self.content.append({
            "type": "paragraph",
            "content": text_nodes
        })

        return self

    def build(self) -> Dict[str, Any]:
        """
        Build the final ADF document.

        Returns:
            Complete ADF document dictionary
        """
        return {
            "type": "doc",
            "version": 1,
            "content": self.content
        }

    def get_blocks(self) -> List[Dict[str, Any]]:
        """
        Get just the content blocks (for appending to existing ADF).

        Returns:
            List of content blocks
        """
        return self.content

    def clear(self) -> 'ADFBuilder':
        """
        Clear all content and start fresh.

        Returns:
            Self for method chaining
        """
        self.content = []
        return self
