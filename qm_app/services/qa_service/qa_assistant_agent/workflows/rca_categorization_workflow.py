"""
RCA Categorization Workflow - Orchestrates fetch, categorize, and evaluate.

This workflow:
1. Fetches RCA defects from Jira
2. Uses RCACategorizeAgent to categorize them
3. Optionally evaluates categorization quality using LLM-as-Judge
4. Generates markdown reports

Design Reference: docs/4_RCA_CATEGORIZATION_TDD_PLAN.md
"""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from django.conf import settings
from agents import Runner

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_assistant_agent.sub_agents.rca_categorize_agent import (
    create_rca_categorize_agent,
    create_rca_evaluation_agent,
)
from qm_app.services.qa_service.qa_assistant_agent.models.config_models import (
    QAAssistantBatchConfig,
    QAAssistantEvaluationConfig,
    QAAssistantJiraConfig,
    QAAssistantLLMConfig,
    QAAssistantObservabilityConfig,
    QAAssistantOutputConfigV2,
)
from qm_app.services.qa_service.qa_assistant_agent.models.rca_models import (
    EvaluationResult,
    RCAIssue,
)
from qm_app.services.qa_service.qa_assistant_agent.utils.batch_utils import chunk_issues
from qm_app.services.qa_service.qa_assistant_agent.utils.date_utils import (
    calculate_date_range,
)
from qm_app.services.qa_service.qa_assistant_agent.utils.jql_utils import (
    build_jql_from_template,
)
from qm_app.services.qa_service.qa_assistant_agent.utils.report_utils import (
    generate_output_filename,
)
from qm_app.utils.logger import LoggerManager
from qm_app.utils.retry import create_retry_decorator

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Workflow Functions
# =============================================================================


async def fetch_issue_workflow(
    jql: str,
    latest_status_field_id: str,
) -> List[RCAIssue]:
    """
    Fetch RCA-done defects from Jira.

    IMPLEMENTATION NOTE:
    Uses sequential fetching of Latest Status fields via MCP to ensure
    compatibility with async operations.

    Args:
        jql: JQL query string
        latest_status_field_id: Custom field ID for Latest Status

    Returns:
        List of RCAIssue objects with key and latest_status
    """
    logger.info("Fetching issues from Jira", extra={"jql": jql[:100]})

    # Import required services
    from qm_app.services.qa_service.qa_assistant_agent.utils.report_utils import (
        extract_text_content,
    )
    from qm_app.services.jira_service.jira_search_service import JiraSearchService
    from qm_app.services.shared import create_atlassian_mcp

    # Step 1: Search for issue keys only (lightweight query)
    search_service = JiraSearchService()
    try:
        result = await search_service.search_issues_async(
            custom_jql=jql,
            fields=["key"],  # Only fetch keys first
        )
        issue_keys = result.issue_keys
        logger.info(
            f"Found {result.total} issues, processing first {issue_keys}"
        )
    finally:
        search_service.close()

    # Step 2: Fetch Latest Status field for each issue concurrently using MCP
    async def fetch_issue_latest_status(
        mcp_atlassian,
        issue_key: str,
    ) -> Optional[RCAIssue]:
        """Fetch the Latest Status[Paragraph] field for a single issue."""
        try:
            result = await mcp_atlassian.call_tool(
                "jira_get_issue",
                {
                    "issue_key": issue_key,
                    "fields": latest_status_field_id,
                }
            )

            # Parse the result to extract the field content using helper function
            latest_status = extract_text_content(result)

            if latest_status:
                logger.debug(f"Fetched {issue_key} with RCA data")
                return RCAIssue(key=issue_key, latest_status=latest_status)
            else:
                logger.warning(f"Could not extract text from latest_status for {issue_key}")
                return None

        except Exception as e:
            logger.error(f"Error fetching {issue_key}: {e}")
            return None

    # Step 3: Create MCP Atlassian client and fetch all issues sequentially
    logger.info(f"Fetching Latest Status for {len(issue_keys)} issues")

    # Use sequential for loop instead of asyncio.gather() for better async compatibility
    mcp_server_stdio = create_atlassian_mcp()
    issues = []
    async with mcp_server_stdio as mcp_atlassian:
        for key in issue_keys:
            logger.debug(f"Fetching {key}...")
            issue = await fetch_issue_latest_status(mcp_atlassian, key)
            if issue:
                issues.append(issue)

    logger.info(
        f"Successfully fetched {len(issues)} issues with RCA data out of {len(issue_keys)} total",
        extra={
            "total_requested": len(issue_keys),
            "successful": len(issues),
            "failed": len(issue_keys) - len(issues)
        },
    )
    return issues


