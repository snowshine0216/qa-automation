# TDD Design: Phase 4 - Classification (Optional)

> **TDD Design Document** - Created: 2026-01-19
> 
> This document provides the comprehensive TDD design for Phase 4: Classification (Optional).
> **Status**: 🔲 TODO - Design Complete, Implementation Pending

---

## 1. Overview

### 1.1 Phase Purpose

Phase 4 is an **optional optimization phase** triggered when the defect count reaches the `categorize_threshold` (default: 20). It performs two-phase classification:

1. **Schema Generation**: Analyze defect titles to generate a fixed category schema
2. **Category Assignment**: Assign each defect to a category using the fixed schema

This creates an `IssueCategoryPlan` that groups defects logically, enabling:
- Organized reporting by category
- Parallel processing of categories in downstream phases
- Better cognitive load management for QA engineers reviewing large reports

### 1.2 Control Flow Diagram

```mermaid
graph TD
    subgraph "Phase 4: Classification - Optional"
        ContextResult[BatchDefectContextResult] --> CountCheck{count >= threshold?}
        CountCheck -->|No| SkipClassify[Skip to Phase 3.5]
        CountCheck -->|Yes| ExtractTitles[Extract defect titles]
        
        ExtractTitles --> SampleCheck{count > sample_threshold?}
        SampleCheck -->|Yes| Sample[Sample representative titles]
        SampleCheck -->|No| AllTitles[Use all titles]
        
        Sample --> SchemaGen[generate_category_schema]
        AllTitles --> SchemaGen
        
        SchemaGen --> SchemaAgent[CategorySchemaAgent]
        SchemaAgent --> Schema[CategorySchema]
        
        Schema --> BatchCheck{count > batch_size?}
        BatchCheck -->|Yes| BatchAssign[Batch assignment]
        BatchCheck -->|No| SingleAssign[Single assignment call]
        
        BatchAssign --> AssignAgent[CategoryAssignmentAgent × N batches]
        SingleAssign --> AssignAgent
        
        AssignAgent --> MergePlan[Merge batch results]
        MergePlan --> CategoryPlan[IssueCategoryPlan]
        CategoryPlan --> UpdateContext[ctx = replace(ctx, category_plan=plan)]
        UpdateContext --> NextPhase[Phase 3.5: Analyze]
    end
```

### 1.3 Design Principles

| Principle | Application |
|:----------|:------------|
| **Optional Optimization** | Only runs when defect count reaches threshold; graceful degradation if fails |
| **Two-Phase Schema Lock** | Schema generated once from titles, then locked for all assignments |
| **Sampling for Scale** | Sample titles if count exceeds `schema_sample_threshold` |
| **Batched Assignment** | Batch defects if count exceeds `classification_batch_size` |
| **Functional Style** | Pure functions where possible, side effects isolated |
| **Immutability** | `CategorySchema` and `ClassifyResult` are frozen |

### 1.4 Key Configuration Values

| Config Key | Default | Description |
|:-----------|:--------|:------------|
| `categorize_threshold` | 20 | Minimum defects to trigger classification |
| `schema_sample_threshold` | 200 | Max titles before sampling for schema generation |
| `classification_batch_size` | 100 | Max items per category assignment batch |
| `classify_max_concurrency` | 5 | Max concurrent batch assignment LLM requests |

---

## 2. Architecture

### 2.1 Module Structure

```
qm_app/services/qa_service/qa_defects_service/
├── orchestration/
│   └── phase_classify.py              # UPDATE: Implement classification logic
├── sub_agents/
│   ├── category_schema_agent.py       # NEW: CategorySchemaAgent factory
│   └── category_assignment_agent.py   # NEW: CategoryAssignmentAgent factory
├── models/
│   ├── qa_defects_orchestration_models.py  # UPDATE: Add CategorySchema model
│   └── qa_defects_config_models.py    # EXISTING: Contains QADefectsOrchestrationConfig
└── tests/
    └── test_phase_classify.py         # NEW: Phase 4 unit tests

qm_app/services/prompt_templates/prompt_template_files/
└── qa_defects_classify.yaml           # NEW: Jinja2 prompt templates (centralized location)
```

### 2.2 Component Diagram

```mermaid
graph LR
    subgraph "Phase 4 Components"
        PC[phase_classify.py] --> CSA[category_schema_agent.py]
        PC --> CAA[category_assignment_agent.py]
        CSA --> Prompt[prompt_template_files/qa_defects_classify.yaml]
        CAA --> Prompt
        CSA --> Schema[CategorySchema]
        CAA --> Plan[IssueCategoryPlan]
        PC --> Config[QADefectsOrchestrationConfig]
    end
    
    subgraph "Dependencies"
        CSA --> OAI[OpenAI Agents SDK]
        CAA --> OAI
        CSA --> Jinja[Jinja2PromptTemplateService]
        CAA --> Jinja
        PC --> Logger[app_logger]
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

### 3.2 NEW: CategorySchema Model

> **DESIGN DECISION**: `CategorySchema` is the output of schema generation phase.
> It defines a fixed set of categories that MUST be used consistently across all assignment batches.

**File**: `models/qa_defects_orchestration_models.py` (ADD)

```python
class CategoryDefinition(BaseModel):
    """
    A single category definition in the schema.
    
    Provides clear criteria for category membership to ensure consistent assignment.
    """
    name: str = Field(..., description="Category name (e.g., 'State Management', 'API Issues')")
    description: str = Field(..., description="What types of issues belong in this category")
    keywords: List[str] = Field(
        default_factory=list,
        description="Keywords/phrases that indicate membership in this category"
    )
    priority: int = Field(
        default=0,
        description="Processing priority (lower = higher priority). Used for ordering in reports."
    )

    def matches_keywords(self, text: str) -> bool:
        """Check if text contains any of the category keywords (case-insensitive)."""
        text_lower = text.lower()
        return any(kw.lower() in text_lower for kw in self.keywords)


