"""
QA Defects Orchestration - Phase 5: Synthesis (v1.1 - Category-Aware)

This module implements the synthesis phase of the orchestrator.
It uses a two-tier category-aware approach:
- Tier 1: Synthesize each category independently (with optional chunking)
- Tier 2: Combine all CategorySynthesis into final FeatureReport

Fallback: Direct synthesis when no categories are available.

Design Reference: docs/10_TDD_PHASE_5_SYNTHESIZE.md (v1.1)
"""

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, TYPE_CHECKING

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsOrchestrationConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
    PartialSynthesis,
    CategorySynthesis,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    IssueCategoryPlan,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
)
from qm_app.utils.logger import app_logger as logger

# Forward references for combine functions (v1.2 - Token Optimization)
if TYPE_CHECKING:
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
        FinalSynthesisLLMOutput,
    )
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
        RiskDistribution,
    )


# =============================================================================
# Result Types
# =============================================================================


@dataclass(frozen=True)
class SynthesizeResult:
    """
    Result of synthesis phase.

    Immutable dataclass containing the synthesized FeatureReport.
    """

    success: bool
    report: Optional[FeatureReport] = None
    error: Optional[str] = None


# =============================================================================
# Configuration
# =============================================================================


def _get_orchestration_config() -> QADefectsOrchestrationConfig:
    """
    Get orchestration configuration from YAML.

    Returns:
        QADefectsOrchestrationConfig with synthesis settings
    """
    config_service = get_config_service()
    return QADefectsOrchestrationConfig.from_config(config_service)


# =============================================================================
# Pure Helper Functions
# =============================================================================


def chunk_summaries(
    summaries: List[DefectSummary],
    chunk_size: int,
) -> List[List[DefectSummary]]:
    """
    Split summaries into chunks for parallel reduction.

    Pure function for chunking.

    Args:
        summaries: List of DefectSummary objects
        chunk_size: Size of each chunk

    Returns:
        List of chunks (each chunk is a list of DefectSummary)
    """
    return [
        summaries[i: i + chunk_size] for i in range(0, len(summaries), chunk_size)
    ]


def group_summaries_by_category(
    summaries: List[DefectSummary],
) -> Dict[str, List[DefectSummary]]:
    """
    Group DefectSummary objects by category.

    Pure function that groups summaries. Summaries without a category
    are grouped under "Uncategorized".

    Args:
        summaries: List of DefectSummary (with optional category field)

    Returns:
        Dict mapping category_name -> list of summaries in that category
    """
    groups: Dict[str, List[DefectSummary]] = defaultdict(list)

    for summary in summaries:
        category = summary.category or "Uncategorized"
        groups[category].append(summary)

    return dict(groups)


def has_categories(summaries: List[DefectSummary]) -> bool:
    """Check if any summary has a category assigned."""
    return any(s.category is not None for s in summaries)


def merge_partial_reports(partials: List[PartialSynthesis]) -> PartialSynthesis:
    """
    Merge multiple PartialSynthesis into one.

    Pure function that combines aggregations.

    Args:
        partials: List of PartialSynthesis to merge

    Returns:
        Merged PartialSynthesis

    Raises:
        ValueError: If partials list is empty
    """
    if not partials:
        raise ValueError("Cannot merge empty list of partials")

    if len(partials) == 1:
        return partials[0]

    result = partials[0]
    for partial in partials[1:]:
        result = result.merge(partial)

    return result


# =============================================================================
# Combine Functions (v1.2 - Token Optimization)
# =============================================================================


def _compute_risk_distribution_from_categories(
    category_syntheses: List[CategorySynthesis],
) -> "RiskDistribution":
    """
    Compute aggregated risk distribution from all category syntheses.

    Pure function that merges risk keys from all categories.

    Args:
        category_syntheses: List of CategorySynthesis from Tier 1

    Returns:
        RiskDistribution with counts and issue keys
    """
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
        RiskDistribution,
    )

    high_keys: List[str] = []
    medium_keys: List[str] = []
    low_keys: List[str] = []

    for cs in category_syntheses:
        high_keys.extend(cs.high_risk_keys)
        medium_keys.extend(cs.medium_risk_keys)
        low_keys.extend(cs.low_risk_keys)

    return RiskDistribution(
        high_count=len(high_keys),
        medium_count=len(medium_keys),
        low_count=len(low_keys),
        high_issue_keys=high_keys,
        medium_issue_keys=medium_keys,
        low_issue_keys=low_keys,
    )


