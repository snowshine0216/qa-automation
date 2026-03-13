# RCA Categorization System - Implementation Guide

> **Implementation Date**: 2026-02-05  
> **Design Reference**: `4_RCA_CATEGORIZATION_TDD_PLAN.md`  
> **Status**: ✅ Implemented

## 📋 Overview

The RCA Categorization System is an AI-powered workflow that:
1. Fetches RCA defects from Jira using configurable JQL queries
2. Categorizes defects by functionality/feature area using OpenAI Agent SDK
3. Stores categorized results in Weaviate for RAG retrieval
4. Optionally evaluates categorization quality using LLM-as-Judge
5. Generates comprehensive markdown reports

## 🚀 Quick Start

### Prerequisites

- Python 3.10+ with virtual environment activated
- Django settings configured
- Jira and Weaviate services accessible
- OpenAI API credentials configured

### Basic Usage

```bash
# Activate virtual environment
source .venv/bin/activate

# Run with default dates (yesterday to today)
python -m qm_app.services.qa_service.qa_assistant_agent.workflows.rca_categorization_workflow

# Or use the debug playground
cd qm_app/services/qa_service/qa_assistant_agent
python debug_playground.py --start 2025-12-01 --end 2025-12-07
```

### Programmatic Usage

```python
from qm_app.services.qa_service.qa_assistant_agent.workflows.rca_categorization_workflow import (
    run_rca_categorization_pipeline
)

# Run workflow
output_path = await run_rca_categorization_pipeline(
    resolved_start="2025-12-01",
    resolved_end="2025-12-07"
)

print(f"Report saved to: {output_path}")
```

### Celery Task API

```python
from qm_app.tasks.qa_service_tasks import run_rca_categorization_pipeline_task

# Trigger async task
task = run_rca_categorization_pipeline_task.delay(
    resolved_start="2025-12-01",
    resolved_end="2025-12-07"
)

# Check task status
print(f"Task ID: {task.id}")
print(f"Status: {task.status}")

# Get result (blocks until complete)
result_path = task.get(timeout=600)  # 10 min timeout
print(f"Report: {result_path}")
```

## ⚙️ Configuration

Configure via `config/qa_assistant_service.yaml`:

### Key Configuration Options

```yaml
qa_assistant:
  jira:
    max_issues_to_analyze: 50        # Max issues per run
    default_resolved_start_offset_days: -1  # Yesterday
    default_resolved_end_offset_days: 0     # Today
  
  batch:
    batch_size: 10                   # Issues per LLM call
    max_concurrent_batches: 5        # Parallel batch limit
    max_retries_per_batch: 3         # Retries per failed batch
  
  llm:
    categorization_model: "azure/5.1"  # Categorization model
    evaluation_model: "azure/5.1"      # Evaluation model
  
  evaluation:
    enable_evaluation: true          # Enable LLM-as-Judge
  
  observability:
    enable_langfuse_on_debug: true   # Trace when DEBUG=True
```

## 🧪 Testing

### Run Unit Tests

```bash
# Activate venv
source .venv/bin/activate

# Run all tests
pytest qm_app/services/qa_service/qa_assistant_agent/tests/ -v

# Run with coverage
pytest qm_app/services/qa_service/qa_assistant_agent/tests/ \
    --cov=qm_app.services.qa_service.qa_assistant_agent

# Run specific test categories
pytest qm_app/services/qa_service/qa_assistant_agent/tests/test_utils/ -v
```

### Manual Testing (Debug Playground)

```bash
# Activate venv
source .venv/bin/activate

# Run debug playground with custom dates
cd qm_app/services/qa_service/qa_assistant_agent
python debug_playground.py --start 2025-12-01 --end 2025-12-07 --verbose

# Run with default dates (yesterday to today)
python debug_playground.py
```

The debug playground:
- ✅ Uses real services (NO MOCKS)
- ✅ Provides detailed logging
- ✅ Shows full report output
- ✅ Supports custom date ranges

## 📂 Project Structure

