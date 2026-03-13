"""
QA Defects Orchestration Layer

This module implements ORCHESTRATION VIA CODE (not LLM-driven orchestration).
The Python code controls the flow, calling agents wrapped as tools.

Reference: https://openai.github.io/openai-agents-python/multi_agent/
Pattern: "Orchestrating via code"

Design Reference: docs/5_DESIGN_ORCHESTRATOR.md
"""

from dataclasses import replace

from qm_app.services.qa_service.qa_defects_service.orchestration.phase_intent import (
    classify_intent_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_jql import (
    handle_jql_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_data_fetch import (
    fetch_data_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze import (
    analyze_defects_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_classify import (
    classify_defects_phase,
    should_classify_defects,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize import (
    synthesize_report_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_report import (
    generate_report_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.models import (
    OrchestratorResult,
    PhaseContext,
)
from qm_app.utils.logger import app_logger as logger


# =============================================================================
# Constants
# =============================================================================


FRIENDLY_REJECT_MESSAGE = (
    "I can help with QA defect/feature risk analysis. "
    "Please provide either (1) a Jira feature link, "
    "(2) a Jira issue key, or (3) a JQL query."
)


# =============================================================================
# Main Orchestrator
# =============================================================================


async def process_user_request(user_input: str) -> OrchestratorResult:
    """
    Main orchestration function for QA Defects analysis.

    This is a PYTHON ORCHESTRATION function, NOT an LLM Agent.
    It controls the flow by calling agents as tools.

    Flow:
    1. IntentClassifierAgent → UserIntent (LLM-driven classification)
    2. Python handles JQL generation/validation (deterministic)
    3. Fetch Jira/GitHub data (parallel via asyncio.gather)
    3.5. Analyze each defect in parallel → DefectSummary
    4. [Optional] Classify defects if count >= threshold, merge categories into summaries
    5. Synthesize map-reduce → FeatureReport (with category_plan if available)
    6. ReporterAgent → Markdown output

    Args:
        user_input: Free-text user request

    Returns:
        OrchestratorResult containing the report or error

    Example:
        >>> result = await process_user_request("Analyze feature BCDA-7522")
        >>> if result.success:
        ...     print(result.markdown_output)
    """
    ctx = PhaseContext(user_input=user_input)

    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 1: Intent Classification (LLM Agent)
    # ═══════════════════════════════════════════════════════════════════════
    intent_result = await classify_intent_phase(user_input)

    if not intent_result.success:
        return OrchestratorResult(
            success=False,
            error=intent_result.error,
            friendly_message=FRIENDLY_REJECT_MESSAGE,
        )

    # Update context with intent and derived focus_context
    ctx = replace(
        ctx,
        intent=intent_result.intent,
        focus_context=intent_result.intent.focus_context,
    )

    logger.info(
        f"Intent classified: {intent_result.intent.intent_type}"
        f" | Issue keys: {intent_result.intent.issue_keys}"
    )

    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 2: JQL Handling (Python - Deterministic)
    # ═══════════════════════════════════════════════════════════════════════
    jql_result = await handle_jql_phase(ctx.intent)

    if not jql_result.success:
        return OrchestratorResult(success=False, error=jql_result.error)

    # Update context with JQL and/or issue_keys
    ctx = replace(
        ctx,
        jql=jql_result.jql if jql_result.jql else ctx.jql,
        issue_keys=jql_result.issue_keys if jql_result.issue_keys else ctx.issue_keys,
    )

    logger.info(f"JQL phase complete: jql={ctx.jql}, keys={len(ctx.issue_keys)}")

    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 3: Data Fetching (Parallel via asyncio.gather)
    # ═══════════════════════════════════════════════════════════════════════
    fetch_result = await fetch_data_phase(ctx.jql, ctx.issue_keys)

    if not fetch_result.success:
        return OrchestratorResult(success=False, error=fetch_result.error)

    # Update context with fetched data
    ctx = replace(
        ctx,
        context_result=fetch_result.context_result,
        issue_keys=fetch_result.issue_keys,
    )

    defect_count = len(fetch_result.context_result.items)
    logger.info(f"Data fetch complete: {defect_count} defects, {fetch_result.context_result.total_unique_prs_fetched} PRs")

    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 3.5: Per-Defect Summarization (Parallel)
    # ═══════════════════════════════════════════════════════════════════════
    analyze_result = await analyze_defects_phase(
        ctx.context_result,
        ctx.focus_context,
    )

    if not analyze_result.success:
        return OrchestratorResult(success=False, error=analyze_result.error)

    ctx = replace(ctx, defect_summaries=analyze_result.summaries)
    logger.info(f"Analysis complete: {len(analyze_result.summaries)} summaries")

    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 4: Classification (Optional - Large Lists Only)
    # ═══════════════════════════════════════════════════════════════════════
    if should_classify_defects(defect_count):
        logger.info(f"Classification triggered: {defect_count} >= threshold")
        classify_result = await classify_defects_phase(
            fetch_result.context_result.items
        )

        if classify_result.success and classify_result.category_plan:
            ctx = replace(ctx, category_plan=classify_result.category_plan)
            logger.info(f"Classification complete: {classify_result.category_plan.category_count} categories")

            # Merge categories into defect summaries
            def find_category(issue_key: str) -> str | None:
                for bucket in ctx.category_plan.buckets:
                    if issue_key in bucket.issue_keys:
                        return bucket.category_name
                return None

            ctx = replace(
                ctx,
                defect_summaries=tuple(
                    summary.model_copy(update={"category": cat})
                    if (cat := find_category(summary.issue_key))
                    else summary
                    for summary in ctx.defect_summaries
                ),
            )
            logger.info("Categories merged into defect summaries")
        elif classify_result.error:
            logger.warning(f"Classification failed (continuing): {classify_result.error}")

    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 5: Synthesis (Map-Reduce if count > synthesis_chunk_size)
    # ═══════════════════════════════════════════════════════════════════════
    feature_id = ctx.intent.get_primary_issue_key() or "ANALYSIS"

    synth_result = await synthesize_report_phase(
        summaries=list(ctx.defect_summaries),
        feature_id=feature_id,
        focus_context=ctx.focus_context,
        category_plan=ctx.category_plan,
    )

    if not synth_result.success:
        return OrchestratorResult(success=False, error=synth_result.error)

    logger.info("Synthesis complete")

    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 6: Report Generation (LLM Agent for formatting)
    # ═══════════════════════════════════════════════════════════════════════
    report_result = await generate_report_phase(synth_result.report)

    if not report_result.success:
        return OrchestratorResult(success=False, error=report_result.error)

    logger.info("Report generation complete")

    return OrchestratorResult(
        success=True,
        report=synth_result.report,
        markdown_output=report_result.markdown,
        report_file_path=report_result.file_path,
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "process_user_request",
    "OrchestratorResult",
    "PhaseContext",
    "FRIENDLY_REJECT_MESSAGE",
]
