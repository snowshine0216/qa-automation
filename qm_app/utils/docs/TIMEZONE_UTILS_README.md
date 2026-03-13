# Timezone Utilities README

**Version:** 1.0  
**Last Updated:** 2026-01-15  
**Status:** Implemented

## Overview

The `qm_app.utils.timezone_utils` module provides consolidated timezone-aware date/time operations for the Quality Tool Suite application. This module unifies timezone utilities from both the shared utils and Jira service into a single, authoritative source.

## Key Features

- **Unified Timezone Handling**: Single module for all timezone operations
- **`zoneinfo` Standard Library**: Uses Python 3.9+ `zoneinfo` for new functions
- **Backward Compatibility**: Preserves existing `pytz`-based functions
- **UTC Normalization**: Ensures time ranges are converted to UTC for external API calls
- **IANA Timezone Validation**: Built-in validation for timezone strings
- **DST Handling**: Consistent behavior during daylight saving time transitions

## Installation

No additional installation required. The module is part of the `qm_app.utils` package.

## Usage

### Import Functions

```python
from qm_app.utils.timezone_utils import (
    # Core timezone functions
    get_day_bounds_in_timezone,
    get_today_bounds_in_timezone,
    get_today_utc_range,
    convert_to_date_string,
    is_valid_iana_timezone,
    normalize_datetime_for_comparison,
    # NEW: UTC conversion for services
    convert_time_range_to_utc,
    # Existing functions
    get_today_by_current_time_utc_range,
    get_today_date,
    make_aware_if_naive,
    prepare_datetime_for_db,
    # Constants
    DEFAULT_TIMEZONE,
)
```

### Common Use Cases

#### 1. Get Today's Full Day Range in UTC

```python
# For Jira/GitHub queries covering the entire day
start_utc, end_utc = get_today_utc_range('Asia/Shanghai')
# start_utc = 00:00:00 Shanghai converted to UTC
# end_utc = 23:59:59 Shanghai converted to UTC
```

#### 2. Get Today's Range Up to Current Time

```python
# For incremental fetch (defects updated since last run)
start_utc, end_utc = get_today_by_current_time_utc_range('Asia/Shanghai')
# start_utc = 00:00:00 Shanghai converted to UTC
# end_utc = current time converted to UTC
```

#### 3. Convert Custom Time Range to UTC

```python
# For API calls that require UTC time range
from datetime import datetime

start = datetime(2026, 1, 15, 9, 0, 0)
end = datetime(2026, 1, 15, 17, 0, 0)

start_utc, end_utc = convert_time_range_to_utc(start, end, 'Asia/Shanghai')
```

#### 4. Validate Timezone Strings

```python
# Before using a timezone from user input
if is_valid_iana_timezone(user_timezone):
    start_utc, end_utc = get_today_utc_range(user_timezone)
else:
    raise ValueError(f"Invalid timezone: {user_timezone}")
```

#### 5. Prepare Datetime for Database

```python
# Ensure datetime is timezone-aware before DB insertion
record.created_at = prepare_datetime_for_db(some_naive_datetime)
```

## Function Reference

### Core Timezone Functions (from Jira utils - using `zoneinfo`)

| Function | Description |
|----------|-------------|
| `get_day_bounds_in_timezone(date, tz)` | Get start (00:00) and end (23:59:59) of a specific day |
| `get_today_bounds_in_timezone(tz)` | Get today's bounds in the specified timezone |
| `get_today_utc_range(tz)` | Get today's full day range converted to UTC |
| `convert_to_date_string(dt)` | Format datetime as YYYY-MM-DD |
| `is_valid_iana_timezone(tz)` | Validate if string is a valid IANA timezone |
| `normalize_datetime_for_comparison(dt, ref_aware)` | Normalize datetime for comparison |

### NEW: UTC Conversion for Services

| Function | Description |
|----------|-------------|
| `convert_time_range_to_utc(start, end, tz)` | Convert a time range from source timezone to UTC |

### Existing Functions (from shared utils - using `pytz`)

| Function | Description |
|----------|-------------|
| `get_today_by_current_time_utc_range(tz, offset)` | Get UTC range from start of today to current time |
| `get_today_date(tz)` | Get today's date in the specified timezone |
| `make_aware_if_naive(dt)` | Make datetime timezone-aware if naive |
| `safe_date_handling(func)` | Decorator for timezone-aware results |
| `prepare_datetime_for_db(dt)` | Prepare datetime for database insertion |

## Constants

| Constant | Value | Description |
|----------|-------|-------------|
| `DEFAULT_TIMEZONE` | `"Asia/Shanghai"` | Default timezone for date calculations |

## Understanding the Two "Today" Functions

Both functions return today's time range but with different end times:

| Function | End Time | Use Case |
|----------|----------|----------|
| `get_today_utc_range(tz)` | 23:59:59 | Full day queries (all activity today) |
| `get_today_by_current_time_utc_range(tz)` | Current time | Incremental fetch (since last run) |

## DST Handling

During Daylight Saving Time transitions:
- **Spring Forward**: The non-existent hour is skipped
- **Fall Back**: Ambiguous times use `fold=0` (prefer standard time)

This ensures consistent, predictable behavior across all timezone conversions.

## Migration from Jira Utils

If you were importing from `qm_app.services.jira_service.utils.timezone_utils`, update your imports:

```python
# Before (deprecated):
from qm_app.services.jira_service.utils.timezone_utils import (
    get_today_utc_range,
    convert_to_jql_date,
    is_valid_iana_timezone
)

# After (recommended):
from qm_app.utils.timezone_utils import (
    get_today_utc_range,
    convert_to_date_string,  # Renamed from convert_to_jql_date
    is_valid_iana_timezone
)
```

**Note**: `convert_to_jql_date` is still available as an alias for backward compatibility.

## Testing

### Run All Timezone Tests

```bash
source .venv/bin/activate
pytest qm_app/utils/tests/test_timezone_utils.py -v
```

### Run with Coverage

```bash
pytest qm_app/utils/tests/test_timezone_utils.py -v --cov=qm_app/utils/timezone_utils
```

### Debug Playground

For manual debugging, use the debug playground:

```bash
python -m qm_app.utils.tests.debug_timezone_utils_playground
```

## Dependencies

- Python 3.9+ (for `zoneinfo`)
- `pytz` (for backward compatibility with existing code)
- Django (for `timezone.make_aware`)

## Related Documentation

- [Timezone Utils Consolidation Plan](./TIMEZONE_UTILS_CONSOLIDATION_PLAN.md) - Design document
- [Jira Fetch Service Design](../../services/jira_service/docs/jira_activity_summary/01_JIRA_Fetch_Service_DESIGN.md)

## Error Handling

All new functions raise `ValueError` for invalid timezone strings:

```python
try:
    start_utc, end_utc = get_today_utc_range('Invalid/Timezone')
except ValueError as e:
    print(f"Error: {e}")  # "Invalid IANA timezone: Invalid/Timezone"
```

## Changelog

### Version 1.0 (2026-01-15)
- Initial consolidated module release
- Migrated functions from `qm_app.services.jira_service.utils.timezone_utils`
- Added `convert_time_range_to_utc` function for service integration
- Renamed `convert_to_jql_date` to `convert_to_date_string` (with backward compatible alias)
- Added comprehensive test coverage (46 tests)
- Created debug playground for manual testing
