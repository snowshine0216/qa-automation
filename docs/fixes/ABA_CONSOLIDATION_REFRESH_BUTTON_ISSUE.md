# ABA Consolidation Refresh Button Issue

## Problem Description

**Issue**: When clicking the "Refresh Data" button on the ABA Consolidation page (`/aba/consolidation/`), the data remains unchanged even after the `qm_app_aba_etl_table` has been refreshed.

**User Experience**: 
- User clicks "Refresh Data" button
- Page reloads with spinning indicator
- Data displayed is identical to before
- No new data appears even though ETL table was recently updated

## Root Cause Analysis

### Current Implementation

The "Refresh Data" button implementation in `templates/aba/aba_consolidation.html`:

```javascript
async function refreshData() {
    const refreshBtn = document.getElementById('refreshBtn');
    const originalText = refreshBtn.innerHTML;
    
    // Disable button and show loading
    refreshBtn.disabled = true;
    refreshBtn.innerHTML = '<span class="loading-spinner me-2"></span>Refreshing...';
    
    try {
        // Reload the page to get fresh data
        window.location.reload();  // ⚠️ PROBLEM: Uses browser cache
    } catch (error) {
        console.error('Error refreshing data:', error);
        refreshBtn.disabled = false;
        refreshBtn.innerHTML = originalText;
        alert('Failed to refresh data. Please try again.');
    }
}
```

### Why Data Doesn't Refresh

There are **THREE caching layers** preventing fresh data from appearing:

#### 1. **Browser Cache** (Client-Side)
- `window.location.reload()` may serve cached HTML from browser
- Browser caches the entire page response
- **Impact**: Page HTML is served from browser cache, not server

#### 2. **Redis Cache** (Server-Side - DAO Layer)
- All DAO functions cache query results for **6 hours**
- Cache keys: `aba_tests_pattern:fetch_unconsolidated_by_qe:*`
- **Impact**: Even if page reloads from server, queries return cached data

#### 3. **Redis Cache** (Server-Side - Metrics Layer)
- All metrics computation results are cached for **6 hours**
- Cache keys: `aba_tests_pattern:compute_qe_unconsolidated_stats:*`
- **Impact**: Statistics are computed from cached data

### Data Flow with Current Implementation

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
Check Redis cache → Return cached data (6-hour TTL)
    ↓
compute_qe_unconsolidated_stats()
    ↓
Check Redis cache → Return cached stats (6-hour TTL)
    ↓
Render template with SAME OLD DATA
```

### When Would Fresh Data Appear?

Fresh data would only appear when:
1. **6 hours have passed** since last cache (cache TTL expires)
2. **Redis cache is manually cleared** (e.g., `redis-cli FLUSHDB`)
3. **Cache keys change** (unlikely unless data structure changes significantly)
4. **Hard refresh** with cache bypass: `Ctrl+Shift+R` or `Cmd+Shift+R`

## Solution Options

### Option 1: Force Cache Bypass on Refresh (Quick Fix)

**Change**: Modify the refresh button to force a hard reload that bypasses browser cache.

**Implementation**:
```javascript
async function refreshData() {
    const refreshBtn = document.getElementById('refreshBtn');
    const originalText = refreshBtn.innerHTML;
    
    // Disable button and show loading
    refreshBtn.disabled = true;
    refreshBtn.innerHTML = '<span class="loading-spinner me-2"></span>Refreshing...';
    
    try {
        // Force reload bypassing cache
        window.location.reload(true); // ⚠️ Deprecated in modern browsers
        
        // Better approach: Add cache-busting parameter
        const url = new URL(window.location.href);
        url.searchParams.set('_refresh', Date.now());
        window.location.href = url.toString();
    } catch (error) {
        console.error('Error refreshing data:', error);
        refreshBtn.disabled = false;
        refreshBtn.innerHTML = originalText;
        alert('Failed to refresh data. Please try again.');
    }
}
```

**Pros**:
- Simple to implement
- Bypasses browser cache

**Cons**:
- Still doesn't clear Redis cache (server-side)
- Data remains stale if Redis cache hasn't expired

### Option 2: Add Cache Invalidation Endpoint (Recommended)

**Change**: Create an API endpoint to invalidate Redis cache, then reload the page.

**Backend Implementation**:

File: `qm_app/views/aba_consolidation_views.py`

```python
@require_http_methods(["POST"])
@login_required(login_url='login')
async def invalidate_consolidation_cache(request):
    """
    Invalidate all ABA consolidation-related caches.
    
    Returns:
        JsonResponse: Success/failure status
    """
    try:
        from qm_app.services.cache_service.cache_utils import invalidate_cache_pattern
        
        # Invalidate all aba_tests_pattern caches
        invalidated_count = await sync_to_async(invalidate_cache_pattern)("aba_tests_pattern:*")
        
        logger.info(f"Invalidated {invalidated_count} cache keys for ABA consolidation")
        
        return JsonResponse({
            'status': 'success',
            'message': f'Cache invalidated successfully. {invalidated_count} keys cleared.',
            'invalidated_count': invalidated_count
        })
    except Exception as e:
        logger.error(f"Error invalidating consolidation cache: {str(e)}")
        return JsonResponse({
            'status': 'error',
            'message': f'Failed to invalidate cache: {str(e)}'
        }, status=500)
