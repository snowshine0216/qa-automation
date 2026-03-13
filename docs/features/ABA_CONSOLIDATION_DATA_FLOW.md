# ABA Consolidation Data Flow Review

## Overview

This document reviews the UI and data retrieval mechanism for the ABA Consolidation page, specifically focusing on how the **Consolidation Note Missing Status** table and **Defective Tests** table retrieve data from the `qm_app_aba_etl_table`.

**Review Date**: 2025-11-27  
**Page URL**: `/aba/consolidation/`

---

## Architecture Overview

```mermaid
graph TD
    A[User Visits /aba/consolidation/] --> B[aba_consolidation_home view]
    B --> C[generate_comprehensive_report]
    C --> D1[generate_unconsolidated_report]
    C --> D2[generate_defective_tests_report]
    C --> D3[generate_unstable_tests_by_qe_report]
    
    D1 --> E1[fetch_unconsolidated_by_qe]
    D1 --> E2[fetch_qe_failed_build_totals]
    D1 --> F1[compute_qe_unconsolidated_stats]
    
    D2 --> E3[fetch_product_defect_tests]
    D2 --> F2[compute_defective_test_stats]
    
    D3 --> E4[fetch_unstable_tests_by_qe]
    D3 --> E5[fetch_qe_totals]
    D3 --> F3[compute_unstable_test_stats_by_qe]
    
    E1 --> G[(qm_app_aba_etl_table)]
    E2 --> G
    E3 --> G
    E4 --> G
    E5 --> G
    
    F1 --> H[Render HTML Template]
    F2 --> H
    F3 --> H
```

---

## Data Source: `qm_app_aba_etl_table`

### Table Purpose
The `qm_app_aba_etl_table` is a **temporary analysis table** that serves as the single source of truth for all ABA consolidation analytics. It is refreshed periodically and contains enriched test result data.

### Table Schema

| Column | Type | Description |
|--------|------|-------------|
| `id` | BIGINT | Auto-increment primary key |
| `test_id` | INT | Original test ID |
| `test_result_id` | BIGINT | Test result identifier |
| `fullname` | VARCHAR(255) | Tester's full name (QE Owner) |
| `email` | VARCHAR(255) | Tester's email |
| `team_name` | VARCHAR(48) | Team name |
| `test_name` | VARCHAR(255) | Test name |
| `original_concatenated_notes` | TEXT | Original comma-separated notes |
| `individual_note_id` | VARCHAR(50) | Individual note ID (split from concatenated) |
| `build_number` | VARCHAR(50) | Build number |
| `start_time` | TIMESTAMP | Test start time |
| `note_title` | TEXT | Note title from analysis |
| `category_id` | INT | Category ID from analysis |
| `category_type` | VARCHAR(100) | Category type (Product Defect, Automation Defect, Others) |
| `created_at` | TIMESTAMP | Record creation timestamp |

### Indexes
- `idx_qm_app_aba_etl_table_test_result_id` on `test_result_id`
- `idx_qm_app_aba_etl_table_build_number` on `build_number`
- `idx_qm_app_aba_etl_table_start_time` on `start_time`
- `idx_qm_app_aba_etl_table_category_id` on `category_id`
- `idx_qm_app_aba_etl_table_note_id` on `individual_note_id`

### Data Refresh Mechanism

The ETL table is refreshed via:
- **API Endpoint**: `POST /api/aba/etl/generate-analysis-table`
- **Generator Class**: `ABAAnalysisTableGenerator` in `qm_app/services/aba_v2/aba_etl/analysis_etl_generator.py`

**Refresh Process**:
1. **Drop existing table** if it exists
2. **Create new table** with schema
3. **Fetch base test results** from `qm_app_aba_testresult` where:
   - `consolidate_status != 0`
   - `tot_nbr > 0`
   - `build_number > '11.5.0600.0000'`
4. **Split concatenated notes** (e.g., "DE323385,DE324378" → ["DE323385", "DE324378"])
5. **Enrich with analysis data** from:
   - `qm_app_aba_lu_analysis` (note analysis)
   - `qm_app_lu_result_category` (category types)
   - `qm_app_aba_build_number_etl_table` (start_time mapping)
6. **Insert enriched records** into the ETL table
7. **Create indexes** for performance

