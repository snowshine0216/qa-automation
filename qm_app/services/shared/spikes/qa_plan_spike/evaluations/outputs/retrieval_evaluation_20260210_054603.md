# QA Agent Retrieval - Evaluation Report

**Generated**: 2026-02-10T05:43:24.286499
**Model**: `azure/5.1`
**Execution Time**: 159.62s

## Executive Summary

- **Total Test Cases**: 16
- **Passed**: 13
- **Failed**: 3
- **Accuracy**: 81.2%

## Aggregate Metrics

| Metric | Value |
|--------|-------|
| **Avg Precision** | 0.110 |
| **Avg Recall** | 0.573 |
| **Avg MRR** | 0.257 |
| **Accuracy** | 81.2% |

## Per-Test-Case Summary

| # | Test ID | Feature | P | R | MRR | Matched | Status |
|---|---------|---------|---|---|-----|---------|--------|
| 1 | retrieval_01 | BCIN-6634 | 0.22 | 0.67 | 0.14 | BCIN-6560, BCIN-6594 | PASS |
| 2 | retrieval_02 | BCIN-6637 | 0.12 | 0.50 | 0.33 | BCIN-6594 | PASS |
| 3 | retrieval_03 | BCIN-3759 | 0.12 | 0.50 | 1.00 | BCIN-6594 | PASS |
| 4 | retrieval_04 | BCED-4238 | 0.33 | 1.00 | 0.50 | BCED-3620, BCED-4104, BCED-4471 | PASS |
| 5 | retrieval_05 | BCDA-3039 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 6 | retrieval_06 | BCDA-3032 | 0.00 | 0.00 | 0.00 | - | PASS |
| 7 | retrieval_07 | BCDA-3070 | 0.25 | 1.00 | 0.50 | BCDA-6709, BCVE-4222 | PASS |
| 8 | retrieval_08 | BCDA-7522 | 0.04 | 1.00 | 0.08 | BCVE-6403 | PASS |
| 9 | retrieval_09 | BCVE-5670 | 0.30 | 1.00 | 0.25 | BCEN-4303, BCEN-4323, BCEN-4346 | PASS |
| 10 | retrieval_10 | BCED-3541 | 0.11 | 1.00 | 1.00 | BCDA-6709, BCVE-4222 | PASS |
| 11 | retrieval_11 | BCFR-3071 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 12 | retrieval_12 | BCFR-3273 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 13 | retrieval_13 | BCEN-4386 | 0.08 | 1.00 | 0.08 | BCDA-6855 | PASS |
| 14 | retrieval_14 | BCIN-6634 | 0.14 | 1.00 | 0.08 | BCVE-5784, BCVE-5836 | PASS |
| 15 | retrieval_15 | BCVE-5178 | 0.00 | 0.00 | 0.00 | - | PASS |
| 16 | retrieval_16 | BCIN-5335 | 0.04 | 0.50 | 0.14 | BCIN-6535 | PASS |

## Passed Tests (13)

- **retrieval_01** (BCIN-6634): Modern Grid layout optimization — Fit to Container/Content experience improvement
  - Queries: ['Modern Grid layout optimization fit to container truncation cropping overlap sizing ellipsis', 'Modern Grid fit to content column width calculation values cut off performance timeout slow rendering', 'Modern Grid layout regression cut-offs crash stability missing content display error']
  - Matched: ['BCIN-6560', 'BCIN-6594']
- **retrieval_02** (BCIN-6637): Modern Grid multi-form attribute support enhancement
  - Queries: ['Modern Grid multi-form attribute support behavior Library Web grid', 'Modern Grid attribute rendering truncation overlap missing content defects', 'Modern Grid multi-form attribute crash stability performance timeout hang']
  - Matched: ['BCIN-6594']
