# RCA Automation Service - Design Document

## 1. Overview

### 1.1 Purpose
The RCA (Root Cause Analysis) Automation Service automates the generation of concise RCA content for Jira issues by leveraging LLM capabilities to analyze issue descriptions, comments, and related GitHub pull requests.

### 1.2 Goals
- **Automation**: Reduce manual effort in writing RCA content for customer defects
- **Consistency**: Provide standardized RCA format across all issues
- **Accuracy**: Leverage LLM to analyze multiple data sources and generate accurate RCA content
- **Batch Processing**: Support processing multiple issues efficiently with progress tracking
- **User Control**: Allow users to review and edit generated content before updating Jira

### 1.3 Scope
This service integrates with:
- **Jira Service**: Fetch issue details, comments, and update issue fields
- **GitHub Service**: Extract and summarize pull requests mentioned in Jira comments
- **LLM Service**: Generate summaries and RCA content
- **Prompt Template Service**: Use standardized prompts for consistent outputs
- **Customer Defects UI**: Provide user interface for batch and single issue processing

---

## 2. Architecture

### 2.1 System Components

```
┌─────────────────────────────────────────────────────────────┐
│                  Customer Defects UI                        │
│  - Requires RCA Tab with Multi-selection Checkboxes        │
│  - Update Button (Single Issue)                            │
│  - Update All Button (Batch Processing)                    │
│  - Progress Tracking & Pop-up Editor                       │
└────────────┬────────────────────────────────────────────────┘
             │
             ├─────────────┐
             │             │
┌────────────▼────────┐  ┌─▼──────────────────────────────────┐
│  Generate RCA API   │  │  Update Jira Status API           │
│  (Async View)       │  │  (Async View)                     │
│  - Single Issue     │  │  - Update issue field in Jira     │
│  - Batch Issues     │  │  - Supports single & batch update │
└────────────┬────────┘  └───────────────────────────────────┘
             │
┌────────────▼─────────────────────────────────────────────────┐
│            RCA Automation Service                            │
│                                                               │
│  Core Methods:                                               │
│  - generate_rca_for_issue_async(issue_key)                  │
│  - generate_rca_for_issues_async(issue_keys)                │
│  - update_jira_issue_status_async(issue_key, rca_content)   │
│                                                               │
│  Helper Methods:                                             │
│  - _summarize_github_pr_async(pr_url)                       │
│  - _summarize_jira_issue_async(description, comments)       │
│  - _generate_rca_content_async(issue_summary, pr_summary)   │
└────────────┬─────────────────────────────────────────────────┘
             │
     ┌───────┴───────┐
     │               │
┌────▼──────┐  ┌────▼────────┐  ┌───────────┐  ┌──────────────┐
│   Jira    │  │   GitHub    │  │    LLM    │  │   Prompt     │
│  Service  │  │   Service   │  │  Service  │  │   Template   │
│           │  │             │  │           │  │   Service    │
└───────────┘  └─────────────┘  └───────────┘  └──────────────┘
```

### 2.2 Data Flow

#### Single Issue Flow:
```
1. User clicks "Update" button on single issue
   ↓
2. Frontend calls: POST /api/jira/rca/generate?issue_key=BCVE-5106
   ↓
3. Backend:
   a. Fetch Jira issue (description + comments)
   b. Extract GitHub PR URLs from comments
   c. Fetch and summarize each PR (parallel, using asyncio.gather)
   d. Summarize Jira issue content (async, parallel with PR summarization)
   e. Generate RCA using LLM 
   ↓
4. Return generated RCA to frontend
   ↓
5. Show pop-up with editable content (using modal)
   ↓
6. User edits and clicks "Update" (using modal)
   ↓
7. Frontend calls: POST /api/jira/rca/update
   ↓
8. Backend updates Jira issue field 
```

#### Batch Issues Flow:
```
1. User selects multiple issues via checkboxes
   ↓
2. User clicks "Update All" button
   ↓
3. Frontend calls: POST /api/jira/rca/generate-batch
   ↓
4. Backend spawns async job with job_id
   ↓
5. For each issue (using asyncio.gather):
   a. Generate RCA content (same as single flow)
   b. Update progress (processed/total)
   c. Store result
   ↓
6. Frontend polls: GET /api/jira/rca/batch-status/{job_id}
   ↓
7. Show progress bar and status updates
   ↓
8. When complete, show all generated RCAs in modal
   ↓
9. User reviews/edits all content (using modal)
   ↓
10. User clicks "Update All"
   ↓
11. Frontend calls: POST /api/jira/rca/update-batch
   ↓
12. Backend updates all issues in Jira (using asyncio.gather)
```

---

## 3. Service Implementation

### 3.1 RCA Base Service (`rca_base_service.py`)

This base service contains all helper methods for GitHub PR and Jira issue summarization.

```python
"""
RCA Base Service

Base class providing helper methods for RCA automation.
Contains methods for GitHub PR extraction/summarization and Jira issue summarization.
"""

from typing import List
import asyncio
import re

from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService
from qm_app.services.retry_service.retry_service import retry_with_backoff_async
from qm_app.utils.logger import jira_logger
from qm_app.services.rca_automation_service.models.rca_models import (
    GitHubPRSummary,
    JiraIssueSummary
)


class RCABaseService:
    """
    Base service for RCA automation helper methods.
    
    Provides:
    - GitHub PR URL extraction from comments
    - GitHub PR summarization (single and batch)
    - Jira issue summarization
    - RCA content generation
    """
    
    def __init__(self):
        """Initialize base service dependencies."""
        self.github_pr_service = GitHubPRService()  # Use dedicated PR service
        self.llm_service = LLMService()
        self.prompt_service = PromptTemplateService()
        self.logger = jira_logger
    
    async def _summarize_github_prs_async(
        self,
        pr_urls: List[str]
    ) -> List[GitHubPRSummary]:
        """
        Fetch and summarize GitHub PRs in parallel.
        
        Args:
            pr_urls: List of GitHub PR URLs
            
        Returns:
            List of GitHubPRSummary objects
        """
        summaries = []
        
        # Process PRs concurrently
        tasks = [self._summarize_github_pr_async(url) for url in pr_urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for idx, result in enumerate(results):
            if isinstance(result, Exception):
                self.logger.error(
                    f"Failed to summarize PR {pr_urls[idx]}: {str(result)}"
                )
                summaries.append(GitHubPRSummary(
                    url=pr_urls[idx],
                    success=False,
                    error_message=str(result)
                ))
            else:
                summaries.append(result)
        
        return summaries
    
    async def _summarize_github_pr_async(
        self,
        pr_url: str
    ) -> GitHubPRSummary:
        """
        Fetch and summarize a single GitHub PR with retry logic.
        
        Args:
            pr_url: GitHub PR URL
            
        Returns:
            GitHubPRSummary object
        """
        async def _fetch_and_summarize():
            """Inner function to be retried."""
            # Use GitHubPRService to fetch PR data
            pr_data = await self.github_pr_service.fetch_pr_data_async(pr_url)
            
            if not pr_data['success']:
                raise ValueError(pr_data.get('error_message', 'Failed to fetch PR'))
            
            # Use the pre-formatted pr_context from GitHubPRService
            pr_context = pr_data['pr_context']
            
            # Use LLM to summarize PR
            prompt = self.prompt_service.load_prompt_template(
                prompt_file='rca_automation.yaml',
                template_name='github-pr-summary'
            )
            
            formatted_prompt = prompt.format(pr_context=pr_context)
            
            llm = self.llm_service.get_llm()
            response = await llm.ainvoke(formatted_prompt)
            summary = response.content.strip()
            
            return GitHubPRSummary(
                url=pr_url,
                title=pr_data['pr_title'],
                summary=summary,
                files_changed=pr_data['file_count'],
                additions=pr_data['additions'],
                deletions=pr_data['deletions'],
                success=True
            )
        
        try:
            # Use retry logic
            return await retry_with_backoff_async(
                func=_fetch_and_summarize,
                logger_func=self.logger,
                max_retries=3
            )
        except Exception as e:
            self.logger.error(
                f"Failed to fetch/summarize PR {pr_url}: {str(e)}",
                exc_info=True
            )
            return GitHubPRSummary(
                url=pr_url,
                success=False,
                error_message=str(e)
            )
    
    async def _summarize_jira_issue_async(
        self,
        description: str,
        comments: List['JiraComment'],
        summary: str
    ) -> JiraIssueSummary:
        """
        Summarize Jira issue description and comments with retry logic.
        
        Args:
            description: Issue description
            comments: List of comments
            summary: Issue summary
            
        Returns:
            JiraIssueSummary object
        """
        async def _summarize():
            """Inner function to be retried."""
            # Build context for LLM
            comment_texts = []
            for comment in comments:
                comment_body = comment.body if hasattr(comment, 'body') else str(comment)
                comment_texts.append(comment_body)
            
            combined_comments = "\n\n---\n\n".join(comment_texts[:10])  # Limit to 10 comments
            
            issue_context = f"""
Issue Summary: {summary}

Description:
{description[:2000]}  # Limit description length

Comments ({len(comments)} total, showing first 10):
{combined_comments}
"""
            
            # Use LLM to summarize issue
            prompt = self.prompt_service.load_prompt_template(
                prompt_file='rca_automation.yaml',
                template_name='jira-issue-summary'
            )
            
            formatted_prompt = prompt.format(issue_context=issue_context)
            
            llm = self.llm_service.get_llm()
            response = await llm.ainvoke(formatted_prompt)
            summary_text = response.content.strip()
            
            return JiraIssueSummary(
                summary=summary,
                description_summary=summary_text,
                comment_count=len(comments),
                success=True
            )
        
        try:
            # Use retry logic
            return await retry_with_backoff_async(
                func=_summarize,
                logger_func=self.logger,
                max_retries=3
            )
        except Exception as e:
            self.logger.error(
                f"Failed to summarize Jira issue: {str(e)}",
                exc_info=True
            )
            return JiraIssueSummary(
                summary=summary,
                success=False,
                error_message=str(e)
            )
    
    async def _generate_rca_content_async(
        self,
        issue_summary: JiraIssueSummary,
        pr_summaries: List[GitHubPRSummary],
        issue_key: str
    ) -> str:
        """
        Generate final RCA content using LLM with retry logic.
        
        Args:
            issue_summary: Summarized Jira issue
            pr_summaries: List of summarized PRs
            issue_key: Issue key for reference
            
        Returns:
            Generated RCA content
        """
        async def _generate():
            """Inner function to be retried."""
            # Build context combining issue and PR summaries
            pr_text = ""
            if pr_summaries:
                successful_prs = [p for p in pr_summaries if p.success]
                if successful_prs:
                    pr_text = "\n\nRelated Pull Requests:\n"
                    for pr in successful_prs:
                        pr_text += f"\n- {pr.title}\n  {pr.summary}\n"
            
            combined_context = f"""
Jira Issue: {issue_key}
Summary: {issue_summary.summary}

Issue Analysis:
{issue_summary.description_summary}
{pr_text}
"""
            
            # Use LLM to generate final RCA
            prompt = self.prompt_service.load_prompt_template(
                prompt_file='rca_automation.yaml',
                template_name='rca-generation'
            )
            
            formatted_prompt = prompt.format(
                issue_key=issue_key,
                combined_context=combined_context
            )
            
            llm = self.llm_service.get_llm()
            response = await llm.ainvoke(formatted_prompt)
            rca_content = response.content.strip()
            
            return rca_content
        
        try:
            # Use retry logic
            return await retry_with_backoff_async(
                func=_generate,
                logger_func=self.logger,
                max_retries=3
            )
        except Exception as e:
            self.logger.error(
                f"Failed to generate RCA content: {str(e)}",
                exc_info=True
            )
            return f"Error generating RCA: {str(e)}"
```

