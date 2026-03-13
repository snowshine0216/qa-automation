# QA Defects Service - Agents Design

## Overview

This document defines the Agent classes.

- **Orchestrator**: A complex state-machine / ReAct loop agent.
- **Worker Agents**: Single-turn, stateless agents used via Tools.

**OpenAI Client Initialization**: All agent factory functions use lazy initialization with singleton pattern. The `ensure_openai_client_initialized()` function is called at the beginning of each factory function to configure the OpenAI client on first use. See `OPENAI_CLIENT_CONFIGURATION.md` for implementation details.

**File Location**: `qm_app/services/qa_service/qa_defects_service/agents/`

## 1. QADefectsOrchestratorAgent

The main controller. It does not perform analysis itself—it hires tools to do it.

### 1.1 Responsibilities

- **Interaction Management**: Asks clarifying questions (Scope, Ambiguity).
- **Flow Control**:
  - `Identify Intent` -> `Fetch Data` -> `Analyze` -> `Report`.
- **Scaling Strategy**: Decides whether to `Map-Reduce` directly or `Categorize -> Map-Reduce`.

### 1.2 State Schema

```python
class OrchestratorState(TypedDict):
    user_input: str
    chat_history: List[Message]

    # Intent State
    intent: Optional[UserIntent]

    # Data State
    scope_confirmed: bool
    target_issue_keys: List[str]
    fetched_defects: List[Dict]
    fetched_prs: Dict[str, Dict]

    # Analysis State
    analysis_results: List[DefectRisk]
    final_report: Optional[FeatureReport]
```

### 1.3 Execution Flow (Pseudo-code)

```python
async def run(self, user_input):
    # 1. Classify Intent
    intent = await classify_user_intent_tool(user_input)

    if intent.type == 'REJECT':
        return intent.reject_reason

    # 2. Scope Confirmation Loop
    if intent.needs_confirmation:
        # Return to user to ask question
        return intent.clarification_question

    # 3. Data Fetching (Scenario Logic)
    if intent.scenario == 'SCENARIO_1':
        root_key = extract_key(intent.jira_url)
        keys = await fetch_issue_keys_by_jql_tool(f"parent={root_key}...")
    elif intent.scenario == 'SCENARIO_2':
        keys = [intent.issue_key]

    # 4. Batch Content Fetch
    raw_data = await batch_extract_jira_content_tool(keys)
    pr_urls = collect_pr_urls(raw_data)
    pr_data = await fetch_multiple_prs_tool(pr_urls)

    # 5. Analysis Strategy
    if len(raw_data) > CATEGORIZE_THRESHOLD:
        # Large List Strategy
        plan = await upfront_categorize_tool(raw_data)
        risks = []
        for bucket in plan.buckets:
            batch = filter_data(raw_data, bucket.keys)
            risks += await batch_analyze_defects_tool(batch, pr_data, intent.focus_context)
    else:
        # Direct Strategy
        risks = await batch_analyze_defects_tool(raw_data, pr_data, intent.focus_context)

    # 6. Synthesis
    report = await synthesize_report_tool(risks, intent.focus_context)

    # 7. Reporting
    return await reporter_agent.render(report)
```

## 2. Worker Agents (Single Turn)

These agents are instantiated ephemerally by the tools defined in `DESIGN_TOOLS.md`.

### 2.1 `IssuePRSummarizerAgent`

- **Role**: Quality Engineer Analyst.
- **Input**: `Jira Issue JSON` + `PR List JSON` + `Focus Context`
- **Output**: `DefectRisk` (JSON)
- **Model**: Balanced Model (e.g., GPT-4o, Sonnet).
- **Key Behavior**:
  - Must look for discrepancies between Jira description and PR changes.
  - Must highlight "Hidden Risks" (e.g., database changes, no tests).

### 2.2 `UpfrontCategorizerAgent`

- **Role**: Project Manager / Triage Lead.
- **Input**: List of `(Key, Summary, Status)` pairs.
- **Output**: `IssueCategoryPlan` (JSON).
- **Model**: Fast Model (e.g., GPT-4o-mini).
- **Key Behavior**: Group by functional area (e.g., "Frontend", "Backend API", "Payments").

### 2.3 `SynthesisAgent`

- **Role**: Lead QA Architect.
- **Input**: List of `DefectRisk` objects.
- **Output**: `FeatureReport` (JSON).
- **Model**: High Reasoner Model (e.g., o1-preview or GPT-4o).
- **Key Behavior**:
  - Identifies patterns across multiple defects.
  - Determines overall "Confidence Level" for release.

### 2.4 `ReporterAgent`

- **Role**: Technical Writer.
- **Input**: `FeatureReport` (JSON).
- **Output**: Markdown String.
- **Model**: Fast Model.
- **Key Behavior**:
  - Converts JSON to readable, structured Markdown.
  - Uses tables for lists of defects.
  - Uses bold/callouts for critical risks.
  - **No hallucination**: Strictly formats the input JSON.
