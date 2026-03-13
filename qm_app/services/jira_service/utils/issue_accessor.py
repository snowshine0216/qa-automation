"""
Issue Data Accessor Utilities for Jira Activity Summary Service

Provides unified access to Jira issue and comment data regardless of format (dict or object).
Eliminates duplicate code when handling different API response formats.

Classes:
- IssueAccessor: Unified accessor for Jira issue data (dict or object format)
- CommentAccessor: Unified accessor for Jira comment data (dict or object format)

Usage:
    from qm_app.services.jira_service.utils.issue_accessor import (
        IssueAccessor, CommentAccessor
    )

    # Access issue fields uniformly
    accessor = IssueAccessor(issue)
    key = accessor.get('key')
    summary = accessor.get_field('summary')
    status = accessor.get_nested('status', 'name')
    reporter_email = accessor.get_nested('reporter', 'emailAddress')

    # Access comments uniformly
    for comment in accessor.get_comments():
        ca = CommentAccessor(comment)
        author_email = ca.get_author_email()
        body = ca.get_body()
        created = ca.get_created()
"""

from typing import Any, List


class IssueAccessor:
    """
    Unified accessor for Jira issue data.

    Handles both dict format (from JSON API response) and object format
    (from Jira library) transparently.

    Example:
        >>> accessor = IssueAccessor(issue)
        >>> key = accessor.get('key')
        >>> summary = accessor.get_field('summary')
        >>> status = accessor.get_nested('status', 'name')
        >>> reporter_email = accessor.get_nested('reporter', 'emailAddress')
    """

    def __init__(self, issue: Any) -> None:
        """
        Initialize accessor with a Jira issue.

        Args:
            issue: Jira issue (dict or object)
        """
        self._issue = issue
        self._is_dict = isinstance(issue, dict)

    def get(self, key: str, default: Any = '') -> Any:
        """
        Get top-level attribute from issue.

        Args:
            key: Attribute name (e.g., 'key')
            default: Default value if not found

        Returns:
            Attribute value or default
        """
        if self._is_dict:
            return self._issue.get(key, default)
        return getattr(self._issue, key, default)

    def get_field(self, field_name: str, default: Any = '') -> Any:
        """
        Get field from issue.fields.

        Args:
            field_name: Field name (e.g., 'summary', 'description')
            default: Default value if not found

        Returns:
            Field value or default
        """
        if self._is_dict:
            fields = self._issue.get('fields', {})
            return fields.get(field_name, default) if fields else default
        fields = getattr(self._issue, 'fields', None)
        return getattr(fields, field_name, default) if fields else default

    def get_nested(self, field_name: str, nested_key: str, default: Any = '') -> Any:
        """
        Get nested attribute from a field object.

        Handles patterns like:
        - issue.fields.status.name
        - issue.fields.reporter.emailAddress

        Args:
            field_name: Field name (e.g., 'status', 'reporter')
            nested_key: Nested attribute name (e.g., 'name', 'emailAddress')
            default: Default value if not found

        Returns:
            Nested value or default
        """
        field_obj = self.get_field(field_name, None)
        if field_obj is None:
            return default

        if isinstance(field_obj, dict):
            return field_obj.get(nested_key, default)
        return getattr(field_obj, nested_key, default)

    def get_comments(self) -> List[Any]:
        """
        Get comments list from issue.

        Returns:
            List of comment dicts/objects
        """
        comment_field = self.get_field('comment', None)
        if comment_field is None:
            return []

        if isinstance(comment_field, dict):
            return comment_field.get('comments', [])
        return getattr(comment_field, 'comments', [])


class CommentAccessor:
    """
    Unified accessor for Jira comment data.

    Handles both dict and object formats transparently.

    Example:
        >>> for comment in accessor.get_comments():
        ...     ca = CommentAccessor(comment)
        ...     author_email = ca.get_author_email()
        ...     body = ca.get_body()
        ...     created = ca.get_created()
    """

    def __init__(self, comment: Any) -> None:
        """Initialize with a comment dict or object."""
        self._comment = comment
        self._is_dict = isinstance(comment, dict)

    def get_author_email(self, default: str = '') -> str:
        """Get author's email address."""
        if self._is_dict:
            author = self._comment.get('author', {})
            return author.get('emailAddress', default) if author else default
        author = getattr(self._comment, 'author', None)
        return getattr(author, 'emailAddress', default) if author else default

    def get_body(self, default: str = '') -> str:
        """Get comment body text."""
        if self._is_dict:
            return self._comment.get('body', default)
        return getattr(self._comment, 'body', default)

    def get_created(self, default: str = '') -> str:
        """Get comment created timestamp string."""
        if self._is_dict:
            return self._comment.get('created', default)
        return getattr(self._comment, 'created', default)

    def get_updated(self, default: str = '') -> str:
        """Get comment updated timestamp string."""
        if self._is_dict:
            return self._comment.get('updated', default)
        return getattr(self._comment, 'updated', default)

    def get_author_display_name(self, default: str = '') -> str:
        """Get author's display name."""
        if self._is_dict:
            author = self._comment.get('author', {})
            return author.get('displayName', default) if author else default
        author = getattr(self._comment, 'author', None)
        return getattr(author, 'displayName', default) if author else default
