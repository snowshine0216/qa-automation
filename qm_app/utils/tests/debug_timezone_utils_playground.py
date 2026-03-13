"""
Debug Playground for Timezone Utilities

This file allows manual debugging and stepping through timezone conversions.
Run with: python -m qm_app.utils.tests.debug_timezone_utils_playground

Usage:
    1. Set breakpoints in this file
    2. Run in debug mode from IDE
    3. Step through timezone conversions

Debug Scenarios:
    - Shanghai to UTC conversion
    - DST edge cases (spring forward, fall back)
    - Time range conversion validation
"""

import os
import sys
from datetime import datetime, date, time
from pathlib import Path

# Setup Django environment for standalone execution
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

from zoneinfo import ZoneInfo

from qm_app.utils.timezone_utils import (
    get_today_utc_range,
    get_today_by_current_time_utc_range,
    get_day_bounds_in_timezone,
    get_today_bounds_in_timezone,
    convert_time_range_to_utc,
    is_valid_iana_timezone,
    convert_to_date_string,
    DEFAULT_TIMEZONE,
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


def debug_convert_time_range():
    """Debug the convert_time_range_to_utc function."""
    print("\n" + "=" * 60)
    print("DEBUG: convert_time_range_to_utc")
    print("=" * 60)

    # Test with naive datetimes
    start_naive = datetime(2026, 1, 15, 0, 0, 0)
    end_naive = datetime(2026, 1, 15, 23, 59, 59)

    start_utc, end_utc = convert_time_range_to_utc(start_naive, end_naive, 'Asia/Shanghai')
    print(f"Input (naive): {start_naive} to {end_naive}")
    print(f"Source TZ: Asia/Shanghai (+08:00)")
    print(f"Output (UTC): {start_utc} to {end_utc}")

    # Verify the conversion
    expected_start_utc = datetime(2026, 1, 14, 16, 0, 0, tzinfo=ZoneInfo('UTC'))
    expected_end_utc = datetime(2026, 1, 15, 15, 59, 59, tzinfo=ZoneInfo('UTC'))
    print(f"\nExpected start: {expected_start_utc}")
    print(f"Expected end:   {expected_end_utc}")
    print(f"Match: start={start_utc == expected_start_utc}, end={end_utc == expected_end_utc}")


def debug_current_time_vs_full_day():
    """Debug the difference between the two 'today' functions."""
    print("\n" + "=" * 60)
    print("DEBUG: Comparing 'Today' Functions")
    print("=" * 60)

    tz = 'Asia/Shanghai'

    # Full day range (end = 23:59:59)
    full_start, full_end = get_today_utc_range(tz)
    print(f"\nget_today_utc_range('{tz}'):")
    print(f"  Start: {full_start}")
    print(f"  End:   {full_end} (end of day 23:59:59)")

    # Current time range (end = now)
    curr_start, curr_end = get_today_by_current_time_utc_range(tz)
    print(f"\nget_today_by_current_time_utc_range('{tz}'):")
    print(f"  Start: {curr_start}")
    print(f"  End:   {curr_end} (current time)")

    print(f"\nNote: Both functions have the same start, but different end times:")
    print(f"  - get_today_utc_range: end = 23:59:59 (full day query)")
    print(f"  - get_today_by_current_time_utc_range: end = current time (incremental fetch)")


def debug_dst_edge_case():
    """Debug DST transition edge cases."""
    print("\n" + "=" * 60)
    print("DEBUG: DST Edge Cases (America/New_York)")
    print("=" * 60)

    # March 8, 2026 - Spring forward
    spring_forward = date(2026, 3, 8)
    start, end = get_day_bounds_in_timezone(spring_forward, 'America/New_York')
    print(f"\nSpring Forward (March 8, 2026):")
    print(f"  Local start: {start}")
    print(f"  Local end:   {end}")

    # Convert to UTC
    start_utc, end_utc = convert_time_range_to_utc(
        datetime.combine(spring_forward, time.min),
        datetime.combine(spring_forward, time(23, 59, 59)),
        'America/New_York'
    )
    print(f"  UTC start: {start_utc}")
    print(f"  UTC end:   {end_utc}")

    # November 1, 2026 - Fall back
    fall_back = date(2026, 11, 1)
    start, end = get_day_bounds_in_timezone(fall_back, 'America/New_York')
    print(f"\nFall Back (Nov 1, 2026):")
    print(f"  Local start: {start}")
    print(f"  Local end:   {end}")

    start_utc, end_utc = convert_time_range_to_utc(
        datetime.combine(fall_back, time.min),
        datetime.combine(fall_back, time(23, 59, 59)),
        'America/New_York'
    )
    print(f"  UTC start: {start_utc}")
    print(f"  UTC end:   {end_utc}")


def debug_timezone_validation():
    """Debug IANA timezone validation."""
    print("\n" + "=" * 60)
    print("DEBUG: Timezone Validation")
    print("=" * 60)

    test_timezones = [
        ('Asia/Shanghai', True),
        ('America/New_York', True),
        ('UTC', True),
        ('Europe/London', True),
        ('Invalid/Timezone', False),
        ('GMT+8', False),
        ('', False),
    ]

    for tz, expected in test_timezones:
        result = is_valid_iana_timezone(tz)
        status = "✓" if result == expected else "✗"
        print(f"  {status} is_valid_iana_timezone('{tz}'): {result} (expected: {expected})")


def debug_date_string_conversion():
    """Debug date string conversion."""
    print("\n" + "=" * 60)
    print("DEBUG: Date String Conversion")
    print("=" * 60)

    test_dates = [
        datetime(2026, 1, 15, 10, 30, 0),
        datetime(2026, 3, 5, 0, 0, 0),
        datetime(2026, 12, 31, 23, 59, 59),
    ]

    for dt in test_dates:
        result = convert_to_date_string(dt)
        print(f"  {dt} -> '{result}'")


def main():
    """Run all debug scenarios."""
    print("")
    print("╔════════════════════════════════════════════════════════════╗")
    print("║          Timezone Utilities Debug Playground               ║")
    print("╚════════════════════════════════════════════════════════════╝")

    debug_shanghai_to_utc()
    debug_convert_time_range()
    debug_current_time_vs_full_day()
    debug_dst_edge_case()
    debug_timezone_validation()
    debug_date_string_conversion()

    print("\n" + "=" * 60)
    print("DEBUG: All scenarios completed!")
    print("=" * 60)

    print(f"\nDefault timezone: {DEFAULT_TIMEZONE}")
    print("Set breakpoints in any function above for detailed debugging.")


if __name__ == "__main__":
    main()
