## QA Defects & Feature Risk Analysis System — Architecture Overview

### 1. Purpose

This document describes the high-level architecture for an AI-powered QA Defects analysis workflow. The system helps QA teams and Product Owners understand:

- **Feature health** (via linked defects under a feature/root Jira issue)
- **Single defect status & risk** (one Jira issue)
- **Status/risk of a JQL-filtered set of issues**

**Entry Point**: `qm_app/services/qa_service/qa_defects_service/orchestration/orchestrator.py::process_user_request()`

### 2. Supported Input Scenarios (Contract)

The system supports exactly three scenarios:

| Scenario | User Input Example | Intent Type |
|----------|-------------------|-------------|
| **Scenario 1: Feature via Jira link** | `Analyze the feature: https://jira.example.com/browse/BCDA-1234` | `FEATURE_ANALYSIS` |
| **Scenario 2: Single issue status** | `Analyze the issue about its status: BCDA-7997` | `ISSUE_ANALYSIS` |
| **Scenario 3: Custom JQL set** | `I have some issues filtered by this JQL: type = Defect AND status = Open` | `JQL_ANALYSIS` |

**Rejection Rule**: Any other intent must return `intent_type="REJECT"` with a user-friendly message.

---

### 3. Architectural Pattern: Orchestrating via Code

> **Design Pattern**: This system uses **"Orchestrating via Code"** (not LLM-driven orchestration).
>
> The orchestrator is **pure Python code** that controls flow by calling LLM agents as tools.

#### 3.1 Why This Pattern?

| Factor | LLM-Driven | Python Orchestrator |
|--------|------------|-------------------|
| **Determinism** | Variable (LLM decides) | Fixed sequence ✓ |
| **Cost** | Higher (routing LLM calls) | Lower ✓ |
| **Speed** | Slower (LLM latency) | Faster ✓ |
| **Control** | Less (LLM may deviate) | Full control ✓ |
| **Parallel execution** | Harder | Easy with `asyncio` ✓ |

#### 3.2 Architecture Diagram

```mermaid
graph TD
    User[QA / PO] --> Orchestrator["process_user_request<br/>(Python Code)"]

    subgraph "Phase 1: Intent"
        Orchestrator --> Intent["IntentClassifierAgent<br/>(LLM)"]
        Intent -->|UserIntent| Orchestrator
    end

    Intent -->|REJECT| Reject["Friendly reject<br/>message"]

    subgraph "Phase 2-3: Fetch"
        Orchestrator --> JQL["JQL Handling<br/>(Python)"]
        JQL --> Fetch["Data Fetching<br/>(Async Parallel)"]
    end

    subgraph "Phase 3.5: Analyze"
        Fetch --> Analyze["Per-Defect Analysis<br/>(Parallel LLM)"]
        Analyze --> Summaries["List[DefectSummary]"]
    end

    subgraph "Phase 4: Classify (Optional)"
        Summaries --> Gate{count ≥<br/>threshold?}
        Gate -->|Yes| Classify["Classification<br/>(LLM)"]
        Classify --> Categories["IssueCategoryPlan"]
    end

    subgraph "Phase 5-6: Report"
        Gate -->|No| Synth["Synthesis<br/>(LLM)"]
        Categories --> Synth
        Synth --> Report["FeatureReport"]
        Report --> Generate["Report Generation<br/>(Python)"]
    end

    Generate --> User
```

---

### 4. Workflow Phases

| Phase | Name | Type | Input | Output | Purpose |
|-------|------|------|-------|--------|---------|
| 1 | Intent Classification | LLM Agent | `user_input: str` | `UserIntent` | Classify intent, extract Jira keys, focus context |
| 2 | JQL Handling | Python | `UserIntent` | `jql: str` + `issue_keys: List[str]` | Generate/validate JQL deterministically |
| 3 | Data Fetching | Async Python | `jql` + `issue_keys` | `BatchDefectContextResult` | Fetch Jira content + GitHub PRs in parallel |
| 3.5 | Defect Analysis | LLM (parallel) | `DefectContextItem[]` | `DefectSummary[]` | Compress contexts (~3000→500 tokens) per defect |
| 4 | Classification | LLM (optional) | `DefectSummary[]` | `IssueCategoryPlan` | Generate schema + assign categories (if count ≥ 20) |
| 5 | Synthesis | LLM | `DefectSummary[]` | `FeatureReport` | Map-reduce synthesis to final report |
| 6 | Report Generation | Python | `FeatureReport` | `Markdown + file` | Deterministic rendering (no LLM) |

---

### 5. Component Overview

#### 5.1 Sub-Agents (LLM Workers)

