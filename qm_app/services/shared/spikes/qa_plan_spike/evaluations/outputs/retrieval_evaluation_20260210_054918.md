# QA Agent Retrieval - Evaluation Report

**Generated**: 2026-02-10T05:47:15.708862
**Model**: `azure/5.1`
**Execution Time**: 123.21s

## Executive Summary

- **Total Test Cases**: 16
- **Passed**: 12
- **Failed**: 4
- **Accuracy**: 75.0%

## Aggregate Metrics

| Metric | Value |
|--------|-------|
| **Avg Precision** | 0.157 |
| **Avg Recall** | 0.479 |
| **Avg MRR** | 0.321 |
| **Accuracy** | 75.0% |

## Per-Test-Case Summary

| # | Test ID | Feature | P | R | MRR | Matched | Status |
|---|---------|---------|---|---|-----|---------|--------|
| 1 | retrieval_01 | BCIN-6634 | 0.25 | 0.67 | 0.14 | BCIN-6560, BCIN-6594 | PASS |
| 2 | retrieval_02 | BCIN-6637 | 0.25 | 0.50 | 1.00 | BCIN-6594 | PASS |
| 3 | retrieval_03 | BCIN-3759 | 0.17 | 0.50 | 1.00 | BCIN-6594 | PASS |
| 4 | retrieval_04 | BCED-4238 | 0.50 | 1.00 | 0.50 | BCED-3620, BCED-4104, BCED-4471 | PASS |
| 5 | retrieval_05 | BCDA-3039 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 6 | retrieval_06 | BCDA-3032 | 0.00 | 0.00 | 0.00 | - | PASS |
| 7 | retrieval_07 | BCDA-3070 | 0.25 | 0.50 | 0.50 | BCVE-4222 | PASS |
| 8 | retrieval_08 | BCDA-7522 | 0.14 | 1.00 | 0.20 | BCVE-6403 | PASS |
| 9 | retrieval_09 | BCVE-5670 | 0.50 | 1.00 | 0.50 | BCEN-4303, BCEN-4323, BCEN-4346 | PASS |
| 10 | retrieval_10 | BCED-3541 | 0.20 | 1.00 | 1.00 | BCDA-6709, BCVE-4222 | PASS |
| 11 | retrieval_11 | BCFR-3071 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 12 | retrieval_12 | BCFR-3273 | 0.14 | 1.00 | 0.14 | BCED-2018 | PASS |
| 13 | retrieval_13 | BCEN-4386 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 14 | retrieval_14 | BCIN-6634 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 15 | retrieval_15 | BCVE-5178 | 0.00 | 0.00 | 0.00 | - | PASS |
| 16 | retrieval_16 | BCIN-5335 | 0.11 | 0.50 | 0.14 | BCIN-6535 | PASS |

## Passed Tests (12)

- **retrieval_01** (BCIN-6634): Modern Grid layout optimization — Fit to Container/Content experience improvement
  - Queries: ['Modern Grid layout optimization fit to container truncation cropping cut-off overlap sizing', 'Modern Grid fit to content column width calculation ellipsis missing values display error', 'Modern Grid layout regression grid rendering crash stability performance slow freeze hang']
  - Matched: ['BCIN-6560', 'BCIN-6594']
- **retrieval_02** (BCIN-6637): Modern Grid multi-form attribute support enhancement
  - Queries: ['Modern Grid multi-form attribute support behavior and edge cases', 'Modern Grid multi-form attributes rendering truncation overlap missing content', 'Modern Grid multi-form attribute support regression crash stability performance issues']
  - Matched: ['BCIN-6594']
- **retrieval_03** (BCIN-3759): Modern Grid outline state persistence after user manipulations
  - Queries: ['Library Web Modern Grid outline state persistence after end user manipulations', 'Modern Grid expand collapse outline interactions truncation overlap not visible crash', 'Library Web Modern Grid regression outline state lost after refresh navigation filter change']
  - Matched: ['BCIN-6594']
- **retrieval_04** (BCED-4238): Embed SDK parallel rendering support for incremental rendering
  - Queries: ['Embed SDK parallel rendering incremental rendering embedding workflow stability crash timeout hang', 'Embed SDK incremental rendering API lifecycle errors partial render cancellation race condition', 'embedding workflow parallel render performance regression resource contention server crash Embed SDK']
  - Matched: ['BCED-3620', 'BCED-4104', 'BCED-4471']
