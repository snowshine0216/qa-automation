# File: qm_app/services/teams_service/tests/test_teams_defect_model.py
"""
Unit Tests for Teams Defect Notification Data Models

TDD tests for TeamsDefectItem and TeamsDefectNotification dataclasses.
These tests define the expected behavior before implementation.

Test Categories:
    1. TeamsDefectItem creation and validation
    2. TeamsDefectNotification container
    3. Data transformation from API response
    4. URL generation and formatting
"""

import pytest
from datetime import datetime
from typing import Dict, Any

from qm_app.services.teams_service.models.teams_defect_model import (
    TeamsDefectItem,
    TeamsDefectNotification,
    NotificationPriority,
)


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def sample_api_defect() -> Dict[str, Any]:
    """Sample defect data from API response including description."""
    return {
        "key": "BCDA-6788",
        "defect_id": 1,
        "summary": "Dashboard panel not loading correctly",
        "description": "The dashboard panel fails to load when...",  # Should be excluded
        "category": "unscheduled",
        "status": "Open",
        "priority": "High",
        "assignee": "John Doe",
        "reporter": "Jane Smith",
        "proposed_owner": "Shuai, Xiong",
        "new_proposed_owner": None,
        "reason": "Defect relates to dashboard panels area",
        "confidence": 0.95,
        "created": "2025-11-01T10:00:00Z",
        "updated": "2025-11-07T10:00:00Z",
        "issuetype": "Bug",
        "project": "BCDA",
        "labels": ["customer-defect", "dashboard"],
        "components": ["Dashboard"],
        "fix_versions": [],
        "resolution": None,
        "url": "https://jira.example.com/browse/BCDA-6788",
        "affected_customers": "Customer A, Customer B",
    }


@pytest.fixture
def sample_api_defect_minimal() -> Dict[str, Any]:
    """Minimal defect data with only required fields."""
    return {
        "key": "TEST-123",
        "summary": "Test issue",
        "category": "unscheduled",
        "status": "Open",
        "priority": "Medium",
    }


@pytest.fixture
def sample_api_response(sample_api_defect) -> Dict[str, Any]:
    """Full API response from /api/jira/customer-defects/details/."""
    return {
        "success": True,
        "total": 1,
        "job_id": "550e8400-e29b-41d4-a716-446655440000",
        "defects": [sample_api_defect],
    }


@pytest.fixture
def sample_api_response_multiple() -> Dict[str, Any]:
    """API response with multiple defects."""
    return {
        "success": True,
        "total": 3,
        "job_id": "job-123",
        "defects": [
            {
                "key": "BCDA-001",
                "summary": "First issue",
                "description": "Detail 1",
                "category": "unscheduled",
                "status": "Open",
                "priority": "High",
                "proposed_owner": "Shuai, Xiong",
            },
            {
                "key": "BCDA-002",
                "summary": "Second issue",
                "description": "Detail 2",
                "category": "unscheduled",
                "status": "In Progress",
                "priority": "Medium",
                "proposed_owner": "Lingping, Zhu",
            },
            {
                "key": "BCDA-003",
                "summary": "Third issue",
                "description": "Detail 3",
                "category": "unscheduled",
                "status": "Open",
                "priority": "Low",
                "proposed_owner": "Shuai, Xiong",  # Duplicate owner
            },
        ],
    }


# =============================================================================
# TestTeamsDefectItem
# =============================================================================