```

File: `qm_app/urls/aba_consolidation_urls.py`

```python
from django.urls import path
from qm_app.views.aba_consolidation_views import (
    aba_consolidation_home,
    aba_consolidation_api,
    invalidate_consolidation_cache  # Add this
)

urlpatterns = [
    path('', aba_consolidation_home, name='aba_consolidation_home'),
    path('api/', aba_consolidation_api, name='aba_consolidation_api'),
    path('invalidate-cache/', invalidate_consolidation_cache, name='invalidate_consolidation_cache'),  # Add this
]
```

**Frontend Implementation**:

File: `templates/aba/aba_consolidation.html`

```javascript
async function refreshData() {
    const refreshBtn = document.getElementById('refreshBtn');
    const originalText = refreshBtn.innerHTML;
    
    // Disable button and show loading
    refreshBtn.disabled = true;
    refreshBtn.innerHTML = '<span class="loading-spinner me-2"></span>Refreshing...';
    
    try {
        // Step 1: Invalidate server-side cache
        const response = await fetch('/aba/consolidation/invalidate-cache/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')  // Django CSRF token
            }
        });
        
        const result = await response.json();
        
        if (result.status === 'success') {
            console.log(`Cache invalidated: ${result.invalidated_count} keys cleared`);
            
            // Step 2: Reload page with cache-busting parameter
            const url = new URL(window.location.href);
            url.searchParams.set('_refresh', Date.now());
            window.location.href = url.toString();
        } else {
            throw new Error(result.message || 'Failed to invalidate cache');
        }
    } catch (error) {
        console.error('Error refreshing data:', error);
        
        // Re-enable button
        refreshBtn.disabled = false;
        refreshBtn.innerHTML = originalText;
        
        // Show error message
        alert('Failed to refresh data. Please try again.');
    }
}

// Helper function to get CSRF token
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}
```

**Pros**:
- Clears both browser and Redis cache
- Ensures fresh data is loaded
- Provides feedback on cache invalidation

**Cons**:
- Requires backend changes
- Adds API endpoint

### Option 3: Auto-Invalidate Cache on ETL Refresh (Best Long-Term Solution)

**Change**: Automatically invalidate consolidation cache whenever the ETL table is regenerated.

**Implementation**:

File: `qm_app/services/aba_v2/aba_etl/analysis_etl_generator.py`

```python
def generate_analysis_table(self) -> Dict:
    """
    Main method to generate the temporary analysis table.
    
    Returns:
        Dictionary with generation results and statistics
    """
    build_number_generator = ABABuildNumberETLTableGenerator()
    build_number_result = build_number_generator.generate_build_number_table()
    if not build_number_result['success']:
        raise Exception(f"Failed to generate build number ETL table: {build_number_result['error']}")
    
    analysis_table_result = self.generate_table(self.create_sql, self.index_sqls)
    if not analysis_table_result['success']:
        raise Exception(f"Failed to generate aba analysis ETL table: {analysis_table_result['error']}")
    
    # ✅ ADD THIS: Invalidate consolidation cache after ETL table refresh
    try:
        from qm_app.services.cache_service.cache_utils import invalidate_cache_pattern
        invalidated_count = invalidate_cache_pattern("aba_tests_pattern:*")
        logger.info(f"Invalidated {invalidated_count} ABA consolidation cache keys after ETL refresh")
    except Exception as e:
        logger.warning(f"Failed to invalidate cache after ETL refresh: {str(e)}")
    
    result = {
        'success': True,
        'build_number_result': build_number_result,
        'analysis_table_result': analysis_table_result
    }
    return result
