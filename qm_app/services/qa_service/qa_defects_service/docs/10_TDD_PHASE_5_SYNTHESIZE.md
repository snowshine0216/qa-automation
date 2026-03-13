# TDD Design: Phase 5 - Synthesis (Category-Aware)

> **TDD Design Document** - Created: 2026-01-19 | Updated: 2026-01-20
> 
> This document provides the comprehensive TDD design for Phase 5: Synthesis.
> **Status**: 🔲 TODO - Design Complete, Implementation Pending
>
> **v1.1 Update**: Category-aware two-tier synthesis architecture

---

## 1. Overview

### 1.1 Phase Purpose

Phase 5 transforms a list of `DefectSummary` objects from Phase 3.5 into a unified `FeatureReport`.

**v1.1 Category-Aware Design**: When categories are available from Phase 4, synthesis follows a **two-tier approach**:

1. **Tier 1 - Category Synthesis**: Synthesize each category independently
   - If category items ≤ `synthesis_chunk_size` → Direct synthesis for category
   - If category items > `synthesis_chunk_size` → Chunk-reduce within category
2. **Tier 2 - Overall Synthesis**: Combine all `CategorySynthesis` into final `FeatureReport`
   - Preserves category-level analysis in `categorized_defects`
   - Synthesizes overall risk assessment across all categories

**Fallback (No Categories)**: If Phase 4 was skipped, uses flat synthesis (original v1.0 behavior).

This creates a `FeatureReport` containing:
- Overall risk assessment with reasoning
- **Category-level analysis details** (per-category risk, themes, recommendations)
- Risk distribution summary (overall and per-category)
- Critical risk areas with test recommendations
- Recommended QA strategy (phased testing plan)

### 1.2 Control Flow Diagram (Category-Aware)

```mermaid
graph TD
    subgraph "Phase 5: Category-Aware Synthesis"
        Summaries[List of DefectSummary] --> HasCategories{has categories?}
        
        HasCategories -->|No| FlatPath[Flat Synthesis Path v1.0]
        HasCategories -->|Yes| GroupByCat[group_by_category]
        
        GroupByCat --> ForEachCat[For each category]
        ForEachCat --> CatSizeCheck{cat_count > chunk_size?}
        
        CatSizeCheck -->|No| DirectCatSynth[synthesize_category_direct]
        CatSizeCheck -->|Yes| ChunkCat[chunk within category]
        ChunkCat --> ParallelChunkSynth[parallel chunk synthesis]
        ParallelChunkSynth --> MergeChunks[merge_partial_reports]
        MergeChunks --> CatFromPartial[synthesize_category_from_partial]
        
        DirectCatSynth --> CatSynthesis[CategorySynthesis]
        CatFromPartial --> CatSynthesis
        
        CatSynthesis --> CollectAll[Collect all CategorySynthesis]
        CollectAll --> FinalSynth[synthesize_final_from_categories]
        FinalSynth --> Report[FeatureReport with categorized_defects]
        
        FlatPath --> FlatCheck{count > chunk_size?}
        FlatCheck -->|No| DirectFlat[synthesize_direct]
        FlatCheck -->|Yes| ChunkFlat[chunk → parallel → merge → final]
        DirectFlat --> Report
        ChunkFlat --> Report
    end
```

### 1.3 Design Principles

| Principle | Application |
|:----------|:------------|
| **Category-First Synthesis** | Categories are synthesized independently, preserving category context |
| **Two-Tier Architecture** | Tier 1: Category-level → Tier 2: Overall synthesis |
| **Conditional Chunking** | Only chunk within categories that exceed threshold |
| **Map-Reduce Pattern** | Chunk large categories for parallel processing, then merge |
| **Bounded Concurrency** | `asyncio.Semaphore` limits parallel LLM calls |
| **Graceful Fallback** | Falls back to flat synthesis if no categories |
| **Functional Style** | Pure functions where possible, side effects isolated |
| **Immutability** | `SynthesizeResult`, `PartialSynthesis`, `CategorySynthesis` are frozen |

### 1.4 Key Configuration Values

| Config Key | Default | Description |
|:-----------|:--------|:------------|
| `synthesis_chunk_size` | 10 | Max summaries per category before chunking within that category |
| `synthesis_max_chunks` | 20 | Max parallel chunk synthesis calls (across all categories) |
| `synthesis_max_categories_parallel` | 5 | Max categories to synthesize in parallel |

---

## 2. Architecture

### 2.1 Module Structure

```
qm_app/services/qa_service/qa_defects_service/
├── orchestration/
│   └── phase_synthesize.py           # UPDATE: Implement synthesis logic
├── sub_agents/
│   └── synthesis_agent.py            # NEW: SynthesisAgent factory
├── models/
│   ├── qa_defects_report_models.py   # EXISTING: FeatureReport model
│   └── qa_defects_llm_models.py      # UPDATE: Add PartialSynthesis model
└── tests/
    └── test_phase_synthesize.py      # NEW: Phase 5 unit tests

qm_app/services/prompt_templates/prompt_template_files/
└── qa_defects_synthesize.yaml        # NEW: Jinja2 prompt templates
```

### 2.2 Component Diagram

```mermaid
graph LR
    subgraph "Phase 5 Components"
        PS[phase_synthesize.py] --> SA[synthesis_agent.py]
        SA --> Prompt[prompt_template_files/qa_defects_synthesize.yaml]
        SA --> PartialModel[PartialSynthesis]
        SA --> ReportModel[FeatureReport]
        PS --> Config[QADefectsOrchestrationConfig]
    end
    
    subgraph "Dependencies"
        SA --> OAI[OpenAI Agents SDK]
        SA --> Jinja[Jinja2PromptTemplateService]
        PS --> Logger[app_logger]
    end
```

