# TDD Design: Phase 3.5 - Per-Defect Summarization

> **TDD Design Document** - Created: 2026-01-19
> 
> This document provides the comprehensive TDD design for Phase 3.5: Per-Defect Summarization.
> **Status**: ✅ IMPLEMENTED - 2026-01-19

---

## 1. Overview

### 1.1 Phase Purpose

Phase 3.5 transforms large, raw `DefectContextItem` objects (~3000+ tokens each) into compressed `DefectSummary` objects (~500 tokens each). This is the **hierarchical summarization** step that prevents context bloat in downstream synthesis.

### 1.2 Control Flow Diagram

```mermaid
graph TD
    subgraph "Phase 3.5: Per-Defect Summarization"
        ContextResult[BatchDefectContextResult] --> Extract[Extract successful_items]
        Extract --> Gate{items.length > 0?}
        Gate -->|No| EmptyError[AnalyzeResult: error]
        Gate -->|Yes| LoadConfig[Load QADefectsOrchestrationConfig]
        LoadConfig --> ParallelAnalyze[asyncio.gather with Semaphore]
        ParallelAnalyze --> ForEach[For each DefectContextItem]
        ForEach --> FormatContext[format_context_for_llm]
        FormatContext --> AgentRun[Runner.run: DefectAnalyzerAgent]
        AgentRun --> Summary[DefectSummary]
        Summary --> Collect[Collect results]
        Collect --> PartialCheck{Any successes?}
        PartialCheck -->|Yes| Success[AnalyzeResult: summaries]
        PartialCheck -->|No| AllFailed[AnalyzeResult: error]
    end
```

### 1.3 Design Principles

| Principle | Application |
|:----------|:------------|
| **Functional Style** | Pure functions where possible, side effects isolated |
| **Immutability** | `DefectSummary` is Pydantic (frozen by convention), `AnalyzeResult` is frozen dataclass |
| **Bounded Concurrency** | `asyncio.Semaphore` limits parallel LLM calls |
| **Partial Failure Tolerance** | Continue if some analyses fail, report on successful ones |
| **Agents as Tools** | Python orchestrates, agent is called via `Runner.run()` |

---

## 2. Architecture

### 2.1 Module Structure

```
qm_app/services/qa_service/qa_defects_service/
├── orchestration/
│   └── phase_analyze.py          # Phase 3.5 orchestration (UPDATE)
├── sub_agents/
│   └── defect_analyzer_agent.py  # NEW: DefectAnalyzerAgent factory
├── models/
│   └── qa_defects_llm_models.py  # DefectSummary already exists (UPDATE)
└── tests/
    └── test_phase_analyze.py     # NEW: Phase 3.5 unit tests

qm_app/services/prompt_templates/prompt_template_files/
└── qa_defects_analyze.yaml       # NEW: Jinja2 prompt templates (centralized location)
```

### 2.2 Component Diagram

```mermaid
graph LR
    subgraph "Phase 3.5 Components"
        PA[phase_analyze.py] --> DAA[defect_analyzer_agent.py]
        DAA --> Prompt[prompt_template_files/qa_defects_analyze.yaml]
        DAA --> Model[DefectSummary]
        PA --> Config[QADefectsOrchestrationConfig]
    end
    
    subgraph "Dependencies"
        DAA --> OAI[OpenAI Agents SDK]
        DAA --> Jinja[Jinja2PromptTemplateService]
        PA --> Logger[app_logger]
    end
```

---

## 3. Data Models

### 3.1 Input: DefectContextItem (Existing)

```python
# From qa_defects_tool_models.py - Already implemented
class DefectContextItem(BaseModel):
    issue: JiraContentItem           # Full Jira issue with all fields
    related_prs: List[GitHubPRItem]  # Fully fetched PRs
    failed_pr_urls: List[str]        # PRs that failed to fetch
    success: bool
    error_message: Optional[str]
```

### 3.2 Output: DefectSummary (UPDATE REQUIRED)

```python
# From qa_defects_llm_models.py - REQUIRES UPDATE for new fields
class DefectSummary(BaseModel):
    # Core identification (from JiraContentItem - NOT LLM generated)
    issue_key: str          # e.g., "BCDA-7997"
    issue_link: str         # Full Jira URL
    title: str              # Issue summary (mapped from summary field)
    status: str             # Current Jira status
    priority: str           # Jira priority
    
    # === NEW METADATA FIELDS (from JiraContentItem - NOT LLM generated) ===
    assignee: str           # Assigned user
    reporter: str           # Issue reporter
    fix_versions: List[str] # Target release versions
    labels: List[str]       # Issue labels
    resolution: str         # Resolution status if resolved
    issue_type: str         # Issue type (Bug, Story, Task, etc.)
    components: List[str]   # Component assignments
    
    # LLM-generated analysis
    risk_level: Literal["HIGH", "MEDIUM", "LOW"]
    risk_reasoning: str     # Max 100 chars
    issue_summary: str      # Max 500 chars (from description + comments)
    code_change_summary: str  # Max 500 chars (from PR changes)
    areas_to_explore: List[str]   # Max 5 items
    test_suggestions: List[str]   # Max 3 items
    
    # Metadata
    pr_count: int
    has_failed_prs: bool
    category: Optional[str]  # Populated in Phase 4
```

### 3.3 Phase Result: AnalyzeResult (Existing)

```python
# From orchestration/phase_analyze.py - Already implemented
@dataclass(frozen=True)
class AnalyzeResult:
    success: bool
    summaries: tuple[DefectSummary, ...] = ()
    error: Optional[str] = None
```

---

## 4. DefectAnalyzerAgent Design

### 4.1 Agent Specification

| Attribute | Value |
|:----------|:------|
| **Name** | `DefectAnalyzerAgent` |
| **Model** | `QADefectsLLMConfig.summarize_model_default` (gpt-4o) |
| **Temperature** | `0` (deterministic) |
| **Output Type** | `DefectSummary` (structured output) |
| **Tools** | None (pure analysis, no tool calls) |
| **Instructions** | Jinja2 template from `qa_defects_analyze.yaml` |

