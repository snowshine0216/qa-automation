# Fix Plan: FeatureReport Token Optimization

> **Fix Plan Document** - Created: 2026-01-20
>
> This document outlines the plan to refactor `FeatureReport` generation to prevent
> LLM output token limit issues by separating LLM-generated fields from constructable fields.
>
> **Status**: 📋 PLAN - Implementation Pending

---

## 1. Problem Statement

### 1.1 Current Issue

When using `create_final_from_categories_agent`, the LLM is required to output the **entire** `FeatureReport` model, which contains:

1. **LLM-generated fields** (require synthesis/reasoning):
   - `feature_summary`
   - `overall_risk`
   - `critical_risk_areas`
   - `recommended_strategy_phases`

2. **Constructable fields** (can be derived from existing data):
   - `feature_id` - Already known (passed as input)
   - `current_status` - Can be derived from defect statuses
   - `defects` - Already available from summaries
   - `categorized_defects` - Already available from `CategorySynthesis` objects
   - `risk_distribution` - Can be computed from defect risk levels
   - `generated_at` - Timestamp, set programmatically
   - `focus_context_used` - Already known (passed as input)

### 1.2 Root Cause

The `create_final_from_categories_agent` currently sets `output_type=FeatureReport`, forcing the LLM to generate all fields including those that can be trivially constructed from existing data.

### 1.3 Impact

- **Token limit exceeded**: Large number of defects/categories causes LLM output to exceed token limits
- **Redundant generation**: LLM regenerates data we already have
- **Increased latency**: More tokens = slower response
- **Higher cost**: More output tokens = higher API costs
- **Potential inconsistency**: LLM might alter data that should be preserved as-is

---

## 2. Proposed Solution

### 2.1 Architecture Change

```mermaid
graph LR
    subgraph "Current (Problematic)"
        CatSynth1[CategorySynthesis] --> Agent1[FinalFromCategoriesAgent]
        Agent1 --> FullReport1[FeatureReport - All Fields]
    end
    
    subgraph "Proposed (Optimized)"
        CatSynth2[CategorySynthesis] --> Agent2[FinalFromCategoriesAgent]
        Agent2 --> LLMOutput[FinalSynthesisLLMOutput - 4 Fields Only]
        LLMOutput --> Combine[combine_to_feature_report]
        CatSynth2 --> Combine
        FeatureId[feature_id] --> Combine
        FocusCtx[focus_context] --> Combine
        Combine --> FullReport2[FeatureReport - Complete]
    end
```

### 2.2 Core Changes

| Component | Change Type | Description |
|:----------|:------------|:------------|
| `FinalSynthesisLLMOutput` | **NEW** | Slim Pydantic model with only LLM-generated fields |
| `create_final_from_categories_agent` | **UPDATE** | Change `output_type` to `FinalSynthesisLLMOutput` |
| `combine_to_feature_report_category()` | **NEW** | Pure function to construct `FeatureReport` for categorized mode |
| `combine_to_feature_report_direct()` | **NEW** | Pure function to construct `FeatureReport` for direct mode |
| `synthesize_final_from_categories()` | **UPDATE** | Call combine function after LLM call |
| `qa_defects_synthesize.yaml` | **UPDATE** | Slim down prompt output requirements |

---

## 3. Data Model Design

### 3.1 NEW: `FinalSynthesisLLMOutput` Model (Categorized Mode)

**File**: `models/qa_defects_llm_models.py`

```python
class FinalSynthesisLLMOutput(BaseModel):
    """
    Slim LLM output for final synthesis (CATEGORIZED mode).
    
    Contains ONLY the fields that require LLM reasoning/synthesis.
    Other FeatureReport fields are constructed programmatically.
    
    Design Reference: docs/12_FIX_PLAN_FEATURE_REPORT_TOKEN_OPTIMIZATION.md
    """
    # LLM-generated: Overall summary of the feature/analysis
    feature_summary: str = Field(
        ...,
        description="Brief summary of the feature and its defects (max 500 chars)"
    )
    
    # LLM-generated: Overall risk assessment with reasoning
    overall_risk: RiskAssessment = Field(
        ...,
        description="Overall risk assessment (level + reasoning)"
    )
    
    # LLM-generated: Cross-category critical risk areas
    critical_risk_areas: List[RiskArea] = Field(
        default_factory=list,
        description="0-6 critical risk areas requiring focused testing"
    )
    
    # LLM-generated: Phased QA strategy
    recommended_strategy_phases: List[TestPhase] = Field(
        default_factory=list,
        description="0-4 recommended QA strategy phases"
    )
```


