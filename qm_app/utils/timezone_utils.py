"""
Consolidated Timezone Utilities for Quality Tool Suite

This module provides timezone-aware date/time operations for the entire application.
It consolidates functions from both shared utils and Jira service utils.

Functions:
- Core timezone functions (from Jira utils, using zoneinfo):
  - get_day_bounds_in_timezone: Get start/end of day in a specific timezone
  - get_today_bounds_in_timezone: Get today's bounds in a specific timezone
  - get_today_utc_range: Get today's full day range converted to UTC
  - convert_to_date_string: Format datetime as YYYY-MM-DD (formerly convert_to_jql_date)
  - is_valid_iana_timezone: Validate IANA timezone strings
  - normalize_datetime_for_comparison: Normalize datetime for comparison

- NEW: Time Range UTC Conversion for Services:
  - convert_time_range_to_utc: Convert a time range from source timezone to UTC

- Existing functions (from shared utils, using pytz for backward compatibility):
  - get_today_by_current_time_utc_range: Get UTC range from start of today to current time
  - get_today_date: Get today's date in a specific timezone
  - make_aware_if_naive: Make datetime timezone aware
  - safe_date_handling: Decorator for timezone-aware results
  - prepare_datetime_for_db: Prepare datetime for database insertion

Usage:
    from qm_app.utils.timezone_utils import (
        get_today_utc_range,
        get_today_by_current_time_utc_range,
        convert_time_range_to_utc,
        is_valid_iana_timezone,
        DEFAULT_TIMEZONE
    )

    # Get today's full day range in UTC (end = 23:59:59)
    start_utc, end_utc = get_today_utc_range('Asia/Shanghai')

    # Get today's range up to current time (end = now)
    start_utc, current_utc = get_today_by_current_time_utc_range('Asia/Shanghai')

    # Convert a custom time range to UTC
    start_utc, end_utc = convert_time_range_to_utc(start, end, 'Asia/Shanghai')
"""

from datetime import datetime, date, time, timedelta
from typing import Tuple, Optional, Callable
from zoneinfo import ZoneInfo

from django.utils import timezone
import pytz


# Constants
DEFAULT_TIMEZONE = "Asia/Shanghai"


# =============================================================================
# Core Timezone Functions (NEWLY MIGRATED from Jira utils - using zoneinfo)
# =============================================================================


def get_day_bounds_in_timezone(
    target_date: date,
    timezone_str: str
) -> Tuple[datetime, datetime]:
    """
    Get start and end of day in the specified timezone.

    Args:
        target_date: The date to get bounds for
        timezone_str: IANA timezone string (e.g., 'Asia/Shanghai')

    Returns:
        Tuple of (start_of_day, end_of_day) with timezone info

    Raises:
        ValueError: If timezone_str is not a valid IANA timezone

    Example:
        >>> start, end = get_day_bounds_in_timezone(date(2026, 1, 15), 'Asia/Shanghai')
        >>> print(start)  # 2026-01-15T00:00:00+08:00
        >>> print(end)    # 2026-01-15T23:59:59+08:00
    """
    if not is_valid_iana_timezone(timezone_str):
        raise ValueError(f"Invalid IANA timezone: {timezone_str}")

    tz = ZoneInfo(timezone_str)
    # Use fold=0 for DST ambiguity (prefer standard time)
    start_of_day = datetime.combine(target_date, time.min, tzinfo=tz).replace(fold=0)
    end_of_day = datetime.combine(target_date, time(23, 59, 59), tzinfo=tz).replace(fold=0)
    return start_of_day, end_of_day


def get_today_bounds_in_timezone(
    timezone_str: str
) -> Tuple[datetime, datetime]:
    """
    Get start and end of today in the specified timezone.

    Args:
        timezone_str: IANA timezone string

    Returns:
        Tuple of (start_of_today, end_of_today) with timezone info

    Raises:
        ValueError: If timezone_str is not a valid IANA timezone
    """
    if not is_valid_iana_timezone(timezone_str):
        raise ValueError(f"Invalid IANA timezone: {timezone_str}")

    tz = ZoneInfo(timezone_str)
    today = datetime.now(tz).date()
    return get_day_bounds_in_timezone(today, timezone_str)


def get_today_utc_range(timezone_str: str) -> Tuple[datetime, datetime]:
    """
    Get today's start and end times in UTC.

    This function determines "today" based on the specified timezone,
    then converts those bounds (00:00:00 to 23:59:59) to UTC for consistent
    server-side processing.

    Use Case: Full day queries (all activity today)

    Note: This is DIFFERENT from get_today_by_current_time_utc_range which
    returns (start_of_day_utc, current_time_utc).

    Args:
        timezone_str: IANA timezone string (e.g., 'Asia/Shanghai')

    Returns:
        Tuple of (start_of_today_utc, end_of_today_utc) with UTC timezone info

    Raises:
        ValueError: If timezone_str is not a valid IANA timezone

    Example:
        >>> start_utc, end_utc = get_today_utc_range('Asia/Shanghai')
        >>> # Returns UTC datetimes representing start/end of today in Shanghai
    """
    if not is_valid_iana_timezone(timezone_str):
        raise ValueError(f"Invalid IANA timezone: {timezone_str}")

    start, end = get_today_bounds_in_timezone(timezone_str)
    # Convert to UTC
    utc_tz = ZoneInfo('UTC')
    start_utc = start.astimezone(utc_tz)
    end_utc = end.astimezone(utc_tz)
    return start_utc, end_utc


