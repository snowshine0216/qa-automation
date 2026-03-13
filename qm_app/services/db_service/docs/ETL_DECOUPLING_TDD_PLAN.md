# ETL Decoupling Design Document

## Overview

This document outlines the TDD design for splitting the monolithic ETL process into two independent parts with shared utility logic, executed from the **client-side** (Python service) rather than stored procedures in the database.

> **Key Design Decision**: SQL scripts are stored in the `qm_app/services/db_service/sql/` folder and executed directly from the Python service, following the same pattern as `client_automation/etl_service.py`.

---

## Current State Analysis

### Existing ETL Structure (`aba_etl.sql`)

The current ETL performs the following operations in sequence:

| Section | Lines | Output Table | Purpose |
|---------|-------|--------------|---------|
| Part 1 | 14-100 | `TABA_EXE_BUILD` | Build-level aggregation with test counts |
| Part 2 | 105-370 | `TEST_RESULT_ITEM_2` | Detailed test results with enrichment |

### Identified Shared Logic

1. **`TEMP_Test_GRP` Creation** - Created twice (lines 14-29 and 142-157) with identical logic
2. **Consolidation Status Mapping** - CASE statement repeated multiple times
3. **Index Creation Pattern** - Standard indexing approach used throughout

---

## Proposed Architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                        API Layer                                    │
│  POST /api/etl/execute?mode=new|legacy&part=all|build|results      │
└──────────────────────────┬─────────────────────────────────────────┘
                           │
┌──────────────────────────▼─────────────────────────────────────────┐
│                    EtlStoredProcService                             │
│  - execute_etl_procedure(mode, part)                                │
│  - _execute_legacy_etl()                                            │
│  - _execute_new_etl(part)                                           │
│  - _execute_single_part(sql_file_name, part_name)                   │
│  - _load_sql_file(file_name)                                        │
└──────────────────────────┬─────────────────────────────────────────┘
                           │
           ┌───────────────┴───────────────┐
           │                               │
┌──────────▼──────────┐         ┌─────────▼──────────┐
│   Legacy Mode       │         │    New Mode        │
│   Execute aba_etl   │         │   Client-Side SQL  │
│   via EXEC          │         │   Execution        │
└─────────────────────┘         └─────────┬──────────┘
                                          │
                    ┌─────────────────────┼─────────────────────┐
                    │                     │                     │
          ┌─────────▼──────┐    ┌─────────▼──────┐    ┌────────▼────────┐
          │   sql/         │    │   sql/         │    │   sql/          │
          │ etl_utility.sql│    │ etl_build_     │    │ etl_test_       │
          │ (Shared Logic) │    │ summary.sql    │    │ results.sql     │
          └────────────────┘    └────────────────┘    └─────────────────┘
```

## Database Migration

To safely transition to the new architecture while keeping the old logic available as a fallback, we will rename the existing stored procedure.

### Rename Legacy Procedure [DONE]

```sql
-- One-time migration script
EXEC sp_rename 'dbo.spExecute_ETL', 'spExecute_ETL_legacy';
```

After this change:
- `dbo.spExecute_ETL` will no longer exist (freed up for potential future use or just removed)
- `dbo.spExecute_ETL_legacy` will contain the original monolithic logic

---

## Important Design Decisions

### 1. Temp Table Cleanup Strategy

**Decision**: `TEMP_Test_GRP` is only cleaned up by `etl_test_results.sql`, never by `etl_build_summary.sql`.

**Rationale**: When running `EtlPart.ALL`, both parts execute sequentially:
1. `etl_utility.sql` creates `dbo.TEMP_Test_GRP`
2. `etl_build_summary.sql` uses `TEMP_Test_GRP` 
3. `etl_test_results.sql` uses `TEMP_Test_GRP` then cleans it up

If `etl_build_summary.sql` dropped the temp table, `etl_test_results.sql` would fail with:
```
Invalid object name 'dbo.TEMP_Test_GRP'
```

**Trade-off**: When running `BUILD_SUMMARY` alone, `TEMP_Test_GRP` is left behind. This is acceptable because:
- The next ETL run's utility SQL will `DROP TABLE IF EXISTS` before recreating
- Simplicity outweighs the minor cleanup overhead

### 2. Celery Exception Serialization

**Decision**: The ETL Celery task returns a failure dict instead of re-raising exceptions.

**Rationale**: pyodbc exceptions are tuples (e.g., `('42S02', 'Invalid object...')`) that don't serialize properly with Celery's JSON serializer, causing:
```
ValueError: Exception information must include the exception type
```

**Implementation**: On exception, build and return a failure result:
```python
failure_result = {
    'success': False,
    'error_message': str(e),
    'status': 'FAILED'
}
return failure_result
```

This ensures the client can still see the error details via the task result.

---

## SQL Script Design (Client-Side Execution)

All SQL scripts are stored in `qm_app/services/db_service/sql/` and loaded at runtime by the Python service.

### 1. Shared Utility SQL: `etl_utility.sql`

```sql
-- File: qm_app/services/db_service/sql/etl_utility.sql
-- Description: Creates or refreshes TEMP_Test_GRP table with consolidation status
-- Called by: etl_build_summary.sql, etl_test_results.sql

DROP TABLE IF EXISTS dbo.TEMP_Test_GRP;

SELECT DISTINCT
    T.TEST_GROUP_ID,
    T.LEVEL_ID,
    T.CONSOLIDATE_STATUS,
    CASE 
        WHEN T.CONSOLIDATE_STATUS = 0 THEN 'No Consolidation'
        WHEN T.CONSOLIDATE_STATUS = 1 THEN 'In Progress'
        WHEN T.CONSOLIDATE_STATUS = 2 THEN 'Closed'
        ELSE 'Other'
    END AS CONSOLIDATE_STATUS_NM,
    T.DEADLINE,
    L.LEVEL_NAME,
    L.IS_SYNCED,
    L.DEPENDS_ON,
    L.IS_EXECUTIVE_LEVEL
INTO dbo.TEMP_Test_GRP
FROM RESULT_TEST_GROUP T
JOIN LU_LEVEL L ON T.LEVEL_ID = L.LEVEL_ID;

CREATE INDEX idx_temp_test_grp_test_group_id ON dbo.TEMP_Test_GRP(TEST_GROUP_ID);
```

### 2. Part 1: `etl_build_summary.sql`

```sql
-- File: qm_app/services/db_service/sql/etl_build_summary.sql
-- Description: Part 1 - Creates TABA_EXE_BUILD table with build-level aggregation
-- Dependencies: TEMP_Test_GRP must be created first (via etl_utility.sql)
-- Output Table: TABA_EXE_BUILD

-- Cleanup output table
DROP TABLE IF EXISTS dbo.TABA_EXE_BUILD;

