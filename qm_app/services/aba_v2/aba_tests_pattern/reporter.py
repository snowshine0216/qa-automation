import sys
from pathlib import Path
from typing import Dict, cast
from typing_extensions import List

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.aba_v2.aba_tests_pattern.dao import (
    fetch_qe_totals, fetch_qe_failed_build_totals, fetch_unconsolidated_by_qe, fetch_product_defect_tests,
    fetch_unstable_tests_by_qe, ETLRow
)
from qm_app.services.aba_v2.aba_tests_pattern.metrics import (
    compute_qe_unconsolidated_stats, compute_defective_test_stats,
    compute_unstable_test_stats_by_qe
)
from qm_app.services.aba_v2.aba_tests_pattern.visualize import (
    bar_top_qe, bar_defective_tests, bar_unstable_tests_by_qe
)


CACHE_TTL = 6 * 60 * 60  # 6 hours in seconds


def generate_unconsolidated_report(output_dir: str) -> Dict[str, object]:
    unconsolidated_by_qe = cast(Dict[str, List[ETLRow]], fetch_unconsolidated_by_qe())
    qe_failed_build_totals = cast(Dict[str, int], fetch_qe_failed_build_totals())

    stats = compute_qe_unconsolidated_stats(unconsolidated_by_qe, qe_failed_build_totals)

    # # Filter QE consolidation by ratio > 30% instead of using top_n
    # filtered_stats = [s for s in stats if float(cast(float, s.get("ratio", 0.0) or 0.0)) > threshold]
    # high_risk = filter_high_risk(stats)

    bar_path = bar_top_qe(stats, output_dir, top_n=len(stats))

    summary_lines = []
    for s in stats:
        name = str(s.get("fullname", "") or "")
        cnt = int(s.get("unconsolidated_count", 0) or 0)  # type: ignore
        total = int(s.get("total_count", 0) or 0)  # type: ignore
        ratio = float(s.get("ratio", 0.0) or 0.0)  # type: ignore
        time_range = str(s.get("time_range", "No consolidation data") or "No consolidation data")
        summary_lines.append(f"{name}: {cnt}/{total} builds ({ratio:.1f}%), time range: {time_range}")

    summary = "\n".join(summary_lines)
    return {
        "summary": summary,
        "bar_chart": bar_path,
        "top_stats": stats
    }


def generate_defective_tests_report(output_dir: str = "") -> Dict[str, object]:
    """
    Generate report for the most defective tests (tests with most Product Defects).

    Args:
        top_n: Number of top defective tests to include in the report
        output_dir: Directory to save chart outputs (optional)

    Returns:
        Dictionary containing defective test statistics and summary
    """
    product_defect_rows = fetch_product_defect_tests()
    defective_stats = compute_defective_test_stats(product_defect_rows)

    # Filter defective stats to only include tests with defect count > 1
    filtered_defective_stats = [
        stat for stat in defective_stats
        if int(cast(int, stat.get("defect_count", 0) or 0)) > 1
    ]

    # Generate chart if output directory is provided
    chart_path = None
    if output_dir and filtered_defective_stats:
        chart_path = bar_defective_tests(filtered_defective_stats, output_dir)

    summary_lines = []
    for i, test_stat in enumerate(filtered_defective_stats, 1):
        test_name = str(test_stat.get("test_name", ""))
        defect_count = int(cast(int, test_stat.get("defect_count", 0) or 0))

        qes_involved = cast(List[str], test_stat.get("qes_involved", []) or [])
        time_range = str(test_stat.get("time_range", "No data"))
        build_numbers = cast(List[str], test_stat.get("build_numbers", []) or [])
        build_count = len(build_numbers)

        qes_str = f"{len(qes_involved)} QEs" if len(qes_involved) > 3 else ", ".join(qes_involved[:3])
        summary_lines.append(
            f"{i}. {test_name}: {defect_count} defects, {qes_str}, "
            f"{build_count} builds, time range: {time_range}"
        )

    summary = "\n".join(summary_lines)
    result = {
        "summary": summary,
        "defective_stats": filtered_defective_stats,
        "total_defective_tests": len(filtered_defective_stats),
        "total_product_defects": len(product_defect_rows),
    }

    if chart_path:
        result["bar_chart"] = chart_path

    return result