---

## 3. Data Models

### 3.1 Input: DefectSummary (Existing)

```python
# From qa_defects_llm_models.py - Already implemented
class DefectSummary(BaseModel):
    issue_key: str
    issue_link: str
    title: str
    status: str
    priority: str
    assignee: str
    reporter: str
    fix_versions: List[str]
    labels: List[str]
    resolution: str
    issue_type: str
    components: List[str]
    risk_level: Literal["HIGH", "MEDIUM", "LOW"]
    risk_reasoning: str
    issue_summary: str
    code_change_summary: str
    areas_to_explore: List[str]
    test_suggestions: List[str]
    pr_count: int
    has_failed_prs: bool
    category: Optional[str]
```

### 3.2 NEW: PartialSynthesis Model (Chunk-Level)

> **DESIGN DECISION**: `PartialSynthesis` is an intermediate model for chunk synthesis within a category.
> It contains partial aggregations that can be merged before category-level synthesis.

**File**: `models/qa_defects_llm_models.py` (ADD)

```python
class PartialSynthesis(BaseModel):
    """
    Intermediate synthesis result from a chunk of DefectSummary objects.
    
    Used in map-reduce pattern within a category:
    1. Multiple chunks within category → PartialSynthesis each
    2. Merge PartialSynthesis objects
    3. Category synthesis → CategorySynthesis
    
    Design Reference: docs/10_TDD_PHASE_5_SYNTHESIZE.md
    """
    # Category context (v1.1)
    category_name: Optional[str] = Field(
        default=None,
        description="Category this partial belongs to (for context during merge)"
    )
    
    # Risk aggregation
    high_risk_keys: List[str] = Field(
        default_factory=list,
        description="Issue keys with HIGH risk level"
    )
    medium_risk_keys: List[str] = Field(
        default_factory=list,
        description="Issue keys with MEDIUM risk level"
    )
    low_risk_keys: List[str] = Field(
        default_factory=list,
        description="Issue keys with LOW risk level"
    )
    
    # Thematic patterns identified in this chunk
    risk_themes: List[str] = Field(
        default_factory=list,
        description="Key risk themes identified (e.g., 'State Management Issues', 'API Instability')"
    )
    
    # Aggregated test areas
    critical_test_areas: List[str] = Field(
        default_factory=list,
        description="Critical areas requiring focused testing from this chunk"
    )
    
    # Common patterns
    common_components: List[str] = Field(
        default_factory=list,
        description="Components frequently appearing in this chunk"
    )
    
    # Chunk metadata
    chunk_summary: str = Field(
        ...,
        description="Brief summary of defects in this chunk (max 200 chars)"
    )
    defect_count: int = Field(
        default=0,
        description="Number of defects in this chunk"
    )
    
    @property
    def total_count(self) -> int:
        return len(self.high_risk_keys) + len(self.medium_risk_keys) + len(self.low_risk_keys)
    
    def merge(self, other: 'PartialSynthesis') -> 'PartialSynthesis':
        """Merge two partial synthesis results (immutable)."""
        return PartialSynthesis(
            category_name=self.category_name or other.category_name,
            high_risk_keys=list(set(self.high_risk_keys + other.high_risk_keys)),
            medium_risk_keys=list(set(self.medium_risk_keys + other.medium_risk_keys)),
            low_risk_keys=list(set(self.low_risk_keys + other.low_risk_keys)),
            risk_themes=list(set(self.risk_themes + other.risk_themes)),
            critical_test_areas=list(set(self.critical_test_areas + other.critical_test_areas)),
            common_components=list(set(self.common_components + other.common_components)),
            chunk_summary=f"{self.chunk_summary}; {other.chunk_summary}",
            defect_count=self.defect_count + other.defect_count,
        )
```

### 3.3 NEW: CategorySynthesis Model (Category-Level - v1.1)

> **DESIGN DECISION**: `CategorySynthesis` is the synthesis result for a single category.
> It contains complete analysis for that category, which is then combined into the final report.
> This model maps directly to `CategoryAnalysisResult` in the final `FeatureReport`.

**File**: `models/qa_defects_llm_models.py` (ADD)

