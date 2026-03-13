"""
Unit tests for Issue and Comment accessor utilities.

Tests:
- IssueAccessor: Unified access to Jira issue data (dict and object formats)
- CommentAccessor: Unified access to Jira comment data (dict and object formats)

Run tests:
    pytest qm_app/services/jira_service/tests/test_issue_accessor.py -v
"""

import pytest
from qm_app.services.jira_service.utils.issue_accessor import (
    IssueAccessor, CommentAccessor
)


class TestIssueAccessorWithDict:
    """Tests for IssueAccessor with dict format."""

    @pytest.fixture
    def dict_issue(self):
        """Sample issue in dict format."""
        return {
            'key': 'PROJ-123',
            'fields': {
                'summary': 'Test Issue',
                'description': 'Test description',
                'status': {'name': 'Open'},
                'reporter': {'emailAddress': 'reporter@example.com'},
                'assignee': {'emailAddress': 'assignee@example.com'},
                'updated': '2026-01-05T10:00:00.000+0000',
                'customfield_10050': 'Latest status update',
                'comment': {
                    'comments': [
                        {'author': {'emailAddress': 'user@example.com'}, 'body': 'Comment 1'}
                    ]
                }
            }
        }

    def test_get_key(self, dict_issue):
        """Test getting issue key from dict."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get('key') == 'PROJ-123'

    def test_get_field(self, dict_issue):
        """Test getting field from dict."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get_field('summary') == 'Test Issue'
        assert accessor.get_field('description') == 'Test description'

    def test_get_nested(self, dict_issue):
        """Test getting nested attribute from dict."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get_nested('status', 'name') == 'Open'
        assert accessor.get_nested('reporter', 'emailAddress') == 'reporter@example.com'
        assert accessor.get_nested('assignee', 'emailAddress') == 'assignee@example.com'

    def test_get_custom_field(self, dict_issue):
        """Test getting custom field from dict."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get_field('customfield_10050') == 'Latest status update'

    def test_get_comments(self, dict_issue):
        """Test getting comments list from dict."""
        accessor = IssueAccessor(dict_issue)
        comments = accessor.get_comments()
        assert len(comments) == 1
        assert comments[0]['body'] == 'Comment 1'

    def test_missing_field_returns_default(self, dict_issue):
        """Test that missing fields return default value."""
        accessor = IssueAccessor(dict_issue)
        assert accessor.get_field('nonexistent') == ''
        assert accessor.get_field('nonexistent', 'default') == 'default'
        assert accessor.get_nested('nonexistent', 'name') == ''

    def test_missing_nested_returns_default(self, dict_issue):
        """Test that missing nested fields return default."""
        accessor = IssueAccessor(dict_issue)
        # Field exists but nested key doesn't
        assert accessor.get_nested('status', 'nonexistent') == ''
        assert accessor.get_nested('status', 'nonexistent', 'custom_default') == 'custom_default'

    def test_empty_issue(self):
        """Test handling of empty dict issue."""
        accessor = IssueAccessor({})
        assert accessor.get('key') == ''
        assert accessor.get_field('summary') == ''
        assert accessor.get_nested('status', 'name') == ''
        assert accessor.get_comments() == []


class TestIssueAccessorWithObject:
    """Tests for IssueAccessor with object format."""

    @pytest.fixture
    def object_issue(self):
        """Sample issue in object format (mock)."""
        class MockStatus:
            name = 'In Progress'
        
        class MockUser:
            emailAddress = 'user@example.com'
        
        class MockComment:
            comments = []
        
        class MockFields:
            summary = 'Object Issue'
            description = 'Object description'
            status = MockStatus()
            reporter = MockUser()
            assignee = MockUser()
            updated = '2026-01-05T10:00:00.000+0000'
            comment = MockComment()
        
        class MockIssue:
            key = 'PROJ-456'
            fields = MockFields()
        
        return MockIssue()

    def test_get_key_from_object(self, object_issue):
        """Test getting issue key from object."""
        accessor = IssueAccessor(object_issue)
        assert accessor.get('key') == 'PROJ-456'

    def test_get_field_from_object(self, object_issue):
        """Test getting field from object."""
        accessor = IssueAccessor(object_issue)
        assert accessor.get_field('summary') == 'Object Issue'
        assert accessor.get_field('description') == 'Object description'

    def test_get_nested_from_object(self, object_issue):
        """Test getting nested attribute from object."""
        accessor = IssueAccessor(object_issue)
        assert accessor.get_nested('status', 'name') == 'In Progress'
        assert accessor.get_nested('reporter', 'emailAddress') == 'user@example.com'

    def test_missing_attribute_returns_default(self, object_issue):
        """Test that missing attributes return default."""
        accessor = IssueAccessor(object_issue)
        assert accessor.get_field('nonexistent') == ''
        assert accessor.get('nonexistent_key') == ''


