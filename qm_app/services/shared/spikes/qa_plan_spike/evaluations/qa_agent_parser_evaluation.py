"""
QA Agent Parser Evaluation - Comprehensive Testing and Metrics

This module evaluates the LLM parser's accuracy against a test dataset.
Generates detailed metrics including precision, recall, F1, and per-test-case analysis.

Outputs results in Markdown format to the outputs/ directory.
"""
import sys
import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

from pydantic import BaseModel, Field


# add to system root
project_root = Path(__file__).parents[5]
sys.path.insert(0, str(project_root))

# Import the parser
from qm_app.services.shared.spikes.qa_plan_spike.qa_agent_parser import parse_qa_plan_input, QAPlanInput


# =============================================================================
# Evaluation Models
# =============================================================================


class TestCase(BaseModel):
    """Single test case from the dataset."""

    id: str
    description: str
    input: str
    expected: Dict[str, List[str]]


class TestResult(BaseModel):
    """Result of running a single test case."""

    test_id: str
    description: str
    passed: bool
    actual: QAPlanInput
    expected: Dict[str, List[str]]
    errors: Dict[str, Dict[str, Any]] = Field(default_factory=dict)


class FieldMetrics(BaseModel):
    """Metrics for a single field (confluence_links, github_prs, jira_issue_keys)."""

    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0
    true_positives: int = 0
    false_positives: int = 0
    false_negatives: int = 0
    total_expected: int = 0
    total_predicted: int = 0


class EvaluationReport(BaseModel):
    """Complete evaluation report."""

    timestamp: str
    model_name: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    accuracy: float
    test_results: List[TestResult]
    metrics_by_field: Dict[str, FieldMetrics]
    execution_time_seconds: float


# =============================================================================
# Test Data Loading
# =============================================================================


def load_test_cases(json_path: str) -> List[TestCase]:
    """
    Load test cases from JSON file.

    Args:
        json_path: Path to parser_test_cases.json

    Returns:
        List of TestCase objects
    """
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    test_cases = []
    for case in data.get("test_cases", []):
        test_cases.append(
            TestCase(
                id=case["id"],
                description=case["description"],
                input=case["input"],
                expected=case["expected"],
            )
        )

    return test_cases


# =============================================================================
# Single Test Execution
# =============================================================================


async def run_single_test(
    test_case: TestCase, model_name: str
) -> TestResult:
    """
    Run parser on a single test case and compare results.

    Args:
        test_case: Test case to run
        model_name: LLM model name

    Returns:
        TestResult with comparison details
    """
    try:
        # Run parser
        actual = await parse_qa_plan_input(
            user_input=test_case.input,
            model_name=model_name,
        )

        # Compare results
        errors = compare_outputs(actual, test_case.expected)
        passed = len(errors) == 0

        return TestResult(
            test_id=test_case.id,
            description=test_case.description,
            passed=passed,
            actual=actual,
            expected=test_case.expected,
            errors=errors,
        )

    except Exception as e:
        # Test failed with exception
        return TestResult(
            test_id=test_case.id,
            description=test_case.description,
            passed=False,
            actual=QAPlanInput(raw_input=test_case.input),
            expected=test_case.expected,
            errors={"exception": {"error": str(e)}},
        )


# =============================================================================
# Output Comparison
# =============================================================================


def compare_outputs(
    actual: QAPlanInput, expected: Dict[str, List[str]]
) -> Dict[str, Dict[str, Any]]:
    """
    Compare actual parser output with expected output.

    Args:
        actual: Actual QAPlanInput from parser
        expected: Expected output dict

    Returns:
        Dict of errors by field. Empty dict if all match.
    """
    errors = {}

    # Compare each field
    for field in ["confluence_links", "github_prs", "jira_issue_keys"]:
        actual_set = set(sorted(getattr(actual, field)))
        expected_set = set(sorted(expected.get(field, [])))

        if actual_set != expected_set:
            missing = list(expected_set - actual_set)
            extra = list(actual_set - expected_set)

            errors[field] = {
                "expected": sorted(expected.get(field, [])),
                "actual": sorted(getattr(actual, field)),
                "missing": sorted(missing),
                "extra": sorted(extra),
            }

    return errors


# =============================================================================
# Metrics Calculation
# =============================================================================


