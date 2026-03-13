# Visual Diff Debug Guide

## Issue: TestCase.__init__() got an unexpected keyword argument 'mismatch_image_url'

### Problem Analysis

This error means the code is trying to pass the `mismatch_image_url` argument to the `TestCase` dataclass, but `TestCase` does not accept this parameter.

**Why can't you debug the analyzer function with breakpoints when calling the API from the frontend?**

Because the Celery Worker runs in a separate process (ForkPoolWorker), not in your Django/uvicorn process. When you call `/visual-diff/api/analyze/` from the frontend:

1. **Frontend** → **Django API View** (breakpoints work here) → **Starts Celery Task**
2. **Celery Worker Process** → **Executes analyzer.analyze()** (breakpoints do NOT work here)

### Why does direct `analyzer.analyze()` call work?

Because:
- The code runs in the **current Python process**
- No Celery serialization/deserialization
- Uses fresh in-memory data, not cached old data

### Root Causes

Possible reasons:

1. **Cache data format mismatch**: Old data structure stored in DB or Redis
2. **Celery serialization issue**: Data incorrectly reconstructed during serialization/deserialization
3. **Database model version mismatch**: Old records use a different schema

## Solutions

### Solution 1: Clear Cached Data (Recommended First Step)

```bash
# Clear Visual Diff related cache
default,aba,visual_diff
python scripts/clear_visual_diff_cache.py

# Restart Celery workers
default,aba,visual_diff
celery -A quality_management worker --loglevel=info --concurrency=4 -Q default,aba,visual_diff
```

### Solution 2: Debug Celery Worker

To debug code inside Celery tasks:

```bash
# Stop current Celery workers

# Start Celery in single-process, sync mode (breakpoints work)
celery -A quality_management worker --loglevel=debug --concurrency=1 --pool=solo -Q visual_diff
```

With `--pool=solo`, Celery runs tasks in the main process, so breakpoints work.

### Solution 3: Check Detailed Error Logs

Code now logs more detailed errors. After restart, trigger the error and check logs:

```bash
# View Celery worker logs
tail -f logs/celery_worker.log

# Or view scraping service logs
tail -f logs/scraping_service.log
```

Error logs now show:
- Full `test_data` structure
- Exception type and stack trace

### Solution 4: Clean Old Database Data

If old DB records are the cause:

```python
# In Django shell
python manage.py shell

from qm_app.models.visual_diff_models import VisualDiffTestAnalysis, VisualDiffImage

# Check for problematic data
problem_tests = VisualDiffTestAnalysis.objects.filter(
    scenario__contains='04_run_from_shared_link_with_bookmark'
)

for test in problem_tests:
    print(f"Test ID: {test.id}, Scenario: {test.scenario}")
    print(f"Images: {test.images.count()}")
    for img in test.images.all():
        print(f"  - {img.screenshot_name}: {img.original_urls}")

# If confirmed, delete these records
# problem_tests.delete()
```

## Validation

### Test 1: Direct Call (Should Still Work)

```python
# In qm_app/services/visual_diff/main.py
result = await analyzer.analyze(max_jobs=2)
```

### Test 2: API Call (Should Work After Fix)

From frontend or with curl:

```bash
curl -X POST http://localhost:8000/visual-diff/api/analyze/ \
  -H "Content-Type: application/json" \
  -d '{
    "jenkins_url": "http://ci-master.labs.microstrategy.com:8011/view/SNOW_JOBS/job/Library_ColorPalette/",
    "cache_enabled": false,
    "max_jobs": 2
  }'
```

Note: Set `cache_enabled: false` to skip cache and test with fresh data.

## Prevention

1. **Clear cache after data model changes**: Run cache clear script after changing `TestCase` or `ImageModel` structure
2. **Versioned cache keys**: Include model version in cache keys
3. **Data validation**: Validate data structure when restoring from DB/cache

## Related Files

- `/qm_app/services/visual_diff/data_model.py` — Data model definitions
- `/qm_app/services/visual_diff/db_utils.py` — DB operations (line 318: TestCase refactor)
- `/qm_app/services/visual_diff/page_scraper/web_scraper.py` — Web scraping (line 275: TestCase creation)
- `/qm_app/services/visual_diff/tasks.py` — Celery task definitions

## If Problem Persists

1. Share full error logs (with new detailed logs)
2. Check DB data structure
3. Consider resetting Visual Diff DB tables (dev only)

```bash
# Dev only! Do NOT run in production!
python manage.py migrate qm_app zero
python manage.py migrate qm_app
```
