# QA Agent Retrieval - Evaluation Report

**Generated**: 2026-02-10T09:48:27.760208
**Model**: `azure/5.1`
**Execution Time**: 74.61s

## Executive Summary

- **Total Test Cases**: 16
- **Passed**: 7
- **Failed**: 9
- **Accuracy**: 43.8%

## Aggregate Metrics

| Metric | Value |
|--------|-------|
| **Avg Precision** | 0.055 |
| **Avg Recall** | 0.167 |
| **Avg MRR** | 0.124 |
| **Accuracy** | 43.8% |

## Per-Test-Case Summary

| # | Test ID | Feature | P | R | MRR | Matched | Status |
|---|---------|---------|---|---|-----|---------|--------|
| 1 | retrieval_01 | BCIN-6634 | 0.25 | 0.67 | 0.14 | BCIN-6560, BCIN-6594 | PASS |
| 2 | retrieval_02 | BCIN-6637 | 0.25 | 0.50 | 0.33 | BCIN-6594 | PASS |
| 3 | retrieval_03 | BCIN-3759 | 0.12 | 0.50 | 1.00 | BCIN-6594 | PASS |
| 4 | retrieval_04 | BCED-4238 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 5 | retrieval_05 | BCDA-3039 | 0.25 | 1.00 | 0.50 | BCEN-2301 | PASS |
| 6 | retrieval_06 | BCDA-3032 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 7 | retrieval_07 | BCDA-3070 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 8 | retrieval_08 | BCDA-7522 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 9 | retrieval_09 | BCVE-5670 | 0.00 | 0.00 | 0.00 | - | PASS |
| 10 | retrieval_10 | BCED-3541 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 11 | retrieval_11 | BCFR-3071 | 0.00 | 0.00 | 0.00 | - | PASS |
| 12 | retrieval_12 | BCFR-3273 | 0.00 | 0.00 | 0.00 | - | PASS |
| 13 | retrieval_13 | BCEN-4386 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 14 | retrieval_14 | BCIN-6634 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 15 | retrieval_15 | BCVE-5178 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 16 | retrieval_16 | BCIN-5335 | 0.00 | 0.00 | 0.00 | - | FAIL |

## Passed Tests (7)

- **retrieval_01** (BCIN-6634): Modern Grid layout optimization — Fit to Container/Content experience improvement
  - Queries: ['Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior']
  - Matched: ['BCIN-6560', 'BCIN-6594']
- **retrieval_02** (BCIN-6637): Modern Grid multi-form attribute support enhancement
  - Queries: ['Enhance the multi-form attribute support in modern grid']
  - Matched: ['BCIN-6594']
- **retrieval_03** (BCIN-3759): Modern Grid outline state persistence after user manipulations
  - Queries: ['Maintain Outline State After End User Manipulations for Modern Grid in Library Web']
  - Matched: ['BCIN-6594']
- **retrieval_05** (BCDA-3039): Dashboard filter editing in paused mode for MSAS live connect
  - Queries: ['Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard']
  - Matched: ['BCEN-2301']
- **retrieval_09** (BCVE-5670): Visualization-level color palette for more chart types
  - Queries: ['Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series']
  - Matched: []
- **retrieval_11** (BCFR-3071): New wildcards for DB execution progress identification
  - Queries: ['New wildcards to help identify DB execution progress while running a dashboard']
  - Matched: []
- **retrieval_12** (BCFR-3273): Derived metric relationship update tool for dashboard validation
  - Queries: ['A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation']
  - Matched: []

## Failed Tests (9)

### retrieval_04 (BCED-4238): Embed SDK parallel rendering support for incremental rendering

- **Query**: Creating QA plan for BCED-4238 Support parallel render for Embed SDK with incremental rendering in embedding workflow
- **Rewritten Queries**: ['Support parallel render for Embed SDK with incremental rendering in embedding workflow']
- **Expected Issues**: ['BCED-4471', 'BCED-4104', 'BCED-3620']
- **Retrieved Issues**: []
- **Matched**: []
- **Missing**: ['BCED-3620', 'BCED-4104', 'BCED-4471']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_06 (BCDA-3032): Dynamic date filter options in dashboard filter panel

- **Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption
- **Rewritten Queries**: ['Add dynamic date filter options in dashboard filter panel including both authoring and consumption']
- **Expected Issues**: ['BCEN-2301']
- **Retrieved Issues**: []
- **Matched**: []
- **Missing**: ['BCEN-2301']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_07 (BCDA-3070): Dashboard TOC horizontal content panel display

