# Timezone Utilities Consolidation Refactor Plan

**Author:** AI Assistant  
**Created:** 2026-01-15  
**Last Updated:** 2026-01-15  
**Status:** ✅ IMPLEMENTED  
**Version:** 1.1  
**Target:** Consolidate timezone utilities from Jira service to shared utils module

---

## 1. Executive Summary

This document outlines the refactoring plan to consolidate duplicate timezone utilities from `qm_app/services/jira_service/utils/timezone_utils.py` into the shared `qm_app/utils/timezone_utils.py` module. The goal is to:

1. **DRY Principle**: Eliminate duplicate code by unifying timezone utilities
2. **Standardization**: Use `zoneinfo` (Python 3.9+ stdlib) instead of `pytz`
3. **UTC Normalization**: Ensure all time ranges passed to GitHub and Jenkins summary services are converted to UTC

---

## 2. Current State Analysis

### 2.1 Existing Files

#### `qm_app/utils/timezone_utils.py` (Shared Utils)
- **Library Used**: `pytz`
- **Functions**:
  - `get_today_by_current_time_utc_range(timezone_str, offset)` - Get UTC range for today (end = current time)
  - `get_today_date(timezone_str)` - Get today's date in timezone
  - `make_aware_if_naive(dt)` - Make datetime aware
  - `safe_date_handling(func)` - Decorator for timezone-aware results
  - `prepare_datetime_for_db(dt)` - Prepare datetime for DB insertion
- **Constants**:
  - `DEFAULT_TIMEZONE = "Asia/Shanghai"`

> **Note:** The function was previously named `get_today_utc_range` but has been renamed to `get_today_by_current_time_utc_range` to clarify its behavior (end = current time, not end of day).

#### `qm_app/services/jira_service/utils/timezone_utils.py` (Jira-specific)
- **Library Used**: `zoneinfo` (stdlib)
- **Functions**:
  - `get_day_bounds_in_timezone(target_date, timezone)` - Get day bounds
  - `get_today_bounds_in_timezone(timezone)` - Get today's bounds
  - `get_today_utc_range(timezone)` - Get today's UTC range
  - `convert_to_jql_date(dt)` - Format for JQL queries
  - `is_valid_iana_timezone(timezone)` - Validate timezone string
  - `normalize_datetime_for_comparison(dt, reference_tz_aware)` - Normalize for comparison

### 2.2 Comparison Analysis

| Feature | Shared Utils | Jira Utils |
|---------|--------------|------------|
| Library | `pytz` (external) | `zoneinfo` (stdlib) |
| Today UTC range function | `get_today_by_current_time_utc_range` (end = current time) | `get_today_utc_range` (end = 23:59:59) |
| Day bounds function | ❌ | ✅ |
| Timezone validation | ❌ | ✅ |
| JQL date formatting | ❌ | ✅ |
| DB preparation | ✅ | ❌ |
| Naive datetime handling | ✅ | ✅ (different approach) |

### 2.4 Function Naming Clarification

**Important:** The shared utils already has `get_today_by_current_time_utc_range` which returns `(start_of_day_utc, current_time_utc)`. This is **different** from the Jira utils `get_today_utc_range` which returns `(start_of_day_utc, end_of_day_utc)`.

| Function | Module | Behavior | Use Case |
|----------|--------|----------|----------|
| `get_today_by_current_time_utc_range(tz, offset)` | Shared Utils | End = current time - offset | Incremental fetch (defects updated since last run) |
| `get_today_utc_range(tz)` | Jira Utils | End = 23:59:59 | Full day queries (all activity today) |

**Decision:** Both functions will coexist in the consolidated module as they serve different purposes.

### 2.3 Dependencies

#### Files importing from `qm_app/services/jira_service/utils/timezone_utils`:

