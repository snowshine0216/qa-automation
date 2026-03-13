# QA Agent Retrieval - Evaluation Report

**Generated**: 2026-02-10T05:51:49.179857
**Model**: `azure/5.1`
**Execution Time**: 151.34s

## Executive Summary

- **Total Test Cases**: 16
- **Passed**: 12
- **Failed**: 4
- **Accuracy**: 75.0%

## Aggregate Metrics

| Metric | Value |
|--------|-------|
| **Avg Precision** | 0.087 |
| **Avg Recall** | 0.479 |
| **Avg MRR** | 0.225 |
| **Accuracy** | 75.0% |

## Per-Test-Case Summary

| # | Test ID | Feature | P | R | MRR | Matched | Status |
|---|---------|---------|---|---|-----|---------|--------|
| 1 | retrieval_01 | BCIN-6634 | 0.25 | 0.67 | 0.14 | BCIN-6560, BCIN-6594 | PASS |
| 2 | retrieval_02 | BCIN-6637 | 0.12 | 0.50 | 0.14 | BCIN-6594 | PASS |
| 3 | retrieval_03 | BCIN-3759 | 0.12 | 0.50 | 1.00 | BCIN-6594 | PASS |
| 4 | retrieval_04 | BCED-4238 | 0.15 | 1.00 | 0.50 | BCED-3620, BCED-4104, BCED-4471 | PASS |
| 5 | retrieval_05 | BCDA-3039 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 6 | retrieval_06 | BCDA-3032 | 0.00 | 0.00 | 0.00 | - | PASS |
| 7 | retrieval_07 | BCDA-3070 | 0.29 | 1.00 | 0.25 | BCDA-6709, BCVE-4222 | PASS |
| 8 | retrieval_08 | BCDA-7522 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 9 | retrieval_09 | BCVE-5670 | 0.14 | 1.00 | 0.05 | BCEN-4303, BCEN-4323, BCEN-4346 | PASS |
| 10 | retrieval_10 | BCED-3541 | 0.04 | 0.50 | 1.00 | BCVE-4222 | PASS |
| 11 | retrieval_11 | BCFR-3071 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 12 | retrieval_12 | BCFR-3273 | 0.09 | 1.00 | 0.33 | BCED-2018 | PASS |
| 13 | retrieval_13 | BCEN-4386 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 14 | retrieval_14 | BCIN-6634 | 0.14 | 1.00 | 0.09 | BCVE-5784, BCVE-5836 | PASS |
| 15 | retrieval_15 | BCVE-5178 | 0.00 | 0.00 | 0.00 | - | PASS |
| 16 | retrieval_16 | BCIN-5335 | 0.04 | 0.50 | 0.09 | BCIN-6535 | PASS |

## Passed Tests (12)

- **retrieval_01** (BCIN-6634): Modern Grid layout optimization — Fit to Container/Content experience improvement
  - Queries: ['Library Web Modern Grid layout optimization fit to container truncation cropping overlap cut-off ellipsis', 'Library Web Modern Grid column width calculation fit to content resizing sizing missing content display error', 'Library Web Modern Grid layout regression defects stability crash hang freeze rendering timeout']
  - Matched: ['BCIN-6560', 'BCIN-6594']
- **retrieval_02** (BCIN-6637): Modern Grid multi-form attribute support enhancement
  - Queries: ['Modern Grid multi-form attribute support behavior, truncation, overlap, missing content', 'Modern Grid multi-form attributes persistence, filter panel, edit mode defects', 'Modern Grid multi-form attribute crash, stability, rendering timeout, performance hang']
  - Matched: ['BCIN-6594']
- **retrieval_03** (BCIN-3759): Modern Grid outline state persistence after user manipulations
  - Queries: ['Library Web Modern Grid outline state persistence after end user manipulations', 'Modern Grid Library Web outline expand collapse regressions truncation overlap missing rows', 'Library Web Modern Grid outline state crash stability after interaction sorting filtering editing']
  - Matched: ['BCIN-6594']
- **retrieval_04** (BCED-4238): Embed SDK parallel rendering support for incremental rendering
  - Queries: ['Embed SDK parallel render embedding workflow stability crash timeout hang', 'Embed SDK incremental rendering API lifecycle errors missing content partial render', 'Library Web Embed SDK rendering performance regressions parallel rendering race condition']
  - Matched: ['BCED-3620', 'BCED-4104', 'BCED-4471']