class CategorySchema(BaseModel):
    """
    Schema defining all categories for defect classification.
    
    Generated by CategorySchemaAgent from defect titles.
    MUST be used consistently for all assignment batches.
    
    Design Reference: docs/8_TDD_PHASE_4_CLASSIFY.md
    """
    categories: List[CategoryDefinition] = Field(
        ...,
        description="List of category definitions",
        min_length=2,  # At least 2 categories to be useful
        max_length=10  # Cap to prevent over-categorization
    )
    schema_rationale: str = Field(
        ...,
        description="Explanation of how categories were derived from the defect titles"
    )
    total_titles_analyzed: int = Field(
        default=0,
        description="Number of titles used to generate this schema"
    )
    
    @property
    def category_count(self) -> int:
        """Number of categories in schema."""
        return len(self.categories)
    
    @property
    def category_names(self) -> List[str]:
        """List of all category names."""
        return [c.name for c in self.categories]
    
    def get_category_by_name(self, name: str) -> Optional[CategoryDefinition]:
        """Find category by name (case-insensitive)."""
        name_lower = name.lower()
        return next(
            (c for c in self.categories if c.name.lower() == name_lower),
            None
        )
    
    def get_ordered_categories(self) -> List[CategoryDefinition]:
        """Get categories ordered by priority."""
        return sorted(self.categories, key=lambda c: c.priority)
    
    def to_assignment_context(self) -> str:
        """
        Format schema for use in assignment agent prompt.
        
        Returns a string describing all categories for the LLM to use
        when assigning defects to categories.
        """
        lines = ["Available Categories:"]
        for i, cat in enumerate(self.categories, 1):
            lines.append(f"\n{i}. **{cat.name}**")
            lines.append(f"   - Description: {cat.description}")
            if cat.keywords:
                lines.append(f"   - Keywords: {', '.join(cat.keywords)}")
        return "\n".join(lines)
```

### 3.3 Existing: IssueCategoryBucket and IssueCategoryPlan

```python
# From qa_defects_orchestration_models.py - Already implemented
class IssueCategoryBucket(BaseModel):
    """A single category bucket from upfront categorization."""
    category_name: str = Field(..., description="Category name")
    issue_keys: List[str] = Field(..., description="Issue keys in this category")
    rationale: str = Field(..., description="Why these issues belong together")
    priority_order: int = Field(0, description="Processing priority")

    @property
    def issue_count(self) -> int:
        return len(self.issue_keys)


class IssueCategoryPlan(BaseModel):
    """Output of classification phase - categorization plan for defects."""
    buckets: List[IssueCategoryBucket] = Field(..., description="Category buckets")
    total_issues: int = Field(0, description="Total issues across all buckets")

    def get_bucket_by_name(self, name: str) -> Optional[IssueCategoryBucket]:
        return next((b for b in self.buckets if b.category_name == name), None)

    def get_ordered_buckets(self) -> List[IssueCategoryBucket]:
        return sorted(self.buckets, key=lambda b: b.priority_order)

    @classmethod
    def from_buckets(cls, buckets: List[IssueCategoryBucket]) -> 'IssueCategoryPlan':
        total = sum(bucket.issue_count for bucket in buckets)
        return cls(buckets=buckets, total_issues=total)
```

### 3.4 Phase Result: ClassifyResult (Existing - Update Docstring)

```python
# From orchestration/phase_classify.py - Already implemented
@dataclass(frozen=True)
class ClassifyResult:
    """
    Result of classification phase.
    
    Immutable dataclass containing:
    - success: Whether the phase completed (even with graceful degradation)
    - category_plan: IssueCategoryPlan if classification was performed
    - should_classify: Whether classification was actually performed
    - schema: CategorySchema used (for debugging/auditing)
    - error: Error message if graceful degradation occurred
    """
    success: bool
    category_plan: Optional[IssueCategoryPlan] = None
    should_classify: bool = False
    schema: Optional[CategorySchema] = None  # NEW: Include schema for transparency
    error: Optional[str] = None
```

---

## 4. Agent Designs

### 4.1 CategorySchemaAgent

#### 4.1.1 Agent Specification

| Attribute | Value |
|:----------|:------|
| **Name** | `CategorySchemaAgent` |
| **Model** | `QADefectsLLMConfig.categorize_model` (gpt-4o) |
| **Temperature** | `0` (deterministic) |
| **Output Type** | `CategorySchema` (structured output) |
| **Tools** | None (pure analysis, no tool calls) |
| **Instructions** | Jinja2 template from `qa_defects_classify.yaml` |

#### 4.1.2 Agent Factory Function

**File**: `sub_agents/category_schema_agent.py`

```python
"""
Category Schema Agent

Generates a CategorySchema from defect titles.
Uses OpenAI Agents SDK with structured output.

This agent:
- Analyzes defect titles to identify thematic categories
- Generates 2-10 categories with clear descriptions and keywords
- Returns a fixed schema to be used for all assignment batches

Design Reference: docs/8_TDD_PHASE_4_CLASSIFY.md
"""

from agents import Agent, ModelSettings

from qm_app.services.configuration_service import get_config_service
from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsLLMConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    CategorySchema,
)
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
    ensure_openai_client_initialized,
)


PROMPT_FILE = "qa_defects_classify.yaml"
SCHEMA_SYSTEM_TEMPLATE = "category-schema-system"
SCHEMA_USER_TEMPLATE = "category-schema-user"


def create_category_schema_agent() -> Agent:
    """
    Factory function to create a CategorySchemaAgent.
    
    The agent:
    - Uses QADefectsLLMConfig.categorize_model for LLM
    - Loads system prompt from Jinja2 template
    - Outputs structured CategorySchema
    - Has no tools (pure analysis)
    
    Returns:
        Agent configured for category schema generation with CategorySchema output type.
    """
    ensure_openai_client_initialized()
    
    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)
    
    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=SCHEMA_SYSTEM_TEMPLATE,
        context={},
    )
    
    return Agent(
        name="CategorySchemaAgent",
        instructions=system_instructions,
        model=llm_config.categorize_model,
        output_type=CategorySchema,
        model_settings=ModelSettings(temperature=0),
    )


def render_schema_user_message(titles: List[str]) -> str:
    """
    Render the user message template with defect titles.
    
    Args:
        titles: List of defect titles to analyze
        
    Returns:
        Rendered user message string
    """
    # Format titles as numbered list
    titles_text = "\n".join(f"{i+1}. {title}" for i, title in enumerate(titles))
    
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=SCHEMA_USER_TEMPLATE,
        context={
            "titles": titles_text,
            "title_count": len(titles),
        },
    )


