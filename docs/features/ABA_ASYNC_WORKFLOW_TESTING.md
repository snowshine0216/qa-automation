# ABA Async Workflow Enhancement - Testing Guide

## Overview

The ABA Async Workflow Enhancement has been successfully implemented. This guide will help you test the new async workflow functionality from the UI.

## What's New

### 🚀 Async Workflow Processing
- **No More Timeouts**: Long-running jobs (>1 hour) now execute in the background without browser/server timeouts
- **Real-time Progress**: See detailed progress updates every 2 seconds
- **Console Logging**: View detailed logs with timestamps and status indicators
- **5-Stage Workflow**: Track progress through each stage (0-20%, 20-40%, 40-60%, 60-85%, 85-100%)

### 📊 Progress Tracking
- **Progress Bar**: Visual progress indicator (0-100%)
- **Console Output**: Real-time logs with emoji indicators (ℹ️, ✅, ❌, ⚠️)
- **Stage Information**: Current stage name and progress
- **Error Details**: Detailed error messages if something fails

## Prerequisites

Before testing, ensure the following services are running:

### 1. Redis (Required for Celery)
```bash
# Check if Redis is running
redis-cli ping
# Should return: PONG

# If not running, start Redis
redis-server
```

### 2. Celery Worker (Required for Background Tasks)
```bash
# Start Celery worker in a separate terminal
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst

# IMPORTANT: Must specify queues to listen to (default and aba)
# - default: general tasks
# - aba: long-running ABA analysis tasks
celery -A quality_management worker --loglevel=info -Q default,aba

# For development with auto-reload:
celery -A quality_management worker --loglevel=info --pool=solo -Q default,aba
```

### 3. Django Development Server
```bash
# Start Django server
python manage.py runserver
```

## Deployment Options

### Option A: Docker Compose (Recommended for Production)

If you're using Docker Compose, the services are already configured:

```bash
# Production deployment
docker-compose up -d

# Development deployment
docker-compose -f docker-compose.dev.yml up -d

# Check service status
docker-compose ps

# View Celery worker logs
docker-compose logs -f celery

# View all logs
docker-compose logs -f
```

The docker-compose setup includes:
- ✅ **PostgreSQL** database
- ✅ **Redis** for Celery broker/backend
- ✅ **Celery Worker** for async tasks (4 workers in production, 1 in dev)
- ✅ **Django Web Server** (Gunicorn/Uvicorn in production, dev server in dev)
- ✅ **Nginx** (production only)
- 🔧 **Flower** (optional monitoring dashboard - uncomment in docker-compose.yml)

### Option B: Local Development (Manual Setup)

For local development without Docker, follow the prerequisites below.

## Testing Steps


### Test 1: Full Workflow with Console Output

1. **Navigate to ABA Test Analysis Page**
   - Go to: `http://localhost:8000/aba/test-analysis/`

2. **Expand Report Generation Section**
   - The "Report Generation" section should be open by default
   - You should see two columns:
     - Left: "Generate New Report" form
     - Right: "Workflow Console" panel

3. **Enter Build Information**
   - Build Number: `11.5.0700.0096` (or any valid build)
   - Consolidate Status: Select "None" or appropriate status

4. **Click "Full Workflow" Button**
   - The workflow should start immediately
   - You should see:
     - Console panel showing "Starting full workflow..."
     - Task ID logged in console
     - Progress bar starting to fill

5. **Monitor Progress**
   - Watch the console for real-time logs:
     ```
     [15:30:01] ℹ️ Starting full workflow...
     [15:30:02] ℹ️ Task started (ID: abc-123-def-456)
     [15:30:03] ℹ️ Starting build sync for build 11.5.0700.0096...
     [15:30:04] ℹ️ Fetching build metadata from Jenkins...
     [15:30:10] ℹ️ Build sync complete: 1 builds synced
     [15:30:11] ℹ️ Syncing test results for build 11.5.0700.0096...
     ...
     ```
   - Progress bar should update smoothly from 0% to 100%
   - Current stage should be displayed