def generate_unstable_tests_by_qe_report(output_dir: str = "") -> Dict[str, object]:
    """
    Generate report for the most unstable tests grouped by QE (Others/Automation Defect).
    Filters QEs with fail ratio > 30% AND total unstable count >= 20, orders by fail ratio.

    Args:
        top_n: Number of top QEs to include in the report (not used, filtered by ratio > 30% and count >= 20)
        output_dir: Directory to save chart outputs (optional)

    Returns:
        Dictionary containing unstable test statistics and summary grouped by QE
    """
    unstable_by_qe_raw = fetch_unstable_tests_by_qe()
    unstable_by_qe = cast(Dict[str, List[ETLRow]], unstable_by_qe_raw)
    qe_totals = cast(Dict[str, int], fetch_qe_totals())
    unstable_stats = compute_unstable_test_stats_by_qe(unstable_by_qe, qe_totals)

    # Generate chart if output directory is provided
    chart_path = None
    if output_dir and unstable_stats:
        chart_path = bar_unstable_tests_by_qe(unstable_stats, output_dir, len(unstable_stats))

    summary_lines = []
    for i, qe_stat in enumerate(unstable_stats, 1):
        qe_name = str(qe_stat.get("qe_name", ""))
        total_unstable = int(cast(int, qe_stat.get("total_unstable_count", 0) or 0))
        total_owned = int(cast(int, qe_stat.get("total_owned_tests", 0) or 0))
        fail_ratio = float(cast(float, qe_stat.get("fail_ratio", 0.0) or 0.0))
        unique_tests = int(cast(int, qe_stat.get("unique_tests_count", 0) or 0))
        top_test = qe_stat.get("top_unstable_test")

        if top_test and isinstance(top_test, dict):
            top_test_name = str(top_test.get("test_name", ""))
            top_test_count = int(cast(int, top_test.get("failure_count", 0) or 0))
            top_test_info = f"top test: {top_test_name} ({top_test_count} failures)"
        else:
            top_test_info = "no test data"

        time_range = str(qe_stat.get("time_range", "No failed time data"))
        summary_lines.append(
            f"{i}. {qe_name}: {total_unstable}/{total_owned} ({fail_ratio:.1f}%) unstable failures, "
            f"{unique_tests} unique tests, {top_test_info}, time range: {time_range}"
        )

    summary = "\n".join(summary_lines)
    result = {
        "summary": summary,
        "unstable_stats": unstable_stats,
        "total_qes_with_unstable_tests": len(unstable_stats),
    }

    if chart_path:
        result["bar_chart"] = chart_path

    return result


def generate_comprehensive_report(output_dir: str, top_n: int = 20) -> Dict[str, object]:
    """
    Generate comprehensive report including QE consolidation, defective tests, and unstable tests.

    Args:
        output_dir: Directory to save chart outputs
        top_n: Number of top entries to include in each report section

    Returns:
        Dictionary containing all report sections
    """
    # Original QE consolidation report
    qe_consolidation_report = generate_unconsolidated_report(output_dir)

    # New defective tests report
    defective_tests_report = generate_defective_tests_report(output_dir)

    # New unstable tests by QE report
    unstable_tests_report = generate_unstable_tests_by_qe_report(output_dir)

    return {
        "qe_consolidation": qe_consolidation_report,
        "defective_tests": defective_tests_report,
        "unstable_tests_by_qe": unstable_tests_report,
    }


def main():
    output_dir = "/Users/xuyin/Documents/Downloads"

    # Generate comprehensive report
    comprehensive_result = generate_comprehensive_report(output_dir)

    print("=== QE CONSOLIDATION ANALYSIS ===")
    qe_consolidation = comprehensive_result.get("qe_consolidation", {})
    if isinstance(qe_consolidation, dict):
        print(qe_consolidation.get("summary", ""))
        print(f"Charts saved: {qe_consolidation.get('bar_chart', '')}")
        print(f"Heatmap saved: {qe_consolidation.get('heatmap', '')}")

    print("\n=== MOST DEFECTIVE TESTS ===")
    defective_tests = comprehensive_result.get("defective_tests", {})
    if isinstance(defective_tests, dict):
        print(defective_tests.get("summary", ""))
        if defective_tests.get("bar_chart"):
            print(f"Chart saved: {defective_tests.get('bar_chart', '')}")

    print("\n=== MOST UNSTABLE TESTS BY QE ===")
    unstable_tests_by_qe = comprehensive_result.get("unstable_tests_by_qe", {})
    if isinstance(unstable_tests_by_qe, dict):
        print(unstable_tests_by_qe.get("summary", ""))
        if unstable_tests_by_qe.get("bar_chart"):
            print(f"Chart saved: {unstable_tests_by_qe.get('bar_chart', '')}")


if __name__ == "__main__":
    main()
