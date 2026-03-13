"""
Markdown Report Renderer

Pure functions for rendering FeatureReport to markdown format.
No side effects, no LLM calls - deterministic transformation only.

DESIGN DECISIONS:
- Pure Code: Report generation uses direct Python code instead of LLM
- Determinism: Report formatting is a deterministic transformation
- Speed: Direct code execution is significantly faster than LLM calls
- Cost: Zero LLM tokens consumed for report generation

Design Reference: docs/14_TDD_PHASE_6_REPORT_GENERATION.md

Supports two output modes:
- Flat Mode: When report.is_categorized is False (< categorize_threshold defects)
- Categorized Mode: When report.is_categorized is True (>= categorize_threshold defects)
"""

from datetime import datetime
from typing import List, Optional

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
    RiskDistribution,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    CategoryAnalysisResult,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsReportConfig,
)


# =============================================================================
# Priority and Risk Sorting
# =============================================================================


# Priority order mapping (lower = higher priority)
PRIORITY_SORT_ORDER: dict[str, int] = {
    "Critical": 1,
    "Highest": 1,
    "High": 2,
    "Medium": 3,
    "Normal": 3,
    "Low": 4,
    "Lowest": 5,
}

# Risk level order mapping (lower = higher risk)
# DefectSummary uses uppercase: HIGH, MEDIUM, LOW
RISK_SORT_ORDER: dict[str, int] = {
    "HIGH": 1,
    "MEDIUM": 2,
    "LOW": 3,
}


def get_priority_sort_key(priority: str) -> int:
    """
    Get sort key for priority (lower = higher priority).

    Args:
        priority: Jira priority string

    Returns:
        Integer sort key (1-5, 99 for unknown)
    """
    return PRIORITY_SORT_ORDER.get(priority, 99)


def get_risk_sort_key(risk_level: str) -> int:
    """
    Get sort key for risk level (lower = higher risk).

    Args:
        risk_level: Risk level string (HIGH/MEDIUM/LOW)

    Returns:
        Integer sort key (1-3, 99 for unknown)
    """
    return RISK_SORT_ORDER.get(risk_level.upper(), 99)


def sort_defects_by_priority_risk(
    defects: List[DefectSummary],
) -> List[DefectSummary]:
    """
    Sort defects by priority (primary) then risk level (secondary).

    Immutable: returns a new sorted list without modifying input.

    Args:
        defects: List of DefectSummary objects

    Returns:
        New sorted list of DefectSummary objects
    """
    return sorted(
        defects,
        key=lambda d: (
            get_priority_sort_key(d.priority),
            get_risk_sort_key(d.risk_level),
        ),
    )


# =============================================================================
# Markdown Escape Functions
# =============================================================================


def escape_markdown_table_cell(text: Optional[str]) -> str:
    """
    Escape special characters for markdown table cells.

    Escapes:
    - Pipe characters (|) which break table structure
    - Backticks (`) which trigger code formatting
    - Newlines which break table rows

    Preserves emojis without modification.

    Args:
        text: Raw text to escape

    Returns:
        Escaped text safe for markdown table cells
    """
    if not text:
        return ""
    return text.replace("|", "\\|").replace("`", "\\`").replace("\n", " ")


def render_list_as_bullets(items: List[str], indent: int = 0) -> str:
    """
    Render a list of items as bullet points.

    Args:
        items: List of strings to render as bullets
        indent: Number of spaces for indentation (for nested lists)

    Returns:
        Markdown bullet list string, or "N/A" if empty
    """
    if not items:
        return "N/A"

    prefix = " " * indent
    return "\n".join(f"{prefix}- {item}" for item in items)


# =============================================================================
# Defect Section Rendering
# =============================================================================


def render_defect_detail_section(
    defect: DefectSummary,
    include_emoji: bool = True,
) -> str:
    """
    Render detailed defect section with bullets for areas_to_explore and test_suggestions.

    Used in flat mode to show actionable insights as bullet lists.

    Args:
        defect: DefectSummary object
        include_emoji: Whether to include risk emoji

    Returns:
        Markdown section for the defect details
    """
    risk_emoji = defect.get_risk_emoji() if include_emoji else ""
    risk_display = f"{risk_emoji} {defect.risk_level.capitalize()}"

    lines = [
        f"### {defect.issue_key}: {defect.title}",
        "",
        f"- **Status**: {defect.status}",
        f"- **Priority**: {defect.priority}",
        f"- **Assignee**: {defect.assignee or 'Unassigned'}",
        f"- **Risk Level**: {risk_display}",
        f"- **Why Risky**: {defect.risk_reasoning}",
        "",
        "**Areas to Explore:**",
    ]

    if defect.areas_to_explore:
        for area in defect.areas_to_explore:
            lines.append(f"- {area}")
    else:
        lines.append("- N/A")

    lines.append("")
    lines.append("**Test Suggestions:**")

    if defect.test_suggestions:
        for suggestion in defect.test_suggestions:
            lines.append(f"- {suggestion}")
    else:
        lines.append("- N/A")

    lines.append("")
    return "\n".join(lines)