def _derive_status_from_categories(
    category_syntheses: List[CategorySynthesis],
) -> str:
    """
    Derive current status from category data.

    Pure function. For now, returns a fixed status.
    Can be enhanced to compute from defects if needed.

    Args:
        category_syntheses: List of CategorySynthesis from Tier 1

    Returns:
        Status string (currently always "Analysis Complete")
    """
    # For now, return a fixed status; can be enhanced to compute from defects
    return "Analysis Complete"


def combine_to_feature_report_category(
    llm_output: "FinalSynthesisLLMOutput",
    category_syntheses: List[CategorySynthesis],
    feature_id: str,
    focus_context: Optional[str] = None,
    category_groups: Optional[Dict[str, List[DefectSummary]]] = None,
) -> FeatureReport:
    """
    Combine LLM synthesis output with constructable data into FeatureReport.

    This function constructs the final FeatureReport by:
    1. Using LLM-generated fields from FinalSynthesisLLMOutput
    2. Converting CategorySynthesis list to categorized_defects (with defects populated)
    3. Computing risk_distribution from category data
    4. Setting metadata fields (feature_id, focus_context, timestamp)

    Preconditions:
        - llm_output: Must be a valid FinalSynthesisLLMOutput (not None)
        - category_syntheses: Must have len > 0 (empty list not supported)
        - feature_id: Must be non-empty string

    Args:
        llm_output: Slim LLM output with synthesized fields
        category_syntheses: List of CategorySynthesis from Tier 1 (len > 0)
        feature_id: Feature/analysis identifier
        focus_context: Optional user focus areas
        category_groups: Optional dict mapping category_name -> List[DefectSummary].
                         Used to populate defects in each CategoryAnalysisResult.

    Returns:
        Complete FeatureReport ready for rendering

    Raises:
        ValueError: If category_syntheses is empty or feature_id is empty
    """
    # Precondition validation
    if not category_syntheses:
        raise ValueError("category_syntheses must not be empty")
    if not feature_id:
        raise ValueError("feature_id must be a non-empty string")

    # Convert CategorySynthesis to CategoryAnalysisResult with defects populated
    category_groups = category_groups or {}
    categorized_defects = [
        cs.to_category_analysis_result(
            defects=category_groups.get(cs.category_name, [])
        )
        for cs in category_syntheses
    ]

    # Compute risk distribution from category data
    risk_distribution = _compute_risk_distribution_from_categories(category_syntheses)

    # Derive current status from category_syntheses
    current_status = _derive_status_from_categories(category_syntheses)

    # Construct report without timestamp (pure construction)
    report = FeatureReport(
        # LLM-generated fields
        feature_summary=llm_output.feature_summary,
        overall_risk=llm_output.overall_risk,
        critical_risk_areas=llm_output.critical_risk_areas,
        recommended_strategy_phases=llm_output.recommended_strategy_phases,
        # Constructable fields
        feature_id=feature_id,
        current_status=current_status,
        defects=[],  # Empty for categorized mode
        categorized_defects=categorized_defects,
        risk_distribution=risk_distribution,
        generated_at=None,  # Set via with_timestamp() for testability
        focus_context_used=focus_context,
    )

    # Inject timestamp as final step (side effect isolated)
    return report.with_timestamp()


def compute_risk_distribution_from_summaries(
    summaries: List[DefectSummary],
) -> "RiskDistribution":
    """
    Compute RiskDistribution from DefectSummary list.

    Pure function that aggregates risk levels.

    NOTE: DefectSummary uses uppercase risk levels (HIGH/MEDIUM/LOW).

    Args:
        summaries: List of DefectSummary from Phase 3.5

    Returns:
        RiskDistribution with counts and issue keys
    """
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
        RiskDistribution,
    )

    high_keys: List[str] = []
    medium_keys: List[str] = []
    low_keys: List[str] = []

    for d in summaries:
        if d.risk_level == "HIGH":
            high_keys.append(d.issue_key)
        elif d.risk_level == "MEDIUM":
            medium_keys.append(d.issue_key)
        else:  # LOW
            low_keys.append(d.issue_key)

    return RiskDistribution(
        high_count=len(high_keys),
        medium_count=len(medium_keys),
        low_count=len(low_keys),
        high_issue_keys=high_keys,
        medium_issue_keys=medium_keys,
        low_issue_keys=low_keys,
    )


