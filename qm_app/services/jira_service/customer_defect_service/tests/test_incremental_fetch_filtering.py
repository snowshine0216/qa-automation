"""
Tests for filtering defects using existing fetch_timestamp.

These tests verify the filter_incremental_async() method in CustomerDefectDBService.
"""

import pytest
from datetime import date
from unittest.mock import patch, AsyncMock


from qm_app.services.jira_service.customer_defect_service.customer_defect_db_service import (
    CustomerDefectDBService
)


class MockDefect:
    """Mock CustomerDefectDetails for testing."""

    def __init__(self, key: str):
        self.key = key


class TestIncrementalFiltering:
    """Tests for filtering defects using existing fetch_timestamp."""

    @pytest.mark.asyncio
    async def test_filter_excludes_previously_fetched(self):
        """
        GIVEN: 10 defects, 3 have fetch_timestamp within today's range
        WHEN: Calling filter_incremental_async(defects)
        THEN: Returns 7 defects, excluded_count=3
        """
        db_service = CustomerDefectDBService()

        # Create 10 mock defects
        defects = [MockDefect(f"KEY-{i:03d}") for i in range(10)]

        with patch.object(db_service, 'get_defect_keys_fetched_today_async', new_callable=AsyncMock) as mock_keys:
            # 3 keys were fetched today
            mock_keys.return_value = {"KEY-000", "KEY-001", "KEY-002"}

            with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
                mock_date.return_value = date(2026, 1, 10)

                filtered_defects, result = await db_service.filter_incremental_async(defects)

        assert len(filtered_defects) == 7
        assert result.excluded_count == 3
        assert result.original_count == 10
        assert result.filtered_count == 7

    @pytest.mark.asyncio
    async def test_filter_all_new_defects(self):
        """
        GIVEN: 5 defects, all have fetch_timestamp before today
        WHEN: Calling filter_incremental_async(defects)
        THEN: Returns all 5 defects, excluded_count=0
        """
        db_service = CustomerDefectDBService()

        defects = [MockDefect(f"KEY-{i:03d}") for i in range(5)]

        with patch.object(db_service, 'get_defect_keys_fetched_today_async', new_callable=AsyncMock) as mock_keys:
            # No keys fetched today
            mock_keys.return_value = set()

            with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
                mock_date.return_value = date(2026, 1, 10)

                filtered_defects, result = await db_service.filter_incremental_async(defects)

        assert len(filtered_defects) == 5
        assert result.excluded_count == 0
        assert result.has_exclusions is False

    @pytest.mark.asyncio
    async def test_filter_all_fetched_today(self):
        """
        GIVEN: 5 defects, all have fetch_timestamp within today's range
        WHEN: Calling filter_incremental_async(defects)
        THEN: Returns 0 defects, excluded_count=5
        """
        db_service = CustomerDefectDBService()

        defects = [MockDefect(f"KEY-{i:03d}") for i in range(5)]

        with patch.object(db_service, 'get_defect_keys_fetched_today_async', new_callable=AsyncMock) as mock_keys:
            # All keys fetched today
            mock_keys.return_value = {"KEY-000", "KEY-001", "KEY-002", "KEY-003", "KEY-004"}

            with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
                mock_date.return_value = date(2026, 1, 10)

                filtered_defects, result = await db_service.filter_incremental_async(defects)

        assert len(filtered_defects) == 0
        assert result.excluded_count == 5
        assert result.has_exclusions is True

    @pytest.mark.asyncio
    async def test_filter_result_contains_correct_counts(self):
        """
        GIVEN: 10 defects, 4 fetched today
        WHEN: Calling filter_incremental_async(defects)
        THEN: Result has original_count=10, filtered_count=6, excluded_count=4
        """
        db_service = CustomerDefectDBService()

        defects = [MockDefect(f"KEY-{i:03d}") for i in range(10)]

        with patch.object(db_service, 'get_defect_keys_fetched_today_async', new_callable=AsyncMock) as mock_keys:
            mock_keys.return_value = {"KEY-000", "KEY-002", "KEY-004", "KEY-006"}

            with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
                mock_date.return_value = date(2026, 1, 10)

                filtered_defects, result = await db_service.filter_incremental_async(defects)

        assert result.original_count == 10
        assert result.filtered_count == 6
        assert result.excluded_count == 4

    @pytest.mark.asyncio
    async def test_filter_result_contains_excluded_keys(self):
        """
        GIVEN: Defects with keys ["A", "B", "C"], "B" fetched today
        WHEN: Calling filter_incremental_async(defects)
        THEN: Result.excluded_keys contains "B"
        """
        db_service = CustomerDefectDBService()

        defects = [MockDefect("A"), MockDefect("B"), MockDefect("C")]

        with patch.object(db_service, 'get_defect_keys_fetched_today_async', new_callable=AsyncMock) as mock_keys:
            mock_keys.return_value = {"B"}

            with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
                mock_date.return_value = date(2026, 1, 10)

                filtered_defects, result = await db_service.filter_incremental_async(defects)

        assert "B" in result.excluded_keys
        assert "A" not in result.excluded_keys
        assert "C" not in result.excluded_keys

    @pytest.mark.asyncio
    async def test_filter_with_category(self):
        """
        GIVEN: Defects in "unscheduled" category
        WHEN: Calling filter_incremental_async(defects, category="unscheduled")
        THEN: Uses category in lookup
        """
        db_service = CustomerDefectDBService()

        defects = [MockDefect(f"KEY-{i:03d}") for i in range(3)]

        with patch.object(db_service, 'get_defect_keys_fetched_today_async', new_callable=AsyncMock) as mock_keys:
            mock_keys.return_value = set()

            with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
                mock_date.return_value = date(2026, 1, 10)

                await db_service.filter_incremental_async(defects, category="unscheduled")

                # Verify category was passed
                mock_keys.assert_called_once_with("unscheduled")

    @pytest.mark.asyncio
    async def test_filter_empty_input_returns_zero_counts(self):
        """
        GIVEN: Empty defects list
        WHEN: Calling filter_incremental_async([])
        THEN: Returns ([], IncrementalFetchResult with all counts=0)
        """
        db_service = CustomerDefectDBService()

        with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
            mock_date.return_value = date(2026, 1, 10)

            filtered_defects, result = await db_service.filter_incremental_async([])

        assert filtered_defects == []
        assert result.original_count == 0
        assert result.filtered_count == 0
        assert result.excluded_count == 0
        assert result.fetch_date == date(2026, 1, 10)

    @pytest.mark.asyncio
    async def test_filter_preserves_order(self):
        """
        GIVEN: Defects in order [C, A, B], A fetched today
        WHEN: Calling filter_incremental_async(defects)
        THEN: Returns defects in order [C, B]
        """
        db_service = CustomerDefectDBService()

        defects = [MockDefect("C"), MockDefect("A"), MockDefect("B")]

        with patch.object(db_service, 'get_defect_keys_fetched_today_async', new_callable=AsyncMock) as mock_keys:
            mock_keys.return_value = {"A"}

            with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
                mock_date.return_value = date(2026, 1, 10)

                filtered_defects, result = await db_service.filter_incremental_async(defects)

        assert len(filtered_defects) == 2
        assert filtered_defects[0].key == "C"
        assert filtered_defects[1].key == "B"

    @pytest.mark.asyncio
    async def test_filter_returns_fetch_date_in_result(self):
        """
        GIVEN: Normal filtering request
        WHEN: Calling filter_incremental_async(defects)
        THEN: Result.fetch_date is today's date in Shanghai timezone
        """
        db_service = CustomerDefectDBService()

        defects = [MockDefect("KEY-001")]

        with patch.object(db_service, 'get_defect_keys_fetched_today_async', new_callable=AsyncMock) as mock_keys:
            mock_keys.return_value = set()

            with patch('qm_app.services.jira_service.customer_defect_service.customer_defect_db_service.get_today_date') as mock_date:
                mock_date.return_value = date(2026, 1, 10)

                _, result = await db_service.filter_incremental_async(defects)

        assert result.fetch_date == date(2026, 1, 10)
