# QA Agent Retrieval - Evaluation Report

**Generated**: 2026-02-10T06:46:22.257519
**Model**: `azure/5.1`
**Execution Time**: 165.75s

## Executive Summary

- **Total Test Cases**: 16
- **Passed**: 10
- **Failed**: 6
- **Accuracy**: 62.5%

## Aggregate Metrics

| Metric | Value |
|--------|-------|
| **Avg Precision** | 0.105 |
| **Avg Recall** | 0.292 |
| **Avg MRR** | 0.183 |
| **Accuracy** | 62.5% |

## Per-Test-Case Summary

| # | Test ID | Feature | P | R | MRR | Matched | Status |
|---|---------|---------|---|---|-----|---------|--------|
| 1 | retrieval_01 | BCIN-6634 | 0.25 | 0.67 | 0.14 | BCIN-6560, BCIN-6594 | PASS |
| 2 | retrieval_02 | BCIN-6637 | 0.12 | 0.50 | 0.14 | BCIN-6594 | PASS |
| 3 | retrieval_03 | BCIN-3759 | 0.12 | 0.50 | 1.00 | BCIN-6594 | PASS |
| 4 | retrieval_04 | BCED-4238 | 0.50 | 1.00 | 0.50 | BCED-3620, BCED-4104, BCED-4471 | PASS |
| 5 | retrieval_05 | BCDA-3039 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 6 | retrieval_06 | BCDA-3032 | 0.00 | 0.00 | 0.00 | - | PASS |
| 7 | retrieval_07 | BCDA-3070 | 0.33 | 1.00 | 0.50 | BCDA-6709, BCVE-4222 | PASS |
| 8 | retrieval_08 | BCDA-7522 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 9 | retrieval_09 | BCVE-5670 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 10 | retrieval_10 | BCED-3541 | 0.20 | 0.50 | 0.50 | BCVE-4222 | PASS |
| 11 | retrieval_11 | BCFR-3071 | 0.00 | 0.00 | 0.00 | - | PASS |
| 12 | retrieval_12 | BCFR-3273 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 13 | retrieval_13 | BCEN-4386 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 14 | retrieval_14 | BCIN-6634 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 15 | retrieval_15 | BCVE-5178 | 0.00 | 0.00 | 0.00 | - | PASS |
| 16 | retrieval_16 | BCIN-5335 | 0.14 | 0.50 | 0.14 | BCIN-6535 | PASS |

## Passed Tests (10)

- **retrieval_01** (BCIN-6634): Modern Grid layout optimization — Fit to Container/Content experience improvement
  - Queries: ['Modern Grid layout optimization fit to container truncation cropping overlap sizing ellipsis', 'Modern Grid fit to content column width calculation values cut off resizing performance timeout', 'Modern Grid layout regression display errors missing content grid rendering crash stability']
  - Matched: ['BCIN-6560', 'BCIN-6594']
- **retrieval_02** (BCIN-6637): Modern Grid multi-form attribute support enhancement
  - Queries: ['Modern Grid multi-form attribute support in Library Web reports', 'Modern Grid attribute rendering truncation overlap missing content defects', 'Modern Grid attribute handling crash stability performance regression']
  - Matched: ['BCIN-6594']
- **retrieval_03** (BCIN-3759): Modern Grid outline state persistence after user manipulations
  - Queries: ['Library Web Modern Grid outline state persistence after end user manipulations', 'Modern Grid row grouping, expand collapse state, filter/sort, pagination regressions', 'Library Web Modern Grid outline state crash stability missing content after interaction']
  - Matched: ['BCIN-6594']
- **retrieval_04** (BCED-4238): Embed SDK parallel rendering support for incremental rendering
  - Queries: ['Embed SDK parallel rendering incremental rendering embedding workflow defects crashes stability', 'incremental rendering API lifecycle errors timeouts partial content missing display', 'Embed SDK embedding workflow concurrency race conditions performance regression server crash']
  - Matched: ['BCED-3620', 'BCED-4104', 'BCED-4471']
