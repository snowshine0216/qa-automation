# QA Agent Parser - Refactoring Summary

**Date**: 2026-02-10  
**Task**: Refactor `qa_agent_parser.py` and create comprehensive evaluation framework

---

## 🎯 Objective

Transform `qa_agent_parser.py` from a complex multi-agent QA plan generation workflow into a **focused LLM parser evaluation suite** to test how well the LLM extracts structured references (Confluence URLs, GitHub PRs, JIRA keys) from natural language input.

---

## 📋 Changes Made

### 1. Refactored `qa_agent_parser.py` (325 → 155 lines)

**Removed**:
- ❌ RAG search integration (Weaviate queries)
- ❌ MCP tools for data gathering (Confluence, GitHub, JIRA APIs)
- ❌ QA Plan Writer agent
- ❌ QA Plan Evaluator agent
- ❌ Handoff-based multi-agent workflow
- ❌ Complex orchestration logic
- ❌ Context gathering models (`GatheredContext`, `DesignContext`, etc.)

**Kept**:
- ✅ `QAPlanInput` data model
- ✅ Parser agent creation (`create_qa_orchestrator_agent_parser`)
- ✅ Core parsing instructions (significantly enhanced)

**Added**:
- ✅ Standalone `parse_qa_plan_input()` async function
- ✅ Enhanced `QA_ORCHESTRATOR_INSTRUCTION` with detailed parsing rules
- ✅ Simple CLI entry point for manual testing
- ✅ Focus: **ONLY** URL/reference extraction

**Key Function**:
```python
async def parse_qa_plan_input(
    user_input: str,
    model_name: str = "azure/5.1",
) -> QAPlanInput
```

---

### 2. Created `qa_agent_parser_evaluation.py` (487 lines, NEW)

**Purpose**: Comprehensive evaluation framework with metrics and Markdown reporting.

**Key Features**:

#### Data Models
- `TestCase`: Single test case structure
- `TestResult`: Result with pass/fail and error details
- `FieldMetrics`: Precision, Recall, F1 per field
- `EvaluationReport`: Complete evaluation summary

#### Core Functions
- `load_test_cases()`: Load from `parser_test_cases.json`
- `run_single_test()`: Execute one test case
- `compare_outputs()`: Compare actual vs expected
- `calculate_field_metrics()`: Compute P/R/F1 per field
- `evaluate_all_test_cases()`: Run full evaluation suite
- `generate_markdown_report()`: Create detailed MD report

#### Metrics Calculated
- **Per Test Case**: Pass/Fail, error details
- **Per Field** (confluence_links, github_prs, jira_issue_keys):
  - Precision = TP / (TP + FP)
  - Recall = TP / (TP + FN)
  - F1 Score = 2 × (P × R) / (P + R)
- **Overall**: Accuracy, total execution time

#### Output Format
Markdown reports saved to: `outputs/parser_evaluation_YYYYMMDD_HHMMSS.md`

**Report Sections**:
1. Executive Summary (pass/fail counts, accuracy)
2. Overall Metrics Table (P/R/F1 by field)
3. Detailed Metrics (expanded per field)
4. Test Case Results (passed/failed with error details)
5. Appendix (all test case details)

---

### 3. Supporting Files Created

#### `README_PARSER_EVALUATION.md`
- Comprehensive usage guide
- Configuration instructions
- Expected results and debugging tips
- Integration guide

#### `validate_setup.py`
- Pre-flight validation script
- Checks file structure
- Validates test data JSON
- Verifies Python imports
- Provides next steps

#### `REFACTORING_SUMMARY.md` (this file)
- Documents all changes
- Provides context for future developers

---

## 📊 Test Dataset

**File**: `datasets/parser_test_cases.json`  
**Test Cases**: 20 diverse scenarios

**Coverage**:
- ✅ Full inputs with all reference types
- ✅ Various Confluence URL formats
  - `/display/SPACE/Page`
  - `/wiki/spaces/SPACE/pages/12345/Page`
  - `atlassian.net` domain
- ✅ GitHub PR formats
  - Full URL: `https://github.com/owner/repo/pull/123`
  - Short form: `owner/repo#123`
- ✅ Multiple JIRA keys (different projects)
- ✅ Edge cases:
  - Empty input
  - No references (plain text)
  - Duplicates (should deduplicate)
  - Same reference in multiple formats
  - Noise filtering (ignore non-relevant URLs)
  - JIRA keys in URLs (should ignore)
  - Trailing punctuation
  - Multiline input
  - Real-world complex scenarios

---

## 🚀 Usage

### Quick Validation
```bash
cd qm_app/services/shared/spikes/qa_plan_spike
python validate_setup.py
```

### Run Parser (Manual Test)
```bash
python qa_agent_parser.py
```

### Run Full Evaluation
```bash
python qa_agent_parser_evaluation.py
```

### View Results
```bash
ls -lt outputs/parser_evaluation_*.md | head -1
cat outputs/parser_evaluation_YYYYMMDD_HHMMSS.md
```

---

## 🎯 Success Criteria

### Target Metrics
- **Accuracy**: ≥ 95% (19/20 or 20/20 passed)
- **Precision**: ≥ 0.95 per field
- **Recall**: ≥ 0.95 per field
- **F1 Score**: ≥ 0.95 per field

### What Success Looks Like
```
================================================================================
EVALUATION COMPLETE
================================================================================
Accuracy: 95.0% (19/20 passed)
Execution Time: 45.23s
================================================================================

Overall Metrics by Field
┌─────────────────┬───────────┬────────┬──────────┐
│ Field           │ Precision │ Recall │ F1 Score │
├─────────────────┼───────────┼────────┼──────────┤
│ confluence_links│   0.980   │ 0.980  │  0.980   │
│ github_prs      │   1.000   │ 0.975  │  0.987   │
│ jira_issue_keys │   0.990   │ 0.990  │  0.990   │
└─────────────────┴───────────┴────────┴──────────┘
```

