# LLM Summary Prompt Design

## 1. Overview

This document defines the prompt templates for generating LLM-based summaries of user Jira activity. The templates are designed for **parallel processing** of non-customer and customer issues, with support for batching when token limits are exceeded.

### 1.1 Design Principles

1. **Separate Processing**: Non-customer and customer issues are processed in separate, parallel LLM calls
2. **Batching Support**: Large datasets are split into batches with per-category aggregation
3. **Jinja2 Templates**: All prompts use Jinja2 for conditional rendering
4. **JSON Responses**: LLM outputs structured JSON for reliable parsing

### 1.2 Template Hierarchy

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Template Types                               │
├────────────────────────────┬────────────────────────────────────────┤
│    NON-CUSTOMER ISSUES     │         CUSTOMER ISSUES                │
├────────────────────────────┼────────────────────────────────────────┤
│ jira-activity-non-customer │ jira-activity-customer-summary         │
│ -summary                   │   (Main template)                      │
│   (Main template)          │                                        │
├────────────────────────────┼────────────────────────────────────────┤
│ jira-activity-non-customer │ jira-activity-customer-summary-batch   │
│ -summary-batch             │   (For token-limited requests)         │
│   (For token-limited)      │                                        │
├────────────────────────────┴────────────────────────────────────────┤
│              jira-activity-category-aggregate                       │
│                (Merges batches for either category)                 │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. Template File Location

**File**: `qm_app/services/prompt_templates/prompt_template_files/jira_activity_summary.yaml`

All templates defined in this document are implemented in the YAML file above using the Jinja2 template format.

---

## 3. Template Specifications

### 3.1 Non-Customer Issues Summary

**Template Name**: `jira-activity-non-customer-summary`

**Purpose**: Summarize a user's internal defect/bug work within a time period.

**Required Variables**:

| Variable | Type | Description |
|----------|------|-------------|
| `user_email` | string | User's email address |
| `user_name` | string | User's display name |
| `start_time` | string | Start of time period (ISO date) |
| `end_time` | string | End of time period (ISO date) |
| `issue_count` | int | Total number of non-customer issues |
| `issues_text` | string | Formatted issue details |
| `rca_count` | int | Number of issues with RCA completed |
| `closed_count` | int | Number of closed/resolved issues |

**System Prompt Behavior**:
- Focus on internal defects and bugs
- Identify patterns and technical areas
- Highlight key achievements

**Expected JSON Response**:

```json
{
    "summary": "1-2 sentence summary of internal defect work",
    "key_activities": ["Activity 1", "Activity 2", "Activity 3"]
}
```

---

### 3.2 Customer Issues Summary

**Template Name**: `jira-activity-customer-summary`

**Purpose**: Summarize a user's customer issue work within a time period.

**Required Variables**:

| Variable | Type | Description |
|----------|------|-------------|
| `user_email` | string | User's email address |
| `user_name` | string | User's display name |
| `start_time` | string | Start of time period (ISO date) |
| `end_time` | string | End of time period (ISO date) |
| `issue_count` | int | Total number of customer issues |
| `issues_text` | string | Formatted issue details |
| `rca_count` | int | Number of issues with RCA completed |
| `closed_count` | int | Number of closed/resolved issues |

**System Prompt Behavior**:
- Focus on customer impact and resolution quality
- Highlight RCA work and customer communication
- Identify patterns in customer issues

**Expected JSON Response**:

```json
{
    "summary": "1-2 sentence summary of customer issue work",
    "key_activities": ["Customer Activity 1", "Customer Activity 2"]
}
```

---

### 3.3 Batch Template (Non-Customer)

**Template Name**: `jira-activity-non-customer-summary-batch`

**Purpose**: Summarize a batch of non-customer issues when token limits require splitting.

**Additional Required Variables** (beyond 3.1):

| Variable | Type | Description |
|----------|------|-------------|
| `batch_index` | int | Current batch index (0-based) |
| `total_batches` | int | Total number of batches |

