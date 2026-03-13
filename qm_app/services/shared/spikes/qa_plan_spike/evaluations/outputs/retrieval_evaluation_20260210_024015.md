# QA Agent Retrieval - Evaluation Report

**Generated**: 2026-02-10T02:38:12.043387
**Model**: `azure/5.1`
**Execution Time**: 123.52s

## Executive Summary

- **Total Test Cases**: 16
- **Passed**: 6
- **Failed**: 10
- **Accuracy**: 37.5%

## Aggregate Metrics

| Metric | Value |
|--------|-------|
| **Avg Precision** | 0.091 |
| **Avg Recall** | 0.292 |
| **Avg MRR** | 0.159 |
| **Accuracy** | 37.5% |

## Per-Test-Case Summary

| # | Test ID | Feature | P | R | MRR | Matched | Status |
|---|---------|---------|---|---|-----|---------|--------|
| 1 | retrieval_01 | BCIN-6634 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 2 | retrieval_02 | BCIN-6637 | 0.12 | 0.50 | 0.33 | BCIN-6594 | PASS |
| 3 | retrieval_03 | BCIN-3759 | 0.17 | 0.50 | 1.00 | BCIN-6594 | PASS |
| 4 | retrieval_04 | BCED-4238 | 0.50 | 1.00 | 0.50 | BCED-3620, BCED-4104, BCED-4471 | PASS |
| 5 | retrieval_05 | BCDA-3039 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 6 | retrieval_06 | BCDA-3032 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 7 | retrieval_07 | BCDA-3070 | 0.20 | 1.00 | 0.25 | BCDA-6709, BCVE-4222 | PASS |
| 8 | retrieval_08 | BCDA-7522 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 9 | retrieval_09 | BCVE-5670 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 10 | retrieval_10 | BCED-3541 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 11 | retrieval_11 | BCFR-3071 | 0.33 | 0.67 | 0.33 | BCFR-3253, BCFR-3267 | PASS |
| 12 | retrieval_12 | BCFR-3273 | 0.12 | 1.00 | 0.12 | BCED-2018 | PASS |
| 13 | retrieval_13 | BCEN-4386 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 14 | retrieval_14 | BCIN-6634 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 15 | retrieval_15 | BCVE-5178 | 0.00 | 0.00 | 0.00 | - | FAIL |
| 16 | retrieval_16 | BCIN-5335 | 0.00 | 0.00 | 0.00 | - | FAIL |

## Passed Tests (6)

- **retrieval_02** (BCIN-6637): Modern Grid multi-form attribute support enhancement
  - Queries: ['modern grid multi-form attribute support behavior and layout', 'modern grid attribute binding multiple form contexts defects regressions', 'modern grid rendering issues with dynamic attribute changes and performance']
  - Matched: ['BCIN-6594']
- **retrieval_03** (BCIN-3759): Modern Grid outline state persistence after user manipulations
  - Queries: ['Modern Grid maintain outline state after end user manipulations', 'Library Web Modern Grid outline state persistence sorting filtering column resize drag', 'regressions defects outline state lost after user interactions modern grid']
  - Matched: ['BCIN-6594']
- **retrieval_04** (BCED-4238): Embed SDK parallel rendering support for incremental rendering
  - Queries: ['Embed SDK parallel rendering support in embedding workflow', 'incremental rendering API behavior and lifecycle for Embed SDK', 'regressions and defects in Embed SDK rendering, crashes, race conditions']
  - Matched: ['BCED-3620', 'BCED-4104', 'BCED-4471']
- **retrieval_07** (BCDA-3070): Dashboard TOC horizontal content panel display
  - Queries: ['Library Web Consumption dashboard TOC horizontal content panel layout', 'dashboard table of contents display issues horizontal scroll truncation', 'regressions in Library Web dashboard navigation and TOC rendering']
  - Matched: ['BCDA-6709', 'BCVE-4222']
- **retrieval_11** (BCFR-3071): New wildcards for DB execution progress identification
  - Queries: ['dashboard query execution progress monitoring wildcards feature tests', 'database execution status indicators in BI dashboards defects regressions', 'performance and reliability issues with dashboard query progress tracking features']
  - Matched: ['BCFR-3253', 'BCFR-3267']
- **retrieval_12** (BCFR-3273): Derived metric relationship update tool for dashboard validation
  - Queries: ['derived metrics validation rules in analytics dashboards', 'updating metric relationships impact on dashboard calculations and regressions', 'historical defects invalid derived metric configurations causing dashboard validation failures']
  - Matched: ['BCED-2018']

## Failed Tests (10)

---

### 📊 **Overall Analysis Summary** (Added 2026-02-10)

**Analysis completed for all 10 failed tests. Key findings:**

#### **Test Case Quality Issues (5 tests with problems):**

1. **retrieval_06** (BCDA-3032) - ⚠️ **CRITICAL**: Expected issues have ZERO relevance to query (date filters vs In List/search box)
2. **retrieval_15** (BCVE-5178) - ⚠️ **CRITICAL**: Expected issues unrelated to query (curved line vs PDF export fonts/email icons)
3. **retrieval_05** (BCDA-3039) - ⚠️ **MODERATE**: Expected issues about Workstation, query about paused mode/MSAS live connect
4. **retrieval_16** (BCIN-5335) - ⚠️ **MODERATE**: 1 expected issue about wrong product (Workstation vs Library Web)
5. **retrieval_09** (BCVE-5670) - ⚠️ **MINOR**: 3 expected issues are duplicates (same crash in different versions)

#### **Actually Relevant Retrieved Issues (by test):**

| Test | Highly Relevant | Relevant | Total Retrieved | Precision if Updated |
|------|----------------|----------|-----------------|---------------------|
| **retrieval_01** | 2 | 2 | 6 | 67% |
| **retrieval_05** | 0 | 0 | 6 | 0% |
| **retrieval_06** | 0 | 0 | 4 | N/A (invalid test) |
| **retrieval_08** | 0 | 3 | 5 | 60% |
| **retrieval_09** | 1 | 1 | 5 | 40% |
| **retrieval_10** | 2 | 1 | 14 | 21% (high noise) |
| **retrieval_13** | 1 | 0 | 8 | 13% |
| **retrieval_14** | 3 | 1 | 10 | 40% |
| **retrieval_15** | 0 | 0 | 9 | N/A (invalid test) |
| **retrieval_16** | 0 | 3 | 7 | 43% |

#### **Common Retrieval Patterns:**

✅ **Success Cases:**
- **Component-specific queries** perform well (Modern Grid, Export, Contextual Links)
- When expected issues exist, retrieval often finds **similar relevant issues** not in expected list
- **retrieval_01, 14, 10, 09** found multiple relevant issues despite 0% precision

❌ **Failure Patterns:**
1. **Over-specific queries** (3 rare concepts combined) → sparse matches → failure
2. **Crash/stability issues** with stack traces → semantic mismatch → missed
3. **Broad generic terms** (dashboard UI, accessibility) → high noise (71% in retrieval_10)
4. **Product mismatch** (Workstation vs Library) → wrong context

#### **Critical Retrieval Misses:**

| Test | Missed Issue | Why Critical | Root Cause |
|------|-------------|--------------|------------|
| **retrieval_01** | BCIN-6577 | Perfect semantic match (Fit to Content, truncation) | Unknown - should have matched |
| **retrieval_08** | BCVE-6403 | Crash in layout calculations (maximize feature risk) | Stack trace terms not in embeddings |
| **retrieval_14** | BCVE-5784, BCVE-5836 | Iterator crashes (query explicitly asks for "iterator usage") | "iterator" didn't match "SectionModelIterator" |

#### **Hyperparameter Recommendations:**

**Global Tuning:**
- **Increase `limit`**: From 2 → 3 or 4 per query (would have helped 6 tests)
- **Adjust `alpha`**: 
  - General queries: Keep 0.7 or increase to 0.75 (favor semantic)
  - Technical/specific: Reduce to 0.6 (favor keyword matching)

**Query Rewriting Enhancements:**
1. **Add crash/stability terms** for new features:
   - "feature X" → also search "feature X crash", "feature X stability", "server crash feature X"
2. **Expand technical terms** with variants:
   - "iterator" → "SectionModelIterator", "iterator crash", "FindTag"
   - "paused mode" → "edit mode", "authoring mode", "design mode"
3. **Add component filtering**:
   - Prioritize exact component matches (Modern Grid, Library Web)
   - Filter out noise (Workstation when query says Library)

**Top Priority Actions:**

1. 🔴 **Fix/Remove Invalid Tests** (retrieval_06, retrieval_15) - Cannot evaluate with wrong ground truth
2. 🟡 **Update Test Cases** with relevant retrieved issues (retrieval_01, 09, 10, 13, 14, 16)
3. 🟢 **Investigate Critical Misses** (BCIN-6577, BCVE-5784/5836, BCVE-6403) - Why didn't they match?
4. 🟢 **Implement Query Enhancement** - Add crash terms, technical variants, component filters