def combine_to_feature_report_direct(
    llm_output: "FinalSynthesisLLMOutput",
    summaries: List[DefectSummary],
    feature_id: str,
    focus_context: Optional[str] = None,
) -> FeatureReport:
    """
    Combine LLM synthesis output with constructable data for direct mode.

    This function constructs the final FeatureReport for UNCATEGORIZED path by:
    1. Using LLM-generated fields from FinalSynthesisLLMOutput
    2. Passing DefectSummary list directly to defects
    3. Computing risk_distribution from summaries
    4. Setting metadata fields (feature_id, focus_context, timestamp)

    Preconditions:
        - llm_output: Must be a valid FinalSynthesisLLMOutput (not None)
        - summaries: Can be empty list (generates report with 0 defects)
        - feature_id: Must be non-empty string

    Args:
        llm_output: Slim LLM output with synthesized fields (same model as categorized mode)
        summaries: List of DefectSummary from Phase 3.5
        feature_id: Feature/analysis identifier
        focus_context: Optional user focus areas

    Returns:
        Complete FeatureReport ready for rendering (uncategorized mode)

    Raises:
        ValueError: If feature_id is empty
    """
    # Precondition validation
    if not feature_id:
        raise ValueError("feature_id must be a non-empty string")

    # Compute risk distribution from summaries
    risk_distribution = compute_risk_distribution_from_summaries(summaries)

    # Construct report without timestamp (pure construction)
    report = FeatureReport(
        # LLM-generated fields
        feature_summary=llm_output.feature_summary,
        overall_risk=llm_output.overall_risk,
        critical_risk_areas=llm_output.critical_risk_areas,
        recommended_strategy_phases=llm_output.recommended_strategy_phases,
        # Constructable fields
        feature_id=feature_id,
        current_status="Analysis Complete",
        defects=summaries,  # Pass DefectSummary list directly
        categorized_defects=None,  # Empty for direct mode
        risk_distribution=risk_distribution,
        generated_at=None,  # Set via with_timestamp() for testability
        focus_context_used=focus_context,
    )

    # Inject timestamp as final step (side effect isolated)
    return report.with_timestamp()


# =============================================================================
# Chunk Synthesis (Within Category)
# =============================================================================


async def synthesize_chunk(
    summaries: List[DefectSummary],
    category_name: Optional[str] = None,
    focus_context: Optional[str] = None,
) -> PartialSynthesis:
    """
    Synthesize a single chunk of DefectSummary into PartialSynthesis.

    Args:
        summaries: Chunk of defect summaries
        category_name: Category context for the chunk
        focus_context: Optional user focus areas

    Returns:
        PartialSynthesis with aggregated patterns
    """
    from agents import Runner

    from qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent import (
        create_chunk_synthesis_agent,
        render_chunk_user_message,
    )

    agent = create_chunk_synthesis_agent(
        category_name=category_name,
        focus_context=focus_context,
    )
    user_message = render_chunk_user_message(summaries, category_name=category_name)

    result = await Runner.run(agent, user_message)
    return result.final_output


async def synthesize_chunks_parallel(
    chunks: List[List[DefectSummary]],
    category_name: Optional[str],
    max_concurrency: int,
    focus_context: Optional[str] = None,
) -> List[PartialSynthesis]:
    """
    Synthesize multiple chunks in parallel with bounded concurrency.

    Args:
        chunks: List of DefectSummary chunks
        category_name: Category context for all chunks
        max_concurrency: Max concurrent LLM calls
        focus_context: Optional user focus areas

    Returns:
        List of PartialSynthesis objects

    Raises:
        RuntimeError: If all chunk syntheses fail
    """
    semaphore = asyncio.Semaphore(max_concurrency)

    async def synthesize_with_semaphore(
        chunk: List[DefectSummary],
    ) -> PartialSynthesis:
        async with semaphore:
            return await synthesize_chunk(
                chunk,
                category_name=category_name,
                focus_context=focus_context,
            )

    tasks = [synthesize_with_semaphore(chunk) for chunk in chunks]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Filter out failures
    successes = [r for r in results if isinstance(r, PartialSynthesis)]
    failures = [r for r in results if isinstance(r, Exception)]

    if failures:
        logger.warning(
            f"Phase 5: {len(failures)} of {len(results)} chunk syntheses failed "
            f"for category '{category_name}'"
        )

    if not successes:
        raise RuntimeError(f"All chunk syntheses failed for category '{category_name}'")

    return successes