__all__ = [
    "create_category_schema_agent",
    "render_schema_user_message",
    "PROMPT_FILE",
    "SCHEMA_SYSTEM_TEMPLATE",
    "SCHEMA_USER_TEMPLATE",
]
```

### 4.2 CategoryAssignmentAgent

#### 4.2.1 Agent Specification

| Attribute | Value |
|:----------|:------|
| **Name** | `CategoryAssignmentAgent` |
| **Model** | `QADefectsLLMConfig.categorize_model` (meta-llama/llama-3.3-70b-instruct) |
| **Temperature** | `0` (deterministic) |
| **Output Type** | `IssueCategoryPlan` (structured output) |
| **Tools** | None (pure analysis, no tool calls) |
| **Instructions** | Jinja2 template from `qa_defects_classify.yaml` |

#### 4.2.2 Agent Factory Function

**File**: `sub_agents/category_assignment_agent.py`

```python
"""
Category Assignment Agent

Assigns defects to categories using a fixed CategorySchema.
Uses OpenAI Agents SDK with structured output.

This agent:
- Receives a fixed CategorySchema that MUST be used consistently
- Assigns each defect to exactly one category
- Returns IssueCategoryPlan with categorized issue keys

Design Reference: docs/8_TDD_PHASE_4_CLASSIFY.md
"""

from typing import List

from agents import Agent, ModelSettings

from qm_app.services.configuration_service import get_config_service
from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsLLMConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    CategorySchema,
    IssueCategoryPlan,
)
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
    ensure_openai_client_initialized,
)


PROMPT_FILE = "qa_defects_classify.yaml"
ASSIGN_SYSTEM_TEMPLATE = "category-assignment-system"
ASSIGN_USER_TEMPLATE = "category-assignment-user"


def create_category_assignment_agent(schema: CategorySchema) -> Agent:
    """
    Factory function to create a CategoryAssignmentAgent.
    
    The agent:
    - Uses QADefectsLLMConfig.categorize_model for LLM
    - Loads system prompt with embedded CategorySchema (fixed categories)
    - Outputs structured IssueCategoryPlan
    - Has no tools (pure assignment)
    
    Args:
        schema: CategorySchema that MUST be used for all assignments
        
    Returns:
        Agent configured for category assignment with IssueCategoryPlan output type.
    """
    ensure_openai_client_initialized()
    
    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)
    
    # Embed schema in system instructions
    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=ASSIGN_SYSTEM_TEMPLATE,
        context={
            "schema_context": schema.to_assignment_context(),
            "category_names": schema.category_names,
        },
    )
    
    return Agent(
        name="CategoryAssignmentAgent",
        instructions=system_instructions,
        model=llm_config.categorize_model,
        output_type=IssueCategoryPlan,
        model_settings=ModelSettings(temperature=0),
    )


def render_assignment_user_message(
    defects: List[dict],  # List of {"issue_key": str, "title": str}
) -> str:
    """
    Render the user message template with defects to assign.
    
    Args:
        defects: List of dicts with issue_key and title
        
    Returns:
        Rendered user message string
    """
    import json
    defects_json = json.dumps(defects, indent=2)
    
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=ASSIGN_USER_TEMPLATE,
        context={
            "defects_json": defects_json,
            "defect_count": len(defects),
        },
    )


__all__ = [
    "create_category_assignment_agent",
    "render_assignment_user_message",
    "PROMPT_FILE",
    "ASSIGN_SYSTEM_TEMPLATE",
    "ASSIGN_USER_TEMPLATE",
]
```

---

## 5. Prompt Template Design

**File**: `qm_app/services/prompt_templates/prompt_template_files/qa_defects_classify.yaml`

```yaml
# QA Defects Phase 4 - Classification Prompt Templates
# Purpose: Two-phase classification for large defect lists
# Uses Jinja2 templating for conditional rendering
#
# DESIGN DECISIONS (v1.0):
# - Schema generation: Analyze titles to generate 2-10 thematic categories
# - Category assignment: Use fixed schema for consistent categorization
# - Priority ordering: Lower priority number = higher importance
#
# Design Reference: docs/8_TDD_PHASE_4_CLASSIFY.md

prompt-templates:
  description: Classification prompts for QA Defects Phase 4 Category Generation and Assignment
  version: "1.0"

content:
  # =========================================================================
  # Schema Generation Prompts
  # =========================================================================
  
  - name: category-schema-system
    description: System prompt for CategorySchemaAgent - generates category schema from defect titles
    version: "1.0"
    variables:
      required: []
      optional: []
    template: |
      You are a Senior QA Analyst specializing in defect categorization and triage.
      
      Your task is to analyze a list of defect titles and generate a CategorySchema 
      that groups them into logical, actionable categories.
      
      ## Guidelines for Category Generation
      
      ### Category Quality Criteria
      - **Distinct**: Each category should be clearly distinguishable from others
      - **Balanced**: Avoid categories with only 1-2 items OR 80%+ of all items
      - **Actionable**: Category names should help QA prioritize testing efforts
      - **Domain-Aligned**: Use terminology relevant to the product/codebase
      
      ### Category Count
      - Minimum: 2 categories (below this, categorization adds no value)
      - Maximum: 10 categories (above this, cognitive load increases)
      - Target: 3-6 categories for most defect sets
      
      ### Category Priority Rules
      - priority=0: Highest priority (e.g., Security, Critical Functionality)
      - priority=1-2: High priority (e.g., Core Features, Data Integrity)
      - priority=3-5: Medium priority (e.g., UI/UX, Performance)
      - priority=6-9: Lower priority (e.g., Minor Enhancements, Documentation)
      
      ### Output Format
      Return a CategorySchema with:
      - `categories`: List of CategoryDefinition objects (2-10 items)
        - `name`: Clear, concise category name
        - `description`: What types of issues belong in this category
        - `keywords`: Keywords/phrases that indicate category membership
        - `priority`: Processing priority (0 = highest)
      - `schema_rationale`: Explanation of how you derived these categories
      - `total_titles_analyzed`: Number of titles you analyzed

  - name: category-schema-user
    description: User prompt for CategorySchemaAgent - provides defect titles to analyze
    version: "1.0"
    variables:
      required:
        - titles
        - title_count
      optional: []
    template: |
      Analyze these {{ title_count }} defect titles and generate a CategorySchema:
      
      {{ titles }}
      
      Generate 2-10 categories that logically group these defects.
      Ensure each category is distinct, balanced, and actionable for QA prioritization.

  # =========================================================================
  # Category Assignment Prompts
  # =========================================================================
  
  - name: category-assignment-system
    description: System prompt for CategoryAssignmentAgent - assigns defects to fixed categories
    version: "1.0"
    variables:
      required:
        - schema_context
        - category_names
      optional: []
    template: |
      You are a QA Analyst assigning defects to predefined categories.
      
      ## IMPORTANT: Use Only These Categories
      
      You MUST assign each defect to EXACTLY ONE of the following categories.
      DO NOT create new categories. If a defect doesn't fit well, choose the closest match.
      
      {{ schema_context }}
      
      ## Assignment Rules
      
      1. **One Category Per Defect**: Each issue_key must appear in exactly one bucket
      2. **All Defects Assigned**: Every defect in the input must be assigned
      3. **Use Existing Categories Only**: Valid category names are: {{ category_names }}
      4. **Provide Rationale**: Briefly explain why issues belong in each bucket
      5. **Preserve Priority**: Use the priority from the schema for priority_order
      
      ## Output Format
      
      Return an IssueCategoryPlan with:
      - `buckets`: List of IssueCategoryBucket objects
        - `category_name`: MUST match one of the predefined category names exactly
        - `issue_keys`: List of issue keys assigned to this category
        - `rationale`: Brief explanation of why these issues belong together
        - `priority_order`: Same as the category's priority from the schema
      - `total_issues`: Total count of issues across all buckets

  - name: category-assignment-user
    description: User prompt for CategoryAssignmentAgent - provides defects to assign
    version: "1.0"
    variables:
      required:
        - defects_json
        - defect_count
      optional: []
    template: |
      Assign these {{ defect_count }} defects to the predefined categories:
      
      ```json
      {{ defects_json }}
      ```
      
      Remember:
      - Assign each defect to exactly ONE category
      - Use ONLY the predefined category names
      - All {{ defect_count }} defects must be assigned
