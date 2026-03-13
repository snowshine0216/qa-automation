"""
ETL Data Models

Data models for ETL service including execution modes, parts, results, and progress tracking.
Designed for both synchronous and asynchronous (Celery) execution patterns.

Usage:
    from qm_app.services.db_service.models import (
        EtlExecutionMode,
        EtlPart,
        EtlPartResult,
        EtlExecutionResult,
        EtlTaskStage,
        EtlProgressUpdate,
        EtlTaskRequest,
    )

Design Reference: ETL_DECOUPLING_TDD_PLAN.md
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime


class EtlExecutionMode(str, Enum):
    """ETL execution mode."""
    LEGACY = "legacy"  # Original monolithic procedure via EXEC
    NEW = "new"        # New decoupled client-side SQL execution (default)


class EtlPart(str, Enum):
    """ETL part to execute (for new mode only)."""
    ALL = "all"           # Execute both parts
    BUILD_SUMMARY = "build"    # Part 1: TABA_EXE_BUILD
    TEST_RESULTS = "results"   # Part 2: TEST_RESULT_ITEM_2


class EtlTaskStage(str, Enum):
    """ETL task execution stage for progress tracking."""
    PENDING = "pending"           # Task queued
    INITIALIZING = "initializing"  # Setting up connection
    UTILITY = "utility"           # Executing shared utility SQL
    BUILD_SUMMARY = "build_summary"  # Part 1
    TEST_RESULTS = "test_results"    # Part 2
    COMPLETED = "completed"       # Task finished
    FAILED = "failed"             # Task failed
    TIMEOUT = "timeout"           # Task timed out


@dataclass
class EtlPartResult:
    """Result for a single ETL part execution."""
    part_name: str
    success: bool
    execution_time_seconds: float
    rows_affected: Optional[int]
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'part_name': self.part_name,
            'success': self.success,
            'execution_time_seconds': round(self.execution_time_seconds, 2),
            'rows_affected': self.rows_affected,
            'error_message': self.error_message,
        }


@dataclass
class EtlExecutionResult:
    """Enhanced result of an ETL execution with mode and part support."""
    success: bool
    procedure_name: str
    execution_mode: str
    execution_time_seconds: float
    rows_affected: Optional[int]
    started_at: datetime
    completed_at: datetime
    error_message: Optional[str] = None
    result_data: Optional[List[Any]] = None
    part_results: Optional[List[EtlPartResult]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary for API response."""
        result = {
            'success': self.success,
            'procedure_name': self.procedure_name,
            'execution_mode': self.execution_mode,
            'execution_time_seconds': round(self.execution_time_seconds, 2),
            'rows_affected': self.rows_affected,
            'started_at': self.started_at.isoformat(),
            'completed_at': self.completed_at.isoformat(),
            'error_message': self.error_message,
        }
        if self.part_results:
            result['part_results'] = [pr.to_dict() for pr in self.part_results]
        return result


@dataclass
class EtlProgressUpdate:
    """Progress update for ETL task execution."""
    stage: EtlTaskStage
    progress_percent: float
    message: str
    current_part: Optional[int] = None
    total_parts: int = 2
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Celery state meta."""
        return {
            'stage': self.stage.value,
            'percent': self.progress_percent,
            'message': self.message,
            'current_part': self.current_part,
            'total_parts': self.total_parts,
            'error_message': self.error_message,
        }

    def to_celery_state(self) -> str:
        """Map stage to Celery state for task.update_state()."""
        stage_to_state = {
            EtlTaskStage.PENDING: 'PENDING',
            EtlTaskStage.INITIALIZING: 'STARTED',
            EtlTaskStage.UTILITY: 'EXECUTING',
            EtlTaskStage.BUILD_SUMMARY: 'EXECUTING',
            EtlTaskStage.TEST_RESULTS: 'EXECUTING',
            EtlTaskStage.COMPLETED: 'SUCCESS',
            EtlTaskStage.FAILED: 'FAILURE',
            EtlTaskStage.TIMEOUT: 'TIMEOUT',
        }
        return stage_to_state.get(self.stage, 'STARTED')

    @classmethod
    def started(cls, total_parts: int = 2) -> 'EtlProgressUpdate':
        """Create a started progress update."""
        return cls(
            stage=EtlTaskStage.INITIALIZING,
            progress_percent=0.0,
            message="Initializing ETL execution",
            current_part=0,
            total_parts=total_parts
        )

    @classmethod
    def executing_utility(cls, total_parts: int = 2) -> 'EtlProgressUpdate':
        """Create utility execution progress update."""
        return cls(
            stage=EtlTaskStage.UTILITY,
            progress_percent=5.0,
            message="Creating shared temp tables",
            current_part=0,
            total_parts=total_parts
        )

    @classmethod
    def executing_part(cls, part_name: str, current_part: int, total_parts: int) -> 'EtlProgressUpdate':
        """Create an executing part progress update."""
        stage = EtlTaskStage.BUILD_SUMMARY if current_part == 1 else EtlTaskStage.TEST_RESULTS
        # Calculate percent: utility=5%, each part gets equal share of remaining 95%
        part_share = 95.0 / total_parts
        percent = 5.0 + (current_part - 1) * part_share + 5.0  # Start of part execution
        return cls(
            stage=stage,
            progress_percent=min(percent, 95.0),
            message=f"Executing Part {current_part}: {part_name}",
            current_part=current_part,
            total_parts=total_parts
        )

    @classmethod
    def part_completed(cls, part_name: str, current_part: int, total_parts: int) -> 'EtlProgressUpdate':
        """Create a part completed progress update."""
        stage = EtlTaskStage.BUILD_SUMMARY if current_part == 1 else EtlTaskStage.TEST_RESULTS
        part_share = 95.0 / total_parts
        percent = 5.0 + current_part * part_share
        return cls(
            stage=stage,
            progress_percent=min(percent, 100.0),
            message=f"Part {current_part} ({part_name}) completed",
            current_part=current_part,
            total_parts=total_parts
        )

    @classmethod
    def completed(cls, execution_time: float, rows_affected: int) -> 'EtlProgressUpdate':
        """Create a completed progress update."""
        return cls(
            stage=EtlTaskStage.COMPLETED,
            progress_percent=100.0,
            message=f"ETL completed in {execution_time:.2f}s, {rows_affected} rows affected"
        )

    @classmethod
    def failed(cls, error_message: str) -> 'EtlProgressUpdate':
        """Create a failed progress update."""
        return cls(
            stage=EtlTaskStage.FAILED,
            progress_percent=0.0,
            message="ETL execution failed",
            error_message=error_message
        )

    @classmethod
    def timeout(cls) -> 'EtlProgressUpdate':
        """Create a timeout progress update."""
        return cls(
            stage=EtlTaskStage.TIMEOUT,
            progress_percent=0.0,
            message="ETL execution timed out"
        )


@dataclass
class EtlTaskRequest:
    """Request model for ETL Celery task."""
    mode: str = "new"           # "legacy" or "new"
    part: str = "all"           # "all", "build", or "results"
    procedure_name: Optional[str] = None
    timeout: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to serializable dictionary for Celery."""
        return {
            'mode': self.mode,
            'part': self.part,
            'procedure_name': self.procedure_name,
            'timeout': self.timeout,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EtlTaskRequest':
        """Create from dictionary."""
        return cls(
            mode=data.get('mode', 'new'),
            part=data.get('part', 'all'),
            procedure_name=data.get('procedure_name'),
            timeout=data.get('timeout')
        )
