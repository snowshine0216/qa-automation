# Ready for Test Defect Monitor - Design Document

## Overview

The **Ready for Test Defect Monitor Service** is a specialized service that monitors Jira defects marked as "Ready for Test", analyzes their fixes and influences using LLM, generates test suggestions, and manages the defect lifecycle (marking as Done or reopening). This service extends the `JiraContentService` pattern to provide comprehensive defect analysis with GitHub PR integration.

**Location**: `qm_app/services/jira_service/ready_for_test_service/`

**Design Philosophy**:
- **Inheritance-Based Design**: Extends `JiraContentService` to inherit content extraction and summarization
- **LLM-Powered Analysis**: Uses LLM to analyze fixes, influences, and generate test suggestions
- **GitHub PR Integration**: Integrates with `GitHubPRSummarizationService` for PR analysis
- **Lifecycle Management**: Supports marking defects as Done or reopening them
- **Cache Optimization**: Multi-tier caching with different TTLs for search and analysis
- **Service Pattern**: Follows Django service pattern with class-based methods

---

## Architecture

### Service Structure

```
qm_app/services/jira_service/ready_for_test_service/
├── ready_for_test_service.py          # Main service (NEW)
├── models/
│   ├── ready_for_test_models.py       # Data models (NEW)
│   └── __init__.py                     # Export models
├── docs/
│   └── READY_FOR_TEST_SERVICE_DESIGN.md  # This document
├── config/
│   └── ready_for_test_config.yaml     # Service configuration (NEW)
└── tests/
    └── test_ready_for_test_service.py    # Unit tests (NEW)
```

### Core Principles

1. **Inheritance-Based Architecture**
   - Extends `JiraContentService` to inherit Jira content extraction and summarization
   - Adds specialized methods for defect analysis and lifecycle management
   - Reuses parent's cache configuration and LLM services

2. **LLM-Powered Analysis**
   - Analyzes defect fixes from Jira description and comments
   - Analyzes influences and impact from GitHub PRs
   - Generates comprehensive test suggestions based on all context
   - Uses structured JSON output for parsing

3. **Configurable Filtering**
   - Supports configurable JQL for defect search
   - Assignee filter accepts email address or username input, which is then used to search for the user
   - User search: Input email or username → Get user via `search_user()` → Use user identifier in JQL
   - Assignee filter is a parameter passed to search function (not hardcoded in config)
   - Filters by "Ready State" custom field
     - Ready State can be `true` (Yes) or `false` (No)
     - Default value is `true` (Yes) - only shows defects ready for testing
     - Configurable via UI to allow filtering by either ready or not-ready defects

4. **Lifecycle Management**
   - Mark defects as Done with auto-generated comments
   - Reopen defects by setting Ready State to No
   - Re-assign to previous assignee when reopening using assignee history
   - Enhanced logic to handle cases where last assignee change has `from=None`

---

## Data Models

### Location

**Ready for Test Models**: `qm_app/services/jira_service/ready_for_test_service/models/ready_for_test_models.py`

**JiraUser Model**: `qm_app/services/jira_service/models/jira_user.py` (shared across all Jira services)

### Model Definitions

```python
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime

@dataclass(frozen=True)
class JiraUser:
    """
    Immutable representation of a Jira user.
    
    Compatible with both Jira Cloud and Server/DC.
    Note: This model should be implemented in jira_base_service models
    and is documented here for reference.
    """
    account_id: Optional[str] = None      # Cloud only
    username: Optional[str] = None        # Server/DC only
    display_name: str = ""
    email_address: str = ""               # May be empty
    
    @property
    def identifier_for_jql(self) -> str:
        """
        Get the appropriate identifier for JQL queries.
        
        Returns accountId for Cloud, username for Server/DC.
        """
        return self.account_id if self.account_id else self.username or ""


@dataclass(frozen=True)
class DefectAnalysis:
    """
    Immutable result of LLM-powered defect analysis.
    
    Contains analysis of fixes, influences, and test suggestions
    for a ready-for-test defect.
    """
    issue_key: str
    summary: str
    
    # Fix analysis
    fix_summary: str
    fix_details: List[str] = field(default_factory=list)
    
    # Influence analysis
    influence_summary: str
    influenced_areas: List[str] = field(default_factory=list)
    
    # Test suggestions
    test_suggestions: List[str] = field(default_factory=list)
    test_focus_areas: List[str] = field(default_factory=list)
    
    # Metadata
    pr_count: int = 0
    comment_count: int = 0
    success: bool = False
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class ReadyForTestDefect:
    """
    Immutable representation of a ready-for-test defect.
    
    Combines Jira issue data with analysis results.
    """
    issue_key: str
    summary: str
    description: str
    status: str
    assignee: str
    reporter: str
    ready_state: str
    updated_date: datetime
    
    # Analysis results (optional, populated after analysis)
    analysis: Optional[DefectAnalysis] = None
    
    # Original data for reference
    jira_url: str = ""
    pr_urls: List[str] = field(default_factory=list)
    
    success: bool = True
    error_message: Optional[str] = None


@dataclass(frozen=True)
class DefectSearchResult:
    """
    Immutable result of defect search operation.
    
    Contains list of defects matching the search criteria.
    """
    total_count: int
    defects: List[ReadyForTestDefect]
    jql_query: str
    search_timestamp: datetime = field(default_factory=datetime.now)
    cache_hit: bool = False


@dataclass(frozen=True)
class DefectUpdateResult:
    """
    Immutable result of defect update operation.
    
    Tracks success/failure of status updates and comment additions.
    """
    issue_key: str
    operation: str  # 'mark_done', 'reopen'
    success: bool
    status_updated: bool = False
    comment_added: bool = False
    assignee_updated: bool = False
    ready_state_updated: bool = False
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class BatchDefectUpdateResult:
    """
    Immutable result of batch defect update operations.
    """
    total_count: int
    successful_count: int
    failed_count: int
    results: List[DefectUpdateResult]
    processing_time_seconds: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)
```

---

## Configuration

### Configuration File
`config/ready_for_test_config.yaml`

```yaml
# Ready for Test Defect Monitor Configuration

# JQL Configuration
# Base JQL for finding ready-for-test defects
# Note: assignee filter is passed as a parameter to search function, not configured here
base_jql: |
  type = Defect 
  AND reporter = currentUser() 
  AND status != Done 
  AND "Ready State[Dropdown]" = Yes 
  ORDER BY updatedDate ASC

# Custom Fields
# Ready State custom field ID (use editmeta to find the correct ID for your Jira instance)
ready_state_field: "customfield_10091"  # Example: "customfield_10091"
ready_state_yes_value: "Yes"
ready_state_no_value: "No"

# Status Configuration
done_status: "Done"

# Comment Templates
mark_done_comment_template: |
  *Automated Test Completion*
  
  This defect has been tested and verified as fixed.
  
  *Test Summary:*
  {test_summary}
  
  *Test Results:*
  {test_results}
  
  Status updated to Done automatically.

reopen_comment_template: |
  *Defect Reopened*
  
  This defect requires additional investigation or fixes.
  
  *Reason:*
  {reason}
  
  *Next Steps:*
  {next_steps}
  
  Ready State set to No and reassigned to original SE.

# Cache Configuration
cache:
  # Enable/disable Redis caching
  enabled: true
  
  # Cache TTL for search results (5 minutes = 300 seconds)
  search_ttl: 300
  
  # Cache TTL for LLM analysis (1 hour = 3600 seconds)
  analysis_ttl: 3600
  
  # Cache key prefix
  key_prefix: "ready_for_test:v1"

# Processing Configuration
batch_size: 20
max_concurrent_analysis: 3
max_concurrent_updates: 5

# LLM Configuration
llm:
  temperature: 0.3
  max_tokens: 2000
  model: "gpt-4"
```

