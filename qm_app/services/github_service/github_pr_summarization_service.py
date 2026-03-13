"""
GitHub PR Summarization Service

Service for LLM-powered summarization of GitHub Pull Requests.
Inherits from GitHubPRService for PR data fetching capabilities.
"""

import asyncio
import json
from typing import List, Optional, Callable, Awaitable
from pathlib import Path
import sys

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[3]))

from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import (
    GitHubPRData,
    GitHubPRContentSummary
)
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService
from qm_app.utils.logger import app_logger as logger


# Type alias for progress callback
AsyncProgressCallback = Callable[[int, int, str], Awaitable[None]]

# Default prompt configuration
DEFAULT_PROMPT_FILE = 'github_pr_summarization.yaml'
DEFAULT_PROMPT_NAME = 'github-pr-summarization'
DEFAULT_LLM_CACHE_PREFIX = 'github_pr_summary'
DEFAULT_LLM_CACHE_TTL = 86400  # 24 hours


class GitHubPRSummarizationService(GitHubPRService):
    """
    Service for LLM-powered summarization of GitHub Pull Requests.

    Inherits from GitHubPRService for PR data fetching capabilities.
    Provides methods to:
    - Summarize single PR with LLM
    - Batch summarize multiple PRs with progress tracking
    - Customizable prompts via PromptTemplateService
    """

    def __new__(cls, *args, **kwargs):
        """
        Override __new__ to accept arguments that will be passed to __init__.
        The parent Singleton __new__ doesn't accept arguments.
        """
        return super().__new__(cls)

    def __init__(
        self,
        cache_ttl: int = 3600,
        llm_service: Optional[LLMService] = None,
        prompt_service: Optional[PromptTemplateService] = None
    ):
        """
        Initialize GitHub PR Summarization Service.

        Args:
            cache_ttl: Cache time-to-live for PR data in seconds (default: 1 hour)
            llm_service: Optional LLMService instance (creates default if not provided)
            prompt_service: Optional PromptTemplateService instance
        """
        super().__init__(cache_ttl=cache_ttl)

        # Initialize LLM service
        self._llm_service = llm_service or LLMService()
        self._prompt_service = prompt_service or PromptTemplateService()

        # LLM cache settings
        self._llm_cache_prefix = DEFAULT_LLM_CACHE_PREFIX
        self._llm_cache_ttl = DEFAULT_LLM_CACHE_TTL

    def _get_prompt_template(self, prompt_file: str, template_name: str) -> PromptTemplate:
        """
        Get prompt template by file and template name.

        Args:
            prompt_file: Name of the prompt template file
            template_name: Name of the template within the file

        Returns:
            PromptTemplate instance
        """
        return self._prompt_service.load_prompt_template(
            prompt_file=prompt_file,
            template_name=template_name
        )

    def _build_llm_chain(self, prompt_template: PromptTemplate):
        """
        Build LangChain chain for LLM invocation with JSON output.

        Args:
            prompt_template: PromptTemplate to use

        Returns:
            LangChain chain with JSON output parser
        """
        llm = self._llm_service.get_llm()
        json_parser = JsonOutputParser()
        return prompt_template | llm | json_parser

    async def summarize_pr_async(
        self,
        pr_url: str,
        prompt_file: str = DEFAULT_PROMPT_FILE,
        template_name: str = DEFAULT_PROMPT_NAME,
        cache_enabled: bool = True
    ) -> GitHubPRContentSummary:
        """
        Extract and summarize a single GitHub PR using LLM.

        Args:
            pr_url: GitHub PR URL (e.g., 'https://github.com/owner/repo/pull/123')
            prompt_file: Name of prompt template file to use (default: 'github_pr_summarization.yaml')
            template_name: Name of template within the prompt file (default: 'github-pr-summarization')
            cache_enabled: Whether to enable LLM response caching (default: True)

        Returns:
            GitHubPRContentSummary object with LLM-generated summary
        """
        logger.info(f"Starting summarization for PR: {pr_url}")

        try:
            # Step 1: Fetch PR data using inherited method
            pr_data = await self.fetch_pr_data_async(pr_url, cache_enabled=cache_enabled)

            if not pr_data.success:
                logger.warning(f"Failed to fetch PR data for {pr_url}: {pr_data.error_message}")
                return GitHubPRContentSummary.from_error(pr_url, pr_data.error_message or "Failed to fetch PR data")

            # Step 2: Generate summary using LLM
            summary_result = await self._generate_summary(pr_data, prompt_file, template_name, cache_enabled)

            logger.info(f"Successfully summarized PR: {pr_url}")
            return summary_result

        except Exception as e:
            error_msg = f"Error summarizing PR {pr_url}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return GitHubPRContentSummary.from_error(pr_url, error_msg)

    async def _generate_summary(
        self,
        pr_data: GitHubPRData,
        prompt_file: str,
        template_name: str,
        cache_enabled: bool
    ) -> GitHubPRContentSummary:
        """
        Generate summary for PR using LLM.

        Args:
            pr_data: GitHubPRData object with PR information
            prompt_file: Name of prompt template file to use
            template_name: Name of template within the prompt file
            cache_enabled: Whether to enable LLM response caching

        Returns:
            GitHubPRContentSummary with LLM-generated summary
        """
        try:
            # Get prompt template and build chain
            prompt_template = self._get_prompt_template(prompt_file, template_name)
            chain = self._build_llm_chain(prompt_template)

            # Prepare input data for LLM
            input_data = {
                'pr_url': pr_data.pr_url,
                'pr_title': pr_data.pr_title or '',
                'pr_body': pr_data.pr_body or '',
                'file_count': pr_data.file_count,
                'additions': pr_data.additions,
                'deletions': pr_data.deletions,
                'pr_context': pr_data.pr_context or ''
            }

            # Invoke LLM with caching
            llm_response = await self._llm_service.async_cached_chain_invoke(
                chain=chain,
                input_data=input_data,
                cache_prefix=self._llm_cache_prefix,
                cache_enabled=cache_enabled,
                ttl=self._llm_cache_ttl
            )

            # Parse and validate response
            if not isinstance(llm_response, dict):
                llm_response = json.loads(llm_response) if isinstance(llm_response, str) else {}

            return GitHubPRContentSummary.from_pr_data_and_llm_response(pr_data, llm_response)

        except Exception as e:
            error_msg = f"LLM summarization failed: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return GitHubPRContentSummary.from_error(pr_data.pr_url, error_msg)

    async def summarize_prs_batch_async(
        self,
        pr_urls: List[str],
        prompt_file: str = DEFAULT_PROMPT_FILE,
        template_name: str = DEFAULT_PROMPT_NAME,
        progress_callback: Optional[AsyncProgressCallback] = None,
        concurrency_limit: int = 3,
        cache_enabled: bool = True
    ) -> List[GitHubPRContentSummary]:
        """
        Extract and summarize multiple GitHub PRs in parallel with progress tracking.

        Args:
            pr_urls: List of GitHub PR URLs
            prompt_file: Name of prompt template file to use (default: 'github_pr_summarization.yaml')
            template_name: Name of template within the prompt file (default: 'github-pr-summarization')
            progress_callback: Optional async callback (processed, total, pr_url) -> Awaitable[None]
            concurrency_limit: Maximum concurrent LLM operations (default: 3)
            cache_enabled: Whether to enable caching (default: True)

        Returns:
            List of GitHubPRContentSummary objects
        """
        if not pr_urls:
            return []

        logger.info(
            f"Starting batch summarization for {len(pr_urls)} PRs "
            f"(concurrency_limit={concurrency_limit})"
        )

        # Step 1: Fetch all PR data in parallel using inherited method
        pr_data_list = await self.fetch_multiple_prs_async(
            pr_urls=pr_urls,
            cache_enabled=cache_enabled
        )

        # Create URL to PR data mapping
        pr_data_map = {pr_data.pr_url: pr_data for pr_data in pr_data_list}

        # Step 2: Summarize with concurrency control
        semaphore = asyncio.Semaphore(concurrency_limit)
        results: List[GitHubPRContentSummary] = []
        processed_count = 0
        total_count = len(pr_urls)

        async def summarize_single(pr_url: str) -> GitHubPRContentSummary:
            nonlocal processed_count

            async with semaphore:
                # Get PR data from map
                pr_data = pr_data_map.get(pr_url)

                if pr_data is None or not pr_data.success:
                    error_msg = pr_data.error_message if pr_data else "PR data not found"
                    result = GitHubPRContentSummary.from_error(pr_url, error_msg)
                else:
                    # Generate summary
                    result = await self._generate_summary(pr_data, prompt_file, template_name, cache_enabled)

                # Update progress
                processed_count += 1
                if progress_callback:
                    await progress_callback(processed_count, total_count, pr_url)

                return result

        # Run all summarizations with concurrency control
        tasks = [summarize_single(url) for url in pr_urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle exceptions in results
        final_results = []
        for url, result in zip(pr_urls, results):
            if isinstance(result, Exception):
                logger.error(f"Exception summarizing PR {url}: {result}")
                final_results.append(GitHubPRContentSummary.from_error(url, str(result)))
            else:
                final_results.append(result)

        # Log summary
        successful = sum(1 for r in final_results if r.success)
        failed = len(final_results) - successful
        logger.info(
            f"Completed batch summarization: {successful} successful, {failed} failed"
        )

        return final_results


async def main():
    """Example usage of GitHubPRSummarizationService."""
    service = GitHubPRSummarizationService()

    # Example: Summarize a single PR
    pr_url = "https://github.com/mstr-kiai/web-dossier/pull/21499"

    async def on_progress(processed: int, total: int, url: str):
        print(f"Progress: {processed}/{total} - {url}")

    # Single PR summarization
    summary = await service.summarize_pr_async(pr_url)
    print(f"PR: {summary.title}")
    print(f"Summary: {summary.summary}")
    print(f"Key Changes: {summary.key_changes}")
    print(f"Success: {summary.success}")


if __name__ == "__main__":
    asyncio.run(main())
