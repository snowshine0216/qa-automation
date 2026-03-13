# ABA Test Analysis - Async Workflow Enhancement Design Document

## Executive Summary

This document outlines the design for enhancing the ABA Test Analysis page (`/aba/test-analysis/`) to handle long-running jobs (>1 hour) without timeout issues. The enhancement integrates a console panel with real-time progress updates using the proven polling pattern from the Visual Diff feature.

> **Note**: This design follows the Django conventions defined in `.cursor/rules/django-conventions.mdc`, including proper task queue patterns (Celery), DRF serializers for validation, rate limiting, and logging.

---

## Problem Statement

### Current Issues

1. **Request Timeout**: When clicking buttons like "Sync Builds", "Analyze Results", or "Full Workflow", the HTTP request waits for the job to complete synchronously. Jobs can take >1 hour, causing:
   - Browser timeout (typically 5 minutes)
   - Server gateway timeout (typically 30-60 seconds for reverse proxies)
   - User frustration with no progress feedback

2. **No Progress Visibility**: Users cannot see what's happening during long-running operations:
   - No console output showing step-by-step progress
   - No indication of which stage is currently executing
   - No error details until the entire operation fails

3. **Blocking UI**: The current modal-based progress indicator blocks the entire page without meaningful feedback.

### Current Architecture (Problematic)

```
Frontend                        Backend
   │                               │
   │  POST /aba/call-api/          │
   │ ────────────────────────────► │
   │                               │  sync_builds()
   │                               │  sync_tests()
   │        (WAITING 1+ hour)      │  prepare_analysis()
   │                               │  analyze_build()
   │  ◄──────────────────────────  │  generate_report()
   │  Response (or TIMEOUT)        │
   │                               │
```

---

## Proposed Solution

### Architecture Overview

Implement an **async task-based architecture** with **Celery task queue** and **status polling**, following the proven pattern from Visual Diff and Django conventions:

```
Frontend                        Backend                         Celery Worker
   │                               │                                  │
   │  POST /aba/api/start-workflow/│                                  │
   │ ────────────────────────────► │                                  │
   │                               │  Dispatch Celery task            │
   │                               │ ────────────────────────────────►│
   │  ◄──────────────────────────  │                                  │
   │  { task_id: "abc-123" }       │                                  │
   │                               │                                  │
   │  GET /aba/api/task/{id}/status/                  ┌───────────────┴───────────────┐
   │ ────────────────────────────► │                  │ Celery Task (Worker Process)  │
   │  ◄──────────────────────────  │                  │ - sync_builds()               │
   │  { status, progress, msg }    │  Redis/Cache     │ - sync_tests()                │
   │                               │ ◄───────────────►│ - analyze()                   │
   │  (repeat every 2s)            │  Task Status     │ - generate_report()           │
   │ ────────────────────────────► │                  └───────────────────────────────┘
   │  ◄──────────────────────────  │
   │  { status: "completed" }      │
   │                               │
```

> **Important**: Per Django conventions, we use **Celery** for background tasks instead of `threading.Thread`. This provides proper task management, retry mechanisms, and scalability.

### Key Components

#### 1. Backend: Async Task Management Service

**Location**: `qm_app/services/aba_v2/task_manager/`

```python
# task_manager.py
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
from qm_app.utils.logger import get_logger

logger = get_logger(__name__)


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
        logger.info(f"Creating task", extra={'task_id': task_id, 'task_type': task_type})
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
        
        logger.debug(f"Task progress update", extra={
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
        
        logger.info(f"Task completed", extra={'task_id': task_id, 'result_keys': list(result.keys()) if result else []})
        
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
        
        logger.error(f"Task failed", extra={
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
```

#### 2. Backend: Celery Task Definition

**Location**: `qm_app/tasks/aba_tasks.py`

> **Note**: Per Django conventions, we use Celery for background tasks instead of `threading.Thread`.

