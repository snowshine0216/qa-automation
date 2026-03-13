from typing import Dict, List, cast
import os
import matplotlib


# Use non-interactive backend for servers
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def bar_top_qe(stats: List[Dict[str, object]], out_dir: str, top_n: int = 20) -> str:
    ensure_dir(out_dir)
    top = stats[:top_n]
    names = [str(s.get("fullname", "") or "") for s in top]
    counts = [int(s.get("unconsolidated_count", 0) or 0) for s in top]  # type: ignore
    ratios = [float(s.get("ratio", 0.0) or 0.0) for s in top]  # type: ignore

    fig, ax1 = plt.subplots(figsize=(12, 6))
    ax2 = ax1.twinx()
    x = range(len(names))

    ax1.bar(x, counts, color="#4E79A7", alpha=0.8, label="Unupdated Count")
    ax2.plot(x, [r for r in ratios], color="#E15759", marker="o", label="Unupdated %")

    ax1.set_xticks(list(x))
    ax1.set_xticklabels(names, rotation=45, ha="right")
    ax1.set_ylabel("Number of Builds Missing Notes")
    ax2.set_ylabel("Missing Ratio (%)")
    # ax1.set_title("Consolidation Note Missing Status")
    fig.tight_layout()

    out_path = os.path.join(out_dir, "top_qe_bar.png")
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def heatmap_qe_week(matrix: List[List[int]], qe_labels: List[str], week_labels: List[str], out_dir: str) -> str:
    ensure_dir(out_dir)
    fig, ax = plt.subplots(figsize=(max(10, len(week_labels) * 0.5), max(6, len(qe_labels) * 0.4)))
    cax = ax.imshow(matrix, aspect="auto", cmap="Reds")
    ax.set_xticks(range(len(week_labels)))
    ax.set_xticklabels(week_labels, rotation=45, ha="right")
    ax.set_yticks(range(len(qe_labels)))
    ax.set_yticklabels(qe_labels)
    ax.set_title("QE x Week Unupdated Heatmap")
    fig.colorbar(cax, ax=ax)
    fig.tight_layout()
    out_path = os.path.join(out_dir, "qe_week_heatmap.png")
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def bar_defective_tests(defective_stats: List[Dict[str, object]], out_dir: str) -> str:
    """Generate bar chart for most defective tests."""
    ensure_dir(out_dir)
    top = defective_stats
    test_names = [str(s.get("test_name", ""))[:50] + "..." if len(str(s.get("test_name", ""))) > 50 else str(s.get("test_name", "")) for s in top]
    defect_counts = [int(cast(int, s.get("defect_count", 0) or 0)) for s in top]

    fig, ax = plt.subplots(figsize=(12, 8))
    y_pos = range(len(test_names))

    bars = ax.barh(y_pos, defect_counts, color="#E15759", alpha=0.8)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(test_names, fontsize=8)
    ax.set_xlabel("Number of Product Defects")
    # ax.set_title("Most Defective Tests (Product Defects)")
    ax.invert_yaxis()  # Top test at the top

    # Add value labels on bars
    for i, (bar, count) in enumerate(zip(bars, defect_counts)):
        ax.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height() / 2,
                str(count), va='center', fontsize=8)

    fig.tight_layout()
    out_path = os.path.join(out_dir, "defective_tests_bar.png")
    plt.savefig(out_path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    return out_path


def bar_unstable_tests_by_qe(unstable_stats: List[Dict[str, object]], out_dir: str, top_n: int = 20) -> str:
    """Generate bar chart for QEs with highest fail ratios (unstable failures / total owned tests)."""
    ensure_dir(out_dir)
    top = unstable_stats[:top_n]
    qe_names = [str(s.get("qe_name", "")) for s in top]
    unstable_counts = [int(cast(int, s.get("total_unstable_count", 0) or 0)) for s in top]
    fail_ratios = [float(cast(float, s.get("fail_ratio", 0.0) or 0.0)) for s in top]

    fig, ax1 = plt.subplots(figsize=(12, 6))
    ax2 = ax1.twinx()
    x = range(len(qe_names))

    ax1.bar(x, unstable_counts, color="#4E79A7", alpha=0.8, label="Total Unstable Failures")
    ax2.plot(x, fail_ratios, color="#E15759", marker="o", linewidth=2, markersize=6, label="Fail Ratio (%)")

    ax1.set_xticks(list(x))
    ax1.set_xticklabels(qe_names, rotation=45, ha="right")
    ax1.set_ylabel("Number of Non-Product Failures", color="#4E79A7")
    ax2.set_ylabel("Failures-NonProd Ratio (%)", color="#E15759")
    # ax1.set_title("QEs with Highest Fail Ratios (Unstable Failures / Total Owned Tests)")

    # Add legends
    ax1.legend(loc='upper left')
    ax2.legend(loc='upper right')

    fig.tight_layout()
    out_path = os.path.join(out_dir, "unstable_tests_by_qe_bar.png")
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path
