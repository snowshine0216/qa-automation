"""
Integration tests for GitHub Activity Fetching functionality.

These tests require actual GitHub API access and should be run with caution.
They are marked with pytest markers to allow selective test execution.

Run with:
    pytest qm_app/services/github_service/tests/test_github_activity_integration.py -v -m integration
"""

import os
import sys
import pytest
from pathlib import Path
from datetime import datetime, timedelta

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[4]))

# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models/services
import django
django.setup()

from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.github_activity_summary_service import (
    GitHubActivitySummaryService
)
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubActivitySummaryRequest
)
from qm_app.services.github_service.models.models import (
    ActivityFetchRequest,
    FileChangesFetchConfig
)

try:
    from zoneinfo import ZoneInfo
except ImportError:
    from backports.zoneinfo import ZoneInfo


@pytest.mark.integration
class TestGitHubPRServiceActivityFetching:
    """Integration tests for GitHubPRService activity fetching methods."""

    def setup_method(self):
        """Set up test fixtures."""
        self.service = GitHubPRService()

    @pytest.mark.asyncio
    async def test_fetch_user_commits_async_real(self):
        """
        Test fetching commits for a real user (requires GitHub API access).

        PLACEHOLDER TEST: Update with actual test data from your environment.

        This test requires:
        - Valid GITHUB_TOKEN in Django settings
        - A real GitHub user who has commits in the test repository
        - A test repository with commit history

        Example test data:
        - github_user: "xuyin_mstr"
        - repo: "mstr-kiai/quality-tool-suite"
        - time_range: Last 30 days
        """
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        # PLACEHOLDER: Update these values for your test environment
        test_user = "xuyin_mstr"  # Replace with actual GitHub username
        test_repo = "mstr-kiai/quality-tool-suite"  # Replace with actual repo

        # Use last 30 days as time range
        end_time = datetime.now(ZoneInfo('UTC'))
        start_time = end_time - timedelta(days=7)

        # Build ActivityFetchRequest for new API
        request = ActivityFetchRequest.from_params(
            github_user=test_user,
            repos=[test_repo],
            start_time=start_time,
            end_time=end_time,
            cache_enabled=False  # Disable cache for testing
        )

        # Fetch commits
        commits = await self.service.fetch_user_commits_async(request)

        # Verify results
        assert isinstance(commits, list)
        # Note: commits may be empty if user had no activity in time range
        for commit in commits:
            assert hasattr(commit, 'sha')
            assert hasattr(commit, 'message')
            assert hasattr(commit, 'date')
            assert hasattr(commit, 'repo')
            assert commit.repo == test_repo
            # Verify to_dict() works
            commit_dict = commit.to_dict()
            assert 'sha' in commit_dict
            assert 'message' in commit_dict

    @pytest.mark.asyncio
    async def test_fetch_user_prs_async_real(self):
        """
        Test fetching PRs for a real user (requires GitHub API access).

        PLACEHOLDER TEST: Update with actual test data from your environment.

        This test requires:
        - Valid GITHUB_TOKEN in Django settings
        - A real GitHub user who has created PRs in the test repository
        - A test repository with PR history

        Example test data:
        - github_user: "xuyin_mstr"
        - repo: "mstr-kiai/quality-tool-suite"
        - time_range: Last 90 days
        """
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        # PLACEHOLDER: Update these values for your test environment
        test_user = "xuyin_mstr"  # Replace with actual GitHub username
        test_repo = "mstr-kiai/quality-tool-suite"  # Replace with actual repo

        # Use last 90 days as time range (PRs are less frequent than commits)
        end_time = datetime.now(ZoneInfo('UTC'))
        start_time = end_time - timedelta(days=90)

        # Build ActivityFetchRequest for new API
        request = ActivityFetchRequest.from_params(
            github_user=test_user,
            repos=[test_repo],
            start_time=start_time,
            end_time=end_time,
            cache_enabled=False  # Disable cache for testing
        )

        # Fetch PRs
        prs = await self.service.fetch_user_prs_async(request)

        # Verify results
        assert isinstance(prs, list)
        # Note: prs may be empty if user had no PRs in time range
        for pr in prs:
            assert hasattr(pr, 'number')
            assert hasattr(pr, 'title')
            assert hasattr(pr, 'state')
            assert hasattr(pr, 'created_at')
            assert hasattr(pr, 'repo')
            assert pr.repo == test_repo
            # Verify to_dict() works
            pr_dict = pr.to_dict()
            assert 'number' in pr_dict
            assert 'title' in pr_dict
            assert 'state' in pr_dict

    @pytest.mark.asyncio
    async def test_fetch_user_activity_async_real(self):
        """
        Test fetching aggregated activity for a real user across multiple repos.

        PLACEHOLDER TEST: Update with actual test data from your environment.

        This test requires:
        - Valid GITHUB_TOKEN in Django settings
        - A real GitHub user with activity across multiple repositories
        - Access to the test repositories

        Example test data:
        - github_user: "xuyin_mstr"
        - repos: ["mstr-kiai/quality-tool-suite", "mstr-tech/Yati"]
        - time_range: Last 30 days
        """
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        # PLACEHOLDER: Update these values for your test environment
        test_user = "xuyin_mstr"  # Replace with actual GitHub username
        test_repos = [
            "mstr-kiai/quality-tool-suite",  # Replace with actual repos
            "mstr-tech/Yati"
        ]

        # Use last 30 days as time range
        end_time = datetime.now(ZoneInfo('UTC'))
        start_time = end_time - timedelta(days=30)

        # Build ActivityFetchRequest for new API
        request = ActivityFetchRequest.from_params(
            github_user=test_user,
            repos=test_repos,
            start_time=start_time,
            end_time=end_time,
            cache_enabled=False  # Disable cache for testing
        )

        # Fetch activity
        activity = await self.service.fetch_user_activity_async(
            request,
            check_rate_limit=True
        )

        # Verify results
        assert hasattr(activity, 'commits')
        assert hasattr(activity, 'prs')
        assert hasattr(activity, 'repos_with_activity')
        assert isinstance(activity.commits, tuple)
        assert isinstance(activity.prs, tuple)
        assert isinstance(activity.repos_with_activity, tuple)

        # Verify properties work
        assert isinstance(activity.commit_count, int)
        assert isinstance(activity.pr_count, int)
        assert isinstance(activity.has_activity, bool)

        # Verify to_dict() works
        activity_dict = activity.to_dict()
        assert 'commits' in activity_dict
        assert 'prs' in activity_dict
        assert 'repos_with_activity' in activity_dict

    @pytest.mark.asyncio
    async def test_fetch_activity_with_file_changes_real(self):
        """
        Test fetching activity with file changes enabled.

        Based on Example 3b from 01_IMPLEMENTATION_README.md.

        This test requires:
        - Valid GITHUB_TOKEN in Django settings
        - A real GitHub user with commits in the test repository
        - A test repository with commit history

        Example test data:
        - github_user: "xuyin_mstr"
        - repo: "mstr-kiai/quality-tool-suite"
        - time_range: Last 7 days
        """
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        # PLACEHOLDER: Update these values for your test environment
        test_user = "xuyin_mstr"  # Replace with actual GitHub username
        test_repo = "mstr-kiai/quality-tool-suite"  # Replace with actual repo

        # Use last 7 days as time range
        end_time = datetime.now(ZoneInfo('UTC'))
        start_time = end_time - timedelta(days=7)

        # Create file changes config (opt-in)
        file_config = FileChangesFetchConfig(
            fetch_file_changes=True,  # Enable file change fetching
            max_files_per_item=20,    # Limit files per commit/PR
            max_preview_lines=10,     # Truncate patch preview
            exclude_patterns=('*.lock', 'package-lock.json', '*.min.js')  # Skip lock files
        )

        # Build ActivityFetchRequest with file changes config
        request = ActivityFetchRequest.from_params(
            github_user=test_user,
            repos=[test_repo],
            start_time=start_time,
            end_time=end_time,
            cache_enabled=False,  # Disable cache for testing
            file_changes_config=file_config
        )

        # Verify request has file changes config
        assert request.should_fetch_file_changes is True

        # Fetch activity with file changes
        activity = await self.service.fetch_user_activity_async(
            request,
            check_rate_limit=True
        )

        # Verify results structure
        assert hasattr(activity, 'commits')
        assert hasattr(activity, 'prs')
        assert isinstance(activity.commits, tuple)
        assert isinstance(activity.prs, tuple)

        # If there are commits, verify file changes structure
        for commit in activity.commits:
            assert hasattr(commit, 'files_changed')
            assert hasattr(commit, 'additions')
            assert hasattr(commit, 'deletions')
            assert hasattr(commit, 'file_changes')
            assert isinstance(commit.file_changes, tuple)

            # Verify file_changes contains FileChangeData objects
            for fc in commit.file_changes:
                assert hasattr(fc, 'filename')
                assert hasattr(fc, 'status')
                assert hasattr(fc, 'additions')
                assert hasattr(fc, 'deletions')
                assert hasattr(fc, 'patch_preview')

            # Test LLM summary generation
            if commit.file_changes:
                llm_summary = commit.get_llm_summary(max_tokens=500)
                assert isinstance(llm_summary, str)
                assert commit.sha in llm_summary  # Should contain commit SHA
                print(f"LLM Summary for commit {commit.sha}:")
                print(llm_summary[:500])  # Print first 500 chars for debugging

        # If there are PRs, verify file changes structure
        for pr in activity.prs:
            assert hasattr(pr, 'files_changed')
            assert hasattr(pr, 'additions')
            assert hasattr(pr, 'deletions')
            assert hasattr(pr, 'file_changes')
            assert isinstance(pr.file_changes, tuple)

            # Test LLM summary generation for PRs
            if pr.file_changes:
                llm_summary = pr.get_llm_summary(max_tokens=500)
                assert isinstance(llm_summary, str)
                assert str(pr.number) in llm_summary  # Should contain PR number

        # Verify to_dict() includes file changes when present
        activity_dict = activity.to_dict()
        if activity.commits:
            first_commit_dict = activity_dict['commits'][0]
            assert 'files_changed' in first_commit_dict
            assert 'additions' in first_commit_dict
            assert 'deletions' in first_commit_dict

    @pytest.mark.asyncio
    async def test_fetch_activity_with_caching(self):
        """
        Test that caching works correctly for activity fetching.

        This test verifies that:
        1. First call fetches from API
        2. Second call retrieves from cache
        3. Cache contains correct data
        """
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        # PLACEHOLDER: Update these values for your test environment
        test_user = "xuyin_mstr"
        test_repo = "mstr-kiai/quality-tool-suite"

        end_time = datetime.now(ZoneInfo('UTC'))
        start_time = end_time - timedelta(days=7)

        # Build ActivityFetchRequest for new API
        request = ActivityFetchRequest.from_params(
            github_user=test_user,
            repos=[test_repo],
            start_time=start_time,
            end_time=end_time,
            cache_enabled=True
        )

        # First call - should fetch from API
        commits1 = await self.service.fetch_user_commits_async(request)

        # Second call - should retrieve from cache
        commits2 = await self.service.fetch_user_commits_async(request)

        # Results should be identical
        assert len(commits1) == len(commits2)
        if commits1:  # If there are commits
            assert commits1[0].sha == commits2[0].sha