| File | Functions Used |
|------|----------------|
| `jira_service/models/jira_activity_summary_models.py` | `is_valid_iana_timezone` |
| `jira_service/jira_fetch_service.py` | `get_today_utc_range`, `convert_to_jql_date` |
| `jira_service/tests/test_timezone_utils.py` | All functions |
| `jira_service/tests/test_jira_fetch_service_real_world.py` | Various |
| `jira_service/docs/jira_activity_summary/01_JIRA_Fetch_Service_DESIGN.md` | Examples |
| `jira_service/docs/jira_activity_summary/JIRA_FETCH_SERVICE_README.md` | Examples |

#### Files importing from `qm_app/utils/timezone_utils`:

| File | Functions Used |
|------|----------------|
| `utils/__init__.py` | `make_aware_if_naive`, `prepare_datetime_for_db` |
| `utils/data_import_utils.py` | `prepare_datetime_for_db` |
| `models/aba_models.py` | `make_aware_if_naive` |
| `models/aba_etl_metadata_models.py` | `make_aware_if_naive` |
| `jira_service/customer_defect_service/customer_defect_db_service.py` | `get_today_utc_range`, `get_today_date`, `DEFAULT_TIMEZONE` |
| `jira_service/customer_defect_service/tests/test_customer_defect_db_service_config.py` | `DEFAULT_TIMEZONE` |
| `jira_service/customer_defect_service/docs/INCREMENTAL_FETCH_TDD_PLAN.md` | Examples |
| `utils/tests/test_timezone_utils.py` | All functions |

---

## 3. Target State Design

### 3.1 Consolidated `qm_app/utils/timezone_utils.py`

The consolidated module will:
- Use `zoneinfo` (stdlib) as the primary timezone library
- Provide backward compatibility for existing `pytz` usage
- Include all functions from both modules
- Add new UTC conversion helpers for service integration

### 3.2 New Function Catalog

```python
# Constants
DEFAULT_TIMEZONE = "Asia/Shanghai"

# =============================================================================
# Core Timezone Functions (from Jira utils, NEWLY MIGRATED)
# =============================================================================

def get_day_bounds_in_timezone(target_date: date, timezone: str) -> Tuple[datetime, datetime]
    """Get start (00:00:00) and end (23:59:59) of day in the specified timezone."""

def get_today_bounds_in_timezone(timezone: str) -> Tuple[datetime, datetime]
    """Get today's bounds in the specified timezone."""

def get_today_utc_range(timezone: str) -> Tuple[datetime, datetime]
    """Get today's full day range (00:00 to 23:59:59) converted to UTC. MIGRATED from Jira utils."""

def convert_to_date_string(dt: datetime) -> str
    """Convert datetime to YYYY-MM-DD string. Renamed from convert_to_jql_date."""

def is_valid_iana_timezone(timezone: str) -> bool
    """Validate if a string is a valid IANA timezone."""

def normalize_datetime_for_comparison(dt: datetime, reference_tz_aware: bool) -> datetime
    """Normalize a datetime for comparison with another datetime."""

# =============================================================================
# NEW: Time Range UTC Conversion for Services
# =============================================================================

def convert_time_range_to_utc(
    start_time: datetime,
    end_time: datetime,
    source_timezone: str
) -> Tuple[datetime, datetime]
    """
    Convert a time range from a source timezone to UTC.
    Raises ValueError if timezone is invalid.
    """

# =============================================================================
# Existing Functions (PRESERVED from shared utils)
# =============================================================================

def get_today_by_current_time_utc_range(
    timezone_str: str = DEFAULT_TIMEZONE,
    offset: int = 0
) -> Tuple[datetime, datetime]
    """Get UTC range from start of today to current time (minus offset hours). EXISTING."""

def get_today_date(timezone_str: str = DEFAULT_TIMEZONE) -> date
    """Get today's date in the specified timezone."""

def make_aware_if_naive(dt: Optional[datetime]) -> Optional[datetime]
    """Makes a datetime timezone aware if it's naive."""

def safe_date_handling(func: Callable) -> Callable
    """Decorator to make datetime objects timezone aware."""

def prepare_datetime_for_db(dt: Optional[datetime]) -> Optional[datetime]
    """Prepares a datetime object for database insertion (alias for make_aware_if_naive)."""
```

