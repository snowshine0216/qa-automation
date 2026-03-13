# QA Agent Retrieval - Refactoring Summary

**Date**: 2026-02-10
**Task**: Refactor `qa_agent_retrieval.py` and create comprehensive retrieval evaluation framework

---

## Objective

Transform `qa_agent_retrieval.py` from a complex multi-agent QA plan generation workflow (Orchestrator -> Writer -> Evaluator with MCP data gathering) into a **focused RAG retrieval evaluation module** to test how well the LLM rewrites user input into effective search queries and retrieves relevant RCA context from Weaviate.

---

## Changes Made

### 1. Refactored `qa_agent_retrieval.py` (1167 -> ~260 lines)

**Removed**:
- Multi-agent handoff orchestration (3-agent pipeline)
- MCP tools for data gathering (Confluence, GitHub, JIRA sub-agents)
- QA Plan Writer agent and instructions
- QA Plan Evaluator agent and instructions
- Parallel data gathering factory and runner
- Save plan tools (`save_qa_plan_to_file`, `save_enhanced_plan_to_file`)
- Complex data models: `GatheredContext`, `DesignContext`, `PRAnalysis`, `IssueContext`, `ChangedFile`, `QAPlanOutput`
- Code execution tool (`execute_analysis_script`)
- Confluence Reader, GitHub PR Analyzer, JIRA Issue Analyzer sub-agent factories

**Kept**:
- `search_related_test_points` RAG search tool (calls `search_rca_context`)
- Core search integration with Weaviate hybrid search

**Added**:
- `RAGArtifact` — focused Pydantic model for a single retrieved artifact
- `RetrievalResult` — output model with rewritten queries + artifacts
- `QA_RETRIEVAL_INSTRUCTION` — focused on query rewriting strategy
- `retrieve_qa_context()` — standalone async entry point
- `_tracked_queries` — module-level query tracking for evaluation
- Simple CLI entry point for manual testing

**Key Function**:
```python
async def retrieve_qa_context(
    user_input: str,
    model_name: str = "azure/5.1",
) -> RetrievalResult
```

---

### 2. Created `evaluations/qa_agent_retrieval_evaluation.py` (~430 lines, NEW)

**Purpose**: Comprehensive evaluation framework with retrieval-specific metrics.

**Key Features**:

#### Data Models
- `RetrievalTestCase`: Test case with query, feature_id, expected results
- `RetrievalTestResult`: Result with metrics, matched/missing/extra issues
- `AggregateMetrics`: Avg Precision, Recall, MRR across all tests
- `RetrievalEvaluationReport`: Complete evaluation summary

#### Core Functions
- `load_retrieval_test_cases()`: Load from JSON
- `run_single_retrieval_test()`: Execute one test case
- `calculate_precision()`, `calculate_recall()`, `calculate_mrr()`: Metric functions
- `collect_issues_from_artifacts()`, `collect_categories_from_artifacts()`: Extractors
- `evaluate_all_retrieval_cases()`: Run full evaluation suite
- `generate_markdown_report()`: Create detailed MD report

#### Metrics Calculated
- **Per Test Case**: Precision, Recall, MRR, matched/missing/extra issues
- **Pass/Fail**: Based on `minimum_matches` threshold
- **Aggregate**: Avg P/R/MRR, accuracy

#### Output Format
Markdown reports saved to: `evaluations/outputs/retrieval_evaluation_YYYYMMDD_HHMMSS.md`

**Report Sections**:
1. Executive Summary (pass/fail counts, accuracy)
2. Aggregate Metrics Table (Avg P/R/MRR)
3. Per-Test-Case Summary Table
4. Passed Tests (with rewritten queries and matched issues)
5. Failed Tests (detailed error analysis)
6. Appendix (all test case details)

---

### 3. Created `evaluations/datasets/retrieval_test_cases.json` (16 test cases, NEW)

**Data Source**: Crawled all 13 child pages under [26.02 Feature QA Summary](https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5573509172) from Confluence (CQT space) via Atlassian MCP.

**Test Cases**:

| # | Feature ID | Feature Description | Expected RAG Category |
|---|-----------|--------------------|-----------------------|
| 1 | BCIN-6634 | Modern Grid layout optimization | Modern Grid Visualization |
| 2 | BCIN-6637 | Modern Grid multi-form attribute | Modern Grid Visualization |
| 3 | BCIN-3759 | Modern Grid outline state | Modern Grid Visualization |
| 4 | BCED-4238 | Embed SDK parallel render | Embedding SDK |
| 5 | BCDA-3039 | Filter editing in paused mode | Workstation/Library Filters |
| 6 | BCDA-3032 | Dynamic date filter options | Filters/Search |
| 7 | BCDA-3070 | Dashboard TOC horizontal | UI/Library Menus and TOC |
| 8 | BCDA-7522 | Maximize viz in panel | Dashboard Layout |
| 9 | BCVE-5670 | Visualization color palette | Color Palette/Theme Crashes |
| 10 | BCED-3541 | Unify dashboard icons | UI Behavior |
| 11 | BCFR-3071 | DB execution wildcards | Dashboard Engine |
| 12 | BCFR-3273 | Derived metric tool | Metrics/Formatting |
| 13 | BCEN-4386 | Contextual link config | Security/URL Validation |
| 14 | BCIN-6634 | Modern Grid Excel export risks | Export/Iterator |
| 15 | BCVE-5178 | Curved line smoothness | PDF Export/Visualization |
| 16 | BCIN-5335 | Cube-based report creation | Report Editor/Performance |

**Expected Results Mapping**: Each test case maps to specific JIRA issue keys and RCA categories that exist in the Weaviate `RCAReports` collection (233 issues, populated from `outputs/qa_assistant_analysis_20260210_020720.md`).

