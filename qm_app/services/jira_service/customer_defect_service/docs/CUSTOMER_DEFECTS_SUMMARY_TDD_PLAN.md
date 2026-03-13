# Customer Defects Summary - TDD Implementation Plan

## Overview

This document outlines the TDD implementation plan for the Customer Defects Summary feature, which calculates QE owner processing statistics for customer defects.

**Key Features:**
- Retrieve defects from `qm_app_customer_defect_details` within configurable days offset
- Deduplicate defects by key within each category
- Fetch fresh comments and status from Jira
- Calculate per-QE owner statistics based on label matching
- Expose summary via REST API

---

## 1. Configuration Schema

### 1.1 Changes to `config/customer_defect_config.yaml`

```yaml
# ============================================================================
# Customer Defects Summary Configuration
# ============================================================================

# Summary retrieval settings
summary:
  days_offset: 7                    # Configurable lookback period
  label_suffix: "Q1"                # Change each quarter: Q1, Q2, Q3, Q4
  categories:
    - "unscheduled"
    - "requires_rca"
  # Examples with suffix="Q1" and corp_account="xuyin":
  #   - unscheduled: xuyin_Q1
  #   - requires_rca: xuyin_Q1_rca
  label_patterns:
    # Pattern for unscheduled processing: e.g., xuyin_Q1, xuyin_q1
    unscheduled: "{corp_account}_{suffix}"
    # Pattern for RCA processing: e.g., xuyin_Q1_rca, xuyin_q1_rca  
    requires_rca: "{corp_account}_{suffix}_rca"
  
  # Whether to always fetch fresh data from Jira
  fetch_fresh_from_jira: true
```

---

## 2. Data Models

### 2.1 Summary Data Classes

```python
# File: qm_app/services/jira_service/customer_defect_service/models/summary_models.py

from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime

@dataclass
class OwnerCategorySummary:
    """Summary for a single category for one owner."""
    category: str
    count: int = 0
    defect_keys: List[str] = field(default_factory=list)

@dataclass
class OwnerSummary:
    """Complete summary for a single QE owner."""
    owner_name: str
    owner_email: str
    corp_account: str  # Part before @ in email
    total_processed: int = 0
    unscheduled_count: int = 0
    requires_rca_count: int = 0
    category_breakdown: Dict[str, OwnerCategorySummary] = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "owner_name": self.owner_name,
            "owner_email": self.owner_email,
            "corp_account": self.corp_account,
            "total_processed": self.total_processed,
            "unscheduled_count": self.unscheduled_count,
            "requires_rca_count": self.requires_rca_count,
            "category_breakdown": {
                cat: {"count": summary.count, "defect_keys": summary.defect_keys}
                for cat, summary in self.category_breakdown.items()
            }
        }

@dataclass
class DefectsSummaryResult:
    """Complete summary result containing all owners."""
    generated_at: datetime
    days_offset: int
    total_defects: int
    unique_defects: int  # After deduplication
    owner_summaries: List[OwnerSummary] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "generated_at": self.generated_at.isoformat(),
            "days_offset": self.days_offset,
            "total_defects": self.total_defects,
            "unique_defects": self.unique_defects,
            "owner_summaries": [s.to_dict() for s in self.owner_summaries],
            "errors": self.errors
        }
```

---

## 3. Service Layer - Stub Functions

### 3.1 CustomerDefectSummaryService

