# QA Agent Retrieval - Evaluation Suite

## Overview

This evaluation suite tests the RAG retrieval agent's ability to find relevant historical RCA context from the Weaviate knowledge base given a natural language feature description. The agent rewrites user input into targeted search queries and retrieves artifacts that should contain relevant issue keys, categories, and test points.

## Files

### 1. `qa_agent_retrieval.py` (Refactored)
**Purpose**: Core retrieval module - focused ONLY on RAG search via Weaviate.

**Key Components**:
- `RAGArtifact`: Pydantic model for a single retrieved artifact
- `RetrievalResult`: Pydantic output model with rewritten queries + artifacts
- `QA_RETRIEVAL_INSTRUCTION`: Agent instructions for query rewriting and RAG search
- `create_qa_retrieval_agent()`: Creates the retrieval agent
- `retrieve_qa_context()`: Main async function to run retrieval
- `search_related_test_points`: Tool that calls `search_rca_context` on Weaviate

**Usage**:
```bash
# Run standalone with sample inputs
python qm_app/services/shared/spikes/qa_plan_spike/qa_agent_retrieval.py
```

### 2. `evaluations/qa_agent_retrieval_evaluation.py` (New)
**Purpose**: Comprehensive evaluation framework with retrieval-specific metrics.

**Key Components**:
- `RetrievalTestCase`, `RetrievalTestResult`: Models for test data and results
- `AggregateMetrics`: Precision, Recall, MRR aggregated across all tests
- `RetrievalEvaluationReport`: Complete evaluation summary
- `load_retrieval_test_cases()`: Loads test data from JSON
- `run_single_retrieval_test()`: Executes one test case
- `calculate_precision()`, `calculate_recall()`, `calculate_mrr()`: Metric functions
- `evaluate_all_retrieval_cases()`: Runs full evaluation suite
- `generate_markdown_report()`: Creates detailed MD report

**Usage**:
```bash
# Run full evaluation (16 test cases)
python qm_app/services/shared/spikes/qa_plan_spike/evaluations/qa_agent_retrieval_evaluation.py
```

### 3. `evaluations/datasets/retrieval_test_cases.json`
**Purpose**: Test dataset with 16 real-world test cases from 26.02 release features.

**Data Source**: Confluence page [26.02 Feature QA Summary](https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5573509172) — all 13 child pages were crawled to extract real feature names, JIRA keys, and Confluence URLs.

**Test Coverage**:
- 13 features from the 26.02 release (each with a real Confluence URL)
- 3 additional cross-feature and edge-case queries
- Expected issues mapped to RCA categories in the Weaviate `RCAReports` collection
- Features span: Modern Grid, Embed SDK, Filters, TOC, Color Palette, Icons, Engine, Metrics, Security

## Evaluation Metrics

### Per Test Case
- **Pass/Fail**: Based on `minimum_matches` threshold (at least N expected issues found)
- **Precision**: relevant retrieved / total retrieved
- **Recall**: relevant retrieved / total expected
- **MRR**: 1 / rank of first relevant item (Mean Reciprocal Rank)

### Aggregate
- **Avg Precision**: Mean precision across all test cases
- **Avg Recall**: Mean recall across all test cases
- **Avg MRR**: Mean MRR across all test cases
- **Accuracy**: Passed tests / Total tests

## Output

Evaluation results are saved to `evaluations/outputs/retrieval_evaluation_YYYYMMDD_HHMMSS.md`

### Report Structure
1. **Executive Summary**: Pass/fail counts, accuracy
2. **Aggregate Metrics Table**: Avg P/R/MRR
3. **Per-Test-Case Summary Table**: Feature, metrics, status for each test
4. **Passed Tests**: List with rewritten queries and matched issues
5. **Failed Tests**: Detailed error analysis with missing/extra issues
6. **Appendix**: Complete details for all test cases

## Running the Evaluation

### Prerequisites
1. Django environment configured
2. Weaviate service accessible with `RCAReports` collection populated
3. LLM service (Azure OpenAI) configured in settings
4. Virtual environment activated

### Step 1: Verify RAG Data
Ensure the `RCAReports` collection in Weaviate contains the RCA categorization data (233 issues, 8 batches). Reference data: `outputs/qa_assistant_analysis_20260210_020720.md`.

### Step 2: Run Quick Retrieval Test (Optional)
```bash
# Test retrieval with sample inputs
python qm_app/services/shared/spikes/qa_plan_spike/qa_agent_retrieval.py
```

### Step 3: Run Full Evaluation
```bash
# Run all 16 test cases and generate report
python qm_app/services/shared/spikes/qa_plan_spike/evaluations/qa_agent_retrieval_evaluation.py
```

### Step 4: Review Results
```bash
# Check latest evaluation report
ls -lt evaluations/outputs/retrieval_evaluation_*.md | head -1

# View report
cat evaluations/outputs/retrieval_evaluation_YYYYMMDD_HHMMSS.md
```