def convert_to_date_string(dt: datetime) -> str:
    """
    Convert datetime to date format string (YYYY-MM-DD).

    Previously named convert_to_jql_date (for Jira JQL queries).
    This function strips time and timezone info, returning only the date.

    Args:
        dt: Datetime to convert

    Returns:
        Date string in YYYY-MM-DD format

    Example:
        >>> dt = datetime(2026, 1, 15, 10, 30, 0)
        >>> convert_to_date_string(dt)  # "2026-01-15"
    """
    return dt.strftime("%Y-%m-%d")


def is_valid_iana_timezone(timezone_str: str) -> bool:
    """
    Validate if a string is a valid IANA timezone.

    Args:
        timezone_str: Timezone string to validate

    Returns:
        True if valid IANA timezone, False otherwise
    """
    if not timezone_str:
        return False
    try:
        ZoneInfo(timezone_str)
        return True
    except (KeyError, ValueError):
        return False


def normalize_datetime_for_comparison(
    dt: datetime,
    reference_tz_aware: bool
) -> datetime:
    """
    Normalize a datetime for comparison with another datetime.

    Ensures both datetimes have compatible timezone info.

    Args:
        dt: Datetime to normalize
        reference_tz_aware: Whether the reference datetime is timezone-aware

    Returns:
        Normalized datetime
    """
    if reference_tz_aware and not dt.tzinfo:
        # Reference is aware but dt is naive - assume UTC
        return dt.replace(tzinfo=ZoneInfo('UTC'))
    elif not reference_tz_aware and dt.tzinfo:
        # Reference is naive but dt is aware - strip timezone
        return dt.replace(tzinfo=None)
    return dt


# =============================================================================
# NEW: Time Range UTC Conversion for Services
# =============================================================================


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


# =============================================================================
# Existing Functions (PRESERVED from shared utils - using pytz for compatibility)
# =============================================================================


def get_today_by_current_time_utc_range(
    timezone_str: str = DEFAULT_TIMEZONE,
    offset: int = 0
) -> Tuple[datetime, datetime]:
    """
    Get UTC range from start of today to current time (minus offset hours).

    This function is useful for filtering database records by date in a specific
    timezone while storing timestamps in UTC.

    Use Case: Incremental fetch (defects updated since last run)

    Note: This is DIFFERENT from get_today_utc_range which returns
    (start_of_day_utc, end_of_day_utc) where end = 23:59:59.

    Args:
        timezone_str: Timezone string (default: "Asia/Shanghai")
        offset: Offset in hours from the current time (default: 0)

    Returns:
        Tuple of (start_utc, end_utc) where:
        - start_utc: Start of today (00:00:00) in the timezone, converted to UTC
        - end_utc: Current time minus offset hours, converted to UTC

    Example:
        For Jan 10, 2026 12:00 in Asia/Shanghai (+08:00):
        - start_utc = 2026-01-09T16:00:00Z (Jan 10 00:00 Shanghai)
        - end_utc = 2026-01-10T04:00:00Z (Jan 10 12:00 Shanghai = current time)
    """
    tz = pytz.timezone(timezone_str)
    now_local = datetime.now(tz)
    today_local = now_local.date()

    # Get start of day (00:00:00) in local timezone
    start_of_day = tz.localize(datetime.combine(today_local, time.min))
    # Get current time in local timezone minus offset
    offset_of_day = now_local + timedelta(hours=-offset)

    # Convert to UTC
    return start_of_day.astimezone(pytz.UTC), offset_of_day.astimezone(pytz.UTC)


def get_today_date(timezone_str: str = DEFAULT_TIMEZONE) -> date:
    """
    Get today's date in the specified timezone.

    Args:
        timezone_str: Timezone string (default: "Asia/Shanghai")

    Returns:
        date object for today in the specified timezone
    """
    tz = pytz.timezone(timezone_str)
    return datetime.now(tz).date()


def make_aware_if_naive(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Makes a datetime timezone aware if it's naive.

    Uses Django's timezone utilities and the current timezone setting.

    Args:
        dt: Optional datetime to make aware

    Returns:
        Timezone-aware datetime, or None if input is None
    """
    if dt is None:
        return None

    if timezone.is_aware(dt):
        return dt

    return timezone.make_aware(dt)


def safe_date_handling(func: Callable) -> Callable:
    """
    Decorator to make datetime objects timezone aware.

    Wraps a function to ensure any returned datetime is timezone-aware.

    Args:
        func: Function to wrap

    Returns:
        Wrapped function that returns timezone-aware datetimes
    """
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)

        # If the result is a datetime, make it timezone aware
        if hasattr(result, 'tzinfo'):
            return make_aware_if_naive(result)

        return result

    return wrapper


def prepare_datetime_for_db(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Prepares a datetime object for database insertion by ensuring it's timezone-aware.

    Use this function when manually creating or importing data.

    This is an alias for make_aware_if_naive for backward compatibility.

    Example:
        # Instead of:
        # record.end_time = some_naive_datetime

        # Do this:
        record.end_time = prepare_datetime_for_db(some_naive_datetime)
    """
    return make_aware_if_naive(dt)


# Backward compatibility alias
convert_to_jql_date = convert_to_date_string
