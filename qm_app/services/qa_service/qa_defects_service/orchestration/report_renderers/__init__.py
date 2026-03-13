"""
Report Renderers Package

Contains renderer implementations for different output formats:
- MarkdownRenderer: Renders FeatureReport to markdown format
- HTMLRenderer: (Future) Renders to HTML
- CSVRenderer: (Future) Renders to CSV

Design Reference: docs/14_TDD_PHASE_6_REPORT_GENERATION.md
"""

from qm_app.services.qa_service.qa_defects_service.orchestration.report_renderers.markdown_renderer import (
    render_feature_report_to_markdown,
    render_defect_detail_section,
    render_category_section,
    render_flat_defects_section,
    render_categorized_defects_section,
    render_list_as_bullets,
    escape_markdown_table_cell,
)

__all__ = [
    "render_feature_report_to_markdown",
    "render_defect_detail_section",
    "render_category_section",
    "render_flat_defects_section",
    "render_categorized_defects_section",
    "render_list_as_bullets",
    "escape_markdown_table_cell",
]
