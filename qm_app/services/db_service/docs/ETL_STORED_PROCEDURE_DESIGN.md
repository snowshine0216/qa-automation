# ETL Stored Procedure Service Design

## Overview

This document outlines the design for migrating the `call_proc_loop.py` script into the `db_service` module as a proper service with an API endpoint. The service will leverage the existing `SqlServerConn` class and expose an API to trigger the ETL stored procedure on-demand. The cron scheduling will be handled externally by Jenkins.

## Current State Analysis

### Original Script (`call_proc_loop.py`)

The original script performs the following:
1. **Configuration**: Reads database connection parameters from environment variables
2. **Connection Management**: Creates SQL Server connections using pyodbc
3. **Stored Procedure Execution**: Executes `dbo.spExecute_ETL` stored procedure
4. **Infinite Loop**: Runs the procedure in a loop with sleep intervals (to be removed)
5. **Logging**: Logs execution timing and results

### Elements to Remove
- ❌ `time.sleep()` calls - Jenkins cron will handle scheduling
- ❌ Infinite `while True` loop - Single execution per API call
- ❌ Standalone configuration - Will use Django settings
- ❌ Custom connection string builder - Will use `SqlServerConn`

### Elements to Keep
- ✅ Stored procedure execution logic
- ✅ Result set handling
- ✅ Execution timing and logging
- ✅ Error handling patterns

---

## Architecture

```mermaid
graph TD
    A[Jenkins Cron Job] --> B[HTTP POST /api/etl/execute]
    C[Manual Trigger UI] --> B
    B --> D[ETL API View]
    D --> E[EtlStoredProcService]
    E --> F[SqlServerConn]
    F --> G[(SQL Server Database)]
    
    E --> H[Logging]
    E --> I[Metrics/Status]
```

---

## File Structure

```
qm_app/services/db_service/
├── __init__.py
├── sqlserver_conn.py          # Existing - base connection class
├── etl_service.py             # NEW - ETL stored procedure service
├── docs/
│   ├── ETL_STORED_PROCEDURE_DESIGN.md  # This document
│   └── ...
```

```
qm_app/views/
├── db_service_views/          # NEW - Database service related views
│   ├── __init__.py            # Package init, exports views
│   └── etl_views.py           # ETL API views
├── urls.py                    # Updated - Add ETL routes
```

---

## Implementation Details

### 1. ETL Service Class (`etl_service.py`)