### 4.2 Prompt Template Design

**File**: `qm_app/services/prompt_templates/prompt_template_files/qa_defects_analyze.yaml`

```yaml
prompt-templates:
  description: Defect analysis prompts for QA Defects Phase 3.5 Per-Defect Summarization
  version: 1.0

content:
  - name: defect-analyzer-system
    description: System prompt for DefectAnalyzerAgent - provides analysis guidelines and output constraints
    version: 1.0
    required_variables: []
    optional_variables:
      - focus_context
    template: |
      You are a Senior QA Analyst specializing in defect risk assessment.
      
      Your task is to analyze a defect (Jira issue + associated PRs) and produce 
      a structured summary that helps QA engineers prioritize testing.
      
      ## Analysis Guidelines
      
      ### Risk Level Assessment
      - **HIGH**: Critical functionality affected, large code changes, architectural modifications,
        security implications, missing test coverage, multiple reviewer concerns
      - **MEDIUM**: Moderate functionality impact, contained code changes, some test coverage,
        minor reviewer feedback
      - **LOW**: Minor impact, small changes, good test coverage, no significant concerns
      
      ### Focus Areas
      {% if focus_context %}
      **User Focus**: Pay special attention to: {{ focus_context }}
      {% endif %}
      
      ### Output Constraints
      - risk_reasoning: Max 100 tokens, explain WHY this risk level
      - issue_summary: Max 150 tokens, combine description + comments
      - code_change_summary: Max 150 tokens, synthesize all PR changes
      - areas_to_explore: Max 5 specific testable areas with concise description
      - test_suggestions: Max 3 concrete test scenarios with concise description
      
      ## Input Format
      You will receive a MINIMAL JSON object with ONLY the fields needed for analysis:
      - `issue`: Minimal issue details (issue_key, summary, description, comments)
      - `prs`: Minimal PR details (title, changed_files_details)
      - `failed_prs`: URLs of PRs that could not be fetched

  - name: defect-analyzer-user
    description: User prompt template for DefectAnalyzerAgent - provides the defect context for analysis
    version: 1.0
    required_variables:
      - context_json
    optional_variables: []
    template: |
      Analyze this defect and produce a DefectSummary:
      
      ```json
      {{ context_json }}
      ```
```

### 4.3 Agent Factory Function

**File**: `sub_agents/defect_analyzer_agent.py`

```python
"""
Defect Analyzer Agent

Analyzes a single DefectContextItem and produces a DefectSummary.
Uses OpenAI Agents SDK with structured output.

Design Reference: docs/7_TDD_PHASE_35_ANALYZE.md
"""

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
)
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
    ensure_openai_client_initialized,
)


# Updated: Prompt file is in centralized prompt_template_files directory
PROMPT_FILE = "qa_defects_analyze.yaml"  # Located in prompt_template_files/
SYSTEM_TEMPLATE = "defect-analyzer-system"


def create_defect_analyzer_agent(focus_context: str | None = None) -> Agent:
    """
    Factory function to create a DefectAnalyzerAgent.
    
    The agent:
    - Uses QADefectsLLMConfig.summarize_model_default for LLM
    - Loads system prompt from Jinja2 template (with optional focus_context)
    - Outputs structured DefectSummary
    - Has no tools (pure analysis)
    
    Args:
        focus_context: Optional user focus areas (e.g., "performance", "mobile")
    
    Returns:
        Agent configured for defect analysis with DefectSummary output type.
    """
    # Ensure OpenAI client is initialized
    ensure_openai_client_initialized()
    
    # Load configuration
    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)
    
    # Render system instructions with focus_context
    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=SYSTEM_TEMPLATE,
        context={"focus_context": focus_context},
    )
    
    return Agent(
        name="DefectAnalyzerAgent",
        instructions=system_instructions,
        model=llm_config.summarize_model_default,
        output_type=DefectSummary,
        model_settings=ModelSettings(temperature=0),
    )
```

---

## 5. Implementation Design

### 5.1 Context Formatting (Pure Function)

> **DESIGN DECISION**: The LLM only receives MINIMAL fields needed for analysis.
> Metadata fields (status, priority, assignee, reporter, etc.) are NOT sent to LLM.
> They are copied directly from the context item in `analyze_single_defect`.
>
> **CONFIGURABLE LIMITS**: Truncation limits are loaded from `QADefectsOrchestrationConfig`
> for easier tuning without code changes (per review recommendations).

```python
def format_context_for_llm(
    context_item: DefectContextItem,
    orch_config: QADefectsOrchestrationConfig,
) -> str:
    """
    Format DefectContextItem as MINIMAL JSON string for LLM consumption.
    
    Pure function that extracts ONLY the fields needed for LLM analysis:
    - From issue: issue_key, summary, description, comments
    - From PRs: title, changed_files_details
    
    EXCLUDED from LLM input (copied directly to DefectSummary):
    - status, priority, assignee, reporter, fix_versions, labels,
      resolution, issue_type, components
    
    Args:
        context_item: Unified Jira + PR context
        orch_config: Orchestration config with truncation limits
        
    Returns:
        Minimal JSON string suitable for LLM input
    """
    # Truncation limits from configuration (avoiding magic numbers)
    max_description_chars = orch_config.analyze_max_description_chars
    max_comments = orch_config.analyze_max_comments
    max_pr_files = orch_config.analyze_max_pr_files
    
    issue = context_item.issue
    
    # Build MINIMAL issue dict - only fields needed for LLM analysis
    issue_dict = {
        "issue_key": issue.issue_key,
        "summary": issue.summary,
        "description": issue.description[:max_description_chars] if issue.description else "",
        "comments": issue.comments[:max_comments],  # Limit to N most recent
    }
    
    # Build MINIMAL PR list - only title and file changes
    prs_list = [
        {
            "title": pr.title,
            "changed_files_details": pr.changed_files_details[:max_pr_files],  # Limit file details
        }
        for pr in context_item.related_prs
    ]
    
    context_dict = {
        "issue": issue_dict,
        "prs": prs_list,
    }
    
    return json.dumps(context_dict, indent=2)
```

