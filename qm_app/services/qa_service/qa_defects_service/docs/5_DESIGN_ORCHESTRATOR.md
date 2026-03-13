# QA Defects Orchestrator Design

> **TDD Design Document** - Created: 2026-01-19
> 
> This document provides the comprehensive design for the Python orchestration layer (`process_user_request`).
> Pattern: **Orchestrating via Code** (NOT LLM-driven orchestration)

---

## 1. Overview

The orchestrator is the **single entry point** for the QA Defects & Feature Risk Analysis System. It implements the "Orchestrating via Code" pattern from the [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/multi_agent/), where Python controls all flow logic and agents are called as tools.

### 1.1 Design Principles

| Principle | Description |
|:----------|:------------|
| **Determinism** | Python controls all branching, looping, and error handling |
| **Agents as Tools** | Worker agents are wrapped as tools, called by Python |
| **No Handoffs** | Orchestrator calls agents via `Runner.run()`, no LLM-to-LLM handoffs |
| **Parallel Execution** | Use `asyncio.gather` for concurrent operations |
| **Functional Style** | Break down into small, testable pure functions (10-20 lines each) |

### 1.2 Current Implementation Status

> **Note**: The "✅ Capability Exists" status indicates that the *underlying* agents and tools are implemented in `sub_agents/` and `tools/`. The orchestration layer wrappers in `orchestration/` are **still to be implemented**.

| Phase | Status | Description | Capability Location |
|:------|:-------|:------------|:--------------------|
| Phase 1 | ✅ Capability Exists | Intent Classification | `sub_agents/intent_classifier_agent.py` |
| Phase 2 | ✅ Capability Exists | JQL Handling (Python) | `utils/jql_validation.py` |
| Phase 3 | ✅ Capability Exists | Data Fetching | `tools/standard_tools.py` |
| Phase 3.5 | 🔲 TODO | Per-Defect Summarization | - |
| Phase 4 | 🔲 TODO | Classification (Large Lists) | - |
| Phase 5 | 🔲 TODO | Synthesis (Map-Reduce) | - |
| Phase 6 | 🔲 TODO | Report Generation | - |

### 1.3 Known Performance Concerns (Deferred)

> **⚠️ HOLD**: The following optimization is identified but deferred for future implementation.

| Concern | Impact | Mitigation (Future) |
|:--------|:-------|:--------------------|
| **Phase 3 Full Fetch Before Gate** | If a feature has 500+ tasks, fetching all unified contexts might timeout or OOM *before* the "Classify Gate" (Phase 4) is reached. | Implement a "Light Fetch" (metadata only) first for huge sets to check count, or implement pagination in Phase 3. |

---

## 2. Architecture

### 2.1 Module Structure

```
qm_app/services/qa_service/qa_defects_service/
├── orchestration/
│   ├── __init__.py
│   ├── orchestrator.py           # Main entry point: process_user_request()
│   ├── phase_intent.py           # Phase 1: Intent classification logic
│   ├── phase_jql.py              # Phase 2: JQL handling logic
│   ├── phase_data_fetch.py       # Phase 3: Data fetching logic
│   ├── phase_analyze.py          # Phase 3.5: Per-defect summarization
│   ├── phase_classify.py         # Phase 4: Large-list classification
│   ├── phase_synthesize.py       # Phase 5: Map-reduce synthesis
│   ├── phase_report.py           # Phase 6: Report generation
│   └── models.py                 # Orchestration-specific models
├── sub_agents/                   # Worker agents (called by orchestration)
├── tools/                        # Function tools
├── models/                       # Pydantic models
└── utils/                        # Utilities
```

### 2.2 Control Flow Diagram

