"""
Synthesis Agent (v1.2 - Token Optimized)

Synthesizes DefectSummary objects into CategorySynthesis or FeatureReport.
Uses OpenAI Agents SDK with structured output.

Agent modes:
1. Chunk Mode: Produces PartialSynthesis from a chunk within a category
2. Category Mode: Produces CategorySynthesis from summaries in one category
3. Final-from-Categories Mode: Produces FinalSynthesisLLMOutput (slim, ~82% token reduction)
4. Direct Mode (Fallback): Produces FinalSynthesisLLMOutput (slim, ~52-66% token reduction)

Design Reference:
- docs/10_TDD_PHASE_5_SYNTHESIZE.md (v1.1)
- docs/12_FIX_PLAN_FEATURE_REPORT_TOKEN_OPTIMIZATION.md (v1.2)
"""

from typing import List, Optional

from agents import Agent, ModelSettings

from qm_app.services.configuration_service import get_config_service
from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsLLMConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
    DEFECT_SUMMARY_LLM_FIELDS,
    PartialSynthesis,
    CategorySynthesis,
    FinalSynthesisLLMOutput,
)
from qm_app.services.shared.openai_client_setup import (
    ensure_openai_client_initialized,
)


PROMPT_FILE = "qa_defects_synthesize.yaml"

# Chunk synthesis (within category)
CHUNK_SYSTEM_TEMPLATE = "synthesis-chunk-system"
CHUNK_USER_TEMPLATE = "synthesis-chunk-user"

# Category synthesis (v1.1)
CATEGORY_SYSTEM_TEMPLATE = "synthesis-category-system"
CATEGORY_USER_TEMPLATE = "synthesis-category-user"

# Final from categories (v1.1)
FINAL_FROM_CATS_SYSTEM_TEMPLATE = "synthesis-final-from-categories-system"
FINAL_FROM_CATS_USER_TEMPLATE = "synthesis-final-from-categories-user"

# Direct synthesis (fallback for uncategorized)
DIRECT_SYSTEM_TEMPLATE = "synthesis-direct-system"
DIRECT_USER_TEMPLATE = "synthesis-direct-user"


# =============================================================================
# Chunk Synthesis (within a category when items > threshold)
# =============================================================================


def create_chunk_synthesis_agent(
    category_name: Optional[str] = None,
    focus_context: Optional[str] = None,
) -> Agent:
    """
    Factory: ChunkSynthesisAgent for chunk processing within a category.

    Args:
        category_name: Optional category context for the chunk
        focus_context: Optional user focus areas

    Returns:
        Agent configured for PartialSynthesis output.
    """
    ensure_openai_client_initialized()

    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=CHUNK_SYSTEM_TEMPLATE,
        context={
            "category_name": category_name,
            "focus_context": focus_context,
        },
    )

    return Agent(
        name="ChunkSynthesisAgent",
        instructions=system_instructions,
        model=llm_config.synthesize_model,
        output_type=PartialSynthesis,
        model_settings=ModelSettings(temperature=0),
    )


# =============================================================================
# Category Synthesis (v1.1 - synthesize all defects in a category)
# =============================================================================


def create_category_synthesis_agent(
    category_name: str,
    category_priority: int = 0,
    focus_context: Optional[str] = None,
) -> Agent:
    """
    Factory: CategorySynthesisAgent for synthesizing all defects in a category.

    Args:
        category_name: Name of the category being synthesized
        category_priority: Priority order from Phase 4 schema
        focus_context: Optional user focus areas

    Returns:
        Agent configured for CategorySynthesis output.
    """
    ensure_openai_client_initialized()

    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=CATEGORY_SYSTEM_TEMPLATE,
        context={
            "category_name": category_name,
            "category_priority": category_priority,
            "focus_context": focus_context,
        },
    )

    return Agent(
        name="CategorySynthesisAgent",
        instructions=system_instructions,
        model=llm_config.synthesize_model,
        output_type=CategorySynthesis,
        model_settings=ModelSettings(temperature=0),
    )


# =============================================================================
# Final from Categories (v1.2 - Token Optimized)
# =============================================================================


def create_final_from_categories_agent(focus_context: Optional[str] = None) -> Agent:
    """
    Factory: FinalFromCategoriesAgent for combining CategorySynthesis into FeatureReport.

    OPTIMIZED (v1.2): Output type changed to FinalSynthesisLLMOutput
    to reduce token usage (~82% reduction). Only synthesized fields are generated by LLM.
    The combine_to_feature_report_category() function constructs the full FeatureReport.

    Args:
        focus_context: Optional user focus areas

    Returns:
        Agent configured for FinalSynthesisLLMOutput output.
    """
    ensure_openai_client_initialized()

    # Resolve forward references (RiskAssessment, RiskArea, TestPhase) before TypeAdapter creation
    FinalSynthesisLLMOutput.model_rebuild_if_needed()

    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=FINAL_FROM_CATS_SYSTEM_TEMPLATE,
        context={"focus_context": focus_context},
    )

    return Agent(
        name="FinalFromCategoriesAgent",
        instructions=system_instructions,
        model=llm_config.synthesize_model,
        output_type=FinalSynthesisLLMOutput,  # CHANGED from FeatureReport (v1.2)
        model_settings=ModelSettings(temperature=0),
    )


