# RCA Categorization & Evaluation - TDD Design Plan

> **Version**: 2.1  
> **Created**: 2026-02-05  
> **Updated**: 2026-02-05  
> **Status**: Approved (Post-Review)

## 1. Overview

This document defines the TDD implementation plan for the RCA Categorization system, which uses a **dedicated agent** to categorize and evaluate RCA defects from Jira.

### 1.1 Key Components

1. **RCACategorizeAgent** - OpenAI Agent SDK-based agent for RCA categorization
2. **Workflow Orchestrator** - Coordinates fetch, categorize, and evaluate workflows
3. **Utils Library** - Pure helper functions organized by domain
4. **Django API Integration** - Async Celery-based task execution (high-level only)

### 1.2 Key Design Principles

- **Agent-Driven Architecture**: Follow OpenAI Agent SDK pattern
- **Batch-Async Processing**: Max 10 defects per LLM batch
- **Langfuse Observability**: Enable tracing when `DEBUG=True`
- **Jinja2 Templates**: All prompts via `Jinja2PromptTemplateService`
- **Configuration-Driven**: YAML config loaded via `ConfigurationService`
- **Weaviate Storage**: Save categorized results to RAG DB
- **Functional Style**: Immutable data, pure functions, 10-20 lines per function
- **Conditional Evaluation**: Enable/disable evaluation via YAML config

### 1.3 Review Changelog (v2.1)

**Code Review Date**: 2026-02-05  
**Reviewer**: Code Review Orchestrator  
**Status**: APPROVED with REQUIRED CHANGES → All changes implemented

#### Critical Fixes (MUST-HAVE)

1. **Fixed N+1 API Call Problem (Section 8.1)**
   - **Issue**: `fetch_issue_workflow` performed 1 search + N get_issue calls (51 API calls for 50 issues)
   - **Fix**: Refactored to fetch all fields in a single JQL query using `fields=["key", latest_status_field_id]`
   - **Impact**: Reduced API calls from O(N+1) to O(1)

2. **Enabled Concurrent Batch Processing (Section 8.1)**
   - **Issue**: `categorization_workflow` processed batches sequentially despite `max_concurrent_batches: 5` config
   - **Fix**: Implemented `asyncio.gather()` with `asyncio.Semaphore` for parallel batch execution
   - **Impact**: Expected ~5x speedup for batch processing workloads

#### Maintainability Improvements

3. **Extracted MCP Response Parsing (Section 6.4)**
   - **Issue**: Repetitive MCP result parsing logic with type checking
   - **Fix**: Created `extract_text_content()` helper function in `utils/report_utils.py`
   - **Impact**: Reduced code duplication and improved testability

4. **Clarified Cache Strategy (Section 10.3)**
   - **Issue**: Cache strategy was described but not integrated into workflow
   - **Fix**: Marked as "Future Enhancement" with clear integration requirements
   - **Impact**: Eliminated confusion about unused code

#### Enhanced Test Coverage (Section 11.1)

5. **Added Performance & Concurrency Tests**
   - `test_categorization_concurrency`: Verify parallel batch execution
   - `test_fetch_no_n_plus_one`: Assert single API call for issue fetching
   - `test_batch_concurrency_limit`: Verify semaphore behavior
   - `test_extract_text_content`: Test MCP parsing helper

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         RCA Categorization System                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐     │
│  │                      Django API Layer (Future)                     │     │
│  │  POST /api/qa-assistant/rca-categorize → Celery Task (async)      │     │
│  └────────────────────────────────────────────────────────────────────┘     │
│                                   │                                          │
│                                   ▼                                          │
│  ┌────────────────────────────────────────────────────────────────────┐     │
│  │                    Workflow Orchestrator                           │     │
│  │  run_rca_categorization_pipeline(resolved_start, resolved_end)     │     │
│  └────────────────────────────────────────────────────────────────────┘     │
│           │                        │                      │                  │
│           ▼                        ▼                      ▼                  │
│  ┌────────────────┐     ┌─────────────────────┐  ┌─────────────────┐       │
│  │ fetch_issue    │────▶│ RCACategorizeAgent  │─▶│ enable_         │       │
│  │ _workflow      │     │ (OpenAI SDK Agent)  │  │ evaluation?     │       │
│  └────────────────┘     └─────────────────────┘  └─────────────────┘       │
│         │                        │                     │ Yes/No             │
│         ▼                        ▼                     ▼                     │
│  ┌────────────────┐     ┌─────────────────────┐  ┌─────────────────┐       │
│  │ JiraSearch     │     │ Weaviate Service    │  │ LLM-as-Judge    │       │
│  │ Service +      │     │ batch_insert_tool   │  │ Evaluation      │       │
│  │ MCP Atlassian  │     └─────────────────────┘  └─────────────────┘       │
│  └────────────────┘                                      │                  │
│                                                           ▼                  │
│                                              ┌─────────────────────────┐    │
│                                              │  MD Report Output       │    │
│                                              │  outputs/ directory     │    │
│                                              └─────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘

Utils Library (Pure Functions)
├── date_utils.py       → calculate_date_range()
├── jql_utils.py        → build_jql_from_template()
├── batch_utils.py      → chunk_issues()
└── report_utils.py     → generate_output_filename()
```

---

## 3. Data Models

### 3.1 Pydantic Models (LLM/API Boundary)

```python
# File: qm_app/services/qa_service/qa_assistant_agent/models/rca_models.py

from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class RCAIssue(BaseModel):
    """Single RCA issue from Jira."""
    key: str = Field(description="Jira issue key")
    latest_status: str = Field(description="Content of Latest Status[Paragraph] field")

class FunctionalityCategory(BaseModel):
    """Category with associated issues."""
    name: str = Field(description="Functionality/feature area name")
    description: str = Field(description="Brief category description")
    issue_keys: List[str] = Field(description="Issue keys in this category")
    common_patterns: List[str] = Field(description="Common patterns identified")

class CategorizationResult(BaseModel):
    """LLM categorization output."""
    categories: List[FunctionalityCategory] = Field(description="Functionality categories")
    summary: str = Field(description="Overall summary of RCA patterns")
    recommendations: List[str] = Field(description="Actionable recommendations")

class EvaluationCheckpoint(BaseModel):
    """Single evaluation checkpoint with score."""
    name: str = Field(description="Checkpoint name")
    score: int = Field(ge=0, le=5, description="Score 0-5")
    justification: str = Field(description="Reasoning for the score")

class EvaluationResult(BaseModel):
    """LLM-as-Judge evaluation output."""
    checkpoints: List[EvaluationCheckpoint] = Field(description="5 evaluation checkpoints")
    total_score: int = Field(description="Total score out of 25")
    overall_assessment: str = Field(description="Overall quality assessment")