- **retrieval_03** (BCIN-3759): Modern Grid outline state persistence after user manipulations
  - Queries: ['Library Web Modern Grid outline state persistence after user expand collapse', 'Library Web Modern Grid row grouping, hierarchy, outline level regression truncation overlap missing rows', 'Library Web Modern Grid outline state save restore crash stability after end user manipulations']
  - Matched: ['BCIN-6594']
- **retrieval_04** (BCED-4238): Embed SDK parallel rendering support for incremental rendering
  - Queries: ['Embed SDK parallel render incremental rendering embedding workflow crashes stability timeouts', 'incremental rendering API lifecycle errors partial load missing content Embed SDK', 'BCED-4238 Embed SDK parallel rendering performance regressions race conditions concurrency issues']
  - Matched: ['BCED-3620', 'BCED-4104', 'BCED-4471']
- **retrieval_06** (BCDA-3032): Dynamic date filter options in dashboard filter panel
  - Queries: ['BCDA dashboard filter panel dynamic date filter authoring and consumption', 'dashboard date filter panel truncation overlap missing options regression', 'dashboard filter panel date range selection crash stability performance timeout']
  - Matched: []
- **retrieval_07** (BCDA-3070): Dashboard TOC horizontal content panel display
  - Queries: ['Library Web Consumption dashboard TOC content panel horizontal layout truncation overlap sizing issues', 'Library Web dashboard TOC content panel rendering performance lag freeze hang defects', 'Library Web dashboard TOC content panel horizontal mode crash stability navigation regression']
  - Matched: ['BCDA-6709', 'BCVE-4222']
- **retrieval_08** (BCDA-7522): Maximize visualization in dashboard panel stack
  - Queries: ['Library Web dashboard panel maximize visualization expansion truncation overlap sizing errors', 'panel expansion crash stability server error when maximizing visualization to full dashboard', 'Library Web dashboard layout recalculation when panel expanded missing content not visible disappearing widgets']
  - Matched: ['BCVE-6403']
- **retrieval_09** (BCVE-5670): Visualization-level color palette for more chart types
  - Queries: ['visualization-level color palette support in Library Web histograms boxplots sankey time series', 'chart color palette crash stability theme engine regression Library Web visualizations', 'Library Web histogram boxplot sankey time series color rendering truncation missing colors wrong legend']
  - Matched: ['BCEN-4303', 'BCEN-4323', 'BCEN-4346']
- **retrieval_10** (BCED-3541): Unify element icons in Dashboard for consistency
  - Queries: ['Library Web dashboard icon rendering consistency truncation overlap visibility issues', 'Library Web dashboard toolbar and element icons theme engine crash stability', 'Library Web dashboard UI icon set regression after visual refresh or rebranding']
  - Matched: ['BCDA-6709', 'BCVE-4222']
- **retrieval_13** (BCEN-4386): Dashboard contextual link configuration for attributes and metrics
  - Queries: ['Library Web dashboard contextual link configuration on attributes and metrics', 'visualization hyperlink context menu availability truncation missing link defects', 'dashboard contextual link configuration crash stability regression when toggling links']
  - Matched: ['BCDA-6855']
- **retrieval_14** (BCIN-6634): Cross-feature: Modern Grid export to Excel risk areas
  - Queries: ['Modern Grid Excel export fit to content truncation cropping cut off sizing ellipsis', 'Modern Grid Excel export iterator usage CDSSRWSectionModelIterator FindTag iterator crash stability', 'Modern Grid Excel export workflow defects crashes timeouts hang regression missing content']
  - Matched: ['BCVE-5784', 'BCVE-5836']
- **retrieval_15** (BCVE-5178): User-provided example: curved line smoothness setting
  - Queries: ['BCVE curved line chart smoothness setting rendering truncation overlap crash', 'Library Web visualization engine line chart spline smoothing performance lag freeze timeout', 'BCVE chart property panel curved line smoothness edit mode persistence regression']
  - Matched: []