---

### 3.2 RCA Automation Service (`rca_automation_service.py`)

```python
"""
RCA Automation Service

Generates Root Cause Analysis content for Jira issues using LLM.
Integrates with Jira, GitHub, and LLM services.
Inherits from RCABaseService for helper methods.
"""

from typing import List, Dict, Optional, Tuple
import asyncio
from datetime import datetime
from pathlib import Path
import sys

# add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))


from qm_app.services.jira_service.jira_service import JiraService
from qm_app.services.jira_service.jira_update_service import JiraUpdateService
from qm_app.services.rca_automation_service.rca_base_service import RCABaseService
from qm_app.utils.logger import jira_logger
from qm_app.services.rca_automation_service.models.rca_models import (
    RCAGenerationResult,
    RCABatchResult
)


class RCAAutomationService(RCABaseService):
    """
    Service for automating Root Cause Analysis generation.
    Inherits helper methods from RCABaseService.
    
    Features:
    - Generate RCA for single or multiple Jira issues
    - Batch processing with progress tracking
    - Update Jira issues with generated RCA content
    """
    
    def __init__(self):
        """Initialize service dependencies."""
        # Initialize base class (github_service, llm_service, prompt_service, logger)
        super().__init__()
        
        # Initialize Jira-specific services
        self.jira_service = JiraService()
        self.jira_update_service = JiraUpdateService()
    
    # ========================================================================
    # Public Methods - Main Entry Points
    # ========================================================================
    
    async def generate_rca_for_issue_async(
        self,
        issue_key: str
    ) -> RCAGenerationResult:
        """
        Generate RCA content for a single Jira issue.
        
        Args:
            issue_key: Jira issue key (e.g., 'BCVE-5106')
            
        Returns:
            RCAGenerationResult with generated content and metadata
        """
        try:
            self.logger.info(f"Generating RCA for issue: {issue_key}")
            start_time = datetime.now()
            
            # Step 1: Fetch Jira issue data
            jira_issue = await self.jira_service.get_issue_data_async(
                issue_key,
                fetch_comments=True
            )
            
            if not jira_issue:
                return RCAGenerationResult(
                    issue_key=issue_key,
                    success=False,
                    error_message=f"Issue {issue_key} not found"
                )
            
            # Step 2: Extract GitHub PR URLs from comments using GitHubPRService
            pr_urls = GitHubPRService.extract_github_prs_from_comments(
                jira_issue.comments
            )
            
            # Step 3 & 4: Summarize GitHub PRs and Jira issue content in parallel
            pr_summaries = []
            if pr_urls:
                try:
                    # Run both summarization tasks in parallel with exception handling
                    results = await asyncio.gather(
                        self._summarize_github_prs_async(pr_urls),
                        self._summarize_jira_issue_async(
                            description=jira_issue.description,
                            comments=jira_issue.comments,
                            summary=jira_issue.summary
                        ),
                        return_exceptions=True
                    )
                    
                    # Handle results and exceptions
                    pr_summaries = results[0] if not isinstance(results[0], Exception) else []
                    if isinstance(results[0], Exception):
                        self.logger.error(
                            f"Failed to summarize GitHub PRs: {str(results[0])}"
                        )
                    
                    issue_summary = results[1] if not isinstance(results[1], Exception) else JiraIssueSummary(
                        summary=jira_issue.summary,
                        success=False,
                        error_message=str(results[1])
                    )
                    if isinstance(results[1], Exception):
                        self.logger.error(
                            f"Failed to summarize Jira issue: {str(results[1])}"
                        )
                        
                except Exception as e:
                    self.logger.error(
                        f"Unexpected error during parallel summarization: {str(e)}",
                        exc_info=True
                    )
                    # Fallback to empty PR summaries and error issue summary
                    pr_summaries = []
                    issue_summary = JiraIssueSummary(
                        summary=jira_issue.summary,
                        success=False,
                        error_message=str(e)
                    )
            else:
                
                issue_summary = await self._summarize_jira_issue_async(
                    description=jira_issue.description,
                    comments=jira_issue.comments,
                    summary=jira_issue.summary
                )
            
            # Step 5: Generate RCA content
            rca_content = await self._generate_rca_content_async(
                issue_summary=issue_summary,
                pr_summaries=pr_summaries,
                issue_key=issue_key
            )
            
            duration = (datetime.now() - start_time).total_seconds()
            
            self.logger.info(
                f"Successfully generated RCA for {issue_key} "
                f"in {duration:.2f}s"
            )
            
            return RCAGenerationResult(
                issue_key=issue_key,
                success=True,
                rca_content=rca_content,
                pr_urls=pr_urls,
                processing_time_seconds=duration
            )
            
        except Exception as e:
            self.logger.error(
                f"Failed to generate RCA for {issue_key}: {str(e)}",
                exc_info=True
            )
            return RCAGenerationResult(
                issue_key=issue_key,
                success=False,
                error_message=str(e)
            )
    
    async def generate_rca_for_issues_async(
        self,
        issue_keys: List[str],
        progress_callback: Optional[callable] = None
    ) -> RCABatchResult:
        """
        Generate RCA content for multiple issues in batch.
        
        Args:
            issue_keys: List of Jira issue keys
            progress_callback: Optional callback for progress updates
                              Signature: callback(processed, total, current_key)
        
        Returns:
            RCABatchResult with all results and statistics
        """
        try:
            self.logger.info(
                f"Starting batch RCA generation for {len(issue_keys)} issues"
            )
            start_time = datetime.now()
            
            results = []
            total = len(issue_keys)
            
            # Process issues with concurrency control
            batch_size = 5  # Process 5 issues at a time
            for i in range(0, len(issue_keys), batch_size):
                batch = issue_keys[i:i + batch_size]
                
                # Process batch concurrently
                batch_results = await asyncio.gather(
                    *[self.generate_rca_for_issue_async(key) for key in batch],
                    return_exceptions=True
                )
                
                # Handle results and exceptions
                for idx, result in enumerate(batch_results):
                    if isinstance(result, Exception):
                        issue_key = batch[idx]
                        self.logger.error(
                            f"Exception processing {issue_key}: {str(result)}"
                        )
                        results.append(RCAGenerationResult(
                            issue_key=issue_key,
                            success=False,
                            error_message=str(result)
                        ))
                    else:
                        results.append(result)
                    
                    # Update progress
                    if progress_callback:
                        processed = len(results)
                        progress_callback(processed, total, batch[idx])
            
            duration = (datetime.now() - start_time).total_seconds()
            
            # Calculate statistics
            successful = sum(1 for r in results if r.success)
            failed = len(results) - successful
            
            self.logger.info(
                f"Batch RCA generation completed: "
                f"{successful} successful, {failed} failed "
                f"in {duration:.2f}s"
            )
            
            return RCABatchResult(
                total_issues=len(issue_keys),
                successful_count=successful,
                failed_count=failed,
                results=results,
                processing_time_seconds=duration
            )
            
        except Exception as e:
            self.logger.error(
                f"Batch RCA generation failed: {str(e)}",
                exc_info=True
            )
            return RCABatchResult(
                total_issues=len(issue_keys),
                successful_count=0,
                failed_count=len(issue_keys),
                results=[],
                error_message=str(e)
            )
    
    async def update_jira_issue_latest_status_async(
        self,
        issue_key: str,
        field_value: str
    ) -> bool:
        """
        Update Jira issue with RCA content in the "latest status" field.
        
        Args:
            issue_key: Jira issue key
            field_value: Value to set
            
        Returns:
            True if update successful, False otherwise
        """
        try:
            self.logger.info(f"Updating Jira issue {issue_key} with RCA content")
            
            return await self.jira_update_service.update_issue_field_async(
                issue_key=issue_key,
                field_name=self.LATEST_STATUS_FIELD_ID,
                field_value=field_value
            )
            
        except Exception as e:
            self.logger.error(
                f"Failed to update Jira issue {issue_key}: {str(e)}",
                exc_info=True
            )
            return False
    
    async def update_jira_issues_latest_status_batch_async(
        self,
        updates: List[Tuple[str, str]]
    ) -> Dict[str, bool]:
        """
        Update multiple Jira issues with RCA content in batch.
        
        Args:
            updates: List of tuples (issue_key, rca_content)
            
        Returns:
            Dictionary mapping issue_key to success status
        """
        try:
            self.logger.info(
                f"Starting batch update for {len(updates)} issues"
            )
            
            # Use JiraUpdateService batch update method
            results = await self.jira_update_service.update_issue_field_batch_async(
                updates=updates,
                field_name="customfield_10050"
            )
            
            successful = sum(1 for success in results.values() if success)
            failed = len(results) - successful
            
            self.logger.info(
                f"Batch update completed: {successful} successful, {failed} failed"
            )
            
            return results
            
        except Exception as e:
            self.logger.error(
                f"Batch update failed: {str(e)}",
                exc_info=True
            )
            # Return all failures
            return {issue_key: False for issue_key, _ in updates}

    # ========================================================================
    # Jira Update Service
    # ========================================================================

```

