from typing import Optional, Callable, Awaitable, TypeVar, List, TYPE_CHECKING
from asgiref.sync import sync_to_async
from jira.resources import Issue, Sprint, Version
from typing_extensions import Any, Dict

if TYPE_CHECKING:
    from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import JiraUser
from django.conf import settings
import asyncio
import os
import time
from jira import JIRA
from jira.exceptions import JIRAError
from qm_app.utils.retry import api_retry, async_circuit_breaker, jira_breaker
import django
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
# Initialize Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()

from qm_app.utils.logger import app_logger as logger
from qm_app.services.jira_service.models import JiraIssue, JiraTestSetFields, JiraTaskFields
# Type variable for generic data models
T = TypeVar('T', JiraIssue, JiraTestSetFields, JiraTaskFields)


class JiraBaseService:
    """
    Singleton Jira API service for interacting with self-hosted Jira instance.
    Uses token authentication and implements connection reuse for better performance.
    """

    # Class-specific instance storage to handle inheritance properly
    _instances = {}
    _locks = {}
    _initialized_flags = {}

    def __new__(cls):
        """Implement singleton pattern to ensure single instance per class."""
        if cls not in cls._instances:
            cls._instances[cls] = super().__new__(cls)
            cls._locks[cls] = asyncio.Lock()
            cls._initialized_flags[cls] = False
        return cls._instances[cls]

    def __init__(self):
        """Initialize Jira API client with token authentication (singleton)."""
        # Check initialization flag for this specific class
        if self._initialized_flags.get(self.__class__, False):
            return

        try:
            # Initialize Jira client with token authentication
            self._jira = JIRA(
                server=settings.JIRA_SERVER,
                basic_auth=(settings.JIRA_EMAIL, settings.JIRA_API_TOKEN),
                options={"rest_api_version": 3},
                timeout=getattr(settings, 'JIRA_REQUEST_TIMEOUT', 30)
            )
            logger.info(f"Successfully connected to Jira server: {settings.JIRA_SERVER}")

            # Test connection by getting server info
            server_info = self._jira.server_info()
            logger.info(f"Connected to Jira version: {server_info.get('version', 'Unknown')}")

            # Mark as initialized for this specific class
            self._initialized_flags[self.__class__] = True
            self._created_at = time.time()
            self._operation_count = 0

        except JIRAError as e:
            logger.error(f"Failed to connect to Jira: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error initializing Jira client: {str(e)}")
            raise

    def close(self):
        """Close the Jira connection and log usage statistics."""
        try:
            if hasattr(self, 'jira') and self._jira:
                # Log usage statistics before closing
                if hasattr(self, '_created_at') and hasattr(self, '_operation_count'):
                    duration = time.time() - self._created_at
                    logger.info(f"Jira connection usage: {self._operation_count} operations over {duration:.2f} seconds")

                self._jira.close()
                logger.info("Jira connection closed successfully")

                # Reset singleton state for this specific class
                self._initialized_flags[self.__class__] = False
                if self.__class__ in self._instances:
                    del self._instances[self.__class__]
                if self.__class__ in self._locks:
                    del self._locks[self.__class__]

        except Exception as e:
            logger.error(f"Error closing Jira connection: {str(e)}")

    def get_jira_server_info(self) -> Dict[str, Any]:
        """Get Jira server info."""
        return self._jira.server_info()

    def get_usage_stats(self) -> Dict[str, Any]:
        """Get usage statistics for monitoring purposes."""
        if not hasattr(self, '_created_at') or not hasattr(self, '_operation_count'):
            return {'error': 'Statistics not available'}

        duration = time.time() - self._created_at
        return {
            'operations_count': self._operation_count,
            'duration_seconds': duration,
            'operations_per_second': self._operation_count / duration if duration > 0 else 0,
            'is_initialized': self._initialized_flags.get(self.__class__, False)
        }

    def _safe_get(self, issue, key, default=None) -> Any:
        try:
            return getattr(issue.fields, key, default)
        except AttributeError:
            return default

    def get_jira_service(self) -> JIRA:
        return self._jira

    def get_service_stats(self) -> Dict[str, Any]:
        """
        Get service statistics for monitoring purposes.

        Returns:
            Dictionary with service statistics
        """
        jira_stats = self.get_usage_stats()

        return {
            'jira_service_stats': jira_stats,
            'data_service_initialized': True,
            'timestamp': time.time()
        }

    def get_issue_data_by_key(self, issue_key: str) -> Optional[Issue]:
        """
        Get complete issue data for a specific issue key.
        This can be overridden by the child class to add additional logic.

        Args:
            issue_key: The issue key to fetch (e.g., 'PROJ-123')

        Returns:
            JiraIssue object with comments or None if not found
        """
        try:
            logger.info(f"Fetching complete issue data: {issue_key}")
            self._operation_count += 1

            # Get issue basic information
            issue = self._jira.issue(issue_key)

            logger.info(f"Successfully fetched complete issue data: {issue_key}")
            return issue

        except JIRAError as e:
            logger.error(f"Jira API error while fetching issue {issue_key}: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error while fetching issue {issue_key}: {str(e)}")
            return None

    async def get_issue_data_async(self, issue_key: str) -> Optional[Issue]:
        """
        Async version of get_issue_data for better performance.
        This is the primary async method for client usage.

        Args:
            issue_key: The issue key to fetch

        Returns:
            Issue object or None if not found
        """
        return await sync_to_async(self.get_issue_data_by_key)(issue_key)

    async def batch_get_issues_async(self,
                                     issue_keys: List[str],
                                     fetch_function: Optional[Callable[[str], Awaitable[Any]]] = None,
                                     batch_size: int = 50) -> List[Optional[T]]:
        """
        Batch process multiple issues with concurrency control.
        Optimized for client's high-frequency usage pattern.
        Returns dictionary format for backward compatibility.

        Args:
            issue_keys: List of issue keys to fetch
            fetch_function: Custom async function to fetch issue data. If None, uses default get_issue_data_async
            batch_size: Maximum concurrent requests (default from settings)

        Returns:
            List of issue dictionaries (excludes failed requests)
        """
        if not issue_keys:
            return []

        # Use provided function or default to get_issue_data_async
        if fetch_function is None:
            fetch_function = self.get_issue_data_async

        # # Get batch size from settings or use default
        # if batch_size is None:
        #     batch_size = getattr(settings, 'JIRA_BATCH_SIZE', batch_size)

        max_concurrent = getattr(settings, 'JIRA_MAX_CONCURRENT', 10)
        semaphore = asyncio.Semaphore(max_concurrent)

        async def fetch_single_issue_with_semaphore(issue_key: str) -> Optional[Optional[T]]:
            """Fetch single issue with semaphore control."""
            async with semaphore:
                try:
                    issue = await fetch_function(issue_key)
                    # Handle different return types from custom functions
                    # if issue is None:
                    #     return None
                    # elif hasattr(issue, 'to_dict'):
                    #     return issue.to_dict()
                    # elif isinstance(issue, dict):
                    #     return issue
                    # else:
                    #     # For other types, try to convert to dict or return as-is
                    #     return {"data": issue}
                    return issue
                except Exception as e:
                    logger.error(f"Failed to fetch issue {issue_key}: {str(e)}")
                    return None

        logger.info(f"Starting batch fetch of {len(issue_keys)} issues with max {max_concurrent} concurrent requests")

        # Process in batches to avoid overwhelming the API
        results = []
        for i in range(0, len(issue_keys), batch_size):
            batch = issue_keys[i:i + batch_size]
            logger.info(f"Processing batch {i // batch_size + 1}: {len(batch)} issues")

            # Create tasks for current batch
            tasks = [fetch_single_issue_with_semaphore(key) for key in batch]

            # Execute batch with asyncio.gather
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            # Filter out None results and exceptions
            valid_results = [result for result in batch_results
                             if result is not None and not isinstance(result, Exception)]
            results.extend(valid_results)

            # Small delay between batches to be respectful to the API
            if i + batch_size < len(issue_keys):
                await asyncio.sleep(0.1)

        logger.info(f"Batch fetch completed: {len(results)}/{len(issue_keys)} issues successfully fetched")
        return results

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def get_issue_with_retry(self, issue_key: str) -> Optional[Issue]:
        """
        Resilient issue fetching with exponential backoff retry.
        Use this for critical operations that must succeed.

        Args:
            issue_key: The issue key to fetch

        Returns:
            Issue object or None if all retries failed
        """
        return await self.get_issue_data_async(issue_key)

    def get_sprints(self) -> List[Sprint]:
        """
        Get all sprints.
        Board: Release Ops Board -> id = 100
        """
        sprints = self._jira.sprints(board_id=100)
        return sprints

    def get_boards(self):
        """
        Get all boards.
        """
        return self._jira.boards(maxResults=100)

    def get_version(self, id: str):
        """
        Get a version by ID.
        """
        return self._jira.version(id=id)

    def get_versions(self) -> List[Version]:
        """
        Get all versions for a project.
        10099
        """
        return self._jira.project_versions('DM')

    def get_projects(self):
        """
        Get all projects.
        """
        return self._jira.projects()

    def get_fields(self):
        """
        Get all fields.
        """
        return self._jira.fields()

    def get_createmeta(self):
        """
        Get create meta.
        """
        return self._jira.createmeta(projectIds=[10299], issuetypeNames="Test Set")

    def get_editmeta(self, issue_key: str):
        """
        Get edit meta.
        """
        return self._jira.editmeta(issue_key)

    def get_transitions(self, issue_key: str):
        """
        Get transitions.
        """
        return self._jira.transitions(issue_key)

    def find_transitionid_by_name(self, issue_key: str, transition_name: str) -> Optional[int]:
        """
        Find transition ID by transition name for a specific issue.

        Args:
            issue_key: Jira issue key
            transition_name: Name of the transition to find (e.g., "Resolve", "Done")

        Returns:
            Transition ID if found, None otherwise

        Example:
            >>> service = JiraBaseService()
            >>> transition_id = service.find_transitionid_by_name("BCVE-5106", "Resolve")
            >>> if transition_id:
            ...     print(f"Found transition ID: {transition_id}")
        """
        try:
            logger.info(f"Finding transition '{transition_name}' for issue {issue_key}")
            transitions = self._jira.transitions(issue_key)

            for transition in transitions:
                if transition.get('name', '').lower() == transition_name.lower():
                    transition_id = transition.get('id')
                    logger.info(f"Found transition '{transition_name}' with ID {transition_id} for {issue_key}")
                    return transition_id

            logger.warning(f"Transition '{transition_name}' not found for issue {issue_key}")
            return None

        except Exception as e:
            logger.error(f"Error finding transition '{transition_name}' for {issue_key}: {str(e)}")
            return None

    def transition_issue(self, issue_key: str, transition: int, fields: Optional[Dict[str, Any]] = None) -> bool:
        """
        Transition an issue using the specified transition ID.

        Args:
            issue_key: Jira issue key
            transition: Transition ID (obtained from find_transitionid_by_name)
            fields: Optional fields to set during transition (e.g., {"resolution": {"name": "Done"}})

        Returns:
            True if transition successful, False otherwise

        Example:
            >>> service = JiraBaseService()
            >>> transition_id = service.find_transitionid_by_name("BCVE-5106", "Resolve")
            >>> if transition_id:
            ...     success = service.transition_issue(
            ...         issue_key="BCVE-5106",
            ...         transition=transition_id,
            ...         fields={"resolution": {"name": "Done"}}
            ...     )
        """
        try:
            logger.info(f"Transitioning issue {issue_key} with transition ID {transition}")
            self._jira.transition_issue(issue_key, transition=transition, fields=fields or {})
            logger.info(f"Successfully transitioned issue {issue_key}")
            return True

        except Exception as e:
            logger.error(f"Error transitioning issue {issue_key}: {str(e)}", exc_info=True)
            return False

    def search_user(self, query: str) -> Optional['JiraUser']:
        """
        Search for a Jira user by email address or username.

        Returns a JiraUser object compatible with both Jira Cloud and Server/DC.
        The query parameter can be an email address or username and will be used as the search query.

        Args:
            query: Email address or username to search for (required)

        Returns:
            Optional[JiraUser]: JiraUser object with the following attributes:
                - account_id: str (Cloud only)
                - username: str (Server/DC only)
                - display_name: str
                - email_address: str
                - identifier_for_jql: str (property - returns accountId or username)
            Returns None if no user is found.

        Note:
            - Jira Cloud uses account_id for JQL queries
            - Jira Server/DC uses username for JQL queries
            - Use user.identifier_for_jql property to get the correct identifier
            - The search is case-insensitive and matches partial email addresses or usernames
            - If query looks like an email (contains @), prefers exact email match
            - Otherwise, matches by username or display name

        Example:
            >>> service = JiraBaseService()
            >>> # Search by email
            >>> user = service.search_user("john.doe@microstrategy.com")
            >>> if user:
            ...     print(f"Found user: {user.display_name} ({user.identifier_for_jql})")
            >>> # Search by username
            >>> user = service.search_user("jdoe")
            >>> if user:
            ...     print(f"Found user: {user.display_name} ({user.identifier_for_jql})")
        """
        from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import JiraUser

        if not query or not query.strip():
            logger.error("Query (email or username) is required for user search")
            return None

        try:
            query_trimmed = query.strip()
            is_email_query = '@' in query_trimmed
            logger.info(f"Searching for user with query: {query_trimmed} (type: {'email' if is_email_query else 'username'})")

            # Use search_users API which works for both Cloud and Server/DC
            # The query parameter accepts email addresses or usernames
            found_users = self._jira.search_users(query=query_trimmed, maxResults=10)

            if not found_users:
                logger.info(f"No user found with query: {query_trimmed}")
                return None

            # Find the best match
            matched_user = None
            query_lower = query_trimmed.lower()

            for user in found_users:
                # Extract user information
                account_id = getattr(user, 'accountId', None)
                username = getattr(user, 'name', None) or getattr(user, 'key', None)
                display_name = getattr(user, 'displayName', '')
                email_address = getattr(user, 'emailAddress', '')

                # If query looks like email, prefer exact email match
                if is_email_query and email_address and email_address.lower() == query_lower:
                    matched_user = user
                    break
                # Otherwise, prefer exact username match
                elif not is_email_query and username and username.lower() == query_lower:
                    matched_user = user
                    break

            # If no exact match, use the first result
            if not matched_user and found_users:
                matched_user = found_users[0]

            if matched_user:
                # Extract user information
                account_id = getattr(matched_user, 'accountId', None)
                username = getattr(matched_user, 'name', None) or getattr(matched_user, 'key', None)
                display_name = getattr(matched_user, 'displayName', '')
                email_address = getattr(matched_user, 'emailAddress', '')

                jira_user = JiraUser(
                    account_id=account_id,
                    username=username,
                    display_name=display_name,
                    email_address=email_address or ""
                )

                logger.info(f"Found user: {jira_user.display_name} ({jira_user.identifier_for_jql})")
                return jira_user

            logger.info(f"No user found with query: {query_trimmed}")
            return None

        except Exception as e:
            logger.error(f"Error searching for user with query {query}: {str(e)}")
            return None

    def get_assignee_history(self, issue_key: str) -> List[dict]:
        """
        Read the changelog of an issue and return assignee history (chronological order).

        Args:
            issue_key: Jira issue key

        Returns:
            List of assignee change entries, sorted from earliest to latest:
            {
                "from": str or None,  # accountId (Cloud) or username (Server/DC)
                "to": str or None,    # accountId (Cloud) or username (Server/DC)
                "when": datetime      # Timestamp of the change
            }
        """
        from datetime import datetime

        try:
            logger.info(f"Fetching assignee history for {issue_key}")

            issue = self._jira.issue(issue_key, expand='changelog')
            changelog = issue.changelog

            assignee_history = []

            if changelog and hasattr(changelog, 'histories'):
                for history in changelog.histories:
                    created = history.created
                    for item in history.items:
                        if item.field == 'assignee':
                            from_value = None
                            to_value = None

                            # Extract from value
                            if hasattr(item, 'from') and item.fromString:
                                from_value = item.fromString
                            elif hasattr(item, 'from'):
                                from_obj = item.from_
                                if from_obj:
                                    # Try to get accountId (Cloud) or username (Server/DC)
                                    from_value = getattr(from_obj, 'accountId', None) or getattr(from_obj, 'name', None)

                            # Extract to value
                            if hasattr(item, 'to') and item.toString:
                                to_value = item.toString
                            elif hasattr(item, 'to'):
                                to_obj = item.to
                                if to_obj:
                                    # Try to get accountId (Cloud) or username (Server/DC)
                                    to_value = getattr(to_obj, 'accountId', None) or getattr(to_obj, 'name', None)

                            # Parse datetime
                            when = datetime.fromisoformat(created.replace('Z', '+00:00')) if created else datetime.now()

                            assignee_history.append({
                                "from": from_value,
                                "to": to_value,
                                "when": when
                            })

            # Sort by timestamp (earliest first)
            assignee_history.sort(key=lambda x: x["when"])

            logger.info(f"Found {len(assignee_history)} assignee changes for {issue_key}")
            return assignee_history

        except Exception as e:
            logger.error(f"Error fetching assignee history for {issue_key}: {str(e)}")
            return []

    def get_previous_assignee_identifier(self, issue_key: str) -> Optional['JiraUser']:
        """
        Get the previous assignee as a JiraUser object for an issue.

        Logic:
        1. Get the last assignee change from history
        2. Get the 'from' field of the last change
        3. If 'from' is None (e.g., first assignment from unassigned), look backwards
           for the first non-None 'from' value
        4. If a valid 'from' value is found, search for the user using search_user()
        5. Return the JiraUser object if found, None otherwise

        Args:
            issue_key: Jira issue key

        Returns:
            Optional[JiraUser]: Previous assignee as JiraUser object with the following attributes:
                - account_id: str (Cloud only)
                - username: str (Server/DC only)
                - display_name: str
                - email_address: str
                - identifier_for_jql: str (property - returns accountId or username)
            Returns None if no previous assignee exists or user cannot be found

        Note:
            - Jira Cloud uses account_id for JQL queries
            - Jira Server/DC uses username for JQL queries
            - Use user.identifier_for_jql property to get the correct identifier for JQL
            - Enhanced logic handles cases where the last change has from=None
            - The 'from' value (accountId or username) is used to search for the user

        Example:
            >>> service = JiraBaseService()
            >>> prev_assignee = service.get_previous_assignee_identifier("BCVE-5106")
            >>> if prev_assignee:
            ...     print(f"Previous assignee: {prev_assignee.display_name}")
            ...     print(f"Identifier for JQL: {prev_assignee.identifier_for_jql}")
        """
        from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import JiraUser

        try:
            history = self.get_assignee_history(issue_key)

            if not history:
                return None

            # Start from the last change and work backwards
            for entry in reversed(history):
                from_value = entry.get("from")
                if from_value:
                    # Search for the user using the identifier
                    logger.info(f"Searching for previous assignee with identifier: {from_value}")
                    user = self.search_user(from_value)
                    if user:
                        logger.info(f"Found previous assignee: {user.display_name} ({user.identifier_for_jql})")
                        return user
                    else:
                        logger.warning(f"Could not find user with identifier: {from_value}")
                        # Continue searching backwards if user not found

            # If no valid 'from' value found or user not found, return None
            return None

        except Exception as e:
            logger.error(f"Error getting previous assignee for {issue_key}: {str(e)}")
            return None

    def reassign_issue(self, issue_key: str, assignee_identifier: str) -> bool:
        """
        Reassign an issue to a specific user.

        Args:
            issue_key: Jira issue key
            assignee_identifier: User identifier (accountId for Cloud, username for Server/DC)

        Returns:
            True if successful, False otherwise

        Note:
            - python-jira's assign_issue handles Cloud/Server differences automatically
            - Cloud: assignee_identifier should be accountId
            - Server/DC: assignee_identifier should be username
        """
        try:
            logger.info(f"Reassigning {issue_key} to {assignee_identifier}")

            issue = self._jira.issue(issue_key)
            issue.update(fields={'assignee': {'accountId': assignee_identifier}})

            logger.info(f"Successfully reassigned {issue_key} to {assignee_identifier}")
            return True

        except Exception as e:
            # Try alternative format for Server/DC
            try:
                issue = self._jira.issue(issue_key)
                issue.update(fields={'assignee': {'name': assignee_identifier}})
                logger.info(f"Successfully reassigned {issue_key} to {assignee_identifier} (using name)")
                return True
            except Exception as e2:
                logger.error(f"Failed to reassign {issue_key} to {assignee_identifier}: {str(e)} -> {str(e2)}")
                return False


if __name__ == "__main__":
    jira_base_service = JiraBaseService()
    # transitions = jira_base_service.get_transitions("BCED-1018")
    # editmeta = jira_base_service.get_editmeta("BCED-1018")
    # server_info = jira_base_service.get_jira_server_info()
    test_set = jira_base_service.get_issue_data_by_key("QAC-439")
    # data = jira_base_service.get_versions()
    user = jira_base_service.search_user("xuyin@microstrategy.com")
    metadata = jira_base_service.get_createmeta()
    # print(data)
    # versions = jira_base_service.get_versions()
    # sprints = jira_base_service.get_sprints()
    # print(versions)
    # print(sprints)