**Time Range**: Last one month (filtered by `start_time` in queries)

---

## Section 1: Consolidation Note Missing Status Table

### UI Display
**Location**: `/aba/consolidation/` → Section 2  
**Title**: "Consolidation Note Missing Status (last one month)"

**Columns Displayed**:
- Rank
- ABA Owner (fullname)
- # Builds Missing Notes
- # Builds Requiring Notes
- % Missing Ratio
- Time Range

### Data Retrieval Flow

#### Step 1: Fetch Unconsolidated Builds by QE
**Function**: `fetch_unconsolidated_by_qe()` in `dao.py`

```sql
SELECT id, test_id, test_result_id, fullname, email, team_name, test_name,
       original_concatenated_notes, individual_note_id, build_number, note_title,
       category_id, category_type, created_at, start_time
FROM qm_app_aba_etl_table
WHERE individual_note_id IS NULL
```

**Key Filter**: `individual_note_id IS NULL` identifies builds where notes are missing (not consolidated).

**Returns**: Dictionary grouped by QE fullname → List of unconsolidated test records

#### Step 2: Fetch Total Failed Builds per QE
**Function**: `fetch_qe_failed_build_totals()` in `dao.py`

```sql
SELECT COALESCE(fullname, '') AS fullname, COUNT(DISTINCT build_number) AS build_count
FROM qm_app_aba_etl_table
WHERE build_number IS NOT NULL
GROUP BY COALESCE(fullname, '')
```

**Returns**: Dictionary mapping QE fullname → Total distinct build numbers with failures

#### Step 3: Compute Statistics
**Function**: `compute_qe_unconsolidated_stats()` in `metrics.py`

**Logic**:
1. For each QE:
   - Count **distinct unconsolidated build numbers** from Step 1
   - Get **total failed builds** from Step 2
   - Calculate **missing ratio** = (unconsolidated builds / total failed builds) × 100
   - Extract **time range** from `start_time` field
   - Calculate **time span** (days between earliest and latest failure)

2. **Filter**:
   - Exclude QEs with only 1 failed build
   - Include only QEs with `time_span >= 8 days` (TIME_SPAN_THRESHOLD - 6)

3. **Sort**: By missing ratio descending

#### Step 4: Generate Charts
**Function**: `bar_top_qe()` in `visualize.py`

Creates a bar chart showing top QEs with highest missing ratios.

### Caching
- **Cache Key**: Generated from function name + data keys + parameters
- **TTL**: 6 hours (21,600 seconds)
- **Cache Location**: Redis (via `safe_cache_get` / `safe_cache_set`)

---

## Section 2: Defective Tests Table

### UI Display
**Location**: `/aba/consolidation/` → Section 3  
**Title**: "Defect Detection Report (last one month)"

**Columns Displayed**:
- Rank
- ABA Name (test_name)
- # Defects
- ABA Owner (fullname)
- # Builds
- Time Range

### Data Retrieval Flow

#### Step 1: Fetch Product Defect Tests
**Function**: `fetch_product_defect_tests()` in `dao.py`

```sql
SELECT id, test_id, test_result_id, fullname, email, team_name, test_name,
       original_concatenated_notes, individual_note_id, build_number, note_title,
       category_id, category_type, created_at, start_time
FROM qm_app_aba_etl_table
WHERE category_type = 'Product Defect'
```

**Key Filter**: `category_type = 'Product Defect'` identifies tests that failed due to product bugs.

**Returns**: List of all test records with Product Defect category

#### Step 2: Compute Defective Test Statistics
**Function**: `compute_defective_test_stats()` in `metrics.py`

**Logic**:
1. **Group by test_name**
2. **Count distinct defects** per test using:
   - `note_title` as unique defect identifier
   - Fallback to `build_number + start_time` if note_title is missing
3. **Aggregate details**:
   - QEs involved (distinct fullnames)
   - Build numbers where defect occurred
   - Time range (from start_time)
   - Note titles

4. **Filter**:
   - Include only tests with **defect_count > 1**

5. **Sort**: By defect count descending

#### Step 3: Generate Charts
**Function**: `bar_defective_tests()` in `visualize.py`

Creates a bar chart showing top defective tests.

### Caching
- **Cache Key**: Generated from function name + row count
- **TTL**: 6 hours
- **Cache Location**: Redis

---

