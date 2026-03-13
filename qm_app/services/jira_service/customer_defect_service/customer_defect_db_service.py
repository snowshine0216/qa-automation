"""
Customer Defect Database Service.

Handles database operations for customer defect processing jobs and details.
Provides methods to save job status and defect details in batch.

Usage:
    db_service = CustomerDefectDBService()
    
    # Create job status
    job = await db_service.create_job_status_async(
        job_id="job_123",
        category="unscheduled"
    )
    
    # Update job status
    await db_service.update_job_status_async(
        job_id="job_123",
        status="completed",
        total_defects=10,
        processed_defects=10
    )
    
    # Save defect details in batch
    await db_service.save_defect_details_batch_async(
        job_id="job_123",
        category="unscheduled",
        jira_issues=[issue1, issue2, issue3]
    )
    
    # Get all jobs
    all_jobs = await db_service.get_all_jobs_async()
    
    # Get latest completed job
    latest_job = await db_service.get_latest_job_by_status_async(status="completed")
    
    # Get defects from latest completed job
    defects = await db_service.get_defects_by_latest_job_async(status="completed")
    
    # Get specific defect by job_id and key
    defect = await db_service.get_defect_detail_by_job_id_and_key_async(
        job_id="job_123",
        key="JIRA-456"
    )
    
    # Update proposed owner
    updated_defect = await db_service.update_proposed_owner_async(
        job_id="job_123",
        key="JIRA-456",
        new_proposed_owner="john.doe@example.com"
    )
"""

import sys
from pathlib import Path
from typing import List, Optional, Dict, Any, Set, Tuple
from datetime import datetime
from asgiref.sync import sync_to_async

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.models.customer_defect_service_model import (
    CustomerDefectJobStatus,
    CustomerDefectDetails
)
from qm_app.services.jira_service.models.jira_issue_model import JiraIssue
from qm_app.services.db_service.db_operation import bulk_update_or_create
from qm_app.utils.logger import app_logger as logger
from qm_app.utils.timezone_utils import get_today_by_current_time_utc_range, get_today_date, DEFAULT_TIMEZONE
from qm_app.services.jira_service.customer_defect_service.models.incremental_fetch_models import (
    IncrementalFetchResult
)


