"""
Jira Content Service - Specialized service for content extraction and summarization.

This service extends JiraService to provide content extraction and summarization
capabilities for Jira issues, including descriptions, comments, and associated GitHub PRs.
"""

from typing import List, Optional, Callable, Awaitable
import asyncio
import time


import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.services.jira_service.jira_service import JiraService
from qm_app.services.jira_service.models.jira_content_models import (
    JiraContentExtraction,
    JiraContentSummary,
    BatchExtractionResult,
    BatchSummarizationResult
)
from qm_app.services.jira_service.models.jira_issue_model import JiraComment
from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.github_pr_summarization_service import GitHubPRSummarizationService
from qm_app.services.github_service.models.models import GitHubPRContentSummary
from qm_app.utils.logger import app_logger as logger


# Type aliases for callbacks
ProgressCallback = Callable[[int, int, str], None]
AsyncProgressCallback = Callable[[int, int, str], Awaitable[None]]


class JiraContentService(JiraService):
    """
    Specialized Jira service for content extraction and summarization.

    Inherits all base Jira API functionality from JiraService and adds
    specialized methods for extracting and summarizing Jira issue content,
    including descriptions, comments, and associated GitHub PRs.

    Attributes:
        Inherits all attributes from JiraService including:
        - cache_config: Cache configuration
        - jira_client: Jira API client connection
        - llm_service: LLM service for content summarization
        - prompt_service: Prompt template service for LLM prompts

    Example:
        >>> from qm_app.services.jira_service.jira_content_service import JiraContentService
        >>> service = JiraContentService()
        >>> result = await service.extract_jira_content_async("BCVE-5106")
    """

    def __init__(self, cache_key_prefix: str = "jira:content:v0", cache_config=None,
                 llm_service=None, prompt_service=None):
        """
        Initialize JiraContentService.

        Args:
            cache_key_prefix: Cache key prefix for content-specific caching
            cache_config: Optional cache configuration (inherits from parent if None)
            llm_service: Optional LLMService instance (created if None)
            prompt_service: Optional PromptTemplateService instance (created if None)
        """
        super().__init__(cache_key_prefix=cache_key_prefix, cache_config=cache_config)

        # Initialize LLM and prompt services for summarization
        from qm_app.services.llm.llm_service import LLMService
        from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService

        self.llm_service = llm_service or LLMService()
        self.prompt_service = prompt_service or PromptTemplateService()

    async def extract_jira_content_async(
        self,
        issue_key: str,
        fetch_comments: bool = True,
        extract_prs: bool = True
    ) -> JiraContentExtraction:
        """
        Extract content from a single Jira issue.

        Instance method that fetches Jira issue data and extracts
        relevant content including description, comments, and PR URLs.
        Uses inherited get_issue_data_async() method from JiraService.

        Args:
            issue_key: Jira issue key (e.g., 'BCVE-5106')
            fetch_comments: Whether to fetch comments
            extract_prs: Whether to extract GitHub PR URLs from comments

        Returns:
            JiraContentExtraction with extracted content

        Example:
            >>> from qm_app.services.jira_service.jira_content_service import JiraContentService
            >>> service = JiraContentService()
            >>> result = await service.extract_jira_content_async(
            ...     issue_key="BCVE-5106"
            ... )
            >>> print(f"Extracted {len(result.comments)} comments")
        """
        try:
            # Use inherited method to fetch issue data
            from qm_app.services.jira_service.models.jira_search_model import JiraFetchOptions
            jira_issue = await self.get_issue_data_async(
                issue_key=issue_key,
                options=JiraFetchOptions(comments=fetch_comments)
            )

            if not jira_issue:
                return JiraContentExtraction(
                    issue_key=issue_key,
                    summary="",
                    description="",
                    comments=[],
                    pr_urls=[],
                    success=False,
                    error_message=f"Issue {issue_key} not found"
                )

            # Extract PR URLs from comments if requested
            pr_urls = []
            if extract_prs and jira_issue.comments:
                pr_urls = GitHubPRService.extract_github_prs_from_comments(
                    jira_issue.comments
                )

            # === ENHANCED: Include all issue metadata ===
            return JiraContentExtraction(
                issue_key=jira_issue.key,
                summary=jira_issue.summary,
                description=jira_issue.description_text,
                comments=jira_issue.comments,
                pr_urls=pr_urls,
                success=True,
                # New fields
                status=jira_issue.status,
                priority=jira_issue.priority,
                assignee=jira_issue.assignee,
                reporter=jira_issue.reporter,
                fix_versions=list(jira_issue.fixVersions) if jira_issue.fixVersions else [],
                labels=list(jira_issue.labels) if jira_issue.labels else [],
                resolution=jira_issue.resolution,
                issue_type=jira_issue.issuetype,
                components=list(jira_issue.components) if jira_issue.components else [],
            )

        except Exception as e:
            logger.error(f"Error extracting content for {issue_key}: {str(e)}")
            return JiraContentExtraction(
                issue_key=issue_key,
                summary="",
                description="",
                comments=[],
                pr_urls=[],
                success=False,
                error_message=str(e)
            )

    async def extract_jira_content_batch_async(
        self,
        issue_keys: List[str],
        fetch_comments: bool = True,
        extract_prs: bool = True,
        progress_callback: Optional[AsyncProgressCallback] = None,
        concurrency_limit: int = 5
    ) -> BatchExtractionResult:
        """
        Extract content from multiple Jira issues in parallel.

        Instance method that processes multiple issues concurrently
        with progress tracking and error handling.

        Args:
            issue_keys: List of Jira issue keys
            fetch_comments: Whether to fetch comments for each issue
            extract_prs: Whether to extract GitHub PR URLs
            progress_callback: Optional async callback(processed, total, current_key)
            concurrency_limit: Maximum concurrent operations (default: 5)

        Returns:
            BatchExtractionResult with all extraction results

        Example:
            >>> async def on_progress(processed, total, key):
            ...     print(f"Progress: {processed}/{total} - {key}")
            >>>
            >>> service = JiraContentService()
            >>> result = await service.extract_jira_content_batch_async(
            ...     issue_keys=["BCVE-5106", "BCVE-5107", "BCVE-5108"],
            ...     progress_callback=on_progress
            ... )
            >>> print(f"Extracted {result.successful_count}/{result.total_issues}")
        """
        start_time = time.time()
        semaphore = asyncio.Semaphore(concurrency_limit)
        processed_count = 0
        results = []

        async def process_with_semaphore(issue_key: str) -> JiraContentExtraction:
            """Process single issue with semaphore control."""
            nonlocal processed_count

            async with semaphore:
                result = await self.extract_jira_content_async(
                    issue_key=issue_key,
                    fetch_comments=fetch_comments,
                    extract_prs=extract_prs
                )

                # Update progress
                processed_count += 1
                if progress_callback:
                    await progress_callback(processed_count, len(issue_keys), issue_key)

                return result

        # Process all issues in parallel
        results = await asyncio.gather(
            *[process_with_semaphore(key) for key in issue_keys],
            return_exceptions=True
        )

        # Handle exceptions and convert to failed results
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                final_results.append(JiraContentExtraction(
                    issue_key=issue_keys[i],
                    summary="",
                    description="",
                    comments=[],
                    pr_urls=[],
                    success=False,
                    error_message=str(result)
                ))
            else:
                final_results.append(result)

        # Calculate statistics
        successful_count = sum(1 for r in final_results if r.success)
        failed_count = len(final_results) - successful_count
        processing_time = time.time() - start_time

        return BatchExtractionResult(
            total_issues=len(issue_keys),
            successful_count=successful_count,
            failed_count=failed_count,
            results=final_results,
            processing_time_seconds=processing_time
        )

    async def summarize_jira_content_async(
        self,
        content: JiraContentExtraction,
        prompt_file: str = 'jira_issue_summarization.yaml',
        template_name: str = 'jira-issue-summarization'
    ) -> JiraContentSummary:
        """
        Summarize Jira issue content using LLM.

        Instance method that generates a concise summary of Jira
        issue description and comments using LLM.
        Uses self.llm_service and self.prompt_service initialized in __init__.

        Args:
            content: JiraContentExtraction with raw content
            prompt_file: Name of prompt template file to use (default: 'jira_issue_summarization.yaml')
            template_name: Name of template within the prompt file (default: 'jira-issue-summarization')

        Returns:
            JiraContentSummary with LLM-generated summary

        Example:
            >>> from qm_app.services.jira_service.jira_content_service import JiraContentService
            >>>
            >>> service = JiraContentService()
            >>> summary = await service.summarize_jira_content_async(
            ...     content=extracted_content
            ... )
            >>> print(summary.description_summary)
        """
        try:
            if not content.success:
                return JiraContentSummary(
                    issue_key=content.issue_key,
                    issue_summary=content.summary,
                    success=False,
                    error_message=f"Cannot summarize failed extraction: {content.error_message}"
                )

            # Build context for LLM
            comments_text = combine_comments_text(content.comments)

            # Get prompt template
            from langchain_core.output_parsers import JsonOutputParser

            # Define output schema
            parser = JsonOutputParser()

            # Get prompt from service - use load_prompt_template with correct parameters
            prompt_template = self.prompt_service.load_prompt_template(
                prompt_file=prompt_file,
                template_name=template_name
            )

            # Create chain: prompt | llm | parser
            # Use get_llm() to access the LLM instance
            chain = prompt_template | self.llm_service.get_llm() | parser

            # Prepare input data
            input_data = {
                "issue_key": content.issue_key,
                "summary": content.summary,
                "description": content.description,
                "comments": comments_text,
                "comment_count": len(content.comments)
            }

            # Call LLM with caching and retry logic
            result = await self.llm_service.async_cached_chain_invoke(
                chain=chain,
                input_data=input_data,
                cache_prefix="jira_content_summary",
                cache_enabled=True,
                ttl=3600  # 1 hour cache
            )

            # Parse result
            description_summary = result.get("description_summary", "")
            key_points = result.get("key_points", [])

            return JiraContentSummary(
                issue_key=content.issue_key,
                issue_summary=content.summary,
                description_summary=description_summary,
                comment_count=len(content.comments),
                key_points=key_points,
                success=True
            )

        except Exception as e:
            logger.error(f"Error summarizing content for {content.issue_key}: {str(e)}")
            return JiraContentSummary(
                issue_key=content.issue_key,
                issue_summary=content.summary,
                comment_count=len(content.comments),
                success=False,
                error_message=str(e)
            )

    async def summarize_jira_content_batch_async(
        self,
        contents: List[JiraContentExtraction],
        prompt_file: str = 'jira_issue_summarization.yaml',
        template_name: str = 'jira-issue-summarization',
        progress_callback: Optional[AsyncProgressCallback] = None,
        concurrency_limit: int = 3
    ) -> BatchSummarizationResult:
        """
        Summarize multiple Jira issues in parallel.

        Instance method that generates summaries for multiple issues
        concurrently with progress tracking.
        Uses self.llm_service and self.prompt_service.

        Args:
            contents: List of JiraContentExtraction objects
            prompt_file: Name of prompt template file to use (default: 'jira_issue_summarization.yaml')
            template_name: Name of template within the prompt file (default: 'jira-issue-summarization')
            progress_callback: Optional async callback(processed, total, issue_key)
            concurrency_limit: Maximum concurrent LLM calls (default: 3)

        Returns:
            BatchSummarizationResult with all summaries

        Example:
            >>> service = JiraContentService()
            >>> summaries = await service.summarize_jira_content_batch_async(
            ...     contents=extraction_results,
            ...     progress_callback=on_progress,
            ...     concurrency_limit=3  # Limit concurrent LLM calls
            ... )
            >>> print(f"Summarized {summaries.successful_count} issues")
        """
        start_time = time.time()
        semaphore = asyncio.Semaphore(concurrency_limit)
        processed_count = 0

        async def process_with_semaphore(content: JiraContentExtraction) -> JiraContentSummary:
            """Process single content with semaphore control."""
            nonlocal processed_count

            async with semaphore:
                result = await self.summarize_jira_content_async(
                    content=content,
                    prompt_file=prompt_file,
                    template_name=template_name
                )

                # Update progress
                processed_count += 1
                if progress_callback:
                    await progress_callback(processed_count, len(contents), content.issue_key)

                return result

        # Process all summaries in parallel
        results = await asyncio.gather(
            *[process_with_semaphore(content) for content in contents],
            return_exceptions=True
        )

        # Handle exceptions and convert to failed results
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                final_results.append(JiraContentSummary(
                    issue_key=contents[i].issue_key,
                    issue_summary=contents[i].summary,
                    comment_count=len(contents[i].comments),
                    success=False,
                    error_message=str(result)
                ))
            else:
                final_results.append(result)

        # Calculate statistics
        successful_count = sum(1 for r in final_results if r.success)
        failed_count = len(final_results) - successful_count
        processing_time = time.time() - start_time

        return BatchSummarizationResult(
            total_issues=len(contents),
            successful_count=successful_count,
            failed_count=failed_count,
            results=final_results,
            processing_time_seconds=processing_time
        )

    async def extract_and_summarize_jira_content_async(
        self,
        issue_key: str,
        include_pr_summaries: bool = True,
        jira_prompt_file: str = 'jira_issue_summarization.yaml',
        jira_template_name: str = 'jira-issue-summarization',
        pr_prompt_file: str = 'github_pr_summarization.yaml',
        pr_template_name: str = 'github-pr-summarization'
    ) -> tuple[JiraContentSummary, List[GitHubPRContentSummary]]:
        """
        Complete pipeline: extract and summarize Jira content and PRs.

        Instance method that orchestrates the full content processing
        pipeline for a single issue using GitHubPRSummarizationService.
        Uses self.llm_service and self.prompt_service.

        Args:
            issue_key: Jira issue key
            include_pr_summaries: Whether to summarize PRs
            jira_prompt_file: Name of prompt template file for Jira summarization
                (default: 'jira_issue_summarization.yaml')
            jira_template_name: Name of template within the Jira prompt file
                (default: 'jira-issue-summarization')
            pr_prompt_file: Name of prompt template file for PR summarization
                (default: 'github_pr_summarization.yaml')
            pr_template_name: Name of template within the PR prompt file
                (default: 'github-pr-summarization')

        Returns:
            Tuple of (JiraContentSummary, List[GitHubPRContentSummary])

        Example:
            >>> service = JiraContentService()
            >>> jira_summary, pr_summaries = await service.extract_and_summarize_jira_content_async(
            ...     issue_key="BCVE-5106"
            ... )
            >>> print(f"Issue: {jira_summary.description_summary}")
            >>> print(f"PRs: {len(pr_summaries)}")
        """
        # Step 1: Extract Jira content
        jira_content = await self.extract_jira_content_async(
            issue_key=issue_key,
            extract_prs=include_pr_summaries
        )

        # Step 2: Summarize Jira content and PRs in parallel
        if include_pr_summaries and jira_content.pr_urls:
            # Initialize PR summarization service
            pr_summarization_service = GitHubPRSummarizationService(
                llm_service=self.llm_service,
                prompt_service=self.prompt_service
            )

            # Run Jira and PR summarization in parallel
            jira_summary, pr_summaries = await asyncio.gather(
                self.summarize_jira_content_async(
                    jira_content,
                    prompt_file=jira_prompt_file,
                    template_name=jira_template_name
                ),
                pr_summarization_service.summarize_prs_batch_async(
                    jira_content.pr_urls,
                    prompt_file=pr_prompt_file,
                    template_name=pr_template_name
                )
            )
        else:
            # Only summarize Jira content
            jira_summary = await self.summarize_jira_content_async(
                jira_content,
                prompt_file=jira_prompt_file,
                template_name=jira_template_name
            )
            pr_summaries = []

        return jira_summary, pr_summaries

    async def extract_and_summarize_jira_content_batch_async(
        self,
        issue_keys: List[str],
        include_pr_summaries: bool = True,
        jira_prompt_file: str = 'jira_issue_summarization.yaml',
        jira_template_name: str = 'jira-issue-summarization',
        pr_prompt_file: str = 'github_pr_summarization.yaml',
        pr_template_name: str = 'github-pr-summarization',
        progress_callback: Optional[AsyncProgressCallback] = None,
        concurrency_limit: int = 3
    ) -> List[tuple[JiraContentSummary, List[GitHubPRContentSummary]]]:
        """
        Complete pipeline for multiple issues in parallel using asyncio.gather.

        Instance method that orchestrates full content processing
        for multiple issues with progress tracking using GitHubPRSummarizationService.
        Uses asyncio.gather for true parallel processing with semaphore-based concurrency control.

        Args:
            issue_keys: List of Jira issue keys
            include_pr_summaries: Whether to summarize PRs
            jira_prompt_file: Name of prompt template file for Jira summarization
                (default: 'jira_issue_summarization.yaml')
            jira_template_name: Name of template within the Jira prompt file
                (default: 'jira-issue-summarization')
            pr_prompt_file: Name of prompt template file for PR summarization
                (default: 'github_pr_summarization.yaml')
            pr_template_name: Name of template within the PR prompt file
                (default: 'github-pr-summarization')
            progress_callback: Optional async callback(processed, total, issue_key)
            concurrency_limit: Maximum concurrent operations (default: 3)

        Returns:
            List of tuples (JiraContentSummary, List[GitHubPRContentSummary])

        Example:
            >>> service = JiraContentService()
            >>> results = await service.extract_and_summarize_jira_content_batch_async(
            ...     issue_keys=["BCVE-5106", "BCVE-5107"],
            ...     progress_callback=on_progress,
            ...     concurrency_limit=3
            ... )
            >>> for jira_summary, pr_summaries in results:
            ...     print(f"{jira_summary.issue_key}: {len(pr_summaries)} PRs")
        """
        # Create semaphore for concurrency control
        semaphore = asyncio.Semaphore(concurrency_limit)
        processed_count = 0

        async def process_with_callback(issue_key: str, index: int):
            """Process single issue with semaphore and progress callback."""
            nonlocal processed_count

            async with semaphore:
                result = await self.extract_and_summarize_jira_content_async(
                    issue_key=issue_key,
                    include_pr_summaries=include_pr_summaries,
                    jira_prompt_file=jira_prompt_file,
                    jira_template_name=jira_template_name,
                    pr_prompt_file=pr_prompt_file,
                    pr_template_name=pr_template_name
                )

                # Update progress after processing
                processed_count += 1
                if progress_callback:
                    await progress_callback(processed_count, len(issue_keys), issue_key)

                return result

        # Process all issues in parallel using asyncio.gather
        results = await asyncio.gather(
            *[process_with_callback(key, i) for i, key in enumerate(issue_keys)],
            return_exceptions=False  # Raise exceptions instead of returning them
        )

        return results