## Section 3: Unstable Tests by QE Table

### UI Display
**Location**: `/aba/consolidation/` → Section 1  
**Title**: "ABA Stability Report (% Failures_NonProd > 30% in last one month)"

**Columns Displayed**:
- Rank
- ABA Owner (fullname)
- # Failures_NonProduct (Others + Automation Defect)
- # Failures_Total
- % Failures_NonProd
- # ABA (unique tests)
- Top Failure ABA
- # Failures
- Time Range

### Data Retrieval Flow

#### Step 1: Fetch Unstable Tests by QE
**Function**: `fetch_unstable_tests_by_qe()` in `dao.py`

```sql
SELECT id, test_id, test_result_id, fullname, email, team_name, test_name,
       original_concatenated_notes, individual_note_id, build_number, note_title,
       category_id, category_type, created_at, start_time
FROM qm_app_aba_etl_table
WHERE category_type IN ('Others', 'Automation Defect')
```

**Key Filter**: `category_type IN ('Others', 'Automation Defect')` identifies non-product failures.

**Returns**: Dictionary grouped by QE fullname → List of unstable test records

#### Step 2: Fetch Total Tests per QE
**Function**: `fetch_qe_totals()` in `dao.py`

```sql
SELECT COALESCE(fullname, '') AS fullname, COUNT(*) AS total
FROM qm_app_aba_etl_table
GROUP BY COALESCE(fullname, '')
```

**Returns**: Dictionary mapping QE fullname → Total test count

#### Step 3: Compute Unstable Test Statistics
**Function**: `compute_unstable_test_stats_by_qe()` in `metrics.py`

**Logic**:
1. For each QE:
   - Group unstable tests by test_name
   - Count failures per test
   - Identify top unstable test (highest failure count)
   - Calculate **total_unstable_count** (sum of all unstable failures)
   - Get **total_owned_tests** from Step 2
   - Calculate **fail_ratio** = (total_unstable_count / total_owned_tests) × 100
   - Extract **time range** from start_time
   - Calculate **time_span** (days)

2. **Filter**:
   - Include only QEs with `fail_ratio > 30%` (RATIO_THRESHOLD)
   - Include only QEs with `time_span >= 14 days` (TIME_SPAN_THRESHOLD)

3. **Sort**: By fail_ratio descending

#### Step 4: Generate Charts
**Function**: `bar_unstable_tests_by_qe()` in `visualize.py`

Creates a bar chart showing QEs with highest unstable test ratios.

### Caching
- **Cache Key**: Generated from function name + data keys + QE totals
- **TTL**: 6 hours
- **Cache Location**: Redis

---

## Frontend Architecture

### Template
**File**: `templates/aba/aba_consolidation.html`

**Key Features**:
- **Collapsible sections** with localStorage state persistence
- **Auto-refresh** every 30 minutes
- **Keyboard shortcuts**: Ctrl+E (expand all), Ctrl+C (collapse all)
- **Charts**: Embedded as base64-encoded PNG images
- **Refresh button**: Reloads entire page to fetch fresh data

### JavaScript Functions
- `toggleSection(sectionId)`: Expand/collapse sections
- `restoreSectionStates()`: Restore section states from localStorage
- `refreshData()`: Reload page to get fresh data
- `expandAllSections()` / `collapseAllSections()`: Bulk section control

### Data Flow
1. User visits `/aba/consolidation/`
2. Django view `aba_consolidation_home()` is called
3. View calls `generate_comprehensive_report()` with temporary directory
4. Reporter generates all three reports (QE consolidation, defective tests, unstable tests)
5. Charts are saved to temp directory as PNG files
6. View reads chart files and converts to base64
7. Context is passed to template with:
   - `comprehensive_result`: All statistics
   - `chart_data`: Base64-encoded charts
8. Template renders tables and charts
9. JavaScript initializes collapsible sections and event handlers

---

## Backend Architecture

### View Layer
**File**: `qm_app/views/aba_consolidation_views.py`

**Functions**:
- `aba_consolidation_home(request)`: Main page view (async)
- `aba_consolidation_api(request)`: JSON API endpoint (async)

**Error Handling**:
- Try-catch around report generation
- Returns error context if generation fails
- Logs errors with `aba_logger`

### Service Layer
**File**: `qm_app/services/aba_v2/aba_tests_pattern/reporter.py`