```

### 3.2 Dataclass Models (Internal Configuration)

```python
# File: qm_app/services/qa_service/qa_assistant_agent/models/config_models.py

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional
from qm_app.services.configuration_service import ConfigurationService

@dataclass(frozen=True)
class QAAssistantJiraConfig:
    """Jira configuration for QA Assistant."""
    jql_template: str  # Configurable JQL with placeholders
    latest_status_field_id: str  # customfield_10050
    max_issues_to_analyze: int
    default_resolved_start_offset_days: int  # -1 for yesterday
    default_resolved_end_offset_days: int    # 0 for today
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantJiraConfig':
        config = config_service.get_config("qa_assistant_service")
        jira = config.get("qa_assistant", {}).get("jira", {})
        return cls(
            jql_template=jira.get("jql_template", ""),
            latest_status_field_id=jira.get("latest_status_field_id", "customfield_10050"),
            max_issues_to_analyze=jira.get("max_issues_to_analyze", 50),
            default_resolved_start_offset_days=jira.get("default_resolved_start_offset_days", -1),
            default_resolved_end_offset_days=jira.get("default_resolved_end_offset_days", 0),
        )

@dataclass(frozen=True)
class QAAssistantBatchConfig:
    """Batch processing configuration."""
    batch_size: int  # Max 10 defects per LLM call
    max_concurrent_batches: int
    batch_timeout_minutes: int  # 10 min default
    max_retries_per_batch: int
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantBatchConfig':
        config = config_service.get_config("qa_assistant_service")
        batch = config.get("qa_assistant", {}).get("batch", {})
        return cls(
            batch_size=batch.get("batch_size", 10),
            max_concurrent_batches=batch.get("max_concurrent_batches", 5),
            batch_timeout_minutes=batch.get("batch_timeout_minutes", 10),
            max_retries_per_batch=batch.get("max_retries_per_batch", 3),
        )

@dataclass(frozen=True)
class QAAssistantLLMConfig:
    """LLM model configuration."""
    categorization_model: str
    evaluation_model: str
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantLLMConfig':
        config = config_service.get_config("qa_assistant_service")
        llm = config.get("qa_assistant", {}).get("llm", {})
        return cls(
            categorization_model=llm.get("categorization_model", "azure/5.1"),
            evaluation_model=llm.get("evaluation_model", "azure/5.1"),
        )

@dataclass(frozen=True)
class QAAssistantOutputConfig:
    """Output configuration."""
    output_directory: Path
    filename_prefix: str
    weaviate_collection_name: str
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantOutputConfig':
        config = config_service.get_config("qa_assistant_service")
        output = config.get("qa_assistant", {}).get("output", {})
        
        # Construct dynamic default path: .../qa_assistant_agent/outputs
        # Assumes this file is in .../qa_assistant_agent/models/config_models.py
        base_dir = Path(__file__).resolve().parent.parent 
        default_dir = base_dir / "outputs"
        
        configured_dir = output.get("output_directory")
        output_dir = Path(configured_dir) if configured_dir else default_dir
        
        return cls(
            output_directory=output_dir,
            filename_prefix=output.get("filename_prefix", "qa_assistant_analysis"),
            weaviate_collection_name=output.get("weaviate_collection_name", "RCAReports"),
        )

@dataclass(frozen=True)
class QAAssistantObservabilityConfig:
    """Langfuse observability configuration."""
    enable_langfuse_on_debug: bool  # True = enable when DEBUG=True
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantObservabilityConfig':
        config = config_service.get_config("qa_assistant_service")
        obs = config.get("qa_assistant", {}).get("observability", {})
        return cls(
            enable_langfuse_on_debug=obs.get("enable_langfuse_on_debug", True),
        )

@dataclass(frozen=True)
class QAAssistantEvaluationConfig:
    """Evaluation workflow configuration."""
    enable_evaluation: bool  # True = run evaluation workflow
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantEvaluationConfig':
        config = config_service.get_config("qa_assistant_service")
        eval_cfg = config.get("qa_assistant", {}).get("evaluation", {})
        return cls(
            enable_evaluation=eval_cfg.get("enable_evaluation", True),
        )

@dataclass(frozen=True)
class LangfuseConfig:
    """Langfuse observability configuration loaded from Django settings."""
    public_key: str
    secret_key: str
    base_url: str
    
    @classmethod
    def from_django_settings(cls) -> 'LangfuseConfig':
        """Load Langfuse configuration from Django settings.
        
        Returns:
            LangfuseConfig instance with credentials from Django settings
            
        Raises:
            AttributeError: If required settings are not configured
        """
        from django.conf import settings
        return cls(
            public_key=settings.LANGFUSE_PUBLIC_KEY,
            secret_key=settings.LANGFUSE_SECRET_KEY,
            base_url=settings.LANGFUSE_BASE_URL,
        )
```

---

## 4. Configuration Strategy

### 4.1 YAML Configuration

```yaml
# File: config/qa_assistant_service.yaml

qa_assistant:
  # Jira Configuration
  jira:
    jql_template: |
      status = Done
      AND type = Defect
      AND "affected customers[paragraph]" IS NOT EMPTY
      AND resolution = Done
      AND resolved >= "{resolved_start}" AND resolved <= "{resolved_end}"
      AND ("Latest Status[Paragraph]" IS NOT EMPTY)
      AND project IN (
          "BI-Framework CTC",
          "BI-Engine CTC",
          "BI-Modeling Editors CTC",
          "BI-Dashboards CTC",
          "BI-Visualizations CTC",
          "BI-Integrations CTC"
      )
    latest_status_field_id: "customfield_10050"
    max_issues_to_analyze: 50
    default_resolved_start_offset_days: -1  # yesterday
    default_resolved_end_offset_days: 0     # today

  # Batch Processing
  batch:
    batch_size: 10
    max_concurrent_batches: 5
    batch_timeout_minutes: 10
    max_retries_per_batch: 3

  # LLM Models
  llm:
    categorization_model: "azure/5.1"
    evaluation_model: "azure/5.1"

  # Output Configuration
  output:
    output_directory: "outputs" # Optional: defaults to agent/outputs if omitted
    filename_prefix: "qa_assistant_analysis"
    weaviate_collection_name: "RCAReports"

  # Observability
  observability:
    enable_langfuse_on_debug: true

  # Evaluation
  evaluation:
    enable_evaluation: true  # Set to false to skip evaluation workflow
```

---

## 5. Prompt Templates

### 5.1 Categorization Prompt

```yaml
# File: qm_app/services/prompt_templates/prompt_template_files/qa_assistant_prompt/rca_categorization.yaml