def calculate_field_metrics(
    test_results: List[TestResult], field: str
) -> FieldMetrics:
    """
    Calculate precision, recall, F1 for a specific field across all test cases.

    Args:
        test_results: List of all test results
        field: Field name (confluence_links, github_prs, jira_issue_keys)

    Returns:
        FieldMetrics with precision, recall, F1
    """
    true_positives = 0
    false_positives = 0
    false_negatives = 0
    total_expected = 0
    total_predicted = 0

    for result in test_results:
        expected_items = set(result.expected.get(field, []))
        actual_items = set(getattr(result.actual, field))

        total_expected += len(expected_items)
        total_predicted += len(actual_items)

        # Calculate TP, FP, FN
        true_positives += len(expected_items & actual_items)
        false_positives += len(actual_items - expected_items)
        false_negatives += len(expected_items - actual_items)

    # Calculate metrics
    precision = (
        true_positives / (true_positives + false_positives)
        if (true_positives + false_positives) > 0
        else 0.0
    )
    recall = (
        true_positives / (true_positives + false_negatives)
        if (true_positives + false_negatives) > 0
        else 0.0
    )
    f1 = (
        2 * (precision * recall) / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )

    return FieldMetrics(
        precision=precision,
        recall=recall,
        f1=f1,
        true_positives=true_positives,
        false_positives=false_positives,
        false_negatives=false_negatives,
        total_expected=total_expected,
        total_predicted=total_predicted,
    )


# =============================================================================
# Evaluation Runner
# =============================================================================


async def evaluate_all_test_cases(
    test_cases: List[TestCase],
    model_name: str = "azure/5.1",
) -> EvaluationReport:
    """
    Run all test cases and generate comprehensive evaluation report.

    Args:
        test_cases: List of test cases
        model_name: LLM model name

    Returns:
        EvaluationReport with all metrics
    """
    start_time = datetime.now()

    print("=" * 80)
    print("QA AGENT PARSER EVALUATION")
    print("=" * 80)
    print(f"Model: {model_name}")
    print(f"Total Test Cases: {len(test_cases)}\n")

    # Run all tests
    test_results = []
    for i, test_case in enumerate(test_cases, 1):
        print(f"Running test {i}/{len(test_cases)}: {test_case.id}")
        result = await run_single_test(test_case, model_name)
        test_results.append(result)
        status = "✅ PASS" if result.passed else "❌ FAIL"
        print(f"  {status}")

    # Calculate metrics
    passed_tests = sum(1 for r in test_results if r.passed)
    failed_tests = len(test_results) - passed_tests
    accuracy = passed_tests / len(test_results) if test_results else 0.0

    # Calculate per-field metrics
    metrics_by_field = {
        "confluence_links": calculate_field_metrics(test_results, "confluence_links"),
        "github_prs": calculate_field_metrics(test_results, "github_prs"),
        "jira_issue_keys": calculate_field_metrics(test_results, "jira_issue_keys"),
    }

    end_time = datetime.now()
    execution_time = (end_time - start_time).total_seconds()

    report = EvaluationReport(
        timestamp=start_time.isoformat(),
        model_name=model_name,
        total_tests=len(test_results),
        passed_tests=passed_tests,
        failed_tests=failed_tests,
        accuracy=accuracy,
        test_results=test_results,
        metrics_by_field=metrics_by_field,
        execution_time_seconds=execution_time,
    )

    print("\n" + "=" * 80)
    print("EVALUATION COMPLETE")
    print("=" * 80)
    print(f"Accuracy: {accuracy * 100:.1f}% ({passed_tests}/{len(test_results)} passed)")
    print(f"Execution Time: {execution_time:.2f}s")
    print("=" * 80 + "\n")

    return report


# =============================================================================
# Markdown Report Generation
# =============================================================================


