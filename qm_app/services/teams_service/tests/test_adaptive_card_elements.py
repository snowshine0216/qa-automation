"""
Unit Tests for Adaptive Card Elements

Tests the dataclass-based Adaptive Card element builders with fluent API.

Run with: pytest qm_app/services/teams_service/tests/test_adaptive_card_elements.py -v
"""

import pytest
import sys
import os
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set environment variable for Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

# Configure Django before importing models
import django

django.setup()

from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock,
    TextWeight,
    TextSize,
    TextColor,
    FactSet,
    ActionOpenUrl,
    Image,
    ImageSize,
    Column,
    ColumnSet,
)


# =============================================================================
# TextBlock Tests
# =============================================================================


class TestTextBlock:
    """Test TextBlock element builder."""

    def test_build_simple_text_block(self):
        """Test creating a simple TextBlock."""
        tb = TextBlock("Hello World")
        result = tb.build()

        assert result["type"] == "TextBlock"
        assert result["text"] == "Hello World"
        assert result["wrap"] is True

    def test_fluent_api_bold(self):
        """Test bold() fluent method."""
        result = TextBlock("Bold Text").bold().build()

        assert result["weight"] == "Bolder"

    def test_fluent_api_large(self):
        """Test large() fluent method."""
        result = TextBlock("Large Text").large().build()

        assert result["size"] == "Large"

    def test_fluent_api_accent_color(self):
        """Test accent() fluent method."""
        result = TextBlock("Accent Text").accent().build()

        assert result["color"] == "Accent"

    def test_fluent_api_chaining(self):
        """Test chaining multiple fluent methods."""
        result = TextBlock("Header").bold().large().accent().build()

        assert result["weight"] == "Bolder"
        assert result["size"] == "Large"
        assert result["color"] == "Accent"

    def test_no_wrap_method(self):
        """Test no_wrap() method."""
        result = TextBlock("No Wrap").no_wrap().build()

        assert result["wrap"] is False

    def test_subtle_method(self):
        """Test subtle() method."""
        result = TextBlock("Subtle").subtle().build()

        assert result["isSubtle"] is True

    def test_with_max_lines(self):
        """Test with_max_lines() method."""
        result = TextBlock("Limited").with_max_lines(3).build()

        assert result["maxLines"] == 3

    def test_all_size_options(self):
        """Test all size options."""
        assert TextBlock("Small").small().build()["size"] == "Small"
        assert TextBlock("Medium").medium().build()["size"] == "Medium"
        assert TextBlock("Large").large().build()["size"] == "Large"
        assert TextBlock("XL").extra_large().build()["size"] == "ExtraLarge"

    def test_all_color_options(self):
        """Test all color options."""
        assert TextBlock("Accent").accent().build()["color"] == "Accent"
        assert TextBlock("Warning").warning().build()["color"] == "Warning"
        assert TextBlock("Attention").attention().build()["color"] == "Attention"
        assert TextBlock("Good").good().build()["color"] == "Good"

    def test_weight_options(self):
        """Test weight options."""
        assert TextBlock("Light").light().build()["weight"] == "Lighter"
        assert TextBlock("Bold").bold().build()["weight"] == "Bolder"


# =============================================================================
# FactSet Tests
# =============================================================================


class TestFactSet:
    """Test FactSet element builder."""

    def test_create_empty_fact_set(self):
        """Test creating an empty FactSet."""
        fs = FactSet()
        result = fs.build()

        assert result["type"] == "FactSet"
        assert result["facts"] == []

    def test_add_single_fact(self):
        """Test adding a single fact."""
        result = FactSet().add("Status", "Active").build()

        assert len(result["facts"]) == 1
        assert result["facts"][0]["title"] == "Status"
        assert result["facts"][0]["value"] == "Active"

    def test_add_multiple_facts(self):
        """Test adding multiple facts."""
        result = (
            FactSet()
            .add("Status", "Active")
            .add("Priority", "High")
            .add("Assignee", "John")
            .build()
        )

        assert len(result["facts"]) == 3
        assert result["facts"][0]["title"] == "Status"
        assert result["facts"][1]["title"] == "Priority"
        assert result["facts"][2]["title"] == "Assignee"

    def test_from_dict(self):
        """Test creating FactSet from dictionary."""
        data = {"Status": "Active", "Priority": "High", "Count": 15}
        result = FactSet.from_dict(data).build()

        assert len(result["facts"]) == 3
        # Note: dict order is preserved in Python 3.7+
        fact_titles = [f["title"] for f in result["facts"]]
        assert "Status" in fact_titles
        assert "Priority" in fact_titles
        assert "Count" in fact_titles

    def test_from_dict_converts_values_to_string(self):
        """Test that from_dict converts non-string values."""
        data = {"Count": 42, "Active": True}
        result = FactSet.from_dict(data).build()

        assert result["facts"][0]["value"] == "42"
        assert result["facts"][1]["value"] == "True"


# =============================================================================
# ActionOpenUrl Tests
# =============================================================================


class TestActionOpenUrl:
    """Test ActionOpenUrl element builder."""

    def test_create_action(self):
        """Test creating an Action.OpenUrl."""
        action = ActionOpenUrl("View Details", "https://example.com")
        result = action.build()

        assert result["type"] == "Action.OpenUrl"
        assert result["title"] == "View Details"
        assert result["url"] == "https://example.com"

    def test_jira_link_action(self):
        """Test creating a JIRA link action."""
        url = "https://jira.example.com/browse/ABC-123"
        result = ActionOpenUrl("View in JIRA", url).build()

        assert result["title"] == "View in JIRA"
        assert result["url"] == url


