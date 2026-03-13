# Incremental Fetch Enhancement for `get_defect_details` API - TDD Implementation Plan

## Overview

This document outlines the TDD implementation plan for enhancing the `get_defect_details` API endpoint with **incremental fetch** functionality. When enabled, the API will filter out defects that have already been fetched earlier on the same day, returning only newly identified defects.

**Key Features:**
- Add new query parameter `incremental` (boolean) to `get_defect_details` API
- Track defect fetch history with timestamps
- Filter results to exclude defects already fetched within the current day (based on configurable timezone)
- Maintain backward compatibility with existing API consumers

---

## 1. Requirements Analysis

### 1.1 Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | New parameter `incremental` | Add optional boolean query parameter `incremental` (default: `false`) |
| FR-02 | Fetch tracking | Record when each defect key is fetched via the API |
| FR-03 | Today filter logic | When `incremental=true`, exclude defects fetched earlier today |
| FR-04 | Timezone awareness | Use configurable timezone (default: `Asia/Shanghai`) for "today" calculation |
| FR-05 | Backward compatibility | Existing API calls without `incremental` parameter should work unchanged |

### 1.2 Non-Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| NFR-01 | Performance | Filtering should add minimal latency (<50ms for 500 defects) |
| NFR-02 | Data isolation | Fetch history should be category-specific |
| NFR-03 | Cleanup | Old fetch history records should be auto-cleaned to prevent DB bloat |

---

## 2. Data Models

### 2.1: Add Index for fetch_timestamp (Migration)

For better query performance, consider adding an index:

```python
# File: qm_app/migrations/XXXX_add_fetch_timestamp_index.py

class Migration(migrations.Migration):
    operations = [
        migrations.AddIndex(
            model_name='customerdefectdetails',
            index=models.Index(fields=['fetch_timestamp', 'category'], 
                             name='idx_fetch_timestamp_category'),
        ),
    ]
```

### 2.2 Data Model for Filter Result

```python
# File: qm_app/services/jira_service/customer_defect_service/models/incremental_fetch_models.py

from dataclasses import dataclass, field
from typing import Set
from datetime import date

@dataclass
class IncrementalFetchResult:
    """Result of incremental fetch filtering."""
    original_count: int
    filtered_count: int
    excluded_count: int
    excluded_keys: Set[str] = field(default_factory=set)
    fetch_date: date = None  # The Shanghai timezone date used for filtering
    
    @property
    def has_exclusions(self) -> bool:
        """Check if any defects were excluded."""
        return self.excluded_count > 0
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "original_count": self.original_count,
            "filtered_count": self.filtered_count,
            "excluded_count": self.excluded_count,
            "excluded_keys": list(self.excluded_keys),
            "fetch_date": self.fetch_date.isoformat() if self.fetch_date else None
        }
```

---

## 3. Timezone Utilities

All timezone-specific calculations are centralized in `qm_app/utils/timezone_utils.py`.

### 3.1 Timezone Strategy

- **Storage**: All timestamps are stored in UTC in the database (Django default)
- **Query Time Conversion**: Timezone conversion to `Asia/Shanghai` happens at query time
- **Configuration**: Timezone is read from existing `customer_defect_config.yaml`

### 3.2 Example: January 10, 2026 in Shanghai

| Shanghai Time | UTC Equivalent | In "Today" Range? |
|---------------|----------------|-------------------|
| Jan 10, 00:00 | Jan 9, 16:00 UTC | ✅ Start of range |
| Jan 10, 08:00 | Jan 10, 00:00 UTC | ✅ In range |
| Jan 10, 23:59 | Jan 10, 15:59 UTC | ✅ End of range |
| Jan 9, 23:59 | Jan 9, 15:59 UTC | ❌ Previous day |
| Jan 11, 00:01 | Jan 10, 16:01 UTC | ❌ Next day |

### 3.3 Utility Functions

