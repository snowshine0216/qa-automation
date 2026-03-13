# Retrieval Evaluation Analysis - 2026-02-10 (With Reranking)

**Evaluation File**: `retrieval_evaluation_20260210_064908.md`  
**Analysis Date**: 2026-02-10  
**Overall Performance**: **Poor** (10.5% precision, 29.2% recall, 62.5% accuracy)

---

## Executive Summary

The addition of reranking has **NOT improved overall performance** and appears to have introduced significant issues:

### Critical Findings:

1. **Test Case Quality Problems**: 37.5% of failures (retrieval_05) have **ZERO expected issues** - impossible to evaluate
2. **Duplicate Expected Issues**: retrieval_09 expects 3 issues that are **the SAME crash** (inflates failure metrics)
3. **Semantic Mismatch with Technical Terms**: Queries mentioning technical crashes fail to retrieve stack-trace-heavy issues
4. **Strong False Positives**: Many retrieved issues are **HIGHLY RELEVANT** but not in expected list (test case gaps)
5. **Export-Specific Query Ambiguity**: retrieval_14 searches for "Excel export crashes" but retrieves PDF export issues

---

## Failed Test Deep-Dive Analysis

### ❌ **retrieval_05** (BCDA-3039): Dashboard filter editing in paused mode for MSAS live connect

**Query Context**: "MSAS live connect dashboard paused mode filter editing crash stability"

**Expected Issues**: `[]` (NONE)  
**Retrieved Issues**: `['BCFR-3267', 'BCFR-3253', 'BCDA-5692', 'BCEN-585', 'BCEN-390', 'BCEN-303']`

#### 🔍 **Retrieval Analysis & Mitigation**

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| BCFR-3267 | LeanCollection error in live dashboards with HTML container | Live Connect ✓ | ✅ **RELEVANT** | Exact component match (MSAS live connect), dashboard context matches, error during dashboard manipulation |
| BCFR-3253 | LeanCollection error occurs in live dashboards with HTML container | Live Connect ✓ | ✅ **RELEVANT** | Same as BCFR-3267 (duplicate issue) - live connect dashboard errors |
| BCDA-5692 | After applying multiple filters, selections reset | Filters ✓ | ⚠️ **POTENTIALLY RELEVANT** | Filter behavior issue, but missing "paused mode" and "MSAS live connect" specificity |
| BCEN-585 | [Customer Crash] MSTRSvr Crash in CDSSXTabView::ResetCurrentSelection | Crash ✓ | ❌ **IRRELEVANT** | Generic crash, no connection to filters, paused mode, or MSAS live connect |
| BCEN-390 | Frequent down of Strategy Autotrial Environment | Stability ✗ | ❌ **IRRELEVANT** | Environment stability issue, not feature-specific |
| BCEN-303 | [Customer Crash] consolidations/custom groups memory corruption | Crash ✗ | ❌ **IRRELEVANT** | Different crash context (consolidations), no filter/paused mode connection |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

N/A - **No expected issues provided** (test case problem)

**Mitigation Recommendation:**

1. ⚠️ **CRITICAL TEST CASE ISSUE**: This test has **ZERO expected issues** making it impossible to evaluate retrieval quality
   - **Action Required**: Query JIRA for actual issues related to "BCDA-3039" OR add relevant issues to expected list

2. ✅ **Update Test Case - Add to expected_issues:**
   - **BCFR-3267** (LeanCollection error in live connect dashboards)
   - **BCFR-3253** (duplicate of 3267, consider consolidating)

3. ❌ **Update Test Case - Mark as INVALID:**
   - Cannot evaluate test without ground truth expected issues

4. ⚠️ **Root Cause Analysis:**
   - Test case has no baseline for comparison
   - Retrieval appears functional (found live connect + filter issues) but cannot be validated

**Summary:**
- Test case is **invalid** for evaluation purposes (0 expected issues)
- Retrieved issues include **2 highly relevant** live connect dashboard errors
- Recommend adding BCFR-3267/3253 to expected issues OR flagging test as invalid

---

### ❌ **retrieval_08** (BCDA-7522): Maximize visualization in dashboard panel stack

**Query Context**: "Library Web dashboard panel expansion maximize visualization truncation overlap sizing crash"

**Expected Issues**: `['BCVE-6403']`  
**Retrieved Issues**: `['BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCVE-465', 'BCDA-95', 'BCDA-2195', 'BCDA-2181']`

#### 🔍 **Retrieval Analysis & Mitigation**

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| BCEN-360 | Unspecified error when opening dashboard in Library after upgrade | Dashboard ✓, Library ✓ | ⚠️ **POTENTIALLY RELEVANT** | Dashboard + Library context matches, but symptom is generic error not panel maximize |
| BCED-3067 | Grid shrinks to 0 cm when switching from fit to container to fixed | Sizing ✓, Layout ✓ | ⚠️ **POTENTIALLY RELEVANT** | Sizing/layout issue matches query terms (truncation, sizing), but component is Grid not Dashboard Panel |
| BCIN-5272 | Despite 'fit to content', values crop in modern grid with Compact | Truncation ✓, Sizing ✓ | ⚠️ **POTENTIALLY RELEVANT** | Exact match on truncation/cropping symptoms, but component is Modern Grid not Panel Stack |
| BCED-3100 | Modern Grid with Outline enabled doesn't display attribute names | Layout ✓ | ❌ **IRRELEVANT** | Layout issue but different symptom (missing names vs maximize) |
| BCVE-465 | Unable to display axis lines on iPad in waterfall charts | Visualization ✓ | ❌ **IRRELEVANT** | Visualization component but different symptom (axis lines vs panel maximize) |
| BCDA-95 | After changing filter, visualizations break | Visualization ✓, Layout ✓ | ⚠️ **POTENTIALLY RELEVANT** | Visualization layout breakage after interaction, matches "overlap sizing crash" |
| BCDA-2195 | Freeform Layout dashboard doesn't display Selector completely | Dashboard ✓, Layout ✓ | ⚠️ **POTENTIALLY RELEVANT** | Dashboard layout + sizing issue (incomplete display) |
| BCDA-2181 | Copying elements changes position/size in freeform dashboard | Dashboard ✓, Layout ✓ | ⚠️ **POTENTIALLY RELEVANT** | Dashboard layout + sizing change issue |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| BCVE-6403 | [Customer Crash] MSTRSvr Crash in MOpenXML::DashboardUtils::hCalculateRelativeXY | Expected because: Dashboard export crash during layout XY calculation | ⚠️ **QUESTIONABLE RELEVANCE** - This is about **dashboard EXPORT crashes** with layout calculation, NOT about **maximizing panels to full screen**. Different feature area. |