- **Query**: Creating QA plan for BCDA-3070 Support display dashboard TOC content panel horizontally in Library Web Consumption
- **Rewritten Queries**: ['Support display dashboard TOC content panel horizontally in Library Web Consumption']
- **Expected Issues**: ['BCVE-4222', 'BCDA-6709']
- **Retrieved Issues**: []
- **Matched**: []
- **Missing**: ['BCDA-6709', 'BCVE-4222']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_08 (BCDA-7522): Maximize visualization in dashboard panel stack

- **Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard
- **Rewritten Queries**: ['Allow user to maximize visualization in a panel to the entire dashboard']
- **Expected Issues**: ['BCDA-95', 'BCDA-2181']
- **Retrieved Issues**: []
- **Matched**: []
- **Missing**: ['BCDA-2181', 'BCDA-95']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_10 (BCED-3541): Unify element icons in Dashboard for consistency

- **Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity
- **Rewritten Queries**: ['Unify elements icons in Dashboard to enhance consistency and clarity']
- **Expected Issues**: ['BCVE-4222', 'BCDA-6709']
- **Retrieved Issues**: []
- **Matched**: []
- **Missing**: ['BCDA-6709', 'BCVE-4222']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_13 (BCEN-4386): Dashboard contextual link configuration for attributes and metrics

- **Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations
- **Rewritten Queries**: ['Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations']
- **Expected Issues**: ['BCDA-6855']
- **Retrieved Issues**: ['BCDA-5736']
- **Matched**: []
- **Missing**: ['BCDA-6855']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_14 (BCIN-6634): Cross-feature: Modern Grid export to Excel risk areas

- **Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?
- **Rewritten Queries**: ['Modern Grid Excel export stability risks with Fit to Content and iterator usage in export workflows']
- **Expected Issues**: ['BCVE-5836', 'BCVE-5784']
- **Retrieved Issues**: ['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCVE-3343']
- **Matched**: []
- **Missing**: ['BCVE-5784', 'BCVE-5836']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_15 (BCVE-5178): User-provided example: curved line smoothness setting

- **Query**: Creating QA plan for BCVE-5178 Support the smoothness setting of the curved line
- **Rewritten Queries**: ['Support the smoothness setting of the curved line']
- **Expected Issues**: ['BCVE-5679', 'BCVE-6326']
- **Retrieved Issues**: []
- **Matched**: []
- **Missing**: ['BCVE-5679', 'BCVE-6326']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_16 (BCIN-5335): Cube-based report creation in Library Web

- **Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web
- **Rewritten Queries**: ['Ability to create cube-based report in Library Web']
- **Expected Issues**: ['BCIN-6567', 'BCIN-6535']
- **Retrieved Issues**: ['BCIN-194']
- **Matched**: []
- **Missing**: ['BCIN-6535', 'BCIN-6567']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

## Appendix: All Test Case Details

### 1. retrieval_01 — PASS

**Feature**: BCIN-6634
**Description**: Modern Grid layout optimization — Fit to Container/Content experience improvement
**Query**: Creating QA plan for BCIN-6634 Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior
**Extracted Title**: Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior

**Rewritten Queries**: ['Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577', 'BCIN-6560']`
**Retrieved Issues**: `['BCED-3041', 'BCED-3033', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'compact-layout', 'visualization', 'grid', 'modern-ag-grid', 'accessibility']`

| Metric | Value |
|--------|-------|
| Precision | 0.250 |
| Recall | 0.667 |
| MRR | 0.143 |
| Artifacts | 3 |
| Matched | ['BCIN-6560', 'BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272'] |

### 2. retrieval_02 — PASS

**Feature**: BCIN-6637
**Description**: Modern Grid multi-form attribute support enhancement
**Query**: Creating QA plan for BCIN-6637 Enhance the multi-form attribute support in modern grid
**Extracted Title**: Enhance the multi-form attribute support in modern grid

**Rewritten Queries**: ['Enhance the multi-form attribute support in modern grid']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577']`
**Retrieved Issues**: `['BCED-3041', 'BCED-3033', 'BCIN-6594', 'BCIN-6560']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'compact-layout', 'accessibility']`

| Metric | Value |
|--------|-------|
| Precision | 0.250 |
| Recall | 0.500 |
| MRR | 0.333 |
| Artifacts | 2 |
| Matched | ['BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCIN-6560'] |

### 3. retrieval_03 — PASS

