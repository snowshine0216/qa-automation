"""
Tests for CustomerDefectDBService timezone integration with timezone_utils.

Tests that the DB service correctly uses timezone utility functions
for incremental fetch filtering.
"""

import pytest
from datetime import datetime, date
from unittest.mock import patch, AsyncMock
import pytz

from qm_app.services.jira_service.customer_defect_service.customer_defect_db_service import (
    CustomerDefectDBService
)


class TestDBServiceTimezoneIntegration:
    """Tests for CustomerDefectDBService timezone integration with timezone_utils."""

    @pytest.mark.asyncio
    async def test_uses_timezone_utils_for_utc_range(self):
        """
        GIVEN: CustomerDefectDBService with configured timezone
        WHEN: Calling get_defect_keys_fetched_today_async()
        THEN: Calls timezone_utils.get_today_utc_range() with correct timezone
        """
        db_service = CustomerDefectDBService()

        with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_utc_range') as mock_range:
            # Setup mock return value
            start_utc = pytz.UTC.localize(datetime(2026, 1, 9, 16, 0, 0))
            end_utc = pytz.UTC.localize(datetime(2026, 1, 10, 15, 59, 59))
            mock_range.return_value = (start_utc, end_utc)

            # Mock the inner query method
            with patch.object(db_service, 'get_defect_keys_in_time_range_async', new_callable=AsyncMock) as mock_query:
                mock_query.return_value = set()

                await db_service.get_defect_keys_fetched_today_async()

                # Verify get_today_utc_range was called with the configured timezone
                mock_range.assert_called_once_with(db_service._timezone)

    @pytest.mark.asyncio
    async def test_uses_timezone_utils_for_today_date(self):
        """
        GIVEN: CustomerDefectDBService with configured timezone
        WHEN: Calling filter_incremental_async()
        THEN: Uses timezone_utils.get_today_date() for fetch_date in result
        """
        db_service = CustomerDefectDBService()

        with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
            mock_date.return_value = date(2026, 1, 10)

            # Mock the keys fetched today
            with patch.object(db_service, 'get_defect_keys_fetched_today_async', new_callable=AsyncMock) as mock_keys:
                mock_keys.return_value = set()

                _, result = await db_service.filter_incremental_async([], None)

                # Verify get_today_date was called with correct timezone
                mock_date.assert_called_once_with(db_service._timezone)

                # Verify result contains the date
                assert result.fetch_date == date(2026, 1, 10)