```

---

## 6. Implementation Design

### 6.1 Title Extraction (Pure Function)

```python
def extract_defect_titles(context_items: List[DefectContextItem]) -> List[str]:
    """
    Extract issue titles from defect context items.
    
    Pure function that filters successful items and extracts titles.
    
    Args:
        context_items: List of DefectContextItem from Phase 3
        
    Returns:
        List of issue titles (summary field)
    """
    return [
        item.issue.summary
        for item in context_items
        if item.success and item.issue and item.issue.summary
    ]
```

### 6.2 Title Sampling (Pure Function)

```python
import random


def sample_titles_for_schema(
    titles: List[str],
    sample_threshold: int,
    seed: int = 42,
) -> List[str]:
    """
    Sample representative titles if count exceeds threshold.
    
    Uses stratified sampling to ensure diversity:
    1. Take first 10% (recent/important items)
    2. Take last 10% (recent items)
    3. Random sample from middle 80%
    
    Pure function with deterministic seed for reproducibility.
    
    Args:
        titles: All defect titles
        sample_threshold: Max titles before sampling
        seed: Random seed for reproducibility
        
    Returns:
        Sampled titles if count > threshold, otherwise all titles
    """
    if len(titles) <= sample_threshold:
        return titles
    
    random.seed(seed)
    
    # Stratified sampling
    first_10_pct = max(1, sample_threshold // 10)
    last_10_pct = max(1, sample_threshold // 10)
    middle_count = sample_threshold - first_10_pct - last_10_pct
    
    first_portion = titles[:first_10_pct]
    last_portion = titles[-last_10_pct:]
    middle_portion = random.sample(
        titles[first_10_pct:-last_10_pct],
        min(middle_count, len(titles) - first_10_pct - last_10_pct)
    )
    
    return first_portion + middle_portion + last_portion
```

### 6.3 Schema Generation

```python
async def generate_category_schema(
    defect_titles: List[str],
    orch_config: QADefectsOrchestrationConfig,
) -> CategorySchema:
    """
    Generate category schema from defect titles.
    
    This function:
    1. Samples titles if count > schema_sample_threshold
    2. Creates CategorySchemaAgent
    3. Runs agent to generate CategorySchema
    
    Args:
        defect_titles: List of issue titles
        orch_config: Orchestration config with sample_threshold
        
    Returns:
        CategorySchema with fixed category definitions
        
    Raises:
        Exception: If agent run fails
    """
    from agents import Runner
    from qm_app.services.qa_service.qa_defects_service.sub_agents.category_schema_agent import (
        create_category_schema_agent,
        render_schema_user_message,
    )
    
    # Sample titles if needed
    sampled_titles = sample_titles_for_schema(
        titles=defect_titles,
        sample_threshold=orch_config.schema_sample_threshold,
    )
    
    logger.info(
        f"Phase 4: Generating schema from {len(sampled_titles)} titles "
        f"(sampled from {len(defect_titles)})"
    )
    
    # Create agent and run
    agent = create_category_schema_agent()
    user_message = render_schema_user_message(sampled_titles)
    
    result = await Runner.run(agent, user_message)
    schema: CategorySchema = result.final_output
    
    # Update metadata
    schema = schema.model_copy(update={"total_titles_analyzed": len(sampled_titles)})
    
    logger.info(
        f"Phase 4: Generated schema with {schema.category_count} categories: "
        f"{schema.category_names}"
    )
    
    return schema
```

### 6.4 Defect Preparation for Assignment (Pure Function)

```python
def prepare_defects_for_assignment(
    context_items: List[DefectContextItem],
) -> List[dict]:
    """
    Prepare defects as minimal dicts for assignment agent.
    
    Pure function that extracts only issue_key and title.
    
    Args:
        context_items: List of DefectContextItem
        
    Returns:
        List of {"issue_key": str, "title": str} dicts
    """
    return [
        {
            "issue_key": item.issue.issue_key,
            "title": item.issue.summary,
        }
        for item in context_items
        if item.success and item.issue
    ]
```

### 6.5 Batch Splitting (Pure Function)

```python
def split_into_batches(
    items: List[dict],
    batch_size: int,
) -> List[List[dict]]:
    """
    Split items into batches for parallel processing.
    
    Pure function for chunking.
    
    Args:
        items: List of items to batch
        batch_size: Max items per batch
        
    Returns:
        List of batches
    """
    return [
        items[i:i + batch_size]
        for i in range(0, len(items), batch_size)
    ]
```

### 6.6 Single Batch Assignment

```python
async def assign_single_batch(
    schema: CategorySchema,
    defects: List[dict],
) -> IssueCategoryPlan:
    """
    Assign a single batch of defects to categories.
    
    Args:
        schema: Fixed category schema (MUST be same for all batches)
        defects: List of {"issue_key": str, "title": str}
        
    Returns:
        IssueCategoryPlan for this batch
        
    Raises:
        Exception: If agent run fails
    """
    from agents import Runner
    from qm_app.services.qa_service.qa_defects_service.sub_agents.category_assignment_agent import (
        create_category_assignment_agent,
        render_assignment_user_message,
    )
    
    agent = create_category_assignment_agent(schema)
    user_message = render_assignment_user_message(defects)
    
    result = await Runner.run(agent, user_message)
    return result.final_output
```

### 6.7 Batch Assignment with Bounded Concurrency

> **DESIGN UPDATE (2026-01-19)**: Added `asyncio.Semaphore` to bound concurrent LLM requests
> per review feedback. This prevents rate limiting (429 errors) and resource exhaustion.

```python
async def assign_categories_batched(
    schema: CategorySchema,
    defect_items: List[DefectContextItem],
    orch_config: QADefectsOrchestrationConfig,
) -> IssueCategoryPlan:
    """
    Assign defects to categories using fixed schema, with batching.
    
    This function:
    1. Prepares defects for assignment
    2. Splits into batches if count > classification_batch_size
    3. Runs batches in parallel with BOUNDED concurrency (using Semaphore)
    4. Merges batch results into single IssueCategoryPlan
    5. Validates merged plan against schema (strict mode)
    
    Args:
        schema: CategorySchema from generate_category_schema
        defect_items: Defect contexts to assign
        orch_config: Orchestration config with batch_size and classify_max_concurrency
        
    Returns:
        IssueCategoryPlan with all defects categorized
        
    Note:
        Concurrency is bounded by orch_config.classify_max_concurrency to prevent
        rate limiting from the LLM provider.
    """
    # Prepare defects
    defects = prepare_defects_for_assignment(defect_items)
    
    if not defects:
        return IssueCategoryPlan(buckets=[], total_issues=0)
    
    # Split into batches
    batches = split_into_batches(defects, orch_config.classification_batch_size)
    
    logger.info(
        f"Phase 4: Assigning {len(defects)} defects in {len(batches)} batch(es) "
        f"(max_concurrency={orch_config.classify_max_concurrency})"
    )
    
    # Run batch assignments
    if len(batches) == 1:
        # Single batch - no parallelism needed
        return await assign_single_batch(schema, batches[0])
    
    # Multiple batches - bounded parallel execution using Semaphore
    semaphore = asyncio.Semaphore(orch_config.classify_max_concurrency)
    
    async def bounded_assign(batch: List[dict]) -> IssueCategoryPlan:
        """Execute single batch assignment with semaphore-bounded concurrency."""
        async with semaphore:
            return await assign_single_batch(schema, batch)
    
    tasks = [bounded_assign(batch) for batch in batches]
    batch_results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Handle partial failures
    successful_results: List[IssueCategoryPlan] = []
    failed_count = 0
    
    for result in batch_results:
        if isinstance(result, IssueCategoryPlan):
            successful_results.append(result)
        elif isinstance(result, Exception):
            failed_count += 1
            logger.warning(f"Batch assignment failed: {result}")
    
    if not successful_results:
        raise Exception(f"All {len(batches)} batch assignments failed")
    
    if failed_count > 0:
        logger.warning(
            f"Phase 4: {failed_count} of {len(batches)} batch assignments failed"
        )
    
    # Merge results with schema enforcement
    return merge_category_plans(successful_results, schema)
```

### 6.8 Plan Merging with Schema Enforcement (Pure Function)

> **DESIGN UPDATE (2026-01-19)**: Added schema validation to handle schema drift.
> If LLM hallucinates a category name not in the schema, those defects are
> reassigned to "Uncategorized" bucket.

```python
def merge_category_plans(
    plans: List[IssueCategoryPlan],
    schema: Optional[CategorySchema] = None,
) -> IssueCategoryPlan:
    """
    Merge multiple IssueCategoryPlan objects into one.
    
    Combines buckets by category name, preserving priority order.
    If schema is provided, enforces strict schema compliance by reassigning
    unknown categories to "Uncategorized".
    
    Pure function for merging batch results.
    
    Args:
        plans: List of IssueCategoryPlan from batches
        schema: Optional CategorySchema for strict validation. If provided,
                any bucket with a category_name not in schema.category_names
                will be merged into an "Uncategorized" bucket.
        
    Returns:
        Single merged IssueCategoryPlan with schema-compliant categories
    """
    if not plans:
        return IssueCategoryPlan(buckets=[], total_issues=0)
    
    if len(plans) == 1 and schema is None:
        return plans[0]
    
    # Build valid category set from schema (if provided)
    valid_names = set(schema.category_names) if schema else None
    
    # Group issue_keys by category name
    category_map: Dict[str, dict] = {}
    uncategorized_keys: List[str] = []
    
    for plan in plans:
        for bucket in plan.buckets:
            # Schema enforcement: check if category is valid
            if valid_names and bucket.category_name not in valid_names:
                logger.warning(
                    f"Schema drift detected: '{bucket.category_name}' not in schema. "
                    f"Reassigning {len(bucket.issue_keys)} issues to 'Uncategorized'."
                )
                uncategorized_keys.extend(bucket.issue_keys)
                continue
            
            if bucket.category_name not in category_map:
                category_map[bucket.category_name] = {
                    "issue_keys": [],
                    "rationale": bucket.rationale,
                    "priority_order": bucket.priority_order,
                }
            category_map[bucket.category_name]["issue_keys"].extend(bucket.issue_keys)
    
    # Create merged buckets
    merged_buckets = [
        IssueCategoryBucket(
            category_name=name,
            issue_keys=data["issue_keys"],
            rationale=data["rationale"],
            priority_order=data["priority_order"],
        )
        for name, data in category_map.items()
    ]
    
    # Add "Uncategorized" bucket if there are orphaned issues
    if uncategorized_keys:
        merged_buckets.append(
            IssueCategoryBucket(
                category_name="Uncategorized",
                issue_keys=uncategorized_keys,
                rationale="Issues with hallucinated or invalid category names",
                priority_order=999,  # Lowest priority
            )
        )
    
    return IssueCategoryPlan.from_buckets(merged_buckets)
```

### 6.9 Phase Entry Point

> **DESIGN UPDATE (2026-01-19)**: Integrated `validate_category_plan` call after
> merge to enforce schema compliance and log validation warnings.

```python
async def classify_defects_phase(
    context_items: List[DefectContextItem],
) -> ClassifyResult:
    """
    Phase 4: Two-phase classification for large lists.
    
    This phase (only when count >= categorize_threshold):
    1. Extract and optionally sample defect titles
    2. Generate CategorySchema from titles
    3. Assign all defects to categories using fixed schema
    4. Validate the merged plan against schema and expected count
    
    Graceful Degradation:
    - If classification fails, return success=True with should_classify=False
    - Downstream phases can proceed without categories
    
    Args:
        context_items: Defect contexts from Phase 3
        
    Returns:
        ClassifyResult with IssueCategoryPlan if classification performed
    """
    defect_count = len(context_items)
    orch_config = _get_orchestration_config()
    
    # Check threshold
    if not orch_config.should_classify(defect_count):
        logger.info(
            f"Phase 4: Skipping classification ({defect_count} < "
            f"{orch_config.categorize_threshold} threshold)"
        )
        return ClassifyResult(success=True, should_classify=False)
    
    logger.info(
        f"Phase 4: Starting classification for {defect_count} defects"
    )
    
    try:
        # Step 1: Extract titles
        defect_titles = extract_defect_titles(context_items)
        
        if not defect_titles:
            return ClassifyResult(
                success=True,
                should_classify=False,
                error="No valid defect titles to classify",
            )
        
        # Step 2: Generate category schema
        schema = await generate_category_schema(defect_titles, orch_config)
        
        # Step 3: Assign defects to categories (with bounded concurrency)
        category_plan = await assign_categories_batched(
            schema=schema,
            defect_items=context_items,
            orch_config=orch_config,
        )
        
        # Step 4: Validate the category plan against schema
        expected_count = len([item for item in context_items if item.success])
        validation_errors = validate_category_plan(
            plan=category_plan,
            expected_count=expected_count,
            schema=schema,
        )
        
        if validation_errors:
            # Log validation warnings but don't fail - schema enforcement in merge
            # already handles unknown categories by reassigning to "Uncategorized"
            for error in validation_errors:
                logger.warning(f"Phase 4 validation warning: {error}")
        
        logger.info(
            f"Phase 4: Successfully classified {category_plan.total_issues} defects "
            f"into {len(category_plan.buckets)} categories"
        )
        
        return ClassifyResult(
            success=True,
            category_plan=category_plan,
            should_classify=True,
            schema=schema,
        )
        
    except Exception as e:
        logger.error(f"Phase 4 classification failed: {str(e)}")
        # Graceful degradation - proceed without categories
        return ClassifyResult(
            success=True,  # Allow downstream to continue
            should_classify=False,
            error=f"Classification failed: {str(e)}",
        )
```

---

## 7. Test Strategy

### 7.1 Test File Structure

```
tests/
├── test_phase_classify.py                    # Phase 4 unit tests
└── fixtures/
    └── classification_fixtures.py            # Shared test fixtures
```

### 7.2 Test Cases

#### 7.2.1 Happy Path Tests

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_extract_defect_titles_happy_path` | Extract titles from 5 context items | Returns 5 titles |
| `test_sample_titles_below_threshold` | 100 titles, threshold=200 | Returns all 100 titles |
| `test_sample_titles_above_threshold` | 500 titles, threshold=200 | Returns 200 sampled titles |
| `test_sample_titles_stratified` | Verify first/last/middle portions | Contains items from all portions |
| `test_generate_category_schema_success` | Generate schema from 30 titles | Returns CategorySchema with 2-10 categories |
| `test_assign_single_batch_success` | Assign 50 defects with schema | All defects assigned to categories |
| `test_assign_categories_batched_single` | 50 defects, batch_size=100 | Single batch, returns plan |
| `test_assign_categories_batched_multiple` | 250 defects, batch_size=100 | 3 batches merged correctly |
| `test_merge_category_plans_success` | Merge 3 plans with overlapping categories | Categories combined, counts correct |
| `test_classify_defects_phase_success` | Full phase with 25 defects | Returns ClassifyResult with plan |
| `test_classify_below_threshold_skips` | 15 defects (< 20 threshold) | should_classify=False, plan=None |

#### 7.2.2 Negative Path Tests

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_extract_defect_titles_all_failed` | All context items have success=False | Returns empty list |
| `test_generate_category_schema_agent_failure` | LLM returns error | Exception raised |
| `test_assign_single_batch_agent_failure` | Assignment LLM fails | Exception raised |
| `test_assign_categories_batched_partial_failure` | 2 of 3 batches fail | Uses 1 successful batch, logs warning |
| `test_assign_categories_batched_all_fail` | All batches fail | Exception raised |
| `test_classify_defects_phase_graceful_degradation` | Schema generation fails | success=True, should_classify=False, error set |
| `test_classify_defects_phase_no_valid_titles` | All items failed | success=True, should_classify=False |

#### 7.2.3 Edge Cases

| Test Case | Description | Expected Outcome |
|:----------|:------------|:-----------------|
| `test_extract_defect_titles_empty_list` | Empty context_items | Returns empty list |
| `test_extract_defect_titles_missing_summary` | Some items have no summary | Filters out missing summaries |
| `test_sample_titles_exact_threshold` | 200 titles, threshold=200 | Returns all 200 (not sampled) |
| `test_sample_titles_deterministic_seed` | Same seed produces same sample | Two calls return identical lists |
| `test_generate_category_schema_min_categories` | Schema has exactly 2 categories | Valid schema with 2 categories |
| `test_generate_category_schema_max_categories` | Schema has 10 categories | Valid schema with 10 categories |
| `test_assign_categories_schema_consistency` | All batches use same schema | Category names match across batches |
| `test_merge_category_plans_empty` | Empty plans list | Returns empty plan |
| `test_merge_category_plans_single` | Single plan | Returns same plan unchanged |
| `test_classify_exactly_at_threshold` | Exactly 20 defects | Classification is triggered |
| `test_classify_preserves_context_on_failure` | Phase fails | Original context unchanged |

### 7.3 Test Fixtures

```python
# tests/fixtures/classification_fixtures.py

import pytest
from typing import List
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    DefectContextItem,
    JiraContentItem,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    CategorySchema,
    CategoryDefinition,
    IssueCategoryPlan,
    IssueCategoryBucket,
)


@pytest.fixture
def sample_defect_titles() -> List[str]:
    """Generate sample defect titles for testing."""
    return [
        "Fix API timeout when fetching large datasets",
        "UI button alignment issue on mobile",
        "Database connection pool exhaustion under load",
        "Login fails intermittently with SSO",
        "Export to CSV includes incorrect date format",
        "Memory leak in state management reducer",
        "API rate limiting not applied correctly",
        "Mobile app crashes on landscape rotation",
        "Search results pagination broken",
        "User permissions not cached properly",
        "Dashboard chart renders incorrectly",
        "File upload fails for large files",
        "Email notifications delayed",
        "Session timeout not enforced",
        "Report generation takes too long",
        "Data sync between services fails",
        "Authentication token refresh broken",
        "Form validation error messages unclear",
        "API response missing required fields",
        "Background job scheduler deadlock",
    ]


@pytest.fixture
def sample_category_schema() -> CategorySchema:
    """Create sample CategorySchema for testing."""
    return CategorySchema(
        categories=[
            CategoryDefinition(
                name="API Issues",
                description="Issues related to API endpoints, timeouts, and responses",
                keywords=["API", "timeout", "endpoint", "response"],
                priority=0,
            ),
            CategoryDefinition(
                name="UI/UX Issues",
                description="Issues related to user interface and experience",
                keywords=["UI", "button", "mobile", "display", "chart"],
                priority=2,
            ),
            CategoryDefinition(
                name="Performance Issues",
                description="Issues related to system performance and resource usage",
                keywords=["slow", "memory", "load", "timeout", "performance"],
                priority=1,
            ),
            CategoryDefinition(
                name="Authentication",
                description="Issues related to login, SSO, and session management",
                keywords=["login", "SSO", "session", "auth", "token"],
                priority=0,
            ),
        ],
        schema_rationale="Categorized based on common patterns in defect titles",
        total_titles_analyzed=20,
    )


@pytest.fixture
def sample_issue_category_plan() -> IssueCategoryPlan:
    """Create sample IssueCategoryPlan for testing."""
    return IssueCategoryPlan(
        buckets=[
            IssueCategoryBucket(
                category_name="API Issues",
                issue_keys=["BCDA-001", "BCDA-002", "BCDA-003"],
                rationale="All related to API behavior",
                priority_order=0,
            ),
            IssueCategoryBucket(
                category_name="UI/UX Issues",
                issue_keys=["BCDA-004", "BCDA-005"],
                rationale="All related to user interface",
                priority_order=2,
            ),
        ],
        total_issues=5,
    )


@pytest.fixture
def sample_context_items_for_classification(sample_defect_titles) -> List[DefectContextItem]:
    """Create sample DefectContextItem list for classification testing."""
    items = []
    for i, title in enumerate(sample_defect_titles):
        items.append(
            DefectContextItem(
                issue=JiraContentItem(
                    issue_key=f"BCDA-{1000 + i}",
                    summary=title,
                    description=f"Description for {title}",
                    status="Open",
                    priority="Medium",
                    issue_link=f"https://jira.example.com/browse/BCDA-{1000 + i}",
                    comments=[],
                    pr_urls=[],
                    success=True,
                    assignee="test.user",
                    reporter="reporter.user",
                    issue_type="Bug",
                    components=[],
                    labels=[],
                ),
                related_prs=[],
                failed_pr_urls=[],
                success=True,
            )
        )
    return items


@pytest.fixture
def default_orch_config_for_classify():
    """Create QADefectsOrchestrationConfig with default values for testing."""
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
        QADefectsOrchestrationConfig,
    )
    return QADefectsOrchestrationConfig(
        categorize_threshold=20,
        schema_sample_threshold=200,
        classification_batch_size=100,
        classify_max_concurrency=5,  # NEW: Bounded concurrency for batch assignment
        analyze_max_concurrency=10,
        analyze_timeout_seconds=30,
        synthesis_chunk_size=10,
        synthesis_max_chunks=20,
        analyze_max_description_chars=2000,
        analyze_max_comments=10,
        analyze_max_pr_files=20,
    )


