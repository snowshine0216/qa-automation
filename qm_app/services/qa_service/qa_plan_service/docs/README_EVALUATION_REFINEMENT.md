# Evaluation & Refinement Workflow

## Overview

The Evaluation & Refinement workflow provides automated quality assessment and improvement of QA plans through a multi-agent pipeline:

1. **Draft Agent** → Generates initial QA plan
2. **Evaluation Agent** → Reviews and assesses quality
3. **Refactor Agent** → Applies improvements based on feedback

All agents share conversation history via SQLAlchemy sessions, enabling cross-agent memory and context preservation.

## Features

- **Quality Dimensions**: Evaluates plans across 5 dimensions (completeness, technical depth, risk coverage, test strategy, clarity)
- **Structured Feedback**: Generates actionable review comments with priority levels
- **Automated Refactoring**: Applies improvements based on evaluation feedback
- **Artifact Persistence**: Saves all artifacts (draft, evaluation, refined plan) to local storage
- **Cross-Agent Memory**: Agents share session context via SQLAlchemy

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     QAPlanOrchestrator                       │
│  ┌──────────┐    ┌────────────┐    ┌──────────────┐         │
│  │  Draft   │ →  │ Evaluation │ →  │   Refactor   │         │
│  │  Agent   │    │   Agent    │    │    Agent     │         │
│  └──────────┘    └────────────┘    └──────────────┘         │
│       │               │                  │                   │
│       ↓               ↓                  ↓                   │
│   qa_plan.md    evaluation.md    refined_plan.md            │
└─────────────────────────────────────────────────────────────┘
                          ↑
               SQLAlchemy Session (shared)
```

## Usage

### Basic Workflow

```python
from agents import Runner
from qm_app.services.qa_service.qa_plan_service.agents import (
    create_evaluation_agent,
    create_refactor_agent,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    create_agent_session,
)
from qm_app.services.qa_service.qa_plan_service.storage import LocalFileStorageService

# Setup
session_id = "qa-plan-session-001"
storage = LocalFileStorageService()
session = create_agent_session(session_id)
mcp_servers = []  # Or configure with GitHub/Atlassian MCP

# Create and run evaluation agent
eval_agent = create_evaluation_agent(
    mcp_servers=mcp_servers,
    storage_service=storage,
    session_id=session_id,
)

result = await Runner.run(
    eval_agent,
    "Evaluate the QA plan. Load it using load_artifact with document_type='qa_plan'.",
    session=session,
)

# Create and run refactor agent
refactor_agent = create_refactor_agent(
    mcp_servers=mcp_servers,
    storage_service=storage,
    session_id=session_id,
)

result = await Runner.run(
    refactor_agent,
    "Refactor the QA plan based on evaluation feedback.",
    session=session,
)
```

### With MCP Context

```python
from qm_app.services.shared.mcp_servers import (
    create_github_mcp,
    create_atlassian_mcp,
    StdioRedirectContext,
)

async with create_github_mcp() as github, create_atlassian_mcp() as atlassian:
    mcp_servers = [github, atlassian]
    
    eval_agent = create_evaluation_agent(
        mcp_servers=mcp_servers,
        storage_service=storage,
        session_id=session_id,
    )
    
    with StdioRedirectContext():
        result = await Runner.run(eval_agent, user_input, session=session)
```

## Data Models

### Evaluation Models

```python
from qm_app.services.qa_service.qa_plan_service.models import (
    QualityDimension,
    DimensionScore,
    EvaluationResult,
    RecommendationType,
)

# Quality dimensions
QualityDimension.COMPLETENESS
QualityDimension.TECHNICAL_DEPTH
QualityDimension.RISK_COVERAGE
QualityDimension.TEST_STRATEGY
QualityDimension.CLARITY

# Create evaluation result
result = EvaluationResult(
    overall_score=7,
    dimension_scores=[
        DimensionScore(
            dimension=QualityDimension.COMPLETENESS,
            score=8,
            reasoning="Good coverage of test scenarios",
            suggestions=["Add edge case for timeout"],
        )
    ],
    strengths=["Clear test scenarios"],
    weaknesses=["Missing error handling tests"],
    missing_elements=["Performance benchmarks"],
    recommendation=RecommendationType.MINOR_REVISIONS,
)
```

### Refactor Models

```python
from qm_app.services.qa_service.qa_plan_service.models import (
    ChangeType,
    RefactorChange,
    RefactorResult,
)

# Track refactoring changes
result = RefactorResult(
    changes_made=[
        RefactorChange(
            section="Test Scenarios",
            change_type=ChangeType.ADDED,
            description="Added edge case for timeout handling",
        )
    ],
    issues_addressed=["Add specific function names"],
    remaining_issues=[],
    confidence_score=9,
)
```

## Artifact Tools

### Load Artifact

```python
from qm_app.services.shared.tools.artifact_tools import create_load_artifact_tool

load_tool = create_load_artifact_tool(storage_service, session_id)
# Agent can call: load_artifact(document_type="qa_plan")
```

### Save Artifact

```python
from qm_app.services.shared.tools.artifact_tools import create_save_artifact_tool

save_tool = create_save_artifact_tool(storage_service, session_id)
# Agent can call: save_artifact(filename="...", content="...", document_type="evaluation")
```

### Supported Document Types

- `qa_plan` - Draft QA plans
- `evaluation` - Evaluation feedback
- `refined_plan` - Refined/improved plans
- `background`, `design`, `review`, `qa_context`, `dev_context`, `data`

## Testing

### Run Unit Tests

```bash
source .venv/bin/activate
pytest qm_app/services/qa_service/qa_plan_service/tests/test_evaluation_agent.py -v
```

### Run Debug Playground

```bash
source .venv/bin/activate
DJANGO_SETTINGS_MODULE=quality_management.settings \
python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_evaluation
```

Available test modes:
1. **Standalone Evaluation** - Test without MCP servers
2. **Evaluation with MCP** - Test with GitHub/Atlassian context
3. **Full Workflow** - Draft → Evaluation → Refactor pipeline

### Verify Artifacts

```bash
ls -la output/qa_plans/{session_id}/
# Expected files:
# - qa_plan.md
# - evaluation.md
# - refined_plan.md
# - metadata.json
```

## Configuration

### Agent Model Configuration

Configure in `config/openai_agent_config.yaml`:

```yaml
role_defaults:
  evaluation:
    temperature: 0.7
    provider: "openai"
    model: "gpt-4o"
  refactor:
    temperature: 0.7
    provider: "openai"
    model: "gpt-4o"
```

### Session Configuration

Sessions are managed via `SessionConfig` in `qa_plan_config.py`:

```python
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import SessionConfig

config = SessionConfig.from_config(config_service)
database_url = config.get_async_database_url()
```

## Design Reference

- Full design: `docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md`
- Related: `docs/4_DRAFT_AGENT_TDD_DESIGN.md`
