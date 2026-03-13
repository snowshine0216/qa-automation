# QA Defects Service - Data Models Design

## Overview

This document defines the data models (Data Contracts) used throughout the QA Defects Service. Models are organized into:

1. **Configuration Models** - Service configuration loaded from YAML
2. **Intent & Input Models** - User intent classification outputs
3. **Analysis Models** - Intermediate analysis results
4. **Orchestration Models** - Categorization and batch processing
5. **Final Report Models** - Synthesized output for markdown rendering

**File Location**: `qm_app/services/qa_service/qa_defects_service/models/`

**Design Principles**:

### Model Type Selection Criteria

| Boundary Type                                  | Model Type    | Rationale                                                                   |
| ---------------------------------------------- | ------------- | --------------------------------------------------------------------------- |
| **LLM Output** (structured output from agents) | **Pydantic**  | Validation, JSON schema generation for `response_format`, field constraints |
| **API Response** (external-facing data)        | **Pydantic**  | Serialization, OpenAPI schema generation, input validation                  |
| **Internal Configuration** (loaded from YAML)  | **dataclass** | Immutability with `frozen=True`, simple structure, no external exposure     |
| **Internal Rendering Context**                 | **dataclass** | Internal orchestration, not serialized to external systems                  |

### Additional Principles

- Use `frozen=True` dataclasses for configuration immutability
- Follow `from_config` pattern for configuration loading (aligns with `GitHubSummaryLLMConfig`)
- Support categorized synthesis when defect count ≥ `categorize_threshold`
- Final output structure matches QA Risk Matrix markdown format

---

## 1. Configuration Models (dataclass)

> **location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_config_models.py`

> **Type**: `dataclass(frozen=True)` — Internal configuration, not exposed to LLM or external APIs.

### 1.1 `QADefectsLLMConfig`

LLM model configuration loaded from `config/qa_defects_service.yaml`.

```python
from dataclasses import dataclass
from qm_app.services.configuration_service import ConfigurationService

@dataclass(frozen=True)
class QADefectsLLMConfig:
    """
    LLM model configuration for QA Defects Service.

    Loaded from config/qa_defects_service.yaml via ConfigurationService.

    Attributes:
        intent_model: Model for intent classification (small/fast)
        summarize_model_pr: Model for PR summarization
        summarize_model_issue: Model for issue summarization
        summarize_model_default: Fallback summarization model
        categorize_model: Model for upfront categorization
        synthesize_model: Model for final synthesis (higher reasoning)
    """
    intent_model: str
    summarize_model_pr: str
    summarize_model_issue: str
    summarize_model_default: str
    categorize_model: str
    synthesize_model: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsLLMConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        qa_defects = config.get("qa_defects", {})

        return cls(
            intent_model=qa_defects.get("intent", {}).get("model", "meta-llama/llama-3.3-70b-instruct"),
            summarize_model_pr=qa_defects.get("summarize", {}).get("model", {}).get("pr", "anthropic/claude-3.5-haiku"),
            summarize_model_issue=qa_defects.get("summarize", {}).get("model", {}).get("issue", "openai/gpt-5.2"),
            summarize_model_default=qa_defects.get("summarize", {}).get("model", {}).get("default", "openai/gpt-4o"),
            categorize_model=qa_defects.gext("categorize", {}).get("model", "meta-llama/llama-3.3-70b-instruct"),
            synthesize_model=qa_defects.get("synthesize", {}).get("model", "openai/gpt-5.2"),
        )
```

### 1.2 `QADefectsBatchConfig`

Batching and threshold configuration.

```python
@dataclass(frozen=True)
class QADefectsBatchConfig:
    """
    Batching configuration for QA Defects Service.

    Attributes:
        categorize_threshold: Issue count that triggers upfront categorization (default: 20)
        batch_size: Number of issues per batch for parallel processing (default: 10)
        max_concurrent_batches: Max concurrent batch operations (default: 5)
    """
    categorize_threshold: int
    batch_size: int
    max_concurrent_batches: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsBatchConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        batch = config.get("qa_defects", {}).get("batch", {})

        return cls(
            categorize_threshold=batch.get("categorize_threshold", 20),
            batch_size=batch.get("batch_size", 10),
            max_concurrent_batches=batch.get("max_concurrent_batches", 5),
        )
