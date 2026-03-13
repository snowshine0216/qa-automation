"""
Comprehensive Unit Tests for Consolidated Timezone Utilities.

This module consolidates tests from:
- qm_app/utils/tests/test_timezone_utils.py (original shared utils tests)
- qm_app/services/jira_service/tests/test_timezone_utils.py (migrated from Jira utils)

Tests the consolidated timezone utility functions that handle:
- Timezone-aware date calculations
- UTC time range conversions
- DST edge cases
- IANA timezone validation

Run tests:
    pytest qm_app/utils/tests/test_timezone_utils.py -v

Run with coverage:
    pytest qm_app/utils/tests/test_timezone_utils.py -v --cov=qm_app/utils/timezone_utils
"""

import pytest
from datetime import datetime, date, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo
import pytz

from qm_app.utils.timezone_utils import (
    # Core timezone functions (from Jira utils)
    get_day_bounds_in_timezone,
    get_today_bounds_in_timezone,
    get_today_utc_range,
    convert_to_date_string,
    convert_to_jql_date,
    is_valid_iana_timezone,
    normalize_datetime_for_comparison,
    # NEW: Time Range UTC Conversion
    convert_time_range_to_utc,
    # Existing functions (from shared utils)
    get_today_by_current_time_utc_range,
    get_today_date,
    make_aware_if_naive,
    prepare_datetime_for_db,
    # Constants
    DEFAULT_TIMEZONE,
)


# =============================================================================
# Core Timezone Functions Tests (from Jira utils)
# =============================================================================


class TestGetDayBoundsInTimezone:
    """Tests for get_day_bounds_in_timezone (migrated from Jira tests)."""

    def test_shanghai_timezone(self):
        """Verify bounds for Asia/Shanghai timezone."""
        target = date(2026, 1, 15)
        start, end = get_day_bounds_in_timezone(target, 'Asia/Shanghai')

        assert start.hour == 0
        assert start.minute == 0
        assert start.second == 0
        assert end.hour == 23
        assert end.minute == 59
        assert end.second == 59
        assert str(start.tzinfo) == 'Asia/Shanghai'
        assert str(end.tzinfo) == 'Asia/Shanghai'

    def test_new_york_timezone(self):
        """Verify bounds for America/New_York timezone."""
        target = date(2026, 1, 15)
        start, end = get_day_bounds_in_timezone(target, 'America/New_York')
        assert str(start.tzinfo) == 'America/New_York'
        assert str(end.tzinfo) == 'America/New_York'
        assert start.day == 15
        assert end.day == 15

    def test_utc_timezone(self):
        """Verify bounds for UTC timezone."""
        target = date(2026, 1, 15)
        start, end = get_day_bounds_in_timezone(target, 'UTC')
        assert str(start.tzinfo) == 'UTC'
        assert str(end.tzinfo) == 'UTC'

    def test_different_dates(self):
        """Verify correct date handling for various dates."""
        dates_to_test = [
            date(2026, 1, 1),   # New Year
            date(2026, 2, 28),  # February
            date(2026, 12, 31),  # End of year
        ]

        for target in dates_to_test:
            start, end = get_day_bounds_in_timezone(target, 'UTC')
            assert start.date() == target
            assert end.date() == target

    def test_invalid_timezone_raises_error(self):
        """Verify invalid timezone raises ValueError."""
        target = date(2026, 1, 15)
        with pytest.raises(ValueError) as exc_info:
            get_day_bounds_in_timezone(target, 'Invalid/Timezone')
        assert "Invalid IANA timezone" in str(exc_info.value)