```python
# File: qm_app/services/jira_service/customer_defect_service/customer_defect_summary_service.py

from typing import List, Dict, Set, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass

class CustomerDefectSummaryService:
    """
    Service for generating customer defect processing summaries.
    
    Responsibilities:
    - Retrieve defects within configured time window
    - Deduplicate defects by key per category
    - Fetch fresh data from Jira
    - Match labels to QE owners
    - Generate summary statistics
    """
    
    def __init__(self):
        """Initialize with required services."""
        # TODO: Initialize CustomerDefectDBService
        # TODO: Initialize JiraBaseService
        # TODO: Initialize TeamOwnerService
        # TODO: Initialize ConfigurationService
        pass
    
    def _load_config(self) -> dict:
        """Load summary configuration from customer_defect_config.yaml."""
        pass
    
    def _get_days_offset(self) -> int:
        """Get configured days offset (default: 7)."""
        pass
    
    def _get_cutoff_timestamp(self) -> datetime:
        """Calculate cutoff timestamp based on days_offset."""
        pass
    
    async def get_defects_within_window_async(
        self,
        days_offset: Optional[int] = None
    ) -> List['CustomerDefectDetails']:
        """
        Retrieve defects from DB within the time window.
        
        Filters by fetch_timestamp >= (now - days_offset).
        """
        pass
    
    def deduplicate_defects_by_category(
        self,
        defects: List['CustomerDefectDetails']
    ) -> Dict[str, Set[str]]:
        """
        Deduplicate defects by key within each category.
        
        Returns:
            Dict mapping category -> set of unique defect keys
        """
        pass
    
    async def fetch_fresh_jira_data_async(
        self,
        defect_keys: Set[str]
    ) -> Dict[str, 'JiraIssue']:
        """
        Fetch fresh comments and status from Jira.
        
        Args:
            defect_keys: Set of Jira issue keys to fetch
            
        Returns:
            Dict mapping key -> JiraIssue with fresh data
        """
        pass
    
    def _get_label_suffix(self) -> str:
        """Get configured label suffix (e.g., Q1, Q2, Q3, Q4)."""
        pass
    
    def _extract_corp_account(self, email: str) -> str:
        """Extract corp account from email (part before @)."""
        pass
    
    def _build_label_pattern(
        self,
        corp_account: str,
        category: str,
        suffix: str = None
    ) -> str:
        """
        Build label pattern for matching.
        
        Args:
            corp_account: User's corp account (e.g., "xuyin")
            category: Category type ("unscheduled" or "requires_rca")
            suffix: Label suffix (default: from config, e.g., "Q1")
        
        Examples with suffix="Q1":
            - unscheduled: "xuyin_Q1"
            - requires_rca: "xuyin_Q1_rca"
        """
        pass
    
    def _match_label_to_owner(
        self,
        labels: List[str],
        corp_account: str,
        category: str
    ) -> bool:
        """
        Check if any label matches the owner's pattern for category.
        
        Matching is case-insensitive.
        """
        pass
    
    def calculate_owner_summary(
        self,
        owner_name: str,
        owner_email: str,
        defects_by_category: Dict[str, List['CustomerDefectDetails']],
        fresh_jira_data: Dict[str, 'JiraIssue']
    ) -> 'OwnerSummary':
        """
        Calculate processing summary for a single owner.
        
        Matches labels against owner's corp_account patterns.
        """
        pass
    
    async def generate_summary_async(
        self,
        days_offset: Optional[int] = None,
        categories: Optional[List[str]] = None
    ) -> 'DefectsSummaryResult':
        """
        Generate complete summary for all QE owners.
        
        Main entry point for summary generation.
        
        Steps:
        1. Load config and get time window
        2. Retrieve defects from DB within window
        3. Deduplicate by key per category
        4. Fetch fresh data from Jira
        5. For each owner, match labels and count
        6. Return DefectsSummaryResult
        """
        pass
    
    def reload_config(self) -> None:
        """Reload configuration from YAML."""
        pass
```

---

## 4. Test Cases

### 4.1 Configuration Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_summary_config.py

import pytest
from unittest.mock import patch, MagicMock