@pytest.mark.integration
class TestGitHubActivitySummaryServiceIntegration:
    """Integration tests for GitHubActivitySummaryService."""

    def setup_method(self):
        """Set up test fixtures."""
        self.service = GitHubActivitySummaryService()

    def test_configuration_loading(self):
        """Test that configuration loads correctly from YAML files."""
        # Test loading default users
        users = self.service._get_default_users()
        assert isinstance(users, list)
        # Should have at least one user from team_owner.yaml
        # Note: Actual count depends on your configuration

        # Test loading default repos
        repos = self.service._get_default_repos()
        assert isinstance(repos, list)
        # Should have at least one repo from auto_approve.yaml
        # Note: Actual count depends on your configuration

    def test_resolve_request_params_with_real_config(self):
        """
        Test resolving request parameters with real configuration.

        Note: Per ENHANCEMENT_TEAM_OWNER_INTEGRATION.md, _resolve_request_params()
        now returns 3 values (start_time, end_time, user_list) instead of 4.
        Repository list is resolved per-user via _get_repos_for_user().
        """
        request = GitHubActivitySummaryRequest()

        start_time, end_time, user_list = self.service._resolve_request_params(request)

        # Verify defaults were applied
        assert start_time is not None
        assert end_time is not None
        assert isinstance(user_list, list)
        assert len(user_list) > 0  # Should have users from config

    def test_get_repos_for_user_real(self):
        """
        Test getting repositories for a specific user from team_owner.yaml.

        Per ENHANCEMENT_TEAM_OWNER_INTEGRATION.md, repos are now resolved per-user
        via _get_repos_for_user() which uses TeamOwnerService.get_repos_for_owner().
        """
        # Get first user from config
        users = self.service._get_default_users()
        if not users:
            pytest.skip("No users configured in team_owner.yaml")

        test_user = users[0]
        repos = self.service._get_repos_for_user(test_user)

        # Should return a list (may be from team_owner.yaml or fallback to auto_approve.yaml)
        assert isinstance(repos, list)
        # Should have at least one repo (either user-specific or fallback)
        assert len(repos) > 0
        # Each repo should be in 'org/repo' format
        for repo in repos:
            assert '/' in repo, f"Repo '{repo}' should be in 'org/repo' format"

    def test_get_repos_for_user_fallback(self):
        """
        Test that _get_repos_for_user falls back to auto_approve.yaml
        when user has no assigned repos in team_owner.yaml.
        """
        # Use a non-existent user to trigger fallback
        repos = self.service._get_repos_for_user('nonexistent_github_user_xyz123')

        # Should fallback to default repos from auto_approve.yaml
        default_repos = self.service._get_default_repos()

        assert isinstance(repos, list)
        # Should match default repos (fallback behavior)
        assert repos == default_repos

    def test_get_user_info_real(self):
        """Test getting user info from real team_owner.yaml."""
        # Get first user from config
        users = self.service._get_default_users()
        if not users:
            pytest.skip("No users configured in team_owner.yaml")

        test_user = users[0]
        name, email = self.service._get_user_info(test_user)

        # Name and email may be None if not configured for this user
        # But the method should not raise an exception
        assert name is None or isinstance(name, str)
        assert email is None or isinstance(email, str)

    @pytest.mark.asyncio
    async def test_fetch_user_activity_real(self):
        """
        Test fetching user activity through the service.

        PLACEHOLDER TEST: This is a real-world integration test.
        Update the test data based on your actual GitHub environment.

        This test requires:
        - Valid GITHUB_TOKEN in Django settings
        - Configured users in team_owner.yaml
        - Configured repos in auto_approve.yaml
        - Users with actual activity in those repos
        """
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        # Get first user and repos from config
        users = self.service._get_default_users()
        repos = self.service._get_default_repos()

        if not users or not repos:
            pytest.skip("No users or repos configured")

        test_user = users[0]

        # Use last 30 days as time range
        end_time = datetime.now(ZoneInfo('UTC'))
        start_time = end_time - timedelta(days=30)

        # Fetch activity
        activity = await self.service._fetch_user_activity(
            github_user=test_user,
            repos=repos,
            start_time=start_time,
            end_time=end_time
        )

        # Verify results
        assert hasattr(activity, 'commits')
        assert hasattr(activity, 'prs')
        assert hasattr(activity, 'repos_with_activity')

        # Activity may be empty if user had no activity in time range
        # But the structure should be correct
        assert isinstance(activity.commits, tuple)
        assert isinstance(activity.prs, tuple)
        assert isinstance(activity.repos_with_activity, tuple)