### 3.3 Jira Update Service (`qm_app/services/jira_service/jira_update_service.py`)

This service inherits from `JiraService` and provides specialized methods for updating Jira issue fields.

```python
"""
Jira Update Service

Provides methods for updating Jira issue fields.
Inherits from JiraService to reuse existing Jira client functionality.
"""

from typing import List, Dict, Tuple
import asyncio
from tenacity import retry, stop_after_attempt, wait_exponential
from asgiref.sync import sync_to_async

# add project root path

from qm_app.services.jira_service.jira_service import JiraService
from qm_app.utils.logger import jira_logger


class JiraUpdateService(JiraService):
    """
    Service for updating Jira issue fields.
    Inherits from JiraService to access Jira client.
    """
    
    def __init__(self):
        """Initialize JiraUpdateService."""
        super().__init__()
        self.logger = jira_logger
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
    async def update_issue_field_async(
        self,
        issue_key: str,
        field_name: str,
        field_value: str
    ) -> bool:
        """
        Update a specific field in a Jira issue.
        Uses retry decorator for automatic retry with exponential backoff.
        
        Args:
            issue_key: Jira issue key (e.g., 'BCVE-5106')
            field_name: Field name or custom field ID (e.g., 'customfield_10050')
            field_value: Value to set in the field
            
        Returns:
            True if update successful, False otherwise
            
        Example:
            success = await jira_update_service.update_issue_field_async(
                issue_key="BCVE-5106",
                field_name="customfield_10050",
                field_value="Root cause identified..."
            )
        """
        try:
            self.logger.info(
                f"Updating field '{field_name}' for issue {issue_key}"
            )
            
            # Get Jira client from parent class
            jira_client = self.get_jira_service()
            
            # Update the field using sync_to_async
            issue = jira_client.issue(issue_key)
            update_async = sync_to_async(issue.update)
            await update_async(fields={field_name: field_value})
            
            self.logger.info(
                f"Successfully updated {field_name} for {issue_key}"
            )
            return True
            
        except Exception as e:
            self.logger.error(
                f"Failed to update {field_name} for {issue_key}: {str(e)}",
                exc_info=True
            )
            return False
    
    async def update_issue_field_batch_async(
        self,
        updates: List[Tuple[str, str]],
        field_name: str
    ) -> Dict[str, bool]:
        """
        Update a specific field for multiple Jira issues in batch.
        Uses asyncio.gather for parallel execution.
        
        Args:
            updates: List of tuples (issue_key, field_value)
            field_name: Field name or custom field ID to update
            
        Returns:
            Dictionary mapping issue_key to success status (True/False)
            
        Example:
            updates = [
                ("BCVE-5106", "Root cause identified..."),
                ("BCVE-5107", "Issue resolved..."),
            ]
            results = await jira_update_service.update_issue_field_batch_async(
                updates=updates,
                field_name="customfield_10050"
            )
            # results = {"BCVE-5106": True, "BCVE-5107": True}
        """
        try:
            self.logger.info(
                f"Starting batch update of {field_name} for {len(updates)} issues"
            )
            
            # Create tasks for parallel execution
            async def update_single(issue_key: str, field_value: str) -> Tuple[str, bool]:
                """Helper function to update a single issue and return result."""
                success = await self.update_issue_field_async(
                    issue_key=issue_key,
                    field_name=field_name,
                    field_value=field_value
                )
                return (issue_key, success)
            
            # Execute all updates in parallel using asyncio.gather
            tasks = [update_single(issue_key, field_value) for issue_key, field_value in updates]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            result_dict = {}
            for idx, result in enumerate(results):
                issue_key = updates[idx][0]
                
                if isinstance(result, Exception):
                    self.logger.error(
                        f"Exception updating {issue_key}: {str(result)}"
                    )
                    result_dict[issue_key] = False
                else:
                    # result is a tuple (issue_key, success)
                    result_dict[result[0]] = result[1]
            
            successful = sum(1 for success in result_dict.values() if success)
            failed = len(result_dict) - successful
            
            self.logger.info(
                f"Batch update of {field_name} completed: "
                f"{successful} successful, {failed} failed"
            )
            
            return result_dict
            
        except Exception as e:
            self.logger.error(
                f"Batch update of {field_name} failed: {str(e)}",
                exc_info=True
            )
            # Return all failures
            return {issue_key: False for issue_key, _ in updates}
```

---

### 3.4 GitHub PR Service (`qm_app/services/github_service/github_pr_service.py`)

This service inherits from `GitHubBaseService` and provides specialized methods for fetching GitHub Pull Request data.

**Purpose**: Extract PR data fetching logic into a dedicated, reusable service that can be used by RCA Base Service and other services that need GitHub PR information.

**Key Features**:
- Fetch PR data from GitHub URLs
- Extract PR metadata (title, body, files changed, additions/deletions)
- Build formatted PR context for LLM processing
- Support batch PR fetching with parallel execution

**Note**: This service uses `sync_to_async` from Django's `asgiref` instead of `asyncio.to_thread` for Django framework compatibility.

#### 3.4.1 GitHub Base Service Helper Methods

The `GitHubBaseService` provides async helper methods for common GitHub operations using `sync_to_async` for Django compatibility:

```python
"""
GitHub Base Service - Helper Methods for Async Operations
"""

from asgiref.sync import sync_to_async
from github import Github

class GitHubBaseService:
    """Base service with async helper methods for GitHub operations."""
    
    async def get_repo_async(self, repo_full_name: str):
        """
        Asynchronously get a GitHub repository.
        
        Args:
            repo_full_name: Full repository name (e.g., 'owner/repo')
            
        Returns:
            Repository object
        """
        get_repo_sync = sync_to_async(self.github_client.get_repo)
        return await get_repo_sync(repo_full_name)
    
    async def get_pull_async(self, repo, pr_number: int):
        """
        Asynchronously get a pull request from a repository.
        
        Args:
            repo: Repository object
            pr_number: Pull request number
            
        Returns:
            PullRequest object
        """
        get_pull_sync = sync_to_async(repo.get_pull)
        return await get_pull_sync(pr_number)
    
    async def get_pr_files_async(self, pr):
        """
        Asynchronously get files changed in a pull request.
        
        Args:
            pr: PullRequest object
            
        Returns:
            List of file objects
        """
        get_files_sync = sync_to_async(lambda: list(pr.get_files()))
        return await get_files_sync()
```

#### 3.4.2 GitHub PR Service Implementation

```python
"""
GitHub PR Service

Service for fetching and extracting GitHub Pull Request data.
Inherits from GitHubBaseService for GitHub API connection management.
"""

import re
from typing import List, Optional
from pathlib import Path
import sys

from tenacity import retry, stop_after_attempt, wait_exponential

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[3]))

from qm_app.services.github_service.github_base_service import GitHubBaseService
from qm_app.services.github_service.models.models import GitHubPRData
from qm_app.utils.logger import github_service_logger

logger = github_service_logger


class GitHubPRService(GitHubBaseService):
    """
    Service for fetching and extracting GitHub Pull Request data.
    
    Inherits from GitHubBaseService for GitHub API connection management.
    Provides methods to:
    - Extract PR information from GitHub URLs
    - Fetch PR details (title, body, files changed)
    - Build PR context for downstream processing
    """
    
    def __init__(self):
        """Initialize GitHub PR Service."""
        super().__init__()
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
    async def fetch_pr_data_async(
        self,
        pr_url: str
    ) -> GitHubPRData:
        """
        Fetch PR data from GitHub for a given PR URL.
        Uses retry decorator for automatic retry with exponential backoff.
        
        Args:
            pr_url: GitHub PR URL (e.g., 'https://github.com/owner/repo/pull/123')
            
        Returns:
            GitHubPRData object with PR information
            
        Raises:
            ValueError: If PR URL is invalid
        """
        try:
            # Extract owner, repo, and PR number from URL
            match = re.match(
                r'https://github\.com/([\w-]+)/([\w-]+)/pull/(\d+)',
                pr_url
            )
            if not match:
                raise ValueError(f"Invalid GitHub PR URL: {pr_url}")
            
            owner, repo, pr_number = match.groups()
            
            logger.info(
                f"Fetching PR data for {owner}/{repo}/pull/{pr_number}"
            )
            
            # Fetch PR data from GitHub using base service helper methods
            repo_full_name = f"{owner}/{repo}"
            repository = await self.get_repo_async(repo_full_name)
            pr = await self.get_pull_async(repository, int(pr_number))
            
            # Extract PR information
            pr_title = pr.title
            pr_body = pr.body or ""
            pr_files = await self.get_pr_files_async(pr)
            
            # Calculate statistics
            file_count = len(pr_files)
            additions = sum(f.additions for f in pr_files)
            deletions = sum(f.deletions for f in pr_files)
            
            # Build context for LLM
            file_changes = "\n".join([
                f"- {f.filename} (+{f.additions} -{f.deletions})"
                for f in pr_files[:20]  # Limit to first 20 files
            ])
            
            pr_context = f"""
Pull Request: {pr_title}

Description:
{pr_body[:1000]}  # Limit description length

File Changes ({file_count} files):
{file_changes}
"""
            
            logger.info(
                f"Successfully fetched PR data: {file_count} files, "
                f"+{additions} -{deletions}"
            )
            
            return GitHubPRData(
                success=True,
                pr_url=pr_url,
                pr_title=pr_title,
                pr_body=pr_body,
                pr_files=pr_files,
                file_count=file_count,
                additions=additions,
                deletions=deletions,
                pr_context=pr_context,
                owner=owner,
                repo=repo,
                pr_number=pr_number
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
    
    async def fetch_multiple_prs_async(
        self,
        pr_urls: List[str]
    ) -> List[GitHubPRData]:
        """
        Fetch PR data for multiple PRs in parallel.
        
        Args:
            pr_urls: List of GitHub PR URLs
            
        Returns:
            List of GitHubPRData objects
        """
        if not pr_urls:
            return []
        
        logger.info(f"Fetching data for {len(pr_urls)} PRs in parallel")
        
        # Process PRs concurrently
        import asyncio
        tasks = [self.fetch_pr_data_async(url) for url in pr_urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle exceptions
        pr_data_list = []
        for idx, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(
                    f"Exception fetching PR {pr_urls[idx]}: {str(result)}"
                )
                pr_data_list.append(GitHubPRData(
                    success=False,
                    pr_url=pr_urls[idx],
                    error_message=str(result)
                ))
            else:
                pr_data_list.append(result)
        
        successful = sum(1 for r in pr_data_list if r.success)
        logger.info(
            f"Fetched {successful}/{len(pr_urls)} PRs successfully"
        )
        
        return pr_data_list
    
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
            r'https://github\.com/([\w-]+)/([\w-]+)/pull/(\d+)',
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
            
        Example:
            >>> from qm_app.services.jira_service.models.jira_issue_model import JiraComment
            >>> comments = [
            ...     JiraComment(id="1", body="Fixed in https://github.com/org/repo/pull/123"),
            ...     JiraComment(id="2", body="See PR github.com/org/repo/pull/456")
            ... ]
            >>> pr_urls = GitHubPRService.extract_github_prs_from_comments(comments)
            >>> print(pr_urls)
            ['https://github.com/org/repo/pull/123', 'github.com/org/repo/pull/456']
        """
        # GitHub PR URL patterns
        GITHUB_PR_PATTERNS = [
            r'https://github\.com/[\w-]+/[\w-]+/pull/\d+',
            r'github\.com/[\w-]+/[\w-]+/pull/\d+',
            r'GH-\d+',  # GitHub issue reference format
        ]
        
        pr_urls = set()
        
        for comment in comments:
            # JiraComment has a 'body' attribute
            comment_body = comment.body
            
            # Search for GitHub PR patterns
            for pattern in GITHUB_PR_PATTERNS:
                matches = re.findall(pattern, comment_body, re.IGNORECASE)
                pr_urls.update(matches)
        
        return list(pr_urls)
```

---

#### 3.4.1 GitHub Service Models (`qm_app/services/github_service/models/models.py`)

The GitHub service uses dedicated data models to represent PR data. These models should be added to the existing `models.py` file.

**Purpose**: Provide type-safe, immutable data structures for GitHub PR information that can be used across different services.

**Models to Add**:

```python
"""
GitHub Service Data Models

Immutable dataclasses for representing GitHub Pull Request data and approval results.
Following functional programming principles with type safety and JSON serialization.
"""

from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime


@dataclass
class PRData:
    """Immutable data model for Pull Request information."""
    title: str
    user: str
    state: str
    labels: List[dict] = field(default_factory=list)
    changed_files: int = 0
    mergeable_state: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def has_label(self, label_name: str) -> bool:
        """Check if PR has a specific label."""
        return any(label.get('name') == label_name for label in self.labels)

    def get_label_names(self) -> List[str]:
        """Get list of label names."""
        return [label.get('name', '') for label in self.labels]


@dataclass
class GitHubPRData:
    """
    Comprehensive data model for GitHub Pull Request information.
    Used by GitHubPRService to return structured PR data.
    """
    success: bool
    pr_url: str
    pr_title: Optional[str] = None
    pr_body: Optional[str] = None
    pr_files: Optional[List] = None
    file_count: int = 0
    additions: int = 0
    deletions: int = 0
    pr_context: Optional[str] = None  # Formatted context for LLM
    owner: Optional[str] = None
    repo: Optional[str] = None
    pr_number: Optional[str] = None
    error_message: Optional[str] = None
    fetched_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            'success': self.success,
            'pr_url': self.pr_url,
        }
        
        if self.pr_title:
            result['pr_title'] = self.pr_title
        if self.pr_body:
            result['pr_body'] = self.pr_body
        if self.file_count:
            result['file_count'] = self.file_count
        if self.additions:
            result['additions'] = self.additions
        if self.deletions:
            result['deletions'] = self.deletions
        if self.pr_context:
            result['pr_context'] = self.pr_context
        if self.owner:
            result['owner'] = self.owner
        if self.repo:
            result['repo'] = self.repo
        if self.pr_number:
            result['pr_number'] = self.pr_number
        if self.error_message:
            result['error_message'] = self.error_message
            
        return result
    
    def is_valid(self) -> bool:
        """Check if PR data was successfully fetched."""
        return self.success and self.pr_title is not None


@dataclass
class ApprovalResult:
    """Immutable data model for approval operation results."""
    success: bool
    repo: str
    pr_number: int
    message: str
    pr_title: Optional[str] = None
    pr_author: Optional[str] = None
    review_id: Optional[int] = None
    review_url: Optional[str] = None
    error: Optional[str] = None
    skipped: bool = False
    reason: Optional[str] = None
    already_approved: bool = False
    pr_data: Optional[PRData] = None
    processed_at: datetime = field(default_factory=datetime.now)

    def is_approved(self) -> bool:
        """Check if PR was successfully approved."""
        return self.success and not self.skipped and not self.already_approved

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            'success': self.success,
            'repo': self.repo,
            'pr_number': self.pr_number,
            'message': self.message,
        }

        if self.pr_title:
            result['pr_title'] = self.pr_title
        if self.pr_author:
            result['pr_author'] = self.pr_author
        if self.review_id:
            result['review_id'] = self.review_id
        if self.review_url:
            result['review_url'] = self.review_url
        if self.error:
            result['error'] = self.error
        if self.skipped:
            result['skipped'] = self.skipped
        if self.reason:
            result['reason'] = self.reason
        if self.already_approved:
            result['already_approved'] = self.already_approved
        if self.pr_data:
            result['pr_data'] = {
                'title': self.pr_data.title,
                'user': self.pr_data.user,
                'state': self.pr_data.state,
                'labels': self.pr_data.labels,
                'changed_files': self.pr_data.changed_files,
                'mergeable_state': self.pr_data.mergeable_state,
            }

        return result
```