@pytest.fixture
def mock_category_schema_agent_response():
    """Mock response for CategorySchemaAgent."""
    return CategorySchema(
        categories=[
            CategoryDefinition(
                name="Core Functionality",
                description="Critical system functionality issues",
                keywords=["core", "critical", "main"],
                priority=0,
            ),
            CategoryDefinition(
                name="Minor Enhancements",
                description="Low-priority improvements",
                keywords=["minor", "enhancement", "improvement"],
                priority=5,
            ),
        ],
        schema_rationale="Mock schema for testing",
        total_titles_analyzed=10,
    )


@pytest.fixture
def mock_category_assignment_agent_response():
    """Mock response for CategoryAssignmentAgent."""
    return IssueCategoryPlan(
        buckets=[
            IssueCategoryBucket(
                category_name="Core Functionality",
                issue_keys=["TEST-001", "TEST-002"],
                rationale="Mock assignment",
                priority_order=0,
            ),
        ],
        total_issues=2,
    )
```

### 7.4 Mock Strategy

```python
# Example: Mock LLM agent responses for deterministic testing

import pytest
from unittest.mock import AsyncMock, patch, MagicMock


class MockRunnerResult:
    """Mock result from Runner.run()."""
    def __init__(self, final_output):
        self.final_output = final_output


