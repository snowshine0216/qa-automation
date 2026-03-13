# Visual Diff Service - Celery Task Implementation

**Related**: [Refactoring Design](./REFACTORING_DESIGN.md)

## Overview

This document describes the Celery task implementation for the Visual Diff Service, replacing the current threading-based background processing.

## Celery Task Design

### File: `qm_app/services/visual_diff/tasks.py` (NEW)

```python
from celery import shared_task
from qm_app.services.visual_diff.main import VisualDiffAnalyzer
from qm_app.services.visual_diff.data_model import JenkinsCredentials
from qm_app.services.cache_service.cache_utils import safe_cache_set
import asyncio

@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    time_limit=3600,  # 1 hour hard limit (matches CELERY_TASK_SOFT_TIME_LIMIT)
    soft_time_limit=3300,  # 55 minutes soft limit
    queue='visual_diff'  # Route to dedicated visual_diff queue
)
def visual_diff_analysis_task(
    self,
    jenkins_url: str,
    username: str = None,
    api_token: str = None,
    max_jobs: int = None,
    cache_enabled: bool = True,
    vision_model: str = "qwen/qwen3-vl-8b-instruct"
):
    """
    Celery task for visual diff analysis with granular progress tracking.
    
    This task executes a 4-step analysis workflow:
    1. Scrape Jenkins (0-10%)
    2. Convert Images (10-55% with granular progress)
    3. AI Analysis (55-80% with granular progress) - Two-Phase Save Phase 1
    4. Generate Report & Save (80-100%) - Two-Phase Save Phase 2
    
    Two-Phase Save Workflow:
    - Phase 1 (Step 3): Process all tests WITHOUT saving to DB
    - Phase 2 (Step 4): Save report summary first, then batch save test analyses
    
    Args:
        self: Celery task instance (bound)
        jenkins_url: Jenkins view/job URL
        username: Optional Jenkins username
        api_token: Optional Jenkins API token
        max_jobs: Max jobs to analyze
        cache_enabled: Enable database caching for analysis results
        vision_model: Vision model to use
    
    Returns:
        dict: Analysis results with structure:
            {
                'status': 'success',
                'summary_report': {...},  # Statistics and classification
                'group_analysis_results': [...],  # Detailed test results
                'report_id': int,  # Database report ID
                'saved_count': int  # Number of test analyses saved
            }
    
    Raises:
        Retries on failure up to 3 times with 60s delay
    """
    try:
        # Initialize task state
        self.update_state(
            state='PROGRESS',
            meta={'progress': 0, 'message': 'Initializing analysis...'}
        )
        
        # Prepare credentials
        credentials = None
        if username and api_token:
            credentials = JenkinsCredentials(
                username=username,
                password=api_token
            )
        
        # Run async analysis with granular progress tracking
        async def run():
            # Note: VisualDiffAnalyzer uses async context manager
            async with VisualDiffAnalyzer(
                jenkins_url=jenkins_url,
                credentials=credentials,
                cache_enabled=cache_enabled,
                vision_model=vision_model,
                task_id=self.request.id,
                celery_task=self  # Pass task for direct progress updates
            ) as analyzer:
                # analyzer.analyze() handles:
                # - Step 1: Scrape Jenkins (10%)
                # - Step 2: Convert Images with progress callback (30-55%)
                # - Step 3: AI Analysis with progress callback (55-80%)
                # - Step 4: Generate Report & Two-Phase Save (80-100%)
                return await analyzer.analyze(max_jobs=max_jobs)
        
        result = asyncio.run(run())
        
        # Cache result for quick retrieval (1 hour TTL)
        safe_cache_set(
            f'visual_diff_result:{self.request.id}',
            result,
            timeout=3600
        )
        
        return result
        
    except Exception as exc:
        # Update task state to FAILURE with error details
        self.update_state(
            state='FAILURE',
            meta={
                'progress': 0,
                'message': f'Analysis failed: {str(exc)}',
                'error': str(exc)
            }
        )
        # Retry on failure (max 3 retries, 60s delay)
        raise self.retry(exc=exc)

```

## Progress Tracking Details

### Progress Breakdown
The task provides granular progress updates throughout the analysis workflow:

| Step | Progress Range | Description | Granularity |
|------|---------------|-------------|-------------|
| **Initialization** | 0% | Task startup | Single update |
| **Step 1: Scrape Jenkins** | 10% | Fetch test data from Jenkins | Single update |
| **Step 2: Convert Images** | 30-55% | Convert Jenkins URLs to data URIs | Per-image updates via callback |
| **Step 3: AI Analysis** | 55-80% | Process tests with vision model | Per-test updates via callback |
| **Step 4: Generate Report** | 80% | Calculate statistics | Single update |
| **Step 5: Save Report** | 85% | Save report summary to DB | Single update |
| **Step 6: Save Test Analyses** | 90% | Batch save test results | Single update |
| **Completion** | 100% | Analysis finished | Final update |