---

### 3.5 Data Models (`models/rca_models.py`)

```python
"""
Data models for RCA Automation Service
"""

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime


@dataclass
class GitHubPRSummary:
    """Summary of a GitHub Pull Request."""
    url: str
    title: Optional[str] = None
    summary: Optional[str] = None
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    success: bool = False
    error_message: Optional[str] = None


@dataclass
class JiraIssueSummary:
    """Summary of Jira issue content."""
    summary: str
    description_summary: Optional[str] = None
    comment_count: int = 0
    success: bool = False
    error_message: Optional[str] = None


@dataclass
class RCAGenerationResult:
    """Result of RCA generation for a single issue."""
    issue_key: str
    success: bool
    rca_content: Optional[str] = None
    pr_urls: List[str] = field(default_factory=list)
    processing_time_seconds: float = 0.0
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class RCABatchResult:
    """Result of batch RCA generation."""
    total_issues: int
    successful_count: int
    failed_count: int
    results: List[RCAGenerationResult]
    processing_time_seconds: float = 0.0
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    
    def get_successful_results(self) -> List[RCAGenerationResult]:
        """Get list of successful results."""
        return [r for r in self.results if r.success]
    
    def get_failed_results(self) -> List[RCAGenerationResult]:
        """Get list of failed results."""
        return [r for r in self.results if not r.success]
```

---

## 4. API Endpoints


---

## 5. API Endpoints

### 5.1 Create New Views File (`qm_app/views/rca_views/rca_automation_views.py`)

```python
"""
RCA Automation API Views

Provides REST API endpoints for generating and updating RCA content.
"""

from django.http import JsonResponse
from django.core.exceptions import ValidationError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from asgiref.sync import async_to_sync

import json
import uuid
import asyncio
import threading
from typing import Dict, Any

from qm_app.utils.logger import jira_logger
from qm_app.services.rca_automation_service.rca_automation_service import RCAAutomationService

logger = jira_logger

# Task status storage (similar to customer_defect_views.py pattern)
_task_results = {}
_task_status = {}


def _store_task_status(task_id, status, progress=0, message='', error=None):
    """Store task status."""
    status_data = {
        'status': status,
        'progress': progress,
        'message': message,
        'error': error
    }
    _task_status[task_id] = status_data


def _store_task_result(task_id, result_data):
    """Store task result."""
    _task_results[task_id] = result_data


def _get_task_status(task_id):
    """Retrieve task status."""
    return _task_status.get(task_id)


def _get_task_result(task_id):
    """Retrieve task result."""
    return _task_results.get(task_id)


@api_view(['POST'])
@permission_classes([AllowAny])
async def generate_rca_single(request):
    """
    Generate RCA for a single issue.
    
    POST /api/jira/rca/generate
    
    Request Body:
    {
        "issue_key": "BCVE-5106"
    }
    
    Response:
    {
        "success": true,
        "issue_key": "BCVE-5106",
        "rca_content": "RCA: ...",
        "pr_urls": ["https://github.com/..."],
        "processing_time_seconds": 3.5
    }
    """
    try:
        data = json.loads(request.body)
        issue_key = data.get('issue_key')
        
        if not issue_key:
            return JsonResponse({
                'success': False,
                'error': 'Missing required parameter: issue_key'
            }, status=400)
        
        # Generate RCA
        rca_service = RCAAutomationService()
        result = await rca_service.generate_rca_for_issue_async(issue_key)
        
        if result.success:
            return JsonResponse({
                'success': True,
                'issue_key': result.issue_key,
                'rca_content': result.rca_content,
                'pr_urls': result.pr_urls,
                'processing_time_seconds': result.processing_time_seconds
            })
        else:
            return JsonResponse({
                'success': False,
                'issue_key': result.issue_key,
                'error': result.error_message
            }, status=500)
            
    except Exception as e:
        logger.error(f"Error generating RCA: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@api_view(['POST'])
@permission_classes([AllowAny])
def generate_rca_batch(request):
    """
    Generate RCA for multiple issues (batch).
    
    POST /api/jira/rca/generate-batch
    
    Request Body:
    {
        "issue_keys": ["BCVE-5106", "BCED-1559", ...]
    }
    
    Response:
    {
        "success": true,
        "task_id": "uuid",
        "status": "started",
        "message": "Processing started",
        "total_issues": 10
    }
    """
    try:
        data = json.loads(request.body)
        issue_keys = data.get('issue_keys', [])
        
        if not issue_keys:
            return JsonResponse({
                'success': False,
                'error': 'Missing required parameter: issue_keys'
            }, status=400)
        
        # Generate task ID
        task_id = str(uuid.uuid4())
        
        def run_batch_processing():
            try:
                _store_task_status(
                    task_id,
                    'running',
                    0,
                    'Starting batch RCA generation...'
                )
                
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                try:
                    rca_service = RCAAutomationService()
                    
                    # Progress callback
                    def progress_callback(processed, total, current_key):
                        progress = int((processed / total) * 100)
                        _store_task_status(
                            task_id,
                            'running',
                            progress,
                            f'Processing {current_key} ({processed}/{total})'
                        )
                    
                    # Run batch generation
                    async def run():
                        return await rca_service.generate_rca_for_issues_async(
                            issue_keys,
                            progress_callback=progress_callback
                        )
                    
                    batch_result = loop.run_until_complete(run())
                    
                    # Prepare result data
                    result_data = {
                        'task_id': task_id,
                        'total_issues': batch_result.total_issues,
                        'successful_count': batch_result.successful_count,
                        'failed_count': batch_result.failed_count,
                        'processing_time_seconds': batch_result.processing_time_seconds,
                        'results': [
                            {
                                'issue_key': r.issue_key,
                                'success': r.success,
                                'rca_content': r.rca_content,
                                'pr_urls': r.pr_urls,
                                'error_message': r.error_message
                            }
                            for r in batch_result.results
                        ]
                    }
                    
                    _store_task_result(task_id, result_data)
                    _store_task_status(
                        task_id,
                        'completed',
                        100,
                        'Batch processing completed'
                    )
                    
                finally:
                    loop.close()
                    
            except Exception as e:
                logger.error(f"Batch processing failed: {str(e)}", exc_info=True)
                _store_task_status(
                    task_id,
                    'failed',
                    0,
                    'Processing failed',
                    str(e)
                )
        
        # Start processing in background thread
        thread = threading.Thread(target=run_batch_processing)
        thread.daemon = True
        thread.start()
        
        return JsonResponse({
            'success': True,
            'status': 'started',
            'task_id': task_id,
            'message': 'Batch RCA generation started',
            'total_issues': len(issue_keys)
        }, status=202)
        
    except Exception as e:
        logger.error(f"Error starting batch RCA generation: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_batch_status(request, task_id):
    """
    Get batch processing status.
    
    GET /api/jira/rca/batch-status/{task_id}
    
    Response:
    {
        "success": true,
        "status": "running|completed|failed",
        "progress": 50,
        "message": "Processing BCVE-5106 (5/10)",
        "result": {...}  // Only when completed
    }
    """
    try:
        status_data = _get_task_status(task_id)
        
        if not status_data:
            return JsonResponse({
                'success': False,
                'status': 'not_found',
                'message': 'Task not found'
            }, status=404)
        
        response = {
            'success': True,
            'status': status_data['status'],
            'progress': status_data.get('progress', 0),
            'message': status_data.get('message', ''),
        }
        
        if status_data.get('error'):
            response['error'] = status_data['error']
        
        if status_data['status'] == 'completed':
            result_data = _get_task_result(task_id)
            if result_data:
                response['result'] = result_data
        
        return JsonResponse(response)
        
    except Exception as e:
        logger.error(f"Error getting batch status: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'status': 'error',
            'message': str(e)
        }, status=500)


@api_view(['POST'])
@permission_classes([AllowAny])
async def update_jira_issues(request):
    """
    Update Jira issues with RCA content.
    
    POST /api/jira/rca/update
    
    Request Body:
    {
        "updates": [
            {
                "issue_key": "BCVE-5106",
                "rca_content": "RCA: ..."
            },
            ...
        ]
    }
    
    Response:
    {
        "success": true,
        "updated_count": 8,
        "failed_count": 2,
        "results": [...]
    }
    """
    try:
        data = json.loads(request.body)
        updates = data.get('updates', [])
        
        if not updates:
            return JsonResponse({
                'success': False,
                'error': 'Missing required parameter: updates'
            }, status=400)
        
        rca_service = RCAAutomationService()
        results = []
        
        # Update issues in batch
        batch_results = await rca_service.update_jira_issue_status_batch_async(updates)
        
        # Format results
        for update in updates:
            issue_key = update.get('issue_key')
            if not issue_key:
                continue
                
            success = batch_results.get(issue_key, False)
            results.append({
                'issue_key': issue_key,
                'success': success
            })
        
        updated_count = sum(1 for r in results if r['success'])
        failed_count = len(results) - updated_count
        
        return JsonResponse({
            'success': True,
            'updated_count': updated_count,
            'failed_count': failed_count,
            'results': results
        })
        
    except Exception as e:
        logger.error(f"Error updating Jira issues: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
```