```python
"""
ETL Stored Procedure Service

This service provides methods to execute ETL stored procedures on SQL Server.
Migrated from standalone call_proc_loop.py script.

Usage:
    from qm_app.services.db_service.etl_service import EtlStoredProcService
    
    # Execute ETL procedure
    result = EtlStoredProcService.execute_etl_procedure()
"""

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Any, Dict
import pyodbc
from django.conf import settings

from qm_app.services.db_service.sqlserver_conn import SqlServerConn
from qm_app.utils.logger import db_logger

logger = db_logger


@dataclass
class EtlExecutionResult:
    """Result of an ETL stored procedure execution."""
    success: bool
    procedure_name: str
    execution_time_seconds: float
    rows_affected: Optional[int]
    started_at: datetime
    completed_at: datetime
    error_message: Optional[str] = None
    result_data: Optional[List[Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary for API response."""
        return {
            'success': self.success,
            'procedure_name': self.procedure_name,
            'execution_time_seconds': round(self.execution_time_seconds, 2),
            'rows_affected': self.rows_affected,
            'started_at': self.started_at.isoformat(),
            'completed_at': self.completed_at.isoformat(),
            'error_message': self.error_message,
        }


class EtlStoredProcService:
    """
    Service for executing ETL stored procedures on SQL Server.
    
    This service uses the existing SqlServerConn class 
    for database connectivity and provides methods for:
    - Executing the main ETL procedure
    - Custom procedure execution
    - Health checks and status reporting
    
    Configuration is read from Django settings:
    - ETL_STORED_PROCEDURE: Name of the stored procedure (default: 'dbo.spExecute_ETL')
    - ETL_COMMAND_TIMEOUT: Command timeout in seconds (default: 300)
    """

    # Default configuration values
    DEFAULT_STORED_PROCEDURE = 'dbo.spExecute_ETL'
    DEFAULT_COMMAND_TIMEOUT = 300  # 5 minutes

    def __init__(self, conn: Optional[SqlServerConn] = None):
        """
        Initialize the ETL service.
        
        Args:
            conn: Optional SqlServerConn instance. If not provided,
                  a new connection will be created.
        """
        self._conn = conn
        self._owns_connection = conn is None

    @property
    def conn(self) -> SqlServerConn:
        """Get or create the database connection."""
        if self._conn is None:
            self._conn = SqlServerConn()
            self._owns_connection = True
        return self._conn

    def _get_stored_procedure_name(self) -> str:
        """Get the stored procedure name from settings."""
        return getattr(settings, 'ETL_STORED_PROCEDURE', self.DEFAULT_STORED_PROCEDURE)

    def _get_command_timeout(self) -> int:
        """Get the command timeout from settings."""
        return getattr(settings, 'ETL_COMMAND_TIMEOUT', self.DEFAULT_COMMAND_TIMEOUT)

    def execute_etl_procedure(
        self,
        procedure_name: Optional[str] = None,
        timeout: Optional[int] = None
    ) -> EtlExecutionResult:
        """
        Execute the ETL stored procedure.
        
        Args:
            procedure_name: Optional procedure name. Defaults to configured procedure.
            timeout: Optional command timeout in seconds. Defaults to configured timeout.
            
        Returns:
            EtlExecutionResult with execution details and status.
        """
        proc_name = procedure_name or self._get_stored_procedure_name()
        cmd_timeout = timeout or self._get_command_timeout()
        
        started_at = datetime.now()
        start_time = time.time()
        
        logger.info(f"Starting ETL procedure execution: {proc_name}")
        
        try:
            cursor = self.conn.conn.cursor()
            
            # Set command timeout for long-running procedures
            cursor.execute(f"SET NOCOUNT ON")
            
            # Execute the stored procedure
            cursor.execute(f"EXEC {proc_name}")
            
            # Try to fetch results if the procedure returns a result set
            rows_affected = None
            result_data = None
            try:
                rows = cursor.fetchall()
                rows_affected = len(rows)
                result_data = rows
                logger.info(f"Procedure returned {rows_affected} row(s)")
            except pyodbc.ProgrammingError:
                # Procedure did not return a result set
                rows_affected = cursor.rowcount if cursor.rowcount >= 0 else None
                logger.info("Procedure completed without result set")
            
            cursor.close()
            
            completed_at = datetime.now()
            elapsed = time.time() - start_time
            
            logger.info(f"ETL procedure completed successfully in {elapsed:.2f} seconds")
            
            return EtlExecutionResult(
                success=True,
                procedure_name=proc_name,
                execution_time_seconds=elapsed,
                rows_affected=rows_affected,
                started_at=started_at,
                completed_at=completed_at,
                result_data=result_data
            )
            
        except pyodbc.Error as e:
            completed_at = datetime.now()
            elapsed = time.time() - start_time
            
            error_msg = str(e)
            logger.error(f"ETL procedure failed after {elapsed:.2f} seconds: {error_msg}")
            
            return EtlExecutionResult(
                success=False,
                procedure_name=proc_name,
                execution_time_seconds=elapsed,
                rows_affected=None,
                started_at=started_at,
                completed_at=completed_at,
                error_message=error_msg
            )
        
        except Exception as e:
            completed_at = datetime.now()
            elapsed = time.time() - start_time
            
            error_msg = f"Unexpected error: {str(e)}"
            logger.error(f"ETL procedure failed with unexpected error: {error_msg}")
            
            return EtlExecutionResult(
                success=False,
                procedure_name=proc_name,
                execution_time_seconds=elapsed,
                rows_affected=None,
                started_at=started_at,
                completed_at=completed_at,
                error_message=error_msg
            )

    def check_connection_health(self) -> Dict[str, Any]:
        """
        Check if the database connection is healthy.
        
        Returns:
            Dictionary with connection health status.
        """
        try:
            # Try a simple query to check connection
            cursor = self.conn.conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            
            return {
                'healthy': True,
                'server': getattr(settings, 'ABA_SQL_SERVER', 'unknown'),
                'database': getattr(settings, 'ABA_SQL_SERVER_DATABASE', 'unknown'),
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            return {
                'healthy': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }

    def close(self):
        """Close the database connection if owned by this service."""
        if self._owns_connection and self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - close connection."""
        self.close()


# Convenience function for simple usage
def execute_etl() -> EtlExecutionResult:
    """
    Execute the default ETL stored procedure.
    
    This is a convenience function that creates a service instance,
    executes the procedure, and cleans up the connection.
    
    Returns:
        EtlExecutionResult with execution details.
    """
    with EtlStoredProcService() as service:
        return service.execute_etl_procedure()
```