6. **Verify Completion**
   - After completion, you should see:
     - ✅ Success message in console
     - Progress bar at 100%
     - Report status showing success with report count
     - "Refresh Reports" button

### Test 2: Error Handling

1. **Test with Invalid Build Number**
   - Enter: `invalid-build`
   - Click "Full Workflow"
   - Should see validation error immediately

2. **Test with Non-existent Build**
   - Enter: `99.9.9999.9999`
   - Click "Full Workflow"
   - Should see error in console with details

### Test 3: Console Features

1. **Clear Console**
   - Click "Clear" button in console header
   - Console should be cleared

2. **Auto-scroll**
   - Console should auto-scroll to show latest logs

3. **Progress Bar**
   - Should show smooth progress from 0% to 100%
   - Should display percentage text

## Expected Console Output Example

```
[15:30:01] ℹ️ Starting full workflow...
[15:30:02] ℹ️ Task started (ID: 1a2b3c4d-5e6f-7g8h-9i0j-k1l2m3n4o5p6)
[15:30:03] ℹ️ Starting build sync for build 11.5.0700.0096...
[15:30:04] ℹ️ Fetching build metadata from Jenkins...
[15:30:10] ℹ️ Build sync complete: 1 builds synced
[15:30:11] ℹ️ Syncing test results for build 11.5.0700.0096...
[15:30:12] ℹ️ Fetching test result items from database...
[15:30:20] ℹ️ Test sync complete: 1523 test items
[15:30:21] ℹ️ Preparing analysis data and storing RAG embeddings...
[15:30:22] ℹ️ Loading test items from database...
[15:30:23] ℹ️ Found 1523 test items to process
[15:30:24] ℹ️ Starting RAG embedding generation...
[15:30:30] ℹ️ RAG storage: batch 1/153 (10 items, 10/1523 total)
[15:30:35] ℹ️ RAG storage: batch 2/153 (10 items, 20/1523 total)
...
[15:45:30] ℹ️ RAG storage complete: 1523 items indexed
[15:45:31] ℹ️ Analyzing build 11.5.0700.0096 with LLM...
[15:45:32] ℹ️ Loading failure groups...
[15:45:33] ℹ️ Found 47 failure groups to analyze
[15:45:34] ℹ️ LLM analysis: group 1/47 - 'Connection Timeout' (23 failures)
...
[16:10:22] ℹ️ Analysis complete: 47 groups analyzed
[16:10:23] ℹ️ Generating final report...
[16:10:30] ✅ Task completed successfully
```

## Troubleshooting

### Issue: "Task not found or expired"
**Solution**: 
- Ensure Celery worker is running
- Check Redis connection
- Verify task was created successfully

### Issue: No console output
**Solution**:
- Check browser console for JavaScript errors
- Verify polling service is working
- Check network tab for API calls to `/aba/api/task/{id}/status/`

### Issue: Progress stuck at 0%
**Solution**:
- Check Celery worker logs
- Verify task is running: `celery -A quality_management inspect active`
- Check for errors in Django logs

### Issue: Celery worker not starting
**Solution**:
```bash
# Install Celery if not installed
pip install celery redis

# Check Redis connection
redis-cli ping

# Start worker with verbose logging (must specify queues!)
celery -A quality_management worker --loglevel=debug -Q default,aba
```

### Issue: Tasks stuck in queue / not being processed
**Solution**:
- Ensure worker is listening to the correct queues (`-Q default,aba`)
- Check which queues have pending tasks: `celery -A quality_management inspect reserved`
- ABA tasks route to `aba` queue, other tasks to `default` queue

## API Endpoints

### Start Workflow
```
POST /aba/api/start-workflow/
Content-Type: application/json

{
  "build_number": "11.5.0700.0096",
  "consolidate_status": 0
}

Response:
{
  "status": "started",
  "task_id": "1a2b3c4d-5e6f-7g8h-9i0j-k1l2m3n4o5p6",
  "message": "Full workflow started for build 11.5.0700.0096"
}
```