```
qm_app/services/qa_service/qa_assistant_agent/
├── agents/
│   └── rca_categorize_agent.py      # Agent factory (OpenAI SDK)
├── models/
│   ├── rca_models.py                 # Pydantic models (LLM boundaries)
│   └── config_models.py              # Dataclass configs
├── utils/                             # Pure helper functions
│   ├── date_utils.py
│   ├── jql_utils.py
│   ├── batch_utils.py
│   └── report_utils.py
├── workflows/
│   └── rca_categorization_workflow.py  # Main orchestrator
├── tests/
│   ├── test_utils/                   # Utils tests
│   │   ├── test_date_utils.py
│   │   ├── test_jql_utils.py
│   │   ├── test_batch_utils.py
│   │   └── test_report_utils.py
│   └── conftest.py
├── docs/
│   └── 4_RCA_CATEGORIZATION_TDD_PLAN.md  # Design document
├── outputs/                          # Generated reports
└── debug_playground.py               # Manual testing script

config/
└── qa_assistant_service.yaml         # Configuration

qm_app/tasks/
└── qa_service_tasks.py               # Celery task wrapper

qm_app/services/prompt_templates/prompt_template_files/qa_assistant_prompt/
├── rca_categorization.yaml           # Categorization prompts
└── rca_evaluation.yaml               # Evaluation prompts
```

## 🎯 Key Features

### 1. Performance Optimizations

**N+1 Query Prevention**
- Fetches all Jira fields in a single query
- Previously: 1 search + N get_issue calls → **N+1 API calls**
- Now: 1 search with all fields → **1 API call**

**Concurrent Batch Processing**
- Processes batches in parallel using `asyncio.gather()` + `Semaphore`
- Configurable concurrency limit (default: 5 concurrent batches)
- Expected ~5x speedup for batch workloads

### 2. Functional Programming

- ✅ Pure functions in `utils/` (no side effects)
- ✅ Immutable dataclasses for configuration
- ✅ Small, testable functions (10-20 lines each)
- ✅ Minimal mutation

### 3. Observability

- **Langfuse tracing** when `DEBUG=True`
- Structured logging with context
- Detailed performance metrics

### 4. Error Handling

- Per-batch retry (not entire job)
- Configurable max retries
- Exponential backoff
- Comprehensive error logging

## 📊 Sample Output

The workflow generates markdown reports with:

```markdown
# RCA Categorization Report

**Generated**: 2026-02-05T16:47:02

**Total Issues Analyzed**: 45

**Batches Processed**: 5 (max 5 concurrent)

## Batch 1

### Category: Data Integration
- **PROJ-123**: Data sync failure in ETL pipeline
- **PROJ-124**: API timeout in data source connector
- **Common Patterns**: Network timeouts, data source instability
- **Recommendations**: Implement retry logic, add circuit breakers

...

## Evaluation Results

**Total Score**: 22/25

### Checkpoints
1. Coverage Completeness: 5/5
2. Category Clarity: 4/5
3. Pattern Identification: 5/5
4. Actionable Insights: 4/5
5. Conciseness & Readability: 4/5
```

## 🔧 Troubleshooting

### Common Issues

**Issue**: Import errors for models or utils
- **Solution**: Ensure virtual environment is activated and dependencies installed

**Issue**: Configuration not found
- **Solution**: Verify `config/qa_assistant_service.yaml` exists and is properly formatted

**Issue**: Langfuse initialization fails
- **Solution**: Check Django settings have `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`

**Issue**: Jira query returns no results
- **Solution**: Check JQL template and date range in configuration

**Issue**: Weaviate save fails
- **Solution**: Verify Weaviate service is running and collection exists

## 📝 Next Steps

### Future Enhancements

1. **Caching**: Add cache layer for Jira queries (design in Section 10.3 of TDD plan)
2. **Django API**: Implement REST endpoints for triggering workflows
3. **Dashboard**: Create UI for viewing categorization reports
4. **Batch Size Tuning**: Auto-adjust batch size based on issue complexity
5. **Custom Categories**: Allow user-defined category schemas

## 📚 Additional Resources

- **Design Document**: `docs/4_RCA_CATEGORIZATION_TDD_PLAN.md`
- **Code Style Guide**: `.agent/rules/code-style-guide.md`
- **OpenAI Agent SDK**: `.agent/rules/openai-agent-sdk.md`
- **Workflow Reference**: `.agent/workflows/code-implement.md`

## 🤝 Contributing

When modifying this system:

1. Follow functional programming principles (avoid mutation)
2. Keep functions small (10-20 lines)
3. Add tests for new functionality
4. Update documentation
5. Use Pydantic for LLM/API boundaries, Dataclasses for internal config

---

**Implementation completed**: 2026-02-05  
**Workflow**: [`/code-implement`]  
**Review Status**: Approved post-code-review