- **retrieval_06** (BCDA-3032): Dynamic date filter options in dashboard filter panel
  - Queries: ['dashboard filter panel dynamic date filter options authoring consumption', 'Library Web dashboard filter panel date filter configuration persistence truncation overlap crash', 'dashboard date filter panel regression missing values slow loading timeout hang']
  - Matched: []
- **retrieval_07** (BCDA-3070): Dashboard TOC horizontal content panel display
  - Queries: ['Library Web Consumption dashboard TOC horizontal content panel layout truncation overlap sizing', 'Library Web dashboard TOC horizontal panel rendering performance slow freeze crash stability', 'Library Web dashboard TOC navigation panel regression defects missing content not visible click issues']
  - Matched: ['BCVE-4222']
- **retrieval_08** (BCDA-7522): Maximize visualization in dashboard panel stack
  - Queries: ['Library Web dashboard panel maximize visualization, panel expansion behavior, full-screen mode', 'panel expansion crash, layout calculation error, dashboard maximize visualization stability', 'Library Web dashboard layout truncation overlap sizing when panel resized or maximized']
  - Matched: ['BCVE-6403']
- **retrieval_09** (BCVE-5670): Visualization-level color palette for more chart types
  - Queries: ['BCVE visualization-level color palette support crash stability regression', 'Library Web histogram boxplot sankey time series color palette truncation rendering issues', 'Library visualization theming engine palette selection persistence filter panel legend color mapping defects']
  - Matched: ['BCEN-4303', 'BCEN-4323', 'BCEN-4346']
- **retrieval_10** (BCED-3541): Unify element icons in Dashboard for consistency
  - Queries: ['Library Web dashboard icon rendering consistency visibility display error truncation overlap', 'Library Web dashboard toolbar and element icons theming color palette regression', 'Library Web dashboard icons crash stability missing icons not visible after upgrade']
  - Matched: ['BCDA-6709', 'BCVE-4222']
- **retrieval_12** (BCFR-3273): Derived metric relationship update tool for dashboard validation
  - Queries: ['derived metric relationship update tool dashboard validation defects crashes', 'Library Web dashboard derived metrics dependency recalculation performance timeout hang incorrect results', 'derived metrics validation regression invalid formula relationships migration upgrade issues']
  - Matched: ['BCED-2018']
- **retrieval_15** (BCVE-5178): User-provided example: curved line smoothness setting
  - Queries: ['BCVE curved line smoothness setting rendering defects missing segments jagged line', 'chart engine curved line interpolation smoothing crash stability performance hang timeout', 'Library Web visualization curved line layout overlap truncation regression BCVE-5178']
  - Matched: []
- **retrieval_16** (BCIN-5335): Cube-based report creation in Library Web
  - Queries: ['Library Web cube-based report creation workflow defects crashes regressions', 'Library Web cube report query execution performance timeout freeze hang', 'Library Web cube report layout rendering truncation missing content display errors']
  - Matched: ['BCIN-6535']

## Failed Tests (4)

### retrieval_05 (BCDA-3039): Dashboard filter editing in paused mode for MSAS live connect

- **Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard
- **Rewritten Queries**: ['MSAS live connect dashboard paused mode filter editing crash stability', 'in-canvas selector edit mode MSAS live connect truncation overlap missing content', 'derived elements authoring mode MSAS live connect regression defects performance timeout']
- **Expected Issues**: ['BCIN-6653', 'BCIN-6567']
- **Retrieved Issues**: ['BCFR-3267', 'BCFR-3253', 'BCDA-5692', 'BCDA-7958', 'BCIN-6535']
- **Matched**: []
- **Missing**: ['BCIN-6567', 'BCIN-6653']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_11 (BCFR-3071): New wildcards for DB execution progress identification

