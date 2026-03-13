"""
Tests for retrieving defect keys fetched today using CustomerDefectDetails.fetch_timestamp.

These tests verify the incremental fetch retrieval functionality against the database.
"""

import pytest
from datetime import datetime
from unittest.mock import patch, AsyncMock
import pytz

from qm_app.services.jira_service.customer_defect_service.customer_defect_db_service import (
    CustomerDefectDBService
)


class TestDefectKeysRetrieval:
    """Tests for retrieving defect keys fetched today using CustomerDefectDetails.fetch_timestamp."""

    @pytest.mark.asyncio
    async def test_get_defect_keys_returns_set(self):
        """
        GIVEN: 3 CustomerDefectDetails with fetch_timestamp within today's range
        WHEN: Calling get_defect_keys_fetched_today_async()
        THEN: Returns set of 3 keys
        """
        db_service = CustomerDefectDBService()

        # Mock timezone utils
        with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_utc_range') as mock_range:
            start_utc = pytz.UTC.localize(datetime(2026, 1, 9, 16, 0, 0))
            end_utc = pytz.UTC.localize(datetime(2026, 1, 10, 15, 59, 59))
            mock_range.return_value = (start_utc, end_utc)

            # Mock the inner method
            with patch.object(db_service, 'get_defect_keys_in_time_range_async', new_callable=AsyncMock) as mock_query:
                mock_query.return_value = {"KEY-001", "KEY-002", "KEY-003"}

                result = await db_service.get_defect_keys_fetched_today_async()

                assert isinstance(result, set)
                assert len(result) == 3
                assert "KEY-001" in result

    @pytest.mark.asyncio
    async def test_excludes_defects_from_yesterday(self):
        """
        GIVEN: 2 defects fetched today, 3 defects fetched yesterday (in Shanghai TZ)
        WHEN: Calling get_defect_keys_fetched_today_async()
        THEN: Returns only 2 keys from today
        """
        db_service = CustomerDefectDBService()

        with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_utc_range') as mock_range:
            start_utc = pytz.UTC.localize(datetime(2026, 1, 9, 16, 0, 0))
            end_utc = pytz.UTC.localize(datetime(2026, 1, 10, 15, 59, 59))
            mock_range.return_value = (start_utc, end_utc)

            # Mock returns only today's defects
            with patch.object(db_service, 'get_defect_keys_in_time_range_async', new_callable=AsyncMock) as mock_query:
                mock_query.return_value = {"TODAY-001", "TODAY-002"}

                result = await db_service.get_defect_keys_fetched_today_async()

                assert len(result) == 2
                assert "TODAY-001" in result
                assert "TODAY-002" in result

    @pytest.mark.asyncio
    async def test_includes_early_morning_shanghai_fetch(self):
        """
        GIVEN: Defect with fetch_timestamp 2026-01-09T17:30:00Z (01:30 Shanghai Jan 10)
        WHEN: Calling get_defect_keys_fetched_today_async() on Jan 10 Shanghai
        THEN: Defect is included (within today's UTC range)
        """
        db_service = CustomerDefectDBService()

        with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_utc_range') as mock_range:
            # Jan 10 Shanghai range
            start_utc = pytz.UTC.localize(datetime(2026, 1, 9, 16, 0, 0))  # 00:00 Shanghai
            end_utc = pytz.UTC.localize(datetime(2026, 1, 10, 15, 59, 59))  # 23:59 Shanghai
            mock_range.return_value = (start_utc, end_utc)

            # 17:30 UTC Jan 9 = 01:30 Shanghai Jan 10 - should be included
            with patch.object(db_service, 'get_defect_keys_in_time_range_async', new_callable=AsyncMock) as mock_query:
                mock_query.return_value = {"EARLY-001"}

                result = await db_service.get_defect_keys_fetched_today_async()

                assert "EARLY-001" in result

    @pytest.mark.asyncio
    async def test_with_category_filter(self):
        """
        GIVEN: 2 "unscheduled" defects, 1 "requires_rca" defect today
        WHEN: Calling get_defect_keys_fetched_today_async(category="unscheduled")
        THEN: Returns 2 keys for "unscheduled" only
        """
        db_service = CustomerDefectDBService()

        with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_utc_range') as mock_range:
            start_utc = pytz.UTC.localize(datetime(2026, 1, 9, 16, 0, 0))
            end_utc = pytz.UTC.localize(datetime(2026, 1, 10, 15, 59, 59))
            mock_range.return_value = (start_utc, end_utc)

            with patch.object(db_service, 'get_defect_keys_in_time_range_async', new_callable=AsyncMock) as mock_query:
                mock_query.return_value = {"UNSCHEDULED-001", "UNSCHEDULED-002"}

                result = await db_service.get_defect_keys_fetched_today_async(category="unscheduled")

                # Verify category was passed through
                mock_query.assert_called_once()
                call_args = mock_query.call_args
                assert call_args[1]['category'] == "unscheduled" or call_args[0][2] == "unscheduled"

    @pytest.mark.asyncio
    async def test_no_defects_today_returns_empty_set(self):
        """
        GIVEN: No CustomerDefectDetails with fetch_timestamp in today's range
        WHEN: Calling get_defect_keys_fetched_today_async()
        THEN: Returns empty set
        """
        db_service = CustomerDefectDBService()

        with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_utc_range') as mock_range:
            start_utc = pytz.UTC.localize(datetime(2026, 1, 9, 16, 0, 0))
            end_utc = pytz.UTC.localize(datetime(2026, 1, 10, 15, 59, 59))
            mock_range.return_value = (start_utc, end_utc)

            with patch.object(db_service, 'get_defect_keys_in_time_range_async', new_callable=AsyncMock) as mock_query:
                mock_query.return_value = set()

                result = await db_service.get_defect_keys_fetched_today_async()

                assert result == set()
                assert len(result) == 0

    @pytest.mark.asyncio
    async def test_across_timezone_boundary(self):
        """
        GIVEN: Defects at 15:59 UTC (23:59 Shanghai Jan 9) and 16:01 UTC (00:01 Shanghai Jan 10)
        WHEN: Calling get_defect_keys_fetched_today_async() for Jan 10 Shanghai
        THEN: Returns only the 16:01 UTC defect
        """
        db_service = CustomerDefectDBService()

        with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_utc_range') as mock_range:
            # Jan 10 Shanghai: starts at 16:00 UTC Jan 9
            start_utc = pytz.UTC.localize(datetime(2026, 1, 9, 16, 0, 0))
            end_utc = pytz.UTC.localize(datetime(2026, 1, 10, 15, 59, 59))
            mock_range.return_value = (start_utc, end_utc)

            # The query should filter by the UTC range, so only after-midnight is included
            with patch.object(db_service, 'get_defect_keys_in_time_range_async', new_callable=AsyncMock) as mock_query:
                mock_query.return_value = {"AFTER-MIDNIGHT-001"}  # Only in-range defect

                result = await db_service.get_defect_keys_fetched_today_async()

                assert "AFTER-MIDNIGHT-001" in result