class TestSummaryConfiguration:
    """Tests for summary configuration loading."""
    
    def test_load_default_days_offset(self):
        """
        GIVEN: Config with summary.days_offset = 7
        WHEN: Loading configuration
        THEN: Returns 7 as days_offset
        """
        pass
    
    def test_load_custom_days_offset(self):
        """
        GIVEN: Config with summary.days_offset = 14
        WHEN: Loading configuration
        THEN: Returns 14 as days_offset
        """
        pass
    
    def test_load_default_categories(self):
        """
        GIVEN: Config with default categories
        WHEN: Loading configuration
        THEN: Returns ["unscheduled", "requires_rca"]
        """
        pass
    
    def test_load_label_patterns(self):
        """
        GIVEN: Config with label patterns
        WHEN: Loading configuration
        THEN: Returns correct pattern templates
        """
        pass
    
    def test_missing_summary_config_uses_defaults(self):
        """
        GIVEN: Config without summary section
        WHEN: Loading configuration
        THEN: Uses default values (7 days, default categories)
        """
        pass
    
    def test_invalid_days_offset_raises_error(self):
        """
        GIVEN: Config with negative days_offset
        WHEN: Loading configuration
        THEN: Raises ValueError
        """
        pass
```

### 4.2 Data Retrieval Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_summary_data_retrieval.py

import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock

class TestDefectRetrieval:
    """Tests for defect data retrieval within time window."""
    
    @pytest.mark.asyncio
    async def test_get_defects_within_7_days_window(self):
        """
        GIVEN: Defects with fetch_timestamp in last 7 days
        WHEN: Calling get_defects_within_window_async(days_offset=7)
        THEN: Returns only defects within window
        """
        pass
    
    @pytest.mark.asyncio
    async def test_excludes_defects_outside_window(self):
        """
        GIVEN: Mix of defects inside and outside 7-day window
        WHEN: Calling get_defects_within_window_async(days_offset=7)
        THEN: Excludes defects older than 7 days
        """
        pass
    
    @pytest.mark.asyncio
    async def test_includes_today_defects(self):
        """
        GIVEN: Defects fetched today
        WHEN: Calling get_defects_within_window_async(days_offset=7)
        THEN: Includes today's defects
        """
        pass
    
    @pytest.mark.asyncio
    async def test_custom_days_offset(self):
        """
        GIVEN: Defects spanning 14 days
        WHEN: Calling get_defects_within_window_async(days_offset=14)
        THEN: Returns defects within 14-day window
        """
        pass
    
    @pytest.mark.asyncio
    async def test_empty_result_when_no_defects(self):
        """
        GIVEN: No defects in time window
        WHEN: Calling get_defects_within_window_async()
        THEN: Returns empty list
        """
        pass
```

### 4.3 Deduplication Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_summary_deduplication.py

import pytest

class TestDefectDeduplication:
    """Tests for defect deduplication by key per category."""
    
    def test_deduplicate_same_key_same_category(self):
        """
        GIVEN: Two defects with same key in same category
        WHEN: Calling deduplicate_defects_by_category()
        THEN: Returns one unique key for that category
        """
        pass
    
    def test_same_key_different_categories_kept_separate(self):
        """
        GIVEN: Same defect key in "unscheduled" and "requires_rca"
        WHEN: Calling deduplicate_defects_by_category()
        THEN: Key appears in both category sets
        """
        pass
    
    def test_multiple_unique_keys_preserved(self):
        """
        GIVEN: 5 unique defect keys in same category
        WHEN: Calling deduplicate_defects_by_category()
        THEN: All 5 keys preserved in set
        """
        pass
    
    def test_empty_defects_returns_empty_dict(self):
        """
        GIVEN: Empty defects list
        WHEN: Calling deduplicate_defects_by_category()
        THEN: Returns empty dict
        """
        pass
    
    def test_mixed_categories_deduplication(self):
        """
        GIVEN: 10 defects across 2 categories with duplicates
        WHEN: Calling deduplicate_defects_by_category()
        THEN: Each category has correct unique count
        """
        pass