```mermaid
graph TD
    User[User Request] --> Entry[process_user_request]
    
    subgraph "Phase 1: Intent Classification"
        Entry --> Intent[classify_intent_phase]
        Intent --> IntentAgent[IntentClassifierAgent]
        IntentAgent -->|UserIntent| IntentCheck{Valid Intent?}
        IntentCheck -->|No| Reject[Return Rejection]
    end
    
    subgraph "Phase 2: JQL Handling"
        IntentCheck -->|Yes| JQL[handle_jql_phase]
        JQL -->|FEATURE_ANALYSIS| GenJQL[generate_jql]
        JQL -->|JQL_ANALYSIS| ValidateJQL[validate_jql]
        JQL -->|ISSUE_ANALYSIS| SkipJQL[Use issue_keys directly]
    end
    
    subgraph "Phase 3: Data Fetching"
        GenJQL --> Fetch[fetch_data_phase]
        ValidateJQL --> Fetch
        SkipJQL --> Fetch
        Fetch --> FetchContext[fetch_defect_context_tool]
        FetchContext --> ContextResult[BatchDefectContextResult]
    end
    
    subgraph "Phase 3.5: Per-Defect Summarization"
        ContextResult --> Analyze[analyze_defects_phase]
        Analyze --> ParallelAnalyze[asyncio.gather - analyze_single_defect_tool]
        ParallelAnalyze --> Summaries[List of DefectSummary]
    end
    
    subgraph "Phase 4: Classification - Optional"
        ContextResult --> ClassifyGate{count >= threshold?}
        ClassifyGate -->|Yes| Classify[classify_defects_phase]
        Classify --> SchemaGen[generate_category_schema_tool]
        SchemaGen --> Assign[assign_categories_tool]
        Assign --> Categories[IssueCategoryPlan]
        Categories --> Analyze
        ClassifyGate -->|No| Analyze
    end
    
    subgraph "Phase 5: Synthesis"
        Summaries --> Synthesize[synthesize_report_phase]
        Synthesize --> SynthGate{count > chunk_size?}
        SynthGate -->|Yes| ChunkReduce[chunk_reduce_synthesis]
        SynthGate -->|No| DirectSynth[synthesize_report_tool]
        ChunkReduce --> Report[FeatureReport]
        DirectSynth --> Report
    end
    
    subgraph "Phase 6: Report Generation"
        Report --> ReportGen[generate_report_phase]
        ReportGen --> ReporterAgent[ReporterAgent]
        ReporterAgent --> Markdown[Markdown Output]
        Markdown --> Result[OrchestratorResult]
    end
```

---

## 3. Data Models

### 3.1 Orchestrator Result Model

```python
from dataclasses import dataclass
from typing import Optional, List

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
)


@dataclass(frozen=True)
class OrchestratorResult:
    """
    Final result from process_user_request.
    
    Immutable dataclass for internal orchestration state.
    """
    success: bool
    report: Optional[FeatureReport] = None
    markdown_output: Optional[str] = None
    error: Optional[str] = None
    friendly_message: Optional[str] = None
    
```

### 3.2 Phase Context Model

> **Design Decision**: Use `dataclasses.replace()` for immutable state transitions instead of custom `.with_field()` methods. This reduces boilerplate and makes state transitions more explicit (e.g., `replace(ctx, intent=i, focus_context=i.focus_context)`is clearer than `ctx.with_intent(i)` implicitly updating focus).

```python
from dataclasses import dataclass, replace
from typing import Optional

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
    DefectSummary,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    IssueCategoryPlan,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    BatchDefectContextResult,
)


@dataclass(frozen=True)
class PhaseContext:
    """
    Immutable context passed between orchestration phases.
    
    Each phase creates a new PhaseContext via dataclasses.replace():
    
        ctx = replace(ctx, intent=intent_result.intent, focus_context=intent_result.intent.focus_context)
    
    This pattern is explicit about which fields are updated.
    """
    user_input: str
    intent: Optional[UserIntent] = None
    jql: Optional[str] = None
    issue_keys: tuple[str, ...] = ()  # Immutable tuple
    context_result: Optional[BatchDefectContextResult] = None
    category_plan: Optional[IssueCategoryPlan] = None
    defect_summaries: tuple[DefectSummary, ...] = ()  # Immutable tuple
    focus_context: Optional[str] = None


# Usage examples:
# ctx = replace(ctx, intent=i, focus_context=i.focus_context)
# ctx = replace(ctx, jql=jql_result.jql)
# ctx = replace(ctx, issue_keys=tuple(keys))
# ctx = replace(ctx, context_result=result, issue_keys=tuple(keys))
# ctx = replace(ctx, category_plan=plan)
# ctx = replace(ctx, defect_summaries=tuple(summaries))
```

---

## 4. Phase Implementations

### 4.1 Phase 1: Intent Classification (✅ Complete)

**File**: `orchestration/phase_intent.py`

**Implementation Status**: ✅ Implemented in `sub_agents/intent_classifier_agent.py`

