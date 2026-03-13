"""
GitHub Auto-Approve Service

Service for automatically approving GitHub pull requests based on configured rules.
Inherits from GitHubBaseService for GitHub API client management.
Uses async-first architecture for optimal performance.
"""

import os
import sys
import asyncio
from pathlib import Path
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone, timedelta
from github import GithubException
from asgiref.sync import sync_to_async

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[3]))

# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models/services
import django
django.setup()

from qm_app.services.github_service.github_base_service import GitHubBaseService
from qm_app.services.configuration_service.configuration_service import get_config_service
from qm_app.utils.retry import with_retry, retry_async_call
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.utils.logger import app_logger as logger
from qm_app.services.github_service.models.models import PRData, ApprovalResult


class GitHubAutoApproveService(GitHubBaseService):
    """
    Service for automatically approving GitHub pull requests based on
    configured rules and criteria.

    Inherits from GitHubBaseService for GitHub API client management.
    """

    def __init__(self):
        """Initialize the GitHub auto-approve service."""
        # Initialize base service (GitHub client) - singleton handled by base class
        super().__init__()

        # Check if auto-approve specific initialization is done
        if hasattr(self, '_auto_approve_initialized') and self._auto_approve_initialized:
            return

        self._auto_approve_initialized = True
        self.config_service = get_config_service()
        self._load_configuration()
        self._ttl = 300
        self._use_cache = True

    def _load_configuration(self) -> None:
        """Load auto-approve configuration from YAML file."""
        config = self.config_service.get_config('auto_approve')

        if not config:
            logger.error("Failed to load auto_approve configuration")
            raise ValueError("auto_approve.yaml configuration not found")

        # Load basic settings
        self.enabled = config.get('use_auto_approve', True)
        self.auto_approve_users = config.get('auto_approve_users', [])
        self.auto_approve_repos = config.get('auto_approve_repos', [])

        # Load advanced configuration
        config_section = config.get('config', {})
        self.approval_message = config_section.get(
            'approval_message',
            'LGTM! :tada:'
        )
        self.require_both = config_section.get('require_both', True)
        self.skip_labels = config_section.get('skip_labels', [])
        self.approval_delay = config_section.get('approval_delay', 60)
        self.max_files_changed = config_section.get('max_files_changed', 50)
        self.require_passing_checks = config_section.get(
            'require_passing_checks',
            True
        )
        self.enable_time_filter = config_section.get('enable_time_filter', False)
        self.time_filter_minutes = config_section.get('time_filter_minutes', 5)

        logger.info(
            f"Auto-approve configuration loaded: "
            f"enabled={self.enabled}, "
            f"users={len(self.auto_approve_users)}, "
            f"repos={len(self.auto_approve_repos)}, "
            f"time_filter={self.enable_time_filter} ({self.time_filter_minutes}min)"
        )

    def reload_configuration(self) -> None:
        """Reload configuration from YAML file."""
        self.config_service.reload_config('auto_approve')
        self._load_configuration()
        logger.info("Configuration reloaded successfully")

    def is_user_approved(self, username: str) -> bool:
        """
        Check if a user is in the auto-approve list.

        Args:
            username: GitHub username to check

        Returns:
            True if user is approved, False otherwise
        """
        return username in self.auto_approve_users

    def is_repo_approved(self, repo_full_name: str) -> bool:
        """
        Check if a repository is in the auto-approve list.

        Args:
            repo_full_name: Full repository name (e.g., "owner/repo")

        Returns:
            True if repository is approved, False otherwise
        """
        return repo_full_name in self.auto_approve_repos

    def is_pr_within_time_window(
        self,
        created_at: Optional[datetime],
        updated_at: Optional[datetime]
    ) -> tuple[bool, str]:
        """
        Check if a PR was created or updated within the configured time window.

        This function filters PRs based on their creation or update time. It checks
        whether the most recent activity (either creation or update) falls within
        the configured time window.

        Args:
            created_at: PR creation timestamp (datetime object)
            updated_at: PR last update timestamp (datetime object)

        Returns:
            Tuple of (is_within_window: bool, reason: str)
        """
        # If time filter is disabled, always return True
        if not self.enable_time_filter:
            return True, "Time filter is disabled"

        # Check if timestamps are available
        if not created_at and not updated_at:
            logger.warning("PR has no creation or update timestamp")
            return False, "Missing timestamp information"

        # Get current time in UTC
        now = datetime.now(timezone.utc)

        # Calculate time window
        time_window = timedelta(minutes=self.time_filter_minutes)
        cutoff_time = now - time_window

        # Use the most recent timestamp (updated_at or created_at)
        most_recent: Optional[datetime] = updated_at or created_at
        if updated_at and created_at:
            most_recent = max(updated_at, created_at)

        # This should never happen due to check above, but type checker needs it
        if most_recent is None:
            return False, "Missing timestamp information"

        # Ensure timezone awareness
        if most_recent.tzinfo is None:
            most_recent = most_recent.replace(tzinfo=timezone.utc)

        # Check if PR is within time window
        if most_recent >= cutoff_time:
            time_diff = (now - most_recent).total_seconds() / 60  # Convert to minutes
            return True, f"PR activity within window ({time_diff:.1f} minutes ago)"
        else:
            time_diff = (now - most_recent).total_seconds() / 60  # Convert to minutes
            return False, (
                f"PR activity outside window ({time_diff:.1f} minutes ago, "
                f"threshold: {self.time_filter_minutes} minutes)"
            )

    def should_auto_approve(
        self,
        username: str,
        repo_full_name: str,
        pr_data: Optional[Dict[str, Any]] = None
    ) -> tuple[bool, str]:
        """
        Determine if a PR should be auto-approved based on configured rules.

        Args:
            username: GitHub username of PR author
            repo_full_name: Full repository name (e.g., "owner/repo")
            pr_data: Optional PR data for additional checks

        Returns:
            Tuple of (should_approve: bool, reason: str)
        """
        if not self.enabled:
            return False, "Auto-approve is disabled globally"

        user_approved = self.is_user_approved(username)
        repo_approved = self.is_repo_approved(repo_full_name)

        # Check basic criteria based on require_both setting
        if self.require_both:
            if not (user_approved and repo_approved):
                return False, (
                    f"Requires both user ({user_approved}) and "
                    f"repo ({repo_approved}) approval"
                )
        else:
            if not (user_approved or repo_approved):
                return False, "Neither user nor repo is approved"

        # Additional checks if PR data is provided
        if pr_data:
            # Check labels
            pr_labels = [label.get('name', '') for label in pr_data.get('labels', [])]
            for skip_label in self.skip_labels:
                if skip_label in pr_labels:
                    return False, f"PR has skip label: {skip_label}"

            # Check files changed
            files_changed = pr_data.get('changed_files', 0)
            if files_changed > self.max_files_changed:
                return False, (
                    f"PR exceeds max files changed: "
                    f"{files_changed} > {self.max_files_changed}"
                )

            # Note: Time window filtering is now done at PR fetch stage
            # (see _process_repository_prs_async method)

        return True, "All criteria met for auto-approval"

    def approve_pull_request(
        self,
        repo_full_name: str,
        pr_number: int,
        comment: Optional[str] = None
    ) -> ApprovalResult:
        """
        Approve a pull request (synchronous version).

        Args:
            repo_full_name: Full repository name (e.g., "owner/repo")
            pr_number: PR number to approve
            comment: Optional approval comment (uses default if not provided)

        Returns:
            ApprovalResult dataclass instance
        """
        approval_comment = comment or self.approval_message

        @with_retry(max_attempts=3, min_wait=1.0, max_wait=10.0, jitter=1.0)
        def _approve():
            repo = self.github_client.get_repo(repo_full_name)
            pr = repo.get_pull(pr_number)

            # Create approval review
            review = pr.create_review(
                event='APPROVE',
                body=approval_comment
            )

            logger.info(
                f"Auto-approved PR #{pr_number} in {repo_full_name} "
                f"by {pr.user.login}"
            )

            return ApprovalResult(
                success=True,
                repo=repo_full_name,
                pr_number=pr_number,
                pr_title=pr.title,
                pr_author=pr.user.login,
                review_id=review.id,
                review_url=review.html_url,
                message='PR auto-approved successfully'
            )

        try:
            return _approve()
        except GithubException as e:
            logger.error(
                f"Failed to approve PR #{pr_number} in {repo_full_name}: "
                f"{e.status} - {e.data}"
            )
            return ApprovalResult(
                success=False,
                repo=repo_full_name,
                pr_number=pr_number,
                error=str(e),
                message='Failed to auto-approve PR'
            )
        except Exception as e:
            logger.error(
                f"Unexpected error approving PR #{pr_number} in "
                f"{repo_full_name}: {e}",
                exc_info=True
            )
            return ApprovalResult(
                success=False,
                repo=repo_full_name,
                pr_number=pr_number,
                error=str(e),
                message='Unexpected error during approval'
            )

    async def approve_pull_request_async(
        self,
        repo_full_name: str,
        pr_number: int,
        comment: Optional[str] = None,
    ) -> ApprovalResult:
        """
        Approve a pull request (async version).

        Args:
            repo_full_name: Full repository name (e.g., "owner/repo")
            pr_number: PR number to approve
            comment: Optional approval comment

        Returns:
            ApprovalResult dataclass instance
        """
        if self._use_cache:
            cache_key = f"github_auto_approve:approve:{repo_full_name}:{pr_number}"
            cached_result = safe_cache_get(cache_key)
            if cached_result:
                logger.info(f"PR #{pr_number} in {repo_full_name} already approved (cached)")
                return ApprovalResult(
                    success=True,
                    repo=repo_full_name,
                    pr_number=pr_number,
                    skipped=True,
                    message='Already PR auto-approved, skip it'
                )

        approval_comment = comment or self.approval_message

        async def _approve():
            # Wrap PyGithub sync calls with sync_to_async
            get_repo_async = sync_to_async(self.github_client.get_repo)
            repo = await get_repo_async(repo_full_name)

            get_pull_async = sync_to_async(repo.get_pull)
            pr = await get_pull_async(pr_number)

            create_review_async = sync_to_async(pr.create_review)
            review = await create_review_async(
                event='APPROVE',
                body=approval_comment
            )

            logger.info(
                f"Auto-approved PR #{pr_number} in {repo_full_name} "
                f"by {pr.user.login}"
            )

            return ApprovalResult(
                success=True,
                repo=repo_full_name,
                pr_number=pr_number,
                pr_title=pr.title,
                pr_author=pr.user.login,
                review_id=review.id,
                review_url=review.html_url,
                message='PR auto-approved successfully'
            )

        try:
            result = await retry_async_call(
                _approve,
                max_attempts=3,
                min_wait=1.0,
                max_wait=10.0,
                jitter=1.0
            )

            if self._use_cache and result.success:
                cache_key = f"github_auto_approve:approve:{repo_full_name}:{pr_number}"
                # TTL 5 minutes = 300 seconds
                safe_cache_set(cache_key, "approved", timeout=self._ttl)

            return result
        except GithubException as e:
            logger.error(
                f"Failed to approve PR #{pr_number} in {repo_full_name}: "
                f"{e.status} - {e.data}"
            )
            return ApprovalResult(
                success=False,
                repo=repo_full_name,
                pr_number=pr_number,
                error=str(e),
                message='Failed to auto-approve PR'
            )
        except Exception as e:
            logger.error(
                f"Unexpected error approving PR #{pr_number} in "
                f"{repo_full_name}: {e}",
                exc_info=True
            )
            return ApprovalResult(
                success=False,
                repo=repo_full_name,
                pr_number=pr_number,
                error=str(e),
                message='Unexpected error during approval'
            )

    def _create_pr_data(self, pr) -> PRData:
        """
        Create PRData instance from GitHub PR object.

        Args:
            pr: PyGithub PullRequest object

        Returns:
            PRData dataclass instance
        """
        return PRData(
            title=pr.title,
            user=pr.user.login,
            state=pr.state,
            labels=[{'name': label.name} for label in pr.labels],
            changed_files=pr.changed_files,
            mergeable_state=pr.mergeable_state,
            created_at=pr.created_at,
            updated_at=pr.updated_at
        )

    async def process_pull_request(
        self,
        repo_full_name: str,
        pr_number: int
    ) -> ApprovalResult:
        """
        Process a PR for auto-approval (fetch PR data and approve if eligible).

        This is an async method that uses sync_to_async to wrap PyGithub calls,
        making it safe to use in Django async views.

        Args:
            repo_full_name: Full repository name (e.g., "owner/repo")
            pr_number: PR number to process

        Returns:
            ApprovalResult dataclass instance
        """
        try:
            # Wrap PyGithub sync calls with sync_to_async
            get_repo_async = sync_to_async(self.github_client.get_repo)
            repo = await get_repo_async(repo_full_name)

            get_pull_async = sync_to_async(repo.get_pull)
            pr = await get_pull_async(pr_number)

            # Create PR data model (pure function, no async needed)
            pr_data = self._create_pr_data(pr)

            # Check if should auto-approve (sync method, no async needed)
            should_approve, reason = self.should_auto_approve(
                username=pr_data.user,
                repo_full_name=repo_full_name,
                pr_data={
                    'labels': pr_data.labels,
                    'changed_files': pr_data.changed_files,
                    'created_at': pr_data.created_at,
                    'updated_at': pr_data.updated_at
                }
            )

            if not should_approve:
                logger.debug(
                    f"Skipping auto-approve for PR #{pr_number} in "
                    f"{repo_full_name}: {reason}"
                )
                return ApprovalResult(
                    success=False,
                    repo=repo_full_name,
                    pr_number=pr_number,
                    pr_data=pr_data,
                    skipped=True,
                    reason=reason,
                    message=f'Skipped: {reason}'
                )

            # Check if already approved (wrap PyGithub call)
            # get_reviews_async = sync_to_async(pr.get_reviews)
            # reviews = await get_reviews_async()

            # for review in reviews:
            #     if review.state == 'APPROVED':
            #         logger.info(
            #             f"PR #{pr_number} in {repo_full_name} already has approval"
            #         )
            #         return ApprovalResult(
            #             success=True,
            #             repo=repo_full_name,
            #             pr_number=pr_number,
            #             pr_data=pr_data,
            #             already_approved=True,
            #             message='PR already has approval'
            #         )

            # Approve the PR using async version
            result = await self.approve_pull_request_async(repo_full_name, pr_number)
            result.pr_data = pr_data
            return result

        except GithubException as e:
            logger.error(
                f"GitHub API error processing PR #{pr_number} in "
                f"{repo_full_name}: {e.status} - {e.data}"
            )
            return ApprovalResult(
                success=False,
                repo=repo_full_name,
                pr_number=pr_number,
                error=str(e),
                message='Failed to process PR'
            )
        except Exception as e:
            logger.error(
                f"Error processing PR #{pr_number} in {repo_full_name}: {e}",
                exc_info=True
            )
            return ApprovalResult(
                success=False,
                repo=repo_full_name,
                pr_number=pr_number,
                error=str(e),
                message='Unexpected error processing PR'
            )

    async def batch_process_pull_requests_async(
        self,
        pr_list: List[Dict[str, Any]]
    ) -> List[ApprovalResult]:
        """
        Process multiple PRs for auto-approval asynchronously with concurrency.

        This method uses asyncio.gather to process PRs concurrently, significantly
        improving performance when processing multiple PRs.

        Args:
            pr_list: List of dictionaries with 'repo' and 'pr_number' keys

        Returns:
            List of ApprovalResult instances
        """
        async def _process_single_pr(pr_info: Dict[str, Any]) -> ApprovalResult:
            """Process a single PR asynchronously."""
            repo = pr_info.get('repo')
            pr_number = pr_info.get('pr_number')

            if not repo or not pr_number:
                logger.warning(f"Invalid PR info: {pr_info}")
                return ApprovalResult(
                    success=False,
                    repo=repo or 'unknown',
                    pr_number=pr_number or 0,
                    error='Missing repo or pr_number',
                    message='Invalid PR information'
                )

            # Call async process_pull_request directly (no executor needed)
            result = await self.process_pull_request(repo, pr_number)
            return result

        # Process all PRs concurrently
        results = await asyncio.gather(
            *[_process_single_pr(pr_info) for pr_info in pr_list],
            return_exceptions=True
        )

        # Handle any exceptions
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                pr_info = pr_list[i]
                logger.error(f"Exception processing PR {pr_info}: {result}", exc_info=True)
                processed_results.append(
                    ApprovalResult(
                        success=False,
                        repo=pr_info.get('repo', 'unknown'),
                        pr_number=pr_info.get('pr_number', 0),
                        error=str(result),
                        message='Exception during processing'
                    )
                )
            else:
                processed_results.append(result)

        # Log summary
        successful = sum(1 for r in processed_results if r.success)
        logger.info(
            f"Batch processed {len(processed_results)} PRs: "
            f"{successful} successful, {len(processed_results) - successful} failed"
        )

        return processed_results

    async def _process_repository_prs_async(
        self,
        repo_name: str
    ) -> List[ApprovalResult]:
        """
        Process all open PRs in a single repository asynchronously.

        This is a separate async method to improve modularity and performance.
        It processes all PRs in one repository concurrently.

        Args:
            repo_name: Full repository name (e.g., "owner/repo")

        Returns:
            List of ApprovalResult instances for all PRs in the repository
        """
        try:
            logger.info(f"Processing repository: {repo_name}")

            # Fetch repository and open PRs using sync_to_async
            get_repo_async = sync_to_async(self.github_client.get_repo)
            repo = await get_repo_async(repo_name)

            get_pulls_async = sync_to_async(repo.get_pulls)
            pulls = await get_pulls_async('open')

            # Convert PaginatedList to list (wrap list() call)
            list_async = sync_to_async(list)
            pull_list = await list_async(pulls)

            if not pull_list:
                logger.info(f"No open PRs found in {repo_name}")
                return []

            logger.info(f"Found {len(pull_list)} open PRs in {repo_name}")

            # Filter out PRs created or updated within the time window
            if self.enable_time_filter:
                def is_pr_eligible(pr):
                    """Check if PR is outside the time window (eligible for approval)."""
                    within_window, reason = self.is_pr_within_time_window(
                        pr.created_at,
                        pr.updated_at
                    )
                    # Return True if within window (i.e., eligible for approval)
                    if within_window:
                        logger.debug(
                            f"✅ Filtering PR #{pr.number} in {repo_name}: {reason} with result {within_window}"
                        )
                    else:
                        logger.debug(
                            f"❌ Filtering PR #{pr.number} in {repo_name}: {reason} with result {within_window}"
                        )
                    return within_window

                # Filter PRs using filter() function
                pull_list = list(filter(is_pr_eligible, pull_list))

                logger.info(
                    f"After time filtering: {len(pull_list)} eligible PRs in {repo_name}"
                )

                if not pull_list:
                    logger.debug(
                        f"No PRs outside {self.time_filter_minutes}-minute window "
                        f"in {repo_name}"
                    )
                    return []

            # Process all PRs concurrently
            async def _process_pr(pr):
                # Call async process_pull_request directly (no executor needed)
                result = await self.process_pull_request(repo_name, pr.number)

                # Log result
                if result.is_approved():
                    logger.info(f"✅ Approved PR #{pr.number}: {pr.title}")
                elif result.skipped:
                    logger.debug(f"⏭️  Skipped PR #{pr.number}: {result.reason}")
                else:
                    logger.error(f"❌ Failed PR #{pr.number}: {result.error}")

                return result

            # Process all PRs concurrently
            results = await asyncio.gather(
                *[_process_pr(pr) for pr in pull_list],
                return_exceptions=True
            )

            # Handle exceptions
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    pr = pull_list[i]
                    logger.error(
                        f"Exception processing PR #{pr.number} in {repo_name}: {result}",
                        exc_info=True
                    )
                    processed_results.append(
                        ApprovalResult(
                            success=False,
                            repo=repo_name,
                            pr_number=pr.number,
                            error=str(result),
                            message='Exception during processing'
                        )
                    )
                else:
                    processed_results.append(result)

            return processed_results

        except Exception as e:
            logger.error(f"Error processing repository {repo_name}: {e}", exc_info=True)
            return [
                ApprovalResult(
                    success=False,
                    repo=repo_name,
                    pr_number=0,
                    error=str(e),
                    message=f'Failed to process repository: {e}'
                )
            ]

    async def process_open_prs_async(self) -> List[ApprovalResult]:
        """
        Process all open PRs in configured repositories for auto-approval (async).

        This async method processes all repositories concurrently for optimal performance.
        Each repository's PRs are also processed concurrently.

        Returns:
            List of ApprovalResult instances, one per PR processed
        """
        logger.info(
            f"Starting async processing of open PRs for "
            f"{len(self.auto_approve_repos)} repositories"
        )

        # Process all repositories concurrently
        results_per_repo = await asyncio.gather(
            *[self._process_repository_prs_async(repo_name)
              for repo_name in self.auto_approve_repos],
            return_exceptions=True
        )

        # Flatten results
        all_results = []
        for repo_results in results_per_repo:
            if isinstance(repo_results, Exception):
                logger.error(f"Exception processing repository: {repo_results}", exc_info=True)
                continue
            # Type checker: repo_results is List[ApprovalResult] after Exception check
            if isinstance(repo_results, list):
                all_results.extend(repo_results)

        # Log summary
        approved = sum(1 for r in all_results if r.is_approved())
        skipped = sum(1 for r in all_results if r.skipped)
        failed = sum(1 for r in all_results if not r.success and not r.skipped)
        already_approved = sum(1 for r in all_results if r.already_approved)

        logger.info(
            f"Completed async processing of open PRs: "
            f"{approved} approved, {skipped} skipped, "
            f"{already_approved} already approved, {failed} failed"
        )

        return all_results


async def main():
    service = GitHubAutoApproveService()
    # results = await service.process_open_prs_async()
    results = await service._process_repository_prs_async('mstr-tech/Yati')
    print(results)

if __name__ == '__main__':
    asyncio.run(main())