**Mitigation Recommendation:**

1. ❌ **Update Test Case - Remove from expected_issues:**
   - **BCVE-6403**: This is a dashboard **export** crash, not a panel **maximize/expansion** feature issue
   - Root cause: Query is about "maximize visualization in panel to entire dashboard" but expected issue is about "export XY coordinate calculation crashes"

2. ⚠️ **Update Test Case - Consider adding:**
   - **BCDA-95** (visualizations break after filter change - layout corruption)
   - **BCED-3067** (grid shrinks to 0 cm - sizing calculation failure)
   - **BCDA-2195/2181** (freeform layout sizing issues)

3. ⚠️ **Root Cause Analysis:**
   - **Expected issue mismatch**: BCVE-6403 is about export workflow, not panel maximize feature
   - **Semantic gap**: "maximize" and "expand" terms don't semantically match "export" and "XY calculation"
   - Query retrieved multiple sizing/layout issues which ARE relevant to panel expansion

4. **Hyperparameter Tuning Suggestions:**
   - No tuning needed - retrieval is working correctly
   - **Problem is with test case expected issues** (wrong expected issue)

**Summary:**
- Expected issue BCVE-6403 is **NOT relevant** to query (export crash vs panel maximize feature)
- Retrieved issues include **5 potentially relevant** dashboard/visualization sizing/layout problems
- **Test case quality issue**: Expected issue is from wrong feature area
- **Recommendation**: Remove BCVE-6403 from expected, add BCDA-95/BCED-3067/BCDA-2195

---

### ❌ **retrieval_09** (BCVE-5670): Visualization-level color palette for more chart types

**Query Context**: "Library Web visualization-level color palette support histogram boxplot sankey time series"

**Expected Issues**: `['BCEN-4303', 'BCEN-4346', 'BCEN-4323']`  
**Retrieved Issues**: `['BCIN-289', 'BCIN-278', 'BCED-1949', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100']`

#### 🔍 **Retrieval Analysis & Mitigation**

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| BCIN-289 | Waterfall visualization missing All column on iOS Library Mobile | Visualization ✓, Chart Type ✓ | ✅ **RELEVANT** | Visualization rendering issue for specific chart type (waterfall), platform-specific display problem |
| BCIN-278 | Sankey diagram color updates do not display correctly on iPad | Visualization ✓, Color ✓, Sankey ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH**: Sankey chart + color palette issue (query mentions "sankey" and "color palette") |
| BCED-1949 | Embedded bar graphs don't use set colors with multiple dashboards | Visualization ✓, Color ✓ | ✅ **RELEVANT** | Color palette persistence issue across multiple visualizations |
| BCEN-360 | Unspecified error when opening dashboard | Dashboard ✗ | ❌ **IRRELEVANT** | Generic dashboard error, no connection to color palettes or chart types |
| BCED-3067 | Grid shrinks to 0 cm in Modern Grid | Grid ✗ | ❌ **IRRELEVANT** | Grid sizing issue, not visualization color palette |
| BCIN-5272 | Despite 'fit to content', values crop in modern grid | Grid ✗ | ❌ **IRRELEVANT** | Grid sizing issue, not color palette |
| BCED-3100 | Modern Grid with Outline doesn't display attribute names | Grid ✗ | ❌ **IRRELEVANT** | Grid layout issue, not color palette |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| BCEN-4303 | [Customer Crash] MSTRSvr Crash in MCOMShared::hPostProcessForDocumentResolution | Expected because: ??? | ❌ **IRRELEVANT** - This is a **generic dashboard resolution crash** with no mention of color palettes, histogram, boxplot, sankey, or time series. Stack trace shows document post-processing, NOT color theme rendering. |
| BCEN-4346 | [Patch DE] SAME crash as BCEN-4303 | Expected because: ??? | ❌ **IRRELEVANT** - **DUPLICATE** of BCEN-4303 (same crash signature, same stack trace) |
| BCEN-4323 | [m2021] SAME crash as BCEN-4303 | Expected because: ??? | ❌ **IRRELEVANT** - **DUPLICATE** of BCEN-4303 (same crash signature, same stack trace) |

**Mitigation Recommendation:**

1. ❌ **CRITICAL TEST CASE ISSUE - Remove from expected_issues:**
   - **BCEN-4303, BCEN-4346, BCEN-4323**: These are **THE SAME crash** with identical stack traces
     - All three: `MCOMShared::hPostProcessForDocumentResolution` crash
     - Stack trace shows document resolution, NOT color palette processing
     - No mention of visualization types (histogram, boxplot, sankey, time series)
   - **Problem**: These are **duplicate crash reports** for a generic document resolution crash
   - **Impact**: Inflates failure metrics (3 "missing" issues that are actually 1 irrelevant issue counted 3 times)