```python
# phase_intent.py

from dataclasses import dataclass
from typing import Union

from agents import Runner

from qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent import (
    create_intent_classifier_agent,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
)


@dataclass(frozen=True)
class IntentResult:
    """Result of intent classification phase."""
    success: bool
    intent: UserIntent | None = None
    error: str | None = None


async def classify_intent_phase(user_input: str) -> IntentResult:
    """
    Phase 1: Classify user intent using IntentClassifierAgent.
    
    This phase:
    1. Creates IntentClassifierAgent
    2. Runs it with user input
    3. Checks if intent is valid
    # 4. Returns validated intent
    
    Args:
        user_input: Raw user request string
        
    Returns:
        IntentResult with classification outcome
    """
    intent_agent = create_intent_classifier_agent()
    result = await Runner.run(intent_agent, user_input)
    intent: UserIntent = result.final_output
    
    # Check for rejection
    if not intent.is_valid_intent():
        return IntentResult(
            success=False,
            intent=intent,
            error=intent.reject_reason or "Request not supported",
        )
    
    return IntentResult(success=True, intent=intent)
```

### 4.2 Phase 2: JQL Handling (✅ Complete)

**File**: `orchestration/phase_jql.py`

**Implementation Status**: ✅ Implemented in `utils/jql_validation.py`

```python
# phase_jql.py

from dataclasses import dataclass
from typing import Optional, List

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
)
from qm_app.services.qa_service.qa_defects_service.utils.jql_validation import (
    validate_jql,
)


@dataclass(frozen=True)
class JqlResult:
    """Result of JQL handling phase."""
    success: bool
    jql: str | None = None
    issue_keys: tuple[str, ...] = ()
    error: str | None = None


def generate_jql_for_feature(intent: UserIntent) -> str:
    """
    Generate JQL for FEATURE_ANALYSIS intent.
    
    Pure function that builds JQL from intent parameters.
    """
    return intent.generate_jql()


async def handle_jql_phase(intent: UserIntent) -> JqlResult:
    """
    Phase 2: Handle JQL generation or validation.
    
    This phase:
    1. For FEATURE_ANALYSIS: Generate JQL using UserIntent.generate_jql()
    2. For JQL_ANALYSIS: Validate user-provided JQL
    3. For ISSUE_ANALYSIS: Skip JQL, use issue_keys directly
    
    Args:
        intent: Classified user intent
        
    Returns:
        JqlResult with JQL or issue keys
    """
    if intent.intent_type == "JQL_ANALYSIS":
        # Validate user-provided JQL
        validation = await validate_jql(intent.raw_user_jql)
        
        if not validation.valid:
            return JqlResult(
                success=False,
                error=validation.error_message,
            )
        
        if validation.exceeded_threshold:
            return JqlResult(
                success=False,
                error=(
                    f"Query would return {validation.result_count} issues, "
                    f"which exceeds the limit of {validation.threshold}. "
                    "Please narrow your search."
                ),
            )
        
        return JqlResult(success=True, jql=intent.raw_user_jql)
    
    elif intent.intent_type == "FEATURE_ANALYSIS":
        # Generate JQL from intent (deterministic Python)
        jql = generate_jql_for_feature(intent)
        return JqlResult(success=True, jql=jql)
    
    elif intent.intent_type == "ISSUE_ANALYSIS":
        # No JQL needed, use issue_keys directly
        return JqlResult(
            success=True,
            issue_keys=tuple(intent.issue_keys),
        )
    
    return JqlResult(success=False, error=f"Unknown intent type: {intent.intent_type}")
```

### 4.3 Phase 3: Data Fetching (✅ Complete)

**File**: `orchestration/phase_data_fetch.py`

**Implementation Status**: ✅ Implemented in `tools/standard_tools.py`

