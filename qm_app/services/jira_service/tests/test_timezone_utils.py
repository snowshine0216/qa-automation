"""
Unit tests for timezone utility functions.

Tests:
- get_day_bounds_in_timezone: Day boundary calculation in different timezones
- get_today_bounds_in_timezone: Today's boundaries in different timezones
- get_today_utc_range: UTC conversion of today's boundaries
- convert_to_jql_date: JQL date formatting
- is_valid_iana_timezone: Timezone validation

Run tests:
    pytest qm_app/services/jira_service/tests/test_timezone_utils.py -v
"""


from datetime import datetime, date
from zoneinfo import ZoneInfo

from qm_app.utils.timezone_utils import (
    get_day_bounds_in_timezone,
    get_today_bounds_in_timezone,
    get_today_utc_range,
    convert_to_jql_date,
    is_valid_iana_timezone,
    normalize_datetime_for_comparison
)


class TestGetDayBoundsInTimezone:
    """Tests for get_day_bounds_in_timezone."""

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


class TestGetTodayBoundsInTimezone:
    """Tests for get_today_bounds_in_timezone."""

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


class TestGetTodayUtcRange:
    """Tests for get_today_utc_range."""

    def test_returns_utc_datetimes(self):
        """Verify returned datetimes are in UTC."""
        start_utc, end_utc = get_today_utc_range('Asia/Shanghai')

        assert str(start_utc.tzinfo) == 'UTC'
        assert str(end_utc.tzinfo) == 'UTC'

    def test_end_is_after_start(self):
        """Verify end time is after start time."""
        start_utc, end_utc = get_today_utc_range('UTC')

        assert end_utc > start_utc


class TestConvertToJqlDate:
    """Tests for convert_to_jql_date."""

    def test_basic_conversion(self):
        """Verify basic date conversion."""
        dt = datetime(2026, 1, 15, 10, 30, 0)
        result = convert_to_jql_date(dt)
        assert result == "2026-01-15"

    def test_with_timezone(self):
        """Verify conversion strips timezone info from output."""
        tz = ZoneInfo('Asia/Shanghai')
        dt = datetime(2026, 1, 15, 10, 30, 0, tzinfo=tz)
        result = convert_to_jql_date(dt)
        assert result == "2026-01-15"
        assert "+" not in result

    def test_single_digit_month_and_day(self):
        """Verify zero-padding for single digit month and day."""
        dt = datetime(2026, 3, 5)
        result = convert_to_jql_date(dt)
        assert result == "2026-03-05"


class TestIsValidIanaTimezone:
    """Tests for is_valid_iana_timezone."""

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
    """Tests for normalize_datetime_for_comparison."""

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