```python
# aba_tasks.py
"""
Celery tasks for ABA long-running operations.

Note: Uses async_to_sync from asgiref (Django's async utilities) instead of
manual event loop management. This is the recommended pattern per Django conventions.
"""

# Third-party
from celery import shared_task

# Local
from qm_app.services.aba_v2.task_manager import ABATaskManager
from qm_app.services.aba_v2.aba_migration.inc_sync import (
    incremental_sync_taba_exe_build,
    incremental_sync_test_result_item
)
from qm_app.services.aba_v2.ana_prepare.preparation_main import PreparationMain
from qm_app.services.aba_v2.aba_analyze.analyze_build import AnalyzeBuild
from qm_app.services.aba_v2.aba_analyze.prepare_report_data import PrepareReportData
from qm_app.utils.generate_test_summary_report import generate_test_summary_report
from qm_app.utils.logger import get_logger

logger = get_logger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def run_full_workflow_task(self, build_number: str, consolidate_status: int = 0):
    """
    Celery task for full ABA workflow execution.
    
    Uses async_to_sync from asgiref per Django conventions instead of
    manual event loop management (asyncio.new_event_loop is not recommended).
    
    Progress breakdown:
        Stage 1 (Sync Builds):      0-20%   (20% range)
        Stage 2 (Sync Tests):      20-40%   (20% range)
        Stage 3 (RAG Storage):     40-60%   (20% range) - TIME CONSUMING
        Stage 4 (Build Analysis):  60-85%   (25% range) - TIME CONSUMING
        Stage 5 (Report Gen):      85-100%  (15% range)
    
    Args:
        build_number: The build number string (e.g., '11.5.0100.0057')
        consolidate_status: Consolidation status flag
    """
    from asgiref.sync import async_to_sync
    
    task_id = self.request.id
    logger.info(f"Starting full workflow task", extra={
        'task_id': task_id,
        'build_number': build_number,
        'consolidate_status': consolidate_status
    })
    
    # Initialize task tracking
    ABATaskManager.create_task(task_id, 'full_workflow')
    
    try:
        # ============================================================
        # Stage 1: Sync Builds (0-20%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 0, f"Starting build sync for build {build_number}...",
            'sync_builds', 1, 5
        )
        ABATaskManager.log_message(task_id, f"Fetching build metadata from Jenkins...")
        
        synced_builds, tracker = incremental_sync_taba_exe_build(
            start_build_number=build_number,
            end_build_number=build_number
        )
        
        ABATaskManager.log_message(task_id, f"Build sync complete: {len(synced_builds)} builds synced")
        ABATaskManager.update_progress(
            task_id, 20, f"Build sync complete: {len(synced_builds)} builds",
            'sync_builds', 1, 5
        )
        
        # ============================================================
        # Stage 2: Sync Tests (20-40%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 20, f"Syncing test results for build {build_number}...",
            'sync_tests', 2, 5
        )
        ABATaskManager.log_message(task_id, f"Fetching test result items from database...")
        
        tracker = incremental_sync_test_result_item(
            build_number_list=[build_number]
        )
        
        ABATaskManager.log_message(task_id, f"Test sync complete: {tracker.get('count', 0)} test items")
        ABATaskManager.update_progress(
            task_id, 40, "Test sync complete",
            'sync_tests', 2, 5
        )
        
        # ============================================================
        # Stage 3: RAG Storage / Analysis Preparation (40-60%)
        # This is TIME CONSUMING - use detailed progress callbacks
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 40, "Preparing analysis data and storing RAG embeddings...",
            'prepare_analysis', 3, 5
        )
        
        # Create progress callback for granular updates
        rag_callback = ABATaskManager.create_progress_callback(
            task_id, 
            base_progress=40,      # Stage starts at 40%
            progress_range=20,     # Stage covers 20% (40-60%)
            stage='prepare_analysis'
        )
        
        preparation = PreparationMain(batch_size=10)
        async_to_sync(preparation.prepare_analysis_data)(
            build_number=build_number,
            consolidate_status=consolidate_status,
            progress_callback=rag_callback  # Pass callback for detailed progress
        )
        
        ABATaskManager.log_message(task_id, "RAG storage and analysis preparation complete")
        ABATaskManager.update_progress(
            task_id, 60, "Analysis preparation complete",
            'prepare_analysis', 3, 5
        )
        
        # ============================================================
        # Stage 4: Build Analysis / LLM Summarization (60-85%)
        # This is TIME CONSUMING - use detailed progress callbacks
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 60, f"Analyzing build {build_number} with LLM...",
            'analyze_build', 4, 5
        )
        
        # Create progress callback for analysis stage
        analysis_callback = ABATaskManager.create_progress_callback(
            task_id,
            base_progress=60,      # Stage starts at 60%
            progress_range=25,     # Stage covers 25% (60-85%)
            stage='analyze_build'
        )
        
        analyzer = AnalyzeBuild(
            build_number=build_number,
            consolidate_status=consolidate_status
        )
        async_to_sync(analyzer.summarize)(
            progress_callback=analysis_callback  # Pass callback for detailed progress
        )
        
        ABATaskManager.log_message(task_id, "Build analysis and LLM summarization complete")
        ABATaskManager.update_progress(
            task_id, 85, "Build analysis complete",
            'analyze_build', 4, 5
        )
        
        # ============================================================
        # Stage 5: Report Generation (85-100%)
        # ============================================================
        ABATaskManager.update_progress(
            task_id, 85, "Generating final report...",
            'generate_report', 5, 5
        )
        ABATaskManager.log_message(task_id, "Preparing report data...")
        
        report_preparer = PrepareReportData(
            build_number=build_number,
            consolidate_status=consolidate_status
        )
        build_summary, report_data = async_to_sync(report_preparer.prepare)()
        
        ABATaskManager.log_message(task_id, "Generating HTML/PDF reports...")
        report_paths = generate_test_summary_report(
            build_summary=build_summary,
            report_data=report_data,
            consolidate_status=consolidate_status
        )
        
        # Complete
        result = {
            'build_number': build_number,
            'report_paths': report_paths,
            'report_count': len(report_paths) if isinstance(report_paths, list) else 1
        }
        ABATaskManager.complete_task(task_id, result)
        
        logger.info(f"Full workflow completed", extra={
            'task_id': task_id,
            'build_number': build_number,
            'report_count': result['report_count']
        })
        
        return result
        
    except Exception as e:
        logger.error(f"Full workflow failed", extra={
            'task_id': task_id,
            'build_number': build_number,
            'error': str(e)
        }, exc_info=True)
        ABATaskManager.fail_task(task_id, str(e))
        raise  # Re-raise for Celery retry mechanism
```