### Check Task Status
```
GET /aba/api/task/{task_id}/status/

Response:
{
  "status": "running",
  "progress": 45,
  "message": "RAG storage: batch 50/153",
  "current_stage": "prepare_analysis",
  "stage_number": 3,
  "total_stages": 5,
  "logs": [
    "[15:30:01] ℹ️ Starting full workflow...",
    "[15:30:02] ℹ️ Task started...",
    ...
  ]
}
```

## Files Modified/Created

### Backend
- ✅ `qm_app/services/aba_v2/task_manager/task_manager.py` - Task manager
- ✅ `qm_app/tasks/aba_tasks.py` - Celery tasks
- ✅ `qm_app/serializers/aba_serializers.py` - Request validators
- ✅ `qm_app/views/aba/async_views.py` - Async views
- ✅ `qm_app/urls/aba_api_urls.py` - URL routes
- ✅ `quality_management/celery.py` - Celery config
- ✅ `quality_management/__init__.py` - Celery app import
- ✅ `quality_management/settings.py` - Celery settings

### Frontend
- ✅ `static/aba/javascript/analysis/services/aba-polling-service.js` - Polling service
- ✅ `static/aba/javascript/analysis/components/progress-tracker.js` - Progress tracker
- ✅ `static/aba/javascript/analysis/config.js` - Config updates
- ✅ `static/aba/javascript/analysis/main.js` - Main app updates
- ✅ `templates/aba/aba_analysis.html` - Template with console panel

## Next Steps

After successful testing:

1. **Performance Monitoring**
   - Monitor Celery worker performance
   - Check Redis memory usage
   - Review task execution times

2. **Production Deployment**
   
   **Docker Compose (Recommended)**:
   ```bash
   # 1. Ensure .env file is configured with production settings
   # 2. Start all services
   docker-compose up -d
   
   # 3. Check service health
   docker-compose ps
   
   # 4. Monitor Celery worker
   docker-compose logs -f celery
   
   # 5. Optional: Enable Flower monitoring dashboard
   # Uncomment the flower service in docker-compose.yml, then:
   docker-compose up -d flower
   # Access at http://your-server:5555
   ```
   
   **Manual Deployment (Alternative)**:
   - Configure Celery with supervisor/systemd for auto-restart
   - Set up process monitoring (e.g., supervisord, systemd)
   - Configure proper logging with log rotation
   - Example systemd service files:
     ```ini
     # /etc/systemd/system/celery-qanalyst.service
     [Unit]
     Description=Celery Worker for QAnalyst
     After=network.target redis.service postgresql.service
     
     [Service]
     Type=forking
     User=www-data
     Group=www-data
     WorkingDirectory=/app
     Environment="PATH=/app/venv/bin"
     ExecStart=/app/venv/bin/celery -A quality_management worker \
               --loglevel=info \
               --concurrency=4 \
               -Q default,aba \
               --logfile=/app/logs/celery-worker.log \
               --pidfile=/var/run/celery/worker.pid
     ExecStop=/bin/kill -s TERM $MAINPID
     Restart=always
     
     [Install]
     WantedBy=multi-user.target
     ```
   
   **Monitoring with Flower**:
   - Flower provides a web-based UI for monitoring Celery workers and tasks
   - To enable in Docker: Uncomment the `flower` service in `docker-compose.yml`
   - To run manually: `celery -A quality_management flower --port=5555`
   - Access dashboard at: `http://localhost:5555`
   - Features:
     - Real-time task monitoring
     - Worker status and statistics
     - Task history and results
     - Performance metrics

3. **Documentation**
   - Update user guide
   - Create admin documentation
   - Document troubleshooting steps

## Support

If you encounter any issues during testing, please check:
1. Celery worker logs
2. Django server logs
3. Browser console for JavaScript errors
4. Redis connection status

Happy Testing! 🚀