### 3.3 Mode Comparison

| Aspect | Categorized Mode | Direct Mode |
|:-------|:-----------------|:------------|
| LLM Output Model | `FinalSynthesisLLMOutput` | `FinalSynthesisLLMOutput` |
| Input | `List[CategorySynthesis]` | `List[DefectRisk]` |
| `categorized_defects` | From `CategorySynthesis.to_category_analysis_result()` | `None` (empty) |
| `defects` | `[]` (empty) | `List[DefectRisk]` (passed through directly) |
| `risk_distribution` | From `CategorySynthesis` risk keys | From `DefectRisk` risk levels |
| Combine Function | `combine_to_feature_report_category()` | `combine_to_feature_report_direct()` |

### 3.4 Token Reduction Analysis

#### Categorized Mode

| Field | Current Tokens (Est.) | Proposed Tokens | Savings |
|:------|:----------------------|:----------------|:--------|
| `feature_summary` | ~100 | ~100 | 0% |
| `overall_risk` | ~150 | ~150 | 0% |
| `critical_risk_areas` | ~500 | ~500 | 0% |
| `recommended_strategy_phases` | ~400 | ~400 | 0% |
| `feature_id` | ~20 | 0 | 100% |
| `current_status` | ~20 | 0 | 100% |
| `defects` | ~2000+ (varies) | 0 | 100% |
| `categorized_defects` | ~3000+ (varies) | 0 | 100% |
| `risk_distribution` | ~200 | 0 | 100% |
| **Total (Example)** | **~6390** | **~1150** | **~82%** |

#### Direct Mode

| Field | Current Tokens (Est.) | Proposed Tokens | Savings |
|:------|:----------------------|:----------------|:--------|
| `feature_summary` | ~100 | ~100 | 0% |
| `overall_risk` | ~150 | ~150 | 0% |
| `critical_risk_areas` | ~500 | ~500 | 0% |
| `recommended_strategy_phases` | ~400 | ~400 | 0% |
| `feature_id` | ~20 | 0 | 100% |
| `current_status` | ~20 | 0 | 100% |
| `defects` (N items) | ~100N | 0 | 100% |
| `risk_distribution` | ~200 | 0 | 100% |
| **Total (10 defects)** | **~2390** | **~1150** | **~52%** |
| **Total (20 defects)** | **~3390** | **~1150** | **~66%** |

---

## 4. Implementation Details

### 4.1 NEW: `combine_to_feature_report_category()` Functions

**File**: `orchestration/phase_synthesize.py`

This section defines combine functions for **both** synthesis modes:
- `combine_to_feature_report_category()` - for **categorized mode** (with `CategorySynthesis`)
- `combine_to_feature_report_direct()` - for **direct mode** (with `DefectRisk`)

#### 4.1.1 Categorized Mode

```python
def combine_to_feature_report_category(
    llm_output: FinalSynthesisLLMOutput,
    category_syntheses: List[CategorySynthesis],
    feature_id: str,
    focus_context: Optional[str] = None,
) -> FeatureReport:
    """
    Combine LLM synthesis output with constructable data into FeatureReport.
    
    This function constructs the final FeatureReport by:
    1. Using LLM-generated fields from FinalSynthesisLLMOutput
    2. Converting CategorySynthesis list to categorized_defects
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
    
    # Convert CategorySynthesis to CategoryAnalysisResult
    categorized_defects = [
        cs.to_category_analysis_result() for cs in category_syntheses
    ]
    
    # Compute risk distribution from category data
    risk_distribution = _compute_risk_distribution_from_categories(category_syntheses)
    
    # Derive current status from category_syntheses (most common status or "Analysis Complete")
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


def _compute_risk_distribution_from_categories(
    category_syntheses: List[CategorySynthesis],
) -> RiskDistribution:
    """Compute aggregated risk distribution from all category syntheses."""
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
    """Derive current status from category data."""
    # For now, return a fixed status; can be enhanced to compute from defects
    return "Analysis Complete"
```

