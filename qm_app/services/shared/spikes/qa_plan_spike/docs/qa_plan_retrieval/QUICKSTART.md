# QA Agent Retrieval - Quick Start Guide

## Run Evaluation in 3 Steps

### Step 1: Verify RAG Data is Populated

Ensure the Weaviate `RCAReports` collection contains the 233 RCA issues from the categorization workflow. You can verify by running:

```bash
python qm_app/services/qa_service/qa_assistant_agent/debug_playground_rca_search.py
```

**Expected output**: Basic search returns results with content, categories, and related issues.

---

### Step 2: Run Evaluation

```bash
# Activate virtual environment first
source .venv/bin/activate

# Run full evaluation (16 test cases)
python qm_app/services/shared/spikes/qa_plan_spike/evaluations/qa_agent_retrieval_evaluation.py
```

**What it does**:
- Loads 16 test cases from `evaluations/datasets/retrieval_test_cases.json`
- Runs LLM retrieval agent on each test case (generates queries, searches RAG)
- Calculates Precision, Recall, MRR for each test case
- Generates detailed Markdown report
- Saves to `evaluations/outputs/retrieval_evaluation_YYYYMMDD_HHMMSS.md`

**Expected runtime**: ~3-5 minutes (each test case involves LLM + Weaviate calls)

---

### Step 3: Review Results

```bash
# Find latest report
ls -lt evaluations/outputs/retrieval_evaluation_*.md | head -1

# View report
cat evaluations/outputs/retrieval_evaluation_YYYYMMDD_HHMMSS.md

# Or open in your editor
code evaluations/outputs/retrieval_evaluation_YYYYMMDD_HHMMSS.md
```

**What to look for**:
- **Accuracy**: Should be >= 75% (12/16 or better)
- **Avg MRR**: Should be >= 0.50 (relevant results ranked high)
- **Failed tests**: Review rewritten queries — are they targeting the right domain?

---

## Understanding the Report

### Executive Summary
```markdown
## Executive Summary

- **Total Test Cases**: 16
- **Passed**: 13
- **Failed**: 3
- **Accuracy**: 81.2%
```

### Aggregate Metrics Table
```markdown
| Metric | Value |
|--------|-------|
| **Avg Precision** | 0.350 |
| **Avg Recall** | 0.450 |
| **Avg MRR** | 0.620 |
| **Accuracy** | 81.2% |
```

### Per-Test-Case Summary
```markdown
| # | Test ID | Feature | P | R | MRR | Matched | Status |
|---|---------|---------|---|---|-----|---------|--------|
| 1 | retrieval_01 | BCIN-6634 | 0.33 | 0.67 | 1.00 | BCIN-6594, BCIN-6577 | PASS |
| 2 | retrieval_04 | BCED-4238 | 0.50 | 0.33 | 1.00 | BCED-4471 | PASS |
```

**Metrics Explained**:
- **Precision**: Of all retrieved issues, how many are in the expected set?
- **Recall**: Of all expected issues, how many were actually retrieved?
- **MRR**: 1/rank of the first relevant result (higher = relevant results ranked first)
- **Matched**: Which expected issues were successfully retrieved
- **Status**: PASS if `matched >= minimum_matches` threshold

---

## If Results Are Not Good (< 75%)

### 1. Identify Failure Patterns
Look at failed tests in the report:
- Are all failures in one domain? (e.g., all filter-related tests failing)
- Are the rewritten queries too generic? (e.g., "dashboard features" instead of "dashboard filter editing")
- Is the RAG data missing entries for certain categories?

### 2. Update Retrieval Instructions
Edit `qa_agent_retrieval.py`, find `QA_RETRIEVAL_INSTRUCTION` and refine:
```python
QA_RETRIEVAL_INSTRUCTION = """
...
# Add more specific query generation examples or domain-specific guidance
...
"""
```

### 3. Tune Search Parameters
In the `search_related_test_points` tool, adjust:
```python
result = await search_rca_context(
    query=query,
    alpha=0.5,   # Try 0.3 (more keyword) or 0.7 (more vector)
    limit=3,     # Try 5 for broader coverage
)
```

### 4. Re-run Evaluation
```bash
python qm_app/services/shared/spikes/qa_plan_spike/evaluations/qa_agent_retrieval_evaluation.py
```

### 5. Compare Reports
```bash
# List all reports chronologically
ls -lt evaluations/outputs/retrieval_evaluation_*.md
```

---

## Testing Individual Cases

If you want to test a specific input manually:

```python
import asyncio
from qm_app.services.shared.spikes.qa_plan_spike.qa_agent_retrieval import (
    retrieve_qa_context,
)

async def test():
    result = await retrieve_qa_context(
        "Creating QA plan for BCIN-6634 Optimize modern grid layout"
    )

    print(f"Success: {result.success}")
    print(f"Queries: {result.rewritten_queries}")
    print(f"Artifacts: {result.total_results}")
    for a in result.artifacts:
        print(f"  Category: {a.category}")
        print(f"  Issues: {a.related_issues}")
        print(f"  Score: {a.score}")

asyncio.run(test())
```

---

## Success Checklist

- [ ] Weaviate `RCAReports` collection populated (233 issues)
- [ ] Evaluation ran successfully (no connection errors)
- [ ] Report generated in `evaluations/outputs/`
- [ ] Accuracy >= 75%
- [ ] Avg MRR >= 0.50
- [ ] Reviewed failed tests (if any)
- [ ] Understand failure patterns
- [ ] Ready to integrate or iterate

---

## Tips

1. **Check RAG data first**: Most failures come from missing data in Weaviate
2. **Review rewritten queries**: The LLM's query generation is the key lever
3. **MRR matters most**: Even if precision/recall are moderate, high MRR means the best results are ranked first
4. **Iterate on instructions**: Small prompt changes can significantly improve query quality
5. **Compare runs**: Keep reports to track improvement over time
6. **Domain coverage**: Some features may not have matching RCA data — that's expected

---

## Related Documentation

- **README_RETRIEVAL_EVALUATION.md**: Comprehensive guide (this file's parent)
- **REFACTORING_SUMMARY.md**: What changed and why
- **qa_agent_retrieval.py**: Retrieval implementation
- **qa_agent_retrieval_evaluation.py**: Evaluation framework
- **retrieval_test_cases.json**: Test data with 16 real-world cases

---

**Last Updated**: 2026-02-10
**Version**: 1.0.0
**Status**: Ready for evaluation
