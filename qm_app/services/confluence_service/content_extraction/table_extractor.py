"""
Table Extractor

Pure function module for extracting tables from HTML as compact JSON structures.
Handles various table formats including those without explicit thead.

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 4.5
"""

import json
from typing import List, Dict, Optional

from bs4 import BeautifulSoup


def extract_tables_from_html(html_content: str) -> List[Dict]:
    """
    Extract tables from HTML as compact JSON structures.

    Pure function: Returns list of table dictionaries.

    Args:
        html_content: Raw HTML content

    Returns:
        List of {"headers": [...], "rows": [...], "raw_json": "..."}

    Examples:
        >>> html = '<table><tr><th>A</th></tr><tr><td>1</td></tr></table>'
        >>> result = extract_tables_from_html(html)
        >>> result[0]['headers']
        ['A']
        >>> result[0]['rows']
        [{'A': '1'}]
    """
    if not html_content:
        return []

    soup = BeautifulSoup(html_content, "html.parser")
    tables = []

    for table in soup.find_all("table"):
        extracted = _extract_single_table(table)
        if extracted:
            tables.append(extracted)

    return tables


def _extract_headers_from_thead(thead_element) -> List[str]:
    """
    Extract headers from thead element.

    Pure function: No side effects.

    Args:
        thead_element: BeautifulSoup thead element

    Returns:
        List of header strings
    """
    if not thead_element:
        return []
    headers = [th.get_text(strip=True) for th in thead_element.find_all(["th", "td"])]
    return headers


def _extract_headers_from_first_row(table_element) -> List[str]:
    """
    Extract headers from first tr element as fallback.

    Pure function: No side effects.

    Args:
        table_element: BeautifulSoup table element

    Returns:
        List of header strings from first row
    """
    first_row = table_element.find("tr")
    if not first_row:
        return []
    return [cell.get_text(strip=True) for cell in first_row.find_all(["th", "td"])]


def _extract_single_table(table_element) -> Optional[Dict]:
    """
    Extract a single HTML table to dict structure.

    Header extraction strategy (handles empty thead gracefully):
    1. Try thead first
    2. If thead is empty or missing, fallback to first tr

    Pure function: No side effects.

    Args:
        table_element: BeautifulSoup table element

    Returns:
        Dict with headers, rows, and raw_json, or None if empty table
    """
    headers: List[str] = []
    rows: List[Dict[str, str]] = []

    # Extract headers from thead first
    thead = table_element.find("thead")
    headers = _extract_headers_from_thead(thead)

    # Fallback: if thead is empty or missing, use first tr
    # This handles edge case where thead exists but is empty
    if not headers:
        headers = _extract_headers_from_first_row(table_element)

    # Extract body rows
    tbody = table_element.find("tbody") or table_element
    for tr in tbody.find_all("tr"):
        cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
        if cells and cells != headers:  # Skip header row if in tbody
            row_dict = _cells_to_dict(headers, cells)
            rows.append(row_dict)

    if not headers and not rows:
        return None

    # Create compact JSON
    table_data = {"headers": headers, "rows": rows}
    raw_json = json.dumps(table_data, separators=(",", ":"))

    return {
        "headers": headers,
        "rows": rows,
        "raw_json": raw_json,
    }


def _cells_to_dict(headers: List[str], cells: List[str]) -> Dict[str, str]:
    """
    Convert cell list to dictionary using headers as keys.

    Handles mismatched cell/header counts by using col_N keys for extra cells.

    Pure function: No side effects.

    Args:
        headers: List of column header strings
        cells: List of cell values

    Returns:
        Dictionary mapping headers to cell values

    Examples:
        >>> _cells_to_dict(['A', 'B'], ['1', '2'])
        {'A': '1', 'B': '2'}

        >>> _cells_to_dict(['A'], ['1', '2', '3'])
        {'A': '1', 'col_1': '2', 'col_2': '3'}
    """
    result: Dict[str, str] = {}
    for i, cell in enumerate(cells):
        key = headers[i] if i < len(headers) else f"col_{i}"
        result[key] = cell
    return result