def generate_markdown_report(report: EvaluationReport, output_path: str):
    """
    Generate detailed Markdown evaluation report.

    Args:
        report: EvaluationReport object
        output_path: Path to save Markdown file
    """
    lines = []

    # Header
    lines.append("# QA Agent Parser - Evaluation Report")
    lines.append("")
    lines.append(f"**Generated**: {report.timestamp}")
    lines.append(f"**Model**: `{report.model_name}`")
    lines.append(f"**Execution Time**: {report.execution_time_seconds:.2f}s")
    lines.append("")

    # Summary
    lines.append("## Executive Summary")
    lines.append("")
    lines.append(f"- **Total Test Cases**: {report.total_tests}")
    lines.append(f"- **Passed**: {report.passed_tests} ✅")
    lines.append(f"- **Failed**: {report.failed_tests} ❌")
    lines.append(f"- **Accuracy**: {report.accuracy * 100:.1f}%")
    lines.append("")

    # Overall Metrics Table
    lines.append("## Overall Metrics by Field")
    lines.append("")
    lines.append("| Field | Precision | Recall | F1 Score | TP | FP | FN |")
    lines.append("|-------|-----------|--------|----------|----|----|-----|")

    for field_name, metrics in report.metrics_by_field.items():
        lines.append(
            f"| **{field_name}** | "
            f"{metrics.precision:.3f} | "
            f"{metrics.recall:.3f} | "
            f"{metrics.f1:.3f} | "
            f"{metrics.true_positives} | "
            f"{metrics.false_positives} | "
            f"{metrics.false_negatives} |"
        )

    lines.append("")

    # Detailed Field Metrics
    lines.append("## Detailed Metrics")
    lines.append("")

    for field_name, metrics in report.metrics_by_field.items():
        lines.append(f"### {field_name}")
        lines.append("")
        lines.append(f"- **Precision**: {metrics.precision:.3f} ({metrics.true_positives} correct out of {metrics.total_predicted} predicted)")
        lines.append(f"- **Recall**: {metrics.recall:.3f} ({metrics.true_positives} found out of {metrics.total_expected} expected)")
        lines.append(f"- **F1 Score**: {metrics.f1:.3f}")
        lines.append("")

    # Test Results
    lines.append("## Test Case Results")
    lines.append("")

    # Passed tests
    passed_results = [r for r in report.test_results if r.passed]
    if passed_results:
        lines.append(f"### ✅ Passed Tests ({len(passed_results)})")
        lines.append("")
        for result in passed_results:
            lines.append(f"- **{result.test_id}**: {result.description}")
        lines.append("")

    # Failed tests
    failed_results = [r for r in report.test_results if not r.passed]
    if failed_results:
        lines.append(f"### ❌ Failed Tests ({len(failed_results)})")
        lines.append("")
        for result in failed_results:
            lines.append(f"#### {result.test_id}: {result.description}")
            lines.append("")

            if "exception" in result.errors:
                lines.append(f"**Error**: {result.errors['exception']['error']}")
                lines.append("")
            else:
                for field, error_detail in result.errors.items():
                    lines.append(f"**{field}**:")
                    lines.append(f"- Expected: `{error_detail['expected']}`")
                    lines.append(f"- Actual: `{error_detail['actual']}`")
                    if error_detail["missing"]:
                        lines.append(f"- Missing: `{error_detail['missing']}`")
                    if error_detail["extra"]:
                        lines.append(f"- Extra: `{error_detail['extra']}`")
                    lines.append("")

    # Appendix: All Test Cases
    lines.append("## Appendix: All Test Case Details")
    lines.append("")

    for i, result in enumerate(report.test_results, 1):
        status = "✅ PASS" if result.passed else "❌ FAIL"
        lines.append(f"### {i}. {result.test_id} {status}")
        lines.append("")
        lines.append(f"**Description**: {result.description}")
        lines.append("")
        lines.append("**Expected**:")
        lines.append(f"- Confluence Links: `{result.expected.get('confluence_links', [])}`")
        lines.append(f"- GitHub PRs: `{result.expected.get('github_prs', [])}`")
        lines.append(f"- JIRA Keys: `{result.expected.get('jira_issue_keys', [])}`")
        lines.append("")
        lines.append("**Actual**:")
        lines.append(f"- Confluence Links: `{result.actual.confluence_links}`")
        lines.append(f"- GitHub PRs: `{result.actual.github_prs}`")
        lines.append(f"- JIRA Keys: `{result.actual.jira_issue_keys}`")
        lines.append("")

    # Write to file
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"📄 Markdown report saved to: {output_path}")


# =============================================================================
# CLI Entry Point
# =============================================================================


if __name__ == "__main__":
    import sys
    import django

    # ========================================================================
    # Django Setup
    # ========================================================================
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
    django.setup()

    # ========================================================================
    # Configuration
    # ========================================================================
    SCRIPT_DIR = Path(__file__).parent
    TEST_CASES_PATH = SCRIPT_DIR / "datasets" / "parser_test_cases.json"
    OUTPUT_DIR = SCRIPT_DIR / "outputs"
    MODEL_NAME = "azure/5.1"

    # ========================================================================
    # Main Execution
    # ========================================================================
    async def main():
        """Run full evaluation and generate report."""
        try:
            # Load test cases
            print(f"📂 Loading test cases from: {TEST_CASES_PATH}")
            test_cases = load_test_cases(str(TEST_CASES_PATH))
            print(f"✅ Loaded {len(test_cases)} test cases\n")

            # Run evaluation
            report = await evaluate_all_test_cases(
                test_cases=test_cases,
                model_name=MODEL_NAME,
            )

            # Generate Markdown report
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = OUTPUT_DIR / f"parser_evaluation_{timestamp}.md"
            generate_markdown_report(report, str(output_path))

            # Print summary
            print("\n" + "=" * 80)
            print("✅ EVALUATION COMPLETE")
            print("=" * 80)
            print(f"📊 Accuracy: {report.accuracy * 100:.1f}%")
            print(f"📄 Report: {output_path}")
            print("=" * 80 + "\n")

        except KeyboardInterrupt:
            print("\n\n❌ Evaluation interrupted by user.")
            sys.exit(1)
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

    # Run with asyncio
    asyncio.run(main())