```python
class CategorySynthesis(BaseModel):
    """
    Synthesis result for a single category of defects.
    
    Produced by synthesizing all DefectSummary objects within a category.
    Multiple CategorySynthesis objects are combined into FeatureReport.categorized_defects.
    
    Design Reference: docs/10_TDD_PHASE_5_SYNTHESIZE.md (v1.1)
    """
    # Category identification
    category_name: str = Field(
        ...,
        description="Category name (from Phase 4 schema)"
    )
    category_priority: int = Field(
        default=0,
        description="Category priority order (lower = higher priority)"
    )
    
    # Risk assessment for this category
    category_risk_level: Literal["HIGH", "MEDIUM", "LOW"] = Field(
        ...,
        description="Overall risk level for this category"
    )
    category_risk_reasoning: str = Field(
        ...,
        description="Reasoning for the category risk level"
    )
    
    # Defect details
    defect_count: int = Field(
        default=0,
        description="Number of defects in this category"
    )
    high_risk_keys: List[str] = Field(
        default_factory=list,
        description="Issue keys with HIGH risk in this category"
    )
    medium_risk_keys: List[str] = Field(
        default_factory=list,
        description="Issue keys with MEDIUM risk in this category"
    )
    low_risk_keys: List[str] = Field(
        default_factory=list,
        description="Issue keys with LOW risk in this category"
    )
    
    # Category-specific analysis
    category_summary: str = Field(
        ...,
        description="Summary of defects and patterns in this category"
    )
    key_risk_themes: List[str] = Field(
        default_factory=list,
        description="Key risk themes specific to this category"
    )
    critical_test_areas: List[str] = Field(
        default_factory=list,
        description="Critical areas requiring focused testing for this category"
    )
    test_recommendations: List[str] = Field(
        default_factory=list,
        description="Specific test recommendations for this category"
    )
    affected_components: List[str] = Field(
        default_factory=list,
        description="Components affected by defects in this category"
    )
    
    @property
    def risk_distribution(self) -> Dict[str, int]:
        """Risk distribution within this category."""
        return {
            "HIGH": len(self.high_risk_keys),
            "MEDIUM": len(self.medium_risk_keys),
            "LOW": len(self.low_risk_keys),
        }
    
    def to_category_analysis_result(self) -> 'CategoryAnalysisResult':
        """
        Convert to CategoryAnalysisResult for FeatureReport.categorized_defects.
        
        Maps CategorySynthesis fields to the existing CategoryAnalysisResult model.
        """
        from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
            CategoryAnalysisResult,
        )
        return CategoryAnalysisResult(
            category_name=self.category_name,
            issue_count=self.defect_count,
            high_risk_count=len(self.high_risk_keys),
            medium_risk_count=len(self.medium_risk_keys),
            low_risk_count=len(self.low_risk_keys),
            category_risk_level=self.category_risk_level,
            category_summary=self.category_summary,
            key_themes=self.key_risk_themes,
            test_focus_areas=self.critical_test_areas,
            priority_order=self.category_priority,
        )
```

### 3.3 Output: FeatureReport (Existing)

```python
# From qa_defects_report_models.py - Already implemented
class FeatureReport(BaseModel):
    feature_id: str
    feature_summary: str
    current_status: str
    overall_risk: RiskAssessment
    defects: List[DefectRisk]
    categorized_defects: Optional[List[CategoryAnalysisResult]]
    critical_risk_areas: List[RiskArea]
    risk_distribution: Optional[RiskDistribution]
    recommended_strategy_phases: List[TestPhase]
    generated_at: Optional[str]
    focus_context_used: Optional[str]
```

### 3.4 Phase Result: SynthesizeResult (Existing)

```python
# From orchestration/phase_synthesize.py - Already implemented
@dataclass(frozen=True)
class SynthesizeResult:
    success: bool
    report: Optional[FeatureReport] = None
    error: Optional[str] = None
```

---

## 4. Agent Design

> **v1.1 Update**: Added CategorySynthesisAgent and FinalFromCategoriesAgent for two-tier synthesis.

### 4.1 Agent Overview (v1.1)

| Agent | Output Type | Purpose |
|:------|:------------|:--------|
| `ChunkSynthesisAgent` | `PartialSynthesis` | Synthesize a chunk within a category |
| `CategorySynthesisAgent` | `CategorySynthesis` | Synthesize all summaries for a single category |
| `FinalFromCategoriesAgent` | `FeatureReport` | Combine all CategorySynthesis into final report |
| `DirectSynthesisAgent` | `FeatureReport` | Fallback: synthesize small uncategorized list |

### 4.2 CategorySynthesisAgent (NEW - v1.1)

#### 4.2.1 Agent Specification

| Attribute | Value |
|:----------|:------|
| **Name** | `CategorySynthesisAgent` |
| **Model** | `QADefectsLLMConfig.synthesize_model` |
| **Temperature** | `0` (deterministic) |
| **Output Type** | `CategorySynthesis` |
| **Tools** | None |
| **Instructions** | Jinja2 template from `qa_defects_synthesize.yaml` (synthesis-category-*) |

### 4.3 FinalFromCategoriesAgent (NEW - v1.1)

#### 4.3.1 Agent Specification

| Attribute | Value |
|:----------|:------|
| **Name** | `FinalFromCategoriesAgent` |
| **Model** | `QADefectsLLMConfig.synthesize_model` |
| **Temperature** | `0` (deterministic) |
| **Output Type** | `FeatureReport` |
| **Tools** | None |
| **Instructions** | Jinja2 template from `qa_defects_synthesize.yaml` (synthesis-final-from-categories-*) |

### 4.4 ChunkSynthesisAgent (Existing)

#### 4.4.1 Agent Specification

| Attribute | Value |
|:----------|:------|
| **Name** | `ChunkSynthesisAgent` |
| **Model** | `QADefectsLLMConfig.synthesize_model` (gpt-4o / gpt-5.2) |
| **Temperature** | `0` (deterministic) |
| **Output Type** | `PartialSynthesis` |
| **Tools** | None (pure synthesis, no tool calls) |
| **Instructions** | Jinja2 template from `qa_defects_synthesize.yaml` |

#### 4.4.2 Agent Factory Functions (v1.1 - Updated)

**File**: `sub_agents/synthesis_agent.py`

