"""
Jira Service Data Models Package.

This package contains all data models for the Jira service including:
- JiraIssue, JiraComment - Core Jira data models
- JiraBatchResult, JiraSyncResult - Operation result models
- TestSetCopyRequest, CopyOptions - Test set copy operation models
- JiraContentExtraction, JiraContentSummary - Content extraction and summarization models
- ADFBuilder - Atlassian Document Format builder utility
- JiraFetchOptions - Configuration options for fetching Jira issue data
- JiraCustomFields, JiraADFField - Custom field storage models
- JiraActivity*Config - Configuration models for Jira Activity Summary service
"""

from .jira_issue_model import (
    JiraIssue,
    JiraComment,
    JiraLatestStatus,
    JiraADFField,
    JiraCustomFields,
    JiraBatchResult,
    JiraSyncResult
)

from .jira_search_model import (
    JiraSearchResult,
    JiraFetchOptions
)

from .jira_data_model import (
    JiraCopyRequest,
    ObjectType,
    JiraCopyResponse,
    CopyResult,
    CopyOperationStatus,
    BatchCopyResult,
    JiraTestSetFields,
    JiraTaskFields,
    JiraDescription,
    JiraContent,
    JiraInnerContent,
    CacheConfig,
    CACHE_KEYS
)

from .jira_content_models import (
    JiraContentExtraction,
    JiraContentSummary,
    BatchExtractionResult,
    BatchSummarizationResult
)

from .adf_builder import ADFBuilder

# Jira Activity Summary Configuration Models
from .jira_activity_config_models import (
    JiraActivityLLMConfig,
    JiraActivityJQLConfig,
    JiraActivityStatusConfig,
    JiraActivityFetchingConfig,
    JiraActivityBatchingConfig,
    JiraActivityTimeConfig,
    JiraActivityPromptConfig,
    JiraActivitySummaryConfig,
)

# Jira Activity Summary Data Models
from .jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    JiraIssueActivity,
    UserJiraActivity,
    IssueCategory,
    # Progress tracking models (Part 2)
    ProgressStage,
    ProgressUpdate,
    ProgressCallback,
    OptionalProgressCallback,
    ProgressCallbackProtocol,
    # Response models (Part 2)
    ActivitySummaryCostMetrics,
    UserActivitySummary,
    JiraActivitySummaryResponse,
)

__all__ = [
    # Core Jira models
    'JiraIssue',
    'JiraComment',
    'JiraLatestStatus',
    'JiraADFField',
    'JiraCustomFields',
    'JiraBatchResult',
    'JiraSyncResult',

    # Search and fetch options
    'JiraSearchResult',
    'JiraFetchOptions',

    # Test set copy models
    'JiraCopyRequest',
    'CopyOptions',
    'ObjectType',
    'JiraCopyResponse',
    'CopyResult',
    'CopyOperationStatus',
    'BatchCopyResult',
    'JiraTestSetFields',
    'JiraTaskFields',
    'JiraDescription',
    'JiraContent',
    'JiraInnerContent',
    'CacheConfig',
    'CACHE_KEYS',

    # Content extraction and summarization models
    'JiraContentExtraction',
    'JiraContentSummary',
    'BatchExtractionResult',
    'BatchSummarizationResult',

    # ADF Builder utility
    'ADFBuilder',

    # Jira Activity Summary Configuration Models
    'JiraActivityLLMConfig',
    'JiraActivityJQLConfig',
    'JiraActivityStatusConfig',
    'JiraActivityFetchingConfig',
    'JiraActivityBatchingConfig',
    'JiraActivityTimeConfig',
    'JiraActivityPromptConfig',
    'JiraActivitySummaryConfig',

    # Jira Activity Summary Data Models
    'JiraActivitySummaryRequest',
    'JiraIssueActivity',
    'UserJiraActivity',
    'IssueCategory',
    # Progress tracking models (Part 2)
    'ProgressStage',
    'ProgressUpdate',
    'ProgressCallback',
    'OptionalProgressCallback',
    'ProgressCallbackProtocol',
    # Response models (Part 2)
    'ActivitySummaryCostMetrics',
    'UserActivitySummary',
    'JiraActivitySummaryResponse',
]
