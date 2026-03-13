# Database Service Documentation

## Overview

The Database Service (`db_service`) is a comprehensive data access layer that provides efficient, composable, and type-safe database operations for the Quality Tool Suite. It abstracts Django ORM complexity, provides functional programming patterns for building complex queries, and handles ETL operations.

## Key Features

- **Composable Query Builders**: Functional approach to building complex database queries
- **Bulk Operations**: Efficient bulk create/update operations with composite key support
- **Async Support**: Full async/await support for non-blocking database operations
- **Batch Processing**: Cursor-based pagination for processing large datasets
- **Connection Management**: Automatic retry logic and connection pooling
- **ETL Service**: Decoupled ETL execution with support for legacy stored procedures and client-side SQL execution

## ETL Service

The ETL service has been decoupled to support client-side SQL execution while maintaining backward compatibility.

### Execution Modes

1.  **New Mode (Default)**: Executes ETL logic defined in SQL files (`qm_app/services/db_service/sql/`).
    *   **Decoupled**: Splits execution into manageable parts (`build_summary`, `test_results`).
    *   **Client-Side Control**: Python service orchestrates the execution flow.
    *   **Parts**:
        *   `all`: Executes utility, build summary, and test results parts.
        *   `build`: Executes only the build summary part.
        *   `results`: Executes only the test results part.

2.  **Legacy Mode**: Executes the original monolithic stored procedure (`dbo.spExecute_ETL_legacy`).
    *   Preserves original behavior for fallback.

### API Usage

#### Async Execution (Recommended)

Uses Celery for background processing with progress tracking.

**Start Execution:**
```http
POST /api/etl/execute/
Content-Type: application/json

{
    "mode": "new",      // Optional: "new" (default) or "legacy"
    "part": "all",      // Optional: "all" (default), "build", "results"
    "timeout": 300      // Optional: seconds
}
```
```bash
curl -X POST http://10.23.35.208:8070/api/etl/execute/ \
     -H "Content-Type: application/json" \
     -d '{
           "mode": "new",
           "part": "all",
           "timeout": 300
         }'
```
Response:
```json
{"success":true,"task_id":"509d7fb3-7538-4637-b1a6-6540486b4347","status":"PENDING","message":"ETL task started"}
```

**Poll Status:**
```http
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


#### Synchronous Execution (Legacy)

Blocks the request until completion.

```http
POST /api/etl/execute
Content-Type: application/json

{
    "mode": "legacy"
}
```

## Testing

Run the following commands to test the ETL service:

```bash
# Activate virtual environment
source .venv/bin/activate

# Run Service Unit Tests (Decoupling logic)
pytest qm_app/services/db_service/tests/test_etl_decoupling.py -v

# Run Async API Tests
pytest qm_app/services/db_service/tests/test_etl_api_async.py -v

# Run Celery Task Tests
pytest qm_app/tasks/tests/test_etl_tasks.py -v
```

## Directory Structure

- `etl_service.py`: Core ETL service implementation
- `models/`: Data models for ETL (execution modes, results, progress)
- `sql/`: SQL scripts for client-side execution
- `db_operation.py`: Bulk operations, batch processing, and data persistence
- `db_query.py`: Query builders and filter composition
- `db_migration.py`: Database migration utilities
- `sqlserver_conn.py`: SQL Server connection management