#### 3. Service Integration: Using Progress Callbacks

The time-consuming services need to accept and use the progress callback. Here's how to integrate:

**Location**: `qm_app/services/aba_v2/ana_prepare/preparation_main.py`

```python
# preparation_main.py - Modified to support progress callbacks
"""
Analysis preparation service with progress callback support.
"""

from typing import Callable, Optional

class PreparationMain:
    """Prepares analysis data with optional progress reporting."""
    
    def __init__(self, batch_size: int = 10):
        self.batch_size = batch_size
    
    async def prepare_analysis_data(
        self,
        build_number: int,
        consolidate_status: int,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ):
        """
        Prepare analysis data with detailed progress updates.
        
        Args:
            build_number: Build to prepare
            consolidate_status: Consolidation flag
            progress_callback: Optional callback (current, total, message)
        """
        # Step 1: Load test items
        if progress_callback:
            progress_callback(0, 100, "Loading test items from database...")
        
        test_items = await self._load_test_items(build_number)
        total_items = len(test_items)
        
        if progress_callback:
            progress_callback(5, 100, f"Found {total_items} test items to process")
        
        # Step 2: Generate embeddings and store in RAG (TIME CONSUMING)
        if progress_callback:
            progress_callback(10, 100, "Starting RAG embedding generation...")
        
        for i, batch in enumerate(self._batch_items(test_items, self.batch_size)):
            batch_num = i + 1
            total_batches = (total_items + self.batch_size - 1) // self.batch_size
            
            # Process batch
            await self._process_batch(batch, build_number)
            
            # Report progress for each batch
            if progress_callback:
                progress_pct = 10 + int((batch_num / total_batches) * 80)  # 10-90%
                progress_callback(
                    progress_pct, 
                    100, 
                    f"RAG storage: batch {batch_num}/{total_batches} "
                    f"({len(batch)} items, {batch_num * self.batch_size}/{total_items} total)"
                )
        
        # Step 3: Finalize
        if progress_callback:
            progress_callback(95, 100, "Finalizing RAG storage...")
        
        await self._finalize(build_number)
        
        if progress_callback:
            progress_callback(100, 100, f"RAG storage complete: {total_items} items indexed")
```

**Location**: `qm_app/services/aba_v2/aba_analyze/analyze_build.py`

```python
# analyze_build.py - Modified to support progress callbacks
"""
Build analysis service with LLM summarization and progress callbacks.
"""

from typing import Callable, Optional

class AnalyzeBuild:
    """Analyzes build results with LLM and reports progress."""
    
    def __init__(self, build_number: int, consolidate_status: int):
        self.build_number = build_number
        self.consolidate_status = consolidate_status
    
    async def summarize(
        self,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ):
        """
        Summarize build results with detailed progress updates.
        
        Args:
            progress_callback: Optional callback (current, total, message)
        """
        # Step 1: Load failure groups
        if progress_callback:
            progress_callback(0, 100, "Loading failure groups...")
        
        failure_groups = await self._load_failure_groups()
        total_groups = len(failure_groups)
        
        if progress_callback:
            progress_callback(5, 100, f"Found {total_groups} failure groups to analyze")
        
        # Step 2: Analyze each failure group with LLM (TIME CONSUMING)
        analyzed_groups = []
        for i, group in enumerate(failure_groups):
            group_num = i + 1
            
            if progress_callback:
                progress_callback(
                    5 + int((group_num / total_groups) * 70),  # 5-75%
                    100,
                    f"LLM analysis: group {group_num}/{total_groups} "
                    f"- '{group.name}' ({group.failure_count} failures)"
                )
            
            # Call LLM for analysis
            analysis_result = await self._analyze_group_with_llm(group)
            analyzed_groups.append(analysis_result)
            
            if progress_callback:
                progress_callback(
                    5 + int((group_num / total_groups) * 70),
                    100,
                    f"Completed analysis for '{group.name}': {analysis_result.category}"
                )
        
        # Step 3: Generate overall summary
        if progress_callback:
            progress_callback(80, 100, "Generating overall build summary with LLM...")
        
        summary = await self._generate_build_summary(analyzed_groups)
        
        if progress_callback:
            progress_callback(90, 100, "Storing analysis results...")
        
        await self._store_results(summary, analyzed_groups)
        
        if progress_callback:
            progress_callback(100, 100, f"Analysis complete: {len(analyzed_groups)} groups analyzed")
        
        return summary
```

**Console Output Example:**

