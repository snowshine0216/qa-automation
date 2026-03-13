"""
RAG Search Analyzer - Enhanced Spike Script

This script analyzes and evaluates RAG search quality for RCA patterns with
Phase 1 enhancements based on evaluation findings (EVALUATION_SUMMARY.md):

Enhancements:
  1. Fusion Type: RELATIVE_SCORE
  2. Compare Alphas: 0.3, 0.5, 0.7
  3. Parallel Search Execution

Current Performance: N/A
Target Performance:  Evaluate which fusion type performs better.

Usage:
    source .venv/bin/activate
    python -m qm_app.services.shared.spikes.rag_search_analyzer
"""

import os
import json
import asyncio
from pathlib import Path
from datetime import datetime

# Setup Django environment before imports
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
import django

django.setup()

from qm_app.services.storage.weaviate import get_weaviate_service
from qm_app.services.storage.weaviate.models import (
    HybridSearchInput,
    HybridFusionType,
)

# =============================================================================
# Langfuse Setup
# =============================================================================

from pydantic import BaseModel, Field
from django.conf import settings
from langfuse import get_client

# =============================================================================
# Langfuse Setup
# =============================================================================

LANGFUSE_PUBLIC_KEY = settings.LANGFUSE_PUBLIC_KEY
LANGFUSE_SECRET_KEY = settings.LANGFUSE_SECRET_KEY
LANGFUSE_BASE_URL = settings.LANGFUSE_BASE_URL

langfuse = get_client()

# =============================================================================
# Constants
# =============================================================================

OUTPUT_DIR = Path(__file__).parent / "output"
TEST_CASES_PATH = Path(__file__).parent / "rca_query_test_cases.json"
RCA_COLLECTION_NAME = "RCAReports"

# Final return limit
FINAL_LIMIT = 3


# =============================================================================
# Search Verification Models
# =============================================================================


class ExpectedResults(BaseModel):
    """Model for expected search results in a test case."""

    expected_categories: list[str] = Field(
        description="Expected category names or keywords"
    )
    expected_severity: list[str] = Field(description="Expected severity levels")
    expected_issues: list[str] = Field(description="Expected Jira issue keys")
    minimum_matches: int = Field(
        description="Minimum number of documents expected to match"
    )
    description: str = Field(
        description="Description of what this test case should find"
    )


class QueryTestCase(BaseModel):
    """Model for a single query test case."""

    id: int = Field(description="Test case ID")
    query: str = Field(description="Search query text")
    expected_results: ExpectedResults = Field(
        description="Expected results for this query"
    )


class SearchVariantResult(BaseModel):
    """Model for results from a single search variant."""

    search_type: str = Field(description="Type of search: hybrid")
    fusion_type: str = Field(description="Fusion type: relative_score or ranked")
    alpha: float = Field(default=0.5, description="Hybrid alpha used")
    result_count: int = Field(description="Number of results returned")
    matched_issues: list[str] = Field(description="Jira issue keys found in results")
    matched_categories: list[str] = Field(description="Categories found in results")
    matched_severities: list[str] = Field(description="Severities found in results")
    execution_time_ms: float = Field(description="Search execution time in milliseconds")
    # New Metrics
    precision: float = Field(description="Precision based on expected issues")
    recall: float = Field(description="Recall based on expected issues")
    mrr: float = Field(description="Mean Reciprocal Rank based on expected issues")


class SearchVerificationResult(BaseModel):
    """Model for all search variants for a single test case."""

    test_case_id: int = Field(description="Test case ID")
    query: str = Field(description="Query text")
    expected_issues: list[str] = Field(description="Expected issues for this test case")
    variants: list[SearchVariantResult] = Field(
        description="Results from all search variants"
    )


class SearchVerificationReport(BaseModel):
    """Model for the complete search verification report."""

    total_test_cases: int = Field(description="Total number of test cases")
    results: list[SearchVerificationResult] = Field(
        description="Results for each test case"
    )
    overall_summary: str = Field(description="Overall summary string")
    avg_precision: float = Field(description="Average precision across all variants")
    avg_recall: float = Field(description="Average recall across all variants")
    avg_mrr: float = Field(description="Average MRR across all variants")
    alpha_metrics: dict[float, dict[str, float]] = Field(
        description="Metrics breakdown by alpha value"
    )


