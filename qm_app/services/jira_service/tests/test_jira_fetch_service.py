"""
Unit tests for JiraFetchService.

Tests:
- Service initialization
- JQL building methods
- Issue processing methods
- Comment filtering logic
- Request parameter resolution

Run tests:
    pytest qm_app/services/jira_service/tests/test_jira_fetch_service.py -v
"""

import pytest
from datetime import datetime
from unittest.mock import patch

from qm_app.services.jira_service.jira_fetch_service import JiraFetchService
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest
)


class TestServiceInitialization:
    """Tests for service initialization."""

    @patch('qm_app.services.jira_service.jira_base_service.JIRA')
    def test_default_initialization(self, mock_jira):
        """Verify service initializes with default config."""
        mock_jira.return_value.server_info.return_value = {'version': '8.0.0'}
        service = JiraFetchService()
        assert service is not None
        assert service._config is not None

    @patch('qm_app.services.jira_service.jira_base_service.JIRA')
    def test_config_loaded_from_yaml(self, mock_jira):
        """Verify configuration is loaded from jira_service.yaml."""
        mock_jira.return_value.server_info.return_value = {'version': '8.0.0'}
        service = JiraFetchService()
        assert service._config.jql.non_customer_template is not None
        assert service._config.jql.customer_template is not None
        assert service._config.status.closed_statuses is not None


class TestJQLBuilding:
    """Tests for JQL query building using config templates."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_base_service.JIRA') as mock_jira:
            mock_jira.return_value.server_info.return_value = {'version': '8.0.0'}
            return JiraFetchService()

    def test_build_non_customer_jql(self, service):
        """Verify non-customer JQL uses template from config."""
        jql = service._build_non_customer_jql(
            user_email="xuyin@microstrategy.com",
            start_date="2026-01-01",
            end_date="2026-01-10"
        )
        assert "xuyin@microstrategy.com" in jql
        assert "2026-01-01" in jql
        assert "2026-01-10" in jql
        assert '"Affected Customers[Paragraph]" IS EMPTY' in jql

    def test_build_customer_jql(self, service):
        """Verify customer JQL uses template from config."""
        jql = service._build_customer_jql(
            user_email="xuyin@microstrategy.com",
            start_date="2026-01-01",
            end_date="2026-01-10"
        )
        assert "xuyin@microstrategy.com" in jql
        assert '"Affected Customers[Paragraph]" IS NOT EMPTY' in jql

    def test_format_date_for_jql(self, service):
        """Verify date formatting for JQL."""
        dt = datetime(2026, 1, 15, 10, 30, 0)
        result = service._format_date_for_jql(dt)
        assert result == "2026-01-15"


class TestIssueProcessing:
    """Tests for issue processing methods."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_base_service.JIRA') as mock_jira:
            mock_jira.return_value.server_info.return_value = {'version': '8.0.0'}
            return JiraFetchService()

    def test_is_issue_closed_for_closed_status(self, service):
        """Test issue closed detection for closed statuses."""
        for status in service._config.status.closed_statuses:
            assert service._is_issue_closed(status) is True

    def test_is_issue_closed_for_open_status(self, service):
        """Test issue closed detection for open statuses."""
        assert service._is_issue_closed("Open") is False
        assert service._is_issue_closed("In Progress") is False
        assert service._is_issue_closed("To Do") is False

    def test_get_user_comments_filters_by_user_and_time(self, service):
        """Test filtering comments by user and time range."""
        mock_comments = [
            {
                'author': {'emailAddress': 'user@example.com'},
                'body': 'Comment 1',
                'created': '2026-01-05T10:00:00.000+0000'
            },
            {
                'author': {'emailAddress': 'other@example.com'},
                'body': 'Other comment',
                'created': '2026-01-05T11:00:00.000+0000'
            },
            {
                'author': {'emailAddress': 'user@example.com'},
                'body': 'Comment outside range',
                'created': '2025-12-15T10:00:00.000+0000'
            },
        ]
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {
                'comment': {'comments': mock_comments}
            }
        }

        comments = service._get_user_comments(
            issue=mock_issue,
            user_email='user@example.com',
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10)
        )

        assert len(comments) == 1
        assert 'Comment 1' in comments

    def test_get_user_comments_case_insensitive_email(self, service):
        """Test email matching is case-insensitive."""
        mock_comments = [
            {
                'author': {'emailAddress': 'USER@example.com'},
                'body': 'Upper case email',
                'created': '2026-01-05T10:00:00.000+0000'
            },
        ]
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {'comment': {'comments': mock_comments}}
        }

        comments = service._get_user_comments(
            issue=mock_issue,
            user_email='user@example.com',  # lowercase
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10)
        )

        assert len(comments) == 1

    def test_get_user_comments_respects_limit(self, service):
        """Test comment limit is respected."""
        mock_comments = [
            {
                'author': {'emailAddress': 'user@example.com'},
                'body': f'Comment {i}',
                'created': f'2026-01-0{i + 1}T10:00:00.000+0000'
            }
            for i in range(10)
        ]
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {'comment': {'comments': mock_comments}}
        }

        comments = service._get_user_comments(
            issue=mock_issue,
            user_email='user@example.com',
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10),
            limit=3
        )

        assert len(comments) == 3

    def test_extract_issue_activity_from_dict(self, service):
        """Test extracting activity from dict-format issue."""
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {
                'summary': 'Test Issue',
                'description': 'Test description',
                'status': {'name': 'Open'},
                'reporter': {'emailAddress': 'reporter@example.com'},
                'assignee': {'emailAddress': 'assignee@example.com'},
                'updated': '2026-01-05T10:00:00.000+0000',
                'comment': {'comments': []}
            }
        }

        activity = service._extract_issue_activity(
            issue=mock_issue,
            user_email='user@example.com',
            category=IssueCategory.NON_CUSTOMER,
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10)
        )

        assert activity.issue_key == 'PROJ-123'
        assert activity.summary == 'Test Issue'
        assert activity.status == 'Open'
        assert activity.is_closed is False
        assert activity.reporter == 'reporter@example.com'
        assert activity.assignee == 'assignee@example.com'