### 3.3 Key Design Decisions

1. **Library Choice**: Use `zoneinfo` (stdlib) as primary, with fallback for legacy `pytz` objects
2. **Dual "Today" Functions**: 
   - Keep `get_today_by_current_time_utc_range(tz, offset)` for incremental fetches (end = current time)
   - Add `get_today_utc_range(tz)` from Jira utils for full-day queries (end = 23:59:59)
3. **New `convert_time_range_to_utc` Function**: Purpose-built for service integration, ensures all time ranges are converted to UTC before passing to GitHub/Jenkins services
4. **Rename `convert_to_jql_date`**: Generalize to `convert_to_date_string` since it's just YYYY-MM-DD formatting
5. **Input Validation**: All new functions validate timezone input and raise `ValueError` for invalid timezones
6. **DST Handling**: Use `fold=0` for ambiguous datetime handling during DST transitions (prefer standard time)

---

## 4. UTC Time Range Conversion for Services

### 4.1 Problem Statement

When a timezone-aware time range is passed to GitHub or Jenkins summary services, the time range must be converted to UTC before querying external APIs. This ensures:
- Consistent filtering regardless of user's timezone
- Correct mapping of "today" in a given timezone to UTC range

### 4.2 Solution: `convert_time_range_to_utc`

```python
def convert_time_range_to_utc(
    start_time: datetime,
    end_time: datetime,
    source_timezone: str
) -> Tuple[datetime, datetime]:
    """
    Convert a time range from a source timezone to UTC.

    This function ensures that time ranges passed to services like
    GitHub and Jenkins summary APIs are normalized to UTC for consistent
    cross-timezone handling.

    Args:
        start_time: Start of time range (may be naive or aware)
        end_time: End of time range (may be naive or aware)
        source_timezone: IANA timezone of the time range (e.g., 'Asia/Shanghai')

    Returns:
        Tuple of (start_utc, end_utc) with UTC timezone info

    Raises:
        ValueError: If source_timezone is not a valid IANA timezone

    Example:
        >>> # User in Shanghai selects "today" (2026-01-15)
        >>> start = datetime(2026, 1, 15, 0, 0, 0)
        >>> end = datetime(2026, 1, 15, 23, 59, 59)
        >>> start_utc, end_utc = convert_time_range_to_utc(start, end, 'Asia/Shanghai')
        >>> print(start_utc)  # 2026-01-14T16:00:00+00:00
        >>> print(end_utc)    # 2026-01-15T15:59:59+00:00

    DST Note:
        During DST transitions, ambiguous times (e.g., 1:30 AM occurring twice)
        are resolved using fold=0, preferring standard time.
    """
    # Validate timezone first
    if not is_valid_iana_timezone(source_timezone):
        raise ValueError(f"Invalid IANA timezone: {source_timezone}")

    tz = ZoneInfo(source_timezone)
    utc_tz = ZoneInfo('UTC')

    # Handle naive datetimes by localizing to source timezone
    # Use fold=0 to prefer standard time during DST ambiguity
    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=tz, fold=0)
    if end_time.tzinfo is None:
        end_time = end_time.replace(tzinfo=tz, fold=0)

    # Convert to UTC
    start_utc = start_time.astimezone(utc_tz)
    end_utc = end_time.astimezone(utc_tz)

    return start_utc, end_utc
```

### 4.4 DST Handling Considerations

