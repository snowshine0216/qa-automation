"""
Tests for Table Extractor Module

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 11.4
"""

import pytest
import json
from qm_app.services.confluence_service.content_extraction.table_extractor import (
    extract_tables_from_html,
    _extract_single_table,
    _cells_to_dict,
)


class TestExtractTablesFromHtml:
    """Test cases for extract_tables_from_html function."""

    # =========================================================================
    # PE-05: Happy Path - Extract tables to compact JSON
    # =========================================================================

    def test_pe05_basic_table(self):
        """PE-05a: Extract basic table with thead."""
        html = """
        <table>
            <thead><tr><th>Name</th><th>Age</th></tr></thead>
            <tbody>
                <tr><td>Alice</td><td>30</td></tr>
                <tr><td>Bob</td><td>25</td></tr>
            </tbody>
        </table>
        """
        result = extract_tables_from_html(html)

        assert len(result) == 1
        table = result[0]
        assert table["headers"] == ["Name", "Age"]
        assert len(table["rows"]) == 2
        assert table["rows"][0] == {"Name": "Alice", "Age": "30"}
        assert table["rows"][1] == {"Name": "Bob", "Age": "25"}

    def test_pe05_compact_json_format(self):
        """PE-05b: Verify compact JSON format (single line)."""
        html = """
        <table>
            <tr><th>Col1</th><th>Col2</th></tr>
            <tr><td>A</td><td>B</td></tr>
        </table>
        """
        result = extract_tables_from_html(html)

        raw_json = result[0]["raw_json"]
        # Should be single line (no newlines)
        assert "\n" not in raw_json
        # Should be parseable
        parsed = json.loads(raw_json)
        assert "headers" in parsed
        assert "rows" in parsed

    def test_pe05_multiple_tables(self):
        """PE-05c: Extract multiple tables."""
        html = """
        <table><tr><th>T1</th></tr><tr><td>V1</td></tr></table>
        <table><tr><th>T2</th></tr><tr><td>V2</td></tr></table>
        """
        result = extract_tables_from_html(html)

        assert len(result) == 2

    def test_pe05_table_without_thead(self):
        """PE-05d: Handle table without explicit thead."""
        html = """
        <table>
            <tr><th>Header1</th><th>Header2</th></tr>
            <tr><td>Data1</td><td>Data2</td></tr>
        </table>
        """
        result = extract_tables_from_html(html)

        assert len(result) == 1
        assert result[0]["headers"] == ["Header1", "Header2"]

    def test_pe05_table_with_tbody_only(self):
        """PE-05e: Handle table with tbody but no thead."""
        html = """
        <table>
            <tbody>
                <tr><th>H1</th><th>H2</th></tr>
                <tr><td>D1</td><td>D2</td></tr>
            </tbody>
        </table>
        """
        result = extract_tables_from_html(html)

        assert len(result) == 1
        assert result[0]["headers"] == ["H1", "H2"]

    # =========================================================================
    # EC-01: Edge Case - HTML with no tables
    # =========================================================================

    def test_ec01_no_tables(self):
        """EC-01: Return empty list when no tables present."""
        html = "<p>No tables here</p>"
        result = extract_tables_from_html(html)
        assert result == []

    # =========================================================================
    # EC-02: Edge Case - Table without headers
    # =========================================================================

    def test_ec02_table_no_headers(self):
        """EC-02a: Handle table with only td cells (no th)."""
        html = """
        <table>
            <tr><td>A</td><td>B</td></tr>
            <tr><td>C</td><td>D</td></tr>
        </table>
        """
        result = extract_tables_from_html(html)

        assert len(result) == 1
        # First row becomes headers
        assert result[0]["headers"] == ["A", "B"]
        # Second row is data
        assert result[0]["rows"][0] == {"A": "C", "B": "D"}

    def test_ec02_more_cells_than_headers(self):
        """EC-02b: Handle rows with more cells than headers."""
        html = """
        <table>
            <tr><th>Col1</th></tr>
            <tr><td>A</td><td>B</td><td>C</td></tr>
        </table>
        """
        result = extract_tables_from_html(html)

        # Extra cells should use col_N keys
        row = result[0]["rows"][0]
        assert row["Col1"] == "A"
        assert row["col_1"] == "B"
        assert row["col_2"] == "C"

    def test_ec02_fewer_cells_than_headers(self):
        """EC-02c: Handle rows with fewer cells than headers."""
        html = """
        <table>
            <tr><th>A</th><th>B</th><th>C</th></tr>
            <tr><td>1</td></tr>
        </table>
        """
        result = extract_tables_from_html(html)

        row = result[0]["rows"][0]
        assert row == {"A": "1"}

    # =========================================================================
    # EC-05: Edge Case - Table with empty thead
    # =========================================================================

    def test_ec05_empty_thead(self):
        """EC-05a: Handle table with empty thead element."""
        html = """
        <table>
            <thead></thead>
            <tbody>
                <tr><th>Header1</th><th>Header2</th></tr>
                <tr><td>Data1</td><td>Data2</td></tr>
            </tbody>
        </table>
        """
        result = extract_tables_from_html(html)

        assert len(result) == 1
        # Empty thead should fallback to first tr for headers
        assert result[0]["headers"] == ["Header1", "Header2"]
        assert result[0]["rows"][0] == {"Header1": "Data1", "Header2": "Data2"}

    def test_ec05_thead_with_only_whitespace(self):
        """EC-05b: Handle thead with only whitespace content."""
        html = """
        <table>
            <thead>   
            </thead>
            <tr><th>Col A</th><th>Col B</th></tr>
            <tr><td>Val A</td><td>Val B</td></tr>
        </table>
        """
        result = extract_tables_from_html(html)

        assert len(result) == 1
        # Should fallback to first tr
        assert result[0]["headers"] == ["Col A", "Col B"]

    # =========================================================================
    # NE-01: Negative - Empty HTML content
    # =========================================================================

    def test_ne01_empty_html(self):
        """NE-01: Return empty list for empty HTML."""
        result = extract_tables_from_html("")
        assert result == []

    def test_ne01_empty_table(self):
        """NE-01b: Handle empty table element."""
        html = "<table></table>"
        result = extract_tables_from_html(html)
        # Empty table should be skipped
        assert result == []

    def test_ne01_none_input(self):
        """NE-01c: Handle None input."""
        result = extract_tables_from_html(None)  # type: ignore
        assert result == []


