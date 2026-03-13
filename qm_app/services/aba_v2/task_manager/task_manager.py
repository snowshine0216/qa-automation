"""
Async task manager for ABA long-running operations.
Stores task status in Redis/cache with progress updates.
"""

# Standard library
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

# Third-party
from django.core.cache import cache

# Local
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TaskProgress:
    """Immutable progress update"""
    status: TaskStatus
    progress: int  # 0-100
    message: str
    current_stage: str
    stage_number: int
    total_stages: int
    timestamp: datetime
    error: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    logs: Optional[List[str]] = None


class ABATaskManager:
    """Manages async task lifecycle for ABA operations."""

    TASK_TTL = 7200  # 2 hours (task state retention)
    CACHE_PREFIX = "aba_task:"
    MAX_LOG_ENTRIES = 500  # Increased for detailed logging

    @classmethod
    def create_task(cls, task_id: str, task_type: str) -> None:
        """Initialize a new task."""
        logger.info("Creating task", extra={'task_id': task_id, 'task_type': task_type})
        progress = TaskProgress(
            status=TaskStatus.PENDING,
            progress=0,
            message="Task created, waiting to start...",
            current_stage="initialization",
            stage_number=0,
            total_stages=5,
            timestamp=datetime.now(),
            logs=[]
        )
        cls._store(task_id, progress)

    @classmethod
    def log_message(cls, task_id: str, message: str, level: str = "INFO") -> None:
        """
        Append a log message without updating progress.
        Use this for detailed logging within long-running operations.

        Args:
            task_id: The task identifier
            message: Log message to append
            level: Log level (INFO, DEBUG, WARNING, ERROR)
        """
        current = cls.get_status(task_id)
        if not current:
            return

        logs = current.logs or []
        timestamp = datetime.now().strftime('%H:%M:%S')

        # Format with level for visual distinction in console
        if level == "ERROR":
            formatted = f"[{timestamp}] ❌ {message}"
        elif level == "WARNING":
            formatted = f"[{timestamp}] ⚠️ {message}"
        elif level == "DEBUG":
            formatted = f"[{timestamp}] 🔍 {message}"
        else:
            formatted = f"[{timestamp}] ℹ️ {message}"

        logs.append(formatted)
        logs = logs[-cls.MAX_LOG_ENTRIES:]

        # Update only logs, preserve other state
        progress = TaskProgress(
            status=current.status,
            progress=current.progress,
            message=current.message,
            current_stage=current.current_stage,
            stage_number=current.stage_number,
            total_stages=current.total_stages,
            timestamp=datetime.now(),
            error=current.error,
            result=current.result,
            logs=logs
        )
        cls._store(task_id, progress)

    @classmethod
    def create_progress_callback(cls, task_id: str, base_progress: int, progress_range: int, stage: str):
        """
        Create a callback function for sub-task progress updates.

        This allows services to report granular progress without knowing
        about the task manager directly.

        Args:
            task_id: The task identifier
            base_progress: Starting progress percentage for this stage
            progress_range: How much progress this stage covers (e.g., 15 for 15%)
            stage: Current stage name

        Returns:
            Callback function: (current: int, total: int, message: str) -> None

        Example:
            # For a stage that runs from 45% to 60% (15% range):
            callback = ABATaskManager.create_progress_callback(task_id, 45, 15, 'prepare_analysis')

            # In the service:
            for i, item in enumerate(items):
                process(item)
                callback(i + 1, len(items), f"Processing item {i + 1}/{len(items)}")
        """
        def progress_callback(current: int, total: int, message: str):
            if total > 0:
                sub_progress = (current / total) * progress_range
                overall_progress = int(base_progress + sub_progress)
            else:
                overall_progress = base_progress

            # Log the detailed message
            cls.log_message(task_id, message)

            # Update progress percentage
            current_state = cls.get_status(task_id)
            if current_state:
                progress_data = TaskProgress(
                    status=TaskStatus.RUNNING,
                    progress=overall_progress,
                    message=message,
                    current_stage=stage,
                    stage_number=current_state.stage_number,
                    total_stages=current_state.total_stages,
                    timestamp=datetime.now(),
                    logs=current_state.logs
                )
                cls._store(task_id, progress_data)

        return progress_callback

    @classmethod
    def update_progress(
        cls,
        task_id: str,
        progress: int,
        message: str,
        stage: str,
        stage_number: int,
        total_stages: int = 5
    ) -> None:
        """Update task progress."""
        current = cls.get_status(task_id)
        logs = current.logs if current else []
        logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")

        # Keep last N log entries
        logs = logs[-cls.MAX_LOG_ENTRIES:]

        logger.debug("Task progress update", extra={
            'task_id': task_id,
            'progress': progress,
            'stage': stage,
            'stage_number': stage_number
        })

        progress_data = TaskProgress(
            status=TaskStatus.RUNNING,
            progress=progress,
            message=message,
            current_stage=stage,
            stage_number=stage_number,
            total_stages=total_stages,
            timestamp=datetime.now(),
            logs=logs
        )
        cls._store(task_id, progress_data)

    @classmethod
    def complete_task(cls, task_id: str, result: Dict = None) -> None:
        """Mark task as completed."""
        current = cls.get_status(task_id)
        logs = current.logs if current else []
        logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] Task completed successfully")

        logger.info("Task completed", extra={'task_id': task_id, 'result_keys': list(result.keys()) if result else []})

        progress = TaskProgress(
            status=TaskStatus.COMPLETED,
            progress=100,
            message="All stages completed successfully",
            current_stage="completed",
            stage_number=current.total_stages if current else 5,
            total_stages=current.total_stages if current else 5,
            timestamp=datetime.now(),
            result=result,
            logs=logs
        )
        cls._store(task_id, progress)

    @classmethod
    def fail_task(cls, task_id: str, error: str, stage: str = None) -> None:
        """Mark task as failed."""
        current = cls.get_status(task_id)
        logs = current.logs if current else []
        logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] ERROR: {error}")

        logger.error("Task failed", extra={
            'task_id': task_id,
            'error': error,
            'stage': stage or (current.current_stage if current else "unknown")
        })

        progress = TaskProgress(
            status=TaskStatus.FAILED,
            progress=current.progress if current else 0,
            message=f"Task failed: {error}",
            current_stage=stage or (current.current_stage if current else "unknown"),
            stage_number=current.stage_number if current else 0,
            total_stages=current.total_stages if current else 5,
            timestamp=datetime.now(),
            error=error,
            logs=logs
        )
        cls._store(task_id, progress)

    @classmethod
    def get_status(cls, task_id: str) -> Optional[TaskProgress]:
        """Get current task status."""
        key = f"{cls.CACHE_PREFIX}{task_id}"
        data = cache.get(key)
        if data:
            # Reconstruct TaskStatus enum from string
            data['status'] = TaskStatus(data['status'])
            data['timestamp'] = datetime.fromisoformat(data['timestamp'])
            return TaskProgress(**data)
        return None

    @classmethod
    def _store(cls, task_id: str, progress: TaskProgress) -> None:
        """Store progress in cache."""
        key = f"{cls.CACHE_PREFIX}{task_id}"
        data = {
            'status': progress.status.value,
            'progress': progress.progress,
            'message': progress.message,
            'current_stage': progress.current_stage,
            'stage_number': progress.stage_number,
            'total_stages': progress.total_stages,
            'timestamp': progress.timestamp.isoformat(),
            'error': progress.error,
            'result': progress.result,
            'logs': progress.logs
        }
        cache.set(key, data, timeout=cls.TASK_TTL)