### Progress Callbacks
The analyzer uses progress callbacks to provide real-time updates during long-running operations:

**Image Conversion Progress:**
```python
def conversion_progress_callback(current: int, total: int):
    """Called after each image conversion"""
    progress = 30 + int((current / total) * 25)  # Maps to 30-55% range
    self.update_state(
        state='PROGRESS',
        meta={
            'progress': progress,
            'message': f'Converting images... {current}/{total}'
        }
    )
```

**AI Analysis Progress:**
```python
def analysis_progress_callback(current: int, total: int):
    """Called after each test group analysis"""
    progress = 55 + int((current / total) * 25)  # Maps to 55-80% range
    self.update_state(
        state='PROGRESS',
        meta={
            'progress': progress,
            'message': f'Analyzing with AI... {current}/{total}'
        }
    )
```

### Two-Phase Save Implementation

**Phase 1: Process Without Saving (Step 3)**
```python
# AI analysis processes all tests in memory only
group_analysis_results = await self.processor.process_test_groups(
    test_groups=converted_groups,
    cache_enabled=self.cache_enabled,
    save_to_db=False,  # ← KEY: Don't save during processing
    progress_callback=analysis_progress_callback
)
```

**Phase 2: Atomic Save (Steps 4-6)**
```python
# 1. Generate statistics (80%)
summary_report = await report_generator.generate_grouped_statistics(...)

# 2. Save report summary FIRST to get report_id (85%)
report_id = save_analysis_report_to_db(...)

# 3. Batch save all test analyses with report_id (90%)
saved_count = batch_save_analysis_results(all_analysis_results, report_id)
```

**Benefits of Two-Phase Save:**
- ✅ Proper parent-child relationship (all tests linked to report)
- ✅ Atomic report creation (report + tests saved together)
- ✅ No orphaned test analyses in database
- ✅ Better error handling and rollback capability
- ✅ Faster processing (no DB writes during AI analysis)

## Configuration

### Celery Configuration

**File**: `quality_management/settings.py` (UPDATED)

```python
# ============================================================================
# Celery Configuration
# ============================================================================
# Celery broker URL (using Redis)
CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', REDIS_URL)

# Celery result backend (using Redis)
CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', REDIS_URL)

# Celery task settings
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_ENABLE_UTC = True

# Task result expiration (7 days)
CELERY_RESULT_EXPIRES = 60 * 60 * 24 * 7

# Task execution settings
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 60 * 60 * 2  # 2 hours hard limit
CELERY_TASK_SOFT_TIME_LIMIT = 60 * 60  # 1 hour soft limit

# Worker settings
CELERY_WORKER_PREFETCH_MULTIPLIER = 1  # Disable prefetching for long-running tasks
CELERY_WORKER_MAX_TASKS_PER_CHILD = 100  # Restart worker after 100 tasks

# Task routing - Route tasks to dedicated queues
CELERY_TASK_ROUTES = {
    'qm_app.tasks.aba_tasks.*': {'queue': 'aba'},
    'qm_app.services.visual_diff.tasks.visual_diff_analysis_task': {'queue': 'visual_diff'},
}

# Queue definitions
CELERY_TASK_QUEUES = {
    'default': {
        'exchange': 'default',
        'routing_key': 'default',
    },
    'aba': {
        'exchange': 'aba',
        'routing_key': 'aba',
    },
    'visual_diff': {
        'exchange': 'visual_diff',
        'routing_key': 'visual_diff',
    },
}

# Default queue for tasks without explicit routing
CELERY_TASK_DEFAULT_QUEUE = 'default'
```

### Docker Compose Configuration

**File**: `docker-compose.yml` (UPDATED)