-- Build summary aggregation
SELECT 
    L2.BRANCH
    ,L2.BRANCH_ID
    ,L2.RALLY_PRODUCTION_RELEASE
    ,L2.IS_ACTIVE
    ,L2.RELEASE_TYPE
    ,L1.BUILD_NUMBER
    ,L1.BUILD_NUMBER as I
    ,L1.BUILD_NUMBER as C
    ,L3.LEVEL_ID
    ,L3.LEVEL_NAME
    ,L3.IS_SYNCED
    ,L3.DEPENDS_ON
    ,L3.IS_EXECUTIVE_LEVEL
    ,L3.CONSOLIDATE_STATUS
    ,L3.CONSOLIDATE_STATUS_NM
    ,L3.TEST_GROUP_ID
    ,L3.DEADLINE
    ,L4.OS
    ,L4.URL
    ,L4.EXECUTION_OS_ID
    ,L4.RALLY_OS_NAME
    ,COUNT(DISTINCT TEST_ID) as Planned_Tests
    ,COUNT(DISTINCT CASE WHEN RESULT_TYPE_ID <> 0 and SCENARIO_GROUPNAME = 'ALL' THEN TEST_ID ELSE NULL END) as Completed_Tests
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END) as TOT_NBR_PASSED
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END) as TOT_NBR_FAILED
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR_MISMATCHED
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END) +
     SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END) +
     SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR
    ,'<a href="https://aqueduct.microstrategy.com/MicroStrategyLibrary/..." target="_self"> Consolidation Link</a>' 
     AS Build_Consolidation_Link
INTO dbo.TABA_EXE_BUILD
FROM TEST_RESULT_ITEM_AND_NOTE T
JOIN LU_BUILD L1 ON T.BUILD_NBR_ID = L1.BUILD_NBR_ID
JOIN LU_BRANCH L2 ON L1.BRANCH_ID = L2.BRANCH_ID
JOIN dbo.TEMP_Test_GRP L3 ON T.TEST_GROUP_ID = L3.TEST_GROUP_ID
JOIN LU_OS L4 ON T.OS_ID = L4.OS_ID
GROUP BY
    L2.BRANCH, L2.BRANCH_ID, L2.RALLY_PRODUCTION_RELEASE, L2.IS_ACTIVE, L2.RELEASE_TYPE,
    L1.BUILD_NUMBER, L3.LEVEL_ID, L3.LEVEL_NAME, L3.IS_SYNCED, L3.DEPENDS_ON,
    L3.IS_EXECUTIVE_LEVEL, L3.CONSOLIDATE_STATUS, L3.CONSOLIDATE_STATUS_NM,
    L3.TEST_GROUP_ID, L3.DEADLINE, L4.OS, L4.URL, L4.EXECUTION_OS_ID, L4.RALLY_OS_NAME;
```

### 3. Part 2: `etl_test_results.sql`

```sql
-- File: qm_app/services/db_service/sql/etl_test_results.sql
-- Description: Part 2 - Creates TEST_RESULT_ITEM_2 table with detailed test results
-- Dependencies: TEMP_Test_GRP must be created first (via etl_utility.sql)
-- Output Table: TEST_RESULT_ITEM_2

-- Cleanup temp tables
DROP TABLE IF EXISTS dbo.TMP_TEST_LKP;
DROP TABLE IF EXISTS dbo.TEMP_TEST_RESULT_ITEM;
DROP TABLE IF EXISTS dbo.TEST_RESULT_ITEM_2_Temp;
DROP TABLE IF EXISTS dbo.TEMP_Test_Level_Notes_From_Scenario_Group;
DROP TABLE IF EXISTS dbo.TEMP_Test_Result_Output;

-- Test lookup table, result enrichment, final output
-- Creates TEST_RESULT_ITEM_2 table
-- ... (extracted from original ETL lines 105-370)
```

---

## Python Service Enhancement

### Data Models

Data models are placed in a dedicated `models/` folder for better organization and reusability.

```python
# File: qm_app/services/db_service/models/etl_models.py

from enum import Enum
from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from datetime import datetime


class EtlExecutionMode(str, Enum):
    """ETL execution mode."""
    LEGACY = "legacy"  # Original monolithic procedure
    NEW = "new"        # New decoupled client-side SQL execution (default)


class EtlPart(str, Enum):
    """ETL part to execute (for new mode only)."""
    ALL = "all"           # Execute both parts
    BUILD_SUMMARY = "build"    # Part 1: TABA_EXE_BUILD
    TEST_RESULTS = "results"   # Part 2: TEST_RESULT_ITEM_2


@dataclass
class EtlPartResult:
    """Result for a single ETL part execution."""
    part_name: str
    success: bool
    execution_time_seconds: float
    rows_affected: Optional[int]
    error_message: Optional[str] = None


@dataclass
class EtlExecutionResult:
    """Enhanced result of an ETL execution."""
    success: bool
    procedure_name: str
    execution_mode: str
    execution_time_seconds: float
    rows_affected: Optional[int]
    started_at: datetime
    completed_at: datetime
    error_message: Optional[str] = None
    result_data: Optional[List[Any]] = None
    part_results: Optional[List[EtlPartResult]] = None  # NEW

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
            result['part_results'] = [
                {
                    'part_name': pr.part_name,
                    'success': pr.success,
                    'execution_time_seconds': round(pr.execution_time_seconds, 2),
                    'rows_affected': pr.rows_affected,
                    'error_message': pr.error_message
                }
                for pr in self.part_results
            ]
        return result
```

```python
# File: qm_app/services/db_service/models/__init__.py

from .etl_models import (
    EtlExecutionMode,
    EtlPart,
    EtlPartResult,
    EtlExecutionResult,
)

__all__ = [
    'EtlExecutionMode',
    'EtlPart',
    'EtlPartResult',
    'EtlExecutionResult',
]
```

### Service Methods (Stubs)

```python
# File: qm_app/services/db_service/etl_service.py

from pathlib import Path
from typing import Optional
from datetime import datetime
from qm_app.services.db_service.models import (
    EtlExecutionMode,
    EtlPart,
    EtlPartResult,
    EtlExecutionResult,
)
from qm_app.utils.logger import app_logger as logger


