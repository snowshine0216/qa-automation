"""
RCA Base Service

Base class providing helper methods for RCA automation.
Contains methods for GitHub PR extraction/summarization and Jira issue summarization.
"""

from typing import List
import asyncio

from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService
from qm_app.utils.retry import api_retry
from qm_app.utils.logger import app_logger as logger
from qm_app.services.rca_automation_service.models.rca_models import (
    GitHubPRSummary,
    JiraIssueSummary
)
from qm_app.services.jira_service.models import JiraComment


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
        self.logger = logger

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
        @api_retry
        async def _fetch_and_summarize():
            """Inner function to be retried."""
            # Use GitHubPRService to fetch PR data
            pr_data = await self.github_pr_service.fetch_pr_data_async(pr_url)

            if not pr_data.success:
                raise ValueError(pr_data.error_message or 'Failed to fetch PR')

            # Use the pre-formatted pr_context from GitHubPRService
            pr_context = pr_data.pr_context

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
                title=pr_data.pr_title,
                summary=summary,
                files_changed=pr_data.file_count,
                additions=pr_data.additions,
                deletions=pr_data.deletions,
                success=True
            )

        try:
            # Use api_retry decorator
            return await _fetch_and_summarize()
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
        @api_retry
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
            # Use api_retry decorator
            return await _summarize()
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
        @api_retry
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
            # Use api_retry decorator
            return await _generate()
        except Exception as e:
            self.logger.error(
                f"Failed to generate RCA content: {str(e)}",
                exc_info=True
            )
            return f"Error generating RCA: {str(e)}"