prompt-templates:
  description: RCA Categorization prompts for QA Assistant Agent
  version: "1.0"

content:
  - name: rca-categorization-system
    description: System prompt for RCA categorization agent
    version: "1.0"
    variables:
      required: []
      optional:
        - focus_context
        - weaviate_collection_name
    template: |
      You are a QA engineer analyzing Root Cause Analysis (RCA) reports from Jira defects.
      
      Your task is to:
      1. Categorize issues by functionality/feature area
      2. Identify common patterns within each category
      3. Provide actionable recommendations
      4. Save results to Weaviate storage using the batch_insert_documents_tool
      
      ## Weaviate Storage Instructions
      After analysis, save categorized results to Weaviate:
      - Collection: "{{ weaviate_collection_name }}"
      - Create one document per category
      - Each document should include:
        * title: Category name
        * content: Category summary with issue keys and patterns
        * source_type: "rca_categorization"
        * source_id: Timestamp-based ID
        * type: "rca"
        * category: List of category tags
        * severity: Severity level (high/medium/low)
        * related_issues: List of issue keys in this category
      
      {% if focus_context %}
      ## Focus Areas
      Pay special attention to: {{ focus_context }}
      {% endif %}
      
      ## Tools Available
      - batch_insert_documents_tool: Use this to save categorized results to Weaviate
```

### 5.2 Evaluation Prompt

```yaml
# File: qm_app/services/prompt_templates/prompt_template_files/qa_assistant_prompt/rca_evaluation.yaml

prompt-templates:
  description: LLM-as-Judge evaluation prompts
  version: "1.0"

content:
  - name: rca-evaluation-system
    description: System prompt for LLM-as-Judge evaluation
    version: "1.0"
    variables:
      required: []
      optional: []
    template: |
      You are a senior quality assurance expert evaluating RCA pattern summarization quality.
      
      Evaluate using these 5 checkpoints (score 0-5 each):
      1. **Coverage Completeness**: Does it cover all key RCA patterns?
      2. **Category Clarity**: Are categories clearly defined and mutually exclusive?
      3. **Pattern Identification**: Accurately identifies common patterns/trends?
      4. **Actionable Insights**: Provides actionable recommendations?
      5. **Conciseness & Readability**: Well-organized and easy to understand?
      
      For each checkpoint, provide:
      - Score (0-5)
      - Justification explaining the score
      
      Total Score = Sum of all checkpoint scores (max 25)

  - name: rca-evaluation-user
    description: User prompt for evaluation
    version: "1.0"
    variables:
      required:
        - categorization_summary
      optional: []
    template: |
      Evaluate this RCA categorization output:
      
      {{ categorization_summary }}
      
      Provide scores and justification for all 5 checkpoints, then calculate the total score.
```

---

## 6. Utils Library (Pure Functions)

### 6.1 Date Utils

```python
# File: qm_app/services/qa_service/qa_assistant_agent/utils/date_utils.py

"""Date manipulation utilities for RCA workflows."""

from datetime import datetime, timedelta
from typing import Optional, Tuple

from qm_app.utils.timezone_utils import DEFAULT_TIMEZONE, convert_time_range_to_utc


def calculate_date_range(
    start_offset_days: int,
    end_offset_days: int,
    base_date: Optional[datetime] = None,
    timezone_str: str = DEFAULT_TIMEZONE,
) -> Tuple[datetime, datetime]:
    """
    Calculate resolved date range from offsets as timezone-aware UTC datetimes.
    
    Uses convert_time_range_to_utc to ensure correct timezone handling.
    
    Args:
        start_offset_days: Days to offset from base_date (negative = past)
        end_offset_days: Days to offset from base_date (0 = today)
        base_date: Reference date (defaults to now)
        timezone_str: Source timezone (default: "Asia/Shanghai")
    
    Returns:
        Tuple of (start_utc, end_utc) as timezone-aware datetimes
    
    Example:
        >>> start, end = calculate_date_range(-1, 0, timezone_str="Asia/Shanghai")
        >>> # Validates against convert_time_range_to_utc logic
    """
    base = base_date or datetime.now()
    
    # Calculate target dates
    start_date = base + timedelta(days=start_offset_days)
    end_date = base + timedelta(days=end_offset_days)
    
    # Construct bounds (Start of day to End of day) locally
    # Note: We rely on convert_time_range_to_utc to handle timezone localization
    start_dt = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
    end_dt = end_date.replace(hour=23, minute=59, second=59, microsecond=999999)
    
    return convert_time_range_to_utc(start_dt, end_dt, timezone_str)
```

### 6.2 JQL Utils

```python
# File: qm_app/services/qa_service/qa_assistant_agent/utils/jql_utils.py

"""JQL query construction utilities."""


def build_jql_from_template(
    template: str,
    resolved_start: str,
    resolved_end: str
) -> str:
    """
    Build JQL query from template with date placeholders.
    
    Args:
        template: JQL template with {resolved_start} and {resolved_end} placeholders
        resolved_start: Start date (YYYY-MM-DD)
        resolved_end: End date (YYYY-MM-DD)
    
    Returns:
        Formatted JQL query string (single line)
    
    Example:
        >>> template = "status = Done AND resolved >= {resolved_start}"
        >>> build_jql_from_template(template, "2025-12-01", "2025-12-07")
        'status = Done AND resolved >= 2025-12-01'
    """
    return template.format(
        resolved_start=resolved_start,
        resolved_end=resolved_end
    ).strip().replace('\n', ' ')
```

### 6.3 Batch Utils

```python
# File: qm_app/services/qa_service/qa_assistant_agent/utils/batch_utils.py

"""Batch processing utilities."""

from typing import List, TypeVar

T = TypeVar('T')


def chunk_issues(
    issues: List[T],
    batch_size: int
) -> List[List[T]]:
    """
    Split issues into batches of specified size.
    
    Args:
        issues: List of items to chunk
        batch_size: Maximum items per batch
    
    Returns:
        List of batches
    
    Example:
        >>> chunk_issues([1, 2, 3, 4, 5], 2)
        [[1, 2], [3, 4], [5]]
    """
    return [issues[i:i + batch_size] for i in range(0, len(issues), batch_size)]
```

### 6.4 Report Utils

```python
# File: qm_app/services/qa_service/qa_assistant_agent/utils/report_utils.py

"""Report generation utilities."""

from datetime import datetime
from typing import Optional, Any


def generate_output_filename(
    prefix: str,
    timestamp: datetime
) -> str:
    """
    Generate timestamped output filename.
    
    Args:
        prefix: Filename prefix
        timestamp: Timestamp to include in filename
    
    Returns:
        Filename string
    
    Example:
        >>> generate_output_filename("rca_report", datetime(2025, 12, 10, 14, 30, 0))
        'rca_report_20251210_143000.md'
    """
    return f"{prefix}_{timestamp.strftime('%Y%m%d_%H%M%S')}.md"