```

### 4.4 Jira Data Fetch Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_summary_jira_fetch.py

import pytest
from unittest.mock import patch, AsyncMock

class TestJiraDataFetch:
    """Tests for fetching fresh data from Jira."""
    
    @pytest.mark.asyncio
    async def test_fetch_fresh_comments_and_status(self):
        """
        GIVEN: Set of defect keys
        WHEN: Calling fetch_fresh_jira_data_async()
        THEN: Returns JiraIssue with updated comments and status
        """
        pass
    
    @pytest.mark.asyncio
    async def test_batch_fetch_multiple_issues(self):
        """
        GIVEN: 20 defect keys
        WHEN: Calling fetch_fresh_jira_data_async()
        THEN: Fetches all issues using batch_get_issues_async
        """
        pass
    
    @pytest.mark.asyncio
    async def test_handles_missing_jira_issue(self):
        """
        GIVEN: Defect key that no longer exists in Jira
        WHEN: Calling fetch_fresh_jira_data_async()
        THEN: Skips missing issue, logs warning
        """
        pass
    
    @pytest.mark.asyncio
    async def test_jira_api_error_handling(self):
        """
        GIVEN: Jira API returns error
        WHEN: Calling fetch_fresh_jira_data_async()
        THEN: Logs error, returns partial results
        """
        pass
    
    @pytest.mark.asyncio
    async def test_empty_keys_returns_empty_dict(self):
        """
        GIVEN: Empty set of keys
        WHEN: Calling fetch_fresh_jira_data_async()
        THEN: Returns empty dict without API call
        """
        pass
```

### 4.5 Label Matching Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_summary_label_matching.py

import pytest

class TestCorpAccountExtraction:
    """Tests for extracting corp account from email."""
    
    def test_extract_corp_account_simple(self):
        """
        GIVEN: Email "xuyin@company.com"
        WHEN: Calling _extract_corp_account()
        THEN: Returns "xuyin"
        """
        pass
    
    def test_extract_corp_account_with_dots(self):
        """
        GIVEN: Email "john.doe@company.com"
        WHEN: Calling _extract_corp_account()
        THEN: Returns "john.doe"
        """
        pass
    
    def test_extract_corp_account_invalid_email(self):
        """
        GIVEN: Invalid email "notemail"
        WHEN: Calling _extract_corp_account()
        THEN: Returns original string or raises error
        """
        pass


class TestLabelSuffixConfiguration:
    """Tests for configurable label suffix."""
    
    def test_get_default_label_suffix(self):
        """
        GIVEN: Config with label_suffix = "Q1"
        WHEN: Calling _get_label_suffix()
        THEN: Returns "Q1"
        """
        pass
    
    def test_get_custom_label_suffix(self):
        """
        GIVEN: Config with label_suffix = "Q2"
        WHEN: Calling _get_label_suffix()
        THEN: Returns "Q2"
        """
        pass
    
    def test_missing_label_suffix_uses_default(self):
        """
        GIVEN: Config without label_suffix
        WHEN: Calling _get_label_suffix()
        THEN: Returns "Q1" as default
        """
        pass


class TestLabelPatternBuilding:
    """Tests for building label patterns."""
    
    def test_build_unscheduled_pattern_q1(self):
        """
        GIVEN: corp_account="xuyin", category="unscheduled", suffix="Q1"
        WHEN: Calling _build_label_pattern()
        THEN: Returns "xuyin_Q1"
        """
        pass
    
    def test_build_requires_rca_pattern_q1(self):
        """
        GIVEN: corp_account="xuyin", category="requires_rca", suffix="Q1"
        WHEN: Calling _build_label_pattern()
        THEN: Returns "xuyin_Q1_rca"
        """
        pass
    
    def test_build_unscheduled_pattern_q2(self):
        """
        GIVEN: corp_account="xuyin", category="unscheduled", suffix="Q2"
        WHEN: Calling _build_label_pattern()
        THEN: Returns "xuyin_Q2"
        """
        pass
    
    def test_build_requires_rca_pattern_q3(self):
        """
        GIVEN: corp_account="john", category="requires_rca", suffix="Q3"
        WHEN: Calling _build_label_pattern()
        THEN: Returns "john_Q3_rca"
        """
        pass


