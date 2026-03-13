"""
GitHub Service Package

Provides GitHub API integration services including:
- GitHubBaseService: Base service for GitHub API client management
- GitHubPRService: PR data fetching service
- GitHubPRSummarizationService: LLM-powered PR summarization
- GitHubAutoApproveService: Auto-approval service for pull requests
"""

from qm_app.services.github_service.github_base_service import GitHubBaseService
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.github_pr_summarization_service import (
    GitHubPRSummarizationService
)
from qm_app.services.github_service.github_auto_approve_service import (
    GitHubAutoApproveService
)
from qm_app.services.github_service.models.models import (
    GitHubPRData,
    GitHubPRContentSummary
)

__all__ = [
    'GitHubBaseService',
    'GitHubPRService',
    'GitHubPRSummarizationService',
    'GitHubAutoApproveService',
    'GitHubPRData',
    'GitHubPRContentSummary',
]