```python
# phase_data_fetch.py

import json
from dataclasses import dataclass
from typing import List, Union, Dict, Any

from pydantic import BaseModel

from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
    fetch_issue_keys_by_jql_tool,
    fetch_defect_context_tool,
    normalize_tool_result,  # Reuse existing helper instead of duplicating
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    BatchDefectContextResult,
    JqlSearchResult,
)


@dataclass(frozen=True)
class DataFetchResult:
    """Result of data fetching phase."""
    success: bool
    context_result: BatchDefectContextResult | None = None
    issue_keys: tuple[str, ...] = ()
    error: str | None = None


async def fetch_issue_keys_from_jql(jql: str) -> tuple[bool, tuple[str, ...], str | None]:
    """
    Fetch issue keys using JQL query.
    
    Calls the tool using on_invoke_tool pattern.
    
    Args:
        jql: JQL query string
        
    Returns:
        Tuple of (success, issue_keys tuple, error message)
    """
    result = await fetch_issue_keys_by_jql_tool.on_invoke_tool(
        ctx=None,
        input=json.dumps({"jql": jql})
    )
    result_data = normalize_tool_result(result)
    
    if not result_data.get("success"):
        return False, (), result_data.get("error_message")
    
    return True, tuple(result_data.get("issue_keys", [])), None


async def fetch_data_phase(
    jql: str | None,
    issue_keys: tuple[str, ...],
) -> DataFetchResult:
    """
    Phase 3: Fetch Jira content and PR data.
    
    This phase:
    1. If JQL provided: Fetch issue keys via JQL
    2. Fetch unified defect context (Jira + PRs joined)
    
    Args:
        jql: Optional JQL query
        issue_keys: Direct issue keys (for ISSUE_ANALYSIS)
        
    Returns:
        DataFetchResult with unified context
    """
    # Step 1: Resolve issue keys from JQL if needed
    final_keys = issue_keys
    
    if jql:
        success, fetched_keys, error = await fetch_issue_keys_from_jql(jql)
        if not success:
            return DataFetchResult(success=False, error=error)
        final_keys = fetched_keys
    
    if not final_keys:
        return DataFetchResult(
            success=False,
            error="No issues found to analyze",
        )
    
    # Step 2: Fetch unified context (Jira + PRs)
    result = await fetch_defect_context_tool.on_invoke_tool(
        ctx=None,
        input=json.dumps({"issue_keys": list(final_keys)})
    )
    result_data = normalize_tool_result(result)
    
    if not result_data.get("success"):
        return DataFetchResult(
            success=False,
            error=result_data.get("error_message"),
        )
    
    # Reconstruct BatchDefectContextResult from dict
    context_result = BatchDefectContextResult.model_validate(result_data)
    
    return DataFetchResult(
        success=True,
        context_result=context_result,
        issue_keys=final_keys,
    )
```

### 4.4 Phase 3.5: Per-Defect Summarization (🔲 TODO)

**File**: `orchestration/phase_analyze.py`

**Implementation Status**: 🔲 Not Implemented

```python
# phase_analyze.py - STUB IMPLEMENTATION

import asyncio
from dataclasses import dataclass
from typing import List

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    DefectContextItem,
    BatchDefectContextResult,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,  # TODO: This model needs to be created
)


@dataclass(frozen=True)
class AnalyzeResult:
    """Result of per-defect analysis phase."""
    success: bool
    summaries: tuple[DefectSummary, ...] = ()
    error: str | None = None


async def analyze_single_defect(
    context_item: DefectContextItem,
    focus_context: str | None,
) -> DefectSummary:
    """
    Analyze a single defect context item.
    
    TODO: Implement using DefectAnalyzerAgent
    
    Args:
        context_item: Unified Jira + PR context
        focus_context: User's focus areas (e.g., "performance", "mobile")
        
    Returns:
        DefectSummary with compressed analysis (~500 tokens)
    """
    # TODO: Implement
    raise NotImplementedError("analyze_single_defect not yet implemented")


async def analyze_defects_parallel(
    context_items: List[DefectContextItem],
    focus_context: str | None,
    max_concurrency: int = 10,
) -> List[DefectSummary]:
    """
    Analyze multiple defects in parallel with bounded concurrency.
    
    Uses asyncio.Semaphore to limit concurrent LLM calls.
    
    Args:
        context_items: List of defect contexts to analyze
        focus_context: User's focus areas
        max_concurrency: Max parallel LLM calls
        
    Returns:
        List of DefectSummary objects
    """
    semaphore = asyncio.Semaphore(max_concurrency)
    
    async def analyze_with_semaphore(item: DefectContextItem) -> DefectSummary:
        async with semaphore:
            return await analyze_single_defect(item, focus_context)
    
    tasks = [analyze_with_semaphore(item) for item in context_items]
    return await asyncio.gather(*tasks)


async def analyze_defects_phase(
    context_result: BatchDefectContextResult,
    focus_context: str | None,
) -> AnalyzeResult:
    """
    Phase 3.5: Analyze each defect context item in parallel.
    
    This phase:
    1. Extracts successful DefectContextItems
    2. Runs analyze_single_defect in parallel (bounded concurrency)
    3. Returns list of DefectSummary objects
    
    Args:
        context_result: Unified context from Phase 3
        focus_context: User's focus areas for analysis
        
    Returns:
        AnalyzeResult with list of DefectSummary
    """
    # TODO: Implement
    raise NotImplementedError("analyze_defects_phase not yet implemented")
```

### 4.5 Phase 4: Classification (🔲 TODO)

**File**: `orchestration/phase_classify.py`

**Implementation Status**: 🔲 Not Implemented