### 5.2 Single Defect Analysis

```python
async def analyze_single_defect(
    context_item: DefectContextItem,
    focus_context: str | None,
    orch_config: QADefectsOrchestrationConfig,
) -> DefectSummary:
    """
    Analyze a single defect context item using DefectAnalyzerAgent.
    
    This function:
    1. Formats the context for LLM consumption (with configurable limits)
    2. Creates DefectAnalyzerAgent with focus_context
    3. Runs agent via Runner.run()
    4. Enriches output with metadata from context_item
    
    Args:
        context_item: Unified Jira + PR context
        focus_context: User's focus areas (e.g., "performance", "mobile")
        orch_config: Orchestration config with truncation limits
        
    Returns:
        DefectSummary with compressed analysis
        
    Raises:
        Exception: If agent run fails
    """
    from agents import Runner
    from qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent import (
        create_defect_analyzer_agent,
    )
    
    # Format context for LLM (using configurable truncation limits)
    context_json = format_context_for_llm(context_item, orch_config)
    
    # Create agent with focus context
    agent = create_defect_analyzer_agent(focus_context=focus_context)
    
    # Render user message
    user_message = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name="defect-analyzer-user",
        context={"context_json": context_json},
    )
    
    # Run agent
    result = await Runner.run(agent, user_message)
    summary: DefectSummary = result.final_output
    
    # Extract Jira issue for metadata copy
    issue = context_item.issue
    
    # Build DefectSummary: metadata from context, analysis from LLM
    return DefectSummary(
        # === Metadata copied from JiraContentItem (NOT LLM generated) ===
        issue_key=issue.issue_key,
        issue_link=issue.issue_link,
        title=issue.summary,
        status=issue.status,
        priority=issue.priority,
        assignee=issue.assignee,
        reporter=issue.reporter,
        fix_versions=issue.fix_versions,
        labels=issue.labels,
        resolution=issue.resolution,
        issue_type=issue.issue_type,
        components=issue.components,
        # === LLM-generated analysis ===
        risk_level=summary.risk_level,
        risk_reasoning=summary.risk_reasoning,
        issue_summary=summary.issue_summary,
        code_change_summary=summary.code_change_summary,
        areas_to_explore=summary.areas_to_explore,
        test_suggestions=summary.test_suggestions,
        # === Computed metadata ===
        pr_count=len(context_item.related_prs),
        has_failed_prs=context_item.has_failed_prs,
        category=None,  # Populated in Phase 4
    )
```

### 5.3 Parallel Analysis with Timeout

```python
async def analyze_defects_parallel(
    context_items: List[DefectContextItem],
    focus_context: str | None,
    orch_config: QADefectsOrchestrationConfig,
) -> List[DefectSummary]:
    """
    Analyze multiple defects in parallel with bounded concurrency and timeout.
    
    Uses asyncio.Semaphore to limit concurrent LLM calls.
    Implements partial failure tolerance - continues if some analyses fail.
    
    Args:
        context_items: List of defect contexts to analyze
        focus_context: User's focus areas
        orch_config: Orchestration config with concurrency/timeout/truncation limits
        
    Returns:
        List of DefectSummary objects (may be fewer than input if some failed)
    """
    semaphore = asyncio.Semaphore(orch_config.analyze_max_concurrency)
    
    async def analyze_with_semaphore_and_timeout(
        item: DefectContextItem,
    ) -> DefectSummary:
        async with semaphore:
            return await asyncio.wait_for(
                analyze_single_defect(item, focus_context, orch_config),
                timeout=orch_config.analyze_timeout_seconds,
            )
    
    tasks = [analyze_with_semaphore_and_timeout(item) for item in context_items]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Separate successes from failures
    successes: List[DefectSummary] = []
    failures: List[Exception] = []
    
    for result in results:
        if isinstance(result, DefectSummary):
            successes.append(result)
        elif isinstance(result, Exception):
            failures.append(result)
    
    if failures:
        logger.warning(
            f"Phase 3.5: {len(failures)} of {len(results)} defect analyses failed. "
            f"Error types: {[type(e).__name__ for e in failures[:3]]}"
        )
    
    return successes
```

### 5.4 Phase Entry Point

```python
async def analyze_defects_phase(
    context_result: BatchDefectContextResult,
    focus_context: str | None,
) -> AnalyzeResult:
    """
    Phase 3.5: Analyze each defect context item in parallel.
    
    This phase:
    1. Extracts successful DefectContextItems from batch result
    2. Loads orchestration config for concurrency/timeout/truncation limits
    3. Runs analyze_single_defect in parallel (bounded concurrency)
    4. Returns list of DefectSummary objects
    
    Partial Failure Policy:
    - If some defects fail, continue with successful ones
    - If ALL defects fail, return error
    
    Args:
        context_result: Unified context from Phase 3
        focus_context: User's focus areas for analysis
        
    Returns:
        AnalyzeResult with list of DefectSummary
    """
    # Get successful items only
    successful_items = context_result.successful_items
    
    if not successful_items:
        return AnalyzeResult(
            success=False,
            error="No successful defect contexts to analyze",
        )
    
    # Get configuration (includes concurrency, timeout, and truncation limits)
    orch_config = _get_orchestration_config()
    
    logger.info(
        f"Phase 3.5: Analyzing {len(successful_items)} defects "
        f"(max_concurrency={orch_config.analyze_max_concurrency}, "
        f"max_desc_chars={orch_config.analyze_max_description_chars})"
    )
    
    try:
        summaries = await analyze_defects_parallel(
            context_items=successful_items,
            focus_context=focus_context,
            orch_config=orch_config,
        )
        
        if not summaries:
            return AnalyzeResult(
                success=False,
                error="All defect analyses failed",
            )
        
        logger.info(
            f"Phase 3.5: Successfully analyzed {len(summaries)} of "
            f"{len(successful_items)} defects"
        )
        
        return AnalyzeResult(
            success=True,
            summaries=tuple(summaries),
        )
        
    except Exception as e:
        logger.error(f"Phase 3.5 failed: {str(e)}")
        return AnalyzeResult(
            success=False,
            error=f"Defect analysis failed: {str(e)}",
        )
```