```

### 1.3 `QADefectsJiraConfig`

Jira-specific limits and constraints.

```python
@dataclass(frozen=True)
class QADefectsJiraConfig:
    """
    Jira fetching configuration for QA Defects Service.

    Attributes:
        max_issues: Hard cap for JQL results (Scenario 3)
        max_prs_per_issue: Maximum PRs to fetch per issue
        allowed_domains: Allowed Jira domains (SSRF prevention)
    """
    max_issues: int
    max_prs_per_issue: int
    allowed_domains: tuple[str, ...]

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsJiraConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        jira = config.get("qa_defects", {}).get("jira", {})
        github = config.get("qa_defects", {}).get("github", {})

        return cls(
            max_issues=jira.get("max_issues", 50),
            max_prs_per_issue=github.get("max_prs_per_issue", 5),
            allowed_domains=tuple(jira.get("allowed_domains", ["strategyagile.atlassian.net"])),
        )
```

### 1.4 `QADefectsGitHubConfig`

GitHub file changes fetching configuration.

```python
@dataclass(frozen=True)
class QADefectsGitHubConfig:
    """
    GitHub configuration for QA Defects Service.

    Loaded from config/qa_defects_service.yaml via ConfigurationService.

    Attributes:
        max_prs_per_issue: Maximum PRs to fetch per issue
        fetch_file_changes: Whether to fetch file change details
        include_patch: Whether to include patch content
        max_preview_lines: Max lines in file preview
        max_files_per_item: Max files to fetch per PR
        max_commits_per_pr: Max commits to fetch per PR
        exclude_authors: Authors to exclude from detailed file/commit fetching
    """
    max_prs_per_issue: int
    fetch_file_changes: bool
    include_patch: bool
    max_preview_lines: int
    max_files_per_item: int
    max_commits_per_pr: int
    exclude_authors: tuple[str, ...]

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsGitHubConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        github = config.get("qa_defects", {}).get("github", {})
        file_changes = github.get("file_changes", {})

        return cls(
            max_prs_per_issue=github.get("max_prs_per_issue", 5),
            fetch_file_changes=file_changes.get("fetch_file_changes", True),
            include_patch=file_changes.get("include_patch", True),
            max_preview_lines=file_changes.get("max_preview_lines", 20),
            max_files_per_item=file_changes.get("max_files_per_item", 50),
            max_commits_per_pr=file_changes.get("max_commits_per_pr", 50),
            exclude_authors=tuple(file_changes.get("exclude_authors", [])),
        )

    def to_file_changes_fetch_config(self):
        """
        Create a FileChangesFetchConfig from this configuration.

        Convenience method to create the config object expected by
        GitHubPRService.fetch_multiple_prs_async().
        """
        from qm_app.services.github_service.models.models import FileChangesFetchConfig
        return FileChangesFetchConfig(
            fetch_file_changes=self.fetch_file_changes,
            include_patch=self.include_patch,
            max_preview_lines=self.max_preview_lines,
            max_files_per_item=self.max_files_per_item,
            max_commits_per_pr=self.max_commits_per_pr,
            exclude_authors=self.exclude_authors,
        )
```

### 1.5 `QADefectsReportConfig`

Report rendering configuration.

````python
@dataclass(frozen=True)
class QADefectsReportConfig:
    """
    Report rendering configuration.

    Attributes:
        output_format: Output format ('markdown', 'json', 'html')
        include_risk_emoji: Whether to include emoji in risk levels
        include_risk_matrix_table: Whether to include the risk matrix table
        include_grouped_recommendations: Whether to group recommendations by area
        max_defects_in_flat_view: Max defects before switching to categorized view
    """
    output_format: str
    include_risk_emoji: bool
    include_risk_matrix_table: bool
    include_grouped_recommendations: bool
    max_defects_in_flat_view: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsReportConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        report = config.get("qa_defects", {}).get("report", {})

        return cls(
            output_format=report.get("output_format", "markdown"),
            include_risk_emoji=report.get("include_risk_emoji", True),
            include_risk_matrix_table=report.get("include_risk_matrix_table", True),
            include_grouped_recommendations=report.get("include_grouped_recommendations", True),
            max_defects_in_flat_view=report.get("max_defects_in_flat_view", 15),
        )

    def get_risk_emoji(self, level: str) -> str:
        """Get emoji for risk level if enabled."""
        if not self.include_risk_emoji:
            return ""
        emoji_map = {
            "HIGH": "🔴",
            "MEDIUM": "🟡",
            "LOW": "🟢",
            "High": "🔴",
            "Medium": "🟡",
            "Low": "🟢",
        }
        return emoji_map.get(level, "⚪")

### 1.6 `QADefectsUnifiedContextConfig`

Unified defect context fetching configuration.

```python
@dataclass(frozen=True)
class QADefectsUnifiedContextConfig:
    """
    Configuration for unified defect context fetching.

    Attributes:
        include_prs: Whether to fetch and join PR data by default (can be overridden per-call)
    """
    include_prs: bool

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "QADefectsUnifiedContextConfig":
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        unified_context_config = config.get("qa_defects", {}).get("unified_context", {})

        return cls(
            include_prs=unified_context_config.get("include_prs", True),
        )
