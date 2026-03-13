ABA Tests Pattern: Comprehensive Test Analysis (API)

This module provides comprehensive analysis of test patterns using the temporary ETL table `qm_app_aba_etl_table`. It includes three main analysis types:
1. QE Consolidation Analysis - analyzes which QEs frequently do not update Consolidation
2. Defective Tests Analysis - identifies tests with the most Product Defects
3. Unstable Tests Analysis - analyzes unstable tests (Others/Automation Defect) grouped by QE

The module is modular and consumed via Python API calls. No CLI is required.

Data window and grain
- Entire table acts as a dynamic analysis window.
- One row represents one record (one test/build outcome).

Key fields
- fullname (QE)
- test_name
- note_title (categorization hints)
- build_number (e.g., "11.5.0800.0072")
- category_id
- category_type
- start_time

Unified definitions
- Unupdated Consolidation: `individual_note_id IS NULL`.
- Product Defect: `category_type = "Product Defect"`.
- Unstable Tests: `category_type` in {"Others", "Automation Defect"}.

Analysis Types and Metrics

1. QE Consolidation Analysis:
   - Unupdated count per QE.
   - Ratio = unupdated_count / total_rows_for_that_QE.
   - Longest consecutive not-updated streak (via start_time).
   - Recent frequency and trend (weekly aggregation for visualization via start_time).
   - High-risk threshold: count ≥ 3 AND ratio ≥ 30%.

2. Defective Tests Analysis:
   - Test names ranked by Product Defect count.
   - QEs involved in each defective test.
   - Build numbers and time ranges affected.
   - Note titles associated with defects.

3. Unstable Tests Analysis (by QE):
   - QEs ranked by total unstable test count (Others/Automation Defect).
   - Unique unstable tests per QE.
   - Top unstable test for each QE.
   - Category breakdown (Others vs Automation Defect).
   - Build numbers and time ranges affected.

Outputs

1. QE Consolidation Analysis:
   - Summary string for Top-N QEs (count, ratio, streak, time range, recent dates, risk flag).
   - Bar chart: counts with percentage overlay for Top-N QEs.
   - Heatmap: QE × week unupdated counts for Top-N QEs.

2. Defective Tests Analysis:
   - Summary string for Top-N most defective tests (defect count, QEs involved, builds affected).
   - Detailed statistics per test including time ranges and note titles.

3. Unstable Tests Analysis:
   - Summary string for Top-N QEs with unstable tests (total count, unique tests, top unstable test).
   - Detailed breakdown per QE with individual test statistics.

Modules (functional)
- dao.py: Data access to `qm_app_aba_etl_table` with functions for all analysis types.
- time_utils.py: Start_time parsing/comparison utilities for weekly analysis.
- metrics.py: Metrics computation for QE consolidation, defective tests, and unstable tests.
- visualize.py: Matplotlib charts (Agg backend).
- reporter.py: Orchestration of DAO, metrics, and visualization for all analysis types.

API Usage

1. QE Consolidation Analysis (original):
```python
from qm_app.services.aba_v2.aba_tests_pattern.reporter import generate_report

output_dir = "/path/to/reports/aba_qe_consolidation"
result = generate_report(output_dir, top_n=20)

print(result["summary"])     # Text summary
print(result["bar_chart"])   # Path to bar chart PNG
print(result["heatmap"])     # Path to heatmap PNG
print(result["high_risk"])   # High-risk entries
```

2. Defective Tests Analysis:
```python
from qm_app.services.aba_v2.aba_tests_pattern.reporter import generate_defective_tests_report

result = generate_defective_tests_report(top_n=20)

print(result["summary"])                # Text summary of most defective tests
print(result["defective_stats"])        # Detailed statistics
print(result["total_defective_tests"])  # Total number of defective tests
print(result["total_product_defects"])  # Total number of product defects
```

3. Unstable Tests Analysis (by QE):
```python
from qm_app.services.aba_v2.aba_tests_pattern.reporter import generate_unstable_tests_by_qe_report

result = generate_unstable_tests_by_qe_report(top_n=20)

print(result["summary"])                        # Text summary of QEs with unstable tests
print(result["unstable_stats"])                 # Detailed statistics per QE
print(result["total_qes_with_unstable_tests"])  # Total QEs with unstable tests
```

4. Comprehensive Analysis (all three reports):
```python
from qm_app.services.aba_v2.aba_tests_pattern.reporter import generate_comprehensive_report

output_dir = "/path/to/reports/aba_comprehensive"
result = generate_comprehensive_report(output_dir, top_n=20)

print(result["qe_consolidation"]["summary"])    # QE consolidation analysis
print(result["defective_tests"]["summary"])     # Most defective tests
print(result["unstable_tests_by_qe"]["summary"]) # Unstable tests by QE
```

Notes
- Assumes `qm_app_aba_etl_table` exists and is populated.
- Charts are saved under the provided output directory using a non-interactive backend.
- Category-type filters can be added in `reporter.py`/`dao.py` for segmented reports.