class TestTeamsDefectItem:
    """Test TeamsDefectItem dataclass."""

    def test_from_api_response_excludes_description(self, sample_api_defect):
        """
        GIVEN: API response containing 'description' field
        WHEN: Creating TeamsDefectItem from response
        THEN: 'description' is NOT included in the result
        """
        item = TeamsDefectItem.from_api_response(sample_api_defect)

        # Verify description is not an attribute
        assert not hasattr(item, 'description')

        # Verify description is not in to_dict output
        item_dict = item.to_dict()
        assert 'description' not in item_dict

    def test_from_api_response_includes_all_required_fields(self, sample_api_defect):
        """
        GIVEN: Complete API response with all fields
        WHEN: Creating TeamsDefectItem
        THEN: All non-excluded fields are correctly mapped
        """
        item = TeamsDefectItem.from_api_response(sample_api_defect)

        assert item.key == "BCDA-6788"
        assert item.summary == "Dashboard panel not loading correctly"
        assert item.category == "unscheduled"
        assert item.status == "Open"
        assert item.priority == "High"
        assert item.assignee == "John Doe"
        assert item.reporter == "Jane Smith"
        assert item.proposed_owner == "Shuai, Xiong"
        assert item.new_proposed_owner is None
        assert item.reason == "Defect relates to dashboard panels area"
        assert item.confidence == 0.95
        assert item.created == "2025-11-01T10:00:00Z"
        assert item.updated == "2025-11-07T10:00:00Z"
        assert item.issuetype == "Bug"
        assert item.project == "BCDA"
        assert item.labels == ["customer-defect", "dashboard"]
        assert item.components == ["Dashboard"]
        assert item.url == "https://jira.example.com/browse/BCDA-6788"
        assert item.affected_customers == "Customer A, Customer B"

    def test_from_api_response_handles_missing_optional_fields(self, sample_api_defect_minimal):
        """
        GIVEN: API response with only required fields
        WHEN: Creating TeamsDefectItem
        THEN: Optional fields default to None or empty list
        """
        item = TeamsDefectItem.from_api_response(sample_api_defect_minimal)

        assert item.key == "TEST-123"
        assert item.summary == "Test issue"
        assert item.category == "unscheduled"
        assert item.status == "Open"
        assert item.priority == "Medium"

        # Optional fields should have default values
        assert item.assignee is None
        assert item.reporter is None
        assert item.proposed_owner is None
        assert item.new_proposed_owner is None
        assert item.reason is None
        assert item.confidence is None
        assert item.created is None
        assert item.updated is None
        assert item.issuetype is None
        assert item.project is None
        assert item.labels == []
        assert item.components == []
        assert item.url is None
        assert item.affected_customers is None

    def test_get_effective_owner_prefers_new_proposed_owner(self):
        """
        GIVEN: Defect with both proposed_owner and new_proposed_owner
        WHEN: Calling get_effective_owner()
        THEN: Returns new_proposed_owner (takes precedence)
        """
        item = TeamsDefectItem(
            key="TEST-1",
            summary="Test",
            category="unscheduled",
            status="Open",
            priority="High",
            proposed_owner="Original Owner",
            new_proposed_owner="New Owner",
        )

        assert item.get_effective_owner() == "New Owner"

    def test_get_effective_owner_falls_back_to_proposed_owner(self):
        """
        GIVEN: Defect with only proposed_owner (no new_proposed_owner)
        WHEN: Calling get_effective_owner()
        THEN: Returns proposed_owner
        """
        item = TeamsDefectItem(
            key="TEST-1",
            summary="Test",
            category="unscheduled",
            status="Open",
            priority="High",
            proposed_owner="Original Owner",
            new_proposed_owner=None,
        )

        assert item.get_effective_owner() == "Original Owner"

    def test_get_effective_owner_returns_none_when_no_owner(self):
        """
        GIVEN: Defect with neither proposed_owner nor new_proposed_owner
        WHEN: Calling get_effective_owner()
        THEN: Returns None
        """
        item = TeamsDefectItem(
            key="TEST-1",
            summary="Test",
            category="unscheduled",
            status="Open",
            priority="High",
            proposed_owner=None,
            new_proposed_owner=None,
        )

        assert item.get_effective_owner() is None

    def test_to_dict_serialization(self, sample_api_defect):
        """
        GIVEN: Populated TeamsDefectItem
        WHEN: Calling to_dict()
        THEN: Returns correct dictionary structure
        """
        item = TeamsDefectItem.from_api_response(sample_api_defect)
        result = item.to_dict()

        assert isinstance(result, dict)
        assert result['key'] == "BCDA-6788"
        assert result['summary'] == "Dashboard panel not loading correctly"
        assert result['category'] == "unscheduled"
        assert result['labels'] == ["customer-defect", "dashboard"]

        # Verify description is NOT in dict
        assert 'description' not in result

    def test_get_jira_url_generates_correct_url(self):
        """
        GIVEN: TeamsDefectItem with key='BCDA-6788'
              Base URL from JiraBaseService.get_jira_server_info() = 'https://strategyagile.atlassian.net'
        WHEN: Calling get_jira_url(base_url)
        THEN: Returns 'https://strategyagile.atlassian.net/browse/BCDA-6788'
        """
        item = TeamsDefectItem(
            key="BCDA-6788",
            summary="Test",
            category="unscheduled",
            status="Open",
            priority="High",
        )

        base_url = "https://strategyagile.atlassian.net"
        result = item.get_jira_url(base_url)

        assert result == "https://strategyagile.atlassian.net/browse/BCDA-6788"

    def test_get_jira_url_with_jira_base_service(self):
        """
        GIVEN: TeamsDefectItem with key='PROJ-123'
              JiraBaseService.get_jira_server_info() returns {'baseUrl': 'https://jira.company.com'}
        WHEN: Calling get_jira_url(jira_service.get_jira_server_info().get('baseUrl'))
        THEN: Returns 'https://jira.company.com/browse/PROJ-123'
        """
        item = TeamsDefectItem(
            key="PROJ-123",
            summary="Test",
            category="unscheduled",
            status="Open",
            priority="High",
        )

        # Simulate JiraBaseService.get_jira_server_info() return value
        server_info = {'baseUrl': 'https://jira.company.com'}
        base_url = server_info.get('baseUrl')

        result = item.get_jira_url(base_url)

        assert result == "https://jira.company.com/browse/PROJ-123"

    def test_get_jira_url_strips_trailing_slash(self):
        """
        GIVEN: TeamsDefectItem with key='TEST-456'
              Base URL with trailing slash: 'https://jira.example.com/'
        WHEN: Calling get_jira_url(base_url)
        THEN: Returns 'https://jira.example.com/browse/TEST-456' (no double slash)
        """
        item = TeamsDefectItem(
            key="TEST-456",
            summary="Test",
            category="unscheduled",
            status="Open",
            priority="High",
        )

        base_url = "https://jira.example.com/"
        result = item.get_jira_url(base_url)

        assert result == "https://jira.example.com/browse/TEST-456"
        assert "//" not in result.replace("https://", "")

    def test_get_key_as_link_returns_markdown_format(self):
        """
        GIVEN: TeamsDefectItem with key='BCDA-6788'
              Base URL from JiraBaseService: 'https://strategyagile.atlassian.net'
        WHEN: Calling get_key_as_link(base_url)
        THEN: Returns '[BCDA-6788](https://strategyagile.atlassian.net/browse/BCDA-6788)'
        """
        item = TeamsDefectItem(
            key="BCDA-6788",
            summary="Test",
            category="unscheduled",
            status="Open",
            priority="High",
        )

        base_url = "https://strategyagile.atlassian.net"
        result = item.get_key_as_link(base_url)

        expected = "[BCDA-6788](https://strategyagile.atlassian.net/browse/BCDA-6788)"
        assert result == expected


