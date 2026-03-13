"""
Ready for Test Defect Monitor Service.

Specialized service that monitors Jira defects marked as "Ready for Test",
analyzes their fixes and influences using LLM, generates test suggestions,
and manages the defect lifecycle (marking as Done or reopening).
"""

from typing import List, Optional, Callable, Awaitable
import asyncio
from datetime import datetime
from asgiref.sync import sync_to_async

from qm_app.services.jira_service.jira_content_service import JiraContentService
from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import (
    DefectAnalysis,
    ReadyForTestDefect,
    DefectSearchResult,
    DefectUpdateResult,
    BatchDefectUpdateResult
)
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set, generate_cache_key
from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.utils.logger import app_logger as logger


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
                 config_file: str = "ready_for_test_config",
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
        config_service = ConfigurationService()
        self.config = config_service.get_config(config_file)

        # Note: User and assignee management methods (search_user, get_assignee_history,
        # get_previous_assignee_identifier, reassign_issue) are inherited from JiraBaseService
        # through the inheritance chain: ReadyForTestService → JiraContentService → JiraService → JiraBaseService

    def _build_jql_query(
        self,
        assignee: Optional[str] = None,
        ready_state: str = 'Yes',
        custom_jql: Optional[str] = None
    ) -> str:
        """
        Build JQL query for ready-for-test defects.

        Args:
            assignee: Assignee identifier (accountId for Cloud, username for Server/DC)
                     Pass None or 'currentUser()' for current user
            ready_state: Ready State value ('Yes' or 'No', default: 'Yes')
            custom_jql: Custom JQL query (overrides base JQL)

        Returns:
            Complete JQL query string
        """
        if custom_jql:
            return custom_jql

        # Build JQL parts
        jql_parts = []

        # Base conditions: type = Defect AND status != Done
        jql_parts.append("type = Defect")
        jql_parts.append("status != Done")

        # Add assignee filter if provided
        if assignee and assignee != 'currentUser()':
            # Quote assignee if it contains spaces or special characters
            # AccountId format (accountId:...) doesn't need quotes
            if assignee.startswith('accountId:'):
                jql_parts.append(f"assignee = {assignee}")
            elif ' ' in assignee or not assignee.replace('_', '').replace('-', '').replace('.', '').replace('@', '').isalnum():
                # Contains spaces or special chars - quote it
                jql_parts.append(f'assignee = "{assignee}"')
            else:
                # Simple identifier without spaces
                jql_parts.append(f"assignee = {assignee}")
        elif assignee == 'currentUser()':
            jql_parts.append("assignee = currentUser()")

        # Add ready state filter
        jql_parts.append(f'"Ready State[Dropdown]" = {ready_state}')

        # Combine parts
        jql_query = " AND ".join(jql_parts)

        # Add ORDER BY clause
        jql_query += " ORDER BY updatedDate ASC"

        return jql_query

    def _generate_cache_key(self, jql: str) -> str:
        """Generate cache key for search results."""
        return generate_cache_key(
            self.config['cache']['key_prefix'],
            'search',
            jql
        )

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
        """
        try:
            # Build JQL query
            jql_query = self._build_jql_query(assignee, ready_state, custom_jql)

            # Check cache
            if use_cache and self.config['cache']['enabled']:
                cache_key = self._generate_cache_key(jql_query)
                cached_result = safe_cache_get(cache_key)
                if cached_result:
                    logger.info(f"Cache hit for ready defects search: {cache_key}")
                    # Convert cached defect dictionaries to ReadyForTestDefect objects
                    # Handle date conversion from ISO string to datetime
                    defects_list = []
                    for d in cached_result['defects']:
                        defect_dict = d.copy()
                        # Convert updated_date from ISO string to datetime if needed
                        if 'updated_date' in defect_dict and isinstance(defect_dict['updated_date'], str):
                            try:
                                from dateutil.parser import parse as parse_date
                                defect_dict['updated_date'] = parse_date(defect_dict['updated_date'])
                            except (ValueError, ImportError):
                                # Fallback to datetime.now() if parsing fails
                                defect_dict['updated_date'] = datetime.now()
                        elif 'updated_date' not in defect_dict:
                            defect_dict['updated_date'] = datetime.now()
                        defects_list.append(ReadyForTestDefect(**defect_dict))

                    # Handle search_timestamp conversion
                    search_timestamp = datetime.now()
                    if 'search_timestamp' in cached_result:
                        if isinstance(cached_result['search_timestamp'], str):
                            try:
                                from dateutil.parser import parse as parse_date
                                search_timestamp = parse_date(cached_result['search_timestamp'])
                            except (ValueError, ImportError):
                                search_timestamp = datetime.now()
                        elif hasattr(cached_result['search_timestamp'], 'isoformat'):
                            search_timestamp = cached_result['search_timestamp']

                    return DefectSearchResult(
                        total_count=cached_result['total_count'],
                        defects=defects_list,
                        jql_query=jql_query,
                        search_timestamp=search_timestamp,
                        cache_hit=True
                    )

            # Execute search using inherited search_issues method
            # from qm_app.services.jira_service.jira_search_service import JiraSearchService
            # search_service = JiraSearchService()

            # Parse JQL to extract parameters (simplified - just execute the JQL directly)
            # Use jira_client.search_issues directly
            jira_client = self.get_jira_service()
            search_sync = sync_to_async(jira_client.search_issues)
            issues = await search_sync(jql_str=jql_query, maxResults=False)

            # Convert issues to list of issue keys (strings)
            issue_keys = [issue.key for issue in issues]

            # Create minimal ReadyForTestDefect objects from issue keys
            defects = [
                ReadyForTestDefect(
                    issue_key=key,
                    summary="",
                    description="",
                    status="",
                    assignee="",
                    reporter="",
                    ready_state="",
                    updated_date=datetime.now(),
                    jira_url=f"{self.get_jira_service()._options['server']}/browse/{key}"
                )
                for key in issue_keys
            ]

            result = DefectSearchResult(
                total_count=len(defects),
                defects=defects,
                jql_query=jql_query,
                cache_hit=False
            )

            # Cache results
            if use_cache and self.config['cache']['enabled']:
                cache_key = self._generate_cache_key(jql_query)
                cache_data = {
                    'total_count': result.total_count,
                    'defects': [
                        {
                            'issue_key': d.issue_key,
                            'summary': d.summary,
                            'description': d.description,
                            'status': d.status,
                            'assignee': d.assignee,
                            'reporter': d.reporter,
                            'ready_state': d.ready_state,
                            'updated_date': d.updated_date.isoformat() if hasattr(d.updated_date, 'isoformat') else str(d.updated_date),
                            'jira_url': d.jira_url,
                            'pr_urls': d.pr_urls,
                            'success': d.success
                        }
                        for d in defects
                    ],
                    'search_timestamp': result.search_timestamp.isoformat() if hasattr(result.search_timestamp, 'isoformat') else str(result.search_timestamp)
                }
                safe_cache_set(cache_key, cache_data, timeout=self.config['cache']['search_ttl'])

            return result

        except Exception as e:
            logger.error(f"Error searching ready defects: {str(e)}", exc_info=True)
            return DefectSearchResult(
                total_count=0,
                defects=[],
                jql_query=jql_query if 'jql_query' in locals() else "",
                cache_hit=False
            )

    def _parse_analysis_response(
        self,
        issue_key: str,
        summary: str,
        llm_response: dict,
        pr_count: int = 0,
        comment_count: int = 0
    ) -> DefectAnalysis:
        """
        Parse LLM response into DefectAnalysis object.

        Args:
            issue_key: Jira issue key
            summary: Issue summary
            llm_response: LLM response dictionary
            pr_count: Number of PRs analyzed
            comment_count: Number of comments analyzed

        Returns:
            DefectAnalysis object
        """
        try:
            return DefectAnalysis(
                issue_key=issue_key,
                summary=summary,
                fix_summary=llm_response.get('fix_summary', ''),
                fix_details=llm_response.get('fix_details', []),
                influence_summary=llm_response.get('influence_summary', ''),
                influenced_areas=llm_response.get('influenced_areas', []),
                test_suggestions=llm_response.get('test_suggestions', []),
                test_focus_areas=llm_response.get('test_focus_areas', []),
                pr_count=pr_count,
                comment_count=comment_count,
                success=True
            )
        except Exception as e:
            logger.error(f"Error parsing analysis response for {issue_key}: {str(e)}")
            return DefectAnalysis(
                issue_key=issue_key,
                summary=summary,
                fix_summary="",
                influence_summary="",
                pr_count=pr_count,
                comment_count=comment_count,
                success=False,
                error_message=str(e)
            )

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
        """
        try:
            # Check cache
            if use_cache and self.config['cache']['enabled']:
                cache_key = generate_cache_key(
                    self.config['cache']['key_prefix'],
                    'analysis',
                    issue_key
                )
                cached_result = safe_cache_get(cache_key)
                if cached_result:
                    logger.info(f"Cache hit for analysis: {issue_key}")
                    return DefectAnalysis(**cached_result)

            # Stage 1: Extract and summarize Jira content and GitHub PRs
            jira_summary, pr_summaries = await self.extract_and_summarize_jira_content_async(
                issue_key=issue_key,
                include_pr_summaries=True,
                jira_prompt_file='ready_for_test_analysis.yaml',
                jira_template_name='ready-for-test-jira-summary',
                pr_prompt_file='github_pr_summarization.yaml',
                pr_template_name='github-pr-summarization'
            )

            if not jira_summary.success:
                return DefectAnalysis(
                    issue_key=issue_key,
                    summary=jira_summary.issue_summary,
                    fix_summary="",
                    influence_summary="",
                    success=False,
                    error_message=jira_summary.error_message
                )

            # Stage 2: Use ready-for-test-final-analysis to get final test analysis
            # Prepare PR summaries text
            pr_summaries_text = "\n\n".join([
                f"PR: {pr.url}\nSummary: {pr.summary}\nKey Changes: {', '.join(pr.key_changes)}"
                for pr in pr_summaries
            ]) if pr_summaries else "No GitHub PRs found"

            # Load final analysis prompt template
            from langchain_core.output_parsers import JsonOutputParser

            parser = JsonOutputParser()
            prompt_template = self.prompt_service.load_prompt_template(
                prompt_file='ready_for_test_analysis.yaml',
                template_name='ready-for-test-final-analysis'
            )

            # Create chain
            chain = prompt_template | self.llm_service.get_llm() | parser

            # Prepare input data for final analysis
            input_data = {
                "issue_key": jira_summary.issue_key,
                "summary": jira_summary.issue_summary,
                "jira_summary": jira_summary.description_summary or "No description summary available",
                "key_points": "\n".join(jira_summary.key_points) if jira_summary.key_points else "No key points available",
                "pr_summaries": pr_summaries_text,
                "pr_count": len(pr_summaries)
            }

            # Call LLM with caching using async_chain_invoke
            result = await self.llm_service.async_cached_chain_invoke(
                chain=chain,
                input_data=input_data,
                cache_prefix="ready_for_test_final_analysis",
                cache_enabled=use_cache,
                ttl=self.config['cache']['analysis_ttl']
            )

            # Parse result
            analysis = self._parse_analysis_response(
                issue_key=issue_key,
                summary=jira_summary.issue_summary,
                llm_response=result,
                pr_count=len(pr_summaries),
                comment_count=jira_summary.comment_count
            )

            # Cache analysis result
            if use_cache and self.config['cache']['enabled']:
                cache_key = generate_cache_key(
                    self.config['cache']['key_prefix'],
                    'analysis',
                    issue_key
                )
                cache_data = {
                    'issue_key': analysis.issue_key,
                    'summary': analysis.summary,
                    'fix_summary': analysis.fix_summary,
                    'fix_details': analysis.fix_details,
                    'influence_summary': analysis.influence_summary,
                    'influenced_areas': analysis.influenced_areas,
                    'test_suggestions': analysis.test_suggestions,
                    'test_focus_areas': analysis.test_focus_areas,
                    'pr_count': analysis.pr_count,
                    'comment_count': analysis.comment_count,
                    'success': analysis.success,
                    'error_message': analysis.error_message,
                    'timestamp': analysis.timestamp.isoformat()
                }
                safe_cache_set(cache_key, cache_data, timeout=self.config['cache']['analysis_ttl'])

            return analysis

        except Exception as e:
            logger.error(f"Error analyzing defect {issue_key}: {str(e)}", exc_info=True)
            return DefectAnalysis(
                issue_key=issue_key,
                summary="",
                fix_summary="",
                influence_summary="",
                success=False,
                error_message=str(e)
            )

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
        """
        semaphore = asyncio.Semaphore(concurrency_limit)
        processed_count = 0

        async def process_with_semaphore(issue_key: str) -> DefectAnalysis:
            """Process single defect with semaphore control."""
            nonlocal processed_count

            async with semaphore:
                result = await self.analyze_defect_async(
                    issue_key=issue_key,
                    use_cache=use_cache
                )

                processed_count += 1
                if progress_callback:
                    await progress_callback(processed_count, len(issue_keys), issue_key)

                return result

        # Process all defects in parallel
        results = await asyncio.gather(
            *[process_with_semaphore(key) for key in issue_keys],
            return_exceptions=True
        )

        # Handle exceptions
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                final_results.append(DefectAnalysis(
                    issue_key=issue_keys[i],
                    summary="",
                    fix_summary="",
                    influence_summary="",
                    success=False,
                    error_message=str(result)
                ))
            else:
                final_results.append(result)

        return final_results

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
        from qm_app.services.jira_service.jira_update_service import JiraUpdateService

        start_time = datetime.now()
        update_service = JiraUpdateService()
        semaphore = asyncio.Semaphore(concurrency_limit)
        processed_count = 0

        async def process_with_semaphore(update: dict) -> DefectUpdateResult:
            """Process single update with semaphore control."""
            nonlocal processed_count

            async with semaphore:
                result = await update_service.mark_defect_done_async(
                    issue_key=update['issue_key'],
                    test_summary=update['test_summary'],
                    test_results=update['test_results']
                )

                processed_count += 1
                if progress_callback:
                    await progress_callback(processed_count, len(updates), update['issue_key'])

                return result

        # Process all updates in parallel
        results = await asyncio.gather(
            *[process_with_semaphore(update) for update in updates],
            return_exceptions=True
        )

        # Handle exceptions
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                final_results.append(DefectUpdateResult(
                    issue_key=updates[i]['issue_key'],
                    operation='mark_done',
                    success=False,
                    error_message=str(result)
                ))
            else:
                final_results.append(result)

        processing_time = (datetime.now() - start_time).total_seconds()
        successful_count = sum(1 for r in final_results if r.success)
        failed_count = len(final_results) - successful_count

        return BatchDefectUpdateResult(
            total_count=len(updates),
            successful_count=successful_count,
            failed_count=failed_count,
            results=final_results,
            processing_time_seconds=processing_time
        )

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
        from qm_app.services.jira_service.jira_update_service import JiraUpdateService

        start_time = datetime.now()
        update_service = JiraUpdateService()
        semaphore = asyncio.Semaphore(concurrency_limit)
        processed_count = 0

        async def process_with_semaphore(update: dict) -> DefectUpdateResult:
            """Process single update with semaphore control."""
            nonlocal processed_count

            async with semaphore:
                result = await update_service.reopen_defect_async(
                    issue_key=update['issue_key'],
                    reason=update['reason'],
                    next_steps=update['next_steps'],
                    reassign_to_previous=update.get('reassign_to_previous', True)
                )

                processed_count += 1
                if progress_callback:
                    await progress_callback(processed_count, len(updates), update['issue_key'])

                return result

        # Process all updates in parallel
        results = await asyncio.gather(
            *[process_with_semaphore(update) for update in updates],
            return_exceptions=True
        )

        # Handle exceptions
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                final_results.append(DefectUpdateResult(
                    issue_key=updates[i]['issue_key'],
                    operation='reopen',
                    success=False,
                    error_message=str(result)
                ))
            else:
                final_results.append(result)

        processing_time = (datetime.now() - start_time).total_seconds()
        successful_count = sum(1 for r in final_results if r.success)
        failed_count = len(final_results) - successful_count

        return BatchDefectUpdateResult(
            total_count=len(updates),
            successful_count=successful_count,
            failed_count=failed_count,
            results=final_results,
            processing_time_seconds=processing_time
        )
