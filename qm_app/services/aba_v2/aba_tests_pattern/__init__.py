"""ABA tests pattern analysis utilities.

This package provides modular, reusable functional helpers to analyze
patterns from the `qm_app_aba_etl_table` temporary analysis table.

Includes three main analysis types:
1. QE Consolidation Analysis - analyzes which QEs frequently do not update Consolidation
2. Defective Tests Analysis - identifies tests with the most Product Defects  
3. Unstable Tests Analysis - analyzes unstable tests (Others/Automation Defect) grouped by QE
"""

__all__ = [
    "dao",
    "time_utils",
    "metrics",
    "visualize",
    "reporter",
]