def extract_text_content(mcp_result: Any) -> Optional[str]:
    """
    Extract text content from MCP result object.
    
    Handles the low-level iteration and type checking for MCP result parsing.
    This centralizes the parsing logic to avoid repetition across workflows.
    
    Args:
        mcp_result: MCP result object with potential .content attribute
    
    Returns:
        Extracted text content or None if not found
    
    Example:
        >>> mcp_result = await mcp_atlassian.call_tool(...)
        >>> text = extract_text_content(mcp_result)
    """
    if not mcp_result:
        return None
    
    # Try to extract from .content attribute (list of content items)
    if hasattr(mcp_result, 'content'):
        for content_item in mcp_result.content:
            if hasattr(content_item, 'text'):
                return content_item.text
    
    # Fallback: convert to string
    return str(mcp_result) if mcp_result else None
```

---

## 7. RCA Categorize Agent (OpenAI SDK Pattern)

### 7.1 Agent Factory

```python
# File: qm_app/services/qa_service/qa_assistant_agent/agents/rca_categorize_agent.py

"""
RCA Categorize Agent - Dedicated agent for Root Cause Analysis categorization.

Uses OpenAI Agent SDK pattern for categorizing RCA defects by functionality/feature area.
Integrates with Weaviate for storing categorized results.

Design Reference: docs/4_RCA_CATEGORIZATION_TDD_PLAN.md
"""

from typing import List, Optional

from agents import Agent, ModelSettings
from agents.mcp import MCPServerStdio

from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
)
from qm_app.services.qa_service.qa_assistant_agent.models.rca_models import (
    EvaluationResult,
)
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from qm_app.services.weaviate_service.tools.weaviate_tools import (
    create_batch_insert_documents_tool,
    create_create_collection_tool,
)
from qm_app.services.weaviate_service.weaviate_service import get_weaviate_service
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Constants
# =============================================================================

AGENT_NAME = "RCACategorizeAgent"
PROMPT_FILE = "qa_assistant_prompt/rca_categorization.yaml"
TEMPLATE_NAME = "rca-categorization-system"

EVAL_AGENT_NAME = "RCAEvaluationAgent"
EVAL_PROMPT_FILE = "qa_assistant_prompt/rca_evaluation.yaml"
EVAL_TEMPLATE_NAME = "rca-evaluation-system"


# =============================================================================
# Pure Helper Functions
# =============================================================================


def load_agent_prompt(
    weaviate_collection_name: str,
    focus_context: Optional[str] = None,
) -> str:
    """
    Load and render system prompt for RCA categorization agent.
    
    Args:
        weaviate_collection_name: Name of Weaviate collection for storage
        focus_context: Optional focus areas for categorization
    
    Returns:
        Rendered system prompt string
    """
    context = {
        "weaviate_collection_name": weaviate_collection_name,
    }
    if focus_context:
        context["focus_context"] = focus_context
    
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=TEMPLATE_NAME,
        context=context,
    )


def _get_model_id_for_logging(bundle) -> str:
    """Extract model ID from bundle for logging purposes."""
    if hasattr(bundle.model, "model"):
        return bundle.model.model
    return str(bundle.model)


# =============================================================================
# Agent Factory (Public API)
# =============================================================================


def create_rca_categorize_agent(
    weaviate_collection_name: str,
    model_name: str = "azure/5.1",
    focus_context: Optional[str] = None,
    mcp_servers: Optional[List[MCPServerStdio]] = None,
) -> Agent:
    """
    Create configured RCACategorizeAgent using OpenAI Agent SDK pattern.
    
    Factory function that creates an agent with:
    - Weaviate tools for saving categorized results
    - Jinja2-rendered system prompt
    - LiteLLM model from centralized config
    - OpenAI client initialization
    
    Args:
        weaviate_collection_name: Name of Weaviate collection for storage
        model_name: LLM model identifier (default: "azure/4o")
        focus_context: Optional focus areas for categorization
        mcp_servers: Optional MCP servers for additional capabilities
    
    Returns:
        Configured Agent instance ready for execution
    
    Usage:
        agent = create_rca_categorize_agent(
            weaviate_collection_name="RCAReports",
            model_name="azure/5.1",
        )
        result = await Runner.run(agent, user_input)
    """
    
    # Load model bundle
    bundle = SimpleModelFactory.create_model_bundle_v2(name=model_name)
    
    # Load system prompt
    system_prompt = load_agent_prompt(
        weaviate_collection_name=weaviate_collection_name,
        focus_context=focus_context,
    )
    
    # Create Weaviate tools
    weaviate_service = get_weaviate_service()
    create_collection_tool = create_create_collection_tool(weaviate_service)
    batch_insert_tool = create_batch_insert_documents_tool(weaviate_service)
    
    tools = [create_collection_tool, batch_insert_tool]
    
    mcp_servers = mcp_servers or []
    
    model_id = _get_model_id_for_logging(bundle)
    
    logger.info(
        f"Creating {AGENT_NAME}",
        extra={
            "model": model_id,
            "weaviate_collection": weaviate_collection_name,
            "mcp_server_count": len(mcp_servers),
        }
    )
    
    return Agent(
        name=AGENT_NAME,
        instructions=system_prompt,
        model=bundle.model,
        mcp_servers=mcp_servers,
        tools=tools,
    )


def create_rca_evaluation_agent(
    model_name: str = "azure/5.1",
) -> Agent:
    """
    Create configured RCAEvaluationAgent using OpenAI Agent SDK pattern.
    
    Args:
        model_name: LLM model identifier (default: "azure/5.1")
    
    Returns:
        Configured Agent instance with structured output
    """
    # Load model bundle
    bundle = SimpleModelFactory.create_model_bundle_v2(name=model_name)
    
    # Load system prompt
    system_prompt = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=EVAL_PROMPT_FILE,
        template_name=EVAL_TEMPLATE_NAME,
        context={},
    )
    
    model_id = _get_model_id_for_logging(bundle)
    
    logger.info(
        f"Creating {EVAL_AGENT_NAME}",
        extra={
            "model": model_id,
        }
    )
    
    return Agent(
        name=EVAL_AGENT_NAME,
        instructions=system_prompt,
        model=bundle.model,
        output_type=EvaluationResult,  # Structured output
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_rca_categorize_agent",
    "create_rca_evaluation_agent",
    "AGENT_NAME",
]
```

### 7.2 Agent Usage in Workflow

The agent is used in the workflow orchestrator (see Section 8).

---

## 8. Workflow Orchestrator

### 8.1 Main Workflow File

```python
# File: qm_app/services/qa_service/qa_assistant_agent/workflows/rca_categorization_workflow.py

