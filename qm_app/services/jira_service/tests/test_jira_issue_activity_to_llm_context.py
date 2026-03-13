"""
Unit tests for JiraIssueActivity.to_llm_context() priority logic.

Tests the key requirement:
- If latest_update AND user_comments exist, ONLY use those (skip description)
- Focus on user's activity within the specified time range
"""

import pytest
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraIssueActivity,
    IssueCategory
)


class TestToLLMContextPriority:
    """Tests for to_llm_context() content priority selection."""

    def test_priority_both_latest_update_and_comments(self):
        """
        CRITICAL: When both latest_update AND user_comments exist,
        ONLY use these (skip description entirely).
        """
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Bug fix in login module",
            status="Resolved",
            is_closed=True,
            description="This is a very long original description that "
                       "describes the initial bug report and should NOT "
                       "appear in the LLM context when latest_update and "
                       "user_comments are available.",
            latest_update="Fixed by updating the authentication logic. "
                         "RCA: Session token was not being refreshed.",
            user_comments=("Investigated root cause - found token issue.",
                          "Implemented fix and verified in staging.")
        )

        context = issue.to_llm_context()

        # MUST include latest_update and user_comments
        assert "Fixed by updating the authentication logic" in context
        assert "RCA: Session token" in context
        assert "Investigated root cause" in context
        assert "Implemented fix" in context

        # MUST NOT include description when both are present
        assert "very long original description" not in context
        assert "initial bug report" not in context

    def test_priority_only_latest_update(self):
        """When only latest_update exists, use it (skip description)."""
        issue = JiraIssueActivity(
            issue_key="PROJ-456",
            summary="Performance issue",
            status="In Progress",
            is_closed=False,
            description="Original description with lots of details...",
            latest_update="Identified bottleneck in database query. Working on optimization.",
            user_comments=()  # Empty
        )

        context = issue.to_llm_context()

        # MUST include latest_update
        assert "Identified bottleneck" in context

        # Should NOT include description
        assert "Original description" not in context

    def test_priority_only_user_comments(self):
        """When only user_comments exist, include them + truncated description."""
        issue = JiraIssueActivity(
            issue_key="PROJ-789",
            summary="UI alignment issue",
            status="Open",
            is_closed=False,
            description="Short description of the issue.",
            latest_update=None,  # No latest update
            user_comments=("Reproduced the issue on mobile.",
                          "Proposed CSS fix for alignment.")
        )

        context = issue.to_llm_context()

        # MUST include user_comments
        assert "Reproduced the issue" in context
        assert "Proposed CSS fix" in context

        # Should also include description (since no latest_update)
        assert "Short description" in context

    def test_priority_neither_available(self):
        """When neither latest_update nor user_comments, use description."""
        issue = JiraIssueActivity(
            issue_key="PROJ-001",
            summary="New feature request",
            status="Open",
            is_closed=False,
            description="Users want a dark mode option for the dashboard.",
            latest_update=None,
            user_comments=()
        )

        context = issue.to_llm_context()

        # MUST include description as fallback
        assert "dark mode option" in context

    def test_empty_strings_treated_as_not_present(self):
        """Empty strings should be treated as not present."""
        issue = JiraIssueActivity(
            issue_key="PROJ-002",
            summary="Test issue",
            status="Open",
            description="Should appear in context",
            latest_update="",  # Empty string
            user_comments=()   # Empty tuple
        )

        context = issue.to_llm_context()

        # Description should be used since latest_update is empty
        assert "Should appear" in context

    def test_whitespace_only_treated_as_not_present(self):
        """Whitespace-only strings should be treated as not present."""
        issue = JiraIssueActivity(
            issue_key="PROJ-003",
            summary="Whitespace test",
            status="Open",
            description="Fallback description",
            latest_update="   ",  # Only whitespace
            user_comments=()
        )

        context = issue.to_llm_context()

        # Description should be used
        assert "Fallback description" in context

    def test_status_indicator_included(self):
        """Verify status indicator is always included."""
        open_issue = JiraIssueActivity(
            issue_key="PROJ-100",
            summary="Open issue",
            status="In Progress",
            is_closed=False
        )

        closed_issue = JiraIssueActivity(
            issue_key="PROJ-101",
            summary="Closed issue",
            status="Resolved",
            is_closed=True
        )

        open_context = open_issue.to_llm_context()
        closed_context = closed_issue.to_llm_context()

        assert "[OPEN]" in open_context
        assert "[CLOSED]" in closed_context

    def test_comments_limited_to_three(self):
        """Verify only first 3 comments are included."""
        issue = JiraIssueActivity(
            issue_key="PROJ-200",
            summary="Many comments issue",
            status="Open",
            latest_update="Has update",
            user_comments=(
                "Comment 1",
                "Comment 2",
                "Comment 3",
                "Comment 4 should not appear",
                "Comment 5 should not appear"
            )
        )

        context = issue.to_llm_context()

        assert "Comment 1" in context
        assert "Comment 2" in context
        assert "Comment 3" in context
        assert "Comment 4" not in context
        assert "Comment 5" not in context

    def test_long_content_truncation(self):
        """Verify long content is properly truncated."""
        long_update = "X" * 3000  # Very long update
        issue = JiraIssueActivity(
            issue_key="PROJ-300",
            summary="Long content issue",
            status="Open",
            latest_update=long_update,
            user_comments=()
        )

        context = issue.to_llm_context(max_length=500)

        # Should be truncated
        assert len(context) < 3500  # Some overhead for formatting

    def test_summary_always_included(self):
        """Verify issue summary (title) is always in context."""
        issue = JiraIssueActivity(
            issue_key="PROJ-400",
            summary="This is the issue title that must appear",
            status="Open"
        )

        context = issue.to_llm_context()

        assert "PROJ-400" in context
        assert "This is the issue title that must appear" in context

    def test_issue_key_always_included(self):
        """Verify issue key is always in context."""
        issue = JiraIssueActivity(
            issue_key="TEST-999",
            summary="Test",
            status="Open"
        )

        context = issue.to_llm_context()

        assert "TEST-999" in context