**Problem:** During Daylight Saving Time transitions, certain times may be ambiguous:
- **Spring Forward:** 2:00 AM → 3:00 AM (2:30 AM doesn't exist)
- **Fall Back:** 2:00 AM → 1:00 AM (1:30 AM occurs twice)

**Solution:** Use the `fold` parameter (Python 3.6+):
- `fold=0`: Prefer the first occurrence (standard time during fall back)
- `fold=1`: Prefer the second occurrence (DST time during fall back)

**Implementation:** All functions handling naive datetime localization should use `fold=0` as the default to ensure consistent, predictable behavior.

### 4.3 Integration Points

#### GitHub Activity Summary Service
Location: `qm_app/services/github_service/github_activity_summary_service.py`

**Current Flow**:
```python
# _resolve_request_params returns timezone-aware datetimes
start_time, end_time, user_list = self._resolve_request_params(request)

# Time range is passed as-is to fetch
await self._fetch_user_activity(github_user, repos, start_time, end_time)
```

**Updated Flow**:
```python
from qm_app.utils.timezone_utils import convert_time_range_to_utc

# After resolving params, convert to UTC
start_time, end_time, user_list = self._resolve_request_params(request)
start_time_utc, end_time_utc = convert_time_range_to_utc(
    start_time, end_time, request.timezone
)

# Pass UTC times to fetch
await self._fetch_user_activity(github_user, repos, start_time_utc, end_time_utc)
```

#### Jira Fetch Service
Location: `qm_app/services/jira_service/jira_fetch_service.py`

**Status**: Already converts to UTC via `get_today_utc_range`. Needs to use the consolidated version.

#### Jenkins Service
Location: `qm_app/services/jenkins/` (minimal implementation)

**Status**: No timezone handling yet. When activity summary is added, use `convert_time_range_to_utc`.

---

## 5. Migration Steps

### Phase 1: Consolidate Shared Utils (2 hours)

1. **Update `qm_app/utils/timezone_utils.py`**:
   - Add all new functions from Jira utils using `zoneinfo`
   - Rename `convert_to_jql_date` → `convert_to_date_string`
   - Add `convert_time_range_to_utc` function
   - Add `is_valid_iana_timezone` function
   - Add `get_day_bounds_in_timezone` function
   - Add `get_today_bounds_in_timezone` function
   - Add `normalize_datetime_for_comparison` function
   - Keep existing `pytz`-based functions for backward compatibility
   - Add deprecation warnings for `pytz` functions (optional)

2. **Test Coverage**:
   - Consolidate tests from both test files
   - Target: `qm_app/utils/tests/test_timezone_utils.py`
   - Ensure all existing tests pass

### Phase 2: Update Jira Service Dependencies (1 hour)

Update the following files to import from `qm_app.utils.timezone_utils`:

1. `qm_app/services/jira_service/models/jira_activity_summary_models.py`
   - Change: `from qm_app.services.jira_service.utils.timezone_utils import is_valid_iana_timezone`
   - To: `from qm_app.utils.timezone_utils import is_valid_iana_timezone`

2. `qm_app/services/jira_service/jira_fetch_service.py`
   - Change: `from qm_app.services.jira_service.utils.timezone_utils import ...`
   - To: `from qm_app.utils.timezone_utils import get_today_utc_range, convert_to_date_string`

3. `qm_app/services/jira_service/tests/test_jira_fetch_service_real_world.py`
   - Update all import statements

### Phase 3: Deprecate Jira Utils Module (30 min)

1. **Create re-export shim** in `qm_app/services/jira_service/utils/timezone_utils.py`:
   ```python
   """
   DEPRECATED: This module is deprecated. Import from qm_app.utils.timezone_utils instead.
   
   This shim exists for backward compatibility and will be removed in a future release.
   """
   import warnings
   
   warnings.warn(
       "qm_app.services.jira_service.utils.timezone_utils is deprecated. "
       "Import from qm_app.utils.timezone_utils instead.",
       DeprecationWarning,
       stacklevel=2
   )
   
   # Re-export all functions from consolidated module
   from qm_app.utils.timezone_utils import (
       get_day_bounds_in_timezone,
       get_today_bounds_in_timezone,
       get_today_utc_range,
       convert_to_date_string as convert_to_jql_date,  # Alias for backward compat
       is_valid_iana_timezone,
       normalize_datetime_for_comparison,
   )
   
   __all__ = [
       'get_day_bounds_in_timezone',
       'get_today_bounds_in_timezone', 
       'get_today_utc_range',
       'convert_to_jql_date',
       'is_valid_iana_timezone',
       'normalize_datetime_for_comparison',
   ]
   ```

### Phase 4: Consolidate Test Files (1 hour)

1. **Merge tests** from:
   - `qm_app/utils/tests/test_timezone_utils.py` (existing)
   - `qm_app/services/jira_service/tests/test_timezone_utils.py` (to be merged)

2. **Add new tests** for:
   - `convert_time_range_to_utc` function
   - `convert_to_date_string` function
   - Edge cases for DST transitions
   - Invalid timezone error handling
   - Backward compatibility (both "today" functions)

3. **Delete** (after deprecation period):
   - `qm_app/services/jira_service/tests/test_timezone_utils.py`

### Phase 7: Create Debug Playground (15 min)

1. **Create debug file**: `qm_app/utils/tests/debug_timezone_utils_playground.py`
2. **Purpose**: Allow manual debugging and stepping through timezone conversions
3. **Content**:
   - Mock real-world scenarios
   - DST edge case debugging
   - Shanghai/UTC conversion verification

### Phase 5: Integrate UTC Conversion in Services (1.5 hours)

1. **GitHub Activity Summary Service**:
   - Import `convert_time_range_to_utc`
   - Apply in `_resolve_request_params` or `_fetch_user_activity`
   - Update unit tests

2. **Jira Activity Summary Service**:
   - Verify UTC conversion is working correctly
   - No changes expected (already uses `get_today_utc_range`)

3. **Jenkins Service** (future):
   - Add TODOs for when activity summary is implemented

### Phase 6: Update Documentation (30 min)

1. **Update**:
   - `qm_app/services/jira_service/docs/jira_activity_summary/01_JIRA_Fetch_Service_DESIGN.md`
   - `qm_app/services/jira_service/docs/jira_activity_summary/JIRA_FETCH_SERVICE_README.md`
   - `qm_app/utils/README.md` (if exists)

2. **Update import examples** in all documentation files

---

## 6. File-by-File Change Summary

### Files to Modify

| File | Change Type | Description |
|------|-------------|-------------|
| `qm_app/utils/timezone_utils.py` | **MAJOR** | Add all new functions from Jira utils |
| `qm_app/utils/tests/test_timezone_utils.py` | **MAJOR** | Merge in tests from Jira test file |
| `qm_app/services/jira_service/utils/timezone_utils.py` | **DEPRECATE** | Convert to re-export shim |
| `qm_app/services/jira_service/models/jira_activity_summary_models.py` | **MINOR** | Update import path |
| `qm_app/services/jira_service/jira_fetch_service.py` | **MINOR** | Update import path |
| `qm_app/services/jira_service/tests/test_jira_fetch_service_real_world.py` | **MINOR** | Update import paths |
| `qm_app/services/github_service/github_activity_summary_service.py` | **MINOR** | Add UTC conversion |

### Files to Delete (After Deprecation Period)

| File | Reason |
|------|--------|
| `qm_app/services/jira_service/tests/test_timezone_utils.py` | Merged into shared utils tests |
| `qm_app/services/jira_service/utils/timezone_utils.py` | Replaced by shared utils (keep shim temporarily) |

### Documentation to Update

| File | Update Needed |
|------|---------------|
| `qm_app/services/jira_service/docs/jira_activity_summary/01_JIRA_Fetch_Service_DESIGN.md` | Import paths |
| `qm_app/services/jira_service/docs/jira_activity_summary/JIRA_FETCH_SERVICE_README.md` | Import paths |

---

## 7. Testing Strategy

### 7.1 Test Coverage Requirements

1. **All existing tests must pass** after migration
2. **New tests** required for:
   - `convert_time_range_to_utc`
   - `convert_to_date_string`
   - Backward compatibility of deprecated module

### 7.2 Test File Structure

```
qm_app/utils/tests/test_timezone_utils.py
├── TestGetDayBoundsInTimezone           # From Jira tests
├── TestGetTodayBoundsInTimezone         # From Jira tests  
├── TestGetTodayUtcRange                 # NEW - Jira version (end = 23:59:59)
├── TestGetTodayByCurrentTimeUtcRange    # EXISTING - (end = current time)
├── TestConvertToDateString              # New name, from Jira tests
├── TestIsValidIanaTimezone              # From Jira tests
├── TestNormalizeDatetimeForComparison   # From Jira tests
├── TestConvertTimeRangeToUtc            # NEW
│   ├── test_naive_datetimes_localized
│   ├── test_aware_datetimes_converted
│   ├── test_mixed_naive_and_aware
│   ├── test_invalid_timezone_raises_error
│   └── test_shanghai_to_utc_conversion
├── TestGetTodayDate                     # From shared tests
├── TestMakeAwareIfNaive                 # From shared tests
├── TestEarlyMorningBoundary             # From shared tests
├── TestMidnightBoundary                 # From shared tests
├── TestDSTTransitions                   # NEW - Critical edge cases
│   ├── test_spring_forward_boundary
│   └── test_fall_back_boundary
└── TestInvalidTimezone                  # Merged from both

qm_app/utils/tests/debug_timezone_utils_playground.py  # NEW - Debug playground
```

### 7.3 Run Tests

```bash
# Activate virtual environment
source .venv/bin/activate

# Run all timezone tests
pytest qm_app/utils/tests/test_timezone_utils.py -v

# Run with coverage
pytest qm_app/utils/tests/test_timezone_utils.py -v --cov=qm_app/utils/timezone_utils

# Run Jira service tests to verify integration
pytest qm_app/services/jira_service/tests/ -v -k timezone

# Run GitHub service tests to verify integration
pytest qm_app/services/github_service/tests/ -v -k activity
```

---

## 8. Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Breaking changes to existing `pytz` code | Medium | High | Keep `pytz` functions, add deprecation warnings |
| Function naming confusion (two "today" functions) | Medium | Medium | Clear naming: `get_today_utc_range` vs `get_today_by_current_time_utc_range` |
| DST transition behavior differences | Medium | High | Use `fold=0` consistently, add DST tests |
| Import path errors | Low | Medium | Use re-export shim with deprecation warnings |
| Invalid timezone exceptions | Medium | Medium | Add explicit validation with `is_valid_iana_timezone` |
| Test failures during migration | Medium | Low | Run full test suite after each phase |

---

## 9. Rollback Plan

1. **Git Revert**: If critical issues arise, revert the commits
2. **Backup**: Keep original Jira utils file unchanged until deprecation period ends
3. **Feature Flag**: Not needed (this is internal refactoring)

---

## 10. Success Criteria

- [x] All functions from both modules available in `qm_app/utils/timezone_utils.py`
- [x] Both `get_today_utc_range` and `get_today_by_current_time_utc_range` coexist
- [x] All Jira service imports updated to use shared utils
- [x] Deprecated module re-exports with warnings
- [x] All existing tests pass (46 passed, 1 skipped)
- [x] New tests added for `convert_time_range_to_utc`
- [x] DST transition tests added and passing
- [x] Debug playground file created
- [x] GitHub service uses UTC time ranges for API calls
- [x] Documentation updated (TIMEZONE_UTILS_README.md)
- [ ] Code review completed

---

## 11. Estimated Effort

| Phase | Time Estimate |
|-------|---------------|
| Phase 1: Consolidate Shared Utils | 2 hours |
| Phase 2: Update Jira Service Dependencies | 1 hour |
| Phase 3: Deprecate Jira Utils Module | 30 min |
| Phase 4: Consolidate Test Files | 1.5 hours |
| Phase 5: Integrate UTC Conversion | 1.5 hours |
| Phase 6: Update Documentation | 30 min |
| Phase 7: Create Debug Playground | 15 min |
| **Total** | **~7.25 hours** |

---

## Appendix A: Consolidated Function Signatures

```python
"""
qm_app/utils/timezone_utils.py - Consolidated Timezone Utilities

This module provides timezone-aware date/time operations for the Quality Tool Suite.
"""

from datetime import datetime, date, time, timedelta
from typing import Tuple, Optional, Callable
from zoneinfo import ZoneInfo

from django.utils import timezone

# Constants
DEFAULT_TIMEZONE = "Asia/Shanghai"

# =============================================================================
# Core Timezone Functions (from Jira utils)
# =============================================================================

def get_day_bounds_in_timezone(
    target_date: date,
    timezone: str
) -> Tuple[datetime, datetime]:
    """Get start and end of day in the specified timezone."""

def get_today_bounds_in_timezone(
    timezone: str
) -> Tuple[datetime, datetime]:
    """Get start and end of today in the specified timezone."""

def get_today_utc_range(timezone: str) -> Tuple[datetime, datetime]:
    """
    Get today's start and end times in UTC.
    
    This function determines "today" based on the specified timezone,
    then converts those bounds to UTC.
    """

def convert_to_date_string(dt: datetime) -> str:
    """
    Convert datetime to date format string (YYYY-MM-DD).
    
    Previously named convert_to_jql_date.
    """

def is_valid_iana_timezone(timezone: str) -> bool:
    """Validate if a string is a valid IANA timezone."""

def normalize_datetime_for_comparison(
    dt: datetime,
    reference_tz_aware: bool
) -> datetime:
    """Normalize a datetime for comparison with another datetime."""

# =============================================================================
# NEW: Time Range UTC Conversion
# =============================================================================

def convert_time_range_to_utc(
    start_time: datetime,
    end_time: datetime,
    source_timezone: str
) -> Tuple[datetime, datetime]:
    """
    Convert a time range from a source timezone to UTC.
    
    CRITICAL: This function should be used before passing time ranges to
    GitHub, Jenkins, or other external service integrations.
    
    Raises:
        ValueError: If source_timezone is not a valid IANA timezone
    """

# =============================================================================
# Existing Functions (PRESERVED from current shared utils)
# =============================================================================

def get_today_by_current_time_utc_range(
    timezone_str: str = DEFAULT_TIMEZONE,
    offset: int = 0
) -> Tuple[datetime, datetime]:
    """
    Get UTC range from start of today to current time (minus offset hours).
    
    EXISTING function - kept for backward compatibility with incremental fetch.
    Use Case: Fetching defects updated since last run.
    """

def get_today_date(timezone_str: str = DEFAULT_TIMEZONE) -> date:
    """Get today's date in the specified timezone."""

def make_aware_if_naive(dt: Optional[datetime]) -> Optional[datetime]:
    """Makes a datetime timezone aware if it's naive."""

def safe_date_handling(func: Callable) -> Callable:
    """Decorator to make datetime objects timezone aware."""

def prepare_datetime_for_db(dt: Optional[datetime]) -> Optional[datetime]:
    """Prepares a datetime object for database insertion (alias for make_aware_if_naive)."""
```

---

## Appendix B: Deprecation Warning Example

When importing from the deprecated module, users will see:

```
DeprecationWarning: qm_app.services.jira_service.utils.timezone_utils is deprecated.
Import from qm_app.utils.timezone_utils instead.
```

---

## Appendix C: Debug Playground Template

File: `qm_app/utils/tests/debug_timezone_utils_playground.py`

```python
"""
Debug Playground for Timezone Utilities

This file allows manual debugging and stepping through timezone conversions.
Run with: python -m qm_app.utils.tests.debug_timezone_utils_playground

Usage:
    1. Set breakpoints in this file
    2. Run in debug mode from IDE
    3. Step through timezone conversions
"""

from datetime import datetime, date, time
from zoneinfo import ZoneInfo

from qm_app.utils.timezone_utils import (
    get_today_utc_range,
    get_today_by_current_time_utc_range,
    get_day_bounds_in_timezone,
    convert_time_range_to_utc,
    is_valid_iana_timezone,
)


def debug_shanghai_to_utc():
    """Debug Shanghai timezone conversion to UTC."""
    print("=" * 60)
    print("DEBUG: Shanghai to UTC Conversion")
    print("=" * 60)
    
    target_date = date(2026, 1, 15)
    start_local, end_local = get_day_bounds_in_timezone(target_date, 'Asia/Shanghai')
    print(f"Shanghai start: {start_local}")
    print(f"Shanghai end:   {end_local}")
    
    start_utc, end_utc = get_today_utc_range('Asia/Shanghai')
    print(f"UTC start: {start_utc}")
    print(f"UTC end:   {end_utc}")


def debug_dst_edge_case():
    """Debug DST transition edge cases."""
    print("\n" + "=" * 60)
    print("DEBUG: DST Edge Cases (America/New_York)")
    print("=" * 60)
    
    # March 8, 2026 - Spring forward
    spring_forward = date(2026, 3, 8)
    start, end = get_day_bounds_in_timezone(spring_forward, 'America/New_York')
    print(f"Spring Forward (March 8): {start} to {end}")
    
    # November 1, 2026 - Fall back
    fall_back = date(2026, 11, 1)
    start, end = get_day_bounds_in_timezone(fall_back, 'America/New_York')
    print(f"Fall Back (Nov 1): {start} to {end}")


if __name__ == "__main__":
    debug_shanghai_to_utc()
    debug_dst_edge_case()
```

---

## Appendix D: Changelog

### Version 1.1 (2026-01-15) - Design Review Update

**Changes from comprehensive code review:**

#### Clarifications
- **Function Naming**: Clarified that `get_today_by_current_time_utc_range` already exists in shared utils with different behavior (end = current time) from Jira's `get_today_utc_range` (end = 23:59:59)
- **Section 2.4 Added**: New section explaining the dual "today" functions and their different use cases
- **Both functions will coexist**: Decision documented to keep both functions as they serve different purposes

#### Error Handling
- **`convert_time_range_to_utc`**: Added `ValueError` exception for invalid timezones
- **Input Validation**: Added design decision #5 requiring all new functions to validate timezone input

#### DST Handling
- **`fold` Parameter**: Added use of `fold=0` for DST ambiguity resolution (prefer standard time)
- **Section 4.4 Added**: New section explaining DST handling considerations
- **Design Decision #6**: Added DST handling policy

#### Testing
- **Test Structure Updated**: Section 7.2 now includes separate test classes for:
  - `TestGetTodayUtcRange` (NEW - for Jira version)
  - `TestGetTodayByCurrentTimeUtcRange` (EXISTING)
  - `TestDSTTransitions` (NEW - critical edge cases)
  - `TestConvertTimeRangeToUtc` with detailed sub-tests
- **Phase 7 Added**: Debug playground creation phase (15 min)

#### Risk Assessment
- **Updated Risks**:
  - Added "DST transition behavior differences" (Medium/High)
  - Added "Invalid timezone exceptions" (Medium/Medium)
  - Renamed "Different behavior" → "Function naming confusion"

#### Effort
- **Phase 4**: Increased from 1 hour to 1.5 hours (additional DST tests)
- **Phase 7**: Added 15 min for debug playground
- **Total**: Updated from ~6.5 hours to ~7.25 hours

#### Appendices
- **Appendix A Updated**: Now includes `get_today_by_current_time_utc_range` in function signatures
- **Appendix C Added**: Debug playground template
- **Appendix D Added**: This changelog

---

### Version 1.0 (2026-01-15) - Initial Draft

- Initial design document created
- Identified duplicate timezone utilities in Jira service and shared utils
- Proposed consolidation strategy with migration phases
- Defined new `convert_time_range_to_utc` function for service integration