# =============================================================================
# Category Synthesis (v1.1 - Tier 1)
# =============================================================================


async def synthesize_category_direct(
    summaries: List[DefectSummary],
    category_name: str,
    category_priority: int = 0,
    focus_context: Optional[str] = None,
) -> CategorySynthesis:
    """
    Synthesize all summaries in a category directly (no chunking).

    Used when category size <= synthesis_chunk_size.

    Args:
        summaries: All DefectSummary objects in this category
        category_name: Name of the category
        category_priority: Priority order from Phase 4 schema
        focus_context: Optional user focus areas

    Returns:
        CategorySynthesis for this category
    """
    from agents import Runner

    from qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent import (
        create_category_synthesis_agent,
        render_category_user_message,
    )

    agent = create_category_synthesis_agent(
        category_name=category_name,
        category_priority=category_priority,
        focus_context=focus_context,
    )
    user_message = render_category_user_message(
        summaries=summaries,
        category_name=category_name,
        category_priority=category_priority,
    )

    result = await Runner.run(agent, user_message)
    return result.final_output


async def synthesize_category_from_partial(
    merged_partial: PartialSynthesis,
    category_name: str,
    category_priority: int = 0,
    focus_context: Optional[str] = None,
) -> CategorySynthesis:
    """
    Synthesize a CategorySynthesis from merged PartialSynthesis.

    Used when category size > synthesis_chunk_size after chunk-reduce.

    Args:
        merged_partial: Merged partial from chunk synthesis
        category_name: Name of the category
        category_priority: Priority order from Phase 4 schema
        focus_context: Optional user focus areas

    Returns:
        CategorySynthesis for this category
    """
    from agents import Runner

    from qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent import (
        create_category_synthesis_agent,
        render_category_from_partial_user_message,
    )

    agent = create_category_synthesis_agent(
        category_name=category_name,
        category_priority=category_priority,
        focus_context=focus_context,
    )
    user_message = render_category_from_partial_user_message(
        merged_partial=merged_partial,
        category_name=category_name,
        category_priority=category_priority,
    )

    result = await Runner.run(agent, user_message)
    return result.final_output


async def synthesize_single_category(
    summaries: List[DefectSummary],
    category_name: str,
    category_priority: int,
    orch_config: QADefectsOrchestrationConfig,
    focus_context: Optional[str] = None,
) -> CategorySynthesis:
    """
    Synthesize a single category, using chunking if needed.

    Decision logic:
    - If len(summaries) <= synthesis_chunk_size → direct synthesis
    - If len(summaries) > synthesis_chunk_size → chunk → reduce → synthesize

    Args:
        summaries: DefectSummary objects in this category
        category_name: Name of the category
        category_priority: Priority order
        orch_config: Orchestration configuration
        focus_context: Optional user focus areas

    Returns:
        CategorySynthesis for this category
    """
    if len(summaries) <= orch_config.synthesis_chunk_size:
        # Direct synthesis for small categories
        logger.info(
            f"Phase 5: Direct synthesis for category '{category_name}' "
            f"({len(summaries)} items)"
        )
        return await synthesize_category_direct(
            summaries=summaries,
            category_name=category_name,
            category_priority=category_priority,
            focus_context=focus_context,
        )
    else:
        # Chunk-reduce for large categories
        logger.info(
            f"Phase 5: Chunk-reduce synthesis for category '{category_name}' "
            f"({len(summaries)} items, chunk_size={orch_config.synthesis_chunk_size})"
        )

        # Chunk within this category
        chunks = chunk_summaries(summaries, orch_config.synthesis_chunk_size)

        # Parallel chunk synthesis
        partials = await synthesize_chunks_parallel(
            chunks=chunks,
            category_name=category_name,
            max_concurrency=orch_config.synthesis_max_chunks,
            focus_context=focus_context,
        )

        # Merge partial reports
        merged = merge_partial_reports(partials)

        # Synthesize category from merged partial
        return await synthesize_category_from_partial(
            merged_partial=merged,
            category_name=category_name,
            category_priority=category_priority,
            focus_context=focus_context,
        )