# Helper Functions (module-level utility functions)

def combine_comments_text(comments: List[JiraComment]) -> str:
    """
    Combine comment bodies into single text.

    Pure function that concatenates comment text with separators.

    Args:
        comments: List of JiraComment objects

    Returns:
        Combined comment text
    """
    if not comments:
        return ""

    comment_texts = []
    for i, comment in enumerate(comments, 1):
        author = comment.author or "Unknown"
        body = comment.body or ""
        comment_texts.append(f"Comment {i} (by {author}):\n{body}")

    return "\n\n---\n\n".join(comment_texts)


def filter_successful_extractions(
    results: List[JiraContentExtraction]
) -> List[JiraContentExtraction]:
    """
    Filter only successful extraction results.

    Pure function using filter.

    Args:
        results: List of extraction results

    Returns:
        List of successful results only
    """
    return [r for r in results if r.success]


def partition_results(
    results: List[JiraContentExtraction]
) -> tuple[List[JiraContentExtraction], List[JiraContentExtraction]]:
    """
    Partition results into successful and failed.

    Pure function that separates results.

    Args:
        results: List of extraction results

    Returns:
        Tuple of (successful_results, failed_results)
    """
    successful = [r for r in results if r.success]
    failed = [r for r in results if not r.success]
    return successful, failed


async def main():

    jira_content_service = JiraContentService()
    results = await jira_content_service.extract_and_summarize_jira_content_batch_async(
        issue_keys=["BCIN-6363", "BCIN-6313"],
        include_pr_summaries=True,
        concurrency_limit=3
    )
    print(results)

if __name__ == "__main__":
    asyncio.run(main())