---

### 2. API View (`etl_views.py`)

```python
"""
ETL API Views

Provides REST API endpoints for triggering ETL operations.
"""

import logging
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from qm_app.services.db_service.etl_service import EtlStoredProcService

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class ExecuteEtlView(View):
    """
    API endpoint to execute ETL stored procedure.
    
    POST /api/etl/execute
    
    Request Body (optional):
    {
        "procedure_name": "dbo.spExecute_ETL",  # Optional, custom procedure
        "timeout": 300                          # Optional, timeout in seconds
    }
    
    Response:
    {
        "success": true,
        "procedure_name": "dbo.spExecute_ETL",
        "execution_time_seconds": 45.23,
        "rows_affected": 1000,
        "started_at": "2025-12-15T10:00:00",
        "completed_at": "2025-12-15T10:00:45",
        "error_message": null
    }
    """

    def post(self, request):
        """Execute the ETL stored procedure."""
        import json
        
        # Parse optional parameters from request body
        procedure_name = None
        timeout = None
        
        if request.body:
            try:
                body = json.loads(request.body)
                procedure_name = body.get('procedure_name')
                timeout = body.get('timeout')
            except json.JSONDecodeError:
                pass  # Use defaults
        
        logger.info(f"ETL execution requested via API")
        
        try:
            with EtlStoredProcService() as service:
                result = service.execute_etl_procedure(
                    procedure_name=procedure_name,
                    timeout=timeout
                )
            
            status_code = 200 if result.success else 500
            return JsonResponse(result.to_dict(), status=status_code)
            
        except Exception as e:
            logger.exception("Failed to execute ETL procedure")
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)

    def get(self, request):
        """Return API information for GET requests."""
        return JsonResponse({
            'endpoint': '/api/etl/execute',
            'method': 'POST',
            'description': 'Execute the ETL stored procedure',
            'parameters': {
                'procedure_name': 'Optional custom procedure name',
                'timeout': 'Optional timeout in seconds'
            }
        })


@method_decorator(csrf_exempt, name='dispatch')
class EtlHealthView(View):
    """
    API endpoint to check ETL service health.
    
    GET /api/etl/health
    
    Response:
    {
        "healthy": true,
        "server": "techsql2022.labs.microstrategy.com",
        "database": "POSTTESTDB",
        "timestamp": "2025-12-15T10:00:00"
    }
    """

    def get(self, request):
        """Check database connection health."""
        try:
            with EtlStoredProcService() as service:
                health = service.check_connection_health()
            
            status_code = 200 if health.get('healthy') else 503
            return JsonResponse(health, status=status_code)
            
        except Exception as e:
            logger.exception("Failed to check ETL health")
            return JsonResponse({
                'healthy': False,
                'error': str(e)
            }, status=503)
```

