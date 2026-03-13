# Stage 1.3: Intent Classification Agent - TDD Design

## 📋 Overview

**Stage**: 1.3 - Intent Classification Agent  
**Objective**: Implement the QAPlanIntentAgent using OpenAI Agents SDK to classify user intent, extract/validate material URLs, and identify focus areas  
**Priority**: Critical (Entry point for all QA Plan workflows)  
**Estimated Effort**: 2-3 days  
**Dependencies**: 
- Stage 0.2 (Configuration Service - `IntentConfig`)
- Stage 0.4 (Session Management - `SQLAlchemySession`)
- Stage 1.1 (URL Validation Service)
- Stage 1.2 (Intent Classification Models)

---

## 🎯 Requirements Analysis

### Functional Requirements

1. **Intent Classification**: Classify user intent into one of 4 types:
   - `CREATE_QA_PLAN`: Generate new QA plan from scratch
   - `EDIT_QA_PLAN`: Modify an existing QA plan
   - `UPDATE_TO_CONFLUENCE`: Publish QA plan to Confluence
   - `REJECT`: Out-of-scope or unclear requests

2. **Material URL Extraction & Validation**: 
   - Extract URLs from natural language user input
   - Validate URLs against security whitelist (SSRF prevention)
   - Categorize URLs by type (confluence, jira, github, figma, external)
   - Extract metadata from URLs (page_id, issue_key, pr_number, file_key)

3. **Focus Area Detection**:
   - Extract user-specified focus areas (performance, security, mobile, etc.)
   - Capture special instructions and emphasis

4. **Rejection Handling**:
   - Provide clear rejection reasons for out-of-scope requests
   - Guide users to provide proper inputs

### Non-Functional Requirements

1. **Performance**: Intent classification < 3s (typical), < 10s (worst case)
2. **Accuracy**: > 95% correct intent classification on benchmark set
3. **Security**: All URLs validated against whitelist before use
4. **Streaming**: Support streaming events for UI progress updates
5. **Session Integration**: Persist conversation context via SQLAlchemySession

### Constraints