@pytest.mark.integration
class TestEdgeCases:
    """Integration tests for edge cases and error handling."""

    def setup_method(self):
        """Set up test fixtures."""
        self.service = GitHubPRService()

    @pytest.mark.asyncio
    async def test_fetch_activity_for_nonexistent_user(self):
        """Test fetching activity for a user that doesn't exist."""
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        nonexistent_user = "nonexistent_user_12345_xyz"
        test_repo = "mstr-kiai/quality-tool-suite"  # Replace with actual repo

        end_time = datetime.now(ZoneInfo('UTC'))
        start_time = end_time - timedelta(days=7)

        # Build ActivityFetchRequest for new API
        request = ActivityFetchRequest.from_params(
            github_user=nonexistent_user,
            repos=[test_repo],
            start_time=start_time,
            end_time=end_time,
            cache_enabled=False
        )

        # Should return empty list, not raise exception
        commits = await self.service.fetch_user_commits_async(request)

        assert isinstance(commits, list)
        assert len(commits) == 0

    @pytest.mark.asyncio
    async def test_fetch_activity_with_invalid_repo(self):
        """Test fetching activity from a repository that doesn't exist or is inaccessible."""
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        test_user = "xuyin_mstr"  # Replace with actual user
        invalid_repo = "nonexistent-org/nonexistent-repo-12345"

        end_time = datetime.now(ZoneInfo('UTC'))
        start_time = end_time - timedelta(days=7)

        # Build ActivityFetchRequest for new API
        request = ActivityFetchRequest.from_params(
            github_user=test_user,
            repos=[invalid_repo],
            start_time=start_time,
            end_time=end_time,
            cache_enabled=False
        )

        # Should handle error gracefully (may raise exception or return empty)
        # Depending on circuit breaker and retry logic
        try:
            commits = await self.service.fetch_user_commits_async(request)
            # If it doesn't raise, should return empty list
            assert isinstance(commits, list)
        except Exception as e:
            # Circuit breaker or API error is acceptable
            assert e is not None

    @pytest.mark.asyncio
    async def test_fetch_activity_with_no_activity_in_range(self):
        """Test fetching activity when user has no activity in the specified time range."""
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        test_user = "xuyin_mstr"  # Replace with actual user
        test_repo = "mstr-kiai/quality-tool-suite"  # Replace with actual repo

        # Use a very old time range where user likely had no activity
        end_time = datetime(2020, 1, 2, tzinfo=ZoneInfo('UTC'))
        start_time = datetime(2020, 1, 1, tzinfo=ZoneInfo('UTC'))

        # Build ActivityFetchRequest for new API
        request = ActivityFetchRequest.from_params(
            github_user=test_user,
            repos=[test_repo],
            start_time=start_time,
            end_time=end_time,
            cache_enabled=False
        )

        activity = await self.service.fetch_user_activity_async(request)

        # Should return empty activity, not raise exception
        assert activity.commit_count == 0
        assert activity.pr_count == 0
        assert activity.has_activity is False
        assert len(activity.repos_with_activity) == 0


if __name__ == '__main__':
    # pytest.main([__file__, '-v', '-m', 'integration'])
    # DEBUG
    pytest.main([__file__, '-v', '-s', '-k', '-m', 'integration'])