**Note**: The `issue_count` refers to issues in THIS BATCH, not the total.

---

### 3.4 Batch Template (Customer)

**Template Name**: `jira-activity-customer-summary-batch`

**Purpose**: Summarize a batch of customer issues when token limits require splitting.

**Additional Required Variables** (beyond 3.2):

| Variable | Type | Description |
|----------|------|-------------|
| `batch_index` | int | Current batch index (0-based) |
| `total_batches` | int | Total number of batches |

---

### 3.5 Category Aggregation

**Template Name**: `jira-activity-category-aggregate`

**Purpose**: Merge multiple batch summaries into a single coherent summary for one category.

**Required Variables**:

| Variable | Type | Description |
|----------|------|-------------|
| `user_email` | string | User's email address |
| `user_name` | string | User's display name |
| `start_time` | string | Start of time period (ISO date) |
| `end_time` | string | End of time period (ISO date) |
| `category_type` | string | "non_customer" or "customer" |
| `total_batches` | int | Number of batches being merged |
| `batch_summaries` | string | Formatted batch summaries text |
| `all_key_activities` | string | Comma-separated list of all activities |

**Expected JSON Response**:

```json
{
    "summary": "Unified 1-2 sentence summary combining all batches",
    "key_activities": ["Deduplicated Activity 1", "Activity 2"]
}
```

---

## 4. Processing Flow

### 4.1 Standard Flow (No Batching)

```
┌─────────────────────────────────────────────────────────────────────┐
│                      Parallel Processing                            │
│                                                                     │
│  ┌───────────────────────┐      ┌───────────────────────┐          │
│  │ Non-Customer Issues   │      │ Customer Issues       │          │
│  │ (jira-activity-non-   │      │ (jira-activity-       │          │
│  │  customer-summary)    │      │  customer-summary)    │          │
│  └───────────┬───────────┘      └───────────┬───────────┘          │
│              │                               │                      │
│              ▼                               ▼                      │
│  ┌───────────────────────┐      ┌───────────────────────┐          │
│  │ non_customer_summary  │      │ customer_summary      │          │
│  │ key_activities        │      │ key_activities        │          │
│  └───────────┬───────────┘      └───────────┬───────────┘          │
│              │                               │                      │
│              └───────────────┬───────────────┘                      │
│                              ▼                                      │
│              ┌───────────────────────────────┐                      │
│              │ _build_combined_summary()     │                      │
│              │ Merge key_activities          │                      │
│              │ Combine summaries             │                      │
│              └───────────────┬───────────────┘                      │
│                              ▼                                      │
│              ┌───────────────────────────────┐                      │
│              │ UserActivitySummary           │                      │
│              └───────────────────────────────┘                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 4.2 Batched Flow (Token Limit Exceeded)

```
┌─────────────────────────────────────────────────────────────────────┐
│           Batched Processing (when token limit exceeded)            │
│                                                                     │
│  Non-Customer Issues          │       Customer Issues               │
│  ─────────────────────        │       ─────────────────             │
│                               │                                     │
│  Batch 1 ──► LLM ──► Result 1 │  Batch 1 ──► LLM ──► Result 1      │
│  Batch 2 ──► LLM ──► Result 2 │  Batch 2 ──► LLM ──► Result 2      │
│  Batch N ──► LLM ──► Result N │  Batch M ──► LLM ──► Result M      │
│       │                       │        │                            │
│       ▼                       │        ▼                            │
│  ┌────────────────┐           │  ┌────────────────┐                 │
│  │ Aggregate      │           │  │ Aggregate      │                 │
│  │ (category-     │           │  │ (category-     │                 │
│  │  aggregate)    │           │  │  aggregate)    │                 │
│  └───────┬────────┘           │  └───────┬────────┘                 │
│          │                    │          │                          │
│          ▼                    │          ▼                          │
│  non_customer_summary         │  customer_summary                   │
│                               │                                     │
│          └────────────────────┴────────────────┐                    │
│                                                ▼                    │
│                          ┌───────────────────────────────┐          │
│                          │ _build_combined_summary()     │          │
│                          └───────────────────────────────┘          │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 5. Issue Text Formatting