When running the workflow, the console panel will show detailed logs like:
```
[14:30:01] ℹ️ Starting build sync for build 11.5.0100.0057...
[14:30:02] ℹ️ Fetching build metadata from Jenkins...
[14:30:05] ℹ️ Build sync complete: 1 builds synced
[14:30:05] ℹ️ Syncing test results for build 11.5.0100.0057...
[14:30:10] ℹ️ Test sync complete: 1523 test items
[14:30:10] ℹ️ Preparing analysis data and storing RAG embeddings...
[14:30:11] ℹ️ Loading test items from database...
[14:30:12] ℹ️ Found 1523 test items to process
[14:30:13] ℹ️ Starting RAG embedding generation...
[14:30:18] ℹ️ RAG storage: batch 1/153 (10 items, 10/1523 total)
[14:30:23] ℹ️ RAG storage: batch 2/153 (10 items, 20/1523 total)
... (detailed batch progress) ...
[14:45:30] ℹ️ RAG storage: batch 153/153 (3 items, 1523/1523 total)
[14:45:31] ℹ️ RAG storage complete: 1523 items indexed
[14:45:32] ℹ️ Analyzing build 11.5.0100.0057 with LLM...
[14:45:33] ℹ️ Loading failure groups...
[14:45:34] ℹ️ Found 47 failure groups to analyze
[14:45:35] ℹ️ LLM analysis: group 1/47 - 'Connection Timeout' (23 failures)
[14:45:40] ℹ️ Completed analysis for 'Connection Timeout': Infrastructure
[14:45:41] ℹ️ LLM analysis: group 2/47 - 'Assertion Failed' (156 failures)
... (detailed LLM analysis progress) ...
[15:10:22] ℹ️ Analysis complete: 47 groups analyzed
[15:10:23] ℹ️ Generating final report...
[15:10:30] ✅ Task completed successfully
```

---

#### 4. Backend: Request Serializers

**Location**: `qm_app/serializers/aba_serializers.py`

> **Note**: Per Django conventions, we use DRF serializers for input validation.

```python
# aba_serializers.py
"""
DRF Serializers for ABA API request validation.
"""

from rest_framework import serializers


class WorkflowRequestSerializer(serializers.Serializer):
    """Validates workflow start request."""
    build_number = serializers.CharField(
        required=True,
        max_length=50,
        help_text="Build number in format like '11.5.0100.0057'"
    )
    consolidate_status = serializers.IntegerField(
        required=False,
        default=0,
        min_value=0,
        help_text="Consolidation status flag (0=none, 1=consolidated)"
    )
    
    def validate_build_number(self, value):
        """
        Validate build number format.
        Expected format: X.Y.ZZZZ.WWWW (e.g., 11.5.0100.0057)
        """
        import re
        
        # Pattern: major.minor.build.revision (e.g., 11.5.0100.0057)
        pattern = r'^\d+\.\d+\.\d{4}\.\d{4}$'
        
        if not re.match(pattern, value):
            raise serializers.ValidationError(
                f"Invalid build number format: '{value}'. "
                "Expected format: X.Y.ZZZZ.WWWW (e.g., 11.5.0100.0057)"
            )
        
        return value


class SyncBuildsRequestSerializer(serializers.Serializer):
    """Validates sync builds request."""
    start_build_number = serializers.CharField(
        required=True,
        max_length=50,
        help_text="Start build number (e.g., 11.5.0100.0057)"
    )
    end_build_number = serializers.CharField(
        required=False,
        max_length=50,
        help_text="End build number (e.g., 11.5.0100.0060)"
    )
    
    def _validate_build_format(self, value, field_name):
        """Validate build number format."""
        import re
        pattern = r'^\d+\.\d+\.\d{4}\.\d{4}$'
        if not re.match(pattern, value):
            raise serializers.ValidationError({
                field_name: f"Invalid format: '{value}'. Expected: X.Y.ZZZZ.WWWW"
            })
        return value
    
    def validate_start_build_number(self, value):
        return self._validate_build_format(value, 'start_build_number')
    
    def validate_end_build_number(self, value):
        return self._validate_build_format(value, 'end_build_number')
    
    def validate(self, data):
        """Cross-field validation: compare build versions."""
        if 'end_build_number' in data and data.get('end_build_number'):
            # Parse version tuples for comparison
            start_parts = tuple(map(int, data['start_build_number'].split('.')))
            end_parts = tuple(map(int, data['end_build_number'].split('.')))
            
            if end_parts < start_parts:
                raise serializers.ValidationError(
                    "end_build_number must be >= start_build_number"
                )
        return data
```

#### 4. Backend: Async Workflow Views

**Location**: `qm_app/views/aba/async_views.py`

> **Note**: Views are organized in a feature folder per Django conventions.