---

## Service API Design

### Class Structure

```python
# ready_for_test_service.py

from typing import List, Optional, Callable, Awaitable
import asyncio
from datetime import datetime
from qm_app.services.jira_service.jira_content_service import JiraContentService
from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import (
    DefectAnalysis,
    ReadyForTestDefect,
    DefectSearchResult,
    DefectUpdateResult,
    BatchDefectUpdateResult
)

# Type aliases
ProgressCallback = Callable[[int, int, str], Awaitable[None]]


class ReadyForTestService(JiraContentService):
    """
    Specialized service for monitoring and managing ready-for-test defects.
    
    Extends JiraContentService to inherit content extraction and summarization,
    and adds defect-specific analysis and lifecycle management capabilities.
    
    Attributes:
        Inherits all attributes from JiraContentService including:
        - cache_config: Cache configuration
        - jira_client: Jira API client connection
        - llm_service: LLM service for analysis
        - prompt_service: Prompt template service
    
    Example:
        >>> from qm_app.services.jira_service.ready_for_test_service import ReadyForTestService
        >>> service = ReadyForTestService()
        >>> result = await service.search_ready_defects_async()
    """
    
    def __init__(self, cache_key_prefix: str = "ready_for_test:v1", 
                 config_file: str = "ready_for_test_config.yaml",
                 cache_config=None, llm_service=None, prompt_service=None):
        """
        Initialize ReadyForTestService.
        
        Args:
            cache_key_prefix: Cache key prefix for service-specific caching
            config_file: Configuration file name in config/ directory
            cache_config: Optional cache configuration (inherits from parent if None)
            llm_service: Optional LLMService instance (created if None)
            prompt_service: Optional PromptTemplateService instance (created if None)
        """
        super().__init__(
            cache_key_prefix=cache_key_prefix,
            cache_config=cache_config,
            llm_service=llm_service,
            prompt_service=prompt_service
        )
        
        # Load service-specific configuration
        from qm_app.services.configuration_service.configuration_service import ConfigurationService
        config_service = ConfigurationService()
        self.config = config_service.get_config(config_file)
        
        # Note: User and assignee management methods (search_user, get_assignee_history,
        # get_previous_assignee_identifier, reassign_issue) are inherited from JiraBaseService
        # through the inheritance chain: ReadyForTestService → JiraContentService → JiraService → JiraBaseService
```

---

## Core Service Methods

> **Note**: Methods 1 (Search User by Email) and 6 (Assignee History Management) should be implemented in `qm_app/services/jira_service/jira_base_service.py` as they are shared functionality across all Jira services. They are documented here for reference since `ReadyForTestService` inherits them through the chain: `ReadyForTestService → JiraContentService → JiraService → JiraBaseService`.

### 1. Search User (Implement in jira_base_service.py)

```python
def search_user(self, query: str) -> Optional[JiraUser]:
    """
    Search for a Jira user by email address or username.
    
    **Implementation Location**: qm_app/services/jira_service/jira_base_service.py
    
    This method is inherited from JiraBaseService through the inheritance chain:
    ReadyForTestService → JiraContentService → JiraService → JiraBaseService
    
    Returns a JiraUser object compatible with both Jira Cloud and Server/DC.
    The query parameter can be an email address or username and will be used as the search query.
    
    Args:
        query: Email address or username to search for (required)
    
    Returns:
        Optional[JiraUser]: JiraUser object with the following attributes:
            - account_id: str (Cloud only)
            - username: str (Server/DC only)
            - display_name: str
            - email_address: str
            - identifier_for_jql: str (property - returns accountId or username)
        Returns None if no user is found.
    
    Example:
        >>> service = ReadyForTestService()
        >>> # Search by email
        >>> user = service.search_user("john.doe@microstrategy.com")
        >>> if user:
        ...     print(f"Found user: {user.display_name} ({user.identifier_for_jql})")
        ...     # Use identifier_for_jql in JQL query
        ...     jql = f"assignee = {user.identifier_for_jql}")
        >>> # Search by username
        >>> user = service.search_user("jdoe")
        >>> if user:
        ...     print(f"Found user: {user.display_name} ({user.identifier_for_jql})")
        
        >>> # Access specific fields
        >>> if user:
        ...     print(f"Account ID: {user.account_id}")  # Cloud
        ...     print(f"Username: {user.username}")      # Server/DC
        ...     print(f"Email: {user.email_address}")
    
    Note:
        - Jira Cloud uses account_id for JQL queries
        - Jira Server/DC uses username for JQL queries
        - Use user.identifier_for_jql property to get the correct identifier
        - The search is case-insensitive and matches partial email addresses or usernames
        - If query looks like an email (contains @), prefers exact email match
        - Otherwise, matches by username or display name
        - Returns None if query is empty or no user is found
    """
    pass
```

### 2. Search Ready Defects

```python
async def search_ready_defects_async(
    self,
    assignee: Optional[str] = None,
    ready_state: str = 'Yes',
    custom_jql: Optional[str] = None,
    use_cache: bool = True
) -> DefectSearchResult:
    """
    Search for defects marked as ready for test.
    
    Uses configurable JQL to find defects. Results are cached for 5 minutes.
    
    Args:
        assignee: Assignee identifier for filtering (accountId for Cloud, username for Server/DC)
                  Pass None or 'currentUser()' for current user
        ready_state: Ready State value ('Yes' or 'No', default: 'Yes')
        custom_jql: Custom JQL query (overrides base JQL)
        use_cache: Whether to use cached results
    
    Returns:
        DefectSearchResult with list of ready defects
        
    Example:
        >>> service = ReadyForTestService()
        >>> # Search for current user's ready defects
        >>> result = await service.search_ready_defects_async(assignee='currentUser()')
        >>> print(f"Found {result.total_count} ready defects")
        >>> 
        >>> # Search for specific user's defects with Ready State = No
        >>> result = await service.search_ready_defects_async(
        ...     assignee='user-account-id',
        ...     ready_state='No'
        ... )
        >>> for defect in result.defects:
        ...     print(f"{defect.issue_key}: {defect.summary}")
    """
    pass  # Implementation details below
```

**Implementation Strategy**:
1. Build JQL query from config or use custom_jql
2. Add assignee filter if provided
3. Add ready_state filter (default: 'Yes')
4. Generate cache key from JQL query
5. Check cache if use_cache=True (TTL: 5 minutes)
6. If cache miss, execute JQL search using `self.search_issues()` (inherited from JiraService)
7. Parse results into `ReadyForTestDefect` objects
8. Extract ready state from custom field
9. Cache results with configured TTL
10. Return `DefectSearchResult`

---

### 3. Analyze Defect

```python
async def analyze_defect_async(
    self,
    issue_key: str,
    use_cache: bool = True
) -> DefectAnalysis:
    """
    Analyze a single defect using LLM.
    
    Performs comprehensive analysis including:
    - Fix summary from Jira description and comments
    - Influence analysis from GitHub PRs
    - Test suggestions based on all context
    
    Results are cached for 1 hour.
    
    Args:
        issue_key: Jira issue key
        use_cache: Whether to use cached analysis
    
    Returns:
        DefectAnalysis with LLM-generated analysis
        
    Example:
        >>> service = ReadyForTestService()
        >>> analysis = await service.analyze_defect_async("BCVE-5106")
        >>> print(f"Fix: {analysis.fix_summary}")
        >>> print(f"Test Suggestions: {analysis.test_suggestions}")
    """
    pass  # Implementation details below
```

**Implementation Strategy**:
1. Use inherited `self.summarize_jira_content_async()` method from `JiraContentService`
   - This method already handles:
     - Extracting Jira content (description, comments)
     - Extracting and summarizing GitHub PRs
     - Calling LLM with the configured prompt template
     - Caching results