class TestCommentAccessorWithDict:
    """Tests for CommentAccessor with dict format."""

    @pytest.fixture
    def dict_comment(self):
        """Sample comment in dict format."""
        return {
            'author': {
                'emailAddress': 'commenter@example.com',
                'displayName': 'Test User'
            },
            'body': 'This is a comment',
            'created': '2026-01-05T10:00:00.000+0000',
            'updated': '2026-01-06T11:00:00.000+0000'
        }

    def test_get_author_email(self, dict_comment):
        """Test getting author email from dict comment."""
        accessor = CommentAccessor(dict_comment)
        assert accessor.get_author_email() == 'commenter@example.com'

    def test_get_body(self, dict_comment):
        """Test getting body from dict comment."""
        accessor = CommentAccessor(dict_comment)
        assert accessor.get_body() == 'This is a comment'

    def test_get_created(self, dict_comment):
        """Test getting created timestamp from dict comment."""
        accessor = CommentAccessor(dict_comment)
        assert '2026-01-05' in accessor.get_created()

    def test_get_updated(self, dict_comment):
        """Test getting updated timestamp from dict comment."""
        accessor = CommentAccessor(dict_comment)
        assert '2026-01-06' in accessor.get_updated()

    def test_get_author_display_name(self, dict_comment):
        """Test getting author display name from dict comment."""
        accessor = CommentAccessor(dict_comment)
        assert accessor.get_author_display_name() == 'Test User'

    def test_missing_fields_return_default(self):
        """Test that missing fields return default values."""
        accessor = CommentAccessor({})
        assert accessor.get_author_email() == ''
        assert accessor.get_body() == ''
        assert accessor.get_created() == ''
        assert accessor.get_author_display_name() == ''


class TestCommentAccessorWithObject:
    """Tests for CommentAccessor with object format."""

    @pytest.fixture
    def object_comment(self):
        """Sample comment in object format (mock)."""
        class MockAuthor:
            emailAddress = 'object_commenter@example.com'
            displayName = 'Object User'
        
        class MockComment:
            author = MockAuthor()
            body = 'Object comment body'
            created = '2026-01-05T10:00:00.000+0000'
            updated = '2026-01-06T11:00:00.000+0000'
        
        return MockComment()

    def test_get_author_email_from_object(self, object_comment):
        """Test getting author email from object comment."""
        accessor = CommentAccessor(object_comment)
        assert accessor.get_author_email() == 'object_commenter@example.com'

    def test_get_body_from_object(self, object_comment):
        """Test getting body from object comment."""
        accessor = CommentAccessor(object_comment)
        assert accessor.get_body() == 'Object comment body'

    def test_get_created_from_object(self, object_comment):
        """Test getting created timestamp from object comment."""
        accessor = CommentAccessor(object_comment)
        assert '2026-01-05' in accessor.get_created()

    def test_get_author_display_name_from_object(self, object_comment):
        """Test getting author display name from object comment."""
        accessor = CommentAccessor(object_comment)
        assert accessor.get_author_display_name() == 'Object User'


class TestMixedFormats:
    """Tests for handling mixed dict/object formats."""

    def test_issue_with_object_fields(self):
        """Test issue object with standard object fields."""
        class MockStatus:
            name = 'Done'
        
        class MockFields:
            summary = 'Mixed format issue'
            status = MockStatus()
        
        class MockIssue:
            key = 'PROJ-789'
            fields = MockFields()
        
        accessor = IssueAccessor(MockIssue())
        assert accessor.get('key') == 'PROJ-789'
        assert accessor.get_field('summary') == 'Mixed format issue'
        assert accessor.get_nested('status', 'name') == 'Done'

    def test_comment_without_author(self):
        """Test handling comment without author field."""
        comment_no_author = {'body': 'Comment without author'}
        accessor = CommentAccessor(comment_no_author)
        
        assert accessor.get_author_email() == ''
        assert accessor.get_author_display_name() == ''
        assert accessor.get_body() == 'Comment without author'