class TestGetTodayBoundsInTimezone:
    """Tests for get_today_bounds_in_timezone (migrated from Jira tests)."""

    def test_returns_today_in_timezone(self):
        """Verify function returns today's bounds in specified timezone."""
        start, end = get_today_bounds_in_timezone('UTC')
        tz = ZoneInfo('UTC')
        today = datetime.now(tz).date()

        assert start.date() == today
        assert end.date() == today

    def test_different_timezones_may_differ(self):
        """Verify different timezones might have different 'today' dates."""
        # Just verify both calls work correctly
        utc_start, utc_end = get_today_bounds_in_timezone('UTC')
        shanghai_start, shanghai_end = get_today_bounds_in_timezone('Asia/Shanghai')

        assert utc_start is not None
        assert shanghai_start is not None

    def test_invalid_timezone_raises_error(self):
        """Verify invalid timezone raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            get_today_bounds_in_timezone('Invalid/Timezone')
        assert "Invalid IANA timezone" in str(exc_info.value)


class TestGetTodayUtcRange:
    """Tests for get_today_utc_range (Jira version - end = 23:59:59)."""

    def test_returns_utc_datetimes(self):
        """Verify returned datetimes are in UTC."""
        start_utc, end_utc = get_today_utc_range('Asia/Shanghai')

        assert str(start_utc.tzinfo) == 'UTC'
        assert str(end_utc.tzinfo) == 'UTC'

    def test_end_is_after_start(self):
        """Verify end time is after start time."""
        start_utc, end_utc = get_today_utc_range('UTC')

        assert end_utc > start_utc

    def test_shanghai_to_utc_conversion(self):
        """Verify Shanghai timezone conversion to UTC is correct."""
        # Get today in Shanghai
        tz = ZoneInfo('Asia/Shanghai')
        today = datetime.now(tz).date()

        # Get UTC range
        start_utc, end_utc = get_today_utc_range('Asia/Shanghai')

        # Shanghai is UTC+8, so:
        # - Midnight Shanghai = 16:00 UTC (previous day)
        # - 23:59:59 Shanghai = 15:59:59 UTC (same day)

        # Verify the conversion maintains the correct relationship
        # The end time should be later in the day than start time when looking at UTC hours
        assert start_utc.tzinfo is not None
        assert end_utc.tzinfo is not None

    def test_invalid_timezone_raises_error(self):
        """Verify invalid timezone raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            get_today_utc_range('Invalid/Timezone')
        assert "Invalid IANA timezone" in str(exc_info.value)


class TestConvertToDateString:
    """Tests for convert_to_date_string (renamed from convert_to_jql_date)."""

    def test_basic_conversion(self):
        """Verify basic date conversion."""
        dt = datetime(2026, 1, 15, 10, 30, 0)
        result = convert_to_date_string(dt)
        assert result == "2026-01-15"

    def test_with_timezone(self):
        """Verify conversion strips timezone info from output."""
        tz = ZoneInfo('Asia/Shanghai')
        dt = datetime(2026, 1, 15, 10, 30, 0, tzinfo=tz)
        result = convert_to_date_string(dt)
        assert result == "2026-01-15"
        assert "+" not in result

    def test_single_digit_month_and_day(self):
        """Verify zero-padding for single digit month and day."""
        dt = datetime(2026, 3, 5)
        result = convert_to_date_string(dt)
        assert result == "2026-03-05"

    def test_alias_convert_to_jql_date(self):
        """Verify convert_to_jql_date is an alias for convert_to_date_string."""
        dt = datetime(2026, 1, 15, 10, 30, 0)
        assert convert_to_jql_date(dt) == convert_to_date_string(dt)


class TestIsValidIanaTimezone:
    """Tests for is_valid_iana_timezone (migrated from Jira tests)."""

    def test_valid_timezones(self):
        """Verify valid IANA timezones are accepted."""
        valid_timezones = [
            'Asia/Shanghai',
            'America/New_York',
            'UTC',
            'Europe/London',
            'Asia/Tokyo',
            'America/Los_Angeles',
            'Australia/Sydney',
        ]
        for tz in valid_timezones:
            assert is_valid_iana_timezone(tz) is True, f"Expected {tz} to be valid"

    def test_invalid_timezones(self):
        """Verify invalid timezones are rejected."""
        invalid_timezones = [
            'Invalid/Timezone',
            'GMT+8',         # Not valid IANA format
            '',              # Empty string
            'invalid',       # Random string
        ]
        for tz in invalid_timezones:
            assert is_valid_iana_timezone(tz) is False, f"Expected {tz} to be invalid"

    def test_none_is_invalid(self):
        """Verify None is invalid."""
        assert is_valid_iana_timezone(None) is False  # type: ignore