# =============================================================================
# Direct Synthesis (v1.2 - Token Optimized)
# =============================================================================


def create_direct_synthesis_agent(focus_context: Optional[str] = None) -> Agent:
    """
    Factory: DirectSynthesisAgent for direct synthesis of uncategorized/small lists.

    OPTIMIZED (v1.2): Output type changed to FinalSynthesisLLMOutput
    to reduce token usage (~52-66% reduction). Uses the SAME model as categorized mode.
    The combine_to_feature_report_direct() function constructs the full FeatureReport.

    Args:
        focus_context: Optional user focus areas

    Returns:
        Agent configured for FinalSynthesisLLMOutput output.
    """
    ensure_openai_client_initialized()

    # Resolve forward references (RiskAssessment, RiskArea, TestPhase) before TypeAdapter creation
    FinalSynthesisLLMOutput.model_rebuild_if_needed()

    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=DIRECT_SYSTEM_TEMPLATE,
        context={"focus_context": focus_context},
    )

    return Agent(
        name="DirectSynthesisAgent",
        instructions=system_instructions,
        model=llm_config.synthesize_model,
        output_type=FinalSynthesisLLMOutput,  # SAME model as categorized mode (v1.2)
        model_settings=ModelSettings(temperature=0),
    )


# =============================================================================
# User Message Renderers
# =============================================================================


def _serialize_summaries_for_llm(summaries: List[DefectSummary]) -> str:
    """Serialize DefectSummary list to JSON with only LLM-relevant fields."""
    import json

    return json.dumps(
        [s.model_dump(include=DEFECT_SUMMARY_LLM_FIELDS) for s in summaries],
        indent=2,
    )


def render_chunk_user_message(
    summaries: List[DefectSummary],
    category_name: Optional[str] = None,
) -> str:
    """Render user message for chunk synthesis within a category."""
    summaries_json = _serialize_summaries_for_llm(summaries)
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=CHUNK_USER_TEMPLATE,
        context={
            "summaries_json": summaries_json,
            "count": len(summaries),
            "category_name": category_name,
        },
    )


def render_category_user_message(
    summaries: List[DefectSummary],
    category_name: str,
    category_priority: int = 0,
) -> str:
    """Render user message for category synthesis (v1.1)."""
    summaries_json = _serialize_summaries_for_llm(summaries)
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=CATEGORY_USER_TEMPLATE,
        context={
            "summaries_json": summaries_json,
            "count": len(summaries),
            "category_name": category_name,
            "category_priority": category_priority,
        },
    )


def render_category_from_partial_user_message(
    merged_partial: PartialSynthesis,
    category_name: str,
    category_priority: int = 0,
) -> str:
    """Render user message for category synthesis from merged partial (v1.1)."""
    import json

    partial_json = json.dumps(merged_partial.model_dump(), indent=2)
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=CATEGORY_USER_TEMPLATE,
        context={
            "partial_json": partial_json,
            "category_name": category_name,
            "category_priority": category_priority,
            "from_partial": True,
            "count": merged_partial.defect_count,
        },
    )


def render_final_from_categories_user_message(
    category_syntheses: List[CategorySynthesis],
    feature_id: str,
) -> str:
    """Render user message for final synthesis from categories (v1.1)."""
    import json

    categories_json = json.dumps(
        [cs.model_dump() for cs in category_syntheses],
        indent=2,
    )
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=FINAL_FROM_CATS_USER_TEMPLATE,
        context={
            "categories_json": categories_json,
            "category_count": len(category_syntheses),
            "feature_id": feature_id,
        },
    )


def render_direct_user_message(
    summaries: List[DefectSummary],
    feature_id: str,
) -> str:
    """Render user message for direct synthesis (fallback)."""
    summaries_json = _serialize_summaries_for_llm(summaries)
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=DIRECT_USER_TEMPLATE,
        context={
            "summaries_json": summaries_json,
            "feature_id": feature_id,
            "count": len(summaries),
        },
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Agents
    "create_chunk_synthesis_agent",
    "create_category_synthesis_agent",
    "create_final_from_categories_agent",
    "create_direct_synthesis_agent",
    # Renderers
    "render_chunk_user_message",
    "render_category_user_message",
    "render_category_from_partial_user_message",
    "render_final_from_categories_user_message",
    "render_direct_user_message",
    # Constants
    "PROMPT_FILE",
]