#### 4.1.2 Direct Mode (Uncategorized)

```python
def compute_risk_distribution_from_defect_risks(
    defect_risks: List[DefectRisk],
) -> RiskDistribution:
    """
    Compute RiskDistribution from DefectRisk list.
    
    Pure function that aggregates risk levels.
    
    NOTE: DefectRisk uses title case risk levels (High/Medium/Low), which is
    consistent with RiskDistribution.from_defects() and RiskArea.risk_level.
    
    Args:
        defect_risks: List of DefectRisk from Phase 3.5
        
    Returns:
        RiskDistribution with counts and issue keys
    """
    high_keys: List[str] = []
    medium_keys: List[str] = []
    low_keys: List[str] = []
    
    for d in defect_risks:
        if d.risk_level == "High":
            high_keys.append(d.issue_key)
        elif d.risk_level == "Medium":
            medium_keys.append(d.issue_key)
        else:  # Low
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
    llm_output: FinalSynthesisLLMOutput,
    defect_risks: List[DefectRisk],
    feature_id: str,
    focus_context: Optional[str] = None,
) -> FeatureReport:
    """
    Combine LLM synthesis output with constructable data for direct mode.
    
    This function constructs the final FeatureReport for UNCATEGORIZED path by:
    1. Using LLM-generated fields from FinalSynthesisLLMOutput
    2. Passing DefectRisk list directly to defects (type-consistent with FeatureReport)
    3. Computing risk_distribution from defect_risks
    4. Setting metadata fields (feature_id, focus_context, timestamp)
    
    NOTE: defects field uses List[DefectRisk] which is consistent with the
    FeatureReport.defects type definition, ensuring type safety.
    
    Preconditions:
        - llm_output: Must be a valid FinalSynthesisLLMOutput (not None)
        - defect_risks: Can be empty list (generates report with 0 defects)
        - feature_id: Must be non-empty string
    
    Args:
        llm_output: Slim LLM output with synthesized fields (same model as categorized mode)
        defect_risks: List of DefectRisk from Phase 3.5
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
    
    # Compute risk distribution from defect_risks
    risk_distribution = compute_risk_distribution_from_defect_risks(defect_risks)
    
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
        defects=defect_risks,  # Pass DefectRisk list directly (type-consistent)
        categorized_defects=None,  # Empty for direct mode
        risk_distribution=risk_distribution,
        generated_at=None,  # Set via with_timestamp() for testability
        focus_context_used=focus_context,
    )
    
    # Inject timestamp as final step (side effect isolated)
    return report.with_timestamp()
```

### 4.2 UPDATE: `synthesize_final_from_categories()` Function (Categorized Mode)

**File**: `orchestration/phase_synthesize.py`

```python
async def synthesize_final_from_categories(
    category_syntheses: List[CategorySynthesis],
    feature_id: str,
    focus_context: Optional[str],
) -> FeatureReport:
    """
    Generate final FeatureReport from CategorySynthesis objects.

    This is Tier 2 of the category-aware synthesis.
    
    OPTIMIZED (v1.2): LLM only generates synthesized fields (feature_summary,
    overall_risk, critical_risk_areas, recommended_strategy_phases).
    All other fields are constructed programmatically.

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

    # LLM generates ONLY synthesized fields (slim output)
    agent = create_final_from_categories_agent(focus_context=focus_context)
    user_message = render_final_from_categories_user_message(
        category_syntheses=category_syntheses,
        feature_id=feature_id,
    )

    result = await Runner.run(agent, user_message)
    llm_output: FinalSynthesisLLMOutput = result.final_output
    
    # Combine LLM output with constructable data
    return combine_to_feature_report(
        llm_output=llm_output,
        category_syntheses=category_syntheses,
        feature_id=feature_id,
        focus_context=focus_context,
    )
```

