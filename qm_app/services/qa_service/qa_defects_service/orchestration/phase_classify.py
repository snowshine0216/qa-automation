"""
QA Defects Orchestration - Phase 4: Classification (Optional)

This module implements the two-phase classification for large defect lists.
It is triggered when defect count >= categorize_threshold (default: 20).

Phase 4 performs:
1. Schema Generation: Analyze defect titles to generate a fixed category schema
2. Category Assignment: Assign each defect to a category using the fixed schema

This creates an IssueCategoryPlan that groups defects logically, enabling:
- Organized reporting by category
- Parallel processing of categories in downstream phases
- Better cognitive load management for QA engineers reviewing large reports

Design Reference: docs/8_TDD_PHASE_4_CLASSIFY.md
"""

import asyncio
import random
from dataclasses import dataclass
from typing import List, Optional, Dict

from agents import Runner

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsOrchestrationConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    CategorySchema,
    IssueCategoryPlan,
    IssueCategoryBucket,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    DefectContextItem,
)
from qm_app.services.qa_service.qa_defects_service.sub_agents.category_schema_agent import (
    create_category_schema_agent,
    render_schema_user_message,
)
from qm_app.services.qa_service.qa_defects_service.sub_agents.category_assignment_agent import (
    create_category_assignment_agent,
    render_assignment_user_message,
)
from qm_app.utils.logger import app_logger as logger


# =============================================================================
# Result Types
# =============================================================================


@dataclass(frozen=True)
class ClassifyResult:
    """
    Result of classification phase.

    Immutable dataclass containing:
    - success: Whether the phase completed (even with graceful degradation)
    - category_plan: IssueCategoryPlan if classification was performed
    - should_classify: Whether classification was actually performed
    - schema: CategorySchema used (for debugging/auditing)
    - error: Error message if graceful degradation occurred
    """

    success: bool
    category_plan: Optional[IssueCategoryPlan] = None
    should_classify: bool = False
    schema: Optional[CategorySchema] = None
    error: Optional[str] = None


# =============================================================================
# Configuration
# =============================================================================


def _get_orchestration_config() -> QADefectsOrchestrationConfig:
    """
    Get orchestration configuration from YAML.

    Returns:
        QADefectsOrchestrationConfig with categorize_threshold, schema_sample_threshold,
        classification_batch_size, and classify_max_concurrency.
    """
    config_service = get_config_service()
    return QADefectsOrchestrationConfig.from_config(config_service)


def should_classify_defects(defect_count: int) -> bool:
    """
    Check if defect count exceeds categorize_threshold.

    Pure function using config values.

    Args:
        defect_count: Number of defects to analyze

    Returns:
        True if classification should be performed
    """
    return _get_orchestration_config().should_classify(defect_count)


# =============================================================================
# Title Extraction and Sampling (Pure Functions)
# =============================================================================


def extract_defect_titles(context_items: List[DefectContextItem]) -> List[str]:
    """
    Extract issue titles from defect context items.

    Pure function that filters successful items and extracts titles.

    Args:
        context_items: List of DefectContextItem from Phase 3

    Returns:
        List of issue titles (summary field)
    """
    return [
        item.issue.summary
        for item in context_items
        if item.success and item.issue and item.issue.summary
    ]