**Feature**: BCIN-3759
**Description**: Modern Grid outline state persistence after user manipulations
**Query**: Creating QA plan for BCIN-3759 Maintain Outline State After End User Manipulations for Modern Grid in Library Web
**Extracted Title**: Maintain Outline State After End User Manipulations for Modern Grid in Library Web

**Rewritten Queries**: ['Maintain Outline State After End User Manipulations for Modern Grid in Library Web']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577']`
**Retrieved Issues**: `['BCIN-6594', 'BCIN-6560', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCED-3041', 'BCED-3033']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'accessibility', 'visualization', 'grid', 'modern-ag-grid', 'compact-layout']`

| Metric | Value |
|--------|-------|
| Precision | 0.125 |
| Recall | 0.500 |
| MRR | 1.000 |
| Artifacts | 3 |
| Matched | ['BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCIN-6560'] |

### 4. retrieval_04 — FAIL

**Feature**: BCED-4238
**Description**: Embed SDK parallel rendering support for incremental rendering
**Query**: Creating QA plan for BCED-4238 Support parallel render for Embed SDK with incremental rendering in embedding workflow
**Extracted Title**: Support parallel render for Embed SDK with incremental rendering in embedding workflow

**Rewritten Queries**: ['Support parallel render for Embed SDK with incremental rendering in embedding workflow']

**Expected Issues**: `['BCED-4471', 'BCED-4104', 'BCED-3620']`
**Retrieved Issues**: `[]`
**Retrieved Categories**: `[]`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 0 |
| Matched | [] |
| Missing | ['BCED-3620', 'BCED-4104', 'BCED-4471'] |
| Extra | [] |

### 5. retrieval_05 — PASS

**Feature**: BCDA-3039
**Description**: Dashboard filter editing in paused mode for MSAS live connect
**Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard
**Extracted Title**: Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard

**Rewritten Queries**: ['Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard']

**Expected Issues**: `['BCEN-2301']`
**Retrieved Issues**: `['BCDA-5692', 'BCEN-2301', 'BCIN-6653', 'BCIN-6567']`
**Retrieved Categories**: `['dashboard', 'filters', 'panels', 'performance', 'dashboards', 'workstation', 'interaction']`

| Metric | Value |
|--------|-------|
| Precision | 0.250 |
| Recall | 1.000 |
| MRR | 0.500 |
| Artifacts | 3 |
| Matched | ['BCEN-2301'] |
| Missing | [] |
| Extra | ['BCDA-5692', 'BCIN-6567', 'BCIN-6653'] |

### 6. retrieval_06 — FAIL

**Feature**: BCDA-3032
**Description**: Dynamic date filter options in dashboard filter panel
**Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption
**Extracted Title**: Add dynamic date filter options in dashboard filter panel including both authoring and consumption

**Rewritten Queries**: ['Add dynamic date filter options in dashboard filter panel including both authoring and consumption']

**Expected Issues**: `['BCEN-2301']`
**Retrieved Issues**: `[]`
**Retrieved Categories**: `[]`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 0 |
| Matched | [] |
| Missing | ['BCEN-2301'] |
| Extra | [] |

### 7. retrieval_07 — FAIL

**Feature**: BCDA-3070
**Description**: Dashboard TOC horizontal content panel display
**Query**: Creating QA plan for BCDA-3070 Support display dashboard TOC content panel horizontally in Library Web Consumption
**Extracted Title**: Support display dashboard TOC content panel horizontally in Library Web Consumption

**Rewritten Queries**: ['Support display dashboard TOC content panel horizontally in Library Web Consumption']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `[]`
**Retrieved Categories**: `[]`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 0 |
| Matched | [] |
| Missing | ['BCDA-6709', 'BCVE-4222'] |
| Extra | [] |

### 8. retrieval_08 — FAIL

**Feature**: BCDA-7522
**Description**: Maximize visualization in dashboard panel stack
**Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard
**Extracted Title**: Allow user to maximize visualization in a panel to the entire dashboard

**Rewritten Queries**: ['Allow user to maximize visualization in a panel to the entire dashboard']

**Expected Issues**: `['BCDA-95', 'BCDA-2181']`
**Retrieved Issues**: `[]`
**Retrieved Categories**: `[]`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 0 |
| Matched | [] |
| Missing | ['BCDA-2181', 'BCDA-95'] |
| Extra | [] |

### 9. retrieval_09 — PASS