```python
# File: qm_app/utils/timezone_utils.py (ENHANCE EXISTING)

from datetime import datetime, date, time
from typing import Tuple
import pytz

DEFAULT_TIMEZONE = "Asia/Shanghai"

def get_today_utc_range(timezone_str: str = DEFAULT_TIMEZONE) -> Tuple[datetime, datetime]:
    """
    Get UTC datetime range for 'today' in the specified timezone.
    
    Args:
        timezone_str: Timezone string (default: "Asia/Shanghai")
    
    Returns:
        Tuple of (start_utc, end_utc) representing today's boundaries in UTC
        
    Example:
        For Jan 10, 2026 in Asia/Shanghai (+08:00):
        - start_utc = 2026-01-09T16:00:00Z (Jan 10 00:00 Shanghai)
        - end_utc = 2026-01-10T15:59:59Z (Jan 10 23:59:59 Shanghai)
    """
    tz = pytz.timezone(timezone_str)
    now_local = datetime.now(tz)
    today_local = now_local.date()
    
    start_of_day = tz.localize(datetime.combine(today_local, time.min))
    end_of_day = tz.localize(datetime.combine(today_local, time.max))
    
    return start_of_day.astimezone(pytz.UTC), end_of_day.astimezone(pytz.UTC)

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
```

### 3.4 Timezone Utility Test Coverage

```python
# File: qm_app/utils/tests/test_timezone_utils.py

class TestTimezoneUtils:
    """Tests for timezone utility functions."""
    
    def test_get_today_utc_range_returns_correct_boundaries(self):
        """
        GIVEN: Today is 2026-01-10 in Shanghai timezone
        WHEN: Calling get_today_utc_range("Asia/Shanghai")
        THEN: Returns (2026-01-09T16:00:00Z, 2026-01-10T15:59:59Z)
        """
        pass
    
    def test_get_today_date_returns_local_date(self):
        """
        GIVEN: Current UTC time is 2026-01-09T20:00:00Z (04:00 Shanghai on Jan 10)
        WHEN: Calling get_today_date("Asia/Shanghai")
        THEN: Returns date(2026, 1, 10)
        """
        pass
    
    def test_early_morning_within_range(self):
        """
        GIVEN: Current time is 2026-01-10 01:30 Shanghai (17:30 UTC Jan 9)
        WHEN: Computing UTC range for today
        THEN: 17:30 UTC Jan 9 falls within the range
        """
        pass
    
    def test_midnight_boundary(self):
        """
        GIVEN: Two timestamps - 15:59 UTC (23:59 Shanghai Jan 9) and 16:01 UTC (00:01 Shanghai Jan 10)
        WHEN: Checking against Jan 10 Shanghai range
        THEN: Only 16:01 UTC is in range
        """
        pass
```

---

## 4. Service Layer - Stub Functions

### 4.1 Enhanced CustomerDefectDBService

All incremental fetch logic is consolidated into `CustomerDefectDBService`. **No separate IncrementalFetchService needed.**

### 4.2 Enhanced CustomerDefectDBService Methods