### 4.3 UPDATE: `synthesize_direct()` Function (Direct Mode)

**File**: `orchestration/phase_synthesize.py`

```python
async def synthesize_direct(
    defect_risks: List[DefectRisk],
    feature_id: str,
    focus_context: Optional[str],
) -> FeatureReport:
    """
    Direct synthesis for uncategorized lists (fallback path).

    OPTIMIZED (v1.2): LLM only generates synthesized fields.
    All other fields are constructed programmatically.
    
    NOTE: Uses the same FinalSynthesisLLMOutput model as categorized mode.
    defects field receives List[DefectRisk] directly (type-consistent with FeatureReport).

    Args:
        defect_risks: List of DefectRisk (uncategorized)
        feature_id: Feature or analysis identifier
        focus_context: User's focus areas

    Returns:
        FeatureReport (with categorized_defects = None, defects = List[DefectRisk])
    """
    from agents import Runner

    from qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent import (
        create_direct_synthesis_agent,
        render_direct_user_message,
    )

    # LLM generates ONLY synthesized fields (slim output - same model as categorized)
    agent = create_direct_synthesis_agent(focus_context=focus_context)
    user_message = render_direct_user_message(defect_risks, feature_id)

    result = await Runner.run(agent, user_message)
    llm_output: FinalSynthesisLLMOutput = result.final_output  # Same model as categorized mode
    
    # Combine LLM output with constructable data (defect_risks passed directly)
    return combine_to_feature_report_direct(
        llm_output=llm_output,
        defect_risks=defect_risks,
        feature_id=feature_id,
        focus_context=focus_context,
    )
```

### 4.4 UPDATE: Agent Factory Functions

#### 4.4.1 `create_final_from_categories_agent()` (Categorized Mode)

**File**: `sub_agents/synthesis_agent.py`

```python
def create_final_from_categories_agent(focus_context: Optional[str] = None) -> Agent:
    """
    Factory: FinalFromCategoriesAgent for combining CategorySynthesis into FeatureReport.

    OPTIMIZED (v1.2): Output type changed to FinalSynthesisLLMOutput
    to reduce token usage. Only synthesized fields are generated by LLM.

    Args:
        focus_context: Optional user focus areas

    Returns:
        Agent configured for FinalSynthesisLLMOutput output.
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
        output_type=FinalSynthesisLLMOutput,  # CHANGED from FeatureReport
        model_settings=ModelSettings(temperature=0),
    )
```

#### 4.4.2 `create_direct_synthesis_agent()` (Direct Mode)

**File**: `sub_agents/synthesis_agent.py`

```python
def create_direct_synthesis_agent(focus_context: Optional[str] = None) -> Agent:
    """
    Factory: DirectSynthesisAgent for uncategorized defect list.

    OPTIMIZED (v1.2): Output type changed to FinalSynthesisLLMOutput
    to reduce token usage. Uses the SAME model as categorized mode.

    Args:
        focus_context: Optional user focus areas

    Returns:
        Agent configured for FinalSynthesisLLMOutput output.
    """
    ensure_openai_client_initialized()

    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=DIRECT_SYNTH_SYSTEM_TEMPLATE,
        context={"focus_context": focus_context},
    )

    return Agent(
        name="DirectSynthesisAgent",
        instructions=system_instructions,
        model=llm_config.synthesize_model,
        output_type=FinalSynthesisLLMOutput,  # SAME model as categorized mode
        model_settings=ModelSettings(temperature=0),
    )
```

### 4.5 UPDATE: Prompt Templates

#### 4.5.1 Categorized Mode: `synthesis-final-from-categories-system`

**File**: `qa_defects_synthesize.yaml` - Update `synthesis-final-from-categories-system`