- **retrieval_06** (BCDA-3032): Dynamic date filter options in dashboard filter panel
  - Queries: ['Library Web dashboard filter panel dynamic date filter options authoring consumption', 'date filter configuration persistence truncation overlap missing values crash timeout in Library Web dashboard', 'dashboard filter panel edit mode authoring mode date filter regression defects performance hang freeze']
  - Matched: []
- **retrieval_07** (BCDA-3070): Dashboard TOC horizontal content panel display
  - Queries: ['Library Web Consumption dashboard TOC content panel horizontal layout truncation overlap cropping ellipsis', 'Library Web dashboard TOC content panel horizontal scroll performance slow freeze hang crash', 'Library Web Consumption dashboard TOC orientation change vertical to horizontal regression defects missing content not visible']
  - Matched: ['BCDA-6709', 'BCVE-4222']
- **retrieval_09** (BCVE-5670): Visualization-level color palette for more chart types
  - Queries: ['Library Web visualization-level color palette support histogram boxplot sankey time series', 'visualization color palette crash theme engine stability Library Web charts', 'Library Web histogram boxplot sankey time series color palette truncation rendering missing colors']
  - Matched: ['BCEN-4303', 'BCEN-4323', 'BCEN-4346']
- **retrieval_10** (BCED-3541): Unify element icons in Dashboard for consistency
  - Queries: ['Library Web dashboard icon rendering consistency visibility display error truncation overlap', 'Library Web dashboard element icons theme change refresh missing icons disappearing not visible', 'Library Web dashboard icon set update regression crash stability performance hang freeze']
  - Matched: ['BCVE-4222']
- **retrieval_12** (BCFR-3273): Derived metric relationship update tool for dashboard validation
  - Queries: ['derived metric relationship update tool dashboard validation defects crashes', 'Library Web dashboard derived metrics dependency recalculation truncation missing values validation errors', 'derived metric configuration edit mode authoring mode propagation regression performance timeout hang']
  - Matched: ['BCED-2018']
- **retrieval_14** (BCIN-6634): Cross-feature: Modern Grid export to Excel risk areas
  - Queries: ['Modern Grid Excel export Fit to Content truncation cropping overlap sizing crash', 'Modern Grid Excel export iterator usage CDSSRWSectionModelIterator FindTag iterator crash stability', 'Modern Grid Excel export regression defects missing content values cut off timeout freeze hang']
  - Matched: ['BCVE-5784', 'BCVE-5836']
- **retrieval_15** (BCVE-5178): User-provided example: curved line smoothness setting
  - Queries: ['BCVE curved line smoothness setting rendering precision performance hang crash', 'Library Web chart engine curved line interpolation aliasing truncation visual defects', 'chart line smoothing configuration regression jagged line display error stability']
  - Matched: []
- **retrieval_16** (BCIN-5335): Cube-based report creation in Library Web
  - Queries: ['Library Web cube-based report creation workflow defects crashes regressions', 'Library Web cube report design mode filter panel configuration persistence issues', 'Library Web cube report execution performance timeout aggregation engine stability']
  - Matched: ['BCIN-6535']

## Failed Tests (4)

### retrieval_05 (BCDA-3039): Dashboard filter editing in paused mode for MSAS live connect

- **Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard
- **Rewritten Queries**: ['MSAS live connect dashboard filter editing paused mode edit/authoring mode stability crash issues', 'MSAS live connect dashboard in-canvas selector interaction truncation visibility not visible missing content defects', 'MSAS live connect dashboard derived elements creation editing calculation errors regression performance timeout freeze hang']
- **Expected Issues**: ['BCIN-6653', 'BCIN-6567']
- **Retrieved Issues**: ['BCFR-3267', 'BCFR-3253', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCDA-5692', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393', 'BCDA-7958', 'BCFR-3343', 'BCEN-2301']
- **Matched**: []
- **Missing**: ['BCIN-6567', 'BCIN-6653']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_08 (BCDA-7522): Maximize visualization in dashboard panel stack