"""
RCA Categorization Workflow - Orchestrates fetch, categorize, and evaluate.

This workflow:
1. Fetches RCA defects from Jira
2. Uses RCACategorizeAgent to categorize them
3. Optionally evaluates categorization quality using LLM-as-Judge
4. Generates markdown reports

Design Reference: docs/4_RCA_CATEGORIZATION_TDD_PLAN.md
"""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from django.conf import settings
from agents import Runner

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_assistant_agent.sub_agents.rca_categorize_agent import (
    create_rca_categorize_agent,
    create_rca_evaluation_agent,
)
from qm_app.services.qa_service.qa_assistant_agent.models.config_models import (
    QAAssistantBatchConfig,
    QAAssistantEvaluationConfig,
    QAAssistantJiraConfig,
    QAAssistantLLMConfig,
    QAAssistantObservabilityConfig,
    QAAssistantOutputConfig,
)
from qm_app.services.qa_service.qa_assistant_agent.models.rca_models import (
    EvaluationResult,
    RCAIssue,
)
from qm_app.services.qa_service.qa_assistant_agent.utils.batch_utils import chunk_issues
from qm_app.services.qa_service.qa_assistant_agent.utils.date_utils import (
    calculate_date_range,
)
from qm_app.services.qa_service.qa_assistant_agent.utils.jql_utils import (
    build_jql_from_template,
)
from qm_app.services.qa_service.qa_assistant_agent.utils.report_utils import (
    generate_output_filename,
)
from qm_app.utils.logger import LoggerManager
from qm_app.utils.retry import create_retry_decorator

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Workflow Functions
# =============================================================================


async def fetch_issue_workflow(
    jql: str,
    max_issues: int,
    latest_status_field_id: str
) -> List[RCAIssue]:
    """
    Fetch RCA-done defects from Jira.
    
    PERFORMANCE OPTIMIZATION:
    This function fetches all required fields (key + latest_status) in a SINGLE
    JQL query, avoiding the N+1 API call problem.
    
    Args:
        jql: JQL query string
        max_issues: Maximum number of issues to fetch
        latest_status_field_id: Custom field ID for Latest Status
    
    Returns:
        List of RCAIssue objects with key and latest_status
    """
    logger.info("Fetching issues from Jira", extra={"jql": jql[:100]})
    
    # Import helper function for MCP response parsing
    from qm_app.services.qa_service.qa_assistant_agent.utils.report_utils import (
        extract_text_content,
    )
    from qm_app.services.jira_service.jira_search_service import JiraSearchService
    from qm_app.services.shared import create_atlassian_mcp, StdioRedirectContext
    
    # CRITICAL FIX: Fetch all fields in a single query to avoid N+1 API calls
    # Previously: 1 search query + N get_issue calls = (N+1) API calls
    # Now: 1 search query with all fields = 1 API call
    search_service = JiraSearchService()
    try:
        result = await search_service.search_issues_async(
            custom_jql=jql,
            fields=["key", latest_status_field_id],  # Fetch both key AND latest_status
        )
        
        logger.info(
            f"Found {result.total} issues, processing first {min(len(result.issue_keys), max_issues)}"
        )
    finally:
        search_service.close()
    
    # Parse issues from search result
    # JiraSearchService returns issues with requested fields populated
    issues = []
    mcp_atlassian = await create_atlassian_mcp()
    
    for issue_data in result.issues[:max_issues]:
        key = issue_data.get("key")
        
        # Extract Latest Status field from the issue data
        # The field is already in the search result (no additional API call needed)
        latest_status_raw = issue_data.get("fields", {}).get(latest_status_field_id)
        
        if latest_status_raw:
            # Use helper function to extract text content
            latest_status = extract_text_content(latest_status_raw)
            
            if latest_status:
                issues.append(RCAIssue(key=key, latest_status=latest_status))
                logger.debug(f"Parsed issue {key} with RCA data")
            else:
                logger.warning(f"Could not extract text from latest_status for {key}")
        else:
            logger.warning(f"No latest status found for {key}")
    
    logger.info(
        f"Successfully fetched {len(issues)} issues with RCA data",
        extra={"api_calls": 1, "optimization": "single_query"},
    )
    return issues


async def categorization_workflow(
    issues: List[RCAIssue],
    batch_config: QAAssistantBatchConfig,
    llm_config: QAAssistantLLMConfig,
    output_config: QAAssistantOutputConfig
) -> str:
    """
    Categorize defects by functionality using RCACategorizeAgent.
    
    PERFORMANCE OPTIMIZATION:
    Uses asyncio.gather() with Semaphore to process batches CONCURRENTLY,
    respecting max_concurrent_batches configuration.
    
    Args:
        issues: List of RCA issues to categorize
        batch_config: Batch processing configuration
        llm_config: LLM model configuration
        output_config: Output configuration
    
    Returns:
        Markdown report string
    """
    logger.info("Starting categorization workflow", extra={"issue_count": len(issues)})
    
    # 1. Create agent
    agent = create_rca_categorize_agent(
        weaviate_collection_name=output_config.weaviate_collection_name,
        model_name=llm_config.categorization_model,
    )
    
    # 2. Chunk issues into batches
    batches = chunk_issues(issues, batch_config.batch_size)
    logger.info(f"Split into {len(batches)} batches")
    
    # 3. Setup concurrency control with Semaphore
    # CRITICAL FIX: Enable concurrent batch processing instead of serial execution
    semaphore = asyncio.Semaphore(batch_config.max_concurrent_batches)
    
    # 4. Create retry decorator for batch processing
    retry_decorator = create_retry_decorator(
        max_attempts=batch_config.max_retries_per_batch,
        initial_wait=1.0,
        max_wait=30.0,
        exception_types=(Exception,)
    )
    
    @retry_decorator
    async def process_batch(batch: List[RCAIssue], batch_num: int):
        """Process single batch with retry and concurrency control."""
        async with semaphore:  # Limit concurrent batches
            logger.debug(
                f"Processing batch {batch_num}",
                extra={"batch_size": len(batch), "max_concurrent": batch_config.max_concurrent_batches},
            )
            
            # Build user input for agent
            issues_text = "\n\n".join([
                f"**Issue**: {issue.key}\n**RCA**: {issue.latest_status}"
                for issue in batch
            ])
            
            user_input = f"Categorize the following RCA issues (Batch {batch_num}/{len(batches)}):\n\n{issues_text}"
            
            # Run agent
            result = await Runner.run(agent, user_input)
            logger.debug(f"Batch {batch_num} complete")
            return result
    
    # 5. Process all batches concurrently using asyncio.gather()
    # Previously: Sequential processing with for loop + await
    # Now: Parallel processing with gather() + Semaphore
    logger.info(
        f"Starting concurrent batch processing",
        extra={"total_batches": len(batches), "max_concurrent": batch_config.max_concurrent_batches},
    )
    
    batch_tasks = [
        process_batch(batch, idx)
        for idx, batch in enumerate(batches, 1)
    ]
    batch_results = await asyncio.gather(*batch_tasks)
    
    # 6. Generate MD report from agent results
    report = f"# RCA Categorization Report\n\n"
    report += f"**Generated**: {datetime.now().isoformat()}\n\n"
    report += f"**Total Issues Analyzed**: {len(issues)}\n\n"
    report += f"**Batches Processed**: {len(batches)} (max {batch_config.max_concurrent_batches} concurrent)\n\n"
    
    for idx, result in enumerate(batch_results, 1):
        report += f"\n## Batch {idx}\n\n"
        report += str(result)
    
    logger.info(
        "Categorization workflow complete",
        extra={"batches_processed": len(batches), "concurrency_enabled": True},
    )
    return report