2. Pass `prompt_name='ready_for_test_analysis'` to use the Ready for Test specific prompt
3. Parse the LLM response into `DefectAnalysis` object
4. Return `DefectAnalysis`

**Note**: The `summarize_jira_content_async` method from `JiraContentService` provides all the functionality needed:
- Content extraction
- PR summarization via `GitHubPRSummarizationService`
- LLM analysis with custom prompts
- Caching with configurable TTL

**Example Usage**:
```python
async def analyze_defect_async(self, issue_key: str, use_cache: bool = True) -> DefectAnalysis:
    # Use inherited method with custom prompt
    summary_result = await self.summarize_jira_content_async(
        issue_key=issue_key,
        prompt_name='ready_for_test_analysis',
        use_cache=use_cache
    )
    
    # Parse LLM response into DefectAnalysis
    analysis = self._parse_analysis_response(
        issue_key=issue_key,
        summary_result=summary_result
    )
    
    return analysis
```

---

### 4. Batch Analyze Defects

```python
async def analyze_defects_batch_async(
    self,
    issue_keys: List[str],
    progress_callback: Optional[ProgressCallback] = None,
    concurrency_limit: int = 3,
    use_cache: bool = True
) -> List[DefectAnalysis]:
    """
    Analyze multiple defects in parallel.
    
    Args:
        issue_keys: List of Jira issue keys
        progress_callback: Optional async callback(processed, total, issue_key)
        concurrency_limit: Maximum concurrent LLM calls (default: 3)
        use_cache: Whether to use cached analysis
    
    Returns:
        List of DefectAnalysis objects
        
    Example:
        >>> async def on_progress(processed, total, key):
        ...     print(f"Progress: {processed}/{total} - {key}")
        >>> 
        >>> service = ReadyForTestService()
        >>> analyses = await service.analyze_defects_batch_async(
        ...     issue_keys=["BCVE-5106", "BCVE-5107"],
        ...     progress_callback=on_progress
        ... )
    """
    pass  # Implementation details below
```

**Implementation Strategy**:
1. Use inherited `self.summarize_jira_content_batch_async()` method from `JiraContentService`
   - This method already handles:
     - Parallel processing with concurrency control
     - Progress callbacks
     - Batch content extraction and PR summarization
     - LLM analysis with custom prompts
     - Caching for each issue
2. Pass `prompt_name='ready_for_test_analysis'` to use the Ready for Test specific prompt
3. Parse each LLM response into `DefectAnalysis` objects
4. Return list of `DefectAnalysis` objects

**Note**: The `summarize_jira_content_batch_async` method provides optimized batch processing with:
- Concurrency control via semaphore
- Progress tracking and callbacks
- Automatic error handling per issue
- Efficient caching

**Example Usage**:
```python
async def analyze_defects_batch_async(
    self,
    issue_keys: List[str],
    progress_callback: Optional[ProgressCallback] = None,
    concurrency_limit: int = 3,
    use_cache: bool = True
) -> List[DefectAnalysis]:
    # Use inherited batch method with custom prompt
    summary_results = await self.summarize_jira_content_batch_async(
        issue_keys=issue_keys,
        prompt_name='ready_for_test_analysis',
        progress_callback=progress_callback,
        concurrency_limit=concurrency_limit,
        use_cache=use_cache
    )
    
    # Parse each result into DefectAnalysis
    analyses = [
        self._parse_analysis_response(issue_key, result)
        for issue_key, result in zip(issue_keys, summary_results)
    ]
    
    return analyses
```

---

### 5. Mark Defect as Done (Implement in jira_update_service.py)

```python
async def mark_defect_done_async(
    self,
    issue_key: str,
    test_summary: str,
    test_results: str,
    resolution_name: Optional[str] = "Done"
) -> DefectUpdateResult:
    """
    Mark a defect as Done and add completion comment.
    
    **Implementation Location**: qm_app/services/jira_service/jira_update_service.py
    
    This method should be implemented in JiraUpdateService and inherited through:
    ReadyForTestService → JiraContentService → JiraService → JiraUpdateService
    
    Performs the following operations:
    1. Add comment with test summary and results
    2. Find transition ID for "Resolve" transition using find_transitionid_by_name()
    3. Transition issue using workflow transition with resolution field set to "Done"
    
    Args:
        issue_key: Jira issue key
        test_summary: Summary of testing performed
        test_results: Detailed test results
        resolution_name: Resolution name to set (default: "Done")
    
    Returns:
        DefectUpdateResult with operation status
        
    Example:
        >>> service = ReadyForTestService()
        >>> result = await service.mark_defect_done_async(
        ...     issue_key="BCVE-5106",
        ...     test_summary="Verified fix in staging environment",
        ...     test_results="All test cases passed",
        ...     resolution_name="Done"
        ... )
        >>> if result.success:
        ...     print(f"Defect {result.issue_key} marked as Done")
    """
    pass  # Implementation details below
```

**Implementation Strategy**:
1. Format comment using template from config
2. Add comment using `self.add_comment_async(issue_key, comment_text)`
3. Get Jira client: `jira_client = self.get_jira_service()`
4. Find transition ID for "Resolve" transition using `self.find_transitionid_by_name(issue_key, "Resolve")`
   - This method is inherited from JiraBaseService
   - Returns transition ID if found, None otherwise
5. Transition issue using `self.transition_issue(issue_key, transition=transition_id, fields={"resolution": {"name": resolution_name}})`
   - This method is inherited from JiraBaseService
   - Uses proper workflow transition instead of direct field update
   - More reliable as it follows Jira workflow rules
6. Track success/failure of each operation
7. Return `DefectUpdateResult` with operation status
8. Handle errors gracefully (partial success allowed - comment may succeed even if transition fails)

**Implementation Example**:
```python
async def mark_defect_done_async(
    self,
    issue_key: str,
    test_summary: str,
    test_results: str,
    resolution_name: Optional[str] = "Done"
) -> DefectUpdateResult:
    try:
        # Format comment
        comment_text = self.config['mark_done_comment_template'].format(
            test_summary=test_summary,
            test_results=test_results
        )
        
        # Add comment
        await self.add_comment_async(issue_key, comment_text)
        comment_added = True
        
        # Get Jira client
        jira_client = self.get_jira_service()
        
        # Find transition ID for "Resolve" transition
        transition_id = self.find_transitionid_by_name(issue_key, "Resolve")
        
        if not transition_id:
            error_msg = f"Transition 'Resolve' not found for issue {issue_key}"
            return DefectUpdateResult(
                issue_key=issue_key,
                operation='mark_done',
                success=False,
                comment_added=comment_added,
                error_message=error_msg
            )
        
        # Transition issue with resolution field
        status_updated = self.transition_issue(
            issue_key=issue_key,
            transition=transition_id,
            fields={"resolution": {"name": resolution_name}}
        )
        
        if not status_updated:
            error_msg = f"Failed to transition issue {issue_key} to Resolve"
            return DefectUpdateResult(
                issue_key=issue_key,
                operation='mark_done',
                success=False,
                comment_added=comment_added,
                error_message=error_msg
            )
        
        return DefectUpdateResult(
            issue_key=issue_key,
            operation='mark_done',
            success=True,
            status_updated=status_updated,
            comment_added=comment_added
        )
    except Exception as e:
        return DefectUpdateResult(
            issue_key=issue_key,
            operation='mark_done',
            success=False,
            error_message=str(e)
        )
```

---

### 6. Assignee History Management (Implement in jira_base_service.py)

