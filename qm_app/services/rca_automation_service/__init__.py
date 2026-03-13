"""
RSA Automation Service Package

Automated Root Cause Analysis (RCA) generation for Jira customer defects
using LLM capabilities.
"""

__version__ = '1.0.0'
__author__ = 'Quality Management Team'

# Export main service class (will be implemented)
# from .rsa_automation_service import RSAAutomationService

# Export data models
from .models.rsa_models import (
    RSAGenerationResult,
    RSABatchResult,
    GitHubPRSummary,
    JiraIssueSummary,
    RSAContent,
    PRInfo,
    PRSummary,
    IssueRSAResult,
    BatchRSAResult,
    JiraUpdateResult,
)

__all__ = [
    # Service class (uncomment when implemented)
    # 'RSAAutomationService',
    
    # Data models - New design
    'RSAGenerationResult',
    'RSABatchResult',
    'GitHubPRSummary',
    'JiraIssueSummary',
    
    # Data models - Legacy (backward compatibility)
    'RSAContent',
    'PRInfo',
    'PRSummary',
    'IssueRSAResult',
    'BatchRSAResult',
    'JiraUpdateResult',
]