async def categorization_workflow(
    issues: List[RCAIssue],
    batch_config: QAAssistantBatchConfig,
    llm_config: QAAssistantLLMConfig,
    output_config: QAAssistantOutputConfigV2
) -> str:
    """
    Categorize defects by functionality using RCACategorizeAgent.

    PERFORMANCE OPTIMIZATION:
    Uses asyncio.gather() with Semaphore to process batches CONCURRENTLY,
    respecting max_concurrent_batches configuration.

    Args:
        issues: List of RCA issues to categorize
        batch_config: Batch processing configuration
        llm_config: LLM model configuration
        output_config: Output configuration

    Returns:
        Markdown report string
    """
    logger.info("Starting categorization workflow", extra={"issue_count": len(issues)})

    # 1. Create agent
    # Get RCA analysis subtype config for weaviate collection
    rca_analysis_config = output_config.get_rca_analysis_config()
    agent = create_rca_categorize_agent(
        weaviate_collection_name=rca_analysis_config.weaviate_collection_name,
        model_name=llm_config.categorization_model,
    )

    # 2. Chunk issues into batches
    batches = chunk_issues(issues, batch_config.batch_size)
    logger.info(f"Split into {len(batches)} batches")

    # 3. Setup concurrency control with Semaphore
    # CRITICAL FIX: Enable concurrent batch processing instead of serial execution
    semaphore = asyncio.Semaphore(batch_config.max_concurrent_batches)

    # 4. Create retry decorator for batch processing
    retry_decorator = create_retry_decorator(
        max_attempts=batch_config.max_retries_per_batch,
        min_wait=1.0,
        max_wait=30.0,
        exception_types=(Exception,)
    )

    @retry_decorator
    async def process_batch(batch: List[RCAIssue], batch_num: int):
        """Process single batch with retry and concurrency control."""
        async with semaphore:  # Limit concurrent batches
            logger.debug(
                f"Processing batch {batch_num}",
                extra={"batch_size": len(batch), "max_concurrent": batch_config.max_concurrent_batches},
            )

            # Build user input for agent
            issues_text = "\n\n".join([
                f"**Issue**: {issue.key}\n**RCA**: {issue.latest_status}"
                for issue in batch
            ])

            user_input = f"Categorize the following RCA issues: {issues_text}"

            # Run agent
            result = await Runner.run(agent, user_input)
            logger.debug(f"Batch {batch_num} complete")
            return result

    # 5. Process all batches concurrently using asyncio.gather()
    # Previously: Sequential processing with for loop + await
    # Now: Parallel processing with gather() + Semaphore
    logger.info(
        "Starting concurrent batch processing",
        extra={"total_batches": len(batches), "max_concurrent": batch_config.max_concurrent_batches},
    )

    batch_tasks = [
        process_batch(batch, idx)
        for idx, batch in enumerate(batches, 1)
    ]
    batch_results = await asyncio.gather(*batch_tasks)

    # 6. Generate MD report from agent results
    report = "# RCA Categorization Report\n\n"
    report += f"**Generated**: {datetime.now().isoformat()}\n\n"
    report += f"**Total Issues Analyzed**: {len(issues)}\n\n"
    report += f"**Batches Processed**: {len(batches)} (max {batch_config.max_concurrent_batches} concurrent)\n\n"

    for idx, result in enumerate(batch_results, 1):
        report += f"\n## Batch {idx}\n\n"
        report += str(result)

    logger.info(
        "Categorization workflow complete",
        extra={"batches_processed": len(batches), "concurrency_enabled": True},
    )
    return report


async def evaluation_categorization_workflow(
    categorization_report: str,
    llm_config: QAAssistantLLMConfig
) -> EvaluationResult:
    """
    Evaluate categorization quality using LLM-as-Judge.

    Args:
        categorization_report: Markdown report from categorization workflow
        llm_config: LLM model configuration

    Returns:
        EvaluationResult with 5-point scoring
    """
    logger.info("Starting evaluation workflow")

    # 1. Create evaluation agent
    evaluation_agent = create_rca_evaluation_agent(
        model_name=llm_config.evaluation_model
    )

    # 2. Load user prompt template
    from qm_app.services.prompt_templates.jinja2_template_service import (
        Jinja2PromptTemplateService,
    )

    # Load user prompt template
    user_prompt_template = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file="qa_assistant_prompt/rca_evaluation.yaml",
        template_name="rca-evaluation-user",
        context={"categorization_summary": categorization_report},
    )

    # 3. Run LLM-as-Judge evaluation
    from qm_app.services.shared import StdioRedirectContext

    with StdioRedirectContext():
        result = await Runner.run(evaluation_agent, user_prompt_template)

    logger.info("Evaluation workflow complete", extra={
        "total_score": result.final_output.total_score,
        "checkpoints": len(result.final_output.checkpoints)
    })

    return result.final_output


# =============================================================================
# Main Pipeline Entry Point
# =============================================================================