- **Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard
- **Rewritten Queries**: ['Library Web dashboard execution progress tracking wildcards behavior and validation', 'dashboard SQL/DB execution monitoring wildcards crash timeout hang stability issues', 'Library Web dashboard performance logging placeholders execution status truncation missing content regressions']
- **Expected Issues**: ['BCFR-3267', 'BCFR-3253', 'BCFR-3351']
- **Retrieved Issues**: ['BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCDA-5718', 'BCDA-5702', 'BCDA-5781', 'BCDA-5900', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCEN-2301', 'BCFR-3343']
- **Matched**: []
- **Missing**: ['BCFR-3253', 'BCFR-3267', 'BCFR-3351']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_13 (BCEN-4386): Dashboard contextual link configuration for attributes and metrics

- **Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations
- **Rewritten Queries**: ['Library Web dashboard contextual link configuration on attributes and metrics', 'visualization hyperlink availability rules truncation missing link display error', 'dashboard contextual link crash stability regression when enabling disabling links']
- **Expected Issues**: ['BCDA-6855']
- **Retrieved Issues**: ['BCDA-5736', 'BCVE-4222', 'BCED-3014', 'BCVE-465', 'BCDA-95', 'BCEN-585', 'BCEN-390', 'BCEN-303']
- **Matched**: []
- **Missing**: ['BCDA-6855']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_14 (BCIN-6634): Cross-feature: Modern Grid export to Excel risk areas

- **Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?
- **Rewritten Queries**: ['Modern Grid Excel export Fit to Content truncation cropping sizing ellipsis', 'Modern Grid Excel export iterator usage CDSSRWSectionModelIterator FindTag crash hang timeout', 'Modern Grid Excel export workflow stability crash server error regression defects']
- **Expected Issues**: ['BCVE-5836', 'BCVE-5784']
- **Retrieved Issues**: ['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCVE-3343']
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

**Rewritten Queries**: ['Modern Grid layout optimization fit to container truncation cropping cut-off overlap sizing', 'Modern Grid fit to content column width calculation ellipsis missing values display error', 'Modern Grid layout regression grid rendering crash stability performance slow freeze hang']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577', 'BCIN-6560']`
**Retrieved Issues**: `['BCED-3041', 'BCED-3033', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'compact-layout', 'visualization', 'grid', 'modern-ag-grid', 'accessibility']`

| Metric | Value |
|--------|-------|
| Precision | 0.250 |
| Recall | 0.667 |
| MRR | 0.143 |
| Artifacts | 4 |
| Matched | ['BCIN-6560', 'BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272'] |

### 2. retrieval_02 — PASS

**Feature**: BCIN-6637
**Description**: Modern Grid multi-form attribute support enhancement
**Query**: Creating QA plan for BCIN-6637 Enhance the multi-form attribute support in modern grid

**Rewritten Queries**: ['Modern Grid multi-form attribute support behavior and edge cases', 'Modern Grid multi-form attributes rendering truncation overlap missing content', 'Modern Grid multi-form attribute support regression crash stability performance issues']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577']`
**Retrieved Issues**: `['BCIN-6594', 'BCIN-6560', 'BCED-3041', 'BCED-3033']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'accessibility', 'compact-layout']`

| Metric | Value |
|--------|-------|
| Precision | 0.250 |
| Recall | 0.500 |
| MRR | 1.000 |
| Artifacts | 2 |
| Matched | ['BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCIN-6560'] |

### 3. retrieval_03 — PASS

**Feature**: BCIN-3759
**Description**: Modern Grid outline state persistence after user manipulations
**Query**: Creating QA plan for BCIN-3759 Maintain Outline State After End User Manipulations for Modern Grid in Library Web

**Rewritten Queries**: ['Library Web Modern Grid outline state persistence after end user manipulations', 'Modern Grid expand collapse outline interactions truncation overlap not visible crash', 'Library Web Modern Grid regression outline state lost after refresh navigation filter change']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577']`
**Retrieved Issues**: `['BCIN-6594', 'BCIN-6560', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'accessibility', 'visualization', 'grid', 'modern-ag-grid']`

| Metric | Value |
|--------|-------|
| Precision | 0.167 |
| Recall | 0.500 |
| MRR | 1.000 |
| Artifacts | 2 |
| Matched | ['BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCIN-6560'] |

### 4. retrieval_04 — PASS

**Feature**: BCED-4238
**Description**: Embed SDK parallel rendering support for incremental rendering
**Query**: Creating QA plan for BCED-4238 Support parallel render for Embed SDK with incremental rendering in embedding workflow

**Rewritten Queries**: ['Embed SDK parallel rendering incremental rendering embedding workflow stability crash timeout hang', 'Embed SDK incremental rendering API lifecycle errors partial render cancellation race condition', 'embedding workflow parallel render performance regression resource contention server crash Embed SDK']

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

**Expected Issues**: `['BCIN-6653', 'BCIN-6567']`
**Retrieved Issues**: `['BCFR-3267', 'BCFR-3253', 'BCDA-5692', 'BCDA-7958', 'BCIN-6535']`
**Retrieved Categories**: `['dashboards', 'live-connect', 'no-data', 'dashboard', 'filters', 'panels', 'legacy-editor', 'compatibility', 'performance', 'report-editor']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 4 |
| Matched | [] |
| Missing | ['BCIN-6567', 'BCIN-6653'] |
| Extra | ['BCDA-5692', 'BCDA-7958', 'BCFR-3253', 'BCFR-3267', 'BCIN-6535'] |

### 6. retrieval_06 — PASS

**Feature**: BCDA-3032
**Description**: Dynamic date filter options in dashboard filter panel
**Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption

**Rewritten Queries**: ['dashboard filter panel dynamic date filter options authoring consumption', 'Library Web dashboard filter panel date filter configuration persistence truncation overlap crash', 'dashboard date filter panel regression missing values slow loading timeout hang']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCDA-5692', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393', 'BCIN-3856', 'BCED-1693', 'BCEN-2301']`
**Retrieved Categories**: `['dashboard', 'filters', 'panels', 'dossier', 'selection-layout-api', 'library', 'performance', 'dashboards']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 4 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCDA-5692', 'BCED-1693', 'BCED-3049', 'BCEN-2301', 'BCEN-2393', 'BCFR-2267', 'BCIN-3848', 'BCIN-3856'] |

### 7. retrieval_07 — PASS

**Feature**: BCDA-3070
**Description**: Dashboard TOC horizontal content panel display
**Query**: Creating QA plan for BCDA-3070 Support display dashboard TOC content panel horizontally in Library Web Consumption

**Rewritten Queries**: ['Library Web Consumption dashboard TOC horizontal content panel layout truncation overlap sizing', 'Library Web dashboard TOC horizontal panel rendering performance slow freeze crash stability', 'Library Web dashboard TOC navigation panel regression defects missing content not visible click issues']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCFR-229', 'BCVE-4222', 'BCED-3014', 'BCEN-2301']`
**Retrieved Categories**: `['dashboard', 'library', 'toc', 'ui', 'performance', 'dashboards', 'filters']`

| Metric | Value |
|--------|-------|
| Precision | 0.250 |
| Recall | 0.500 |
| MRR | 0.500 |
| Artifacts | 3 |
| Matched | ['BCVE-4222'] |
| Missing | ['BCDA-6709'] |
| Extra | ['BCED-3014', 'BCEN-2301', 'BCFR-229'] |

### 8. retrieval_08 — PASS

**Feature**: BCDA-7522
**Description**: Maximize visualization in dashboard panel stack
**Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard

**Rewritten Queries**: ['Library Web dashboard panel maximize visualization, panel expansion behavior, full-screen mode', 'panel expansion crash, layout calculation error, dashboard maximize visualization stability', 'Library Web dashboard layout truncation overlap sizing when panel resized or maximized']

**Expected Issues**: `['BCVE-6403']`
**Retrieved Issues**: `['BCVE-4222', 'BCED-3014', 'BCVE-465', 'BCDA-95', 'BCVE-6403', 'BCDA-2195', 'BCDA-2181']`
**Retrieved Categories**: `['library', 'ui', 'visualization', 'layout', 'dashboards', 'freeform', 'stability']`

| Metric | Value |
|--------|-------|
| Precision | 0.143 |
| Recall | 1.000 |
| MRR | 0.200 |
| Artifacts | 6 |
| Matched | ['BCVE-6403'] |
| Missing | [] |
| Extra | ['BCDA-2181', 'BCDA-2195', 'BCDA-95', 'BCED-3014', 'BCVE-4222', 'BCVE-465'] |

### 9. retrieval_09 — PASS

**Feature**: BCVE-5670
**Description**: Visualization-level color palette for more chart types
**Query**: Creating QA plan for BCVE-5670 Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series

**Rewritten Queries**: ['BCVE visualization-level color palette support crash stability regression', 'Library Web histogram boxplot sankey time series color palette truncation rendering issues', 'Library visualization theming engine palette selection persistence filter panel legend color mapping defects']

**Expected Issues**: `['BCEN-4303', 'BCEN-4346', 'BCEN-4323']`
**Retrieved Issues**: `['BCED-1949', 'BCEN-4346', 'BCEN-4323', 'BCEN-4303', 'BCIN-289', 'BCIN-278']`
**Retrieved Categories**: `['visualization', 'color', 'state-management', 'reports', 'themes', 'palettes', 'cross-platform', 'ios-web']`

| Metric | Value |
|--------|-------|
| Precision | 0.500 |
| Recall | 1.000 |
| MRR | 0.500 |
| Artifacts | 4 |
| Matched | ['BCEN-4303', 'BCEN-4323', 'BCEN-4346'] |
| Missing | [] |
| Extra | ['BCED-1949', 'BCIN-278', 'BCIN-289'] |

### 10. retrieval_10 — PASS

**Feature**: BCED-3541
**Description**: Unify element icons in Dashboard for consistency
**Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity

**Rewritten Queries**: ['Library Web dashboard icon rendering consistency visibility display error truncation overlap', 'Library Web dashboard toolbar and element icons theming color palette regression', 'Library Web dashboard icons crash stability missing icons not visible after upgrade']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCVE-4222', 'BCED-3014', 'BCDA-6713', 'BCIN-5873', 'BCDA-6709', 'BCIN-289', 'BCIN-278', 'BCDA-6848', 'BCVE-5254', 'BCED-3869']`
**Retrieved Categories**: `['library', 'ui', 'mobile', 'ios', 'visualization', 'cross-platform', 'ios-web', 'accessibility', 'a11y']`

| Metric | Value |
|--------|-------|
| Precision | 0.200 |
| Recall | 1.000 |
| MRR | 1.000 |
| Artifacts | 4 |
| Matched | ['BCDA-6709', 'BCVE-4222'] |
| Missing | [] |
| Extra | ['BCDA-6713', 'BCDA-6848', 'BCED-3014', 'BCED-3869', 'BCIN-278', 'BCIN-289', 'BCIN-5873', 'BCVE-5254'] |

### 11. retrieval_11 — FAIL

**Feature**: BCFR-3071
**Description**: New wildcards for DB execution progress identification
**Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard

**Rewritten Queries**: ['Library Web dashboard execution progress tracking wildcards behavior and validation', 'dashboard SQL/DB execution monitoring wildcards crash timeout hang stability issues', 'Library Web dashboard performance logging placeholders execution status truncation missing content regressions']

**Expected Issues**: `['BCFR-3267', 'BCFR-3253', 'BCFR-3351']`
**Retrieved Issues**: `['BCED-2927', 'BCVE-5106', 'BCVE-2002', 'BCEN-1479', 'BCDA-5718', 'BCDA-5702', 'BCDA-5781', 'BCDA-5900', 'BCEN-585', 'BCEN-390', 'BCEN-303', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCEN-2301', 'BCFR-3343']`
**Retrieved Categories**: `['library', 'web', 'accessibility', 'stability', 'crash', 'dashboard-insight-integrity', 'iserver-engine', 'multithreading-crash', 'performance', 'dashboards', 'filters', 'dashboard', 'mtdi']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 6 |
| Matched | [] |
| Missing | ['BCFR-3253', 'BCFR-3267', 'BCFR-3351'] |
| Extra | ['BCDA-5702', 'BCDA-5718', 'BCDA-5781', 'BCDA-5900', 'BCED-2927', 'BCEN-1479', 'BCEN-2301', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCFR-3343', 'BCVE-2002', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-5106'] |

### 12. retrieval_12 — PASS

**Feature**: BCFR-3273
**Description**: Derived metric relationship update tool for dashboard validation
**Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation

**Rewritten Queries**: ['derived metric relationship update tool dashboard validation defects crashes', 'Library Web dashboard derived metrics dependency recalculation performance timeout hang incorrect results', 'derived metrics validation regression invalid formula relationships migration upgrade issues']

**Expected Issues**: `['BCED-2018']`
**Retrieved Issues**: `['BCFR-3343', 'BCED-1559', 'BCED-1428', 'BCEN-2301', 'BCEN-3678', 'BCED-3909', 'BCED-2018']`
**Retrieved Categories**: `['dashboard', 'performance', 'mtdi', 'metrics', 'editor', 'dashboards', 'filters', 'schema', 'migration', 'workstation', 'metric-editor', 'level-editor']`

| Metric | Value |
|--------|-------|
| Precision | 0.143 |
| Recall | 1.000 |
| MRR | 0.143 |
| Artifacts | 6 |
| Matched | ['BCED-2018'] |
| Missing | [] |
| Extra | ['BCED-1428', 'BCED-1559', 'BCED-3909', 'BCEN-2301', 'BCEN-3678', 'BCFR-3343'] |

### 13. retrieval_13 — FAIL

**Feature**: BCEN-4386
**Description**: Dashboard contextual link configuration for attributes and metrics
**Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations

**Rewritten Queries**: ['Library Web dashboard contextual link configuration on attributes and metrics', 'visualization hyperlink availability rules truncation missing link display error', 'dashboard contextual link crash stability regression when enabling disabling links']

**Expected Issues**: `['BCDA-6855']`
**Retrieved Issues**: `['BCDA-5736', 'BCVE-4222', 'BCED-3014', 'BCVE-465', 'BCDA-95', 'BCEN-585', 'BCEN-390', 'BCEN-303']`
**Retrieved Categories**: `['library', 'navigation', 'contextual-linking', 'ui', 'visualization', 'layout', 'stability', 'crash', 'dashboard-insight-integrity']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 4 |
| Matched | [] |
| Missing | ['BCDA-6855'] |
| Extra | ['BCDA-5736', 'BCDA-95', 'BCED-3014', 'BCEN-303', 'BCEN-390', 'BCEN-585', 'BCVE-4222', 'BCVE-465'] |

### 14. retrieval_14 — FAIL

**Feature**: BCIN-6634
**Description**: Cross-feature: Modern Grid export to Excel risk areas
**Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?

**Rewritten Queries**: ['Modern Grid Excel export Fit to Content truncation cropping sizing ellipsis', 'Modern Grid Excel export iterator usage CDSSRWSectionModelIterator FindTag crash hang timeout', 'Modern Grid Excel export workflow stability crash server error regression defects']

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

### 15. retrieval_15 — PASS

**Feature**: BCVE-5178
**Description**: User-provided example: curved line smoothness setting
**Query**: Creating QA plan for BCVE-5178 Support the smoothness setting of the curved line

**Rewritten Queries**: ['BCVE curved line smoothness setting rendering defects missing segments jagged line', 'chart engine curved line interpolation smoothing crash stability performance hang timeout', 'Library Web visualization curved line layout overlap truncation regression BCVE-5178']

**Expected Issues**: `[]`
**Retrieved Issues**: `['BCIN-6594', 'BCIN-6560', 'BCFR-3143', 'BCVE-3962', 'BCVE-3936', 'BCVE-3929', 'BCFR-2481', 'BCFR-2469', 'BCFR-2462', 'BCFR-2200', 'BCVE-3394', 'BCFR-2091', 'BCEN-2452', 'BCEN-2437', 'BCEN-2408', 'BCVE-465', 'BCDA-95', 'BCVE-4222', 'BCED-3014']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'accessibility', 'performance', 'incremental-rendering', 'stability', 'iserver-engine', 'multithreading-crash', 'visualization', 'layout', 'library', 'ui']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 6 |
| Matched | [] |
| Missing | [] |
| Extra | ['BCDA-95', 'BCED-3014', 'BCEN-2408', 'BCEN-2437', 'BCEN-2452', 'BCFR-2091', 'BCFR-2200', 'BCFR-2462', 'BCFR-2469', 'BCFR-2481', 'BCFR-3143', 'BCIN-6560', 'BCIN-6594', 'BCVE-3394', 'BCVE-3929', 'BCVE-3936', 'BCVE-3962', 'BCVE-4222', 'BCVE-465'] |

### 16. retrieval_16 — PASS

**Feature**: BCIN-5335
**Description**: Cube-based report creation in Library Web
**Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web

**Rewritten Queries**: ['Library Web cube-based report creation workflow defects crashes regressions', 'Library Web cube report query execution performance timeout freeze hang', 'Library Web cube report layout rendering truncation missing content display errors']

**Expected Issues**: `['BCIN-6567', 'BCIN-6535']`
**Retrieved Issues**: `['BCIN-6968', 'BCIN-6921', 'BCIN-6574', 'BCEN-4346', 'BCEN-4323', 'BCEN-4303', 'BCIN-6535', 'BCEN-2301', 'BCIN-2101']`
**Retrieved Categories**: `['library', 'reports', 'workflow', 'themes', 'palettes', 'performance', 'report-editor', 'dashboards', 'filters', 'analytics', 'totals']`

| Metric | Value |
|--------|-------|
| Precision | 0.111 |
| Recall | 0.500 |
| MRR | 0.143 |
| Artifacts | 5 |
| Matched | ['BCIN-6535'] |
| Missing | ['BCIN-6567'] |
| Extra | ['BCEN-2301', 'BCEN-4303', 'BCEN-4323', 'BCEN-4346', 'BCIN-2101', 'BCIN-6574', 'BCIN-6921', 'BCIN-6968'] |