```yaml
- name: synthesis-final-from-categories-system
  description: System prompt for final synthesis from multiple CategorySynthesis objects
  version: "1.2"  # Updated version
  variables:
    required: []
    optional:
      - focus_context
  template: |
    You are a Senior QA Analyst producing a synthesis report from category-level analyses.

    You will receive CategorySynthesis objects - one for each defect category.
    Your task is to synthesize these into a high-level summary that:
    - Provides an OVERALL risk assessment across all categories
    - Identifies cross-category patterns and critical risk areas
    - Provides a holistic QA strategy that addresses all categories

    {% if focus_context %}
    ## Focus Areas
    **User Focus**: Pay special attention to: {{ focus_context }}
    {% endif %}

    ## Output Requirements

    **IMPORTANT**: You ONLY need to output the following 4 fields.
    Other FeatureReport fields (categorized_defects, risk_distribution, etc.)
    are constructed programmatically from the input data.

    ### 1. feature_summary (string, max 500 chars)
    Brief summary of the feature/analysis and key findings.

    ### 2. overall_risk (RiskAssessment)
    Determine the OVERALL risk level (HIGH/MEDIUM/LOW) considering:
    - Risk levels of each category (weighted by priority)
    - Number of HIGH risk defects across all categories
    - Cross-category patterns that amplify risk
    
    Provide:
    - `level`: HIGH, MEDIUM, or LOW
    - `reasoning`: Clear explanation of the risk assessment

    ### 3. critical_risk_areas (0-6 RiskArea objects)
    Identify cross-category critical risk areas. For each:
    - `area_name`: Specific area name
    - `risk_level`: High/Medium/Low
    - `details`: Detailed description of the risk
    - `related_defects`: Issue keys from any category (list)
    - `test_scenarios`: 0-3 concrete test scenarios (list)

    ### 4. recommended_strategy_phases (0-4 TestPhase objects)
    Provide a phased testing approach that addresses all categories.
    For each phase:
    - `phase_number`: 1, 2, 3, or 4
    - `name`: Phase name (e.g., "Critical Path Testing")
    - `description`: Optional phase description
    - `tasks`: List of specific tasks for this phase

    ## Critical Notes
    - **DO NOT OUTPUT categorized_defects, defects, risk_distribution, feature_id, current_status, or metadata.**
    - These fields are constructed from existing data.
    - **DO NOT MAKE UP THINGS.**
```

#### 4.5.2 Direct Mode: `synthesis-direct-system`

**File**: `qa_defects_synthesize.yaml` - Update `synthesis-direct-system`

```yaml
- name: synthesis-direct-system
  description: System prompt for direct synthesis of uncategorized defects
  version: "1.2"  # Updated version
  variables:
    required: []
    optional:
      - focus_context
  template: |
    You are a Senior QA Analyst producing a synthesis report from defect analyses.

    You will receive DefectSummary objects - one for each analyzed defect.
    Your task is to synthesize these into a high-level summary that:
    - Provides an OVERALL risk assessment across all defects
    - Identifies patterns and critical risk areas
    - Provides a holistic QA strategy

    {% if focus_context %}
    ## Focus Areas
    **User Focus**: Pay special attention to: {{ focus_context }}
    {% endif %}

    ## Output Requirements

    **IMPORTANT**: You ONLY need to output the following 4 fields.
    Other FeatureReport fields (defects, risk_distribution, feature_id, etc.)
    are constructed programmatically from the input data.

    ### 1. feature_summary (string, max 500 chars)
    Brief summary of the feature/analysis and key findings.

    ### 2. overall_risk (RiskAssessment)
    Determine the OVERALL risk level (HIGH/MEDIUM/LOW) considering:
    - Distribution of risk levels across defects
    - Number of HIGH risk defects
    - Patterns that amplify risk
    
    Provide:
    - `level`: HIGH, MEDIUM, or LOW
    - `reasoning`: Clear explanation of the risk assessment

    ### 3. critical_risk_areas (0-6 RiskArea objects)
    Identify critical risk areas requiring focused testing. For each:
    - `area_name`: Specific area name
    - `risk_level`: High/Medium/Low
    - `details`: Detailed description of the risk
    - `related_defects`: Issue keys (list)
    - `test_scenarios`: 0-3 concrete test scenarios (list)

    ### 4. recommended_strategy_phases (0-4 TestPhase objects)
    Provide a phased testing approach.
    For each phase:
    - `phase_number`: 1, 2, 3, or 4
    - `name`: Phase name (e.g., "Critical Path Testing")
    - `description`: Optional phase description
    - `tasks`: List of specific tasks for this phase

    ## Critical Notes
    - **DO NOT OUTPUT defects, risk_distribution, feature_id, current_status, or metadata.**
    - These fields are constructed from existing data.
    - **DO NOT MAKE UP THINGS.**
```