```python
# async_views.py
"""
ABA Async Views for long-running operations with progress tracking.
Follows Django conventions for task queues, validation, and rate limiting.
"""

# Standard library
import json

# Third-party
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

# Local
from qm_app.serializers.aba_serializers import WorkflowRequestSerializer
from qm_app.services.aba_v2.task_manager import ABATaskManager, TaskStatus
from qm_app.tasks.aba_tasks import run_full_workflow_task
from qm_app.utils.decorators import rate_limit
from qm_app.utils.logger import get_logger

logger = get_logger(__name__)


@rate_limit(max_requests=5, window=300)  # 5 requests per 5 minutes
@csrf_exempt
@require_http_methods(["POST"])
def start_full_workflow(request):
    """
    Start the full ABA workflow as a Celery background task.
    Returns immediately with a task_id for polling.
    
    Rate limited to 5 requests per 5 minutes per IP.
    """
    try:
        # Parse request body
        data = json.loads(request.body) if request.body else {}
        
        # Validate input using DRF serializer
        serializer = WorkflowRequestSerializer(data=data)
        if not serializer.is_valid():
            logger.warning(f"Invalid workflow request", extra={
                'errors': serializer.errors,
                'ip': request.META.get('REMOTE_ADDR')
            })
            return JsonResponse({
                'status': 'error',
                'message': 'Validation failed',
                'errors': serializer.errors
            }, status=400)
        
        validated_data = serializer.validated_data
        build_number = validated_data['build_number']
        consolidate_status = validated_data.get('consolidate_status', 0)
        
        # Dispatch Celery task (proper task queue pattern)
        task = run_full_workflow_task.delay(
            build_number=build_number,
            consolidate_status=consolidate_status
        )
        
        logger.info(f"Workflow task dispatched", extra={
            'task_id': task.id,
            'build_number': build_number,
            'consolidate_status': consolidate_status,
            'ip': request.META.get('REMOTE_ADDR')
        })
        
        return JsonResponse({
            'status': 'started',
            'task_id': task.id,
            'message': f'Full workflow started for build {build_number}'
        })
        
    except json.JSONDecodeError:
        logger.warning("Invalid JSON in request body")
        return JsonResponse({
            'status': 'error',
            'message': 'Invalid JSON in request body'
        }, status=400)
        
    except Exception as e:
        logger.error(f"Failed to start workflow: {e}", exc_info=True)
        return JsonResponse({
            'status': 'error',
            'message': 'Internal server error'
        }, status=500)


@require_http_methods(["GET"])
def get_task_status(request, task_id):
    """
    Get the current status of an async task.
    Used for polling progress updates.
    
    Args:
        task_id: UUID of the task to check
    """
    try:
        # Basic task_id validation (UUID format)
        if not task_id or len(task_id) < 32:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid task ID format'
            }, status=400)
        
        progress = ABATaskManager.get_status(task_id)
        
        if not progress:
            logger.debug(f"Task not found", extra={'task_id': task_id})
            return JsonResponse({
                'status': 'not_found',
                'message': 'Task not found or expired'
            }, status=404)
        
        response = {
            'status': progress.status.value if isinstance(progress.status, TaskStatus) else progress.status,
            'progress': progress.progress,
            'message': progress.message,
            'current_stage': progress.current_stage,
            'stage_number': progress.stage_number,
            'total_stages': progress.total_stages,
            'logs': progress.logs or []
        }
        
        if progress.error:
            response['error'] = progress.error
        
        if progress.result:
            response['result'] = progress.result
        
        return JsonResponse(response)
        
    except Exception as e:
        logger.error(f"Failed to get task status: {e}", extra={'task_id': task_id}, exc_info=True)
        return JsonResponse({
            'status': 'error',
            'message': 'Failed to retrieve task status'
        }, status=500)
```

#### 5. Frontend: Console Panel Integration

**Location**: `templates/aba/aba_analysis.html`

Add the console panel component to the template:

```html
<!-- In the Report Generation section, add console panel -->
<div class="row">
    <!-- Existing Generate New Report card -->
    <div class="col-md-6">
        <!-- ... existing content ... -->
    </div>
    
    <!-- New Console Panel -->
    <div class="col-md-6">
        {% include 'components/console-panel.html' with title='Workflow Console' %}
    </div>
</div>
```

#### 6. Frontend: Polling Service for ABA

**Location**: `static/aba/javascript/analysis/services/aba-polling-service.js`

