# QA Defects Orchestration Layer

> **Design Pattern**: Orchestrating via Code (NOT LLM-driven orchestration)

This module implements the main orchestration layer for the QA Defects & Feature Risk Analysis System.

## Overview

The orchestrator is implemented as **pure Python code** that controls the flow by calling agents wrapped as tools. This is the "Orchestrating via Code" pattern from the [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/multi_agent/).

### Key Principles

| Principle | Description |
|:----------|:------------|
| **Determinism** | Python controls all branching, looping, and error handling |
| **Agents as Tools** | Worker agents are wrapped as tools, called by Python |
| **No Handoffs** | Orchestrator calls agents via `Runner.run()`, no LLM-to-LLM handoffs |
| **Parallel Execution** | Use `asyncio.gather` for concurrent operations |
| **Functional Style** | Break down into small, testable pure functions (10-20 lines each) |

## Architecture

```
orchestration/
├── __init__.py           # Package exports
├── orchestrator.py       # Main entry point: process_user_request()
├── models.py             # OrchestratorResult, PhaseContext
├── phase_intent.py       # Phase 1: Intent classification
├── phase_jql.py          # Phase 2: JQL handling
├── phase_data_fetch.py   # Phase 3: Data fetching
├── phase_classify.py     # Phase 4: Classification (optional) ✅
├── phase_analyze.py      # Phase 3.5: Per-defect summarization ✅
├── phase_synthesize.py   # Phase 5: Category-aware synthesis ✅
├── phase_report.py       # Phase 6: Report generation ✅
├── report_renderers/     # Report format renderers
│   ├── __init__.py
│   └── markdown_renderer.py  # Pure Python markdown rendering
├── debug_playground.py   # Manual testing script
└── README.md             # This file
```

## Usage

### Basic Usage

```python
from qm_app.services.qa_service.qa_defects_service.orchestration import (
    process_user_request,
    OrchestratorResult,
)

async def analyze_feature():
    result: OrchestratorResult = await process_user_request(
        "Analyze the feature https://jira.example.com/browse/BCDA-7522"
    )
    
    if result.success:
        print(result.markdown_output)
    else:
        print(f"Error: {result.error}")
        print(f"Friendly message: {result.friendly_message}")
```

### Supported User Inputs

| Scenario | Example Input |
|:---------|:--------------|
| **Feature Analysis** | "Analyze the feature https://jira.example.com/browse/BCDA-7522" |
| **Issue Analysis** | "What is the status of BCDA-7997?" |
| **JQL Analysis** | "Analyze issues matching: project = BCDA AND type = Defect" |

## Implementation Status

| Phase | Status | Description |
|:------|:-------|:------------|
| Phase 1 | ✅ Complete | Intent Classification via IntentClassifierAgent |
| Phase 2 | ✅ Complete | JQL generation/validation (Python deterministic) |
| Phase 3 | ✅ Complete | Data fetching via fetch_defect_context_tool |
| Phase 4 | ✅ Complete | Classification (optional) via CategorySchemaAgent + CategoryAssignmentAgent |
| Phase 3.5 | ✅ Complete | Per-defect summarization via DefectAnalyzerAgent |
| Phase 5 | ✅ Complete | Category-aware two-tier synthesis via SynthesisAgents |
| Phase 6 | ✅ Complete | Report generation (Pure Python, NO LLM) |

## Phase 4: Classification (Optional) - 2026-01-19

Phase 4 is an **optional optimization** triggered when defect count >= `categorize_threshold` (default: 20). It performs two-phase classification:

1. **Schema Generation**: `CategorySchemaAgent` analyzes defect titles to generate 2-10 categories
2. **Category Assignment**: `CategoryAssignmentAgent` assigns each defect to a category using the fixed schema

**Key Components:**
- `category_schema_agent.py` - Agent factory for schema generation
- `category_assignment_agent.py` - Agent factory for category assignment
- `qa_defects_classify.yaml` - Jinja2 prompt templates

**Design Decisions:**
- Two-phase schema lock: Schema generated once, then used consistently for all batches
- Stratified sampling for large title lists (> 200)
- Bounded concurrency with `asyncio.Semaphore` for batch assignment
- Schema enforcement: Unknown categories reassigned to "Uncategorized"
- Graceful degradation: If classification fails, downstream phases continue without categories

**Configuration:**
```yaml
orchestration:
  categorize_threshold: 20       # Min defects to trigger classification
  schema_sample_threshold: 200   # Sample titles if above this count
  classification_batch_size: 100 # Max items per assignment batch
  classify_max_concurrency: 5    # Max concurrent LLM requests
```

## Phase 3.5: Per-Defect Summarization (2026-01-19)

Phase 3.5 transforms raw `DefectContextItem` objects (~3000+ tokens) into compressed `DefectSummary` objects (~500 tokens) using hierarchical summarization.