- **retrieval_06** (BCDA-3032): Dynamic date filter options in dashboard filter panel
  - Queries: ['Library Web dashboard filter panel dynamic date filter options authoring consumption', 'Library Web dashboard date filter configuration persistence truncation overlap missing options defects', 'dashboard filter panel date range picker crash stability performance timeout regression']
  - Matched: []
- **retrieval_07** (BCDA-3070): Dashboard TOC horizontal content panel display
  - Queries: ['Library Web Consumption dashboard TOC content panel horizontal layout truncation overlap', 'dashboard TOC panel horizontal scroll resize crash stability in Library Web', 'Library Web dashboard navigation TOC content panel regression missing items not visible']
  - Matched: ['BCDA-6709', 'BCVE-4222']
- **retrieval_10** (BCED-3541): Unify element icons in Dashboard for consistency
  - Queries: ['Dashboard elements icon rendering consistency Library Web truncation overlap visibility', 'Library Web dashboard icon set theming regression defects missing wrong icons', 'dashboard UI icon update crash stability rendering error Library Web']
  - Matched: ['BCVE-4222']
- **retrieval_11** (BCFR-3071): New wildcards for DB execution progress identification
  - Queries: ['Library Web dashboard execution progress wildcards logging and monitoring', 'dashboard query execution progress wildcards crash timeout hang stability issues', 'Library Web dashboard database execution tracking wildcards regression defects incorrect progress']
  - Matched: []
- **retrieval_15** (BCVE-5178): User-provided example: curved line smoothness setting
  - Queries: ['BCVE curved line visualization smoothness setting rendering defects truncation overlap display errors', 'BCVE chart engine curved line smoothness performance lag freeze timeout stability crash', 'BCVE line chart interpolation smoothing algorithm regressions axis scaling export rendering issues']
  - Matched: []
- **retrieval_16** (BCIN-5335): Cube-based report creation in Library Web
  - Queries: ['Library Web cube-based report creation workflow defects truncation crash timeout', 'Library Web cube report designer filter panel configuration persistence errors stability', 'Library Web cube engine execution performance regression hang server crash cube reports']
  - Matched: ['BCIN-6535']

## Failed Tests (6)

### retrieval_05 (BCDA-3039): Dashboard filter editing in paused mode for MSAS live connect

- **Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard
- **Rewritten Queries**: ['MSAS live connect dashboard paused mode filter editing crash stability', 'in-canvas selector edit mode MSAS live connect truncation overlap missing content', 'derived elements authoring mode MSAS live connect regression defects performance timeout']
- **Expected Issues**: []
- **Retrieved Issues**: ['BCFR-3267', 'BCFR-3253', 'BCDA-5692', 'BCEN-585', 'BCEN-390', 'BCEN-303']
- **Matched**: []
- **Missing**: []
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_08 (BCDA-7522): Maximize visualization in dashboard panel stack

- **Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard
- **Rewritten Queries**: ['Library Web dashboard panel expansion maximize visualization truncation overlap sizing crash', 'Library Web dashboard single panel full screen mode layout calculation error disappearing content', 'Library Web dashboard panel maximize feature regression performance lag freeze hang stability']
- **Expected Issues**: ['BCVE-6403']
- **Retrieved Issues**: ['BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCVE-465', 'BCDA-95', 'BCDA-2195', 'BCDA-2181']
- **Matched**: []
- **Missing**: ['BCVE-6403']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_09 (BCVE-5670): Visualization-level color palette for more chart types