### 5.1 LLM Context Priority

When building `issues_text`, prioritize information that helps the LLM understand user contributions:

```
┌──────────────────────────────────────────┐
│ Has latest_update AND user_comments?     │
└─────────────────┬────────────────────────┘
                  │
  ┌───────────────┼───────────────┐
  ▼               ▼               ▼
┌────────┐   ┌────────┐      ┌────────┐
│  YES   │   │ Only   │      │ Only   │
│  Both  │   │ Update │      │Comments│
└────┬───┘   └────┬───┘      └────┬───┘
     │            │               │
     ▼            ▼               ▼
┌────────────┐ ┌────────────┐ ┌────────────────┐
│ ONLY:      │ │ ONLY:      │ │ Comments +     │
│ latest_    │ │ latest_    │ │ truncated      │
│ update +   │ │ update     │ │ description    │
│ comments   │ │            │ │                │
│(skip desc!)│ │            │ │                │
└────────────┘ └────────────┘ └────────────────┘
```

### 5.2 Issue Text Format

Each issue should be formatted as:

```
**{issue_key}**: {summary}
  Status: {status} [{resolution or OPEN}]
  Latest Update: {latest_update_text}
  User Activity ({comment_count} comments):
    1. {comment_1_summary}
    2. {comment_2_summary}
    ...
```

**Example**:

```
**PROJ-123**: Fixed null pointer exception in report editor
  Status: Resolved [CLOSED]
  Latest Update: Fixed by null check before accessing user preferences
  User Activity (2 comments):
    1. Investigated stack trace - found null user preferences object
    2. Implemented fix and verified in staging environment
```

---

## 6. Usage Examples

### 6.1 Basic Usage (Non-Customer Issues)

```python
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

# Build context for non-customer issues
non_customer_context = {
    'user_email': 'developer@company.com',
    'user_name': 'John Developer',
    'start_time': '2026-01-01',
    'end_time': '2026-01-10',
    'issue_count': 5,
    'issues_text': '''
**PROJ-123**: Fixed null pointer exception in report editor
  Status: Resolved [CLOSED]
  Latest Update: Fixed by null check before accessing user preferences
  User Activity (2 comments):
    1. Investigated stack trace - found null user preferences object
    2. Implemented fix and verified in staging environment

**PROJ-456**: Memory leak in dashboard component
  Status: In Progress [OPEN]
  Latest Update: Identified leak in chart rendering - working on fix
    '''.strip(),
    'rca_count': 0,
    'closed_count': 1
}

# Render template
prompt = Jinja2PromptTemplateService.load_jinja2_template(
    prompt_file='jira_activity_summary.yaml',
    template_name='jira-activity-non-customer-summary',
    context=non_customer_context
)

# Use with LLM service
response = await llm_service.generate(prompt)
```

### 6.2 Parallel Processing (Both Categories)

```python
import asyncio
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

async def generate_parallel_summaries(
    non_customer_context: dict,
    customer_context: dict,
    llm_service
) -> tuple:
    """Generate summaries for both categories in parallel."""
    
    # Render both templates
    non_customer_prompt = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file='jira_activity_summary.yaml',
        template_name='jira-activity-non-customer-summary',
        context=non_customer_context
    )
    
    customer_prompt = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file='jira_activity_summary.yaml',
        template_name='jira-activity-customer-summary',
        context=customer_context
    )
    
    # Execute LLM calls in parallel
    non_customer_result, customer_result = await asyncio.gather(
        llm_service.generate(non_customer_prompt),
        llm_service.generate(customer_prompt)
    )
    
    return non_customer_result, customer_result
```

### 6.3 Batch Processing with Aggregation

