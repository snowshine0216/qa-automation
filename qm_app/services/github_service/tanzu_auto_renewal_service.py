"""
Tanzu Auto-Renewal Service

Service for automatically renewing Tanzu environment registrations
by creating PRs to extend expiration dates.
"""
import json
from datetime import date, timedelta
from zoneinfo import ZoneInfo
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict

from django.conf import settings
from django.utils import timezone
from asgiref.sync import sync_to_async

from qm_app.services.github_service.github_base_service import GitHubBaseService
from qm_app.models import (
    TanzuRegistration,
    TanzuRenewalHistory,
    TanzuRegistrationStatus,
    TanzuRenewalStatus,
)
from qm_app.utils.logger import app_logger as logger
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_cache_key,
)


@dataclass
class RenewalResult:
    """Result of a single renewal attempt."""
    environment_name: str
    success: bool
    status: str
    pr_url: Optional[str] = None
    pr_number: Optional[int] = None
    new_expiry: Optional[str] = None
    error_message: Optional[str] = None
    skipped: bool = False
    skip_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class WhitelistEnvironment:
    """Environment data from whitelist JSON."""
    environment_name: str
    owner_team: str
    owner: str
    email: str
    expires: str
    description: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WhitelistEnvironment':
        return cls(
            environment_name=data.get('environmentName', ''),
            owner_team=data.get('ownerTeam', ''),
            owner=data.get('owner', ''),
            email=data.get('email', ''),
            expires=data.get('expires', ''),
            description=data.get('description', ''),
        )


