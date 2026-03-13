# QA Defects Service - Data Models

## Overview

This package contains all data models for the QA Defects & Feature Risk Analysis System. The models are designed following a clear separation of concerns:

| Model Type               | Technology                         | Use Case                                    |
| :----------------------- | :--------------------------------- | :------------------------------------------ |
| **Configuration Models** | `@dataclass(frozen=True)`          | YAML configuration loading, internal config |
| **LLM Models**           | `Pydantic BaseModel`               | LLM structured outputs, API validation      |
| **Orchestration Models** | `Pydantic BaseModel`               | Categorization, batch processing            |
| **Report Models**        | `Pydantic BaseModel` + `dataclass` | Final synthesis, markdown rendering         |
| **Phase Result Models**  | `@dataclass(frozen=True)`          | Phase output results (e.g., ReportResult)   |

## Installation

The models are part of the `qm_app` package and require no additional installation.

## Usage

### Quick Start

```python
from qm_app.services.qa_service.qa_defects_service.models import (
    # Configuration
    QADefectsLLMConfig,
    QADefectsBatchConfig,
    QADefectsReportConfig,
    # LLM Models
    UserIntent,
    DefectSummary,
    # Report Models
    FeatureReport,
    RiskAssessment,
    RiskDistribution,
)
from qm_app.services.configuration_service import get_config_service

# Load configuration
config_service = get_config_service()
llm_config = QADefectsLLMConfig.from_config(config_service)
batch_config = QADefectsBatchConfig.from_config(config_service)
report_config = QADefectsReportConfig.from_config(config_service)

print(f"Using intent model: {llm_config.intent_model}")
print(f"Categorize threshold: {batch_config.categorize_threshold}")
print(f"Report output: {report_config.get_expanded_output_directory()}")
```

### Configuration Models

Located in `qa_defects_config_models.py`:

```python
# LLM Model Configuration
llm_config = QADefectsLLMConfig.from_config(config_service)
print(llm_config.intent_model)       # meta-llama/llama-3.3-70b-instruct
print(llm_config.synthesize_model)   # openai/gpt-5.2

# Batch Configuration
batch_config = QADefectsBatchConfig.from_config(config_service)
print(batch_config.categorize_threshold)  # 20
print(batch_config.batch_size)             # 10

# Jira Configuration (with SSRF prevention)
jira_config = QADefectsJiraConfig.from_config(config_service)
print(jira_config.is_domain_allowed("strategyagile.atlassian.net"))  # True
print(jira_config.is_domain_allowed("evil.attacker.com"))            # False

# Report Configuration (Phase 6)
report_config = QADefectsReportConfig.from_config(config_service)
print(report_config.output_format)                  # markdown
print(report_config.get_expanded_output_directory())  # ~/Downloads expanded
print(report_config.include_risk_emoji)             # True
print(report_config.filename_prefix)                # qa_risk_report
```

### LLM Models (Pydantic)

Located in `qa_defects_llm_models.py`:

```python
# User Intent (from IntentClassifierAgent)
intent = UserIntent(
    intent_type="FEATURE_ANALYSIS",
    scenario="SCENARIO_1_FEATURE_LINK",
    issue_key="BCDA-7522",
    defect_scope="OPEN",
    focus_tags=["performance", "mobile"]
)

# Defect Summary (from AnalyzeDefectsAgent)
defect = DefectSummary(
    issue_key="BCDA-7997",
    issue_link="https://jira.example.com/browse/BCDA-7997",
    title="Export fails for large datasets",
    status="In Progress",
    priority="High",
    assignee="developer@example.com",
    risk_level="HIGH",  # Uppercase: HIGH/MEDIUM/LOW
    risk_reasoning="Core functionality affected",
    issue_summary="Export crashes for datasets over 10k rows",
    code_change_summary="PR #456 implements chunking",
    areas_to_explore=["Test with various dataset sizes", "Memory profiling"],
    test_suggestions=["Test large exports (10k+ rows)", "Monitor memory usage"],
)

# Get risk emoji
print(f"Risk: {defect.get_risk_emoji()} {defect.risk_level}")  # 🔴 HIGH
```

