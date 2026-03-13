# QA Agent Retrieval - Evaluation Report

**Generated**: 2026-02-10T08:01:31.752925
**Model**: `azure/5.1`
**Execution Time**: 109.09s

## Executive Summary

- **Total Test Cases**: 16
- **Passed**: 5
- **Failed**: 11
- **Accuracy**: 31.2%

## Aggregate Metrics

| Metric | Value |
|--------|-------|
| **Avg Precision** | 0.115 |
| **Avg Recall** | 0.244 |
| **Avg MRR** | 0.280 |
| **Accuracy** | 31.2% |

## Per-Test-Case Summary

| # | Test ID | Feature | P | R | MRR | Matched | Status |
|---|---------|---------|---|---|-----|---------|--------|
| 1 | retrieval_01 | BCIN-6634 | 0.25 | 0.67 | 0.14 | BCIN-6560, BCIN-6594 | PASS |
| 2 | retrieval_02 | BCIN-6637 | 0.12 | 0.50 | 1.00 | BCIN-6594 | PASS |
| 3 | retrieval_03 | BCIN-3759 | 0.12 | 0.50 | 1.00 | BCIN-6594 | PASS |
| 4 | retrieval_04 | BCED-4238 | 0.50 | 1.00 | 0.50 | BCED-3620, BCED-4104, BCED-4471 | PASS |
| 5 | retrieval_05 | BCDA-3039 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 6 | retrieval_06 | BCDA-3032 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 7 | retrieval_07 | BCDA-3070 | 0.50 | 0.50 | 1.00 | BCVE-4222 | PASS |
| 8 | retrieval_08 | BCDA-7522 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 9 | retrieval_09 | BCVE-5670 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 10 | retrieval_10 | BCED-3541 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 11 | retrieval_11 | BCFR-3071 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 12 | retrieval_12 | BCFR-3273 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 13 | retrieval_13 | BCEN-4386 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 14 | retrieval_14 | BCIN-6634 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 15 | retrieval_15 | BCVE-5178 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 16 | retrieval_16 | BCIN-5335 | 0.00 | 0.00 | 0.00 | - | FAIL |

## Passed Tests (5)

- **retrieval_01** (BCIN-6634): Modern Grid layout optimization — Fit to Container/Content experience improvement
  - Queries: ['Modern Grid layout optimization for Fit to Container and Fit to Content', 'historical defects: grid cell cut-offs, truncation, overflow in modern grid', 'performance and rendering regressions when adjusting modern grid layout sizing behavior']
  - Matched: ['BCIN-6560', 'BCIN-6594']
- **retrieval_02** (BCIN-6637): Modern Grid multi-form attribute support enhancement
  - Queries: ['Modern Grid multi-form attribute support behavior and edge cases', 'Modern Grid attribute binding, validation, and persistence across multiple forms', 'regressions in Modern Grid attribute handling, layout, and rendering for forms']
  - Matched: ['BCIN-6594']
- **retrieval_03** (BCIN-3759): Modern Grid outline state persistence after user manipulations
  - Queries: ['Modern Grid maintain outline state after end user manipulations', 'Modern Grid outline state persistence sorting filtering column resize drag', 'Library Web Modern Grid regression issues outline expansion collapse state']
  - Matched: ['BCIN-6594']
- **retrieval_04** (BCED-4238): Embed SDK parallel rendering support for incremental rendering
  - Queries: ['Embed SDK parallel rendering in embedding workflow test strategy', 'incremental rendering API behavior, lifecycle and error handling defects', 'regressions in Embed SDK rendering performance, race conditions, crashes']
  - Matched: ['BCED-3620', 'BCED-4104', 'BCED-4471']
- **retrieval_07** (BCDA-3070): Dashboard TOC horizontal content panel display
  - Queries: ['Library Web Consumption dashboard Table of Contents horizontal layout support', 'dashboard TOC content panel responsive behavior and overflow issues', 'regressions in Library Web Consumption dashboard navigation and layout rendering']
  - Matched: ['BCVE-4222']

## Failed Tests (11)