# =============================================================================
# Helper Functions
# =============================================================================


def create_output_directory(output_dir: Path) -> Path:
    """Create output directory if it doesn't exist."""
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def write_markdown_report(content: str, output_path: Path) -> None:
    """Write the markdown report to file."""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Report saved to: {output_path}")


def load_test_cases() -> list[QueryTestCase]:
    """Load test cases from JSON file."""
    with open(TEST_CASES_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [QueryTestCase(**case) for case in data["test_cases"]]


def extract_metadata_from_result(
    search_result,
) -> tuple[list[str], list[str], list[str]]:
    """Extract deduplicated issues, categories, and severities from search result."""
    matched_issues: list[str] = []
    seen_issues: set[str] = set()
    matched_categories: set[str] = set()
    matched_severities: set[str] = set()

    for item in search_result.items:
        # Extract related_issues from metadata
        related = item.properties.get("related_issues")
        if isinstance(related, list):
            for issue in related:
                if issue and issue not in seen_issues:
                    matched_issues.append(issue)
                    seen_issues.add(issue)

        # Extract category from metadata
        category = item.properties.get("category")
        if isinstance(category, list):
            matched_categories.update(category)
        elif isinstance(category, str) and category:
            matched_categories.add(category)

        # Extract severity from metadata
        severity = item.properties.get("severity")
        if severity:
            matched_severities.add(severity)

    return matched_issues, list(matched_categories), list(matched_severities)


def calculate_metrics(
    retrieved_issues: list[str], expected_issues: list[str]
) -> tuple[float, float, float]:
    """Calculate Precision, Recall, and MRR.

    Precision = (Relevant Retrieved) / (Total Retrieved)
    Recall    = (Relevant Retrieved) / (Total Expected)
    MRR       = 1 / Rank of first relevant item (1-based)
    """
    if not retrieved_issues:
        return 0.0, 0.0, 0.0

    retrieved_set = set(retrieved_issues)
    expected_set = set(expected_issues)

    if not expected_set:
        # If no expectation, metrics are undefined/0.
        return 0.0, 0.0, 0.0

    # Intersection
    intersection = retrieved_set.intersection(expected_set)
    relevant_count = len(intersection)

    # Precision
    precision = relevant_count / len(retrieved_issues)

    # Recall
    recall = relevant_count / len(expected_set)

    # MRR
    mrr = 0.0
    for i, issue in enumerate(retrieved_issues):
        if issue in expected_set:
            mrr = 1.0 / (i + 1)
            break

    return precision, recall, mrr


def extract_metadata_from_items(
    items: list,
) -> tuple[list[str], list[str], list[str]]:
    """Extract deduplicated issues, categories, and severities from raw items."""
    matched_issues: set[str] = set()
    matched_categories: set[str] = set()
    matched_severities: set[str] = set()

    for item in items:
        related = item.properties.get("related_issues")
        if isinstance(related, list):
            matched_issues.update(related)

        category = item.properties.get("category")
        if isinstance(category, list):
            matched_categories.update(category)
        elif isinstance(category, str) and category:
            matched_categories.add(category)

        severity = item.properties.get("severity")
        if severity:
            matched_severities.add(severity)

    return list(matched_issues), list(matched_categories), list(matched_severities)


# =============================================================================
# 6. Search Execution
# =============================================================================


async def execute_search_variant(
    service,
    query: str,
    fusion_type: HybridFusionType,
    alpha: float,
) -> SearchVariantResult:
    """Execute a single search variant with specified fusion type."""
    start_time = datetime.now()

    limit = FINAL_LIMIT

    try:
        input_data = HybridSearchInput(
            collection_name=RCA_COLLECTION_NAME,
            query=query,
            alpha=alpha,
            limit=limit,
            fusion_type=fusion_type,
            filters=None,
        )
        result = await service.search_hybrid(input_data)

        matched_issues, matched_categories, matched_severities = (
            extract_metadata_from_result(result)
        )
        result_count = result.count

    except Exception as e:
        print(f"  Error in hybrid search (fusion={fusion_type}): {e}")
        return None

    execution_time = (datetime.now() - start_time).total_seconds() * 1000

    return SearchVariantResult(
        search_type="hybrid",
        fusion_type=fusion_type.value,
        alpha=alpha,
        result_count=result_count,
        matched_issues=matched_issues,
        matched_categories=matched_categories,
        matched_severities=matched_severities,
        execution_time_ms=execution_time,
        precision=0.0,
        recall=0.0,
        mrr=0.0,
    )


# =============================================================================
# 7. Parallel Search Verification
# =============================================================================


async def verify_search_for_test_case(
    service,
    test_case: QueryTestCase,
) -> SearchVerificationResult:
    """Execute search variants for a single test case in parallel.

    Variants executed:
      - Hybrid with RELATIVE_SCORE fusion (Alpha: 0.3, 0.5, 0.7)
    Total: 3 variants
    """
    print(f"  Testing: {test_case.query[:80]}...")

    # Build parallel tasks for all variants
    tasks = []
    alphas = [0.3, 0.5, 0.7]

    for alpha in alphas:
        tasks.append(
            execute_search_variant(
                service=service,
                query=test_case.query,
                fusion_type=HybridFusionType.RELATIVE_SCORE,
                alpha=alpha,
            )
        )

    # Execute all variants in parallel
    variants_raw = list(await asyncio.gather(*tasks))

    # Process results and calculate metrics
    variants: list[SearchVariantResult] = []

    for v in variants_raw:
        if v is None:
            continue  # Should not happen with current error handling but safe guard

        # Calculate metrics
        p, r, m = calculate_metrics(v.matched_issues, test_case.expected_results.expected_issues)
        v.precision = p
        v.recall = r
        v.mrr = m
        variants.append(v)

    return SearchVerificationResult(
        test_case_id=test_case.id,
        query=test_case.query,
        expected_issues=test_case.expected_results.expected_issues,
        variants=variants,
    )


# =============================================================================
# 8. Enhanced Reporting
# =============================================================================


# =============================================================================
# Main Search Verification Pipeline
# =============================================================================


async def run_search_verification(
    test_cases: list[QueryTestCase],
) -> SearchVerificationReport:
    """Run enhanced search verification for all test cases and calculate metrics."""
    print("\n" + "=" * 60)
    print("Enhanced Search Verification (Phase 1) - Metrics Only")
    print("=" * 60)

    # Get Weaviate service
    service = await get_weaviate_service()

    # Step 1: Execute searches (parallel within each test case)
    print("\nExecuting search variants and calculating metrics...")
    all_results: list[SearchVerificationResult] = []

    for test_case in test_cases:
        result = await verify_search_for_test_case(service, test_case)
        all_results.append(result)

    print(f"\nCompleted {len(all_results)} test cases")

    # Step 2: Aggregate Metrics
    total_precision = 0.0
    total_recall = 0.0
    total_mrr = 0.0
    total_variants = 0

    # Alpha-specific aggregators
    alpha_stats = {}  # {alpha: {'precision': sum, 'recall': sum, 'mrr': sum, 'count': n}}

    for res in all_results:
        for v in res.variants:
            # Overall totals
            total_precision += v.precision
            total_recall += v.recall
            total_mrr += v.mrr
            total_variants += 1

            # Alpha totals
            if v.alpha not in alpha_stats:
                alpha_stats[v.alpha] = {
                    "precision": 0.0,
                    "recall": 0.0,
                    "mrr": 0.0,
                    "count": 0,
                }
            stats = alpha_stats[v.alpha]
            stats["precision"] += v.precision
            stats["recall"] += v.recall
            stats["mrr"] += v.mrr
            stats["count"] += 1

    avg_precision = total_precision / total_variants if total_variants > 0 else 0.0
    avg_recall = total_recall / total_variants if total_variants > 0 else 0.0
    avg_mrr = total_mrr / total_variants if total_variants > 0 else 0.0

    # Calculate averages per alpha
    alpha_metrics = {}
    for alpha, stats in alpha_stats.items():
        count = stats["count"]
        if count > 0:
            alpha_metrics[alpha] = {
                "precision": stats["precision"] / count,
                "recall": stats["recall"] / count,
                "mrr": stats["mrr"] / count,
            }

    summary = (
        f"Evaluated {len(test_cases)} test cases.\n"
        f"Overall Metrics (Average across all {total_variants} variants):\n"
        f"  - Precision: {avg_precision:.2%}\n"
        f"  - Recall:    {avg_recall:.2%}\n"
        f"  - MRR:       {avg_mrr:.4f}"
    )

    report = SearchVerificationReport(
        total_test_cases=len(test_cases),
        results=all_results,
        overall_summary=summary,
        avg_precision=avg_precision,
        avg_recall=avg_recall,
        avg_mrr=avg_mrr,
        alpha_metrics=alpha_metrics,
    )

    return report


# =============================================================================
# Report Formatting
# =============================================================================


def format_search_verification_report(
    verification_report: SearchVerificationReport,
    timestamp: datetime,
) -> str:
    """Generate enhanced markdown report with metrics."""
    lines = [
        "# RCA Search Verification & Evaluation Report (Metrics Only)",
        "",
        f"**Generated:** {timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
        f"**Total Test Cases:** {verification_report.total_test_cases}",
        "",
        "## Overall Messages",
        "",
        verification_report.overall_summary,
        "",
        "## Metrics by Alpha",
        "",
        "| Alpha | Precision | Recall | MRR |",
        "|-------|-----------|--------|-----|",
    ]

    for alpha in sorted(verification_report.alpha_metrics.keys()):
        m = verification_report.alpha_metrics[alpha]
        lines.append(
            f"| {alpha} | {m['precision']:.2%} | {m['recall']:.2%} | {m['mrr']:.4f} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## Test Case Details",
            "",
        ]
    )

    for res in verification_report.results:
        lines.append(f"### Test Case #{res.test_case_id}")
        lines.append(f"**Query:** `{res.query}`")
        lines.append(f"**Expected Issues:** {', '.join(res.expected_issues)}")
        lines.append("")

        # Table definition
        lines.append("| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |")
        lines.append("|---------|--------|-------|------|--------|-----|--------------|")

        for v in res.variants:
            found_str = ", ".join(v.matched_issues) if v.matched_issues else "None"
            lines.append(
                f"| {v.search_type} | {v.fusion_type} | {v.alpha} | {v.precision:.2%} | {v.recall:.2%} | {v.mrr:.4f} | {found_str} |"
            )

        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)


