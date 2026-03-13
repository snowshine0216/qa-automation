"""
Unit tests for GitHubAutoApproveService

Tests the auto-approve service functionality including:
- Configuration loading
- User/repo approval checks
- PR approval logic
- Error handling

python -m unittest qm_app.services.github_service.tests.test_github_auto_approve_service
"""

import sys
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[4]))

from qm_app.services.github_service.github_auto_approve_service import (
    GitHubAutoApproveService
)
from qm_app.services.github_service.models.models import PRData, ApprovalResult


class TestGitHubAutoApproveService(unittest.TestCase):
    """Unit tests for GitHubAutoApproveService."""

    def setUp(self):
        """Set up test fixtures."""
        # Mock the configuration service
        with patch('qm_app.services.github_service.github_auto_approve_service.get_config_service') as mock_config:
            mock_config_instance = Mock()
            mock_config_instance.get_config.return_value = {
                'use_auto_approve': True,
                'auto_approve_users': ['xuyin', 'automation-bot'],
                'auto_approve_repos': ['mstr-tech/Yati', 'mstr-tech/VizTestAutomation'],
                'config': {
                    'approval_message': 'LGTM! :tada:',
                    'require_both': True,
                    'skip_labels': ['manual-review-required', 'security-review'],
                    'approval_delay': 60,
                    'max_files_changed': 50,
                    'require_passing_checks': True
                }
            }
            mock_config.return_value = mock_config_instance

            # Mock GitHubBaseService initialization
            with patch('qm_app.services.github_service.github_auto_approve_service.GitHubBaseService.__init__'):
                self.service = GitHubAutoApproveService()
                self.service.github_client = Mock()

    def test_is_user_approved(self):
        """Test user approval check."""
        self.assertTrue(self.service.is_user_approved('xuyin'))
        self.assertTrue(self.service.is_user_approved('automation-bot'))
        self.assertFalse(self.service.is_user_approved('unknown-user'))

    def test_is_repo_approved(self):
        """Test repository approval check."""
        self.assertTrue(
            self.service.is_repo_approved('mstr-tech/Yati')
        )
        self.assertTrue(
            self.service.is_repo_approved('mstr-tech/VizTestAutomation')
        )
        self.assertFalse(
            self.service.is_repo_approved('unknown-org/unknown-repo')
        )

    def test_should_auto_approve_both_required(self):
        """Test auto-approve with both conditions required."""
        should, reason = self.service.should_auto_approve(
            username='xuyin',
            repo_full_name='mstr-tech/Yati'
        )
        self.assertTrue(should)
        self.assertIn('All criteria met', reason)

    def test_should_auto_approve_user_not_approved(self):
        """Test auto-approve when user is not approved."""
        should, reason = self.service.should_auto_approve(
            username='unknown-user',
            repo_full_name='mstr-tech/Yati'
        )
        self.assertFalse(should)
        self.assertIn('Requires both', reason)

    def test_should_auto_approve_repo_not_approved(self):
        """Test auto-approve when repo is not approved."""
        should, reason = self.service.should_auto_approve(
            username='xuyin',
            repo_full_name='unknown-org/unknown-repo'
        )
        self.assertFalse(should)
        self.assertIn('Requires both', reason)

    def test_should_auto_approve_with_skip_label(self):
        """Test that PRs with skip labels are not approved."""
        pr_data = {
            'labels': [{'name': 'manual-review-required'}],
            'changed_files': 10
        }

        should, reason = self.service.should_auto_approve(
            username='xuyin',
            repo_full_name='mstr-tech/Yati',
            pr_data=pr_data
        )
        self.assertFalse(should)
        self.assertIn('skip label', reason)

    def test_should_auto_approve_exceeds_file_limit(self):
        """Test that PRs exceeding file limit are not approved."""
        pr_data = {
            'labels': [],
            'changed_files': 100  # Exceeds max_files_changed (50)
        }

        should, reason = self.service.should_auto_approve(
            username='xuyin',
            repo_full_name='mstr-tech/Yati',
            pr_data=pr_data
        )
        self.assertFalse(should)
        self.assertIn('exceeds max files', reason)

    def test_should_auto_approve_disabled(self):
        """Test that auto-approve respects global disable flag."""
        self.service.enabled = False
        should, reason = self.service.should_auto_approve(
            username='xuyin',
            repo_full_name='mstr-tech/Yati'
        )
        self.assertFalse(should)
        self.assertIn('disabled globally', reason)

    @patch('qm_app.services.github_service.github_auto_approve_service.with_retry')
    def test_approve_pull_request(self, mock_retry):
        """Test PR approval."""
        # Mock PyGithub objects
        mock_repo = Mock()
        mock_pr = Mock()
        mock_review = Mock()
        mock_review.id = 123
        mock_review.html_url = 'https://github.com/owner/repo/pull/1#pullrequestreview-123'

        mock_pr.create_review.return_value = mock_review
        mock_pr.title = 'Test PR'
        mock_pr.user.login = 'xuyin'
        mock_repo.get_pull.return_value = mock_pr
        self.service.github_client.get_repo.return_value = mock_repo

        # Mock decorator to return the original function
        mock_retry.return_value = lambda f: f

        # Test approval
        result = self.service.approve_pull_request('owner/repo', 1)

        # Verify result is ApprovalResult dataclass
        self.assertIsInstance(result, ApprovalResult)
        self.assertTrue(result.success)
        self.assertEqual(result.pr_number, 1)
        self.assertEqual(result.pr_author, 'xuyin')
        self.assertEqual(result.review_id, 123)
        mock_pr.create_review.assert_called_once_with(
            event='APPROVE',
            body='LGTM! :tada:'
        )

    def test_create_pr_data(self):
        """Test PRData creation from GitHub PR object."""
        mock_pr = Mock()
        mock_pr.title = 'Test PR Title'
        mock_pr.user.login = 'testuser'
        mock_pr.state = 'open'
        # Create Mock objects with .name attribute set
        mock_label_bug = Mock()
        mock_label_bug.name = 'bug'
        mock_label_enhancement = Mock()
        mock_label_enhancement.name = 'enhancement'
        mock_pr.labels = [mock_label_bug, mock_label_enhancement]
        mock_pr.changed_files = 5
        mock_pr.mergeable_state = 'clean'
        mock_pr.created_at = None
        mock_pr.updated_at = None

        pr_data = self.service._create_pr_data(mock_pr)

        self.assertIsInstance(pr_data, PRData)
        self.assertEqual(pr_data.title, 'Test PR Title')
        self.assertEqual(pr_data.user, 'testuser')
        self.assertEqual(pr_data.state, 'open')
        self.assertEqual(len(pr_data.labels), 2)
        self.assertEqual(pr_data.changed_files, 5)
        self.assertTrue(pr_data.has_label('bug'))
        self.assertFalse(pr_data.has_label('nonexistent'))

    def test_approval_result_is_approved(self):
        """Test ApprovalResult.is_approved() method."""
        # Successfully approved
        result1 = ApprovalResult(
            success=True,
            repo='owner/repo',
            pr_number=1,
            message='Approved'
        )
        self.assertTrue(result1.is_approved())

        # Skipped
        result2 = ApprovalResult(
            success=True,
            repo='owner/repo',
            pr_number=1,
            message='Skipped',
            skipped=True
        )
        self.assertFalse(result2.is_approved())

        # Already approved
        result3 = ApprovalResult(
            success=True,
            repo='owner/repo',
            pr_number=1,
            message='Already approved',
            already_approved=True
        )
        self.assertFalse(result3.is_approved())

        # Failed
        result4 = ApprovalResult(
            success=False,
            repo='owner/repo',
            pr_number=1,
            message='Failed'
        )
        self.assertFalse(result4.is_approved())

    def test_approval_result_to_dict(self):
        """Test ApprovalResult.to_dict() method."""
        pr_data = PRData(
            title='Test PR',
            user='testuser',
            state='open',
            labels=[{'name': 'bug'}],
            changed_files=5
        )

        result = ApprovalResult(
            success=True,
            repo='owner/repo',
            pr_number=1,
            message='Approved',
            pr_title='Test PR',
            pr_author='testuser',
            review_id=123,
            review_url='https://github.com/owner/repo/pull/1#pullrequestreview-123',
            pr_data=pr_data
        )

        result_dict = result.to_dict()

        self.assertEqual(result_dict['success'], True)
        self.assertEqual(result_dict['repo'], 'owner/repo')
        self.assertEqual(result_dict['pr_number'], 1)
        self.assertEqual(result_dict['pr_title'], 'Test PR')
        self.assertEqual(result_dict['pr_author'], 'testuser')
        self.assertEqual(result_dict['review_id'], 123)
        self.assertIn('pr_data', result_dict)
        self.assertEqual(result_dict['pr_data']['title'], 'Test PR')


if __name__ == '__main__':
    unittest.main()
