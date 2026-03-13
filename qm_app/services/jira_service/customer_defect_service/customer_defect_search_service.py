"""
Customer Defect Search Service.

This service extends JiraSearchService to provide category-specific searches
for customer defect workflows.

Cache Strategy:
- Inherits caching from JiraSearchService (Django cache backend)
- Cache TTL: 1 hour (3600 seconds) for customer defect queries
- Cache key pattern: "jira:customer_defect_search:jql_results:{query_hash}"
- Graceful fallback if cache is unavailable

Usage:
    config = CustomerDefectConfig.from_yaml('config.yaml')
    search_service = CustomerDefectSearchService(config)
    # Search with caching (default, inherited from parent)
    results = await search_service.search_unscheduled_defects_async()
    # Search without cache (not currently supported, would need parent class update)
    # Clear cache - handled by parent class cache configuration
"""

import asyncio
from pathlib import Path
import sys
from typing import List, Optional
from datetime import datetime, timedelta
import pytz


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.jira_service.customer_defect_service.defect_owner_assignment_service import DefectOwnerAssignmentService
from qm_app.services.jira_service.jira_search_service import JiraSearchService
from qm_app.services.jira_service.jira_service import JiraService
from qm_app.services.jira_service.models.jira_data_model import CacheConfig
from qm_app.services.jira_service.models.jira_issue_model import JiraIssue
from qm_app.services.jira_service.models.jira_search_model import JiraFetchOptions
from qm_app.utils.logger import app_logger as logger