---

## 6. Test Strategy

### 6.1 Test File Structure

```
tests/
├── test_phase_analyze.py                    # NEW: Phase 3.5 unit tests
└── fixtures/
    └── defect_context_fixtures.py           # NEW: Shared test fixtures
```

### 6.2 Test Cases

#### Happy Path Tests

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_format_context_for_llm_happy_path` | Format context with issue + 2 PRs | Valid JSON string with all fields |
| `test_format_context_for_llm_truncates_long_fields` | Format context with very long description | Description truncated to `orch_config.analyze_max_description_chars` |
| `test_format_context_for_llm_uses_config_limits` | Format context with custom config limits | Respects `analyze_max_comments` and `analyze_max_pr_files` from config |
| `test_analyze_single_defect_happy_path` | Analyze single defect with PRs | Returns valid DefectSummary |
| `test_analyze_single_defect_with_focus_context` | Analyze with "performance" focus | Focus context in agent instructions |
| `test_analyze_single_defect_no_prs` | Analyze defect with no linked PRs | Returns summary with pr_count=0 |
| `test_analyze_single_defect_metadata_preserved` | Verify metadata from context | issue_key, issue_link match input |
| `test_analyze_parallel_success` | Analyze 5 defects in parallel | Returns 5 summaries |
| `test_analyze_parallel_respects_concurrency` | Analyze 15 defects with max_concurrency=3 | No more than 3 concurrent calls |
| `test_analyze_defects_phase_success` | Full phase with valid BatchDefectContextResult | AnalyzeResult with success=True |
| `test_analyze_defects_phase_logs_progress` | Verify logging output | INFO logs for start and completion with config values |

#### Negative Path Tests

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_analyze_single_defect_agent_failure` | LLM returns error | Exception raised |
| `test_analyze_single_defect_timeout` | LLM takes > timeout_seconds | TimeoutError raised |
| `test_analyze_parallel_partial_failure` | 3 of 5 defects fail | Returns 2 successful summaries, logs warning |
| `test_analyze_parallel_all_fail` | All 5 defects fail | Returns empty list |
| `test_analyze_defects_phase_empty_context` | BatchDefectContextResult with no successful items | AnalyzeResult with success=False |
| `test_analyze_defects_phase_all_analyses_fail` | All parallel analyses fail | AnalyzeResult with error message |

#### Edge Cases

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_format_context_for_llm_empty_comments` | Issue with no comments | Empty comments array in JSON |
| `test_format_context_for_llm_empty_prs` | Issue with no PRs | Empty prs array in JSON |
| `test_format_context_for_llm_custom_truncation` | Custom config with smaller limits | Respects custom `analyze_max_description_chars=500` |
| `test_analyze_parallel_single_item` | Single item (no parallelism) | Returns 1 summary |
| `test_analyze_parallel_empty_list` | Empty context_items list | Returns empty list |
| `test_analyze_defects_phase_single_successful` | One success, rest failed | AnalyzeResult with 1 summary |
| `test_analyze_defects_phase_with_failed_prs` | Context with failed_pr_urls | has_failed_prs=True in summary |

### 6.3 Test Fixtures

```python
# tests/fixtures/defect_context_fixtures.py

import pytest
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    DefectContextItem,
    JiraContentItem,
    GitHubPRItem,
    BatchDefectContextResult,
)


@pytest.fixture
def sample_jira_content_item() -> JiraContentItem:
    """Create a sample JiraContentItem for testing."""
    return JiraContentItem(
        issue_key="BCDA-7997",
        summary="Fix critical performance issue in API",
        description="The API is experiencing slow response times under load.",
        status="In Progress",
        priority="High",
        issue_link="https://jira.example.com/browse/BCDA-7997",
        comments=["This is blocking release", "Need to check database queries"],
        pr_urls=["https://github.com/org/repo/pull/123"],
        success=True,
        assignee="john.doe",
        reporter="jane.smith",
        issue_type="Bug",
        components=["API", "Database"],
        labels=["performance", "critical"],
    )


@pytest.fixture
def sample_github_pr_item() -> GitHubPRItem:
    """Create a sample GitHubPRItem for testing."""
    return GitHubPRItem(
        pr_url="https://github.com/org/repo/pull/123",
        title="Fix slow database queries",
        body="This PR optimizes the database queries that were causing slowdowns.",
        state="open",
        additions=150,
        deletions=30,
        changed_files=5,
        changed_files_details=[
            "- src/db/queries.py (modified): +100/-20",
            "- src/api/handlers.py (modified): +50/-10",
        ],
        commits_summary=[
            "Commit abc123: Optimize query execution",
            "Commit def456: Add database indexes",
        ],
        success=True,
    )


@pytest.fixture
def sample_defect_context_item(
    sample_jira_content_item,
    sample_github_pr_item,
) -> DefectContextItem:
    """Create a sample DefectContextItem for testing."""
    return DefectContextItem(
        issue=sample_jira_content_item,
        related_prs=[sample_github_pr_item],
        failed_pr_urls=[],
        success=True,
    )


@pytest.fixture
def sample_defect_context_item_no_prs(
    sample_jira_content_item,
) -> DefectContextItem:
    """Create a DefectContextItem with no PRs."""
    return DefectContextItem(
        issue=sample_jira_content_item,
        related_prs=[],
        failed_pr_urls=[],
        success=True,
    )


@pytest.fixture
def sample_defect_context_item_with_failed_prs(
    sample_jira_content_item,
    sample_github_pr_item,
) -> DefectContextItem:
    """Create a DefectContextItem with some failed PRs."""
    return DefectContextItem(
        issue=sample_jira_content_item,
        related_prs=[sample_github_pr_item],
        failed_pr_urls=["https://github.com/org/repo/pull/456"],
        success=True,
    )