```python
# phase_classify.py - STUB IMPLEMENTATION

from dataclasses import dataclass
from typing import List

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsBatchConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    IssueCategoryPlan,
    CategorySchema,  # TODO: This model may need to be created
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    DefectContextItem,
)


@dataclass(frozen=True)
class ClassifyResult:
    """Result of classification phase."""
    success: bool
    category_plan: IssueCategoryPlan | None = None
    should_classify: bool = False
    error: str | None = None


def should_classify_defects(defect_count: int) -> bool:
    """
    Check if defect count exceeds categorize_threshold.
    
    Pure function using typed config.
    """
    config_service = get_config_service()
    batch_config = QADefectsBatchConfig.from_config(config_service)
    return defect_count >= batch_config.categorize_threshold


async def generate_category_schema(
    defect_titles: List[str],
    sample_threshold: int = 200,
) -> CategorySchema:
    """
    Generate category schema from defect titles.
    
    TODO: Implement using CategorySchemaAgent
    
    If len(defect_titles) > sample_threshold, samples representative titles.
    
    Args:
        defect_titles: List of issue titles
        sample_threshold: Max titles before sampling
        
    Returns:
        CategorySchema with fixed category definitions
    """
    # TODO: Implement
    raise NotImplementedError("generate_category_schema not yet implemented")


async def assign_categories(
    category_schema: CategorySchema,
    defect_items: List[DefectContextItem],
    batch_size: int = 100,
) -> IssueCategoryPlan:
    """
    Assign defects to categories using fixed schema.
    
    TODO: Implement using CategoryAssignmentAgent
    
    Batches assignments if needed, all using same schema.
    
    Args:
        category_schema: Fixed category schema from generate_category_schema
        defect_items: Defect contexts to assign
        batch_size: Max items per assignment batch
        
    Returns:
        IssueCategoryPlan with categorized issue keys
    """
    # TODO: Implement
    raise NotImplementedError("assign_categories not yet implemented")


async def classify_defects_phase(
    context_items: List[DefectContextItem],
) -> ClassifyResult:
    """
    Phase 4: Two-phase classification for large lists.
    
    This phase (only when count >= categorize_threshold):
    1. Generate CategorySchema from titles (sample if > sample_threshold)
    2. Assign all defects to categories using fixed schema
    
    Args:
        context_items: Defect contexts from Phase 3
        
    Returns:
        ClassifyResult with IssueCategoryPlan
    """
    # TODO: Implement
    raise NotImplementedError("classify_defects_phase not yet implemented")
```

### 4.6 Phase 5: Synthesis (🔲 TODO)

**File**: `orchestration/phase_synthesize.py`

**Implementation Status**: 🔲 Not Implemented

```python
# phase_synthesize.py - STUB IMPLEMENTATION

import asyncio
from dataclasses import dataclass
from typing import List

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
)


@dataclass(frozen=True)
class SynthesizeResult:
    """Result of synthesis phase."""
    success: bool
    report: FeatureReport | None = None
    error: str | None = None


def get_synthesis_chunk_size() -> int:
    """Get synthesis_chunk_size from config."""
    config_service = get_config_service()
    return (
        config_service.get_config()
        .get("qa_defects", {})
        .get("batch", {})
        .get("synthesis_chunk_size", 10)
    )


def chunk_summaries(
    summaries: List[DefectSummary],
    chunk_size: int,
) -> List[List[DefectSummary]]:
    """
    Split summaries into chunks for parallel reduction.
    
    Pure function for chunking.
    """
    return [
        summaries[i:i + chunk_size]
        for i in range(0, len(summaries), chunk_size)
    ]


async def synthesize_chunk(
    summaries: List[DefectSummary],
    focus_context: str | None,
) -> FeatureReport:
    """
    Synthesize a single chunk of DefectSummary.
    
    TODO: Implement using SynthesisAgent
    
    Args:
        summaries: Chunk of defect summaries
        focus_context: User's focus areas
        
    Returns:
        Partial FeatureReport for this chunk
    """
    # TODO: Implement
    raise NotImplementedError("synthesize_chunk not yet implemented")


async def merge_reports(reports: List[FeatureReport]) -> FeatureReport:
    """
    Merge multiple partial reports into final report.
    
    TODO: Implement reduction logic
    
    Args:
        reports: Partial reports from chunk synthesis
        
    Returns:
        Merged FeatureReport
    """
    # TODO: Implement
    raise NotImplementedError("merge_reports not yet implemented")


async def synthesize_report_phase(
    summaries: List[DefectSummary],
    feature_id: str,
    focus_context: str | None,
) -> SynthesizeResult:
    """
    Phase 5: Map-Reduce synthesis of defect summaries.
    
    This phase:
    1. If count > synthesis_chunk_size: chunk → parallel reduce → merge
    2. Else: direct synthesis
    
    Args:
        summaries: DefectSummary objects from Phase 3.5
        feature_id: Feature or analysis identifier
        focus_context: User's focus areas
        
    Returns:
        SynthesizeResult with FeatureReport
    """
    # TODO: Implement
    raise NotImplementedError("synthesize_report_phase not yet implemented")
```