@pytest.fixture
def mock_runner_for_schema(mock_category_schema_agent_response):
    """Mock Runner.run for schema generation."""
    async def mock_run(agent, message):
        return MockRunnerResult(mock_category_schema_agent_response)
    
    with patch("agents.Runner.run", new=AsyncMock(side_effect=mock_run)):
        yield


@pytest.fixture
def mock_runner_for_assignment(mock_category_assignment_agent_response):
    """Mock Runner.run for category assignment."""
    async def mock_run(agent, message):
        return MockRunnerResult(mock_category_assignment_agent_response)
    
    with patch("agents.Runner.run", new=AsyncMock(side_effect=mock_run)):
        yield


@pytest.fixture
def mock_runner_failure():
    """Mock Runner.run to simulate LLM failure."""
    async def mock_run(agent, message):
        raise Exception("LLM unavailable")
    
    with patch("agents.Runner.run", new=AsyncMock(side_effect=mock_run)):
        yield
```

---

## 8. Configuration Updates

### 8.1 YAML Configuration

Add to `config/qa_defects_service.yaml` (verify existing values):

```yaml
qa_defects:
  # ... existing config ...
  
  orchestration:
    # Phase 4: Classification (Optional)
    categorize_threshold: 20       # Minimum defects to trigger classification
    schema_sample_threshold: 200   # Sample titles if above this count
    classification_batch_size: 100 # Max items per assignment batch
    classify_max_concurrency: 5    # Max concurrent LLM requests for batch assignment
    
    # Phase 3.5: Per-defect analysis (existing)
    analyze_max_concurrency: 10
    analyze_timeout_seconds: 30
    analyze_max_description_chars: 2000
    analyze_max_comments: 10
    analyze_max_pr_files: 20
    
    # Phase 5: Synthesis (existing)
    synthesis_chunk_size: 10
    synthesis_max_chunks: 20