```python
def get_assignee_history(self, issue_key: str) -> List[dict]:
    """
    Read the changelog of an issue and return assignee history (chronological order).
    
    **Implementation Location**: qm_app/services/jira_service/jira_base_service.py
    
    This method is inherited from JiraBaseService through the inheritance chain:
    ReadyForTestService → JiraContentService → JiraService → JiraBaseService
    
    Args:
        issue_key: Jira issue key
    
    Returns:
        List of assignee change entries, sorted from earliest to latest:
        {
            "from": str or None,  # accountId (Cloud) or username (Server/DC)
            "to": str or None,    # accountId (Cloud) or username (Server/DC)
            "when": datetime      # Timestamp of the change
        }
    
    Example:
        >>> service = ReadyForTestService()
        >>> history = service.get_assignee_history("BCVE-5106")
        >>> for entry in history:
        ...     print(f"{entry['when']}: {entry['from']} -> {entry['to']}")
    """
    pass


def get_previous_assignee_identifier(self, issue_key: str) -> Optional[JiraUser]:
    """
    Get the previous assignee as a JiraUser object for an issue.
    
    **Implementation Location**: qm_app/services/jira_service/jira_base_service.py
    
    This method is inherited from JiraBaseService through the inheritance chain:
    ReadyForTestService → JiraContentService → JiraService → JiraBaseService
    
    Logic:
    1. Get the last assignee change from history
    2. Get the 'from' field of the last change
    3. If 'from' is None (e.g., first assignment from unassigned), look backwards
       for the first non-None 'from' value
    4. If a valid 'from' value is found, search for the user using search_user()
    5. Return the JiraUser object if found, None otherwise
    
    Args:
        issue_key: Jira issue key
    
    Returns:
        Optional[JiraUser]: Previous assignee as JiraUser object with the following attributes:
            - account_id: str (Cloud only)
            - username: str (Server/DC only)
            - display_name: str
            - email_address: str
            - identifier_for_jql: str (property - returns accountId or username)
        Returns None if no previous assignee exists or user cannot be found
    
    Example:
        >>> service = ReadyForTestService()
        >>> prev_assignee = service.get_previous_assignee_identifier("BCVE-5106")
        >>> if prev_assignee:
        ...     print(f"Previous assignee: {prev_assignee.display_name}")
        ...     print(f"Identifier for JQL: {prev_assignee.identifier_for_jql}")
        ...     # Use identifier_for_jql for reassignment
        ...     service.reassign_issue("BCVE-5106", prev_assignee.identifier_for_jql)
    
    Note:
        - Jira Cloud uses account_id for JQL queries
        - Jira Server/DC uses username for JQL queries
        - Use user.identifier_for_jql property to get the correct identifier for JQL
        - Enhanced logic handles cases where the last change has from=None
        - The 'from' value (accountId or username) is used to search for the user
    """
    pass


def reassign_issue(self, issue_key: str, assignee_identifier: str) -> bool:
    """
    Reassign an issue to a specific user.
    
    **Implementation Location**: qm_app/services/jira_service/jira_base_service.py
    
    This method is inherited from JiraBaseService through the inheritance chain:
    ReadyForTestService → JiraContentService → JiraService → JiraBaseService
    
    Args:
        issue_key: Jira issue key
        assignee_identifier: User identifier (accountId for Cloud, username for Server/DC)
    
    Returns:
        True if successful, False otherwise
    
    Example:
        >>> service = ReadyForTestService()
        >>> success = service.reassign_issue("BCVE-5106", "user-account-id")
        >>> if success:
        ...     print("Issue reassigned successfully")
    
    Note:
        - python-jira's assign_issue handles Cloud/Server differences automatically
        - Cloud: assignee_identifier should be accountId
        - Server/DC: assignee_identifier should be username
    """
    pass
```

### 7. Reopen Defect (Implement in jira_update_service.py)

```python
async def reopen_defect_async(
    self,
    issue_key: str,
    reason: str,
    next_steps: str,
    reassign_to_previous: bool = True
) -> DefectUpdateResult:
    """
    Reopen a defect by setting Ready State to No and reassigning to previous assignee.
    
    **Implementation Location**: qm_app/services/jira_service/jira_update_service.py
    
    This method should be implemented in JiraUpdateService and inherited through:
    ReadyForTestService → JiraContentService → JiraService → JiraUpdateService
    
    Performs the following operations:
    1. Add comment with reason and next steps
    2. Set Ready State to No
    3. Reassign to previous assignee (from assignee history) if requested
    
    Uses enhanced assignee history logic that handles cases where the last
    assignee change has from=None (e.g., first assignment from unassigned state).
    
    Args:
        issue_key: Jira issue key
        reason: Reason for reopening
        next_steps: Next steps for resolution
        reassign_to_previous: Whether to reassign to previous assignee (default: True)
    
    Returns:
        DefectUpdateResult with operation status
        
    Example:
        >>> service = ReadyForTestService()
        >>> result = await service.reopen_defect_async(
        ...     issue_key="BCVE-5106",
        ...     reason="Issue still reproduces in staging",
        ...     next_steps="Investigate root cause further"
        ... )
        >>> if result.assignee_updated:
        ...     print(f"Reassigned to previous assignee")
    """
    pass  # Implementation details below
```

**Implementation Strategy**:
1. Get previous assignee using `self.get_previous_assignee_identifier(issue_key)`
   - This returns a JiraUser object (or None if not found)
   - Uses enhanced logic to handle None values in assignee history
   - If last change has from=None, looks backwards for first valid assignee
   - Searches for the user using `search_user()` with the identifier
2. Format comment using template from config
3. Add comment using `await self.add_comment_async(issue_key, comment_text)`
4. Update Ready State custom field to "No":
   - Get issue object: `issue = self.jira_client.issue(issue_key)`
   - Get custom field ID from config (e.g., `customfield_10091`)
   - Update field: `issue.update(fields={custom_field_id: {"value": "No"}})`
5. If reassign_to_previous=True and previous assignee found:
   - Use `prev_assignee.identifier_for_jql` to get the correct identifier
   - Reassign using `self.reassign_issue(issue_key, prev_assignee.identifier_for_jql)` (from JiraBaseService)
6. Track success/failure of each operation
7. Return `DefectUpdateResult` with operation status

**Implementation Example**:
```python
async def reopen_defect_async(
    self,
    issue_key: str,
    reason: str,
    next_steps: str,
    reassign_to_previous: bool = True
) -> DefectUpdateResult:
    try:
        # Format comment
        comment_text = self.config['reopen_comment_template'].format(
            reason=reason,
            next_steps=next_steps
        )
        
        # Add comment
        await self.add_comment_async(issue_key, comment_text)
        comment_added = True
        
        # Update Ready State custom field to "No"
        issue = self.jira_client.issue(issue_key)
        ready_state_field = self.config['ready_state_field']  # e.g., "customfield_10091"
        issue.update(fields={ready_state_field: {"value": "No"}})
        ready_state_updated = True
        
        # Reassign to previous assignee if requested
        assignee_updated = False
        if reassign_to_previous:
            prev_assignee = self.get_previous_assignee_identifier(issue_key)
            if prev_assignee:
                # Use identifier_for_jql property to get the correct identifier for reassignment
                assignee_identifier = prev_assignee.identifier_for_jql
                self.reassign_issue(issue_key, assignee_identifier)
                assignee_updated = True
        
        return DefectUpdateResult(
            issue_key=issue_key,
            operation='reopen',
            success=True,
            comment_added=comment_added,
            ready_state_updated=ready_state_updated,
            assignee_updated=assignee_updated
        )
    except Exception as e:
        return DefectUpdateResult(
            issue_key=issue_key,
            operation='reopen',
            success=False,
            error_message=str(e)
        )
```

---

### 8. Batch Update Defects