async def synthesize_all_categories(
    category_groups: Dict[str, List[DefectSummary]],
    category_plan: Optional[IssueCategoryPlan],
    orch_config: QADefectsOrchestrationConfig,
    focus_context: Optional[str] = None,
) -> List[CategorySynthesis]:
    """
    Synthesize all categories in parallel with bounded concurrency.

    Args:
        category_groups: Dict of category_name -> summaries
        category_plan: Optional IssueCategoryPlan from Phase 4 (for priority info)
        orch_config: Orchestration configuration
        focus_context: Optional user focus areas

    Returns:
        List of CategorySynthesis objects (one per category, sorted by priority)

    Raises:
        RuntimeError: If all category syntheses fail
    """
    semaphore = asyncio.Semaphore(orch_config.synthesis_max_categories_parallel)

    def get_priority(cat_name: str) -> int:
        """Get priority from category plan, default to 99."""
        if category_plan:
            bucket = category_plan.get_bucket_by_name(cat_name)
            if bucket:
                return bucket.priority_order
        return 99

    async def synthesize_with_semaphore(
        cat_name: str,
        cat_summaries: List[DefectSummary],
    ) -> CategorySynthesis:
        async with semaphore:
            return await synthesize_single_category(
                summaries=cat_summaries,
                category_name=cat_name,
                category_priority=get_priority(cat_name),
                orch_config=orch_config,
                focus_context=focus_context,
            )

    tasks = [
        synthesize_with_semaphore(cat_name, cat_summaries)
        for cat_name, cat_summaries in category_groups.items()
    ]

    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Filter out failures
    successes = [r for r in results if isinstance(r, CategorySynthesis)]
    failures = [
        (cat_name, r)
        for (cat_name, _), r in zip(category_groups.items(), results)
        if isinstance(r, Exception)
    ]

    if failures:
        failed_cats = [cat_name for cat_name, _ in failures]
        logger.warning(
            f"Phase 5: {len(failures)} category syntheses failed: {failed_cats}"
        )

    if not successes:
        raise RuntimeError("All category syntheses failed")

    # Sort by priority
    return sorted(successes, key=lambda cs: cs.category_priority)


# =============================================================================
# Final Synthesis (v1.1 - Tier 2)
# =============================================================================


async def synthesize_final_from_categories(
    category_syntheses: List[CategorySynthesis],
    feature_id: str,
    focus_context: Optional[str],
    category_groups: Optional[Dict[str, List[DefectSummary]]] = None,
) -> FeatureReport:
    """
    Generate final FeatureReport from CategorySynthesis objects.

    This is Tier 2 of the category-aware synthesis.

    OPTIMIZED (v1.2): LLM only generates synthesized fields (feature_summary,
    overall_risk, critical_risk_areas, recommended_strategy_phases).
    All other fields are constructed programmatically via combine_to_feature_report_category().

    Args:
        category_syntheses: List of CategorySynthesis from Tier 1
        feature_id: Feature or analysis identifier
        focus_context: User's focus areas
        category_groups: Optional dict mapping category_name -> List[DefectSummary].
                         Used to populate defects in each CategoryAnalysisResult.

    Returns:
        Final FeatureReport with categorized_defects populated (including defects list)
    """
    from agents import Runner

    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
        FinalSynthesisLLMOutput,
    )
    from qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent import (
        create_final_from_categories_agent,
        render_final_from_categories_user_message,
    )

    # LLM generates ONLY synthesized fields (slim output)
    agent = create_final_from_categories_agent(focus_context=focus_context)
    user_message = render_final_from_categories_user_message(
        category_syntheses=category_syntheses,
        feature_id=feature_id,
    )

    result = await Runner.run(agent, user_message)
    llm_output: FinalSynthesisLLMOutput = result.final_output

    # Combine LLM output with constructable data (including defects per category)
    return combine_to_feature_report_category(
        llm_output=llm_output,
        category_syntheses=category_syntheses,
        feature_id=feature_id,
        focus_context=focus_context,
        category_groups=category_groups,
    )


# =============================================================================
# Direct Synthesis (Fallback for Uncategorized)
# =============================================================================