def render_category_section(
    category: CategoryAnalysisResult,
    include_emoji: bool = True,
) -> str:
    """
    Render a single category section with its defects in table format.

    Used in categorized mode to display defects grouped by category.

    Args:
        category: CategoryAnalysisResult with category-level analysis and defects
        include_emoji: Whether to include risk emoji

    Returns:
        Markdown section for the category
    """
    risk_emoji = category.get_risk_emoji() if include_emoji else ""
    risk_display = f"{risk_emoji} {category.category_risk_level}"

    lines = [
        f"### {category.category_name} {risk_emoji}",
        "",
        f"**Risk Level**: {risk_display}",
        f"**Summary**: {category.category_summary}",
        f"**Defect Count**: {category.total_defects} (High: {category.high_risk_count}, Medium: {category.medium_risk_count}, Low: {category.low_risk_count})",
        "",
    ]

    # Key testing areas as bullets
    if category.key_testing_areas:
        lines.append("**Key Testing Areas:**")
        for area in category.key_testing_areas:
            lines.append(f"- {area}")
        lines.append("")

    # Render defects as a table
    if category.defects:
        lines.append("**Defects in this Category:**")
        lines.append("")
        lines.append(render_flat_defects_table_header())

        for defect in category.defects:
            lines.append(render_defect_to_table_row(defect, include_emoji))

        lines.append("")

    return "\n".join(lines)


def render_defect_to_table_row(
    defect: DefectSummary,
    include_emoji: bool = True,
) -> str:
    """
    Render a single defect as a markdown table row.

    Args:
        defect: DefectSummary object
        include_emoji: Whether to include risk emoji

    Returns:
        Markdown table row string
    """
    risk_emoji = defect.get_risk_emoji() if include_emoji else ""
    risk_display = f"{risk_emoji} {defect.risk_level.capitalize()}"

    # Escape special characters for table cells
    summary = escape_markdown_table_cell(defect.title)
    why_risky = escape_markdown_table_cell(defect.risk_reasoning)
    area = escape_markdown_table_cell(
        ", ".join(defect.areas_to_explore) if defect.areas_to_explore else "N/A"
    )

    return f"| {defect.issue_key} | {summary} | {defect.status} | {risk_display} | {why_risky} | {area} |"


def render_flat_defects_table_header() -> str:
    """
    Return the markdown table header for the QA Risk & Exploration Matrix.

    Returns:
        Markdown table header string
    """
    return (
        "| Issue Key | Summary | Status | Risk Level | Why Risky? | Area to Explore |\n"
        "|:----------|:--------|:-------|:-----------|:-----------|:----------------|"
    )


def render_flat_defects_section(
    defects: List[DefectSummary],
    include_emoji: bool = True,
) -> str:
    """
    Render flat defects list as a markdown table.

    Used when report.is_categorized is False (< categorize_threshold defects).

    Args:
        defects: List of DefectSummary objects (pre-sorted)
        include_emoji: Whether to include risk emoji

    Returns:
        Markdown section for all defects in table format
    """
    lines = [
        "## 2. QA Risk & Exploration Matrix\n",
        render_flat_defects_table_header(),
    ]

    for defect in defects:
        lines.append(render_defect_to_table_row(defect, include_emoji))

    lines.append("")  # Add trailing newline
    return "\n".join(lines)


def render_categorized_defects_section(
    categories: List[CategoryAnalysisResult],
    include_emoji: bool = True,
) -> str:
    """
    Render categorized defects with category-level grouping.

    Used when report.is_categorized is True (>= categorize_threshold defects).

    Args:
        categories: List of CategoryAnalysisResult objects
        include_emoji: Whether to include risk emoji

    Returns:
        Markdown section for all defects grouped by category
    """
    lines = ["## 2. QA Risk & Exploration Matrix (Categorized)\n"]

    for category in categories:
        lines.append(render_category_section(category, include_emoji))
        lines.append("---\n")

    return "\n".join(lines)


# =============================================================================
# Summary Section Rendering
# =============================================================================


def render_risk_distribution_section(distribution: RiskDistribution) -> str:
    """Render risk distribution summary section."""
    lines = [
        "## Risk Distribution Summary\n",
        "| Risk Level | Count | Issue Keys |",
        "|:-----------|:------|:-----------|",
        f"| 🔴 High | {distribution.high_count} | {', '.join(distribution.high_issue_keys) or 'N/A'} |",
        f"| 🟡 Medium | {distribution.medium_count} | {', '.join(distribution.medium_issue_keys) or 'N/A'} |",
        f"| 🟢 Low | {distribution.low_count} | {', '.join(distribution.low_issue_keys) or 'N/A'} |",
        "",
    ]
    return "\n".join(lines)


