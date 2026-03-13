"""Date manipulation utilities for RCA workflows."""

from datetime import datetime, timedelta
from typing import Optional, Tuple

from qm_app.utils.timezone_utils import DEFAULT_TIMEZONE, convert_time_range_to_utc


def calculate_date_range(
    start_offset_days: int,
    end_offset_days: int,
    base_date: Optional[datetime] = None,
    timezone_str: str = DEFAULT_TIMEZONE,
) -> Tuple[datetime, datetime]:
    """
    Calculate resolved date range from offsets as timezone-aware UTC datetimes.

    Uses convert_time_range_to_utc to ensure correct timezone handling.

    Args:
        start_offset_days: Days to offset from base_date (negative = past)
        end_offset_days: Days to offset from base_date (0 = today)
        base_date: Reference date (defaults to now)
        timezone_str: Source timezone (default: "Asia/Shanghai")

    Returns:
        Tuple of (start_utc, end_utc) as timezone-aware datetimes

    Example:
        >>> start, end = calculate_date_range(-1, 0, timezone_str="Asia/Shanghai")
        >>> # Validates against convert_time_range_to_utc logic
    """
    base = base_date or datetime.now()

    # Calculate target dates
    start_date = base + timedelta(days=start_offset_days)
    end_date = base + timedelta(days=end_offset_days)

    # Construct bounds (Start of day to End of day) locally
    # Note: We rely on convert_time_range_to_utc to handle timezone localization
    start_dt = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
    end_dt = end_date.replace(hour=23, minute=59, second=59, microsecond=999999)

    return convert_time_range_to_utc(start_dt, end_dt, timezone_str)