### retrieval_05 (BCDA-3039): Dashboard filter editing in paused mode for MSAS live connect

**Error**: No related historical QA/RCA artifacts were found for these queries in the current RAG knowledge base. You may need to design the QA plan primarily from product specs and general risk heuristics.

### retrieval_06 (BCDA-3032): Dynamic date filter options in dashboard filter panel

- **Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption
- **Rewritten Queries**: ['dashboard filter panel dynamic date filter options authoring and consumption', 'relative and absolute date filter UX validation edge cases timezone', 'regressions in dashboard filter panel date filtering performance and accuracy']
- **Expected Issues**: ['BCIN-6653', 'BCDA-7450']
- **Retrieved Issues**: ['BCEN-2301']
- **Matched**: []
- **Missing**: ['BCDA-7450', 'BCIN-6653']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_08 (BCDA-7522): Maximize visualization in dashboard panel stack

- **Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard
- **Rewritten Queries**: ['dashboard visualization panel maximize to full screen behavior', 'panel resizing layout transitions and restore previous dashboard state', 'regressions with full screen dashboard visualizations keyboard accessibility and focus']
- **Expected Issues**: ['BCVE-6403']
- **Retrieved Issues**: ['BCVE-465', 'BCDA-95', 'BCDA-2195', 'BCDA-2181', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393']
- **Matched**: []
- **Missing**: ['BCVE-6403']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_09 (BCVE-5670): Visualization-level color palette for more chart types

**Error**: No related historical test points or RCA artifacts were found for the provided queries. Consider broadening the search scope or using more general visualization theming/color configuration terms.

### retrieval_10 (BCED-3541): Unify element icons in Dashboard for consistency

- **Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity
- **Rewritten Queries**: ['Dashboard elements icons visual consistency and clarity', 'icon library standardization in dashboard UI regressions and defects', 'dashboard icon rendering layout alignment accessibility issues']
- **Expected Issues**: ['BCVE-4222', 'BCDA-6709']
- **Retrieved Issues**: ['BCFR-229', 'BCDA-217', 'BCIN-289', 'BCIN-278']
- **Matched**: []
- **Missing**: ['BCDA-6709', 'BCVE-4222']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_11 (BCFR-3071): New wildcards for DB execution progress identification

- **Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard
- **Rewritten Queries**: ['dashboard execution progress monitoring wildcards database queries', 'BI dashboard database query execution status indicators logging', 'regressions with dashboard query progress tracking wildcards and performance']
- **Expected Issues**: ['BCFR-3267', 'BCFR-3253', 'BCFR-3351']
- **Retrieved Issues**: ['BCFR-3343', 'BCEN-2301']
- **Matched**: []
- **Missing**: ['BCFR-3253', 'BCFR-3267', 'BCFR-3351']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_12 (BCFR-3273): Derived metric relationship update tool for dashboard validation

- **Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation
- **Rewritten Queries**: ['derived metrics validation in dashboards relationship recalculation tool', 'data integrity issues from incorrect derived metric relationships', 'regressions when updating metric calculation dependencies in analytics dashboards']
- **Expected Issues**: ['BCED-2018']
- **Retrieved Issues**: ['BCFR-3343']
- **Matched**: []
- **Missing**: ['BCED-2018']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_13 (BCEN-4386): Dashboard contextual link configuration for attributes and metrics

- **Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations
- **Rewritten Queries**: ['configure contextual link availability on dashboard attributes and metrics', 'visualization-level configuration of contextual links on metric and attribute cells', 'regressions with dashboard contextual links visibility, permissions, and interaction behavior']
- **Expected Issues**: ['BCDA-6855']
- **Retrieved Issues**: ['BCDA-5736', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393', 'BCVE-465', 'BCDA-95']
- **Matched**: []
- **Missing**: ['BCDA-6855']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_14 (BCIN-6634): Cross-feature: Modern Grid export to Excel risk areas

- **Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?
- **Rewritten Queries**: ['Modern Grid Excel export fit to content column sizing stability issues', 'iterator-based Excel export workflow defects timeouts memory leaks concurrency', 'regressions in grid export fit to content autosize formulas formatting truncation']
- **Expected Issues**: ['BCVE-5836', 'BCVE-5784']
- **Retrieved Issues**: ['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCED-3041', 'BCED-3033']
- **Matched**: []
- **Missing**: ['BCVE-5784', 'BCVE-5836']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

### retrieval_15 (BCVE-5178): User-provided example: curved line smoothness setting

**Error**: No relevant historical QA/RCA artifacts were found for the given queries. You may need to create a QA plan based on first principles and product specifications.

### retrieval_16 (BCIN-5335): Cube-based report creation in Library Web

- **Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web
- **Rewritten Queries**: ['Library Web cube-based reporting creation workflow and UI validation', 'OLAP cube data binding, aggregation, and filter behavior in web reports', 'regressions in Library Web report creation, cube source selection, and save']
- **Expected Issues**: ['BCIN-6567', 'BCIN-6535']
- **Retrieved Issues**: ['BCIN-6968', 'BCIN-6921', 'BCIN-6574', 'BCIN-194']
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

**Rewritten Queries**: ['Modern Grid layout optimization for Fit to Container and Fit to Content', 'historical defects: grid cell cut-offs, truncation, overflow in modern grid', 'performance and rendering regressions when adjusting modern grid layout sizing behavior']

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

**Rewritten Queries**: ['Modern Grid multi-form attribute support behavior and edge cases', 'Modern Grid attribute binding, validation, and persistence across multiple forms', 'regressions in Modern Grid attribute handling, layout, and rendering for forms']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577']`
**Retrieved Issues**: `['BCIN-6594', 'BCIN-6560', 'BCED-3041', 'BCED-3033', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'accessibility', 'compact-layout', 'visualization', 'grid', 'modern-ag-grid']`

| Metric | Value |
|--------|-------|
| Precision | 0.125 |
| Recall | 0.500 |
| MRR | 1.000 |
| Artifacts | 3 |
| Matched | ['BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCIN-6560'] |

### 3. retrieval_03 — PASS

**Feature**: BCIN-3759
**Description**: Modern Grid outline state persistence after user manipulations
**Query**: Creating QA plan for BCIN-3759 Maintain Outline State After End User Manipulations for Modern Grid in Library Web

**Rewritten Queries**: ['Modern Grid maintain outline state after end user manipulations', 'Modern Grid outline state persistence sorting filtering column resize drag', 'Library Web Modern Grid regression issues outline expansion collapse state']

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

**Rewritten Queries**: ['Embed SDK parallel rendering in embedding workflow test strategy', 'incremental rendering API behavior, lifecycle and error handling defects', 'regressions in Embed SDK rendering performance, race conditions, crashes']

**Expected Issues**: `['BCED-4471', 'BCED-4104', 'BCED-3620']`
**Retrieved Issues**: `['BCED-3889', 'BCED-3620', 'BCED-3437', 'BCED-4471', 'BCED-4104', 'BCDA-5667']`
**Retrieved Categories**: `['embedding', 'native-sdk', 'sdk', 'workflow']`

| Metric | Value |
|--------|-------|
| Precision | 0.500 |
| Recall | 1.000 |
| MRR | 0.500 |
| Artifacts | 3 |
| Matched | ['BCED-3620', 'BCED-4104', 'BCED-4471'] |
| Missing | [] |
| Extra | ['BCDA-5667', 'BCED-3437', 'BCED-3889'] |

### 5. retrieval_05 — FAIL

**Feature**: BCDA-3039
**Description**: Dashboard filter editing in paused mode for MSAS live connect
**Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard

**Rewritten Queries**: []

**Expected Issues**: `['BCIN-6653', 'BCIN-6567']`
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

**Error**: No related historical QA/RCA artifacts were found for these queries in the current RAG knowledge base. You may need to design the QA plan primarily from product specs and general risk heuristics.

### 6. retrieval_06 — FAIL

**Feature**: BCDA-3032
**Description**: Dynamic date filter options in dashboard filter panel
**Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption

**Rewritten Queries**: ['dashboard filter panel dynamic date filter options authoring and consumption', 'relative and absolute date filter UX validation edge cases timezone', 'regressions in dashboard filter panel date filtering performance and accuracy']

**Expected Issues**: `['BCIN-6653', 'BCDA-7450']`
**Retrieved Issues**: `['BCEN-2301']`
**Retrieved Categories**: `['performance', 'dashboards', 'filters']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 1 |
| Matched | [] |
| Missing | ['BCDA-7450', 'BCIN-6653'] |
| Extra | ['BCEN-2301'] |

### 7. retrieval_07 — PASS

**Feature**: BCDA-3070
**Description**: Dashboard TOC horizontal content panel display
**Query**: Creating QA plan for BCDA-3070 Support display dashboard TOC content panel horizontally in Library Web Consumption

**Rewritten Queries**: ['Library Web Consumption dashboard Table of Contents horizontal layout support', 'dashboard TOC content panel responsive behavior and overflow issues', 'regressions in Library Web Consumption dashboard navigation and layout rendering']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCVE-4222', 'BCED-3014']`
**Retrieved Categories**: `['library', 'ui']`

| Metric | Value |
|--------|-------|
| Precision | 0.500 |
| Recall | 0.500 |
| MRR | 1.000 |
| Artifacts | 1 |
| Matched | ['BCVE-4222'] |
| Missing | ['BCDA-6709'] |
| Extra | ['BCED-3014'] |

### 8. retrieval_08 — FAIL

**Feature**: BCDA-7522
**Description**: Maximize visualization in dashboard panel stack
**Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard

**Rewritten Queries**: ['dashboard visualization panel maximize to full screen behavior', 'panel resizing layout transitions and restore previous dashboard state', 'regressions with full screen dashboard visualizations keyboard accessibility and focus']

**Expected Issues**: `['BCVE-6403']`
**Retrieved Issues**: `['BCVE-465', 'BCDA-95', 'BCDA-2195', 'BCDA-2181', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393']`
**Retrieved Categories**: `['visualization', 'layout', 'dashboards', 'freeform', 'dashboard', 'dossier', 'selection-layout-api']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCVE-6403'] |
| Extra | ['BCDA-2181', 'BCDA-2195', 'BCDA-95', 'BCED-3049', 'BCEN-2393', 'BCFR-2267', 'BCIN-3848', 'BCVE-465'] |

### 9. retrieval_09 — FAIL

**Feature**: BCVE-5670
**Description**: Visualization-level color palette for more chart types
**Query**: Creating QA plan for BCVE-5670 Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series

**Rewritten Queries**: []

**Expected Issues**: `['BCEN-4303', 'BCEN-4346', 'BCEN-4323']`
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

**Error**: No related historical test points or RCA artifacts were found for the provided queries. Consider broadening the search scope or using more general visualization theming/color configuration terms.

### 10. retrieval_10 — FAIL

**Feature**: BCED-3541
**Description**: Unify element icons in Dashboard for consistency
**Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity

**Rewritten Queries**: ['Dashboard elements icons visual consistency and clarity', 'icon library standardization in dashboard UI regressions and defects', 'dashboard icon rendering layout alignment accessibility issues']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCFR-229', 'BCDA-217', 'BCIN-289', 'BCIN-278']`
**Retrieved Categories**: `['dashboard', 'library', 'toc', 'visualization', 'grid', 'ag-grid-header', 'cross-platform', 'ios-web']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCDA-6709', 'BCVE-4222'] |
| Extra | ['BCDA-217', 'BCFR-229', 'BCIN-278', 'BCIN-289'] |

### 11. retrieval_11 — FAIL

**Feature**: BCFR-3071
**Description**: New wildcards for DB execution progress identification
**Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard

**Rewritten Queries**: ['dashboard execution progress monitoring wildcards database queries', 'BI dashboard database query execution status indicators logging', 'regressions with dashboard query progress tracking wildcards and performance']

**Expected Issues**: `['BCFR-3267', 'BCFR-3253', 'BCFR-3351']`
**Retrieved Issues**: `['BCFR-3343', 'BCEN-2301']`
**Retrieved Categories**: `['dashboard', 'performance', 'mtdi', 'dashboards', 'filters']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 2 |
| Matched | [] |
| Missing | ['BCFR-3253', 'BCFR-3267', 'BCFR-3351'] |
| Extra | ['BCEN-2301', 'BCFR-3343'] |

### 12. retrieval_12 — FAIL

**Feature**: BCFR-3273
**Description**: Derived metric relationship update tool for dashboard validation
**Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation

**Rewritten Queries**: ['derived metrics validation in dashboards relationship recalculation tool', 'data integrity issues from incorrect derived metric relationships', 'regressions when updating metric calculation dependencies in analytics dashboards']

**Expected Issues**: `['BCED-2018']`
**Retrieved Issues**: `['BCFR-3343']`
**Retrieved Categories**: `['dashboard', 'performance', 'mtdi']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 1 |
| Matched | [] |
| Missing | ['BCED-2018'] |
| Extra | ['BCFR-3343'] |

### 13. retrieval_13 — FAIL

**Feature**: BCEN-4386
**Description**: Dashboard contextual link configuration for attributes and metrics
**Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations

**Rewritten Queries**: ['configure contextual link availability on dashboard attributes and metrics', 'visualization-level configuration of contextual links on metric and attribute cells', 'regressions with dashboard contextual links visibility, permissions, and interaction behavior']

**Expected Issues**: `['BCDA-6855']`
**Retrieved Issues**: `['BCDA-5736', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393', 'BCVE-465', 'BCDA-95']`
**Retrieved Categories**: `['library', 'navigation', 'contextual-linking', 'dashboard', 'dossier', 'selection-layout-api', 'visualization', 'layout']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCDA-6855'] |
| Extra | ['BCDA-5736', 'BCDA-95', 'BCED-3049', 'BCEN-2393', 'BCFR-2267', 'BCIN-3848', 'BCVE-465'] |

### 14. retrieval_14 — FAIL

**Feature**: BCIN-6634
**Description**: Cross-feature: Modern Grid export to Excel risk areas
**Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?

**Rewritten Queries**: ['Modern Grid Excel export fit to content column sizing stability issues', 'iterator-based Excel export workflow defects timeouts memory leaks concurrency', 'regressions in grid export fit to content autosize formulas formatting truncation']

**Expected Issues**: `['BCVE-5836', 'BCVE-5784']`
**Retrieved Issues**: `['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCED-3041', 'BCED-3033']`
**Retrieved Categories**: `['export', 'modern-grid', 'visualization', 'grid', 'modern-ag-grid', 'visualizations', 'compact-layout']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCVE-5784', 'BCVE-5836'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCVE-5613', 'BCVE-5619', 'BCVE-5633'] |

### 15. retrieval_15 — FAIL

**Feature**: BCVE-5178
**Description**: User-provided example: curved line smoothness setting
**Query**: Creating QA plan for BCVE-5178 Support the smoothness setting of the curved line

**Rewritten Queries**: []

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
| Missing | [] |
| Extra | [] |

**Error**: No relevant historical QA/RCA artifacts were found for the given queries. You may need to create a QA plan based on first principles and product specifications.

### 16. retrieval_16 — FAIL

**Feature**: BCIN-5335
**Description**: Cube-based report creation in Library Web
**Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web

**Rewritten Queries**: ['Library Web cube-based reporting creation workflow and UI validation', 'OLAP cube data binding, aggregation, and filter behavior in web reports', 'regressions in Library Web report creation, cube source selection, and save']

**Expected Issues**: `['BCIN-6567', 'BCIN-6535']`
**Retrieved Issues**: `['BCIN-6968', 'BCIN-6921', 'BCIN-6574', 'BCIN-194']`
**Retrieved Categories**: `['library', 'reports', 'workflow', 'feature-parity']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 2 |
| Matched | [] |
| Missing | ['BCIN-6535', 'BCIN-6567'] |
| Extra | ['BCIN-194', 'BCIN-6574', 'BCIN-6921', 'BCIN-6968'] |