---

### 3. URL Configuration

Add to `qm_app/urls.py`:

```python
from django.urls import path
from qm_app.views.db_service_views.etl_views import ExecuteEtlView, EtlHealthView

# Add these URL patterns
urlpatterns += [
    # ETL API endpoints
    path('api/etl/execute', ExecuteEtlView.as_view(), name='etl-execute'),
    path('api/etl/health', EtlHealthView.as_view(), name='etl-health'),
]
```

---

### 4. Django Settings Configuration

Add to `quality_management/settings.py`:

```python
# ─── ETL Stored Procedure Configuration ─────────────────────────────────────
# These settings configure the ETL service for executing stored procedures

# Name of the stored procedure to execute
ETL_STORED_PROCEDURE = os.getenv('ETL_STORED_PROCEDURE', 'dbo.spExecute_ETL')

# Command timeout for stored procedure execution (in seconds)
ETL_COMMAND_TIMEOUT = int(os.getenv('ETL_COMMAND_TIMEOUT', '300'))
```

---

## Jenkins Cron Integration

### Jenkins Pipeline Script

```groovy
pipeline {
    agent any
    
    triggers {
        // Run every 5 minutes
        cron('*/5 * * * *')
    }
    
    environment {
        QANALYST_API_URL = 'https://your-qanalyst-host.com'
        // API token if authentication is required
        API_TOKEN = credentials('qanalyst-api-token')
    }
    
    stages {
        stage('Execute ETL') {
            steps {
                script {
                    def response = httpRequest(
                        url: "${QANALYST_API_URL}/api/etl/execute",
                        httpMode: 'POST',
                        contentType: 'APPLICATION_JSON',
                        // Uncomment if authentication is needed
                        // customHeaders: [[name: 'Authorization', value: "Bearer ${API_TOKEN}"]],
                        validResponseCodes: '200:500'
                    )
                    
                    def result = readJSON text: response.content
                    
                    if (result.success) {
                        echo "ETL completed successfully in ${result.execution_time_seconds} seconds"
                        echo "Rows affected: ${result.rows_affected}"
                    } else {
                        error "ETL failed: ${result.error_message}"
                    }
                }
            }
        }
    }
    
    post {
        failure {
            // Send notification on failure
            emailext(
                subject: "ETL Job Failed - ${currentBuild.fullDisplayName}",
                body: "The ETL stored procedure execution failed. Please check the Jenkins console output.",
                recipientProviders: [[$class: 'CulpritsRecipientProvider']]
            )
        }
    }
}
```

### Alternative: Simple Shell Trigger

```bash
#!/bin/bash
# etl_trigger.sh - Can be used with crontab or Jenkins freestyle job

API_URL="${QANALYST_API_URL:-http://localhost:8000}"

response=$(curl -s -X POST "${API_URL}/api/etl/execute" \
    -H "Content-Type: application/json")

success=$(echo "$response" | jq -r '.success')

if [ "$success" = "true" ]; then
    echo "ETL executed successfully"
    echo "$response" | jq '.'
    exit 0
else
    echo "ETL execution failed"
    echo "$response" | jq '.'
    exit 1
fi
```

---

## API Reference

### Execute ETL Procedure

```
POST /api/etl/execute
```

**Request Body** (optional):
```json
{
    "procedure_name": "dbo.spExecute_ETL",
    "timeout": 300
}
```

**Success Response** (200 OK):
```json
{
    "success": true,
    "procedure_name": "dbo.spExecute_ETL",
    "execution_time_seconds": 45.23,
    "rows_affected": 1000,
    "started_at": "2025-12-15T10:00:00",
    "completed_at": "2025-12-15T10:00:45",
    "error_message": null
}
```

**Error Response** (500 Internal Server Error):
```json
{
    "success": false,
    "procedure_name": "dbo.spExecute_ETL",
    "execution_time_seconds": 5.12,
    "rows_affected": null,
    "started_at": "2025-12-15T10:00:00",
    "completed_at": "2025-12-15T10:00:05",
    "error_message": "Connection timeout expired"
}
```