async def run_rca_categorization_pipeline(
    resolved_start: Optional[str] = None,
    resolved_end: Optional[str] = None
) -> Path:
    """
    Main entry point for RCA categorization pipeline.

    This workflow:
    1. Loads configuration from YAML
    2. Fetches RCA defects from Jira
    3. Categorizes defects using RCACategorizeAgent
    4. Optionally evaluates categorization quality (if enable_evaluation=True)
    5. Saves markdown report to outputs directory

    Args:
        resolved_start: Override start date (YYYY-MM-DD)
        resolved_end: Override end date (YYYY-MM-DD)

    Returns:
        Path to generated MD report

    Django/Celery Integration Note:
        This function should be wrapped in a Celery task for async execution
        when called from Django API views. The task should:
        - Accept resolved_start and resolved_end as parameters
        - Return task ID for status tracking
        - Handle task failures and retries
        - Store results in task backend for retrieval

    Example (API view):
        @api_view(['POST'])
        def categorize_rca(request):
            task = run_rca_categorization_pipeline_task.delay(
                resolved_start=request.data.get('resolved_start'),
                resolved_end=request.data.get('resolved_end')
            )
            return Response({'task_id': task.id})
    """
    logger.info("Starting RCA categorization pipeline")

    # 1. Load configuration
    config_service = get_config_service()
    jira_config = QAAssistantJiraConfig.from_config(config_service)
    batch_config = QAAssistantBatchConfig.from_config(config_service)
    llm_config = QAAssistantLLMConfig.from_config(config_service)
    output_config = QAAssistantOutputConfigV2.from_config(config_service)
    obs_config = QAAssistantObservabilityConfig.from_config(config_service)
    eval_config = QAAssistantEvaluationConfig.from_config(config_service)

    # 2. Setup Langfuse if DEBUG=True
    if obs_config.enable_langfuse_on_debug and settings.DEBUG:
        logger.info("Langfuse tracing enabled (DEBUG=True)")

        # Load Langfuse configuration from Django settings
        from qm_app.services.qa_service.qa_assistant_agent.models.config_models import LangfuseConfig
        from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
        from langfuse import get_client

        langfuse_config = LangfuseConfig.from_django_settings()

        # Initialize OpenAI Agents instrumentation
        OpenAIAgentsInstrumentor().instrument()

        # Initialize Langfuse client
        _ = get_client()  # Initialize client for side effects

        logger.info("Langfuse instrumentation initialized", extra={
            "base_url": langfuse_config.base_url
        })

    # 3. Calculate date range
    if not resolved_start or not resolved_end:
        resolved_start, resolved_end = calculate_date_range(
            jira_config.default_resolved_start_offset_days,
            jira_config.default_resolved_end_offset_days
        )

    logger.info(f"Date range: {resolved_start} to {resolved_end}")

    # 4. Build JQL
    jql = build_jql_from_template(
        jira_config.jql_template,
        resolved_start,
        resolved_end
    )

    # 5. Execute workflows
    issues = await fetch_issue_workflow(
        jql,
        jira_config.latest_status_field_id
    )

    categorization_report = await categorization_workflow(
        issues,
        batch_config,
        llm_config,
        output_config
    )

    # 6. Conditional evaluation
    if eval_config.enable_evaluation:
        logger.info("Evaluation enabled, running LLM-as-Judge")
        evaluation = await evaluation_categorization_workflow(
            categorization_report,
            llm_config
        )

        # Append evaluation to report as formatted markdown (not raw data structure)
        categorization_report += "\n\n---\n\n## Evaluation Results\n\n"
        categorization_report += f"**Total Score**: {evaluation.total_score}/25\n\n"
        categorization_report += f"**Overall Assessment**: {evaluation.overall_assessment}\n\n"
        categorization_report += "### Quality Checkpoints\n\n"

        for checkpoint in evaluation.checkpoints:
            categorization_report += f"#### {checkpoint.name}\n"
            categorization_report += f"- **Score**: {checkpoint.score}/5\n"
            categorization_report += f"- **Justification**: {checkpoint.justification}\n\n"
    else:
        logger.info("Evaluation disabled (enable_evaluation=False)")

    # 7. Save report
    # Get RCA analysis subtype config for output settings
    # NOTE: output_directory is at parent level (QAAssistantOutputConfigV2)
    # filename_prefix and weaviate_collection_name are in subtype (OutputSubtypeConfig)
    rca_analysis_config = output_config.get_rca_analysis_config()
    output_config.output_directory.mkdir(parents=True, exist_ok=True)
    output_path = output_config.output_directory / generate_output_filename(
        rca_analysis_config.filename_prefix,
        datetime.now()
    )

    output_path.write_text(categorization_report)
    logger.info(f"Report saved to {output_path}")

    return output_path


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "run_rca_categorization_pipeline",
    "fetch_issue_workflow",
    "categorization_workflow",
    "evaluation_categorization_workflow",
]
