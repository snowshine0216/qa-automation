"""
Jira Fetch Service for User Activity Summary

Service for fetching and aggregating Jira activity within a time period.
Part 1 of the Jira Activity Summary feature - focuses on data fetching.

Features:
- Fetches user activity using JQL queries from YAML configuration
- Separates non-customer and customer issues
- Extracts issue details and user comments
- Uses configuration from config/jira_service.yaml
- Supports async batch fetching for multiple users

Configuration:
    All settings are loaded from config/jira_service.yaml via JiraActivitySummaryConfig.
    See models/jira_activity_config_models.py for configuration models.

Usage:
    from qm_app.services.jira_service.jira_fetch_service import JiraFetchService
    from datetime import datetime

    service = JiraFetchService()
    activity = await service.fetch_user_activity_async(
        user_email="xuyin@microstrategy.com",
        start_time=datetime(2026, 1, 1),
        end_time=datetime(2026, 1, 10),
        timezone='UTC'
    )
    print(activity.total_issues)
"""

import asyncio
from datetime import datetime
from typing import Optional, List, Any, Tuple

from asgiref.sync import sync_to_async

from qm_app.services.jira_service.jira_base_service import JiraBaseService
from qm_app.services.jira_service.jira_search_service import JiraSearchService
from qm_app.services.jira_service.utils.adf_parser import extract_text_flat
from qm_app.services.team_owner import TeamOwnerService, get_team_owner_service
from qm_app.services.configuration_service import ConfigurationService, get_config_service
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    UserJiraActivity,
    JiraIssueActivity,
    IssueCategory
)
from qm_app.services.jira_service.models.jira_activity_config_models import (
    JiraActivitySummaryConfig,
)
from qm_app.utils.timezone_utils import (
    get_today_utc_range,
    convert_to_jql_date
)
from qm_app.services.jira_service.utils.issue_accessor import (
    IssueAccessor, CommentAccessor
)
from qm_app.utils.logger import app_logger as logger


