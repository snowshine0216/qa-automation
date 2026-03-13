"""
QA Agent Retrieval Evaluation - RAG Search Quality Metrics

This module evaluates the RAG retrieval agent's ability to find relevant
historical RCA context for QA plan generation. It runs test cases against
the Weaviate knowledge base and calculates Precision, Recall, MRR, and
per-test-case pass/fail metrics.

Outputs results in Markdown format to the outputs/ directory.

Usage:
    python qm_app/services/shared/spikes/qa_plan_spike/evaluations/qa_agent_retrieval_evaluation.py
"""

import sys
import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Any, Optional
from pydantic import BaseModel, Field


# Add project root to path
project_root = Path(__file__).parents[5]
sys.path.insert(0, str(project_root))

# =============================================================================
# Langfuse Setup
# =============================================================================


def setup_tracing():
    """Initialize Langfuse tracing (optional)."""
    try:
        from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
        from langfuse import get_client

        OpenAIAgentsInstrumentor().instrument()
        langfuse = get_client()
        print("✅ Langfuse tracing enabled")
        return langfuse
    except (ImportError, AttributeError) as e:
        print(f"⚠️  Langfuse tracing not available: {e}")
        return None

# =============================================================================
# Evaluation Models
# =============================================================================


class ExpectedResults(BaseModel):
    """Expected results for a retrieval test case."""

    expected_issues: List[str] = Field(default_factory=list)
    expected_categories: List[str] = Field(default_factory=list)
    minimum_matches: int = Field(default=1)
    description: str = Field(default="")


class RetrievalTestCase(BaseModel):
    """Single retrieval test case from the dataset."""

    id: str
    description: str
    query: str
    feature_title: str = Field(default="", description="Expected feature title for validation")
    feature_id: str = Field(default="")
    confluence_url: str = Field(default="")
    expected_results: ExpectedResults


class RetrievalTestResult(BaseModel):
    """Result of running a single retrieval test case."""

    test_id: str
    description: str
    query: str
    feature_id: str
    passed: bool
    extracted_feature_title: str = Field(default="", description="Feature title extracted by LLM")
    rewritten_queries: List[str] = Field(default_factory=list)
    retrieved_issues: List[str] = Field(default_factory=list)
    retrieved_categories: List[str] = Field(default_factory=list)
    expected_issues: List[str] = Field(default_factory=list)
    matched_issues: List[str] = Field(default_factory=list)
    missing_issues: List[str] = Field(default_factory=list)
    extra_issues: List[str] = Field(default_factory=list)
    precision: float = 0.0
    recall: float = 0.0
    mrr: float = 0.0
    artifact_count: int = 0
    error: Optional[str] = None


class AggregateMetrics(BaseModel):
    """Aggregate metrics across all test cases."""

    avg_precision: float = 0.0
    avg_recall: float = 0.0
    avg_mrr: float = 0.0
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    accuracy: float = 0.0


class RetrievalEvaluationReport(BaseModel):
    """Complete retrieval evaluation report."""

    timestamp: str
    model_name: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    accuracy: float
    aggregate_metrics: AggregateMetrics
    test_results: List[RetrievalTestResult]
    execution_time_seconds: float


# =============================================================================
# Test Data Loading
# =============================================================================


def load_retrieval_test_cases(json_path: str) -> List[RetrievalTestCase]:
    """
    Load retrieval test cases from JSON file.

    Args:
        json_path: Path to retrieval_test_cases.json

    Returns:
        List of RetrievalTestCase objects
    """
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    test_cases = []
    for case in data.get("test_cases", []):
        expected = case.get("expected_results", {})
        test_cases.append(
            RetrievalTestCase(
                id=case["id"],
                description=case["description"],
                query=case["query"],
                feature_id=case.get("feature_id", ""),
                confluence_url=case.get("confluence_url", ""),
                expected_results=ExpectedResults(
                    expected_issues=expected.get("expected_issues", []),
                    expected_categories=expected.get("expected_categories", []),
                    minimum_matches=expected.get("minimum_matches", 1),
                    description=expected.get("description", ""),
                ),
            )
        )

    return test_cases


# =============================================================================
# Metrics Calculation
# =============================================================================