**Feature**: BCVE-5670
**Description**: Visualization-level color palette for more chart types
**Query**: Creating QA plan for BCVE-5670 Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series
**Extracted Title**: Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series

**Rewritten Queries**: ['Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series']

**Expected Issues**: `[]`
**Retrieved Issues**: `[]`
**Retrieved Categories**: `[]`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 0 |
| Matched | [] |
| Missing | [] |
| Extra | [] |

### 10. retrieval_10 — FAIL

**Feature**: BCED-3541
**Description**: Unify element icons in Dashboard for consistency
**Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity
**Extracted Title**: Unify elements icons in Dashboard to enhance consistency and clarity

**Rewritten Queries**: ['Unify elements icons in Dashboard to enhance consistency and clarity']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `[]`
**Retrieved Categories**: `[]`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 0 |
| Matched | [] |
| Missing | ['BCDA-6709', 'BCVE-4222'] |
| Extra | [] |

### 11. retrieval_11 — PASS

**Feature**: BCFR-3071
**Description**: New wildcards for DB execution progress identification
**Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard
**Extracted Title**: New wildcards to help identify DB execution progress while running a dashboard

**Rewritten Queries**: ['New wildcards to help identify DB execution progress while running a dashboard']

**Expected Issues**: `[]`
**Retrieved Issues**: `[]`
**Retrieved Categories**: `[]`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 0 |
| Matched | [] |
| Missing | [] |
| Extra | [] |

### 12. retrieval_12 — PASS

**Feature**: BCFR-3273
**Description**: Derived metric relationship update tool for dashboard validation
**Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation
**Extracted Title**: A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation

**Rewritten Queries**: ['A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation']

**Expected Issues**: `['']`
**Retrieved Issues**: `['BCFR-3343']`
**Retrieved Categories**: `['dashboard', 'performance', 'mtdi']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 1 |
| Matched | [] |
| Missing | [''] |
| Extra | ['BCFR-3343'] |

### 13. retrieval_13 — FAIL

**Feature**: BCEN-4386
**Description**: Dashboard contextual link configuration for attributes and metrics
**Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations
**Extracted Title**: Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations

**Rewritten Queries**: ['Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations']

**Expected Issues**: `['BCDA-6855']`
**Retrieved Issues**: `['BCDA-5736']`
**Retrieved Categories**: `['library', 'navigation', 'contextual-linking']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 1 |
| Matched | [] |
| Missing | ['BCDA-6855'] |
| Extra | ['BCDA-5736'] |

### 14. retrieval_14 — FAIL

**Feature**: BCIN-6634
**Description**: Cross-feature: Modern Grid export to Excel risk areas
**Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?
**Extracted Title**: Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?

**Rewritten Queries**: ['Modern Grid Excel export stability risks with Fit to Content and iterator usage in export workflows']

**Expected Issues**: `['BCVE-5836', 'BCVE-5784']`
**Retrieved Issues**: `['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCVE-3343']`
**Retrieved Categories**: `['export', 'modern-grid', 'visualization', 'grid', 'modern-ag-grid', 'dossier', 'excel']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCVE-5784', 'BCVE-5836'] |
| Extra | ['BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCVE-3343', 'BCVE-5613', 'BCVE-5619', 'BCVE-5633'] |

### 15. retrieval_15 — FAIL

**Feature**: BCVE-5178
**Description**: User-provided example: curved line smoothness setting
**Query**: Creating QA plan for BCVE-5178 Support the smoothness setting of the curved line
**Extracted Title**: Support the smoothness setting of the curved line

**Rewritten Queries**: ['Support the smoothness setting of the curved line']

**Expected Issues**: `['BCVE-5679', 'BCVE-6326']`
**Retrieved Issues**: `[]`
**Retrieved Categories**: `[]`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 0 |
| Matched | [] |
| Missing | ['BCVE-5679', 'BCVE-6326'] |
| Extra | [] |

### 16. retrieval_16 — FAIL

**Feature**: BCIN-5335
**Description**: Cube-based report creation in Library Web
**Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web
**Extracted Title**: Ability to create cube-based report in Library Web

**Rewritten Queries**: ['Ability to create cube-based report in Library Web']

**Expected Issues**: `['BCIN-6567', 'BCIN-6535']`
**Retrieved Issues**: `['BCIN-194']`
**Retrieved Categories**: `['library', 'reports', 'feature-parity']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 1 |
| Matched | [] |
| Missing | ['BCIN-6535', 'BCIN-6567'] |
| Extra | ['BCIN-194'] |