def render_critical_risk_areas_section(report: FeatureReport) -> str:
    """Render critical risk areas section."""
    if not report.critical_risk_areas:
        return ""

    lines = ["## Key Testing Recommendations\n"]

    for area in report.critical_risk_areas:
        lines.append(f"### {area.area_name}\n")
        lines.append(f"- {area.details}")
        lines.append(f"- **Related Defects**: {', '.join(area.related_defects) or 'N/A'}")
        lines.append("- **Test Scenarios:**")
        for scenario in area.test_scenarios:
            lines.append(f"  - {scenario}")
        lines.append("")

    return "\n".join(lines)


def render_strategy_phases_section(report: FeatureReport) -> str:
    """Render recommended QA strategy phases section."""
    if not report.recommended_strategy_phases:
        return ""

    lines = ["## Recommended QA Strategy\n"]

    for phase in report.recommended_strategy_phases:
        lines.append(f"### Phase {phase.phase_number}: {phase.name}")
        if phase.description:
            lines.append(f"_{phase.description}_")
        for task in phase.tasks:
            lines.append(f"- {task}")
        lines.append("")

    return "\n".join(lines)


# =============================================================================
# Main Rendering Function
# =============================================================================


def render_feature_report_to_markdown(
    report: FeatureReport,
    config: QADefectsReportConfig,
) -> str:
    """
    Render complete FeatureReport to markdown format.

    Main entry point for markdown rendering.

    OUTPUT MODE DECISION:
    - If report.is_categorized (categorized_defects is populated and non-empty):
      → Output defects grouped by category with category-level summaries
    - Otherwise (flat defects list):
      → Output defects as flat list with individual detail sections

    Args:
        report: Synthesized FeatureReport
        config: Report configuration

    Returns:
        Complete markdown string
    """
    sections: List[str] = []

    # Section 1: Feature Overview
    sections.append(f"# QA Risk & Exploration Matrix: {report.feature_id}\n")
    sections.append("## 1. Feature Overview\n")
    sections.append(f"- **Feature/Epic**: {report.feature_id}")
    sections.append(f"- **Current Status**: {report.current_status}")
    sections.append(f"- **Summary**: {report.feature_summary}")
    sections.append(f"- **Risk Assessment**: {report.overall_risk.to_display_string(config.include_risk_emoji)}")
    sections.append(f"- **Total Defects**: {report.total_defect_count}")
    sections.append("\n---\n")

    # Section 2: Defect Matrix - CONDITIONAL BASED ON is_categorized
    if config.include_risk_matrix_table:
        if report.is_categorized and report.categorized_defects:
            # CATEGORIZED MODE: Output by category
            sections.append(
                render_categorized_defects_section(
                    report.categorized_defects,
                    include_emoji=config.include_risk_emoji,
                )
            )
        else:
            # FLAT MODE: Output flat defect list with bullet details
            sorted_defects = sort_defects_by_priority_risk(report.defects)
            sections.append(
                render_flat_defects_section(
                    sorted_defects,
                    include_emoji=config.include_risk_emoji,
                )
            )
        sections.append("---\n")

    # Section 3: Risk Legend
    sections.append("**Risk Legend:**")
    sections.append("- 🔴 **High**: Complex logic, critical dependency, or known instability")
    sections.append("- 🟡 **Medium**: Moderate complexity or UI changes")
    sections.append("- 🟢 **Low**: Simple text/asset changes or stable code")
    sections.append("\n---\n")

    # Section 4: Critical Risk Areas
    risk_areas_section = render_critical_risk_areas_section(report)
    if risk_areas_section:
        sections.append(risk_areas_section)
        sections.append("---\n")

    # Section 5: Risk Distribution
    distribution = report.risk_distribution or report.compute_risk_distribution()
    sections.append(render_risk_distribution_section(distribution))
    sections.append("---\n")

    # Section 6: QA Strategy
    strategy_section = render_strategy_phases_section(report)
    if strategy_section:
        sections.append(strategy_section)
        sections.append("---\n")

    # Footer
    generated_at = report.generated_at or datetime.now().isoformat()
    sections.append(f"**Generated**: {generated_at}")
    if report.focus_context_used:
        sections.append(f"**Focus Context**: {report.focus_context_used}")

    return "\n".join(sections)


# =============================================================================
# Module Exports
# =============================================================================


__all__ = [
    # Sorting functions
    "get_priority_sort_key",
    "get_risk_sort_key",
    "sort_defects_by_priority_risk",
    # Escape functions
    "escape_markdown_table_cell",
    "render_list_as_bullets",
    # Table rendering (flat mode)
    "render_defect_to_table_row",
    "render_flat_defects_table_header",
    # Section rendering
    "render_defect_detail_section",
    "render_category_section",
    "render_flat_defects_section",
    "render_categorized_defects_section",
    "render_risk_distribution_section",
    "render_critical_risk_areas_section",
    "render_strategy_phases_section",
    # Main renderer
    "render_feature_report_to_markdown",
]