class TestLabelMatching:
    """Tests for matching labels to owners."""
    
    def test_match_unscheduled_label_uppercase_q1(self):
        """
        GIVEN: Labels ["xuyin_Q1", "other_label"], suffix="Q1"
        WHEN: Matching for corp_account="xuyin", category="unscheduled"
        THEN: Returns True
        """
        pass
    
    def test_match_unscheduled_label_lowercase_q1(self):
        """
        GIVEN: Labels ["xuyin_q1"], suffix="Q1"
        WHEN: Matching for corp_account="xuyin", category="unscheduled"
        THEN: Returns True (case-insensitive)
        """
        pass
    
    def test_match_rca_label_q1(self):
        """
        GIVEN: Labels ["xuyin_Q1_rca"], suffix="Q1"
        WHEN: Matching for corp_account="xuyin", category="requires_rca"
        THEN: Returns True
        """
        pass
    
    def test_match_q2_label_with_q2_config(self):
        """
        GIVEN: Labels ["xuyin_Q2"], suffix="Q2"
        WHEN: Matching for corp_account="xuyin", category="unscheduled"
        THEN: Returns True
        """
        pass
    
    def test_no_match_q1_label_with_q2_config(self):
        """
        GIVEN: Labels ["xuyin_Q1"], suffix="Q2" (different quarter)
        WHEN: Matching for corp_account="xuyin", category="unscheduled"
        THEN: Returns False (wrong suffix)
        """
        pass
    
    def test_no_match_different_owner(self):
        """
        GIVEN: Labels ["other_Q1"]
        WHEN: Matching for corp_account="xuyin", category="unscheduled"
        THEN: Returns False
        """
        pass
    
    def test_no_match_wrong_category(self):
        """
        GIVEN: Labels ["xuyin_Q1"]
        WHEN: Matching for corp_account="xuyin", category="requires_rca"
        THEN: Returns False (Q1 != Q1_rca)
        """
        pass
    
    def test_match_mixed_case_pattern(self):
        """
        GIVEN: Labels ["XuYin_q1_RCA"]
        WHEN: Matching for corp_account="xuyin", category="requires_rca"
        THEN: Returns True (fully case-insensitive)
        """
        pass
    
    def test_empty_labels_no_match(self):
        """
        GIVEN: Empty labels list
        WHEN: Matching for any owner/category
        THEN: Returns False
        """
        pass
```

### 4.6 Owner Summary Calculation Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_summary_calculation.py

import pytest
from unittest.mock import MagicMock

class TestOwnerSummaryCalculation:
    """Tests for calculating owner summary statistics."""
    
    def test_calculate_summary_single_owner_single_category(self):
        """
        GIVEN: Owner "Xu Yin" with 3 unscheduled defects processed
        WHEN: Calling calculate_owner_summary()
        THEN: Returns OwnerSummary with total=3, unscheduled_count=3
        """
        pass
    
    def test_calculate_summary_multiple_categories(self):
        """
        GIVEN: Owner with 2 unscheduled, 1 requires_rca processed
        WHEN: Calling calculate_owner_summary()
        THEN: Returns total=3, unscheduled=2, requires_rca=1
        """
        pass
    
    def test_calculate_summary_no_processed_defects(self):
        """
        GIVEN: Owner with no matching labels
        WHEN: Calling calculate_owner_summary()
        THEN: Returns OwnerSummary with all counts = 0
        """
        pass
    
    def test_category_breakdown_includes_defect_keys(self):
        """
        GIVEN: Owner processed BCDA-001, BCDA-002 for unscheduled
        WHEN: Calling calculate_owner_summary()
        THEN: category_breakdown includes defect_keys list
        """
        pass
    
    def test_uses_fresh_jira_labels(self):
        """
        GIVEN: Fresh Jira data with updated labels
        WHEN: Calling calculate_owner_summary()
        THEN: Uses labels from fresh data, not DB data
        """
        pass


class TestFullSummaryGeneration:
    """Tests for complete summary generation."""
    
    @pytest.mark.asyncio
    async def test_generate_summary_all_owners(self):
        """
        GIVEN: 5 team owners, 20 defects
        WHEN: Calling generate_summary_async()
        THEN: Returns DefectsSummaryResult with 5 owner summaries
        """
        pass
    
    @pytest.mark.asyncio
    async def test_generate_summary_respects_days_offset(self):
        """
        GIVEN: Custom days_offset=3
        WHEN: Calling generate_summary_async(days_offset=3)
        THEN: Only includes defects from last 3 days
        """
        pass
    
    @pytest.mark.asyncio
    async def test_generate_summary_custom_categories(self):
        """
        GIVEN: Request for only "unscheduled" category
        WHEN: Calling generate_summary_async(categories=["unscheduled"])
        THEN: Only calculates unscheduled counts
        """
        pass
    
    @pytest.mark.asyncio
    async def test_summary_includes_metadata(self):
        """
        GIVEN: Normal execution
        WHEN: Calling generate_summary_async()
        THEN: Result includes generated_at, days_offset, total counts
        """
        pass
    
    @pytest.mark.asyncio
    async def test_summary_handles_jira_errors_gracefully(self):
        """
        GIVEN: Jira API fails for some issues
        WHEN: Calling generate_summary_async()
        THEN: Returns partial results with errors list
        """
        pass
```