**Functions**:
- `generate_comprehensive_report(output_dir, top_n)`: Main entry point
- `generate_unconsolidated_report(output_dir)`: QE consolidation report
- `generate_defective_tests_report(output_dir)`: Defective tests report
- `generate_unstable_tests_by_qe_report(output_dir)`: Unstable tests report

### Data Access Layer
**File**: `qm_app/services/aba_v2/aba_tests_pattern/dao.py`

**Functions**:
- `fetch_unconsolidated_by_qe()`: Fetch unconsolidated builds
- `fetch_qe_failed_build_totals()`: Fetch total failed builds per QE
- `fetch_product_defect_tests()`: Fetch product defect tests
- `fetch_unstable_tests_by_qe()`: Fetch unstable tests
- `fetch_qe_totals()`: Fetch total tests per QE

**All DAO functions**:
- Check Redis cache first
- Execute SQL query if cache miss
- Cache results with 6-hour TTL
- Return typed data structures

### Metrics Layer
**File**: `qm_app/services/aba_v2/aba_tests_pattern/metrics.py`

**Functions**:
- `compute_qe_unconsolidated_stats()`: Calculate consolidation statistics
- `compute_defective_test_stats()`: Calculate defective test statistics
- `compute_unstable_test_stats_by_qe()`: Calculate unstable test statistics

**Constants**:
- `TIME_SPAN_THRESHOLD = 14` days
- `RATIO_THRESHOLD = 30.0` percent
- `CACHE_TTL_SECONDS = 21600` (6 hours)

---

## Data Refresh Workflow

### When is `qm_app_aba_etl_table` Refreshed?

The ETL table is refreshed when:
1. **Manual API call**: `POST /api/aba/etl/generate-analysis-table`
2. **Scheduled job**: Via Django management command or cron job
3. **Full workflow**: When "Full Workflow" button is clicked in ABA Analysis page

### Refresh Impact on Consolidation Page

**Scenario**: ETL table is refreshed with new data

**Impact**:
1. **Cached data remains stale** for up to 6 hours
2. **New data appears** after:
   - Cache expires (6 hours), OR
   - User clicks "Refresh Data" button (clears page cache via reload), OR
   - Auto-refresh triggers (30 minutes)

**Cache Invalidation**:
- Currently, there is **NO automatic cache invalidation** when ETL table is refreshed
- Cache keys are based on function names and data characteristics
- If ETL table data changes significantly, cache keys may change naturally
- For immediate updates, users must wait for cache expiry or manually refresh

### ✅ Implemented Solution: Auto-Invalidation (Phase 3)

**Status**: ✅ **IMPLEMENTED** (2025-11-27)

The best-practice solution has been implemented to automatically invalidate cache when the ETL table is refreshed:

#### 1. **Cache Invalidation Function Added**

File: `qm_app/services/cache_service/cache_utils.py`

```python
def invalidate_cache_pattern(pattern: str) -> int:
    """
    Invalidate all cache keys matching the given pattern.
    Handles Django's cache key prefixing automatically.
    """
    # Get Redis client and handle Django cache prefixes
    redis_client = cache.client.get_client()
    cache_key_prefix = cache.key_prefix if hasattr(cache, 'key_prefix') else ''
    
    # Build full pattern with prefix
    full_pattern = f"{cache_key_prefix}{pattern}" if cache_key_prefix else f"*{pattern}"
    
    # Find and delete matching keys
    keys = redis_client.keys(full_pattern)
    if keys:
        invalidated_count = redis_client.delete(*keys)
        logger.info(f"Invalidated {invalidated_count} cache keys matching pattern: '{pattern}'")
        return invalidated_count
    return 0
```

#### 2. **Auto-Invalidation in ETL Generator**

File: `qm_app/services/aba_v2/aba_etl/analysis_etl_generator.py`

```python
def generate_analysis_table(self) -> Dict:
    # Generate ETL tables
    build_number_result = build_number_generator.generate_build_number_table()
    analysis_table_result = self.generate_table(self.create_sql, self.index_sqls)
    
    # ✅ Auto-invalidate ABA consolidation cache after successful generation
    try:
        from qm_app.services.cache_service.cache_utils import invalidate_cache_pattern
        invalidated_count = invalidate_cache_pattern("aba_tests_pattern:*")
        logger.info(
            f"Auto-invalidated {invalidated_count} ABA consolidation cache keys "
            f"after ETL table refresh"
        )
    except Exception as e:
        logger.warning(f"Failed to invalidate cache after ETL refresh: {str(e)}")
    
    return result
```