# =============================================================================
# Main Orchestration
# =============================================================================


async def run_rag_search_analyzer() -> Path:
    """Main function to run the enhanced RAG search analysis pipeline."""
    timestamp = datetime.now()
    output_dir = create_output_directory(OUTPUT_DIR)

    print("\n" + "=" * 60)
    print("RAG Search Analyzer - Enhanced (Phase 1)")
    print("=" * 60)

    # Load test cases
    test_cases = load_test_cases()
    print(f"Loaded {len(test_cases)} test cases")

    # Run enhanced search verification (single pass, no LLM)
    verification_report = await run_search_verification(test_cases)

    # Generate enhanced search verification report
    verification_filename = (
        f"rca_search_evaluation_{timestamp.strftime('%Y%m%d_%H%M%S')}.md"
    )
    verification_path = output_dir / verification_filename

    verification_content = format_search_verification_report(
        verification_report=verification_report,
        timestamp=timestamp,
    )

    write_markdown_report(verification_content, verification_path)

    print(f"\nSearch verification report saved to: {verification_path}")

    print("\n" + "=" * 60)
    print("Analysis complete!")
    print("=" * 60)
    print(f"  - Search Evaluation: {verification_path}")
    print(f"  - Avg Precision: {verification_report.avg_precision:.2%}")
    print(f"  - Avg Recall:    {verification_report.avg_recall:.2%}")
    print(f"  - Avg MRR:       {verification_report.avg_mrr:.4f}")

    return verification_path


def main():
    """Entry point for the script."""
    try:
        output_path = asyncio.run(run_rag_search_analyzer())
        print(f"\nSuccess! Report saved to: {output_path}")
    except Exception as e:
        print(f"\nError during analysis: {e}")
        raise


if __name__ == "__main__":
    main()