```python
async def mark_defects_done_batch_async(
    self,
    updates: List[dict],  # [{"issue_key": str, "test_summary": str, "test_results": str}]
    progress_callback: Optional[ProgressCallback] = None,
    concurrency_limit: int = 5
) -> BatchDefectUpdateResult:
    """
    Mark multiple defects as Done in parallel.
    
    Args:
        updates: List of update dictionaries with issue_key, test_summary, test_results
        progress_callback: Optional async callback(processed, total, issue_key)
        concurrency_limit: Maximum concurrent operations (default: 5)
    
    Returns:
        BatchDefectUpdateResult with all update results
    """
    pass  # Implementation details below


async def reopen_defects_batch_async(
    self,
    updates: List[dict],  # [{"issue_key": str, "reason": str, "next_steps": str}]
    progress_callback: Optional[ProgressCallback] = None,
    concurrency_limit: int = 5
) -> BatchDefectUpdateResult:
    """
    Reopen multiple defects in parallel.
    
    Args:
        updates: List of update dictionaries with issue_key, reason, next_steps
        progress_callback: Optional async callback(processed, total, issue_key)
        concurrency_limit: Maximum concurrent operations (default: 5)
    
    Returns:
        BatchDefectUpdateResult with all update results
    """
    pass  # Implementation details below
```

---

## Prompt Templates

### Location
`qm_app/services/prompt_templates/prompt_template_files/ready_for_test_analysis.yaml`

### Template Definition

```yaml
content:
  - name: ready-for-test-analysis
    content: |
      You are a QA engineer analyzing a defect that has been marked as ready for test.
      Your task is to analyze the fix, understand its influences, and provide comprehensive test suggestions.
      
      **Defect Information:**
      - Issue Key: {issue_key}
      - Summary: {summary}
      
      **Description:**
      {description}
      
      **Comments ({comment_count} total):**
      {comments}
      
      **GitHub PR Summaries ({pr_count} total):**
      {pr_summaries}
      
      Analyze this defect and provide:
      1. **Fix Summary**: Concise summary of what was fixed (2-3 sentences)
      2. **Fix Details**: Key technical details of the fix (bullet points)
      3. **Influence Summary**: Summary of areas/features impacted by this fix
      4. **Influenced Areas**: Specific areas that might be affected (bullet points)
      5. **Test Suggestions**: Comprehensive test cases to verify the fix (bullet points)
      6. **Test Focus Areas**: Critical areas to focus testing on (bullet points)
      
      Respond ONLY with valid JSON in this exact format:
      {{
        "fix_summary": "<concise 2-3 sentence summary of the fix>",
        "fix_details": ["<technical detail 1>", "<technical detail 2>", "<technical detail 3>"],
        "influence_summary": "<summary of impacted areas>",
        "influenced_areas": ["<area 1>", "<area 2>", "<area 3>"],
        "test_suggestions": [
          "<test case 1>",
          "<test case 2>",
          "<test case 3>",
          "<test case 4>",
          "<test case 5>"
        ],
        "test_focus_areas": ["<focus area 1>", "<focus area 2>", "<focus area 3>"]
      }}

  - name: ready-for-test-brief-analysis
    content: |
      You are a QA engineer. Provide brief test suggestions for this defect.
      
      **Issue:** {issue_key}
      **Summary:** {summary}
      
      **Description:**
      {description}
      
      Respond ONLY with valid JSON in this exact format:
      {{
        "fix_summary": "<brief 1-2 sentence summary>",
        "test_suggestions": ["<test 1>", "<test 2>", "<test 3>"]
      }}
```

---

## API Endpoints

### Location
`qm_app/urls/jira_api_urls.py` (add new endpoints)

### Endpoint Definitions

```python
# GET /api/jira/users/search
async def search_user_view(request):
    """
    Search for a Jira user by email address or username.
    
    Query Parameters:
        - email: Email address to search for (required)
    
    Returns:
        JSON response with JiraUser object serialized as:
        {
            "accountId": "...",      # Cloud only (null for Server/DC)
            "username": "...",       # Server/DC only (null for Cloud)
            "displayName": "...",
            "emailAddress": "...",
            "identifierForJql": "..." # accountId (Cloud) or username (Server/DC)
        }
        Returns null if no user is found.
    
    Example Request:
        GET /api/jira/users/search?query=john.doe@microstrategy.com
        GET /api/jira/users/search?query=jdoe
    
    Example Response:
        {
            "accountId": "5b10a2844c20165700ede21g",
            "username": null,
            "displayName": "John Doe",
            "emailAddress": "john.doe@microstrategy.com",
            "identifierForJql": "5b10a2844c20165700ede21g"
        }
    
    Error Response (missing query):
        {
            "error": "query parameter is required"
        }
    """
    pass


# GET /api/jira/ready-for-test/search
async def search_ready_defects_view(request):
    """
    Search for ready-for-test defects.
    
    Query Parameters:
        - assignee: Assignee display name (e.g., "Shuang Wang")
                    Obtained from team owner dropdown → user search API
                    Use 'currentUser()' for current user (default: currentUser())
        - ready_state: Ready State value ('Yes' or 'No', default: 'Yes')
        - use_cache: Whether to use cached results (default: true)
    
    Returns:
        JSON response with DefectSearchResult
        
    Workflow:
        1. UI calls GET /api/jira/customer-defects/owners to get team owners
        2. User selects owner from dropdown (default: first owner)
        3. UI calls GET /api/jira/users/search?query={owner.name} to get user metadata
        4. UI calls this endpoint with assignee={user.displayName} and ready_state
    """
    pass


# GET /api/jira/defect-details
async def get_defect_details_view(request):
    """
    Get detailed information for multiple defects.
    
    Query Parameters:
        - issue_keys: Comma-separated list of issue keys (required)
        - use_cache: Whether to use cached results (default: true)
    
    Returns:
        JSON response with array of defect details:
        {
            "success": true,
            "total": 2,
            "defects": [
                {
                    "issue_key": "BCDA-6788",
                    "summary": "Issue summary",
                    "priority": "High",
                    "status": "Ready for Test",
                    "assignee": "Shuang Wang",
                    "project": "BCDA",
                    "description": "...",
                    "url": "https://jira.example.com/browse/BCDA-6788"
                }
            ]
        }
    
    Implementation:
        Uses batch_get_data_async() from JiraService to efficiently retrieve
        multiple issue details in parallel.
    
    Example Request:
        GET /api/jira/defect-details?issue_keys=BCDA-6788,BCED-1018&use_cache=true
    """
    pass


# POST /api/jira/ready-for-test/analyze
async def analyze_defect_view(request):
    """
    Analyze a single defect.
    
    Request Body:
        {
            "issue_key": "BCDA-6788",
            "use_cache": false
        }
    
    Returns:
        JSON response with DefectAnalysis containing test suggestions
        and analysis details that can be edited by the user.
        
    Example Response:
        {
            "success": true,
            "issue_key": "BCDA-6788",
            "summary": "Issue summary",
            "fix_summary": "Brief summary of the fix",
            "test_suggestions": "Detailed test suggestions text...",
            "pr_count": 2,
            "success": true
        }
    """
    pass


# POST /api/jira/ready-for-test/analyze-batch
async def analyze_defects_batch_view(request):
    """
    Analyze multiple defects in parallel.
    
    Request Body:
        {
            "issue_keys": ["BCVE-5106", "BCVE-5107"],
            "use_cache": true
        }
    
    Returns:
        JSON response with list of DefectAnalysis
    """
    pass


# POST /api/jira/ready-for-test/mark-done
async def mark_defect_done_view(request):
    """
    Mark a defect as Done.
    
    Request Body:
        {
            "issue_key": "BCED-1018",
            "test_summary": "Automated test execution",
            "test_results": "All tests passed"
        }
    
    Returns:
        JSON response with DefectUpdateResult
        
    Note:
        - test_summary comes from the edited analysis text in the modal
        - test_results can be the same as test_summary or additional details
        - The edited text from the modal textarea should be passed as test_summary
    """
    pass


# POST /api/jira/ready-for-test/reopen
async def reopen_defect_view(request):
    """
    Reopen a defect.
    
    Request Body:
        {
            "issue_key": "BCED-1018",
            "reason": "Test revealed additional issues",
            "next_steps": "Please review and fix",
            "reassign_to_previous": true
        }
    
    Returns:
        JSON response with DefectUpdateResult
        
    Note:
        - reason and next_steps come from the edited analysis text in the modal
        - The edited text from the modal textarea should be split or used as both reason and next_steps
        - Uses get_previous_assignee_identifier() to find previous assignee (returns JiraUser object)
        - Uses prev_assignee.identifier_for_jql to get the correct identifier for reassignment
        - Enhanced logic handles cases where last assignee change has from=None
        - If no previous assignee found or user cannot be found, defect remains with current assignee
    """
    pass
```

