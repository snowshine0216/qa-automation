# RCA Categorization Workflow

> **Quick Start Guide** for running and testing the RCA Categorization workflow

## 📋 Overview

The RCA Categorization Workflow automatically:
1. 🔍 Fetches RCA defects from Jira based on configurable date ranges
2. 🤖 Uses AI to categorize defects by functionality/feature area
3. 💾 Stores results in Weaviate for future retrieval
4. ✅ Optionally evaluates categorization quality using LLM-as-Judge
5. 📄 Generates comprehensive markdown reports

---

## 🚀 Quick Start

### Prerequisites

```bash
# 1. Activate your Python virtual environment
source .venv/bin/activate

# 2. Ensure all dependencies are installed
# (Django settings configured, Jira/Weaviate accessible)
```

### Run the Workflow

#### Option 1: Using the Debug Playground (Recommended for Testing)

```bash
# Navigate to the agent directory
cd qm_app/services/qa_service/qa_assistant_agent

# Run with default dates (yesterday to today)
python debug_playground.py

# Run with custom date range
python debug_playground.py --start 2025-12-01 --end 2025-12-07

# Run with verbose logging
python debug_playground.py --start 2025-12-01 --end 2025-12-07 --verbose
```

#### Option 2: Using Celery (Production)

```python
from qm_app.tasks.qa_service_tasks import run_rca_categorization_pipeline_task

# Trigger background task
task = run_rca_categorization_pipeline_task.delay(
    resolved_start="2025-12-01",
    resolved_end="2025-12-07"
)

# Check status
print(f"Task ID: {task.id}")
print(f"Status: {task.status}")

# Wait for result (blocks until complete)
result_path = task.get(timeout=600)  # 10 minute timeout
print(f"Report saved to: {result_path}")
```

#### Option 3: Direct Python Import

```python
import asyncio
from qm_app.services.qa_service.qa_assistant_agent.workflows.rca_categorization_workflow import (
    run_rca_categorization_pipeline
)

# Run workflow
output_path = asyncio.run(run_rca_categorization_pipeline(
    resolved_start="2025-12-01",
    resolved_end="2025-12-07"
))

print(f"Report saved to: {output_path}")
```

---

## 🧪 Running Tests

### Run All Tests

```bash
# From project root, with venv activated
source .venv/bin/activate

# Run all workflow-related tests
pytest qm_app/services/qa_service/qa_assistant_agent/tests/ -v

# Run with coverage report
pytest qm_app/services/qa_service/qa_assistant_agent/tests/ \
    --cov=qm_app.services.qa_service.qa_assistant_agent \
    --cov-report=html
```

### Run Specific Test Suites

```bash
# Test utilities only
pytest qm_app/services/qa_service/qa_assistant_agent/tests/test_utils/ -v

# Test specific module
pytest qm_app/services/qa_service/qa_assistant_agent/tests/test_utils/test_date_utils.py -v

# Run with short traceback
pytest qm_app/services/qa_service/qa_assistant_agent/tests/ -v --tb=short
```

### Test Output Example

```
======================== test session starts ========================
collected 27 items

test_batch_utils.py::TestChunkIssues::test_chunk_exact_fit PASSED
test_batch_utils.py::TestChunkIssues::test_chunk_with_remainder PASSED
test_date_utils.py::TestCalculateDateRange::test_yesterday_to_today_range PASSED
...

======================== 27 passed in 0.06s ========================
✅ All tests passing!
```

---

## ⚙️ Configuration

### Main Configuration File

Edit `config/qa_assistant_service.yaml`:

```yaml
qa_assistant:
  jira:
    # Maximum number of issues to analyze per run
    max_issues_to_analyze: 50
    
    # Default date range (relative to today)
    default_resolved_start_offset_days: -1  # yesterday
    default_resolved_end_offset_days: 0     # today
    
    # JQL template for fetching issues
    jql_template: |
      status = Done
      AND type = Defect
      AND resolved >= {resolved_start}
      AND resolved <= {resolved_end}
      AND project IN ("Your-Project")
    
    # Custom field ID for latest status/RCA
    latest_status_field_id: "customfield_12345"
  
  batch:
    # Issues processed per LLM call
    batch_size: 10
    
    # Maximum concurrent batches (for parallel processing)
    max_concurrent_batches: 5
    
    # Retry attempts per failed batch
    max_retries_per_batch: 3
  
  llm:
    # Model for categorization
    categorization_model: "azure/5.1"
    
    # Model for evaluation (LLM-as-Judge)
    evaluation_model: "azure/5.1"
  
  
  output:
    # Output configuration uses subtypes for extensibility
    subtypes:
      # RCA Analysis output settings
      rca_analysis:
        # Where reports are saved (relative to project root)
        output_directory: "outputs"
        
        # Report filename prefix
        filename_prefix: "qa_assistant_analysis"
        
        # Weaviate collection name for categorization results
        weaviate_collection_name: "RCAReports"
        
        # Template selection (mapped by category)
        default_template_name: "rca-analysis"
        category_output_templates:
          UI_UX: "rca-analysis-ui"
          Performance: "rca-analysis-perf"
      
      # RCA RAG Search output settings
      rca_rag_search:
        # Template for search analysis results
        default_template_name: "rca-search-analysis"
  
  # RAG Search configuration for retrieving relevant RCA context
  rag_search:
    # Cache TTL in seconds (0 = no cache)
    cache_ttl_seconds: 300
    
    # Enable evaluation metrics when DEBUG=True
    enable_evaluation_on_debug: true
    
    # Search subtypes (collection-specific settings)
    subtypes:
      # RCA search configuration
      rca_rag_search:
        collection_name: "RCAReports"
  
  evaluation:
    # Enable LLM-as-Judge evaluation
    enable_evaluation: true
  
  observability:
    # Enable Langfuse tracing when DEBUG=True
    enable_langfuse_on_debug: true
```