@pytest.fixture
def sample_batch_defect_context_result(
    sample_defect_context_item,
) -> BatchDefectContextResult:
    """Create a sample BatchDefectContextResult for testing."""
    return BatchDefectContextResult(
        items=[sample_defect_context_item],
        total_requested=1,
        successful_count=1,
        failed_count=0,
        total_unique_prs_fetched=1,
        success=True,
    )


@pytest.fixture
def mock_defect_summary():
    """Create a mock DefectSummary for testing."""
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
        DefectSummary,
    )
    return DefectSummary(
        issue_key="BCDA-7997",
        issue_link="https://jira.example.com/browse/BCDA-7997",
        title="Fix critical performance issue in API",
        status="In Progress",
        priority="High",
        risk_level="HIGH",
        risk_reasoning="Critical performance issue with large code changes",
        issue_summary="API experiencing slow response times under load",
        code_change_summary="Optimized database queries, added indexes",
        areas_to_explore=["Load testing", "Database monitoring"],
        test_suggestions=["Test under 1000 concurrent users"],
        pr_count=1,
        has_failed_prs=False,
    )


@pytest.fixture
def default_orch_config():
    """Create QADefectsOrchestrationConfig with default values for testing."""
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
        QADefectsOrchestrationConfig,
    )
    return QADefectsOrchestrationConfig(
        categorize_threshold=20,
        schema_sample_threshold=200,
        classification_batch_size=100,
        analyze_max_concurrency=10,
        analyze_timeout_seconds=30,
        synthesis_chunk_size=10,
        synthesis_max_chunks=20,
        # Phase 3.5: LLM Input Truncation Limits
        analyze_max_description_chars=2000,
        analyze_max_comments=10,
        analyze_max_pr_files=20,
    )


@pytest.fixture
def custom_orch_config():
    """Create QADefectsOrchestrationConfig with custom values for testing truncation."""
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
        QADefectsOrchestrationConfig,
    )
    return QADefectsOrchestrationConfig(
        categorize_threshold=20,
        schema_sample_threshold=200,
        classification_batch_size=100,
        analyze_max_concurrency=5,  # Reduced for testing
        analyze_timeout_seconds=15,  # Reduced for testing
        synthesis_chunk_size=10,
        synthesis_max_chunks=20,
        # Phase 3.5: Custom truncation limits for testing
        analyze_max_description_chars=500,  # Custom smaller limit
        analyze_max_comments=3,             # Custom smaller limit
        analyze_max_pr_files=5,             # Custom smaller limit
    )
```

### 6.4 Mock Strategy

```python
# Minimize mocks - only mock LLM agent responses
# Use real data models throughout

@pytest.fixture
def mock_agent_runner():
    """Mock Runner.run() for deterministic testing."""
    from unittest.mock import AsyncMock, MagicMock
    
    async def mock_run(agent, user_input):
        """Return deterministic DefectSummary based on input."""
        return MagicMock(
            final_output=DefectSummary(
                issue_key="TEST-001",
                issue_link="https://test.com/browse/TEST-001",
                title="Test Defect",
                status="Open",
                priority="High",
                risk_level="MEDIUM",
                risk_reasoning="Moderate risk due to code changes",
                issue_summary="Test issue summary",
                code_change_summary="Test code changes",
                areas_to_explore=["Area 1", "Area 2"],
                test_suggestions=["Test suggestion 1"],
                pr_count=1,
                has_failed_prs=False,
            )
        )
    
    return mock_run
```

### 6.5 Debug Playground Strategy

To ensure developer-friendly debugging, we will add a dedicated debug section to `debug_playground.py`.

```python
# debug_playground.py additions

async def debug_phase_3_5():
    """
    Debug Phase 3.5: Per-Defect Summarization.
    
    1. Loads a real serialized BatchDefectContextResult (or creates a mock).
    2. Runs analyze_defects_phase with a specific focus.
    3. Prints the resulting DefectSummary objects.
    """
    print("\n--- Debugging Phase 3.5: Per-Defect Summarization ---\n")
    
    # 1. Mock Data (or load from file)
    from tests.fixtures.defect_context_fixtures import sample_batch_defect_context_result
    # Note: In real usage, you might load "defect_context_dump.json" from Phase 3
    
    # Create a dummy context for the playground
    # ... (setup code) ...
    
    # 2. Execute
    print("Running analysis...")
    result = await analyze_defects_phase(
        context_result=context, 
        focus_context="Suggest tests for high traffic scenarios"
    )
    
    # 3. Inspect
    if result.success:
        for summary in result.summaries:
            print(f"\n[Summary] {summary.issue_key}: {summary.risk_level}")
            print(f"Reasoning: {summary.risk_reasoning}")
            print(f"explore: {summary.areas_to_explore}")
    else:
        print(f"Analysis failed: {result.error}")
```

---

## 7. Configuration

### 7.1 YAML Configuration

The Phase 3.5 configuration is in `config/qa_defects_service.yaml` under the `orchestration` section:

```yaml
qa_defects:
  # ... existing config ...
  
  orchestration:
    # Phase 3.5: Per-defect analysis
    analyze_max_concurrency: 10  # Max parallel LLM calls for analysis
    analyze_timeout_seconds: 30  # Timeout per defect analysis
    
    # Phase 3.5: LLM Input Truncation Limits
    # Controls how much context is sent to the LLM during defect analysis
    # (moved from hardcoded magic numbers per review recommendations)
    analyze_max_description_chars: 2000  # Max chars from issue description
    analyze_max_comments: 10  # Max comments to include per issue
    analyze_max_pr_files: 20  # Max changed file details per PR
```

### 7.2 Configuration Access (Already Implemented)

```python
# From qa_defects_config_models.py
@dataclass(frozen=True)
class QADefectsOrchestrationConfig:
    # ... existing fields ...
    analyze_max_concurrency: int   # Default: 10
    analyze_timeout_seconds: int   # Default: 30
    
    # Phase 3.5: LLM Input Truncation Limits (NEW)
    analyze_max_description_chars: int  # Default: 2000
    analyze_max_comments: int           # Default: 10
    analyze_max_pr_files: int           # Default: 20