---

### 4. Supporting Documentation Created

#### `docs/qa_plan_retrieval/README_RETRIEVAL_EVALUATION.md`
- Comprehensive usage guide
- Metric definitions and target goals
- Configuration instructions
- Debugging tips
- Integration guide

#### `docs/qa_plan_retrieval/QUICKSTART.md`
- 3-step quick start
- Report interpretation guide
- Troubleshooting checklist

#### `docs/qa_plan_retrieval/REFACTORING_SUMMARY.md` (this file)
- Documents all changes
- Provides context for future developers

---

## Key Design Decisions

### 1. Pydantic Output Model
```python
class RetrievalResult(BaseModel):
    rewritten_queries: list[str]   # Queries the LLM generated
    artifacts: list[RAGArtifact]   # Retrieved RAG artifacts
    total_results: int             # Count
    success: bool                  # Status
    error_message: Optional[str]   # Error details
```
- **No URLs** in this stage (per requirement)
- Focus on RAG artifacts + the queries used to find them
- Enables evaluation of both query quality and retrieval quality

### 2. Query Tracking
Uses module-level `_tracked_queries` list to capture the exact queries the LLM sends to `search_related_test_points`. This serves as a fallback if the agent's structured output doesn't populate `rewritten_queries`.

### 3. Evaluation Baseline
Follows the same pattern as `debug_playground_rca_search.py::test_with_evaluation`:
- Loads test cases from JSON
- Runs actual Weaviate searches (no mocks)
- Calculates Precision, Recall, MRR
- Compares against expected issue keys

### 4. Real-World Test Data
Test cases are derived from actual 26.02 release features (from Confluence), not synthetic data. This ensures the evaluation measures real-world retrieval quality.

---

## File Structure (After Refactoring)

```
qa_plan_spike/
├── qa_agent_retrieval.py                        # Refactored (~260 lines)
├── qa_agent_parser.py                           # Existing (parser)
├── qa_agent_qa_plan.py                          # Original full workflow (unchanged)
├── qa_agent_writer.py                           # Existing (writer)
├── qa_agent_evaluation.py                       # Existing (plan evaluator)
├── qa_agent_data_agthering.py                   # Existing (data gathering)
├── evaluations/
│   ├── __init__.py
│   ├── datasets/
│   │   ├── parser_test_cases.json               # Existing (parser tests)
│   │   └── retrieval_test_cases.json            # NEW (16 real-world tests)
│   ├── qa_agent_parser_evaluation.py            # Existing (parser eval)
│   ├── qa_agent_retrieval_evaluation.py         # NEW (retrieval eval)
│   └── outputs/                                 # NEW (generated reports)
│       └── retrieval_evaluation_*.md
└── docs/
    ├── qa_plan_parser/                          # Existing (parser docs)
    │   ├── README_PARSER_EVALUATION.md
    │   ├── QUICKSTART.md
    │   └── REFACTORING_SUMMARY.md
    ├── qa_plan_retrieval/                       # NEW (retrieval docs)
    │   ├── README_RETRIEVAL_EVALUATION.md
    │   ├── QUICKSTART.md
    │   └── REFACTORING_SUMMARY.md
    └── qa_plan_generator_design.md              # Existing
```

---

## Comparison: Parser vs Retrieval Evaluation

| Aspect | Parser Evaluation | Retrieval Evaluation |
|--------|------------------|---------------------|
| **Tests** | 20 test cases | 16 test cases |
| **Input** | NL text with URLs/references | NL feature description |
| **Output** | Confluence URLs, GitHub PRs, JIRA keys | RAG artifacts + rewritten queries |
| **Metrics** | Precision, Recall, F1 per field | Precision, Recall, MRR per test |
| **Target Accuracy** | >= 95% | >= 75% |
| **External Service** | LLM only | LLM + Weaviate |
| **Pass Criteria** | Exact match on all fields | minimum_matches threshold |

---

## Benefits of Refactoring

1. **Separation of Concerns**: Retrieval logic isolated and testable independently
2. **Comprehensive Testing**: 16 real-world test cases with quantitative metrics
3. **Rapid Iteration**: Quick feedback loop for instruction and parameter tuning
4. **Transparency**: Detailed reports show both query generation and retrieval quality
5. **Reusability**: Standalone retrieval can be used in other contexts
6. **Maintainability**: Focused module (~260 lines vs 1167 lines)
7. **Real-World Validation**: Test data from actual Confluence features, not synthetic

---

## Next Steps

### Immediate
1. Run evaluation: `python evaluations/qa_agent_retrieval_evaluation.py`
2. Review report in `evaluations/outputs/`
3. Analyze failures and iterate on instructions

### If Metrics Are Low
1. Review rewritten queries in the report
2. Identify vocabulary gaps between queries and RAG content
3. Update `QA_RETRIEVAL_INSTRUCTION` with better domain examples
4. Tune search alpha (0.3 for more keyword, 0.7 for more vector)
5. Increase search limit from 3 to 5 for broader coverage
6. Re-run evaluation

### After Acceptable Accuracy
1. Integrate validated retrieval into `qa_agent_qa_plan.py`
2. Add retrieval evaluation to CI/CD pipeline
3. Document retrieval performance in production
4. Expand test dataset with features from other releases

---

**Summary**: Successfully refactored `qa_agent_retrieval.py` from 1167 lines of complex multi-agent orchestration to ~260 lines of focused RAG retrieval. Created a comprehensive evaluation framework with 16 real-world test cases from the 26.02 release, calculating Precision, Recall, and MRR. The retrieval agent can now be independently tested, iterated, and validated before integration into the full QA plan workflow.
