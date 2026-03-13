"""
Unit tests for RCA Automation Service
"""

import pytest
from unittest.mock import Mock, patch
from pathlib import Path
import sys

# add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))


from qm_app.services.rca_automation_service.rca_automation_service import RCAAutomationService
from qm_app.services.rca_automation_service.models.rca_models import (
    RCAGenerationResult
)


@pytest.fixture
def rca_service():
    """Create RCA service instance."""
    return RCAAutomationService()


@pytest.fixture
def mock_jira_issue():
    """Mock Jira issue data."""
    issue = Mock()
    issue.key = 'BCVE-5106'
    issue.summary = 'Test issue summary'
    issue.description = 'Test description'
    issue.comments = []
    return issue


@pytest.mark.asyncio
async def test_generate_rca_for_issue_success(rca_service, mock_jira_issue):
    """Test successful RCA generation for single issue."""
    with patch.object(
        rca_service.jira_service,
        'get_issue_data_async',
        return_value=mock_jira_issue
    ):
        result = await rca_service.generate_rca_for_issue_async('BCVE-5106')

        assert result.success is True
        assert result.issue_key == 'BCVE-5106'
        assert result.rca_content is not None


@pytest.mark.asyncio
async def test_generate_rca_for_issues_batch(rca_service):
    """Test batch RCA generation."""
    issue_keys = ['BCVE-1', 'BCVE-2', 'BCVE-3']

    with patch.object(
        rca_service,
        'generate_rca_for_issue_async',
        side_effect=[
            RCAGenerationResult(issue_key=key, success=True, rca_content=f'RCA for {key}')
            for key in issue_keys
        ]
    ):
        result = await rca_service.generate_rca_for_issues_async(issue_keys)

        assert result.total_issues == 3
        assert result.successful_count == 3
        assert result.failed_count == 0


def test_extract_github_prs_from_comments():
    """Test GitHub PR URL extraction."""
    from qm_app.services.github_service.github_pr_service import GitHubPRService

    comments = [
        Mock(body='See https://github.com/org/repo/pull/123'),
        Mock(body='Related to GH-456'),
        Mock(body='No PR here')
    ]

    pr_urls = GitHubPRService.extract_github_prs_from_comments(comments)

    assert len(pr_urls) >= 1
    assert any('pull/123' in url for url in pr_urls)