**Estimated Impact:**
- Fixing test cases: **6 tests** would show 20-67% precision (vs current 0%)
- Removing invalid tests: **2 tests** removed from evaluation
- Query enhancement + tuning: **+15-25% recall** on remaining tests

---

### retrieval_01 (BCIN-6634): Modern Grid layout optimization — Fit to Container/Content experience improvement

- **Query**: Creating QA plan for BCIN-6634 Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior
- **Rewritten Queries**: ['Modern Grid layout optimization fit to container and content', 'grid column width calculation cut-offs truncation defects', 'regressions in modern grid fit-to-container responsive behavior']
- **Expected Issues**: ['BCIN-6594', 'BCIN-6577', 'BCIN-6560']
- **Retrieved Issues**: ['BCED-3041', 'BCED-3033', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']
- **Matched**: []
- **Missing**: ['BCIN-6560', 'BCIN-6577', 'BCIN-6594']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCED-3041** | "Merge repetitive cells" doesn't work for modern grids with Compact layout | Modern Grid ✓ | ✅ **RELEVANT** | Same component (Modern Grid), related layout issue with Compact arrangement which is part of layout optimization features |
| **BCED-3033** | Attribute form disappears in modern grid with compact layout | Modern Grid ✓ | ✅ **RELEVANT** | Same component, Compact layout context, involves content display/disappearing (similar to cut-off symptoms) |
| **BCEN-360** | Unspecified error when opening dashboard in Library after upgrade | Engine/Library ✗ | ❌ **IRRELEVANT** | Different component (engine error), no connection to Modern Grid or layout optimization |
| **BCED-3067** | Grid shrinks to 0 cm when switching from "fit to container" to "fixed" with Outline | Modern Grid ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH** - Directly addresses Fit to Container behavior, column sizing bugs, grid layout issues |
| **BCIN-5272** | Despite "fit to content", values crop in modern grid with Compact arrangement | Modern Grid ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH** - Core query topic: Fit to Content not working, values cropping/truncation, same symptoms as query |
| **BCED-3100** | Modern Grid with Outline doesn't display attribute names in columns section | Modern Grid ✓ | ⚠️ **POTENTIALLY RELEVANT** | Same component and layout context (Outline mode), display issue but not specifically Fit to Container/Content |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCIN-6594** | Weird values instead of null in Modern Grid with "Enable outline" | Modern Grid + Outline + Display issue | ⚠️ Related to Outline mode but **NOT** about Fit to Container/Content - more about data rendering |
| **BCIN-6577** | Columns don't resize to fit content, values cut off with ellipsis | **PERFECT MATCH** - Fit to content failure, column resize, truncation | ✅✅ **CRITICAL MISS** - This should have been retrieved! Exact query match (Fit to Content, cut-offs, resize) |
| **BCIN-6560** | Focus in modern grid has low contrast ratio, cell border too thin | Modern Grid accessibility issue | ❌ **NOT RELEVANT** - Accessibility/contrast issue, not layout optimization or Fit to Container/Content |

**Mitigation Recommendation:**

1. ✅ **Update Test Case - Add to expected_issues:**
   - `BCED-3041` - Relevant Modern Grid Compact layout issue
   - `BCED-3033` - Relevant Modern Grid Compact layout with content display issues  
   - `BCED-3067` - **Highly relevant** Fit to Container sizing bug
   - `BCIN-5272` - **Highly relevant** Fit to Content cropping/truncation issue

2. ❌ **Update Test Case - Remove from expected_issues:**
   - `BCIN-6560` - Not related to layout optimization (accessibility focus)
   - `BCIN-6594` - Marginally related (Outline mode but not Fit to Container/Content)

3. ⚠️ **Investigate Retrieval Miss:**
   - `BCIN-6577` should have been retrieved - **perfect match** for query semantics (Fit to Content, column resize, truncation)
   - **Possible causes:** 
     - Query rewriting didn't capture "resize" or "ellipsis" keywords
     - Embedding similarity didn't match despite semantic overlap
     - Issue may not have rich enough description/category tags in RAG DB

4. **Hyperparameter Tuning Suggestions:**
   - Current `alpha=0.7, limit=2` retrieved 6 total issues (3 queries × 2 each)
   - **Increase `limit` from 2 to 3** per query to capture more candidates (would have helped catch BCIN-6577)
   - **Adjust `alpha` to 0.75** to slightly favor vector search (semantic similarity) over keyword match
   - Consider reranking by component match (Modern Grid) to filter out irrelevant issues like BCEN-360

**Summary:**
- **Good news:** 4 out of 6 retrieved issues are relevant (67% precision if test case updated)
- **Problem:** Critical miss on BCIN-6577 (exact semantic match) + noise from BCEN-360 (engine error)
- **Root cause:** Test case expected_issues includes 1 irrelevant (BCIN-6560) and 1 marginally relevant (BCIN-6594) issue while missing highly relevant retrieved issues

---

### retrieval_05 (BCDA-3039): Dashboard filter editing in paused mode for MSAS live connect

- **Query**: Creating QA plan for BCDA-3039 Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard
- **Rewritten Queries**: ['MSAS live connect dashboard paused mode editing filters in-canvas selector derived elements', 'live connect BI dashboards paused mode interaction restrictions and regressions', 'dashboard filter editing and derived elements defects performance issues']
- **Expected Issues**: ['BCIN-6653', 'BCIN-6567']
- **Retrieved Issues**: ['BCEN-2301', 'BCFR-3267', 'BCFR-3253', 'BCVE-465', 'BCDA-95', 'BCDA-5692']
- **Matched**: []
- **Missing**: ['BCIN-6567', 'BCIN-6653']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCEN-2301** | Dashboard with cubes performs differently with in-canvas vs filter panel filters | Dashboard Filters ✓ | ⚠️ **POTENTIALLY RELEVANT** | Same feature area (dashboard filters, in-canvas context) but missing key concepts: paused mode, MSAS live connect |
| **BCFR-3267** | LeanCollection error in live dashboards with HTML container | Live Dashboard ✓ | ⚠️ **POTENTIALLY RELEVANT** | Shares "live connect" component but focuses on crashes/errors, not filter editing functionality |
| **BCFR-3253** | LeanCollection error in live dashboards with HTML container | Live Dashboard ✓ | ⚠️ **POTENTIALLY RELEVANT** | Duplicate of BCFR-3267, same relevance assessment |
| **BCVE-465** | Unable to display axis lines on iPad in waterfall charts | Visualization (iPad) ✗ | ❌ **IRRELEVANT** | Different component (chart rendering on mobile), no connection to dashboard filters or live connect |
| **BCDA-95** | Visualizations break after changing a filter | Dashboard Filters ✓ | ⚠️ **POTENTIALLY RELEVANT** | Dashboard filter interaction issues, but not specific to paused mode or live connect; symptoms (zoom issues) differ |
| **BCDA-5692** | Multiple filters reset after clicking "Apply" | Dashboard Filters ✓ | ⚠️ **POTENTIALLY RELEVANT** | Filter application behavior, but not related to paused mode, live connect, or in-canvas editing |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCIN-6653** | Unable to create "In List" filters locally in Workstation | Workstation/Library filter **editing** workflow | ✅ **RELEVANT** - Matches "editing filters" concept; Workstation is related to authoring/editing context (similar to paused mode editing) |
| **BCIN-6567** | Issue when importing lists into filters in Workstation | Workstation filter **editing** workflow (import) | ✅ **RELEVANT** - Matches filter editing theme; Workstation authoring aligns with paused mode editing workflow |

**Mitigation Recommendation:**

1. ❌ **Do NOT add retrieved issues to expected_issues:**
   - None of the 6 retrieved issues have strong relevance to the query's core concepts:
     - **BCEN-2301, BCDA-95, BCDA-5692**: Dashboard filters but missing "paused mode" and "MSAS live connect" context
     - **BCFR-3267, BCFR-3253**: Live connect but focus on crashes, not filter editing
     - **BCVE-465**: Completely irrelevant (iPad visualization)

2. ✅ **Keep expected_issues unchanged:**
   - `BCIN-6653` and `BCIN-6567` are both relevant to filter editing workflows
   - Both involve Workstation/Library authoring context which relates to paused mode editing

3. ⚠️ **Root Cause Analysis - Why Retrieval Failed:**
   - **Query specificity problem**: The query combines 3 very specific concepts:
     1. "Paused mode" (editing state)
     2. "MSAS live connect" (data source type)
     3. "Filter editing" (functionality)
   - **Semantic mismatch**: RAG DB likely doesn't have enough documents with all 3 concepts together
   - **Query rewriting issue**: Rewritten queries focus on "live connect" and "filter editing" but may not have captured the "paused mode editing" or "in-canvas selector" nuances
   - **Expected issues mismatch**: BCIN-6653 and BCIN-6567 are about **Workstation filter editing**, not specifically "paused mode" or "MSAS live connect"

4. **Hyperparameter Tuning Suggestions:**
   - **Increase `limit` from 2 to 4** to cast a wider net for sparse/specific queries
   - **Reduce `alpha` from 0.7 to 0.6** to favor keyword matching for specific technical terms like "MSAS", "paused mode", "in-canvas selector"
   - **Query enhancement**: Rewrite should include synonyms/related terms:
     - "paused mode" → "authoring mode", "edit mode", "design mode"
     - "MSAS live connect" → "live data connection", "direct query mode", "MSAS datasets"
     - "in-canvas selector" → "filter selector", "embedded filter", "dashboard filter component"

5. **Test Case Quality Issue:**
   - The expected issues (BCIN-6653, BCIN-6567) don't actually match the query specifics:
     - They're about **Workstation** (not Library Web Consumption + paused mode)
     - They're about **general filter editing**, not "paused mode for MSAS live connect"
   - **Recommendation**: Update test case expected_issues to reflect either:
     - (A) Broaden query to "Dashboard filter editing in authoring/editing contexts" (matches current expected issues)
     - (B) Find different expected issues that specifically involve "paused mode" + "live connect" scenarios

**Summary:**
- **Critical finding:** The test case itself may have mismatched expected issues
- **Retrieval quality:** Retrieved issues are tangentially related but lack query specificity (paused mode, MSAS live connect)
- **Root cause:** Query combines 3 rare/specific concepts; RAG DB likely has sparse coverage; expected issues don't align with query specifics
- **Action:** Review test case design - either update query to match expected issues OR find new expected issues that match query

---

### retrieval_06 (BCDA-3032): Dynamic date filter options in dashboard filter panel

- **Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption
- **Rewritten Queries**: ['dashboard filter panel dynamic date filters authoring and consumption', 'relative and custom date range filter defects regressions dashboard', 'dashboard filter panel performance and UX issues with date pickers']
- **Expected Issues**: ['BCIN-6653', 'BCDA-7450']
- **Retrieved Issues**: ['BCDA-5692', 'BCEN-2301', 'BCDA-5654', 'BCDA-5836']
- **Matched**: []
- **Missing**: ['BCDA-7450', 'BCIN-6653']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCDA-5692** | Multiple filters reset after clicking "Apply" | Dashboard Filters ✓ | ⚠️ **POTENTIALLY RELEVANT** | Dashboard filter panel behavior issue, but not specifically about date filters or dynamic options |
| **BCEN-2301** | Dashboard with cubes performs differently with in-canvas vs filter panel filters | Dashboard Filters ✓ | ⚠️ **POTENTIALLY RELEVANT** | Filter panel context, performance aspect, but not date-specific |
| **BCDA-5654** | Behavior of Search Box in dashboard filter changes after upgrade | Dashboard Filters ✓ | ❌ **IRRELEVANT** | Search box functionality, not date filter options |
| **BCDA-5836** | Text Search selectors do not work correctly after upgrade | Dashboard Filters ✓ | ❌ **IRRELEVANT** | Text search selectors, completely unrelated to date filters |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCIN-6653** | Unable to create "In List" filters locally in Workstation | Filter editing in authoring context | ❌ **NOT RELEVANT** - "In List" filters are NOT date filters; wrong expected issue |
| **BCDA-7450** | Attributes from SuperCube in Search Boxes cause progressive search failure | Progressive search + cube filters | ❌ **NOT RELEVANT** - Search box with cubes, not date filter panel |

**Mitigation Recommendation:**

1. ❌ **Test Case Quality Issue - CRITICAL:**
   - **Neither expected issue is relevant to the query!**
   - Query asks for "dynamic date filter options" but expected issues are about:
     - BCIN-6653: "In List" filters (not date-related)
     - BCDA-7450: Search box progressive search (not date filter panel)
   - **This test case is fundamentally broken**

2. ❌ **Do NOT add retrieved issues:**
   - None are specifically about date filters or dynamic date options
   - All are generic filter panel/search issues

3. ⚠️ **Action Required:**
   - **Rewrite test case entirely** with proper expected issues related to:
     - Date filter panel features
     - Dynamic date ranges (relative dates, custom ranges)
     - Date picker UX issues
     - Date filter authoring/consumption modes
   - OR remove this test case if no relevant date filter issues exist in RAG DB

4. **Root Cause - Query vs Expected Mismatch:**
   - Query is highly specific: "dynamic date filter options in dashboard filter panel"
   - Expected issues don't match this specificity at all
   - Retrieved issues show RAG tried to match "filter panel" broadly, which is correct behavior
   - **Problem is with test case design, not retrieval system**

**Summary:**
- **Critical finding:** Test case has incorrect expected issues - neither relates to date filters
- **Retrieval behavior:** Correct - system matched "filter panel" broadly since no date-specific matches exist
- **Action:** Fix or remove this test case; cannot evaluate retrieval quality with invalid ground truth

---

### retrieval_08 (BCDA-7522): Maximize visualization in dashboard panel stack

- **Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard
- **Rewritten Queries**: ['dashboard panel maximize visualization to full screen behavior', 'dashboard layout resizing and panel expansion regressions', 'visualization panel maximize minimize state management and shortcuts']
- **Expected Issues**: ['BCVE-6403']
- **Retrieved Issues**: ['BCVE-465', 'BCDA-95', 'BCDA-5692', 'BCDA-2195', 'BCDA-2181']
- **Matched**: []
- **Missing**: ['BCVE-6403']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCVE-465** | Unable to display axis lines on iPad in waterfall charts | Visualization (iPad) ✗ | ❌ **IRRELEVANT** | Chart rendering on mobile, no connection to panel maximize/minimize |
| **BCDA-95** | Visualizations break after changing a filter | Dashboard + Visualization ✓ | ⚠️ **POTENTIALLY RELEVANT** | Dashboard visualization display issues (zoom/resize problems), but caused by filters not maximize/minimize |
| **BCDA-5692** | Multiple filters reset after clicking "Apply" | Dashboard Filters ✗ | ❌ **IRRELEVANT** | Filter application issue, not panel/visualization resizing |
| **BCDA-2195** | Freeform Layout dashboard does not display Selector completely in small screen iPad | Dashboard Layout ✓ | ⚠️ **POTENTIALLY RELEVANT** | Layout/sizing issue in dashboard, but about selector display not maximize feature |
| **BCDA-2181** | Elements change position/size when copying between dashboard pages in freeform style | Dashboard Layout ✓ | ⚠️ **POTENTIALLY RELEVANT** | Dashboard freeform layout sizing/position issue; related to layout management but not maximize functionality |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCVE-6403** | MSTRSvr Crash in MOpenXML::DashboardUtils::hCalculateRelativeXY | Dashboard layout calculation crash | ✅ **RELEVANT** - Crash in dashboard layout utils (hCalculateRelativeXY suggests position/size calculation); likely relates to panel resizing/maximize operations |

**Mitigation Recommendation:**

1. ⚠️ **Weak Retrieved Relevance:**
   - Only BCDA-95, BCDA-2195, BCDA-2181 have tangential relevance (dashboard layout/sizing)
   - None specifically address maximize/minimize panel functionality
   - BCVE-465 and BCDA-5692 are completely irrelevant

2. ✅ **Expected Issue is Reasonable:**
   - BCVE-6403 (crash in hCalculateRelativeXY) likely relates to panel resize/maximize calculations
   - This is a valid expected issue for the query

3. ⚠️ **Root Cause - Semantic Gap:**
   - Query uses terms: "maximize", "visualization panel", "full screen"
   - Expected issue (crash) may not have description with those exact terms
   - Retrieval focused on "dashboard layout" broadly, missing the specific crash issue

4. **Hyperparameter Tuning Suggestions:**
   - **Increase `limit` from 2 to 3-4** to cast wider net for rare/specific issues
   - **Adjust query rewriting** to include crash-related terms:
     - "maximize visualization" → also search "panel expansion crash", "layout calculation error", "resize crash"
   - **Consider adding crash/stability keywords** to rewritten queries for features with known stability risks

5. **Test Case Recommendation:**
   - Keep BCVE-6403 as expected (valid)
   - Consider adding BCDA-2195 and BCDA-2181 as potentially relevant (dashboard freeform layout issues)
   - Remove BCVE-465, BCDA-5692 from consideration (irrelevant)

**Summary:**
- **Issue:** Retrieved issues are weakly related; critical crash issue (BCVE-6403) was missed
- **Root cause:** Semantic mismatch - crash descriptions may not contain "maximize" keywords
- **Recommendation:** Enhance query rewriting to include stability/crash terms for new features

---

### retrieval_09 (BCVE-5670): Visualization-level color palette for more chart types

- **Query**: Creating QA plan for BCVE-5670 Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series
- **Rewritten Queries**: ['visualization-level color palette support for multiple chart types', 'histogram boxplot sankey time series theming color palette defects', 'regressions when extending visualization color configuration to new chart types']
- **Expected Issues**: ['BCEN-4303', 'BCEN-4346', 'BCEN-4323']
- **Retrieved Issues**: ['BCED-1949', 'BCIN-289', 'BCIN-278', 'BCVE-465', 'BCDA-95']
- **Matched**: []
- **Missing**: ['BCEN-4303', 'BCEN-4323', 'BCEN-4346']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCED-1949** | Embedded bar graphs do not use set colors with multiple dashboards in Native Embedding | Visualization Color ✓ | ✅ **RELEVANT** | Color palette issue in visualizations (bar graphs); embedding context but same color configuration problem |
| **BCIN-289** | Waterfall visualization missing All column on iOS Library Mobile | Visualization (Waterfall) ✓ | ⚠️ **POTENTIALLY RELEVANT** | Waterfall chart issue, but about missing column not color palette |
| **BCIN-278** | Sankey diagram color updates do not display correctly on iPad | Visualization Color ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH** - Sankey (mentioned in query) + color issue; directly relevant to color palette configuration |
| **BCVE-465** | Unable to display axis lines on iPad in waterfall charts | Visualization (iPad) ✗ | ❌ **IRRELEVANT** | Chart rendering issue but unrelated to color palette |
| **BCDA-95** | Visualizations break after changing a filter | Dashboard ✗ | ❌ **IRRELEVANT** | Filter-induced zoom issue, not color palette |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCEN-4303** | MSTRSvr Crash in MCOMShared::hPostProcessForDocumentResolution | Engine crash during document processing | ⚠️ **UNCLEAR** - Need description to verify if related to color palette/theme crashes |
| **BCEN-4346** | [Patch DE] MSTRSvr Crash in MCOMShared::hPostProcessForDocumentResolution | Same crash (patch version) | ⚠️ **UNCLEAR** - Duplicate of BCEN-4303 |
| **BCEN-4323** | MSTRSvr Crash in MCOMShared::hPostProcessForDocumentResolution (m2021) | Same crash (m2021 branch) | ⚠️ **UNCLEAR** - Duplicate of BCEN-4303 |

**Mitigation Recommendation:**

1. ✅ **Update Test Case - Add Retrieved Issues:**
   - `BCED-1949` - Relevant color configuration issue in visualizations
   - `BCIN-278` - **Highly relevant** - Sankey color issue (Sankey is explicitly mentioned in query)

2. ⚠️ **Investigate Expected Issues:**
   - All 3 expected issues are **the same crash** (MCOMShared::hPostProcessForDocumentResolution)
   - **Need to verify:** Are these crashes specifically related to color palette/theme operations?
   - If yes, these are valid expected issues
   - If no, these should be removed from expected_issues

3. ⚠️ **Test Case Quality Concern:**
   - Having 3 duplicate issues (same crash in different versions/patches) as expected results inflates the expected count
   - Should consolidate to 1 representative issue
   - Expected issues description says "Engine Stability - Report Theme / Color Palette Crashes" which suggests these ARE color-related

4. **Retrieval Performance:**
   - **Good:** Found BCIN-278 (Sankey color) - directly matches query
   - **Good:** Found BCED-1949 (visualization color configuration)
   - **Miss:** Didn't retrieve engine crash issues (BCEN-43xx series)

5. **Hyperparameter Tuning:**
   - **Add crash/stability terms** to query rewriting:
     - "color palette defects" → also "color palette crash", "theme engine crash", "color configuration stability"
   - **Increase `limit` from 2 to 3** to capture more chart-type specific issues (Histogram, Boxplot, Time series)

**Summary:**
- **Good news:** Retrieved 2 relevant issues (BCED-1949, BCIN-278) including exact Sankey color match
- **Problem:** Missed engine crash issues; need to verify if crashes are actually color-related
- **Test case issue:** 3 expected issues are duplicates (same crash); should consolidate
- **Recommendation:** Add BCED-1949 and BCIN-278; investigate if BCEN-43xx crashes are truly color-palette related

---

### retrieval_10 (BCED-3541): Unify element icons in Dashboard for consistency

- **Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity
- **Rewritten Queries**: ['dashboard UI icon consistency and standardization changes', 'visual regression and layout issues after icon set updates', 'accessibility and usability defects related to dashboard icons']
- **Expected Issues**: ['BCVE-4222', 'BCDA-6709']
- **Retrieved Issues**: ['BCDA-7122', 'BCDA-6846', 'BCDA-6664', 'BCDA-6880', 'BCDA-217', 'BCVE-465', 'BCDA-95', 'BCED-3041', 'BCED-3033', 'BCDA-6848', 'BCVE-5254', 'BCED-3869', 'BCIN-6594', 'BCIN-6560']
- **Matched**: []
- **Missing**: ['BCDA-6709', 'BCVE-4222']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCDA-7122** | 'Maximize' tooltip displays instead of 'Minimize' tooltip | Dashboard UI/Tooltips ✓ | ✅ **RELEVANT** | UI consistency issue with tooltip labels; related to icon/UI element standardization |
| **BCDA-6846** | Transaction Report input field appears outside Library interface | UI Layout ✓ | ⚠️ **POTENTIALLY RELEVANT** | UI positioning issue but not icon-specific |
| **BCDA-6664** | Disable sliding/swiping transitions when switching dashboard pages | Dashboard Navigation ✗ | ❌ **IRRELEVANT** | Navigation transitions, unrelated to icons |
| **BCDA-6880** | App randomly loads to default landing page on iPhone | Mobile Navigation ✗ | ❌ **IRRELEVANT** | Navigation routing issue, not UI icons |
| **BCDA-217** | Transaction services icon not visible on Modern Grid with smallest cell padding | Dashboard Icons ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH** - Icon visibility issue in dashboard; directly related to icon display consistency |
| **BCVE-465** | Unable to display axis lines on iPad | Visualization ✗ | ❌ **IRRELEVANT** | Chart rendering, not dashboard icons |
| **BCDA-95** | Visualizations break after changing filter | Dashboard ✗ | ❌ **IRRELEVANT** | Filter-zoom issue, not icons |
| **BCED-3041** | "Merge repetitive cells" doesn't work for modern grids | Modern Grid ✗ | ❌ **IRRELEVANT** | Grid layout, not icons |
| **BCED-3033** | Attribute form disappears in modern grid | Modern Grid ✗ | ❌ **IRRELEVANT** | Grid content display, not icons |
| **BCDA-6848** | Maximize and Context Menu icons not visible in high contrast mode | Dashboard Icons ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH** - Icon visibility in accessibility mode; directly relates to icon consistency/clarity |
| **BCVE-5254** | Screen reader doesn't announce menu item state in visualization context menu | Accessibility ✓ | ⚠️ **POTENTIALLY RELEVANT** | Accessibility/UI but about screen reader, not icon display |
| **BCED-3869** | "Show data" dialog has incorrect heading structure | UI/Accessibility ✗ | ❌ **IRRELEVANT** | Dialog heading structure, not icons |
| **BCIN-6594** | Weird values in Modern Grid with outline | Modern Grid ✗ | ❌ **IRRELEVANT** | Data display issue, not icons |
| **BCIN-6560** | Focus in modern grid has low contrast | Modern Grid Accessibility ✗ | ❌ **IRRELEVANT** | Accessibility contrast, not icons |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCVE-4222** | More Options menu button disappears but tooltip continues to display in Library | UI behavior issue with menu/tooltip | ✅ **RELEVANT** - UI consistency issue related to menu icons/tooltips; similar to BCDA-7122 |
| **BCDA-6709** | Text is cropped in table of contents updated-by section in Library | UI/TOC display issue | ⚠️ **MARGINALLY RELEVANT** - TOC UI issue but not specifically about icons |

**Mitigation Recommendation:**

1. ✅ **Update Test Case - Add Retrieved Issues:**
   - `BCDA-7122` - Tooltip/UI consistency (Maximize/Minimize)
   - `BCDA-217` - **Highly relevant** - Icon visibility issue in dashboard
   - `BCDA-6848` - **Highly relevant** - Icon visibility in high contrast/accessibility mode

2. ✅ **Keep Expected Issues:**
   - `BCVE-4222` - Relevant (menu button/tooltip UI issue)
   - `BCDA-6709` - Marginally relevant but keep (TOC UI consistency)

3. ❌ **Noise Issues to Ignore:**
   - 10 out of 14 retrieved issues are **irrelevant** (BCDA-6664, BCDA-6880, BCVE-465, BCDA-95, BCED-3041, BCED-3033, BCED-3869, BCIN-6594, BCIN-6560, BCVE-5254)
   - These represent 71% noise in retrieval results

4. **Root Cause - Query Too Broad:**
   - Query terms "dashboard UI", "visual regression", "accessibility" are generic
   - Retrieved many dashboard/accessibility issues unrelated to icons
   - Need more specific query focusing on **icon visibility, icon display, icon consistency**

5. **Hyperparameter Tuning:**
   - **Reduce `limit` or add reranking** to filter out noise
   - **Refine query rewriting:**
     - "dashboard UI icon consistency" → "dashboard icon visibility", "icon display issues", "icon rendering defects"
     - Add negative terms to avoid noise: exclude "grid", "filter", "navigation"
   - **Consider component-based filtering:** Prioritize issues tagged with "icons", "tooltips", "UI-elements"

**Summary:**
- **Good news:** Found 3 highly relevant issues (BCDA-7122, BCDA-217, BCDA-6848) about icon/tooltip UI
- **Problem:** 71% noise (10/14 irrelevant) due to overly broad query terms
- **Root cause:** Generic accessibility/UI terms retrieved many non-icon issues
- **Recommendation:** Add relevant issues; refine query to be more icon-specific to reduce noise

---

### retrieval_13 (BCEN-4386): Dashboard contextual link configuration for attributes and metrics

- **Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations
- **Rewritten Queries**: ['configure dashboard contextual link availability on attributes and metrics', 'visualization context menu links behavior attributes metrics dashboards', 'regressions with dashboard contextual links on attribute metric cells']
- **Expected Issues**: ['BCDA-6855']
- **Retrieved Issues**: ['BCDA-5736', 'BCFR-3343', 'BCVE-465', 'BCDA-95', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']
- **Matched**: []
- **Missing**: ['BCDA-6855']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCDA-5736** | Dashboard page renders blank when using contextual linking to a page in Library | Contextual Linking ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH** - Contextual linking functionality in dashboard; directly related to query |
| **BCFR-3343** | Level metrics are not working to ignore attributes for certain metrics | Metrics Calculation ✗ | ❌ **IRRELEVANT** | Metric calculation logic, not contextual links |
| **BCVE-465** | Unable to display axis lines on iPad | Visualization ✗ | ❌ **IRRELEVANT** | Chart rendering, unrelated to contextual links |
| **BCDA-95** | Visualizations break after changing filter | Dashboard ✗ | ❌ **IRRELEVANT** | Filter-zoom issue, not contextual links |
| **BCEN-360** | Unspecified error when opening dashboard | Engine Error ✗ | ❌ **IRRELEVANT** | General error, not contextual link specific |
| **BCED-3067** | Grid shrinks to 0 cm with fit to container | Modern Grid ✗ | ❌ **IRRELEVANT** | Grid layout, unrelated to contextual links |
| **BCIN-5272** | Despite "fit to content", values crop in modern grid | Modern Grid ✗ | ❌ **IRRELEVANT** | Grid sizing, not contextual links |
| **BCED-3100** | Modern Grid with Outline doesn't display attribute names | Modern Grid ✗ | ❌ **IRRELEVANT** | Grid display, not contextual links |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCDA-6855** | Phishing risk in file sharing | Security/URL validation issue | ⚠️ **UNCLEAR** - Summary doesn't obviously relate to contextual links; may be about share link security which could relate to link configuration |

**Mitigation Recommendation:**

1. ✅ **Update Test Case - Add Retrieved Issue:**
   - `BCDA-5736` - **Highly relevant** - Exact match on contextual linking in dashboard

2. ⚠️ **Investigate Expected Issue:**
   - BCDA-6855 "Phishing risk in file sharing" - Unclear how this relates to contextual link **configuration** on attributes/metrics
   - Expected category says "Security & URL Validation – Share Links API"
   - May be about share link validation, not contextual linking within visualizations
   - **Recommendation:** Verify if this issue is actually about contextual links or if it's misclassified

3. ❌ **Significant Noise (75%):**
   - 6 out of 8 retrieved issues are completely irrelevant
   - Issues about metrics calculation, grid layout, filters - no connection to contextual links

4. **Root Cause - Query Specificity:**
   - Query terms "contextual link" successfully matched BCDA-5736
   - But also retrieved many unrelated dashboard/visualization issues
   - Terms "attributes and metrics" may have contributed to noise (matched grid issues with attributes)

5. **Hyperparameter Tuning:**
   - **Query rewriting needs improvement:**
     - Focus more on "contextual linking" as primary term
     - Add related terms: "hyperlink", "drill-through", "navigation links", "link configuration"
   - **Increase precision filtering:** 
     - Prioritize issues with "link", "navigation", "hyperlink" in description
     - Filter out grid/layout issues

**Summary:**
- **Good news:** Found 1 highly relevant issue (BCDA-5736) - exact match on contextual linking
- **Problem:** 75% noise + unclear if expected issue (BCDA-6855 phishing) is actually about contextual links
- **Recommendation:** Add BCDA-5736; investigate BCDA-6855's actual relevance; improve query to focus on linking/navigation terms

---

### retrieval_14 (BCIN-6634): Cross-feature: Modern Grid export to Excel risk areas

- **Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?
- **Rewritten Queries**: ['Modern Grid Excel export Fit to Content sizing stability risks', 'Modern Grid export iterator usage concurrency and memory regressions', 'Excel export workflows grid layout Fit to Content defects and crashes']
- **Expected Issues**: ['BCVE-5836', 'BCVE-5784']
- **Retrieved Issues**: ['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560', 'BCVE-3343']
- **Matched**: []
- **Missing**: ['BCVE-5784', 'BCVE-5836']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCVE-5633** | PDF export of modern grid with expanded data fails with renderer engine error | Modern Grid Export ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH** - Modern Grid export failure (PDF not Excel, but same export domain); renderer engine crash |
| **BCVE-5619** | Blue line of hidden column displayed in PDF export | Grid Export ✓ | ✅ **RELEVANT** | Grid export display issue (PDF); related to export formatting/rendering |
| **BCVE-5613** | "2 Lines" grid title bars in Excel export after reverting to "1 Line" | Grid Excel Export ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH** - Modern Grid Excel export formatting issue; directly related to query |
| **BCEN-360** | Unspecified error when opening dashboard | Engine Error ✗ | ❌ **IRRELEVANT** | General error, not export-specific |
| **BCED-3067** | Grid shrinks to 0 cm with fit to container | Modern Grid Layout ✓ | ⚠️ **POTENTIALLY RELEVANT** | Fit to Container sizing bug; may affect export sizing but not export-specific |
| **BCIN-5272** | Despite "fit to content", values crop in modern grid | Modern Grid Sizing ✓ | ⚠️ **POTENTIALLY RELEVANT** | Fit to Content issue; may affect export but not export-specific crash/stability |
| **BCED-3100** | Modern Grid with Outline doesn't display attribute names | Modern Grid Display ✗ | ❌ **IRRELEVANT** | Display issue in grid, not export-related |
| **BCIN-6594** | Weird values in Modern Grid with outline | Modern Grid Data ✗ | ❌ **IRRELEVANT** | Data rendering, not export |
| **BCIN-6560** | Focus in modern grid has low contrast | Modern Grid Accessibility ✗ | ❌ **IRRELEVANT** | Accessibility, not export |
| **BCVE-3343** | Exported dashboard to Excel outputs XML/HTML instead of Excel | Dashboard Excel Export ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH** - Excel export failure; outputs wrong format; export workflow issue |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCVE-5836** | MSTRSvr Crash in CDSSRWSectionModelIterator::FindTag | Export iterator crash | ✅✅ **CRITICAL** - Crash in iterator (FindTag); directly relates to "iterator usage" in query; stability risk |
| **BCVE-5784** | MSTRSvr Crash in CDSSRWSectionModelIterator::FindTag | Same iterator crash | ✅✅ **CRITICAL** - Same as BCVE-5836; iterator crash during export |

**Mitigation Recommendation:**

1. ✅ **Update Test Case - Add Retrieved Issues:**
   - `BCVE-5633` - **Highly relevant** - Modern Grid export crash (PDF export renderer error)
   - `BCVE-5613` - **Highly relevant** - Excel export formatting issue with grid
   - `BCVE-3343` - **Highly relevant** - Excel export outputs wrong format
   - `BCVE-5619` - Relevant - Grid export display issue

2. ✅ **Keep Expected Issues:**
   - `BCVE-5784` and `BCVE-5836` are both **critical** - Iterator crashes during export (matches "iterator usage" in query)

3. ⚠️ **Critical Retrieval Miss:**
   - Both expected issues (iterator crashes) were **not retrieved**
   - These are **exactly** what the query asks for: "iterator usage... stability risks"
   - Query explicitly mentions "iterator" but retrieval missed these crash issues

4. **Root Cause - Semantic Mismatch:**
   - Retrieved general export issues (formatting, rendering) successfully
   - **Failed to retrieve crashes** with "CDSSRWSectionModelIterator::FindTag"
   - Possible reasons:
     - Stack trace terms (CDSSRWSectionModelIterator, FindTag) not in embeddings
     - "Iterator" term in query didn't match "SectionModelIterator" in crash
     - Crash descriptions may not explicitly mention "Modern Grid" or "Excel export"

5. **Hyperparameter Tuning:**
   - **Query rewriting enhancement:**
     - "iterator usage" → add "iterator crash", "SectionModelIterator", "FindTag error"
     - Add crash-specific terms: "MSTRSvr crash", "server crash", "export crash"
   - **Increase `limit` from 2 to 3-4** to cast wider net for stability/crash issues
   - **Consider adding crash severity filtering:** Prioritize issues with crash/stability keywords

**Summary:**
- **Good news:** Retrieved 4 highly relevant export issues (67% precision)
- **Critical miss:** Both expected iterator crash issues were not retrieved despite query explicitly asking for "iterator usage stability risks"
- **Root cause:** Semantic gap between query term "iterator" and crash stack trace "SectionModelIterator::FindTag"
- **Recommendation:** Add 4 retrieved issues; enhance query rewriting to include crash-specific terms and iterator variants

---

### retrieval_15 (BCVE-5178): User-provided example: curved line smoothness setting

- **Query**: Creating QA plan for BCVE-5178 Support the smoothness setting of the curved line
- **Rewritten Queries**: ['curved line rendering smoothness setting support', 'vector chart curved line anti-aliasing and smoothing defects', 'regressions in line chart rendering quality performance jagged curves']
- **Expected Issues**: ['BCVE-5679', 'BCVE-6326']
- **Retrieved Issues**: ['BCFR-3143', 'BCIN-6594', 'BCIN-6560', 'BCDA-6713', 'BCIN-5873', 'BCDA-6709', 'BCVE-5633', 'BCVE-5619', 'BCVE-5613']
- **Matched**: []
- **Missing**: ['BCVE-5679', 'BCVE-6326']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCFR-3143** | Unexpected Incremental Rendering Behavior | Rendering ✓ | ⚠️ **POTENTIALLY RELEVANT** | General rendering issue; may relate to chart rendering but not line-specific |
| **BCIN-6594** | Weird values in Modern Grid with outline | Modern Grid ✗ | ❌ **IRRELEVANT** | Grid data display, not chart line rendering |
| **BCIN-6560** | Focus in modern grid has low contrast | Modern Grid Accessibility ✗ | ❌ **IRRELEVANT** | Accessibility, not line chart rendering |
| **BCDA-6713** | Modern grid on iPad doesn't sort nulls correctly | Modern Grid (iPad) ✗ | ❌ **IRRELEVANT** | Grid sorting, not chart rendering |
| **BCIN-5873** | Numbers overlapping in bar graph even with enough space on iPad | Bar Graph (iPad) ✓ | ⚠️ **POTENTIALLY RELEVANT** | Chart rendering issue (overlap) but different chart type (bar not line) |
| **BCDA-6709** | Text cropped in table of contents updated-by section | UI/TOC ✗ | ❌ **IRRELEVANT** | TOC display, not chart rendering |
| **BCVE-5633** | PDF export of modern grid fails with renderer engine error | Export/Rendering ✓ | ⚠️ **POTENTIALLY RELEVANT** | Renderer engine issue but grid export, not line chart |
| **BCVE-5619** | Blue line of hidden column displayed in PDF export | Export Display ✗ | ❌ **IRRELEVANT** | Grid column export, not chart line rendering |
| **BCVE-5613** | "2 Lines" grid title bars in Excel export | Grid Export ✗ | ❌ **IRRELEVANT** | Grid title formatting, not chart line rendering |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCVE-5679** | PDF export formatting and sizing issues due to monotype font not available | PDF export with font/rendering issues | ⚠️ **UNCLEAR** - Font rendering in export; may affect line chart rendering quality but not obviously about "curved line smoothness" |
| **BCVE-6326** | Icons not available in Auto Narratives dashboard email subscription | Email subscription icons missing | ❌ **NOT RELEVANT** - Icons in email, completely unrelated to curved line rendering |

**Mitigation Recommendation:**

1. ❌ **Do NOT add retrieved issues:**
   - None have strong relevance to curved line rendering or smoothness settings
   - 6 out of 9 are completely irrelevant (grids, TOC, exports)
   - Others are tangentially related to rendering but wrong context

2. ⚠️ **Test Case Quality Issue - CRITICAL:**
   - **BCVE-6326** (expected issue) is **NOT RELEVANT** - It's about icons in email subscriptions, not line charts
   - **BCVE-5679** (expected issue) is **marginally relevant** - PDF export font rendering, not curved line smoothness
   - Expected category says "PDF Export - Fonts, Emojis, Pagination & UI Elements" which has **no connection** to curved line smoothness

3. ⚠️ **Query vs Expected Issues Mismatch:**
   - Query asks for "curved line smoothness setting", "line chart rendering quality"
   - Expected issues are about PDF export fonts and email icons
   - **This is a fundamental test case design problem**

4. **Root Cause:**
   - RAG DB likely has few/no issues specifically about "curved line" or "line smoothness" settings
   - Retrieval correctly found general rendering issues (BCFR-3143, BCVE-5633) but they're not line-chart specific
   - Expected issues don't match query semantics at all

5. **Action Required:**
   - **Rewrite test case entirely** or **remove it**
   - Find issues actually related to:
     - Line chart rendering quality
     - Curved/spline line rendering
     - Anti-aliasing in charts
     - Line smoothing algorithms
   - OR change query to match expected issues (PDF export quality) but that would be a different test

**Summary:**
- **Critical finding:** Test case has invalid expected issues (PDF export fonts, email icons) for a query about curved line smoothness
- **Retrieval behavior:** Correctly tried to match "rendering" broadly but found no line-chart specific issues
- **Root cause:** Test case design problem - expected issues don't match query semantics
- **Recommendation:** Fix or remove this test case; cannot evaluate retrieval quality with mismatched ground truth

---

### retrieval_16 (BCIN-5335): Cube-based report creation in Library Web

- **Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web
- **Rewritten Queries**: ['Library Web cube-based reporting creation and editing workflows', 'OLAP cube report data aggregation filtering and drill-down issues', 'regressions in Library Web report library permissions versioning and saving']
- **Expected Issues**: ['BCIN-6567', 'BCIN-6535']
- **Retrieved Issues**: ['BCEN-2301', 'BCIN-6968', 'BCIN-6921', 'BCIN-6574', 'BCFR-3052', 'BCDA-7450', 'BCIN-2101']
- **Matched**: []
- **Missing**: ['BCIN-6535', 'BCIN-6567']
- **Precision**: 0.000
- **Recall**: 0.000
- **MRR**: 0.000

---

#### 🔍 **Retrieval Analysis & Mitigation** (Added 2026-02-10)

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| **BCEN-2301** | Dashboard with cubes performs differently with in-canvas vs filter panel filters | Cube + Dashboard ✓ | ⚠️ **POTENTIALLY RELEVANT** | Cube data source + performance, but dashboard context not Library report creation |
| **BCIN-6968** | Data automatically retrieved when creating new report from template in Library | Library Report Creation ✓ | ✅ **RELEVANT** | Library report creation workflow issue; matches "create report in Library Web" |
| **BCIN-6921** | Error details don't display when running a report in Library | Library Report Execution ✓ | ⚠️ **POTENTIALLY RELEVANT** | Library report runtime issue but not creation-specific |
| **BCIN-6574** | Error details don't display when running report in Library (duplicate of BCIN-6921) | Library Report Execution ✓ | ⚠️ **POTENTIALLY RELEVANT** | Same as BCIN-6921 |
| **BCFR-3052** | "Last update" timestamp corrupted when using Filter by Option in cube report | Cube Report ✓ | ✅ **RELEVANT** | Cube report issue with filtering; relates to cube report functionality |
| **BCDA-7450** | Attributes from SuperCube in Search Boxes cause progressive search failure | Cube + Search ✓ | ⚠️ **POTENTIALLY RELEVANT** | Cube-based data source issue but dashboard context, not Library report creation |
| **BCIN-2101** | Page-by elements in Library only displays Total, not individual elements | Library Report Display ✓ | ✅ **RELEVANT** | Library report display/rendering issue; matches Library Web context |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| **BCIN-6567** | Issue when importing lists into filters in Workstation | Workstation filter editing workflow | ❌ **NOT RELEVANT** - **Workstation** not Library Web; filter import not report creation |
| **BCIN-6535** | Library lags when editing a report with many attributes and metrics | Library report **editing** performance | ✅ **RELEVANT** - Library report editing performance; relates to report creation/authoring workflows |

**Mitigation Recommendation:**

1. ✅ **Update Test Case - Add Retrieved Issues:**
   - `BCIN-6968` - Relevant - Library report creation workflow
   - `BCFR-3052` - Relevant - Cube report functionality issue
   - `BCIN-2101` - Relevant - Library report display/rendering

2. ❌ **Update Test Case - Remove from expected_issues:**
   - `BCIN-6567` - **Not relevant** - This is about **Workstation** filter import, not Library Web cube report creation

3. ✅ **Keep in expected_issues:**
   - `BCIN-6535` - Relevant - Library report editing performance with many attributes/metrics

4. ⚠️ **Test Case Quality Issue:**
   - One expected issue (BCIN-6567) is about **Workstation**, not **Library Web**
   - Query specifically asks for "Library Web" but expected issue is wrong product

5. **Retrieval Performance:**
   - **Good:** Retrieved 3 relevant Library/cube report issues (BCIN-6968, BCFR-3052, BCIN-2101)
   - **Problem:** Didn't retrieve BCIN-6535 (Library editing performance)
   - **Correct behavior:** Didn't retrieve BCIN-6567 (Workstation issue)

6. **Hyperparameter Tuning:**
   - **Query enhancement:**
     - Add performance/lag terms: "Library report editing performance", "report creation lag", "slow report authoring"
   - **Consider adding product context filtering:** Prioritize "Library Web" or "Library" in descriptions over "Workstation"

**Summary:**
- **Good news:** Retrieved 3 relevant issues about Library/cube reports
- **Test case issue:** 1 expected issue (BCIN-6567) is about wrong product (Workstation not Library)
- **Retrieval miss:** Didn't find BCIN-6535 (Library editing performance) but correctly avoided BCIN-6567 (Workstation)
- **Recommendation:** Add 3 retrieved issues; remove BCIN-6567 (wrong product) from expected issues

---

## Appendix: All Test Case Details

### 1. retrieval_01 — FAIL

**Feature**: BCIN-6634
**Description**: Modern Grid layout optimization — Fit to Container/Content experience improvement
**Query**: Creating QA plan for BCIN-6634 Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior

**Rewritten Queries**: ['Modern Grid layout optimization fit to container and content', 'grid column width calculation cut-offs truncation defects', 'regressions in modern grid fit-to-container responsive behavior']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577', 'BCIN-6560']`
**Retrieved Issues**: `['BCED-3041', 'BCED-3033', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'compact-layout', 'visualization', 'grid', 'modern-ag-grid']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 2 |
| Matched | [] |
| Missing | ['BCIN-6560', 'BCIN-6577', 'BCIN-6594'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272'] |

### 2. retrieval_02 — PASS

**Feature**: BCIN-6637
**Description**: Modern Grid multi-form attribute support enhancement
**Query**: Creating QA plan for BCIN-6637 Enhance the multi-form attribute support in modern grid

**Rewritten Queries**: ['modern grid multi-form attribute support behavior and layout', 'modern grid attribute binding multiple form contexts defects regressions', 'modern grid rendering issues with dynamic attribute changes and performance']

**Expected Issues**: `['BCIN-6594', 'BCIN-6577']`
**Retrieved Issues**: `['BCED-3041', 'BCED-3033', 'BCIN-6594', 'BCIN-6560', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']`
**Retrieved Categories**: `['visualizations', 'modern-grid', 'compact-layout', 'accessibility', 'visualization', 'grid', 'modern-ag-grid']`

| Metric | Value |
|--------|-------|
| Precision | 0.125 |
| Recall | 0.500 |
| MRR | 0.333 |
| Artifacts | 6 |
| Matched | ['BCIN-6594'] |
| Missing | ['BCIN-6577'] |
| Extra | ['BCED-3033', 'BCED-3041', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCIN-6560'] |

### 3. retrieval_03 — PASS

**Feature**: BCIN-3759
**Description**: Modern Grid outline state persistence after user manipulations
**Query**: Creating QA plan for BCIN-3759 Maintain Outline State After End User Manipulations for Modern Grid in Library Web

**Rewritten Queries**: ['Modern Grid maintain outline state after end user manipulations', 'Library Web Modern Grid outline state persistence sorting filtering column resize drag', 'regressions defects outline state lost after user interactions modern grid']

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

**Rewritten Queries**: ['Embed SDK parallel rendering support in embedding workflow', 'incremental rendering API behavior and lifecycle for Embed SDK', 'regressions and defects in Embed SDK rendering, crashes, race conditions']

**Expected Issues**: `['BCED-4471', 'BCED-4104', 'BCED-3620']`
**Retrieved Issues**: `['BCED-3889', 'BCED-3620', 'BCED-3437', 'BCED-4471', 'BCED-4104', 'BCFR-3143']`
**Retrieved Categories**: `['embedding', 'native-sdk', 'sdk', 'workflow', 'performance', 'incremental-rendering']`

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

**Rewritten Queries**: ['MSAS live connect dashboard paused mode editing filters in-canvas selector derived elements', 'live connect BI dashboards paused mode interaction restrictions and regressions', 'dashboard filter editing and derived elements defects performance issues']

**Expected Issues**: `['BCIN-6653', 'BCIN-6567']`
**Retrieved Issues**: `['BCEN-2301', 'BCFR-3267', 'BCFR-3253', 'BCVE-465', 'BCDA-95', 'BCDA-5692']`
**Retrieved Categories**: `['performance', 'dashboards', 'filters', 'live-connect', 'no-data', 'visualization', 'layout', 'dashboard', 'panels']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 4 |
| Matched | [] |
| Missing | ['BCIN-6567', 'BCIN-6653'] |
| Extra | ['BCDA-5692', 'BCDA-95', 'BCEN-2301', 'BCFR-3253', 'BCFR-3267', 'BCVE-465'] |

### 6. retrieval_06 — FAIL

**Feature**: BCDA-3032
**Description**: Dynamic date filter options in dashboard filter panel
**Query**: Creating QA plan for BCDA-3032 Add dynamic date filter options in dashboard filter panel including both authoring and consumption

**Rewritten Queries**: ['dashboard filter panel dynamic date filters authoring and consumption', 'relative and custom date range filter defects regressions dashboard', 'dashboard filter panel performance and UX issues with date pickers']

**Expected Issues**: `['BCIN-6653', 'BCDA-7450']`
**Retrieved Issues**: `['BCDA-5692', 'BCEN-2301', 'BCDA-5654', 'BCDA-5836']`
**Retrieved Categories**: `['dashboard', 'filters', 'panels', 'performance', 'dashboards', 'search-box']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCDA-7450', 'BCIN-6653'] |
| Extra | ['BCDA-5654', 'BCDA-5692', 'BCDA-5836', 'BCEN-2301'] |

### 7. retrieval_07 — PASS

**Feature**: BCDA-3070
**Description**: Dashboard TOC horizontal content panel display
**Query**: Creating QA plan for BCDA-3070 Support display dashboard TOC content panel horizontally in Library Web Consumption

**Rewritten Queries**: ['Library Web Consumption dashboard TOC horizontal content panel layout', 'dashboard table of contents display issues horizontal scroll truncation', 'regressions in Library Web dashboard navigation and TOC rendering']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCFR-229', 'BCDA-6713', 'BCIN-5873', 'BCDA-6709', 'BCFR-2267', 'BCIN-3848', 'BCED-3049', 'BCEN-2393', 'BCVE-4222', 'BCED-3014']`
**Retrieved Categories**: `['dashboard', 'library', 'toc', 'mobile', 'ios', 'dossier', 'selection-layout-api', 'ui']`

| Metric | Value |
|--------|-------|
| Precision | 0.200 |
| Recall | 1.000 |
| MRR | 0.250 |
| Artifacts | 4 |
| Matched | ['BCDA-6709', 'BCVE-4222'] |
| Missing | [] |
| Extra | ['BCDA-6713', 'BCED-3014', 'BCED-3049', 'BCEN-2393', 'BCFR-2267', 'BCFR-229', 'BCIN-3848', 'BCIN-5873'] |

### 8. retrieval_08 — FAIL

**Feature**: BCDA-7522
**Description**: Maximize visualization in dashboard panel stack
**Query**: Creating QA plan for BCDA-7522 Allow user to maximize visualization in a panel to the entire dashboard

**Rewritten Queries**: ['dashboard panel maximize visualization to full screen behavior', 'dashboard layout resizing and panel expansion regressions', 'visualization panel maximize minimize state management and shortcuts']

**Expected Issues**: `['BCVE-6403']`
**Retrieved Issues**: `['BCVE-465', 'BCDA-95', 'BCDA-5692', 'BCDA-2195', 'BCDA-2181']`
**Retrieved Categories**: `['visualization', 'layout', 'dashboard', 'filters', 'panels', 'dashboards', 'freeform']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCVE-6403'] |
| Extra | ['BCDA-2181', 'BCDA-2195', 'BCDA-5692', 'BCDA-95', 'BCVE-465'] |

### 9. retrieval_09 — FAIL

**Feature**: BCVE-5670
**Description**: Visualization-level color palette for more chart types
**Query**: Creating QA plan for BCVE-5670 Support a visualization-level color palette for more visualization types including Histogram, Boxplot, Sankey, Time series

**Rewritten Queries**: ['visualization-level color palette support for multiple chart types', 'histogram boxplot sankey time series theming color palette defects', 'regressions when extending visualization color configuration to new chart types']

**Expected Issues**: `['BCEN-4303', 'BCEN-4346', 'BCEN-4323']`
**Retrieved Issues**: `['BCED-1949', 'BCIN-289', 'BCIN-278', 'BCVE-465', 'BCDA-95']`
**Retrieved Categories**: `['visualization', 'color', 'state-management', 'cross-platform', 'ios-web', 'layout']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 3 |
| Matched | [] |
| Missing | ['BCEN-4303', 'BCEN-4323', 'BCEN-4346'] |
| Extra | ['BCDA-95', 'BCED-1949', 'BCIN-278', 'BCIN-289', 'BCVE-465'] |

### 10. retrieval_10 — FAIL

**Feature**: BCED-3541
**Description**: Unify element icons in Dashboard for consistency
**Query**: Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity

**Rewritten Queries**: ['dashboard UI icon consistency and standardization changes', 'visual regression and layout issues after icon set updates', 'accessibility and usability defects related to dashboard icons']

**Expected Issues**: `['BCVE-4222', 'BCDA-6709']`
**Retrieved Issues**: `['BCDA-7122', 'BCDA-6846', 'BCDA-6664', 'BCDA-6880', 'BCDA-217', 'BCVE-465', 'BCDA-95', 'BCED-3041', 'BCED-3033', 'BCDA-6848', 'BCVE-5254', 'BCED-3869', 'BCIN-6594', 'BCIN-6560']`
**Retrieved Categories**: `['ui', 'navigation', 'tooltips', 'visualization', 'grid', 'ag-grid-header', 'layout', 'visualizations', 'modern-grid', 'compact-layout', 'accessibility', 'a11y', 'library']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 6 |
| Matched | [] |
| Missing | ['BCDA-6709', 'BCVE-4222'] |
| Extra | ['BCDA-217', 'BCDA-6664', 'BCDA-6846', 'BCDA-6848', 'BCDA-6880', 'BCDA-7122', 'BCDA-95', 'BCED-3033', 'BCED-3041', 'BCED-3869', 'BCIN-6560', 'BCIN-6594', 'BCVE-465', 'BCVE-5254'] |

### 11. retrieval_11 — PASS

**Feature**: BCFR-3071
**Description**: New wildcards for DB execution progress identification
**Query**: Creating QA plan for BCFR-3071 New wildcards to help identify DB execution progress while running a dashboard

**Rewritten Queries**: ['dashboard query execution progress monitoring wildcards feature tests', 'database execution status indicators in BI dashboards defects regressions', 'performance and reliability issues with dashboard query progress tracking features']

**Expected Issues**: `['BCFR-3267', 'BCFR-3253', 'BCFR-3351']`
**Retrieved Issues**: `['BCED-3063', 'BCDA-7450', 'BCFR-3267', 'BCFR-3253', 'BCFR-3343', 'BCEN-2301']`
**Retrieved Categories**: `['visualization', 'grid', 'modern-grid-execution', 'search', 'progressive', 'cube', 'dashboards', 'live-connect', 'no-data', 'dashboard', 'performance', 'mtdi', 'filters']`

| Metric | Value |
|--------|-------|
| Precision | 0.333 |
| Recall | 0.667 |
| MRR | 0.333 |
| Artifacts | 5 |
| Matched | ['BCFR-3253', 'BCFR-3267'] |
| Missing | ['BCFR-3351'] |
| Extra | ['BCDA-7450', 'BCED-3063', 'BCEN-2301', 'BCFR-3343'] |

### 12. retrieval_12 — PASS

**Feature**: BCFR-3273
**Description**: Derived metric relationship update tool for dashboard validation
**Query**: Creating QA plan for BCFR-3273 A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation

**Rewritten Queries**: ['derived metrics validation rules in analytics dashboards', 'updating metric relationships impact on dashboard calculations and regressions', 'historical defects invalid derived metric configurations causing dashboard validation failures']

**Expected Issues**: `['BCED-2018']`
**Retrieved Issues**: `['BCFR-3343', 'BCDA-7655', 'BCDA-2237', 'BCDA-2235', 'BCDA-6096', 'BCDA-2198', 'BCED-3909', 'BCED-2018']`
**Retrieved Categories**: `['dashboard', 'performance', 'mtdi', 'mobile', 'ios-ipad', 'dashboards', 'workstation', 'metric-editor', 'level-editor']`

| Metric | Value |
|--------|-------|
| Precision | 0.125 |
| Recall | 1.000 |
| MRR | 0.125 |
| Artifacts | 3 |
| Matched | ['BCED-2018'] |
| Missing | [] |
| Extra | ['BCDA-2198', 'BCDA-2235', 'BCDA-2237', 'BCDA-6096', 'BCDA-7655', 'BCED-3909', 'BCFR-3343'] |

### 13. retrieval_13 — FAIL

**Feature**: BCEN-4386
**Description**: Dashboard contextual link configuration for attributes and metrics
**Query**: Creating QA plan for BCEN-4386 Ability to configure dashboard contextual Link availability on attribute and metrics in visualizations

**Rewritten Queries**: ['configure dashboard contextual link availability on attributes and metrics', 'visualization context menu links behavior attributes metrics dashboards', 'regressions with dashboard contextual links on attribute metric cells']

**Expected Issues**: `['BCDA-6855']`
**Retrieved Issues**: `['BCDA-5736', 'BCFR-3343', 'BCVE-465', 'BCDA-95', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']`
**Retrieved Categories**: `['library', 'navigation', 'contextual-linking', 'dashboard', 'performance', 'mtdi', 'visualization', 'layout', 'grid', 'modern-ag-grid']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 6 |
| Matched | [] |
| Missing | ['BCDA-6855'] |
| Extra | ['BCDA-5736', 'BCDA-95', 'BCED-3067', 'BCED-3100', 'BCEN-360', 'BCFR-3343', 'BCIN-5272', 'BCVE-465'] |

### 14. retrieval_14 — FAIL

**Feature**: BCIN-6634
**Description**: Cross-feature: Modern Grid export to Excel risk areas
**Query**: Creating QA plan for Modern Grid Excel export. What are the stability risks with Fit to Content and iterator usage in export workflows?

**Rewritten Queries**: ['Modern Grid Excel export Fit to Content sizing stability risks', 'Modern Grid export iterator usage concurrency and memory regressions', 'Excel export workflows grid layout Fit to Content defects and crashes']

**Expected Issues**: `['BCVE-5836', 'BCVE-5784']`
**Retrieved Issues**: `['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560', 'BCVE-3343']`
**Retrieved Categories**: `['export', 'modern-grid', 'visualization', 'grid', 'modern-ag-grid', 'visualizations', 'accessibility', 'dossier', 'excel']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 4 |
| Matched | [] |
| Missing | ['BCVE-5784', 'BCVE-5836'] |
| Extra | ['BCED-3067', 'BCED-3100', 'BCEN-360', 'BCIN-5272', 'BCIN-6560', 'BCIN-6594', 'BCVE-3343', 'BCVE-5613', 'BCVE-5619', 'BCVE-5633'] |

### 15. retrieval_15 — FAIL

**Feature**: BCVE-5178
**Description**: User-provided example: curved line smoothness setting
**Query**: Creating QA plan for BCVE-5178 Support the smoothness setting of the curved line

**Rewritten Queries**: ['curved line rendering smoothness setting support', 'vector chart curved line anti-aliasing and smoothing defects', 'regressions in line chart rendering quality performance jagged curves']

**Expected Issues**: `['BCVE-5679', 'BCVE-6326']`
**Retrieved Issues**: `['BCFR-3143', 'BCIN-6594', 'BCIN-6560', 'BCDA-6713', 'BCIN-5873', 'BCDA-6709', 'BCVE-5633', 'BCVE-5619', 'BCVE-5613']`
**Retrieved Categories**: `['performance', 'incremental-rendering', 'visualizations', 'modern-grid', 'accessibility', 'library', 'mobile', 'ios', 'export']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 6 |
| Matched | [] |
| Missing | ['BCVE-5679', 'BCVE-6326'] |
| Extra | ['BCDA-6709', 'BCDA-6713', 'BCFR-3143', 'BCIN-5873', 'BCIN-6560', 'BCIN-6594', 'BCVE-5613', 'BCVE-5619', 'BCVE-5633'] |

### 16. retrieval_16 — FAIL

**Feature**: BCIN-5335
**Description**: Cube-based report creation in Library Web
**Query**: Creating QA plan for BCIN-5335 Ability to create cube-based report in Library Web

**Rewritten Queries**: ['Library Web cube-based reporting creation and editing workflows', 'OLAP cube report data aggregation filtering and drill-down issues', 'regressions in Library Web report library permissions versioning and saving']

**Expected Issues**: `['BCIN-6567', 'BCIN-6535']`
**Retrieved Issues**: `['BCEN-2301', 'BCIN-6968', 'BCIN-6921', 'BCIN-6574', 'BCFR-3052', 'BCDA-7450', 'BCIN-2101']`
**Retrieved Categories**: `['performance', 'dashboards', 'filters', 'library', 'reports', 'workflow', 'timestamps', 'drill', 'search', 'progressive', 'cube', 'analytics', 'totals']`

| Metric | Value |
|--------|-------|
| Precision | 0.000 |
| Recall | 0.000 |
| MRR | 0.000 |
| Artifacts | 5 |
| Matched | [] |
| Missing | ['BCIN-6535', 'BCIN-6567'] |
| Extra | ['BCDA-7450', 'BCEN-2301', 'BCFR-3052', 'BCIN-2101', 'BCIN-6574', 'BCIN-6921', 'BCIN-6968'] |