```

---

## 9. Error Handling Strategy

### 9.1 Graceful Degradation

Phase 4 is **optional** - if it fails, the orchestrator should continue without categories:

```python
# In orchestrator.py - Phase 4 handling
if should_classify_defects(defect_count):
    classify_result = await classify_defects_phase(context_items)
    
    # Graceful degradation - only update context if successful with categories
    if classify_result.success and classify_result.category_plan:
        ctx = replace(ctx, category_plan=classify_result.category_plan)
        logger.info(f"Phase 4: Categorized into {classify_result.category_plan.category_count} categories")
    elif classify_result.error:
        logger.warning(f"Phase 4: Classification failed, proceeding without categories: {classify_result.error}")
    # Continue to Phase 3.5 regardless
```

### 9.2 Partial Failure Handling

When batched assignment has partial failures:

```python
# Already implemented in assign_categories_batched
if failed_count > 0:
    logger.warning(
        f"Phase 4: {failed_count} of {len(batches)} batch assignments failed. "
        f"Proceeding with {len(successful_results)} successful batches."
    )
# Continue with successful batches only
```

### 9.3 Validation

Validate schema and assignment results:

```python
def validate_category_plan(
    plan: IssueCategoryPlan,
    expected_count: int,
    schema: CategorySchema,
) -> List[str]:
    """
    Validate IssueCategoryPlan against expected constraints.
    
    Returns list of validation errors (empty if valid).
    """
    errors = []
    
    # Check total count
    if plan.total_issues != expected_count:
        errors.append(
            f"Expected {expected_count} issues, got {plan.total_issues}"
        )
    
    # Check category names match schema
    valid_names = set(schema.category_names)
    for bucket in plan.buckets:
        if bucket.category_name not in valid_names:
            errors.append(
                f"Unknown category: {bucket.category_name}"
            )
    
    # Check for duplicate issue keys
    all_keys = plan.get_all_issue_keys()
    if len(all_keys) != len(set(all_keys)):
        errors.append("Duplicate issue keys found across categories")
    
    return errors
