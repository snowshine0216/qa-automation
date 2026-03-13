"""
RSA Automation Service Data Models

This module contains all data models used by the RSA Automation Service.
Models are implemented as immutable dataclasses following functional programming principles.
"""

from .rsa_models import (
    # New design models (compatible with design document)
    RSAGenerationResult,
    RSABatchResult,
    GitHubPRSummary,
    JiraIssueSummary,
    
    # Legacy models (backward compatibility)
    RSAContent,
    PRInfo,
    PRSummary,
    IssueRSAResult,
    BatchRSAResult,
    JiraUpdateResult,
)

__all__ = [
    # New design models
    'RSAGenerationResult',
    'RSABatchResult',
    'GitHubPRSummary',
    'JiraIssueSummary',
    
    # Legacy models
    'RSAContent',
    'PRInfo',
    'PRSummary',
    'IssueRSAResult',
    'BatchRSAResult',
    'JiraUpdateResult',
]