```python
# File: qm_app/services/jira_service/customer_defect_service/customer_defect_db_service.py
# Add these methods to existing CustomerDefectDBService class

from typing import List, Set, Optional, Tuple
from datetime import datetime
from asgiref.sync import sync_to_async
from qm_app.utils.timezone_utils import get_today_utc_range, get_today_date
from qm_app.services.jira_service.customer_defect_service.models.incremental_fetch_models import IncrementalFetchResult

class CustomerDefectDBService:
    # ... existing methods ...
    
    def __init__(self):
        """Initialize with timezone from customer_defect_config.yaml."""
        self._timezone = self._load_timezone_from_config()
    
    def _load_timezone_from_config(self) -> str:
        """
        Load timezone from customer_defect_config.yaml: timezone: "Asia/Shanghai"
        
        Returns:
            Timezone string from config (default: "Asia/Shanghai")
        """
        # Uses existing ConfigurationService
        pass
    
    async def get_defect_keys_in_time_range_async(
        self,
        start_time: datetime,
        end_time: datetime,
        category: Optional[str] = None
    ) -> Set[str]:
        """
        Get unique defect keys with fetch_timestamp within a UTC time range.
        
        Uses the existing CustomerDefectDetails model's fetch_timestamp field.
        
        Args:
            start_time: Start of range (UTC datetime)
            end_time: End of range (UTC datetime)
            category: Optional category filter
            
        Returns:
            Set of unique defect keys within the time range
        """
        @sync_to_async
        def _query():
            queryset = CustomerDefectDetails.objects.filter(
                fetch_timestamp__gte=start_time,
                fetch_timestamp__lte=end_time
            )
            if category:
                queryset = queryset.filter(category=category)
            return set(queryset.values_list('key', flat=True).distinct())
        
        return await _query()
    
    async def get_defect_keys_fetched_today_async(
        self,
        category: Optional[str] = None
    ) -> Set[str]:
        """
        Get all defect keys that have been fetched today (in configured timezone).
        
        Uses timezone_utils.get_today_utc_range() for timezone conversion.
        
        Args:
            category: Optional category filter
            
        Returns:
            Set of defect keys already fetched today
        """
        start_utc, end_utc = get_today_utc_range(self._timezone)
        return await self.get_defect_keys_in_time_range_async(start_utc, end_utc, category)
    
    async def filter_incremental_async(
        self,
        defects: List['CustomerDefectDetails'],
        category: Optional[str] = None
    ) -> Tuple[List['CustomerDefectDetails'], IncrementalFetchResult]:
        """
        Filter defects to exclude those already fetched today.
        
        Uses timezone_utils.get_today_date() for fetch_date in result.
        
        Args:
            defects: List of CustomerDefectDetails to filter
            category: Optional category filter for fetch history lookup
            
        Returns:
            Tuple of (filtered_defects, IncrementalFetchResult)
        """
        if not defects:
            return [], IncrementalFetchResult(
                original_count=0,
                filtered_count=0,
                excluded_count=0,
                fetch_date=get_today_date(self._timezone)
            )
        
        fetched_keys = await self.get_defect_keys_fetched_today_async(category)
        filtered_defects = [d for d in defects if d.key not in fetched_keys]
        excluded_keys = {d.key for d in defects if d.key in fetched_keys}
        
        return filtered_defects, IncrementalFetchResult(
            original_count=len(defects),
            filtered_count=len(filtered_defects),
            excluded_count=len(excluded_keys),
            excluded_keys=excluded_keys,
            fetch_date=get_today_date(self._timezone)
        )
```

---

## 5. API Layer Changes

### 5.1 Enhanced `get_defect_details` Endpoint

```python
# File: qm_app/views/jira_views/customer_defect_views.py
# Modifications to existing get_defect_details function

@api_view(['GET'])
@permission_classes([AllowAny])
def get_defect_details(request):
    """
    Get defect details from the latest completed job.

    GET /api/jira/customer-defects/details

    Query Parameters:
    - status: Job status to filter (default: "completed")
    - category: Category filter (optional)
    - limit: Maximum number of results to return (optional)
    - owner_id: Filter by proposed owner name (optional)
    - incremental: If true, exclude defects already fetched today (default: false)  # NEW

    Response:
    {
        "success": true,
        "total": 23,
        "job_id": "uuid",
        "incremental_info": {  // Only included when incremental=true
            "original_count": 30,
            "filtered_count": 23,
            "excluded_count": 7,
            "fetch_date": "2026-01-10"
        },
        "defects": [...]
    }
    """
    # TODO: Add incremental parameter parsing
    # TODO: If incremental=true, filter results
    # TODO: Record fetched keys for future incremental calls
    pass
```

---

## 6. Test Cases

### 6.1 Timezone Configuration Loading Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_customer_defect_db_service_config.py

import pytest
from unittest.mock import patch, MagicMock