class EtlStoredProcService:
    """Enhanced ETL service with decoupled client-side SQL execution support."""
    
    # SQL file paths (relative to sql/ folder)
    SQL_FOLDER = Path(__file__).parent / 'sql'
    UTILITY_SQL = 'etl_utility.sql'
    BUILD_SUMMARY_SQL = 'etl_build_summary.sql'
    TEST_RESULTS_SQL = 'etl_test_results.sql'
    
    # Legacy procedure name
    LEGACY_PROCEDURE = 'dbo.spExecute_ETL_legacy'
    
    def __init__(self):
        self.db_conn = None
    
    def _load_sql_file(self, file_name: str) -> str:
        """
        Load SQL content from file in the sql/ folder.
        
        Args:
            file_name: Name of the SQL file to load
            
        Returns:
            SQL content as string
            
        Raises:
            FileNotFoundError: If the SQL file doesn't exist
        """
        sql_path = self.SQL_FOLDER / file_name
        if not sql_path.exists():
            raise FileNotFoundError(f"SQL file not found: {sql_path}")
        
        with open(sql_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    def execute_etl_procedure(
        self,
        mode: EtlExecutionMode = EtlExecutionMode.NEW,
        part: EtlPart = EtlPart.ALL,
        procedure_name: Optional[str] = None,
        timeout: Optional[int] = None
    ) -> EtlExecutionResult:
        """
        Execute ETL with mode selection.
        
        Args:
            mode: LEGACY for original procedure, NEW for decoupled client-side SQL (default)
            part: Which part to execute (only for NEW mode)
            procedure_name: Override procedure name (for LEGACY mode)
            timeout: Command timeout in seconds
        """
        raise NotImplementedError("Stub - to be implemented")
    
    def _execute_legacy_etl(
        self,
        procedure_name: Optional[str] = None,
        timeout: Optional[int] = None
    ) -> EtlExecutionResult:
        """Execute original monolithic ETL procedure via EXEC."""
        raise NotImplementedError("Stub - to be implemented")
    
    def _execute_new_etl(
        self,
        part: EtlPart = EtlPart.ALL,
        timeout: Optional[int] = None
    ) -> EtlExecutionResult:
        """
        Execute decoupled ETL via client-side SQL execution.
        
        For each part:
        1. Load utility SQL and execute (creates TEMP_Test_GRP)
        2. Load part-specific SQL and execute
        """
        raise NotImplementedError("Stub - to be implemented")
    
    def _execute_single_part(
        self,
        sql_file_name: str,
        part_name: str,
        timeout: Optional[int] = None
    ) -> EtlPartResult:
        """
        Execute a single ETL part by loading and running its SQL file.
        
        Args:
            sql_file_name: Name of the SQL file to execute
            part_name: Human-readable part name for logging
            timeout: Command timeout in seconds
            
        Returns:
            EtlPartResult with execution details
        """
        raise NotImplementedError("Stub - to be implemented")
    
    def _execute_utility_sql(self, timeout: Optional[int] = None) -> None:
        """
        Execute the utility SQL to create shared temp tables.
        Called before each part execution.
        """
        raise NotImplementedError("Stub - to be implemented")
```

---

## API Enhancement (Async with Celery)

### Design Rationale

ETL operations are long-running (30+ seconds to several minutes). Following the project's established patterns from GitHub/Jira Activity Summary APIs, we use Celery for async execution with progress tracking.

> **Key Design Decision**: ETL execution follows the same async pattern as `github_activity_tasks.py` and `jira_activity_tasks.py`, using Celery tasks with progress callbacks and polling endpoints.

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/etl/execute/` | Start ETL task (returns task_id) |
| GET | `/api/etl/execute/{task_id}/` | Poll task status and results |

### POST - Start ETL Task

```
POST /api/etl/execute/
```

**Request Body:**
```json
{
    "mode": "new",           // Optional: "legacy" or "new" (default: "new")
    "part": "all",           // Optional: "all", "build", "results" (default: "all")
    "procedure_name": null,  // Optional: override for legacy mode
    "timeout": 300           // Optional: timeout in seconds
}
```

**Response (202 Accepted):**
```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "PENDING",
    "message": "ETL task started"
}
```

### GET - Poll Task Status

```
GET /api/etl/execute/{task_id}/
```

**Response (In Progress - 200 OK):**
```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "EXECUTING",
    "progress": {
        "stage": "build_summary",
        "percent": 50,
        "message": "Executing Part 1: Build Summary",
        "current_part": 1,
        "total_parts": 2
    }
}
```

**Response (Completed - 200 OK):**
```json
{
    "success": true,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "COMPLETED",
    "result": {
        "procedure_name": "etl_build_summary.sql, etl_test_results.sql",
        "execution_mode": "new",
        "execution_time_seconds": 65.5,
        "rows_affected": 15000,
        "started_at": "2026-01-10T15:00:00",
        "completed_at": "2026-01-10T15:01:05",
        "part_results": [
            {
                "part_name": "build_summary",
                "success": true,
                "execution_time_seconds": 25.3,
                "rows_affected": 5000
            },
            {
                "part_name": "test_results", 
                "success": true,
                "execution_time_seconds": 40.2,
                "rows_affected": 10000
            }
        ]
    }
}
```

**Response (Failed - 200 OK):**
```json
{
    "success": false,
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "FAILED",
    "error": "Connection timeout during Part 2 execution"
}
```

---

## Celery Task Integration

### Task Models

```python
# File: qm_app/services/db_service/models/etl_models.py (additional models)

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime


class EtlTaskStage(str, Enum):
    """ETL task execution stage for progress tracking."""
    PENDING = "pending"           # Task queued
    INITIALIZING = "initializing" # Setting up connection
    UTILITY = "utility"           # Executing shared utility SQL
    BUILD_SUMMARY = "build_summary"  # Part 1
    TEST_RESULTS = "test_results"    # Part 2
    COMPLETED = "completed"       # Task finished
    FAILED = "failed"             # Task failed
    TIMEOUT = "timeout"           # Task timed out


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
            'error_message': self.error_message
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
            EtlTaskStage.TIMEOUT: 'TIMEOUT'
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
    def executing_part(cls, part_name: str, current_part: int, total_parts: int) -> 'EtlProgressUpdate':
        """Create an executing part progress update."""
        stage = EtlTaskStage.BUILD_SUMMARY if current_part == 1 else EtlTaskStage.TEST_RESULTS
        percent = (current_part - 1) / total_parts * 100 + 10  # Start of part execution
        return cls(
            stage=stage,
            progress_percent=percent,
            message=f"Executing Part {current_part}: {part_name}",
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
            'timeout': self.timeout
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
```

### Celery Task Definition

```python
# File: qm_app/tasks/etl_tasks.py

"""
Celery Tasks for ETL Execution

Background tasks for executing ETL operations with progress tracking.
Follows patterns from github_activity_tasks.py and jira_activity_tasks.py.

Task States:
    - PENDING: Task queued
    - STARTED: Task started, initializing
    - EXECUTING: Executing SQL parts
    - SUCCESS: Task completed successfully
    - FAILURE: Task failed with error
    - TIMEOUT: Task timed out

Usage:
    # Start task
    result = execute_etl_task.delay({
        'mode': 'new',
        'part': 'all',
        'timeout': 300
    })

    # Check progress
    from celery.result import AsyncResult
    task_info = AsyncResult(result.id)
    print(task_info.state)  # 'EXECUTING'
    print(task_info.info)   # {'stage': 'build_summary', 'percent': 50, ...}
"""

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from typing import Callable, Optional

from qm_app.utils.logger import app_logger as logger


@shared_task(
    bind=True,
    name='etl.execute',
    soft_time_limit=900,   # 15 min soft limit
    time_limit=1200,        # 20 min hard limit
    queue='aba'             # Use aba queue for long-running tasks
)
def execute_etl_task(self, request_dict: dict) -> dict:
    """
    Celery task for executing ETL operations.

    Args:
        self: Celery task instance (bind=True)
        request_dict: Dictionary with request parameters:
            - mode: "legacy" or "new" (default: "new")
            - part: "all", "build", "results" (default: "all")
            - procedure_name: Override for legacy mode (optional)
            - timeout: Command timeout in seconds (optional)

    Returns:
        Dictionary representation of EtlExecutionResult

    Timeout Handling:
        - Soft time limit (15 min): Sends SoftTimeLimitExceeded
        - Hard time limit (20 min): Terminates task forcefully
    """
    # Lazy imports to avoid circular dependencies
    from qm_app.services.db_service.etl_service import EtlStoredProcService
    from qm_app.services.db_service.models import (
        EtlExecutionMode,
        EtlPart,
        EtlTaskRequest,
        EtlProgressUpdate,
    )

    def progress_callback(update: EtlProgressUpdate) -> None:
        """
        Callback to update Celery task state with progress.

        Only updates state if task has a valid request ID.
        """
        if not self.request.id:
            logger.debug("Skipping state update (no task_id)")
            return

        state = update.to_celery_state()
        self.update_state(state=state, meta=update.to_dict())

        logger.debug(
            f"Task {self.request.id}: {update.stage.value} - "
            f"{update.progress_percent:.1f}% - {update.message}"
        )

    try:
        # Parse request
        request = EtlTaskRequest.from_dict(request_dict)
        mode = EtlExecutionMode(request.mode)
        part = EtlPart(request.part)

        # Determine total parts for progress tracking
        total_parts = 2 if part == EtlPart.ALL else 1

        # Update state to STARTED
        update_started = EtlProgressUpdate.started(total_parts=total_parts)
        self.update_state(state='STARTED', meta=update_started.to_dict())

        # Initialize service and execute
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=mode,
            part=part,
            procedure_name=request.procedure_name,
            timeout=request.timeout,
            progress_callback=progress_callback  # NEW: Pass callback
        )

        # Return serializable result
        return result.to_dict()

    except SoftTimeLimitExceeded:
        logger.warning(f"Task {self.request.id}: Soft time limit exceeded")
        update = EtlProgressUpdate.timeout()
        self.update_state(state='TIMEOUT', meta=update.to_dict())
        raise

    except Exception as e:
        logger.error(f"ETL task failed: {e}", exc_info=True)
        self.update_state(
            state='FAILURE',
            meta=EtlProgressUpdate.failed(str(e)).to_dict()
        )
        raise
```

### Celery Configuration

```python
# File: quality_management/celery.py (add to autodiscover)

app.autodiscover_tasks(['qm_app.tasks.etl_tasks'])
```

```python
# File: quality_management/settings.py (add to CELERY_TASK_ROUTES)

CELERY_TASK_ROUTES = {
    # ... existing routes ...
    'etl.execute': {'queue': 'aba'},  # Long-running ETL tasks use aba queue
}
```

### View Enhancement (Async Pattern)

```python
# File: qm_app/views/db_service_views/etl_views.py

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from celery.result import AsyncResult

from qm_app.utils.logger import app_logger as logger
from qm_app.utils.api_utils import map_celery_state, build_progress_response


@api_view(['POST'])
@permission_classes([AllowAny])
def start_etl_execution(request):
    """
    Start an ETL execution task.

    POST /api/etl/execute/

    Request Body:
        {
            "mode": "new",           // Optional: "legacy" or "new" (default: "new")
            "part": "all",           // Optional: "all", "build", "results" (default: "all")
            "procedure_name": null,  // Optional: override for legacy mode
            "timeout": 300           // Optional: timeout in seconds
        }

    Response (202 Accepted):
        {
            "success": true,
            "task_id": "uuid",
            "status": "PENDING",
            "message": "ETL task started"
        }
    """
    from qm_app.tasks.etl_tasks import execute_etl_task
    from qm_app.services.db_service.models import EtlExecutionMode, EtlPart

    try:
        # Validate mode
        mode = request.data.get('mode', 'new')
        if mode not in ['legacy', 'new']:
            return Response(
                {'success': False, 'error': f"Invalid mode: {mode}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate part
        part = request.data.get('part', 'all')
        if part not in ['all', 'build', 'results']:
            return Response(
                {'success': False, 'error': f"Invalid part: {part}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Prepare request dict
        request_dict = {
            'mode': mode,
            'part': part,
            'procedure_name': request.data.get('procedure_name'),
            'timeout': request.data.get('timeout')
        }

        # Start Celery task
        result = execute_etl_task.delay(request_dict)

        return Response(
            {
                'success': True,
                'task_id': result.id,
                'status': 'PENDING',
                'message': 'ETL task started'
            },
            status=status.HTTP_202_ACCEPTED
        )

    except Exception as e:
        logger.error(f"Failed to start ETL task: {e}", exc_info=True)
        return Response(
            {'success': False, 'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def get_etl_execution_status(request, task_id: str):
    """
    Poll for ETL task status and results.

    GET /api/etl/execute/{task_id}/

    Response (200 OK):
        # In Progress:
        {
            "success": true,
            "task_id": "uuid",
            "status": "EXECUTING",
            "progress": {
                "stage": "build_summary",
                "percent": 50,
                "message": "Executing Part 1: Build Summary"
            }
        }

        # Completed:
        {
            "success": true,
            "task_id": "uuid",
            "status": "COMPLETED",
            "result": { ... }
        }

        # Failed:
        {
            "success": false,
            "task_id": "uuid",
            "status": "FAILED",
            "error": "Error message"
        }
    """
    try:
        task_result = AsyncResult(task_id)
        state = task_result.state

        if state == 'PENDING':
            return Response({
                'success': True,
                'task_id': task_id,
                'status': 'PENDING',
                'progress': {'stage': 'pending', 'percent': 0, 'message': 'Task queued'}
            })

        elif state == 'SUCCESS':
            return Response({
                'success': True,
                'task_id': task_id,
                'status': 'COMPLETED',
                'result': task_result.result
            })

        elif state == 'FAILURE':
            error_info = task_result.info or {}
            error_message = error_info.get('error_message', str(task_result.result))
            return Response({
                'success': False,
                'task_id': task_id,
                'status': 'FAILED',
                'error': error_message
            })

        elif state == 'TIMEOUT':
            return Response({
                'success': False,
                'task_id': task_id,
                'status': 'TIMEOUT',
                'error': 'ETL execution timed out'
            })

        else:
            # In progress states: STARTED, EXECUTING
            info = task_result.info or {}
            return Response({
                'success': True,
                'task_id': task_id,
                'status': map_celery_state(state),
                'progress': build_progress_response(info)
            })

    except Exception as e:
        logger.error(f"Failed to get ETL task status: {e}", exc_info=True)
        return Response(
            {'success': False, 'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
```

---

## Test Cases

### 1. Unit Tests - SQL File Loading

```python
# File: qm_app/services/db_service/tests/test_etl_decoupling.py

import pytest
from pathlib import Path
from qm_app.services.db_service.etl_service import EtlStoredProcService


class TestSqlFileLoading:
    """Tests for SQL file loading functionality."""
    
    def test_load_utility_sql_exists(self):
        """Utility SQL file should exist and be loadable."""
        service = EtlStoredProcService()
        sql_content = service._load_sql_file('etl_utility.sql')
        
        assert sql_content is not None
        assert 'TEMP_Test_GRP' in sql_content
    
    def test_load_build_summary_sql_exists(self):
        """Build summary SQL file should exist and be loadable."""
        service = EtlStoredProcService()
        sql_content = service._load_sql_file('etl_build_summary.sql')
        
        assert sql_content is not None
        assert 'TABA_EXE_BUILD' in sql_content
    
    def test_load_test_results_sql_exists(self):
        """Test results SQL file should exist and be loadable."""
        service = EtlStoredProcService()
        sql_content = service._load_sql_file('etl_test_results.sql')
        
        assert sql_content is not None
        assert 'TEST_RESULT_ITEM_2' in sql_content
    
    def test_load_nonexistent_sql_raises_error(self):
        """Loading nonexistent SQL file should raise FileNotFoundError."""
        service = EtlStoredProcService()
        
        with pytest.raises(FileNotFoundError):
            service._load_sql_file('nonexistent.sql')
    
    def test_sql_folder_path_is_correct(self):
        """SQL folder path should point to db_service/sql/."""
        service = EtlStoredProcService()
        
        assert service.SQL_FOLDER.exists()
        assert service.SQL_FOLDER.name == 'sql'
        assert 'db_service' in str(service.SQL_FOLDER)
```

### 2. Unit Tests - Data Models

```python
from datetime import datetime
from qm_app.services.db_service.models import (
    EtlExecutionMode,
    EtlPart,
    EtlPartResult,
    EtlExecutionResult,
)


class TestEtlExecutionMode:
    """Tests for EtlExecutionMode enum."""
    
    def test_legacy_mode_value(self):
        """Legacy mode should have value 'legacy'."""
        assert EtlExecutionMode.LEGACY.value == "legacy"
    
    def test_new_mode_value(self):
        """New mode should have value 'new'."""
        assert EtlExecutionMode.NEW.value == "new"
    
    def test_mode_from_string(self):
        """Should create mode from string value."""
        assert EtlExecutionMode("legacy") == EtlExecutionMode.LEGACY
        assert EtlExecutionMode("new") == EtlExecutionMode.NEW


class TestEtlPart:
    """Tests for EtlPart enum."""
    
    def test_all_part_value(self):
        """ALL should have value 'all'."""
        assert EtlPart.ALL.value == "all"
    
    def test_build_summary_value(self):
        """BUILD_SUMMARY should have value 'build'."""
        assert EtlPart.BUILD_SUMMARY.value == "build"
    
    def test_test_results_value(self):
        """TEST_RESULTS should have value 'results'."""
        assert EtlPart.TEST_RESULTS.value == "results"


class TestEtlPartResult:
    """Tests for EtlPartResult dataclass."""
    
    def test_success_result(self):
        """Test successful part result."""
        result = EtlPartResult(
            part_name="build_summary",
            success=True,
            execution_time_seconds=25.5,
            rows_affected=1000
        )
        assert result.success is True
        assert result.error_message is None
    
    def test_failure_result(self):
        """Test failed part result."""
        result = EtlPartResult(
            part_name="test_results",
            success=False,
            execution_time_seconds=5.0,
            rows_affected=None,
            error_message="Connection timeout"
        )
        assert result.success is False
        assert result.error_message == "Connection timeout"


class TestEnhancedEtlExecutionResult:
    """Tests for enhanced EtlExecutionResult with part_results."""
    
    def test_to_dict_with_part_results(self):
        """Test serialization includes part results."""
        part_results = [
            EtlPartResult("build_summary", True, 25.0, 500),
            EtlPartResult("test_results", True, 40.0, 1000)
        ]
        result = EtlExecutionResult(
            success=True,
            procedure_name="etl_build_summary.sql, etl_test_results.sql",
            execution_mode="new",
            execution_time_seconds=65.0,
            rows_affected=1500,
            started_at=datetime(2026, 1, 10, 10, 0, 0),
            completed_at=datetime(2026, 1, 10, 10, 1, 5),
            part_results=part_results
        )
        
        data = result.to_dict()
        
        assert data['execution_mode'] == 'new'
        assert len(data['part_results']) == 2
        assert data['part_results'][0]['part_name'] == 'build_summary'
    
    def test_to_dict_legacy_mode(self):
        """Test serialization for legacy mode (no part_results)."""
        result = EtlExecutionResult(
            success=True,
            procedure_name="dbo.spExecute_ETL_legacy",
            execution_mode="legacy",
            execution_time_seconds=45.0,
            rows_affected=1000,
            started_at=datetime(2026, 1, 10, 10, 0, 0),
            completed_at=datetime(2026, 1, 10, 10, 0, 45)
        )
        
        data = result.to_dict()
        
        assert data['execution_mode'] == 'legacy'
        assert 'part_results' not in data or data['part_results'] is None
```

### 3. Unit Tests - Service Methods

```python
from unittest.mock import patch, MagicMock


class TestEtlStoredProcServiceDecoupling:
    """Tests for decoupled ETL execution."""
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_default_uses_new_mode(self, mock_conn_class):
        """Default execution should use new mode."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        result = service.execute_etl_procedure()
        
        assert result.execution_mode == 'new'
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_legacy_mode(self, mock_conn_class):
        """Legacy mode should call original procedure via EXEC."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(mode=EtlExecutionMode.LEGACY)
        
        assert result.execution_mode == 'legacy'
        assert 'spExecute_ETL_legacy' in result.procedure_name
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_new_mode_loads_sql_files(self, mock_conn_class):
        """New mode should load and execute SQL files from disk."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [('row1',)]
        mock_cursor.nextset.return_value = False
        mock_cursor.rowcount = 100
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        
        # Mock _load_sql_file to verify it's being called
        with patch.object(service, '_load_sql_file') as mock_load:
            mock_load.return_value = "SELECT 1"
            result = service.execute_etl_procedure(
                mode=EtlExecutionMode.NEW, 
                part=EtlPart.ALL
            )
        
        # Verify SQL files were loaded
        assert mock_load.call_count >= 2  # utility + at least one part
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_new_mode_all_parts(self, mock_conn_class):
        """New mode with ALL should execute both parts."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [('row1',)]
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW, 
            part=EtlPart.ALL
        )
        
        assert result.success is True
        assert result.part_results is not None
        assert len(result.part_results) == 2
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_new_mode_build_only(self, mock_conn_class):
        """New mode with BUILD_SUMMARY should execute only part 1."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            part=EtlPart.BUILD_SUMMARY
        )
        
        assert result.success is True
        assert len(result.part_results) == 1
        assert result.part_results[0].part_name == 'build_summary'
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_new_mode_results_only(self, mock_conn_class):
        """New mode with TEST_RESULTS should execute only part 2."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            part=EtlPart.TEST_RESULTS
        )
        
        assert result.success is True
        assert len(result.part_results) == 1
        assert result.part_results[0].part_name == 'test_results'
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_partial_failure_handling(self, mock_conn_class):
        """If one part fails, overall result should be failure."""
        import pyodbc
        
        mock_cursor = MagicMock()
        # First call succeeds, second fails
        mock_cursor.execute.side_effect = [None, pyodbc.Error('Part 2 failed')]
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            part=EtlPart.ALL
        )
        
        assert result.success is False
        # First part should succeed, second should fail
        assert result.part_results[0].success is True
        assert result.part_results[1].success is False
```

### 4. API Integration Tests

```python
# File: qm_app/services/db_service/tests/test_etl_api_decoupling.py

from django.test import TestCase, Client
from unittest.mock import patch


class TestEtlApiDecoupling(TestCase):
    """Integration tests for decoupled ETL API."""
    
    def setUp(self):
        self.client = Client()
    
    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_default_mode_is_new(self, mock_service_class):
        """API should default to new mode."""
        mock_result = self._create_mock_result(mode='new')
        self._setup_mock_service(mock_service_class, mock_result)
        
        response = self.client.post('/api/etl/execute')
        
        data = response.json()
        assert data['execution_mode'] == 'new'
    
    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_explicit_legacy_mode(self, mock_service_class):
        """API should accept explicit legacy mode."""
        import json
        mock_result = self._create_mock_result(mode='legacy')
        self._setup_mock_service(mock_service_class, mock_result)
        
        response = self.client.post(
            '/api/etl/execute',
            data=json.dumps({'mode': 'legacy'}),
            content_type='application/json'
        )
        
        data = response.json()
        assert data['execution_mode'] == 'legacy'
    
    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_new_mode_with_specific_part(self, mock_service_class):
        """API should accept part parameter for new mode."""
        import json
        mock_result = self._create_mock_result(mode='new', parts=['build_summary'])
        self._setup_mock_service(mock_service_class, mock_result)
        
        response = self.client.post(
            '/api/etl/execute',
            data=json.dumps({'mode': 'new', 'part': 'build'}),
            content_type='application/json'
        )
        
        data = response.json()
        assert len(data['part_results']) == 1
        assert data['part_results'][0]['part_name'] == 'build_summary'
    
    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_invalid_mode_returns_error(self, mock_service_class):
        """Invalid mode should return 400 error."""
        import json
        
        response = self.client.post(
            '/api/etl/execute',
            data=json.dumps({'mode': 'invalid'}),
            content_type='application/json'
        )
        
        assert response.status_code == 400
    
    @patch('qm_app.views.db_service_views.etl_views.EtlStoredProcService')
    def test_invalid_part_returns_error(self, mock_service_class):
        """Invalid part should return 400 error."""
        import json
        
        response = self.client.post(
            '/api/etl/execute',
            data=json.dumps({'mode': 'new', 'part': 'invalid'}),
            content_type='application/json'
        )
        
        assert response.status_code == 400
    
    def test_get_returns_updated_api_info(self):
        """GET should return updated API info with new parameters."""
        response = self.client.get('/api/etl/execute')
        
        data = response.json()
        assert 'mode' in data['parameters']
        assert 'part' in data['parameters']
```

### 5. Edge Case Tests

```python
class TestEtlDecouplingEdgeCases:
    """Edge case tests for ETL decoupling."""
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_legacy_mode_ignores_part_parameter(self, mock_conn_class):
        """Legacy mode should ignore part parameter."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.nextset.return_value = False
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.LEGACY,
            part=EtlPart.BUILD_SUMMARY  # Should be ignored
        )
        
        assert result.execution_mode == 'legacy'
        assert result.part_results is None
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_connection_failure_before_any_part(self, mock_conn_class):
        """Connection failure should result in immediate error."""
        mock_conn_class.side_effect = Exception('Connection refused')
        
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(mode=EtlExecutionMode.NEW)
        
        assert result.success is False
        assert 'Connection refused' in result.error_message
    
    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_timeout_during_execution(self, mock_conn_class):
        """Timeout should be properly reported."""
        import pyodbc
        
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = pyodbc.OperationalError('Query timeout')
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        result = service.execute_etl_procedure(
            mode=EtlExecutionMode.NEW,
            timeout=10
        )
        
        assert result.success is False
        assert 'timeout' in result.error_message.lower()
    
    def test_sql_file_not_found_error(self):
        """Missing SQL file should produce clear error."""
        service = EtlStoredProcService()
        
        with pytest.raises(FileNotFoundError) as exc_info:
            service._load_sql_file('missing_etl.sql')
        
        assert 'missing_etl.sql' in str(exc_info.value)
```

### 6. Celery Task Tests

```python
# File: qm_app/tasks/tests/test_etl_tasks.py

import pytest
from unittest.mock import patch, MagicMock
from celery.exceptions import SoftTimeLimitExceeded


class TestEtlCeleryTask:
    """Tests for ETL Celery task."""

    @patch('qm_app.tasks.etl_tasks.EtlStoredProcService')
    def test_task_executes_new_mode_by_default(self, mock_service_class):
        """Task should execute with new mode by default."""
        from qm_app.tasks.etl_tasks import execute_etl_task
        from qm_app.services.db_service.models import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='etl_build_summary.sql, etl_test_results.sql',
            execution_mode='new',
            execution_time_seconds=65.0,
            rows_affected=1500,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service_class.return_value = mock_service

        result = execute_etl_task.run({'mode': 'new', 'part': 'all'})

        assert result['success'] is True
        assert result['execution_mode'] == 'new'

    @patch('qm_app.tasks.etl_tasks.EtlStoredProcService')
    def test_task_executes_legacy_mode(self, mock_service_class):
        """Task should execute with legacy mode when specified."""
        from qm_app.tasks.etl_tasks import execute_etl_task
        from qm_app.services.db_service.models import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL_legacy',
            execution_mode='legacy',
            execution_time_seconds=45.0,
            rows_affected=1000,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service_class.return_value = mock_service

        result = execute_etl_task.run({'mode': 'legacy'})

        assert result['success'] is True
        assert result['execution_mode'] == 'legacy'

    @patch('qm_app.tasks.etl_tasks.EtlStoredProcService')
    def test_task_passes_progress_callback(self, mock_service_class):
        """Task should pass progress callback to service."""
        from qm_app.tasks.etl_tasks import execute_etl_task
        from qm_app.services.db_service.models import EtlExecutionResult

        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='etl_build_summary.sql',
            execution_mode='new',
            execution_time_seconds=25.0,
            rows_affected=500,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service_class.return_value = mock_service

        execute_etl_task.run({'mode': 'new', 'part': 'build'})

        # Verify progress_callback was passed
        call_kwargs = mock_service.execute_etl_procedure.call_args.kwargs
        assert 'progress_callback' in call_kwargs
        assert callable(call_kwargs['progress_callback'])

    def test_task_handles_timeout(self):
        """Task should handle soft time limit exceeded."""
        from qm_app.tasks.etl_tasks import execute_etl_task

        with patch('qm_app.tasks.etl_tasks.EtlStoredProcService') as mock_service_class:
            mock_service = MagicMock()
            mock_service.execute_etl_procedure.side_effect = SoftTimeLimitExceeded()
            mock_service_class.return_value = mock_service

            with pytest.raises(SoftTimeLimitExceeded):
                execute_etl_task.run({'mode': 'new'})

    @patch('qm_app.tasks.etl_tasks.EtlStoredProcService')
    def test_task_handles_service_error(self, mock_service_class):
        """Task should handle service errors gracefully."""
        from qm_app.tasks.etl_tasks import execute_etl_task

        mock_service = MagicMock()
        mock_service.execute_etl_procedure.side_effect = Exception('Database connection failed')
        mock_service_class.return_value = mock_service

        with pytest.raises(Exception) as exc_info:
            execute_etl_task.run({'mode': 'new'})

        assert 'Database connection failed' in str(exc_info.value)


class TestEtlProgressUpdate:
    """Tests for EtlProgressUpdate model."""

    def test_started_progress(self):
        """Test started progress update."""
        from qm_app.services.db_service.models import EtlProgressUpdate, EtlTaskStage

        update = EtlProgressUpdate.started(total_parts=2)

        assert update.stage == EtlTaskStage.INITIALIZING
        assert update.progress_percent == 0.0
        assert update.total_parts == 2

    def test_executing_part_progress(self):
        """Test executing part progress update."""
        from qm_app.services.db_service.models import EtlProgressUpdate, EtlTaskStage

        update = EtlProgressUpdate.executing_part('Build Summary', current_part=1, total_parts=2)

        assert update.stage == EtlTaskStage.BUILD_SUMMARY
        assert 'Part 1' in update.message
        assert update.current_part == 1

    def test_completed_progress(self):
        """Test completed progress update."""
        from qm_app.services.db_service.models import EtlProgressUpdate, EtlTaskStage

        update = EtlProgressUpdate.completed(execution_time=65.5, rows_affected=1500)

        assert update.stage == EtlTaskStage.COMPLETED
        assert update.progress_percent == 100.0
        assert '65.50s' in update.message
        assert '1500' in update.message

    def test_failed_progress(self):
        """Test failed progress update."""
        from qm_app.services.db_service.models import EtlProgressUpdate, EtlTaskStage

        update = EtlProgressUpdate.failed('Connection timeout')

        assert update.stage == EtlTaskStage.FAILED
        assert update.error_message == 'Connection timeout'

    def test_to_celery_state_mapping(self):
        """Test Celery state mapping."""
        from qm_app.services.db_service.models import EtlProgressUpdate, EtlTaskStage

        assert EtlProgressUpdate.started().to_celery_state() == 'STARTED'
        assert EtlProgressUpdate.executing_part('Test', 1, 2).to_celery_state() == 'EXECUTING'
        assert EtlProgressUpdate.completed(10.0, 100).to_celery_state() == 'SUCCESS'
        assert EtlProgressUpdate.failed('error').to_celery_state() == 'FAILURE'
        assert EtlProgressUpdate.timeout().to_celery_state() == 'TIMEOUT'

    def test_to_dict_serialization(self):
        """Test dictionary serialization for Celery meta."""
        from qm_app.services.db_service.models import EtlProgressUpdate

        update = EtlProgressUpdate.executing_part('Build Summary', 1, 2)
        data = update.to_dict()

        assert data['stage'] == 'build_summary'
        assert data['current_part'] == 1
        assert data['total_parts'] == 2
        assert 'message' in data
        assert 'percent' in data
```

### 7. API Integration Tests (Async Pattern)

```python
# File: qm_app/services/db_service/tests/test_etl_api_async.py

from django.test import TestCase, Client
from unittest.mock import patch, MagicMock
import json


class TestEtlApiAsync(TestCase):
    """Integration tests for async ETL API."""

    def setUp(self):
        self.client = Client()

    @patch('qm_app.views.db_service_views.etl_views.execute_etl_task')
    def test_post_starts_task_and_returns_task_id(self, mock_task):
        """POST should start task and return task_id."""
        mock_result = MagicMock()
        mock_result.id = 'test-task-id-123'
        mock_task.delay.return_value = mock_result

        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({'mode': 'new', 'part': 'all'}),
            content_type='application/json'
        )

        assert response.status_code == 202
        data = response.json()
        assert data['success'] is True
        assert data['task_id'] == 'test-task-id-123'
        assert data['status'] == 'PENDING'

    def test_post_validates_mode(self):
        """POST should validate mode parameter."""
        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({'mode': 'invalid'}),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = response.json()
        assert data['success'] is False
        assert 'Invalid mode' in data['error']

    def test_post_validates_part(self):
        """POST should validate part parameter."""
        response = self.client.post(
            '/api/etl/execute/',
            data=json.dumps({'mode': 'new', 'part': 'invalid'}),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = response.json()
        assert data['success'] is False
        assert 'Invalid part' in data['error']

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_pending_status(self, mock_async_result):
        """GET should return pending status for queued task."""
        mock_result = MagicMock()
        mock_result.state = 'PENDING'
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'PENDING'
        assert data['task_id'] == 'test-task-id'

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_executing_status(self, mock_async_result):
        """GET should return executing status with progress."""
        mock_result = MagicMock()
        mock_result.state = 'EXECUTING'
        mock_result.info = {
            'stage': 'build_summary',
            'percent': 50,
            'message': 'Executing Part 1: Build Summary'
        }
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'IN_PROGRESS'  # Mapped state
        assert 'progress' in data

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_completed_result(self, mock_async_result):
        """GET should return completed result."""
        mock_result = MagicMock()
        mock_result.state = 'SUCCESS'
        mock_result.result = {
            'success': True,
            'execution_mode': 'new',
            'execution_time_seconds': 65.5,
            'rows_affected': 1500
        }
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'COMPLETED'
        assert 'result' in data
        assert data['result']['success'] is True

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_failed_error(self, mock_async_result):
        """GET should return error for failed task."""
        mock_result = MagicMock()
        mock_result.state = 'FAILURE'
        mock_result.info = {'error_message': 'Database connection failed'}
        mock_result.result = 'Database connection failed'
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        assert response.status_code == 200
        data = response.json()
        assert data['success'] is False
        assert data['status'] == 'FAILED'
        assert 'error' in data

    @patch('qm_app.views.db_service_views.etl_views.AsyncResult')
    def test_get_returns_timeout_error(self, mock_async_result):
        """GET should return error for timed out task."""
        mock_result = MagicMock()
        mock_result.state = 'TIMEOUT'
        mock_async_result.return_value = mock_result

        response = self.client.get('/api/etl/execute/test-task-id/')

        assert response.status_code == 200
        data = response.json()
        assert data['success'] is False
        assert data['status'] == 'TIMEOUT'
        assert 'timed out' in data['error'].lower()
```

---

## File Structure

```
qm_app/
├── services/db_service/
│   ├── etl_service.py              # Enhanced with mode/part support, SQL file loading, progress callback
│   ├── sql/                        # SQL scripts for client-side execution
│   │   ├── etl_utility.sql         # Shared utility (creates TEMP_Test_GRP)
│   │   ├── etl_build_summary.sql   # Part 1: TABA_EXE_BUILD
│   │   └── etl_test_results.sql    # Part 2: TEST_RESULT_ITEM_2
│   ├── models/
│   │   ├── __init__.py             # Exports all ETL models
│   │   └── etl_models.py           # EtlExecutionMode, EtlPart, EtlPartResult, EtlExecutionResult,
│   │                               # EtlTaskStage, EtlProgressUpdate, EtlTaskRequest
│   ├── docs/
│   │   ├── aba_etl.sql             # Original ETL (preserved)
│   │   └── ETL_DECOUPLING_TDD_PLAN.md  # This document
│   └── tests/
│       ├── test_etl_service.py     # Existing tests
│       ├── test_etl_decoupling.py  # New unit tests
│       └── test_etl_api_async.py   # New async API tests
├── tasks/
│   ├── __init__.py
│   ├── etl_tasks.py                # NEW: Celery task for ETL execution
│   └── tests/
│       └── test_etl_tasks.py       # NEW: Celery task tests
├── views/db_service_views/
│   └── etl_views.py                # Start + polling endpoints
└── utils/
    └── throttles.py                # EtlStartThrottle, EtlPollingThrottle
```

---

## Implementation Order

1. **Phase 1: Data Models & Enums**
   - Create `qm_app/services/db_service/models/` folder
   - Create `etl_models.py` with:
     - `EtlExecutionMode` enum
     - `EtlPart` enum
     - `EtlPartResult` dataclass
     - `EtlExecutionResult` dataclass with `execution_mode` and `part_results`
   - Create `__init__.py` to export all models

2. **Phase 2: SQL Scripts (Client-Side)**
   - Create/Rename `sql/etl_utility.sql` (shared logic, no procedure wrapper)
   - Create/Rename `sql/etl_build_summary.sql` (Part 1, no procedure wrapper)
   - Create/Rename `sql/etl_test_results.sql` (Part 2, no procedure wrapper)
   - **Note**: These are raw SQL scripts, NOT stored procedures

3. **Phase 3: Service Enhancement**
   - Add `_load_sql_file()` method for loading SQL from disk
   - Add `_execute_utility_sql()` method
   - Add `_execute_legacy_etl()` method (uses EXEC for backward compatibility)
   - Add `_execute_new_etl()` method (loads and executes SQL files)
   - Add `_execute_single_part()` method
   - Modify `execute_etl_procedure()` to route by mode

4. **Phase 4: Celery Task Implementation**
   - Create `qm_app/tasks/etl_tasks.py` with `execute_etl_task` function
   - Add task registration in `celery.py`
   - Add task routing in `settings.py` (use `aba` queue)
   - Implement progress callback support in service

5. **Phase 5: API Enhancement (Async Pattern)**
   - Create `start_etl_execution` view (POST endpoint)
   - Create `get_etl_execution_status` view (GET endpoint)
   - Add URL routing for new endpoints
   - Add rate limiting for polling endpoint (prevent excessive broker load)

6. **Phase 6: Testing & Documentation**
   - Run all test cases (unit + integration + Celery task tests)
   - Update API documentation with async endpoints
   - Update Jenkins jobs if needed

---

## Backward Compatibility

- Default mode is `NEW` but `LEGACY` is fully supported via EXEC
- API now uses async pattern (POST to start, GET to poll) - breaking change from sync API
- All existing service-level tests should continue to pass
- Original `spExecute_ETL` procedure remains unchanged in the database

---

## Rate Limiting

### Throttle Configuration

Following the pattern from `07_RATE_LIMITING_FIX_PLAN.md` for GitHub/Jira APIs:

```python
# File: quality_management/settings.py

REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_CLASSES': [],
    'DEFAULT_THROTTLE_RATES': {
        # ... existing rates ...
        'etl_start': '5/min',      # Max 5 ETL starts per minute
        'etl_polling': '60/min',   # Max 60 polls per minute
    }
}
```

```python
# File: qm_app/utils/throttles.py (add)

class EtlStartThrottle(throttling.SimpleRateThrottle):
    """Rate limit for starting ETL tasks."""
    scope = 'etl_start'

class EtlPollingThrottle(throttling.SimpleRateThrottle):
    """Rate limit for polling ETL task status."""
    scope = 'etl_polling'
```

---

## URL Routing

```python
# File: qm_app/urls.py (add to urlpatterns)

from qm_app.views.db_service_views.etl_views import (
    start_etl_execution,
    get_etl_execution_status
)

urlpatterns = [
    # ... existing patterns ...
    
    # ETL Execution API (async pattern)
    path('api/etl/execute/', start_etl_execution, name='etl-start'),
    path('api/etl/execute/<str:task_id>/', get_etl_execution_status, name='etl-status'),
]
```

---

## Key Differences from Original Design

| Aspect | Original Design | Refactored Design |
|--------|-----------------|-------------------|
| SQL Execution | Create stored procedures in DB | Load and execute SQL from Python |
| SQL Storage | Deploy to SQL Server | Store in `sql/` folder |
| Dependencies | Requires DB deployment | No DB deployment needed |
| Flexibility | Fixed in DB | Easily modifiable SQL files |
| Pattern | Follows traditional DBA approach | Follows `client_automation/etl_service.py` pattern |
| API Pattern | Sync (wait for completion) | Async (POST to start, GET to poll) |
| Background Tasks | N/A | Celery with `aba` queue |
| Progress Tracking | None | Real-time progress via Celery state |
| Timeout Handling | Database-level only | Soft/Hard time limits via Celery |

---

## Questions for Review

1. Should Part 1 and Part 2 run in parallel or sequential for `ALL` mode? (Recommend: Sequential to ensure TEMP_Test_GRP is created properly)
2. Should failed Part 1 prevent Part 2 from running, or should both always attempt?
3. Are there any other shared SQL logic patterns to extract?
4. Should we add a "dry-run" mode for testing without database changes?
5. Should SQL file loading be cached for performance, or reload each execution?