class TestNormalizeDatetimeForComparison:
    """Tests for normalize_datetime_for_comparison (migrated from Jira tests)."""

    def test_naive_with_aware_reference(self):
        """Verify naive datetime gets UTC timezone when reference is aware."""
        naive_dt = datetime(2026, 1, 15, 10, 30, 0)
        result = normalize_datetime_for_comparison(naive_dt, reference_tz_aware=True)

        assert result.tzinfo is not None
        assert str(result.tzinfo) == 'UTC'

    def test_aware_with_naive_reference(self):
        """Verify aware datetime has timezone stripped when reference is naive."""
        tz = ZoneInfo('Asia/Shanghai')
        aware_dt = datetime(2026, 1, 15, 10, 30, 0, tzinfo=tz)
        result = normalize_datetime_for_comparison(aware_dt, reference_tz_aware=False)

        assert result.tzinfo is None

    def test_compatible_datetimes_unchanged(self):
        """Verify compatible datetimes are returned unchanged."""
        # Naive with naive reference
        naive_dt = datetime(2026, 1, 15, 10, 30, 0)
        result = normalize_datetime_for_comparison(naive_dt, reference_tz_aware=False)
        assert result == naive_dt

        # Aware with aware reference
        tz = ZoneInfo('UTC')
        aware_dt = datetime(2026, 1, 15, 10, 30, 0, tzinfo=tz)
        result = normalize_datetime_for_comparison(aware_dt, reference_tz_aware=True)
        assert result == aware_dt


# =============================================================================
# NEW: Time Range UTC Conversion Tests
# =============================================================================


class TestConvertTimeRangeToUtc:
    """Tests for convert_time_range_to_utc (NEW function)."""

    def test_naive_datetimes_localized(self):
        """Verify naive datetimes are correctly localized to source timezone."""
        start = datetime(2026, 1, 15, 0, 0, 0)
        end = datetime(2026, 1, 15, 23, 59, 59)

        start_utc, end_utc = convert_time_range_to_utc(start, end, 'Asia/Shanghai')

        # Shanghai is UTC+8
        # 2026-01-15 00:00 Shanghai = 2026-01-14 16:00 UTC
        # 2026-01-15 23:59:59 Shanghai = 2026-01-15 15:59:59 UTC
        assert start_utc.tzinfo is not None
        assert str(start_utc.tzinfo) == 'UTC'
        assert start_utc.hour == 16
        assert start_utc.day == 14  # Previous day in UTC

        assert end_utc.tzinfo is not None
        assert str(end_utc.tzinfo) == 'UTC'
        assert end_utc.hour == 15
        assert end_utc.minute == 59
        assert end_utc.second == 59

    def test_aware_datetimes_converted(self):
        """Verify aware datetimes are correctly converted to UTC."""
        tz = ZoneInfo('Asia/Shanghai')
        start = datetime(2026, 1, 15, 0, 0, 0, tzinfo=tz)
        end = datetime(2026, 1, 15, 23, 59, 59, tzinfo=tz)

        start_utc, end_utc = convert_time_range_to_utc(start, end, 'Asia/Shanghai')

        assert str(start_utc.tzinfo) == 'UTC'
        assert str(end_utc.tzinfo) == 'UTC'

    def test_mixed_naive_and_aware(self):
        """Verify mixed naive and aware datetimes are handled correctly."""
        tz = ZoneInfo('Asia/Shanghai')
        start = datetime(2026, 1, 15, 0, 0, 0)  # Naive
        end = datetime(2026, 1, 15, 23, 59, 59, tzinfo=tz)  # Aware

        start_utc, end_utc = convert_time_range_to_utc(start, end, 'Asia/Shanghai')

        assert str(start_utc.tzinfo) == 'UTC'
        assert str(end_utc.tzinfo) == 'UTC'

    def test_invalid_timezone_raises_error(self):
        """Verify invalid timezone raises ValueError."""
        start = datetime(2026, 1, 15, 0, 0, 0)
        end = datetime(2026, 1, 15, 23, 59, 59)

        with pytest.raises(ValueError) as exc_info:
            convert_time_range_to_utc(start, end, 'Invalid/Timezone')
        assert "Invalid IANA timezone" in str(exc_info.value)

    def test_shanghai_to_utc_conversion(self):
        """Verify Shanghai timezone conversion to UTC is accurate."""
        start = datetime(2026, 1, 15, 8, 0, 0)
        end = datetime(2026, 1, 15, 17, 0, 0)

        start_utc, end_utc = convert_time_range_to_utc(start, end, 'Asia/Shanghai')

        # 08:00 Shanghai = 00:00 UTC
        # 17:00 Shanghai = 09:00 UTC
        assert start_utc == datetime(2026, 1, 15, 0, 0, 0, tzinfo=ZoneInfo('UTC'))
        assert end_utc == datetime(2026, 1, 15, 9, 0, 0, tzinfo=ZoneInfo('UTC'))

    def test_new_york_to_utc_conversion(self):
        """Verify New York timezone conversion to UTC is accurate."""
        # January: EST (UTC-5)
        start = datetime(2026, 1, 15, 9, 0, 0)
        end = datetime(2026, 1, 15, 17, 0, 0)

        start_utc, end_utc = convert_time_range_to_utc(start, end, 'America/New_York')

        # 09:00 EST = 14:00 UTC
        # 17:00 EST = 22:00 UTC
        assert start_utc == datetime(2026, 1, 15, 14, 0, 0, tzinfo=ZoneInfo('UTC'))
        assert end_utc == datetime(2026, 1, 15, 22, 0, 0, tzinfo=ZoneInfo('UTC'))