### Common Configuration Changes

**Change date range:**
```yaml
jira:
  default_resolved_start_offset_days: -7  # Last week
  default_resolved_end_offset_days: 0     # Today
```

**Increase batch size for faster processing:**
```yaml
batch:
  batch_size: 20                    # More issues per call
  max_concurrent_batches: 8         # More parallel batches
```

**Disable evaluation to save LLM costs:**
```yaml
evaluation:
  enable_evaluation: false
```

**Configure RAG search caching:**
```yaml
rag_search:
  cache_ttl_seconds: 600  # 10 minutes (0 = disabled)
```

---

## 🔍 RCA Search Feature (NEW)

### Overview

The RCA Search module provides hybrid vector + keyword search capabilities for retrieving relevant RCA context from your knowledge base.

### Key Features

- ✅ **Hybrid Search**: Combines vector and keyword search with configurable alpha (0.0-1.0)
- ✅ **Smart Caching**: Fetch-or-compute pattern with TTL-based invalidation
- ✅ **Evaluation Metrics**: Optional Precision, Recall, MRR in DEBUG mode
- ✅ **Resilience**: Automatic retry with exponential backoff
- ✅ **Flexible Configuration**: YAML-driven behavior

### Quick Start

```python
from qm_app.services.qa_service.qa_assistant_agent.context import search_rca_context

# Basic search
result = await search_rca_context(
    query="Dashboard memory leak issues",
    alpha=0.5,  # 0.0=keyword only, 1.0=vector only
    limit=5     # Number of results
)

# Access results
for item in result.items:
    print(f"Score: {item.score}")
    print(f"Content: {item.content}")
    print(f"Related Issues: {item.related_issues}")
```

### Search Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | str | Required | Search query text |
| `alpha` | float | 0.5 | Hybrid balance (0.0=keyword, 1.0=vector) |
| `limit` | int | 2 | Maximum results to return |
| `collection_name` | str | None | Override collection (defaults from config) |
| `expected_issues` | list[str] | None | For evaluation (DEBUG mode only) |

### Understanding Alpha Values

```python
# Pure keyword search (BM25)
result = await search_rca_context(query="login timeout", alpha=0.0)

# Balanced hybrid search
result = await search_rca_context(query="login timeout", alpha=0.5)

# Pure vector search (semantic)
result = await search_rca_context(query="login timeout", alpha=1.0)
```

### Evaluation Metrics (DEBUG Mode)

When `DEBUG=True` and `expected_issues` are provided:

```python
result = await search_rca_context(
    query="data export performance",
    alpha=0.5,
    limit=5,
    expected_issues=["PROJ-123", "PROJ-456"]  # Known relevant issues
)

# Access metrics
if result.metrics:
    print(f"Precision: {result.metrics.precision:.2%}")
    print(f"Recall: {result.metrics.recall:.2%}")
    print(f"MRR: {result.metrics.mrr:.4f}")
    print(f"Execution Time: {result.metrics.execution_time_ms:.2f}ms")
```

### Debug Playground

Test search functionality interactively:

```bash
# Run all test scenarios
python debug_playground_rca_search.py

# Test specific scenarios:
# - Basic search
# - Keyword vs vector search (alpha comparison)
# - Cache behavior
# - Error handling
# - Evaluation metrics
```

### Integration Example

Use in your workflows to fetch relevant RCA context:

```python
from qm_app.services.qa_service.qa_assistant_agent.context import search_rca_context

async def analyze_with_context(issue_description: str):
    # Search for similar past RCAs
    search_result = await search_rca_context(
        query=issue_description,
        alpha=0.7,  # Favor vector search for semantic similarity
        limit=3
    )
    
    if search_result.success:
        # Use retrieved context in your analysis
        context = "\n\n".join([
            f"**{item.source_id}**: {item.content}"
            for item in search_result.items
        ])
        
        # Pass to LLM for enriched analysis
        prompt = f"Given these similar RCAs:\n{context}\n\nAnalyze: {issue_description}"
        # ... continue with LLM call
    
    return search_result
```

