"""
Visual Diff Report Generator Module
Refactored into separate focused modules for better maintainability
"""

from .report_generator import (
    ReportGeneratorService,
    summarize_and_classify_grouped_results,
)
from .statistics_calculator import StatisticsCalculator

__all__ = [
    "ReportGeneratorService",
    "summarize_and_classify_grouped_results",
    "StatisticsCalculator",
]