### 5.2 Create URL Configuration (`qm_app/urls/rca_automation_urls.py`)

```python
"""
URL Configuration for RCA Automation API
"""

from django.urls import path
from qm_app.views.rca_views import rca_automation_views

urlpatterns = [
    # Generate RCA
    path(
        'generate/',
        rca_automation_views.generate_rca_single,
        name='rca_generate_single'
    ),
    path(
        'generate-batch/',
        rca_automation_views.generate_rca_batch,
        name='rca_generate_batch'
    ),
    
    # Batch status
    path(
        'batch-status/<str:task_id>/',
        rca_automation_views.get_batch_status,
        name='rca_batch_status'
    ),
    
    # Update Jira
    path(
        'update/',
        rca_automation_views.update_jira_issues,
        name='rca_update_jira'
    ),
]
```

### 5.3 Update Main URLs (`quality_management/urls.py`)

Add to urlpatterns:

```python
# RCA Automation
path('api/jira/rca/', include('qm_app.urls.rca_automation_urls')),
```

---

## 6. Frontend Implementation

### 6.1 Update Customer Defects HTML

Modify `templates/jira/customer_defects.html` - Requires RCA Tab section:

```html
<!-- Requires RCA Tab -->
<div class="tab-pane fade" id="requires_rca-panel" role="tabpanel">
    <div class="table-controls mb-3">
        <div class="d-flex justify-content-between align-items-center">
            <div>
                <button class="btn btn-sm btn-primary" id="updateAllRcaBtn">
                    <i class="fas fa-refresh"></i> Update All Selected
                </button>
                <span class="text-muted ms-2" id="selectedRcaCount">0 selected</span>
            </div>
            <div>
                <button class="btn btn-sm btn-success" onclick="customerDefectApp.exportResults('requires_rca')">
                    <i class="fas fa-file-excel"></i> Export
                </button>
            </div>
        </div>
    </div>
    
    <div class="table-responsive">
        <table class="table table-hover defect-table" id="defectsTable-requires_rca">
            <thead>
                <tr>
                    <th style="width: 40px;">
                        <input type="checkbox" id="selectAllRca" class="form-check-input">
                    </th>
                    <th>Issue Key</th>
                    <th>Summary</th>
                    <th>Category</th>
                    <th>Priority</th>
                    <th>Status</th>
                    <th>Proposed Owner</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody></tbody>
        </table>
    </div>
</div>

<!-- RCA Generation Modal -->
<div class="modal fade" id="rcaGenerationModal" tabindex="-1">
    <div class="modal-dialog modal-xl">
        <div class="modal-content">
            <div class="modal-header">
                <h5 class="modal-title">
                    <i class="fas fa-robot"></i> Generated RCA Content
                </h5>
                <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body">
                <!-- Single issue RCA editor -->
                <div id="singleRcaEditor" style="display: none;">
                    <div class="mb-3">
                        <label class="form-label"><strong>Issue:</strong></label>
                        <div id="rcaIssueKey" class="form-control-plaintext"></div>
                    </div>
                    <div class="mb-3">
                        <label for="rcaContentEditor" class="form-label"><strong>RCA Content:</strong></label>
                        <textarea 
                            class="form-control" 
                            id="rcaContentEditor" 
                            rows="10"
                            placeholder="Generated RCA content will appear here..."
                        ></textarea>
                        <small class="form-text text-muted">You can edit the generated content before updating Jira</small>
                    </div>
                </div>
                
                <!-- Batch RCA editor -->
                <div id="batchRcaEditor" style="display: none;">
                    <div class="alert alert-info">
                        <i class="fas fa-info-circle"></i>
                        Review and edit RCA content for each issue below. Click "Update All" to save to Jira.
                    </div>
                    <div id="batchRcaList"></div>
                </div>
                
                <!-- Progress indicator -->
                <div id="rcaProgressIndicator" style="display: none;">
                    <div class="text-center py-4">
                        <div class="spinner-border text-primary mb-3" role="status">
                            <span class="visually-hidden">Loading...</span>
                        </div>
                        <div id="rcaProgressText">Generating RCA content...</div>
                        <div class="progress mt-3" style="height: 20px;">
                            <div 
                                class="progress-bar progress-bar-striped progress-bar-animated" 
                                id="rcaProgressBar" 
                                role="progressbar" 
                                style="width: 0%"
                            ></div>
                        </div>
                    </div>
                </div>
            </div>
            <div class="modal-footer">
                <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                <button type="button" class="btn btn-primary" id="updateRcaBtn">
                    <span class="btn-text">Update Jira</span>
                    <span class="spinner-border spinner-border-sm d-none" role="status"></span>
                </button>
            </div>
        </div>
    </div>
</div>
```

### 6.2 Update Customer Defects JavaScript

Add to `static/jira/js/customer_defects.js`:

```javascript
/**
 * RCA Automation functionality
 */

// Add to CustomerDefectAnalyzer class initialization
init() {
    // ... existing code ...
    this.selectedRcaIssues = new Set();
    this.setupRcaEventListeners();
}

setupRcaEventListeners() {
    // Select all checkbox
    const selectAllRca = document.getElementById('selectAllRca');
    if (selectAllRca) {
        selectAllRca.addEventListener('change', (e) => {
            this.toggleSelectAllRca(e.target.checked);
        });
    }
    
    // Update all button
    const updateAllBtn = document.getElementById('updateAllRcaBtn');
    if (updateAllBtn) {
        updateAllBtn.addEventListener('click', () => {
            this.updateAllRca();
        });
    }
    
    // Update RCA button in modal
    const updateRcaBtn = document.getElementById('updateRcaBtn');
    if (updateRcaBtn) {
        updateRcaBtn.addEventListener('click', () => {
            this.saveRcaToJira();
        });
    }
}

createDefectRow(defect, includeCategory = true) {
    const row = document.createElement('tr');
    row.dataset.issueKey = defect.issue_key;
    
    // Check if this is requires_rca category
    const isRcaCategory = defect.category === 'requires_rca';
    
    let html = '';
    
    // Add checkbox column for RCA tab
    if (isRcaCategory) {
        html += `
            <td>
                <input 
                    type="checkbox" 
                    class="form-check-input rca-checkbox" 
                    data-issue-key="${defect.key || defect.issue_key}"
                    onchange="customerDefectApp.toggleRcaIssueSelection(this)"
                >
            </td>
        `;
    }
    
    html += `
        <td>
            <a href="${defect.url || 'https://strategyagile.atlassian.net/browse/' + defect.key}" 
               target="_blank" class="issue-key">
                ${defect.key || defect.issue_key}
            </a>
        </td>
        <td>
            <div class="text-truncate" style="max-width: 600px;" title="${this.escapeHtml(defect.summary || '')}">
                ${this.escapeHtml(defect.summary || 'No summary')}
            </div>
        </td>
        <td>
            <span class="badge category-badge category-${defect.category}">
                ${this.formatCategoryName(defect.category)}
            </span>
        </td>
        <td>${this.createPriorityBadge(defect.priority)}</td>
        <td>
            <span class="badge status-badge status-${this.slugify(defect.status || 'unknown')}">
                ${defect.status || 'Unknown'}
            </span>
        </td>
        <td>${this.createProposedOwnerDisplay(defect.new_proposed_owner || defect.proposed_owner)}</td>
        <td>
            <div class="btn-group btn-group-sm" role="group">
                <button class="btn btn-outline-primary btn-action" 
                        onclick="customerDefectApp.viewDefectDetails('${defect.key || defect.issue_key}')"
                        title="View Details">
                    <i class="fas fa-eye"></i>
                </button>
                ${isRcaCategory ? `
                    <button class="btn btn-outline-success btn-action" 
                            onclick="customerDefectApp.generateRcaSingle('${defect.key || defect.issue_key}')"
                            title="Generate RCA">
                        <i class="fas fa-robot"></i>
                    </button>
                ` : ''}
                <button class="btn btn-outline-secondary btn-action" 
                        onclick="customerDefectApp.editDefectOwner('${defect.key || defect.issue_key}', '${this.escapeHtml(defect.new_proposed_owner || defect.proposed_owner || 'Not Assigned')}')"
                        title="Edit Owner">
                    <i class="fas fa-edit"></i>
                </button>
            </div>
        </td>
    `;
    
    row.innerHTML = html;
    return row;
}

toggleRcaIssueSelection(checkbox) {
    const issueKey = checkbox.dataset.issueKey;
    if (checkbox.checked) {
        this.selectedRcaIssues.add(issueKey);
    } else {
        this.selectedRcaIssues.delete(issueKey);
    }
    this.updateSelectedRcaCount();
}

toggleSelectAllRca(checked) {
    const checkboxes = document.querySelectorAll('.rca-checkbox');
    checkboxes.forEach(cb => {
        cb.checked = checked;
        this.toggleRcaIssueSelection(cb);
    });
}

updateSelectedRcaCount() {
    const countEl = document.getElementById('selectedRcaCount');
    if (countEl) {
        countEl.textContent = `${this.selectedRcaIssues.size} selected`;
    }
}

async generateRcaSingle(issueKey) {
    try {
        this.addConsoleMessage(`Generating RCA for ${issueKey}...`, 'info');
        
        // Show modal with progress
        const modal = new bootstrap.Modal(document.getElementById('rcaGenerationModal'));
        modal.show();
        
        document.getElementById('singleRcaEditor').style.display = 'none';
        document.getElementById('batchRcaEditor').style.display = 'none';
        document.getElementById('rcaProgressIndicator').style.display = 'block';
        document.getElementById('rcaProgressText').textContent = `Generating RCA for ${issueKey}...`;
        
        // Call API
        const response = await fetch('/api/jira/rca/generate/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCSRFToken()
            },
            body: JSON.stringify({ issue_key: issueKey })
        });
        
        const data = await response.json();
        
        if (data.success) {
            // Hide progress, show editor
            document.getElementById('rcaProgressIndicator').style.display = 'none';
            document.getElementById('singleRcaEditor').style.display = 'block';
            
            document.getElementById('rcaIssueKey').textContent = issueKey;
            document.getElementById('rcaContentEditor').value = data.rca_content;
            
            // Store for later update
            this.currentRcaData = {
                mode: 'single',
                issue_key: issueKey,
                rca_content: data.rca_content
            };
            
            this.addConsoleMessage(`RCA generated successfully for ${issueKey}`, 'success');
        } else {
            this.showAlert(`Failed to generate RCA: ${data.error}`, 'danger');
            modal.hide();
        }
    } catch (error) {
        console.error('Error generating RCA:', error);
        this.showAlert('Error generating RCA', 'danger');
    }
}

async updateAllRca() {
    if (this.selectedRcaIssues.size === 0) {
        this.showAlert('Please select at least one issue', 'warning');
        return;
    }
    
    try {
        const issueKeys = Array.from(this.selectedRcaIssues);
        this.addConsoleMessage(
            `Starting batch RCA generation for ${issueKeys.length} issues...`,
            'info'
        );
        
        // Show modal with progress
        const modal = new bootstrap.Modal(document.getElementById('rcaGenerationModal'));
        modal.show();
        
        document.getElementById('singleRcaEditor').style.display = 'none';
        document.getElementById('batchRcaEditor').style.display = 'none';
        document.getElementById('rcaProgressIndicator').style.display = 'block';
        document.getElementById('rcaProgressText').textContent = 'Starting batch processing...';
        
        // Start batch processing
        const response = await fetch('/api/jira/rca/generate-batch/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCSRFToken()
            },
            body: JSON.stringify({ issue_keys: issueKeys })
        });
        
        const data = await response.json();
        
        if (data.success) {
            this.currentBatchTaskId = data.task_id;
            this.pollBatchRcaStatus(data.task_id);
        } else {
            this.showAlert(`Failed to start batch processing: ${data.error}`, 'danger');
            modal.hide();
        }
    } catch (error) {
        console.error('Error starting batch RCA generation:', error);
        this.showAlert('Error starting batch processing', 'danger');
    }
}

async pollBatchRcaStatus(taskId) {
    try {
        const response = await fetch(`/api/jira/rca/batch-status/${taskId}/`);
        const data = await response.json();
        
        if (data.success) {
            // Update progress
            document.getElementById('rcaProgressBar').style.width = `${data.progress}%`;
            document.getElementById('rcaProgressText').textContent = data.message;
            
            if (data.status === 'completed') {
                // Show results
                this.displayBatchRcaResults(data.result);
            } else if (data.status === 'failed') {
                this.showAlert(`Batch processing failed: ${data.error}`, 'danger');
                bootstrap.Modal.getInstance(document.getElementById('rcaGenerationModal')).hide();
            } else {
                // Continue polling
                setTimeout(() => this.pollBatchRcaStatus(taskId), 2000);
            }
        }
    } catch (error) {
        console.error('Error polling batch status:', error);
    }
}

displayBatchRcaResults(result) {
    // Hide progress, show batch editor
    document.getElementById('rcaProgressIndicator').style.display = 'none';
    document.getElementById('batchRcaEditor').style.display = 'block';
    
    const batchList = document.getElementById('batchRcaList');
    batchList.innerHTML = '';
    
    result.results.forEach((item, index) => {
        const itemDiv = document.createElement('div');
        itemDiv.className = 'card mb-3';
        
        const statusBadge = item.success 
            ? '<span class="badge bg-success">Success</span>'
            : '<span class="badge bg-danger">Failed</span>';
        
        itemDiv.innerHTML = `
            <div class="card-header d-flex justify-content-between align-items-center">
                <h6 class="mb-0">${item.issue_key}</h6>
                ${statusBadge}
            </div>
            <div class="card-body">
                ${item.success ? `
                    <textarea 
                        class="form-control batch-rca-content" 
                        data-issue-key="${item.issue_key}"
                        rows="6"
                    >${item.rca_content}</textarea>
                ` : `
                    <div class="alert alert-danger mb-0">
                        <i class="fas fa-exclamation-triangle"></i>
                        ${item.error_message}
                    </div>
                `}
            </div>
        `;
        
        batchList.appendChild(itemDiv);
    });
    
    // Store for later update
    this.currentRcaData = {
        mode: 'batch',
        results: result.results
    };
    
    this.addConsoleMessage(
        `Batch RCA generation completed: ${result.successful_count} successful, ${result.failed_count} failed`,
        'success'
    );
}

async saveRcaToJira() {
    try {
        const btnText = document.querySelector('#updateRcaBtn .btn-text');
        const spinner = document.querySelector('#updateRcaBtn .spinner-border');
        
        btnText.textContent = 'Updating...';
        spinner.classList.remove('d-none');
        document.getElementById('updateRcaBtn').disabled = true;
        
        let updates = [];
        
        if (this.currentRcaData.mode === 'single') {
            updates.push({
                issue_key: this.currentRcaData.issue_key,
                rca_content: document.getElementById('rcaContentEditor').value
            });
        } else {
            // Batch mode
            const textareas = document.querySelectorAll('.batch-rca-content');
            textareas.forEach(textarea => {
                updates.push({
                    issue_key: textarea.dataset.issueKey,
                    rca_content: textarea.value
                });
            });
        }
        
        // Call update API
        const response = await fetch('/api/jira/rca/update/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCSRFToken()
            },
            body: JSON.stringify({ updates })
        });
        
        const data = await response.json();
        
        if (data.success) {
            this.showAlert(
                `Successfully updated ${data.updated_count} issue(s)`,
                'success'
            );
            
            // Close modal
            bootstrap.Modal.getInstance(document.getElementById('rcaGenerationModal')).hide();
            
            // Clear selection
            this.selectedRcaIssues.clear();
            document.querySelectorAll('.rca-checkbox').forEach(cb => cb.checked = false);
            this.updateSelectedRcaCount();
            
            this.addConsoleMessage(
                `Updated ${data.updated_count} issue(s) with RCA content`,
                'success'
            );
        } else {
            this.showAlert(`Failed to update Jira: ${data.error}`, 'danger');
        }
    } catch (error) {
        console.error('Error updating Jira:', error);
        this.showAlert('Error updating Jira issues', 'danger');
    } finally {
        const btnText = document.querySelector('#updateRcaBtn .btn-text');
        const spinner = document.querySelector('#updateRcaBtn .spinner-border');
        
        btnText.textContent = 'Update Jira';
        spinner.classList.add('d-none');
        document.getElementById('updateRcaBtn').disabled = false;
    }
}
```

