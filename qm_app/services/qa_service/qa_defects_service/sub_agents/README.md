# Intent Classifier SubAgent

## Overview

The Intent Classifier Agent is a specialized SubAgent responsible for classifying user intent and extracting parameters for QA Defects analysis. It uses the OpenAI Agents SDK with structured output.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                     IntentClassifierAgent                            │
│                                                                     │
│  ┌─────────────────┐   ┌─────────────────┐   ┌──────────────────┐  │
│  │   Agent Core    │   │  Jinja2 Prompt  │   │  Agent Tools     │  │
│  │  (OpenAI SDK)   │   │    Template     │   │  (LLM-driven)    │  │
│  │                 │   │                 │   │                  │  │
│  │  model: config. │   │  qa_defects_    │   │  - extract_      │  │
│  │  intent_model   │   │  intent.yaml    │   │    issue_key_    │  │
│  │                 │   │                 │   │    from_jira_    │  │
│  │                 │   │                 │   │    url_tool      │  │
│  └─────────────────┘   └─────────────────┘   └──────────────────┘  │
│                                                                     │
│  Output: UserIntent (Pydantic BaseModel)                            │
└─────────────────────────────────────────────────────────────────────┘
```

## Design Decisions (v3)

- **LLM only outputs `defect_scope`** (OPEN/CLOSED/ALL) - Python generates JQL
- **Static system prompt** - no dynamic context injection needed
- **JQL generation** is handled by `UserIntent.generate_jql()` in Python
- **Default to ALL scope** when not specified (low-friction UX)

## Usage

### Basic Usage

```python
from qm_app.services.qa_service.qa_defects_service.sub_agents import (
    classify_user_intent,
)

# Classify user intent
intent = await classify_user_intent(
    "Analyze all open defects under feature https://jira.company.com/browse/BCDA-7522"
)

# Check the classified intent
print(intent.intent_type)  # "FEATURE_ANALYSIS"
print(intent.issue_keys)   # ["BCDA-7522"]
print(intent.defect_scope) # "OPEN"

# Generate JQL from intent (Python, not LLM)
jql = intent.generate_jql()
print(jql)  # 'type = Defect AND parent = "BCDA-7522" AND status != Done'
```

### With Orchestration Layer

```python
from qm_app.services.qa_service.qa_defects_service.sub_agents import (
    classify_user_intent,
)
from qm_app.services.qa_service.qa_defects_service.utils import validate_jql


async def process_user_request(user_input: str):
    # Phase 1: Agent classifies intent
    intent = await classify_user_intent(user_input)

    if not intent.is_valid_intent():
        return {"error": intent.reject_reason}

    # Phase 2: Python orchestration
    if intent.intent_type == "JQL_ANALYSIS":
        # Validate user-provided JQL
        validation = await validate_jql(intent.raw_user_jql)
        if not validation.valid or validation.exceeded_threshold:
            return {"error": validation.error_message}
        jql = intent.raw_user_jql
    elif intent.intent_type == "FEATURE_ANALYSIS":
        # Generate JQL from intent
        jql = intent.generate_jql()
    else:
        jql = None

    return {"intent": intent, "jql": jql}
```

## Supported Scenarios

| Scenario            | Intent Type        | Example Input                                    |
| :------------------ | :----------------- | :----------------------------------------------- |
| **Feature Link**    | `FEATURE_ANALYSIS` | "Analyze feature https://jira.../browse/ABC-123" |
| **Single Issue**    | `ISSUE_ANALYSIS`   | "Check status of ABC-123"                        |
| **Multiple Issues** | `ISSUE_ANALYSIS`   | "Analyze ABC-123, ABC-124"                       |
| **JQL Query**       | `JQL_ANALYSIS`     | "Analyze the issues under jql: project = ABC"    |
| **Unsupported**     | `REJECT`           | "What's the weather today?"                      |

## Testing

Run tests:

```bash
source .venv/bin/activate
pytest qm_app/services/qa_service/qa_defects_service/tests/test_intent_classifier_agent.py -v
```

Run debug playground (manual verification):

```bash
source .venv/bin/activate
python qm_app/services/qa_service/qa_defects_service/sub_agents/debug_playground.py
```

## Configuration

Configuration is loaded from `config/qa_defects_service.yaml`:

```yaml
qa_defects:
  intent:
    model: "meta-llama/llama-3.3-70b-instruct" # Low cost, high speed for gating
```

## Files

| File                         | Description                         |
| :--------------------------- | :---------------------------------- |
| `__init__.py`                | Package exports                     |
| `intent_classifier_agent.py` | Agent factory and classify function |
| `debug_playground.py`        | Manual testing utility (NO MOCKS)   |

## Design Reference

- [3_SUBAGENT_INTENT_DESIGN.md](../docs/3_SUBAGENT_INTENT_DESIGN.md)
- [0_OVERALL_DESIGN.md](../docs/0_OVERALL_DESIGN.md)