### 4.7 Phase 6: Report Generation (🔲 TODO)

**File**: `orchestration/phase_report.py`

**Implementation Status**: 🔲 Not Implemented

```python
# phase_report.py - STUB IMPLEMENTATION

from dataclasses import dataclass

from agents import Agent, Runner

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
)


@dataclass(frozen=True)
class ReportResult:
    """Result of report generation phase."""
    success: bool
    markdown: str | None = None
    error: str | None = None


def create_reporter_agent() -> Agent:
    """
    Factory function to create ReporterAgent.
    
    TODO: Implement
    
    The agent:
    - Takes FeatureReport as input
    - Outputs formatted markdown
    """
    # TODO: Implement
    raise NotImplementedError("create_reporter_agent not yet implemented")


async def generate_report_phase(report: FeatureReport) -> ReportResult:
    """
    Phase 6: Generate markdown report from FeatureReport.
    
    This phase:
    1. Creates ReporterAgent
    2. Runs it with FeatureReport serialized as JSON
    3. Returns formatted markdown
    
    Args:
        report: Synthesized FeatureReport from Phase 5
        
    Returns:
        ReportResult with markdown output
    """
    # TODO: Implement
    raise NotImplementedError("generate_report_phase not yet implemented")
```

---

## 5. Main Orchestrator

**File**: `orchestration/orchestrator.py`

```python
"""
QA Defects Orchestration Layer

This module implements ORCHESTRATION VIA CODE (not LLM-driven orchestration).
The Python code controls the flow, calling agents wrapped as tools.

Reference: https://openai.github.io/openai-agents-python/multi_agent/
Pattern: "Orchestrating via code"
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
    analyze_defects_parallel,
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


FRIENDLY_REJECT_MESSAGE = (
    "I can help with QA defect/feature risk analysis. "
    "Please provide either (1) a Jira feature link, "
    "(2) a Jira issue key, or (3) a JQL query."
)


async def process_user_request(user_input: str) -> OrchestratorResult:
    """
    Main orchestration function for QA Defects analysis.

    This is a PYTHON ORCHESTRATION function, NOT an LLM Agent.
    It controls the flow by calling agents as tools.

    Flow:
    1. IntentClassifierAgent → UserIntent (LLM-driven classification)
    2. Python handles JQL generation/validation (deterministic)
    3. Fetch Jira/GitHub data (parallel via asyncio.gather)
    4. [Optional] Classify defects if count >= threshold
    5. Analyze each defect in parallel → DefectSummary
    6. Synthesize map-reduce → FeatureReport
    7. ReporterAgent → Markdown output

    Args:
        user_input: Free-text user request

    Returns:
        OrchestratorResult containing the report or error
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
    
    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 4: Classification (Optional - Large Lists Only)
    # ═══════════════════════════════════════════════════════════════════════
    if should_classify_defects(defect_count):
        classify_result = await classify_defects_phase(
            fetch_result.context_result.items
        )
        
        if classify_result.success and classify_result.category_plan:
            ctx = replace(ctx, category_plan=classify_result.category_plan)
    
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
    
    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 5: Synthesis (Map-Reduce if count > synthesis_chunk_size)
    # ═══════════════════════════════════════════════════════════════════════
    feature_id = ctx.intent.get_primary_issue_key() or "ANALYSIS"
    
    synth_result = await synthesize_report_phase(
        summaries=list(ctx.defect_summaries),
        feature_id=feature_id,
        focus_context=ctx.focus_context,
    )
    
    if not synth_result.success:
        return OrchestratorResult(success=False, error=synth_result.error)
    
    # ═══════════════════════════════════════════════════════════════════════
    # PHASE 6: Report Generation (LLM Agent for formatting)
    # ═══════════════════════════════════════════════════════════════════════
    report_result = await generate_report_phase(synth_result.report)
    
    if not report_result.success:
        return OrchestratorResult(success=False, error=report_result.error)
    
    return OrchestratorResult(
        success=True,
        report=synth_result.report,
        markdown_output=report_result.markdown,
    )
```

---

## 6. Test Strategy

### 6.1 Test File Structure