# =============================================================================
# TestTeamsDefectNotification
# =============================================================================


class TestTeamsDefectNotification:
    """Test TeamsDefectNotification container."""

    def test_from_api_response_creates_notification(self, sample_api_response):
        """
        GIVEN: Full API response with multiple defects
        WHEN: Creating TeamsDefectNotification
        THEN: All defects are converted to TeamsDefectItem
        """
        notification = TeamsDefectNotification.from_api_response(sample_api_response)

        assert notification.job_id == "550e8400-e29b-41d4-a716-446655440000"
        assert notification.total == 1
        assert len(notification.defects) == 1

        # Verify defect is properly converted
        defect = notification.defects[0]
        assert isinstance(defect, TeamsDefectItem)
        assert defect.key == "BCDA-6788"

    def test_from_api_response_empty_defects(self):
        """
        GIVEN: API response with empty defects list
        WHEN: Creating TeamsDefectNotification
        THEN: Returns notification with empty defects list, total=0
        """
        api_response = {
            "success": True,
            "total": 0,
            "job_id": "empty-job",
            "defects": [],
        }

        notification = TeamsDefectNotification.from_api_response(api_response)

        assert notification.job_id == "empty-job"
        assert notification.total == 0
        assert notification.defects == []

    def test_get_owners_to_notify_returns_unique_owners(self, sample_api_response_multiple):
        """
        GIVEN: Multiple defects with some duplicate owners
        WHEN: Calling get_owners_to_notify()
        THEN: Returns unique list of owner names
        """
        notification = TeamsDefectNotification.from_api_response(sample_api_response_multiple)

        owners = notification.get_owners_to_notify()

        # Should have 2 unique owners (Shuai appears twice, Lingping once)
        assert len(owners) == 2
        assert "Shuai, Xiong" in owners
        assert "Lingping, Zhu" in owners

    def test_get_owners_to_notify_excludes_none_owners(self):
        """
        GIVEN: Defects with some having no owner
        WHEN: Calling get_owners_to_notify()
        THEN: None values are excluded from result
        """
        api_response = {
            "success": True,
            "total": 2,
            "job_id": "job-123",
            "defects": [
                {
                    "key": "TEST-1",
                    "summary": "Issue with owner",
                    "category": "unscheduled",
                    "status": "Open",
                    "priority": "High",
                    "proposed_owner": "John Doe",
                },
                {
                    "key": "TEST-2",
                    "summary": "Issue without owner",
                    "category": "unscheduled",
                    "status": "Open",
                    "priority": "Medium",
                    # No proposed_owner
                },
            ],
        }

        notification = TeamsDefectNotification.from_api_response(api_response)
        owners = notification.get_owners_to_notify()

        assert len(owners) == 1
        assert "John Doe" in owners
        assert None not in owners

    def test_description_not_in_serialized_output(self, sample_api_response):
        """
        GIVEN: API response with description in each defect
        WHEN: Creating notification and serializing to dict
        THEN: 'description' key does NOT appear anywhere in output
        """
        notification = TeamsDefectNotification.from_api_response(sample_api_response)
        result = notification.to_dict()

        # Check top level
        assert 'description' not in result

        # Check each defect in serialized output
        for defect_dict in result['defects']:
            assert 'description' not in defect_dict

    def test_to_dict_serialization(self, sample_api_response):
        """
        GIVEN: Populated TeamsDefectNotification
        WHEN: Calling to_dict()
        THEN: Returns correct dictionary structure
        """
        notification = TeamsDefectNotification.from_api_response(sample_api_response)
        result = notification.to_dict()

        assert isinstance(result, dict)
        assert result['job_id'] == "550e8400-e29b-41d4-a716-446655440000"
        assert result['total'] == 1
        assert 'defects' in result
        assert isinstance(result['defects'], list)
        assert len(result['defects']) == 1

    def test_category_preserved_from_defects(self, sample_api_response):
        """
        GIVEN: API response with category in defects
        WHEN: Creating TeamsDefectNotification
        THEN: Category is preserved for each defect
        """
        notification = TeamsDefectNotification.from_api_response(sample_api_response)

        assert notification.defects[0].category == "unscheduled"


