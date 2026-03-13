"""
GitHub PR Service

Service for fetching and extracting GitHub Pull Request data.
Inherits from GitHubBaseService for GitHub API connection management.
"""

import re
from typing import List, Optional, Dict, Union
from pathlib import Path
import sys
import asyncio
from datetime import datetime, timezone

# Timezone support
try:
    from zoneinfo import ZoneInfo  # noqa: F401 - Python 3.9+
except ImportError:
    from backports.zoneinfo import ZoneInfo  # type: ignore  # noqa: F401

from qm_app.utils.retry import api_retry, async_circuit_breaker, external_api_breaker
from asgiref.sync import sync_to_async

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[3]))

from qm_app.services.github_service.github_base_service import GitHubBaseService
from qm_app.services.github_service.models.models import (
    GitHubPRData,
    CommitActivityData,
    PRActivityData,
    UserActivityData,
    ActivityFetchRequest,
    FileChangeData,
    FileChangesFetchConfig
)
from qm_app.utils.logger import app_logger as logger
from qm_app.services.jira_service.models import JiraComment
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_cache_key
)

FETCH_COMMITS = False


def _extract_or_log_error(
    result: Union[List, Exception],
    field_name: str,
    pr_number: int
) -> Optional[List]:
    """
    Extract result or log error and return None for graceful degradation.

    This helper enables partial success when using asyncio.gather with return_exceptions=True.
    If one parallel fetch fails (e.g., commits), the other (e.g., file_details) can still succeed.

    Args:
        result: Either the successful result list or an Exception
        field_name: Name of the field for logging (e.g., 'commits', 'file_details')
        pr_number: PR number for logging context

    Returns:
        The result list if successful, None if an exception occurred
    """
    if isinstance(result, Exception):
        logger.warning(
            f"Failed to fetch {field_name} for PR #{pr_number}: {result}"
        )
        return None
    return result