```yaml
services:
  # Celery worker for async background tasks (ABA, Visual Diff, etc.)
  # Listens to multiple queues:
  # - default: general tasks
  # - aba: long-running ABA analysis tasks (up to 2 hours)
  # - visual_diff: visual diff analysis tasks (up to 1 hour)
  celery:
    build: .
    command: celery -A quality_management worker --loglevel=info --concurrency=4 -Q default,aba,visual_diff
    env_file:
      - ./.env
    environment:
      - MSSQL_SERVER=${MSSQL_SERVER:-techsql2022.labs.microstrategy.com}
      - MSSQL_PORT=${MSSQL_PORT:-1433}
      - MSSQL_DATABASE=${MSSQL_DATABASE:-POSTTESTDB}
      - MSSQL_USERNAME=${MSSQL_USERNAME:-POSTTESTDB}
      - MSSQL_PASSWORD=${MSSQL_PASSWORD:-POSTTESTDB}
      - SQL_SERVER_DRIVER=${SQL_SERVER_DRIVER:-ODBC Driver 17 for SQL Server}
      - ACCEPT_EULA=Y
      - CELERY_WORKER_CONCURRENCY=${CELERY_WORKER_CONCURRENCY:-4}
    volumes:
      - ./data:/app/data
      - ./reports:/app/reports
      - ./logs:/app/logs
      - ./uploads:/app/uploads
      - ./downloads:/app/downloads
      - ./backups:/app/backups
      - static_volume:/app/staticfiles  # Required for report generation CSS
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
      minio:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "celery -A quality_management inspect ping -d celery@$$HOSTNAME"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 30s
    restart: always
```

**Important Notes:**

1. **Queue Priority**: The worker listens to queues in order: `default,aba,visual_diff`
   - Tasks are processed in the order queues are specified
   - All queues share the same worker pool (concurrency=4)

2. **Environment Variables**:
   - `CELERY_WORKER_CONCURRENCY`: Control worker concurrency (default: 4)
   - Database and Redis credentials inherited from `.env`

3. **Dependencies**:
   - Requires healthy `db`, `redis`, and `minio` services
   - MinIO needed for storing visual diff images

4. **Volumes**:
   - `static_volume` required for accessing CSS during report generation
   - `logs` directory for Celery worker logs

## Frontend Integration

### Task Status API Endpoint

**File**: `qm_app/views/visual_diff_views.py` (NEW)

```python
from django.http import JsonResponse
from celery.result import AsyncResult

def visual_diff_task_status(request, task_id):
    """
    Get the status of a visual diff analysis task.
    
    Returns:
        JSON response with task state and progress:
        {
            'state': 'PROGRESS' | 'SUCCESS' | 'FAILURE' | 'PENDING',
            'meta': {
                'progress': 0-100,
                'message': 'Current operation...'
            },
            'result': {...}  # Only present when state='SUCCESS'
        }
    """
    task = AsyncResult(task_id)
    
    response_data = {
        'state': task.state,
        'task_id': task_id
    }
    
    if task.state == 'PROGRESS':
        response_data.update({
            'meta': task.info,
            'progress': task.info.get('progress', 0),
            'message': task.info.get('message', '')
        })
    elif task.state == 'SUCCESS':
        response_data.update({
            'result': task.result,
            'progress': 100,
            'message': 'Analysis completed successfully'
        })
    elif task.state == 'FAILURE':
        response_data.update({
            'meta': task.info,
            'error': str(task.info.get('error', 'Unknown error')),
            'message': task.info.get('message', 'Analysis failed')
        })
    else:  # PENDING
        response_data.update({
            'progress': 0,
            'message': 'Task is queued...'
        })
    
    return JsonResponse(response_data)
```

### Frontend Progress Polling

**File**: `static/visual_diff/js/services/task-service.js` (NEW)

```javascript
/**
 * Task service for polling visual diff analysis progress
 */
export class TaskService {
    constructor(taskId) {
        this.taskId = taskId;
        this.pollInterval = 1000; // 1 second
        this.pollTimer = null;
    }
    
    /**
     * Start polling for task progress
     * @param {Function} onProgress - Callback for progress updates (progress, message)
     * @param {Function} onComplete - Callback when task completes (result)
     * @param {Function} onError - Callback on error (error)
     */
    startPolling(onProgress, onComplete, onError) {
        this.pollTimer = setInterval(async () => {
            try {
                const response = await fetch(
                    `/api/visual-diff/task-status/${this.taskId}/`
                );
                const data = await response.json();
                
                if (data.state === 'PROGRESS') {
                    // Update progress bar and message
                    onProgress(data.progress, data.message);
                } else if (data.state === 'SUCCESS') {
                    // Task completed successfully
                    this.stopPolling();
                    onComplete(data.result);
                } else if (data.state === 'FAILURE') {
                    // Task failed
                    this.stopPolling();
                    onError(data.error || data.message);
                } else if (data.state === 'PENDING') {
                    // Task is queued
                    onProgress(0, 'Task is queued...');
                }
            } catch (error) {
                this.stopPolling();
                onError(`Failed to fetch task status: ${error.message}`);
            }
        }, this.pollInterval);
    }
    
    /**
     * Stop polling
     */
    stopPolling() {
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
        }
    }
}

// Example usage:
// const taskService = new TaskService(taskId);
// taskService.startPolling(
//     (progress, message) => {
//         updateProgressBar(progress);
//         updateStatusMessage(message);
//     },
//     (result) => {
//         showResults(result);
//     },
//     (error) => {
//         showError(error);
//     }
// );
```