- **Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard
- **Rewritten Queries**: ['Library Web dashboard panel expansion maximize visualization truncation overlap sizing issues', 'dashboard panel expansion maximize visualization crash stability freeze hang timeout', 'Library Web dashboard layout recalculation on panel maximize missing content not visible display error']
- **Expected Issues**: ['BCVE-6403']
- **Retrieved Issues**: ['BCVE-4222', 'BCED-3014', 'BCVE-465', 'BCDA-95', 'BCIN-289', 'BCIN-278', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCFR-229', 'BCDA-2195', 'BCDA-2181']
- **Matched**: []
- **Missing**: ['BCVE-6403']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_11 (BCFR-3071): New wildcards for DB execution progress identification

- **Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard
- **Rewritten Queries**: ['Library Web dashboard execution progress tracking wildcards defects regressions', 'database execution progress monitoring placeholders crash stability timeout hang in dashboards', 'dashboard runtime logging wildcards missing progress value truncation incorrect substitution']
- **Expected Issues**: ['BCFR-3267', 'BCFR-3253', 'BCFR-3351']
- **Retrieved Issues**: ['BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCED-3063', 'BCFR-229', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCFR-3343', 'BCDA-5654', 'BCDA-5836']
- **Matched**: []
- **Missing**: ['BCFR-3253', 'BCFR-3267', 'BCFR-3351']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_13 (BCEN-4386): Dashboard contextual link configuration for attributes and metrics

- **Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations
- **Rewritten Queries**: ['Library Web dashboard contextual link configuration on attributes and metrics', 'visualization attribute metric hyperlink availability truncation missing link defects', 'dashboard contextual link crash stability rendering error when toggling link availability']
- **Expected Issues**: ['BCDA-6855']
- **Retrieved Issues**: ['BCDA-5736', 'BCVE-4222', 'BCED-3014', 'BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCVE-465', 'BCDA-95', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCED-3909', 'BCED-2018', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408']
- **Matched**: []
- **Missing**: ['BCDA-6855']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

## Appendix: All Test Case Details

### 1. retrieval_01 — PASS

**Feature**: BCIN-6634
**Description**: Modern Grid layout optimization — Fit to Container/Content experience improvement
**Query**: Creating QA plan for BCIN-6634 Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior

**Rewritten Queries**: ['Library Web Modern Grid layout optimization fit to container truncation cropping overlap cut-off ellipsis', 'Library Web Modern Grid column width calculation fit to content resizing sizing missing content display error', 'Library Web Modern Grid layout regression defects stability crash hang freeze rendering timeout']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577', 'BCIN-6560']`
**Retrieved Issues**: `['BCED-3041', 'BCED-3033', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'compact-layout', 'visualization', 'grid', 'modern-ag-grid', 'accessibility']`

| Metric | Value |
|--------|-------|
| Precision | 0.250 |
| Recall | 0.667 |
| MRR | 0.143 |
| Artifacts | 9 |
| Matched | ['BCIN-6560', 'BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272'] |

### 2. retrieval_02 — PASS

**Feature**: BCIN-6637
**Description**: Modern Grid multi-form attribute support enhancement
**Query**: Creating QA plan for BCIN-6637 Enhance the multi-form attribute support in modern grid

**Rewritten Queries**: ['Modern Grid multi-form attribute support behavior, truncation, overlap, missing content', 'Modern Grid multi-form attributes persistence, filter panel, edit mode defects', 'Modern Grid multi-form attribute crash, stability, rendering timeout, performance hang']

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

**Rewritten Queries**: ['Library Web Modern Grid outline state persistence after end user manipulations', 'Modern Grid Library Web outline expand collapse regressions truncation overlap missing rows', 'Library Web Modern Grid outline state crash stability after interaction sorting filtering editing']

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

**Rewritten Queries**: ['Embed SDK parallel render embedding workflow stability crash timeout hang', 'Embed SDK incremental rendering API lifecycle errors missing content partial render', 'Library Web Embed SDK rendering performance regressions parallel rendering race condition']

**Expected Issues**: `['BCED-4471', 'BCED-4104', 'BCED-3620']`
**Retrieved Issues**: `['BCED-3889', 'BCED-3620', 'BCED-3437', 'BCED-4471', 'BCED-4104', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCFR-3143', 'BCVE-4222', 'BCED-3014']`
**Retrieved Categories**: `['embedding', 'native-sdk', 'sdk', 'workflow', 'stability', 'iserver-engine', 'multithreading-crash', 'performance', 'incremental-rendering', 'library', 'ui']`

| Metric | Value |
|--------|-------|
| Precision | 0.150 |
| Recall | 1.000 |
| MRR | 0.500 |
| Artifacts | 6 |
| Matched | ['BCED-3620', 'BCED-4104', 'BCED-4471'] |
| Missing | [] |
| Extra | ['BCED-3014', 'BCED-3437', 'BCED-3889', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCFR-3143', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-4222'] |

### 5. retrieval_05 — FAIL

**Feature**: BCDA-3039
**Description**: Dashboard filter editing in paused mode for MSAS live connect
**Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard

**Rewritten Queries**: ['MSAS live connect dashboard filter editing paused mode edit/authoring mode stability crash issues', 'MSAS live connect dashboard in-canvas selector interaction truncation visibility not visible missing content defects', 'MSAS live connect dashboard derived elements creation editing calculation errors regression performance timeout freeze hang']

**Expected Issues**: `['BCIN-6653', 'BCIN-6567']`
**Retrieved Issues**: `['BCFR-3267', 'BCFR-3253', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCDA-5692', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393', 'BCDA-7958', 'BCFR-3343', 'BCEN-2301']`
**Retrieved Categories**: `['dashboards', 'live-connect', 'no-data', 'stability', 'crash', 'dashboard-insight-integrity', 'dashboard', 'filters', 'panels', 'dossier', 'selection-layout-api', 'legacy-editor', 'compatibility', 'performance', 'mtdi']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 7 |
| Matched | [] |
| Missing | ['BCIN-6567', 'BCIN-6653'] |
| Extra | ['BCDA-5692', 'BCDA-7958', 'BCED-3049', 'BCEN-2301', 'BCEN-2393', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-2267', 'BCFR-3253', 'BCFR-3267', 'BCFR-3343', 'BCIN-3848'] |

### 6. retrieval_06 — PASS

**Feature**: BCDA-3032
**Description**: Dynamic date filter options in dashboard filter panel
**Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption

**Rewritten Queries**: ['Library Web dashboard filter panel dynamic date filter options authoring consumption', 'date filter configuration persistence truncation overlap missing values crash timeout in Library Web dashboard', 'dashboard filter panel edit mode authoring mode date filter regression defects performance hang freeze']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCIN-3856', 'BCED-1693', 'BCDA-5692', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393', 'BCFR-229', 'BCVE-4222', 'BCED-3014', 'BCEN-2301']`
**Retrieved Categories**: `['library', 'filters', 'dashboard', 'panels', 'dossier', 'selection-layout-api', 'toc', 'ui', 'performance', 'dashboards']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 6 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCDA-5692', 'BCED-1693', 'BCED-3014', 'BCED-3049', 'BCEN-2301', 'BCEN-2393', 'BCFR-2267', 'BCFR-229', 'BCIN-3848', 'BCIN-3856', 'BCVE-4222'] |

### 7. retrieval_07 — PASS

**Feature**: BCDA-3070
**Description**: Dashboard TOC horizontal content panel display
**Query**: Creating QA plan for BCDA-3070 Support display dashboard TOC content panel horizontally in Library Web Consumption

**Rewritten Queries**: ['Library Web Consumption dashboard TOC content panel horizontal layout truncation overlap cropping ellipsis', 'Library Web dashboard TOC content panel horizontal scroll performance slow freeze hang crash', 'Library Web Consumption dashboard TOC orientation change vertical to horizontal regression defects missing content not visible']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCFR-229', 'BCDA-6713', 'BCIN-5873', 'BCDA-6709', 'BCVE-4222', 'BCED-3014', 'BCEN-2301']`
**Retrieved Categories**: `['dashboard', 'library', 'toc', 'mobile', 'ios', 'ui', 'performance', 'dashboards', 'filters']`

| Metric | Value |
|--------|-------|
| Precision | 0.286 |
| Recall | 1.000 |
| MRR | 0.250 |
| Artifacts | 4 |
| Matched | ['BCDA-6709', 'BCVE-4222'] |
| Missing | [] |
| Extra | ['BCDA-6713', 'BCED-3014', 'BCEN-2301', 'BCFR-229', 'BCIN-5873'] |

### 8. retrieval_08 — FAIL

**Feature**: BCDA-7522
**Description**: Maximize visualization in dashboard panel stack
**Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard

**Rewritten Queries**: ['Library Web dashboard panel expansion maximize visualization truncation overlap sizing issues', 'dashboard panel expansion maximize visualization crash stability freeze hang timeout', 'Library Web dashboard layout recalculation on panel maximize missing content not visible display error']

**Expected Issues**: `['BCVE-6403']`
**Retrieved Issues**: `['BCVE-4222', 'BCED-3014', 'BCVE-465', 'BCDA-95', 'BCIN-289', 'BCIN-278', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCFR-229', 'BCDA-2195', 'BCDA-2181']`
**Retrieved Categories**: `['library', 'ui', 'visualization', 'layout', 'cross-platform', 'ios-web', 'stability', 'crash', 'dashboard-insight-integrity', 'iserver-engine', 'multithreading-crash', 'dashboard', 'toc', 'dashboards', 'freeform']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 7 |
| Matched | [] |
| Missing | ['BCVE-6403'] |
| Extra | ['BCDA-2181', 'BCDA-2195', 'BCDA-95', 'BCED-3014', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-2091', 'BCFR-2200', 'BCFR-229', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCIN-278', 'BCIN-289', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-4222', 'BCVE-465'] |

### 9. retrieval_09 — PASS

**Feature**: BCVE-5670
**Description**: Visualization-level color palette for more chart types
**Query**: Creating QA plan for BCVE-5670 Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series

**Rewritten Queries**: ['Library Web visualization-level color palette support histogram boxplot sankey time series', 'visualization color palette crash theme engine stability Library Web charts', 'Library Web histogram boxplot sankey time series color palette truncation rendering missing colors']

**Expected Issues**: `['BCEN-4303', 'BCEN-4346', 'BCEN-4323']`
**Retrieved Issues**: `['BCIN-289', 'BCIN-278', 'BCED-1949', 'BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCEN-4346', 'BCEN-4323', 'BCEN-4303']`
**Retrieved Categories**: `['visualization', 'cross-platform', 'ios-web', 'color', 'state-management', 'library', 'web', 'stability', 'iserver-engine', 'multithreading-crash', 'reports', 'themes', 'palettes']`

| Metric | Value |
|--------|-------|
| Precision | 0.136 |
| Recall | 1.000 |
| MRR | 0.050 |
| Artifacts | 5 |
| Matched | ['BCEN-4303', 'BCEN-4323', 'BCEN-4346'] |
| Missing | [] |
| Extra | ['BCED-1949', 'BCED-2927', 'BCEN-1479', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCIN-278', 'BCIN-289', 'BCVE-2002', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-5106'] |

### 10. retrieval_10 — PASS

**Feature**: BCED-3541
**Description**: Unify element icons in Dashboard for consistency
**Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity

**Rewritten Queries**: ['Library Web dashboard icon rendering consistency visibility display error truncation overlap', 'Library Web dashboard element icons theme change refresh missing icons disappearing not visible', 'Library Web dashboard icon set update regression crash stability performance hang freeze']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCVE-4222', 'BCED-3014', 'BCFR-229', 'BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCDA-6848', 'BCVE-5254', 'BCED-3869', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408']`
**Retrieved Categories**: `['library', 'ui', 'dashboard', 'toc', 'web', 'accessibility', 'a11y', 'stability', 'crash', 'dashboard-insight-integrity', 'iserver-engine', 'multithreading-crash']`

| Metric | Value |
|--------|-------|
| Precision | 0.040 |
| Recall | 0.500 |
| MRR | 1.000 |
| Artifacts | 7 |
| Matched | ['BCVE-4222'] |
| Missing | ['BCDA-6709'] |
| Extra | ['BCDA-6848', 'BCED-2927', 'BCED-3014', 'BCED-3869', 'BCEN-1479', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-2091', 'BCFR-2200', 'BCFR-229', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCVE-2002', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-5106', 'BCVE-5254'] |

### 11. retrieval_11 — FAIL

**Feature**: BCFR-3071
**Description**: New wildcards for DB execution progress identification
**Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard

**Rewritten Queries**: ['Library Web dashboard execution progress tracking wildcards defects regressions', 'database execution progress monitoring placeholders crash stability timeout hang in dashboards', 'dashboard runtime logging wildcards missing progress value truncation incorrect substitution']

**Expected Issues**: `['BCFR-3267', 'BCFR-3253', 'BCFR-3351']`
**Retrieved Issues**: `['BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCED-3063', 'BCFR-229', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCFR-3343', 'BCDA-5654', 'BCDA-5836']`
**Retrieved Categories**: `['library', 'web', 'visualization', 'grid', 'modern-grid-execution', 'dashboard', 'toc', 'stability', 'crash', 'dashboard-insight-integrity', 'iserver-engine', 'multithreading-crash', 'logging', 'performance', 'mtdi', 'filters', 'search-box']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 8 |
| Matched | [] |
| Missing | ['BCFR-3253', 'BCFR-3267', 'BCFR-3351'] |
| Extra | ['BCDA-5654', 'BCDA-5836', 'BCED-2927', 'BCED-3063', 'BCEN-1479', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-2091', 'BCFR-2200', 'BCFR-229', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCFR-3343', 'BCVE-2002', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-5106'] |

### 12. retrieval_12 — PASS

**Feature**: BCFR-3273
**Description**: Derived metric relationship update tool for dashboard validation
**Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation

**Rewritten Queries**: ['derived metric relationship update tool dashboard validation defects crashes', 'Library Web dashboard derived metrics dependency recalculation truncation missing values validation errors', 'derived metric configuration edit mode authoring mode propagation regression performance timeout hang']

**Expected Issues**: `['BCED-2018']`
**Retrieved Issues**: `['BCFR-3343', 'BCED-3909', 'BCED-2018', 'BCED-1559', 'BCED-1428', 'BCIN-2101', 'BCFR-229', 'BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479']`
**Retrieved Categories**: `['dashboard', 'performance', 'mtdi', 'workstation', 'metric-editor', 'level-editor', 'metrics', 'editor', 'library', 'analytics', 'totals', 'toc', 'web']`

| Metric | Value |
|--------|-------|
| Precision | 0.091 |
| Recall | 1.000 |
| MRR | 0.333 |
| Artifacts | 6 |
| Matched | ['BCED-2018'] |
| Missing | [] |
| Extra | ['BCED-1428', 'BCED-1559', 'BCED-2927', 'BCED-3909', 'BCEN-1479', 'BCFR-229', 'BCFR-3343', 'BCIN-2101', 'BCVE-2002', 'BCVE-5106'] |

### 13. retrieval_13 — FAIL

**Feature**: BCEN-4386
**Description**: Dashboard contextual link configuration for attributes and metrics
**Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations

**Rewritten Queries**: ['Library Web dashboard contextual link configuration on attributes and metrics', 'visualization attribute metric hyperlink availability truncation missing link defects', 'dashboard contextual link crash stability rendering error when toggling link availability']

**Expected Issues**: `['BCDA-6855']`
**Retrieved Issues**: `['BCDA-5736', 'BCVE-4222', 'BCED-3014', 'BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCVE-465', 'BCDA-95', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCED-3909', 'BCED-2018', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408']`
**Retrieved Categories**: `['library', 'navigation', 'contextual-linking', 'ui', 'web', 'visualization', 'layout', 'grid', 'modern-ag-grid', 'workstation', 'metric-editor', 'level-editor', 'stability', 'crash', 'dashboard-insight-integrity', 'iserver-engine', 'multithreading-crash']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 9 |
| Matched | [] |
| Missing | ['BCDA-6855'] |
| Extra | ['BCDA-5736', 'BCDA-95', 'BCED-2018', 'BCED-2927', 'BCED-3014', 'BCED-3067', 'BCED-3100', 'BCED-3909', 'BCEN-1479', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-303', 'BCEN-360', 'BCEN-390', 'BCEN-585', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCIN-5272', 'BCVE-2002', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-4222', 'BCVE-465', 'BCVE-5106'] |

### 14. retrieval_14 — PASS

**Feature**: BCIN-6634
**Description**: Cross-feature: Modern Grid export to Excel risk areas
**Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?

**Rewritten Queries**: ['Modern Grid Excel export Fit to Content truncation cropping overlap sizing crash', 'Modern Grid Excel export iterator usage CDSSRWSectionModelIterator FindTag iterator crash stability', 'Modern Grid Excel export regression defects missing content values cut off timeout freeze hang']

**Expected Issues**: `['BCVE-5836', 'BCVE-5784']`
**Retrieved Issues**: `['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCVE-3343', 'BCFR-3351', 'BCEN-4399', 'BCVE-5836', 'BCVE-5784', 'BCIN-6594', 'BCIN-6560']`
**Retrieved Categories**: `['export', 'modern-grid', 'visualization', 'grid', 'modern-ag-grid', 'dossier', 'excel', 'server', 'engine', 'stability', 'visualizations', 'accessibility']`

| Metric | Value |
|--------|-------|
| Precision | 0.143 |
| Recall | 1.000 |
| MRR | 0.091 |
| Artifacts | 5 |
| Matched | ['BCVE-5784', 'BCVE-5836'] |
| Missing | [] |
| Extra | ['BCED-3067', 'BCED-3100', 'BCEN-360', 'BCEN-4399', 'BCFR-3351', 'BCIN-5272', 'BCIN-6560', 'BCIN-6594', 'BCVE-3343', 'BCVE-5613', 'BCVE-5619', 'BCVE-5633'] |

### 15. retrieval_15 — PASS

**Feature**: BCVE-5178
**Description**: User-provided example: curved line smoothness setting
**Query**: Creating QA plan for BCVE-5178 Support the smoothness setting of the curved line

**Rewritten Queries**: ['BCVE curved line smoothness setting rendering precision performance hang crash', 'Library Web chart engine curved line interpolation aliasing truncation visual defects', 'chart line smoothing configuration regression jagged line display error stability']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCFR-3143', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCEN-2301', 'BCVE-4222', 'BCED-3014', 'BCIN-2101', 'BCIN-289', 'BCIN-278', 'BCED-98', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCIN-5296']`
**Retrieved Categories**: `['performance', 'incremental-rendering', 'stability', 'iserver-engine', 'multithreading-crash', 'dashboards', 'filters', 'library', 'ui', 'analytics', 'totals', 'visualization', 'cross-platform', 'ios-web', 'configuration', 'locale', 'formatting', 'crash', 'dashboard-insight-integrity', 'localization', 'ui-text']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 9 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCED-3014', 'BCED-98', 'BCEN-2301', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCFR-3143', 'BCIN-2101', 'BCIN-278', 'BCIN-289', 'BCIN-5296', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-4222'] |

### 16. retrieval_16 — PASS

**Feature**: BCIN-5335
**Description**: Cube-based report creation in Library Web
**Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web

**Rewritten Queries**: ['Library Web cube-based report creation workflow defects crashes regressions', 'Library Web cube report design mode filter panel configuration persistence issues', 'Library Web cube report execution performance timeout aggregation engine stability']

**Expected Issues**: `['BCIN-6567', 'BCIN-6535']`
**Retrieved Issues**: `['BCIN-6968', 'BCIN-6921', 'BCIN-6574', 'BCEN-4346', 'BCEN-4323', 'BCEN-4303', 'BCDA-7450', 'BCIN-3856', 'BCED-1693', 'BCEN-2301', 'BCIN-6535', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408']`
**Retrieved Categories**: `['library', 'reports', 'workflow', 'themes', 'palettes', 'search', 'progressive', 'cube', 'filters', 'performance', 'dashboards', 'report-editor', 'stability', 'iserver-engine', 'multithreading-crash']`

| Metric | Value |
|--------|-------|
| Precision | 0.043 |
| Recall | 0.500 |
| MRR | 0.091 |
| Artifacts | 7 |
| Matched | ['BCIN-6535'] |
| Missing | ['BCIN-6567'] |
| Extra | ['BCDA-7450', 'BCED-1693', 'BCEN-2301', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-4303', 'BCEN-4323', 'BCEN-4346', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCIN-3856', 'BCIN-6574', 'BCIN-6921', 'BCIN-6968', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962'] |