```python
"""
Synthesis Agent (v1.1 - Category-Aware)

Synthesizes DefectSummary objects into CategorySynthesis or FeatureReport.
Uses OpenAI Agents SDK with structured output.

Agent modes:
1. Chunk Mode: Produces PartialSynthesis from a chunk within a category
2. Category Mode: Produces CategorySynthesis from summaries in one category
3. Final-from-Categories Mode: Produces FeatureReport from CategorySynthesis list
4. Direct Mode (Fallback): Produces FeatureReport for uncategorized summaries

Design Reference: docs/10_TDD_PHASE_5_SYNTHESIZE.md (v1.1)
"""

from typing import List, Optional, Dict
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
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
)
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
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
# Category Synthesis (NEW v1.1 - synthesize all defects in a category)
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
# Final from Categories (NEW v1.1 - combine CategorySynthesis into FeatureReport)
# =============================================================================

def create_final_from_categories_agent(focus_context: Optional[str] = None) -> Agent:
    """
    Factory: FinalFromCategoriesAgent for combining CategorySynthesis into FeatureReport.
    
    This agent receives all CategorySynthesis objects and produces the final report
    with categorized_defects populated.
    
    Args:
        focus_context: Optional user focus areas
        
    Returns:
        Agent configured for FeatureReport output.
    """
    ensure_openai_client_initialized()
    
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
        output_type=FeatureReport,
        model_settings=ModelSettings(temperature=0),
    )


# =============================================================================
# Direct Synthesis (Fallback for uncategorized or small lists)
# =============================================================================

def create_direct_synthesis_agent(focus_context: Optional[str] = None) -> Agent:
    """
    Factory: DirectSynthesisAgent for direct synthesis of uncategorized/small lists.
    
    Args:
        focus_context: Optional user focus areas
        
    Returns:
        Agent configured for FeatureReport output.
    """
    ensure_openai_client_initialized()
    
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
        output_type=FeatureReport,
        model_settings=ModelSettings(temperature=0),
    )


# =============================================================================
# User Message Renderers
# =============================================================================

def render_chunk_user_message(
    summaries: List[DefectSummary],
    category_name: Optional[str] = None,
) -> str:
    """Render user message for chunk synthesis within a category."""
    import json
    summaries_json = json.dumps(
        [s.model_dump(include=DEFECT_SUMMARY_LLM_FIELDS) for s in summaries],
        indent=2
    )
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
    import json
    summaries_json = json.dumps(
        [s.model_dump(include=DEFECT_SUMMARY_LLM_FIELDS) for s in summaries],
        indent=2
    )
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
        indent=2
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
    import json
    summaries_json = json.dumps(
        [s.model_dump(include=DEFECT_SUMMARY_LLM_FIELDS) for s in summaries],
        indent=2
    )
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=DIRECT_USER_TEMPLATE,
        context={
            "summaries_json": summaries_json,
            "feature_id": feature_id,
            "count": len(summaries),
        },
    )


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
```

---

## 5. Prompt Template Design (v1.1 - Category-Aware)

**File**: `qm_app/services/prompt_templates/prompt_template_files/qa_defects_synthesize.yaml`