async def synthesize_direct(
    summaries: List[DefectSummary],
    feature_id: str,
    focus_context: Optional[str],
) -> FeatureReport:
    """
    Direct synthesis for uncategorized lists (fallback path).

    OPTIMIZED (v1.2): LLM only generates synthesized fields.
    All other fields are constructed programmatically via combine_to_feature_report_direct().

    Args:
        summaries: List of defect summaries (uncategorized)
        feature_id: Feature or analysis identifier
        focus_context: User's focus areas

    Returns:
        FeatureReport (with categorized_defects = None, defects = List[DefectSummary])
    """
    from agents import Runner

    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
        FinalSynthesisLLMOutput,
    )
    from qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent import (
        create_direct_synthesis_agent,
        render_direct_user_message,
    )

    # LLM generates ONLY synthesized fields (slim output - same model as categorized)
    agent = create_direct_synthesis_agent(focus_context=focus_context)
    user_message = render_direct_user_message(summaries, feature_id)

    result = await Runner.run(agent, user_message)
    llm_output: FinalSynthesisLLMOutput = result.final_output

    # Combine LLM output with constructable data (pass summaries directly)
    return combine_to_feature_report_direct(
        llm_output=llm_output,
        summaries=summaries,
        feature_id=feature_id,
        focus_context=focus_context,
    )


# =============================================================================
# Phase Entry Point (v1.1 - Category-Aware)
# =============================================================================


async def synthesize_report_phase(
    summaries: List[DefectSummary],
    feature_id: str,
    focus_context: Optional[str],
    category_plan: Optional[IssueCategoryPlan] = None,
) -> SynthesizeResult:
    """
    Phase 5: Category-Aware Synthesis (v1.1)

    Two-tier synthesis when categories are available:
    1. Tier 1: Synthesize each category independently (with optional chunking)
    2. Tier 2: Combine all CategorySynthesis into final FeatureReport

    Fallback: Direct synthesis when no categories.

    Args:
        summaries: DefectSummary objects from Phase 3.5
        feature_id: Feature or analysis identifier
        focus_context: User's focus areas
        category_plan: Optional IssueCategoryPlan from Phase 4

    Returns:
        SynthesizeResult with FeatureReport
    """
    if not summaries:
        return SynthesizeResult(
            success=False,
            error="No summaries to synthesize",
        )

    try:
        orch_config = _get_orchestration_config()

        # Check if we have categories
        if has_categories(summaries):
            # Category-Aware Path (v1.1)
            logger.info(
                f"Phase 5: Using category-aware synthesis for {len(summaries)} summaries"
            )

            # Tier 1: Group by category and synthesize each
            category_groups = group_summaries_by_category(summaries)
            logger.info(
                f"Phase 5: Processing {len(category_groups)} categories: "
                f"{list(category_groups.keys())}"
            )

            category_syntheses = await synthesize_all_categories(
                category_groups=category_groups,
                category_plan=category_plan,
                orch_config=orch_config,
                focus_context=focus_context,
            )

            # Tier 2: Combine into final report (pass category_groups to populate defects)
            report = await synthesize_final_from_categories(
                category_syntheses=category_syntheses,
                feature_id=feature_id,
                focus_context=focus_context,
                category_groups=category_groups,
            )

        else:
            # Fallback: Direct synthesis for uncategorized lists
            logger.info(
                f"Phase 5: Using direct synthesis for {len(summaries)} uncategorized summaries"
            )
            report = await synthesize_direct(
                summaries=summaries,
                feature_id=feature_id,
                focus_context=focus_context,
            )

        logger.info(f"Phase 5: Successfully synthesized report for {feature_id}")

        return SynthesizeResult(
            success=True,
            report=report,
        )

    except Exception as e:
        logger.error(f"Phase 5 failed: {str(e)}")
        return SynthesizeResult(
            success=False,
            error=f"Synthesis failed: {str(e)}",
        )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Result type
    "SynthesizeResult",
    # Pure functions
    "chunk_summaries",
    "group_summaries_by_category",
    "has_categories",
    "merge_partial_reports",
    # Combine functions (v1.2 - Token Optimization)
    "combine_to_feature_report_category",
    "combine_to_feature_report_direct",
    "compute_risk_distribution_from_summaries",
    # Synthesis functions
    "synthesize_chunk",
    "synthesize_chunks_parallel",
    "synthesize_category_direct",
    "synthesize_category_from_partial",
    "synthesize_single_category",
    "synthesize_all_categories",
    "synthesize_final_from_categories",
    "synthesize_direct",
    # Phase entry point
    "synthesize_report_phase",
]