- **retrieval_16** (BCIN-5335): Cube-based report creation in Library Web
  - Queries: ['Library Web cube-based report creation workflow defects truncation crash timeout', 'Library Web cube report designer authoring mode filter panel persistence regression', 'Library Web cube engine execution stability server crash slow query aggregation']
  - Matched: ['BCIN-6535']

## Failed Tests (3)

### retrieval_05 (BCDA-3039): Dashboard filter editing in paused mode for MSAS live connect

- **Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard
- **Rewritten Queries**: ['MSAS live connect dashboard paused mode filter editing crash stability', 'in-canvas selector edit mode MSAS live connect truncation overlap missing content', 'derived elements authoring mode MSAS live connect calculation error regression performance hang']
- **Expected Issues**: ['BCIN-6653', 'BCIN-6567']
- **Retrieved Issues**: ['BCFR-3267', 'BCFR-3253', 'BCDA-5692', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCDA-7958', 'BCIN-6594', 'BCIN-6560', 'BCIN-6535']
- **Matched**: []
- **Missing**: ['BCIN-6567', 'BCIN-6653']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_11 (BCFR-3071): New wildcards for DB execution progress identification

- **Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard
- **Rewritten Queries**: ['Library Web dashboard execution progress wildcards DB query monitoring', 'dashboard database execution progress indicators truncation timeout lag freeze crash', 'wildcard parameter parsing in Library Web dashboard SQL errors stability']
- **Expected Issues**: ['BCFR-3267', 'BCFR-3253', 'BCFR-3351']
- **Retrieved Issues**: ['BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCFR-229', 'BCED-3063', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCIN-2101']
- **Matched**: []
- **Missing**: ['BCFR-3253', 'BCFR-3267', 'BCFR-3351']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_12 (BCFR-3273): Derived metric relationship update tool for dashboard validation

- **Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation
- **Rewritten Queries**: ['derived metric relationship updater tool validation Library Web dashboards', 'derived metrics dependency graph recalculation crash stability validation errors', 'dashboard metric validation missing dependency invalid formula regressions Library Web']
- **Expected Issues**: ['BCED-2018']
- **Retrieved Issues**: ['BCED-1559', 'BCED-1428', 'BCIN-2101', 'BCIN-194', 'BCFR-3343', 'BCDA-7655', 'BCDA-2237', 'BCDA-2235', 'BCDA-6096', 'BCDA-2198', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408']
- **Matched**: []
- **Missing**: ['BCED-2018']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

## Appendix: All Test Case Details

### 1. retrieval_01 — PASS

**Feature**: BCIN-6634
**Description**: Modern Grid layout optimization — Fit to Container/Content experience improvement
**Query**: Creating QA plan for BCIN-6634 Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior

**Rewritten Queries**: ['Modern Grid layout optimization fit to container truncation cropping overlap sizing ellipsis', 'Modern Grid fit to content column width calculation values cut off performance timeout slow rendering', 'Modern Grid layout regression cut-offs crash stability missing content display error']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577', 'BCIN-6560']`
**Retrieved Issues**: `['BCED-3041', 'BCED-3033', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560', 'BCED-3063']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'compact-layout', 'visualization', 'grid', 'modern-ag-grid', 'accessibility', 'modern-grid-execution']`

| Metric | Value |
|--------|-------|
| Precision | 0.222 |
| Recall | 0.667 |
| MRR | 0.143 |
| Artifacts | 4 |
| Matched | ['BCIN-6560', 'BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3063', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272'] |

### 2. retrieval_02 — PASS

**Feature**: BCIN-6637
**Description**: Modern Grid multi-form attribute support enhancement
**Query**: Creating QA plan for BCIN-6637 Enhance the multi-form attribute support in modern grid

**Rewritten Queries**: ['Modern Grid multi-form attribute support behavior Library Web grid', 'Modern Grid attribute rendering truncation overlap missing content defects', 'Modern Grid multi-form attribute crash stability performance timeout hang']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577']`
**Retrieved Issues**: `['BCED-3041', 'BCED-3033', 'BCIN-6594', 'BCIN-6560', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'compact-layout', 'accessibility', 'visualization', 'grid', 'modern-ag-grid']`

| Metric | Value |
|--------|-------|
| Precision | 0.125 |
| Recall | 0.500 |
| MRR | 0.333 |
| Artifacts | 3 |
| Matched | ['BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCIN-6560'] |

### 3. retrieval_03 — PASS

**Feature**: BCIN-3759
**Description**: Modern Grid outline state persistence after user manipulations
**Query**: Creating QA plan for BCIN-3759 Maintain Outline State After End User Manipulations for Modern Grid in Library Web

**Rewritten Queries**: ['Library Web Modern Grid outline state persistence after user expand collapse', 'Library Web Modern Grid row grouping, hierarchy, outline level regression truncation overlap missing rows', 'Library Web Modern Grid outline state save restore crash stability after end user manipulations']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577']`
**Retrieved Issues**: `['BCIN-6594', 'BCIN-6560', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCED-3041', 'BCED-3033']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'accessibility', 'visualization', 'grid', 'modern-ag-grid', 'compact-layout']`

| Metric | Value |
|--------|-------|
| Precision | 0.125 |
| Recall | 0.500 |
| MRR | 1.000 |
| Artifacts | 9 |
| Matched | ['BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCIN-6560'] |

### 4. retrieval_04 — PASS

**Feature**: BCED-4238
**Description**: Embed SDK parallel rendering support for incremental rendering
**Query**: Creating QA plan for BCED-4238 Support parallel render for Embed SDK with incremental rendering in embedding workflow

**Rewritten Queries**: ['Embed SDK parallel render incremental rendering embedding workflow crashes stability timeouts', 'incremental rendering API lifecycle errors partial load missing content Embed SDK', 'BCED-4238 Embed SDK parallel rendering performance regressions race conditions concurrency issues']

**Expected Issues**: `['BCED-4471', 'BCED-4104', 'BCED-3620']`
**Retrieved Issues**: `['BCED-3889', 'BCED-3620', 'BCED-3437', 'BCFR-3143', 'BCED-4471', 'BCED-4104', 'BCFR-2717', 'BCFR-2542', 'BCFR-2583']`
**Retrieved Categories**: `['embedding', 'native-sdk', 'performance', 'incremental-rendering', 'sdk', 'workflow', 'server', 'concurrency']`

| Metric | Value |
|--------|-------|
| Precision | 0.333 |
| Recall | 1.000 |
| MRR | 0.500 |
| Artifacts | 4 |
| Matched | ['BCED-3620', 'BCED-4104', 'BCED-4471'] |
| Missing | [] |
| Extra | ['BCED-3437', 'BCED-3889', 'BCFR-2542', 'BCFR-2583', 'BCFR-2717', 'BCFR-3143'] |

### 5. retrieval_05 — FAIL

**Feature**: BCDA-3039
**Description**: Dashboard filter editing in paused mode for MSAS live connect
**Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard

**Rewritten Queries**: ['MSAS live connect dashboard paused mode filter editing crash stability', 'in-canvas selector edit mode MSAS live connect truncation overlap missing content', 'derived elements authoring mode MSAS live connect calculation error regression performance hang']

**Expected Issues**: `['BCIN-6653', 'BCIN-6567']`
**Retrieved Issues**: `['BCFR-3267', 'BCFR-3253', 'BCDA-5692', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCDA-7958', 'BCIN-6594', 'BCIN-6560', 'BCIN-6535']`
**Retrieved Categories**: `['dashboards', 'live-connect', 'no-data', 'dashboard', 'filters', 'panels', 'stability', 'crash', 'dashboard-insight-integrity', 'legacy-editor', 'compatibility', 'visualizations', 'modern-grid', 'accessibility', 'performance', 'report-editor']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 9 |
| Matched | [] |
| Missing | ['BCIN-6567', 'BCIN-6653'] |
| Extra | ['BCDA-5692', 'BCDA-7958', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-3253', 'BCFR-3267', 'BCIN-6535', 'BCIN-6560', 'BCIN-6594'] |

### 6. retrieval_06 — PASS

**Feature**: BCDA-3032
**Description**: Dynamic date filter options in dashboard filter panel
**Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption

**Rewritten Queries**: ['BCDA dashboard filter panel dynamic date filter authoring and consumption', 'dashboard date filter panel truncation overlap missing options regression', 'dashboard filter panel date range selection crash stability performance timeout']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCDA-5692', 'BCEN-2301', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393', 'BCDA-5654', 'BCDA-5836']`
**Retrieved Categories**: `['dashboard', 'filters', 'panels', 'performance', 'dashboards', 'dossier', 'selection-layout-api', 'search-box']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 4 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCDA-5654', 'BCDA-5692', 'BCDA-5836', 'BCED-3049', 'BCEN-2301', 'BCEN-2393', 'BCFR-2267', 'BCIN-3848'] |

### 7. retrieval_07 — PASS

**Feature**: BCDA-3070
**Description**: Dashboard TOC horizontal content panel display
**Query**: Creating QA plan for BCDA-3070 Support display dashboard TOC content panel horizontally in Library Web Consumption

**Rewritten Queries**: ['Library Web Consumption dashboard TOC content panel horizontal layout truncation overlap sizing issues', 'Library Web dashboard TOC content panel rendering performance lag freeze hang defects', 'Library Web dashboard TOC content panel horizontal mode crash stability navigation regression']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCFR-229', 'BCVE-4222', 'BCED-3014', 'BCDA-6713', 'BCIN-5873', 'BCDA-6709', 'BCEN-2301', 'BCDA-5736']`
**Retrieved Categories**: `['dashboard', 'library', 'toc', 'ui', 'mobile', 'ios', 'performance', 'dashboards', 'filters', 'navigation', 'contextual-linking']`

| Metric | Value |
|--------|-------|
| Precision | 0.250 |
| Recall | 1.000 |
| MRR | 0.500 |
| Artifacts | 5 |
| Matched | ['BCDA-6709', 'BCVE-4222'] |
| Missing | [] |
| Extra | ['BCDA-5736', 'BCDA-6713', 'BCED-3014', 'BCEN-2301', 'BCFR-229', 'BCIN-5873'] |

### 8. retrieval_08 — PASS

**Feature**: BCDA-7522
**Description**: Maximize visualization in dashboard panel stack
**Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard

**Rewritten Queries**: ['Library Web dashboard panel maximize visualization expansion truncation overlap sizing errors', 'panel expansion crash stability server error when maximizing visualization to full dashboard', 'Library Web dashboard layout recalculation when panel expanded missing content not visible disappearing widgets']

**Expected Issues**: `['BCVE-6403']`
**Retrieved Issues**: `['BCVE-4222', 'BCED-3014', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCVE-465', 'BCDA-95', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-6403', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCDA-2195', 'BCDA-2181']`
**Retrieved Categories**: `['library', 'ui', 'visualization', 'grid', 'modern-ag-grid', 'layout', 'stability', 'crash', 'dashboard-insight-integrity', 'dashboards', 'freeform', 'iserver-engine', 'multithreading-crash']`

| Metric | Value |
|--------|-------|
| Precision | 0.038 |
| Recall | 1.000 |
| MRR | 0.083 |
| Artifacts | 8 |
| Matched | ['BCVE-6403'] |
| Missing | [] |
| Extra | ['BCDA-2181', 'BCDA-2195', 'BCDA-95', 'BCED-3014', 'BCED-3067', 'BCED-3100', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-303', 'BCEN-360', 'BCEN-390', 'BCEN-585', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCIN-5272', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-4222', 'BCVE-465'] |

### 9. retrieval_09 — PASS

**Feature**: BCVE-5670
**Description**: Visualization-level color palette for more chart types
**Query**: Creating QA plan for BCVE-5670 Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series

**Rewritten Queries**: ['visualization-level color palette support in Library Web histograms boxplots sankey time series', 'chart color palette crash stability theme engine regression Library Web visualizations', 'Library Web histogram boxplot sankey time series color rendering truncation missing colors wrong legend']

**Expected Issues**: `['BCEN-4303', 'BCEN-4346', 'BCEN-4323']`
**Retrieved Issues**: `['BCIN-289', 'BCIN-278', 'BCED-1949', 'BCEN-4346', 'BCEN-4323', 'BCEN-4303', 'BCVE-4222', 'BCED-3014', 'BCIN-6594', 'BCIN-6560']`
**Retrieved Categories**: `['visualization', 'cross-platform', 'ios-web', 'color', 'state-management', 'reports', 'themes', 'palettes', 'library', 'ui', 'visualizations', 'modern-grid', 'accessibility']`

| Metric | Value |
|--------|-------|
| Precision | 0.300 |
| Recall | 1.000 |
| MRR | 0.250 |
| Artifacts | 5 |
| Matched | ['BCEN-4303', 'BCEN-4323', 'BCEN-4346'] |
| Missing | [] |
| Extra | ['BCED-1949', 'BCED-3014', 'BCIN-278', 'BCIN-289', 'BCIN-6560', 'BCIN-6594', 'BCVE-4222'] |

### 10. retrieval_10 — PASS

**Feature**: BCED-3541
**Description**: Unify element icons in Dashboard for consistency
**Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity

**Rewritten Queries**: ['Library Web dashboard icon rendering consistency truncation overlap visibility issues', 'Library Web dashboard toolbar and element icons theme engine crash stability', 'Library Web dashboard UI icon set regression after visual refresh or rebranding']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCVE-4222', 'BCED-3014', 'BCDA-6713', 'BCIN-5873', 'BCDA-6709', 'BCIN-6594', 'BCIN-6560', 'BCDA-6848', 'BCVE-5254', 'BCED-3869', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCDA-2187', 'BCIN-2113', 'BCDA-7122', 'BCDA-6846', 'BCDA-6664', 'BCDA-6880']`
**Retrieved Categories**: `['library', 'ui', 'mobile', 'ios', 'visualizations', 'modern-grid', 'accessibility', 'a11y', 'stability', 'crash', 'dashboard-insight-integrity', 'dashboards', 'navigation', 'tooltips']`

| Metric | Value |
|--------|-------|
| Precision | 0.105 |
| Recall | 1.000 |
| MRR | 1.000 |
| Artifacts | 7 |
| Matched | ['BCDA-6709', 'BCVE-4222'] |
| Missing | [] |
| Extra | ['BCDA-2187', 'BCDA-6664', 'BCDA-6713', 'BCDA-6846', 'BCDA-6848', 'BCDA-6880', 'BCDA-7122', 'BCED-3014', 'BCED-3869', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCIN-2113', 'BCIN-5873', 'BCIN-6560', 'BCIN-6594', 'BCVE-5254'] |

### 11. retrieval_11 — FAIL

**Feature**: BCFR-3071
**Description**: New wildcards for DB execution progress identification
**Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard

**Rewritten Queries**: ['Library Web dashboard execution progress wildcards DB query monitoring', 'dashboard database execution progress indicators truncation timeout lag freeze crash', 'wildcard parameter parsing in Library Web dashboard SQL errors stability']

**Expected Issues**: `['BCFR-3267', 'BCFR-3253', 'BCFR-3351']`
**Retrieved Issues**: `['BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCFR-229', 'BCED-3063', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCIN-2101']`
**Retrieved Categories**: `['library', 'web', 'dashboard', 'toc', 'visualization', 'grid', 'modern-grid-execution', 'stability', 'crash', 'dashboard-insight-integrity', 'iserver-engine', 'multithreading-crash', 'analytics', 'totals']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 8 |
| Matched | [] |
| Missing | ['BCFR-3253', 'BCFR-3267', 'BCFR-3351'] |
| Extra | ['BCED-2927', 'BCED-3063', 'BCEN-1479', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-2091', 'BCFR-2200', 'BCFR-229', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCIN-2101', 'BCVE-2002', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-5106'] |

### 12. retrieval_12 — FAIL

**Feature**: BCFR-3273
**Description**: Derived metric relationship update tool for dashboard validation
**Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation

**Rewritten Queries**: ['derived metric relationship updater tool validation Library Web dashboards', 'derived metrics dependency graph recalculation crash stability validation errors', 'dashboard metric validation missing dependency invalid formula regressions Library Web']

**Expected Issues**: `['BCED-2018']`
**Retrieved Issues**: `['BCED-1559', 'BCED-1428', 'BCIN-2101', 'BCIN-194', 'BCFR-3343', 'BCDA-7655', 'BCDA-2237', 'BCDA-2235', 'BCDA-6096', 'BCDA-2198', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408']`
**Retrieved Categories**: `['metrics', 'editor', 'library', 'analytics', 'totals', 'reports', 'feature-parity', 'dashboard', 'performance', 'mtdi', 'mobile', 'ios-ipad', 'dashboards', 'stability', 'crash', 'dashboard-insight-integrity', 'iserver-engine', 'multithreading-crash']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 7 |
| Matched | [] |
| Missing | ['BCED-2018'] |
| Extra | ['BCDA-2198', 'BCDA-2235', 'BCDA-2237', 'BCDA-6096', 'BCDA-7655', 'BCED-1428', 'BCED-1559', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCFR-3343', 'BCIN-194', 'BCIN-2101', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962'] |

### 13. retrieval_13 — PASS

**Feature**: BCEN-4386
**Description**: Dashboard contextual link configuration for attributes and metrics
**Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations

**Rewritten Queries**: ['Library Web dashboard contextual link configuration on attributes and metrics', 'visualization hyperlink context menu availability truncation missing link defects', 'dashboard contextual link configuration crash stability regression when toggling links']

**Expected Issues**: `['BCDA-6855']`
**Retrieved Issues**: `['BCDA-5736', 'BCVE-4222', 'BCED-3014', 'BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCVE-465', 'BCDA-95', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCDA-6855']`
**Retrieved Categories**: `['library', 'navigation', 'contextual-linking', 'ui', 'web', 'visualization', 'layout', 'stability', 'crash', 'dashboard-insight-integrity', 'security', 'api', 'share-links']`

| Metric | Value |
|--------|-------|
| Precision | 0.077 |
| Recall | 1.000 |
| MRR | 0.077 |
| Artifacts | 9 |
| Matched | ['BCDA-6855'] |
| Missing | [] |
| Extra | ['BCDA-5736', 'BCDA-95', 'BCED-2927', 'BCED-3014', 'BCEN-1479', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCVE-2002', 'BCVE-4222', 'BCVE-465', 'BCVE-5106'] |

### 14. retrieval_14 — PASS

**Feature**: BCIN-6634
**Description**: Cross-feature: Modern Grid export to Excel risk areas
**Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?

**Rewritten Queries**: ['Modern Grid Excel export fit to content truncation cropping cut off sizing ellipsis', 'Modern Grid Excel export iterator usage CDSSRWSectionModelIterator FindTag iterator crash stability', 'Modern Grid Excel export workflow defects crashes timeouts hang regression missing content']

**Expected Issues**: `['BCVE-5836', 'BCVE-5784']`
**Retrieved Issues**: `['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560', 'BCFR-3351', 'BCEN-4399', 'BCVE-5836', 'BCVE-5784', 'BCVE-3343']`
**Retrieved Categories**: `['export', 'modern-grid', 'visualization', 'grid', 'modern-ag-grid', 'visualizations', 'accessibility', 'server', 'engine', 'stability', 'dossier', 'excel']`

| Metric | Value |
|--------|-------|
| Precision | 0.143 |
| Recall | 1.000 |
| MRR | 0.083 |
| Artifacts | 5 |
| Matched | ['BCVE-5784', 'BCVE-5836'] |
| Missing | [] |
| Extra | ['BCED-3067', 'BCED-3100', 'BCEN-360', 'BCEN-4399', 'BCFR-3351', 'BCIN-5272', 'BCIN-6560', 'BCIN-6594', 'BCVE-3343', 'BCVE-5613', 'BCVE-5619', 'BCVE-5633'] |

### 15. retrieval_15 — PASS

**Feature**: BCVE-5178
**Description**: User-provided example: curved line smoothness setting
**Query**: Creating QA plan for BCVE-5178 Support the smoothness setting of the curved line

**Rewritten Queries**: ['BCVE curved line chart smoothness setting rendering truncation overlap crash', 'Library Web visualization engine line chart spline smoothing performance lag freeze timeout', 'BCVE chart property panel curved line smoothness edit mode persistence regression']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCIN-6594', 'BCIN-6560', 'BCFR-3143', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCVE-4222', 'BCED-3014', 'BCIN-289', 'BCIN-278', 'BCEN-2301', 'BCVE-465', 'BCDA-95', 'BCVE-5633', 'BCVE-5619', 'BCVE-5613']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'accessibility', 'performance', 'incremental-rendering', 'stability', 'iserver-engine', 'multithreading-crash', 'library', 'ui', 'visualization', 'cross-platform', 'ios-web', 'dashboards', 'filters', 'layout', 'export']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 9 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCDA-95', 'BCED-3014', 'BCEN-2301', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCFR-3143', 'BCIN-278', 'BCIN-289', 'BCIN-6560', 'BCIN-6594', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-4222', 'BCVE-465', 'BCVE-5613', 'BCVE-5619', 'BCVE-5633'] |

### 16. retrieval_16 — PASS

**Feature**: BCIN-5335
**Description**: Cube-based report creation in Library Web
**Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web

**Rewritten Queries**: ['Library Web cube-based report creation workflow defects truncation crash timeout', 'Library Web cube report designer authoring mode filter panel persistence regression', 'Library Web cube engine execution stability server crash slow query aggregation']

**Expected Issues**: `['BCIN-6567', 'BCIN-6535']`
**Retrieved Issues**: `['BCIN-6968', 'BCIN-6921', 'BCIN-6574', 'BCEN-4346', 'BCEN-4323', 'BCEN-4303', 'BCIN-6535', 'BCEN-2301', 'BCIN-3856', 'BCED-1693', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCDA-7450', 'BCFR-2717', 'BCFR-2542', 'BCFR-2583']`
**Retrieved Categories**: `['library', 'reports', 'workflow', 'themes', 'palettes', 'performance', 'report-editor', 'dashboards', 'filters', 'stability', 'iserver-engine', 'multithreading-crash', 'search', 'progressive', 'cube', 'server', 'concurrency']`

| Metric | Value |
|--------|-------|
| Precision | 0.038 |
| Recall | 0.500 |
| MRR | 0.143 |
| Artifacts | 9 |
| Matched | ['BCIN-6535'] |
| Missing | ['BCIN-6567'] |
| Extra | ['BCDA-7450', 'BCED-1693', 'BCEN-2301', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-4303', 'BCEN-4323', 'BCEN-4346', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCFR-2542', 'BCFR-2583', 'BCFR-2717', 'BCIN-3856', 'BCIN-6574', 'BCIN-6921', 'BCIN-6968', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962'] |