```

### 7.3 Configuration Loading Pattern

```python
# In phase_analyze.py
def _get_orchestration_config() -> QADefectsOrchestrationConfig:
    """Load orchestration configuration from YAML."""
    config_service = get_config_service()
    return QADefectsOrchestrationConfig.from_config(config_service)
```

---

## 8. Error Handling

### 8.1 Error Types

| Error | Source | Handling |
|:------|:-------|:---------|
| `asyncio.TimeoutError` | Agent takes too long | Log warning, continue with successful |
| `Exception` from Runner | LLM API failure | Log warning, continue with successful |
| Empty successful_items | No valid contexts | Return error result |
| All analyses fail | Complete failure | Return error result |

### 8.2 Partial Failure Policy

```python
# Phase 3.5 implements graceful degradation
# If 90% of defects succeed, report on those
# If ALL fail, return error

results = await asyncio.gather(*tasks, return_exceptions=True)

successes = [r for r in results if isinstance(r, DefectSummary)]
failures = [r for r in results if isinstance(r, Exception)]

if not successes:
    # All failed - report error
    return AnalyzeResult(success=False, error="All analyses failed")

# Partial success - continue
logger.warning(f"{len(failures)} analyses failed")
return AnalyzeResult(success=True, summaries=tuple(successes))
```

---

## 9. Skeleton Implementation

### 9.1 Test File: test_phase_analyze.py

```python
"""
Unit Tests for QA Defects Orchestration - Phase 3.5: Per-Defect Summarization

Tests for DefectAnalyzerAgent, analyze_single_defect, and analyze_defects_phase.

Design Reference: docs/7_TDD_PHASE_35_ANALYZE.md
"""

import asyncio
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze import (
    AnalyzeResult,
    analyze_single_defect,
    analyze_defects_parallel,
    analyze_defects_phase,
    format_context_for_llm,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    DefectContextItem,
    JiraContentItem,
    GitHubPRItem,
    BatchDefectContextResult,
)


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def sample_jira_content() -> JiraContentItem:
    """Create sample JiraContentItem with all metadata fields."""
    return JiraContentItem(
        issue_key="BCDA-7997",
        summary="Fix critical performance issue",
        description="API experiencing slow response times",
        status="In Progress",
        priority="High",
        issue_link="https://jira.example.com/browse/BCDA-7997",
        comments=["Blocking release", "Check DB queries"],
        pr_urls=["https://github.com/org/repo/pull/123"],
        success=True,
        # === New metadata fields ===
        assignee="john.doe",
        reporter="jane.smith",
        fix_versions=["2024.2"],
        labels=["performance", "critical"],
        resolution="",
        issue_type="Bug",
        components=["API", "Database"],
    )


@pytest.fixture
def sample_pr() -> GitHubPRItem:
    """Create sample GitHubPRItem."""
    return GitHubPRItem(
        pr_url="https://github.com/org/repo/pull/123",
        title="Fix slow queries",
        body="Optimizes database queries",
        state="open",
        additions=150,
        deletions=30,
        changed_files=5,
        success=True,
    )


@pytest.fixture
def sample_context_item(sample_jira_content, sample_pr) -> DefectContextItem:
    """Create sample DefectContextItem."""
    return DefectContextItem(
        issue=sample_jira_content,
        related_prs=[sample_pr],
        failed_pr_urls=[],
        success=True,
    )


@pytest.fixture
def sample_batch_result(sample_context_item) -> BatchDefectContextResult:
    """Create sample BatchDefectContextResult."""
    return BatchDefectContextResult(
        items=[sample_context_item],
        total_requested=1,
        successful_count=1,
        failed_count=0,
        success=True,
    )


@pytest.fixture
def mock_defect_summary() -> DefectSummary:
    """Create mock DefectSummary for agent response (with all metadata fields)."""
    return DefectSummary(
        issue_key="BCDA-7997",
        issue_link="https://jira.example.com/browse/BCDA-7997",
        title="Fix critical performance issue",
        status="In Progress",
        priority="High",
        # === New metadata fields ===
        assignee="john.doe",
        reporter="jane.smith",
        fix_versions=["2024.2"],
        labels=["performance", "critical"],
        resolution="",
        issue_type="Bug",
        components=["API", "Database"],
        # === LLM-generated analysis ===
        risk_level="HIGH",
        risk_reasoning="Critical issue with large changes",
        issue_summary="API slow response under load",
        code_change_summary="Optimized queries, added indexes",
        areas_to_explore=["Load testing"],
        test_suggestions=["Test concurrent users"],
        pr_count=1,
        has_failed_prs=False,
    )


# =============================================================================
# Tests: format_context_for_llm (Pure Function)
# =============================================================================


