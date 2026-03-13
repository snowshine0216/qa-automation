"""
Figma URL Parser - Pure functions for parsing Figma URLs.

Supports:
- https://www.figma.com/file/{file_key}/{title}
- https://www.figma.com/design/{file_key}/{title}
- https://www.figma.com/file/{file_key}?node-id={node_id}
- https://www.figma.com/proto/{file_key}/...
- Raw file_key string
"""

import re
from urllib.parse import urlparse, parse_qs

from qm_app.services.figma_service.models.figma_response_models import ParsedFigmaUrl


# Regex patterns for Figma URLs
FIGMA_FILE_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?figma\.com/"
    r"(?:file|design|proto)/([a-zA-Z0-9]+)"
)
FIGMA_NODE_ID_PATTERN = re.compile(r"(\d+-\d+)")
# File keys are alphanumeric and typically 10-30 characters
FILE_KEY_PATTERN = re.compile(r"^[a-zA-Z0-9]{10,30}$")


def parse_figma_url(url_or_key: str) -> ParsedFigmaUrl:
    """
    Parse Figma URL or file key into structured components.

    Pure function: No side effects, deterministic output.

    Args:
        url_or_key: Full Figma URL or raw file key

    Returns:
        ParsedFigmaUrl with file_key, node_ids, etc.

    Raises:
        ValueError: If URL/key is invalid

    Examples:
        >>> parse_figma_url("https://figma.com/file/abc123/MyDesign?node-id=1-2")
        ParsedFigmaUrl(file_key='abc123', node_ids=['1-2'], ...)

        >>> parse_figma_url("abc123XYZ789012345678")
        ParsedFigmaUrl(file_key='abc123XYZ789012345678', node_ids=[], ...)
    """
    url_or_key = url_or_key.strip()

    if not url_or_key:
        raise ValueError("Invalid Figma URL or file key: empty string")

    # Check if it's a raw file key (22 alphanumeric chars)
    if FILE_KEY_PATTERN.match(url_or_key):
        return ParsedFigmaUrl(file_key=url_or_key)

    # Parse as URL
    match = FIGMA_FILE_PATTERN.search(url_or_key)
    if not match:
        raise ValueError(f"Invalid Figma URL or file key: {url_or_key}")

    file_key = match.group(1)
    is_prototype = "/proto/" in url_or_key

    # Extract node IDs from query params
    parsed = urlparse(url_or_key)
    query_params = parse_qs(parsed.query)
    node_ids = _extract_node_ids(query_params)

    return ParsedFigmaUrl(
        file_key=file_key,
        node_ids=node_ids,
        is_prototype=is_prototype,
    )


def _extract_node_ids(query_params: dict) -> list[str]:
    """Extract node IDs from query parameters."""
    node_id_param = query_params.get("node-id", [])
    if not node_id_param:
        return []

    # Node IDs can be comma-separated
    raw_ids = ",".join(node_id_param)
    return [nid.strip() for nid in raw_ids.split(",") if nid.strip()]


def is_valid_figma_url(url: str) -> bool:
    """Check if a string is a valid Figma URL or file key."""
    try:
        parse_figma_url(url)
        return True
    except ValueError:
        return False