# =============================================================================
# Image Tests
# =============================================================================


class TestImage:
    """Test Image element builder."""

    def test_create_default_image(self):
        """Test creating an image with default settings."""
        img = Image("https://example.com/logo.png")
        result = img.build()

        assert result["type"] == "Image"
        assert result["url"] == "https://example.com/logo.png"
        assert result["size"] == "Auto"  # Default is Auto per implementation

    def test_image_size_options(self):
        """Test all image size options."""
        url = "https://example.com/img.png"

        assert Image(url).small().build()["size"] == "Small"
        assert Image(url).medium().build()["size"] == "Medium"
        assert Image(url).large().build()["size"] == "Large"
        assert Image(url).auto().build()["size"] == "Auto"
        assert Image(url).stretch().build()["size"] == "Stretch"

    def test_image_with_alt_text(self):
        """Test image with alt text."""
        result = Image("https://example.com/logo.png").with_alt("Company Logo").build()

        assert result["altText"] == "Company Logo"

    def test_image_chaining(self):
        """Test chaining image methods."""
        result = (
            Image("https://example.com/icon.png")
            .small()
            .with_alt("Status Icon")
            .build()
        )

        assert result["size"] == "Small"
        assert result["altText"] == "Status Icon"


# =============================================================================
# Column Tests
# =============================================================================


class TestColumn:
    """Test Column element builder."""

    def test_create_empty_column(self):
        """Test creating an empty column."""
        col = Column()
        result = col.build()

        assert result["type"] == "Column"
        assert result["width"] == "stretch"
        assert result["items"] == []

    def test_column_with_width(self):
        """Test setting column width."""
        result = Column().width("auto").build()

        assert result["width"] == "auto"

    def test_column_with_items(self):
        """Test adding items to column."""
        text_block = TextBlock("Content").build()
        result = Column().add_item(text_block).build()

        assert len(result["items"]) == 1
        assert result["items"][0]["type"] == "TextBlock"

    def test_column_with_multiple_items(self):
        """Test column with multiple items."""
        result = (
            Column()
            .add_item(TextBlock("Title").bold().build())
            .add_item(TextBlock("Subtitle").build())
            .build()
        )

        assert len(result["items"]) == 2


# =============================================================================
# ColumnSet Tests
# =============================================================================


class TestColumnSet:
    """Test ColumnSet element builder."""

    def test_create_empty_column_set(self):
        """Test creating an empty ColumnSet."""
        cs = ColumnSet()
        result = cs.build()

        assert result["type"] == "ColumnSet"
        assert result["columns"] == []

    def test_column_set_with_single_column(self):
        """Test ColumnSet with one column."""
        col = Column().add_item(TextBlock("Content").build())
        result = ColumnSet().add_column(col).build()

        assert len(result["columns"]) == 1
        assert result["columns"][0]["type"] == "Column"

    def test_column_set_with_two_columns(self):
        """Test ColumnSet with two columns."""
        left = Column().width("auto").add_item(TextBlock("Left").build())
        right = Column().add_item(TextBlock("Right").build())

        result = ColumnSet().add_column(left).add_column(right).build()

        assert len(result["columns"]) == 2
        assert result["columns"][0]["width"] == "auto"
        assert result["columns"][1]["width"] == "stretch"

    def test_column_set_fluent_api(self):
        """Test ColumnSet fluent API."""
        result = (
            ColumnSet()
            .add_column(
                Column()
                .width("auto")
                .add_item(Image("https://example.com/icon.png").small().build())
            )
            .add_column(Column().add_item(TextBlock("Description").build()))
            .build()
        )

        assert len(result["columns"]) == 2
        assert result["columns"][0]["items"][0]["type"] == "Image"
        assert result["columns"][1]["items"][0]["type"] == "TextBlock"


# =============================================================================
# Integration Tests - Complex Card Building
# =============================================================================


class TestComplexCardBuilding:
    """Test building complex cards with multiple elements."""

    def test_build_report_card(self):
        """Test building a comprehensive report card."""
        card_body = [
            TextBlock("Customer Defects Report").bold().large().build(),
            TextBlock("Weekly Summary - 2026 Q1").subtle().build(),
            FactSet.from_dict(
                {
                    "Total Issues": "15",
                    "Critical": "3",
                    "High": "5",
                    "Medium": "7",
                }
            ).build(),
            ColumnSet()
            .add_column(
                Column()
                .width("auto")
                .add_item(TextBlock("Status:").bold().build())
            )
            .add_column(Column().add_item(TextBlock("Active").good().build()))
            .build(),
        ]

        assert len(card_body) == 4
        assert card_body[0]["type"] == "TextBlock"
        assert card_body[0]["weight"] == "Bolder"
        assert card_body[2]["type"] == "FactSet"
        assert len(card_body[2]["facts"]) == 4

    def test_build_card_with_action(self):
        """Test building card with action button."""
        card_body = [TextBlock("Click to view details").build()]

        card_actions = [
            ActionOpenUrl("View in JIRA", "https://jira.example.com").build()
        ]

        assert len(card_actions) == 1
        assert card_actions[0]["type"] == "Action.OpenUrl"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
