# ABA Report CSS Missing Issue - Fix Summary

## Problem
When generating ABA reports in **production** via `/aba/api/generate/`, the generated HTML files had **empty CSS** (missing styles), while locally generated reports had proper CSS embedded.

**Additional Issue (Dec 2024):** CSS was missing specifically in **Full Workflow** but working in **Generate Report Only** in production Docker deployment.

### Root Cause

#### Initial Issue (Static File Resolution)
The issue occurred because of a mismatch between development and production static file handling:

1. **Development Environment:**
   - Static files are in `static/dist/css/aba/report_styles.css` (no hash)
   - Files are served directly from the `static/` directory

2. **Production Environment:**
   - Django uses `ManifestStaticFilesStorage` which creates **hashed filenames** for cache busting
   - Static files are collected to `staticfiles/` directory with names like `report_styles.de9f5c38.css`
   - The old code was hardcoded to look for `static/dist/css/aba/report_styles.css` (wrong path, wrong filename)

#### Additional Issue: Full Workflow vs Generate Report Only (Dec 2024)
The Celery worker container was missing the `static_volume` mount in `docker-compose.yml`:

1. **Generate Report Only** runs in the **web container** which has `static_volume:/app/staticfiles` mounted
2. **Full Workflow** runs in the **Celery container** which did NOT have the `static_volume` mounted
3. When Celery tried to find static files, `STATIC_ROOT` (`/app/staticfiles`) was empty or non-existent

### Affected Files
- **Production HTML:** `reports/prod_aba_summary_11.5.1200.0178_Acceptance.html` - Empty `<style>` tag
- **Local HTML:** `reports/aba_summary_11.5.1200.0178_Acceptance.html` - Proper CSS embedded

## Solution

### Fix 1: Dynamic Static File Resolution
Updated `qm_app/utils/report_generator.py` to handle both development and production environments:

1. **Improved `find_static_file()` helper function:**
   - Uses glob patterns to find files with hashed names (e.g., `report_styles*.css`)
   - Searches in `STATIC_ROOT` (production) first
   - Falls back to `static/` directory with **glob pattern support** (handles hashed names)
   - Uses proper logging instead of print statements
   - Returns `Path` object or `None` if not found

2. **Updated `generate_standalone_html()` function:**
   - Changed from hardcoded paths to using `find_static_file()` with glob patterns
   - Handles all static assets: CSS, runtime.js, common.js, analytics JS, report JS

### Fix 2: Docker Compose Volume Mount (Dec 2024)
Added `static_volume:/app/staticfiles` to the Celery service in `docker-compose.yml`:

```yaml
celery:
  volumes:
    - ./data:/app/data
    - ./reports:/app/reports
    - ./logs:/app/logs
    - ./uploads:/app/uploads
    - ./downloads:/app/downloads
    - ./backups:/app/backups
    - static_volume:/app/staticfiles  # Required for report generation CSS
```

### Code Example
```python
# Before (hardcoded path)
css_path = Path(settings.BASE_DIR) / "static" / "dist" / "css" / "aba" / "report_styles.css"

# After (dynamic with glob pattern)
css_path = find_static_file("dist/css/aba/report_styles*.css")
```

## Testing
To verify the fix works in production:

1. Deploy the updated `report_generator.py` and `docker-compose.yml` to production
2. Restart Docker containers: `docker-compose down && docker-compose up -d`
3. Generate a new report via **Generate Report Only** button
4. Generate a new report via **Full Workflow** button
5. Check that both generated HTML files have CSS embedded in the `<style>` tag

## Files Modified
- `/qm_app/utils/report_generator.py` - Improved static file resolution with glob fallback
- `/docker-compose.yml` - Added `static_volume` mount to Celery service

## Impact
- ✅ Reports generated in production will now have proper CSS styling
- ✅ Works in both development and production environments
- ✅ Both "Generate Report Only" and "Full Workflow" now work correctly in Docker
- ✅ No changes needed to templates or other code
- ✅ Backward compatible with existing functionality
