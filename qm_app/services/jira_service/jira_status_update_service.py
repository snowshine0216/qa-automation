"""
Jira Status Update Service.
Centralized service for updating Jira job and test set creation statuses.
Provides enable/disable functionality for status updates.
"""

import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, List
import django

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.models.jira_models import JiraJobStatus, JiraTestSetCreationStatus
from qm_app.utils.logger import app_logger as logger
# Initialize Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()

enable_status_updates = os.environ.get('JIRA_STATUS_UPDATES_ENABLED', 'true').lower() == 'true'


class JiraStatusUpdateService:
    """
    Centralized service for updating Jira job and test set creation statuses.
    Provides enable/disable functionality for status updates.
    """

    def __init__(self):
        """
        Initialize the status update service.

        Args:
            enable_status_updates: Whether to enable status updates. If None, uses environment variable.
        """
        self.logger = logger

        # Determine if status updates are enabled

        self.enabled = enable_status_updates

        self.logger.info(f"JiraStatusUpdateService initialized with status updates {'enabled' if self.enabled else 'disabled'}")

    def is_enabled(self) -> bool:
        """Check if status updates are enabled."""
        return self.enabled

    def enable_status_updates(self):
        """Enable status updates."""
        self.enabled = True
        self.logger.info("Status updates enabled")

    def disable_status_updates(self):
        """Disable status updates."""
        self.enabled = False
        self.logger.info("Status updates disabled")

    # Job Status Update Methods

    def create_job_record(self, ip_address: str, filter_criteria: Dict[str, Any],
                          sprint_mapping: Dict[str, Any], target_release: Dict[str, Any]) -> Optional[JiraJobStatus]:
        """
        Create a new job record in the database.

        Args:
            ip_address: IP address of the user
            filter_criteria: Filter criteria for the job
            sprint_mapping: Sprint mapping object with id and name
            target_release: Target release object with id and name

        Returns:
            JiraJobStatus instance or None if disabled
        """
        if not self.enabled:
            self.logger.debug("Status updates disabled, skipping job creation")
            return None

        try:
            job = JiraJobStatus.objects.create(
                ip_address=ip_address,
                status='queued',
                filter_criteria=filter_criteria,
                sprint_mapping=sprint_mapping,
                target_release=target_release,
                progress_percentage=0,
                total_items=0,
                processed_items=0
            )
            self.logger.info(f"Created job record {job.job_id} for IP {ip_address}")
            return job
        except Exception as e:
            self.logger.error(f"Failed to create job record: {str(e)}")
            raise

    def update_job_status(self, job_id: str, status: str, **kwargs) -> bool:
        """
        Update job status and other fields.

        Args:
            job_id: UUID of the job
            status: New status (queued/running/completed/failed/partial_pass)
            **kwargs: Additional fields to update

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping job status update for {job_id}")
            return True

        try:
            job = JiraJobStatus.objects.get(job_id=job_id)
            job.status = status

            # Update additional fields
            for key, value in kwargs.items():
                if hasattr(job, key):
                    setattr(job, key, value)

            job.save()
            self.logger.info(f"Updated job {job_id} status to {status}")
            return True
        except JiraJobStatus.DoesNotExist:
            self.logger.error(f"Job {job_id} not found")
            return False
        except Exception as e:
            self.logger.error(f"Failed to update job {job_id}: {str(e)}")
            return False

    def update_job_progress(self, job_id: str, processed_items_num: int,
                            total_items: List[str] = None, processed_items: List[str] = None,
                            successful_items: List[str] = None, failed_items: List[str] = None) -> bool:
        """
        Update job progress and items.

        Args:
            job_id: UUID of the job
            processed_items_num: Number of items processed
            total_items: List of all test set keys found
            processed_items: List of test set keys that were processed
            successful_items: List of test set keys that were successful
            failed_items: List of test set keys that failed

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping job progress update for {job_id}")
            return True

        try:
            job = JiraJobStatus.objects.get(job_id=job_id)
            job.update_progress(processed_items_num)

            if total_items is not None:
                job.total_items = total_items
                job.total_items_num = len(total_items)
            if processed_items is not None:
                job.processed_items = processed_items
            if successful_items is not None:
                job.successful_items = successful_items
                job.successful_items_num = len(successful_items)
            if failed_items is not None:
                job.failed_items = failed_items
                job.failed_items_num = len(failed_items)

            job.save()
            return True
        except JiraJobStatus.DoesNotExist:
            self.logger.error(f"Job {job_id} not found")
            return False
        except Exception as e:
            self.logger.error(f"Failed to update job progress {job_id}: {str(e)}")
            return False

    def add_job_error(self, job_id: str, error_type: str, message: str, test_set_key: str = None) -> bool:
        """
        Add an error message to the job.

        Args:
            job_id: UUID of the job
            error_type: Type of error
            message: Error message
            test_set_key: Related test set key (optional)

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping job error for {job_id}")
            return True

        try:
            job = JiraJobStatus.objects.get(job_id=job_id)
            job.add_error_message(error_type, message, test_set_key)
            return True
        except JiraJobStatus.DoesNotExist:
            self.logger.error(f"Job {job_id} not found")
            return False
        except Exception as e:
            self.logger.error(f"Failed to add error to job {job_id}: {str(e)}")
            return False

    def add_job_warning(self, job_id: str, warning_type: str, message: str, test_set_key: str = None) -> bool:
        """
        Add a warning message to the job.

        Args:
            job_id: UUID of the job
            warning_type: Type of warning
            message: Warning message
            test_set_key: Related test set key (optional)

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping job warning for {job_id}")
            return True

        try:
            job = JiraJobStatus.objects.get(job_id=job_id)
            job.add_warning_message(warning_type, message, test_set_key)
            return True
        except JiraJobStatus.DoesNotExist:
            self.logger.error(f"Job {job_id} not found")
            return False
        except Exception as e:
            self.logger.error(f"Failed to add warning to job {job_id}: {str(e)}")
            return False

    def complete_job(self, job_id: str, formatted_results: Dict[str, Any]) -> bool:
        """
        Mark job as completed and store results.

        Args:
            job_id: UUID of the job
            formatted_results: Final formatted results

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping job completion for {job_id}")
            return True

        try:
            job = JiraJobStatus.objects.get(job_id=job_id)
            job.progress_percentage = 100
            job.formatted_results = formatted_results

            # Determine final status based on test set results
            test_set_creations = JiraTestSetCreationStatus.objects.filter(job=job)
            if not test_set_creations.exists():
                job.status = 'failed'
            else:
                successful_count = test_set_creations.filter(overall_status='success').count()
                failed_count = test_set_creations.filter(overall_status='failed').count()
                partial_count = test_set_creations.filter(overall_status='partial_pass').count()

                if failed_count == 0 and partial_count == 0:
                    job.status = 'completed'
                elif successful_count > 0:
                    job.status = 'partial_pass'
                else:
                    job.status = 'failed'

            job.save()
            self.logger.info(f"Completed job {job_id} with status: {job.status}")
            return True
        except JiraJobStatus.DoesNotExist:
            self.logger.error(f"Job {job_id} not found")
            return False
        except Exception as e:
            self.logger.error(f"Failed to complete job {job_id}: {str(e)}")
            return False

    # Test Set Creation Status Update Methods

    def create_test_set_creation_status(self, job_id: str, test_set_key: str) -> Optional[JiraTestSetCreationStatus]:
        """
        Create a new test set creation status record.

        Args:
            job_id: UUID of the job
            test_set_key: Original test set key

        Returns:
            JiraTestSetCreationStatus instance or None if disabled/failed
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping test set creation status for {test_set_key}")
            return None

        try:
            job = JiraJobStatus.objects.get(job_id=job_id)
            test_set_status = JiraTestSetCreationStatus.objects.create(
                job=job,
                test_set_key=test_set_key,
                overall_status='pending'
            )
            self.logger.info(f"Created test set creation status for {test_set_key} in job {job_id}")
            return test_set_status
        except JiraJobStatus.DoesNotExist:
            self.logger.error(f"Job {job_id} not found")
            return None
        except Exception as e:
            self.logger.error(f"Failed to create test set creation status for {test_set_key}: {str(e)}")
            return None

    def update_test_set_stage_status(self, job_id: str, test_set_key: str, stage: str,
                                     status: str, error_message: str = None) -> bool:
        """
        Update a specific stage status for a test set creation.

        Args:
            job_id: UUID of the job
            test_set_key: Test set key
            stage: Stage name (create_test_set, update_story_points, create_sub_tasks, create_links)
            status: Status (pending, success, failed, skipped)
            error_message: Error message if status is failed

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping stage status update for {test_set_key}")
            return True

        try:
            test_set_status = JiraTestSetCreationStatus.objects.get(
                job__job_id=job_id,
                test_set_key=test_set_key
            )
            test_set_status.update_stage_status(stage, status, error_message)
            test_set_status.update_overall_status()

            self.logger.info(f"Updated {stage} status to {status} for {test_set_key}")
            return True
        except JiraTestSetCreationStatus.DoesNotExist:
            self.logger.error(f"Test set creation status not found for {test_set_key} in job {job_id}")
            return False
        except Exception as e:
            self.logger.error(f"Failed to update stage status for {test_set_key}: {str(e)}")
            return False

    def update_test_set_new_key(self, job_id: str, test_set_key: str, new_test_set_key: str) -> bool:
        """
        Update the new test set key after creation.

        Args:
            job_id: UUID of the job
            test_set_key: Original test set key
            new_test_set_key: Newly created test set key

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping new key update for {test_set_key}")
            return True

        try:
            test_set_status = JiraTestSetCreationStatus.objects.get(
                job__job_id=job_id,
                test_set_key=test_set_key
            )
            test_set_status.new_test_set_key = new_test_set_key
            test_set_status.save()

            self.logger.info(f"Updated new test set key to {new_test_set_key} for {test_set_key}")
            return True
        except JiraTestSetCreationStatus.DoesNotExist:
            self.logger.error(f"Test set creation status not found for {test_set_key} in job {job_id}")
            return False
        except Exception as e:
            self.logger.error(f"Failed to update new test set key for {test_set_key}: {str(e)}")
            return False

    def add_test_set_error(self, job_id: str, test_set_key: str, error_type: str,
                           message: str, stage: str = None) -> bool:
        """
        Add an error message to a specific test set creation.

        Args:
            job_id: UUID of the job
            test_set_key: Test set key
            error_type: Type of error
            message: Error message
            stage: Stage where error occurred (optional)

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping test set error for {test_set_key}")
            return True

        try:
            test_set_status = JiraTestSetCreationStatus.objects.get(
                job__job_id=job_id,
                test_set_key=test_set_key
            )
            test_set_status.add_error_message(error_type, message, stage)
            return True
        except JiraTestSetCreationStatus.DoesNotExist:
            self.logger.error(f"Test set creation status not found for {test_set_key} in job {job_id}")
            return False
        except Exception as e:
            self.logger.error(f"Failed to add error to test set {test_set_key}: {str(e)}")
            return False

    def add_test_set_warning(self, job_id: str, test_set_key: str, warning_type: str,
                             message: str, stage: str = None) -> bool:
        """
        Add a warning message to a specific test set creation.

        Args:
            job_id: UUID of the job
            test_set_key: Test set key
            warning_type: Type of warning
            message: Warning message
            stage: Stage where warning occurred (optional)

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping test set warning for {test_set_key}")
            return True

        try:
            test_set_status = JiraTestSetCreationStatus.objects.get(
                job__job_id=job_id,
                test_set_key=test_set_key
            )
            test_set_status.add_warning_message(warning_type, message, stage)
            return True
        except JiraTestSetCreationStatus.DoesNotExist:
            self.logger.error(f"Test set creation status not found for {test_set_key} in job {job_id}")
            return False
        except Exception as e:
            self.logger.error(f"Failed to add warning to test set {test_set_key}: {str(e)}")
            return False

    def update_test_set_overall_status(self, job_id: str, test_set_key: str) -> bool:
        """
        Update the overall status of a test set creation.

        Args:
            job_id: UUID of the job
            test_set_key: Test set key

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            self.logger.debug(f"Status updates disabled, skipping overall status update for {test_set_key}")
            return True

        try:
            test_set_status = JiraTestSetCreationStatus.objects.get(
                job__job_id=job_id,
                test_set_key=test_set_key
            )
            test_set_status.update_overall_status()
            return True
        except JiraTestSetCreationStatus.DoesNotExist:
            self.logger.error(f"Test set creation status not found for {test_set_key} in job {job_id}")
            return False
        except Exception as e:
            self.logger.error(f"Failed to update overall status for {test_set_key}: {str(e)}")
            return False


# Global instance for easy access
_status_update_service = None


def get_status_update_service() -> JiraStatusUpdateService:
    """
    Get the global status update service instance.

    Args:
        enable_status_updates: Whether to enable status updates. If None, uses environment variable.

    Returns:
        JiraStatusUpdateService instance
    """
    global _status_update_service
    if _status_update_service is None:
        _status_update_service = JiraStatusUpdateService()
    return _status_update_service


def reset_status_update_service():
    """Reset the global status update service instance."""
    global _status_update_service
    _status_update_service = None