````

````

---

## 2. Intent & Input Models (Pydantic)

> **location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_llm_models.py`

> **Type**: `Pydantic BaseModel` — LLM structured output from IntentClassifierAgent.

### 2.1 `UserIntent`

Captures the classified intent from the user's natural language input.

```python
from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal, List
import re

class UserIntent(BaseModel):
    """
    Output of IntentClassifierAgent.

    Captures user intent and extracts relevant parameters for downstream processing.
    """
    intent_type: Literal["FEATURE_ANALYSIS", "ISSUE_ANALYSIS", "JQL_ANALYSIS", "REJECT"] = Field(
        ...,
        description="The primary intent type classified from input."
    )

    scenario: Optional[Literal["SCENARIO_1_FEATURE_LINK", "SCENARIO_2_SINGLE_ISSUE", "SCENARIO_3_JQL"]] = Field(
        None,
        description="Mapped execution scenario."
    )
    jira_url: Optional[str] = Field(None, description="Extracted Jira URL if present.")
    issue_key: Optional[str] = Field(None, description="Extracted Issue Key if present.")
    jql: Optional[str] = Field(None, description="Extracted or Constructed JQL query.")

    defect_scope: Optional[Literal["OPEN", "CLOSED", "ALL"]] = Field(
        None,
        description="User's desired scope for defects."
    )
    needs_defect_scope_confirmation: bool = Field(
        False,
        description="True if scope is ambiguous and requires user clarification."
    )
    clarification_question: Optional[str] = Field(
        None,
        description="Question to ask user if confirmation is needed."
    )

    # User emphasis to be threaded through summarization/synthesis
    focus_tags: List[str] = Field(
        default_factory=list,
        description="Keywords extracted from user input (e.g., 'performance', 'mobile')."
    )
    focus_context: Optional[str] = Field(
        None,
        description="A synthesized summary of what the user cares about."
    )

    reject_reason: Optional[str] = Field(None, description="Reason for rejection if intent_type is REJECT.")

    @field_validator('issue_key')
    @classmethod
    def validate_issue_key(cls, v: Optional[str]) -> Optional[str]:
        """Validate Jira issue key format: PROJECT-123."""
        if v is None:
            return v
        pattern = r'^[A-Z][A-Z0-9]+-\d+$'
        if not re.match(pattern, v):
            raise ValueError(f"Invalid issue key format: {v}. Expected format: PROJECT-123")
        return v

    @field_validator('jql')
    @classmethod
    def validate_jql_length(cls, v: Optional[str]) -> Optional[str]:
        """Enforce JQL max length constraint."""
        if v is not None and len(v) > 2000:
            raise ValueError(f"JQL query too long: {len(v)} chars. Max allowed: 2000")
        return v
````

---

## 3. Analysis Models (Pydantic)

> **location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_llm_models.py`

> **Type**: `Pydantic BaseModel` — LLM structured outputs from summarization agents.

### 3.1 `PRQualitySignal`

Represents quality insights derived from a single GitHub Pull Request.

```python
class PRQualitySignal(BaseModel):
    """
    Quality signals extracted from a GitHub PR.

    Generated by IssuePRSummarizerAgent for each linked PR.
    """
    pr_url: str = Field(..., description="GitHub PR URL")
    pr_summary: str = Field(..., description="Brief summary of the PR changes.")
    area_to_explore: str = Field(..., description="Suggests what a QA should look into based on this PR.")
    complexity_score: int = Field(..., ge=1, le=10, description="1-10 rating of change complexity.")
    unit_test_note: str = Field(..., description="Observations about unit test coverage in this PR.")
    discussion_hotspots: List[str] = Field(
        default_factory=list,
        description="Topics that caused debate in PR comments."
    )