def calculate_precision(retrieved: List[str], expected: List[str]) -> float:
    """
    Calculate Precision: relevant retrieved / total retrieved.

    Args:
        retrieved: Retrieved issue keys
        expected: Expected (ground truth) issue keys

    Returns:
        Precision ratio (0.0 to 1.0)
    """
    if not retrieved:
        return 0.0

    expected_set = set(expected)
    relevant_count = sum(1 for r in retrieved if r in expected_set)
    return relevant_count / len(retrieved)


def calculate_recall(retrieved: List[str], expected: List[str]) -> float:
    """
    Calculate Recall: relevant retrieved / total expected.

    Args:
        retrieved: Retrieved issue keys
        expected: Expected (ground truth) issue keys

    Returns:
        Recall ratio (0.0 to 1.0)
    """
    if not expected:
        return 0.0

    retrieved_set = set(retrieved)
    relevant_count = sum(1 for e in expected if e in retrieved_set)
    return relevant_count / len(expected)


def calculate_mrr(retrieved: List[str], expected: List[str]) -> float:
    """
    Calculate Mean Reciprocal Rank.

    MRR = 1 / rank of first relevant item (1-indexed).

    Args:
        retrieved: Retrieved issue keys (in order)
        expected: Expected (ground truth) issue keys

    Returns:
        MRR value (0.0 to 1.0)
    """
    if not retrieved or not expected:
        return 0.0

    expected_set = set(expected)
    for i, issue in enumerate(retrieved):
        if issue in expected_set:
            return 1.0 / (i + 1)

    return 0.0


def collect_issues_from_artifacts(artifacts: List[Any]) -> List[str]:
    """
    Collect all unique issue keys from retrieval artifacts in order.

    Args:
        artifacts: List of RAGArtifact objects

    Returns:
        Ordered list of unique issue keys
    """
    seen: set = set()
    issues: list = []

    for artifact in artifacts:
        for issue in artifact.related_issues:
            if issue and issue not in seen:
                issues.append(issue)
                seen.add(issue)

    return issues


def collect_categories_from_artifacts(artifacts: List[Any]) -> List[str]:
    """
    Collect all unique categories from retrieval artifacts.

    Args:
        artifacts: List of RAGArtifact objects

    Returns:
        List of unique category strings
    """
    seen: set = set()
    categories: list = []

    for artifact in artifacts:
        for cat in artifact.category:
            if cat and cat not in seen:
                categories.append(cat)
                seen.add(cat)

    return categories


# =============================================================================
# Single Test Execution
# =============================================================================


async def run_single_retrieval_test(
    test_case: RetrievalTestCase,
    model_name: str,
) -> RetrievalTestResult:
    """
    Run retrieval on a single test case and evaluate results.

    Args:
        test_case: Test case to run
        model_name: LLM model name

    Returns:
        RetrievalTestResult with metrics and comparison details
    """
    from qm_app.services.shared.spikes.qa_plan_spike.qa_agent_retrieval import (
        retrieve_qa_context,
    )

    try:
        # Run retrieval
        result = await retrieve_qa_context(
            user_input=test_case.query,
            model_name=model_name,
        )

        if not result.success:
            return RetrievalTestResult(
                test_id=test_case.id,
                description=test_case.description,
                query=test_case.query,
                feature_id=test_case.feature_id,
                passed=False,
                expected_issues=test_case.expected_results.expected_issues,
                error=result.error_message or "Retrieval failed",
            )

        # Extract issues and categories from artifacts
        retrieved_issues = collect_issues_from_artifacts(result.artifacts)
        retrieved_categories = collect_categories_from_artifacts(result.artifacts)

        expected_issues = test_case.expected_results.expected_issues
        minimum_matches = test_case.expected_results.minimum_matches

        # Calculate metrics
        precision = calculate_precision(retrieved_issues, expected_issues)
        recall = calculate_recall(retrieved_issues, expected_issues)
        mrr = calculate_mrr(retrieved_issues, expected_issues)

        # Determine pass/fail based on minimum matches
        matched = set(expected_issues) & set(retrieved_issues)
        missing = list(set(expected_issues) - set(retrieved_issues))
        extra = list(set(retrieved_issues) - set(expected_issues))
        passed = len(matched) >= minimum_matches

        return RetrievalTestResult(
            test_id=test_case.id,
            description=test_case.description,
            query=test_case.query,
            feature_id=test_case.feature_id,
            passed=passed,
            extracted_feature_title=result.feature_title,
            rewritten_queries=result.rewritten_queries,
            retrieved_issues=retrieved_issues,
            retrieved_categories=retrieved_categories,
            expected_issues=expected_issues,
            matched_issues=sorted(matched),
            missing_issues=sorted(missing),
            extra_issues=sorted(extra),
            precision=precision,
            recall=recall,
            mrr=mrr,
            artifact_count=len(result.artifacts),
        )

    except Exception as e:
        return RetrievalTestResult(
            test_id=test_case.id,
            description=test_case.description,
            query=test_case.query,
            feature_id=test_case.feature_id,
            passed=False,
            expected_issues=test_case.expected_results.expected_issues,
            error=str(e),
        )