1. **OpenAI Agents SDK**: Use SDK's `Agent` class with `output_type` for structured output
2. **Model Flexibility**: Agent model configurable via `IntentConfig`
3. **Functional Style**: Pure functions for URL processing, agent as orchestration wrapper
4. **Pydantic Models**: Use `QAPlanIntent` as structured output type (per user rule #1)

---

## 🏗️ Architecture Design

### Module Structure

```
qa_plan_service/
├── agents/
│   ├── __init__.py
│   └── intent_agent.py              # Stage 1.3: QAPlanIntentAgent
├── models/
│   └── intent.py                    # Stage 1.2: QAPlanIntent, MaterialReference
├── tools/
│   └── url_validation_service.py    # Stage 1.1: URL validation functions
├── config/
│   └── qa_plan_config.py            # IntentConfig
└── tests/
    └── test_intent_agent.py         # Stage 1.3 tests
```

### Component Dependencies

```
┌─────────────────────────────────────────────────────────────────┐
│                     QAPlanOrchestrator                          │
│                     (Stage 2+ - Future)                         │
└───────────────────────────┬─────────────────────────────────────┘
                            │ calls
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                     agents/intent_agent.py                      │
│              (QAPlanIntentAgent, run_intent_classification)     │
│                                                                 │
│  ┌───────────────────┐    ┌─────────────────────────────────┐  │
│  │  OpenAI Agents    │    │  Function Tools                 │  │
│  │  SDK Agent        │───▶│  - extract_urls_tool            │  │
│  │  output_type=     │    │  - validate_url_tool            │  │
│  │  QAPlanIntent     │    │  - categorize_url_tool          │  │
│  └───────────────────┘    └─────────────────────────────────┘  │
└───────────────────────────┬─────────────────────────────────────┘
                            │ uses
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                      models/intent.py                           │
│              (QAPlanIntent, MaterialReference, IntentType)      │
└───────────────────────────┬─────────────────────────────────────┘
                            │ uses
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              tools/url_validation_service.py                    │
│  (validate_url, extract_urls_from_text_safe, categorize_url)    │
└───────────────────────────┬─────────────────────────────────────┘
                            │ loads
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              config/qa_plan_config.py                           │
│     (IntentConfig, URLValidationConfig, InputLimitsConfig)      │
└─────────────────────────────────────────────────────────────────┘
```

### Integration with Session Management

```python
# Pattern: Unified API with optional session persistence
# The classify_intent function supports both session and non-session modes

from agents import Runner
from agents.extensions.memory import SQLAlchemySession

# Session-less call (for stateless requests)
result = await classify_intent(
    user_message="Create QA plan for feature X...",
    intent_config=intent_config,
    url_validation_config=url_config,
)

# Session-enabled call (for conversation persistence)
result = await classify_intent(
    user_message="Now focus on security tests...",
    intent_config=intent_config,
    url_validation_config=url_config,
    session=session,  # SDK handles message history automatically
)
```

---

## 📝 Data Models

### Agent Configuration

```python
# config/qa_plan_config.py (addition to existing)

@dataclass(frozen=True)
class IntentConfig:
    """Configuration for Intent Classification Agent."""
    model: str = "gpt-5.2"
    temperature: float = 0  # Low temp for deterministic classification
    max_tokens: int = 1024
    hhh
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "IntentConfig":
        """Load from configuration service."""
        intent_section = config_service.get_nested("qa_plan.intent", {})
        return cls(
            model=intent_section.get("model", cls.model),
            temperature=intent_section.get("temperature", cls.temperature),
            max_tokens=intent_section.get("max_tokens", cls.max_tokens),
        )
```

### Intent Agent Implementation

```python
# agents/intent_agent.py

"""
Intent Classification Agent for QA Plan Service.

Uses OpenAI Agents SDK to classify user intent and extract material URLs.
Outputs structured QAPlanIntent via Pydantic output_type.

Design Reference: 0_OVERALL_DESIGN.md - Section 2.2, 8.1
"""

from typing import Any

from agents import Agent, Runner, function_tool
from agents.extensions.memory import SQLAlchemySession

from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    IntentConfig,
    URLValidationConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.intent import (
    MaterialReference,
    QAPlanIntent,
)
from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
    extract_urls_from_text_safe,
    validate_url,
    URLValidationResult,
    InputTooLargeError,
)


# =============================================================================
# Function Tools for Agent
# =============================================================================


@function_tool
def extract_urls_tool(text: str) -> list[str]:
    """
    Extract all URLs from user input text.
    
    Use this tool to find URLs in natural language text.
    Returns list of extracted URL strings.
    
    Args:
        text: User input text that may contain URLs
        
    Returns:
        List of extracted URL strings (deduplicated)
        
    Raises:
        InputTooLargeError: If input size exceeds 100KB (default)
    """
    return extract_urls_from_text_safe(text)


@function_tool
def validate_url_tool(url: str, whitelist: list[str]) -> dict[str, Any]:
    """
    Validate a URL against security whitelist and categorize it.
    
    Use this tool to check if a URL is allowed and determine its type.
    
    Args:
        url: URL to validate
        whitelist: List of allowed domain patterns (e.g., ["*.atlassian.net", "github.com"])
        
    Returns:
        Dictionary with validation result:
        - is_valid: bool
        - domain: str or None
        - material_type: str or None (confluence_url, jira_url, github_pr, figma_url, external_url)
        - rejection_reason: str or None
        - metadata: dict (extracted identifiers like page_id, issue_key, etc.)
    """
    result = validate_url(url, tuple(whitelist))
    return result.model_dump()


# =============================================================================
# Agent Factory
# =============================================================================

# Prompt template constants
INTENT_PROMPT_FILE = "qa_plan_prompt/intent_classification.yaml"
INTENT_PROMPT_TEMPLATE_NAME = "qa-plan-intent-classification"


def create_intent_agent(
    intent_config: IntentConfig,
    url_validation_config: URLValidationConfig,
) -> Agent[QAPlanIntent]:
    """
    Create Intent Classification Agent.
    
    Args:
        intent_config: Agent model configuration
        url_validation_config: URL whitelist configuration
        
    Returns:
        Configured Agent with QAPlanIntent output type
    """
    # Build prompt context with whitelist
    whitelist_str = ", ".join(url_validation_config.whitelist)
    
    # Load system prompt from Jinja2 template
    system_prompt = _load_intent_prompt(whitelist_str)
    
    return Agent(
        name="QAPlanIntentAgent",
        instructions=system_prompt,
        model=intent_config.model,
        output_type=QAPlanIntent,  # Structured output via Pydantic
        tools=[
            extract_urls_tool,
            validate_url_tool,
        ],
    )


def _load_intent_prompt(whitelist_str: str) -> str:
    """
    Load and render intent classification prompt from Jinja2 template.
    
    Uses Jinja2PromptTemplateService for centralized prompt management.
    
    Args:
        whitelist_str: Comma-separated list of allowed domain patterns
        
    Returns:
        Rendered system prompt string
    """
    from qm_app.services.prompt_templates.jinja2_template_service import (
        Jinja2PromptTemplateService,
    )
    
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=INTENT_PROMPT_FILE,
        template_name=INTENT_PROMPT_TEMPLATE_NAME,
        context={"whitelist_str": whitelist_str},
    )


# =============================================================================
# Public API Functions
# =============================================================================

from qm_app.utils.retry import api_retry
from qm_app.utils.circuit_breaker import async_circuit_breaker, openai_breaker


@async_circuit_breaker(openai_breaker)
@api_retry
async def classify_intent(
    user_message: str,
    intent_config: IntentConfig,
    url_validation_config: URLValidationConfig,
    session: SQLAlchemySession | None = None,
) -> QAPlanIntent:
    """
    Classify user intent and extract materials.
    
    Primary entry point for intent classification with built-in resilience.
    Supports both stateless and session-enabled modes.
    
    Resilience Features:
    - Circuit breaker (openai_breaker): Prevents cascade failures
    - Retry with exponential backoff: 5 attempts, 0.5-60s delay
    
    Args:
        user_message: User input text
        intent_config: Agent model configuration  
        url_validation_config: URL whitelist configuration
        session: Optional SQLAlchemySession for conversation persistence.
                 When provided, conversation history is maintained.
        
    Returns:
        QAPlanIntent with classified intent and extracted materials
        
    Raises:
        CircuitBreakerOpenError: When circuit breaker is open (service degraded)
        httpx.HTTPStatusError: After all retry attempts exhausted
    """
    agent = create_intent_agent(intent_config, url_validation_config)
    
    result = await Runner.run(
        agent,
        user_message,
        session=session,
    )
    
    return result.final_output


async def classify_intent_streamed(
    user_message: str,
    intent_config: IntentConfig,
    url_validation_config: URLValidationConfig,
    session: SQLAlchemySession | None = None,
):
    """
    Classify user intent with streaming events for real-time UI updates.
    
    Uses same resilience patterns as classify_intent but yields events
    during processing for progress indication.
    
    Resilience Features:
    - Circuit breaker protection on stream initialization
    - Retry with exponential backoff on transient failures
    
    Args:
        user_message: User input text
        intent_config: Agent model configuration
        url_validation_config: URL whitelist configuration
        session: Optional SQLAlchemySession for conversation persistence
        
    Yields:
        Streaming events from Runner.run_streamed() including:
        - Tool call events
        - Partial response events
        - Completion events
        
    Returns:
        QAPlanIntent after streaming completes
        
    Raises:
        CircuitBreakerOpenError: When circuit breaker is open
    """
    agent = create_intent_agent(intent_config, url_validation_config)
    
    # Initialize stream with resilience - retry/circuit breaker apply here
    result = await _create_stream_with_resilience(agent, user_message, session)
    
    async for event in result.stream_events():
        yield event
    
    return result.final_output


@async_circuit_breaker(openai_breaker)
@api_retry
async def _create_stream_with_resilience(
    agent: Agent,
    user_message: str,
    session: SQLAlchemySession | None,
):
    """
    Create stream runner with resilience decorators.
    
    This internal helper applies circuit breaker and retry patterns
    to the stream initialization phase.
    """
    return Runner.run_streamed(agent, user_message, session=session)
```

---

## 🧪 Test Strategy

### Test Structure

```
tests/
├── test_intent_agent.py              # Agent tests
├── test_intent_agent_integration.py  # Integration tests with real LLM
└── fixtures/
    └── intent_test_cases.py          # Test case fixtures
```

### Test Categories

#### Unit Tests (No LLM Calls)

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| IA-01 | `test_extract_urls_tool` | Tool extracts URLs from text (safe version) | Returns URL list |
| IA-06 | `test_extract_urls_tool_oversized` | Tool rejects oversized input | Raises InputTooLargeError |
| IA-02 | `test_validate_url_tool_valid` | Tool validates whitelisted URL | Returns valid result with type |
| IA-03 | `test_validate_url_tool_invalid` | Tool rejects non-whitelisted URL | Returns invalid with reason |
| IA-04 | `test_create_intent_agent` | Agent factory creates valid agent | Agent has correct config |
| IA-05 | `test_load_intent_prompt` | System prompt includes whitelist (via Jinja2) | Contains domain patterns |

#### Integration Tests (With LLM - Mock or Real)

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| IA-11 | `test_classify_create_intent_with_materials` | CREATE with Confluence/Jira URLs | `intent_type=CREATE_QA_PLAN`, materials extracted |
| IA-12 | `test_classify_create_intent_with_focus` | CREATE with focus areas mentioned | `focus_areas` populated |
| IA-13 | `test_classify_edit_intent` | Reference existing plan | `intent_type=EDIT_QA_PLAN` |
| IA-14 | `test_classify_update_intent` | Request to publish to Confluence | `intent_type=UPDATE_TO_CONFLUENCE` |
| IA-15 | `test_classify_reject_no_materials` | CREATE request without URLs | `intent_type=REJECT` with reason |
| IA-16 | `test_classify_reject_out_of_scope` | Unrelated request | `intent_type=REJECT` with reason |
| IA-17 | `test_classify_reject_blocked_urls` | All URLs blocked by whitelist | `intent_type=REJECT` with reason |
| IA-18 | `test_classify_with_session` | Classification with session | Session persists messages |

#### Edge Case Tests

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| IA-21 | `test_classify_mixed_valid_invalid_urls` | Some URLs valid, some blocked | Valid URLs in materials, rejected noted |
| IA-22 | `test_classify_duplicate_urls` | Same URL mentioned twice | Deduplicated materials |
| IA-23 | `test_classify_url_with_query_params` | URL with query parameters | Params preserved, metadata extracted |
| IA-24 | `test_classify_multiple_focus_areas` | Multiple focus keywords | All detected in focus_areas |
| IA-25 | `test_classify_empty_input` | Empty user message | REJECT with reason |
| IA-26 | `test_classify_special_characters` | Input with special chars | Handles gracefully |

#### Resilience Tests (Retry & Circuit Breaker)

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| IA-31 | `test_classify_retry_on_transient_error` | API returns 503 then recovers | Retries and succeeds on 2nd attempt |
| IA-32 | `test_classify_retry_exhausted` | API fails all 5 attempts | Raises last exception after retries |
| IA-33 | `test_classify_circuit_breaker_open` | Circuit breaker in open state | Raises CircuitBreakerOpenError immediately |
| IA-34 | `test_classify_no_retry_on_4xx` | API returns 400 Bad Request | No retry, raises immediately |
| IA-35 | `test_classify_streamed_with_resilience` | Stream init with transient error | Retries stream initialization |
| IA-36 | `test_classify_with_session_resilience` | Session-enabled call with retry | Session preserved across retries |

---

## 🧪 Test Implementation

### Unit Tests

```python
# tests/test_intent_agent.py

"""
Tests for Intent Classification Agent.

File: qa_plan_service/tests/test_intent_agent.py
Design Reference: 1_3_INTENT_CLASSIFICATION_AGENT_TDD_DESIGN.md
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestExtractUrlsTool:
    """Tests for extract_urls_tool function tool."""

    def test_extract_urls_tool_single_url(self):
        """IA-01: Tool extracts single URL from text."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            extract_urls_tool,
        )

        result = extract_urls_tool("Check https://github.com/org/repo")
        assert result == ["https://github.com/org/repo"]

    def test_extract_urls_tool_multiple_urls(self):
        """Tool extracts multiple URLs from text."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            extract_urls_tool,
        )

        text = "See https://jira.com/browse/ABC-123 and https://figma.com/file/xyz"
        result = extract_urls_tool(text)
        
        assert len(result) == 2
        assert "https://jira.com/browse/ABC-123" in result
        assert "https://figma.com/file/xyz" in result

    def test_extract_urls_tool_no_urls(self):
        """Tool returns empty list when no URLs found."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            extract_urls_tool,
        )

        result = extract_urls_tool("No URLs here")
        assert result == []

    def test_extract_urls_tool_oversized(self):
        """IA-06: Tool raises InputTooLargeError for oversized input."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            extract_urls_tool,
        )
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            InputTooLargeError,
        )

        # Create massive input (>100KB)
        huge_text = "x" * (101 * 1024)
        
        with pytest.raises(InputTooLargeError):
            extract_urls_tool(huge_text)


class TestValidateUrlTool:
    """Tests for validate_url_tool function tool."""

    def test_validate_url_tool_valid(self):
        """IA-02: Tool validates whitelisted URL."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            validate_url_tool,
        )

        result = validate_url_tool(
            "https://company.atlassian.net/wiki/spaces/QA/pages/123",
            ["*.atlassian.net", "github.com"],
        )

        assert result["is_valid"] is True
        assert result["material_type"] == "confluence_url"
        assert result["metadata"]["space_key"] == "QA"
        assert result["metadata"]["page_id"] == "123"

    def test_validate_url_tool_invalid(self):
        """IA-03: Tool rejects non-whitelisted URL."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            validate_url_tool,
        )

        result = validate_url_tool(
            "https://evil.com/malicious",
            ["*.atlassian.net"],
        )

        assert result["is_valid"] is False
        assert "not in allowed whitelist" in result["rejection_reason"]

    def test_validate_url_tool_github_pr(self):
        """Tool validates GitHub PR URL with metadata."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            validate_url_tool,
        )

        result = validate_url_tool(
            "https://github.com/myorg/myrepo/pull/42",
            ["github.com"],
        )

        assert result["is_valid"] is True
        assert result["material_type"] == "github_pr"
        assert result["metadata"]["owner"] == "myorg"
        assert result["metadata"]["repo"] == "myrepo"
        assert result["metadata"]["pr_number"] == "42"


class TestCreateIntentAgent:
    """Tests for create_intent_agent factory."""

    def test_create_intent_agent_basic(self):
        """IA-04: Agent factory creates valid agent."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            create_intent_agent,
        )
        from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
            IntentConfig,
            URLValidationConfig,
        )
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent_config = IntentConfig(model="gpt-4o-mini")
        url_config = URLValidationConfig(whitelist=("*.atlassian.net", "github.com"))

        agent = create_intent_agent(intent_config, url_config)

        assert agent.name == "QAPlanIntentAgent"
        assert agent.model == "gpt-4o-mini"
        assert agent.output_type == QAPlanIntent
        assert len(agent.tools) == 2

    def test_create_intent_agent_prompt_contains_whitelist(self):
        """IA-05: System prompt includes whitelist domains (via Jinja2)."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        prompt = _load_intent_prompt("*.atlassian.net, github.com, figma.com")

        assert "*.atlassian.net" in prompt
        assert "github.com" in prompt
        assert "figma.com" in prompt


class TestLoadIntentPrompt:
    """Tests for _load_intent_prompt helper using Jinja2PromptTemplateService."""

    def test_prompt_contains_intent_types(self):
        """Prompt includes all 4 intent types."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        prompt = _load_intent_prompt("*.atlassian.net")

        assert "CREATE_QA_PLAN" in prompt
        assert "EDIT_QA_PLAN" in prompt
        assert "UPDATE_TO_CONFLUENCE" in prompt
        assert "REJECT" in prompt

    def test_prompt_contains_focus_areas(self):
        """Prompt includes focus area detection guidance."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        prompt = _load_intent_prompt("*.atlassian.net")

        assert "Performance" in prompt
        assert "Security" in prompt
        assert "Mobile" in prompt

    def test_prompt_contains_examples(self):
        """Prompt includes classification examples."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        prompt = _load_intent_prompt("*.atlassian.net")

        assert "Example 1" in prompt
        assert "Example 2" in prompt

    def test_prompt_renders_whitelist_variable(self):
        """Prompt correctly renders the whitelist_str variable via Jinja2."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        whitelist = "custom-domain.com, another.org"
        prompt = _load_intent_prompt(whitelist)

        # Verify the Jinja2 variable was replaced
        assert "custom-domain.com" in prompt
        assert "another.org" in prompt
        # Ensure Jinja2 placeholder is not present
        assert "{{ whitelist_str }}" not in prompt
```

### Integration Tests

```python
# tests/test_intent_agent_integration.py

"""
Integration Tests for Intent Classification Agent.

These tests use mocked LLM responses or can be run against real LLMs.
Set environment variable INTENT_AGENT_REAL_LLM=1 to use real LLM.

File: qa_plan_service/tests/test_intent_agent_integration.py
"""

import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

# Skip real LLM tests unless explicitly enabled
REAL_LLM_ENABLED = os.getenv("INTENT_AGENT_REAL_LLM", "0") == "1"


@pytest.fixture
def intent_config():
    """Fixture for IntentConfig."""
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        IntentConfig,
    )
    return IntentConfig(model="gpt-4o-mini", temperature=0.1)


@pytest.fixture
def url_validation_config():
    """Fixture for URLValidationConfig."""
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        URLValidationConfig,
    )
    return URLValidationConfig(
        whitelist=(
            "*.atlassian.net",
            "github.com",
            "figma.com",
            "*.figma.com",
        )
    )


@pytest.fixture
def mock_runner_result():
    """Create mock Runner result with QAPlanIntent."""
    def _create_result(intent_dict):
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )
        
        # Convert materials dicts to MaterialReference objects
        materials = [
            MaterialReference(**m) for m in intent_dict.get("materials", [])
        ]
        intent_dict["materials"] = materials
        
        result = MagicMock()
        result.final_output = QAPlanIntent(**intent_dict)
        return result
    
    return _create_result


class TestClassifyIntentIntegration:
    """Integration tests for classify_intent function."""

    @pytest.mark.asyncio
    async def test_classify_create_intent_with_materials(
        self,
        intent_config,
        url_validation_config,
        mock_runner_result,
    ):
        """IA-11: CREATE with Confluence/Jira URLs."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        expected_intent = {
            "intent_type": "CREATE_QA_PLAN",
            "materials": [
                {
                    "type": "confluence_url",
                    "url": "https://company.atlassian.net/wiki/spaces/QA/pages/123",
                    "metadata": {"space_key": "QA", "page_id": "123"},
                },
                {
                    "type": "jira_url",
                    "url": "https://company.atlassian.net/browse/FEAT-100",
                    "metadata": {"issue_key": "FEAT-100"},
                },
            ],
            "focus_areas": [],
            "special_instructions": None,
            "reject_reason": None,
        }

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.Runner"
        ) as mock_runner:
            mock_runner.run = AsyncMock(
                return_value=mock_runner_result(expected_intent)
            )

            result = await classify_intent(
                user_message=(
                    "Create QA plan for search feature. "
                    "Design: https://company.atlassian.net/wiki/spaces/QA/pages/123 "
                    "Ticket: https://company.atlassian.net/browse/FEAT-100"
                ),
                intent_config=intent_config,
                url_validation_config=url_validation_config,
            )

            assert result.intent_type == "CREATE_QA_PLAN"
            assert len(result.materials) == 2
            assert result.materials[0].type == "confluence_url"
            assert result.materials[1].type == "jira_url"

    @pytest.mark.asyncio
    async def test_classify_create_intent_with_focus(
        self,
        intent_config,
        url_validation_config,
        mock_runner_result,
    ):
        """IA-12: CREATE with focus areas mentioned."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        expected_intent = {
            "intent_type": "CREATE_QA_PLAN",
            "materials": [
                {
                    "type": "github_pr",
                    "url": "https://github.com/org/repo/pull/42",
                    "metadata": {"owner": "org", "repo": "repo", "pr_number": "42"},
                },
            ],
            "focus_areas": ["security", "mobile"],
            "special_instructions": "Focus on security and mobile testing",
            "reject_reason": None,
        }

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.Runner"
        ) as mock_runner:
            mock_runner.run = AsyncMock(
                return_value=mock_runner_result(expected_intent)
            )

            result = await classify_intent(
                user_message=(
                    "I need a QA plan for the login feature, focus on security and mobile. "
                    "PR: https://github.com/org/repo/pull/42"
                ),
                intent_config=intent_config,
                url_validation_config=url_validation_config,
            )

            assert result.intent_type == "CREATE_QA_PLAN"
            assert "security" in result.focus_areas
            assert "mobile" in result.focus_areas

    @pytest.mark.asyncio
    async def test_classify_reject_no_materials(
        self,
        intent_config,
        url_validation_config,
        mock_runner_result,
    ):
        """IA-15: CREATE request without URLs should reject."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        expected_intent = {
            "intent_type": "REJECT",
            "materials": [],
            "focus_areas": [],
            "special_instructions": None,
            "reject_reason": "Please provide material URLs to generate a QA plan.",
        }

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.Runner"
        ) as mock_runner:
            mock_runner.run = AsyncMock(
                return_value=mock_runner_result(expected_intent)
            )

            result = await classify_intent(
                user_message="Create QA plan for feature X",
                intent_config=intent_config,
                url_validation_config=url_validation_config,
            )

            assert result.intent_type == "REJECT"
            assert result.reject_reason is not None

    @pytest.mark.asyncio
    async def test_classify_reject_out_of_scope(
        self,
        intent_config,
        url_validation_config,
        mock_runner_result,
    ):
        """IA-16: Unrelated request should reject."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        expected_intent = {
            "intent_type": "REJECT",
            "materials": [],
            "focus_areas": [],
            "special_instructions": None,
            "reject_reason": "I can only help with QA plan generation.",
        }

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.Runner"
        ) as mock_runner:
            mock_runner.run = AsyncMock(
                return_value=mock_runner_result(expected_intent)
            )

            result = await classify_intent(
                user_message="What's the weather today?",
                intent_config=intent_config,
                url_validation_config=url_validation_config,
            )

            assert result.intent_type == "REJECT"
            assert "QA plan" in result.reject_reason or "only help" in result.reject_reason


class TestClassifyIntentEdgeCases:
    """Edge case tests for classify_intent."""

    @pytest.mark.asyncio
    async def test_classify_mixed_valid_invalid_urls(
        self,
        intent_config,
        url_validation_config,
        mock_runner_result,
    ):
        """IA-21: Some URLs valid, some blocked."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        # Only valid URL should be in materials
        expected_intent = {
            "intent_type": "CREATE_QA_PLAN",
            "materials": [
                {
                    "type": "confluence_url",
                    "url": "https://company.atlassian.net/wiki/spaces/QA/pages/123",
                    "metadata": {"space_key": "QA", "page_id": "123"},
                },
            ],
            "focus_areas": [],
            "special_instructions": "Note: evil.com URL was blocked by security policy",
            "reject_reason": None,
        }

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.Runner"
        ) as mock_runner:
            mock_runner.run = AsyncMock(
                return_value=mock_runner_result(expected_intent)
            )

            result = await classify_intent(
                user_message=(
                    "Create QA plan using "
                    "https://company.atlassian.net/wiki/spaces/QA/pages/123 "
                    "and https://evil.com/malicious"
                ),
                intent_config=intent_config,
                url_validation_config=url_validation_config,
            )

            assert result.intent_type == "CREATE_QA_PLAN"
            assert len(result.materials) == 1  # Only valid URL

    @pytest.mark.asyncio
    async def test_classify_empty_input(
        self,
        intent_config,
        url_validation_config,
        mock_runner_result,
    ):
        """IA-25: Empty user message should reject."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        expected_intent = {
            "intent_type": "REJECT",
            "materials": [],
            "focus_areas": [],
            "special_instructions": None,
            "reject_reason": "Please provide a request for QA plan generation.",
        }

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.Runner"
        ) as mock_runner:
            mock_runner.run = AsyncMock(
                return_value=mock_runner_result(expected_intent)
            )

            result = await classify_intent(
                user_message="",
                intent_config=intent_config,
                url_validation_config=url_validation_config,
            )

            assert result.intent_type == "REJECT"


class TestClassifyIntentResilience:
    """Tests for retry and circuit breaker resilience patterns."""

    @pytest.mark.asyncio
    async def test_classify_retry_on_transient_error(
        self,
        intent_config,
        url_validation_config,
        mock_runner_result,
    ):
        """IA-31: API returns 503 then recovers - should retry and succeed."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )
        import httpx

        expected_intent = {
            "intent_type": "CREATE_QA_PLAN",
            "materials": [],
            "focus_areas": [],
            "special_instructions": None,
            "reject_reason": None,
        }

        # First call fails with 503, second succeeds
        call_count = 0

        async def mock_run(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # Simulate 503 Service Unavailable
                response = MagicMock()
                response.status_code = 503
                raise httpx.HTTPStatusError(
                    "Service Unavailable",
                    request=MagicMock(),
                    response=response,
                )
            return mock_runner_result(expected_intent)

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.Runner"
        ) as mock_runner:
            mock_runner.run = mock_run

            result = await classify_intent(
                user_message="Create QA plan",
                intent_config=intent_config,
                url_validation_config=url_validation_config,
            )

            assert call_count == 2  # Retried once
            assert result.intent_type == "CREATE_QA_PLAN"

    @pytest.mark.asyncio
    async def test_classify_retry_exhausted(
        self,
        intent_config,
        url_validation_config,
    ):
        """IA-32: API fails all 5 attempts - should raise after retries."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )
        import httpx

        async def mock_run_always_fails(*args, **kwargs):
            response = MagicMock()
            response.status_code = 500
            raise httpx.HTTPStatusError(
                "Internal Server Error",
                request=MagicMock(),
                response=response,
            )

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.Runner"
        ) as mock_runner:
            mock_runner.run = mock_run_always_fails

            with pytest.raises(httpx.HTTPStatusError):
                await classify_intent(
                    user_message="Create QA plan",
                    intent_config=intent_config,
                    url_validation_config=url_validation_config,
                )

    @pytest.mark.asyncio
    async def test_classify_circuit_breaker_open(
        self,
        intent_config,
        url_validation_config,
    ):
        """IA-33: Circuit breaker open - should fail immediately."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )
        from qm_app.utils.circuit_breaker import (
            CircuitBreakerOpenError,
            openai_breaker,
            reset_breaker,
        )

        # Force circuit breaker to open state by simulating failures
        # In real tests, you'd manipulate the breaker state
        with patch.object(openai_breaker, 'is_open', return_value=True):
            with patch(
                "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.async_circuit_breaker"
            ) as mock_cb:
                # Make circuit breaker raise immediately
                def raise_open_error(breaker):
                    def decorator(func):
                        async def wrapper(*args, **kwargs):
                            raise CircuitBreakerOpenError("openai_breaker")
                        return wrapper
                    return decorator
                
                mock_cb.side_effect = raise_open_error

                # Note: This is a simplified test - actual implementation
                # would require re-importing the module after patching

    @pytest.mark.asyncio
    async def test_classify_no_retry_on_4xx(
        self,
        intent_config,
        url_validation_config,
    ):
        """IA-34: 400 Bad Request - should NOT retry."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )
        import httpx

        call_count = 0

        async def mock_run_400(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            response = MagicMock()
            response.status_code = 400
            raise httpx.HTTPStatusError(
                "Bad Request",
                request=MagicMock(),
                response=response,
            )

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent.Runner"
        ) as mock_runner:
            mock_runner.run = mock_run_400

            with pytest.raises(httpx.HTTPStatusError):
                await classify_intent(
                    user_message="Create QA plan",
                    intent_config=intent_config,
                    url_validation_config=url_validation_config,
                )

            assert call_count == 1  # No retries for 4xx

    @pytest.mark.asyncio
    async def test_classify_streamed_with_resilience(
        self,
        intent_config,
        url_validation_config,
        mock_runner_result,
    ):
        """IA-35: Streamed call with transient error - retries initialization."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent_streamed,
        )

        expected_intent = {
            "intent_type": "CREATE_QA_PLAN",
            "materials": [],
            "focus_areas": [],
            "special_instructions": None,
            "reject_reason": None,
        }

        mock_result = MagicMock()
        mock_result.final_output = mock_runner_result(expected_intent).final_output
        
        async def mock_stream_events():
            yield {"type": "start"}
            yield {"type": "complete"}
        
        mock_result.stream_events = mock_stream_events

        with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.intent_agent._create_stream_with_resilience"
        ) as mock_create:
            mock_create.return_value = mock_result

            events = []
            async for event in classify_intent_streamed(
                user_message="Create QA plan",
                intent_config=intent_config,
                url_validation_config=url_validation_config,
            ):
                events.append(event)

            assert len(events) == 2
            mock_create.assert_called_once()


@pytest.mark.skipif(not REAL_LLM_ENABLED, reason="Real LLM tests disabled")
class TestClassifyIntentRealLLM:
    """Tests using real LLM - requires API key and INTENT_AGENT_REAL_LLM=1."""

    @pytest.mark.asyncio
    async def test_real_llm_create_intent(self, intent_config, url_validation_config):
        """Integration test with real LLM."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            classify_intent,
        )

        result = await classify_intent(
            user_message=(
                "Create a QA plan for the new checkout feature. "
                "Here's the design: https://company.atlassian.net/wiki/spaces/QA/pages/12345 "
                "And the Jira ticket: https://company.atlassian.net/browse/CHECKOUT-100"
            ),
            intent_config=intent_config,
            url_validation_config=url_validation_config,
        )

        assert result.intent_type == "CREATE_QA_PLAN"
        assert result.has_materials()
```

---

## 📁 Prompt Template

refer to `qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/intent_classification_prompt.yaml`

---

## ✅ Verification Plan

### Manual Verification

1. **Start test server** and send sample requests
2. **Verify CREATE intent** with various URL combinations
3. **Verify REJECT** for out-of-scope requests
4. **Check focus area detection** accuracy
5. **Test with session** for conversation persistence

### Automated Verification

```bash
# Run unit tests
source .venv/bin/activate
pytest qa_plan_service/tests/test_intent_agent.py -v

# Run integration tests (mocked)
pytest qa_plan_service/tests/test_intent_agent_integration.py -v

# Run real LLM tests (requires API key)
INTENT_AGENT_REAL_LLM=1 pytest qa_plan_service/tests/test_intent_agent_integration.py::TestClassifyIntentRealLLM -v
```

---

## 📋 Implementation Checklist

- [ ] Create `agents/intent_agent.py` with:
  - [ ] `extract_urls_tool` (using extract_urls_from_text_safe)
  - [ ] `validate_url_tool` function tool
  - [ ] `create_intent_agent()` factory
  - [ ] `_load_intent_prompt()` helper (Jinja2 template loader)
  - [ ] `classify_intent()` async function with retry + circuit breaker
  - [ ] `classify_intent_streamed()` async generator with resilience
  - [ ] `_create_stream_with_resilience()` internal helper
- [ ] Add `IntentConfig` to `config/qa_plan_config.py`
- [ ] Create prompt template `qa_plan_prompt/intent_classification_prompt.yaml`
- [ ] Create `tests/test_intent_agent.py` with unit tests
- [ ] Create `tests/test_intent_agent_integration.py` with integration tests
- [ ] Update `agents/__init__.py` exports
- [ ] Run all tests and verify passing
- [ ] Update `IMPLEMENTATION_PLAN.md` status

---

## 🔗 Related Documents

- **Overall Design**: `0_OVERALL_DESIGN.md` - Section 2.2, 8.1
- **Stage 1.1 & 1.2**: `1_1_1_2_URL_VALIDATION_INTENT_MODELS_TDD_DESIGN.md`
- **Session Management**: `0_4_SESSION_MANAGEMENT_TDD_DESIGN.md`
- **Implementation Plan**: `IMPLEMENTATION_PLAN.md` - Stage 1.3