---

## 🔍 Common Issues & Solutions

### Issue 1: Low Precision (Many False Positives)
**Cause**: LLM extracting too many items (noise)  
**Solution**: Refine `QA_ORCHESTRATOR_INSTRUCTION` to be more strict about patterns

### Issue 2: Low Recall (Many False Negatives)
**Cause**: LLM missing valid references  
**Solution**: Add more examples to instructions, show edge cases

### Issue 3: GitHub PR Normalization
**Cause**: Not converting full URLs to short form  
**Solution**: Emphasize normalization in instructions with examples

### Issue 4: Duplicate Extraction
**Cause**: Same reference extracted multiple times  
**Solution**: Add explicit deduplication rule to instructions

### Issue 5: JIRA Keys in URLs
**Cause**: Extracting JIRA keys from URL paths  
**Solution**: Add rule to ignore keys inside URLs

---

## 🔄 Integration Path

Once evaluation shows high accuracy (≥95%), integrate back into full workflow:

```python
# In qa_agent_qa_plan.py

from qa_agent_parser import parse_qa_plan_input

async def create_qa_orchestrator_agent(...):
    """
    Orchestrator agent with validated parser.
    """
    
    @function_tool
    async def parse_and_gather(user_input: str) -> GatheredContext:
        # Step 1: Parse input (validated component)
        parsed_refs = await parse_qa_plan_input(user_input)
        
        # Step 2: RAG search
        rag_results = await search_rag(parsed_refs)
        
        # Step 3: Parallel data gathering
        context = await gather_data_parallel(
            confluence_links=parsed_refs.confluence_links,
            github_prs=parsed_refs.github_prs,
            jira_keys=parsed_refs.jira_issue_keys,
            rag_results=rag_results,
        )
        
        return context
    
    return Agent(
        name="QAOrchestrator",
        tools=[parse_and_gather],
        # ...
    )
```

---

## 📈 Benefits of Refactoring

1. **Separation of Concerns**: Parser logic isolated and testable
2. **Comprehensive Testing**: 20 test cases with detailed metrics
3. **Rapid Iteration**: Quick feedback loop for instruction refinement
4. **Transparency**: Detailed Markdown reports for analysis
5. **Reusability**: Standalone parser can be used in other contexts
6. **Maintainability**: Focused modules easier to understand and modify
7. **Quality Assurance**: Quantitative metrics (P/R/F1) for parser accuracy

---

## 📂 File Structure (After Refactoring)

```
qa_plan_spike/
├── qa_agent_parser.py                    # Refactored (155 lines)
├── qa_agent_parser_evaluation.py         # NEW (487 lines)
├── qa_agent_qa_plan.py                   # Original full workflow (unchanged)
├── README_PARSER_EVALUATION.md           # NEW - Usage guide
├── REFACTORING_SUMMARY.md                # NEW - This file
├── validate_setup.py                     # NEW - Pre-flight check
├── datasets/
│   └── parser_test_cases.json            # 20 test cases
├── outputs/                               # NEW - Evaluation reports
│   └── parser_evaluation_*.md            # Generated reports
└── docs/
    └── qa_plan_generator_design.md       # Original design doc
```

---

## 🏁 Next Steps

### Immediate
1. ✅ Run validation: `python validate_setup.py`
2. ✅ Run evaluation: `python qa_agent_parser_evaluation.py`
3. ✅ Review report in `outputs/`

### If Metrics Are Low
1. Analyze failed test cases in report
2. Identify patterns (e.g., all GitHub PR tests failing)
3. Update `QA_ORCHESTRATOR_INSTRUCTION` with better examples
4. Re-run evaluation
5. Iterate until ≥95% accuracy

### After High Accuracy
1. Integrate validated parser into `qa_agent_qa_plan.py`
2. Update full workflow to use standalone parser
3. Add parser evaluation to CI/CD pipeline
4. Document parser performance in production

---

## 🔧 Configuration

### Change Model
```python
# In qa_agent_parser_evaluation.py
MODEL_NAME = "azure/5.1"  # Default Azure OpenAI
# or
MODEL_NAME = "openrouter/sonnet-4.5"  # OpenRouter
```

### Add Test Cases
Edit `datasets/parser_test_cases.json`:
```json
{
  "test_cases": [
    {
      "id": "new_edge_case",
      "description": "Test XYZ scenario",
      "input": "Input with references...",
      "expected": {
        "confluence_links": [],
        "github_prs": ["owner/repo#123"],
        "jira_issue_keys": ["PROJ-456"]
      }
    }
  ]
}
```

---

## 📚 References

- **Original Design Doc**: `docs/qa_plan_generator_design.md`
- **Test Dataset**: `datasets/parser_test_cases.json`
- **Usage Guide**: `README_PARSER_EVALUATION.md`
- **OpenAI Agents SDK**: https://github.com/openai/openai-agents-python

---

## ✅ Checklist for Future Developers

- [ ] Run validation script before making changes
- [ ] Add test cases for new edge cases discovered
- [ ] Run evaluation after modifying parser instructions
- [ ] Ensure ≥95% accuracy before merging
- [ ] Update README if adding new features
- [ ] Document any new metrics or evaluation methods
- [ ] Keep parser focused (no feature creep)
- [ ] Maintain separation from full QA plan workflow

---

**Summary**: Successfully refactored `qa_agent_parser.py` from 325 lines of complex multi-agent workflow to 155 lines of focused parser, and created a comprehensive 487-line evaluation framework with detailed metrics and Markdown reporting. The parser can now be independently tested, iterated, and validated before integration into the full workflow.