class GitHubPRService(GitHubBaseService):
    """
    Service for fetching and extracting GitHub Pull Request data.

    Inherits from GitHubBaseService for GitHub API connection management.
    Provides methods to:
    - Extract PR information from GitHub URLs
    - Fetch PR details (title, body, files changed)
    - Build PR context for downstream processing
    """

    def __new__(cls, *args, **kwargs):
        """
        Override __new__ to accept arguments that will be passed to __init__.
        The parent Singleton __new__ doesn't accept arguments.
        """
        return super().__new__(cls)

    def __init__(self, cache_ttl: int = 3600, max_concurrent: int = 5):
        """
        Initialize GitHub PR Service.

        Args:
            cache_ttl: Cache time-to-live in seconds (default: 1 hour)
            max_concurrent: Max parallel API calls (default: 5)
        """
        # Only initialize if not already initialized (handled by parent, but we need to set our specific attrs)
        # The parent __init__ checks _initialized_flags, so we should call it first
        super().__init__()

        # We can update cache_ttl even if already initialized, or only if not.
        # Since it's a singleton, maybe we should only set it if not set?
        # But for testing/configuration, updating it might be desired.
        # Let's set it.
        self.cache_ttl = cache_ttl
        self.cache_key_prefix = "github:pr"
        self._max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)  # Shared across all calls

    def _generate_pr_cache_key(self, pr_url: str) -> str:
        """
        Generate cache key for a PR URL.

        Args:
            pr_url: GitHub PR URL

        Returns:
            Cache key string
        """
        return generate_cache_key(self.cache_key_prefix, pr_url)

    @async_circuit_breaker(external_api_breaker)
    @api_retry
    async def _fetch_pr_data_from_api(
        self,
        pr_url: str,
        file_changes_config: Optional[FileChangesFetchConfig] = None,
    ) -> GitHubPRData:
        """
        Fetch complete PR data including metadata, commits, and file changes.

        Uses parallel fetching for commits and file changes to minimize latency.
        Handles partial failures gracefully - if commits fail, file_details may still succeed.
        Applies author filtering early to avoid unnecessary API calls.

        Args:
            pr_url: GitHub PR URL (e.g., 'https://github.com/owner/repo/pull/123')
            file_changes_config: Optional config controlling fetch depth and filtering

        Returns:
            GitHubPRData object with PR information

        Raises:
            ValueError: If PR URL is invalid
        """
        try:
            # Extract owner, repo, and PR number from URL
            match = re.match(
                r'(?:https?://)?github\.com/([\w-]+)/([\w-]+)/pull/(\d+)',
                pr_url
            )
            if not match:
                raise ValueError(f"Invalid GitHub PR URL: {pr_url}")

            owner, repo, pr_number = match.groups()
            config = file_changes_config or FileChangesFetchConfig()

            logger.info(
                f"Fetching PR data for {owner}/{repo}/pull/{pr_number}"
            )

            # Stage 1: Get PR object (required for subsequent calls)
            async with self._semaphore:
                repository = await self._get_repository_async(owner, repo)
                pr_object = await asyncio.to_thread(
                    repository.get_pull, int(pr_number)
                )

            # Extract basic PR info
            pr_title = pr_object.title
            pr_body = pr_object.body or ""
            pr_author = pr_object.user.login if pr_object.user else None
            pr_state = pr_object.state

            # Stage 1.5: Author filtering check (early exit for excluded authors)
            if not config.should_include_author(pr_author):
                logger.debug(
                    f"PR #{pr_number} excluded: author '{pr_author}' in exclude list"
                )
                return GitHubPRData(
                    success=True,
                    pr_url=pr_url,
                    pr_title=pr_title,
                    pr_body=pr_body,
                    owner=owner,
                    repo=repo,
                    pr_number=pr_number,
                    author=pr_author,
                    state=pr_state,
                    
                    excluded=True,  # Mark as excluded
                    commits=None,  # Not fetched
                    file_details=None,  # Not fetched
                )

            # Stage 2: Parallel fetch with error isolation (only for included authors)
            commits_result, files_result = await asyncio.gather(
                self._fetch_pr_commits_async(repository, pr_object, config),
                self._fetch_pr_file_changes_async(repository, int(pr_number), config),
                return_exceptions=True  # Don't fail fast - allow partial success
            )

            # Stage 3: Aggregate results with graceful degradation
            commits = _extract_or_log_error(commits_result, "commits", int(pr_number))
            file_details_tuple = _extract_or_log_error(
                files_result, "file_details", int(pr_number)
            )

            # Extract file details and stats
            file_details: Optional[List[FileChangeData]] = None
            additions = 0
            deletions = 0
            file_count = 0

            if file_details_tuple is not None:
                file_details, additions, deletions = file_details_tuple
                file_count = len(file_details) if file_details else 0
            else:
                # Fallback: fetch basic file list if detailed fetch failed
                try:
                    pr_files = await asyncio.to_thread(
                        lambda: list(pr_object.get_files())
                    )
                    file_count = len(pr_files)
                    additions = sum(f.additions for f in pr_files)
                    deletions = sum(f.deletions for f in pr_files)
                except Exception as fallback_err:
                    logger.warning(
                        f"Fallback file fetch also failed for PR #{pr_number}: "
                        f"{fallback_err}"
                    )

            # Build context for LLM
            file_summary = ""
            if file_details:
                file_summary = "\n".join([
                    f"- {f.filename} (+{f.additions} -{f.deletions})"
                    for f in file_details[:20]
                ])
            pr_context = f"""
Pull Request: {pr_title}

Description:
{pr_body[:1000]}

File Changes ({file_count} files):
{file_summary}
"""

            logger.info(
                f"Successfully fetched PR data: {file_count} files, "
                f"+{additions} -{deletions}, "
                f"commits={'fetched' if commits else 'none'}"
            )

            return GitHubPRData(
                success=True,
                pr_url=pr_url,
                pr_title=pr_title,
                pr_body=pr_body,
                file_count=file_count,
                additions=additions,
                deletions=deletions,
                pr_context=pr_context,
                owner=owner,
                repo=repo,
                pr_number=pr_number,
                author=pr_author,
                state=pr_state,
                excluded=False,
                commits=list(commits) if commits else None,
                file_details=list(file_details) if file_details else None,
            )

        except ValueError as e:
            logger.error(f"Invalid PR URL: {str(e)}")
            return GitHubPRData(
                success=False,
                pr_url=pr_url,
                error_message=str(e)
            )
        except Exception as e:
            logger.error(
                f"Failed to fetch PR data from {pr_url}: {str(e)}",
                exc_info=True
            )
            return GitHubPRData(
                success=False,
                pr_url=pr_url,
                error_message=str(e)
            )

    async def _get_repository_async(self, owner: str, repo: str):
        """
        Get PyGithub Repository object asynchronously.

        Args:
            owner: Repository owner
            repo: Repository name

        Returns:
            PyGithub Repository object
        """
        github_client = self.get_github_client()
        return await asyncio.to_thread(
            github_client.get_repo, f"{owner}/{repo}"
        )

    async def _fetch_pr_commits_async(
        self,
        repository,  # PyGithub Repository object
        pr_object,  # PyGithub PullRequest object
        config: FileChangesFetchConfig
    ) -> List[CommitActivityData]:
        """
        Fetch commits for a PR with safety limit.

        Args:
            repository: PyGithub Repository object
            pr_object: PyGithub PullRequest object
            config: FileChangesFetchConfig with max_commits_per_pr limit

        Returns:
            List of CommitActivityData objects

        Note:
            Respects max_commits_per_pr safety limit to prevent runaway fetching
            on PRs with extensive history (merge commits, rebases).
            When FETCH_COMMITS is False, returns empty list to skip API calls.
        """
        # Feature flag: skip commit fetching if disabled
        if not FETCH_COMMITS:
            logger.debug(
                f"FETCH_COMMITS is disabled, skipping commit fetch for PR #{pr_object.number}"
            )
            return []

        async with self._semaphore:
            commits_paginator = await asyncio.to_thread(pr_object.get_commits)
            commits_list = await asyncio.to_thread(list, commits_paginator)

        # Apply safety limit
        max_commits = config.max_commits_per_pr
        limited_commits = commits_list[:max_commits]

        if len(commits_list) > max_commits:
            logger.debug(
                f"PR #{pr_object.number} has {len(commits_list)} commits, "
                f"limiting to {max_commits}"
            )

        result: List[CommitActivityData] = []
        repo_name = f"{repository.owner.login}/{repository.name}"

        for commit in limited_commits:
            # Filter by author if exclude list is specified
            commit_author = commit.author.login if commit.author else None
            if not config.should_include_author(commit_author):
                continue

            result.append(CommitActivityData(
                sha=commit.sha[:7],
                message=commit.commit.message.split('\n')[0],
                date=commit.commit.author.date.isoformat(),
                repo=repo_name,
                files_changed=0,  # Would require additional API call
                additions=0,
                deletions=0,
            ))

        logger.debug(
            f"Fetched {len(result)} commits for PR #{pr_object.number} "
            f"(filtered from {len(limited_commits)})"
        )
        return result

    async def fetch_pr_data_async(
        self,
        pr_url: str,
        cache_enabled: bool = True,
        file_changes_config: Optional[FileChangesFetchConfig] = None
    ) -> GitHubPRData:
        """
        Fetch PR data from GitHub for a given PR URL with caching support.

        Args:
            pr_url: GitHub PR URL (e.g., 'https://github.com/owner/repo/pull/123')
            cache_enabled: Whether to use cache (default: True)
            file_changes_config: Optional config controlling fetch depth and filtering

        Returns:
            GitHubPRData object with PR information
        """
        # Check cache first if enabled
        if cache_enabled:
            cache_key = self._generate_pr_cache_key(pr_url)
            async_safe_cache_get = sync_to_async(safe_cache_get)
            cached_data = await async_safe_cache_get(cache_key)

            if cached_data and not isinstance(cached_data, Exception):
                logger.info(f"Retrieved PR data from cache for {pr_url}")
                # Convert cached dict back to GitHubPRData
                if isinstance(cached_data, dict):
                    return GitHubPRData(**cached_data)
                return cached_data

        # Fetch from API
        pr_data = await self._fetch_pr_data_from_api(pr_url, file_changes_config)

        # Cache successful results based on PR state
        # Only cache closed/merged PRs (immutable), skip open PRs (may change)
        should_cache = (
            cache_enabled
            and pr_data.success
            and pr_data.state in ("closed", "merged")
        )
        if should_cache:
            cache_key = self._generate_pr_cache_key(pr_url)
            async_safe_cache_set = sync_to_async(safe_cache_set)
            # Convert to dict for caching (exclude large/non-serializable objects)
            cache_data = {
                'success': pr_data.success,
                'pr_url': pr_data.pr_url,
                'pr_title': pr_data.pr_title,
                'pr_body': pr_data.pr_body,
                'file_count': pr_data.file_count,
                'additions': pr_data.additions,
                'deletions': pr_data.deletions,
                'pr_context': pr_data.pr_context,
                'owner': pr_data.owner,
                'repo': pr_data.repo,
                'pr_number': pr_data.pr_number,
                # New fields
                'author': pr_data.author,
                'state': pr_data.state,
                'excluded': pr_data.excluded,
            }
            await async_safe_cache_set(cache_key, cache_data, timeout=self.cache_ttl)
            logger.debug(f"Cached PR data for {pr_url}")

        return pr_data

    async def fetch_multiple_prs_async(
        self,
        pr_urls: List[str],
        cache_enabled: bool = True,
        batch_size: int = 10,
        file_changes_config: Optional[FileChangesFetchConfig] = None
    ) -> List[GitHubPRData]:
        """
        Fetch PR data for multiple PRs in parallel with caching and batch optimization.

        This method:
        - Uses caching to minimize API calls
        - Supports partial failure (returns successful results even if some fail)
        - Uses batch processing to control concurrency
        - Optimizes API calls by checking cache first
        - Supports author filtering via file_changes_config

        Args:
            pr_urls: List of GitHub PR URLs
            cache_enabled: Whether to use cache (default: True)
            batch_size: Maximum concurrent requests (default: 10)
            file_changes_config: Optional config controlling fetch depth and filtering

        Returns:
            List of GitHubPRData objects (includes both successful and failed)
        """
        if not pr_urls:
            return []

        logger.info(
            f"Fetching data for {len(pr_urls)} PRs "
            f"(cache_enabled={cache_enabled}, batch_size={batch_size})"
        )

        # Step 1: Check cache for all URLs if caching is enabled
        pr_data_list: List[Optional[GitHubPRData]] = [None] * len(pr_urls)
        urls_to_fetch: List[tuple[int, str]] = []  # (index, url) pairs

        if cache_enabled:
            async_safe_cache_get = sync_to_async(safe_cache_get)
            for idx, url in enumerate(pr_urls):
                cache_key = self._generate_pr_cache_key(url)
                cached_data = await async_safe_cache_get(cache_key)

                if cached_data and not isinstance(cached_data, Exception):
                    logger.debug(f"Cache hit for PR {url}")
                    if isinstance(cached_data, dict):
                        pr_data_list[idx] = GitHubPRData(**cached_data)
                    else:
                        pr_data_list[idx] = cached_data
                else:
                    urls_to_fetch.append((idx, url))

            logger.info(
                f"Cache hits: {len(pr_urls) - len(urls_to_fetch)}/{len(pr_urls)}, "
                f"Need to fetch: {len(urls_to_fetch)}"
            )
        else:
            urls_to_fetch = list(enumerate(pr_urls))

        # Step 2: Fetch remaining URLs from API in batches
        if urls_to_fetch:
            # Process in batches to control concurrency
            for i in range(0, len(urls_to_fetch), batch_size):
                batch = urls_to_fetch[i:i + batch_size]
                batch_urls = [url for _, url in batch]

                logger.info(
                    f"Processing batch {i // batch_size + 1}/{(len(urls_to_fetch) + batch_size - 1) // batch_size} "
                    f"({len(batch)} PRs)"
                )

                # Fetch batch concurrently
                tasks = [
                    self.fetch_pr_data_async(
                        url,
                        cache_enabled=cache_enabled,
                        file_changes_config=file_changes_config
                    )
                    for url in batch_urls
                ]
                results = await asyncio.gather(*tasks, return_exceptions=True)

                # Store results
                for (original_idx, url), result in zip(batch, results):
                    if isinstance(result, Exception):
                        logger.error(
                            f"Exception fetching PR {url}: {str(result)}"
                        )
                        pr_data_list[original_idx] = GitHubPRData(
                            success=False,
                            pr_url=url,
                            error_message=str(result)
                        )
                    else:
                        pr_data_list[original_idx] = result

        # Step 3: Log summary
        successful = sum(1 for r in pr_data_list if r and r.success)
        failed = len(pr_urls) - successful

        logger.info(
            f"Completed fetching {len(pr_urls)} PRs: "
            f"{successful} successful, {failed} failed"
        )

        # Return non-None results (should all be populated)
        return [pr for pr in pr_data_list if pr is not None]

    # ========================================================================
    # NEW: User/Time-Based Activity Fetching
    # ========================================================================

    async def fetch_user_commits_async(
        self,
        request: ActivityFetchRequest
    ) -> List[CommitActivityData]:
        """
        Fetch commits for a user across repositories within time range.

        Uses parallel fetching with the service-level semaphore for rate control.

        Args:
            request: ActivityFetchRequest with github_user, repos, time range, cache settings

        Returns:
            List[CommitActivityData]

        Note:
            When FETCH_COMMITS is False, returns empty list to skip API calls.

        Example:
            >>> from zoneinfo import ZoneInfo
            >>> request = ActivityFetchRequest.from_params(
            ...     github_user='xuyin_mstr',
            ...     repos=['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
            ...     start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            ...     end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
            ... )
            >>> commits = await pr_service.fetch_user_commits_async(request)
        """
        # Feature flag: skip commit fetching if disabled
        if not FETCH_COMMITS:
            logger.debug(
                f"FETCH_COMMITS is disabled, skipping commit fetch for user {request.github_user}"
            )
            return []

        async def fetch_repo_commits(repo: str) -> List[CommitActivityData]:
            """Fetch commits for a single repo with caching."""
            async with self._semaphore:
                # Check cache first if enabled
                if request.cache_enabled:
                    cache_key = generate_cache_key(
                        "github:commits",
                        f"{request.github_user}:{repo}:"
                        f"{request.start_time.isoformat()}:{request.end_time.isoformat()}"
                    )
                    cached_data = await sync_to_async(safe_cache_get)(cache_key)
                    if cached_data and not isinstance(cached_data, Exception):
                        logger.debug(f"Cache hit for commits {request.github_user}/{repo}")
                        return cached_data

                # Fetch from API with retry
                result = await self._fetch_commits_for_single_repo(
                    request.github_user, repo, request.start_time, request.end_time,
                    file_changes_config=request.file_changes_config
                )

                # Cache results
                if request.cache_enabled and result and not isinstance(result, Exception):
                    await sync_to_async(safe_cache_set)(cache_key, result, timeout=self.cache_ttl)

                return result

        # Fetch all repos in parallel with fault tolerance
        tasks = [fetch_repo_commits(repo) for repo in request.repos]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Aggregate results, handling exceptions gracefully
        all_commits: List[CommitActivityData] = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning(f"Failed to fetch commits from {request.repos[i]}: {result}")
                continue
            all_commits.extend(result)

        logger.info(f"Fetched {len(all_commits)} commits for {request.github_user} across {len(request.repos)} repos")
        return all_commits

    @async_circuit_breaker(external_api_breaker)
    @api_retry
    async def _fetch_commits_for_single_repo(
        self,
        github_user: str,
        repo: str,
        start_time: datetime,
        end_time: datetime,
        file_changes_config: FileChangesFetchConfig = None
    ) -> List[CommitActivityData]:
        """
        Internal method to fetch commits for a single repo.

        Enhanced with optional file changes fetching via file_changes_config.

        Args:
            github_user: GitHub username
            repo: Repository name (e.g., "mstr-kiai/web-dossier")
            start_time: Start of time range
            end_time: End of time range
            file_changes_config: Optional config for fetching file changes

        Returns:
            List[CommitActivityData]

        Note:
            When FETCH_COMMITS is False, returns empty list to skip API calls.
        """
        # Feature flag: skip commit fetching if disabled
        if not FETCH_COMMITS:
            logger.debug(
                f"FETCH_COMMITS is disabled, skipping commit fetch for {github_user} in {repo}"
            )
            return []

        # Fetch from GitHub API
        github_client = self.get_github_client()
        repository = await asyncio.to_thread(github_client.get_repo, repo)

        # CRITICAL: Convert to UTC before API call
        # PyGithub expects naive datetime objects (treats as UTC) or timezone-aware UTC
        start_utc = start_time.astimezone(timezone.utc).replace(tzinfo=None)
        end_utc = end_time.astimezone(timezone.utc).replace(tzinfo=None)

        # Performance Note: Accessing commit.files triggers an extra API call per commit.
        # We fetch only if specific file details are required for summarization.
        commits_paginator = await asyncio.to_thread(
            repository.get_commits,
            author=github_user,
            since=start_utc,
            until=end_utc
        )

        # Iterate paginated results and create typed model instances
        result: List[CommitActivityData] = []
        # SAFETY LIMIT: Cap at 100 commits per repo to prevent runaway fetching
        MAX_COMMITS_PER_REPO = 100
        commits_list = await asyncio.to_thread(list, commits_paginator)

        should_fetch_files = (file_changes_config is not None and
                              file_changes_config.fetch_file_changes)

        for commit in commits_list[:MAX_COMMITS_PER_REPO]:
            files_changed = 0
            additions = 0
            deletions = 0
            file_changes: tuple = ()

            # Fetch file changes if config is provided and enabled
            if should_fetch_files:
                file_changes, additions, deletions = await self._fetch_commit_file_changes_async(
                    repository, commit.sha, file_changes_config
                )
                files_changed = len(file_changes)

            result.append(CommitActivityData(
                sha=commit.sha[:7],
                message=commit.commit.message.split('\n')[0],
                date=commit.commit.author.date.isoformat(),
                repo=repo,
                files_changed=files_changed,
                additions=additions,
                deletions=deletions,
                file_changes=file_changes
            ))

        logger.debug(f"Fetched {len(result)} commits for {github_user} in {repo}")
        return result

    async def _fetch_commit_file_changes_async(
        self,
        repository,  # PyGithub Repository object
        sha: str,
        config: FileChangesFetchConfig
    ) -> tuple:
        """
        Fetch file changes for a specific commit.

        ENHANCED: Supports two-tier filtering via config:
        - Files matching exclude_patterns: completely excluded
        - Files matching skip_details_patterns: included with metadata only (no patch)
        - Other files: included with full patch content

        Args:
            repository: PyGithub Repository object
            sha: Full commit SHA
            config: File changes configuration

        Returns:
            Tuple of (file_changes_tuple, total_additions, total_deletions)
        """
        try:
            commit = await asyncio.to_thread(repository.get_commit, sha)
            files = commit.files or []

            file_changes: List[FileChangeData] = []
            total_additions = 0
            total_deletions = 0
            count = 0

            for f in files:
                # Get inclusion mode for this file (two-tier filtering)
                inclusion_mode = config.get_file_inclusion_mode(f.filename)

                # Tier 1: Completely exclude matching files
                if inclusion_mode == 'exclude':
                    continue

                # Check limit
                if count >= config.max_files_per_item:
                    break

                # Tier 2: Include metadata only (skip patch fetching)
                if inclusion_mode == 'metadata_only':
                    file_changes.append(FileChangeData(
                        filename=f.filename,
                        status=f.status,
                        additions=f.additions,
                        deletions=f.deletions,
                        patch=None,  # Skip patch content
                        patch_preview=None,  # Skip preview
                        previous_filename=getattr(f, 'previous_filename', None)
                    ))
                else:
                    # Tier 3: Full inclusion with patch
                    file_changes.append(FileChangeData.from_github_file(
                        f,
                        max_preview_lines=config.max_preview_lines
                    ))

                total_additions += f.additions
                total_deletions += f.deletions
                count += 1

            return tuple(file_changes), total_additions, total_deletions
        except Exception as e:
            logger.warning(f"Failed to fetch file changes for commit {sha[:7]}: {e}")
            return (), 0, 0

    async def fetch_user_prs_async(
        self,
        request: ActivityFetchRequest
    ) -> List[PRActivityData]:
        """
        Fetch PRs for a user across repositories within time range.

        Uses parallel fetching with the service-level semaphore for rate control.

        Args:
            request: ActivityFetchRequest with github_user, repos, time range, cache settings

        Returns:
            List[PRActivityData]

        Example:
            >>> from zoneinfo import ZoneInfo
            >>> request = ActivityFetchRequest.from_params(
            ...     github_user='xuyin_mstr',
            ...     repos=['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
            ...     start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            ...     end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
            ... )
            >>> prs = await pr_service.fetch_user_prs_async(request)
        """
        async def fetch_repo_prs(repo: str) -> List[PRActivityData]:
            """Fetch PRs for a single repo with caching."""
            async with self._semaphore:
                # Check cache first if enabled
                if request.cache_enabled:
                    cache_key = generate_cache_key(
                        "github:prs",
                        f"{request.github_user}:{repo}:"
                        f"{request.start_time.isoformat()}:{request.end_time.isoformat()}"
                    )
                    cached_data = await sync_to_async(safe_cache_get)(cache_key)
                    if cached_data and not isinstance(cached_data, Exception):
                        logger.debug(f"Cache hit for PRs {request.github_user}/{repo}")
                        return cached_data

                # Fetch from API with retry
                result = await self._fetch_prs_for_single_repo(
                    request.github_user, repo, request.start_time, request.end_time,
                    file_changes_config=request.file_changes_config
                )

                # Cache results
                if request.cache_enabled and result and not isinstance(result, Exception):
                    await sync_to_async(safe_cache_set)(cache_key, result, timeout=self.cache_ttl)

                return result

        # Fetch all repos in parallel with fault tolerance
        tasks = [fetch_repo_prs(repo) for repo in request.repos]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Aggregate results
        all_prs: List[PRActivityData] = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning(f"Failed to fetch PRs from {request.repos[i]}: {result}")
                continue
            all_prs.extend(result)

        logger.info(f"Fetched {len(all_prs)} PRs for {request.github_user} across {len(request.repos)} repos")
        return all_prs

    @async_circuit_breaker(external_api_breaker)
    @api_retry
    async def _fetch_prs_for_single_repo(
        self,
        github_user: str,
        repo: str,
        start_time: datetime,
        end_time: datetime,
        file_changes_config: FileChangesFetchConfig = None
    ) -> List[PRActivityData]:
        """
        Internal method to fetch PRs for a single repo via Search API.

        Uses GitHub Search API for efficient targeted queries:
        `type:pr author:{github_user} repo:{repo} created:{start_time}..{end_time}`

        Enhanced with optional file changes fetching via file_changes_config.
        Note: merged_at is left as None to support efficient fetching of both Open and Closed PRs.

        Args:
            github_user: GitHub username
            repo: Repository name
            start_time: Start of time range
            end_time: End of time range
            file_changes_config: Optional config for fetching file changes

        Returns:
            List[PRActivityData]
        """
        # Fetch from GitHub API via Search API (Targeted and efficient)
        github_client = self.get_github_client()
        repository = await asyncio.to_thread(github_client.get_repo, repo)

        # Construct search query: PRs authored by user in repo within time range
        # CRITICAL: Convert to UTC before building search query
        start_utc = start_time.astimezone(timezone.utc)
        end_utc = end_time.astimezone(timezone.utc)

        query = (
            f"type:pr author:{github_user} repo:{repo} "
            f"created:{start_utc.strftime('%Y-%m-%dT%H:%M:%S')}.."
            f"{end_utc.strftime('%Y-%m-%dT%H:%M:%S')}"
        )

        prs_paginator = await asyncio.to_thread(github_client.search_issues, query=query)

        result: List[PRActivityData] = []
        # SAFETY LIMIT: Cap at 50 PRs per repo to prevent excessive API calls
        MAX_PRS_PER_REPO = 50
        prs_list = await asyncio.to_thread(list, prs_paginator)

        should_fetch_files = (file_changes_config is not None and
                              file_changes_config.fetch_file_changes)

        for pr in prs_list[:MAX_PRS_PER_REPO]:
            # merged_at is explicitly left as None (design decision)
            merged_at = None
            file_changes: tuple = ()
            files_changed = 0
            additions = 0
            deletions = 0

            # Fetch file changes if config is provided and enabled
            if should_fetch_files:
                try:
                    file_changes, additions, deletions = await self._fetch_pr_file_changes_async(
                        repository, pr.number, file_changes_config
                    )
                    files_changed = len(file_changes)
                except Exception as e:
                    logger.warning(f"Failed to fetch file changes for PR #{pr.number}: {e}")

            result.append(PRActivityData(
                number=pr.number,
                title=pr.title,
                state=pr.state,
                created_at=pr.created_at.isoformat(),
                merged_at=merged_at,
                repo=repo,
                files_changed=files_changed,
                additions=additions,
                deletions=deletions,
                file_changes=file_changes
            ))

        logger.debug(f"Fetched {len(result)} PRs via Search API for {github_user} in {repo}")
        return result

    async def _fetch_pr_file_changes_async(
        self,
        repository,  # PyGithub Repository object
        pr_number: int,
        config: FileChangesFetchConfig
    ) -> tuple:
        """
        Fetch file changes for a specific PR.

        ENHANCED: Supports two-tier filtering via config:
        - Files matching exclude_patterns: completely excluded
        - Files matching skip_details_patterns: included with metadata only (no patch)
        - Other files: included with full patch content

        Args:
            repository: PyGithub Repository object
            pr_number: PR number
            config: File changes configuration

        Returns:
            Tuple of (file_changes_tuple, total_additions, total_deletions)
        """
        full_pr = await asyncio.to_thread(repository.get_pull, pr_number)
        pr_files = await asyncio.to_thread(list, full_pr.get_files())

        file_changes: List[FileChangeData] = []
        total_additions = 0
        total_deletions = 0
        count = 0

        for f in pr_files:
            # Get inclusion mode for this file (two-tier filtering)
            inclusion_mode = config.get_file_inclusion_mode(f.filename)

            # Tier 1: Completely exclude matching files
            if inclusion_mode == 'exclude':
                continue

            # Check limit
            if count >= config.max_files_per_item:
                break

            # Tier 2: Include metadata only (skip patch fetching)
            if inclusion_mode == 'metadata_only':
                file_changes.append(FileChangeData(
                    filename=f.filename,
                    status=f.status,
                    additions=f.additions,
                    deletions=f.deletions,
                    patch=None,  # Skip patch content
                    patch_preview=None,  # Skip preview
                    previous_filename=getattr(f, 'previous_filename', None)
                ))
            else:
                # Tier 3: Full inclusion with patch
                file_changes.append(FileChangeData.from_github_file(
                    f,
                    max_preview_lines=config.max_preview_lines
                ))

            total_additions += f.additions
            total_deletions += f.deletions
            count += 1

        return tuple(file_changes), total_additions, total_deletions

    async def fetch_user_activity_async(
        self,
        request: ActivityFetchRequest,
        check_rate_limit: bool = True
    ) -> UserActivityData:
        """
        Fetch all commits and PRs for a user across multiple repos.

        Uses parallel fetching for both commits and PRs simultaneously.
        Rate limiting is controlled by the service-level semaphore (`self._semaphore`).

        Args:
            request: ActivityFetchRequest with github_user, repos, time range, cache settings
            check_rate_limit: Whether to check rate limit before batch (default: True)

        Returns:
            UserActivityData: Immutable data model containing commits, prs, and active repos

        Example:
            >>> from zoneinfo import ZoneInfo
            >>> request = ActivityFetchRequest.from_params(
            ...     github_user='xuyin_mstr',
            ...     repos=['mstr-kiai/web-dossier', 'mstr-tech/Yati'],
            ...     start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            ...     end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
            ... )
            >>> activity = await pr_service.fetch_user_activity_async(request)
            >>> activity.commit_count  # 5
            >>> activity.pr_count  # 2
        """
        # Optional: Check rate limit before starting batch
        if check_rate_limit:
            github_client = self.get_github_client()
            rate_limit = await asyncio.to_thread(github_client.get_rate_limit)
            remaining = rate_limit.resources.core.remaining
            # Each repo needs ~2 API calls (commits + PRs)
            if remaining < len(request.repos) * 2:
                logger.warning(
                    f"Low rate limit remaining ({remaining}) for {len(request.repos)} repos."
                )

        # Fetch commits and PRs in parallel (semaphore is shared at service level)
        commits_task = self.fetch_user_commits_async(request)
        prs_task = self.fetch_user_prs_async(request)

        all_commits, all_prs = await asyncio.gather(commits_task, prs_task)

        # Determine repos with activity
        repos_with_activity = set()
        for commit in all_commits:
            repos_with_activity.add(commit.repo)
        for pr in all_prs:
            repos_with_activity.add(pr.repo)

        logger.info(
            f"Fetched activity for {request.github_user}: "
            f"{len(all_commits)} commits, {len(all_prs)} PRs "
            f"across {len(repos_with_activity)} repos"
        )

        return UserActivityData.from_lists(
            commits=all_commits,
            prs=all_prs,
            repos_with_activity=sorted(repos_with_activity)
        )

    @staticmethod
    def extract_pr_url_parts(pr_url: str) -> Optional[Dict[str, str]]:
        """
        Extract owner, repo, and PR number from a GitHub PR URL.

        Args:
            pr_url: GitHub PR URL

        Returns:
            Dictionary with 'owner', 'repo', 'pr_number' or None if invalid
        """
        match = re.match(
            r'(?:https?://)?github\.com/([\w-]+)/([\w-]+)/pull/(\d+)',
            pr_url
        )
        if match:
            owner, repo, pr_number = match.groups()
            return {
                'owner': owner,
                'repo': repo,
                'pr_number': pr_number
            }
        return None

    @staticmethod
    def extract_github_prs_from_comments(
        comments: List['JiraComment']
    ) -> List[str]:
        """
        Extract GitHub PR URLs from Jira comments.

        This helper method scans through Jira comments and extracts all unique
        GitHub PR URLs using predefined patterns.

        Args:
            comments: List of JiraComment objects from jira_service.models

        Returns:
            List of unique GitHub PR URLs found in comments
        """
        # GitHub PR URL patterns
        GITHUB_PR_PATTERNS = [
            r'https://github\.com/[\w-]+/[\w-]+/pull/\d+',
            r'github\.com/[\w-]+/[\w-]+/pull/\d+',
        ]

        pr_urls = set()

        for comment in comments:
            # JiraComment has a 'body' attribute
            comment_body = comment.body if hasattr(comment, 'body') else str(comment)

            # Search for GitHub PR patterns
            for pattern in GITHUB_PR_PATTERNS:
                matches = re.findall(pattern, comment_body, re.IGNORECASE)
                pr_urls.update(matches)

        return list(pr_urls)


async def main():
    github_pr_service = GitHubPRService()
    pr_data = await github_pr_service.fetch_pr_data_async("https://github.com/mstr-kiai/web-dossier/pull/21499")
    print(pr_data)

if __name__ == "__main__":
    asyncio.run(main())