### 6.3 Update CSS for RCA Features

Add to `static/jira/css/customer_defects.css`:

```css
/* RCA Automation Styles */
.rca-checkbox {
    cursor: pointer;
}

#rcaProgressIndicator {
    min-height: 200px;
}

.batch-rca-content {
    font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
    font-size: 13px;
}

.card-header h6 {
    font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
}

/* Progress bar animation */
@keyframes pulse {
    0%, 100% {
        opacity: 1;
    }
    50% {
        opacity: 0.5;
    }
}

.progress-bar-animated {
    animation: pulse 1.5s ease-in-out infinite;
}
```

---

## 7. Prompt Templates

Create `qm_app/services/prompt_templates/prompt_template_files/rca_automation.yaml`:

```yaml
content:
  - name: github-pr-summary
    content: |
      You are a technical analyst reviewing a GitHub Pull Request. Summarize the following PR in 2-3 sentences, focusing on:
      1. What problem it solves
      2. Key changes made
      3. Impact on the codebase
      
      Pull Request Context:
      {pr_context}
      
      Summary:

  - name: jira-issue-summary
    content: |
      You are a quality analyst reviewing a Jira issue. Summarize the following issue in 2-3 sentences, focusing on:
      1. The core problem or defect
      2. Key findings from comments
      3. Impact on users or system
      
      Issue Context:
      {issue_context}
      
      Summary:

  - name: rca-generation
    content: |
      You are a quality engineer writing a Root Cause Analysis (RCA) for a customer defect. 
      
      Based on the following information, generate a concise RCA statement in 2-3 sentences:
      
      {combined_context}
      
      Requirements:
      - Start with "RCA:"
      - Be specific and factual
      - Mention if it's a regression or new functionality issue
      - For Test script automation part, if there is any pr relates to adding automation, mark it as Automated with pr url. Otherwise, mark it as Unknown
      - Keep it professional and concise
      
      Example format:
      "RCA: this defect is not regression but functionality missing case. And in the case, the customer requests the support of "Finding Dependency" in the new features. We added the support, the automation will also be added in US634629: Test Script automation for DE309271 and DE334808"
      
      RCA:
```

---

## 8. Testing Strategy

### 8.1 Unit Tests

Create `qm_app/services/rca_automation_service/tests/test_rca_automation_service.py`:

```python
"""
Unit tests for RCA Automation Service
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock

from qm_app.services.rca_automation_service.rca_automation_service import RCAAutomationService
from qm_app.services.rca_automation_service.models.rca_models import (
    RCAGenerationResult,
    RCABatchResult,
    GitHubPRSummary,
    JiraIssueSummary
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
```

### 8.2 Integration Tests

Create `qm_app/services/rca_automation_service/tests/test_rca_integration.py`:

```python
"""
Integration tests for RCA Automation
"""

import pytest
from django.test import TestCase
from django.test.client import Client


class RCAAutomationIntegrationTest(TestCase):
    """Integration tests for RCA automation APIs."""
    
    def setUp(self):
        """Set up test client."""
        self.client = Client()
    
    def test_generate_rca_single_endpoint(self):
        """Test single RCA generation endpoint."""
        response = self.client.post(
            '/api/jira/rca/generate/',
            data={'issue_key': 'BCVE-5106'},
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get('success'))
    
    def test_generate_rca_batch_endpoint(self):
        """Test batch RCA generation endpoint."""
        response = self.client.post(
            '/api/jira/rca/generate-batch/',
            data={'issue_keys': ['BCVE-1', 'BCVE-2']},
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 202)
        data = response.json()
        self.assertTrue(data.get('success'))
        self.assertIn('task_id', data)
```

---

## 9. Configuration

### 9.1 Settings Configuration

Add to `quality_management/settings.py`:

```python
# RCA Automation Settings
RCA_AUTOMATION = {
    # LLM settings for RCA generation
    'LLM_MODEL': 'gpt-4',
    'LLM_TEMPERATURE': 0.2,
    'LLM_MAX_TOKENS': 500,
    
    # Processing settings
    'BATCH_SIZE': 5,  # Number of issues to process concurrently
    'MAX_PR_FILES_TO_ANALYZE': 20,  # Limit PR file analysis
    'MAX_COMMENTS_TO_ANALYZE': 10,  # Limit comment analysis
    
    # Jira field mapping
    'JIRA_RCA_FIELD': 'customfield_xxxxx',  # Update with actual field ID
    
    # Timeout settings
    'GENERATION_TIMEOUT_SECONDS': 30,
    'BATCH_TIMEOUT_SECONDS': 300,
}
```

---

## 10. Deployment & Rollout

### 10.1 Deployment Steps

1. **Code Deployment**
   ```bash
   # Deploy service code
   git pull origin main
   
   # Install dependencies
   pip install -r requirements.txt
   
   # Run migrations (if any)
   python manage.py migrate
   
   # Collect static files
   python manage.py collectstatic --noinput
   
   # Restart services
   systemctl restart qanalyst
   ```

2. **Configuration**
   - Update Jira field mapping in settings
   - Verify GitHub token has PR read access
   - Test LLM service connectivity

3. **Testing**
   ```bash
   # Run tests
   python manage.py test qm_app.services.rca_automation_service
   ```

### 10.2 Rollout Plan

**Phase 1: Internal Testing (Week 1)**
- Deploy to staging environment
- Test with 5-10 real issues
- Validate RCA quality with team

**Phase 2: Limited Release (Week 2)**
- Enable for "Requires RCA" category only
- Monitor usage and errors
- Collect user feedback

**Phase 3: Full Release (Week 3)**
- Enable batch processing
- Full UI integration
- Documentation and training

---

## 11. Monitoring & Maintenance

### 11.1 Metrics to Track

- **Usage Metrics**
  - Number of RCA generations per day
  - Batch vs single processing ratio
  - Average processing time per issue

- **Quality Metrics**
  - Success rate (successful/failed generations)
  - User edit rate (how often users modify generated content)
  - Jira update success rate

- **Performance Metrics**
  - LLM API response time
  - GitHub API response time
  - End-to-end processing time

### 11.2 Error Handling

- All errors logged to `logs/jira_service.log`
- Failed issues tracked in batch results
- User-friendly error messages in UI
- Retry logic for transient failures

---

## 12. Future Enhancements

1. **Machine Learning Improvements**
   - Fine-tune LLM on historical RCA data
   - Learn from user edits to improve quality

2. **Additional Features**
   - Auto-detect related issues
   - Suggest preventive actions
   - Integration with Confluence for RCA documentation

3. **Performance Optimization**
   - Cache GitHub PR summaries
   - Parallel processing improvements
   - Real-time status updates via WebSocket

---

## 13. Appendix

### 13.1 API Reference Summary

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/jira/rca/generate/` | POST | Generate RCA for single issue |
| `/api/jira/rca/generate-batch/` | POST | Start batch RCA generation |
| `/api/jira/rca/batch-status/<task_id>/` | GET | Poll batch processing status |
| `/api/jira/rca/update/` | POST | Update Jira issues with RCA content |

### 13.2 Example RCA Output

```
RCA: this defect is not regression but functionality missing case. The customer 
requested support for "Finding Dependency" in the new features. We added the 
support in PR #12345, and the automation will also be added in US634629: Test 
Script automation for DE309271 and DE334808.
```

### 13.3 Dependencies

- **Python Packages**
  - `langchain-openai`: LLM integration
  - `PyGithub`: GitHub API client
  - `jira`: Jira API client
  - `asyncio`: Async processing

- **External Services**
  - Azure OpenAI (LLM)
  - GitHub API
  - Jira API

---

**Document Version**: 1.0  
**Last Updated**: 2025-11-21  
**Author**: AI Assistant  
**Status**: Ready for Implementation