def sample_titles_for_schema(
    titles: List[str],
    sample_threshold: int,
    seed: int = 42,
) -> List[str]:
    """
    Sample representative titles if count exceeds threshold.

    Uses stratified sampling to ensure diversity:
    1. Take first 10% (recent/important items)
    2. Take last 10% (recent items)
    3. Random sample from middle 80%

    Pure function with deterministic seed for reproducibility.

    Args:
        titles: All defect titles
        sample_threshold: Max titles before sampling
        seed: Random seed for reproducibility

    Returns:
        Sampled titles if count > threshold, otherwise all titles
    """
    if len(titles) <= sample_threshold:
        return titles

    random.seed(seed)

    # Stratified sampling
    first_10_pct = max(1, sample_threshold // 10)
    last_10_pct = max(1, sample_threshold // 10)
    middle_count = sample_threshold - first_10_pct - last_10_pct

    first_portion = titles[:first_10_pct]
    last_portion = titles[-last_10_pct:]

    middle_titles = titles[first_10_pct:-last_10_pct] if last_10_pct > 0 else titles[first_10_pct:]
    middle_portion = random.sample(
        middle_titles,
        min(middle_count, len(middle_titles)),
    )

    return first_portion + middle_portion + last_portion


# =============================================================================
# Schema Generation
# =============================================================================


async def generate_category_schema(
    defect_titles: List[str],
    orch_config: QADefectsOrchestrationConfig,
) -> CategorySchema:
    """
    Generate category schema from defect titles.

    This function:
    1. Samples titles if count > schema_sample_threshold
    2. Creates CategorySchemaAgent
    3. Runs agent to generate CategorySchema

    Args:
        defect_titles: List of issue titles
        orch_config: Orchestration config with sample_threshold

    Returns:
        CategorySchema with fixed category definitions

    Raises:
        Exception: If agent run fails
    """
    # Sample titles if needed
    sampled_titles = sample_titles_for_schema(
        titles=defect_titles,
        sample_threshold=orch_config.schema_sample_threshold,
    )

    logger.info(
        f"Phase 4: Generating schema from {len(sampled_titles)} titles "
        f"(sampled from {len(defect_titles)})"
    )

    # Create agent and run
    agent = create_category_schema_agent()
    user_message = render_schema_user_message(sampled_titles)

    result = await Runner.run(agent, user_message)
    schema: CategorySchema = result.final_output

    # Update metadata
    schema = schema.model_copy(update={"total_titles_analyzed": len(sampled_titles)})

    logger.info(
        f"Phase 4: Generated schema with {schema.category_count} categories: "
        f"{schema.category_names}"
    )

    return schema


# =============================================================================
# Defect Preparation and Batching (Pure Functions)
# =============================================================================


def prepare_defects_for_assignment(
    context_items: List[DefectContextItem],
) -> List[dict]:
    """
    Prepare defects as minimal dicts for assignment agent.

    Pure function that extracts only issue_key and title.

    Args:
        context_items: List of DefectContextItem

    Returns:
        List of {"issue_key": str, "title": str} dicts
    """
    return [
        {
            "issue_key": item.issue.issue_key,
            "title": item.issue.summary,
        }
        for item in context_items
        if item.success and item.issue
    ]


def split_into_batches(
    items: List[dict],
    batch_size: int,
) -> List[List[dict]]:
    """
    Split items into batches for parallel processing.

    Pure function for chunking.

    Args:
        items: List of items to batch
        batch_size: Max items per batch

    Returns:
        List of batches
    """
    return [items[i: i + batch_size] for i in range(0, len(items), batch_size)]


# =============================================================================
# Category Assignment
# =============================================================================


async def assign_single_batch(
    schema: CategorySchema,
    defects: List[dict],
) -> IssueCategoryPlan:
    """
    Assign a single batch of defects to categories.

    Args:
        schema: Fixed category schema (MUST be same for all batches)
        defects: List of {"issue_key": str, "title": str}

    Returns:
        IssueCategoryPlan for this batch

    Raises:
        Exception: If agent run fails
    """
    agent = create_category_assignment_agent(schema)
    user_message = render_assignment_user_message(defects)

    result = await Runner.run(agent, user_message)
    return result.final_output


async def assign_categories_batched(
    schema: CategorySchema,
    defect_items: List[DefectContextItem],
    orch_config: QADefectsOrchestrationConfig,
) -> IssueCategoryPlan:
    """
    Assign defects to categories using fixed schema, with batching.

    This function:
    1. Prepares defects for assignment
    2. Splits into batches if count > classification_batch_size
    3. Runs batches in parallel with BOUNDED concurrency (using Semaphore)
    4. Merges batch results into single IssueCategoryPlan
    5. Validates merged plan against schema (strict mode)

    Args:
        schema: CategorySchema from generate_category_schema
        defect_items: Defect contexts to assign
        orch_config: Orchestration config with batch_size and classify_max_concurrency

    Returns:
        IssueCategoryPlan with all defects categorized

    Note:
        Concurrency is bounded by orch_config.classify_max_concurrency to prevent
        rate limiting from the LLM provider.
    """
    # Prepare defects
    defects = prepare_defects_for_assignment(defect_items)

    if not defects:
        return IssueCategoryPlan(buckets=[], total_issues=0)

    # Split into batches
    batches = split_into_batches(defects, orch_config.classification_batch_size)

    logger.info(
        f"Phase 4: Assigning {len(defects)} defects in {len(batches)} batch(es) "
        f"(max_concurrency={orch_config.classify_max_concurrency})"
    )

    # Run batch assignments
    if len(batches) == 1:
        # Single batch - no parallelism needed
        return await assign_single_batch(schema, batches[0])

    # Multiple batches - bounded parallel execution using Semaphore
    semaphore = asyncio.Semaphore(orch_config.classify_max_concurrency)

    async def bounded_assign(batch: List[dict]) -> IssueCategoryPlan:
        """Execute single batch assignment with semaphore-bounded concurrency."""
        async with semaphore:
            return await assign_single_batch(schema, batch)

    tasks = [bounded_assign(batch) for batch in batches]
    batch_results = await asyncio.gather(*tasks, return_exceptions=True)

    # Handle partial failures
    successful_results: List[IssueCategoryPlan] = []
    failed_count = 0

    for result in batch_results:
        if isinstance(result, IssueCategoryPlan):
            successful_results.append(result)
        elif isinstance(result, Exception):
            failed_count += 1
            logger.warning(f"Batch assignment failed: {result}")

    if not successful_results:
        raise Exception(f"All {len(batches)} batch assignments failed")

    if failed_count > 0:
        logger.warning(
            f"Phase 4: {failed_count} of {len(batches)} batch assignments failed"
        )

    # Merge results with schema enforcement
    return merge_category_plans(successful_results, schema)


# =============================================================================
# Plan Merging with Schema Enforcement (Pure Function)
# =============================================================================


def merge_category_plans(
    plans: List[IssueCategoryPlan],
    schema: Optional[CategorySchema] = None,
) -> IssueCategoryPlan:
    """
    Merge multiple IssueCategoryPlan objects into one.

    Combines buckets by category name, preserving priority order.
    If schema is provided, enforces strict schema compliance by reassigning
    unknown categories to "Uncategorized".

    Pure function for merging batch results.

    Args:
        plans: List of IssueCategoryPlan from batches
        schema: Optional CategorySchema for strict validation. If provided,
                any bucket with a category_name not in schema.category_names
                will be merged into an "Uncategorized" bucket.

    Returns:
        Single merged IssueCategoryPlan with schema-compliant categories
    """
    if not plans:
        return IssueCategoryPlan(buckets=[], total_issues=0)

    if len(plans) == 1 and schema is None:
        return plans[0]

    # Build valid category set from schema (if provided)
    valid_names = set(schema.category_names) if schema else None

    # Group issue_keys by category name
    category_map: Dict[str, dict] = {}
    uncategorized_keys: List[str] = []

    for plan in plans:
        for bucket in plan.buckets:
            # Schema enforcement: check if category is valid
            if valid_names and bucket.category_name not in valid_names:
                logger.warning(
                    f"Schema drift detected: '{bucket.category_name}' not in schema. "
                    f"Reassigning {len(bucket.issue_keys)} issues to 'Uncategorized'."
                )
                uncategorized_keys.extend(bucket.issue_keys)
                continue

            if bucket.category_name not in category_map:
                category_map[bucket.category_name] = {
                    "issue_keys": [],
                    "rationale": bucket.rationale,
                    "priority_order": bucket.priority_order,
                }
            category_map[bucket.category_name]["issue_keys"].extend(bucket.issue_keys)

    # Create merged buckets
    merged_buckets = [
        IssueCategoryBucket(
            category_name=name,
            issue_keys=data["issue_keys"],
            rationale=data["rationale"],
            priority_order=data["priority_order"],
        )
        for name, data in category_map.items()
    ]

    # Add "Uncategorized" bucket if there are orphaned issues
    if uncategorized_keys:
        merged_buckets.append(
            IssueCategoryBucket(
                category_name="Uncategorized",
                issue_keys=uncategorized_keys,
                rationale="Issues with hallucinated or invalid category names",
                priority_order=999,  # Lowest priority
            )
        )

    return IssueCategoryPlan.from_buckets(merged_buckets)


# =============================================================================
# Validation (Pure Function)
# =============================================================================


def validate_category_plan(
    plan: IssueCategoryPlan,
    expected_count: int,
    schema: CategorySchema,
) -> List[str]:
    """
    Validate IssueCategoryPlan against expected constraints.

    Returns list of validation errors (empty if valid).

    Args:
        plan: The category plan to validate
        expected_count: Expected total number of issues
        schema: The CategorySchema used for assignment

    Returns:
        List of validation error messages (empty if valid)
    """
    errors = []

    # Check total count
    if plan.total_issues != expected_count:
        errors.append(f"Expected {expected_count} issues, got {plan.total_issues}")

    # Check category names match schema (excluding "Uncategorized" which is added by merge)
    valid_names = set(schema.category_names) | {"Uncategorized"}
    for bucket in plan.buckets:
        if bucket.category_name not in valid_names:
            errors.append(f"Unknown category: {bucket.category_name}")

    # Check for duplicate issue keys
    all_keys = plan.get_all_issue_keys()
    if len(all_keys) != len(set(all_keys)):
        errors.append("Duplicate issue keys found across categories")

    return errors


# =============================================================================
# Phase Implementation
# =============================================================================


async def classify_defects_phase(
    context_items: List[DefectContextItem],
) -> ClassifyResult:
    """
    Phase 4: Two-phase classification for large lists.

    This phase (only when count >= categorize_threshold):
    1. Extract and optionally sample defect titles
    2. Generate CategorySchema from titles
    3. Assign all defects to categories using fixed schema
    4. Validate the merged plan against schema and expected count

    Graceful Degradation:
    - If classification fails, return success=True with should_classify=False
    - Downstream phases can proceed without categories

    Args:
        context_items: Defect contexts from Phase 3

    Returns:
        ClassifyResult with IssueCategoryPlan if classification performed
    """
    defect_count = len(context_items)
    orch_config = _get_orchestration_config()

    # Check threshold
    if not orch_config.should_classify(defect_count):
        logger.info(
            f"Phase 4: Skipping classification ({defect_count} < "
            f"{orch_config.categorize_threshold} threshold)"
        )
        return ClassifyResult(success=True, should_classify=False)

    logger.info(f"Phase 4: Starting classification for {defect_count} defects")

    try:
        # Step 1: Extract titles
        defect_titles = extract_defect_titles(context_items)

        if not defect_titles:
            return ClassifyResult(
                success=True,
                should_classify=False,
                error="No valid defect titles to classify",
            )

        # Step 2: Generate category schema
        schema = await generate_category_schema(defect_titles, orch_config)

        # Step 3: Assign defects to categories (with bounded concurrency)
        category_plan = await assign_categories_batched(
            schema=schema,
            defect_items=context_items,
            orch_config=orch_config,
        )

        # Step 4: Validate the category plan against schema
        expected_count = len([item for item in context_items if item.success])
        validation_errors = validate_category_plan(
            plan=category_plan,
            expected_count=expected_count,
            schema=schema,
        )

        if validation_errors:
            # Log validation warnings but don't fail - schema enforcement in merge
            # already handles unknown categories by reassigning to "Uncategorized"
            for error in validation_errors:
                logger.warning(f"Phase 4 validation warning: {error}")

        logger.info(
            f"Phase 4: Successfully classified {category_plan.total_issues} defects "
            f"into {len(category_plan.buckets)} categories"
        )

        return ClassifyResult(
            success=True,
            category_plan=category_plan,
            should_classify=True,
            schema=schema,
        )

    except Exception as e:
        logger.error(f"Phase 4 classification failed: {str(e)}")
        # Graceful degradation - proceed without categories
        return ClassifyResult(
            success=True,  # Allow downstream to continue
            should_classify=False,
            error=f"Classification failed: {str(e)}",
        )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "ClassifyResult",
    "should_classify_defects",
    "extract_defect_titles",
    "sample_titles_for_schema",
    "generate_category_schema",
    "prepare_defects_for_assignment",
    "split_into_batches",
    "assign_single_batch",
    "assign_categories_batched",
    "merge_category_plans",
    "validate_category_plan",
    "classify_defects_phase",
]