class CustomerDefectSearchService(JiraSearchService):
    """
    Specialized search service for customer defect workflows.
    Provides pre-configured queries for each defect category.
    Caching is handled by the parent JiraSearchService class.
    """

    def __new__(cls, config=None):
        """
        Override __new__ to handle singleton pattern with arguments.

        Args:
            config: CustomerDefectConfig instance (ignored by singleton pattern)
        """
        # Call parent __new__ without arguments (singleton pattern)
        instance = super().__new__(cls)
        return instance

    def __init__(self, config=None):
        """
        Initialize the search service with custom cache configuration.

        Args:
            config: CustomerDefectConfig instance
        """
        # Only initialize once per instance to support singleton pattern
        if not hasattr(self, '_customer_defect_initialized'):
            if config is None:
                # Import here to avoid circular dependency
                from qm_app.services.jira_service.customer_defect_service.customer_defect_config import CustomerDefectConfig
                config = CustomerDefectConfig.from_default()

            self.config = config

            # Create cache configuration for customer defect searches
            # Uses 1 hour TTL as specified in original implementation
            cache_config = CacheConfig(
                cache_key_prefix="jira:customer_defect_search",
                jql_results_ttl=getattr(config, 'search_cache_ttl', 60),  # Default 1 min
                field_metadata_ttl=86400,  # 24 hours
                enable_cache=getattr(config, 'enable_cache', True)
            )

            # Call parent __init__ with cache configuration
            super().__init__(cache_config=cache_config)
            self.jira_service = JiraService()

            self.logger = logger

            # Mark as initialized
            self._customer_defect_initialized = True

    def _build_base_jql(self) -> str:
        """Build base JQL query common to all categories."""
        project_list = ", ".join([f'"{p}"' for p in self.config.project_keys])

        base_jql = (
            f'status != Done '
            f'AND type = Defect '
            f'AND "{self.config.affected_customers_field}" IS NOT EMPTY '
            f'AND project IN ({project_list})'
        )

        return base_jql

    async def search_unscheduled_defects_async(
        self,
        options: Optional[JiraFetchOptions] = None
    ) -> List[JiraIssue]:
        """
        Search for defects with Unscheduled or Empty release.
        Caching is handled automatically by the parent class.

        Args:
            options: JiraFetchOptions for custom field fetching (default: for_customer_defects)
        Returns:
            List of issue data dictionaries(key, summary, description, status, priority, assignee, reporter, created, updated, issuetype, project, labels, url comments)
        """
        # Default to customer defects options (includes affected_customers)
        if options is None:
            options = JiraFetchOptions.for_customer_defects()

        base_jql = self._build_base_jql()
        release_list = ", ".join([f"{r}" for r in self.config.unscheduled_releases])

        jql = (
            f'{base_jql} '
            f'AND "{self.config.release_field}" IN ({release_list}) '
            f'ORDER BY project ASC, {self.config.created_field_id} ASC, summary ASC'
        )

        self.logger.info(f"Executing Unscheduled defects search: {jql}")
        # Parent class handles caching automatically
        search_result = await self.search_issues_async(
            custom_jql=jql,
            fields=['key']  # Only fetch key field for efficiency
        )
        results = await self.jira_service.batch_get_data_async(
            search_result.issue_keys,
            options=options
        )
        return [r for r in results if r is not None]

    async def search_urgent_research_defects_async(
        self,
        no_update_days: int = 14,
        options: JiraFetchOptions = None
    ) -> List[JiraIssue]:
        """
        Search for defects in Urgent Research status without updates.
        Caching is handled automatically by the parent class.

        Args:
            no_update_days: Filter for defects not updated in last N days (None = all)
            options: JiraFetchOptions for custom field fetching (default: for_customer_defects)

        Returns:
            List of issue keys
        """
        # Default to customer defects options (includes affected_customers)
        if options is None:
            options = JiraFetchOptions.for_customer_defects()

        no_update_days = no_update_days or self.config.urgent_research_no_update_days

        base_jql = self._build_base_jql()

        jql = (
            f'{base_jql} '
            f'AND "{self.config.release_field}" = "{self.config.urgent_research_release}" '
            f'ORDER BY project ASC, {self.config.created_field_id} ASC, summary ASC'
        )

        self.logger.info(f"Executing Urgent Research defects search: {jql}")
        # Parent class handles caching automatically
        search_result = await self.search_issues_async(
            custom_jql=jql,
            fields=['key']  # Only fetch key field for efficiency
        )

        all_results = await self.jira_service.batch_get_data_async(
            search_result.issue_keys,
            options=options
        )

        # Filter by update date if specified
        if no_update_days and no_update_days > 0:

            cutoff_date = datetime.now(pytz.timezone(self.config.timezone)) - timedelta(days=no_update_days)
            filtered_results = []

            def _str_to_datetime(updated_str: str) -> datetime:
                """Convert Jira datetime string to timezone-aware datetime object."""
                if '+' in updated_str or updated_str.count('-') > 2:
                    # Remove timezone info and parse as naive datetime, then localize
                    updated_date = datetime.fromisoformat(
                        updated_str.replace('Z', '+00:00').rsplit('+', 1)[0].rsplit('-', 1)[0]
                    )
                    updated_date = pytz.timezone(self.config.timezone).localize(updated_date)
                else:
                    updated_date = datetime.fromisoformat(updated_str)
                    updated_date = pytz.timezone(self.config.timezone).localize(updated_date)
                return updated_date
            filtered_results = list(filter(lambda issue: _str_to_datetime(issue.updated) < cutoff_date, [r for r in all_results if r is not None]))

            self.logger.info(
                f"Filtered {len(filtered_results)} defects out of {len(all_results)} "
                f"that haven't been updated in {no_update_days} days"
            )
            return [r for r in filtered_results if r is not None]

        return [r for r in all_results if r is not None]

    async def search_future_release_defects_async(
        self,
        release_versions: List[str],
        options: JiraFetchOptions = None
    ) -> List[JiraIssue]:
        """
        Search for defects scheduled for future releases.
        Caching is handled automatically by the parent class.

        Args:
            release_versions: List of future release versions (e.g., ["26 H1", "26 H2"])
            options: JiraFetchOptions for custom field fetching (default: for_customer_defects)

        Returns:
            List of issue keys
        """
        # Default to customer defects options (includes affected_customers)
        if options is None:
            options = JiraFetchOptions.for_customer_defects()

        base_jql = self._build_base_jql()
        release_list = ", ".join([f'"{r}"' for r in release_versions])

        jql = (
            f'{base_jql} '
            f'AND "{self.config.release_field}" IN ({release_list}) '
            f'ORDER BY project ASC, {self.config.created_field_id} ASC, summary ASC'
        )

        self.logger.info(f"Executing Future Release defects search: {jql}")
        # Parent class handles caching automatically
        search_result = await self.search_issues_async(
            custom_jql=jql,
            fields=['key']  # Only fetch key field for efficiency
        )
        results = await self.jira_service.batch_get_data_async(
            search_result.issue_keys,
            options=options
        )
        return [r for r in results if r is not None]

    async def search_defects_requiring_rca_async(
        self,
        tracking_start_date: str = '',
        lookback_months: int = 3,
        timezone: str = '',
        project_list: Optional[List] = None,
        options: JiraFetchOptions = None
    ) -> List[JiraIssue]:
        """
        Search for fixed defects requiring RCA.
        Automatically calculates date ranges based on current date in specified timezone.
        Caching is handled automatically by the parent class.

        Args:
            tracking_start_date: Fixed start date for created filter (e.g., "2025-01-01")
            lookback_months: How many months back to check for resolved defects
            timezone: Timezone for current date calculation (default: Asia/Shanghai)
            project_list: Optional list of project keys to filter by (defaults to config)
            options: JiraFetchOptions for fine-grained control (default: for_rca_workflow)

        Returns:
            List of issue keys
        """
        # Default to RCA workflow options if not provided
        if options is None:
            options = JiraFetchOptions.for_rca_workflow()

        # Use config defaults if not provided
        tracking_start_date = tracking_start_date or self.config.rca_tracking_start_date
        lookback_months = lookback_months or self.config.rca_lookback_months
        timezone = timezone or self.config.timezone

        # Calculate dates dynamically
        from dateutil.relativedelta import relativedelta

        tz = pytz.timezone(timezone)
        current_date = datetime.now(tz)
        current_date_str = current_date.strftime('%Y-%m-%d')

        # Calculate resolved date range using relativedelta for accurate month calculation
        resolved_start_date = current_date - relativedelta(months=lookback_months)
        resolved_start_str = resolved_start_date.strftime('%Y-%m-%d')

        # resolved_start_str should be max of resolved_start_str and 2025-09-23
        resolved_start_str = max(resolved_start_str, '2025-09-23')
        project_list = project_list or self.config.project_keys
        project_str = ", ".join([f'"{p}"' for p in project_list])

        jql = (
            f'status = Done '
            f'AND type = Defect '
            f'AND "{self.config.affected_customers_field}" IS NOT EMPTY '
            f'AND created >= "{tracking_start_date}" '
            f'AND created <= "{current_date_str}" '
            f'AND resolution = Done '
            f'AND resolved >= "{resolved_start_str}" '
            # f'AND resolved <= "{current_date_str}" '
            f'AND ("{self.config.latest_status_field}" IS EMPTY OR "{self.config.latest_status_field}" !~ "RCA")'
            f'AND description !~ "RCA" '
            f'AND project IN ({project_str})'
        )

        self.logger.info(f"Executing RCA required defects search with dates: {jql}")
        # Parent class handles caching automatically
        search_result = await self.search_issues_async(
            custom_jql=jql,
            fields=['key']  # Only fetch key field for efficiency
        )
        results = await self.jira_service.batch_get_data_async(
            search_result.issue_keys,
            options=options
        )
        return [r for r in results if r is not None]


