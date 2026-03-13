# QA Agent Parser - Quick Start Guide

## 🚀 Run Evaluation in 3 Steps

### Step 1: Validate Setup
```bash
cd qm_app/services/shared/spikes/qa_plan_spike
python validate_setup.py
```

**Expected output**: All checks pass ✅

---

### Step 2: Run Evaluation
```bash
# Activate virtual environment first
source .venv/bin/activate  # or your venv activation command

# Run full evaluation (20 test cases)
python qa_agent_parser_evaluation.py
```

**What it does**:
- Loads 20 test cases from `datasets/parser_test_cases.json`
- Runs LLM parser on each test case
- Calculates Precision, Recall, F1 for each field
- Generates detailed Markdown report
- Saves to `outputs/parser_evaluation_YYYYMMDD_HHMMSS.md`

**Expected runtime**: ~1-2 minutes (depends on LLM API speed)

---

### Step 3: Review Results
```bash
# Find latest report
ls -lt outputs/parser_evaluation_*.md | head -1

# View report
cat outputs/parser_evaluation_YYYYMMDD_HHMMSS.md

# Or open in your editor
code outputs/parser_evaluation_YYYYMMDD_HHMMSS.md
```

**What to look for**:
- **Accuracy**: Should be ≥ 95% (19/20 or 20/20 passed)
- **Per-field metrics**: Precision, Recall, F1 ≥ 0.95
- **Failed tests**: Review error details for patterns

---

## 📊 Understanding the Report

### Executive Summary
```markdown
## Executive Summary

- **Total Test Cases**: 20
- **Passed**: 19 ✅
- **Failed**: 1 ❌
- **Accuracy**: 95.0%
```

### Overall Metrics Table
```markdown
| Field            | Precision | Recall | F1 Score | TP | FP | FN |
|------------------|-----------|--------|----------|----|----|-----|
| **confluence_links** | 0.980 | 0.980 | 0.980 | 49 | 1 | 1 |
| **github_prs**       | 1.000 | 0.975 | 0.987 | 39 | 0 | 1 |
| **jira_issue_keys**  | 0.990 | 0.990 | 0.990 | 99 | 1 | 1 |
```

**Metrics Explained**:
- **Precision**: Of all items predicted, how many were correct?
- **Recall**: Of all expected items, how many were found?
- **F1 Score**: Harmonic mean of precision and recall
- **TP** (True Positives): Correctly predicted items
- **FP** (False Positives): Incorrectly predicted items (extra)
- **FN** (False Negatives): Missed items (should have been predicted)

### Failed Tests Section
```markdown
### ❌ Failed Tests (1)

#### duplicate_references: Same reference appears multiple times

**confluence_links**:
- Expected: `['https://confluence.example.com/display/PROJ/Feature']`
- Actual: `['https://confluence.example.com/display/PROJ/Feature', 
            'https://confluence.example.com/display/PROJ/Feature']`
- Extra: `['https://confluence.example.com/display/PROJ/Feature']`
```

---

## 🔧 If Results Are Not Good (< 95%)

### 1. Identify Failure Patterns
Look at failed tests in the report:
- Are all failures in one field? (e.g., all GitHub PR tests failing)
- Is it a deduplication issue?
- Is it a normalization issue? (URLs not normalized correctly)
- Is it a noise issue? (extracting too many items)

### 2. Update Parser Instructions
Edit `qa_agent_parser.py`, find `QA_ORCHESTRATOR_INSTRUCTION` and refine:

```python
QA_ORCHESTRATOR_INSTRUCTION = """
...
# Add more specific examples or rules based on failure patterns
...
"""
```

### 3. Re-run Evaluation
```bash
python qa_agent_parser_evaluation.py
```

### 4. Compare Reports
```bash
# List all reports
ls -lt outputs/parser_evaluation_*.md

# Compare metrics between runs
```

---

## 🎯 Common Issues & Fixes

### Issue: Low Precision (Too Many False Positives)
**Symptom**: Extra items in actual output  
**Fix**: Add stricter pattern matching rules to instructions

### Issue: Low Recall (Too Many False Negatives)
**Symptom**: Missing items in actual output  
**Fix**: Add more examples showing edge cases

### Issue: Deduplication Failures
**Symptom**: Same item appears multiple times in actual output  
**Fix**: Emphasize deduplication rule in instructions

### Issue: GitHub PR Normalization
**Symptom**: Full URLs not converted to short form  
**Fix**: Add explicit normalization examples to instructions

---

## 🧪 Testing Individual Cases

If you want to test a specific input manually:

```python
import asyncio
from qa_agent_parser import parse_qa_plan_input

async def test():
    result = await parse_qa_plan_input(
        "Create QA plan for BCIN-7044 based on "
        "https://confluence.example.com/display/PROJ/Design "
        "and PR: microstrategy/web-dossier#123"
    )
    
    print("Confluence Links:", result.confluence_links)
    print("GitHub PRs:", result.github_prs)
    print("JIRA Keys:", result.jira_issue_keys)

asyncio.run(test())
```

---

## 📈 Success Checklist

- [ ] Validation passed (all files present, JSON valid)
- [ ] Evaluation ran successfully (no errors)
- [ ] Report generated in `outputs/`
- [ ] Accuracy ≥ 95%
- [ ] All field metrics (P/R/F1) ≥ 0.95
- [ ] Reviewed failed tests (if any)
- [ ] Understand failure patterns
- [ ] Ready to integrate or iterate

---

## 💡 Tips

1. **Run validation first**: Catch setup issues early
2. **Review all failed tests**: Look for patterns, not individual failures
3. **Iterate quickly**: Small instruction changes can have big impact
4. **Compare runs**: Keep reports to track improvement
5. **Check execution time**: If too slow, consider changing model
6. **Save working instructions**: Once you hit 95%+, document what worked

---

## 🔗 Related Documentation

- **README_PARSER_EVALUATION.md**: Comprehensive guide
- **REFACTORING_SUMMARY.md**: What changed and why
- **qa_agent_parser.py**: Parser implementation
- **qa_agent_parser_evaluation.py**: Evaluation framework
- **datasets/parser_test_cases.json**: Test data

---

## ❓ Need Help?

1. Check the README: `README_PARSER_EVALUATION.md`
2. Review the test data: `datasets/parser_test_cases.json`
3. Look at parser instructions: `qa_agent_parser.py` line ~40
4. Check evaluation logic: `qa_agent_parser_evaluation.py`

---

**Last Updated**: 2026-02-10  
**Version**: 1.0.0  
**Status**: Ready for evaluation ✅