```python
async def process_with_batching(
    batches: list[dict],
    category_type: str,  # "non_customer" or "customer"
    user_context: dict,
    llm_service
) -> dict:
    """Process batches and aggregate results."""
    
    # Determine template name based on category
    batch_template = f'jira-activity-{category_type.replace("_", "-")}-summary-batch'
    
    # Process each batch
    batch_results = []
    for idx, batch_ctx in enumerate(batches):
        context = {
            **user_context,
            **batch_ctx,
            'batch_index': idx,
            'total_batches': len(batches)
        }
        
        prompt = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='jira_activity_summary.yaml',
            template_name=batch_template,
            context=context
        )
        
        result = await llm_service.generate(prompt)
        batch_results.append(result)
    
    # Aggregate results
    aggregate_context = {
        **user_context,
        'category_type': category_type,
        'total_batches': len(batches),
        'batch_summaries': _format_batch_summaries(batch_results),
        'all_key_activities': _collect_all_activities(batch_results)
    }
    
    aggregate_prompt = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file='jira_activity_summary.yaml',
        template_name='jira-activity-category-aggregate',
        context=aggregate_context
    )
    
    return await llm_service.generate(aggregate_prompt)
```

---

## 7. LLM Response Handling

### 7.1 Expected Response Schema

All templates expect JSON responses. Use JSON schema validation:

```python
from pydantic import BaseModel
from typing import Optional

class CategorySummaryResponse(BaseModel):
    """Response from category-specific prompts."""
    summary: str
    key_activities: list[str]

class AggregatedSummaryResponse(BaseModel):
    """Response from aggregation prompt."""
    summary: str
    key_activities: list[str]
```

### 7.2 Response Parsing

```python
import json
from pydantic import ValidationError

def parse_llm_response(response_text: str) -> CategorySummaryResponse:
    """Parse and validate LLM response."""
    try:
        # Extract JSON from response (handle markdown code blocks)
        json_text = response_text
        if '```json' in response_text:
            json_text = response_text.split('```json')[1].split('```')[0]
        elif '```' in response_text:
            json_text = response_text.split('```')[1].split('```')[0]
        
        data = json.loads(json_text.strip())
        return CategorySummaryResponse(**data)
    except (json.JSONDecodeError, ValidationError) as e:
        logger.error(f"Failed to parse LLM response: {e}")
        # Return fallback
        return CategorySummaryResponse(
            summary="Unable to generate summary",
            key_activities=[]
        )
```

---

## 8. Token Management

### 8.1 Token Estimation

Before sending to LLM, estimate token usage:

```python
def estimate_tokens(text: str) -> int:
    """Estimate token count (rough approximation)."""
    # Approximate: 1 token ≈ 4 characters for English text
    return len(text) // 4

def should_batch(issues_text: str, max_tokens: int = 4000) -> bool:
    """Check if batching is needed."""
    estimated = estimate_tokens(issues_text)
    return estimated > max_tokens
```

### 8.2 Batching Strategy

```python
def split_into_batches(issues: list, max_tokens_per_batch: int = 3000) -> list[list]:
    """Split issues into token-limited batches."""
    batches = []
    current_batch = []
    current_tokens = 0
    
    for issue in issues:
        issue_text = format_issue_text(issue)
        issue_tokens = estimate_tokens(issue_text)
        
        if current_tokens + issue_tokens > max_tokens_per_batch and current_batch:
            batches.append(current_batch)
            current_batch = []
            current_tokens = 0
        
        current_batch.append(issue)
        current_tokens += issue_tokens
    
    if current_batch:
        batches.append(current_batch)
    
    return batches
```

---

## 9. Related Documents

- [01_JIRA_Fetch_Service_DESIGN.md](01_JIRA_Fetch_Service_DESIGN.md) - Data fetching design
- [02_JIRA_Fetch_Integration_DESIGN.md](02_JIRA_Fetch_Integration_DESIGN.md) - Integration patterns
- [03_LLM_SUMMARY_ANALYSIS_DESIGN.md](03_LLM_SUMMARY_ANALYSIS_DESIGN.md) - Analysis architecture

---

## 10. Changelog

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-01-13 | System | Initial design with Jinja2 templates |