```

---

## 10. Implementation Roadmap

### 10.1 Priority Order

1. **Add `CategorySchema` model** to `qa_defects_orchestration_models.py`
2. **Add `classify_max_concurrency`** to `QADefectsOrchestrationConfig` in `qa_defects_config_models.py`
3. **Create prompt template** `qa_defects_classify.yaml`
4. **Implement `CategorySchemaAgent`** in `sub_agents/category_schema_agent.py`
5. **Implement `CategoryAssignmentAgent`** in `sub_agents/category_assignment_agent.py`
6. **Update `phase_classify.py`** with full implementation (including bounded concurrency)
7. **Write tests** for Phase 4
8. **Update `debug_playground.py`** to allow isolation of Phase 4

### 10.1.1 Debug Playground Update

> **From Review**: Ensure `debug_playground.py` is updated to allow isolation of Phase 4.

Add a specific block to:
- Load a list of defects (or mock them)
- Set `categorize_threshold=0` to force classification trigger
- Run *only* `classify_defects_phase`
- Inspect the generated `CategorySchema` and `IssueCategoryPlan`

```python
# Example debug block for Phase 4 isolation
if __name__ == "__main__":
    import asyncio
    from qm_app.services.qa_service.qa_defects_service.orchestration.phase_classify import (
        classify_defects_phase,
    )
    
    # Mock or load defect context items
    mock_context_items = [...]  # See test fixtures for examples
    
    # Override threshold for testing
    # Temporarily patch _get_orchestration_config to return threshold=0
    
    result = asyncio.run(classify_defects_phase(mock_context_items))
    print(f"Schema: {result.schema}")
    print(f"Plan: {result.category_plan}")
```

### 10.2 Dependencies

```mermaid
graph LR
    Model[CategorySchema Model] --> PromptTemplate[Prompt Template]
    PromptTemplate --> SchemaAgent[CategorySchemaAgent]
    PromptTemplate --> AssignAgent[CategoryAssignmentAgent]
    SchemaAgent --> PhaseImpl[phase_classify.py]
    AssignAgent --> PhaseImpl
    PhaseImpl --> Tests[test_phase_classify.py]
```

### 10.3 Estimated Effort

| Component | Estimated Hours |
|:----------|:----------------|
| CategorySchema model | 0.5 |
| Prompt template | 1.0 |
| CategorySchemaAgent | 1.0 |
| CategoryAssignmentAgent | 1.0 |
| phase_classify.py update | 2.0 |
| Unit tests | 2.0 |
| Integration tests | 1.0 |
| **Total** | **8.5 hours** |

---

## 11. Open Questions

| # | Question | Status | Resolution |
|:--|:---------|:-------|:-----------|
| 1 | Should sampling be deterministic or random? | ✅ Resolved | Deterministic with seed=42 for reproducibility |
| 2 | Max concurrency for batch assignment? | ✅ Resolved | Bounded by `classify_max_concurrency` (default=5) using `asyncio.Semaphore` |
| 3 | Category validation strictness? | ✅ Resolved | Strict: unknown categories are reassigned to "Uncategorized" bucket, logged as warnings |
| 4 | Empty category handling? | 🔲 Open | Keep empty buckets or filter them out? |

---

## Changelog

| Date | Version | Changes |
|:-----|:--------|:--------|
| 2026-01-19 | 1.1 | Applied review feedback (9_REVIEW_PHASE_4_CLASSIFY.md): Added bounded concurrency with `asyncio.Semaphore`, integrated `validate_category_plan` into control flow, enforced schema compliance in `merge_category_plans`, added `classify_max_concurrency` config, updated Open Questions with resolutions, added debug playground update instructions |
| 2026-01-19 | 1.0 | Initial TDD design for Phase 4: Classification |