```

### 3.2 `DefectRisk`

Represents the analysis of a single Defect (Jira Issue + Related PRs).

```python
class DefectRisk(BaseModel):
    """
    Risk analysis for a single defect.

    Generated by IssuePRSummarizerAgent. Contains both Jira issue data
    and AI-generated risk assessment.
    """
    # Core Jira fields (from fetch)
    issue_key: str = Field(..., description="Jira issue key (e.g., BCDA-7997)")
    issue_link: str = Field(..., description="Full Jira URL")
    title: str = Field(..., description="Issue summary/title from Jira")
    status: str = Field(..., description="Current Jira status")
    priority: str = Field(..., description="Jira priority field")

    # AI-generated analysis
    summary: str = Field(..., description="AI-generated summary of the defect")
    risk_level: Literal["High", "Medium", "Low"] = Field(
        ...,
        description="Risk level assessment"
    )
    risk_rationale: str = Field(..., description="Why this issue is risky (for 'Why Risky?' column)")
    area_to_explore: str = Field(..., description="Specific areas QA should test")

    # Supporting data
    comments_summary: str = Field(..., description="Summary of Jira comments")
    pr_summary: str = Field(..., description="Summary of PRs associated with this defect")

    # Optional category assignment (populated during categorization)
    category: Optional[str] = Field(None, description="Category name if categorized")
```

### 3.3 `DefectAnalysisBatch`

Output for a batch analysis operation.

```python
class DefectAnalysisBatch(BaseModel):
    """
    Result of batch_analyze_defects_tool.

    Contains analyzed defects with aggregated counts.
    """
    defects: List[DefectRisk] = Field(..., description="List of analyzed defects")
    high_risk_count: int = Field(0, description="Count of HIGH risk defects")
    medium_risk_count: int = Field(0, description="Count of MEDIUM risk defects")
    low_risk_count: int = Field(0, description="Count of LOW risk defects")

    @property
    def total_count(self) -> int:
        """Total number of analyzed defects."""
        return len(self.defects)

    def get_by_risk_level(self, level: str) -> List[DefectRisk]:
        """Filter defects by risk level."""
        return [d for d in self.defects if d.risk_level.upper() == level.upper()]
```

---

## 4. Orchestration Support Models (Pydantic)

> **location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_orchestration_models.py`

> **Type**: `Pydantic BaseModel` — LLM structured outputs from categorization agents.

### 4.1 `IssueCategoryBucket`

A bucket of issues grouped by a common theme.

```python
class IssueCategoryBucket(BaseModel):
    """
    A single category bucket from upfront categorization.

    Used when issue_count >= categorize_threshold (default: 20).
    """
    category_name: str = Field(..., description="Category name (e.g., 'State Management', 'Export Functionality')")
    issue_keys: List[str] = Field(..., description="Issue keys in this category")
    rationale: str = Field(..., description="Why these issues belong together")
    priority_order: int = Field(0, description="Processing priority (lower = higher priority)")
```

### 4.2 `IssueCategoryPlan`

The plan generated by the Upfront Categorizer for large datasets.

```python
class IssueCategoryPlan(BaseModel):
    """
    Output of upfront_categorize_tool.

    Provides a categorization plan for processing 20+ defects.
    """
    buckets: List[IssueCategoryBucket] = Field(..., description="Category buckets")
    total_issues: int = Field(0, description="Total issues across all buckets")

    def get_bucket_by_name(self, name: str) -> Optional[IssueCategoryBucket]:
        """Find bucket by category name."""
        return next((b for b in self.buckets if b.category_name == name), None)

    def get_ordered_buckets(self) -> List[IssueCategoryBucket]:
        """Get buckets ordered by priority."""
        return sorted(self.buckets, key=lambda b: b.priority_order)
```

### 4.3 `CategoryAnalysisResult`

**NEW**: Result of analyzing a single category (used in map-reduce for 20+ defects).