**Key Components:**
- `defect_analyzer_agent.py` - Agent factory with Jinja2 prompt templates
- `format_context_for_llm()` - Extracts minimal fields for LLM (issue_key, summary, description, comments, PR title, changed_files_details)
- `analyze_single_defect()` - Runs agent, copies metadata from context (not LLM)
- `analyze_defects_parallel()` - Bounded concurrency with `asyncio.Semaphore` + timeout

**Design Decisions:**
- LLM receives only analysis-relevant fields; metadata (status, priority, assignee, etc.) copied directly
- Configurable truncation limits via `QADefectsOrchestrationConfig`
- Partial failure tolerance - continues with successful analyses

## Phase 5: Category-Aware Synthesis (2026-01-20)

Phase 5 synthesizes `DefectSummary` objects into a final `FeatureReport` using a **two-tier category-aware** architecture:

**Tier 1 - Category Synthesis:**
- Groups defects by category (from Phase 4)
- Synthesizes each category independently
- Uses chunk-reduce for large categories (> `synthesis_chunk_size`)

**Tier 2 - Final Synthesis:**
- Combines all `CategorySynthesis` objects into final `FeatureReport`
- Preserves category-level analysis in `categorized_defects`
- Identifies cross-category patterns and risk areas

**Fallback:**
- When no categories exist (Phase 4 skipped), uses direct synthesis

**Key Components:**
- `synthesis_agent.py` - Agent factories for chunk, category, and final synthesis
- `qa_defects_synthesize.yaml` - Jinja2 prompt templates
- `PartialSynthesis` - Intermediate result from chunk synthesis
- `CategorySynthesis` - Complete analysis for a single category

**Configuration:**
```yaml
orchestration:
  synthesis_chunk_size: 10              # Max items before chunking within category
  synthesis_max_chunks: 20              # Max parallel chunk syntheses
  synthesis_max_categories_parallel: 5  # Max categories to synthesize in parallel
```

## Phase 6: Report Generation (2026-01-20)

Phase 6 converts the synthesized `FeatureReport` into a human-readable Markdown report and saves it to disk.

**Design Decision: Pure Python (NO LLM)**
- Report formatting is a deterministic transformation - no reasoning required
- Avoids LLM token limits (FeatureReport can exceed 4000 tokens)
- Faster execution (< 100ms vs 5-10s for LLM)
- Zero LLM cost for report generation

**Conditional Output Mode:**
- **Flat Mode**: When `report.is_categorized` is False (< categorize_threshold defects)
  - Renders defects as individual detail sections with bullet lists
- **Categorized Mode**: When `report.is_categorized` is True
  - Groups defects by category with category-level summaries

**Key Components:**
- `phase_report.py` - Phase entry point with atomic file writing
- `report_renderers/markdown_renderer.py` - Pure functions for markdown rendering
- Sorting by priority (primary) then risk level (secondary)
- Bullet formatting for `areas_to_explore` and `test_suggestions`

**Configuration:**
```yaml
report:
  output_format: "markdown"
  output_directory: "~/Downloads"
  include_risk_emoji: true
  include_risk_matrix_table: true
  include_grouped_recommendations: true
  max_defects_in_flat_view: 15
  filename_prefix: "qa_risk_report"
  include_timestamp_in_filename: true
```

## Testing

### Run Unit Tests

```bash
# From project root with .venv activated
source .venv/bin/activate

# Run all qa_defects_service tests
pytest qm_app/services/qa_service/qa_defects_service/tests/ -v

# Run Phase 3.5 tests only (31 tests)
pytest qm_app/services/qa_service/qa_defects_service/tests/test_phase_analyze.py -v

# Run orchestration tests
pytest qm_app/services/qa_service/qa_defects_service/tests/test_orchestration.py -v
```

### Manual Testing (Debug Playground)

```bash
# Run the debug playground (NO MOCK - uses real services)
source .venv/bin/activate
python -m qm_app.services.qa_service.qa_defects_service.orchestration.debug_playground
```

The debug playground tests each phase individually:
1. Models and context pattern
2. Intent classification
3. JQL handling
4. Data fetching
5. Phase 3.5: `format_context_for_llm()` (pure function, no LLM)
6. Phase 3.5: Per-defect analysis (REAL LLM calls)
7. Phase 4: Classification (REAL LLM calls)
8. Phase 5: Synthesis (REAL LLM calls) - Full pipeline test
9. **Phase 6: Report generation (Pure Python - NO LLM)**
10. Full orchestration

## Models

### OrchestratorResult

The final result from `process_user_request()`:

```python
@dataclass(frozen=True)
class OrchestratorResult:
    success: bool
    report: Optional[FeatureReport] = None
    markdown_output: Optional[str] = None
    report_file_path: Optional[Path] = None  # Phase 6: Path where report was saved
    error: Optional[str] = None
    friendly_message: Optional[str] = None
```

### PhaseContext

Immutable context passed between phases using `dataclasses.replace()`:

```python
@dataclass(frozen=True)
class PhaseContext:
    user_input: str
    intent: Optional[UserIntent] = None
    jql: Optional[str] = None
    issue_keys: tuple[str, ...] = ()
    context_result: Optional[BatchDefectContextResult] = None
    category_plan: Optional[IssueCategoryPlan] = None
    defect_summaries: tuple[DefectSummary, ...] = ()
    focus_context: Optional[str] = None

# Usage: Immutable updates via replace()
ctx = replace(ctx, intent=intent, focus_context=intent.focus_context)
```

### DefectSummary

Compressed analysis output from Phase 3.5 (~500 tokens per defect):

```python
class DefectSummary(BaseModel):
    issue_key: str
    issue_link: str
    title: str
    status: str
    risk_level: Literal["HIGH", "MEDIUM", "LOW"]
    risk_reasoning: str      # Max 100 tokens
    issue_summary: str       # Max 150 tokens
    code_change_summary: str # Max 150 tokens
    areas_to_explore: List[str]  # Max 5 items
    test_suggestions: List[str]  # Max 3 items
    pr_count: int
    has_failed_prs: bool
```

## Control Flow

```
process_user_request(user_input)
    │
    ├── Phase 1: Intent Classification
    │   └── Runner.run(IntentClassifierAgent) → UserIntent
    │
    ├── Phase 2: JQL Handling (Python)
    │   └── generate_jql() or validate_jql()
    │
    ├── Phase 3: Data Fetching
    │   └── fetch_defect_context_tool() → BatchDefectContextResult
    │
    ├── issue_count >= categorize_threshold?
    │   │
    │   ├── YES (Large List): Phase 4: Classification ✅
    │   │   ├── generate_category_schema() → CategorySchema
    │   │   └── assign_categories_batched() → IssueCategoryPlan
    │   │
    │   └── NO (Small List):
    │       └── Skip classification
    │
    ├── Phase 3.5: Per-Defect Summarization ✅
    │   └── analyze_defects_phase() → DefectSummary[]
    │
    ├── Phase 5: Category-Aware Synthesis ✅
    │   ├── has_categories?
    │   │   ├── YES: Two-Tier Synthesis
    │   │   │   ├── Tier 1: synthesize_all_categories() → CategorySynthesis[]
    │   │   │   └── Tier 2: synthesize_final_from_categories() → FeatureReport
    │   │   └── NO: synthesize_direct() → FeatureReport
    │
    └── Phase 6: Report Generation ✅ (Pure Python - NO LLM)
        ├── render_feature_report_to_markdown() → Markdown string
        └── write_report_to_file() → File path (atomic write)
```

## Configuration

Add to `config/qa_defects_service.yaml`:

```yaml
qa_defects:
  orchestration:
    # Phase 3.5: Per-defect analysis
    analyze_max_concurrency: 10
    analyze_timeout_seconds: 30
    
    # Phase 4: Classification
    categorize_threshold: 20
    schema_sample_threshold: 200
    classification_batch_size: 100
    
    # Phase 5: Synthesis
    synthesis_chunk_size: 10
    synthesis_max_chunks: 20
    synthesis_max_categories_parallel: 5  # v1.1: Category-aware synthesis
```

## Next Steps (Implementation Roadmap)

1. ✅ **Define `DefectSummary` model** - Complete
2. ✅ **Implement `DefectAnalyzerAgent`** - `sub_agents/defect_analyzer_agent.py`
3. ✅ **Implement `analyze_defects_phase`** - Full implementation with parallel analysis
4. ✅ **Write tests for Phase 3.5** - 31 unit tests in `test_phase_analyze.py`
5. ✅ **Implement Phase 4: CategoryAgents** - `category_schema_agent.py`, `category_assignment_agent.py`
6. ✅ **Implement Phase 5: SynthesisAgents** - `synthesis_agent.py` with 30 unit tests
7. ✅ **Implement Phase 6: Report Generation** - `phase_report.py` + `markdown_renderer.py` with 57 unit tests

## Design Reference

For full design details, see:
- [14_TDD_PHASE_6_REPORT_GENERATION.md](../docs/14_TDD_PHASE_6_REPORT_GENERATION.md) - Phase 6 TDD Design
- [10_TDD_PHASE_5_SYNTHESIZE.md](../docs/10_TDD_PHASE_5_SYNTHESIZE.md) - Phase 5 TDD Design
- [8_TDD_PHASE_4_CLASSIFY.md](../docs/8_TDD_PHASE_4_CLASSIFY.md) - Phase 4 TDD Design
- [7_TDD_PHASE_35_ANALYZE.md](../docs/7_TDD_PHASE_35_ANALYZE.md) - Phase 3.5 TDD Design
- [5_DESIGN_ORCHESTRATOR.md](../docs/5_DESIGN_ORCHESTRATOR.md) - Orchestration Architecture
- [0_OVERALL_DESIGN.md](../docs/0_OVERALL_DESIGN.md) - Overall System Design
