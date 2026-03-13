from django.conf import settings
import time
from typing import List, Dict, Any, Optional, Type, TypeVar, Callable, Awaitable
from jira.exceptions import JIRAError
import sys
from pathlib import Path
from asgiref.sync import sync_to_async
from jira.resources import Issue
from qm_app.utils.retry import api_retry, async_circuit_breaker, jira_breaker


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
# # Initialize Django settings
# os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
# django.setup()

from qm_app.services.jira_service.jira_base_service import JiraBaseService
from qm_app.utils.logger import app_logger as logger
# Import data models
from qm_app.services.jira_service.models import (
    JiraIssue, JiraComment, JiraLatestStatus, CacheConfig,
    JiraTestSetFields, JiraTaskFields, JiraDescription, JiraContent,
    JiraFetchOptions, JiraADFField, JiraCustomFields
)
# Import cache utilities
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
# Import ADF parser utilities
from qm_app.services.jira_service.utils.adf_parser import (
    extract_text_from_adf as adf_extract_text_from_adf,
    extract_text_flat as adf_extract_text_flat,
    parse_adf_description as adf_parse_description,
    property_holder_to_dict as adf_property_holder_to_dict,
)

# Type variable for generic data models
T = TypeVar('T', JiraIssue, JiraTestSetFields, JiraTaskFields)