```python
class CategoryAnalysisResult(BaseModel):
    """
    Analysis result for a single category in the map-reduce pattern.

    When processing 20+ defects:
    1. Upfront categorization → IssueCategoryPlan
    2. Per-category analysis → List[CategoryAnalysisResult] (MAP)
    3. Synthesis → FeatureReport (REDUCE)
    """
    category_name: str = Field(..., description="Category name")
    category_rationale: str = Field(..., description="Why this category exists")
    defects: List[DefectRisk] = Field(..., description="Analyzed defects in this category")

    # Category-level insights (synthesized from defects in this category)
    category_risk_level: Literal["High", "Medium", "Low"] = Field(
        ...,
        description="Overall risk level for this category"
    )
    category_risk_rationale: str = Field(..., description="Why this category is high/medium/low risk")
    category_summary: str = Field(..., description="Summary of issues in this category")
    key_testing_areas: List[str] = Field(
        default_factory=list,
        description="Key areas to test for this category"
    )

    # Aggregated counts
    high_risk_count: int = Field(0)
    medium_risk_count: int = Field(0)
    low_risk_count: int = Field(0)

    @property
    def total_defects(self) -> int:
        return len(self.defects)
```

---

### 4.4 Defect Context Models

> **location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_tool_models.py`

> **Type**: `Pydantic BaseModel` — Tool execution results.

#### 4.4.1 `DefectContextItem`

A unified object containing the Jira issue and its resolved PR details.

```python
class DefectContextItem(BaseModel):
    """
    A unified object containing the Jira issue and its resolved PR details.
    """
    issue: JiraContentItem = Field(..., description="The Jira issue content")
    related_prs: List[GitHubPRItem] = Field(default_factory=list, description="List of fully fetched GitHub PRs")
    failed_pr_urls: List[str] = Field(default_factory=list, description="List of PR URLs that failed to fetch")
    success: bool = Field(True, description="Whether context assembly succeeded")
    error_message: Optional[str] = Field(None, description="Error message if failed")

    @property
    def has_prs(self) -> bool: ...
    @property
    def pr_count(self) -> int: ...
    @property
    def has_failed_prs(self) -> bool: ...
```

#### 4.4.2 `BatchDefectContextResult`

Result of `fetch_defect_context_tool`.

```python
class BatchDefectContextResult(BaseModel):
    """
    Result of fetch_defect_context_tool.
    """
    items: List[DefectContextItem] = Field(default_factory=list)
    total_requested: int = Field(0)
    successful_count: int = Field(0)
    failed_count: int = Field(0)

    # Enhanced join statistics
    total_unique_prs_fetched: int = Field(0)
    total_pr_associations: int = Field(0)
    total_failed_prs: int = Field(0)
    avg_prs_per_issue: float = Field(0.0)
    max_prs_per_issue: int = Field(0)

    success: bool = Field(True)
    error_message: Optional[str] = Field(None)
```

---

## 5. Final Report Models (Pydantic)

> **location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_report_models.py`

> **Type**: `Pydantic BaseModel` — LLM structured outputs and API responses.

### 5.1 `RiskAssessment`

Overall risk assessment for the feature/set.

```python
class RiskAssessment(BaseModel):
    """
    Overall risk assessment with level and reasoning.

    Used for feature-level risk in FeatureReport.
    """
    level: Literal["HIGH", "MEDIUM", "LOW"] = Field(..., description="Risk level")
    reasoning: str = Field(..., description="Explanation for the risk level")

    def get_emoji(self) -> str:
        """Get risk emoji for markdown rendering."""
        emoji_map = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🟢"}
        return emoji_map.get(self.level, "⚪")

    def to_display_string(self, include_emoji: bool = True) -> str:
        """Format for display: '🔴 HIGH - Systematic issues...'"""
        emoji = self.get_emoji() if include_emoji else ""
        return f"{emoji} **{self.level}** - {self.reasoning}"
```

### 5.2 `RiskDistribution`

**NEW**: Aggregated risk distribution for summary table.

```python
class RiskDistribution(BaseModel):
    """
    Risk distribution summary for the feature.

    Maps to the "Risk Distribution Summary" table in QA Risk Matrix.
    """
    high_count: int = Field(0, description="Number of HIGH risk defects")
    medium_count: int = Field(0, description="Number of MEDIUM risk defects")
    low_count: int = Field(0, description="Number of LOW risk defects")
    high_issue_keys: List[str] = Field(default_factory=list, description="HIGH risk issue keys")
    medium_issue_keys: List[str] = Field(default_factory=list, description="MEDIUM risk issue keys")
    low_issue_keys: List[str] = Field(default_factory=list, description="LOW risk issue keys")

    @property
    def total(self) -> int:
        return self.high_count + self.medium_count + self.low_count

    @classmethod
    def from_defects(cls, defects: List[DefectRisk]) -> 'RiskDistribution':
        """Calculate distribution from list of DefectRisk."""
        high = [d for d in defects if d.risk_level == "High"]
        medium = [d for d in defects if d.risk_level == "Medium"]
        low = [d for d in defects if d.risk_level == "Low"]

        return cls(
            high_count=len(high),
            medium_count=len(medium),
            low_count=len(low),
            high_issue_keys=[d.issue_key for d in high],
            medium_issue_keys=[d.issue_key for d in medium],
            low_issue_keys=[d.issue_key for d in low],
        )
```