class TestFormatContextForLlm:
    """Tests for format_context_for_llm pure function."""

    def test_happy_path(self, sample_context_item):
        """Test formatting context with MINIMAL fields for LLM."""
        result = format_context_for_llm(sample_context_item)
        
        assert isinstance(result, str)
        data = json.loads(result)
        
        # Verify minimal issue fields
        assert data["issue"]["issue_key"] == "BCDA-7997"
        assert data["issue"]["summary"] == "Fix critical performance issue"
        assert "description" in data["issue"]
        assert "comments" in data["issue"]
        
        # Verify metadata fields are EXCLUDED from LLM input
        assert "status" not in data["issue"]
        assert "priority" not in data["issue"]
        assert "assignee" not in data["issue"]
        assert "reporter" not in data["issue"]
        assert "fix_versions" not in data["issue"]
        assert "labels" not in data["issue"]
        assert "resolution" not in data["issue"]
        assert "issue_type" not in data["issue"]
        assert "components" not in data["issue"]
        
        # Verify minimal PR fields
        assert len(data["prs"]) == 1
        assert "title" in data["prs"][0]
        assert "changed_files_details" in data["prs"][0]
        
        # Verify PR metadata is EXCLUDED
        assert "url" not in data["prs"][0]
        assert "body" not in data["prs"][0]
        assert "state" not in data["prs"][0]
        assert "additions" not in data["prs"][0]
        assert "deletions" not in data["prs"][0]
        assert "commits_summary" not in data["prs"][0]
        
        # Verify failed_prs is EXCLUDED from minimal format
        assert "failed_prs" not in data

    def test_truncates_long_description(self, sample_jira_content, sample_pr):
        """Test that long description is truncated."""
        sample_jira_content_dict = sample_jira_content.model_dump()
        sample_jira_content_dict["description"] = "x" * 5000
        jira_item = JiraContentItem(**sample_jira_content_dict)
        
        context = DefectContextItem(
            issue=jira_item,
            related_prs=[sample_pr],
            success=True,
        )
        
        result = format_context_for_llm(context)
        data = json.loads(result)
        
        assert len(data["issue"]["description"]) == 2000

    def test_empty_prs(self, sample_jira_content):
        """Test context with no PRs."""
        context = DefectContextItem(
            issue=sample_jira_content,
            related_prs=[],
            success=True,
        )
        
        result = format_context_for_llm(context)
        data = json.loads(result)
        
        assert data["prs"] == []

    def test_failed_prs_not_in_llm_input(self, sample_jira_content, sample_pr):
        """Test that failed PR URLs are NOT included in LLM input (but tracked in context)."""
        context = DefectContextItem(
            issue=sample_jira_content,
            related_prs=[sample_pr],
            failed_pr_urls=["https://github.com/org/repo/pull/456"],
            success=True,
        )
        
        result = format_context_for_llm(context)
        data = json.loads(result)
        
        # failed_prs is tracked in context but NOT sent to LLM
        assert "failed_prs" not in data
        # The context still has the info for has_failed_prs computation
        assert context.has_failed_prs is True


# =============================================================================
# Tests: analyze_single_defect
# =============================================================================


class TestAnalyzeSingleDefect:
    """Tests for analyze_single_defect function."""

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_happy_path(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item,
        mock_defect_summary,
    ):
        """Test analyzing single defect returns DefectSummary."""
        # Arrange
        mock_agent = MagicMock()
        mock_create_agent.return_value = mock_agent
        mock_runner.run = AsyncMock(return_value=MagicMock(final_output=mock_defect_summary))
        
        # Act
        result = await analyze_single_defect(sample_context_item, focus_context=None)
        
        # Assert
        assert isinstance(result, DefectSummary)
        assert result.issue_key == "BCDA-7997"
        assert result.risk_level == "HIGH"

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_with_focus_context(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item,
        mock_defect_summary,
    ):
        """Test that focus_context is passed to agent factory."""
        mock_agent = MagicMock()
        mock_create_agent.return_value = mock_agent
        mock_runner.run = AsyncMock(return_value=MagicMock(final_output=mock_defect_summary))
        
        await analyze_single_defect(sample_context_item, focus_context="performance")
        
        mock_create_agent.assert_called_once_with(focus_context="performance")

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_preserves_metadata(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item,
        mock_defect_summary,
    ):
        """Test that metadata from context is preserved in result."""
        mock_runner.run = AsyncMock(return_value=MagicMock(final_output=mock_defect_summary))
        
        result = await analyze_single_defect(sample_context_item, focus_context=None)
        
        # Metadata should match input context, not LLM output
        assert result.issue_key == sample_context_item.issue.issue_key
        assert result.issue_link == sample_context_item.issue.issue_link
        assert result.pr_count == len(sample_context_item.related_prs)

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_agent_failure(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item,
    ):
        """Test that agent failures are propagated."""
        mock_runner.run = AsyncMock(side_effect=Exception("LLM API error"))
        
        with pytest.raises(Exception, match="LLM API error"):
            await analyze_single_defect(sample_context_item, focus_context=None)


# =============================================================================
# Tests: analyze_defects_parallel
# =============================================================================


class TestAnalyzeDefectsParallel:
    """Tests for analyze_defects_parallel function."""

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_success(self, mock_analyze, sample_context_item, mock_defect_summary):
        """Test parallel analysis of multiple defects."""
        mock_analyze.return_value = mock_defect_summary
        items = [sample_context_item, sample_context_item, sample_context_item]
        
        results = await analyze_defects_parallel(items, focus_context=None)
        
        assert len(results) == 3
        assert mock_analyze.call_count == 3

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_partial_failure(self, mock_analyze, sample_context_item, mock_defect_summary):
        """Test that partial failures return successful results."""
        # First call succeeds, second fails, third succeeds
        mock_analyze.side_effect = [
            mock_defect_summary,
            Exception("Failed"),
            mock_defect_summary,
        ]
        items = [sample_context_item] * 3
        
        results = await analyze_defects_parallel(items, focus_context=None)
        
        assert len(results) == 2  # Only successful ones

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_all_fail(self, mock_analyze, sample_context_item):
        """Test that complete failure returns empty list."""
        mock_analyze.side_effect = Exception("All failed")
        items = [sample_context_item] * 3
        
        results = await analyze_defects_parallel(items, focus_context=None)
        
        assert len(results) == 0

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_empty_list(self, mock_analyze):
        """Test empty input returns empty output."""
        results = await analyze_defects_parallel([], focus_context=None)
        
        assert results == []
        mock_analyze.assert_not_called()

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_respects_concurrency(self, mock_analyze, sample_context_item, mock_defect_summary):
        """Test that concurrency limit is respected."""
        # Track concurrent executions
        concurrent_count = 0
        max_concurrent = 0
        
        async def tracked_analyze(*args, **kwargs):
            nonlocal concurrent_count, max_concurrent
            concurrent_count += 1
            max_concurrent = max(max_concurrent, concurrent_count)
            await asyncio.sleep(0.01)  # Simulate work
            concurrent_count -= 1
            return mock_defect_summary
        
        mock_analyze.side_effect = tracked_analyze
        items = [sample_context_item] * 10
        
        await analyze_defects_parallel(items, focus_context=None, max_concurrency=3)
        
        assert max_concurrent <= 3