```yaml
# QA Defects Phase 5 - Synthesis Prompt Templates (v1.1 Category-Aware)
# Purpose: Two-tier category-aware synthesis of DefectSummary into FeatureReport
# Uses Jinja2 templating for conditional rendering
#
# DESIGN DECISIONS (v1.1):
# - Category synthesis: Synthesize defects within each category independently
# - Final from categories: Combine CategorySynthesis into FeatureReport
# - Chunk synthesis: Used within large categories (items > threshold)
# - Direct synthesis: Fallback for uncategorized lists
#
# Design Reference: docs/10_TDD_PHASE_5_SYNTHESIZE.md (v1.1)

prompt-templates:
  description: Synthesis prompts for QA Defects Phase 5 Category-Aware Report Generation
  version: "1.1"

content:
  # =========================================================================
  # Category Synthesis Prompts (NEW v1.1 - Tier 1)
  # =========================================================================
  
  - name: synthesis-category-system
    description: System prompt for synthesizing all defects within a single category
    version: "1.1"
    variables:
      required:
        - category_name
        - category_priority
      optional: []
    template: |
      You are a Senior QA Analyst synthesizing defects for the "{{ category_name }}" category.
      
      You are analyzing defects that have been classified into this specific category.
      Your task is to produce a comprehensive CategorySynthesis for this category.
      
      ## Category Context
      - **Category Name**: {{ category_name }}
      - **Category Priority**: {{ category_priority }} 
      
      ## Output Requirements
      
      ### 1. Category Risk Assessment
      Determine the overall risk level for this category (HIGH/MEDIUM/LOW) based on:
      - Number and severity of HIGH risk defects in this category
      - Patterns and themes specific to this category
      - Impact on testing effort
      
      ### 2. Risk Aggregation
      - `high_risk_keys`: List issue keys with risk_level="HIGH"
      - `medium_risk_keys`: List issue keys with risk_level="MEDIUM"
      - `low_risk_keys`: List issue keys with risk_level="LOW"
      
      ### 3. Category Analysis
      - `category_summary`: Detailed summary of defects in this category (max 500 chars)
      - `key_risk_themes`: 0-4 risk themes specific to this category
      - `critical_test_areas`: Top 0-5 areas needing focused testing for this category
      - `test_recommendations`: 0-5 specific test recommendations for this category
      - `affected_components`: Components affected by defects in this category

      ## Critical Notes
      - If there are no defects in this category, return an empty CategorySynthesis
      - If it's low risk, then you **CAN** leave the key_risk_themes, critical_test_areas, test_recommendations empty. 
      - **DO NOT MAKE UP THINGS.**

  - name: synthesis-category-user
    description: User prompt for category synthesis
    version: "1.1"
    variables:
      required:
        - category_name
        - count
      optional:
        - summaries_json
        - partial_json
        - from_partial
        - category_priority
    template: |
      {% if from_partial %}
      Synthesize a CategorySynthesis for "{{ category_name }}" from this merged partial data:
      
      ```json
      {{ partial_json }}
      ```
      {% else %}
      Synthesize a CategorySynthesis for "{{ category_name }}" from these {{ count }} defect summaries:
      
      ```json
      {{ summaries_json }}
      ```
      {% endif %}
      
      Category Priority: {{ category_priority | default(0) }}

  # =========================================================================
  # Final From Categories Prompts (NEW v1.1 - Tier 2)
  # =========================================================================
  
  - name: synthesis-final-from-categories-system
    description: System prompt for final synthesis from multiple CategorySynthesis objects
    version: "1.1"
    variables:
      required: []
      optional:
        - focus_context
    template: |
      You are a Senior QA Analyst producing a final FeatureReport from category-level analyses.
      
      You will receive CategorySynthesis objects - one for each defect category.
      Your task is to synthesize these into a comprehensive FeatureReport that:
      - Provides an OVERALL risk assessment across all categories
      - Preserves category-level details in `categorized_defects`
      - Identifies cross-category patterns and critical risk areas
      - Provides a holistic QA strategy that addresses all categories
      
      ## Focus Areas
      {% if focus_context %}
      **User Focus**: Pay special attention to: {{ focus_context }}
      {% endif %}
      
      ## Output Requirements
      
      ### 1. Overall Risk Assessment
      Determine the overall risk level (HIGH/MEDIUM/LOW) considering:
      - Risk levels of each category (weighted by priority)
      - Number of HIGH risk defects across all categories
      - Cross-category patterns that amplify risk
      
      ### 2. Categorized Defects
      Transform each CategorySynthesis into a CategoryAnalysisResult for `categorized_defects`.
      Preserve the category-level analysis details.
      
      ### 3. Critical Risk Areas (0-6 areas)
      Identify cross-category critical risk areas. For each:
      - Specific area name
      - Risk level
      - Related defect keys (from any category)
      - 0-3 concrete test scenarios
      
      ### 4. Recommended QA Strategy (0-4 phases)
      Provide a phased testing approach that addresses all categories.
      Reference specific categories in each phase.

      ## Critical Notes
      - **DO NOT MAKE UP THINGS.**


  - name: synthesis-final-from-categories-user
    description: User prompt for final synthesis from categories
    version: "1.1"
    variables:
      required:
        - categories_json
        - category_count
        - feature_id
      optional: []
    template: |
      Generate a FeatureReport for {{ feature_id }} from these {{ category_count }} category analyses:
      
      ```json
      {{ categories_json }}
      ```
      
      Ensure the final report:
      - Provides an overall risk assessment across all categories
      - Preserves each category's analysis in `categorized_defects`
      - Identifies cross-category patterns

  # =========================================================================
  # Chunk Synthesis Prompts (Within Category Map Phase)
  # =========================================================================
  
  - name: synthesis-chunk-system
    description: System prompt for chunk synthesis within a category
    version: "1.1"
    variables:
      required: []
      optional:
        - category_name
    template: |
      You are a Senior QA Analyst synthesizing defect summaries into a PartialSynthesis.
      
      {% if category_name %}
      These defects belong to the "{{ category_name }}" category.
      {% endif %}
      
      Your task is to analyze a CHUNK of defect summaries and extract:
      1. Risk level aggregations (which issue keys are HIGH/MEDIUM/LOW)
      2. Common risk themes across defects
      3. Critical test areas that need focus
      4. Common components affected
      5. A brief chunk summary
      
      ## Output Guidelines
      
      - `category_name`: "{{ category_name | default('') }}"
      - `high_risk_keys`: List issue keys with risk_level="HIGH"
      - `medium_risk_keys`: List issue keys with risk_level="MEDIUM"
      - `low_risk_keys`: List issue keys with risk_level="LOW"
      - `risk_themes`: Identify 0-5 overarching risk themes (e.g., "State Management", "API Stability")
      - `critical_test_areas`: Top 0-5 areas needing focused testing
      - `common_components`: Components appearing in multiple defects
      - `chunk_summary`: Max 200 chars summarizing this chunk

      ## Critical Notes
      - **DO NOT MAKE UP THINGS.**
      - if it's low risk, then you **CAN** leave the key_risk_themes, critical_test_areas, test_recommendations empty. 

  - name: synthesis-chunk-user
    description: User prompt for chunk synthesis
    version: "1.1"
    variables:
      required:
        - summaries_json
        - count
      optional:
        - category_name
    template: |
      {% if category_name %}
      Analyze this chunk of {{ count }} defect summaries from category "{{ category_name }}":
      {% else %}
      Analyze this chunk of {{ count }} defect summaries:
      {% endif %}
      
      ```json
      {{ summaries_json }}
      ```

  # =========================================================================
  # Direct Synthesis Prompts (Fallback for Uncategorized)
  # =========================================================================
  
  - name: synthesis-direct-system
    description: System prompt for direct synthesis of uncategorized defect lists
    version: "1.1"
    variables:
      required: []
      optional:
        - focus_context
    template: |
      You are a Senior QA Analyst producing a FeatureReport from defect summaries.
      
      These defects do not have category classifications, so you will synthesize
      them directly into a FeatureReport without category-level grouping.
      
      ## Focus Areas
      {% if focus_context %}
      **User Focus**: Pay special attention to: {{ focus_context }}
      {% endif %}
      
      ## Output Requirements
      
      ### 1. Feature Summary
      Brief summary of what this feature/analysis covers.
      
      ### 2. Overall Risk Assessment
      - Determine overall risk level (HIGH/MEDIUM/LOW)
      - Provide clear reasoning based on defect patterns
      
      ### 3. Defects List
      Transform DefectSummary objects into DefectRisk objects for the report.
      
      ### 4. Critical Risk Areas (2-5 areas)
      Group related defects into risk areas with test recommendations.
      
      ### 5. Recommended QA Strategy (2-4 phases)
      Provide actionable testing phases with specific tasks.
      
      Note: `categorized_defects` should be null since defects are not categorized.

      ## Critical Notes
      - **DO NOT MAKE UP THINGS.**
      - if it's low risk, then you **CAN** leave the key_risk_themes, critical_test_areas, test_recommendations empty. 

  - name: synthesis-direct-user
    description: User prompt for direct synthesis
    version: "1.1"
    variables:
      required:
        - summaries_json
        - feature_id
        - count
      optional: []
    template: |
      Generate a FeatureReport for {{ feature_id }} from these {{ count }} defect summaries:
      
      ```json
      {{ summaries_json }}
      ```
```