### 5.3 `RiskArea`

A specific area identified as risky (grouped recommendation).

```python
class RiskArea(BaseModel):
    """
    A critical risk area requiring focused testing.

    Maps to "Key Testing Recommendations" section in QA Risk Matrix.
    """
    area_name: str = Field(..., description="Area name (e.g., 'State Management & Data Context')")
    risk_level: Literal["High", "Medium", "Low"] = Field(..., description="Risk level for this area")
    details: str = Field(..., description="Detailed description of the risk")
    related_defects: List[str] = Field(default_factory=list, description="Issue keys related to this area")
    test_scenarios: List[str] = Field(default_factory=list, description="Recommended test scenarios")

    def to_markdown(self, include_emoji: bool = True) -> str:
        """Render as markdown section."""
        emoji = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}.get(self.risk_level, "")
        emoji_str = f" {emoji}" if include_emoji else ""

        lines = [
            f"#### {self.area_name}{emoji_str}",
            f"- {self.details}",
            f"- **Related Defects**: {', '.join(self.related_defects)}",
            "- **Test Scenarios:**",
        ]
        for scenario in self.test_scenarios:
            lines.append(f"  - {scenario}")

        return "\n".join(lines)
```

### 5.4 `TestPhase`

Recommended testing phase/task.

```python
class TestPhase(BaseModel):
    """
    A testing phase in the recommended QA strategy.

    Maps to "Recommended QA Strategy" section in QA Risk Matrix.
    """
    phase_number: int = Field(..., description="Phase order (1, 2, 3...)")
    name: str = Field(..., description="Phase name (e.g., 'Foundational Testing')")
    description: Optional[str] = Field(None, description="Phase description")
    tasks: List[str] = Field(default_factory=list, description="Tasks in this phase")

    def to_markdown(self) -> str:
        """Render as markdown section."""
        lines = [f"### Phase {self.phase_number}: {self.name}"]
        if self.description:
            lines.append(f"- {self.description}")
        for task in self.tasks:
            lines.append(f"- {task}")
        return "\n".join(lines)
```

### 5.5 `FeatureReport`

**ENHANCED**: The final synthesized report object matching QA Risk Matrix structure.

```python
class FeatureReport(BaseModel):
    """
    Final synthesized report for a feature or issue set.

    Structure matches BCDA-7522_QA_Risk_Matrix.md format:
    1. Feature Overview
    2. QA Risk & Exploration Matrix (table)
    3. Key Testing Recommendations (grouped by area)
    4. Risk Distribution Summary
    5. Recommended QA Strategy (phased)

    Supports two modes:
    - Flat mode: defects list (< categorize_threshold, e.g., < 20)
    - Categorized mode: categorized_defects (>= categorize_threshold)
    """
    # Section 1: Feature Overview
    feature_id: str = Field(..., description="Feature/Epic key (e.g., BCDA-7522)")
    feature_summary: str = Field(..., description="Summary of the feature")
    current_status: str = Field(..., description="Current status (e.g., 'In Progress')")
    overall_risk: RiskAssessment = Field(..., description="Overall risk assessment")

    # Section 2: Defects (choose one based on size)
    # For < categorize_threshold defects: flat list
    defects: List[DefectRisk] = Field(
        default_factory=list,
        description="Flat list of defects (used when count < categorize_threshold)"
    )
    # For >= categorize_threshold defects: categorized structure
    categorized_defects: Optional[List[CategoryAnalysisResult]] = Field(
        None,
        description="Categorized defects (used when count >= categorize_threshold)"
    )

    # Section 3: Key Testing Recommendations
    critical_risk_areas: List[RiskArea] = Field(
        default_factory=list,
        description="Critical areas requiring focused testing"
    )

    # Section 4: Risk Distribution Summary
    risk_distribution: Optional[RiskDistribution] = Field(
        None,
        description="Aggregated risk distribution"
    )

    # Section 5: Recommended QA Strategy
    recommended_strategy_phases: List[TestPhase] = Field(
        default_factory=list,
        description="Phased QA strategy"
    )

    # Metadata
    generated_at: Optional[str] = Field(None, description="ISO timestamp of generation")
    focus_context_used: Optional[str] = Field(None, description="Focus context that was applied")

    @property
    def is_categorized(self) -> bool:
        """Check if report uses categorized mode."""
        return self.categorized_defects is not None and len(self.categorized_defects) > 0

    @property
    def total_defect_count(self) -> int:
        """Get total defect count regardless of mode."""
        if self.is_categorized:
            return sum(cat.total_defects for cat in self.categorized_defects)
        return len(self.defects)

    def get_all_defects(self) -> List[DefectRisk]:
        """Get all defects as flat list regardless of mode."""
        if self.is_categorized:
            result = []
            for cat in self.categorized_defects:
                result.extend(cat.defects)
            return result
        return self.defects

    def compute_risk_distribution(self) -> RiskDistribution:
        """Compute risk distribution from defects."""
        return RiskDistribution.from_defects(self.get_all_defects())
```

