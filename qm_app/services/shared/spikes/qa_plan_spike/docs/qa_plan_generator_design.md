# QA Plan Generator — Multi-Agent Design Document

**Date:** 2026-02-09
**Module:** `qm_app/services/shared/spikes/qa_agent_qa_plan.py`
**Design Reference:** [OpenAI Agents SDK — Handoffs](https://openai.github.io/openai-agents-python/handoffs/)

---

## 1. Overview

The QA Plan Generator is a multi-agent workflow that takes natural language input (containing Confluence links, GitHub PR references, and JIRA issue keys) and produces a comprehensive QA plan in markdown format.

**Input Example:**
```
Create a QA plan based on the design doc
https://confluence.example.com/display/PROJ/Feature+Design
and GitHub PR: owner/repo#123 for BCIN-7044
```

**Output:** Two markdown files:
- `qa_plan_<feature-id>_<date>.md` — Initial QA plan
- `qa_plan_enhanced_<feature-id>_<date>.md` — Reviewed & enhanced plan with changelog

---

## 2. Architecture

```
User Input (natural language)
        │
        ▼
┌──────────────────────────────────────────────┐
│  Agent 1: QA Orchestrator                     │
│  ┌─────────────────────────────────────────┐ │
│  │ Step 1: Parse input → extract refs       │ │
│  │ Step 2: RAG search (max 3 queries)       │ │
│  │         via search_related_test_points   │ │
│  │ Step 3: Parallel data gathering          │ │
│  │         via run_parallel_data_gathering  │ │
│  │         ┌──────────────────────────┐     │ │
│  │         │ Confluence Reader Agent  │     │ │
│  │         │ GitHub PR Analyzer Agent │     │ │
│  │         │ JIRA Issue Analyzer Agent│     │ │
│  │         └──────────────────────────┘     │ │
│  │ Step 4: Handoff → QA Plan Writer         │ │
│  └─────────────────────────────────────────┘ │
└──────────────────┬───────────────────────────┘
                   │ handoff(GatheredContext)
                   ▼
┌──────────────────────────────────────────────┐
│  Agent 2: QA Plan Writer                      │
│  ┌─────────────────────────────────────────┐ │
│  │ Step 1: Parse gathered context           │ │
│  │ Step 2: Draft QA plan (template-based)   │ │
│  │ Step 3: save_qa_plan_to_file             │ │
│  │ Step 4: Handoff → QA Plan Evaluator      │ │
│  └─────────────────────────────────────────┘ │
└──────────────────┬───────────────────────────┘
                   │ handoff(plan + context)
                   ▼
┌──────────────────────────────────────────────┐
│  Agent 3: QA Plan Evaluator                   │
│  ┌─────────────────────────────────────────┐ │
│  │ Step 1: Review against criteria          │ │
│  │ Step 2: Gap analysis + enhancement       │ │
│  │ Step 3: save_enhanced_plan_to_file       │ │
│  │ Step 4: Return QAPlanOutput              │ │
│  └─────────────────────────────────────────┘ │
└──────────────────────────────────────────────┘
                   │
                   ▼
        QAPlanOutput (filepaths + summary)
```

---

## 3. Agent Details

### 3.1 QA Orchestrator

| Property | Value |
|---|---|
| **Name** | QAOrchestrator |
| **Role** | Entry point — parse input, gather data |
| **Tools** | `search_related_test_points`, `run_parallel_data_gathering` |
| **MCP Servers** | None (sub-agents have MCP access) |
| **Handoffs** | → QAPlanWriter |
| **Output Type** | None (delegates to downstream) |

### 3.2 QA Plan Writer

| Property | Value |
|---|---|
| **Name** | QAPlanWriter |
| **Role** | Write comprehensive QA plan |
| **Tools** | `execute_analysis_script`, `save_qa_plan_to_file` |
| **MCP Servers** | None (works from gathered context) |
| **Handoffs** | → QAPlanEvaluator |
| **Output Type** | None (delegates to Evaluator) |

### 3.3 QA Plan Evaluator

| Property | Value |
|---|---|
| **Name** | QAPlanEvaluator |
| **Role** | Review, enhance, and finalize |
| **Tools** | `execute_analysis_script`, `save_enhanced_plan_to_file` |
| **MCP Servers** | None (uses reference docs from context) |
| **Handoffs** | None (terminal agent) |
| **Output Type** | `QAPlanOutput` |

### 3.4 Data-Gathering Sub-Agents (spawned by Orchestrator tool)

| Sub-Agent | MCP Servers | Output Type |
|---|---|---|
| ConfluenceReader | Atlassian | `DesignContext` |
| GitHubPRAnalyzer | GitHub | `PRAnalysis` |
| JiraIssueAnalyzer | Atlassian | `IssueContext` |

---

## 4. Data Models

```python
# Input parsing
QAPlanInput:
    confluence_links: list[str]
    github_prs: list[str]
    jira_issue_keys: list[str]
    raw_input: str

# Confluence reader output
DesignContext:
    title: str
    page_url: str
    requirements: list[str]
    key_decisions: list[str]
    content_summary: str

# GitHub PR analyzer output
PRAnalysis:
    pr_identifier: str
    title: str
    description_summary: str
    changed_files: list[ChangedFile]
    key_changes: list[str]
    related_issues: list[str]

# JIRA analyzer output
IssueContext:
    issue_key: str
    summary: str
    description_summary: str
    status: str
    priority: str
    linked_issues: list[str]
    mentioned_prs: list[str]
    acceptance_criteria: str

# Aggregated context
GatheredContext:
    design_contexts: list[DesignContext]
    pr_analyses: list[PRAnalysis]
    issue_contexts: list[IssueContext]
    rag_test_points: list[str]

# Final output
QAPlanOutput:
    plan_filepath: str
    enhanced_filepath: str
    summary: str
    changelog: list[str]
```

---

## 5. QA Plan Template

The plan follows the structure defined in `qa-plan-architect.md`:

1. **Summary Table** — Feature link, release, owner, design link, PR link
2. **Background** — Problem statement and solution
3. **QA Goals** — Ordered lists per category (E2E, FUN, UX, PERF, SEC, ACC, CER, UPG, INT, AUTO)
4. **QA Plan — Test Key Points** — Tables per category with columns: Priority | Related Code Change | Test Key Points | Expected Results
5. **Risk & Mitigation** — Table: Risk | Impact | Likelihood | Mitigation
6. **QA Summary** — Code changes, testing status, open defects per category

---

## 6. Evaluation Criteria

The evaluator uses criteria from `qa-plan-review.md`:

| Criteria | Standard |
|---|---|
| Structural Integrity | All required sections present |
| Technical Depth | Tests linked to specific components/functions |
| Edge Case Coverage | Race conditions, rate limits, large payloads, errors |
| Risk Authenticity | Mitigations mapped to code changes |
| Requirement Traceability | Test points traceable to requirements |

---

## 7. Dependencies

- **OpenAI Agents SDK** (`agents`): Agent, Runner, function_tool, handoff
- **MCP Servers**: GitHub MCP (`github-mcp-server`), Atlassian MCP (`mcp-atlassian`)
- **RAG Search**: `search_rca_context` from `qm_app.services.qa_service.qa_assistant_agent.context.rca_search`
- **Model Factory**: `SimpleModelFactory` for LiteLLM model creation
- **Pydantic**: Data validation and structured outputs

---

## 8. TODO / Future Enhancements

- [ ] Add RAG search for existing QA plans (requires QA Plans collection in Weaviate)
- [ ] Support Confluence page ID parsing (not just URLs)
- [ ] Add cost tracking via `ActivitySummaryCostMetrics`
- [ ] Add Langfuse tracing spans per agent
- [ ] Support incremental plan updates (append to existing plan)
- [ ] Add support for multiple output formats (Confluence page, PDF)