# =============================================================================
# TestNotificationPriority
# =============================================================================


class TestNotificationPriority:
    """Test NotificationPriority enum."""

    def test_priority_enum_values(self):
        """
        GIVEN: NotificationPriority enum
        WHEN: Accessing enum values
        THEN: Returns expected string values
        """
        assert NotificationPriority.CRITICAL.value == "critical"
        assert NotificationPriority.HIGH.value == "high"
        assert NotificationPriority.MEDIUM.value == "medium"
        assert NotificationPriority.LOW.value == "low"

    def test_priority_enum_is_string(self):
        """
        GIVEN: NotificationPriority enum
        WHEN: Using in string context
        THEN: Behaves as string
        """
        priority = NotificationPriority.HIGH
        assert str(priority.value) == "high"


# =============================================================================
# Edge Case Tests
# =============================================================================


class TestTeamsDefectModelEdgeCases:
    """Test edge cases and error handling for defect models."""

    def test_defect_with_null_values(self):
        """
        GIVEN: Defect with many null/None fields
        WHEN: Converting to TeamsDefectItem
        THEN: Handles gracefully, no exceptions
        """
        defect_data = {
            "key": "NULL-TEST",
            "summary": None,  # Even required field as None
            "category": None,
            "status": None,
            "priority": None,
        }

        # Should not raise exception
        item = TeamsDefectItem.from_api_response(defect_data)

        assert item.key == "NULL-TEST"
        assert item.summary == ""  # Default to empty string
        assert item.category == ""
        assert item.status == ""

    def test_special_characters_in_summary(self):
        """
        GIVEN: Defect summary with special chars (<, >, &, quotes)
        WHEN: Creating TeamsDefectItem
        THEN: Characters are preserved correctly
        """
        defect_data = {
            "key": "SPECIAL-1",
            "summary": 'Test <script>alert("XSS")</script> & more',
            "category": "unscheduled",
            "status": "Open",
            "priority": "High",
        }

        item = TeamsDefectItem.from_api_response(defect_data)

        # Characters should be preserved as-is in the model
        # (escaping handled at card building time)
        assert "<script>" in item.summary
        assert "&" in item.summary

    def test_unicode_in_owner_name(self):
        """
        GIVEN: Owner name with unicode characters (e.g., Chinese names)
        WHEN: Creating TeamsDefectItem
        THEN: Unicode is preserved correctly
        """
        defect_data = {
            "key": "UNICODE-1",
            "summary": "Test issue",
            "category": "unscheduled",
            "status": "Open",
            "priority": "High",
            "proposed_owner": "张伟",  # Chinese characters
        }

        item = TeamsDefectItem.from_api_response(defect_data)

        assert item.proposed_owner == "张伟"
        assert item.get_effective_owner() == "张伟"

    def test_very_long_summary(self):
        """
        GIVEN: Defect with extremely long summary (500+ chars)
        WHEN: Creating TeamsDefectItem
        THEN: Full summary is preserved in model
        """
        long_summary = "A" * 600  # 600 character summary

        defect_data = {
            "key": "LONG-1",
            "summary": long_summary,
            "category": "unscheduled",
            "status": "Open",
            "priority": "High",
        }

        item = TeamsDefectItem.from_api_response(defect_data)

        # Model should preserve full summary
        # (truncation is handled at card building time)
        assert len(item.summary) == 600

    def test_empty_key(self):
        """
        GIVEN: Defect with empty or missing key
        WHEN: Creating TeamsDefectItem
        THEN: Uses empty string as default
        """
        defect_data = {
            "summary": "No key issue",
            "category": "unscheduled",
            "status": "Open",
            "priority": "High",
        }

        item = TeamsDefectItem.from_api_response(defect_data)

        assert item.key == ""

    def test_labels_as_string_not_list(self):
        """
        GIVEN: API response with labels as string instead of list
        WHEN: Creating TeamsDefectItem
        THEN: Handles gracefully (may use as-is or convert)
        """
        defect_data = {
            "key": "LABEL-1",
            "summary": "Test",
            "category": "unscheduled",
            "status": "Open",
            "priority": "High",
            "labels": "single-label",  # String instead of list
        }

        item = TeamsDefectItem.from_api_response(defect_data)

        # Should handle gracefully - implementation can decide behavior
        # Either keep as string or convert to list
        assert item.labels is not None

    def test_notification_with_mixed_owners(self):
        """
        GIVEN: Multiple defects with new_proposed_owner and proposed_owner mix
        WHEN: Getting effective owners
        THEN: Correctly prioritizes new_proposed_owner
        """
        api_response = {
            "success": True,
            "total": 2,
            "job_id": "mixed-job",
            "defects": [
                {
                    "key": "MIX-1",
                    "summary": "Has new owner",
                    "category": "unscheduled",
                    "status": "Open",
                    "priority": "High",
                    "proposed_owner": "Old Owner",
                    "new_proposed_owner": "New Owner",
                },
                {
                    "key": "MIX-2",
                    "summary": "Only proposed owner",
                    "category": "unscheduled",
                    "status": "Open",
                    "priority": "Medium",
                    "proposed_owner": "Original Owner",
                },
            ],
        }

        notification = TeamsDefectNotification.from_api_response(api_response)

        assert notification.defects[0].get_effective_owner() == "New Owner"
        assert notification.defects[1].get_effective_owner() == "Original Owner"