---

## 📊 Understanding the Output

### Report Structure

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

**Common Patterns**: Network timeouts, data source instability
**Recommendations**: Implement retry logic, add circuit breakers

---

## Evaluation Results (if enabled)

**Total Score**: 22/25

### Checkpoints
1. Coverage Completeness: 5/5
2. Category Clarity: 4/5
3. Pattern Identification: 5/5
4. Actionable Insights: 4/5
5. Conciseness & Readability: 4/5
```

### Output Location

Reports are saved to: `qm_app/services/qa_service/qa_assistant_agent/outputs/`

Filename format: `rca_categorization_YYYYMMDD_HHMMSS.md`

Example: `rca_categorization_20260205_164702.md`

---

## 🔧 Troubleshooting

### Common Issues

**Problem**: "No issues found"
```
Solution: Check your JQL query in config/qa_assistant_service.yaml
- Verify date range is correct
- Ensure project names are accurate
- Test JQL directly in Jira
```

**Problem**: "ImportError: No module named..."
```
Solution: Ensure virtual environment is activated
source .venv/bin/activate
```

**Problem**: "Jira connection timeout"
```
Solution: Check Jira credentials in Django settings
- Verify JIRA_URL, JIRA_USER, JIRA_TOKEN
- Test connection manually
```

**Problem**: "Weaviate save failed"
```
Solution: Verify Weaviate service is running
- Check WEAVIATE_URL in Django settings
- Ensure collection exists or can be created
```

**Problem**: Tests failing with timezone errors
```
Solution: This is expected if using different Python versions
The tests check for UTC timezone which may be represented as:
- datetime.timezone.utc (Python 3.9+)
- zoneinfo.ZoneInfo('UTC') (Python 3.11+)
Both are valid and equivalent.
```

---

## 🎯 Performance Tips

### Speed Optimization

1. **Increase Concurrency** (if LLM rate limits allow)
   ```yaml
   batch:
     max_concurrent_batches: 8  # Default is 5
   ```

2. **Larger Batch Size** (fewer API calls)
   ```yaml
   batch:
     batch_size: 20  # Default is 10
   ```

3. **Disable Evaluation** (for faster runs during testing)
   ```yaml
   evaluation:
     enable_evaluation: false
   ```

### Cost Optimization

1. **Reduce Issue Count**
   ```yaml
   jira:
     max_issues_to_analyze: 25  # Default is 50
   ```

2. **Disable Evaluation**
   ```yaml
   evaluation:
     enable_evaluation: false  # Saves 1 LLM call per run
   ```

---

## 📚 Additional Resources

### RCA Categorization
- **TDD Design Document**: `../docs/4_RCA_CATEGORIZATION_TDD_PLAN.md`
- **Implementation Guide**: `../docs/RCA_CATEGORIZATION_IMPLEMENTATION_GUIDE.md`
- **Implementation Summary**: `../docs/IMPLEMENTATION_SUMMARY.md`
- **Debug Playground**: `../debug_playground.py`

### RCA Search
- **TDD Design Document**: `../docs/5_RCA_SEARCH_TDD_PLAN.md`
- **Implementation Summary**: `../docs/RCA_SEARCH_IMPLEMENTATION_SUMMARY.md`
- **Debug Playground**: `../debug_playground_rca_search.py`
- **API Reference**: `../context/rca_search.py`

---

## 🆘 Need Help?

1. Check the **Implementation Guide** for detailed examples
2. Run the **debug playground** with `--verbose` flag for detailed logs
3. Review **test files** in `../tests/` for usage examples
4. Check **configuration file** at `config/qa_assistant_service.yaml`

---

## 🎓 Key Concepts

### Workflow Stages

1. **Fetch** - Retrieves RCA defects from Jira (single optimized query)
2. **Categorize** - AI analyzes defects in parallel batches
3. **Evaluate** - Optional LLM-as-Judge quality check
4. **Store** - Saves results to Weaviate for RAG retrieval
5. **Report** - Generates markdown summary

### Performance Features

- ⚡ **N+1 Prevention**: Single Jira API call (not N+1)
- 🔄 **Concurrent Processing**: Up to 5 batches in parallel
- 🔁 **Auto-Retry**: Retries failed batches automatically
- 🎯 **Smart Batching**: Configurable batch sizes

### Configuration Philosophy

- **YAML-based**: All settings in one file
- **Environment-aware**: DEBUG mode enables tracing
- **Override-friendly**: CLI args override config defaults
- **Validated**: Uses Pydantic/dataclass validation

---

**Happy Categorizing! 🚀**

*For issues or questions, refer to the documentation in `../docs/`*
