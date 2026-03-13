"""
QA Defects Orchestration - Phase 6: Report Generation

This module implements the report generation phase of the orchestrator.
It uses PURE PYTHON CODE (not LLM) to render FeatureReport to markdown.

DESIGN DECISIONS:
- Code-Based: Report generation uses direct Python code instead of LLM agents
- Determinism: Report formatting is a deterministic transformation
- Speed: Direct code execution is significantly faster than LLM calls
- Cost: Zero LLM tokens consumed for report generation

Design Reference: docs/14_TDD_PHASE_6_REPORT_GENERATION.md

STATUS: ✅ IMPLEMENTED
"""

import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsReportConfig,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.report_renderers.markdown_renderer import (
    render_feature_report_to_markdown,
)
from qm_app.utils.logger import app_logger as logger


# =============================================================================
# Result Types
# =============================================================================


@dataclass(frozen=True)
class ReportResult:
    """
    Result of report generation phase.

    Immutable dataclass containing the report output and file path.

    Attributes:
        success: Whether report generation succeeded
        markdown: The generated report content
        file_path: Path where report was saved
        error: Error message if generation failed
    """

    success: bool
    markdown: Optional[str] = None
    file_path: Optional[Path] = None
    error: Optional[str] = None


# =============================================================================
# Filename Generation (Pure Functions)
# =============================================================================


def generate_report_filename(
    feature_id: str,
    config: QADefectsReportConfig,
    format_extension: str = "md",
    timestamp: Optional[datetime] = None,
) -> str:
    """
    Generate unique report filename.

    Format: {prefix}_{feature_id}_{timestamp}.{ext}
    Example: qa_risk_report_BCDA-7522_20260120_123456.md

    Args:
        feature_id: Feature/Epic ID from report
        config: Report configuration
        format_extension: File extension (md, html, csv)
        timestamp: Optional datetime for deterministic testing.
                   If None, uses datetime.now().

    Returns:
        Generated filename string

    Note:
        The optional timestamp parameter enables deterministic testing
        by allowing tests to assert exact filenames without mocking.
    """
    parts = [config.filename_prefix, feature_id]

    if config.include_timestamp_in_filename:
        ts = timestamp or datetime.now()
        ts_str = ts.strftime("%Y%m%d_%H%M%S")
        parts.append(ts_str)

    filename = "_".join(parts)
    return f"{filename}.{format_extension}"


def resolve_output_path(
    filename: str,
    config: QADefectsReportConfig,
) -> Path:
    """
    Resolve full output path for report file.

    Args:
        filename: Generated filename
        config: Report configuration

    Returns:
        Full Path object for output file
    """
    output_dir = config.get_expanded_output_directory()
    return output_dir / filename


# =============================================================================
# File Writer (Atomic Write)
# =============================================================================


def write_report_to_file(
    content: str,
    output_path: Path,
) -> Path:
    """
    Write report content to file atomically.

    Uses temp file + rename pattern for atomic write.
    This ensures that readers never see a partially-written file.

    Args:
        content: Report content to write
        output_path: Target file path

    Returns:
        Path to written file

    Raises:
        OSError: If directory creation or file write fails
        PermissionError: If insufficient permissions
    """
    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Write to temp file first, then rename (atomic on most systems)
    temp_fd, temp_path = tempfile.mkstemp(
        suffix=output_path.suffix,
        dir=output_path.parent,
    )

    try:
        with os.fdopen(temp_fd, "w", encoding="utf-8") as f:
            f.write(content)

        # Atomic rename (overwrites existing file)
        os.replace(temp_path, output_path)
        return output_path

    except Exception:
        # Clean up temp file on error
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        raise


# =============================================================================
# Configuration Loader
# =============================================================================


def _get_report_config() -> QADefectsReportConfig:
    """Load report configuration from config service."""
    config_service = get_config_service()
    return QADefectsReportConfig.from_config(config_service)


# =============================================================================
# Phase Implementation
# =============================================================================


async def generate_report_phase(
    report: FeatureReport,
    output_directory: Optional[str] = None,
) -> ReportResult:
    """
    Phase 6: Generate and save report from FeatureReport.

    This phase:
    1. Loads report configuration
    2. Renders FeatureReport to markdown (using pure Python code)
    3. Writes output to file atomically

    Args:
        report: Synthesized FeatureReport from Phase 5
        output_directory: Optional override for output directory

    Returns:
        ReportResult with markdown content and file path
    """
    try:
        config = _get_report_config()

        # Override output directory if provided
        if output_directory:
            config = QADefectsReportConfig(
                output_format=config.output_format,
                output_directory=output_directory,
                include_risk_emoji=config.include_risk_emoji,
                include_risk_matrix_table=config.include_risk_matrix_table,
                include_grouped_recommendations=config.include_grouped_recommendations,
                max_defects_in_flat_view=config.max_defects_in_flat_view,
                filename_prefix=config.filename_prefix,
                include_timestamp_in_filename=config.include_timestamp_in_filename,
            )

        # Render report using pure Python code (no LLM)
        markdown_content = render_feature_report_to_markdown(report, config)

        # Generate filename and path
        filename = generate_report_filename(
            feature_id=report.feature_id,
            config=config,
            format_extension="md",
        )
        output_path = resolve_output_path(filename, config)

        # Write to file atomically
        written_path = write_report_to_file(markdown_content, output_path)

        logger.info(f"Report generated successfully: {written_path}")

        return ReportResult(
            success=True,
            markdown=markdown_content,
            file_path=written_path,
        )

    except PermissionError as e:
        error_msg = f"Permission denied writing report: {str(e)}"
        logger.error(error_msg)
        return ReportResult(success=False, error=error_msg)

    except OSError as e:
        error_msg = f"Failed to write report file: {str(e)}"
        logger.error(error_msg)
        return ReportResult(success=False, error=error_msg)

    except Exception as e:
        error_msg = f"Report generation failed: {str(e)}"
        logger.error(error_msg)
        return ReportResult(success=False, error=error_msg)


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Result types
    "ReportResult",
    # Pure functions
    "generate_report_filename",
    "resolve_output_path",
    "write_report_to_file",
    # Phase entry point
    "generate_report_phase",
]