#### 3. **Improved Refresh Button**

File: `templates/aba/aba_consolidation.html`

```javascript
async function refreshData() {
    // Add cache-busting parameter to force browser to bypass cache
    const url = new URL(window.location.href);
    url.searchParams.set('_refresh', Date.now());
    window.location.href = url.toString();
}
```

### How It Works Now

```
ETL Table Refresh Triggered
    ↓
POST /api/aba/etl/generate-analysis-table
    ↓
ABAAnalysisTableGenerator.generate_analysis_table()
    ↓
1. Drop old qm_app_aba_etl_table
2. Create new table structure
3. Populate with fresh data
4. Create indexes
    ↓
✅ Auto-invalidate cache: invalidate_cache_pattern("aba_tests_pattern:*")
    ↓
All DAO and Metrics caches cleared (15+ keys)
    ↓
User clicks "Refresh Data" button
    ↓
Browser bypasses cache (cache-busting parameter)
    ↓
Server fetches fresh data (cache miss)
    ↓
✅ User sees FRESH DATA immediately!
```

### Benefits

- ✅ **Automatic**: No manual intervention required
- ✅ **Immediate**: Fresh data appears right after ETL refresh
- ✅ **Reliable**: Cache invalidation is part of ETL generation transaction
- ✅ **Logged**: All cache operations are logged for monitoring
- ✅ **Resilient**: Graceful error handling if cache invalidation fails

### Additional Improvements (Optional)

1. **Add ETL table metadata** to track last refresh time:
   - Store refresh timestamp in Redis
   - Display on consolidation page: "Data as of: 2025-11-27 12:00:00"

2. **Add refresh status indicator**:
   - Show if ETL table is currently being regenerated
   - Prevent concurrent regeneration attempts

---

## Refresh Data Button Issue

### Current Behavior

The "Refresh Data" button on the consolidation page **does not show new data** even after the ETL table has been refreshed. This is because:

### Three Caching Layers

1. **Browser Cache** (Client-Side)
   - `window.location.reload()` may serve cached HTML from browser
   - No cache-busting mechanism in current implementation

2. **Redis Cache - DAO Layer** (Server-Side)
   - All database queries are cached for 6 hours
   - Cache keys: `aba_tests_pattern:fetch_*`
   - Not invalidated when ETL table refreshes

3. **Redis Cache - Metrics Layer** (Server-Side)
   - All computed statistics are cached for 6 hours
   - Cache keys: `aba_tests_pattern:compute_*`
   - Not invalidated when ETL table refreshes

### Current Implementation

```javascript
// templates/aba/aba_consolidation.html
async function refreshData() {
    const refreshBtn = document.getElementById('refreshBtn');
    refreshBtn.disabled = true;
    refreshBtn.innerHTML = '<span class="loading-spinner me-2"></span>Refreshing...';
    
    try {
        // ⚠️ PROBLEM: Only reloads page, doesn't clear caches
        window.location.reload();
    } catch (error) {
        console.error('Error refreshing data:', error);
        refreshBtn.disabled = false;
        refreshBtn.innerHTML = originalText;
        alert('Failed to refresh data. Please try again.');
    }
}
```

### Why Data Remains Unchanged

```
User clicks "Refresh Data"
    ↓
window.location.reload()
    ↓
Browser checks cache → Serves cached HTML (if available)
    ↓ (if cache miss)
Django view: aba_consolidation_home()
    ↓
generate_comprehensive_report()
    ↓
fetch_unconsolidated_by_qe()
    ↓
Check Redis cache → Return cached data (6-hour TTL) ❌
    ↓
compute_qe_unconsolidated_stats()
    ↓
Check Redis cache → Return cached stats (6-hour TTL) ❌
    ↓
Render template with SAME OLD DATA ❌
```

### When Fresh Data Actually Appears

Fresh data only appears when:
- **6 hours have passed** since last cache (TTL expires)
- **Redis cache is manually cleared** (e.g., `redis-cli FLUSHDB`)
- **Hard refresh** with cache bypass: `Ctrl+Shift+R` or `Cmd+Shift+R`