class TanzuAutoRenewalService(GitHubBaseService):
    """
    Service for Tanzu environment auto-renewal.

    Responsibilities:
    - Fetch and parse whitelist JSON from GitHub
    - Register environments for auto-renewal
    - Create PRs to extend environment expiration
    - Track renewal history
    """

    CACHE_TTL = 300  # 5 minutes for whitelist cache

    def __init__(self):
        super().__init__()
        self.target_repo = settings.TANZU_TARGET_REPO
        self.target_branch = settings.TANZU_TARGET_BRANCH
        self.target_file_path = settings.TANZU_TARGET_FILE_PATH
        self.offset_days = settings.TANZU_RENEWAL_OFFSET_DAYS
        self.extension_days = settings.TANZU_RENEWAL_EXTENSION_DAYS
        self.env_prefix = settings.TANZU_ENVIRONMENT_PREFIX
        self.env_suffix = settings.TANZU_ENVIRONMENT_SUFFIX

    @staticmethod
    def _est_today() -> date:
        """Get current date in US Eastern timezone (EST/EDT)."""
        return timezone.now().astimezone(ZoneInfo('America/New_York')).date()

    # -------------------------------------------------------------------------
    # Whitelist Operations
    # -------------------------------------------------------------------------

    def _get_whitelist_cache_key(self) -> str:
        """Generate cache key for whitelist."""
        return generate_cache_key('tanzu', 'whitelist', self.target_repo)

    async def fetch_whitelist_async(
        self,
        use_cache: bool = True
    ) -> List[WhitelistEnvironment]:
        """Fetch and parse whitelist JSON from GitHub."""
        cache_key = self._get_whitelist_cache_key()

        if use_cache:
            cached = safe_cache_get(cache_key)
            if cached:
                logger.debug("Returning cached whitelist")
                return [WhitelistEnvironment.from_dict(e) for e in cached]

        try:
            content = await self._fetch_file_content_async(
                self.target_repo,
                self.target_file_path,
                self.target_branch
            )
            data = json.loads(content)
            environments = data.get('environments', [])
            safe_cache_set(cache_key, environments, self.CACHE_TTL)
            return [WhitelistEnvironment.from_dict(e) for e in environments]
        except Exception as e:
            logger.error(f"Failed to fetch whitelist: {e}")
            raise

    async def _fetch_file_content_async(
        self, repo_name: str, file_path: str, branch: str
    ) -> str:
        """Fetch file content from GitHub repository."""
        @sync_to_async
        def _fetch():
            repo = self.github_client.get_repo(repo_name)
            content = repo.get_contents(file_path, ref=branch)
            return content.decoded_content.decode('utf-8')
        return await _fetch()

    def build_environment_name(self, env_id: str) -> str:
        """Build full environment name from ID."""
        return f"{self.env_prefix}{env_id}{self.env_suffix}"

    async def find_environment_in_whitelist(
        self, env_name: str
    ) -> Optional[WhitelistEnvironment]:
        """Find environment in whitelist by name."""
        environments = await self.fetch_whitelist_async()
        for env in environments:
            if env.environment_name == env_name:
                return env
        return None

    # -------------------------------------------------------------------------
    # Registration Operations
    # -------------------------------------------------------------------------

    async def register_environments(
        self,
        environment_ids: List[str],
        registered_by_ip: Optional[str] = None,
        registered_by_email: Optional[str] = None
    ) -> Dict[str, Any]:
        """Register multiple environments for auto-renewal."""
        successful = []
        failed = []

        for env_id in environment_ids:
            env_name = self.build_environment_name(env_id)
            try:
                existing = await sync_to_async(
                    TanzuRegistration.objects.filter(
                        environment_name=env_name
                    ).first
                )()

                if existing:
                    if existing.status == TanzuRegistrationStatus.INACTIVE:
                        existing.status = TanzuRegistrationStatus.ACTIVE
                        await sync_to_async(existing.save)()
                        successful.append({
                            'environment_id': env_id,
                            'environment_name': env_name,
                            'action': 'reactivated',
                        })
                    else:
                        failed.append({
                            'environment_id': env_id,
                            'environment_name': env_name,
                            'reason': 'Already registered',
                        })
                    continue

                env_data = await self.find_environment_in_whitelist(env_name)
                if not env_data:
                    failed.append({
                        'environment_id': env_id,
                        'environment_name': env_name,
                        'reason': 'Not found in whitelist',
                    })
                    continue

                registration = TanzuRegistration(
                    environment_name=env_name,
                    environment_id=env_id,
                    owner_name=env_data.owner,
                    owner_email=env_data.email,
                    owner_team=env_data.owner_team,
                    description=env_data.description,
                    current_expiry=date.fromisoformat(env_data.expires),
                    registered_by_ip=registered_by_ip,
                    registered_by_email=registered_by_email,
                )
                await sync_to_async(registration.save)()
                successful.append({
                    'environment_id': env_id,
                    'environment_name': env_name,
                    'action': 'registered',
                    'expires': env_data.expires,
                })
            except Exception as e:
                logger.error(f"Failed to register {env_name}: {e}")
                failed.append({
                    'environment_id': env_id,
                    'environment_name': env_name,
                    'reason': str(e),
                })

        return {'successful': successful, 'failed': failed}

    # -------------------------------------------------------------------------
    # Renewal Operations
    # -------------------------------------------------------------------------

    async def check_renewals_needed(self) -> List[TanzuRegistration]:
        """
        Get registrations that need renewal based on offset.

        Only fetches registrations with status:
        - ACTIVE: Ready for renewal
        - RENEWAL_FAILED: Previous renewal failed, retry

        Excludes:
        - INACTIVE: User opted out of auto-renewal
        - PENDING_RENEWAL: PR already open, handled separately
        """
        threshold_date = self._est_today() + timedelta(days=self.offset_days)

        @sync_to_async
        def _query():
            return list(
                TanzuRegistration.objects.filter(
                    status__in=[
                        TanzuRegistrationStatus.ACTIVE,
                        TanzuRegistrationStatus.RENEWAL_FAILED,
                    ],
                    current_expiry__lte=threshold_date
                )
            )
        return await _query()

    async def trigger_renewals(
        self,
        dry_run: bool = False,
        environment_filter: Optional[List[str]] = None
    ) -> List[RenewalResult]:
        """
        Trigger renewal process for eligible environments.

        Creates a SINGLE PR containing all environments that need renewal,
        rather than individual PRs per environment.

        For environments in PENDING_RENEWAL status, first checks the PR status:
        - If merged: Skip (no need for new PR)
        - If closed: Include in batch renewal
        - If still open: Update the existing PR content (handled separately)
        """
        results = []
        registrations = await self.check_renewals_needed()

        if environment_filter:
            registrations = [
                r for r in registrations
                if r.environment_name in environment_filter
            ]

        logger.info(f"Found {len(registrations)} environments needing renewal")

        if not registrations:
            return results

        # Handle dry run mode
        if dry_run:
            for registration in registrations:
                results.append(RenewalResult(
                    environment_name=registration.environment_name,
                    success=True,
                    status='dry_run',
                    skipped=True,
                    skip_reason='Dry run mode',
                ))
            return results

        # Separate environments by handling strategy
        pending_renewals = []
        new_renewals = []

        for registration in registrations:
            if registration.status == TanzuRegistrationStatus.PENDING_RENEWAL:
                pending_renewals.append(registration)
            else:
                new_renewals.append(registration)

        # Handle pending renewals individually (they have existing PRs)
        for registration in pending_renewals:
            result = await self._handle_pending_renewal(registration)
            results.append(result)

        # Batch new renewals into a single PR
        if new_renewals:
            batch_results = await self._renew_multiple_environments(new_renewals)
            results.extend(batch_results)

        return results

    async def _renew_multiple_environments(
        self, registrations: List[TanzuRegistration]
    ) -> List[RenewalResult]:
        """
        Renew multiple environments in a single PR.

        Creates one PR that updates the expiry dates for all provided
        registrations, reducing PR noise and reviewer burden.
        """
        results = []

        if not registrations:
            return results

        new_expiry = self._est_today() + timedelta(days=self.extension_days)

        # Create history records for all registrations
        histories = []
        for registration in registrations:
            history = TanzuRenewalHistory(
                registration=registration,
                previous_expiry=registration.current_expiry,
                triggered_by='scheduled',
            )
            await sync_to_async(history.save)()
            histories.append(history)
            await sync_to_async(registration.mark_renewal_pending)()

        try:
            # Create a single batch PR for all environments
            pr_url, pr_number, branch = await self._create_batch_renewal_pr(
                registrations, new_expiry
            )

            # Update all histories and registrations with PR info
            for i, registration in enumerate(registrations):
                history = histories[i]
                await sync_to_async(history.mark_completed)(
                    pr_url, pr_number, new_expiry
                )

                # Update registration with PR info
                await self._update_registration_pr_info(registration, pr_url)

                results.append(RenewalResult(
                    environment_name=registration.environment_name,
                    success=True,
                    status='pr_created',
                    pr_url=pr_url,
                    pr_number=pr_number,
                    new_expiry=new_expiry.isoformat(),
                ))

            env_names = [r.environment_name for r in registrations]
            logger.info(
                f"Created batch renewal PR for {len(registrations)} environments: "
                f"{env_names} -> {pr_url}"
            )

        except Exception as e:
            error_msg = str(e)
            logger.error(f"Failed to create batch renewal PR: {error_msg}")

            # Mark all as failed
            for i, registration in enumerate(registrations):
                history = histories[i]
                await sync_to_async(history.mark_failed)(error_msg)
                await sync_to_async(registration.mark_renewal_failed)()

                results.append(RenewalResult(
                    environment_name=registration.environment_name,
                    success=False,
                    status='failed',
                    error_message=error_msg,
                ))

        return results

    async def _create_batch_renewal_pr(
        self, registrations: List[TanzuRegistration], new_expiry: date
    ) -> Tuple[str, int, str]:
        """
        Create a single PR to renew multiple environments.

        Creates a new branch directly in the target repository, updates the
        whitelist file with new expiry dates for ALL provided environments,
        and opens a single PR.
        """
        # Create a branch name that indicates batch renewal
        env_count = len(registrations)
        branch_name = (
            f"auto-renewal/batch-{env_count}-envs/"
            f"{timezone.now().strftime('%Y%m%d-%H%M%S')}"
        )

        @sync_to_async
        def _create_pr():
            repo = self.github_client.get_repo(self.target_repo)

            # Get current file content from target branch
            content_file = repo.get_contents(
                self.target_file_path, ref=self.target_branch
            )
            content = json.loads(content_file.decoded_content.decode('utf-8'))

            # Update expiry date for ALL environments in the batch
            env_names_to_renew = {r.environment_name for r in registrations}
            for env in content.get('environments', []):
                if env.get('environmentName') in env_names_to_renew:
                    env['expires'] = new_expiry.isoformat()

            # Create new branch from target branch
            base_ref = repo.get_git_ref(f"heads/{self.target_branch}")
            repo.create_git_ref(
                f"refs/heads/{branch_name}", base_ref.object.sha
            )

            # Update the file in the new branch
            # Use ensure_ascii=False to preserve Unicode characters (e.g., ó, ę, ż)
            commit_msg = (
                f"Extend {env_count} environments "
                f"expiration to {new_expiry}"
            )
            repo.update_file(
                self.target_file_path,
                commit_msg,
                json.dumps(content, indent=4, ensure_ascii=False),
                content_file.sha,
                branch=branch_name
            )

            # Create PR with batch title and body
            pr_title = (
                f"QAC-439; Extend {env_count} environments "
                f"expiration to {new_expiry}"
            )
            pr_body = self._generate_batch_pr_body(registrations, new_expiry)

            pr = repo.create_pull(
                title=pr_title,
                body=pr_body,
                head=branch_name,
                base=self.target_branch
            )
            return pr.html_url, pr.number, branch_name

        return await _create_pr()

    def _generate_batch_pr_body(
        self, registrations: List[TanzuRegistration], new_expiry: date
    ) -> str:
        """Generate PR body content for a batch renewal."""
        # Build environment details table
        env_rows = []
        owners_to_notify = set()

        for reg in registrations:
            env_rows.append(
                f"| {reg.environment_name} | {reg.owner_name} | "
                f"{reg.owner_team} | {reg.current_expiry} | {new_expiry} |"
            )
            # Collect unique owners for notification
            owners_to_notify.add(
                f"@{reg.owner_email.split('@')[0]} ({reg.owner_email})"
            )

        env_table = "\n".join(env_rows)
        owners_list = "\n".join(f"- {owner}" for owner in sorted(owners_to_notify))

        return f"""## Tanzu Environment Auto-Renewal (Batch)

This PR was automatically generated by the Quality Analyst Auto-Renewal Service.

### Summary
- **Environments Renewed**: {len(registrations)}
- **New Expiration Date**: {new_expiry} (+{self.extension_days} days)

### Environment Details

| Environment Name | Owner | Team | Previous Expiry | New Expiry |
|------------------|-------|------|-----------------|------------|
{env_table}

### Reason
These environments were registered for auto-renewal and are approaching their expiration dates (within {self.offset_days} days).

### Owner Notifications
{owners_list}

Please review this auto-renewal request. If you no longer need an environment, please close this PR for that specific environment or cancel its auto-renewal registration.

---
*This PR was generated automatically. Please review and merge to extend the environments.*
"""

    async def _handle_pending_renewal(
        self, registration: TanzuRegistration
    ) -> RenewalResult:
        """
        Handle renewal for an environment that's already in pending status.

        Checks the existing PR status and takes appropriate action:
        - If merged: Skip (already renewed)
        - If closed: Create new renewal PR
        - If still open: Update the PR content with new expiry date
        """
        try:
            pr_status = await self.sync_pr_status(registration)

            if pr_status == 'merged':
                # PR was merged, no need for new renewal
                logger.info(
                    f"PR already merged for {registration.environment_name}, skipping"
                )
                return RenewalResult(
                    environment_name=registration.environment_name,
                    success=True,
                    status='already_renewed',
                    skipped=True,
                    skip_reason='PR already merged',
                )
            elif pr_status == 'closed':
                # PR was closed without merge, create a new one
                logger.info(
                    f"Previous PR closed for {registration.environment_name}, creating new PR"
                )
                # Reset status to active before creating new PR
                await sync_to_async(self._reset_registration_status)(registration)
                return await self._renew_single_environment(registration)
            elif pr_status == 'open':
                # PR is still open, update the content
                logger.info(
                    f"PR still open for {registration.environment_name}, updating content"
                )
                return await self._update_existing_pr(registration)
            else:
                # 'not_found' - no history found, create new PR
                logger.warning(
                    f"No PR history found for pending {registration.environment_name}, "
                    "creating new PR"
                )
                return await self._renew_single_environment(registration)
        except Exception as e:
            error_msg = str(e)
            logger.error(
                f"Failed to handle pending renewal for "
                f"{registration.environment_name}: {error_msg}"
            )
            return RenewalResult(
                environment_name=registration.environment_name,
                success=False,
                status='failed',
                error_message=error_msg,
            )

    def _reset_registration_status(self, registration: TanzuRegistration) -> None:
        """Reset registration status to ACTIVE so it can be retried."""
        registration.status = TanzuRegistrationStatus.ACTIVE
        registration.save(update_fields=['status', 'updated_at'])

    async def _update_registration_pr_info(
        self, registration: TanzuRegistration, pr_url: str
    ) -> None:
        """
        Update registration with PR info after a renewal PR is created.

        Updates:
        - last_renewed_at: Current timestamp
        - last_pr_url: URL of the created PR
        - renewal_count: Incremented by 1
        """
        @sync_to_async
        def _update(reg):
            reg.last_renewed_at = timezone.now()
            reg.last_pr_url = pr_url
            reg.renewal_count += 1
            reg.save(update_fields=['last_renewed_at', 'last_pr_url', 'renewal_count', 'updated_at'])
        await _update(registration)

    async def _update_existing_pr(
        self, registration: TanzuRegistration
    ) -> RenewalResult:
        """
        Update the content of an existing open PR with new expiry date.

        This handles the case where a PR is still pending review but we need
        to update the expiry date (e.g., environment was already extended manually).
        """
        @sync_to_async
        def _get_latest_history():
            return registration.renewal_history.filter(
                status=TanzuRenewalStatus.PR_CREATED
            ).first()

        history = await _get_latest_history()
        if not history or not history.branch_name:
            logger.warning(
                f"No active PR history with branch found for "
                f"{registration.environment_name}"
            )
            return await self._renew_single_environment(registration)

        new_expiry = self._est_today() + timedelta(days=self.extension_days)

        @sync_to_async
        def _update_pr_content():
            repo = self.github_client.get_repo(self.target_repo)

            # Get current file content from the PR branch
            content_file = repo.get_contents(
                self.target_file_path, ref=history.branch_name
            )
            content = json.loads(content_file.decoded_content.decode('utf-8'))

            # Update expiry date for the environment
            for env in content.get('environments', []):
                if env.get('environmentName') == registration.environment_name:
                    env['expires'] = new_expiry.isoformat()
                    break

            # Update the file in the existing branch
            # Use ensure_ascii=False to preserve Unicode characters (e.g., ó, ę, ż)
            repo.update_file(
                self.target_file_path,
                f"QAC-439; Update {registration.environment_name} "
                f"expiration to {new_expiry}",
                json.dumps(content, indent=4, ensure_ascii=False),
                content_file.sha,
                branch=history.branch_name
            )
            return history.pr_url, history.pr_number

        try:
            pr_url, pr_number = await _update_pr_content()

            # Update history with new expiry
            @sync_to_async
            def _update_history():
                history.new_expiry = new_expiry
                history.save(update_fields=['new_expiry'])
            await _update_history()

            # Update registration's last_renewed_at timestamp
            @sync_to_async
            def _update_registration_timestamp():
                registration.last_renewed_at = timezone.now()
                registration.save(update_fields=['last_renewed_at', 'updated_at'])
            await _update_registration_timestamp()

            logger.info(
                f"Updated existing PR for {registration.environment_name}: {pr_url}"
            )
            return RenewalResult(
                environment_name=registration.environment_name,
                success=True,
                status='pr_updated',
                pr_url=pr_url,
                pr_number=pr_number,
                new_expiry=new_expiry.isoformat(),
            )
        except Exception as e:
            error_msg = str(e)
            logger.error(
                f"Failed to update PR for {registration.environment_name}: {error_msg}"
            )
            return RenewalResult(
                environment_name=registration.environment_name,
                success=False,
                status='update_failed',
                error_message=error_msg,
            )

    async def _renew_single_environment(
        self, registration: TanzuRegistration
    ) -> RenewalResult:
        """Renew a single environment."""
        history = TanzuRenewalHistory(
            registration=registration,
            previous_expiry=registration.current_expiry,
            triggered_by='scheduled',
        )
        await sync_to_async(history.save)()

        try:
            await sync_to_async(registration.mark_renewal_pending)()
            new_expiry = self._est_today() + timedelta(days=self.extension_days)
            pr_url, pr_number, branch = await self._create_renewal_pr(
                registration, new_expiry
            )
            await sync_to_async(history.mark_completed)(
                pr_url, pr_number, new_expiry
            )

            # Update registration with PR info
            await self._update_registration_pr_info(registration, pr_url)

            logger.info(
                f"Created renewal PR for {registration.environment_name}: {pr_url}"
            )
            return RenewalResult(
                environment_name=registration.environment_name,
                success=True,
                status='pr_created',
                pr_url=pr_url,
                pr_number=pr_number,
                new_expiry=new_expiry.isoformat(),
            )
        except Exception as e:
            error_msg = str(e)
            logger.error(
                f"Failed to renew {registration.environment_name}: {error_msg}"
            )
            await sync_to_async(history.mark_failed)(error_msg)
            await sync_to_async(registration.mark_renewal_failed)()
            return RenewalResult(
                environment_name=registration.environment_name,
                success=False,
                status='failed',
                error_message=error_msg,
            )

    async def sync_pending_renewals(self) -> Dict[str, Any]:
        """
        Sync status of all registrations currently pending renewal.

        Returns a summary of updates.
        """
        @sync_to_async
        def _get_pending():
            return list(TanzuRegistration.objects.filter(
                status=TanzuRegistrationStatus.PENDING_RENEWAL
            ))

        pending_registrations = await _get_pending()
        logger.info(f"Syncing {len(pending_registrations)} pending renewals")

        results = {
            'checked': len(pending_registrations),
            'merged': 0,
            'closed': 0,
            'still_open': 0,
            'errors': 0
        }

        for reg in pending_registrations:
            try:
                status = await self.sync_pr_status(reg)
                if status == 'merged':
                    results['merged'] += 1
                elif status == 'closed':
                    results['closed'] += 1
                elif status == 'open':
                    results['still_open'] += 1
            except Exception as e:
                logger.error(f"Failed to sync PR status for {reg.environment_name}: {e}")
                results['errors'] += 1

        return results

    async def sync_pr_status(self, registration: TanzuRegistration) -> str:
        """
        Check and update the status of a pending renewal PR for a registration.

        Returns the PR state ('merged', 'closed', or 'open').

        When a PR is merged, fetches the actual expiry date from the GitHub
        repository to ensure the database reflects the committed value.
        """
        @sync_to_async
        def _get_latest_history():
            return registration.renewal_history.filter(
                status=TanzuRenewalStatus.PR_CREATED
            ).first()

        history = await _get_latest_history()
        if not history or not history.pr_number:
            logger.warning(f"No active PR history found for {registration.environment_name}")
            return 'not_found'

        @sync_to_async
        def _check_github():
            repo = self.github_client.get_repo(self.target_repo)
            pr = repo.get_pull(history.pr_number)
            return pr.merged, pr.state

        merged, state = await _check_github()

        if merged:
            logger.info(f"PR #{history.pr_number} merged for {registration.environment_name}")
            await sync_to_async(history.mark_merged)()

            # Fetch the actual expiry date from GitHub repo (source of truth)
            new_expiry = await self._fetch_expiry_from_repo(registration.environment_name)
            if new_expiry:
                await sync_to_async(registration.mark_renewed)(
                    history.pr_url, new_expiry
                )
                # Also update history with the actual merged expiry

                @sync_to_async
                def _update_history_expiry():
                    history.new_expiry = new_expiry
                    history.save(update_fields=['new_expiry'])
                await _update_history_expiry()
            else:
                # Fallback to stored value if fetch fails
                logger.warning(
                    f"Could not fetch expiry from repo for {registration.environment_name}, "
                    f"using stored value: {history.new_expiry}"
                )
                await sync_to_async(registration.mark_renewed)(
                    history.pr_url, history.new_expiry
                )
            return 'merged'
        elif state == 'closed':
            logger.info(f"PR #{history.pr_number} closed without merge for {registration.environment_name}")
            await sync_to_async(history.mark_closed)()
            # Reset registration to ACTIVE so it can be retried,
            # or keep PENDING_RENEWAL? Let's go with ACTIVE/RENEWAL_FAILED
            await sync_to_async(registration.mark_renewal_failed)()
            return 'closed'

        return 'open'

    async def _fetch_expiry_from_repo(self, environment_name: str) -> Optional[date]:
        """
        Fetch the current expiry date for an environment from the GitHub repository.

        This is used after a PR is merged to get the actual committed value.
        """
        try:
            # Bypass cache to get fresh data from repo
            env_data = await self.find_environment_in_whitelist(environment_name)
            if env_data:
                # Force refresh without cache
                content = await self._fetch_file_content_async(
                    self.target_repo,
                    self.target_file_path,
                    self.target_branch
                )
                data = json.loads(content)
                for env in data.get('environments', []):
                    if env.get('environmentName') == environment_name:
                        return date.fromisoformat(env.get('expires', ''))
        except Exception as e:
            logger.error(f"Failed to fetch expiry from repo for {environment_name}: {e}")
        return None

    async def _create_renewal_pr(
        self, registration: TanzuRegistration, new_expiry: date
    ) -> Tuple[str, int, str]:
        """
        Create a PR to renew the environment.

        Creates a new branch directly in the target repository, updates the
        whitelist file with the new expiry date, and opens a PR.
        """
        branch_name = (
            f"auto-renewal/{registration.environment_name}/"
            f"{timezone.now().strftime('%Y%m%d-%H%M%S')}"
        )

        @sync_to_async
        def _create_pr():
            repo = self.github_client.get_repo(self.target_repo)

            # Get current file content from target branch
            content_file = repo.get_contents(
                self.target_file_path, ref=self.target_branch
            )
            content = json.loads(content_file.decoded_content.decode('utf-8'))

            # Update expiry date for the environment
            for env in content.get('environments', []):
                if env.get('environmentName') == registration.environment_name:
                    env['expires'] = new_expiry.isoformat()
                    break

            # Create new branch from target branch
            base_ref = repo.get_git_ref(f"heads/{self.target_branch}")
            repo.create_git_ref(
                f"refs/heads/{branch_name}", base_ref.object.sha
            )

            # Update the file in the new branch
            # Use ensure_ascii=False to preserve Unicode characters (e.g., ó, ę, ż)
            repo.update_file(
                self.target_file_path,
                f"QAC-439; Extend {registration.environment_name} "
                f"expiration to {new_expiry}",
                json.dumps(content, indent=4, ensure_ascii=False),
                content_file.sha,
                branch=branch_name
            )

            # Create PR
            pr_title = (
                f"QAC-439; Extend {registration.environment_name} "
                f"expiration to {new_expiry}"
            )
            pr_body = self._generate_pr_body(registration, new_expiry)

            pr = repo.create_pull(
                title=pr_title,
                body=pr_body,
                head=branch_name,
                base=self.target_branch
            )
            return pr.html_url, pr.number, branch_name

        return await _create_pr()

    def _generate_pr_body(
        self, registration: TanzuRegistration, new_expiry: date
    ) -> str:
        """Generate PR body content."""
        return f"""## Tanzu Environment Auto-Renewal

This PR was automatically generated by the Quality Analyst Auto-Renewal Service.

### Environment Details
- **Name**: {registration.environment_name}
- **Owner**: {registration.owner_name} ({registration.owner_email})
- **Team**: {registration.owner_team}
- **Previous Expiration**: {registration.current_expiry}
- **New Expiration**: {new_expiry} (+{self.extension_days} days)

### Reason
Environment was registered for auto-renewal and is approaching its expiration date (within {self.offset_days} days).

### Owner Notification
cc: @{registration.owner_email.split('@')[0]} ({registration.owner_email})

Please review this auto-renewal request. If you no longer need this environment, please close this PR and cancel the auto-renewal registration.

---
*This PR was generated automatically. Please review and merge to extend the environment.*
"""