class TestTimezoneConfigLoading:
    """Tests for loading timezone config in CustomerDefectDBService."""
    
    def test_loads_timezone_from_config(self):
        """
        GIVEN: customer_defect_config.yaml has timezone = "Asia/Shanghai"
        WHEN: Initializing CustomerDefectDBService
        THEN: Uses "Asia/Shanghai" timezone
        """
        pass
    
    def test_uses_default_timezone_if_not_configured(self):
        """
        GIVEN: Config doesn't have timezone set
        WHEN: Initializing CustomerDefectDBService
        THEN: Uses DEFAULT_TIMEZONE ("Asia/Shanghai")
        """
        pass
```

### 6.2 UTC Range Calculation Tests

**Note:** These tests are covered in `qm_app/utils/tests/test_timezone_utils.py` (see Section 3.4).

Additional integration tests for CustomerDefectDBService:

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_customer_defect_db_service_timezone.py

import pytest
from datetime import datetime, date, time
from unittest.mock import patch
import pytz

class TestDBServiceTimezoneIntegration:
    """Tests for CustomerDefectDBService timezone integration with timezone_utils."""
    
    def test_uses_timezone_utils_for_utc_range(self):
        """
        GIVEN: CustomerDefectDBService with configured timezone
        WHEN: Calling get_defect_keys_fetched_today_async()
        THEN: Calls timezone_utils.get_today_utc_range() with correct timezone
        """
        pass
    
    def test_uses_timezone_utils_for_today_date(self):
        """
        GIVEN: CustomerDefectDBService with configured timezone
        WHEN: Calling filter_incremental_async()
        THEN: Uses timezone_utils.get_today_date() for fetch_date in result
        """
        pass
```

### 6.3 Defect Keys Retrieval Tests (Using fetch_timestamp)

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_incremental_fetch_retrieval.py

import pytest
from datetime import datetime, date
from unittest.mock import patch, AsyncMock

class TestDefectKeysRetrieval:
    """Tests for retrieving defect keys fetched today using CustomerDefectDetails.fetch_timestamp."""
    
    @pytest.mark.asyncio
    async def test_get_defect_keys_returns_set(self):
        """
        GIVEN: 3 CustomerDefectDetails with fetch_timestamp within today's range
        WHEN: Calling get_defect_keys_fetched_today_async()
        THEN: Returns set of 3 keys
        """
        pass
    
    @pytest.mark.asyncio
    async def test_excludes_defects_from_yesterday(self):
        """
        GIVEN: 2 defects fetched today, 3 defects fetched yesterday (in Shanghai TZ)
        WHEN: Calling get_defect_keys_fetched_today_async()
        THEN: Returns only 2 keys from today
        """
        pass
    
    @pytest.mark.asyncio
    async def test_includes_early_morning_shanghai_fetch(self):
        """
        GIVEN: Defect with fetch_timestamp 2026-01-09T17:30:00Z (01:30 Shanghai Jan 10)
        WHEN: Calling get_defect_keys_fetched_today_async() on Jan 10 Shanghai
        THEN: Defect is included (within today's UTC range)
        """
        pass
    
    @pytest.mark.asyncio
    async def test_with_category_filter(self):
        """
        GIVEN: 2 "unscheduled" defects, 1 "requires_rca" defect today
        WHEN: Calling get_defect_keys_fetched_today_async(category="unscheduled")
        THEN: Returns 2 keys for "unscheduled" only
        """
        pass
    
    @pytest.mark.asyncio
    async def test_no_defects_today_returns_empty_set(self):
        """
        GIVEN: No CustomerDefectDetails with fetch_timestamp in today's range
        WHEN: Calling get_defect_keys_fetched_today_async()
        THEN: Returns empty set
        """
        pass
    
    @pytest.mark.asyncio
    async def test_across_timezone_boundary(self):
        """
        GIVEN: Defects at 15:59 UTC (23:59 Shanghai Jan 9) and 16:01 UTC (00:01 Shanghai Jan 10)
        WHEN: Calling get_defect_keys_fetched_today_async() for Jan 10 Shanghai
        THEN: Returns only the 16:01 UTC defect
        """
        pass
