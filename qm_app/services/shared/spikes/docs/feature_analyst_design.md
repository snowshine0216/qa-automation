# Feature Analyst Agent - Spike Design

## 1. Overview

This spike implements a **Feature Analyst Multi-Agent System** that analyzes categorized Jira issues to identify:
- **Technical Risks** (following 20/80 rule - top 20% issues causing 80% of problems)
- **Key Checkpoints** (what to focus attention on)
- **Example Test Steps** (actionable test guidance)

### Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Orchestrator Agent                            │
│  (receives JiraIssuesCategories, spawns parallel analysts)       │
└───────────────────────────┬─────────────────────────────────────┘
                            │
        ┌───────────────────┴───────────────────┐
        ▼                                       ▼
┌───────────────────────┐           ┌───────────────────────┐
│ FeatureAnalyst Agent  │    ...    │ FeatureAnalyst Agent  │
│     (Category 1)      │           │     (Category N)      │
│                       │           │                       │
│ Tools:                │           │ Tools:                │
│ - Atlassian MCP       │           │ - Atlassian MCP       │
│ - GitHub MCP          │           │ - GitHub MCP          │
│ - CodeExecutor        │           │ - CodeExecutor        │
└───────────┬───────────┘           └───────────┬───────────┘
            │                                   │
            └───────────────┬───────────────────┘
                            ▼
              ┌─────────────────────────┐
              │   WritePlan Agent       │
              │ (synthesizes → MD file) │
              └─────────────────────────┘
```

## 2. Components

### 2.1 Data Models

```python
# Input: From qa_agent_enhanced.py
class JiraIssuesCategory:
    category: str
    issue_keys: List[str]
    priority: str
    reason: str

class JiraIssuesCategories:
    categories: List[JiraIssuesCategory]

# Output: Feature Analyst Analysis
class TechnicalRisk:
    risk_id: str
    description: str
    severity: str  # Critical, High, Medium, Low
    affected_issues: List[str]
    mitigation: str

class KeyCheckpoint:
    checkpoint_id: str
    description: str
    priority: str  # Must-have, Should-have, Nice-to-have
    rationale: str

class ExampleTestStep:
    step_number: int
    action: str
    expected_result: str
    related_issue: str

class CategoryAnalysis:
    category_name: str
    technical_risks: List[TechnicalRisk]
    key_checkpoints: List[KeyCheckpoint]
    example_test_steps: List[ExampleTestStep]
    summary: str

class FeatureAnalysisReport:
    categories: List[CategoryAnalysis]
    executive_summary: str
    generated_at: datetime
```

### 2.2 Agents

#### Orchestrator Agent
- **Input**: `JiraIssuesCategories`
- **Responsibility**: Spawn Feature Analyst agents for each category using handoffs
- **Tools**: None (pure coordination)

#### Feature Analyst Agent
- **Input**: Single `JiraIssuesCategory` with issue details
- **Responsibility**: Deep-dive analysis on a single category
- **Tools**:
  - Atlassian MCP (fetch issue details, comments)
  - GitHub MCP (check related PRs, commits)
  - CodeExecutor (offload large data processing)
- **Output**: `CategoryAnalysis`

#### WritePlan Agent
- **Input**: All `CategoryAnalysis` results
- **Responsibility**: Synthesize into final markdown report
- **Tools**: Artifact saver tool
- **Output**: Markdown file

### 2.3 Code Executor Tool

Purpose: Offload context when processing large volumes of data (e.g., 50+ comments).

```python
@function_tool
def execute_analysis_script(
    script: str,
    data: str
) -> str:
    """
    Execute a Python analysis script in a sandboxed environment.
    
    Args:
        script: Python code to execute
        data: JSON string of data to process
        
    Returns:
        Execution result as string
    """
    # Uses exec() with controlled globals
    # Has access to: json, re, collections, statistics
    # Returns stdout + result variable
```

## 3. Execution Flow

1. **Orchestrator receives categories**
   - Validates input
   - Determines parallel execution strategy

2. **Parallel Feature Analyst execution**
   - Each analyst receives one category
   - Fetches full issue details via Atlassian MCP
   - Fetches related GitHub activity
   - Uses CodeExecutor if context too large
   - Produces `CategoryAnalysis`

3. **WritePlan synthesis**
   - Collects all `CategoryAnalysis` results
   - Applies 20/80 rule across all categories
   - Generates final markdown report
   - Saves to output directory

## 4. Key Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Agent pattern | Handoffs | Cleaner orchestration, easier debugging |
| MCP integration | Direct MCP servers | Existing infra in qm_app |
| Code offload | Simple exec() | Spike simplicity, controlled globals |
| Parallel execution | asyncio.gather in handoffs | Performance, independence |
| Model | azure/5.1 | Per user preference |

## 5. File Structure

```
qm_app/services/shared/spikes/
├── feature_analyst_agent.py          # Main implementation
├── docs/
│   └── feature_analyst_design.md     # This document
└── output/
    └── feature_analysis_*.md         # Generated reports
```

## 6. Usage

```python
from feature_analyst_agent import run_feature_analysis

# Assuming categories come from qa_agent_enhanced.py
categories = JiraIssuesCategories(...)

# Run analysis
report = await run_feature_analysis(
    categories=categories,
    model_name="azure/5.1",
    output_dir="./output"
)
```