## Configuration

### Change Model
Edit `MODEL_NAME` in either file:
```python
MODEL_NAME = "azure/5.1"  # Default
# or
MODEL_NAME = "openrouter/sonnet-4.5"
```

### Add New Test Cases
Edit `evaluations/datasets/retrieval_test_cases.json`:
```json
{
    "test_cases": [
        {
            "id": "retrieval_new",
            "description": "Description of what this tests",
            "query": "Creating QA plan for PROJ-123 Feature description...",
            "feature_id": "PROJ-123",
            "confluence_url": "https://...",
            "expected_results": {
                "expected_issues": ["ISSUE-1", "ISSUE-2"],
                "expected_categories": ["Category Name"],
                "minimum_matches": 1,
                "description": "Why these are expected"
            }
        }
    ]
}
```

## Expected Results

### Target Metrics (Goal)
- **Accuracy**: >= 75% (12/16 or better)
- **Avg Precision**: >= 0.30
- **Avg Recall**: >= 0.40
- **Avg MRR**: >= 0.50

> Note: Retrieval metrics are naturally lower than parser metrics because RAG
> search involves semantic matching against a large knowledge base. The key
> metric is **Accuracy** (pass/fail based on minimum_matches) and **MRR**
> (quality of ranking).

### Common Failure Modes
1. **Query Mismatch**: LLM generates queries too generic or too specific for the RAG content
2. **Vocabulary Gap**: Feature description uses different terms than RCA data
3. **Cross-Domain Confusion**: Retrieval returns results from wrong feature domain
4. **Low Coverage**: RAG data doesn't contain relevant entries for the queried feature

## Debugging

### If Retrieval Fails
1. Check the error in the evaluation report
2. Run the specific input manually:
```python
from qa_agent_retrieval import retrieve_qa_context
import asyncio

async def test():
    result = await retrieve_qa_context("Your test input here")
    print(f"Queries: {result.rewritten_queries}")
    print(f"Artifacts: {len(result.artifacts)}")
    for a in result.artifacts:
        print(f"  Issues: {a.related_issues}, Category: {a.category}")

asyncio.run(test())
```

### If Metrics Are Low
1. Review failed test cases in the report
2. Check rewritten queries — are they targeting the right domain?
3. Update `QA_RETRIEVAL_INSTRUCTION` with better query generation guidance
4. Consider adjusting search alpha (keyword vs vector balance)
5. Re-run evaluation

## Changes from Original File

### Removed
- Multi-agent handoff orchestration (Orchestrator -> Writer -> Evaluator)
- MCP tools (Confluence, GitHub, JIRA data gathering sub-agents)
- QA Plan Writer agent and instructions
- QA Plan Evaluator agent and instructions
- Parallel data gathering (Confluence reader, GitHub PR analyzer, JIRA analyzer)
- Save plan tools (save_qa_plan_to_file, save_enhanced_plan_to_file)
- Complex data models (GatheredContext, DesignContext, PRAnalysis, IssueContext, etc.)
- Code execution tool (execute_analysis_script)

### Kept
- `search_related_test_points` RAG search tool
- Core search integration with `search_rca_context`

### Added
- `RAGArtifact` Pydantic model (focused artifact output)
- `RetrievalResult` Pydantic model (rewritten queries + artifacts)
- `QA_RETRIEVAL_INSTRUCTION` (focused on query rewriting strategy)
- `retrieve_qa_context()` standalone async function
- Query tracking (`_tracked_queries`) for evaluation
- Comprehensive evaluation framework with P/R/MRR
- 16 real-world test cases from 26.02 Confluence features
- Detailed Markdown report generation

## Integration

Once retrieval evaluation shows acceptable accuracy (>= 75%), integrate back into the full QA plan workflow:
```python
from qa_agent_retrieval import retrieve_qa_context

# In qa_agent_qa_plan.py orchestrator
async def orchestrate(user_input: str):
    # Step 1: Retrieve RAG context (validated component)
    retrieval = await retrieve_qa_context(user_input)

    # Step 2: Use retrieval results for plan generation
    rag_context = retrieval.artifacts
    # ... rest of workflow
```

## Next Steps

1. **Run Baseline Evaluation**: Get initial metrics
2. **Analyze Failures**: Review which test cases fail and why
3. **Iterate on Instructions**: Refine `QA_RETRIEVAL_INSTRUCTION` query strategy
4. **Tune Search Parameters**: Adjust alpha, limit, and collection settings
5. **Re-evaluate**: Run again to measure improvement
6. **Expand Test Cases**: Add more features from other releases
7. **Optimize Model**: Try different models if needed

---

**Last Updated**: 2026-02-10
**Version**: 1.0.0
**Status**: Ready for evaluation