---

## 6. Markdown Rendering Support

### 6.1 `RiskMatrixRow` (Pydantic)

> **Type**: `Pydantic BaseModel` — Used for API output rendering (markdown tables).

Helper model for the Risk Matrix table row.

```python
from pydantic import BaseModel, Field

class RiskMatrixRow(BaseModel):
    """
    A single row in the QA Risk & Exploration Matrix table.

    Used by ReporterAgent to render the markdown table.
    Pydantic is used here because this model is part of the API output
    and may be serialized/validated as part of structured responses.
    """
    issue_key: str = Field(..., description="Jira issue key")
    summary: str = Field(..., description="Issue summary")
    status: str = Field(..., description="Issue status")
    risk_level: str = Field(..., description="Risk level (High/Medium/Low)")
    why_risky: str = Field(..., description="Risk rationale")
    area_to_explore: str = Field(..., description="Recommended testing area")

    def to_table_row(self, include_emoji: bool = True) -> str:
        """Format as markdown table row."""
        emoji = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}.get(self.risk_level, "")
        risk_display = f"{emoji} {self.risk_level}" if include_emoji else self.risk_level

        # Escape pipe characters in content
        summary = self.summary.replace("|", "\\|")
        why_risky = self.why_risky.replace("|", "\\|")
        area = self.area_to_explore.replace("|", "\\|")

        return f"| {self.issue_key} | {summary} | {self.status} | {risk_display} | {why_risky} | {area} |"

    @classmethod
    def from_defect_risk(cls, defect: 'DefectRisk') -> 'RiskMatrixRow':
        """Create from DefectRisk model."""
        return cls(
            issue_key=defect.issue_key,
            summary=defect.title,
            status=defect.status,
            risk_level=defect.risk_level,
            why_risky=defect.risk_rationale,
            area_to_explore=defect.area_to_explore,
        )
```

### 6.2 `ReportRenderContext` (dataclass)

> **Type**: `dataclass` — Internal rendering context, not exposed to external APIs.

Context for rendering the final markdown report.

```python
from dataclasses import dataclass

@dataclass
class ReportRenderContext:
    """
    Context passed to ReporterAgent for markdown rendering.

    Contains both the FeatureReport data and rendering configuration.
    This is kept as a dataclass because it's purely internal orchestration
    and is not serialized to external systems or used as LLM output.
    """
    report: FeatureReport
    config: QADefectsReportConfig

    def should_use_categorized_view(self) -> bool:
        """Determine if categorized view should be used."""
        # Use categorized if:
        # 1. Report has categorized_defects populated, OR
        # 2. Total defects exceed max_defects_in_flat_view
        if self.report.is_categorized:
            return True
        return self.report.total_defect_count > self.config.max_defects_in_flat_view

    def get_risk_matrix_rows(self) -> List[RiskMatrixRow]:
        """Get all defects as RiskMatrixRow objects."""
        return [RiskMatrixRow.from_defect_risk(d) for d in self.report.get_all_defects()]
```

---

## 7. Configuration YAML Schema

Reference configuration file: `config/qa_defects_service.yaml`

