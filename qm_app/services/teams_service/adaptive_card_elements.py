"""
Adaptive Card Elements

Dataclass-based builders for Microsoft Adaptive Card elements with fluent API.
These builders generate dictionary structures compatible with Adaptive Card JSON schema.

Features:
    - Type-safe element construction using dataclasses
    - Fluent API for readable card building
    - Support for TextBlock, FactSet, Image, Column, ColumnSet, and Actions

Usage:
    from qm_app.services.teams_service.adaptive_card_elements import (
        TextBlock, FactSet, Image, Column, ColumnSet, ActionOpenUrl,
    )

    # Fluent API - clean and readable
    header = TextBlock("Customer Report").bold().large().build()
    
    # Direct construction
    info = FactSet.from_dict({"Status": "Active", "Priority": "High"}).build()
    
    # Combine elements
    card_body = [header, info]

See Also:
    - https://adaptivecards.io/explorer/
    - docs/TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


# =============================================================================
# Enums for Type Safety
# =============================================================================


class TextWeight(str, Enum):
    """Adaptive Card TextBlock weight options."""

    DEFAULT = "Default"
    LIGHTER = "Lighter"
    BOLDER = "Bolder"


class TextSize(str, Enum):
    """Adaptive Card TextBlock size options."""

    DEFAULT = "Default"
    SMALL = "Small"
    MEDIUM = "Medium"
    LARGE = "Large"
    EXTRA_LARGE = "ExtraLarge"


class TextColor(str, Enum):
    """Adaptive Card TextBlock color options."""

    DEFAULT = "Default"
    DARK = "Dark"
    LIGHT = "Light"
    ACCENT = "Accent"
    GOOD = "Good"
    WARNING = "Warning"
    ATTENTION = "Attention"


class ImageSize(str, Enum):
    """Adaptive Card Image size options."""

    AUTO = "Auto"
    STRETCH = "Stretch"
    SMALL = "Small"
    MEDIUM = "Medium"
    LARGE = "Large"


class HorizontalAlignment(str, Enum):
    """Adaptive Card horizontal alignment options."""

    LEFT = "Left"
    CENTER = "Center"
    RIGHT = "Right"


class Spacing(str, Enum):
    """Adaptive Card spacing options."""

    DEFAULT = "Default"
    NONE = "None"
    SMALL = "Small"
    MEDIUM = "Medium"
    LARGE = "Large"
    EXTRA_LARGE = "ExtraLarge"
    PADDING = "Padding"


# =============================================================================
# Adaptive Card Element Builders
# =============================================================================


@dataclass
class TextBlock:
    """
    Adaptive Card TextBlock element with fluent API.

    TextBlock displays text with optional styling. Supports fluent method
    chaining for a readable builder pattern.

    Usage (Fluent API):
        text_block = (
            TextBlock("Hello World")
            .bold()
            .large()
            .accent()
            .no_wrap()
            .build()
        )

    Usage (Direct):
        text_block = TextBlock(
            text="Hello",
            weight=TextWeight.BOLDER,
            size=TextSize.LARGE
        ).build()

    Attributes:
        text: The text to display.
        weight: Text weight (Default, Lighter, Bolder).
        size: Text size (Default, Small, Medium, Large, ExtraLarge).
        color: Text color (Default, Dark, Light, Accent, Good, Warning, Attention).
        wrap: Whether text should wrap.
        is_subtle: Whether text should be subtle (muted).
        max_lines: Maximum number of lines to display.
        horizontal_alignment: Horizontal alignment of text.
        spacing: Spacing before element.
    """

    text: str
    weight: Optional[TextWeight] = None
    size: Optional[TextSize] = None
    color: Optional[TextColor] = None
    wrap: bool = True
    is_subtle: bool = False
    max_lines: Optional[int] = None
    horizontal_alignment: Optional[HorizontalAlignment] = None
    spacing: Optional[Spacing] = None

    # Fluent API: Weight methods
    def bold(self) -> "TextBlock":
        """Set weight to Bolder."""
        self.weight = TextWeight.BOLDER
        return self

    def light(self) -> "TextBlock":
        """Set weight to Lighter."""
        self.weight = TextWeight.LIGHTER
        return self

    # Fluent API: Size methods
    def small(self) -> "TextBlock":
        """Set size to Small."""
        self.size = TextSize.SMALL
        return self

    def medium(self) -> "TextBlock":
        """Set size to Medium."""
        self.size = TextSize.MEDIUM
        return self

    def large(self) -> "TextBlock":
        """Set size to Large."""
        self.size = TextSize.LARGE
        return self

    def extra_large(self) -> "TextBlock":
        """Set size to ExtraLarge."""
        self.size = TextSize.EXTRA_LARGE
        return self

    # Fluent API: Color methods
    def accent(self) -> "TextBlock":
        """Set color to Accent."""
        self.color = TextColor.ACCENT
        return self

    def warning(self) -> "TextBlock":
        """Set color to Warning."""
        self.color = TextColor.WARNING
        return self

    def attention(self) -> "TextBlock":
        """Set color to Attention (red)."""
        self.color = TextColor.ATTENTION
        return self

    def good(self) -> "TextBlock":
        """Set color to Good (green)."""
        self.color = TextColor.GOOD
        return self

    def dark(self) -> "TextBlock":
        """Set color to Dark."""
        self.color = TextColor.DARK
        return self

    # Fluent API: Other styling
    def subtle(self) -> "TextBlock":
        """Make text subtle."""
        self.is_subtle = True
        return self

    def no_wrap(self) -> "TextBlock":
        """Disable text wrapping."""
        self.wrap = False
        return self

    def with_max_lines(self, lines: int) -> "TextBlock":
        """Set maximum lines."""
        self.max_lines = lines
        return self

    def center(self) -> "TextBlock":
        """Center align text."""
        self.horizontal_alignment = HorizontalAlignment.CENTER
        return self

    def right(self) -> "TextBlock":
        """Right align text."""
        self.horizontal_alignment = HorizontalAlignment.RIGHT
        return self

    def with_spacing(self, spacing: Spacing) -> "TextBlock":
        """Set spacing before element."""
        self.spacing = spacing
        return self

    def build(self) -> Dict[str, Any]:
        """
        Build the TextBlock dict for Adaptive Card JSON.

        Returns:
            Dictionary representation of the TextBlock element.
        """
        result: Dict[str, Any] = {
            "type": "TextBlock",
            "text": self.text,
            "wrap": self.wrap,
        }
        if self.weight:
            result["weight"] = self.weight.value
        if self.size:
            result["size"] = self.size.value
        if self.color:
            result["color"] = self.color.value
        if self.is_subtle:
            result["isSubtle"] = True
        if self.max_lines:
            result["maxLines"] = self.max_lines
        if self.horizontal_alignment:
            result["horizontalAlignment"] = self.horizontal_alignment.value
        if self.spacing:
            result["spacing"] = self.spacing.value
        return result


@dataclass
class FactSet:
    """
    Adaptive Card FactSet element for displaying key-value pairs.

    FactSet displays a series of facts (key-value pairs) in a compact format.

    Usage (Fluent API):
        facts = (
            FactSet()
            .add("Status", "Active")
            .add("Priority", "High")
            .add("Assignee", "John Doe")
            .build()
        )

    Usage (From dict):
        facts = FactSet.from_dict({
            "Status": "Active",
            "Priority": "High"
        }).build()

    Attributes:
        facts: List of fact dictionaries with "title" and "value" keys.
        spacing: Spacing before element.
    """

    facts: List[Dict[str, str]] = field(default_factory=list)
    spacing: Optional[Spacing] = None

    def add(self, title: str, value: str) -> "FactSet":
        """
        Add a fact (key-value pair).

        Args:
            title: The fact title/key.
            value: The fact value.

        Returns:
            Self for method chaining.
        """
        self.facts.append({"title": title, "value": value})
        return self

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FactSet":
        """
        Create FactSet from dictionary.

        Args:
            data: Dictionary of key-value pairs.

        Returns:
            New FactSet instance with facts populated.
        """
        instance = cls()
        for title, value in data.items():
            instance.add(title, str(value))
        return instance

    def with_spacing(self, spacing: Spacing) -> "FactSet":
        """Set spacing before element."""
        self.spacing = spacing
        return self

    def build(self) -> Dict[str, Any]:
        """
        Build the FactSet dict for Adaptive Card JSON.

        Returns:
            Dictionary representation of the FactSet element.
        """
        result: Dict[str, Any] = {
            "type": "FactSet",
            "facts": self.facts,
        }
        if self.spacing:
            result["spacing"] = self.spacing.value
        return result


@dataclass
class ActionOpenUrl:
    """
    Adaptive Card Action.OpenUrl element for creating clickable buttons.

    Action.OpenUrl creates a button that opens a URL when clicked.

    Usage:
        action = ActionOpenUrl(
            "View in JIRA",
            "https://jira.example.com/browse/ABC-123"
        ).build()

    Attributes:
        title: Button text displayed to users.
        url: URL to open when button is clicked.
        tooltip: Optional tooltip text.
    """

    title: str
    url: str
    tooltip: Optional[str] = None

    def with_tooltip(self, tooltip: str) -> "ActionOpenUrl":
        """Add tooltip text."""
        self.tooltip = tooltip
        return self

    def build(self) -> Dict[str, Any]:
        """
        Build the Action.OpenUrl dict.

        Returns:
            Dictionary representation of the Action.OpenUrl element.
        """
        result: Dict[str, Any] = {
            "type": "Action.OpenUrl",
            "title": self.title,
            "url": self.url,
        }
        if self.tooltip:
            result["tooltip"] = self.tooltip
        return result


@dataclass
class Image:
    """
    Adaptive Card Image element with fluent API.

    Image displays an image from a URL.

    Usage:
        image = (
            Image("https://example.com/logo.png")
            .medium()
            .with_alt("Company Logo")
            .build()
        )

    Attributes:
        url: URL of the image.
        size: Image size (Auto, Stretch, Small, Medium, Large).
        alt_text: Alternative text for accessibility.
        horizontal_alignment: Horizontal alignment of image.
        spacing: Spacing before element.
    """

    url: str
    size: ImageSize = ImageSize.AUTO
    alt_text: Optional[str] = None
    horizontal_alignment: Optional[HorizontalAlignment] = None
    spacing: Optional[Spacing] = None

    def small(self) -> "Image":
        """Set size to Small."""
        self.size = ImageSize.SMALL
        return self

    def medium(self) -> "Image":
        """Set size to Medium."""
        self.size = ImageSize.MEDIUM
        return self

    def large(self) -> "Image":
        """Set size to Large."""
        self.size = ImageSize.LARGE
        return self

    def auto(self) -> "Image":
        """Set size to Auto."""
        self.size = ImageSize.AUTO
        return self

    def stretch(self) -> "Image":
        """Set size to Stretch."""
        self.size = ImageSize.STRETCH
        return self

    def with_alt(self, text: str) -> "Image":
        """Set alternative text for accessibility."""
        self.alt_text = text
        return self

    def center(self) -> "Image":
        """Center align image."""
        self.horizontal_alignment = HorizontalAlignment.CENTER
        return self

    def right(self) -> "Image":
        """Right align image."""
        self.horizontal_alignment = HorizontalAlignment.RIGHT
        return self

    def with_spacing(self, spacing: Spacing) -> "Image":
        """Set spacing before element."""
        self.spacing = spacing
        return self

    def build(self) -> Dict[str, Any]:
        """
        Build the Image dict for Adaptive Card JSON.

        Returns:
            Dictionary representation of the Image element.
        """
        result: Dict[str, Any] = {
            "type": "Image",
            "url": self.url,
            "size": self.size.value,
        }
        if self.alt_text:
            result["altText"] = self.alt_text
        if self.horizontal_alignment:
            result["horizontalAlignment"] = self.horizontal_alignment.value
        if self.spacing:
            result["spacing"] = self.spacing.value
        return result


@dataclass
class Column:
    """
    Adaptive Card Column element for ColumnSet layouts.

    Column is a container that holds items within a ColumnSet.

    Usage:
        column = (
            Column()
            .width("auto")
            .add_item(TextBlock("Left Side").build())
            .build()
        )

    Attributes:
        items: List of element dictionaries contained in the column.
        _width: Column width ("auto", "stretch", or pixel value like "50px").
        _vertical_align: Vertical content alignment.
    """

    items: List[Dict[str, Any]] = field(default_factory=list)
    _width: str = "stretch"
    _vertical_align: Optional[str] = None

    def width(self, value: str) -> "Column":
        """
        Set column width.

        Args:
            value: Width value ("auto", "stretch", or pixel value like "50px").

        Returns:
            Self for method chaining.
        """
        self._width = value
        return self

    def auto_width(self) -> "Column":
        """Set width to auto (size to content)."""
        self._width = "auto"
        return self

    def stretch_width(self) -> "Column":
        """Set width to stretch (fill available space)."""
        self._width = "stretch"
        return self

    def add_item(self, item: Dict[str, Any]) -> "Column":
        """
        Add an element to the column.

        Args:
            item: Element dictionary (result of calling .build() on an element).

        Returns:
            Self for method chaining.
        """
        self.items.append(item)
        return self

    def vertical_align_center(self) -> "Column":
        """Center align items vertically."""
        self._vertical_align = "Center"
        return self

    def vertical_align_top(self) -> "Column":
        """Top align items vertically."""
        self._vertical_align = "Top"
        return self

    def vertical_align_bottom(self) -> "Column":
        """Bottom align items vertically."""
        self._vertical_align = "Bottom"
        return self

    def build(self) -> Dict[str, Any]:
        """
        Build the Column dict for Adaptive Card JSON.

        Returns:
            Dictionary representation of the Column element.
        """
        result: Dict[str, Any] = {
            "type": "Column",
            "width": self._width,
            "items": self.items,
        }
        if self._vertical_align:
            result["verticalContentAlignment"] = self._vertical_align
        return result


@dataclass
class ColumnSet:
    """
    Adaptive Card ColumnSet element for multi-column layouts.

    ColumnSet creates a horizontal layout with multiple columns.

    Usage:
        column_set = (
            ColumnSet()
            .add_column(
                Column()
                .auto_width()
                .add_item(Image("https://...").small().build())
            )
            .add_column(
                Column()
                .add_item(TextBlock("Description").build())
            )
            .build()
        )

    Attributes:
        columns: List of Column element dictionaries.
        spacing: Spacing before element.
    """

    columns: List[Dict[str, Any]] = field(default_factory=list)
    spacing: Optional[Spacing] = None

    def add_column(self, column: "Column") -> "ColumnSet":
        """
        Add a column to the set.

        Args:
            column: Column instance (will call .build() internally).

        Returns:
            Self for method chaining.
        """
        self.columns.append(column.build())
        return self

    def with_spacing(self, spacing: Spacing) -> "ColumnSet":
        """Set spacing before element."""
        self.spacing = spacing
        return self

    def build(self) -> Dict[str, Any]:
        """
        Build the ColumnSet dict for Adaptive Card JSON.

        Returns:
            Dictionary representation of the ColumnSet element.
        """
        result: Dict[str, Any] = {
            "type": "ColumnSet",
            "columns": self.columns,
        }
        if self.spacing:
            result["spacing"] = self.spacing.value
        return result


@dataclass
class Container:
    """
    Adaptive Card Container element for grouping elements.

    Container groups elements together with optional styling.

    Usage:
        container = (
            Container()
            .add_item(TextBlock("Header").bold().build())
            .add_item(TextBlock("Body text").build())
            .with_spacing(Spacing.LARGE)
            .build()
        )

    Attributes:
        items: List of element dictionaries.
        spacing: Spacing before element.
        style: Container style ("default", "emphasis", "good", "attention", "warning", "accent").
    """

    items: List[Dict[str, Any]] = field(default_factory=list)
    spacing: Optional[Spacing] = None
    style: Optional[str] = None

    def add_item(self, item: Dict[str, Any]) -> "Container":
        """Add an element to the container."""
        self.items.append(item)
        return self

    def with_spacing(self, spacing: Spacing) -> "Container":
        """Set spacing before element."""
        self.spacing = spacing
        return self

    def emphasis(self) -> "Container":
        """Set style to emphasis."""
        self.style = "emphasis"
        return self

    def good(self) -> "Container":
        """Set style to good (green background)."""
        self.style = "good"
        return self

    def attention(self) -> "Container":
        """Set style to attention (red background)."""
        self.style = "attention"
        return self

    def warning(self) -> "Container":
        """Set style to warning (yellow background)."""
        self.style = "warning"
        return self

    def accent(self) -> "Container":
        """Set style to accent (blue background)."""
        self.style = "accent"
        return self

    def build(self) -> Dict[str, Any]:
        """Build the Container dict for Adaptive Card JSON."""
        result: Dict[str, Any] = {
            "type": "Container",
            "items": self.items,
        }
        if self.spacing:
            result["spacing"] = self.spacing.value
        if self.style:
            result["style"] = self.style
        return result


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Enums
    "TextWeight",
    "TextSize",
    "TextColor",
    "ImageSize",
    "HorizontalAlignment",
    "Spacing",
    # Elements
    "TextBlock",
    "FactSet",
    "ActionOpenUrl",
    "Image",
    "Column",
    "ColumnSet",
    "Container",
]