```javascript
/**
 * ABA Polling Service
 * Handles periodic status checks for long-running ABA tasks
 */

import CONFIG from '../config.js';

export class ABAPollingService {
    constructor(callbacks = {}) {
        this.callbacks = {
            onProgress: callbacks.onProgress || (() => {}),
            onStageChange: callbacks.onStageChange || (() => {}),
            onLog: callbacks.onLog || (() => {}),
            onComplete: callbacks.onComplete || (() => {}),
            onError: callbacks.onError || (() => {})
        };
        this.intervalId = null;
        this.taskId = null;
        this.isRunning = false;
        this.retryCount = 0;
        this.lastLogIndex = 0;
    }

    /**
     * Start polling for task status
     * @param {string} taskId - Task ID to poll
     */
    start(taskId) {
        if (this.isRunning) {
            console.warn('Polling already running');
            return;
        }

        this.taskId = taskId;
        this.retryCount = 0;
        this.isRunning = true;
        this.lastLogIndex = 0;

        console.log(`Starting polling for task: ${taskId}`);

        // Start polling immediately
        this.checkStatus();

        // Then poll at regular intervals
        this.intervalId = setInterval(
            () => this.checkStatus(),
            CONFIG.polling.interval
        );
    }

    /**
     * Stop polling
     */
    stop() {
        if (this.intervalId) {
            clearInterval(this.intervalId);
            this.intervalId = null;
        }
        this.isRunning = false;
        console.log('Polling stopped');
    }

    /**
     * Check task status
     */
    async checkStatus() {
        if (!this.taskId) {
            console.error('No task ID set');
            this.stop();
            return;
        }

        try {
            const response = await fetch(`/aba/api/task/${this.taskId}/status/`);
            const data = await response.json();

            // Reset retry count on successful response
            this.retryCount = 0;

            // Process new log entries
            if (data.logs && data.logs.length > this.lastLogIndex) {
                const newLogs = data.logs.slice(this.lastLogIndex);
                newLogs.forEach(log => this.callbacks.onLog(log));
                this.lastLogIndex = data.logs.length;
            }

            // Update progress
            this.callbacks.onProgress(data.progress, data.message);

            // Check for stage change
            this.callbacks.onStageChange(
                data.stage_number,
                data.total_stages,
                data.current_stage,
                data.message
            );

            // Handle status
            if (data.status === 'completed') {
                this.stop();
                this.callbacks.onComplete(data);
            } else if (data.status === 'failed') {
                this.stop();
                this.callbacks.onError(data);
            }

        } catch (error) {
            this.retryCount++;
            console.error(`Polling error (attempt ${this.retryCount}):`, error);

            if (this.retryCount >= CONFIG.polling.maxRetries) {
                this.stop();
                this.callbacks.onError({
                    status: 'failed',
                    error: 'Max polling retries exceeded',
                    message: 'Unable to get task status. Please try again.'
                });
            }
        }
    }
}

export default ABAPollingService;
```

#### 7. Frontend: Updated Main.js

**Location**: `static/aba/javascript/analysis/main.js` (modifications)

```javascript
// Add imports
import ABAPollingService from './services/aba-polling-service.js';
import { ConsoleLogger } from '/static/js/utils/console-logger.js';
import ProgressTracker from './components/progress-tracker.js';

// In ABAAnalysisManager constructor, add:
constructor() {
    // ... existing code ...
    
    // Initialize progress tracker with console
    this.progressTracker = new ProgressTracker({
        progressBarId: 'progressBar',
        consoleId: 'consoleOutput',
        statusTextId: 'progressText'
    });
    
    // Polling service (initialized when needed)
    this.pollingService = null;
}

// Replace runFullWorkflow method:
async runFullWorkflow() {
    if (this.workflowRunning) {
        console.warn('Workflow already running');
        return;
    }

    const buildNumberInput = document.getElementById('report-build-number');
    const buildNumber = buildNumberInput ? buildNumberInput.value.trim() : '';

    if (!buildNumber) {
        this.showReportError('Build number is required.');
        return;
    }

    const consolidateStatusSelect = document.getElementById('report-consolidate-status');
    const consolidateStatusValue = consolidateStatusSelect ? consolidateStatusSelect.value : 'none';
    const consolidateStatus = consolidateStatusValue === 'none' ? null : parseInt(consolidateStatusValue);

    this.workflowRunning = true;
    
    // Reset and show progress tracker
    this.progressTracker.reset();
    this.progressTracker.show();
    this.progressTracker.log('Starting full workflow...', 'info');

    try {
        // Start the workflow (returns immediately with task_id)
        const response = await this.api.startFullWorkflow({
            build_number: buildNumber,
            consolidate_status: consolidateStatus
        });

        if (response.task_id) {
            this.progressTracker.log(`Task started (ID: ${response.task_id})`, 'success');
            this.startPolling(response.task_id);
        } else {
            throw new Error('No task ID received');
        }

    } catch (error) {
        console.error('Failed to start workflow:', error);
        this.progressTracker.error('Failed to start workflow: ' + error.message);
        this.workflowRunning = false;
    }
}

// Add new polling methods:
startPolling(taskId) {
    this.pollingService = new ABAPollingService({
        onProgress: (progress, message) => {
            this.progressTracker.updateProgress(progress, message);
        },
        onStageChange: (stageNum, totalStages, stageName, message) => {
            this.progressModal.updateStage(stageNum, stageName, message);
        },
        onLog: (logEntry) => {
            // Parse log entry for type (extract from timestamp format)
            const isError = logEntry.toLowerCase().includes('error');
            const type = isError ? 'error' : 'info';
            this.progressTracker.log(logEntry, type);
        },
        onComplete: (data) => {
            this.handleWorkflowComplete(data);
        },
        onError: (data) => {
            this.handleWorkflowError(data);
        }
    });

    this.pollingService.start(taskId);
}

handleWorkflowComplete(data) {
    this.progressTracker.complete('Workflow completed successfully!');
    this.progressModal.showSuccess('Full workflow completed');
    this.workflowRunning = false;

    // Show result with report link
    if (data.result) {
        this.showWorkflowSuccess(data.result.build_number, data.result);
    }
}

handleWorkflowError(data) {
    this.progressTracker.error(data.message || 'Workflow failed');
    this.progressModal.showError(data.error || 'Unknown error', data.stage_number || 0);
    this.workflowRunning = false;
}
```