class JiraFetchService(JiraBaseService):
    """
    Service for fetching and summarizing Jira activity within a time period.

    Part 1 Focus: Data fetching from Jira via JQL queries.

    Features:
    - Fetches user activity using JQL queries from YAML configuration
    - Separates non-customer and customer issues
    - Extracts issue details and user comments
    - Uses configuration from config/jira_service.yaml

    Configuration:
        All settings are loaded from config/jira_service.yaml via JiraActivitySummaryConfig.
        See models/jira_activity_config_models.py for configuration models.

    Example:
        >>> service = JiraFetchService()
        >>> activity = await service.fetch_user_activity_async(
        ...     user_email="xuyin@microstrategy.com",
        ...     start_time=datetime(2026, 1, 1),
        ...     end_time=datetime(2026, 1, 10),
        ...     timezone='UTC'
        ... )
        >>> print(activity.total_issues)
    """

    def __init__(
        self,
        team_owner_service: Optional[TeamOwnerService] = None,
        search_service: Optional[JiraSearchService] = None,
        config_service: Optional[ConfigurationService] = None
    ) -> None:
        """
        Initialize Jira Fetch Service.

        Args:
            team_owner_service: Optional TeamOwnerService instance
            search_service: Optional JiraSearchService instance
            config_service: Optional ConfigurationService instance

        Note:
            Configuration is loaded from config/jira_service.yaml via JiraActivitySummaryConfig.
        """
        super().__init__()

        # Load configuration from YAML
        self._config_service = config_service or get_config_service()
        self._config = JiraActivitySummaryConfig.from_config(self._config_service)

        # Initialize dependencies
        self._team_owner_service = team_owner_service
        self._search_service = search_service

        logger.debug("JiraFetchService initialized with config from jira_service.yaml")

    # ========== Configuration Methods ==========

    def _get_default_users(self) -> List[str]:
        """
        Load default user emails from TeamOwnerService.

        Returns:
            List of user emails from team_owner.yaml
        """
        if not self._team_owner_service:
            self._team_owner_service = get_team_owner_service()

        owners = self._team_owner_service.get_all_owners()
        return [owner.email for owner in owners if owner.email]

    def _resolve_request_params(
        self,
        request: JiraActivitySummaryRequest
    ) -> Tuple[datetime, datetime, List[str]]:
        """
        Resolve request parameters, applying defaults where needed.

        Applies timezone-aware defaults for start_time and end_time.

        Args:
            request: The request to resolve

        Returns:
            Tuple of (start_time, end_time, user_list)
        """
        # Resolve timezone
        timezone = request.timezone or self._config.time.default_timezone

        # Resolve time range
        if request.start_time and request.end_time:
            start_time = request.start_time
            end_time = request.end_time
        else:
            start_time, end_time = get_today_utc_range(timezone)

        # Resolve user list
        user_list = request.user_list or self._get_default_users()

        return start_time, end_time, user_list

    def _format_date_for_jql(self, dt: datetime) -> str:
        """
        Format datetime for JQL query.

        JQL date format: "YYYY-MM-DD"

        Args:
            dt: Datetime to format

        Returns:
            Date string in JQL format
        """
        return convert_to_jql_date(dt)

    # ========== JQL Query Methods ==========

    def _build_non_customer_jql(
        self,
        user_email: str,
        start_date: str,
        end_date: str
    ) -> str:
        """
        Build JQL for non-customer issues using config template.

        Args:
            user_email: User's email address
            start_date: Start date (JQL format YYYY-MM-DD)
            end_date: End date (JQL format YYYY-MM-DD)

        Returns:
            JQL query string
        """
        return self._config.jql.build_non_customer_jql(user_email, start_date, end_date)

    def _build_customer_jql(
        self,
        user_email: str,
        start_date: str,
        end_date: str
    ) -> str:
        """
        Build JQL for customer issues using config template.

        Args:
            user_email: User's email address
            start_date: Start date (JQL format YYYY-MM-DD)
            end_date: End date (JQL format YYYY-MM-DD)

        Returns:
            JQL query string
        """
        return self._config.jql.build_customer_jql(user_email, start_date, end_date)

    # ========== Issue Fetching Methods ==========

    def _fetch_issues_by_jql(
        self,
        jql: str,
        category: IssueCategory,
        user_email: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[JiraIssueActivity]:
        """
        Fetch issues using JQL and convert to JiraIssueActivity (sync version).

        Args:
            jql: JQL query string
            category: Issue category (NON_CUSTOMER or CUSTOMER)
            user_email: User email (for comment filtering)
            start_time: Start time (for comment filtering)
            end_time: End time (for comment filtering)

        Returns:
            List of JiraIssueActivity objects
        """
        try:
            logger.debug(f"Executing JQL query: {jql[:100]}...")

            # Prepare fields to fetch - include comment to avoid N+1 queries
            fields = [
                'key', 'summary', 'description', 'status',
                'reporter', 'assignee', 'updated', 'comment',
                self._config.status.latest_status_field_id
            ]
            # Filter out None values
            fields = [f for f in fields if f]

            # Execute JQL search
            self._operation_count += 1
            search_results = self._jira.search_issues(
                jql_str=jql,
                maxResults=0,  # Limit per query
                fields=','.join(fields)
            )

            issues = []
            for issue in search_results:
                activity = self._extract_issue_activity(
                    issue=issue,
                    user_email=user_email,
                    category=category,
                    start_time=start_time,
                    end_time=end_time
                )
                issues.append(activity)

            logger.info(f"Fetched {len(issues)} {category.value} issues for {user_email}")
            return issues

        except Exception as e:
            logger.error(f"Error fetching issues with JQL: {str(e)}")
            return []

    async def _fetch_issues_by_jql_async(
        self,
        jql: str,
        category: IssueCategory,
        user_email: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[JiraIssueActivity]:
        """
        Fetch issues using JQL and convert to JiraIssueActivity (async version).

        Args:
            jql: JQL query string
            category: Issue category (NON_CUSTOMER or CUSTOMER)
            user_email: User email (for comment filtering)
            start_time: Start time (for comment filtering)
            end_time: End time (for comment filtering)

        Returns:
            List of JiraIssueActivity objects
        """
        return await sync_to_async(self._fetch_issues_by_jql)(
            jql, category, user_email, start_time, end_time
        )

    def fetch_user_activity(
        self,
        user_email: str,
        start_time: datetime,
        end_time: datetime,
        timezone: str = 'UTC'
    ) -> UserJiraActivity:
        """
        Fetch all Jira activity for a user (sync version).

        Executes both non-customer and customer JQL queries.

        Args:
            user_email: User's email address
            start_time: Start of time range
            end_time: End of time range
            timezone: Timezone for date formatting

        Returns:
            UserJiraActivity with both issue categories
        """
        # Format dates for JQL
        start_date = self._format_date_for_jql(start_time)
        end_date = self._format_date_for_jql(end_time)

        # Build JQL queries
        non_customer_jql = self._build_non_customer_jql(user_email, start_date, end_date)
        customer_jql = self._build_customer_jql(user_email, start_date, end_date)

        # Fetch both categories
        non_customer_issues = self._fetch_issues_by_jql(
            jql=non_customer_jql,
            category=IssueCategory.NON_CUSTOMER,
            user_email=user_email,
            start_time=start_time,
            end_time=end_time
        )
        customer_issues = self._fetch_issues_by_jql(
            jql=customer_jql,
            category=IssueCategory.CUSTOMER,
            user_email=user_email,
            start_time=start_time,
            end_time=end_time
        )

        # Build time range tuple
        time_range = (start_time.isoformat(), end_time.isoformat())

        # Get user name from TeamOwnerService (optional)
        user_name = self._get_user_display_name(user_email)

        return UserJiraActivity.from_issues(
            user_email=user_email,
            non_customer_issues=non_customer_issues,
            customer_issues=customer_issues,
            time_range=time_range,
            user_name=user_name
        )

    async def fetch_user_activity_async(
        self,
        user_email: str,
        start_time: datetime,
        end_time: datetime,
        timezone: str = 'UTC'
    ) -> UserJiraActivity:
        """
        Fetch all Jira activity for a user (async version).

        Executes both non-customer and customer JQL queries concurrently.

        Args:
            user_email: User's email address
            start_time: Start of time range
            end_time: End of time range
            timezone: Timezone for date formatting

        Returns:
            UserJiraActivity with both issue categories
        """
        # Format dates for JQL
        start_date = self._format_date_for_jql(start_time)
        end_date = self._format_date_for_jql(end_time)

        # Build JQL queries
        non_customer_jql = self._build_non_customer_jql(user_email, start_date, end_date)
        customer_jql = self._build_customer_jql(user_email, start_date, end_date)

        # Fetch both categories concurrently
        non_customer_task = self._fetch_issues_by_jql_async(
            jql=non_customer_jql,
            category=IssueCategory.NON_CUSTOMER,
            user_email=user_email,
            start_time=start_time,
            end_time=end_time
        )
        customer_task = self._fetch_issues_by_jql_async(
            jql=customer_jql,
            category=IssueCategory.CUSTOMER,
            user_email=user_email,
            start_time=start_time,
            end_time=end_time
        )

        non_customer_issues, customer_issues = await asyncio.gather(
            non_customer_task, customer_task
        )

        # Build time range tuple
        time_range = (start_time.isoformat(), end_time.isoformat())

        # Get user name from TeamOwnerService (optional)
        user_name = self._get_user_display_name(user_email)

        return UserJiraActivity.from_issues(
            user_email=user_email,
            non_customer_issues=non_customer_issues,
            customer_issues=customer_issues,
            time_range=time_range,
            user_name=user_name
        )

    async def fetch_multiple_users_activity_async(
        self,
        request: JiraActivitySummaryRequest
    ) -> List[UserJiraActivity]:
        """
        Fetch Jira activity for multiple users with concurrency control.

        Args:
            request: Request with time range and user list

        Returns:
            List of UserJiraActivity for each user
        """
        start_time, end_time, user_list = self._resolve_request_params(request)
        max_concurrent = self._config.fetching.max_concurrent_requests

        logger.info(
            f"Fetching activity for {len(user_list)} users with "
            f"max {max_concurrent} concurrent requests"
        )

        semaphore = asyncio.Semaphore(max_concurrent)

        async def fetch_with_semaphore(user_email: str) -> Optional[UserJiraActivity]:
            async with semaphore:
                try:
                    return await self.fetch_user_activity_async(
                        user_email=user_email,
                        start_time=start_time,
                        end_time=end_time,
                        timezone=request.timezone
                    )
                except Exception as e:
                    logger.error(f"Error fetching activity for {user_email}: {str(e)}")
                    return None

        tasks = [fetch_with_semaphore(email) for email in user_list]
        results = await asyncio.gather(*tasks)

        # Filter out None results (failed fetches)
        valid_results = [r for r in results if r is not None]

        logger.info(
            f"Fetched activity for {len(valid_results)}/{len(user_list)} users"
        )

        return valid_results

    # ========== Issue Processing Methods ==========

    def _extract_issue_activity(
        self,
        issue: Any,
        user_email: str,
        category: IssueCategory,
        start_time: datetime,
        end_time: datetime
    ) -> JiraIssueActivity:
        """
        Extract JiraIssueActivity from a Jira issue.

        Extracts:
        - Key, summary, description, status
        - Whether issue is closed
        - Latest update (if available) or recent activity
        - Comments by the user within the specified time range

        Args:
            issue: Jira issue object or dict
            user_email: User's email (to filter comments)
            category: Issue category
            start_time: Start of time range for filtering comments
            end_time: End of time range for filtering comments

        Returns:
            JiraIssueActivity with extracted data
        """
        # Use unified accessor to handle both dict and object formats
        accessor = IssueAccessor(issue)

        key = accessor.get('key')
        summary = accessor.get_field('summary')
        description = accessor.get_field('description')
        status = accessor.get_nested('status', 'name')
        reporter = accessor.get_nested('reporter', 'emailAddress')
        assignee = accessor.get_nested('assignee', 'emailAddress')
        updated = accessor.get_field('updated')

        # Truncate description
        description_activity = ''
        description_str = extract_text_flat(description)
        max_desc_len = self._config.fetching.max_description_length
        if description_str and len(description_str) > max_desc_len:
            description_activity = description_str[:max_desc_len] + "..."

        # Get user comments
        user_comments = self._get_user_comments(
            issue=issue,
            user_email=user_email,
            start_time=start_time,
            end_time=end_time,
            limit=self._config.fetching.max_comments_per_issue
        )

        # Get latest update
        latest_update = self._get_latest_update(issue)
        latest_update_str = ''
        if latest_update:
            latest_update_str = extract_text_flat(latest_update)[:self._config.fetching.max_description_length]

        return JiraIssueActivity(
            issue_key=key,
            summary=summary,
            reporter=reporter or "",
            assignee=assignee or "",
            description=description_activity or description_str,
            status=status,
            is_closed=self._is_issue_closed(status),
            category=category,
            latest_update=latest_update_str,
            user_comments=user_comments,
            updated_at=updated
        )

    def _get_user_comments(
        self,
        issue: Any,
        user_email: str,
        start_time: datetime,
        end_time: datetime,
        limit: int = 5
    ) -> Tuple[str, ...]:
        """
        Extract comments by a specific user within a time range from an issue.

        Filters comments by:
        1. Author email matches user_email
        2. Comment created timestamp is within [start_time, end_time]

        Args:
            issue: Jira issue with comments
            user_email: User's email to filter by
            start_time: Start of time range for filtering comments
            end_time: End of time range for filtering comments
            limit: Maximum number of comments to return

        Returns:
            Tuple of comment texts (most recent first, filtered by user and time range)
        """
        from dateutil.parser import parse as parse_datetime

        # Use unified accessors for both dict and object formats
        issue_accessor = IssueAccessor(issue)
        comment_list = issue_accessor.get_comments()

        comments = []
        for comment in comment_list:
            ca = CommentAccessor(comment)
            author_email = ca.get_author_email()
            body = ca.get_body()
            created_str = ca.get_created()

            # Filter by user
            if author_email.lower() != user_email.lower():
                continue

            # Filter by time range
            if created_str:
                try:
                    created = parse_datetime(created_str)
                    # Normalize timezone for comparison
                    if created.tzinfo and not start_time.tzinfo:
                        created = created.replace(tzinfo=None)
                    elif not created.tzinfo and start_time.tzinfo:
                        from zoneinfo import ZoneInfo
                        created = created.replace(tzinfo=ZoneInfo('UTC'))

                    if not (start_time <= created <= end_time):
                        continue
                except (ValueError, TypeError):
                    pass  # If parsing fails, include the comment
            body_str = extract_text_flat(body)[:self._config.fetching.max_comments_length]
            comments.append(body_str)

        # Sort by recency (assuming list is chronological, reverse for most recent first)
        comments = comments[::-1]

        return tuple(comments[:limit])

    def _is_issue_closed(self, status: str) -> bool:
        """
        Determine if an issue is closed based on status from config.

        Uses closed_statuses from config/jira_service.yaml.

        Args:
            status: Issue status string

        Returns:
            True if issue is in a closed/resolved state
        """
        return self._config.status.is_closed(status)

    def _get_latest_update(self, issue: Any) -> Optional[str]:
        """
        Get the latest update/status from an issue.

        If the issue has a "latest_status" custom field (from config), return that.
        Otherwise, return None (caller may use description as fallback).

        Args:
            issue: Jira issue object

        Returns:
            Latest update string or None
        """
        field_id = self._config.status.latest_status_field_id
        if not field_id:
            return None

        # Use unified accessor for both dict and object formats
        accessor = IssueAccessor(issue)
        return accessor.get_field(field_id, None)

    def _get_user_display_name(self, user_email: str) -> Optional[str]:
        """
        Get user display name from TeamOwnerService.

        Args:
            user_email: User's email address

        Returns:
            Display name or None if not found
        """
        if not self._team_owner_service:
            self._team_owner_service = get_team_owner_service()

        try:
            owner = self._team_owner_service.get_owner_by_email(user_email)
            if owner:
                return owner.name
        except Exception as e:
            logger.debug(f"Could not get display name for {user_email}: {str(e)}")

        return None


# Factory function for singleton access
_fetch_service_instance: Optional[JiraFetchService] = None


def get_jira_fetch_service() -> JiraFetchService:
    """
    Get singleton instance of JiraFetchService.

    Returns:
        JiraFetchService singleton instance
    """
    global _fetch_service_instance
    if _fetch_service_instance is None:
        _fetch_service_instance = JiraFetchService()
    return _fetch_service_instance