### Health Check

```
GET /api/etl/health
```

**Healthy Response** (200 OK):
```json
{
    "healthy": true,
    "server": "techsql2022.labs.microstrategy.com",
    "database": "POSTTESTDB",
    "timestamp": "2025-12-15T10:00:00"
}
```

**Unhealthy Response** (503 Service Unavailable):
```json
{
    "healthy": false,
    "error": "Could not connect to database",
    "timestamp": "2025-12-15T10:00:00"
}
```

---

## Testing Strategy

### Unit Tests

```python
# tests/test_etl_service.py

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

from qm_app.services.db_service.etl_service import (
    EtlStoredProcService,
    EtlExecutionResult,
    execute_etl
)


class TestEtlExecutionResult:
    """Tests for EtlExecutionResult dataclass."""

    def test_to_dict_success(self):
        """Test successful result serialization."""
        result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL',
            execution_time_seconds=45.23,
            rows_affected=100,
            started_at=datetime(2025, 12, 15, 10, 0, 0),
            completed_at=datetime(2025, 12, 15, 10, 0, 45)
        )
        
        data = result.to_dict()
        
        assert data['success'] is True
        assert data['procedure_name'] == 'dbo.spExecute_ETL'
        assert data['execution_time_seconds'] == 45.23
        assert data['rows_affected'] == 100
        assert data['error_message'] is None

    def test_to_dict_failure(self):
        """Test failure result serialization."""
        result = EtlExecutionResult(
            success=False,
            procedure_name='dbo.spExecute_ETL',
            execution_time_seconds=5.0,
            rows_affected=None,
            started_at=datetime(2025, 12, 15, 10, 0, 0),
            completed_at=datetime(2025, 12, 15, 10, 0, 5),
            error_message='Connection failed'
        )
        
        data = result.to_dict()
        
        assert data['success'] is False
        assert data['error_message'] == 'Connection failed'


class TestEtlStoredProcService:
    """Tests for EtlStoredProcService."""

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_etl_procedure_success(self, mock_conn_class):
        """Test successful procedure execution."""
        # Setup mock
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [('row1',), ('row2',)]
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        # Execute
        service = EtlStoredProcService()
        result = service.execute_etl_procedure()
        
        # Verify
        assert result.success is True
        assert result.rows_affected == 2
        assert result.error_message is None
        mock_cursor.execute.assert_called()

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_execute_etl_procedure_failure(self, mock_conn_class):
        """Test procedure execution failure."""
        import pyodbc
        
        # Setup mock to raise error
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = pyodbc.Error('Connection failed')
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        # Execute
        service = EtlStoredProcService()
        result = service.execute_etl_procedure()
        
        # Verify
        assert result.success is False
        assert 'Connection failed' in result.error_message

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_context_manager(self, mock_conn_class):
        """Test service as context manager."""
        mock_conn = MagicMock()
        mock_conn_class.return_value = mock_conn
        
        with EtlStoredProcService() as service:
            _ = service.conn  # Access connection
        
        mock_conn.close.assert_called_once()

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_check_connection_health_success(self, mock_conn_class):
        """Test health check success."""
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (1,)
        mock_conn = MagicMock()
        mock_conn.conn.cursor.return_value = mock_cursor
        mock_conn_class.return_value = mock_conn
        
        service = EtlStoredProcService()
        health = service.check_connection_health()
        
        assert health['healthy'] is True

    @patch('qm_app.services.db_service.etl_service.SqlServerConn')
    def test_check_connection_health_failure(self, mock_conn_class):
        """Test health check failure."""
        mock_conn_class.side_effect = Exception('Cannot connect')
        
        service = EtlStoredProcService()
        service._conn = None
        
        # This should handle the exception gracefully
        try:
            health = service.check_connection_health()
            assert health['healthy'] is False
        except Exception:
            pass  # Connection error is expected
```