### Report Models

Located in `qa_defects_report_models.py`:

```python
# Create feature report (flat mode)
report = FeatureReport(
    feature_id="BCDA-7522",
    feature_summary="Feature X Enhancement",
    current_status="In Progress",
    overall_risk=RiskAssessment(
        level="HIGH",
        reasoning="Multiple high-priority defects"
    ),
    defects=[defect],  # List[DefectSummary]
    categorized_defects=None,  # None = flat mode
).with_timestamp()

# Compute risk distribution
dist = report.compute_risk_distribution()
print(f"High: {dist.high_count}, Medium: {dist.medium_count}, Low: {dist.low_count}")

# Check output mode
print(f"Is categorized: {report.is_categorized}")  # False (flat mode)
```

### Phase 6: Report Generation

Located in `orchestration/phase_report.py`:

```python
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_report import (
    generate_report_phase,
    ReportResult,
)

# Generate and save report
result: ReportResult = await generate_report_phase(report)

if result.success:
    print(f"Report saved: {result.file_path}")
    print(result.markdown[:500])  # Preview content
else:
    print(f"Error: {result.error}")
```

## Testing

### Run Unit Tests

```bash
source .venv/bin/activate
python -m pytest qm_app/services/qa_service/qa_defects_service/tests/ -v

# Run Phase 6 report tests specifically
python -m pytest qm_app/services/qa_service/qa_defects_service/tests/ -k "report" -v
```

### Run Debug Playground

```bash
source .venv/bin/activate
python qm_app/services/qa_service/qa_defects_service/orchestration/debug_playground.py
```

## Configuration

Configuration is loaded from `config/qa_defects_service.yaml`:

```yaml
qa_defects:
  intent:
    model: "meta-llama/llama-3.3-70b-instruct"

  summarize:
    model:
      pr: "anthropic/claude-3.5-haiku"
      issue: "openai/gpt-5.2"
      default: "openai/gpt-4o"

  batch:
    categorize_threshold: 20 # Trigger categorization for 20+ defects
    batch_size: 10
    max_concurrent_batches: 5

  jira:
    max_issues: 50
    allowed_domains:
      - "strategyagile.atlassian.net"

  # Phase 6: Report Generation Configuration
  report:
    output_format: "markdown"           # markdown | html | csv (future)
    output_directory: "~/Downloads"     # Directory for report output
    include_risk_emoji: true
    include_risk_matrix_table: true
    include_grouped_recommendations: true
    max_defects_in_flat_view: 15
    filename_prefix: "qa_risk_report"   # e.g., qa_risk_report_BCDA-7522_20260120.md
    include_timestamp_in_filename: true
```

## Model Validation

All Pydantic models include built-in validation:

```python
from pydantic import ValidationError

# Issue key format validation
try:
    UserIntent(
        intent_type="ISSUE_ANALYSIS",
        issue_key="invalid-key"  # Must match PROJECT-123 format
    )
except ValidationError as e:
    print(e)  # "Invalid issue key format: invalid-key"

# JQL length constraint
try:
    UserIntent(
        intent_type="JQL_ANALYSIS",
        jql="a" * 2001  # Max 2000 chars
    )
except ValidationError as e:
    print(e)  # "JQL query too long: 2001 chars"

# Risk level validation
try:
    DefectSummary(risk_level="Critical")  # Must be HIGH/MEDIUM/LOW
except ValidationError as e:
    print(e)
```

## Output Modes

Phase 6 supports two output modes based on `FeatureReport.is_categorized`:

| Mode | Condition | Output Format |
|:-----|:----------|:--------------|
| **Flat** | `categorized_defects` is None/empty | Individual defect sections with bullet lists |
| **Categorized** | `categorized_defects` populated | Defects grouped by category with summaries |

## Design Reference

See `docs/14_TDD_PHASE_6_REPORT_GENERATION.md` for the complete Phase 6 design specification.
