"""
Integration tests for GitHubAutoApproveService

These tests require actual GitHub API access and should be run with caution.
They are marked with pytest markers to allow selective test execution.

pytest qm_app/services/github_service/tests/test_github_integration.py -v -m integration
"""

import os
import sys
import pytest
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[4]))

# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models/services
import django
django.setup()

from qm_app.services.github_service.github_auto_approve_service import (
    GitHubAutoApproveService
)


@pytest.mark.integration
class TestGitHubIntegration:
    """Integration tests for GitHubAutoApproveService."""

    def setup_method(self):
        """Set up test fixtures."""
        self.service = GitHubAutoApproveService()

    @pytest.mark.asyncio
    async def test_real_pr_processing(self):
        """
        Test processing a real PR (requires test repo).

        This test requires:
        - Valid GITHUB_TOKEN in Django settings
        - Access to a test repository with open PRs
        - The test repository should be in auto_approve_repos config
        """
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        # This requires a test repository with open PRs
        # Update these values to match your test environment
        test_repo = 'test-org/test-repo'
        test_pr_number = 1

        result = await self.service.process_pull_request(
            repo_full_name=test_repo,
            pr_number=test_pr_number
        )

        assert result is not None
        assert hasattr(result, 'success')
        assert hasattr(result, 'repo')
        assert hasattr(result, 'pr_number')
        # PR data should be populated if PR was fetched successfully
        if result.success or result.skipped:
            assert result.pr_data is not None

    @pytest.mark.asyncio
    async def test_batch_processing_async(self):
        """
        Test batch processing multiple PRs asynchronously.

        This test requires:
        - Valid GITHUB_TOKEN in Django settings
        - Access to test repositories with open PRs
        """
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        # Update these values to match your test environment
        pr_list = [
            {'repo': 'test-org/test-repo', 'pr_number': 1},
            {'repo': 'test-org/test-repo', 'pr_number': 2},
        ]

        results = await self.service.batch_process_pull_requests_async(pr_list)

        assert len(results) == len(pr_list)
        assert all(hasattr(r, 'success') for r in results)
        assert all(hasattr(r, 'repo') for r in results)
        assert all(hasattr(r, 'pr_number') for r in results)

    @pytest.mark.asyncio
    async def test_process_open_prs_async(self):
        """
        Test processing all open PRs in configured repositories.

        This test requires:
        - Valid GITHUB_TOKEN in Django settings
        - Configured repositories in auto_approve.yaml
        - Access to those repositories
        """
        # Skip if GitHub token is not configured
        from django.conf import settings
        if not hasattr(settings, 'GITHUB_TOKEN') or not settings.GITHUB_TOKEN:
            pytest.skip("GITHUB_TOKEN not configured")

        # This will process all open PRs in configured repositories
        # Use with caution as it may approve real PRs
        results = await self.service.process_open_prs_async()
        # results = await self.service._process_repository_prs_async('mstr-kiai/web-dossier')

        # Results should be a list of ApprovalResult instances
        assert isinstance(results, list)
        for result in results:
            assert hasattr(result, 'success')
            assert hasattr(result, 'repo')
            assert hasattr(result, 'pr_number')

    def test_configuration_loading(self):
        """Test that configuration loads correctly."""
        assert hasattr(self.service, 'enabled')
        assert hasattr(self.service, 'auto_approve_users')
        assert hasattr(self.service, 'auto_approve_repos')
        assert isinstance(self.service.auto_approve_users, list)
        assert isinstance(self.service.auto_approve_repos, list)

    def test_reload_configuration(self):
        """Test configuration reload functionality."""
        # Reload configuration
        self.service.reload_configuration()

        # Configuration should still be valid
        assert isinstance(self.service.auto_approve_users, list)
        assert isinstance(self.service.auto_approve_repos, list)
        # Note: Actual values may differ if config file changed


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-m', 'integration'])