### URL Configuration

**File**: `qm_app/urls/visual_diff_urls.py` (UPDATED)

```python
from django.urls import path
from qm_app.views import visual_diff_views

urlpatterns = [
    # ... existing patterns ...
    
    # Task status endpoint
    path(
        'task-status/<str:task_id>/',
        visual_diff_views.visual_diff_task_status,
        name='visual_diff_task_status'
    ),
]
```

## Celery Worker Management

### Monitoring with Flower

The project includes Flower for real-time Celery task monitoring:

```yaml
# docker-compose.yml
flower:
  build: .
  command: celery -A quality_management flower --port=5555 --broker=redis://redis:6379/0
  env_file:
    - ./.env
  ports:
    - "5555:5555"
  depends_on:
    - redis
    - celery
  restart: always
```

**Access Flower Dashboard**: `http://localhost:5555`

**Features**:
- Real-time task monitoring
- Worker status and statistics
- Task history and results
- Performance metrics
- Queue monitoring

### Starting Celery Worker

**Development (local)**:
```bash
# Start worker with all queues
celery -A quality_management worker --loglevel=info --concurrency=4 -Q default,aba,visual_diff

# Start worker with only visual_diff queue
celery -A quality_management worker --loglevel=info --concurrency=2 -Q visual_diff
```

**Production (Docker)**:
```bash
# Start all services including Celery worker
docker-compose up -d

# Check Celery worker logs
docker-compose logs -f celery

# Restart Celery worker
docker-compose restart celery

# Check worker health
docker-compose exec celery celery -A quality_management inspect ping
```

### Task Execution Flow

1. **Client initiates analysis** via web UI or API
2. **Django view** calls `visual_diff_analysis_task.delay()` to queue task
3. **Celery worker** picks up task from `visual_diff` queue
4. **Task executes** with progress updates via `update_state()`
5. **Result stored** in Redis result backend (7-day TTL)
6. **Client polls** task status endpoint for progress
7. **Task completes** and result returned to client

### Integration with Existing Infrastructure

**Redis**:
- Shared broker for all Celery queues
- Result backend for task state storage
- Channel layer for Django Channels (WebSocket support)
- Cache backend for application caching

**PostgreSQL**:
- Visual diff analysis results storage
- Report summaries with parent-child relationships
- User session data

**MinIO**:
- Image storage for visual diff screenshots
- Test report artifacts
- 7-day TTL for automatic cleanup

## Benefits Over Threading

| Aspect | Threading | Celery |
|--------|-----------|--------|
| **Persistence** | Lost on restart | Persisted in backend |
| **Distribution** | Single process | Distributed workers |
| **Monitoring** | Manual tracking | Built-in monitoring with granular progress |
| **Retry** | Manual implementation | Automatic retry (3x with 60s delay) |
| **State** | Module-level dicts | Celery backend with progress updates |
| **Scalability** | Limited | Horizontal scaling across workers |
| **Progress Tracking** | Custom implementation | Native Celery state management |
| **Error Handling** | Basic try-catch | Automatic retry + state tracking |
| **Task Queuing** | In-memory queue | Redis-backed persistent queue |
| **Result Storage** | Manual caching | Automatic result backend + Redis cache |

## Key Improvements

### 1. Granular Progress Tracking
- **Real-time updates** during image conversion (30-55%)
- **Per-test progress** during AI analysis (55-80%)
- **Frontend polling** can show exact progress and current operation

### 2. Two-Phase Save Workflow
- **Phase 1**: Process all tests in memory without DB writes
- **Phase 2**: Atomic save of report + all test analyses
- **Benefits**: No orphaned records, proper relationships, better performance

### 3. Robust Error Handling
- **Automatic retries** on transient failures (max 3 attempts)
- **State preservation** during retries
- **Detailed error messages** in task meta for debugging

### 4. Production-Ready Features
- **Task queuing** for handling concurrent requests
- **Worker distribution** for parallel processing (concurrency=4)
- **Result caching** for quick retrieval (1-hour TTL)
- **Time limits** to prevent runaway tasks
  - Hard limit: 1 hour (3600s)
  - Soft limit: 55 minutes (3300s)
- **Result expiration**: 7 days (matches CELERY_RESULT_EXPIRES)
- **Health checks**: Celery worker health monitoring via Docker
- **Dedicated queue**: `visual_diff` queue for isolation from other tasks
- **Worker management**: Auto-restart after 100 tasks (CELERY_WORKER_MAX_TASKS_PER_CHILD)