```

### 6.4 Incremental Filtering Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_incremental_fetch_filtering.py

import pytest
from datetime import datetime, date
from unittest.mock import patch, AsyncMock, MagicMock

class TestIncrementalFiltering:
    """Tests for filtering defects using existing fetch_timestamp."""
    
    @pytest.mark.asyncio
    async def test_filter_excludes_previously_fetched(self):
        """
        GIVEN: 10 defects, 3 have fetch_timestamp within today's range
        WHEN: Calling filter_incremental_async(defects)
        THEN: Returns 7 defects, excluded_count=3
        """
        pass
    
    @pytest.mark.asyncio
    async def test_filter_all_new_defects(self):
        """
        GIVEN: 5 defects, all have fetch_timestamp before today
        WHEN: Calling filter_incremental_async(defects)
        THEN: Returns all 5 defects, excluded_count=0
        """
        pass
    
    @pytest.mark.asyncio
    async def test_filter_all_fetched_today(self):
        """
        GIVEN: 5 defects, all have fetch_timestamp within today's range
        WHEN: Calling filter_incremental_async(defects)
        THEN: Returns 0 defects, excluded_count=5
        """
        pass
    
    @pytest.mark.asyncio
    async def test_filter_result_contains_correct_counts(self):
        """
        GIVEN: 10 defects, 4 fetched today
        WHEN: Calling filter_incremental_async(defects)
        THEN: Result has original_count=10, filtered_count=6, excluded_count=4
        """
        pass
    
    @pytest.mark.asyncio
    async def test_filter_result_contains_excluded_keys(self):
        """
        GIVEN: Defects with keys ["A", "B", "C"], "B" fetched today
        WHEN: Calling filter_incremental_async(defects)
        THEN: Result.excluded_keys contains "B"
        """
        pass
    
    @pytest.mark.asyncio
    async def test_filter_with_category(self):
        """
        GIVEN: Defects in "unscheduled" category
        WHEN: Calling filter_incremental_async(defects, category="unscheduled")
        THEN: Uses category in lookup
        """
        pass
    
    @pytest.mark.asyncio
    async def test_filter_empty_input_returns_zero_counts(self):
        """
        GIVEN: Empty defects list
        WHEN: Calling filter_incremental_async([])
        THEN: Returns ([], IncrementalFetchResult with all counts=0)
        """
        pass
    
    @pytest.mark.asyncio
    async def test_filter_preserves_order(self):
        """
        GIVEN: Defects in order [C, A, B], A fetched today
        WHEN: Calling filter_incremental_async(defects)
        THEN: Returns defects in order [C, B]
        """
        pass
    
    @pytest.mark.asyncio
    async def test_filter_returns_fetch_date_in_result(self):
        """
        GIVEN: Normal filtering request
        WHEN: Calling filter_incremental_async(defects)
        THEN: Result.fetch_date is today's date in Shanghai timezone
        """
        pass
```

### 6.5 API Endpoint Tests - Happy Path

```python
# File: qm_app/views/jira_views/tests/test_incremental_fetch_api.py

import pytest
from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch, AsyncMock, MagicMock
from datetime import date

class TestIncrementalFetchAPIHappyPath(TestCase):
    """Happy path tests for incremental fetch API parameter."""
    
    def setUp(self):
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/details/'
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_false_returns_all_defects(self, mock_db_service):
        """
        GIVEN: 10 defects, 3 fetched earlier today
        WHEN: Calling GET /details/?incremental=false
        THEN: Returns all 10 defects
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_filters_todays_fetches(self, mock_db_service):
        """
        GIVEN: 10 defects, 3 fetched earlier today
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns 7 defects (excludes 3)
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_includes_metadata(self, mock_db_service):
        """
        GIVEN: Incremental fetch request
        WHEN: Calling GET /details/?incremental=true
        THEN: Response includes incremental_info object
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_response_contains_fetch_date(self, mock_db_service):
        """
        GIVEN: Incremental fetch returns 7 defects
        WHEN: Request completes successfully
        THEN: Response incremental_info contains correct fetch_date (Shanghai timezone)
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_without_incremental_param_defaults_false(self, mock_db_service):
        """
        GIVEN: Request without incremental parameter
        WHEN: Calling GET /details/
        THEN: Returns all defects, no filtering
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_with_category_filter(self, mock_db_service):
        """
        GIVEN: Category=unscheduled, incremental=true
        WHEN: Calling GET /details/?category=unscheduled&incremental=true
        THEN: Filters based on unscheduled-specific history
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_combined_with_limit(self, mock_db_service):
        """
        GIVEN: 20 new defects, limit=10, incremental=true
        WHEN: Calling GET /details/?limit=10&incremental=true
        THEN: Returns 10 defects (limit applied after incremental filter)
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_first_call_of_day_returns_all(self, mock_db_service):
        """
        GIVEN: No fetch history for today
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns all defects (nothing to exclude)
        """
        pass
```