async def evaluation_categorization_workflow(
    categorization_report: str,
    llm_config: QAAssistantLLMConfig
) -> EvaluationResult:
    """
    Evaluate categorization quality using LLM-as-Judge.
    
    Args:
        categorization_report: Markdown report from categorization workflow
        llm_config: LLM model configuration
    
    Returns:
        EvaluationResult with 5-point scoring
    """
    logger.info("Starting evaluation workflow")
    
    # 1. Create evaluation agent
    evaluation_agent = create_rca_evaluation_agent(
        model_name=llm_config.evaluation_model
    )
    
    # 2. Load user prompt template
    from qm_app.services.prompt_templates.jinja2_template_service import (
        Jinja2PromptTemplateService,
    )
    
    # Load user prompt template
    user_prompt_template = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file="qa_assistant_prompt/rca_evaluation.yaml",
        template_name="rca-evaluation-user",
        context={"categorization_summary": categorization_report},
    )
    
    # 3. Run LLM-as-Judge evaluation
    from qm_app.services.shared import StdioRedirectContext
    
    with StdioRedirectContext():
        result = await Runner.run(evaluation_agent, user_prompt_template)
    
    logger.info("Evaluation workflow complete", extra={
        "total_score": result.final_output.total_score,
        "checkpoints": len(result.final_output.checkpoints)
    })
    
    return result.final_output


# =============================================================================
# Main Pipeline Entry Point
# =============================================================================


async def run_rca_categorization_pipeline(
    resolved_start: Optional[str] = None,
    resolved_end: Optional[str] = None
) -> Path:
    """
    Main entry point for RCA categorization pipeline.
    
    This workflow:
    1. Loads configuration from YAML
    2. Fetches RCA defects from Jira
    3. Categorizes defects using RCACategorizeAgent
    4. Optionally evaluates categorization quality (if enable_evaluation=True)
    5. Saves markdown report to outputs directory
    
    Args:
        resolved_start: Override start date (YYYY-MM-DD)
        resolved_end: Override end date (YYYY-MM-DD)
    
    Returns:
        Path to generated MD report
    
    Django/Celery Integration Note:
        This function should be wrapped in a Celery task for async execution
        when called from Django API views. The task should:
        - Accept resolved_start and resolved_end as parameters
        - Return task ID for status tracking
        - Handle task failures and retries
        - Store results in task backend for retrieval
    
    Example (API view):
        @api_view(['POST'])
        def categorize_rca(request):
            task = run_rca_categorization_pipeline_task.delay(
                resolved_start=request.data.get('resolved_start'),
                resolved_end=request.data.get('resolved_end')
            )
            return Response({'task_id': task.id})
    """
    logger.info("Starting RCA categorization pipeline")
    
    # 1. Load configuration
    config_service = get_config_service()
    jira_config = QAAssistantJiraConfig.from_config(config_service)
    batch_config = QAAssistantBatchConfig.from_config(config_service)
    llm_config = QAAssistantLLMConfig.from_config(config_service)
    output_config = QAAssistantOutputConfig.from_config(config_service)
    obs_config = QAAssistantObservabilityConfig.from_config(config_service)
    eval_config = QAAssistantEvaluationConfig.from_config(config_service)
    
    # 2. Setup Langfuse if DEBUG=True
    if obs_config.enable_langfuse_on_debug and settings.DEBUG:
        logger.info("Langfuse tracing enabled (DEBUG=True)")
        
        # Load Langfuse configuration from Django settings
        from qm_app.services.qa_service.qa_assistant_agent.models.config_models import LangfuseConfig
        from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
        from langfuse import get_client
        
        langfuse_config = LangfuseConfig.from_django_settings()
        
        # Initialize OpenAI Agents instrumentation
        OpenAIAgentsInstrumentor().instrument()
        
        # Initialize Langfuse client
        langfuse = get_client()
        
        logger.info("Langfuse instrumentation initialized", extra={
            "base_url": langfuse_config.base_url
        })
    
    # 3. Calculate date range
    if not resolved_start or not resolved_end:
        resolved_start, resolved_end = calculate_date_range(
            jira_config.default_resolved_start_offset_days,
            jira_config.default_resolved_end_offset_days
        )
    
    logger.info(f"Date range: {resolved_start} to {resolved_end}")
    
    # 4. Build JQL
    jql = build_jql_from_template(
        jira_config.jql_template,
        resolved_start,
        resolved_end
    )
    
    # 5. Execute workflows
    issues = await fetch_issue_workflow(
        jql, 
        jira_config.max_issues_to_analyze, 
        jira_config.latest_status_field_id
    )
    
    categorization_report = await categorization_workflow(
        issues, 
        batch_config, 
        llm_config, 
        output_config
    )
    
    # 6. Conditional evaluation
    if eval_config.enable_evaluation:
        logger.info("Evaluation enabled, running LLM-as-Judge")
        evaluation = await evaluation_categorization_workflow(
            categorization_report, 
            llm_config
        )
        
        # Append evaluation to report
        categorization_report += "\n\n---\n\n## Evaluation Results\n\n"
        categorization_report += f"**Total Score**: {evaluation.total_score}/25\n\n"
        categorization_report += str(evaluation)
    else:
        logger.info("Evaluation disabled (enable_evaluation=False)")
    
    # 7. Save report
    output_config.output_directory.mkdir(parents=True, exist_ok=True)
    output_path = output_config.output_directory / generate_output_filename(
        output_config.filename_prefix,
        datetime.now()
    )
    
    output_path.write_text(categorization_report)
    logger.info(f"Report saved to {output_path}")
    
    return output_path


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "run_rca_categorization_pipeline",
    "fetch_issue_workflow",
    "categorization_workflow",
    "evaluation_categorization_workflow",
]
```

---

## 9. Django API Integration (High-Level)

### 9.1 Celery Task Wrapper (Conceptual)

```python
# File: qm_app/tasks/qa_service_tasks.py (Future)