---

## Frontend UI Design

### Location
`templates/jira/ready_for_test.html`

### UI Components

#### 1. Tab Integration
Add new tab under Jira section in `templates/jira/jira_home.html`:

```html
<ul class="nav nav-tabs" role="tablist">
  <li class="nav-item">
    <a class="nav-link" href="#customer-defects">Customer Defects</a>
  </li>
  <li class="nav-item">
    <a class="nav-link" href="#ready-for-test">Ready for Test</a>
  </li>
  <li class="nav-item">
    <a class="nav-link" href="#link-defects">Link Defects</a>
  </li>
</ul>

<div class="tab-content">
  <div class="tab-pane" id="ready-for-test">
    {% include 'jira/ready_for_test.html' %}
  </div>
</div>
```

#### 2. Main Template Structure

```html
<!-- templates/jira/ready_for_test.html -->
{% load webpack_assets %}

<div class="ready-for-test-container">
  <!-- Header Section -->
  <div class="header-section">
    <h2>Ready for Test Defects</h2>
    <div class="actions">
      <button id="refreshDefectsBtn" class="btn btn-primary">
        <i class="bi bi-arrow-clockwise"></i> Refresh
      </button>
      <button id="analyzeAllBtn" class="btn btn-secondary">
        <i class="bi bi-cpu"></i> Analyze All
      </button>
    </div>
  </div>

  <!-- Filters Section -->
  <div class="filters-section">
    <div class="row">
      <!-- Team Owner Dropdown -->
      <div class="col-md-3">
        <label for="teamOwnerSelect">Team Owner</label>
        <select id="teamOwnerSelect" class="form-select">
          <!-- Populated by JavaScript from /api/jira/customer-defects/owners -->
          <!-- Default: first owner in list -->
        </select>
        <small class="form-text text-muted">
          Select team owner to filter defects by assignee
        </small>
      </div>
      
      <!-- Ready State Dropdown -->
      <div class="col-md-3">
        <label for="readyStateFilter">Ready State</label>
        <select id="readyStateFilter" class="form-select">
          <option value="Yes" selected>Yes (Ready for Test)</option>
          <option value="No">No (Not Ready)</option>
        </select>
      </div>
      
      <!-- Use Cache Toggle -->
      <div class="col-md-3">
        <label for="useCacheToggle">Use Cache</label>
        <div class="form-check form-switch">
          <input class="form-check-input" type="checkbox" id="useCacheToggle" checked>
          <label class="form-check-label" for="useCacheToggle">
            Cache enabled (faster, may show stale data)
          </label>
        </div>
        <small class="form-text text-muted">
          Toggle to control caching for all API calls
        </small>
      </div>
      
      <!-- Search Button -->
      <div class="col-md-3 d-flex align-items-end">
        <button id="searchDefectsBtn" class="btn btn-primary w-100">
          <i class="bi bi-search"></i> Search
        </button>
      </div>
    </div>
  </div>

  <!-- Defects Table -->
  <div class="table-responsive">
    <table id="defectsTable" class="table table-striped table-hover">
      <thead>
        <tr>
          <th>Issue Key</th>
          <th>Summary</th>
          <th>Priority</th>
          <th>Status</th>
          <th>Assignee</th>
          <th>Actions</th>
        </tr>
      </thead>
      <tbody id="defectsTableBody">
        <!-- Populated by JavaScript -->
      </tbody>
    </table>
  </div>
</div>

<!-- Analysis Modal -->
<div class="modal fade" id="analysisModal" tabindex="-1">
  <div class="modal-dialog modal-xl">
    <div class="modal-content">
      <div class="modal-header">
        <h5 class="modal-title">Defect Analysis</h5>
        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
      </div>
      <div class="modal-body">
        <!-- Issue Information -->
        <div class="issue-info mb-4">
          <div class="row">
            <div class="col-md-6">
              <h6>Issue Key:</h6>
              <p><a id="modalIssueKeyLink" href="#" target="_blank"><span id="modalIssueKey"></span></a></p>
            </div>
            <div class="col-md-6">
              <h6>Assignee:</h6>
              <p id="modalAssignee"></p>
            </div>
          </div>
          <div class="row">
            <div class="col-md-12">
              <h6>Summary:</h6>
              <p id="modalIssueSummary"></p>
            </div>
          </div>
          <div class="row">
            <div class="col-md-4">
              <h6>Status:</h6>
              <p id="modalStatus"></p>
            </div>
            <div class="col-md-4">
              <h6>Priority:</h6>
              <p id="modalPriority"></p>
            </div>
            <div class="col-md-4">
              <h6>Project:</h6>
              <p id="modalProject"></p>
            </div>
          </div>
        </div>

        <!-- Analysis Section (Editable) -->
        <div class="analysis-section mb-4">
          <h6>Test Analysis & Suggestions</h6>
          <div class="form-group">
            <label for="analysisEditor">Edit Analysis:</label>
            <textarea id="analysisEditor" class="form-control" rows="15"></textarea>
            <small class="form-text text-muted">
              Edit the analysis text as needed. This will be used when marking as Done or Reopening.
            </small>
          </div>
        </div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">
          Cancel
        </button>
        <button type="button" id="reopenBtn" class="btn btn-warning">
          <i class="bi bi-arrow-counterclockwise"></i> Reopen
        </button>
        <button type="button" id="markDoneBtn" class="btn btn-success">
          <i class="bi bi-check-circle"></i> Done
        </button>
      </div>
    </div>
  </div>
</div>

{% webpack_js 'jira/ready-for-test' %}
{% webpack_css 'jira/ready-for-test' %}
```

### JavaScript Module Structure

```
static/jira/js/
├── config.js                          # Configuration
├── services/
│   ├── ready-for-test-api.js         # API service
│   └── polling-service.js            # Background polling
├── components/
│   ├── defects-table.js              # Table component
│   ├── analysis-modal.js             # Modal component
│   └── image-uploader.js             # Image upload component
├── utils/
│   └── helpers.js                    # Helper functions
└── main.js                           # Entry point
```

#### Key JavaScript Features