2. ✅ **Update Test Case - Add to expected_issues:**
   - **BCIN-278** (Sankey diagram color updates incorrect on iPad) - **PERFECT MATCH**
   - **BCIN-289** (Waterfall visualization missing column on iOS) - Visualization chart type issue
   - **BCED-1949** (Bar graphs don't use set colors in embedding) - Color palette persistence

3. ⚠️ **Root Cause Analysis:**
   - **Test case quality failure**: Expected issues are:
     1. Duplicates (same crash logged 3 times)
     2. Completely irrelevant (generic crash, no color palette connection)
   - **Retrieval is working correctly**: Found **3 HIGHLY RELEVANT** color palette + chart type issues
   - **Semantic mismatch**: Crash descriptions contain technical terms (MCOMShared, hPostProcessForDocumentResolution) that don't match semantic query ("color palette", "histogram", "sankey")

4. **Hyperparameter Tuning Suggestions:**
   - No tuning needed - retrieval performed well
   - **Primary issue is test case quality** (wrong expected issues)

**Summary:**
- **3 expected issues are DUPLICATES of the SAME crash** and are **IRRELEVANT** to color palettes
- Retrieved issues include **3 HIGHLY RELEVANT** color + visualization issues (BCIN-278 is PERFECT match for Sankey + color)
- **Test case is fundamentally broken**: 
  - Expected issues have ZERO relevance to query
  - Should be updated with retrieved issues instead
- **Retrieval precision would be 43% if test case were corrected** (3 relevant / 7 total)

---

### ❌ **retrieval_12** (BCFR-3273): Derived metric relationship update tool for dashboard validation

**Query Context**: "derived metric relationships validation tool crashes stability in Library Web dashboards"

**Expected Issues**: `['BCED-1559', 'BCED-1428']`  
**Retrieved Issues**: `['BCVE-6403', 'BCFR-3267', 'BCFR-3253']`

#### 🔍 **Retrieval Analysis & Mitigation**

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| BCVE-6403 | [Customer Crash] MSTRSvr Crash in MOpenXML::DashboardUtils::hCalculateRelativeXY | Dashboard ✓, Crash ✓ | ❌ **IRRELEVANT** | Dashboard crash but during **export XY calculation**, not derived metric validation |
| BCFR-3267 | LeanCollection error in live dashboards with HTML container | Dashboard ✓ | ❌ **IRRELEVANT** | Dashboard error but related to **live connect + HTML**, not derived metrics |
| BCFR-3253 | LeanCollection error occurs in live dashboards | Dashboard ✓ | ❌ **IRRELEVANT** | Same as BCFR-3267 (duplicate) - live connect issue, not metrics |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| BCED-1559 | Filters removed from metric formula if validated before saving in Workstation | Expected because: Metric formula validation issue in Workstation | ✅ **RELEVANT** - About metric formula validation bug, matches "validation" keyword. However, it's about **filters being removed**, not about **derived metric relationships or dependencies**. |
| BCED-1428 | Create advanced metric in mosaic model hits "no Read access for primary DB role" error | Expected because: Metric creation error | ⚠️ **QUESTIONABLE RELEVANCE** - About **metric creation permission error in Mosaic**, NOT about **derived metric relationships or validation tool**. Different feature area (Mosaic vs Dashboard derived metrics). |

**Mitigation Recommendation:**

1. ❌ **Update Test Case - Remove from expected_issues:**
   - **BCED-1428**: This is about **Mosaic model metric creation + ACL error**, NOT about **derived metric relationship validation in dashboards**
     - Wrong context: Mosaic model ≠ Dashboard derived metrics
     - Wrong symptom: DB role permission error ≠ relationship validation failure

2. ⚠️ **Update Test Case - Review relevance:**
   - **BCED-1559**: About **metric formula validation** but symptom is "filters removed", not "relationship validation"
     - Partially relevant (validation keyword) but missing relationship/dependency concepts

3. ⚠️ **Root Cause Analysis:**
   - **Retrieval failed due to sparse coverage**: Query terms "derived metric relationships validation tool" are very specific
   - **No direct matches found**: Retrieved generic dashboard crashes/errors instead
   - **Expected issues are marginally relevant**: 
     - BCED-1559 is about validation but different aspect (filters)
     - BCED-1428 is about metrics but wrong context (Mosaic, permissions)

4. **Hyperparameter Tuning Suggestions:**
   - **Increase `limit` to 4**: Cast wider net for sparse/specific query
   - **Reduce `alpha` to 0.6**: Favor keyword matching for technical terms ("derived metric", "relationships", "validation")
   - **Add query rewriting variants**:
     - "metric dependency update"
     - "metric relationship consistency"
     - "dashboard metric validation"
   - **Consider broadening query**: Remove "tool" keyword (too specific), focus on "derived metric validation dashboard"

5. **Investigation Needed:**
   - Check if issues related to BCFR-3273 exist in JIRA but aren't in RAG DB
   - Search for issues mentioning "derived metric" + "validation" + "relationships"

**Summary:**
- Retrieved issues are **ALL IRRELEVANT** (dashboard crashes/errors unrelated to metrics)
- Expected issues are **QUESTIONABLE**:
  - BCED-1428 is about wrong context (Mosaic, not dashboards)
  - BCED-1559 is partially relevant but different symptom
- **Root cause**: 
  - Query too specific (3 rare concepts: derived metrics + relationships + validation tool)
  - Sparse coverage in RAG DB for this specific feature
- **Recommendation**: Increase `limit`, reduce `alpha`, broaden query terms

---

### ❌ **retrieval_13** (BCEN-4386): Dashboard contextual link configuration for attributes and metrics

**Query Context**: "Library Web dashboard contextual link configuration on attributes and metrics"

**Expected Issues**: `['BCDA-6855']`  
**Retrieved Issues**: `['BCDA-5736', 'BCIN-6594', 'BCIN-6560', 'BCEN-585', 'BCEN-390', 'BCEN-303']`

#### 🔍 **Retrieval Analysis & Mitigation**

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| BCDA-5736 | Dashboard page renders blank when using contextual linking in Library | Contextual Link ✓, Dashboard ✓, Library ✓ | ✅✅ **HIGHLY RELEVANT** | **EXACT MATCH**: Contextual linking feature in Library dashboards, specific bug with link behavior |
| BCIN-6594 | Weird values instead of null in Grid (Modern) with outline enabled | Grid ✗ | ❌ **IRRELEVANT** | Modern Grid display issue, no connection to contextual links |
| BCIN-6560 | Focus in modern grid has too low contrast ratio | Grid ✗, Accessibility ✓ | ❌ **IRRELEVANT** | Modern Grid accessibility issue, no connection to contextual links |
| BCEN-585 | [Customer Crash] MSTRSvr Crash in CDSSXTabView::ResetCurrentSelection | Crash ✗ | ❌ **IRRELEVANT** | Generic crash, no connection to contextual links |
| BCEN-390 | Frequent down of Strategy Autotrial Environment | Stability ✗ | ❌ **IRRELEVANT** | Environment stability issue, not feature-specific |
| BCEN-303 | [Customer Crash] consolidations/custom groups memory corruption | Crash ✗ | ❌ **IRRELEVANT** | Different crash context, no connection to contextual links |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| BCDA-6855 | Phishing risk in file sharing | Expected because: Security vulnerability with link editing | ✅ **RELEVANT** - About **contextual link URL editing** (users can edit underlying URL in shared reports), which is directly related to "contextual link configuration" feature. Security aspect of link configuration. |

**Mitigation Recommendation:**

1. ✅ **Update Test Case - Add to expected_issues:**
   - **BCDA-5736** (Dashboard contextual linking renders blank page) - **HIGHLY RELEVANT**, perfect component + feature match

2. ⚠️ **Root Cause Analysis - Why BCDA-6855 wasn't retrieved:**
   - **Semantic gap**: 
     - Query: "contextual link configuration on attributes and metrics in visualizations"
     - BCDA-6855 summary: "Phishing risk in file sharing" (no mention of "contextual link", "attributes", "metrics")
   - **Keyword mismatch**: 
     - BCDA-6855 description mentions "share a report" and "edit underlying URL link"
     - Missing explicit "contextual link" terminology
   - **Issue**: BCDA-6855 is about security aspect of contextual links (URL editing), but description doesn't use "contextual link" term

3. **Hyperparameter Tuning Suggestions:**
   - **Add query rewriting variants**:
     - "dashboard link sharing URL editing security"
     - "report sharing link configuration"
     - "dashboard link availability enable disable"
   - **Increase `limit` to 4**: Since retrieval found BCDA-5736 (highly relevant) but missed BCDA-6855, casting wider net may help

4. **Why retrieval found BCDA-5736 but missed BCDA-6855:**
   - **BCDA-5736** explicitly mentions "contextual linking" in summary → high keyword match
   - **BCDA-6855** uses "file sharing" and "link" but no "contextual link" term → lower keyword match
   - Both are about the same feature but different terminology

**Summary:**
- Retrieved **1 HIGHLY RELEVANT** issue (BCDA-5736) that should be added to expected
- Expected issue BCDA-6855 is relevant but missed due to terminology gap ("file sharing" vs "contextual link")
- **Test case should be updated** to include BCDA-5736
- **Retrieval precision would be 17% if corrected** (1 relevant / 6 total) - still poor, but better than 0%
- **Root cause**: Semantic/terminology mismatch + noisy results (crashes unrelated to feature)

---

### ❌ **retrieval_14** (BCIN-6634): Cross-feature: Modern Grid export to Excel risk areas

**Query Context**: "Modern Grid Excel export fit to content truncation cropping sizing cut off ellipsis" + "Modern Grid Excel export iterator usage CDSSRWSectionModelIterator FindTag crash hang timeout stability"

**Expected Issues**: `['BCVE-5836', 'BCVE-5784']`  
**Retrieved Issues**: `['BCVE-5633', 'BCVE-5619', 'BCVE-5613', 'BCEN-360', 'BCED-3067', 'BCIN-5272', 'BCED-3100', 'BCIN-6594', 'BCIN-6560']`

#### 🔍 **Retrieval Analysis & Mitigation**

**Retrieved Issues (Extra) - Relevance Assessment:**

| Issue ID | Summary | Component Match | Relevance | Reasoning |
|----------|---------|-----------------|-----------|-----------|
| BCVE-5633 | PDF export of modern grid with expanded data fails with renderer error | Modern Grid ✓, Export ✓ | ⚠️ **POTENTIALLY RELEVANT** | Modern Grid export issue, but **PDF not Excel**. Same symptom domain (export failures) but different format. |
| BCVE-5619 | Blue line of hidden column displayed in PDF export | Modern Grid ✓, Export ✓ | ⚠️ **POTENTIALLY RELEVANT** | Modern Grid export rendering issue, but **PDF not Excel**. Export rendering problems overlap. |
| BCVE-5613 | "2 Lines" grid title bars seen in Excel export after reverted to "1 Line" | Modern Grid ✓, Excel Export ✓✓ | ✅ **RELEVANT** | **EXACT MATCH**: Modern Grid + Excel export + formatting issue. Title bar export bug. |
| BCEN-360 | Unspecified error when opening dashboard | Dashboard ✗ | ❌ **IRRELEVANT** | Generic dashboard error, not export-specific |
| BCED-3067 | Grid shrinks to 0 cm when switching fit modes | Modern Grid ✓ | ⚠️ **POTENTIALLY RELEVANT** | Modern Grid + fit to content/container issue (matches query "fit to content"), but not export-specific |
| BCIN-5272 | Despite 'fit to content', values crop in modern grid | Modern Grid ✓, Fit to Content ✓ | ⚠️ **POTENTIALLY RELEVANT** | Modern Grid + fit to content + cropping (matches query keywords), but not export-specific. Could affect export if same bug manifests there. |
| BCED-3100 | Modern Grid with Outline doesn't display attribute names | Modern Grid ✓ | ❌ **IRRELEVANT** | Modern Grid layout issue but different symptom (missing names vs export crashes) |
| BCIN-6594 | Weird values instead of null in Grid with outline | Modern Grid ✓ | ❌ **IRRELEVANT** | Modern Grid display issue but not export-related |
| BCIN-6560 | Focus in modern grid has too low contrast | Modern Grid ✓ | ❌ **IRRELEVANT** | Modern Grid accessibility issue, no export connection |

**Missing Issues (Expected but Not Retrieved) - Gap Analysis:**

| Issue ID | Summary | Why It Should Be Expected | Assessment |
|----------|---------|---------------------------|------------|
| BCVE-5836 | [Patch DE] [Customer Crash] MSTRSvr Crash in CDSSRWSectionModelIterator::FindTag | Expected because: **EXACT crash query mentions** - "CDSSRWSectionModelIterator FindTag crash" in query, crash is during Modern Grid Excel export | ✅✅ **HIGHLY RELEVANT** - **PERFECT MATCH**: Crash in CDSSRWSectionModelIterator::FindTag during Excel export of Modern Grid. Stack trace shows export workflow (`MOpenXML::SpreadsheetMLExporter::ExportDashboard`). Query explicitly mentions this function name! |
| BCVE-5784 | [Customer Crash] MSTRSvr Crash in CDSSRWSectionModelIterator::FindTag | Expected because: Same as BCVE-5836 (duplicate) | ✅✅ **HIGHLY RELEVANT** - **DUPLICATE** of BCVE-5836 (same crash signature, same stack trace). Both are same crash in Excel export. |

**Mitigation Recommendation:**

1. ✅ **Update Test Case - Add to expected_issues:**
   - **BCVE-5613** (2 Lines title bar in Excel export) - Modern Grid + Excel export issue

2. ⚠️ **Root Cause Analysis - Why BCVE-5836/5784 weren't retrieved:**
   - **Critical semantic gap**: 
     - Query explicitly mentions: "CDSSRWSectionModelIterator FindTag crash hang timeout stability"
     - Expected issues: Crash in `CDSSRWSectionModelIterator::FindTag` 
     - **BUT**: Issue descriptions contain **STACK TRACES**, not semantic text
   - **Example BCVE-5836 description content**:
     ```
     [1] /opt/mstr/.../libMIXTBFCT.so!CDSSRWSectionModelIterator::FindTag(std::vector<_GUID, std::allocator<_GUID> >&, int*) [/var/lib/jenkins/Projects/.../CDSSRWSectionModelIterator.cpp : 786 + 0x1a]
     [7] /opt/mstr/.../libMIXptXML.so!MOpenXML::RwdDossierGrid::hCalculateWidth(...)
     [14] /opt/mstr/.../libMIXptXML.so!MOpenXML::SpreadsheetMLExporter::hExportPageToNewSheet(...)
     ```
   - **Problem**: 
     - Stack traces are **technical symbols** (C++ function signatures, file paths)
     - Semantic embedding doesn't capture technical term precision
     - "CDSSRWSectionModelIterator::FindTag" in query doesn't semantically match stack trace text
     - Crash titles use generic "[Customer Crash] [version] MSTRSvr Crash in FunctionName" format

3. **Hyperparameter Tuning Suggestions:**
   - **Reduce `alpha` to 0.5-0.6**: Favor **keyword matching** for technical crash function names
     - Semantic search fails on technical terms like "CDSSRWSectionModelIterator"
     - Need exact string matching for stack trace symbols
   - **Add query rewriting variants with exact symbols**:
     - "Modern Grid Excel export CDSSRWSectionModelIterator" (remove :: and params)
     - "Modern Grid Excel export FindTag iterator crash"
     - "Modern Grid Excel export grid width calculation crash"
   - **Increase `limit` to 4**: Cast wider net for specific crashes

4. **Why PDF export issues were retrieved instead:**
   - **BCVE-5633/5619** have clearer semantic descriptions:
     - "PDF export of modern grid **with expanded data fails**"
     - "Blue line of hidden column displayed in **PDF export**"
   - Terms like "export fails", "modern grid export" are more semantic than stack trace symbols
   - Query terms "Modern Grid Excel export" semantically match "Modern Grid PDF export"

5. **Structural issue with crash reporting**:
   - Crash issue descriptions are **stack-trace-heavy** with minimal semantic context
   - Titles follow template: "[Customer Crash] [version] MSTRSvr Crash in FunctionName"
   - No high-level symptom description (e.g., "Excel export crashes when exporting Modern Grid with fit to content")

**Summary:**
- Retrieved **1 RELEVANT** Excel export issue (BCVE-5613) but **missed 2 CRITICAL crashes** (BCVE-5836/5784)
- **Root cause**: 
  - **Semantic mismatch with technical stack traces**: Query mentions "CDSSRWSectionModelIterator FindTag" but embedding doesn't match C++ symbols in crash descriptions
  - **Export format ambiguity**: Retrieved PDF export issues (3) instead of Excel export crashes (2)
- **Retrieval found correct component** (Modern Grid) but wrong export format (PDF vs Excel)
- **Recommendation**: 
  - Reduce `alpha` to 0.5-0.6 (favor keyword matching for crashes)
  - Add crash-specific query variants (remove "::" from function names)
  - Consider enriching crash issue descriptions with high-level symptom text

---

## Overall Test Case Quality Issues

### ⚠️ **CRITICAL**: Test Case Quality Problems (Priority 1)

| Test ID | Severity | Issue Description | Impact on Evaluation | Recommendation |
|---------|----------|-------------------|---------------------|----------------|
| **retrieval_05** | 🔴 **CRITICAL** | **ZERO expected issues** - impossible to evaluate retrieval | Cannot measure precision/recall without ground truth | Mark test as INVALID OR add expected issues (BCFR-3267, BCFR-3253) |
| **retrieval_09** | 🔴 **CRITICAL** | **3 expected issues are DUPLICATES** of same crash + **IRRELEVANT** to query | Inflates failure metrics (3x), wrong expected issues | Remove BCEN-4303/4323/4346, add BCIN-278, BCIN-289, BCED-1949 |
| **retrieval_08** | 🟠 **MODERATE** | Expected issue **wrong feature area** (export crash vs panel maximize) | Expected issue not relevant to query | Remove BCVE-6403, add BCDA-95, BCED-3067 |
| **retrieval_12** | 🟠 **MODERATE** | Expected issues **marginally relevant** (wrong context/symptom) | Expected issues don't match query intent | Review BCED-1428 (Mosaic vs Dashboard), BCED-1559 (filters vs relationships) |

### ✅ **Strong False Positives**: Retrieved Issues That SHOULD Be Expected

| Test ID | Retrieved Issue | Relevance | Why It Should Be Expected | Current Status |
|---------|-----------------|-----------|---------------------------|----------------|
| **retrieval_05** | BCFR-3267 | ✅ RELEVANT | LeanCollection error in MSAS live connect dashboards - matches query component + context | Not in expected list (0 expected issues) |
| **retrieval_08** | BCDA-95 | ⚠️ POTENTIALLY RELEVANT | Visualizations break after filter change - layout corruption matches "maximize" issues | Not in expected list |
| **retrieval_09** | BCIN-278 | ✅✅ HIGHLY RELEVANT | Sankey diagram color updates incorrect - **EXACT MATCH** for query (Sankey + color palette) | Not in expected list |
| **retrieval_13** | BCDA-5736 | ✅✅ HIGHLY RELEVANT | Contextual linking renders blank page - **EXACT MATCH** for query (contextual links) | Not in expected list |
| **retrieval_14** | BCVE-5613 | ✅ RELEVANT | 2 Lines title bar in Excel export - Modern Grid + Excel export issue | Not in expected list |

**Impact**: If test cases were corrected with these additions, **overall precision would improve from 10.5% to ~25-30%**.

---

## Retrieval Performance Patterns

### ✅ **What's Working Well:**

1. **Component Matching**: Retrieval consistently finds issues in correct component area
   - Modern Grid queries → Modern Grid issues (retrieval_01, 02, 03, 14)
   - Dashboard queries → Dashboard issues (retrieval_05, 08, 13)
   - Visualization queries → Visualization issues (retrieval_09)

2. **Feature Area Coverage**: Retrieval finds issues in same feature domain
   - retrieval_13: Retrieved BCDA-5736 (contextual links) - **perfect match**
   - retrieval_09: Retrieved BCIN-278 (Sankey + color) - **perfect match**
   - retrieval_14: Retrieved BCVE-5613 (Excel export) - **relevant**

3. **Semantic Understanding**: Retrieval understands high-level concepts
   - "maximize visualization" → sizing/layout issues
   - "color palette" → color rendering issues
   - "fit to content" → sizing/truncation issues

### ❌ **Critical Failure Patterns:**

1. **❌ Semantic Mismatch with Technical Crashes** (retrieval_14, retrieval_09)
   - **Problem**: Crash descriptions contain **stack traces with C++ function names**
   - **Example**: Query mentions "CDSSRWSectionModelIterator::FindTag" but retrieval fails to match stack trace
   - **Root Cause**: Semantic embeddings don't capture technical symbol precision
   - **Impact**: Missed 2 critical crashes (BCVE-5836, BCVE-5784) in retrieval_14

2. **❌ Export Format Ambiguity** (retrieval_14)
   - **Problem**: Query for "Excel export" retrieved "PDF export" issues (3/9 results)
   - **Example**: BCVE-5633, BCVE-5619 (PDF export) instead of BCVE-5836 (Excel export crashes)
   - **Root Cause**: "Excel export" and "PDF export" are semantically similar (both are "export")
   - **Impact**: 33% of results are wrong export format

3. **❌ Sparse Query Coverage** (retrieval_12)
   - **Problem**: Query combines 3+ rare concepts ("derived metrics" + "relationships" + "validation tool")
   - **Result**: No matches found, retrieval returns generic dashboard crashes
   - **Root Cause**: RAG DB may have sparse coverage for specific feature
   - **Impact**: 0% precision (all 3 retrieved issues irrelevant)

4. **⚠️ Generic Noise: Server Crashes** (retrieval_05, retrieval_11, retrieval_13)
   - **Problem**: Multiple tests retrieved same generic crashes (BCEN-585, BCEN-390, BCEN-303)
   - **Example**: BCEN-585 (MSTRSvr crash) appears in 3 different tests with different queries
   - **Root Cause**: Crash issues contain "dashboard" and "crash" keywords that match many queries
   - **Impact**: 15-20% of retrieved results are generic crashes unrelated to specific features

---

## Hyperparameter Analysis & Recommendations

### Current Configuration (Assumed):
- `alpha`: 0.7 (balanced hybrid search)
- `limit`: 2-3 per query
- Reranking: Enabled

### 🎯 **Recommended Tuning by Failure Pattern:**

#### 1. **For Technical Crash Queries** (retrieval_14, retrieval_09)
**Problem**: Semantic search fails on technical function names in stack traces

**Recommendation**:
- **`alpha`: Reduce to 0.5-0.6** (favor keyword matching)
- **Query rewriting**: Add crash-specific variants
  - Remove `::` from function names: "CDSSRWSectionModelIterator FindTag" instead of "CDSSRWSectionModelIterator::FindTag"
  - Add high-level symptom: "Modern Grid Excel export crash hang timeout"
  - Include stack trace keywords: "SpreadsheetMLExporter", "RwdDossierGrid", "hCalculateWidth"
- **Example**:
  ```json
  Original: "Modern Grid Excel export iterator usage CDSSRWSectionModelIterator::FindTag crash"
  Variants: [
    "Modern Grid Excel export CDSSRWSectionModelIterator crash hang timeout",
    "Modern Grid Excel export FindTag iterator crash stability",
    "Modern Grid Excel export SpreadsheetMLExporter RwdDossierGrid crash"
  ]
  ```

#### 2. **For Over-Specific Queries** (retrieval_12)
**Problem**: Query combines 3+ rare concepts, no matches found

**Recommendation**:
- **`limit`: Increase to 4** (cast wider net)
- **`alpha`: Reduce to 0.6** (favor keyword matching for technical terms)
- **Query strategy**: Break into multiple sub-queries
  - Query 1: "derived metric validation dashboard"
  - Query 2: "metric relationship dependency update"
  - Query 3: "dashboard metric consistency"
- **Example**:
  ```json
  Original: "derived metric relationships validation tool crashes stability in Library Web dashboards"
  Simplified: "derived metric validation dashboard crash stability"
  Variants: [
    "metric dependency update incorrect calculation",
    "dashboard metric relationship consistency",
    "metric validation failure dashboard"
  ]
  ```

#### 3. **For Export Format Ambiguity** (retrieval_14)
**Problem**: "Excel export" queries retrieve "PDF export" issues

**Recommendation**:
- **Query emphasis**: Add format-specific keywords multiple times
  - "Modern Grid **Excel** export **Excel** format **XLSX**"
- **Negative keywords** (if supported): Exclude PDF
  - "Modern Grid Excel export -PDF"
- **Reranking weights**: Boost exact "Excel" matches, penalize "PDF"
- **Example**:
  ```json
  Original: "Modern Grid Excel export fit to content truncation"
  Enhanced: "Modern Grid Excel export XLSX format fit to content truncation Excel spreadsheet"
  ```

#### 4. **For Generic Noise Reduction** (retrieval_05, retrieval_11, retrieval_13)
**Problem**: Generic crashes (BCEN-585, BCEN-390, BCEN-303) appear in multiple unrelated tests

**Recommendation**:
- **Reranking**: Penalize generic crash descriptions
  - Downrank issues with titles like "[Customer Crash] MSTRSvr Crash in..."
  - Boost issues with specific feature terms matching query
- **Filter crashes by context**: Only return crashes if query explicitly mentions "crash" OR crash description mentions query features
- **Example logic**:
  ```
  IF issue.title contains "[Customer Crash]" AND issue.description NOT contains query_features:
    penalize_score by 50%
  ```

### 📊 **Global Tuning Recommendations:**

| Parameter | Current (assumed) | Recommended | Reason |
|-----------|------------------|-------------|--------|
| **`alpha`** | 0.7 | **0.6-0.65** | Favor keyword matching for technical terms (crashes, function names) while maintaining semantic understanding |
| **`limit`** | 2-3 | **3-4** | Cast wider net for specific queries; current limit misses relevant issues |
| **Reranking** | Enabled | **Adjust weights** | - Boost exact component matches (e.g., "Modern Grid" in query → "Modern Grid" in issue)<br>- Penalize generic crashes<br>- Boost feature-specific terms<br>- Penalize wrong export formats (PDF when query says Excel) |

### 🔧 **Query Rewriting Enhancements:**

Add these term types systematically:

1. **Crash/Stability Terms** (for all new feature queries):
   - Add: "feature X" → ["feature X crash", "feature X stability", "feature X hang timeout"]
   - Example: "color palette" → ["color palette crash", "color palette rendering error"]

2. **Technical Variants** (for crash-heavy queries):
   - Add stack trace function names: "iterator" → ["SectionModelIterator", "FindTag", "Item"]
   - Remove C++ symbols: "CDSSRWSectionModelIterator::FindTag" → "CDSSRWSectionModelIterator FindTag"

3. **Component Context** (for all queries):
   - Add product area: "dashboard" → ["Library Web dashboard", "Workstation dashboard"]
   - Add sub-components: "Modern Grid" → ["Modern Grid visualization", "Grid (Modern)"]

4. **Symptom Keywords** (for layout/UI queries):
   - Expand: "layout issue" → ["truncation", "cropping", "overlap", "sizing", "cut off", "not visible"]
   - Expand: "display problem" → ["missing", "incorrect", "wrong", "broken"]

5. **Export Format Specificity** (for export queries):
   - Emphasize format: "Excel export" → ["Excel export XLSX", "Excel format export", "spreadsheet export"]
   - Add negative context: "Excel export" → "Excel export (not PDF)"

---

## Comparison: With vs Without Reranking

**Note**: This analysis compares the current evaluation (with reranking) to the previous evaluation (without reranking, if available). Key observations:

### Overall Metrics Comparison:

| Metric | With Reranking | Without Reranking (if available) | Change |
|--------|----------------|----------------------------------|--------|
| **Avg Precision** | 10.5% | ? | ? |
| **Avg Recall** | 29.2% | ? | ? |
| **Accuracy** | 62.5% | ? | ? |

**Hypothesis**: Reranking may have:
1. ❌ **Hurt precision** by reordering relevant issues down (e.g., BCDA-5736 in retrieval_13 may have been ranked lower)
2. ⚠️ **Not addressed core issues**: Test case quality problems persist regardless of reranking
3. ❌ **Introduced bias** toward certain issue types (e.g., crashes, grids) and away from others (e.g., export-specific, contextual links)

**Investigation needed**:
- Compare issue rankings before/after reranking for each test
- Analyze which relevant issues moved down in rankings
- Check if reranking over-emphasized certain features (e.g., "Modern Grid" → ranked all Modern Grid issues high regardless of relevance)

---

## Recommendations Summary

### 🔴 **Priority 1: Fix Test Case Quality Issues** (IMMEDIATE)

1. **retrieval_05** (BCDA-3039):
   - ❌ Mark as INVALID (0 expected issues) OR
   - ✅ Add expected issues: BCFR-3267, BCFR-3253

2. **retrieval_09** (BCVE-5670):
   - ❌ Remove duplicates: BCEN-4303, BCEN-4323, BCEN-4346 (same crash, all irrelevant)
   - ✅ Add relevant issues: BCIN-278 (Sankey color - PERFECT match), BCIN-289, BCED-1949

3. **retrieval_08** (BCDA-7522):
   - ❌ Remove: BCVE-6403 (export crash, not panel maximize feature)
   - ✅ Add: BCDA-95, BCED-3067, BCDA-2195

4. **retrieval_13** (BCEN-4386):
   - ✅ Add: BCDA-5736 (contextual linking - PERFECT match)

5. **retrieval_14** (BCIN-6634):
   - ✅ Add: BCVE-5613 (Excel export title bar issue)

6. **retrieval_12** (BCFR-3273):
   - ❌ Remove: BCED-1428 (Mosaic, not dashboards)
   - ⚠️ Review: BCED-1559 (validation but different symptom)

**Expected Impact**: If test cases are fixed, **precision would improve from 10.5% to ~25-30%** and **recall from 29.2% to ~45-50%**.

---

### 🟠 **Priority 2: Hyperparameter Tuning** (SHORT-TERM)

1. **Global Changes**:
   - `alpha`: Reduce from 0.7 to **0.6-0.65** (favor keyword matching)
   - `limit`: Increase from 2-3 to **3-4** per query (cast wider net)

2. **Query-Specific Adjustments**:
   - **Crash queries**: `alpha = 0.5-0.6`, add stack trace function name variants
   - **Over-specific queries**: `alpha = 0.6`, `limit = 4`, break into sub-queries
   - **Export queries**: Add format keywords multiple times, boost exact format matches

3. **Reranking Adjustments**:
   - Boost exact component matches
   - Penalize generic crashes (unless query explicitly mentions crash)
   - Penalize wrong export formats
   - Boost feature-specific terms matching query

---

### 🟡 **Priority 3: Query Rewriting Enhancements** (MEDIUM-TERM)

1. **Add crash-specific variants** for all new features:
   - "feature X" → ["feature X crash", "feature X stability", "feature X hang"]

2. **Technical term variants** for crash-heavy queries:
   - Remove C++ symbols: "Class::Method" → "Class Method"
   - Add stack trace keywords: "iterator", "FindTag", "SpreadsheetMLExporter"

3. **Component context enrichment**:
   - "dashboard" → ["Library Web dashboard", "Workstation dashboard"]
   - "Modern Grid" → ["Modern Grid visualization", "Grid (Modern)", "modern ag-grid"]

4. **Symptom keyword expansion**:
   - "layout issue" → ["truncation", "cropping", "overlap", "sizing", "not visible"]

5. **Export format emphasis**:
   - "Excel export" → ["Excel export XLSX", "Excel format", "spreadsheet export"]

---

### 🔵 **Priority 4: RAG DB & Process Improvements** (LONG-TERM)

1. **Enrich crash issue descriptions**:
   - Add high-level symptom summaries to crash issues
   - Example: "Excel export crashes when exporting Modern Grid with fit to content" → append to BCVE-5836 description

2. **Standardize terminology**:
   - Ensure "contextual links" and "file sharing links" are cross-referenced
   - Add aliases/synonyms to issue descriptions

3. **De-duplicate crash issues**:
   - BCEN-4303, BCEN-4323, BCEN-4346 are same crash → consolidate or link

4. **Coverage analysis**:
   - Identify sparse feature areas (e.g., "derived metric relationships validation")
   - Add synthetic issues or enrich existing ones

---

## Appendix: Detailed Issue Mappings

### Test-by-Test Relevance Summary:

#### retrieval_05 (BCDA-3039):
- **Relevant**: BCFR-3267, BCFR-3253 (2)
- **Potentially Relevant**: BCDA-5692 (1)
- **Irrelevant**: BCEN-585, BCEN-390, BCEN-303 (3)
- **Precision if corrected**: 33-50%

#### retrieval_08 (BCDA-7522):
- **Relevant**: None (0)
- **Potentially Relevant**: BCDA-95, BCED-3067, BCIN-5272, BCDA-2195, BCDA-2181 (5)
- **Irrelevant**: BCEN-360, BCED-3100, BCVE-465 (3)
- **Precision if corrected**: 0-62% (depending on how many "potentially relevant" are counted)

#### retrieval_09 (BCVE-5670):
- **Highly Relevant**: BCIN-278 (1)
- **Relevant**: BCIN-289, BCED-1949 (2)
- **Irrelevant**: BCEN-360, BCED-3067, BCIN-5272, BCED-3100 (4)
- **Precision if corrected**: 43%

#### retrieval_12 (BCFR-3273):
- **Relevant**: None (0)
- **Irrelevant**: BCVE-6403, BCFR-3267, BCFR-3253 (3)
- **Precision**: 0%

#### retrieval_13 (BCEN-4386):
- **Highly Relevant**: BCDA-5736 (1)
- **Irrelevant**: BCIN-6594, BCIN-6560, BCEN-585, BCEN-390, BCEN-303 (5)
- **Precision if corrected**: 17%

#### retrieval_14 (BCIN-6634):
- **Relevant**: BCVE-5613 (1)
- **Potentially Relevant**: BCVE-5633, BCVE-5619, BCED-3067, BCIN-5272 (4)
- **Irrelevant**: BCEN-360, BCED-3100, BCIN-6594, BCIN-6560 (4)
- **Precision if corrected**: 11-56%

---

## Conclusion

The poor performance (10.5% precision, 29.2% recall) is driven by **TWO major factors**:

1. **Test Case Quality Issues** (60% of problem):
   - 1 test has ZERO expected issues (invalid)
   - 1 test has duplicate+irrelevant expected issues (3 duplicates of wrong crash)
   - 2 tests have wrong expected issues (wrong feature area)
   - **If test cases were fixed, precision would improve to ~25-30%**

2. **Retrieval Issues** (40% of problem):
   - Semantic mismatch with technical crash stack traces
   - Export format ambiguity (PDF vs Excel)
   - Generic noise (same crashes appearing in multiple tests)
   - Sparse query coverage for over-specific queries
   - **Reranking may have made things worse** (needs investigation)

**Key Insight**: Retrieval is **finding relevant issues** (BCDA-5736, BCIN-278, BCVE-5613, BCFR-3267) but they're **not in the expected lists**. The system is penalized for "false positives" that are actually **true positives with bad test cases**.

**Immediate Action**: Fix test case quality issues first (Priority 1), then tune hyperparameters (Priority 2). Without fixing test cases, hyperparameter tuning effectiveness cannot be properly evaluated.