```
tests/
├── test_phase_intent.py          # Phase 1 tests
├── test_phase_jql.py             # Phase 2 tests
├── test_phase_data_fetch.py      # Phase 3 tests (existing coverage)
├── test_phase_analyze.py         # Phase 3.5 tests (TODO)
├── test_phase_classify.py        # Phase 4 tests (TODO)
├── test_phase_synthesize.py      # Phase 5 tests (TODO)
├── test_phase_report.py          # Phase 6 tests (TODO)
├── test_orchestrator.py          # Integration tests
└── test_orchestrator_e2e.py      # End-to-end tests
```

### 6.2 Test Cases by Phase

#### Phase 3.5: Per-Defect Summarization Tests (TODO)

| Test Case | Type | Description |
|:----------|:-----|:------------|
| test_analyze_single_defect_happy_path | Happy | Single defect with Jira + PRs |
| test_analyze_single_defect_no_prs | Happy | Defect with no linked PRs |
| test_analyze_single_defect_with_focus | Happy | Focus context applied correctly |
| test_analyze_parallel_bounded_concurrency | Happy | Concurrent analysis respects semaphore |
| test_analyze_single_defect_failure | Negative | LLM failure gracefully handled |
| test_analyze_parallel_partial_failure | Negative | Some defects fail, others succeed |
| test_analyze_empty_context | Edge | Empty context items list |
| test_analyze_single_item | Edge | Single item (no parallelism) |

#### Phase 4: Classification Tests (TODO)

| Test Case | Type | Description |
|:----------|:-----|:------------|
| test_should_classify_above_threshold | Happy | 20+ defects triggers classification |
| test_should_classify_below_threshold | Happy | <20 defects skips classification |
| test_generate_schema_sampling | Happy | >200 titles triggers sampling |
| test_assign_categories_batching | Happy | >100 items batched correctly |
| test_category_schema_consistency | Happy | All batches use same schema |
| test_classification_llm_failure | Negative | Graceful fallback to no categories |
| test_empty_titles_list | Edge | No titles to classify |
| test_single_category | Edge | All defects in one category |

#### Phase 5: Synthesis Tests (TODO)

| Test Case | Type | Description |
|:----------|:-----|:------------|
| test_synthesize_direct_small_list | Happy | <10 summaries, direct synthesis |
| test_synthesize_chunked_large_list | Happy | >10 summaries, map-reduce |
| test_synthesize_with_focus_context | Happy | Focus context propagated |
| test_synthesize_merge_reports | Happy | Partial reports merged correctly |
| test_synthesize_llm_failure | Negative | Synthesis agent failure |
| test_synthesize_empty_summaries | Edge | No summaries to synthesize |
| test_synthesize_single_summary | Edge | Single summary (trivial) |

#### Phase 6: Report Generation Tests (TODO)

| Test Case | Type | Description |
|:----------|:-----|:------------|
| test_generate_report_markdown | Happy | FeatureReport → valid markdown |
| test_generate_report_with_categories | Happy | Categorized report renders |
| test_generate_report_formatting | Happy | Risk emojis, tables correct |
| test_generate_report_llm_failure | Negative | ReporterAgent failure |
| test_generate_report_minimal | Edge | Minimal FeatureReport |

#### Orchestrator Integration Tests

| Test Case | Type | Description |
|:----------|:-----|:------------|
| test_orchestrator_scenario_1_feature | Happy | Full flow: Jira link → report |
| test_orchestrator_scenario_2_single | Happy | Full flow: Single issue → report |
| test_orchestrator_scenario_3_jql | Happy | Full flow: JQL → report |
| test_orchestrator_large_list_categorized | Happy | 20+ defects, classification path |
| test_orchestrator_rejection | Negative | Invalid intent rejected |
| test_orchestrator_jql_validation_failure | Negative | Invalid JQL rejected |
| test_orchestrator_partial_failure | Negative | Some defects fail, report generated |

### 6.3 Mock Strategy

```python
# Prefer integration tests with real service doubles where possible
# Use mocks only when necessary (LLM calls)

# Example: Mock LLM agent response, use real data models
@pytest.fixture
def mock_intent_agent():
    """Mock IntentClassifierAgent for deterministic testing."""
    async def mock_run(agent, user_input):
        return MockResult(
            final_output=UserIntent(
                intent_type="FEATURE_ANALYSIS",
                issue_keys=["BCDA-7522"],
                defect_scope="OPEN",
            )
        )
    return mock_run
```

---

## 7. Configuration

Add to `config/qa_defects_service.yaml`:

```yaml
qa_defects:
  # ... existing config ...
  
  orchestration:
    # Phase 3.5: Per-defect analysis
    analyze_max_concurrency: 10  # Max parallel LLM calls for analysis
    analyze_timeout_seconds: 30   # Timeout per defect analysis
    
    # Phase 4: Classification
    categorize_threshold: 20      # Minimum defects for classification
    schema_sample_threshold: 200  # Sample titles if above this
    classification_batch_size: 100 # Batch size for category assignment
    
    # Phase 5: Synthesis
    synthesis_chunk_size: 10      # Chunk size for map-reduce
    synthesis_max_chunks: 20      # Max parallel chunk synthesis
```

---

## 8. Error Handling Strategy

### 8.1 Principles

1. **Never crash the orchestrator** - All phases return Result objects with success/error
2. **Partial results preferred** - If 90% of defects succeed, report on those
3. **Graceful degradation** - If classification fails, proceed without categories
4. **User-friendly messages** - Technical errors wrapped in friendly explanations

### 8.2 Error Propagation

```python
# Each phase returns a typed Result with success/error
@dataclass(frozen=True)
class PhaseResult:
    success: bool
    error: str | None = None
    
    def to_orchestrator_error(self, friendly_message: str) -> OrchestratorResult:
        """Convert phase error to OrchestratorResult."""
        return OrchestratorResult(
            success=False,
            error=self.error,
            friendly_message=friendly_message,
        )
```

### 8.3 Partial Failure Handling

```python
async def analyze_defects_parallel(
    context_items: List[DefectContextItem],
    focus_context: str | None,
) -> AnalyzeResult:
    """
    Analyze with partial failure tolerance.
    """
    results = await asyncio.gather(
        *[analyze_single_defect(item, focus_context) for item in context_items],
        return_exceptions=True
    )
    
    successes = [r for r in results if isinstance(r, DefectSummary)]
    failures = [r for r in results if isinstance(r, Exception)]
    
    if not successes:
        # All failed - report error
        return AnalyzeResult(
            success=False,
            error=f"All {len(failures)} defect analyses failed",
        )
    
    # Partial success - continue with what we have
    logger.warning(f"{len(failures)} of {len(results)} analyses failed")
    return AnalyzeResult(success=True, summaries=tuple(successes))
```

---

## 9. Implementation Roadmap

### 9.1 Priority Order

1. **Phase 3.5** - Per-Defect Summarization (Core value proposition)
2. **Phase 5** - Synthesis (Required for any output)
3. **Phase 6** - Report Generation (User-facing output)
4. **Phase 4** - Classification (Optimization for large lists)

### 9.2 Dependencies

```mermaid
graph LR
    P35[Phase 3.5] --> P5[Phase 5]
    P5 --> P6[Phase 6]
    P4[Phase 4] --> P35
    
    P35 -.-> DefectSummary[DefectSummary Model]
    P35 -.-> DefectAnalyzerAgent[DefectAnalyzerAgent]
    P5 -.-> SynthesisAgent[SynthesisAgent]
    P6 -.-> ReporterAgent[ReporterAgent]
    P4 -.-> CategorySchemaAgent[CategorySchemaAgent]
    P4 -.-> CategoryAssignmentAgent[CategoryAssignmentAgent]
```

### 9.3 Next Steps

1. **Define `DefectSummary` model** (update `qa_defects_llm_models.py`)
2. **Implement `DefectAnalyzerAgent`** (new file in `sub_agents/`)
3. **Implement `analyze_defects_phase`** (Phase 3.5)
4. **Write tests for Phase 3.5**
5. Continue with Phase 5, 6, 4

---

## Changelog

| Date | Version | Changes |
|:-----|:--------|:--------|
| 2026-01-19 | 1.4     | **Implementation**: Created `orchestration/` module with Phase 1-3 implemented, Phase 3.5-6 as stubs. Added `DefectSummary` model to `qa_defects_llm_models.py`. Created unit tests (25 passing). Created debug playground for manual testing. |
| 2026-01-19 | 1.3     | **Simplification**: Removed `defect_scope` confirmation flow from Phase 1 and Orchestrator to simplify the user experience (removed `needs_confirmation` fields and logic) |
| 2026-01-19 | 1.2     | **Review Refinements**: (1) Clarified implementation status - "Complete" refers to underlying capabilities, not orchestration wrappers; (2) Added Section 1.3 for known performance concerns (Phase 3 "Light Fetch" deferred); (3) Refactored `PhaseContext` to use `dataclasses.replace()` pattern, reducing ~70 lines of boilerplate |
| 2026-01-19 | 1.1     | Revised Phase 3 tool calling to use `on_invoke_tool(ctx=None, input=json.dumps(...))` pattern; added `normalize_tool_result` helper |
| 2026-01-19 | 1.0     | Initial TDD design for orchestrator |