"""
Celery tasks for RCA categorization workflows.

NOTE: This is a high-level design only. Detailed implementation TBD.
"""

from celery import shared_task
from pathlib import Path
from typing import Optional


@shared_task(bind=True, max_retries=3)
def run_rca_categorization_pipeline_task(
    self,
    resolved_start: Optional[str] = None,
    resolved_end: Optional[str] = None
) -> str:
    """
    Celery task wrapper for RCA categorization pipeline.
    
    Args:
        resolved_start: Override start date (YYYY-MM-DD)
        resolved_end: Override end date (YYYY-MM-DD)
    
    Returns:
        String path to generated report
    
    Raises:
        Retries task on failure (max 3 retries)
    """
    try:
        # Import here to avoid circular dependencies
        from qm_app.services.qa_service.qa_assistant_agent.workflows.rca_categorization_workflow import (
            run_rca_categorization_pipeline
        )
        
        # Run async workflow using Django's async_to_sync utility
        # This avoids manual event loop management which is not recommended in Django
        from asgiref.sync import async_to_sync
        
        output_path = async_to_sync(run_rca_categorization_pipeline)(
            resolved_start, 
            resolved_end
        )
        
        return str(output_path)
    
    except Exception as exc:
        # Retry on failure
        raise self.retry(exc=exc, countdown=60)  # Retry after 60 seconds
```

### 9.2 Django API View (Conceptual)

```python
# File: qm_app/api/views/qa_assistant/qa_assistant_views.py (Future)

"""
API views for QA Assistant RCA categorization.

NOTE: This is a high-level design only. Detailed implementation TBD.
"""

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status


@api_view(['POST'])
def categorize_rca_defects(request):
    """
    Trigger RCA categorization workflow asynchronously.
    
    Request Body:
        {
            "resolved_start": "2025-12-01",  # Optional
            "resolved_end": "2025-12-07"     # Optional
        }
    
    Response:
        {
            "task_id": "abc123...",
            "status": "PENDING"
        }
    
    Status Endpoint:
        GET /api/qa-assistant/rca-categorize/status/{task_id}
    """
    # Import task
    from qm_app.services.qa_service.qa_assistant_agent.tasks import (
        run_rca_categorization_pipeline_task
    )
    
    # Extract parameters
    resolved_start = request.data.get('resolved_start')
    resolved_end = request.data.get('resolved_end')
    
    # Trigger Celery task
    task = run_rca_categorization_pipeline_task.delay(
        resolved_start=resolved_start,
        resolved_end=resolved_end
    )
    
    return Response({
        'task_id': task.id,
        'status': 'PENDING'
    }, status=status.HTTP_202_ACCEPTED)


@api_view(['GET'])
def get_rca_categorization_status(request, task_id):
    """
    Get status of RCA categorization task.
    
    Response:
        {
            "task_id": "abc123...",
            "status": "SUCCESS" | "PENDING" | "FAILURE",
            "result": "/path/to/report.md"  # If SUCCESS
        }
    """
    from celery.result import AsyncResult
    
    task_result = AsyncResult(task_id)
    
    response = {
        'task_id': task_id,
        'status': task_result.status,
    }
    
    if task_result.successful():
        response['result'] = task_result.result
    elif task_result.failed():
        response['error'] = str(task_result.info)
    
    return Response(response)
```

---

## 10. Cross-Cutting Concerns Integration

### 10.1 Logging Strategy

```python
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)

# Usage in functions
logger.info("Starting fetch_issue_workflow", extra={"jql": jql[:100]})
logger.debug("Fetched issues", extra={"count": len(issues)})
logger.error("Batch failed", extra={"batch_number": batch_num, "error": str(e)})
```

### 10.2 Retry Strategy

```python
from qm_app.utils.retry import create_retry_decorator

retry_llm_call = create_retry_decorator(
    max_attempts=3,
    initial_wait=1.0,
    max_wait=30.0,
    exception_types=(Exception,)
)

@retry_llm_call
async def process_batch_with_retry(batch, ...):
    """Process single batch with retry on failure."""
    pass
```

### 10.3 Cache Strategy (Future Enhancement)

```python
# NOTE: Caching is NOT currently integrated into the workflow implementation.
# This section describes a potential future optimization for caching Jira issue fetches.
# Integration would require:
# 1. Cache key generation based on JQL + date range
# 2. Serialization/deserialization of RCAIssue objects
# 3. Cache invalidation strategy (time-based or event-based)
# 4. Cache warming for frequently-accessed date ranges

from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_cache_key
)
from typing import List, Callable
from qm_app.services.qa_service.qa_assistant_agent.models.rca_models import RCAIssue


async def fetch_or_compute_issues(
    jql: str,
    max_issues: int,
    latest_status_field_id: str,
    fetcher_fn: Callable,
) -> List[RCAIssue]:
    """
    Fetch-or-compute pattern for issue caching (Future Enhancement).
    
    Args:
        jql: JQL query string (used in cache key)
        max_issues: Maximum issues to fetch
        latest_status_field_id: Custom field ID
        fetcher_fn: Async function to fetch issues if cache miss
    
    Returns:
        List of RCAIssue objects from cache or fresh fetch
    
    Cache Strategy:
        - Key: hash(jql + max_issues + field_id)
        - TTL: 3600 seconds (1 hour)
        - Invalidation: Time-based (no manual invalidation)
    """
    cache_key = generate_cache_key("rca_issues", jql, max_issues, latest_status_field_id)
    
    # Try cache first
    cached = safe_cache_get(cache_key)
    if cached:
        logger.info(f"Cache HIT for {cache_key[:20]}...")
        return cached
    
    # Cache miss - fetch and store
    logger.info(f"Cache MISS for {cache_key[:20]}...")
    result = await fetcher_fn(jql, max_issues, latest_status_field_id)
    safe_cache_set(cache_key, result, timeout=3600)
    
    return result