# =============================================================================
# Aggregate Metrics Calculation
# =============================================================================


def calculate_aggregate_metrics(
    test_results: List[RetrievalTestResult],
) -> AggregateMetrics:
    """
    Calculate aggregate metrics across all test results.

    Args:
        test_results: List of all test results

    Returns:
        AggregateMetrics with averages
    """
    total = len(test_results)
    if total == 0:
        return AggregateMetrics()

    passed = sum(1 for r in test_results if r.passed)
    failed = total - passed

    # Average metrics (exclude errored tests from averages)
    valid_results = [r for r in test_results if r.error is None]
    valid_count = len(valid_results) if valid_results else 1

    avg_precision = sum(r.precision for r in valid_results) / valid_count
    avg_recall = sum(r.recall for r in valid_results) / valid_count
    avg_mrr = sum(r.mrr for r in valid_results) / valid_count

    return AggregateMetrics(
        avg_precision=avg_precision,
        avg_recall=avg_recall,
        avg_mrr=avg_mrr,
        total_tests=total,
        passed_tests=passed,
        failed_tests=failed,
        accuracy=passed / total if total > 0 else 0.0,
    )


# =============================================================================
# Evaluation Runner
# =============================================================================


async def evaluate_all_retrieval_cases(
    test_cases: List[RetrievalTestCase],
    model_name: str = "azure/5.1",
) -> RetrievalEvaluationReport:
    """
    Run all retrieval test cases and generate comprehensive evaluation report.

    Args:
        test_cases: List of retrieval test cases
        model_name: LLM model name

    Returns:
        RetrievalEvaluationReport with all metrics
    """
    start_time = datetime.now()

    print("=" * 80)
    print("QA AGENT RETRIEVAL EVALUATION")
    print("=" * 80)
    print(f"Model: {model_name}")
    print(f"Total Test Cases: {len(test_cases)}\n")

    # Run all tests sequentially (to avoid rate limits)
    test_results: List[RetrievalTestResult] = []
    for i, test_case in enumerate(test_cases, 1):
        print(f"Running test {i}/{len(test_cases)}: {test_case.id} ({test_case.feature_id})")
        result = await run_single_retrieval_test(test_case, model_name)
        test_results.append(result)

        status = "PASS" if result.passed else "FAIL"
        if result.error:
            print(f"  {status} (Error: {result.error[:80]})")
        else:
            print(
                f"  {status} | P={result.precision:.2f} R={result.recall:.2f} "
                f"MRR={result.mrr:.2f} | "
                f"Matched: {result.matched_issues} | "
                f"Queries: {len(result.rewritten_queries)}"
            )

    # Calculate aggregate metrics
    aggregate = calculate_aggregate_metrics(test_results)

    end_time = datetime.now()
    execution_time = (end_time - start_time).total_seconds()

    report = RetrievalEvaluationReport(
        timestamp=start_time.isoformat(),
        model_name=model_name,
        total_tests=aggregate.total_tests,
        passed_tests=aggregate.passed_tests,
        failed_tests=aggregate.failed_tests,
        accuracy=aggregate.accuracy,
        aggregate_metrics=aggregate,
        test_results=test_results,
        execution_time_seconds=execution_time,
    )

    print("\n" + "=" * 80)
    print("EVALUATION COMPLETE")
    print("=" * 80)
    print(f"Accuracy: {aggregate.accuracy * 100:.1f}% ({aggregate.passed_tests}/{aggregate.total_tests} passed)")
    print(f"Avg Precision: {aggregate.avg_precision:.3f}")
    print(f"Avg Recall: {aggregate.avg_recall:.3f}")
    print(f"Avg MRR: {aggregate.avg_mrr:.3f}")
    print(f"Execution Time: {execution_time:.2f}s")
    print("=" * 80 + "\n")

    return report