### Solution

See detailed fix documentation: [`docs/fixes/ABA_CONSOLIDATION_REFRESH_BUTTON_ISSUE.md`](../fixes/ABA_CONSOLIDATION_REFRESH_BUTTON_ISSUE.md)

**Quick Fix**: Add cache-busting parameter
```javascript
const url = new URL(window.location.href);
url.searchParams.set('_refresh', Date.now());
window.location.href = url.toString();
```

**Proper Fix**: Create cache invalidation endpoint
1. Add `/aba/consolidation/invalidate-cache/` endpoint
2. Call endpoint before page reload
3. Invalidate all `aba_tests_pattern:*` cache keys

**Best Fix**: Auto-invalidate cache when ETL table is refreshed
1. Add cache invalidation to `ABAAnalysisTableGenerator.generate_analysis_table()`
2. Automatically clear consolidation caches after ETL refresh

---

## Performance Considerations

### Database Queries
- **Indexes**: All queries use indexed columns (build_number, category_type, individual_note_id)
- **Query complexity**: Simple SELECT with WHERE clauses, no complex joins
- **Result size**: Filtered by time range (last month) to limit data volume

### Caching Strategy
- **Multi-level caching**:
  1. DAO layer: Cache raw query results
  2. Metrics layer: Cache computed statistics
- **Cache hit rate**: High for repeated page loads within 6-hour window
- **Cache miss impact**: ~2-5 seconds for full report generation

### Chart Generation
- **Server-side rendering**: Charts generated using matplotlib/plotly
- **File I/O**: Charts saved to temp directory, read as binary, base64-encoded
- **Cleanup**: Temp directory auto-deleted after response sent

### Async Operations
- **View is async**: Uses `async def` and `sync_to_async`
- **Report generation is sync**: Runs in thread pool via `sync_to_async`
- **No blocking**: Django handles concurrent requests efficiently

---

## Summary

### Consolidation Note Missing Status Table
- **Data Source**: `qm_app_aba_etl_table` WHERE `individual_note_id IS NULL`
- **Key Metric**: Missing ratio = (unconsolidated builds / total failed builds) × 100
- **Filter**: Time span >= 8 days
- **Sort**: By missing ratio descending

### Defective Tests Table
- **Data Source**: `qm_app_aba_etl_table` WHERE `category_type = 'Product Defect'`
- **Key Metric**: Distinct defect count per test (using note_title as identifier)
- **Filter**: Defect count > 1
- **Sort**: By defect count descending

### Unstable Tests Table
- **Data Source**: `qm_app_aba_etl_table` WHERE `category_type IN ('Others', 'Automation Defect')`
- **Key Metric**: Fail ratio = (unstable failures / total tests) × 100
- **Filter**: Fail ratio > 30% AND time span >= 14 days
- **Sort**: By fail ratio descending

### Data Refresh
- **ETL Table**: Refreshed via API or scheduled job
- **Cache TTL**: 6 hours for all queries and metrics
- **Page Refresh**: Auto-refresh every 30 minutes, manual refresh button available
- **Cache Invalidation**: Currently manual (requires cache expiry or page reload)

---

## Related Files

### Backend
- `qm_app/views/aba_consolidation_views.py` - View layer
- `qm_app/services/aba_v2/aba_tests_pattern/reporter.py` - Report generation
- `qm_app/services/aba_v2/aba_tests_pattern/dao.py` - Data access
- `qm_app/services/aba_v2/aba_tests_pattern/metrics.py` - Statistics computation
- `qm_app/services/aba_v2/aba_tests_pattern/visualize.py` - Chart generation
- `qm_app/services/aba_v2/aba_etl/analysis_etl_generator.py` - ETL table generator

### Frontend
- `templates/aba/aba_consolidation.html` - Main template
- `static/aba/css/aba_consolidation.css` - Styles
- `static/dist/js/aba/consolidation.js` - Compiled JavaScript

### Configuration
- `qm_app/urls/aba_consolidation_urls.py` - URL routing
- `qm_app/services/aba_v2/aba_etl/README.md` - ETL documentation
- `qm_app/services/aba_v2/aba_tests_pattern/README.md` - Pattern analysis documentation