```

**Pros**:
- Automatic cache invalidation
- No user action required
- Fresh data always available after ETL refresh

**Cons**:
- Requires backend changes
- May invalidate cache unnecessarily if ETL refresh fails

## Recommended Implementation Plan

### Phase 1: Quick Fix (Immediate)
Implement **Option 1** to bypass browser cache:
```javascript
// Add cache-busting parameter
const url = new URL(window.location.href);
url.searchParams.set('_refresh', Date.now());
window.location.href = url.toString();
```

### Phase 2: Cache Invalidation API (Short-term)
Implement **Option 2** to add cache invalidation endpoint:
1. Create `/aba/consolidation/invalidate-cache/` endpoint
2. Update refresh button to call endpoint before reload
3. Test with manual ETL refresh

### Phase 3: Auto-Invalidation (Long-term)
Implement **Option 3** to auto-invalidate cache on ETL refresh:
1. Add cache invalidation to `generate_analysis_table()`
2. Test ETL refresh workflow
3. Monitor cache invalidation logs

## Testing Plan

### Test Case 1: Verify Cache Invalidation
1. Load consolidation page
2. Note current data
3. Refresh ETL table via `/api/aba/etl/generate-analysis-table`
4. Click "Refresh Data" button
5. **Expected**: New data appears immediately

### Test Case 2: Verify Browser Cache Bypass
1. Load consolidation page
2. Open browser DevTools → Network tab
3. Click "Refresh Data" button
4. **Expected**: Network request shows "200 OK" (not "304 Not Modified" or "(from cache)")

### Test Case 3: Verify Redis Cache Invalidation
1. Check Redis keys: `redis-cli KEYS "aba_tests_pattern:*"`
2. Click "Refresh Data" button
3. Check Redis keys again
4. **Expected**: Keys are cleared or regenerated with new data

## Cache Utility Function

If `invalidate_cache_pattern` doesn't exist, add it to `cache_utils.py`:

```python
def invalidate_cache_pattern(pattern: str) -> int:
    """
    Invalidate all cache keys matching the given pattern.
    
    Args:
        pattern: Redis key pattern (e.g., "aba_tests_pattern:*")
    
    Returns:
        Number of keys invalidated
    """
    try:
        from qm_app.services.cache_service.redis_connector import AsyncRedisConnector
        
        redis_conn = AsyncRedisConnector.get_instance()
        keys = redis_conn.redis_client.keys(pattern)
        
        if keys:
            invalidated_count = redis_conn.redis_client.delete(*keys)
            logger.info(f"Invalidated {invalidated_count} cache keys matching pattern: {pattern}")
            return invalidated_count
        else:
            logger.info(f"No cache keys found matching pattern: {pattern}")
            return 0
    except Exception as e:
        logger.error(f"Error invalidating cache pattern {pattern}: {str(e)}")
        return 0
```

## Summary

**Current Behavior**: 
- "Refresh Data" button only reloads the page
- Browser and Redis caches prevent fresh data from appearing
- Data remains stale for up to 6 hours

**Root Cause**:
- No cache invalidation mechanism
- `window.location.reload()` uses browser cache
- Redis cache has 6-hour TTL

**Solution**:
- Add cache invalidation endpoint
- Update refresh button to invalidate cache before reload
- Optionally: Auto-invalidate cache when ETL table is refreshed

**Impact**:
- Users will see fresh data immediately after clicking "Refresh Data"
- No need to wait 6 hours for cache expiry
- Better user experience and data accuracy