```yaml
qa_defects:
  # LLM Model Configuration
  intent:
    model: "meta-llama/llama-3.3-70b-instruct"

  summarize:
    model:
      pr: "anthropic/claude-3.5-haiku"
      issue: "openai/gpt-5.2"
      default: "openai/gpt-4o"

  categorize:
    model: "meta-llama/llama-3.3-70b-instruct"

  synthesize:
    model: "openai/gpt-5.2"

  # Batch Processing
  batch:
    categorize_threshold: 20 # Trigger categorization when >= 20 defects
    batch_size: 10 # Issues per batch
    max_concurrent_batches: 5

  # Jira Constraints
  jira:
    max_issues: 50 # Hard cap for JQL results
    allowed_domains:
      - "jira.company.com"

  # GitHub Constraints
  github:
    max_prs_per_issue: 5

  # Report Configuration
  report:
    output_format: "markdown"
    include_risk_emoji: true
    include_risk_matrix_table: true
    include_grouped_recommendations: true
    max_defects_in_flat_view: 15
```

---

## 8. Model Relationships Diagram

```mermaid
graph TD
    subgraph Input
        UserIntent
    end

    subgraph Analysis
        PRQualitySignal
        DefectRisk
        DefectAnalysisBatch
    end

    subgraph Orchestration
        IssueCategoryBucket
        IssueCategoryPlan
        CategoryAnalysisResult
    end

    subgraph Report
        RiskAssessment
        RiskDistribution
        RiskArea
        TestPhase
        FeatureReport
    end

    subgraph Rendering
        RiskMatrixRow
        ReportRenderContext
    end

    UserIntent --> DefectRisk
    PRQualitySignal --> DefectRisk
    DefectRisk --> DefectAnalysisBatch

    IssueCategoryBucket --> IssueCategoryPlan
    DefectRisk --> CategoryAnalysisResult

    CategoryAnalysisResult --> FeatureReport
    DefectRisk --> FeatureReport
    RiskAssessment --> FeatureReport
    RiskDistribution --> FeatureReport
    RiskArea --> FeatureReport
    TestPhase --> FeatureReport

    FeatureReport --> ReportRenderContext
    DefectRisk --> RiskMatrixRow
```

---

## 9. Design Decisions Summary

| Decision                                              | Rationale                                                               |
| ----------------------------------------------------- | ----------------------------------------------------------------------- |
| **Pydantic for LLM/API boundaries**                   | Validation, JSON schema for `response_format`, OpenAPI generation       |
| **dataclass for internal config**                     | Immutability with `frozen=True`, simple structure, no external exposure |
| Use `frozen=True` dataclasses for config              | Immutability, matches `GitHubSummaryLLMConfig` pattern                  |
| `RiskMatrixRow` as Pydantic (not dataclass)           | Used for API output rendering, benefits from Pydantic serialization     |
| `ReportRenderContext` as dataclass                    | Internal orchestration only, not serialized externally                  |
| Split `risk_factor` → `risk_level` + `risk_rationale` | Matches QA Risk Matrix "Risk Level" and "Why Risky?" columns            |
| Add `CategoryAnalysisResult`                          | Enables category-level synthesis for 20+ defects                        |
| Add `RiskDistribution`                                | Supports "Risk Distribution Summary" table in output                    |
| Add `categorized_defects` to `FeatureReport`          | Allows categorized view when count >= threshold                         |
| Include `risk_emoji` methods                          | Direct support for markdown emoji rendering like QA Risk Matrix         |

---

## 10. Change Log

| Date       | Change                                                                                                                  | Author        |
| ---------- | ----------------------------------------------------------------------------------------------------------------------- | ------------- |
| 2026-01-17 | Initial design                                                                                                          | TDD Architect |
| 2026-01-18 | Enhanced for categorization support and QA Risk Matrix alignment                                                        | TDD Architect |
| 2026-01-18 | Refactored: Pydantic for LLM/API, dataclasses for internal config                                                       | TDD Architect |
| 2026-01-18 | Added QADefectsGitHubConfig for file changes config (moved from hardcoded values in standard_tools.py)                  | TDD Architect |
| 2026-01-18 | Added `excluded_count` field to `BatchPRResult` to track PRs excluded due to author filtering                           | TDD Architect |
| 2026-01-19 | Added `DefectContextItem`, `BatchDefectContextResult`, and `QADefectsUnifiedContextConfig` for unified context fetching | TDD Architect |