# =============================================================================
# Markdown Report Generation
# =============================================================================


def generate_markdown_report(
    report: RetrievalEvaluationReport,
    output_path: str,
):
    """
    Generate detailed Markdown evaluation report.

    Args:
        report: RetrievalEvaluationReport object
        output_path: Path to save Markdown file
    """
    lines: list[str] = []
    agg = report.aggregate_metrics

    # Header
    lines.append("# QA Agent Retrieval - Evaluation Report")
    lines.append("")
    lines.append(f"**Generated**: {report.timestamp}")
    lines.append(f"**Model**: `{report.model_name}`")
    lines.append(f"**Execution Time**: {report.execution_time_seconds:.2f}s")
    lines.append("")

    # Executive Summary
    lines.append("## Executive Summary")
    lines.append("")
    lines.append(f"- **Total Test Cases**: {report.total_tests}")
    lines.append(f"- **Passed**: {report.passed_tests}")
    lines.append(f"- **Failed**: {report.failed_tests}")
    lines.append(f"- **Accuracy**: {report.accuracy * 100:.1f}%")
    lines.append("")

    # Aggregate Metrics
    lines.append("## Aggregate Metrics")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|--------|-------|")
    lines.append(f"| **Avg Precision** | {agg.avg_precision:.3f} |")
    lines.append(f"| **Avg Recall** | {agg.avg_recall:.3f} |")
    lines.append(f"| **Avg MRR** | {agg.avg_mrr:.3f} |")
    lines.append(f"| **Accuracy** | {agg.accuracy * 100:.1f}% |")
    lines.append("")

    # Per-Test-Case Summary Table
    lines.append("## Per-Test-Case Summary")
    lines.append("")
    lines.append("| # | Test ID | Feature | P | R | MRR | Matched | Status |")
    lines.append("|---|---------|---------|---|---|-----|---------|--------|")

    for i, r in enumerate(report.test_results, 1):
        status = "PASS" if r.passed else "FAIL"
        matched_str = ", ".join(r.matched_issues) if r.matched_issues else "-"
        lines.append(
            f"| {i} | {r.test_id} | {r.feature_id} | "
            f"{r.precision:.2f} | {r.recall:.2f} | {r.mrr:.2f} | "
            f"{matched_str} | {status} |"
        )

    lines.append("")

    # Passed Tests
    passed_results = [r for r in report.test_results if r.passed]
    if passed_results:
        lines.append(f"## Passed Tests ({len(passed_results)})")
        lines.append("")
        for r in passed_results:
            lines.append(f"- **{r.test_id}** ({r.feature_id}): {r.description}")
            lines.append(f"  - Queries: {r.rewritten_queries}")
            lines.append(f"  - Matched: {r.matched_issues}")
        lines.append("")

    # Failed Tests
    failed_results = [r for r in report.test_results if not r.passed]
    if failed_results:
        lines.append(f"## Failed Tests ({len(failed_results)})")
        lines.append("")
        for r in failed_results:
            lines.append(f"### {r.test_id} ({r.feature_id}): {r.description}")
            lines.append("")
            if r.error:
                lines.append(f"**Error**: {r.error}")
            else:
                lines.append(f"- **Query**: {r.query}")
                lines.append(f"- **Rewritten Queries**: {r.rewritten_queries}")
                lines.append(f"- **Expected Issues**: {r.expected_issues}")
                lines.append(f"- **Retrieved Issues**: {r.retrieved_issues}")
                lines.append(f"- **Matched**: {r.matched_issues}")
                lines.append(f"- **Missing**: {r.missing_issues}")
                lines.append(f"- **Precision**: {r.precision:.3f}")
                lines.append(f"- **Recall**: {r.recall:.3f}")
                lines.append(f"- **MRR**: {r.mrr:.3f}")
            lines.append("")

    # Appendix: All Test Case Details
    lines.append("## Appendix: All Test Case Details")
    lines.append("")

    for i, r in enumerate(report.test_results, 1):
        status = "PASS" if r.passed else "FAIL"
        lines.append(f"### {i}. {r.test_id} — {status}")
        lines.append("")
        lines.append(f"**Feature**: {r.feature_id}")
        lines.append(f"**Description**: {r.description}")
        lines.append(f"**Query**: {r.query}")
        if r.extracted_feature_title:
            lines.append(f"**Extracted Title**: {r.extracted_feature_title}")
        lines.append("")
        lines.append(f"**Rewritten Queries**: {r.rewritten_queries}")
        lines.append("")
        lines.append(f"**Expected Issues**: `{r.expected_issues}`")
        lines.append(f"**Retrieved Issues**: `{r.retrieved_issues}`")
        lines.append(f"**Retrieved Categories**: `{r.retrieved_categories}`")
        lines.append("")
        lines.append("| Metric | Value |")
        lines.append("|--------|-------|")
        lines.append(f"| Precision | {r.precision:.3f} |")
        lines.append(f"| Recall | {r.recall:.3f} |")
        lines.append(f"| MRR | {r.mrr:.3f} |")
        lines.append(f"| Artifacts | {r.artifact_count} |")
        lines.append(f"| Matched | {r.matched_issues} |")
        lines.append(f"| Missing | {r.missing_issues} |")
        lines.append(f"| Extra | {r.extra_issues} |")
        lines.append("")

        if r.error:
            lines.append(f"**Error**: {r.error}")
            lines.append("")

    # Write to file
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Report saved to: {output_path}")