### 4.7 API Endpoint Tests

```python
# File: qm_app/views/jira_views/tests/test_customer_defect_summary_api.py

import pytest
from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch, AsyncMock

class TestCustomerDefectSummaryAPI(TestCase):
    """Tests for customer defect summary API endpoint."""
    
    def setUp(self):
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/summary/'
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectSummaryService')
    def test_get_summary_success(self, mock_service):
        """
        GIVEN: Valid request to summary endpoint
        WHEN: GET /api/jira/customer-defects/summary/
        THEN: Returns 200 with summary data
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectSummaryService')
    def test_get_summary_with_days_param(self, mock_service):
        """
        GIVEN: Request with ?days=14
        WHEN: GET /api/jira/customer-defects/summary/?days=14
        THEN: Service called with days_offset=14
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectSummaryService')
    def test_get_summary_with_category_filter(self, mock_service):
        """
        GIVEN: Request with ?category=unscheduled
        WHEN: GET /api/jira/customer-defects/summary/?category=unscheduled
        THEN: Service called with filtered categories
        """
        pass
    
    def test_get_summary_invalid_days_param(self):
        """
        GIVEN: Request with invalid ?days=abc
        WHEN: GET /api/jira/customer-defects/summary/?days=abc
        THEN: Returns 400 Bad Request
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectSummaryService')
    def test_get_summary_service_error(self, mock_service):
        """
        GIVEN: Service raises exception
        WHEN: GET /api/jira/customer-defects/summary/
        THEN: Returns 500 with error message
        """
        pass
    
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectSummaryService')
    def test_get_summary_no_defects(self, mock_service):
        """
        GIVEN: No defects in time window
        WHEN: GET /api/jira/customer-defects/summary/
        THEN: Returns 200 with empty summaries
        """
        pass
```

---

## 5. API Endpoint Design

### 5.1 Endpoint Specification

```
GET /api/jira/customer-defects/summary/
```

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `days` | integer | 7 | Number of days to look back |
| `category` | string | all | Filter by category (unscheduled, requires_rca) |

**Response (200 OK):**
```json
{
    "success": true,
    "generated_at": "2026-01-09T16:30:00+08:00",
    "days_offset": 7,
    "total_defects": 45,
    "unique_defects": 38,
    "owner_summaries": [
        {
            "owner_name": "Xu, Yin",
            "owner_email": "xuyin@company.com",
            "corp_account": "xuyin",
            "total_processed": 5,
            "unscheduled_count": 3,
            "requires_rca_count": 2,
            "category_breakdown": {
                "unscheduled": {
                    "count": 3,
                    "defect_keys": ["BCDA-001", "BCDA-002", "BCDA-003"]
                },
                "requires_rca": {
                    "count": 2,
                    "defect_keys": ["BCDA-004", "BCDA-005"]
                }
            }
        }
    ],
    "errors": []
}
```

### 5.2 View Function Stub

