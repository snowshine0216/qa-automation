"""
Jira Copy Summary Service.
Provides summary and reporting functionality for Jira test set copy operations.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from django.db.models import Count, Q
from qm_app.models.jira_models import JiraJobStatus, JiraTestSetCreationStatus
from qm_app.utils.logger import app_logger as logger


class JiraSummaryService:
    """
    Service for generating summaries and reports of Jira test set copy operations.
    """

    def get_job_summary(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a comprehensive summary of a specific job.

        Args:
            job_id: UUID of the job

        Returns:
            Dictionary with job summary or None if not found
        """
        try:
            job = JiraJobStatus.objects.get(job_id=job_id)

            # Get test set creation statistics
            test_sets = JiraTestSetCreationStatus.objects.filter(job=job)

            # Calculate stage statistics
            stage_stats = {
                'create_test_set': {
                    'success': test_sets.filter(create_test_set_status='success').count(),
                    'failed': test_sets.filter(create_test_set_status='failed').count(),
                    'skipped': test_sets.filter(create_test_set_status='skipped').count(),
                    'pending': test_sets.filter(create_test_set_status='pending').count()
                },
                'update_story_points': {
                    'success': test_sets.filter(update_story_points_status='success').count(),
                    'failed': test_sets.filter(update_story_points_status='failed').count(),
                    'skipped': test_sets.filter(update_story_points_status='skipped').count(),
                    'pending': test_sets.filter(update_story_points_status='pending').count()
                },
                'create_sub_tasks': {
                    'success': test_sets.filter(create_sub_tasks_status='success').count(),
                    'failed': test_sets.filter(create_sub_tasks_status='failed').count(),
                    'skipped': test_sets.filter(create_sub_tasks_status='skipped').count(),
                    'pending': test_sets.filter(create_sub_tasks_status='pending').count()
                },
                'create_links': {
                    'success': test_sets.filter(create_links_status='success').count(),
                    'failed': test_sets.filter(create_links_status='failed').count(),
                    'skipped': test_sets.filter(create_links_status='skipped').count(),
                    'pending': test_sets.filter(create_links_status='pending').count()
                }
            }

            # Calculate overall statistics
            overall_stats = {
                'total_test_sets': test_sets.count(),
                'successful': test_sets.filter(overall_status='success').count(),
                'failed': test_sets.filter(overall_status='failed').count(),
                'partial_pass': test_sets.filter(overall_status='partial_pass').count(),
                'pending': test_sets.filter(overall_status='pending').count()
            }

            # Calculate success rate
            if overall_stats['total_test_sets'] > 0:
                success_rate = (overall_stats['successful'] + overall_stats['partial_pass']) / overall_stats['total_test_sets'] * 100
            else:
                success_rate = 0

            # Get error summary
            error_summary = self._get_error_summary(job)

            # Calculate duration
            duration = None
            if job.status in ['completed', 'failed', 'partial_pass']:
                duration = (job.updated_at - job.created_at).total_seconds()

            return {
                'job_id': str(job.job_id),
                'status': job.status,
                'progress_percentage': job.progress_percentage,
                'created_at': job.created_at.isoformat(),
                'updated_at': job.updated_at.isoformat(),
                'duration_seconds': duration,
                'filter_criteria': job.filter_criteria,
                'sprint_mapping': job.sprint_mapping,
                'target_release': job.target_release,
                'overall_statistics': overall_stats,
                'stage_statistics': stage_stats,
                'success_rate_percentage': round(success_rate, 2),
                'error_summary': error_summary,
                'formatted_results': job.formatted_results
            }

        except JiraJobStatus.DoesNotExist:
            return None
        except Exception as e:
            logger.error(f"Error generating job summary for {job_id}: {str(e)}")
            return None

    def _get_error_summary(self, job: JiraJobStatus) -> Dict[str, Any]:
        """
        Get error summary for a job.

        Args:
            job: JiraJobStatus instance

        Returns:
            Dictionary with error summary
        """
        # Job-level errors
        job_errors = job.error_messages or []
        job_warnings = job.warning_messages or []

        # Test set-level errors
        test_sets = JiraTestSetCreationStatus.objects.filter(job=job)
        test_set_errors = []
        test_set_warnings = []

        for test_set in test_sets:
            if test_set.error_messages:
                test_set_errors.extend(test_set.error_messages)
            if test_set.warning_messages:
                test_set_warnings.extend(test_set.warning_messages)

        # Count error types
        error_types = {}
        for error in job_errors + test_set_errors:
            error_type = error.get('type', 'Unknown')
            error_types[error_type] = error_types.get(error_type, 0) + 1

        return {
            'job_errors': job_errors,
            'job_warnings': job_warnings,
            'test_set_errors': test_set_errors,
            'test_set_warnings': test_set_warnings,
            'error_type_counts': error_types,
            'total_errors': len(job_errors) + len(test_set_errors),
            'total_warnings': len(job_warnings) + len(test_set_warnings)
        }

    def get_user_summary(self, ip_address: str, days: int = 30) -> Dict[str, Any]:
        """
        Get summary of all jobs for a user (IP address) over a specified period.

        Args:
            ip_address: User's IP address
            days: Number of days to look back

        Returns:
            Dictionary with user summary
        """
        try:
            # Calculate date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            # Get jobs for the user in the date range
            jobs = JiraJobStatus.objects.filter(
                ip_address=ip_address,
                created_at__gte=start_date,
                created_at__lte=end_date
            )

            # Calculate job statistics
            job_stats = {
                'total_jobs': jobs.count(),
                'completed': jobs.filter(status='completed').count(),
                'failed': jobs.filter(status='failed').count(),
                'partial_pass': jobs.filter(status='partial_pass').count(),
                'running': jobs.filter(status='running').count(),
                'queued': jobs.filter(status='queued').count()
            }

            # Calculate test set statistics
            test_sets = JiraTestSetCreationStatus.objects.filter(
                job__ip_address=ip_address,
                job__created_at__gte=start_date,
                job__created_at__lte=end_date
            )

            test_set_stats = {
                'total_test_sets': test_sets.count(),
                'successful': test_sets.filter(overall_status='success').count(),
                'failed': test_sets.filter(overall_status='failed').count(),
                'partial_pass': test_sets.filter(overall_status='partial_pass').count(),
                'pending': test_sets.filter(overall_status='pending').count()
            }

            # Calculate success rate
            if test_set_stats['total_test_sets'] > 0:
                success_rate = (test_set_stats['successful'] + test_set_stats['partial_pass']) / test_set_stats['total_test_sets'] * 100
            else:
                success_rate = 0

            # Get recent jobs
            recent_jobs = jobs.order_by('-created_at')[:10]
            recent_job_summaries = []

            for job in recent_jobs:
                recent_job_summaries.append({
                    'job_id': str(job.job_id),
                    'status': job.status,
                    'progress_percentage': job.progress_percentage,
                    'total_items_num': job.total_items_num,
                    'successful_items_num': job.successful_items_num,
                    'failed_items_num': job.failed_items_num,
                    'created_at': job.created_at.isoformat(),
                    'updated_at': job.updated_at.isoformat()
                })

            return {
                'ip_address': ip_address,
                'period_days': days,
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'job_statistics': job_stats,
                'test_set_statistics': test_set_stats,
                'overall_success_rate_percentage': round(success_rate, 2),
                'recent_jobs': recent_job_summaries
            }

        except Exception as e:
            logger.error(f"Error generating user summary for {ip_address}: {str(e)}")
            return {
                'ip_address': ip_address,
                'error': str(e)
            }

    def get_system_summary(self, days: int = 7) -> Dict[str, Any]:
        """
        Get system-wide summary of all copy operations.

        Args:
            days: Number of days to look back

        Returns:
            Dictionary with system summary
        """
        try:
            # Calculate date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            # Get all jobs in the date range
            jobs = JiraJobStatus.objects.filter(
                created_at__gte=start_date,
                created_at__lte=end_date
            )

            # Calculate job statistics
            job_stats = {
                'total_jobs': jobs.count(),
                'completed': jobs.filter(status='completed').count(),
                'failed': jobs.filter(status='failed').count(),
                'partial_pass': jobs.filter(status='partial_pass').count(),
                'running': jobs.filter(status='running').count(),
                'queued': jobs.filter(status='queued').count()
            }

            # Calculate test set statistics
            test_sets = JiraTestSetCreationStatus.objects.filter(
                job__created_at__gte=start_date,
                job__created_at__lte=end_date
            )

            test_set_stats = {
                'total_test_sets': test_sets.count(),
                'successful': test_sets.filter(overall_status='success').count(),
                'failed': test_sets.filter(overall_status='failed').count(),
                'partial_pass': test_sets.filter(overall_status='partial_pass').count(),
                'pending': test_sets.filter(overall_status='pending').count()
            }

            # Calculate success rate
            if test_set_stats['total_test_sets'] > 0:
                success_rate = (test_set_stats['successful'] + test_set_stats['partial_pass']) / test_set_stats['total_test_sets'] * 100
            else:
                success_rate = 0

            # Get unique users
            unique_users = jobs.values('ip_address').distinct().count()

            # Get top users by job count
            top_users = jobs.values('ip_address').annotate(
                job_count=Count('job_id')
            ).order_by('-job_count')[:10]

            return {
                'period_days': days,
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'job_statistics': job_stats,
                'test_set_statistics': test_set_stats,
                'overall_success_rate_percentage': round(success_rate, 2),
                'unique_users': unique_users,
                'top_users': list(top_users)
            }

        except Exception as e:
            logger.error(f"Error generating system summary: {str(e)}")
            return {
                'error': str(e)
            }

    def get_detailed_report(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a detailed report for a specific job including all test set details.

        Args:
            job_id: UUID of the job

        Returns:
            Dictionary with detailed report or None if not found
        """
        try:
            job = JiraJobStatus.objects.get(job_id=job_id)

            # Get basic summary
            summary = self.get_job_summary(job_id)
            if not summary:
                return None

            # Get detailed test set information
            test_sets = JiraTestSetCreationStatus.objects.filter(job=job)
            detailed_test_sets = []

            for test_set in test_sets:
                detailed_test_sets.append({
                    'id': test_set.id,
                    'test_set_key': test_set.test_set_key,
                    'new_test_set_key': test_set.new_test_set_key,
                    'overall_status': test_set.overall_status,
                    'progress_percentage': test_set.progress_percentage,
                    'stages': {
                        'create_test_set': {
                            'status': test_set.create_test_set_status,
                            'error': test_set.create_test_set_error
                        },
                        'update_story_points': {
                            'status': test_set.update_story_points_status,
                            'error': test_set.update_story_points_error
                        },
                        'create_sub_tasks': {
                            'status': test_set.create_sub_tasks_status,
                            'error': test_set.create_sub_tasks_error
                        },
                        'create_links': {
                            'status': test_set.create_links_status,
                            'error': test_set.create_links_error
                        }
                    },
                    'created_at': test_set.created_at.isoformat(),
                    'updated_at': test_set.updated_at.isoformat(),
                    'error_messages': test_set.error_messages,
                    'warning_messages': test_set.warning_messages
                })

            # Add detailed test sets to summary
            summary['detailed_test_sets'] = detailed_test_sets

            return summary

        except JiraJobStatus.DoesNotExist:
            return None
        except Exception as e:
            logger.error(f"Error generating detailed report for {job_id}: {str(e)}")
            return None


# Global instance
summary_service = JiraSummaryService()