### 6.8 API Endpoint Tests - Negative Cases

```python
# File: qm_app/views/jira_views/tests/test_incremental_fetch_api_negative.py

import pytest
from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch, AsyncMock

class TestIncrementalFetchAPINegative(TestCase):
    """Negative/edge case tests for incremental fetch API."""
    
    def setUp(self):
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/details/'
    
    def test_invalid_incremental_param_string(self):
        """
        GIVEN: incremental="invalid_string"
        WHEN: Calling GET /details/?incremental=invalid_string
        THEN: Returns 400 with error message
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_db_service_error_fails_gracefully(self, mock_db_service):
        """
        GIVEN: CustomerDefectDBService.filter_incremental_async raises exception
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns 500 with error, does not crash
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_filter_error_fails_gracefully(self, mock_db_service):
        """
        GIVEN: filter_incremental_async raises exception
        WHEN: Request completes
        THEN: Returns error response, logs exception
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_no_completed_job_returns_404(self, mock_db_service):
        """
        GIVEN: No completed job exists
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns 404 (same behavior as without incremental)
        """
        pass
```

### 6.9 API Endpoint Tests - Edge Cases

```python
# File: qm_app/views/jira_views/tests/test_incremental_fetch_api_edge_cases.py

import pytest
from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch, AsyncMock

class TestIncrementalFetchAPIEdgeCases(TestCase):
    """Edge case tests for incremental fetch API."""
    
    def setUp(self):
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/details/'
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_all_defects_filtered_returns_empty_list(self, mock_db_service):
        """
        GIVEN: All 5 defects already fetched today
        WHEN: Calling GET /details/?incremental=true
        THEN: Returns empty defects list with total=0
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_string_variations(self, mock_db_service):
        """
        GIVEN: Various truthy string values
        WHEN: Calling GET /details/?incremental=True or ?incremental=1
        THEN: Treats as true (case-insensitive)
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_false_string_variations(self, mock_db_service):
        """
        GIVEN: Various falsy string values
        WHEN: Calling GET /details/?incremental=False or ?incremental=0
        THEN: Treats as false
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_large_defect_list_performance(self, mock_db_service):
        """
        GIVEN: 500 defects, 200 previously fetched
        WHEN: Calling GET /details/?incremental=true
        THEN: Completes within acceptable time, returns 300 defects
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_with_owner_id_filter(self, mock_db_service):
        """
        GIVEN: Owner filter applied, incremental=true
        WHEN: Calling GET /details/?owner_id=John&incremental=true
        THEN: Both filters applied correctly
        """
        pass
```

### 6.7 Database Query Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_incremental_fetch_db_query.py

import pytest
from django.test import TestCase
from datetime import datetime
import pytz