- **Query**: Creating QA plan for BCVE-5670 Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series
- **Rewritten Queries**: ['Library Web visualization-level color palette support histogram boxplot sankey time series', 'color palette engine crash stability theme change histogram boxplot time series', 'Library Web histogram boxplot sankey time series color palette truncation missing colors rendering defects']
- **Expected Issues**: ['BCEN-4303', 'BCEN-4346', 'BCEN-4323']
- **Retrieved Issues**: ['BCIN-289', 'BCIN-278', 'BCED-1949', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']
- **Matched**: []
- **Missing**: ['BCEN-4303', 'BCEN-4323', 'BCEN-4346']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_12 (BCFR-3273): Derived metric relationship update tool for dashboard validation

- **Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation
- **Rewritten Queries**: ['derived metric relationships validation tool crashes stability in Library Web dashboards', 'Library Web dashboard derived metrics dependency update incorrect calculation validation failure truncation', 'regressions in derived metrics consistency, broken relationships, missing or invalid metrics in dashboards']
- **Expected Issues**: ['BCED-1559', 'BCED-1428']
- **Retrieved Issues**: ['BCVE-6403', 'BCFR-3267', 'BCFR-3253']
- **Matched**: []
- **Missing**: ['BCED-1428', 'BCED-1559']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_13 (BCEN-4386): Dashboard contextual link configuration for attributes and metrics

- **Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations
- **Rewritten Queries**: ['Library Web dashboard contextual link configuration on attributes and metrics', 'visualization attribute metric contextual link availability truncation missing not clickable', 'dashboard contextual link configuration crash stability regression enable disable links']
- **Expected Issues**: ['BCDA-6855']
- **Retrieved Issues**: ['BCDA-5736', 'BCIN-6594', 'BCIN-6560', 'BCEN-585', 'BCEN-390', 'BCEN-303']
- **Matched**: []
- **Missing**: ['BCDA-6855']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_14 (BCIN-6634): Cross-feature: Modern Grid export to Excel risk areas

- **Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?
- **Rewritten Queries**: ['Modern Grid Excel export fit to content truncation cropping sizing cut off ellipsis', 'Modern Grid Excel export iterator usage CDSSRWSectionModelIterator FindTag crash hang timeout stability', 'Modern Grid Excel export workflow regression defects missing rows columns values not visible']
- **Expected Issues**: ['BCVE-5836', 'BCVE-5784']
- **Retrieved Issues**: ['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560']
- **Matched**: []
- **Missing**: ['BCVE-5784', 'BCVE-5836']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

## Appendix: All Test Case Details

### 1. retrieval_01 — PASS

**Feature**: BCIN-6634
**Description**: Modern Grid layout optimization — Fit to Container/Content experience improvement
**Query**: Creating QA plan for BCIN-6634 Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior

**Rewritten Queries**: ['Modern Grid layout optimization fit to container truncation cropping overlap sizing ellipsis', 'Modern Grid fit to content column width calculation values cut off resizing performance timeout', 'Modern Grid layout regression display errors missing content grid rendering crash stability']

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

**Rewritten Queries**: ['Modern Grid multi-form attribute support in Library Web reports', 'Modern Grid attribute rendering truncation overlap missing content defects', 'Modern Grid attribute handling crash stability performance regression']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577']`
**Retrieved Issues**: `['BCED-3041', 'BCED-3033', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'compact-layout', 'visualization', 'grid', 'modern-ag-grid', 'accessibility']`

| Metric | Value |
|--------|-------|
| Precision | 0.125 |
| Recall | 0.500 |
| MRR | 0.143 |
| Artifacts | 3 |
| Matched | ['BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCIN-6560'] |

### 3. retrieval_03 — PASS

**Feature**: BCIN-3759
**Description**: Modern Grid outline state persistence after user manipulations
**Query**: Creating QA plan for BCIN-3759 Maintain Outline State After End User Manipulations for Modern Grid in Library Web

**Rewritten Queries**: ['Library Web Modern Grid outline state persistence after end user manipulations', 'Modern Grid row grouping, expand collapse state, filter/sort, pagination regressions', 'Library Web Modern Grid outline state crash stability missing content after interaction']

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

### 4. retrieval_04 — PASS

**Feature**: BCED-4238
**Description**: Embed SDK parallel rendering support for incremental rendering
**Query**: Creating QA plan for BCED-4238 Support parallel render for Embed SDK with incremental rendering in embedding workflow

**Rewritten Queries**: ['Embed SDK parallel rendering incremental rendering embedding workflow defects crashes stability', 'incremental rendering API lifecycle errors timeouts partial content missing display', 'Embed SDK embedding workflow concurrency race conditions performance regression server crash']

**Expected Issues**: `['BCED-4471', 'BCED-4104', 'BCED-3620']`
**Retrieved Issues**: `['BCED-3889', 'BCED-3620', 'BCED-3437', 'BCFR-3143', 'BCED-4471', 'BCED-4104']`
**Retrieved Categories**: `['embedding', 'native-sdk', 'performance', 'incremental-rendering', 'sdk', 'workflow']`

| Metric | Value |
|--------|-------|
| Precision | 0.500 |
| Recall | 1.000 |
| MRR | 0.500 |
| Artifacts | 3 |
| Matched | ['BCED-3620', 'BCED-4104', 'BCED-4471'] |
| Missing | [] |
| Extra | ['BCED-3437', 'BCED-3889', 'BCFR-3143'] |

### 5. retrieval_05 — FAIL

**Feature**: BCDA-3039
**Description**: Dashboard filter editing in paused mode for MSAS live connect
**Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard

**Rewritten Queries**: ['MSAS live connect dashboard paused mode filter editing crash stability', 'in-canvas selector edit mode MSAS live connect truncation overlap missing content', 'derived elements authoring mode MSAS live connect regression defects performance timeout']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCFR-3267', 'BCFR-3253', 'BCDA-5692', 'BCEN-585', 'BCEN-390', 'BCEN-303']`
**Retrieved Categories**: `['dashboards', 'live-connect', 'no-data', 'dashboard', 'filters', 'panels', 'stability', 'crash', 'dashboard-insight-integrity']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCDA-5692', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-3253', 'BCFR-3267'] |

### 6. retrieval_06 — PASS

**Feature**: BCDA-3032
**Description**: Dynamic date filter options in dashboard filter panel
**Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption

**Rewritten Queries**: ['Library Web dashboard filter panel dynamic date filter options authoring consumption', 'Library Web dashboard date filter configuration persistence truncation overlap missing options defects', 'dashboard filter panel date range picker crash stability performance timeout regression']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCIN-3856', 'BCED-1693', 'BCDA-5692', 'BCEN-2301']`
**Retrieved Categories**: `['library', 'filters', 'dashboard', 'panels', 'performance', 'dashboards']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCDA-5692', 'BCED-1693', 'BCEN-2301', 'BCIN-3856'] |

### 7. retrieval_07 — PASS

**Feature**: BCDA-3070
**Description**: Dashboard TOC horizontal content panel display
**Query**: Creating QA plan for BCDA-3070 Support display dashboard TOC content panel horizontally in Library Web Consumption

**Rewritten Queries**: ['Library Web Consumption dashboard TOC content panel horizontal layout truncation overlap', 'dashboard TOC panel horizontal scroll resize crash stability in Library Web', 'Library Web dashboard navigation TOC content panel regression missing items not visible']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCFR-229', 'BCVE-4222', 'BCED-3014', 'BCDA-6713', 'BCIN-5873', 'BCDA-6709']`
**Retrieved Categories**: `['dashboard', 'library', 'toc', 'ui', 'mobile', 'ios']`

| Metric | Value |
|--------|-------|
| Precision | 0.333 |
| Recall | 1.000 |
| MRR | 0.500 |
| Artifacts | 3 |
| Matched | ['BCDA-6709', 'BCVE-4222'] |
| Missing | [] |
| Extra | ['BCDA-6713', 'BCED-3014', 'BCFR-229', 'BCIN-5873'] |

### 8. retrieval_08 — FAIL

**Feature**: BCDA-7522
**Description**: Maximize visualization in dashboard panel stack
**Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard

**Rewritten Queries**: ['Library Web dashboard panel expansion maximize visualization truncation overlap sizing crash', 'Library Web dashboard single panel full screen mode layout calculation error disappearing content', 'Library Web dashboard panel maximize feature regression performance lag freeze hang stability']

**Expected Issues**: `['BCVE-6403']`
**Retrieved Issues**: `['BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCVE-465', 'BCDA-95', 'BCDA-2195', 'BCDA-2181']`
**Retrieved Categories**: `['visualization', 'grid', 'modern-ag-grid', 'layout', 'dashboards', 'freeform']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCVE-6403'] |
| Extra | ['BCDA-2181', 'BCDA-2195', 'BCDA-95', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCVE-465'] |

### 9. retrieval_09 — FAIL

**Feature**: BCVE-5670
**Description**: Visualization-level color palette for more chart types
**Query**: Creating QA plan for BCVE-5670 Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series

**Rewritten Queries**: ['Library Web visualization-level color palette support histogram boxplot sankey time series', 'color palette engine crash stability theme change histogram boxplot time series', 'Library Web histogram boxplot sankey time series color palette truncation missing colors rendering defects']

**Expected Issues**: `['BCEN-4303', 'BCEN-4346', 'BCEN-4323']`
**Retrieved Issues**: `['BCIN-289', 'BCIN-278', 'BCED-1949', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']`
**Retrieved Categories**: `['visualization', 'cross-platform', 'ios-web', 'color', 'state-management', 'grid', 'modern-ag-grid']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCEN-4303', 'BCEN-4323', 'BCEN-4346'] |
| Extra | ['BCED-1949', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-278', 'BCIN-289', 'BCIN-5272'] |

### 10. retrieval_10 — PASS

**Feature**: BCED-3541
**Description**: Unify element icons in Dashboard for consistency
**Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity

**Rewritten Queries**: ['Dashboard elements icon rendering consistency Library Web truncation overlap visibility', 'Library Web dashboard icon set theming regression defects missing wrong icons', 'dashboard UI icon update crash stability rendering error Library Web']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCFR-229', 'BCVE-4222', 'BCED-3014', 'BCDA-446', 'BCDA-4240']`
**Retrieved Categories**: `['dashboard', 'library', 'toc', 'ui', 'mobile']`

| Metric | Value |
|--------|-------|
| Precision | 0.200 |
| Recall | 0.500 |
| MRR | 0.500 |
| Artifacts | 3 |
| Matched | ['BCVE-4222'] |
| Missing | ['BCDA-6709'] |
| Extra | ['BCDA-4240', 'BCDA-446', 'BCED-3014', 'BCFR-229'] |

### 11. retrieval_11 — PASS

**Feature**: BCFR-3071
**Description**: New wildcards for DB execution progress identification
**Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard

**Rewritten Queries**: ['Library Web dashboard execution progress wildcards logging and monitoring', 'dashboard query execution progress wildcards crash timeout hang stability issues', 'Library Web dashboard database execution tracking wildcards regression defects incorrect progress']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCED-3063', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCFR-229']`
**Retrieved Categories**: `['visualization', 'grid', 'modern-grid-execution', 'stability', 'crash', 'dashboard-insight-integrity', 'dashboard', 'library', 'toc']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCED-3063', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-229'] |

