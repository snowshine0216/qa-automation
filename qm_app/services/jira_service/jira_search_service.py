"""
Jira Search Service for configurable JQL-based issue searching with caching support.
Provides flexible search capabilities with configurable filters and operators.

Features:
- Configurable JQL-based issue searching
- Redis caching with graceful fallback
- Search suggestions with field metadata caching
- Cache management and statistics
- Async/sync operation support
- Configurable cache TTL and behavior

Cache Configuration:
- Uses CacheConfig from jira_data_model.py for consistent caching behavior
- Supports different TTL values for different data types:
  - JQL search results: 30 minutes (configurable)
  - Field metadata (suggestions): 24 hours (configurable)
- Cache keys follow consistent naming patterns using CacheConfig.get_cache_key()
- Graceful fallback when Redis is unavailable

Usage:
    # Basic usage with default cache configuration
    search_service = JiraSearchService()
    
    # Custom cache configuration
    cache_config = CacheConfig(
        cache_key_prefix="jira:search_service:custom",
        jql_results_ttl=1800,  # 30 minutes
        field_metadata_ttl=86400,  # 24 hours
        enable_cache=True
    )
    search_service = JiraSearchService(cache_config=cache_config)
    
    # Search with caching
    result = search_service.search_issues(
        project_names=['QAC'],
        issue_types=['Test Set'],
        fields=['key']  # Only fetch key field for efficiency
    )
    # Access result properties
    issue_keys = result.issue_keys
    total = result.total
    
    # Get cache statistics
    cache_stats = search_service.get_cache_stats()
"""

from typing import List, Optional, Dict, Any
from asgiref.sync import sync_to_async
from jira.exceptions import JIRAError
import hashlib
import json
import sys
from pathlib import Path
# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.services.jira_service.jira_base_service import JiraBaseService
from qm_app.services.jira_service.models.jira_data_model import CacheConfig
from qm_app.services.jira_service.models.jira_search_model import JiraSearchResult
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.utils.logger import app_logger as logger