async def main():
    """
    Example usage showing both direct search and full processing workflow.

    For simple category searches, use CustomerDefectSearchService directly.
    For full workflow with owner assignment and reporting, use CustomerDefectProcessingService.
    """
    from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_service import (
        CustomerDefectProcessingService
    )
    from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_models import (
        DefectCategory
    )

    # Method 1: Direct search using CustomerDefectSearchService (low-level)
    print("=" * 80)
    print("Method 1: Direct Search (CustomerDefectSearchService)")
    print("=" * 80)

    search_service = CustomerDefectSearchService()
    unscheduled_defects = await search_service.search_defects_requiring_rca_async()
    print(f"\nFound {len(unscheduled_defects)} unscheduled defects")

    # Manual owner assignment if needed
    assignment_service = DefectOwnerAssignmentService()
    assigned_defects = await assignment_service.batch_assign_owners_async(
        jira_issues=unscheduled_defects,
        use_cache=True,
        batch_size=10
    )
    assigned_count = sum(1 for d in assigned_defects if d.proposed_owner)
    print(f"Assigned owners: {assigned_count}/{len(assigned_defects)}")

    # Method 2: Full processing workflow (recommended for complete automation)
    print("\n" + "=" * 80)
    print("Method 2: Full Processing Workflow (CustomerDefectProcessingService)")
    print("=" * 80)

    processing_service = CustomerDefectProcessingService()

    # Process single category
    print("\nProcessing UNSCHEDULED category...")
    result = await processing_service.identify_defects_by_category_async(
        category=DefectCategory.UNSCHEDULED,
        assign_owners=True,
        use_cache=True
    )
    print(f"  Total: {result.total_count}, Assigned: {result.assigned_count}")

    # Process all categories and generate report
    print("\nProcessing all categories...")
    batch_result = await processing_service.process_all_categories_async(
        assign_owners=True,
        use_cache=True
    )
    print(f"\n{batch_result.get_summary()}")

    # Generate Excel and JSON reports
    if batch_result.total_defects > 0:
        print("\nGenerating reports...")
        import uuid
        job_id = uuid.uuid4().hex[:8]
        report = await processing_service.generate_processing_report_async(
            job_id=job_id,
            batch_result=batch_result
        )
        print(f"  Excel: {report.excel_file_path}")
        print(f"  JSON: {report.json_file_path}")
    else:
        print("\nNo defects found, skipping report generation")

if __name__ == "__main__":
    asyncio.run(main())
