# QA Agent Parser - Evaluation Suite

## Overview

This evaluation suite tests the LLM's ability to parse natural language input and extract structured references (Confluence URLs, GitHub PRs, JIRA issue keys).

## Files

### 1. `qa_agent_parser.py` (Refactored)
**Purpose**: Core parser module - simplified to focus ONLY on URL/reference extraction.

**Key Components**:
- `QAPlanInput`: Pydantic model for parsed output
- `QA_ORCHESTRATOR_INSTRUCTION`: Detailed parsing instructions for the LLM
- `create_qa_orchestrator_agent_parser()`: Creates the parser agent
- `parse_qa_plan_input()`: Main async function to parse input

**Usage**:
```bash
# Run standalone with sample inputs
python qa_agent_parser.py
```

### 2. `qa_agent_parser_evaluation.py` (New)
**Purpose**: Comprehensive evaluation framework with metrics and reporting.

**Key Components**:
- `TestCase`, `TestResult`: Models for test data and results
- `FieldMetrics`: Precision, Recall, F1 metrics per field
- `EvaluationReport`: Complete evaluation summary
- `load_test_cases()`: Loads test data from JSON
- `run_single_test()`: Executes one test case
- `compare_outputs()`: Compares actual vs expected output
- `calculate_field_metrics()`: Calculates P/R/F1 per field
- `evaluate_all_test_cases()`: Runs full evaluation suite
- `generate_markdown_report()`: Creates detailed MD report

**Usage**:
```bash
# Run full evaluation (19 test cases)
python qa_agent_parser_evaluation.py
```

### 3. `datasets/parser_test_cases.json`
**Purpose**: Test dataset with 19 diverse test cases.

**Test Coverage**:
- Full inputs with all reference types (Confluence + GitHub + JIRA)
- Various Confluence URL formats (`/display/`, `/wiki/spaces/`, `atlassian.net`)
- GitHub PR formats (full URL, short form `owner/repo#123`)
- Multiple JIRA keys with different project prefixes
- Edge cases: empty input, no references, duplicates, noise filtering
- Real-world complex inputs
- Multiline inputs
- URLs with trailing punctuation

## Evaluation Metrics

### Per Test Case
- **Pass/Fail**: Binary result (exact match required)
- **Error Details**: Missing items, extra items per field

### Per Field (confluence_links, github_prs, jira_issue_keys)
- **Precision** = TP / (TP + FP)
  - How many predicted items are correct
- **Recall** = TP / (TP + FN)
  - How many expected items were found
- **F1 Score** = 2 * (Precision × Recall) / (Precision + Recall)
  - Harmonic mean of precision and recall

### Overall
- **Accuracy** = Passed Tests / Total Tests
- **Execution Time**: Total time to run all tests

## Output

Evaluation results are saved to `outputs/parser_evaluation_YYYYMMDD_HHMMSS.md`

### Report Structure
1. **Executive Summary**: Pass/fail counts, overall accuracy
2. **Overall Metrics Table**: P/R/F1 for each field
3. **Detailed Metrics**: Expanded metrics per field
4. **Test Case Results**: 
   - ✅ List of passed tests
   - ❌ List of failed tests with error details
5. **Appendix**: Complete details for all test cases

## Running the Evaluation

### Prerequisites
1. Django environment configured
2. LLM service (Azure OpenAI) configured in settings
3. Virtual environment activated

### Step 1: Verify Test Cases
```bash
# Check test cases file
cat datasets/parser_test_cases.json | jq '.test_cases | length'
# Should output: 19
```

### Step 2: Run Quick Parser Test (Optional)
```bash
# Test parser with sample inputs
python qa_agent_parser.py
```

### Step 3: Run Full Evaluation
```bash
# Run all 19 test cases and generate report
python qa_agent_parser_evaluation.py
```

### Step 4: Review Results
```bash
# Check latest evaluation report
ls -lt outputs/parser_evaluation_*.md | head -1

# View report
cat outputs/parser_evaluation_YYYYMMDD_HHMMSS.md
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
Edit `datasets/parser_test_cases.json`:
```json
{
  "test_cases": [
    {
      "id": "new_test_case",
      "description": "Description of what this tests",
      "input": "Your input text with references",
      "expected": {
        "confluence_links": ["url1", "url2"],
        "github_prs": ["owner/repo#123"],
        "jira_issue_keys": ["PROJ-123"]
      }
    }
  ]
}
```

## Expected Results

### Target Metrics (Goal)
- **Accuracy**: ≥ 95% (18/19 or better)
- **Precision**: ≥ 0.95 per field
- **Recall**: ≥ 0.95 per field
- **F1 Score**: ≥ 0.95 per field

### Common Failure Modes
1. **Deduplication Issues**: Same reference extracted multiple times
2. **Normalization Errors**: GitHub PRs not normalized to short form
3. **Noise Filtering**: Extracting non-relevant URLs
4. **JIRA in URLs**: Extracting JIRA keys from URL paths (should ignore)
5. **Trailing Punctuation**: Not removing commas/periods from URLs

## Debugging

### If Parser Fails
1. Check the error in the evaluation report
2. Run the specific input manually:
```python
from qa_agent_parser import parse_qa_plan_input
import asyncio

async def test():
    result = await parse_qa_plan_input("Your test input here")
    print(result)

asyncio.run(test())
```

### If Metrics Are Low
1. Review failed test cases in the report
2. Check for patterns (e.g., all GitHub PR tests failing)
3. Update `QA_ORCHESTRATOR_INSTRUCTION` with better examples
4. Re-run evaluation

## Changes from Original File

### Removed
- ❌ RAG search integration
- ❌ MCP tools (Confluence, GitHub, JIRA data gathering)
- ❌ QA Plan Writer agent
- ❌ QA Plan Evaluator agent
- ❌ Handoff-based multi-agent workflow
- ❌ Data gathering context models
- ❌ Plan generation logic

### Kept
- ✅ `QAPlanInput` model
- ✅ Parser agent creation
- ✅ LLM parsing instructions (enhanced)

### Added
- ✅ Standalone `parse_qa_plan_input()` function
- ✅ Simple CLI entry point for manual testing
- ✅ Comprehensive evaluation framework (`qa_agent_parser_evaluation.py`)
- ✅ Metrics calculation (Precision, Recall, F1)
- ✅ Markdown report generation
- ✅ Detailed error analysis

## File Sizes
- `qa_agent_parser.py`: ~155 lines (was 325 lines)
- `qa_agent_parser_evaluation.py`: ~487 lines (new)
- Net: Separation of concerns, focused modules

## Next Steps

1. **Run Baseline Evaluation**: Get initial metrics
2. **Analyze Failures**: Review which test cases fail and why
3. **Iterate on Instructions**: Refine `QA_ORCHESTRATOR_INSTRUCTION`
4. **Re-evaluate**: Run again to measure improvement
5. **Add More Test Cases**: Expand coverage as needed
6. **Optimize Model**: Try different models if needed

## Integration

Once parser evaluation shows high accuracy (≥95%), integrate back into the full QA plan workflow:
```python
from qa_agent_parser import parse_qa_plan_input

# In qa_agent_qa_plan.py orchestrator
async def orchestrate(user_input: str):
    # Step 1: Parse input
    parsed_refs = await parse_qa_plan_input(user_input)
    
    # Step 2: Use parsed references for data gathering
    # ... rest of workflow
```