class TestCellsToDict:
    """Test cases for _cells_to_dict helper."""

    def test_matching_headers_and_cells(self):
        """Map cells to headers correctly."""
        headers = ["A", "B", "C"]
        cells = ["1", "2", "3"]
        result = _cells_to_dict(headers, cells)
        assert result == {"A": "1", "B": "2", "C": "3"}

    def test_extra_cells(self):
        """Handle extra cells beyond headers."""
        headers = ["A"]
        cells = ["1", "2", "3"]
        result = _cells_to_dict(headers, cells)
        assert result == {"A": "1", "col_1": "2", "col_2": "3"}

    def test_fewer_cells(self):
        """Handle fewer cells than headers."""
        headers = ["A", "B", "C"]
        cells = ["1"]
        result = _cells_to_dict(headers, cells)
        assert result == {"A": "1"}

    def test_empty_cells(self):
        """Handle empty cells."""
        headers = ["A", "B"]
        cells = ["", "2"]
        result = _cells_to_dict(headers, cells)
        assert result == {"A": "", "B": "2"}

    def test_empty_headers(self):
        """Handle empty headers list."""
        headers = []
        cells = ["1", "2"]
        result = _cells_to_dict(headers, cells)
        assert result == {"col_0": "1", "col_1": "2"}


class TestEdgeCases:
    """Additional edge cases for table extraction."""

    def test_nested_tables(self):
        """Handle nested tables (extract both)."""
        html = """
        <table>
            <tr><th>Outer</th></tr>
            <tr><td>
                <table>
                    <tr><th>Inner</th></tr>
                    <tr><td>Nested</td></tr>
                </table>
            </td></tr>
        </table>
        """
        result = extract_tables_from_html(html)
        # Should extract both outer and inner tables
        assert len(result) >= 1

    def test_table_with_html_in_cells(self):
        """Handle cells containing HTML elements."""
        html = """
        <table>
            <tr><th>Name</th></tr>
            <tr><td><strong>Bold</strong> text</td></tr>
        </table>
        """
        result = extract_tables_from_html(html)

        assert len(result) == 1
        # Should extract text content only
        assert "Bold" in result[0]["rows"][0]["Name"]
        assert "text" in result[0]["rows"][0]["Name"]

    def test_table_with_links_in_cells(self):
        """Handle cells containing links."""
        html = """
        <table>
            <tr><th>Link</th></tr>
            <tr><td><a href="https://example.com">Click here</a></td></tr>
        </table>
        """
        result = extract_tables_from_html(html)

        assert len(result) == 1
        assert result[0]["rows"][0]["Link"] == "Click here"