---

## 6. Implementation Design (v1.1 - Category-Aware)

> **v1.1 Update**: Two-tier synthesis architecture with category-level processing.

### 6.1 Group by Category (Pure Function - NEW)

```python
from typing import Dict, List, Optional
from collections import defaultdict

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
```

### 6.2 Chunking (Pure Function - Existing)

```python
def chunk_summaries(
    summaries: List[DefectSummary],
    chunk_size: int,
) -> List[List[DefectSummary]]:
    """
    Split summaries into chunks for parallel reduction.
    
    Pure function for chunking within a category.
    """
    return [
        summaries[i:i + chunk_size]
        for i in range(0, len(summaries), chunk_size)
    ]
```

### 6.3 Chunk Synthesis (Within Category)

```python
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
```

### 6.4 Merge Partial Reports (Pure Function)

```python
def merge_partial_reports(partials: List[PartialSynthesis]) -> PartialSynthesis:
    """
    Merge multiple PartialSynthesis into one.
    
    Pure function that combines aggregations.
    """
    if not partials:
        raise ValueError("Cannot merge empty list of partials")
    
    if len(partials) == 1:
        return partials[0]
    
    result = partials[0]
    for partial in partials[1:]:
        result = result.merge(partial)
    
    return result
```

### 6.5 Category Synthesis - Direct (NEW v1.1)

```python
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
```

### 6.6 Category Synthesis - From Merged Partial (NEW v1.1)

```python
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
```

### 6.7 Synthesize Single Category (NEW v1.1)

```python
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
```

### 6.8 Parallel Chunk Synthesis (Updated for Category Context)

```python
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
    """
    semaphore = asyncio.Semaphore(max_concurrency)
    
    async def synthesize_with_semaphore(chunk: List[DefectSummary]) -> PartialSynthesis:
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
```

### 6.9 Synthesize All Categories (NEW v1.1)

```python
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
        List of CategorySynthesis objects (one per category)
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
    failures = [(cat_name, r) for (cat_name, _), r in zip(category_groups.items(), results) 
                if isinstance(r, Exception)]
    
    if failures:
        failed_cats = [cat_name for cat_name, _ in failures]
        logger.warning(
            f"Phase 5: {len(failures)} category syntheses failed: {failed_cats}"
        )
    
    if not successes:
        raise RuntimeError("All category syntheses failed")
    
    # Sort by priority
    return sorted(successes, key=lambda cs: cs.category_priority)
```

### 6.10 Final Synthesis from Categories (NEW v1.1)

```python
async def synthesize_final_from_categories(
    category_syntheses: List[CategorySynthesis],
    feature_id: str,
    focus_context: Optional[str],
) -> FeatureReport:
    """
    Generate final FeatureReport from CategorySynthesis objects.
    
    This is Tier 2 of the category-aware synthesis.
    
    Args:
        category_syntheses: List of CategorySynthesis from Tier 1
        feature_id: Feature or analysis identifier
        focus_context: User's focus areas
        
    Returns:
        Final FeatureReport with categorized_defects populated
    """
    from agents import Runner
    from qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent import (
        create_final_from_categories_agent,
        render_final_from_categories_user_message,
    )
    
    agent = create_final_from_categories_agent(focus_context=focus_context)
    user_message = render_final_from_categories_user_message(
        category_syntheses=category_syntheses,
        feature_id=feature_id,
    )
    
    result = await Runner.run(agent, user_message)
    report = result.final_output
    
    # Ensure categorized_defects is populated from CategorySynthesis
    if not report.categorized_defects:
        report = report.model_copy(update={
            "categorized_defects": [
                cs.to_category_analysis_result() for cs in category_syntheses
            ]
        })
    
    return report.with_timestamp()
```

### 6.11 Direct Synthesis (Fallback for Uncategorized)

```python
async def synthesize_direct(
    summaries: List[DefectSummary],
    feature_id: str,
    focus_context: Optional[str],
) -> FeatureReport:
    """
    Direct synthesis for uncategorized lists (fallback path).
    
    Args:
        summaries: List of defect summaries (uncategorized)
        feature_id: Feature or analysis identifier
        focus_context: User's focus areas
        
    Returns:
        FeatureReport (with categorized_defects = null)
    """
    from agents import Runner
    from qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent import (
        create_direct_synthesis_agent,
        render_direct_user_message,
    )
    
    agent = create_direct_synthesis_agent(focus_context=focus_context)
    user_message = render_direct_user_message(summaries, feature_id)
    
    result = await Runner.run(agent, user_message)
    return result.final_output.with_timestamp()
```