class TestIncrementalFetchDBQuery(TestCase):
    """Tests for database queries using CustomerDefectDetails.fetch_timestamp."""
    
    def test_query_with_utc_range(self):
        """
        GIVEN: CustomerDefectDetails records with various fetch_timestamps
        WHEN: Querying with today's UTC range
        THEN: Returns only records within range
        """
        pass
    
    def test_query_with_category_filter(self):
        """
        GIVEN: Records in multiple categories
        WHEN: Querying with category filter
        THEN: Returns only matching category
        """
        pass
    
    def test_query_returns_distinct_keys(self):
        """
        GIVEN: Multiple records with same key but different job_ids
        WHEN: Querying for keys fetched today
        THEN: Returns unique keys (no duplicates)
        """
        pass
    
    def test_empty_result_when_no_matches(self):
        """
        GIVEN: No records with fetch_timestamp in today's range
        WHEN: Querying
        THEN: Returns empty set
        """
        pass
```

### 6.8 Optional Index Migration Test

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_fetch_timestamp_index.py

import pytest
from django.test import TestCase
from django.db import connection

class TestFetchTimestampIndex(TestCase):
    """Tests for optional fetch_timestamp index (if added)."""
    
    def test_index_exists(self):
        """
        GIVEN: Migration for fetch_timestamp index applied
        WHEN: Checking database indexes
        THEN: Index 'idx_fetch_timestamp_category' exists
        """
        pass
    
    def test_query_uses_index(self):
        """
        GIVEN: Index exists
        WHEN: Running EXPLAIN on fetch_timestamp range query
        THEN: Query plan shows index usage
        """
        pass
```

---

## 7. Implementation Order

### Phase 1: Timezone Utilities
1. Add `get_today_utc_range()` to `qm_app/utils/timezone_utils.py`
2. Add `get_today_date()` to `qm_app/utils/timezone_utils.py`
3. Add tests in `qm_app/utils/tests/test_timezone_utils.py`

### Phase 2: Data Models
1. Implement `IncrementalFetchResult` dataclass
2. Add migration for fetch_timestamp index if needed for performance (then use `source .venv/bin/activate` to activate the virtual environment and run `python manage.py migrate`)

### Phase 3: DB Service Enhancement
1. Add `_load_timezone_from_config()` method to CustomerDefectDBService
2. Add `get_defect_keys_in_time_range_async()` method to CustomerDefectDBService
3. Add `get_defect_keys_fetched_today_async()` method to CustomerDefectDBService
4. Add `filter_incremental_async()` method to CustomerDefectDBService

### Phase 4: API Layer
1. Add `incremental` parameter parsing to `get_defect_details`
2. Integrate `CustomerDefectDBService.filter_incremental_async()`
3. Add `incremental_info` to response when `incremental=true`
4. Add error handling for incremental fetch failures

### Phase 5: Documentation
1. Update API documentation into new file for get defects api in qm_app/views/jira_views/docs folder
2. Add change log into  qm_app/docs/features/CUSTOMER_DEFECTS_WORKFLOW.md

---

## 8. File Structure

```
qm_app/
├── utils/
│   ├── timezone_utils.py  # ENHANCE: Add get_today_utc_range(), get_today_date()
│   └── tests/
│       └── test_timezone_utils.py  # NEW: Timezone utility tests
├── models/
│   └── customer_defect_service_model.py  # EXISTING - using fetch_timestamp field
├── migrations/
│   └── XXXX_add_fetch_timestamp_index.py  # OPTIONAL: Index for performance
├── services/
│   └── jira_service/
│       └── customer_defect_service/
│           ├── models/
│           │   └── incremental_fetch_models.py  # NEW: IncrementalFetchResult dataclass
│           ├── tests/
│           │   ├── test_incremental_fetch_retrieval.py
│           │   ├── test_incremental_fetch_filtering.py
│           │   └── test_incremental_fetch_db_query.py
│           └── customer_defect_db_service.py  # ENHANCE: Add incremental fetch methods
├── views/
│   └── jira_views/
│       ├── customer_defect_views.py  # Modify get_defect_details to add incremental param
│       └── tests/
│           ├── test_incremental_fetch_api.py
│           ├── test_incremental_fetch_api_negative.py
│           └── test_incremental_fetch_api_edge_cases.py
```

---

## 9. API Response Examples