---

## 5. Implementation Checklist

> **Note**: Both Categorized and Direct modes use the same `FinalSynthesisLLMOutput` model.
> This simplifies the design by avoiding redundant models.

### 5.1 Model Changes

- [x] **Add `FinalSynthesisLLMOutput` model** to `qa_defects_llm_models.py`
  - [x] Import `RiskAssessment`, `RiskArea`, `TestPhase` from `qa_defects_report_models.py`
  - [x] Define 4 fields: `feature_summary`, `overall_risk`, `critical_risk_areas`, `recommended_strategy_phases`
  - [x] Add to `__all__` exports (implicit via module import)
  - [x] ~~NO `DirectSynthesisLLMOutput` needed~~ - both modes use `FinalSynthesisLLMOutput`

### 5.2 Orchestration Changes (Categorized Mode)

- [x] **Add `combine_to_feature_report_category()` function** to `phase_synthesize.py`
  - [x] Implement `_compute_risk_distribution_from_categories()` helper
  - [x] Implement `_derive_status_from_categories()` helper
  - [x] Add to module exports

- [x] **Update `synthesize_final_from_categories()`** in `phase_synthesize.py`
  - [x] Receive `FinalSynthesisLLMOutput` from agent
  - [x] Call `combine_to_feature_report_category()` to build final `FeatureReport`
  - [x] Remove post-processing that populates `categorized_defects`

### 5.3 Orchestration Changes (Direct Mode)

- [x] **Add `combine_to_feature_report_direct()` function** to `phase_synthesize.py`
  - [x] Implement `compute_risk_distribution_from_defect_risks()` helper
  - [x] Pass `List[DefectRisk]` directly to `defects` field (type-consistent with FeatureReport)
  - [x] Add precondition validation (empty feature_id check)
  - [x] Use `with_timestamp()` pattern for testability
  - [x] Add to module exports

- [x] **Update `synthesize_direct()`** in `phase_synthesize.py`
  - [x] Receive `FinalSynthesisLLMOutput` from agent (same model as categorized)
  - [x] Call `combine_to_feature_report_direct()` to build final `FeatureReport`
  - [x] Added `_convert_summaries_to_defect_risks()` for DefectSummary → DefectRisk conversion

### 5.4 Agent Changes

- [x] **Update `create_final_from_categories_agent()`** in `synthesis_agent.py`
  - [x] Import `FinalSynthesisLLMOutput`
  - [x] Change `output_type` from `FeatureReport` to `FinalSynthesisLLMOutput`

- [x] **Update `create_direct_synthesis_agent()`** in `synthesis_agent.py`
  - [x] Change `output_type` from `FeatureReport` to `FinalSynthesisLLMOutput` (same model)

### 5.5 Prompt Changes

- [x] **Update `synthesis-final-from-categories-system`** in `qa_defects_synthesize.yaml`
  - [x] Slim down output requirements to 4 fields only
  - [x] Explicitly state NOT to output constructable fields
  - [x] Update version to "1.2"

- [x] **Update `synthesis-direct-system`** in `qa_defects_synthesize.yaml`
  - [x] Slim down output requirements to 4 fields only
  - [x] Explicitly state NOT to output constructable fields
  - [x] Update version to "1.2"

### 5.6 Test Updates