class JiraSearchService(JiraBaseService):
    """
    Jira Search Service that provides configurable JQL-based issue searching.
    Inherits from JiraBaseService and adds search-specific functionality.
    """

    def __init__(self, cache_config: Optional[CacheConfig] = None):
        """Initialize the Jira Search Service."""
        super().__init__()
        self.logger = logger
        self.cache_config = cache_config or CacheConfig(
            cache_key_prefix="jira:search_service",
            jql_results_ttl=1800,  # 30 minutes for search results
            field_metadata_ttl=86400,  # 24 hours for field metadata
            enable_cache=True
        )

    def _build_jql_query(
        self,
        releases: Optional[List[str]] = None,
        stages: Optional[List[str]] = None,
        project_names: Optional[List[str]] = None,
        keywords: Optional[List[str]] = None,
        issue_types: Optional[List[str]] = None,
        sprints: Optional[List[str]] = None,  # lists of sprint names
        custom_jql: Optional[str] = None,
        operator: str = "OR"
    ) -> str:
        """
        Build JQL query from provided parameters.

        Args:
            releases: List of release versions to filter by
            stages: List of stages to filter by
            project_names: List of project names to filter by
            keywords: List of keywords to search in summary/description
            issue_types: List of issue types to filter by
            custom_jql: Custom JQL query to append
            operator: Operator to use between list items (OR/AND)

        Returns:
            Complete JQL query string
        """
        jql_parts = []

        # Project filter
        if project_names:
            if len(project_names) == 1:
                jql_parts.append(f"project = \"{project_names[0]}\"")
            else:
                project_query = f" {operator} ".join([f"project = \"{key}\"" for key in project_names])
                jql_parts.append(f"({project_query})")

        # Issue type filter
        if issue_types:
            if len(issue_types) == 1:
                jql_parts.append(f"issuetype = \"{issue_types[0]}\"")
            else:
                type_query = f" {operator} ".join([f"issuetype = \"{type_name}\"" for type_name in issue_types])
                jql_parts.append(f"({type_query})")

        # Release filter (using fixVersion)
        if releases:
            if len(releases) == 1:
                jql_parts.append(f"Release = \"{releases[0]}\"")
            else:
                release_query = f" {operator} ".join([f"Release= \"{release}\"" for release in releases])
                jql_parts.append(f"({release_query})")

        # Stage filter (using custom field)
        if stages:
            if len(stages) == 1:
                jql_parts.append(f"\"Stage\" = \"{stages[0]}\"")
            else:
                stage_query = f" {operator} ".join([f"\"Stage\" = \"{stage}\"" for stage in stages])
                jql_parts.append(f"({stage_query})")

        # Keywords search in summary and description
        if keywords:
            # Construct individual OR conditions for each keyword in both summary and description
            keywords_list = keywords.split(',')  # type: ignore
            keyword_conditions = []
            for keyword in keywords_list:
                # Add both summary and description conditions for each keyword
                keyword = keyword.strip()
                keyword_conditions.append(f'summary ~ "{keyword}"')
                keyword_conditions.append(f'description ~ "{keyword}"')

            # Join all conditions with OR
            keyword_query = f"({' OR '.join(keyword_conditions)})"
            jql_parts.append(keyword_query)

        if sprints:
            if len(sprints) == 1:
                jql_parts.append(f"sprint = \"{sprints[0]}\"")
            else:
                sprint_query = f" {operator} ".join([f"sprint = \"{sprint}\"" for sprint in sprints])
                jql_parts.append(f"({sprint_query})")

        # Add custom JQL if provided
        # Extract ORDER BY clause if present to avoid wrapping it in parentheses
        order_by_clause = ""
        if custom_jql:
            # Check if custom_jql contains ORDER BY
            import re
            order_by_match = re.search(r'\s+ORDER\s+BY\s+.+$', custom_jql, re.IGNORECASE)
            if order_by_match:
                order_by_clause = order_by_match.group(0).strip()
                # Remove ORDER BY from custom_jql before wrapping in parentheses
                custom_jql_without_order = custom_jql[:order_by_match.start()].strip()
                if custom_jql_without_order:
                    jql_parts.append(f"({custom_jql_without_order})")
            else:
                jql_parts.append(f"({custom_jql})")

        # Combine all parts with AND
        if jql_parts:
            jql_query = " AND ".join(jql_parts)
        else:
            # Default query if no filters provided
            jql_query = ""

        # Add ordering if not present
        if order_by_clause:
            # Use the ORDER BY from custom_jql if it exists
            jql_query += f" {order_by_clause}"
        elif "ORDER BY" not in jql_query.upper():
            # Add default ordering if no ORDER BY is present
            if jql_query:
                jql_query += " ORDER BY created DESC"
            else:
                jql_query = "ORDER BY created DESC"

        return jql_query

    def _generate_cache_key(
        self,
        releases: Optional[List[str]] = None,
        stages: Optional[List[str]] = None,
        project_names: Optional[List[str]] = None,
        keywords: Optional[List[str]] = None,
        issue_types: Optional[List[str]] = None,
        sprints: Optional[List[str]] = None,
        custom_jql: Optional[str] = None,
        operator: str = "OR",
        start_at: int = 0
    ) -> str:
        """
        Generate cache key for search results using CacheConfig.

        Args:
            All search parameters

        Returns:
            Cache key string
        """
        cache_data = {
            "releases": sorted(releases) if releases else [],
            "stages": sorted(stages) if stages else [],
            "project_names": sorted(project_names) if project_names else [],
            "keywords": sorted(keywords) if keywords else [],
            "issue_types": sorted(issue_types) if issue_types else [],
            "sprints": sorted(sprints) if sprints else [],
            "custom_jql": custom_jql or "",
            "operator": operator,
            "start_at": start_at
        }

        cache_string = json.dumps(cache_data, sort_keys=True)
        cache_hash = hashlib.md5(cache_string.encode()).hexdigest()
        return self.cache_config.get_cache_key("jql_results", cache_hash)

    def search_issues(
        self,
        releases: Optional[List[str]] = None,
        stages: Optional[List[str]] = None,
        project_names: Optional[List[str]] = None,
        keywords: Optional[List[str]] = None,
        issue_types: Optional[List[str]] = None,
        custom_jql: Optional[str] = None,
        sprints: Optional[List[str]] = None,
        operator: str = "OR",
        start_at: int = 0,
        fields: Optional[List[str]] = None,
    ) -> JiraSearchResult:
        """
        Search for issues using JQL with configurable filters and caching.

        Args:
            releases: List of release versions to filter by
            stages: List of stages to filter by
            project_names: List of project names to filter by
            keywords: List of keywords to search in summary/description
            issue_types: List of issue types to filter by
            custom_jql: Custom JQL query to append
            sprints: List of sprint names to filter by
            operator: Operator to use between list items (OR/AND)
            start_at: Starting index for pagination
            fields: Specific fields to return (None for all fields)

        Returns:
            JiraSearchResult containing search results and metadata
        """
        try:
            self.logger.info(f"Starting Jira search with filters: releases={releases}, stages={stages}, "
                             f"project_names={project_names}, keywords={keywords}, issue_types={issue_types}")
            cache_key = ""
            # Check cache first if enabled
            if self.cache_config.enable_cache:
                cache_key = self._generate_cache_key(
                    releases=releases,
                    stages=stages,
                    project_names=project_names,
                    keywords=keywords,
                    issue_types=issue_types,
                    sprints=sprints,
                    custom_jql=custom_jql,
                    operator=operator,
                    start_at=start_at
                )

                cached_result = safe_cache_get(cache_key)
                if cached_result:
                    self.logger.info(f"Cache hit for search query: {cache_key}")
                    # Handle both dict (old cache) and JiraSearchResult (new cache)
                    if isinstance(cached_result, dict):
                        cached_result = JiraSearchResult.from_dict(cached_result)
                        cached_result.cached = True
                        return cached_result
                    return cached_result

            # Build JQL query
            jql_query = self._build_jql_query(
                releases=releases,
                stages=stages,
                project_names=project_names,
                keywords=keywords,
                issue_types=issue_types,
                sprints=sprints,
                custom_jql=custom_jql,
                operator=operator
            )

            self.logger.info(f"Generated JQL query: {jql_query}")

            # Prepare search parameters
            search_params = {
                'jql_str': jql_query,
                'maxResults': False,
                'startAt': start_at
            }

            if fields:
                search_params['fields'] = fields

            # Execute search
            self._operation_count += 1
            search_results = self._jira.search_issues(**search_params)

            # Extract issue keys
            issue_keys = [issue.key for issue in search_results]

            result = JiraSearchResult(
                total=search_results.total,
                start_at=start_at,
                issue_keys=issue_keys,
                jql_query=jql_query,
                has_more=(start_at + len(issue_keys)) < search_results.total,
                cached=False
            )

            # Cache the result if enabled
            if self.cache_config.enable_cache and cache_key and result.total > 0:
                safe_cache_set(cache_key, result, timeout=self.cache_config.jql_results_ttl)
                self.logger.info(f"Cached search results with key: {cache_key}")

            self.logger.info(f"Search completed: found {len(issue_keys)} issues out of {search_results.total} total")
            return result

        except JIRAError as e:
            self.logger.error(f"Jira API error during search: {str(e)}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error during search: {str(e)}")
            raise

    async def search_issues_async(
        self,
        releases: Optional[List[str]] = None,
        stages: Optional[List[str]] = None,
        project_names: Optional[List[str]] = None,
        keywords: Optional[List[str]] = None,
        issue_types: Optional[List[str]] = None,
        custom_jql: Optional[str] = None,
        sprints: Optional[List[str]] = None,
        operator: str = "OR",
        start_at: int = 0,
        fields: Optional[List[str]] = None
    ) -> JiraSearchResult:
        """
        Async version of search_issues for better performance.

        Args:
            Same as search_issues

        Returns:
            JiraSearchResult containing search results and metadata
        """
        return await sync_to_async(self.search_issues)(
            releases=releases,
            stages=stages,
            project_names=project_names,
            keywords=keywords,
            issue_types=issue_types,
            custom_jql=custom_jql,
            sprints=sprints,
            operator=operator,
            start_at=start_at,
            fields=fields
        )

    def get_search_suggestions(
        self,
        field_type: str,
        query: str = "",
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Get search suggestions for specific field types with caching.

        Args:
            field_type: Type of field (project, issuetype, version, etc.)
            query: Search query for filtering suggestions
            limit: Maximum number of suggestions to return

        Returns:
            List of suggestion dictionaries
        """
        try:
            # Check cache first if enabled
            if self.cache_config.enable_cache:
                cache_key = self.cache_config.get_cache_key(
                    "field_metadata",
                    f"{field_type}:{query}:{limit}"
                )

                cached_suggestions = safe_cache_get(cache_key)
                if cached_suggestions:
                    self.logger.info(f"Cache hit for search suggestions: {cache_key}")
                    return cached_suggestions

            suggestions = []

            if field_type == "project":
                projects = self._jira.projects()
                for project in projects:
                    if not query or query.lower() in project.name.lower() or query.lower() in project.key.lower():
                        suggestions.append({
                            'key': project.key,
                            'name': project.name,
                            'type': 'project'
                        })

            elif field_type == "issuetype":
                # Get issue types from a specific project or all projects
                projects = self._jira.projects()
                issue_types = set()

                for project in projects[:5]:  # Limit to first 5 projects for performance
                    try:
                        project_issue_types = self._jira.project_issue_types(project.key)
                        for issue_type in project_issue_types:
                            if not query or query.lower() in issue_type.name.lower():
                                issue_types.add(issue_type.name)
                    except Exception:
                        continue

                suggestions = [{'name': name, 'type': 'issuetype'} for name in sorted(issue_types)]

            elif field_type == "version":
                # Get versions from projects
                projects = self._jira.projects()
                versions = set()

                for project in projects[:5]:  # Limit to first 5 projects for performance
                    try:
                        project_versions = self._jira.project_versions(project.key)
                        for version in project_versions:
                            if not query or query.lower() in version.name.lower():
                                versions.add(version.name)
                    except Exception:
                        continue

                suggestions = [{'name': name, 'type': 'version'} for name in sorted(versions)]

            result = suggestions[:limit]

            # Cache the result if enabled
            if self.cache_config.enable_cache:
                cache_key = self.cache_config.get_cache_key(
                    "field_metadata",
                    f"{field_type}:{query}:{limit}"
                )
                safe_cache_set(cache_key, result, timeout=self.cache_config.field_metadata_ttl)
                self.logger.info(f"Cached search suggestions with key: {cache_key}")

            return result

        except Exception as e:
            self.logger.error(f"Error getting search suggestions for {field_type}: {str(e)}")
            return []

    def validate_jql(self, jql_query: str) -> Dict[str, Any]:
        """
        Validate a JQL query without executing it.

        Args:
            jql_query: JQL query to validate

        Returns:
            Dictionary with validation result
        """
        try:
            # Try to execute the query with maxResults=0 to validate without fetching data
            results = self._jira.search_issues(jql_str=jql_query, maxResults=0)

            return {
                'valid': True,
                'message': 'JQL query is valid',
                'results': results
            }

        except JIRAError as e:
            return {
                'valid': False,
                'message': f'JQL validation error: {str(e)}',
                'error_code': getattr(e, 'status_code', None)
            }
        except Exception as e:
            return {
                'valid': False,
                'message': f'Unexpected validation error: {str(e)}'
            }

    def clear_search_cache(self, cache_pattern: Optional[str] = None) -> bool:
        """
        Clear search-related cache entries.

        Args:
            cache_pattern: Optional pattern to match cache keys. If None, clears all search cache.

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            if not self.cache_config.enable_cache:
                self.logger.info("Cache is disabled, no cache to clear")
                return True

            if cache_pattern:
                # Clear specific cache entries matching pattern
                self.logger.info(f"Clearing cache entries matching pattern: {cache_pattern}")
                # Note: This would require Redis-specific implementation for pattern matching
                # For now, we'll log the intent
                self.logger.warning("Pattern-based cache clearing not implemented yet")
                return False
            else:
                # Clear all search-related cache entries
                self.logger.info("Clearing all search-related cache entries")
                # This would require Redis-specific implementation
                # For now, we'll log the intent
                self.logger.warning("Bulk cache clearing not implemented yet")
                return False

        except Exception as e:
            self.logger.error(f"Error clearing search cache: {str(e)}")
            return False

    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics for monitoring purposes.

        Returns:
            Dictionary with cache statistics
        """
        try:
            return {
                'cache_enabled': self.cache_config.enable_cache,
                'cache_key_prefix': self.cache_config.cache_key_prefix,
                'jql_results_ttl': self.cache_config.jql_results_ttl,
                'field_metadata_ttl': self.cache_config.field_metadata_ttl,
                'cache_config': self.cache_config.to_dict()
            }
        except Exception as e:
            self.logger.error(f"Error getting cache stats: {str(e)}")
            return {'error': str(e)}

    def update_cache_config(self, new_config: CacheConfig) -> bool:
        """
        Update cache configuration.

        Args:
            new_config: New cache configuration

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            self.cache_config = new_config
            self.logger.info(f"Updated cache configuration: {new_config.to_dict()}")
            return True
        except Exception as e:
            self.logger.error(f"Error updating cache config: {str(e)}")
            return False


# Example usage and testing
if __name__ == "__main__":
    # # Initialize the search service with custom cache configuration
    # cache_config = CacheConfig(
    #     cache_key_prefix="jira:search_service:test",
    #     jql_results_ttl=900,  # 15 minutes for testing
    #     field_metadata_ttl=3600,  # 1 hour for testing
    #     enable_cache=True
    # )
    search_service = JiraSearchService()

    try:
        # Example 1: Search by project and issue type (with caching)
        print("=== Example 1: Search by project and issue type (with caching) ===")
        result1 = search_service.search_issues(
            project_names=['BI-Integrations CTC'],
            issue_types=['Test Set'],
            releases=['25.09'],
            stages=['GA Build Validation']
        )
        print(f"Found {result1.total} issues: {result1.issue_keys}")

        # # Example 2: Search by keywords (will use cache if same query)
        # print("\n=== Example 2: Search by keywords (cached) ===")
        # result2 = search_service.search_issues(
        #     keywords=['test', 'validation']
        # )
        # print(f"Found {result2.total} issues: {result2.issue_keys}")

        # # Example 3: Search with custom JQL
        # print("\n=== Example 3: Search with custom JQL ===")
        # result3 = search_service.search_issues(
        #     project_names=['BI-Integrations CTC'],
        #     custom_jql="status != Done"
        # )
        # print(f"Found {result3.total} issues: {result3.issue_keys}")

        # # Example 4: Get search suggestions (with caching)
        # print("\n=== Example 4: Get project suggestions (cached) ===")
        # suggestions = search_service.get_search_suggestions("project", "QA", 5)
        # print(f"Project suggestions: {suggestions}")

        # # Example 5: Validate JQL
        # print("\n=== Example 5: Validate JQL ===")
        # validation = search_service.validate_jql("project = QAC AND issuetype = 'Test Set'")
        # print(f"JQL validation: {validation}")

        # # Example 6: Cache management
        # print("\n=== Example 6: Cache management ===")
        # cache_stats = search_service.get_cache_stats()
        # print(f"Cache stats: {cache_stats}")

        # # Example 7: Test cache hit (same query as Example 1)
        # print("\n=== Example 7: Test cache hit (same query as Example 1) ===")
        # result1_cached = search_service.search_issues(
        #     project_names=['BI-Integrations CTC'],
        #     issue_types=['Test Set'],
        #     releases=['25.09'],
        #     stages=['GA Build Validation']
        # )
        # print(f"Found {result1_cached.total} issues (should be cached): {result1_cached.issue_keys}")

    except Exception as e:
        print(f"Error during testing: {str(e)}")

    finally:
        # Close the service
        search_service.close()