class CustomerDefectDBService:
    """
    Service for database operations related to customer defect processing.
    """

    def __init__(self):
        """Initialize the database service with timezone from config."""
        self.logger = logger
        self._timezone = self._load_timezone_from_config()

    def _load_timezone_from_config(self) -> str:
        """
        Load timezone from customer_defect_config.yaml.

        Returns:
            Timezone string from config (default: "UTC")
        """
        try:
            from qm_app.services.jira_service.customer_defect_service.customer_defect_config import (
                CustomerDefectConfig
            )
            config = CustomerDefectConfig.from_default()
            return config.timezone
        except Exception as e:
            self.logger.warning(f"Failed to load timezone from config: {e}, using default")
            return DEFAULT_TIMEZONE

    async def create_job_status_async(
        self,
        job_id: str,
        category: Optional[str] = None,
        status: str = "pending"
    ) -> CustomerDefectJobStatus:
        """
        Create a new job status record.

        Args:
            job_id: Unique job identifier
            category: Category being processed
            status: Initial status (default: "pending")

        Returns:
            CustomerDefectJobStatus instance
        """
        @sync_to_async
        def _create_job():
            job = CustomerDefectJobStatus.objects.create(
                job_id=job_id,
                category=category,
                status=status
            )
            self.logger.info(f"Created job status for job_id={job_id}, category={category}")
            return job

        return await _create_job()

    async def update_job_status_async(
        self,
        job_id: str,
        status: Optional[str] = None,
        total_defects: Optional[int] = None,
        processed_defects: Optional[int] = None,
        error_message: Optional[str] = None
    ) -> Optional[CustomerDefectJobStatus]:
        """
        Update job status record.

        Args:
            job_id: Unique job identifier
            status: New status
            total_defects: Total number of defects
            processed_defects: Number of processed defects
            error_message: Error message if job failed

        Returns:
            Updated CustomerDefectJobStatus instance or None if not found
        """
        @sync_to_async
        def _update_job():
            try:
                job = CustomerDefectJobStatus.objects.get(job_id=job_id)

                if status is not None:
                    job.status = status
                if total_defects is not None:
                    job.total_defects = total_defects
                if processed_defects is not None:
                    job.processed_defects = processed_defects
                if error_message is not None:
                    job.error_message = error_message

                job.save()
                self.logger.info(f"Updated job status for job_id={job_id}, status={status}")
                return job
            except CustomerDefectJobStatus.DoesNotExist:
                self.logger.error(f"Job status not found for job_id={job_id}")
                return None

        return await _update_job()

    async def get_job_status_async(self, job_id: str) -> Optional[CustomerDefectJobStatus]:
        """
        Get job status record.

        Args:
            job_id: Unique job identifier

        Returns:
            CustomerDefectJobStatus instance or None if not found
        """
        @sync_to_async
        def _get_job():
            try:
                return CustomerDefectJobStatus.objects.get(job_id=job_id)
            except CustomerDefectJobStatus.DoesNotExist:
                return None

        return await _get_job()

    async def save_defect_details_batch_async(
        self,
        job_id: str,
        category: str,
        jira_issues: List[JiraIssue]
    ) -> Dict[str, Any]:
        """
        Save defect details in batch using bulk operations.

        Args:
            job_id: Unique job identifier
            category: Defect category
            jira_issues: List of JiraIssue objects to save

        Returns:
            Dictionary with save statistics
        """
        @sync_to_async
        def _save_batch():
            # Prepare data for bulk_update_or_create
            objects_data = []
            error_count = 0

            for issue in jira_issues:
                try:
                    # Prepare defect data
                    defect_data = self._prepare_defect_data(job_id, category, issue)

                    # Create key dictionary for identification
                    key_dict = {
                        'job_id': job_id,
                        'key': issue.key
                    }

                    # Append tuple of (key_dict, data_dict)
                    objects_data.append((key_dict, defect_data))

                except Exception as e:
                    error_count += 1
                    self.logger.error(f"Error preparing defect data for {issue.key}: {str(e)}")

            # Use bulk_update_or_create for efficient database operations
            created_count = 0
            updated_count = 0

            if objects_data:
                try:
                    created_count, updated_count = bulk_update_or_create(
                        CustomerDefectDetails,
                        objects_data,
                        id_field=['job_id', 'key']
                    )
                except Exception as e:
                    self.logger.error(f"Error in bulk_update_or_create: {str(e)}")
                    error_count += len(objects_data)
                    created_count = 0
                    updated_count = 0

            total = created_count + updated_count + error_count
            self.logger.info(
                f"Batch save completed for job_id={job_id}, category={category}: "
                f"{created_count} created, {updated_count} updated, {error_count} errors"
            )

            return {
                'total': total,
                'saved': created_count,
                'updated': updated_count,
                'errors': error_count
            }

        return await _save_batch()

    def _prepare_defect_data(
        self,
        job_id: str,
        category: str,
        issue: JiraIssue
    ) -> Dict[str, Any]:
        """
        Prepare defect data for database insertion.

        Args:
            job_id: Unique job identifier
            category: Defect category
            issue: JiraIssue object

        Returns:
            Dictionary with defect data
        """
        # Parse datetime fields
        defect_created = self._parse_datetime(issue.created)
        defect_updated = self._parse_datetime(issue.updated)
        cached_at = datetime.fromtimestamp(issue.cached_at) if issue.cached_at else None

        # Get proposed owner and reason from issue
        # Check if issue has owner assignment information
        proposed_owner = issue.proposed_owner
        reason = None
        confidence = None

        # If issue has additional owner assignment info stored as attributes
        if hasattr(issue, 'owner_assignment'):
            assignment = issue.owner_assignment
            if assignment:
                proposed_owner = assignment.owner_name
                reason = assignment.reason
                confidence = assignment.confidence

        # Extract custom_fields data
        custom_fields_data = {}
        if issue.custom_fields:
            custom_fields_data = issue.custom_fields.to_dict()

        return {
            'category': category,
            'defect_id': issue.id,
            'summary': issue.summary,
            'description': issue.description or '',
            'status': issue.status or '',
            'priority': issue.priority,
            'assignee': issue.assignee,
            'reporter': issue.reporter,
            'defect_created': defect_created,
            'defect_updated': defect_updated,
            'issuetype': issue.issuetype or '',
            'project': issue.project or '',
            'labels': issue.labels,
            'components': issue.components,
            'fix_versions': issue.fixVersions,
            'comments': [comment.to_dict() for comment in issue.comments],
            'resolution': issue.resolution,
            'url': issue.url,
            'proposed_owner': proposed_owner,
            'reason': reason,
            'confidence': confidence,
            'cached_at': cached_at,
            'custom_fields': custom_fields_data,
        }

    def _parse_datetime(self, date_str: Optional[str]) -> Optional[datetime]:
        """
        Parse Jira datetime string to Python datetime.

        Args:
            date_str: ISO format datetime string

        Returns:
            datetime object or None
        """
        if not date_str:
            return None

        try:
            # Handle ISO format with timezone
            return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            self.logger.warning(f"Failed to parse datetime: {date_str}")
            return None

    async def get_defects_by_job_async(
        self,
        job_id: str,
        category: Optional[str] = None
    ) -> List[CustomerDefectDetails]:
        """
        Get all defects for a specific job.

        Args:
            job_id: Unique job identifier
            category: Optional category filter

        Returns:
            List of CustomerDefectDetails instances
        """
        @sync_to_async
        def _get_defects():
            queryset = CustomerDefectDetails.objects.filter(job_id=job_id)
            if category:
                queryset = queryset.filter(category=category)
            return list(queryset)

        return await _get_defects()

    async def delete_job_data_async(self, job_id: str) -> Dict[str, int]:
        """
        Delete all data for a specific job.

        Args:
            job_id: Unique job identifier

        Returns:
            Dictionary with deletion counts
        """
        @sync_to_async
        def _delete_data():
            # Delete defect details
            defects_deleted, _ = CustomerDefectDetails.objects.filter(job_id=job_id).delete()

            # Delete job status
            jobs_deleted, _ = CustomerDefectJobStatus.objects.filter(job_id=job_id).delete()

            self.logger.info(f"Deleted job data for job_id={job_id}: {defects_deleted} defects, {jobs_deleted} jobs")

            return {
                'defects_deleted': defects_deleted,
                'jobs_deleted': jobs_deleted
            }

        return await _delete_data()

    async def get_all_jobs_async(self) -> List[CustomerDefectJobStatus]:
        """
        Get all job status records.

        Returns:
            List of CustomerDefectJobStatus instances ordered by created_at desc
        """
        @sync_to_async
        def _get_all_jobs():
            return list(CustomerDefectJobStatus.objects.all().order_by('-created_at'))

        return await _get_all_jobs()

    async def get_latest_job_by_status_async(
        self,
        status: str = "completed"
    ) -> Optional[CustomerDefectJobStatus]:
        """
        Get the latest job filtered by status.

        Args:
            status: Job status to filter by (default: "completed")

        Returns:
            CustomerDefectJobStatus instance or None if not found
        """
        @sync_to_async
        def _get_latest_job():
            try:
                return CustomerDefectJobStatus.objects.filter(
                    status=status
                ).order_by('-created_at').first()
            except Exception as e:
                self.logger.error(f"Error getting latest job with status {status}: {str(e)}")
                return None

        return await _get_latest_job()

    async def get_defects_by_latest_job_async(
        self,
        status: str = "completed"
    ) -> List[CustomerDefectDetails]:
        """
        Get customer defects from the latest job with the specified status.

        Args:
            status: Job status to filter by (default: "completed")

        Returns:
            List of CustomerDefectDetails instances from the latest job
        """
        # Get latest job by status
        latest_job = await self.get_latest_job_by_status_async(status=status)

        if not latest_job:
            self.logger.warning(f"No job found with status={status}")
            return []

        # Get defects for that job
        return await self.get_defects_by_job_async(job_id=latest_job.job_id)

    async def get_defect_detail_by_job_id_and_key_async(
        self,
        job_id: str,
        key: str
    ) -> Optional[CustomerDefectDetails]:
        """
        Get a specific defect detail by job_id and key.

        Args:
            job_id: Unique job identifier
            key: Jira issue key

        Returns:
            CustomerDefectDetails instance or None if not found
        """
        @sync_to_async
        def _get_defect():
            try:
                return CustomerDefectDetails.objects.get(job_id=job_id, key=key)
            except CustomerDefectDetails.DoesNotExist:
                self.logger.warning(f"Defect not found for job_id={job_id}, key={key}")
                return None
            except Exception as e:
                self.logger.error(f"Error getting defect detail: {str(e)}")
                return None

        return await _get_defect()

    async def update_proposed_owner_async(
        self,
        job_id: str,
        key: str,
        new_proposed_owner: str
    ) -> Optional[CustomerDefectDetails]:
        """
        Update the new_proposed_owner field for a specific defect.

        Args:
            job_id: Unique job identifier
            key: Jira issue key
            new_proposed_owner: New owner to assign

        Returns:
            Updated CustomerDefectDetails instance or None if not found
        """
        @sync_to_async
        def _update_owner():
            try:
                defect = CustomerDefectDetails.objects.get(job_id=job_id, key=key)
                defect.new_proposed_owner = new_proposed_owner
                defect.save()
                self.logger.info(
                    f"Updated new_proposed_owner for job_id={job_id}, key={key} to {new_proposed_owner}"
                )
                return defect
            except CustomerDefectDetails.DoesNotExist:
                self.logger.error(f"Defect not found for job_id={job_id}, key={key}")
                return None
            except Exception as e:
                self.logger.error(f"Error updating proposed owner: {str(e)}")
                return None

        return await _update_owner()

    # ========================================================================
    # Incremental Fetch Methods
    # ========================================================================

    async def get_defect_keys_in_time_range_async(
        self,
        start_time: datetime,
        end_time: datetime,
        category: Optional[str] = None
    ) -> Set[str]:
        """
        Get unique defect keys with fetch_timestamp within a UTC time range.

        Uses the existing CustomerDefectDetails model's fetch_timestamp field.

        Args:
            start_time: Start of range (UTC datetime)
            end_time: End of range (UTC datetime)
            category: Optional category filter

        Returns:
            Set of unique defect keys within the time range
        """
        @sync_to_async
        def _query():
            queryset = CustomerDefectDetails.objects.filter(
                fetch_timestamp__gte=start_time,
                fetch_timestamp__lte=end_time
            )
            if category:
                queryset = queryset.filter(category=category)
            return set(queryset.values_list('key', flat=True).distinct())

        return await _query()

    async def get_defect_keys_fetched_today_async(
        self,
        category: Optional[str] = None
    ) -> Set[str]:
        """
        Get all defect keys that have been fetched today (in configured timezone).

        Uses timezone_utils.get_today_utc_range() for timezone conversion.

        Args:
            category: Optional category filter

        Returns:
            Set of defect keys already fetched today
        """
        start_utc, end_utc = get_today_by_current_time_utc_range(self._timezone, offset=1)
        return await self.get_defect_keys_in_time_range_async(
            start_time=start_utc,
            end_time=end_utc,
            category=category
        )

    async def filter_incremental_async(
        self,
        defects: List[CustomerDefectDetails],
        category: Optional[str] = None
    ) -> Tuple[List[CustomerDefectDetails], IncrementalFetchResult]:
        """
        Filter defects to exclude those already fetched today.

        Uses timezone_utils.get_today_date() for fetch_date in result.

        Args:
            defects: List of CustomerDefectDetails to filter
            category: Optional category filter for fetch history lookup

        Returns:
            Tuple of (filtered_defects, IncrementalFetchResult)
        """
        if not defects:
            return [], IncrementalFetchResult(
                original_count=0,
                filtered_count=0,
                excluded_count=0,
                fetch_date=get_today_date(self._timezone)
            )

        fetched_keys = await self.get_defect_keys_fetched_today_async(category)
        filtered_defects = [d for d in defects if d.key not in fetched_keys]
        excluded_keys = {d.key for d in defects if d.key in fetched_keys}

        return filtered_defects, IncrementalFetchResult(
            original_count=len(defects),
            filtered_count=len(filtered_defects),
            excluded_count=len(excluded_keys),
            excluded_keys=excluded_keys,
            fetch_date=get_today_date(self._timezone)
        )