### 6.12 Phase Entry Point (v1.1 - Category-Aware)

```python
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
    
    orch_config = _get_orchestration_config()
    
    try:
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
            
            # Tier 2: Combine into final report
            report = await synthesize_final_from_categories(
                category_syntheses=category_syntheses,
                feature_id=feature_id,
                focus_context=focus_context,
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
```

---

## 7. Test Strategy

### 7.1 Test File Structure

```
tests/
├── test_phase_synthesize.py          # Phase 5 unit tests
└── fixtures/
    └── synthesis_fixtures.py         # Shared test fixtures
```

### 7.2 Test Cases (v1.1 - Updated)

#### Happy Path Tests - Category-Aware (NEW v1.1)

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_group_summaries_by_category` | Group 10 summaries with 3 categories | Dict with 3 category groups |
| `test_has_categories_true` | Summaries with categories | Returns True |
| `test_has_categories_false` | Summaries without categories | Returns False |
| `test_synthesize_category_direct_happy_path` | 5 items in category | Valid CategorySynthesis |
| `test_synthesize_category_from_partial` | Merged partial for category | Valid CategorySynthesis |
| `test_synthesize_single_category_direct` | 5 items (below threshold) | Direct path, CategorySynthesis |
| `test_synthesize_single_category_chunked` | 25 items (above threshold) | Chunk-reduce, CategorySynthesis |
| `test_synthesize_all_categories_parallel` | 4 categories | 4 CategorySynthesis objects |
| `test_synthesize_final_from_categories` | 3 CategorySynthesis | FeatureReport with categorized_defects |
| `test_synthesize_report_phase_with_categories` | Summaries with categories | Category-aware path, FeatureReport |
| `test_synthesize_report_phase_uncategorized` | Summaries without categories | Fallback direct path |

#### Happy Path Tests - Core Functions

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_chunk_summaries_splits_correctly` | 15 summaries, chunk_size=5 | 3 chunks of 5 |
| `test_chunk_summaries_handles_remainder` | 12 summaries, chunk_size=5 | 2 chunks of 5, 1 of 2 |
| `test_synthesize_chunk_happy_path` | Single chunk synthesis | Valid PartialSynthesis |
| `test_merge_partial_reports_two` | Merge 2 partials | Combined aggregations |
| `test_merge_partial_reports_multiple` | Merge 5 partials | All data combined |
| `test_synthesize_direct_happy_path` | 5 uncategorized summaries | Valid FeatureReport |
| `test_synthesize_chunks_parallel_with_category` | 3 chunks with category context | 3 PartialSynthesis |

#### Negative Path Tests

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_synthesize_chunk_agent_failure` | LLM returns error | Exception raised |
| `test_synthesize_chunks_parallel_partial_fail` | 2 of 5 chunks fail | 3 valid partials |
| `test_synthesize_chunks_parallel_all_fail` | All chunks fail | RuntimeError |
| `test_synthesize_report_phase_empty_summaries` | Empty list | SynthesizeResult error |
| `test_merge_partial_reports_empty` | Empty list | ValueError |
| `test_synthesize_all_categories_partial_fail` | 1 of 3 categories fail | 2 CategorySynthesis |
| `test_synthesize_all_categories_all_fail` | All categories fail | RuntimeError |

#### Edge Cases

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_chunk_summaries_single` | 1 summary | 1 chunk of 1 |
| `test_chunk_summaries_exact_size` | 10 summaries, chunk_size=10 | 1 chunk of 10 |
| `test_merge_partial_reports_single` | Merge 1 partial | Same partial returned |
| `test_group_by_category_single_category` | All items in 1 category | Dict with 1 key |
| `test_group_by_category_uncategorized` | Items without category | Grouped under "Uncategorized" |
| `test_synthesize_single_category_boundary` | Exactly chunk_size items | Direct path |
| `test_category_synthesis_to_analysis_result` | CategorySynthesis conversion | Valid CategoryAnalysisResult |

### 7.3 Test Fixtures