| Agent | Role | Input | Output | Model Tier |
|-------|------|-------|--------|-----------|
| **IntentClassifierAgent** | Classify user intent & extract parameters | `user_input` | `UserIntent` | Fast/small |
| **DefectAnalyzerAgent** | Analyze single defect (Jira + PRs) | `DefectContextItem` | `DefectSummary` | Economical |
| **CategorySchemaAgent** | Generate category schema from titles | `List[DefectTitleItem]` | `CategorySchema` | Fast |
| **CategoryAssignmentAgent** | Assign defects to categories | `CategorySchema` + titles | `IssueCategoryPlan` | Fast |
| **SynthesisAgent** | Synthesize summaries into report | `List[DefectSummary]` | `FeatureReport` | Higher reasoning |

#### 5.2 External Dependencies

- **Jira**: `JiraSearchService` (JQL search), `JiraContentService` (batch content fetch)
- **GitHub**: `GitHubPRService` (fetch PRs by URL)
- **LLM**: OpenRouter client (configurable models per agent)
- **Prompt Templates**: `Jinja2PromptTemplateService` (centralized prompts)
- **Configuration**: `ConfigurationService` (YAML loader)

#### 5.3 Key Data Models

See `1_DESIGN_MODELS.md` for detailed model definitions:

- **UserIntent**: Intent classification output with focus context
- **DefectContextItem**: Jira issue + PR data combined
- **DefectSummary**: Compressed analysis (risk_level, summaries, suggestions)
- **IssueCategoryPlan**: Category groupings
- **FeatureReport**: Final synthesized report

---

### 6. Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Code orchestration** | Determinism, lower cost, faster execution, full control |
| **Phase 3.5 per-defect analysis** | Token optimization: compress large contexts before synthesis |
| **Two-phase classification** | Generate schema once, apply consistently across all defects |
| **Bounded concurrency** | Use semaphores to prevent Jira/GitHub rate limiting |
| **Partial failure tolerance** | Continue with successful items if some fail (graceful degradation) |
| **Immutable context objects** | Use `dataclasses.replace()` for safe state transitions |

---

### 7. Simplified Guardrails

**Input Validation:**
- Intent must be one of: `FEATURE_ANALYSIS`, `ISSUE_ANALYSIS`, `JQL_ANALYSIS`
- Issue keys match: `^[A-Z][A-Z0-9]+-\d+$`
- JQL max length: 2000 characters
- Hard cap: 100 issues per analysis

**Output Validation:**
- `risk_level ∈ {HIGH, MEDIUM, LOW}`
- `issue_link` is a valid URL
- `defect_count ≤ len(defects)` in final report

---

### 8. Configuration

All configurable thresholds and model names are loaded from:

**File**: `config/qa_defects_service.yaml`

Key settings:
- Model selection per agent (intent, analyze, classify, synthesize)
- `categorize_threshold`: Default 20 (triggers Phase 4 if count ≥ this)
- `synthesis_chunk_size`: Default 10 (map-reduce chunk size)
- `jira.max_issues`: Hard cap 100
- `github.max_prs_per_issue`: Cap 5 PRs per issue

See `OPENAI_CLIENT_CONFIGURATION.md` for LLM client setup.

---

### 9. Related Documentation

| Document | Purpose |
|----------|---------|
| `1_DESIGN_MODELS.md` | Pydantic model definitions (UserIntent, DefectSummary, FeatureReport, etc.) |
| `2_DESIGN_TOOLS.md` | Tool specifications and wrappers |
| `3_DESIGN_PROMPTS.md` | Prompt template designs |
| `4_DESIGN_AGENTS.md` | Sub-agent specifications |
| `5_DESIGN_ORCHESTRATOR.md` | TDD design for orchestration layer |
| `7_TDD_PHASE_35_ANALYZE.md` | Phase 3.5 defect analysis implementation |
| `8_TDD_PHASE_4_CLASSIFY.md` | Phase 4 classification implementation |
| `10_TDD_PHASE_5_SYNTHESIZE.md` | Phase 5 synthesis implementation |
| `14_TDD_PHASE_6_REPORT_GENERATION.md` | Phase 6 report generation implementation |

---

### 10. Changelog

| Date | Version | Changes |
|------|---------|---------|
| 2026-01-21 | 3.0 | **Refactored for architecture focus**: Removed implementation details, code examples, model definitions (moved to cross-referenced docs). Consolidated 3 scenario workflows into 1 phase table. Added component overview. Focus on workflow & design decisions. |
| 2026-01-19 | 2.2 | Added `5_DESIGN_ORCHESTRATOR.md` - TDD design for orchestration layer |
| 2026-01-19 | 2.1 | Large context handling: Phase 3.5, two-phase classification, map-reduce synthesis |
| 2026-01-18 | 2.0 | Updated to "Orchestrating via Code" pattern; removed LLM Agent orchestrator |
| Initial | 1.0 | Initial design with LLM-driven orchestrator |