#### 8. URL Configuration

**Location**: `qm_app/urls/aba_urls.py`

> **Note**: URLs organized by feature per Django conventions.

```python
from django.urls import path
from qm_app.views.aba import async_views

urlpatterns = [
    # ... existing URLs ...
    
    # Async workflow endpoints
    path('api/start-workflow/', async_views.start_full_workflow, name='aba_start_workflow'),
    path('api/task/<str:task_id>/status/', async_views.get_task_status, name='aba_task_status'),
    
    # Individual stage async endpoints (optional)
    path('api/start-sync-builds/', async_views.start_sync_builds, name='aba_start_sync_builds'),
    path('api/start-sync-tests/', async_views.start_sync_tests, name='aba_start_sync_tests'),
    path('api/start-analyze/', async_views.start_analyze, name='aba_start_analyze'),
]
```

---

## Configuration Updates

### Config.js Updates

**Location**: `static/aba/javascript/analysis/config.js`

```javascript
export const CONFIG = {
    // ... existing config ...
    
    // Add polling configuration
    polling: {
        interval: 2000,        // Poll every 2 seconds
        maxRetries: 100,       // Max retries before giving up (~3+ minutes of failures)
        timeout: 30000         // Request timeout in milliseconds
    },
    
    // Async API endpoints
    asyncApi: {
        startWorkflow: '/aba/api/start-workflow/',
        taskStatus: (taskId) => `/aba/api/task/${taskId}/status/`,
        startSyncBuilds: '/aba/api/start-sync-builds/',
        startSyncTests: '/aba/api/start-sync-tests/',
        startAnalyze: '/aba/api/start-analyze/'
    }
};
```

---

## Implementation Plan

### Phase 1: Backend Task Infrastructure (Day 1-2)
1. Create `ABATaskManager` service
2. Add async view endpoints
3. Add URL routes
4. Write unit tests for task manager

### Phase 2: Frontend Integration (Day 2-3)
1. Add console panel to template
2. Create `ABAPollingService`
3. Update `main.js` with polling integration
4. Update config with new endpoints

### Phase 3: Testing & Refinement (Day 3-4)
1. End-to-end testing with long-running jobs
2. Error handling edge cases
3. Progress message improvements
4. Performance optimization

### Phase 4: Documentation & Cleanup (Day 4)
1. Update API documentation
2. Update user guide
3. Code cleanup and review
4. Deploy to staging

---

## Django Conventions Compliance

This design follows the conventions defined in `.cursor/rules/django-conventions.mdc`:

| Convention | Implementation |
|------------|----------------|
| **Task Queue Pattern** | ✅ Uses Celery `@shared_task` instead of `threading.Thread` |
| **Task State Storage** | ✅ Uses Django cache (Redis) with TTL, not module-level dicts |
| **Async/Sync Pattern** | ✅ Uses `async_to_sync` from asgiref (not manual event loops) |
| **Input Validation** | ✅ Uses DRF serializers (`WorkflowRequestSerializer`) |
| **Rate Limiting** | ✅ `@rate_limit` decorator on task creation endpoints |
| **Logging** | ✅ Module-specific loggers with structured context |
| **Import Organization** | ✅ Standard → Third-party → Local ordering |
| **Service Layer** | ✅ Business logic in `ABATaskManager` service |
| **View Organization** | ✅ Feature folder structure (`qm_app/views/aba/`) |
| **URL Organization** | ✅ Modular URLs in `qm_app/urls/aba_urls.py` |
| **Error Handling** | ✅ Proper Django responses with logging |

### Detailed Progress Reporting

The design includes granular progress reporting for time-consuming operations:

| Stage | Progress Range | Granularity |
|-------|---------------|-------------|
| Sync Builds | 0-20% | Per-build logging |
| Sync Tests | 20-40% | Item count logging |
| **RAG Storage** | 40-60% | **Per-batch progress (every 10 items)** |
| **LLM Analysis** | 60-85% | **Per-group progress (each failure group)** |
| Report Generation | 85-100% | Step logging |

Key methods for detailed logging:
- `ABATaskManager.log_message(task_id, message, level)` - Append log without progress change
- `ABATaskManager.create_progress_callback(...)` - Create callback for service integration

---

## Rollback Strategy

If issues arise, the original synchronous endpoints remain unchanged. The frontend can be reverted by:

1. Removing polling service imports
2. Restoring original `runFullWorkflow()` method
3. Hiding console panel in template
4. Disabling Celery task routes (tasks will queue but not affect sync endpoints)

---

## Security Considerations