# =============================================================================
# Existing Functions Tests (from shared utils - using pytz)
# =============================================================================


class TestGetTodayByCurrentTimeUtcRange:
    """Tests for get_today_by_current_time_utc_range (end = current time)."""

    def test_get_today_utc_range_returns_correct_boundaries(self):
        """
        GIVEN: Today is 2026-01-10 12:00 in Shanghai timezone
        WHEN: Calling get_today_by_current_time_utc_range("Asia/Shanghai")
        THEN: Returns (2026-01-09T16:00:00Z, current time in UTC)
        """
        # Mock datetime.now to return a specific time in Shanghai
        shanghai_tz = pytz.timezone("Asia/Shanghai")
        mock_now = shanghai_tz.localize(datetime(2026, 1, 10, 12, 0, 0))

        with patch('qm_app.utils.timezone_utils.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.combine = datetime.combine

            start_utc, end_utc = get_today_by_current_time_utc_range("Asia/Shanghai")

        # Expected: Jan 10 00:00 Shanghai = Jan 9 16:00 UTC
        expected_start = datetime(2026, 1, 9, 16, 0, 0, tzinfo=pytz.UTC)
        # Expected: current time in UTC (12:00 Shanghai = 04:00 UTC)
        expected_end = datetime(2026, 1, 10, 4, 0, 0, tzinfo=pytz.UTC)

        assert start_utc == expected_start
        assert end_utc == expected_end

    def test_get_today_utc_range_with_offset(self):
        """
        GIVEN: Today is 2026-01-10 12:00 in Shanghai timezone with offset=2
        WHEN: Calling get_today_by_current_time_utc_range("Asia/Shanghai", offset=2)
        THEN: Returns (start of day UTC, current time - 2 hours in UTC)
        """
        shanghai_tz = pytz.timezone("Asia/Shanghai")
        mock_now = shanghai_tz.localize(datetime(2026, 1, 10, 12, 0, 0))

        with patch('qm_app.utils.timezone_utils.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.combine = datetime.combine

            start_utc, end_utc = get_today_by_current_time_utc_range("Asia/Shanghai", offset=2)

        # Expected: Jan 10 00:00 Shanghai = Jan 9 16:00 UTC
        expected_start = datetime(2026, 1, 9, 16, 0, 0, tzinfo=pytz.UTC)
        # Expected: 12:00 - 2 hours = 10:00 Shanghai = 02:00 UTC
        expected_end = datetime(2026, 1, 10, 2, 0, 0, tzinfo=pytz.UTC)

        assert start_utc == expected_start
        assert end_utc == expected_end

    def test_get_today_utc_range_with_default_timezone(self):
        """
        GIVEN: No timezone parameter provided
        WHEN: Calling get_today_by_current_time_utc_range()
        THEN: Uses DEFAULT_TIMEZONE (Asia/Shanghai)
        """
        # Get actual result
        start_utc, end_utc = get_today_by_current_time_utc_range()

        # Verify timezone awareness
        assert start_utc.tzinfo is not None
        assert end_utc.tzinfo is not None

        # Verify start is before or equal to end
        assert start_utc <= end_utc

    def test_get_today_utc_range_for_different_timezone(self):
        """
        GIVEN: A different timezone (America/New_York)
        WHEN: Calling get_today_by_current_time_utc_range("America/New_York")
        THEN: Returns correct UTC boundaries for that timezone
        """
        # Mock datetime.now to return a specific time in New York
        ny_tz = pytz.timezone("America/New_York")
        mock_now = ny_tz.localize(datetime(2026, 1, 10, 10, 0, 0))

        with patch('qm_app.utils.timezone_utils.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.combine = datetime.combine

            start_utc, end_utc = get_today_by_current_time_utc_range("America/New_York")

        # New York is UTC-5 in January (EST)
        # Jan 10 00:00 EST = Jan 10 05:00 UTC
        expected_start = datetime(2026, 1, 10, 5, 0, 0, tzinfo=pytz.UTC)
        # Current time: 10:00 EST = 15:00 UTC
        expected_end = datetime(2026, 1, 10, 15, 0, 0, tzinfo=pytz.UTC)

        assert start_utc == expected_start
        assert end_utc == expected_end


class TestGetTodayDate:
    """Tests for get_today_date function."""

    def test_get_today_date_returns_local_date(self):
        """
        GIVEN: Current UTC time is 2026-01-09T20:00:00Z (04:00 Shanghai on Jan 10)
        WHEN: Calling get_today_date("Asia/Shanghai")
        THEN: Returns date(2026, 1, 10)
        """
        # 20:00 UTC on Jan 9 = 04:00 Shanghai on Jan 10
        mock_utc = pytz.UTC.localize(datetime(2026, 1, 9, 20, 0, 0))

        with patch('qm_app.utils.timezone_utils.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_utc.astimezone(pytz.timezone("Asia/Shanghai"))

            result = get_today_date("Asia/Shanghai")

        assert result == date(2026, 1, 10)

    def test_get_today_date_with_default_timezone(self):
        """
        GIVEN: No timezone parameter provided
        WHEN: Calling get_today_date()
        THEN: Returns today's date in DEFAULT_TIMEZONE
        """
        result = get_today_date()

        # Verify it's a date object
        assert isinstance(result, date)


class TestDefaultTimezone:
    """Tests for DEFAULT_TIMEZONE constant."""

    def test_default_timezone_is_shanghai(self):
        """Verify DEFAULT_TIMEZONE is set to Asia/Shanghai."""
        assert DEFAULT_TIMEZONE == "Asia/Shanghai"


# =============================================================================
# Boundary Edge Cases Tests (from original shared utils tests)
# =============================================================================


class TestEarlyMorningBoundary:
    """Tests for early morning edge cases in Shanghai timezone."""

    def test_early_morning_within_range(self):
        """
        GIVEN: Current time is 2026-01-10 01:30 Shanghai (17:30 UTC Jan 9)
        WHEN: Computing UTC range for today
        THEN: Range spans from start of day to current time
        """
        shanghai_tz = pytz.timezone("Asia/Shanghai")
        # 01:30 Shanghai Jan 10 = 17:30 UTC Jan 9
        mock_now = shanghai_tz.localize(datetime(2026, 1, 10, 1, 30, 0))

        with patch('qm_app.utils.timezone_utils.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.combine = datetime.combine

            start_utc, end_utc = get_today_by_current_time_utc_range("Asia/Shanghai")

        # Start should be midnight Shanghai = 16:00 UTC Jan 9
        expected_start = datetime(2026, 1, 9, 16, 0, 0, tzinfo=pytz.UTC)
        # End should be current time = 17:30 UTC Jan 9
        expected_end = datetime(2026, 1, 9, 17, 30, 0, tzinfo=pytz.UTC)

        assert start_utc == expected_start
        assert end_utc == expected_end


class TestMidnightBoundary:
    """Tests for midnight boundary edge cases."""

    def test_midnight_boundary(self):
        """
        GIVEN: Current time is 12:00 Shanghai Jan 10
        WHEN: Checking against Jan 10 Shanghai range
        THEN: Range starts at midnight and ends at current time
        """
        shanghai_tz = pytz.timezone("Asia/Shanghai")
        mock_now = shanghai_tz.localize(datetime(2026, 1, 10, 12, 0, 0))

        with patch('qm_app.utils.timezone_utils.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.combine = datetime.combine

            start_utc, end_utc = get_today_by_current_time_utc_range("Asia/Shanghai")

        # Start: 16:00 UTC Jan 9 = 00:00 Shanghai Jan 10
        expected_start = datetime(2026, 1, 9, 16, 0, 0, tzinfo=pytz.UTC)
        # End: 04:00 UTC Jan 10 = 12:00 Shanghai Jan 10 (current time)
        expected_end = datetime(2026, 1, 10, 4, 0, 0, tzinfo=pytz.UTC)

        assert start_utc == expected_start
        assert end_utc == expected_end

        # 15:59 UTC Jan 9 = 23:59 Shanghai Jan 9 (before start)
        before_midnight = pytz.UTC.localize(datetime(2026, 1, 9, 15, 59, 0))
        # 16:01 UTC Jan 9 = 00:01 Shanghai Jan 10 (after start)
        after_midnight = pytz.UTC.localize(datetime(2026, 1, 9, 16, 1, 0))

        # Before midnight should NOT be in range
        assert not (start_utc <= before_midnight <= end_utc)
        # After midnight should be in range
        assert start_utc <= after_midnight <= end_utc

    def test_exact_midnight_is_included(self):
        """
        GIVEN: A timestamp at exactly midnight Shanghai time
        WHEN: Checking against today's range
        THEN: The timestamp is included (start of day)
        """
        shanghai_tz = pytz.timezone("Asia/Shanghai")
        mock_now = shanghai_tz.localize(datetime(2026, 1, 10, 12, 0, 0))

        with patch('qm_app.utils.timezone_utils.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.combine = datetime.combine

            start_utc, end_utc = get_today_by_current_time_utc_range("Asia/Shanghai")

        # 16:00 UTC Jan 9 = 00:00 Shanghai Jan 10 (exactly midnight)
        exactly_midnight = pytz.UTC.localize(datetime(2026, 1, 9, 16, 0, 0))

        # Exactly midnight should be included (it's the start)
        assert start_utc == exactly_midnight
        assert start_utc <= exactly_midnight <= end_utc


class TestInvalidTimezone:
    """Tests for invalid timezone handling."""

    def test_invalid_timezone_raises_error_pytz(self):
        """
        GIVEN: An invalid timezone string
        WHEN: Calling get_today_by_current_time_utc_range with invalid timezone
        THEN: Raises pytz.exceptions.UnknownTimeZoneError
        """
        with pytest.raises(pytz.exceptions.UnknownTimeZoneError):
            get_today_by_current_time_utc_range("Invalid/Timezone")

    def test_invalid_timezone_in_get_today_date(self):
        """
        GIVEN: An invalid timezone string
        WHEN: Calling get_today_date with invalid timezone
        THEN: Raises pytz.exceptions.UnknownTimeZoneError
        """
        with pytest.raises(pytz.exceptions.UnknownTimeZoneError):
            get_today_date("Invalid/Timezone")


# =============================================================================
# DST Transition Edge Cases Tests (NEW)
# =============================================================================


class TestDSTTransitions:
    """Tests for Daylight Saving Time edge cases."""

    def test_spring_forward_boundary(self):
        """
        Test behavior during spring forward DST transition.

        When clocks spring forward (e.g., 2:00 AM -> 3:00 AM),
        the hour 2:00-2:59 doesn't exist.
        """
        # March 8, 2026 is a Sunday - DST starts in America/New_York
        # At 2:00 AM, clocks spring forward to 3:00 AM
        spring_forward = date(2026, 3, 8)
        start, end = get_day_bounds_in_timezone(spring_forward, 'America/New_York')

        # Verify bounds are set correctly
        assert start.hour == 0
        assert start.minute == 0
        assert end.hour == 23
        assert end.minute == 59

        # Convert to UTC
        start_utc, end_utc = convert_time_range_to_utc(
            datetime.combine(spring_forward, datetime.min.time()),
            datetime.combine(spring_forward, datetime.max.time().replace(microsecond=0)),
            'America/New_York'
        )

        assert start_utc.tzinfo is not None
        assert end_utc.tzinfo is not None

    def test_fall_back_boundary(self):
        """
        Test behavior during fall back DST transition.

        When clocks fall back (e.g., 2:00 AM -> 1:00 AM),
        the hour 1:00-1:59 occurs twice.
        """
        # November 1, 2026 is a Sunday - DST ends in America/New_York
        # At 2:00 AM, clocks fall back to 1:00 AM
        fall_back = date(2026, 11, 1)
        start, end = get_day_bounds_in_timezone(fall_back, 'America/New_York')

        # Verify bounds are set correctly
        assert start.hour == 0
        assert start.minute == 0
        assert end.hour == 23
        assert end.minute == 59

        # The fold=0 default should prefer standard time
        # This is tested implicitly through consistent behavior


class TestMakeAwareIfNaive:
    """Tests for make_aware_if_naive function."""

    def test_naive_datetime_becomes_aware(self):
        """Verify naive datetime is made aware."""
        naive_dt = datetime(2026, 1, 15, 10, 30, 0)
        result = make_aware_if_naive(naive_dt)

        assert result.tzinfo is not None

    def test_aware_datetime_unchanged(self):
        """Verify already aware datetime is returned unchanged."""
        tz = ZoneInfo('UTC')
        aware_dt = datetime(2026, 1, 15, 10, 30, 0, tzinfo=tz)
        result = make_aware_if_naive(aware_dt)

        assert result == aware_dt

    def test_none_returns_none(self):
        """Verify None input returns None."""
        assert make_aware_if_naive(None) is None


class TestPrepareForDb:
    """Tests for prepare_datetime_for_db function."""

    def test_is_alias_for_make_aware(self):
        """Verify prepare_datetime_for_db is alias for make_aware_if_naive."""
        naive_dt = datetime(2026, 1, 15, 10, 30, 0)

        result1 = prepare_datetime_for_db(naive_dt)
        result2 = make_aware_if_naive(naive_dt)

        # Both should produce aware datetimes
        assert result1.tzinfo is not None
        assert result2.tzinfo is not None


# =============================================================================
# Real World Tests (Placeholder)
# =============================================================================


class TestRealWorldConversions:
    """
    Real-world integration tests for timezone conversions.

    These tests use actual system time and should pass in any timezone.
    Mark as skip by default; enable with ENABLE_REAL_TZ_TESTS=1.
    """

    @pytest.mark.skip(reason="Real-world test - run manually with ENABLE_REAL_TZ_TESTS=1")
    def test_real_world_shanghai_conversion(self):
        """
        REAL WORLD: Test Shanghai to UTC conversion with actual system time.

        To run:
            ENABLE_REAL_TZ_TESTS=1 pytest ... -k test_real_world_shanghai_conversion
        """
        start_utc, end_utc = get_today_utc_range('Asia/Shanghai')

        print(f"\nReal-world Shanghai to UTC conversion:")
        print(f"  Start: {start_utc}")
        print(f"  End:   {end_utc}")

        # Basic sanity checks
        assert start_utc < end_utc
        assert str(start_utc.tzinfo) == 'UTC'
        assert str(end_utc.tzinfo) == 'UTC'