```javascript
// services/ready-for-test-api.js
export class ReadyForTestApi {
  async getTeamOwners() {
    // Call team owners API
    return apiClient.get('/api/jira/customer-defects/owners', { active_only: true });
  }

  async searchUser(query) {
    if (!query) {
      throw new Error('Query (email or username) is required');
    }
    return apiClient.get('/api/jira/users/search', { query });
  }

  async searchDefects(assignee, readyState = 'Yes', useCache = true) {
    return apiClient.get('/api/jira/ready-for-test/search', { 
      assignee,
      ready_state: readyState,
      use_cache: useCache
    });
  }

  async getDefectDetails(issueKeys, useCache = true) {
    return apiClient.get('/api/jira/defect-details', {
      issue_keys: issueKeys.join(','),
      use_cache: useCache
    });
  }

  async analyzeDefect(issueKey, useCache = true) {
    return apiClient.post('/api/jira/ready-for-test/analyze', { 
      issue_key: issueKey,
      use_cache: useCache
    });
  }

  async markDone(issueKey, testSummary, testResults = null) {
    return apiClient.post('/api/jira/ready-for-test/mark-done', {
      issue_key: issueKey,
      test_summary: testSummary,
      test_results: testResults || testSummary
    });
  }

  async reopen(issueKey, reason, nextSteps, reassignToPrevious = true) {
    return apiClient.post('/api/jira/ready-for-test/reopen', {
      issue_key: issueKey,
      reason: reason,
      next_steps: nextSteps,
      reassign_to_previous: reassignToPrevious
    });
  }
}

// Main workflow implementation
document.addEventListener('DOMContentLoaded', async () => {
  const api = new ReadyForTestApi();
  const teamOwnerSelect = document.getElementById('teamOwnerSelect');
  const readyStateFilter = document.getElementById('readyStateFilter');
  const useCacheToggle = document.getElementById('useCacheToggle');
  const searchBtn = document.getElementById('searchDefectsBtn');
  
  // 1. Load team owners on page load
  async function loadTeamOwners() {
    try {
      const response = await api.getTeamOwners();
      const owners = response.owners;
      
      // Populate dropdown
      teamOwnerSelect.innerHTML = '';
      owners.forEach((owner, index) => {
        const option = document.createElement('option');
        option.value = owner.name;
        option.textContent = owner.name;
        option.dataset.email = owner.email;
        if (index === 0) option.selected = true; // Default to first owner
        teamOwnerSelect.appendChild(option);
      });
      
      // Trigger initial search with first owner
      if (owners.length > 0) {
        await performSearch();
      }
    } catch (error) {
      console.error('Error loading team owners:', error);
      alert('Failed to load team owners');
    }
  }
  
  // 2. Search defects based on selected owner and ready state
  async function performSearch() {
    const selectedOwnerName = teamOwnerSelect.value;
    const readyState = readyStateFilter.value;
    const useCache = useCacheToggle.checked;
    
    if (!selectedOwnerName) {
      alert('Please select a team owner');
      return;
    }
    
    try {
      // Step 1: Search for user by owner name
      const user = await api.searchUser(selectedOwnerName);
      if (!user || !user.displayName) {
        alert(`User not found for: ${selectedOwnerName}`);
        return;
      }
      
      // Step 2: Search defects using display name
      const result = await api.searchDefects(user.displayName, readyState, useCache);
      
      // Step 3: Render results in table
      renderDefectsTable(result.defects);
      
    } catch (error) {
      console.error('Error searching defects:', error);
      alert(`Error: ${error.message}`);
    }
  }
  
  // 3. Render defects table
  function renderDefectsTable(defects) {
    const tbody = document.getElementById('defectsTableBody');
    tbody.innerHTML = '';
    
    defects.forEach(defect => {
      const row = document.createElement('tr');
      row.innerHTML = `
        <td><a href="${defect.jira_url}" target="_blank">${defect.issue_key}</a></td>
        <td>${defect.summary}</td>
        <td>${defect.priority || 'N/A'}</td>
        <td>${defect.status}</td>
        <td>${defect.assignee}</td>
        <td>
          <button class="btn btn-sm btn-primary view-btn" data-issue-key="${defect.issue_key}">
            View
          </button>
        </td>
      `;
      tbody.appendChild(row);
    });
    
    // Attach click handlers to View buttons
    document.querySelectorAll('.view-btn').forEach(btn => {
      btn.addEventListener('click', async (e) => {
        const issueKey = e.target.dataset.issueKey;
        await openAnalysisModal(issueKey);
      });
    });
  }
  
  // 4. Open modal and load defect details + analysis
  async function openAnalysisModal(issueKey) {
    const useCache = useCacheToggle.checked;
    
    try {
      // Fetch defect details and analysis in parallel
      const [detailsResponse, analysisResponse] = await Promise.all([
        api.getDefectDetails([issueKey], useCache),
        api.analyzeDefect(issueKey, useCache)
      ]);
      
      const defect = detailsResponse.defects[0];
      const analysis = analysisResponse;
      
      // Populate modal with defect details
      document.getElementById('modalIssueKey').textContent = defect.issue_key;
      document.getElementById('modalIssueKeyLink').href = defect.url;
      document.getElementById('modalAssignee').textContent = defect.assignee;
      document.getElementById('modalIssueSummary').textContent = defect.summary;
      document.getElementById('modalStatus').textContent = defect.status;
      document.getElementById('modalPriority').textContent = defect.priority;
      document.getElementById('modalProject').textContent = defect.project;
      
      // Populate analysis editor with test suggestions
      const analysisText = analysis.test_suggestions || analysis.fix_summary || '';
      document.getElementById('analysisEditor').value = analysisText;
      
      // Store issue key for button actions
      document.getElementById('analysisModal').dataset.issueKey = issueKey;
      
      // Show modal
      const modal = new bootstrap.Modal(document.getElementById('analysisModal'));
      modal.show();
      
    } catch (error) {
      console.error('Error loading defect details:', error);
      alert(`Error: ${error.message}`);
    }
  }
  
  // 5. Handle Done button
  document.getElementById('markDoneBtn').addEventListener('click', async () => {
    const modal = document.getElementById('analysisModal');
    const issueKey = modal.dataset.issueKey;
    const analysisText = document.getElementById('analysisEditor').value;
    
    if (!analysisText.trim()) {
      alert('Please enter test summary');
      return;
    }
    
    try {
      await api.markDone(issueKey, analysisText);
      alert(`Defect ${issueKey} marked as Done`);
      
      // Close modal and refresh
      bootstrap.Modal.getInstance(modal).hide();
      await performSearch();
      
    } catch (error) {
      console.error('Error marking as done:', error);
      alert(`Error: ${error.message}`);
    }
  });
  
  // 6. Handle Reopen button
  document.getElementById('reopenBtn').addEventListener('click', async () => {
    const modal = document.getElementById('analysisModal');
    const issueKey = modal.dataset.issueKey;
    const analysisText = document.getElementById('analysisEditor').value;
    
    if (!analysisText.trim()) {
      alert('Please enter reason for reopening');
      return;
    }
    
    try {
      // Use analysis text as both reason and next steps
      await api.reopen(issueKey, analysisText, analysisText, true);
      alert(`Defect ${issueKey} reopened`);
      
      // Close modal and refresh
      bootstrap.Modal.getInstance(modal).hide();
      await performSearch();
      
    } catch (error) {
      console.error('Error reopening defect:', error);
      alert(`Error: ${error.message}`);
    }
  });
  
  // Event listeners
  searchBtn.addEventListener('click', performSearch);
  teamOwnerSelect.addEventListener('change', performSearch);
  readyStateFilter.addEventListener('change', performSearch);
  
  // Initialize
  await loadTeamOwners();
});
```

---

## Cache Strategy

### Cache Tiers

1. **Search Results Cache**
   - **TTL**: 5 minutes (300 seconds)
   - **Key Pattern**: `ready_for_test:v1:search:{jql_hash}`
   - **Purpose**: Avoid repeated JQL searches
   - **Invalidation**: Time-based (TTL) or manual refresh

2. **Analysis Results Cache**
   - **TTL**: 1 hour (3600 seconds)
   - **Key Pattern**: `ready_for_test:v1:analysis:{issue_key}`
   - **Purpose**: Avoid repeated LLM calls for same defect
   - **Invalidation**: Time-based (TTL) or when defect updated

3. **Configuration Cache**
   - **TTL**: 24 hours (86400 seconds)
   - **Key Pattern**: `ready_for_test:v1:config`
   - **Purpose**: Cache service configuration
   - **Invalidation**: Application restart or manual

### Cache Implementation

