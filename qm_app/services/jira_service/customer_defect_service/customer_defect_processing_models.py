"""
Data models for customer defect processing.

Defines result models and enums used in the customer defect automation workflow.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Any, Optional
from qm_app.services.jira_service.models.jira_issue_model import JiraIssue


class DefectCategory(str, Enum):
    """Defect processing categories."""
    UNSCHEDULED = "unscheduled"
    URGENT_RESEARCH = "urgent_research"
    FUTURE_RELEASE = "future_release"
    REQUIRES_RCA = "requires_rca"


@dataclass
class DefectProcessingResult:
    """Result of processing a single category."""
    category: DefectCategory
    defects: List[JiraIssue] = field(default_factory=list)
    total_count: int = 0
    assigned_count: int = 0
    unassigned_count: int = 0
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    processing_time_seconds: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary."""
        return {
            'category': self.category.value,
            'defects': [defect.to_dict() for defect in self.defects],
            'total_count': self.total_count,
            'assigned_count': self.assigned_count,
            'unassigned_count': self.unassigned_count,
            'errors': self.errors,
            'warnings': self.warnings,
            'processing_time_seconds': self.processing_time_seconds
        }

    def get_summary(self) -> str:
        """Get human-readable summary."""
        return (
            f"{self.category.value}: {self.total_count} defects, "
            f"{self.assigned_count} assigned, {self.unassigned_count} unassigned"
        )


@dataclass
class BatchProcessingResult:
    """Result of processing multiple categories."""
    results_by_category: Dict[DefectCategory, DefectProcessingResult] = field(default_factory=dict)
    total_defects: int = 0
    total_assigned: int = 0
    total_unassigned: int = 0
    categories_processed: int = 0
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    total_processing_time_seconds: float = 0.0
    errors: List[str] = field(default_factory=list)

    def add_category_result(self, result: DefectProcessingResult) -> None:
        """Add a category result to the batch."""
        self.results_by_category[result.category] = result
        self.total_defects += result.total_count
        self.total_assigned += result.assigned_count
        self.total_unassigned += result.unassigned_count
        self.categories_processed += 1
        self.total_processing_time_seconds += result.processing_time_seconds

    def to_dict(self) -> Dict[str, Any]:
        """Convert batch result to dictionary."""
        return {
            'results_by_category': {
                category.value: result.to_dict()
                for category, result in self.results_by_category.items()
            },
            'total_defects': self.total_defects,
            'total_assigned': self.total_assigned,
            'total_unassigned': self.total_unassigned,
            'categories_processed': self.categories_processed,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'total_processing_time_seconds': self.total_processing_time_seconds,
            'errors': self.errors
        }

    def get_summary(self) -> str:
        """Get human-readable summary."""
        return (
            f"Processed {self.categories_processed} categories, "
            f"{self.total_defects} total defects, "
            f"{self.total_assigned} assigned, "
            f"{self.total_unassigned} unassigned "
            f"in {self.total_processing_time_seconds:.2f}s"
        )


@dataclass
class ProcessingReport:
    """Comprehensive report for a processing job."""
    job_id: str
    batch_result: BatchProcessingResult
    report_generated_at: str
    excel_file_path: Optional[str] = None
    json_file_path: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary."""
        return {
            'job_id': self.job_id,
            'batch_result': self.batch_result.to_dict(),
            'report_generated_at': self.report_generated_at,
            'excel_file_path': self.excel_file_path,
            'json_file_path': self.json_file_path
        }