class JiraService(JiraBaseService):
    """
    Singleton Jira API service for interacting with self-hosted Jira instance.
    Uses token authentication and implements connection reuse for better performance.
    """

    def __init__(self, cache_key_prefix: str = "jira:service:v0", cache_config: CacheConfig = None):
        """Initialize Jira API client with token authentication (singleton)."""
        super().__init__()
        # Initialize cache configuration
        self.cache_config = cache_config or CacheConfig(
            cache_key_prefix=cache_key_prefix,
            jql_results_ttl=getattr(settings, 'JIRA_CACHE_TTL', 1800),  # 30 minutes default
            enable_cache=getattr(settings, 'JIRA_ENABLE_CACHE', False)
        )

    def _raw_issue_to_jira_test_set_fields(self, raw_issue: Issue) -> JiraTestSetFields:
        """
        Convert raw Jira issue to JiraTestSetFields model with proper JiraTestSetFields construction.

        ENHANCEMENT: Now also extracts ADF description for preserving formatting in copy operations.
        This prevents N+1 query problem by extracting description in the same API call.
        """
        try:
            # Extract fields from raw issue safely
            fields = raw_issue.fields if hasattr(raw_issue, 'fields') else None

            if not fields:
                logger.warning(f"No fields found in raw issue {raw_issue.key}")
                # Create minimal JiraTestSetFields with default values
                return JiraTestSetFields()

            # Safely extract each field with proper error handling and convert to expected format
            jira_test_set_fields = JiraTestSetFields(
                assignee=self._convert_to_dict(self._safe_get_field(fields, 'assignee'), 'accountId', 'active'),
                sprint=self._safe_get_field(self._safe_get_field(fields, 'customfield_10020'), 'name') or "None",  # Sprint name
                customfield_10020=self._safe_get_field(self._safe_get_field(fields, 'customfield_10020'), 'id') or 0,  # Sprint
                customfield_10225=self._convert_to_dict(self._safe_get_field(fields, 'customfield_10225'), 'value'),
                customfield_10039=self._safe_get_field(fields, 'customfield_10039') or 0,  # Story Points
                customfield_10322=self._convert_to_dict(self._safe_get_field(fields, 'customfield_10322'), 'value'),
                customfield_10422=self._convert_to_dict(self._safe_get_field(fields, 'customfield_10422'), 'name'),
                customfield_10423=self._convert_to_dict(self._safe_get_field(fields, 'customfield_10423'), 'value'),
                issueLinks=self._extract_issue_links(self._safe_get_field(fields, 'issuelinks')),
                subtasks=self._convert_list_to_dict(self._safe_get_field(fields, 'subtasks'), 'key'),
                project=self._convert_to_dict(self._safe_get_field(fields, 'project'), 'key'),
                description=self._extract_description(self._safe_get_field(fields, 'description')),  # Return JiraDescription model
                summary=self._safe_get_field(fields, 'summary') or ""
            )

            # ===== NEW: Extract ADF description for copy operations =====
            # This preserves the full ADF structure for use in Jira API create/update calls
            description_field = self._safe_get_field(fields, 'description')
            if description_field:
                # Convert PropertyHolder to dict preserving ADF structure
                # This uses the same pattern as _extract_latest_status()
                if hasattr(description_field, '__dict__'):
                    # It's a PropertyHolder, convert to dict
                    jira_test_set_fields.description_adf = self._property_holder_to_dict(description_field)
                elif isinstance(description_field, dict):
                    # Already a dict
                    jira_test_set_fields.description_adf = description_field
                else:
                    logger.debug(f"Unexpected description_field type: {type(description_field)}")
                    jira_test_set_fields.description_adf = None

                # Also extract plain text for logging/display
                jira_test_set_fields.description_text = self._extract_text_from_struct(description_field)
            else:
                jira_test_set_fields.description_adf = None
                jira_test_set_fields.description_text = ""

            return jira_test_set_fields

        except Exception as e:
            logger.error(f"Error converting raw issue {raw_issue.key} to JiraTestSetFields: {str(e)}")
            # Return minimal JiraTestSetFields object on error
            return JiraTestSetFields()

    def _raw_issue_to_jira_task_fields(self, raw_issue: Issue) -> JiraTaskFields:
        """Convert raw Jira issue to JiraTaskFields model with proper JiraTaskFields construction"""
        try:
            # Extract fields from raw issue safely
            fields = raw_issue.fields if hasattr(raw_issue, 'fields') else None

            if not fields:
                logger.warning(f"No fields found in raw issue {raw_issue.key}")
                # Create minimal JiraTaskFields with default values
                return JiraTaskFields()
            else:
                # Safely extract each field with proper error handling and convert to expected format
                jira_task_fields = JiraTaskFields(
                    assignee=self._convert_to_dict(self._safe_get_field(fields, 'assignee'), 'accountId', 'active'),
                    project=self._convert_to_dict(self._safe_get_field(fields, 'project'), 'key'),
                    summary=self._safe_get_field(fields, 'summary') or "Test Task Copy"
                )
                return jira_task_fields

        except Exception as e:
            logger.error(f"Error converting raw issue {raw_issue.key} to JiraTaskFields: {str(e)}")
            # Return minimal JiraTaskFields object on error
            return JiraTaskFields()

    def _safe_get_field(self, fields, field_name: str) -> Any:
        """Safely get field value from Jira fields object"""
        try:
            if hasattr(fields, field_name):
                return getattr(fields, field_name)
            return None
        except (AttributeError, TypeError):
            logger.debug(f"Could not access field {field_name}")
            return None

    def _convert_to_dict(self, field_value, *keys):
        """Convert Jira field object to dictionary with specified keys"""
        if not field_value:
            return {}

        try:
            result = {}
            for key in keys:
                if hasattr(field_value, key):
                    result[key] = getattr(field_value, key)
                elif isinstance(field_value, dict) and key in field_value:
                    result[key] = field_value[key]
            return result
        except (AttributeError, TypeError):
            logger.debug(f"Could not convert field to dict: {field_value}")
            return {}

    def _convert_list_to_dict(self, field_list, *keys):
        """Convert list of Jira field objects to list of dictionaries"""
        if not field_list or not isinstance(field_list, (list, tuple)):
            return []

        try:
            result = []
            for item in field_list:
                item_dict = self._convert_to_dict(item, *keys)
                if item_dict:  # Only add non-empty dictionaries
                    result.append(item_dict)
            return result
        except (AttributeError, TypeError):
            logger.debug(f"Could not convert field list to dict list: {field_list}")
            return []

    def _extract_description(self, description_field) -> JiraDescription:
        """
        Extract description text from Jira PropertyHolder or string field.

        Delegates to universal ADF parser utility.

        Args:
            description_field: Raw description from Jira API

        Returns:
            JiraDescription object with structured content
        """
        return adf_parse_description(description_field)

    def _extract_text_from_adf(self, content) -> List[JiraContent]:
        """
        Extract structured content from Atlassian Document Format (ADF).

        Delegates to universal ADF parser utility.

        Args:
            content: ADF content list (list of blocks)

        Returns:
            List of JiraContent objects
        """
        return adf_extract_text_from_adf(content)

    def _extract_issue_links(self, issue_links) -> List[Dict[str, str]]:
        """Extract only the keys from issue links"""
        if not issue_links or not isinstance(issue_links, (list, tuple)):
            return []

        try:
            keys = []
            for link in issue_links:
                type_name = link.type.name
                if not type_name:
                    raise ValueError(f"Type name not found for link {link}")
                # Handle different link structures
                if hasattr(link, 'outwardIssue') and link.outwardIssue:
                    keys.append({
                        'key': link.outwardIssue.key,
                        'type_name': type_name
                    })
                elif hasattr(link, 'inwardIssue') and link.inwardIssue:
                    keys.append({
                        'key': link.inwardIssue.key,
                        'type_name': type_name
                    })
                elif isinstance(link, dict):
                    # Handle dict format
                    if 'outwardIssue' in link and link['outwardIssue']:
                        keys.append({
                            'key': link['outwardIssue'].get('key', ''),
                            'type_name': type_name
                        })
                    elif 'inwardIssue' in link and link['inwardIssue']:
                        keys.append({
                            'key': link['inwardIssue'].get('key', ''),
                            'type_name': type_name
                        })
            return [key for key in keys if key]  # Filter out empty keys
        except Exception as e:
            logger.debug(f"Could not extract issue link keys: {e}")
            return []

    def _extract_text_from_struct(self, data) -> str:
        """
        Extract plain text from Jira rich text structure (ADF) or string.

        Delegates to universal ADF parser utility.

        Args:
            data: ADF document or content (dict, PropertyHolder, or string)

        Returns:
            Plain text string
        """
        return adf_extract_text_flat(data)

    def _property_holder_to_dict(self, obj) -> Any:
        """
        Convert Jira PropertyHolder object to dictionary recursively.

        Preserves the full ADF structure including marks, attrs, etc.
        Delegates to universal ADF parser utility.

        Args:
            obj: PropertyHolder or any object to convert

        Returns:
            Dictionary representation of the object
        """
        return adf_property_holder_to_dict(obj)

    def _extract_latest_status(self, fields) -> Optional[JiraLatestStatus]:
        """
        Extract Latest Status field preserving raw ADF structure.

        Unlike _extract_text_from_struct which returns plain text,
        this method preserves the full ADF structure for style retention.
        Field ID is loaded from config/jira_custom_field.yaml via ConfigurationService.

        Args:
            fields: Jira issue fields object

        Returns:
            JiraLatestStatus with both raw ADF and extracted text
        """
        from qm_app.services.configuration_service.configuration_service import get_config_service

        try:
            # Get field ID from configuration
            config_service = get_config_service()
            field_id = config_service.get_value(
                'jira_custom_field',
                'latest_status.field_id',
                default='customfield_10050'
            )

            latest_status_field = self._safe_get_field(fields, field_id)

            if not latest_status_field:
                return None

            # Convert PropertyHolder to dict if needed
            if hasattr(latest_status_field, '__dict__'):
                raw_adf = self._property_holder_to_dict(latest_status_field)
            elif isinstance(latest_status_field, dict):
                raw_adf = latest_status_field
            else:
                logger.warning(f"Unexpected latest_status_field type: {type(latest_status_field)}")
                return None

            # Also extract plain text for display/analysis
            extracted_text = self._extract_text_from_struct(latest_status_field)

            return JiraLatestStatus.from_adf(raw_adf, extracted_text)

        except Exception as e:
            logger.debug(f"Could not extract latest status: {e}")
            return None

    def _extract_custom_fields(
        self,
        fields,
        options: JiraFetchOptions
    ) -> Optional[JiraCustomFields]:
        """
        Extract custom fields from Jira issue fields object based on fetch options.

        This method reads field IDs from config/jira_custom_field.yaml via ConfigurationService
        and extracts only the requested custom fields specified in options.custom_fields.

        Args:
            fields: Jira issue fields object
            options: JiraFetchOptions specifying which custom fields to fetch

        Returns:
            JiraCustomFields object or None if no custom fields requested

        Example:
            options = JiraFetchOptions(custom_fields=['affected_customers', 'release'])
            custom_fields = self._extract_custom_fields(raw_issue.fields, options)
        """
        from qm_app.services.configuration_service.configuration_service import get_config_service

        if not options.fetch_any_custom_fields:
            return None

        try:
            config_service = get_config_service()
            custom_fields = JiraCustomFields()

            # Iterate over requested custom fields
            for field_key in options.custom_fields:
                try:
                    # Get field configuration from jira_custom_field.yaml
                    field_config = config_service.get_value(
                        'jira_custom_field',
                        field_key,
                        default=None
                    )

                    if not field_config:
                        logger.warning(
                            f"Custom field '{field_key}' not found in jira_custom_field.yaml"
                        )
                        continue

                    field_id = field_config.get('field_id')
                    uses_adf = field_config.get('uses_adf', False)

                    if not field_id:
                        logger.warning(
                            f"Custom field '{field_key}' has no field_id configured"
                        )
                        continue

                    # Extract the field value
                    field_value = self._safe_get_field(fields, field_id)

                    if field_value:
                        if uses_adf:
                            # Handle ADF field
                            raw_adf = None
                            if options.include_raw_adf:
                                if hasattr(field_value, '__dict__'):
                                    raw_adf = self._property_holder_to_dict(field_value)
                                elif isinstance(field_value, dict):
                                    raw_adf = field_value

                            extracted_text = self._extract_text_from_struct(field_value)

                            adf_field = JiraADFField.from_adf(
                                raw_adf,
                                extracted_text,
                                field_id
                            )

                            # Set the field on JiraCustomFields using field_key
                            if field_key == 'affected_customers':
                                custom_fields.affected_customers = adf_field
                            else:
                                # Store in additional_fields for future custom fields
                                custom_fields.additional_fields[field_key] = adf_field.to_dict()
                        else:
                            # Handle non-ADF field (simple value)
                            custom_fields.additional_fields[field_key] = field_value

                except Exception as field_error:
                    logger.debug(
                        f"Could not extract custom field '{field_key}': {field_error}"
                    )
                    continue

            # Return None if no fields were actually extracted
            has_content = (
                custom_fields.affected_customers is not None
                or len(custom_fields.additional_fields) > 0
            )
            return custom_fields if has_content else None

        except Exception as e:
            logger.debug(f"Could not extract custom fields: {e}")
            return None

    def _extract_description_text(self, issue) -> str:
        """
        Extract plain text from Jira description field.
        Args:
            issue: Jira Issue object
        Returns:
            Plain text description or empty string
        """
        return self._extract_text_from_struct(self._safe_get(issue, 'description'))

    def _raw_issue_to_jira_issue(
        self,
        raw_issue,
        jira_comments: Optional[List[JiraComment]] = None,
        latest_status: Optional[JiraLatestStatus] = None,
        custom_fields: Optional[JiraCustomFields] = None
    ) -> JiraIssue:
        """
        Convert raw Jira issue to JiraIssue model.

        Args:
            raw_issue: Raw Jira issue object from API
            jira_comments: List of JiraComment objects (optional)
            latest_status: JiraLatestStatus object with ADF structure (optional)
            custom_fields: JiraCustomFields object with custom field data (optional)

        Returns:
            JiraIssue model instance
        """
        if jira_comments is None:
            jira_comments = []
        try:
            extract_description = self._extract_description_text(raw_issue)
        except Exception as e:
            logger.debug(f"Could not extract description text for issue {raw_issue.key}: {e}")
            extract_description = ""

        return JiraIssue(
            key=raw_issue.key,
            id=raw_issue.id,
            summary=self._safe_get(raw_issue, 'summary') or "",
            description=extract_description or self._safe_get(raw_issue, 'description'),
            status=self._safe_get(raw_issue, 'status').name if self._safe_get(raw_issue, 'status') else None,
            priority=self._safe_get(raw_issue, 'priority').name if self._safe_get(raw_issue, 'priority') else None,
            assignee=self._safe_get(raw_issue, 'assignee').displayName if self._safe_get(raw_issue, 'assignee') else None,
            reporter=self._safe_get(raw_issue, 'reporter').displayName if self._safe_get(raw_issue, 'reporter') else None,
            created=self._safe_get(raw_issue, 'created'),
            updated=self._safe_get(raw_issue, 'updated'),
            issuetype=self._safe_get(raw_issue, 'issuetype').name if self._safe_get(raw_issue, 'issuetype') else None,
            project=self._safe_get(raw_issue, 'project').name if self._safe_get(raw_issue, 'project') else None,
            labels=self._safe_get(raw_issue, 'labels', []),
            components=[comp.name for comp in self._safe_get(raw_issue, 'components', [])] if self._safe_get(raw_issue, 'components') else [],
            fixVersions=[version.name for version in self._safe_get(raw_issue, 'fixVersions', [])] if self._safe_get(raw_issue, 'fixVersions') else [],
            resolution=self._safe_get(raw_issue, 'resolution').name if self._safe_get(raw_issue, 'resolution') else None,
            url=f"{settings.JIRA_SERVER}/browse/{raw_issue.key}",
            comments=jira_comments,
            latest_status=latest_status,
            custom_fields=custom_fields,
            fetch_timestamp=time.time(),
            cached_at=time.time()
        )

    def get_data(
        self,
        issue_key: str,
        model: Type[T],
        fetch_comments: bool = False,
        fetch_latest_status: bool = False,
        options: Optional[JiraFetchOptions] = None
    ) -> Optional[T]:
        """
        Generic method to get issue data and convert to specified model type.
        This is the primary method for fetching data with cache support.

        Args:
            issue_key: The issue key to fetch (e.g., 'PROJ-123')
            model: The model class to convert to (JiraIssue or TestSetData)
            fetch_comments: Whether to fetch comments (legacy, prefer options)
            fetch_latest_status: Whether to fetch Latest Status (legacy, prefer options)
            options: JiraFetchOptions object for fine-grained control (preferred)

        Returns:
            Model object or None if not found
        """
        try:
            logger.info(f"Fetching issue data: {issue_key} as {model.__name__}")

            # Build options from legacy parameters if not provided
            if options is None:
                options = JiraFetchOptions(
                    comments=fetch_comments,
                    latest_status=fetch_latest_status
                )

            # Generate cache key based on model type and options
            model_name = model.__name__.lower()
            cache_suffix = options.to_cache_key_suffix()
            cache_key = self.cache_config.get_cache_key(model_name, f"{issue_key}:{cache_suffix}")

            # Try to get from cache first
            if self.cache_config.enable_cache:
                cached_data = safe_cache_get(cache_key)
                if cached_data:
                    logger.info(f"Retrieved {model_name} {issue_key} from cache")
                    # Convert cached dict back to model
                    if hasattr(model, 'from_dict'):
                        return model.from_dict(cached_data)
                    else:
                        logger.warning(f"Model {model.__name__} does not have from_dict method")

            # Use base service method to get raw issue
            raw_issue = self.get_issue_data_by_key(issue_key)
            if not raw_issue:
                return None

            # Convert to appropriate model
            result: T
            if model == JiraIssue:
                # Handle comments for JiraIssue
                jira_comments = []
                if options.comments:
                    comments = self._jira.comments(raw_issue)
                    jira_comments = [
                        JiraComment(
                            id=comment.id,
                            body=self._extract_text_from_struct(comment.body),
                            author=comment.author.displayName if comment.author else None,
                            created=comment.created,
                            updated=getattr(comment, 'updated', None)
                        )
                        for comment in comments
                    ]

                # Handle latest status for JiraIssue
                latest_status = None
                if options.latest_status:
                    fields = raw_issue.fields if hasattr(raw_issue, 'fields') else None
                    if fields:
                        latest_status = self._extract_latest_status(fields)

                # Handle custom fields for JiraIssue
                custom_fields = None
                if options.fetch_any_custom_fields:
                    fields = raw_issue.fields if hasattr(raw_issue, 'fields') else None
                    if fields:
                        custom_fields = self._extract_custom_fields(fields, options)

                result = self._raw_issue_to_jira_issue(
                    raw_issue, jira_comments, latest_status, custom_fields
                )  # type: ignore
            elif model == JiraTestSetFields:
                result = self._raw_issue_to_jira_test_set_fields(raw_issue)  # type: ignore
            elif model == JiraTaskFields:
                result = self._raw_issue_to_jira_task_fields(raw_issue)  # type: ignore
            else:
                raise ValueError(f"Unsupported model type: {model}")

            # Cache the result
            if self.cache_config.enable_cache:
                safe_cache_set(cache_key, result.to_dict(), timeout=self.cache_config.jql_results_ttl)
                logger.debug(f"Cached {model_name} {issue_key} with key: {cache_key}")

            logger.info(f"Successfully fetched {model_name} data: {issue_key}")
            return result

        except JIRAError as e:
            logger.error(f"Jira API error while fetching {model.__name__} {issue_key}: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error while fetching {model.__name__} {issue_key}: {str(e)}")
            return None

    def get_issue_data(
        self,
        issue_key: str,
        fetch_comments: bool = False,
        fetch_latest_status: bool = False,
        options: Optional[JiraFetchOptions] = None
    ) -> Optional[JiraIssue]:
        """
        Get complete issue data including comments and latest status for a specific issue key.
        This is the primary method for client usage with cache support.

        Args:
            issue_key: The issue key to fetch (e.g., 'PROJ-123')
            fetch_comments: Whether to fetch comments (legacy, prefer options)
            fetch_latest_status: Whether to fetch Latest Status (legacy, prefer options)
            options: JiraFetchOptions object for fine-grained control (preferred)

        Returns:
            JiraIssue object with comments/latest_status/custom_fields or None if not found
        """
        return self.get_data(issue_key, JiraIssue, fetch_comments, fetch_latest_status, options)

    def get_jira_test_set_fields(self, issue_key: str) -> Optional[JiraTestSetFields]:
        """
        Get test set data for a specific issue key.
        Converts Jira issue to JiraData model with relevant fields.

        Args:
            issue_key: The issue key to fetch (e.g., 'PROJ-123')

        Returns:
            JiraData object or None if not found
        """
        return self.get_data(issue_key, JiraTestSetFields, fetch_comments=False)

    def get_jira_task_fields(self, issue_key: str) -> Optional[JiraTaskFields]:
        """
        Get task data for a specific issue key.
        Converts Jira issue to JiraTaskFields model with relevant fields.

        Args:
            issue_key: The issue key to fetch (e.g., 'PROJ-123')

        Returns:
            JiraTaskFields object or None if not found
        """
        return self.get_data(issue_key, JiraTaskFields, fetch_comments=False)

    async def get_jira_test_set_fields_async(self, issue_key: str) -> Optional[JiraTestSetFields]:
        """
        Async version of get_test_set_data for better performance.

        Args:
            issue_key: The issue key to fetch

        Returns:
            JiraTestSetFields object or None if not found
        """
        return await sync_to_async(self.get_jira_test_set_fields)(issue_key)

    async def get_jira_task_fields_async(self, issue_key: str) -> Optional[JiraTaskFields]:
        """
        Async version of get_jira_task_fields for better performance.

        Args:
            issue_key: The issue key to fetch

        Returns:
            JiraTaskFields object or None if not found
        """
        return await sync_to_async(self.get_jira_task_fields)(issue_key)

    async def get_issue_data_async(
        self,
        issue_key: str,
        options: Optional[JiraFetchOptions] = None
    ) -> Optional[JiraIssue]:
        """
        Async version of get_issue_data for better performance.
        This is the primary async method for client usage.

        Args:
            issue_key: The issue key to fetch
            options: JiraFetchOptions object for fine-grained control (default: basic fetch)

        Returns:
            JiraIssue object with comments/latest_status/custom_fields or None if not found
        """
        # Use default options if not provided
        if options is None:
            options = JiraFetchOptions.default()

        return await sync_to_async(self.get_data)(
            issue_key, JiraIssue, options=options
        )

    async def batch_get_data_async(
        self,
        issue_keys: List[str],
        batch_size: int = 50,
        options: Optional[JiraFetchOptions] = None,
        fetch_function: Optional[Callable[[str], Awaitable[Any]]] = None
    ) -> List[Optional[T]]:
        """
        Batch process multiple issues with concurrency control.
        Optimized for client's high-frequency usage pattern.
        Returns list of model objects.

        Args:
            issue_keys: List of issue keys to fetch
            batch_size: Maximum concurrent requests (default from settings)
            options: JiraFetchOptions object for fine-grained control (default: basic fetch)
            fetch_function: Optional custom fetch function

        Returns:
            List of issue model objects (excludes failed requests)
        """
        if not issue_keys:
            return []

        # Use default options if not provided
        if options is None:
            options = JiraFetchOptions.default()

        if fetch_function is None:
            # Create default fetch function with options
            async def default_fetch(issue_key: str) -> JiraIssue | None:
                return await self.get_issue_data_async(
                    issue_key,
                    options=options
                )
            fetch_function = default_fetch

        # Call the base class batch method
        return await super().batch_get_issues_async(
            issue_keys=issue_keys,
            fetch_function=fetch_function,
            batch_size=batch_size
        )

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def get_issue_with_retry(
        self,
        issue_key: str,
        options: Optional[JiraFetchOptions] = None
    ) -> Optional[JiraIssue]:
        """
        Resilient issue fetching with exponential backoff retry.
        Use this for critical operations that must succeed.

        Args:
            issue_key: The issue key to fetch
            options: JiraFetchOptions object for fine-grained control (default: basic fetch)

        Returns:
            JiraIssue object or None if all retries failed
        """
        return await self.get_issue_data_async(
            issue_key, options=options
        )

    def get_projects(self) -> List[Dict[str, Any]]:
        """
        Get all projects with caching support.
        Returns list of dictionaries with 'key' and 'name' fields.

        Returns:
            List of project dictionaries with 'key' and 'name' fields
        """
        try:
            logger.info("Fetching all projects")

            # Generate cache key
            cache_key = self.cache_config.get_cache_key("projects", "all")

            # Try to get from cache first
            if self.cache_config.enable_cache:
                cached_data = safe_cache_get(cache_key)
                if cached_data:
                    logger.info("Retrieved projects from cache")
                    return cached_data

            # Call super method to get raw projects
            raw_projects = super().get_projects()

            # Convert to list of dictionaries using existing helper method
            projects = self._convert_list_to_dict(raw_projects, 'key', 'name')

            # sort by name ascending
            projects.sort(key=lambda x: x['name'])

            # Cache the result
            if self.cache_config.enable_cache:
                safe_cache_set(cache_key, projects, timeout=self.cache_config.field_metadata_ttl)
                logger.debug(f"Cached projects with key: {cache_key}")

            logger.info(f"Successfully fetched {len(projects)} projects")
            return projects

        except JIRAError as e:
            logger.error(f"Jira API error while fetching projects: {str(e)}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error while fetching projects: {str(e)}")
            return []

    def get_sprints(self) -> List[Dict[str, Any]]:
        """
        Get all sprints with caching support.
        Returns list of dictionaries with 'id' and 'name' fields.

        Returns:
            List of sprint dictionaries with 'id' and 'name' fields
        """
        try:
            logger.info("Fetching all sprints")

            # Generate cache key
            cache_key = self.cache_config.get_cache_key("sprints", "all")

            # Try to get from cache first
            if self.cache_config.enable_cache:
                cached_data = safe_cache_get(cache_key)
                if cached_data:
                    logger.info("Retrieved sprints from cache")
                    return cached_data

            # Call super method to get raw sprints
            raw_sprints = super().get_sprints()

            # Convert to list of dictionaries using existing helper method
            sprints = self._convert_list_to_dict(raw_sprints, 'id', 'name')

            # sort by name desc and limit by 50
            sprints.sort(key=lambda x: x['name'], reverse=True)
            sprints = sprints[:50]

            # Cache the result
            if self.cache_config.enable_cache:
                safe_cache_set(cache_key, sprints, timeout=self.cache_config.field_metadata_ttl)
                logger.debug(f"Cached sprints with key: {cache_key}")

            logger.info(f"Successfully fetched {len(sprints)} sprints")
            return sprints

        except JIRAError as e:
            logger.error(f"Jira API error while fetching sprints: {str(e)}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error while fetching sprints: {str(e)}")
            return []

    def get_versions(self) -> List[Dict[str, Any]]:
        """
        Get all versions with caching support.
        Returns list of dictionaries with 'id' and 'name' fields.

        Returns:
            List of version dictionaries with 'id' and 'name' fields
        """
        try:
            logger.info("Fetching all versions")

            # Generate cache key
            cache_key = self.cache_config.get_cache_key("versions", "all")

            # Try to get from cache first
            if self.cache_config.enable_cache:
                cached_data = safe_cache_get(cache_key)
                if cached_data:
                    logger.info("Retrieved versions from cache")
                    return cached_data

            # Call super method to get raw versions
            raw_versions = super().get_versions()

            # Convert to list of dictionaries using existing helper method
            versions = self._convert_list_to_dict(raw_versions, 'id', 'name')
            to_exclude = ['Urgent Research', 'Roadmap', 'Never', 'Unscheduled', 'Patch']

            # sort by name desc and limit by 50
            versions.sort(key=lambda x: x['name'], reverse=True)
            versions = versions[:50]
            versions = list(filter(lambda x: x['name'] not in to_exclude, versions))

            # Cache the result
            if self.cache_config.enable_cache:
                safe_cache_set(cache_key, versions, timeout=self.cache_config.field_metadata_ttl)
                logger.debug(f"Cached versions with key: {cache_key}")

            logger.info(f"Successfully fetched {len(versions)} versions")
            return versions

        except JIRAError as e:
            logger.error(f"Jira API error while fetching versions: {str(e)}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error while fetching versions: {str(e)}")
            return []