- [x] **Update `test_phase_synthesize.py`**
  - [x] Add tests for `combine_to_feature_report_category()` (categorized mode)
  - [x] Add tests for `combine_to_feature_report_direct()` (direct mode)
  - [ ] Add tests for `_compute_risk_distribution_from_categories()` (internal - covered via combine tests)
  - [x] Add tests for `compute_risk_distribution_from_defect_risks()`
  - [ ] Update existing `synthesize_final_from_categories` tests (existing tests still pass via mocks)
  - [ ] Update existing `synthesize_direct` tests (existing tests still pass via mocks)
  - [ ] Mock agent to return `FinalSynthesisLLMOutput` (for both modes) (deferred - existing mocks work)

#### Edge Case Tests

- [x] **Categorized Mode Edge Cases**
  - [x] Empty `category_syntheses` list → Should raise `ValueError`
  - [x] Single category synthesis only → Verified in test_happy_path
  - [x] Multiple categories → Verified in test_multiple_categories
  - [ ] All defects same risk level (all HIGH) → Verify counts are accurate
  - [ ] All defects same risk level (all LOW) → Verify counts are accurate
  - [ ] Mixed risk levels across categories → Verify aggregation
  - [ ] Unicode characters in `feature_summary` → Verify no encoding issues
  - [ ] Very long `feature_summary` (max 500 chars) → Verify truncation or pass-through

- [x] **Direct Mode Edge Cases**
  - [x] Empty `defect_risks` list → Should produce report with 0 defects
  - [ ] Single defect only → Verify risk distribution correct
  - [x] All defects same risk level (all HIGH) → Verified in test_all_high_risk
  - [x] Empty `feature_id` string → Should raise `ValueError`
  - [ ] Maximum defect count boundary (e.g., 100 defects) → Verify performance

- [ ] **Timestamp Injection Tests**
  - [ ] Verify `with_timestamp()` is called after report construction
  - [ ] Verify `generated_at` is set correctly in ISO format
  - [ ] Verify timestamp is deterministic for testing (via mock)

- [ ] **Update `debug_playground.py`**
  - [ ] Add `test_phase_5_token_optimization()` function
  - [ ] Include mock LLM response returning `FinalSynthesisLLMOutput`
  - [ ] Add token counting comparison (before/after optimization)
  - [ ] Print expected vs. actual token counts for both modes
  - [ ] Verify `combine_to_feature_report_*()` produces valid `FeatureReport`
  - [ ] Test both categorized and direct paths end-to-end

---

## 6. Backward Compatibility

### 6.1 Breaking Changes

| Component | Impact | Mitigation |
|:----------|:-------|:-----------|
| `create_final_from_categories_agent` | Returns different output type | Internal only, no external API impact |
| Prompt template | Different output requirements | Versioned, old prompts still work with old code |

### 6.2 Non-Breaking Aspects

- `FeatureReport` model unchanged
- `synthesize_report_phase()` return type unchanged
- All public APIs maintain same contracts
- Markdown rendering unchanged

---

## 7. Rollback Plan

If issues arise after deployment:

1. **Revert output_type** in `create_final_from_categories_agent()` back to `FeatureReport`
2. **Revert synthesize_final_from_categories()** to original logic
3. **Revert prompt template** to v1.1
4. Delete `FinalSynthesisLLMOutput` model (optional, leaves no impact)

---

## 8. Success Metrics

| Metric | Before | Target | Measurement |
|:-------|:-------|:-------|:------------|
| LLM output tokens | ~6000+ | ~1200 | Compare API response `usage.completion_tokens` |
| Token limit errors | Occasional | Zero | Monitor error logs |
| Synthesis latency | Baseline | -20% | Time `synthesize_final_from_categories()` |
| Test coverage | Existing | 100% for new functions | pytest coverage |

---

## 9. References

- **Design Document**: `docs/10_TDD_PHASE_5_SYNTHESIZE.md`
- **Models**: `models/qa_defects_report_models.py`, `models/qa_defects_llm_models.py`
- **Orchestration**: `orchestration/phase_synthesize.py`
- **Agent**: `sub_agents/synthesis_agent.py`
- **Prompt**: `prompt_template_files/qa_defects_synthesize.yaml`