```python
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_cache_key
)

class ReadyForTestService(JiraContentService):
    
    async def _get_cached_search_results(self, jql: str) -> Optional[DefectSearchResult]:
        """Get cached search results."""
        cache_key = generate_cache_key(
            self.config['cache']['key_prefix'],
            'search',
            jql
        )
        return safe_cache_get(cache_key)
    
    async def _cache_search_results(self, jql: str, result: DefectSearchResult):
        """Cache search results."""
        cache_key = generate_cache_key(
            self.config['cache']['key_prefix'],
            'search',
            jql
        )
        ttl = self.config['cache']['search_ttl']
        safe_cache_set(cache_key, result, ttl)
    
    async def _get_cached_analysis(self, issue_key: str) -> Optional[DefectAnalysis]:
        """Get cached analysis results."""
        cache_key = generate_cache_key(
            self.config['cache']['key_prefix'],
            'analysis',
            issue_key
        )
        return safe_cache_get(cache_key)
    
    async def _cache_analysis(self, issue_key: str, analysis: DefectAnalysis):
        """Cache analysis results."""
        cache_key = generate_cache_key(
            self.config['cache']['key_prefix'],
            'analysis',
            issue_key
        )
        ttl = self.config['cache']['analysis_ttl']
        safe_cache_set(cache_key, analysis, ttl)
```

---

## Integration with Existing Services

### JiraContentService Integration

```python
# ReadyForTestService extends JiraContentService
class ReadyForTestService(JiraContentService):
    
    async def analyze_defect_async(self, issue_key: str) -> DefectAnalysis:
        # Step 1: Extract Jira content (inherited method)
        jira_content = await self.extract_jira_content_async(
            issue_key=issue_key,
            fetch_comments=True,
            extract_prs=True
        )
        
        # Step 2: Summarize PRs using GitHubPRSummarizationService
        if jira_content.pr_urls:
            from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService
            pr_service = GitHubPRSummarizationService(
                llm_service=self.llm_service,
                prompt_service=self.prompt_service
            )
            pr_summaries = await pr_service.summarize_prs_batch_async(
                pr_urls=jira_content.pr_urls
            )
        else:
            pr_summaries = []
        
        # Step 3: Analyze using LLM
        analysis = await self._analyze_with_llm(jira_content, pr_summaries)
        
        return analysis
```

### JiraUpdateService Integration

```python
async def mark_defect_done_async(self, issue_key: str, test_summary: str, test_results: str):
    from qm_app.services.jira_service.jira_update_service import JiraUpdateService
    
    update_service = JiraUpdateService()
    
    # Mark defect as done and add comment
    result = await update_service.mark_defect_done_async(
        issue_key=issue_key,
        test_summary=test_summary,
        test_results=test_results,
        resolution_name="Done"
    )
    
    return result
```

---

## Testing Strategy

### Unit Tests

Location: `qm_app/services/jira_service/ready_for_test_service/tests/test_ready_for_test_service.py`

```python
import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.jira_service.ready_for_test_service import ReadyForTestService

class TestReadyForTestService:
    """Test Ready for Test service."""
    
    @pytest.mark.asyncio
    async def test_search_ready_defects(self):
        """Test searching for ready defects."""
        service = ReadyForTestService()
        
        with patch.object(service, 'search_issues') as mock_search:
            mock_search.return_value = [
                {"key": "BCVE-5106", "fields": {...}},
                {"key": "BCVE-5107", "fields": {...}}
            ]
            
            result = await service.search_ready_defects_async()
            
            assert result.total_count == 2
            assert len(result.defects) == 2
            assert result.defects[0].issue_key == "BCVE-5106"
    
    @pytest.mark.asyncio
    async def test_analyze_defect(self):
        """Test defect analysis."""
        service = ReadyForTestService()
        
        with patch.object(service, 'extract_jira_content_async') as mock_extract, \
             patch.object(service.llm_service, 'async_cached_chain_invoke') as mock_llm:
            
            mock_extract.return_value = Mock(
                issue_key="BCVE-5106",
                description="Test description",
                comments=[],
                pr_urls=[]
            )
            
            mock_llm.return_value = {
                "fix_summary": "Fixed null pointer exception",
                "test_suggestions": ["Test case 1", "Test case 2"]
            }
            
            analysis = await service.analyze_defect_async("BCVE-5106")
            
            assert analysis.issue_key == "BCVE-5106"
            assert analysis.fix_summary == "Fixed null pointer exception"
            assert len(analysis.test_suggestions) == 2
```

### Integration Tests

```python
@pytest.mark.integration
class TestReadyForTestIntegration:
    """Integration tests with real Jira API."""
    
    @pytest.mark.asyncio
    async def test_end_to_end_workflow(self):
        """Test complete workflow: search -> analyze -> mark done."""
        service = ReadyForTestService()
        
        # Search for defects
        search_result = await service.search_ready_defects_async()
        assert search_result.total_count > 0
        
        # Analyze first defect
        first_defect = search_result.defects[0]
        analysis = await service.analyze_defect_async(first_defect.issue_key)
        assert analysis.success
        assert len(analysis.test_suggestions) > 0
        
        # Mark as done (in test environment only)
        if os.getenv('TEST_ENV') == 'staging':
            result = await service.mark_defect_done_async(
                issue_key=first_defect.issue_key,
                test_summary="Automated test",
                test_results="All tests passed"
            )
            assert result.success
```

---

## Error Handling

### Principles

1. **Graceful Degradation**
   - Return partial results when possible
   - Include error messages in result objects
   - Continue batch operations even if individual items fail

2. **Retry Logic**
   - Use `tenacity` for LLM and API calls
   - Retry on transient errors (429, network issues)
   - Don't retry on client errors (400, 404)

3. **User-Friendly Messages**
   - Provide clear error messages in UI
   - Log detailed errors for debugging
   - Use toast notifications for non-blocking feedback

### Example Error Handling

```python
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from aiohttp import ClientError

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=15),
    retry=retry_if_exception_type((ClientError, asyncio.TimeoutError))
)
async def _call_llm_with_retry(self, context):
    """Call LLM with retry logic."""
    return await self.llm_service.async_cached_chain_invoke(
        chain=self.analysis_chain,
        input_data=context,
        cache_prefix="ready_for_test_analysis",
        cache_enabled=True,
        ttl=3600
    )
```

---

## Security Considerations

1. **Input Validation**
   - Validate all user inputs using DRF serializers
   - Sanitize HTML in comments before adding to Jira
   - Validate issue keys against Jira API

2. **Authorization**
   - Verify user has permission to view/update defects
   - Use Jira API permissions for access control
   - Log all update operations for audit trail

3. **Rate Limiting**
   - Implement rate limiting on API endpoints
   - Limit concurrent LLM calls to avoid quota exhaustion
   - Use semaphores for concurrency control

---

## Performance Optimization

1. **Caching Strategy**
   - Multi-tier caching (search: 5min, analysis: 1hr)
   - Cache invalidation on defect updates
   - Use Redis for distributed caching

2. **Batch Operations**
   - Process multiple defects in parallel
   - Use semaphores for concurrency control
   - Provide progress callbacks for long operations

3. **Lazy Loading**
   - Load analysis results on demand
   - Paginate defect table
   - Use virtual scrolling for large datasets

---

## Deployment Checklist

- [ ] Create service directory structure
- [ ] Implement data models
- [ ] Implement service methods
- [ ] Create configuration file
- [ ] Create prompt templates
- [ ] Implement API endpoints
- [ ] Create frontend templates
- [ ] Create JavaScript modules
- [ ] Write unit tests
- [ ] Write integration tests
- [ ] Update documentation
- [ ] Deploy to staging
- [ ] User acceptance testing
- [ ] Deploy to production

---

   - Auto-assign defects based on expertise
   - Auto-escalate stale defects
   - Notify stakeholders on status changes