if __name__ == '__main__':
    jira_service = JiraService()

    # # Example 1: Get JiraIssue data
    # issue = jira_service.get_issue_data("BCEN-3322", fetch_comments=False)
    # print("JiraIssue:", issue)

    # Example 2: Get TestSetData
    # test_set = jira_service.get_jira_test_set_fields("BL-2040")
    # if test_set:
    #     test_set = test_set.to_dict()
    # print("TestSetData:", test_set)

    task = jira_service.get_jira_task_fields("BCEN-3322")
    print("JiraTaskFields:", task)

    # # Example 3: Get projects
    # projects = jira_service.get_projects()
    # print("Projects:", projects[:3] if projects else "No projects found")  # Show first 3 projects

    # # Example 4: Get sprints
    # sprints = jira_service.get_sprints()
    # print("Sprints:", sprints[:3] if sprints else "No sprints found")  # Show first 3 sprints

    # # Example 5: Get versions
    # versions = jira_service.get_versions()
    # print("Versions:", versions[:3] if versions else "No versions found")  # Show first 3 versions

    # # Example 6: Using generic get_data method directly
    # jira_issue_direct = jira_service.get_data("BL-200", JiraIssue, fetch_comments=True)
    # test_set_direct = jira_service.get_data("BL-202", TestSetData, fetch_comments=False)
    # print("Direct JiraIssue:", jira_issue_direct)
    # print("Direct TestSetData:", test_set_direct)