1. **Task ID Validation**: Uses Celery-generated UUID format for task IDs to prevent enumeration
2. **Rate Limiting**: ✅ Implemented via `@rate_limit(max_requests=5, window=300)` decorator
3. **Input Validation**: ✅ DRF serializers validate all input before processing
4. **Cache TTL**: Automatic cleanup of task status after 2 hours (TASK_TTL = 7200)
5. **User Isolation**: Consider adding user ID to task keys in multi-user environments
6. **Error Masking**: Internal errors return generic messages to prevent information leakage

---

## Monitoring & Observability

1. **Logging**: All stage transitions logged with timestamps
2. **Metrics**: Consider adding task duration metrics
3. **Alerts**: Monitor for stuck tasks (no progress update > 10 minutes)

---

## Additional Async Operations (Phase 2)

In addition to the Full Workflow button, the following buttons have been enhanced to use the async Celery pattern:

### Store RAG Data Button

**Endpoint**: `POST /aba/api/start-store-rag/`

**Parameters**:
- `build_number` (optional): Build number to filter. If not provided, processes all pending records.
- `save_value` (optional): Filter by save status (0=unprocessed, 1=processed, 2=failed)

**Progress Breakdown**:
| Stage | Progress Range | Description |
|-------|---------------|-------------|
| Initialize | 0-5% | Setup and initialization |
| Process Batches | 5-95% | Store logs to ChromaDB (TIME CONSUMING) |
| Finalize | 95-100% | Complete and report results |

**Celery Task**: `run_store_rag_data_task`

**Serializer**: `StoreRagDataRequestSerializer`

### Analyze Results Button

**Endpoint**: `POST /aba/api/start-analyze-results/`

**Parameters**:
- `build_number` (required): Build number in format X.Y.ZZZZ.WWWW
- `consolidate_status` (optional): Consolidation status (0=unconsolidated, 1=consolidating, 2=consolidated)
- `debug` (optional): Enable debug mode for detailed logging

**Progress Breakdown**:
| Stage | Progress Range | Description |
|-------|---------------|-------------|
| Initialize | 0-5% | Setup and initialization |
| Analyze Not-Run Data | 5-50% | Analyze not-run test data (TIME CONSUMING) |
| Analyze Log Data | 50-95% | Analyze log data with LLM (TIME CONSUMING) |
| Finalize | 95-100% | Complete and report results |

**Celery Task**: `run_analyze_results_task`

**Serializer**: `AnalyzeResultsRequestSerializer`

### Frontend Integration

Both buttons now use the async pattern with polling:

1. **Click Handler**: Calls async endpoint and receives task_id
2. **Polling Service**: Uses `ABAPollingService` to poll for status updates
3. **Progress Display**: Updates progress bar and console panel with real-time logs
4. **Completion**: Shows success/error message in analysis-status div

**Frontend Methods**:
- `runStoreRagDataAsync()` - Handles Store RAG Data button click
- `runAnalyzeResultsAsync()` - Handles Analyze Results button click
- `startPollingForTask(taskId, taskType)` - Generic polling starter
- `handleTaskComplete(data, taskType)` - Generic completion handler
- `handleTaskError(data, taskType)` - Generic error handler

---

## Future Enhancements

1. **Task Cancellation**: Add ability to cancel running Celery tasks via `task.revoke()`
2. **Task History**: Store completed tasks in database for analytics
3. **WebSocket Upgrade**: Replace polling with WebSocket for real-time updates (optional)
4. **Celery Flower**: Add Flower dashboard for task monitoring in production
5. **Task Chaining**: Use Celery chains/groups for more complex workflow orchestration

---

## Files to Create/Modify

### New Files

| File | Purpose |
|------|---------|
| `qm_app/services/aba_v2/task_manager/task_manager.py` | Task lifecycle management with cache storage |
| `qm_app/services/aba_v2/task_manager/__init__.py` | Package init |
| `qm_app/tasks/aba_tasks.py` | Celery task definitions (per Django conventions) |
| `qm_app/serializers/aba_serializers.py` | DRF serializers for input validation |
| `qm_app/views/aba/async_views.py` | Async workflow views (feature folder structure) |
| `qm_app/views/aba/__init__.py` | Package init |
| `static/aba/javascript/analysis/services/aba-polling-service.js` | Frontend polling service |
| `static/aba/javascript/analysis/components/progress-tracker.js` | Progress UI component |

### Modified Files

| File | Changes |
|------|---------|
| `qm_app/urls/aba_urls.py` | Add new URL routes for async endpoints |
| `qm_app/services/aba_v2/ana_prepare/preparation_main.py` | Add `progress_callback` parameter for detailed RAG storage progress |
| `qm_app/services/aba_v2/aba_analyze/analyze_build.py` | Add `progress_callback` parameter for detailed LLM analysis progress |
| `static/aba/javascript/analysis/config.js` | Add polling configuration |
| `static/aba/javascript/analysis/main.js` | Update workflow handling with polling |
| `templates/aba/aba_analysis.html` | Add console panel component |
| `quality_management/celery.py` | Register new task module (if not auto-discovered) |

---

## Approval

- [ ] Technical Review
- [ ] Security Review
- [ ] UX Review

---

**Author**: AI Assistant  
**Date**: December 1, 2025  
**Version**: 1.0