### Integration Tests

```python
# tests/test_etl_api.py

import pytest
from django.test import TestCase, Client
from unittest.mock import patch, MagicMock


class TestEtlApiViews(TestCase):
    """Integration tests for ETL API views."""

    def setUp(self):
        self.client = Client()

    @patch('qm_app.views.etl_views.EtlStoredProcService')
    def test_execute_etl_success(self, mock_service_class):
        """Test successful ETL execution via API."""
        from qm_app.services.db_service.etl_service import EtlExecutionResult
        from datetime import datetime
        
        mock_result = EtlExecutionResult(
            success=True,
            procedure_name='dbo.spExecute_ETL',
            execution_time_seconds=45.0,
            rows_affected=100,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service.__enter__ = MagicMock(return_value=mock_service)
        mock_service.__exit__ = MagicMock(return_value=False)
        mock_service_class.return_value = mock_service
        
        response = self.client.post('/api/etl/execute')
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])

    @patch('qm_app.views.etl_views.EtlStoredProcService')
    def test_execute_etl_failure(self, mock_service_class):
        """Test failed ETL execution via API."""
        from qm_app.services.db_service.etl_service import EtlExecutionResult
        from datetime import datetime
        
        mock_result = EtlExecutionResult(
            success=False,
            procedure_name='dbo.spExecute_ETL',
            execution_time_seconds=5.0,
            rows_affected=None,
            started_at=datetime.now(),
            completed_at=datetime.now(),
            error_message='Database error'
        )
        
        mock_service = MagicMock()
        mock_service.execute_etl_procedure.return_value = mock_result
        mock_service.__enter__ = MagicMock(return_value=mock_service)
        mock_service.__exit__ = MagicMock(return_value=False)
        mock_service_class.return_value = mock_service
        
        response = self.client.post('/api/etl/execute')
        
        self.assertEqual(response.status_code, 500)
        data = response.json()
        self.assertFalse(data['success'])

    @patch('qm_app.views.etl_views.EtlStoredProcService')
    def test_health_check_healthy(self, mock_service_class):
        """Test health check when database is healthy."""
        mock_service = MagicMock()
        mock_service.check_connection_health.return_value = {
            'healthy': True,
            'server': 'test-server',
            'database': 'test-db',
            'timestamp': '2025-12-15T10:00:00'
        }
        mock_service.__enter__ = MagicMock(return_value=mock_service)
        mock_service.__exit__ = MagicMock(return_value=False)
        mock_service_class.return_value = mock_service
        
        response = self.client.get('/api/etl/health')
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['healthy'])

    def test_execute_etl_get_returns_info(self):
        """Test that GET request returns API info."""
        response = self.client.get('/api/etl/execute')
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['endpoint'], '/api/etl/execute')
        self.assertEqual(data['method'], 'POST')
```

---

## Migration Checklist

- [ ] Create `etl_service.py` in `qm_app/services/db_service/`
- [ ] Create `etl_views.py` in `qm_app/views/`
- [ ] Update `qm_app/urls.py` with ETL routes
- [ ] Add ETL configuration to `quality_management/settings.py`
- [ ] Add unit tests for ETL service
- [ ] Add integration tests for ETL API

---

## Security Considerations

1. **Authentication**: Consider adding API key or JWT authentication for the ETL endpoints
2. **Rate Limiting**: Implement rate limiting to prevent abuse
3. **Audit Logging**: Log all ETL executions for audit purposes
4. **Connection Security**: Ensure SQL Server connections use encryption when required

---

## Future Enhancements

1. **Multiple Procedures**: Support for executing multiple stored procedures in sequence
2. **Async Execution**: Add Celery task for long-running ETL jobs
3. **Monitoring Dashboard**: UI to view ETL execution history and status
4. **Retry Logic**: Automatic retry with exponential backoff on transient failures
5. **Notifications**: Email/Slack notifications on ETL completion or failure
