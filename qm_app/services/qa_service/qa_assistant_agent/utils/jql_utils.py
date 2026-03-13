"""JQL query construction utilities."""


def build_jql_from_template(
    template: str,
    resolved_start: str,
    resolved_end: str
) -> str:
    """
    Build JQL query from template with date placeholders.

    Args:
        template: JQL template with {resolved_start} and {resolved_end} placeholders
        resolved_start: Start date (YYYY-MM-DD)
        resolved_end: End date (YYYY-MM-DD)

    Returns:
        Formatted JQL query string (single line)

    Example:
        >>> template = "status = Done AND resolved >= {resolved_start}"
        >>> build_jql_from_template(template, "2025-12-01", "2025-12-07")
        'status = Done AND resolved >= 2025-12-01'
    """
    return template.format(
        resolved_start=resolved_start,
        resolved_end=resolved_end
    ).strip().replace('\n', ' ')
