"""Tests for date utility functions."""

from datetime import datetime
from qm_app.services.qa_service.qa_assistant_agent.utils.date_utils import (
    calculate_date_range,
)


class TestCalculateDateRange:
    """Test suite for calculate_date_range function."""

    def test_yesterday_to_today_range(self):
        """Test default -1 to 0 day range (yesterday to today)."""
        base_date = datetime(2025, 12, 10, 12, 0, 0)  # Noon on Dec 10

        start, end = calculate_date_range(
            start_offset_days=-1,
            end_offset_days=0,
            base_date=base_date,
            timezone_str="Asia/Shanghai"
        )

        # Both should be timezone-aware UTC datetimes
        assert start.tzinfo is not None
        assert end.tzinfo is not None
        assert str(start.tzinfo) == "UTC"
        assert str(end.tzinfo) == "UTC"

        # Start should be yesterday (Dec 9) at 00:00 Shanghai time -> UTC
        # End should be today (Dec 10) at 23:59:59 Shanghai time -> UTC
        assert start < end

    def test_single_day_range(self):
        """Test same day range (start_offset = end_offset)."""
        base_date = datetime(2025, 12, 10, 12, 0, 0)

        start, end = calculate_date_range(
            start_offset_days=0,
            end_offset_days=0,
            base_date=base_date,
            timezone_str="Asia/Shanghai"
        )

        # Same day but different times (start of day vs end of day)
        assert start < end
        assert start.tzinfo is not None
        assert end.tzinfo is not None
        assert str(start.tzinfo) == "UTC"
        assert str(end.tzinfo) == "UTC"

    def test_week_range(self):
        """Test one-week range."""
        base_date = datetime(2025, 12, 10, 12, 0, 0)

        start, end = calculate_date_range(
            start_offset_days=-7,
            end_offset_days=0,
            base_date=base_date,
            timezone_str="Asia/Shanghai"
        )

        assert start.tzinfo is not None
        assert end.tzinfo is not None
        assert str(start.tzinfo) == "UTC"
        assert str(end.tzinfo) == "UTC"
        assert start < end

    def test_future_range(self):
        """Test future date range (positive offsets)."""
        base_date = datetime(2025, 12, 10, 12, 0, 0)

        start, end = calculate_date_range(
            start_offset_days=1,
            end_offset_days=7,
            base_date=base_date,
            timezone_str="Asia/Shanghai"
        )

        assert start < end
        assert start.tzinfo is not None
        assert end.tzinfo is not None
        assert str(start.tzinfo) == "UTC"
        assert str(end.tzinfo) == "UTC"

    def test_default_base_date_uses_now(self):
        """Test that omitting base_date uses current time."""
        start, end = calculate_date_range(
            start_offset_days=-1,
            end_offset_days=0,
            timezone_str="Asia/Shanghai"
        )

        # Should return valid UTC datetimes
        assert start.tzinfo is not None
        assert end.tzinfo is not None
        assert str(start.tzinfo) == "UTC"
        assert str(end.tzinfo) == "UTC"
        assert start < end