# Example integration (not currently used):
# issues = await fetch_or_compute_issues(
#     jql, max_issues, latest_status_field_id, fetch_issue_workflow
# )
```

---

## 11. Test Strategy

### 11.1 Test Cases

| Case Type | Test Case | Description |
|-----------|-----------|-------------|
| **Happy Path** | `test_fetch_issues_success` | Fetch issues with valid JQL in single query |
| **Happy Path** | `test_categorization_single_batch` | Categorize <10 issues |
| **Happy Path** | `test_categorization_multi_batch` | Categorize >10 issues in batches |
| **Happy Path** | `test_categorization_concurrency` | Verify concurrent batch processing with timing assertions |
| **Happy Path** | `test_evaluation_all_checkpoints` | Evaluate with all 5 checkpoints |
| **Happy Path** | `test_evaluation_disabled` | Skip evaluation when `enable_evaluation=False` |
| **Negative** | `test_fetch_issues_empty_result` | Handle empty JQL results |
| **Negative** | `test_batch_retry_on_failure` | Retry failed batch (not entire job) |
| **Negative** | `test_weaviate_save_retry` | Retry Weaviate save on error |
| **Performance** | `test_fetch_no_n_plus_one` | Verify single API call for issue fetching |
| **Performance** | `test_batch_concurrency_limit` | Verify semaphore respects max_concurrent_batches |
| **Edge Case** | `test_date_range_boundary` | Yesterday/today boundary calculation |
| **Edge Case** | `test_batch_size_exactly_10` | Exactly 10 issues (no split) |
| **Edge Case** | `test_langfuse_disabled_production` | Langfuse off when DEBUG=False |
| **Agent** | `test_agent_creation` | Agent factory creates valid agent |
| **Agent** | `test_agent_weaviate_tools` | Agent has Weaviate tools attached |
| **Utils** | `test_calculate_date_range` | Date range calculation edge cases |
| **Utils** | `test_chunk_issues` | Batch chunking with various sizes |
| **Utils** | `test_extract_text_content` | MCP response parsing helper function |

### 11.2 Test File Structure

```
qm_app/services/qa_service/qa_assistant_agent/tests/
├── test_rca_categorization_workflow.py
├── test_rca_categorize_agent.py
├── test_config_models.py
├── test_utils/
│   ├── test_date_utils.py
│   ├── test_jql_utils.py
│   ├── test_batch_utils.py
│   └── test_report_utils.py
└── conftest.py
```

---

## 12. Verification

### 12.1 Manual Verification

```bash
# Activate venv
source .venv/bin/activate

# Run workflow with default dates (yesterday to today)
python -m qm_app.services.qa_service.qa_assistant_agent.workflows.rca_categorization_workflow

# Run with custom date range
python -m qm_app.services.qa_service.qa_assistant_agent.workflows.rca_categorization_workflow \
    --resolved-start 2025-12-01 --resolved-end 2025-12-07
```

### 12.2 Automated Verification

```bash
# Run unit tests
pytest qm_app/services/qa_service/qa_assistant_agent/tests/ -v

# Run with coverage
pytest qm_app/services/qa_service/qa_assistant_agent/tests/ \
    --cov=qm_app.services.qa_service.qa_assistant_agent

# Run specific test categories
pytest qm_app/services/qa_service/qa_assistant_agent/tests/test_utils/ -v
```

---

## 13. File Structure Summary

```
config/
└── qa_assistant_service.yaml              # Configuration (with enable_evaluation flag)

qm_app/services/prompt_templates/prompt_template_files/qa_assistant_prompt/
├── rca_categorization.yaml                # Categorization prompts
└── rca_evaluation.yaml                    # LLM-as-Judge prompts

qm_app/tasks/
├── rca_categorization_task.py           # Celery task for RCA categorization

qm_app/services/qa_service/qa_assistant_agent/
├── docs/
│   └── 4_RCA_CATEGORIZATION_TDD_PLAN.md  # This document
├── outputs/                               # Generated reports
├── models/
│   ├── rca_models.py                     # Pydantic models
│   └── config_models.py                  # Dataclass configs
├── utils/                                 # Pure helper functions
│   ├── __init__.py
│   ├── date_utils.py                     # Date calculation utilities
│   ├── jql_utils.py                      # JQL construction utilities
│   ├── batch_utils.py                    # Batch processing utilities
│   └── report_utils.py                   # Report generation utilities
├── agents/
│   ├── __init__.py
│   └── rca_categorize_agent.py           # RCA Categorize Agent (OpenAI SDK)
├── workflows/
│   ├── __init__.py
│   └── rca_categorization_workflow.py    # Main workflow orchestrator
├                           
└── tests/
    ├── conftest.py
    ├── test_rca_categorization_workflow.py
    ├── test_rca_categorize_agent.py
    ├── test_config_models.py
    └── test_utils/
        ├── test_date_utils.py
        ├── test_jql_utils.py
        ├── test_batch_utils.py
        └── test_report_utils.py

qm_app/api/views/qa_assistant/                          # Django API views (future)
└── qa_assistant_views.py                 # RCA categorization API endpoints
```

---

## 14. Dependencies

### 14.1 Core Dependencies

- `agents` (OpenAI Agent SDK) - Agent framework
- `Jinja2PromptTemplateService` - Prompt loading
- `ConfigurationService` - Config loading
- `JiraSearchService` - Jira search
- `create_atlassian_mcp` - MCP Atlassian client
- `SimpleModelFactory` - LLM model creation
- `WeaviateService` - Weaviate client
- `ensure_openai_client_initialized` - OpenAI client setup

### 14.2 New Dependencies

- `Runner` (from `agents`) - Agent execution
- `create_batch_insert_documents_tool` - Weaviate batch insert
- `create_create_collection_tool` - Weaviate collection creation

---

## 15. Migration Notes

### 15.1 Changes from v1.0

1. **Agent-Based Architecture**: Moved from direct LLM calls to OpenAI Agent SDK pattern
2. **Utils Organization**: Extracted helper functions to dedicated utils modules
3. **Conditional Evaluation**: Added `enable_evaluation` flag in config
4. **Django Integration**: Added high-level design for API/Celery integration
5. **Tool Integration**: Agent now uses Weaviate tools directly

### 15.2 Benefits of Refactoring

- **Modularity**: Agent, workflow, and utils are clearly separated
- **Testability**: Pure functions in utils are easy to unit test
- **Reusability**: Agent can be used in different workflows
- **Maintainability**: Clear separation of concerns
- **Extensibility**: Easy to add new agents or workflows
- **API-Ready**: High-level design for Django/Celery integration

---

## 16. Next Steps

1. **User Approval**: Review and approve this refactored design
2. **Implementation**: Follow skeleton code structure
3. **Testing**: Implement test cases for agent, workflow, and utils
4. **Integration**: Connect to existing QA Assistant Agent infrastructure
5. **API Development**: Detailed design and implementation of Django/Celery integration (future)

---

*Document generated following TDD Architect workflow.*
*Refactored to use OpenAI Agent SDK pattern with dedicated agent architecture.*