class TestRequestParamResolution:
    """Tests for request parameter resolution."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_base_service.JIRA') as mock_jira:
            mock_jira.return_value.server_info.return_value = {'version': '8.0.0'}
            return JiraFetchService()

    def test_resolve_default_time_range(self, service):
        """Verify default time range is today in specified timezone, converted to UTC."""
        request = JiraActivitySummaryRequest(timezone='Asia/Shanghai')

        with patch.object(service, '_get_default_users', return_value=['user@example.com']):
            start, end, users = service._resolve_request_params(request)

        # The returned times are in UTC (converted from Shanghai's today)
        # Verify they are valid datetime objects with UTC timezone
        assert start is not None
        assert end is not None
        assert start.tzinfo is not None
        assert end.tzinfo is not None
        # End time should be after start time
        assert end > start

    def test_resolve_explicit_time_range(self, service):
        """Verify explicit time range is preserved."""
        request = JiraActivitySummaryRequest(
            start_time=datetime(2026, 1, 1, 0, 0, 0),
            end_time=datetime(2026, 1, 10, 23, 59, 59)
        )

        with patch.object(service, '_get_default_users', return_value=['user@example.com']):
            start, end, users = service._resolve_request_params(request)

        assert start.day == 1
        assert end.day == 10

    def test_resolve_explicit_user_list(self, service):
        """Verify explicit user list is preserved."""
        request = JiraActivitySummaryRequest(
            user_list=['custom@example.com', 'another@example.com']
        )

        # _get_default_users should not be called when user_list is provided
        start, end, users = service._resolve_request_params(request)

        assert len(users) == 2
        assert 'custom@example.com' in users


class TestLatestUpdateExtraction:
    """Tests for latest update extraction from custom field."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_base_service.JIRA') as mock_jira:
            mock_jira.return_value.server_info.return_value = {'version': '8.0.0'}
            return JiraFetchService()

    def test_get_latest_update_with_custom_field(self, service):
        """Test extracting latest update from custom field."""
        field_id = service._config.status.latest_status_field_id
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {
                field_id: 'Latest status: Fixed in build 123'
            }
        }

        result = service._get_latest_update(mock_issue)
        assert result == 'Latest status: Fixed in build 123'

    def test_get_latest_update_missing_field(self, service):
        """Test handling when custom field is missing."""
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {}
        }

        result = service._get_latest_update(mock_issue)
        assert result is None


class TestDescriptionTruncation:
    """Tests for description truncation in issue extraction."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_base_service.JIRA') as mock_jira:
            mock_jira.return_value.server_info.return_value = {'version': '8.0.0'}
            return JiraFetchService()

    def test_long_description_is_truncated(self, service):
        """Verify long descriptions are truncated."""
        long_desc = "A" * 5000
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {
                'summary': 'Test Issue',
                'description': long_desc,
                'status': {'name': 'Open'},
                'comment': {'comments': []}
            }
        }

        activity = service._extract_issue_activity(
            issue=mock_issue,
            user_email='user@example.com',
            category=IssueCategory.NON_CUSTOMER,
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10)
        )

        max_len = service._config.fetching.max_description_length
        assert len(activity.description) <= max_len + 3  # +3 for "..."
        assert activity.description.endswith("...")

    def test_short_description_unchanged(self, service):
        """Verify short descriptions are not truncated."""
        short_desc = "Short description"
        mock_issue = {
            'key': 'PROJ-123',
            'fields': {
                'summary': 'Test Issue',
                'description': short_desc,
                'status': {'name': 'Open'},
                'comment': {'comments': []}
            }
        }

        activity = service._extract_issue_activity(
            issue=mock_issue,
            user_email='user@example.com',
            category=IssueCategory.NON_CUSTOMER,
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10)
        )

        assert activity.description == short_desc
        assert "..." not in activity.description