### 9.1 Without Incremental (Default)

```json
GET /api/jira/customer-defects/details/

{
    "success": true,
    "total": 10,
    "job_id": "abc123",
    "defects": [
        {"key": "PROJ-001", ...},
        {"key": "PROJ-002", ...}
        // ... all 10 defects
    ]
}
```

### 9.2 With Incremental=true (First Call of Day)

```json
GET /api/jira/customer-defects/details/?incremental=true

{
    "success": true,
    "total": 10,
    "job_id": "abc123",
    "incremental_info": {
        "original_count": 10,
        "filtered_count": 10,
        "excluded_count": 0,
        "fetch_date": "2026-01-10"
    },
    "defects": [
        {"key": "PROJ-001", ...},
        {"key": "PROJ-002", ...}
        // ... all 10 defects (first call, nothing excluded)
    ]
}
```

### 9.3 With Incremental=true (Subsequent Call)

```json
GET /api/jira/customer-defects/details/?incremental=true

{
    "success": true,
    "total": 3,
    "job_id": "abc123",
    "incremental_info": {
        "original_count": 10,
        "filtered_count": 3,
        "excluded_count": 7,
        "fetch_date": "2026-01-10"
    },
    "defects": [
        {"key": "PROJ-008", ...},
        {"key": "PROJ-009", ...},
        {"key": "PROJ-010", ...}
        // Only 3 new defects since last fetch
    ]
}
```

---

## 10. Appendix: Sequence Diagram

```
┌───────┐       ┌──────────────────┐       ┌────────────────────┐       ┌────────────────────┐
│Client │       │customer_defect_  │       │CustomerDefectDB    │       │timezone_utils.py   │
│       │       │views.py          │       │Service             │       │                    │
└───┬───┘       └────────┬─────────┘       └─────────┬──────────┘       └─────────┬──────────┘
    │                    │                           │                            │
    │ GET /details/      │                           │                            │
    │ ?incremental=true  │                           │                            │
    │───────────────────>│                           │                            │
    │                    │                           │                            │
    │                    │  get_latest_job_async()   │                            │
    │                    │──────────────────────────>│                            │
    │                    │                           │                            │
    │                    │  get_defects_by_job()     │                            │
    │                    │──────────────────────────>│                            │
    │                    │<──────────────────────────│                            │
    │                    │      [10 defects]         │                            │
    │                    │                           │                            │
    │                    │  filter_incremental_async()                            │
    │                    │──────────────────────────>│                            │
    │                    │                           │  get_today_utc_range()     │
    │                    │                           │───────────────────────────>│
    │                    │                           │<───────────────────────────│
    │                    │                           │                            │
    │                    │                           │  get_today_date()          │
    │                    │                           │───────────────────────────>│
    │                    │                           │<───────────────────────────│
    │                    │<──────────────────────────│                            │
    │                    │  IncrementalFetchResult   │                            │
    │                    │  (7 filtered defects)     │                            │
    │                    │                           │                            │
    │<───────────────────│                           │                            │
    │  {defects: [...],  │                           │                            │
    │   total: 7,        │                           │                            │
    │   incremental_info}│                           │                            │
    │                    │                           │                            │
```

---

**Document Version:** 1.2  
**Created:** 2026-01-10  
**Last Updated:** 2026-01-10  
**Author:** Claude (TDD Architect)  
**Status:** ✅ **IMPLEMENTED**

**Changes in v1.2:**
- Implementation complete
- All timezone utility tests passing (10 tests)
- All config loading tests passing (3 tests)
- All timezone integration tests passing (2 tests)
- All incremental fetch retrieval tests passing (6 tests)
- All incremental fetch filtering tests passing (9 tests)
- API layer updated with `incremental` parameter support
- Documentation updated (API docs, workflow changelog)

**Changes in v1.1:**
- Removed `IncrementalFetchService` - consolidated into `CustomerDefectDBService`
- Moved timezone utilities to `qm_app/utils/timezone_utils.py`
- Updated test cases to reflect simplified architecture