```python
# File: qm_app/views/jira_views/customer_defect_views.py (add to existing file)

@api_view(['GET'])
@permission_classes([AllowAny])
def get_defect_summary(request):
    """
    Get customer defect processing summary by QE owner.
    
    GET /api/jira/customer-defects/summary/
    
    Query Parameters:
    - days: Number of days to look back (default: 7)
    - category: Filter by category (optional)
    
    Response:
    {
        "success": true,
        "generated_at": "2026-01-09T16:30:00+08:00",
        "days_offset": 7,
        "total_defects": 45,
        "unique_defects": 38,
        "owner_summaries": [...]
    }
    """
    try:
        from qm_app.services.jira_service.customer_defect_service.customer_defect_summary_service import (
            CustomerDefectSummaryService
        )
        
        # Parse query parameters
        days = request.GET.get('days', None)
        category = request.GET.get('category', None)
        
        # Validate days parameter
        if days:
            try:
                days = int(days)
                if days <= 0:
                    return create_error_response("days must be positive integer")
            except ValueError:
                return create_error_response("Invalid days parameter")
        
        # Parse categories
        categories = None
        if category:
            categories = [category]
        
        # Generate summary
        service = CustomerDefectSummaryService()
        result = async_to_sync(service.generate_summary_async)(
            days_offset=days,
            categories=categories
        )
        
        return create_success_response(result.to_dict())
        
    except Exception as e:
        logger.error(f"Error generating defect summary: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)
```

### 5.3 URL Configuration

```python
# File: qm_app/urls/customer_defect_api_urls.py (add to existing)

urlpatterns = [
    # ... existing patterns ...
    path('summary/', views.get_defect_summary, name='get_defect_summary'),
]
```

---

## 6. File Structure

```
qm_app/services/jira_service/customer_defect_service/
├── models/
│   └── summary_models.py           # NEW: Data classes
├── customer_defect_summary_service.py  # NEW: Main service
├── tests/
│   ├── test_summary_config.py      # NEW: Config tests
│   ├── test_summary_data_retrieval.py  # NEW: Data retrieval tests
│   ├── test_summary_deduplication.py   # NEW: Deduplication tests
│   ├── test_summary_jira_fetch.py      # NEW: Jira fetch tests
│   ├── test_summary_label_matching.py  # NEW: Label matching tests
│   └── test_summary_calculation.py     # NEW: Calculation tests
└── docs/
    └── CUSTOMER_DEFECTS_SUMMARY_TDD_PLAN.md  # This document

qm_app/views/jira_views/
├── customer_defect_views.py        # MODIFY: Add get_defect_summary
└── tests/
    └── test_customer_defect_summary_api.py  # NEW: API tests

config/
└── customer_defect_config.yaml     # MODIFY: Add summary section
```

---

## 7. Implementation Order

1. **Phase 1: Configuration** (0.5 day)
   - Update `customer_defect_config.yaml` with summary section
   - Write configuration tests
   - Implement config loading

2. **Phase 2: Data Models** (0.5 day)
   - Create `summary_models.py`
   - Write model tests

3. **Phase 3: Data Retrieval & Deduplication** (1 day)
   - Implement DB query with timestamp filter
   - Implement deduplication logic
   - Write corresponding tests

4. **Phase 4: Jira Data Fetch** (0.5 day)
   - Implement fresh data fetch using JiraBaseService
   - Write fetch tests

5. **Phase 5: Label Matching** (1 day)
   - Implement corp account extraction
   - Implement label pattern matching
   - Write comprehensive matching tests

6. **Phase 6: Summary Calculation** (1 day)
   - Implement owner summary calculation
   - Implement full summary generation
   - Write calculation tests

7. **Phase 7: API Endpoint** (0.5 day)
   - Add view function
   - Add URL pattern
   - Write API tests

---

## 8. Dependencies

- `CustomerDefectDBService` - For database queries
- `JiraBaseService` - For fetching fresh Jira data
- `TeamOwnerService` - For getting owner list and emails
- `ConfigurationService` - For loading YAML config

---

*Created: January 9, 2026*
*Author: TDD Architect*