### 12. retrieval_12 — FAIL

**Feature**: BCFR-3273
**Description**: Derived metric relationship update tool for dashboard validation
**Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation

**Rewritten Queries**: ['derived metric relationships validation tool crashes stability in Library Web dashboards', 'Library Web dashboard derived metrics dependency update incorrect calculation validation failure truncation', 'regressions in derived metrics consistency, broken relationships, missing or invalid metrics in dashboards']

**Expected Issues**: `['BCED-1559', 'BCED-1428']`
**Retrieved Issues**: `['BCVE-6403', 'BCFR-3267', 'BCFR-3253']`
**Retrieved Categories**: `['dashboards', 'freeform', 'stability', 'live-connect', 'no-data']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCED-1428', 'BCED-1559'] |
| Extra | ['BCFR-3253', 'BCFR-3267', 'BCVE-6403'] |

### 13. retrieval_13 — FAIL

**Feature**: BCEN-4386
**Description**: Dashboard contextual link configuration for attributes and metrics
**Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations

**Rewritten Queries**: ['Library Web dashboard contextual link configuration on attributes and metrics', 'visualization attribute metric contextual link availability truncation missing not clickable', 'dashboard contextual link configuration crash stability regression enable disable links']

**Expected Issues**: `['BCDA-6855']`
**Retrieved Issues**: `['BCDA-5736', 'BCIN-6594', 'BCIN-6560', 'BCEN-585', 'BCEN-390', 'BCEN-303']`
**Retrieved Categories**: `['library', 'navigation', 'contextual-linking', 'visualizations', 'modern-grid', 'accessibility', 'stability', 'crash', 'dashboard-insight-integrity']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCDA-6855'] |
| Extra | ['BCDA-5736', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCIN-6560', 'BCIN-6594'] |

### 14. retrieval_14 — FAIL

**Feature**: BCIN-6634
**Description**: Cross-feature: Modern Grid export to Excel risk areas
**Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?

**Rewritten Queries**: ['Modern Grid Excel export fit to content truncation cropping sizing cut off ellipsis', 'Modern Grid Excel export iterator usage CDSSRWSectionModelIterator FindTag crash hang timeout stability', 'Modern Grid Excel export workflow regression defects missing rows columns values not visible']

**Expected Issues**: `['BCVE-5836', 'BCVE-5784']`
**Retrieved Issues**: `['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560']`
**Retrieved Categories**: `['export', 'modern-grid', 'visualization', 'grid', 'modern-ag-grid', 'visualizations', 'accessibility']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCVE-5784', 'BCVE-5836'] |
| Extra | ['BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCIN-6560', 'BCIN-6594', 'BCVE-5613', 'BCVE-5619', 'BCVE-5633'] |

### 15. retrieval_15 — PASS

**Feature**: BCVE-5178
**Description**: User-provided example: curved line smoothness setting
**Query**: Creating QA plan for BCVE-5178 Support the smoothness setting of the curved line

**Rewritten Queries**: ['BCVE curved line visualization smoothness setting rendering defects truncation overlap display errors', 'BCVE chart engine curved line smoothness performance lag freeze timeout stability crash', 'BCVE line chart interpolation smoothing algorithm regressions axis scaling export rendering issues']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCVE-465', 'BCDA-95', 'BCIN-6594', 'BCIN-6560', 'BCFR-3143']`
**Retrieved Categories**: `['visualization', 'layout', 'visualizations', 'modern-grid', 'accessibility', 'performance', 'incremental-rendering']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCDA-95', 'BCFR-3143', 'BCIN-6560', 'BCIN-6594', 'BCVE-465'] |

### 16. retrieval_16 — PASS

**Feature**: BCIN-5335
**Description**: Cube-based report creation in Library Web
**Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web

**Rewritten Queries**: ['Library Web cube-based report creation workflow defects truncation crash timeout', 'Library Web cube report designer filter panel configuration persistence errors stability', 'Library Web cube engine execution performance regression hang server crash cube reports']

**Expected Issues**: `['BCIN-6567', 'BCIN-6535']`
**Retrieved Issues**: `['BCIN-6968', 'BCIN-6921', 'BCIN-6574', 'BCEN-4346', 'BCEN-4323', 'BCEN-4303', 'BCIN-6535']`
**Retrieved Categories**: `['library', 'reports', 'workflow', 'themes', 'palettes', 'performance', 'report-editor']`

| Metric | Value |
|--------|-------|
| Precision | 0.143 |
| Recall | 0.500 |
| MRR | 0.143 |
| Artifacts | 3 |
| Matched | ['BCIN-6535'] |
| Missing | ['BCIN-6567'] |
| Extra | ['BCEN-4303', 'BCEN-4323', 'BCEN-4346', 'BCIN-6574', 'BCIN-6921', 'BCIN-6968'] |