```python
# tests/fixtures/synthesis_fixtures.py

import pytest
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
    PartialSynthesis,
)


@pytest.fixture
def sample_defect_summary() -> DefectSummary:
    """Create a sample DefectSummary for testing."""
    return DefectSummary(
        issue_key="BCDA-7997",
        issue_link="https://jira.example.com/browse/BCDA-7997",
        title="Fix critical performance issue in API",
        status="In Progress",
        priority="High",
        assignee="john.doe",
        reporter="jane.smith",
        fix_versions=["2024.1"],
        labels=["performance"],
        resolution="",
        issue_type="Bug",
        components=["API"],
        risk_level="HIGH",
        risk_reasoning="Critical path with large code changes",
        issue_summary="API experiencing slow response times",
        code_change_summary="Optimized database queries",
        areas_to_explore=["Load testing", "Query optimization"],
        test_suggestions=["Test under 1000 concurrent users"],
        pr_count=2,
        has_failed_prs=False,
        category=None,
    )


@pytest.fixture
def sample_defect_summaries(sample_defect_summary) -> list[DefectSummary]:
    """Create a list of sample DefectSummary for testing."""
    summaries = []
    risk_levels = ["HIGH", "MEDIUM", "LOW"]
    for i in range(15):
        summary = sample_defect_summary.model_copy(deep=True)
        summary = DefectSummary(
            **{**summary.model_dump(), 
               "issue_key": f"BCDA-{7997 + i}",
               "risk_level": risk_levels[i % 3]}
        )
        summaries.append(summary)
    return summaries


@pytest.fixture
def sample_partial_synthesis() -> PartialSynthesis:
    """Create a sample PartialSynthesis for testing."""
    return PartialSynthesis(
        high_risk_keys=["BCDA-7997", "BCDA-7999"],
        medium_risk_keys=["BCDA-7998", "BCDA-8000"],
        low_risk_keys=["BCDA-8001"],
        risk_themes=["State Management", "API Stability"],
        critical_test_areas=["Load Testing", "Data Integrity"],
        common_components=["API", "Database"],
        chunk_summary="Performance-related defects in API layer",
        defect_count=5,
    )


@pytest.fixture
def default_orch_config():
    """Create QADefectsOrchestrationConfig with default values."""
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
        QADefectsOrchestrationConfig,
    )
    return QADefectsOrchestrationConfig(
        categorize_threshold=20,
        schema_sample_threshold=200,
        classification_batch_size=100,
        classify_max_concurrency=5,
        analyze_max_concurrency=10,
        analyze_timeout_seconds=30,
        synthesis_chunk_size=10,
        synthesis_max_chunks=20,
        synthesis_max_categories_parallel=5,  # NEW v1.1
        analyze_max_description_chars=2000,
        analyze_max_comments=10,
        analyze_max_pr_files=20,
    )


@pytest.fixture
def sample_category_synthesis() -> CategorySynthesis:
    """Create a sample CategorySynthesis for testing (v1.1)."""
    return CategorySynthesis(
        category_name="API Issues",
        category_priority=1,
        category_risk_level="HIGH",
        category_risk_reasoning="Multiple critical issues in API layer",
        defect_count=5,
        high_risk_keys=["BCDA-7997", "BCDA-7999"],
        medium_risk_keys=["BCDA-7998", "BCDA-8000"],
        low_risk_keys=["BCDA-8001"],
        category_summary="Performance and stability issues in API layer",
        key_risk_themes=["Response Time", "Error Handling"],
        critical_test_areas=["Load Testing", "Error Scenarios"],
        test_recommendations=["Test under 1000 concurrent users", "Test API timeouts"],
        affected_components=["API", "Database"],
    )


@pytest.fixture
def sample_summaries_with_categories(sample_defect_summary) -> list[DefectSummary]:
    """Create sample DefectSummary with categories for testing (v1.1)."""
    categories = ["API Issues", "State Management", "API Issues", "UI Bugs", "State Management"]
    summaries = []
    for i, category in enumerate(categories):
        summary = DefectSummary(
            **{**sample_defect_summary.model_dump(),
               "issue_key": f"BCDA-{7997 + i}",
               "category": category}
        )
        summaries.append(summary)
    return summaries
```

---

## 8. Configuration (v1.1 - Updated)

Add to `config/qa_defects_service.yaml`:

```yaml
qa_defects:
  orchestration:
    # Phase 5: Synthesis (v1.1 Category-Aware)
    synthesis_chunk_size: 10              # Chunk size within categories before chunking
    synthesis_max_chunks: 20              # Max parallel chunk synthesis calls
    synthesis_max_categories_parallel: 5  # NEW: Max categories to synthesize in parallel
```

### 8.1 Configuration Model Update

Add to `QADefectsOrchestrationConfig` in `qa_defects_config_models.py`:

```python
# v1.1 addition
synthesis_max_categories_parallel: int = Field(
    default=5,
    description="Max categories to synthesize in parallel"
)
```

---

## 9. Error Handling Strategy (v1.1)

### 9.1 Graceful Degradation - Chunk Level

```python
# If some chunks fail within a category, continue with successful ones
partials = await synthesize_chunks_parallel(chunks, category_name, max_concurrency)
# partials will contain only successful results

# If all chunks fail within a category, that category fails
if not partials:
    raise RuntimeError(f"All chunk syntheses failed for category '{category_name}'")
```

### 9.2 Graceful Degradation - Category Level (NEW v1.1)

```python
# If some categories fail, continue with successful ones
if failures:
    failed_cats = [cat_name for cat_name, _ in failures]
    logger.warning(f"Phase 5: {len(failures)} category syntheses failed: {failed_cats}")

# If all categories fail, return error
if not successes:
    raise RuntimeError("All category syntheses failed")
```

### 9.3 Partial Failure Logging

```python
if failures:
    logger.warning(
        f"Phase 5: {len(failures)} of {len(results)} syntheses failed. "
        f"Continuing with {len(successes)} successful results."
    )
```

---

## 10. Implementation Checklist (v1.1 - Updated)

- [ ] **Models**: Add `PartialSynthesis` to `qa_defects_llm_models.py`
- [ ] **Models**: Add `CategorySynthesis` to `qa_defects_llm_models.py` (NEW v1.1)
- [ ] **Prompt Templates**: Create `qa_defects_synthesize.yaml` with category prompts (v1.1)
- [ ] **Sub-Agent**: Create `sub_agents/synthesis_agent.py` with category agents (v1.1)
- [ ] **Phase Implementation**: Update `orchestration/phase_synthesize.py` with category-aware logic
- [ ] **Tests**: Create `tests/test_phase_synthesize.py` with category tests (v1.1)
- [ ] **Config**: Add `synthesis_max_categories_parallel` to YAML and config model (v1.1)

---

## Changelog

| Date | Version | Changes |
|:-----|:--------|:--------|
| 2026-01-19 | 1.0 | Initial TDD design for Phase 5: Synthesis |
| 2026-01-20 | 1.1 | **Category-Aware Synthesis**: Two-tier architecture (category-level → overall), new CategorySynthesis model, conditional chunking per category, preserves categorized_defects in final report |