# =============================================================================
# CLI Entry Point
# =============================================================================


if __name__ == "__main__":
    import django
    from django.conf import settings

    # ========================================================================
    # Django Setup
    # ========================================================================
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
    django.setup()

    # ========================================================================
    # Configuration
    # ========================================================================
    SCRIPT_DIR = Path(__file__).parent
    TEST_CASES_PATH = SCRIPT_DIR / "datasets" / "retrieval_test_cases.json"
    OUTPUT_DIR = SCRIPT_DIR / "outputs"
    MODEL_NAME = "azure/5.1"

    # ========================================================================
    # setup langfuse
    # ========================================================================
    LANGFUSE_PUBLIC_KEY = settings.LANGFUSE_PUBLIC_KEY
    LANGFUSE_SECRET_KEY = settings.LANGFUSE_SECRET_KEY
    LANGFUSE_BASE_URL = settings.LANGFUSE_BASE_URL
    setup_tracing()

    # ========================================================================
    # Main Execution
    # ========================================================================

    async def main():
        """Run full retrieval evaluation and generate report."""
        try:
            # Load test cases
            print(f"Loading test cases from: {TEST_CASES_PATH}")
            test_cases = load_retrieval_test_cases(str(TEST_CASES_PATH))
            print(f"Loaded {len(test_cases)} test cases\n")

            # Run evaluation
            report = await evaluate_all_retrieval_cases(
                test_cases=test_cases,
                model_name=MODEL_NAME,
            )

            # Generate Markdown report
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = OUTPUT_DIR / f"retrieval_evaluation_{timestamp}.md"
            generate_markdown_report(report, str(output_path))

            # Print summary
            print("\n" + "=" * 80)
            print("EVALUATION COMPLETE")
            print("=" * 80)
            agg = report.aggregate_metrics
            print(f"Accuracy:       {agg.accuracy * 100:.1f}%")
            print(f"Avg Precision:  {agg.avg_precision:.3f}")
            print(f"Avg Recall:     {agg.avg_recall:.3f}")
            print(f"Avg MRR:        {agg.avg_mrr:.3f}")
            print(f"Report:         {output_path}")
            print("=" * 80 + "\n")

        except KeyboardInterrupt:
            print("\n\nEvaluation interrupted by user.")
            sys.exit(1)
        except Exception as e:
            print(f"\nError: {str(e)}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

    # Run with asyncio
    asyncio.run(main())