# =============================================================================
# Tests: analyze_defects_phase
# =============================================================================


class TestAnalyzeDefectsPhase:
    """Tests for analyze_defects_phase function."""

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_defects_parallel")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze._get_orchestration_config")
    async def test_success(
        self,
        mock_config,
        mock_parallel,
        sample_batch_result,
        mock_defect_summary,
    ):
        """Test successful phase execution."""
        mock_config.return_value = MagicMock(
            analyze_max_concurrency=10,
            analyze_timeout_seconds=30,
        )
        mock_parallel.return_value = [mock_defect_summary]
        
        result = await analyze_defects_phase(sample_batch_result, focus_context=None)
        
        assert result.success is True
        assert len(result.summaries) == 1
        assert result.error is None

    @pytest.mark.asyncio
    async def test_empty_context(self):
        """Test phase with no successful items."""
        empty_result = BatchDefectContextResult(
            items=[],
            total_requested=0,
            successful_count=0,
            failed_count=0,
            success=True,
        )
        
        result = await analyze_defects_phase(empty_result, focus_context=None)
        
        assert result.success is False
        assert "No successful defect contexts" in result.error

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_defects_parallel")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze._get_orchestration_config")
    async def test_all_analyses_fail(
        self,
        mock_config,
        mock_parallel,
        sample_batch_result,
    ):
        """Test phase when all analyses fail."""
        mock_config.return_value = MagicMock(
            analyze_max_concurrency=10,
            analyze_timeout_seconds=30,
        )
        mock_parallel.return_value = []  # All failed
        
        result = await analyze_defects_phase(sample_batch_result, focus_context=None)
        
        assert result.success is False
        assert "All defect analyses failed" in result.error

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_defects_parallel")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze._get_orchestration_config")
    async def test_passes_focus_context(
        self,
        mock_config,
        mock_parallel,
        sample_batch_result,
        mock_defect_summary,
    ):
        """Test that focus_context is passed to parallel analysis."""
        mock_config.return_value = MagicMock(
            analyze_max_concurrency=10,
            analyze_timeout_seconds=30,
        )
        mock_parallel.return_value = [mock_defect_summary]
        
        await analyze_defects_phase(sample_batch_result, focus_context="mobile testing")
        
        mock_parallel.assert_called_once()
        call_kwargs = mock_parallel.call_args[1]
        assert call_kwargs["focus_context"] == "mobile testing"
```

### 9.2 Agent Stub: defect_analyzer_agent.py

```python
"""
Defect Analyzer Agent - STUB IMPLEMENTATION

Analyzes a single DefectContextItem and produces a DefectSummary.
Uses OpenAI Agents SDK with structured output.

Design Reference: docs/7_TDD_PHASE_35_ANALYZE.md

STATUS: 🔲 STUB - Tests written, implementation pending approval
"""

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
)
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
    ensure_openai_client_initialized,
)


# Updated: Prompt file is in centralized prompt_template_files directory
PROMPT_FILE = "qa_defects_analyze.yaml"  # Located in prompt_template_files/
SYSTEM_TEMPLATE = "defect-analyzer-system"


def create_defect_analyzer_agent(focus_context: str | None = None) -> Agent:
    """
    Factory function to create a DefectAnalyzerAgent.
    
    TODO: Implement after design approval
    
    Args:
        focus_context: Optional user focus areas
    
    Returns:
        Agent configured for defect analysis
    """
    raise NotImplementedError("DefectAnalyzerAgent not yet implemented")


__all__ = [
    "create_defect_analyzer_agent",
    "PROMPT_FILE",
    "SYSTEM_TEMPLATE",
]
```

---

## 10. Implementation Checklist

### Pre-Implementation

- [x] Review and approve this TDD design document
- [x] Confirm `DefectSummary` model meets requirements (UPDATED v1.1)
- [x] Confirm `QADefectsOrchestrationConfig` has required fields

### Implementation Order

1. [x] **Create prompt template**: `qm_app/services/prompt_templates/prompt_template_files/qa_defects_analyze.yaml`
2. [x] **Update `DefectSummary` model**: Add new metadata fields (already present in `qa_defects_llm_models.py`)
3. [x] **Create agent factory**: `sub_agents/defect_analyzer_agent.py`
4. [x] **Implement `format_context_for_llm`**: Pure function (minimal LLM input)
5. [x] **Implement `analyze_single_defect`**: Agent integration with metadata copy
6. [x] **Update `analyze_defects_parallel`**: Add timeout support
7. [x] **Update `analyze_defects_phase`**: Full implementation
8. [x] **Create test file**: `tests/test_phase_analyze.py` (31 tests passing)
9. [x] **Run tests**: All 189 tests pass

### Post-Implementation

- [x] Orchestrator already wired to use `analyze_defects_phase`
- [ ] Manual testing with real Jira/GitHub data (use `debug_playground.py`)
- [ ] Performance testing with 10+ defects

---

## Changelog

| Date | Version | Changes |
|:-----|:--------|:--------|
| 2026-01-19 | 1.0 | Initial TDD design for Phase 3.5 |
| 2026-01-19 | 1.1 | **LLM Input Optimization**: Reduced LLM input to minimal fields (issue_key, summary, description, comments, pr title, changed_files_details). **DefectSummary Enhancement**: Added Jira metadata fields (assignee, reporter, fix_versions, labels, resolution, issue_type, components) copied from context. **Prompt Relocation**: Moved prompt template to centralized `prompt_template_files/` directory. |
| 2026-01-19 | 1.2 | **IMPLEMENTED**: Created `qa_defects_analyze.yaml` prompt template, `defect_analyzer_agent.py` factory, full `phase_analyze.py` implementation with `format_context_for_llm`, `analyze_single_defect`, `analyze_defects_parallel` (with timeout), and `analyze_defects_phase`. Added 31 comprehensive unit tests in `test_phase_analyze.py`. Updated `debug_playground.py` with Phase 3.5 tests. |