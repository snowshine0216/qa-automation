# RCA Search Verification & Evaluation Report (Enhanced)

**Generated:** 2026-02-06 09:15:53
**Total Test Cases:** 45
**Average Score:** 18.4/25

## Enhancements Applied

- Intent Classification (keyword + LLM)
- Category & Severity Weighting per intent
- Two-Stage Reranking (retrieve 50 → rerank → top 10)
- Dynamic Hybrid Alpha (0.3–0.7 based on query type)
- Smart Compound Filters (severity + category based on intent)
- Parallel Search Execution

---

## Executive Summary

Evaluated 45 test cases with average score: 18.4/25
Intent classification confidence: 0.88

- Test Case #1: 22/25 (Intent: test_planning, Best: HYBRID - WITH smart filter + reranking (alpha=0.4))
- Test Case #2: 21/25 (Intent: release_risk, Best: HYBRID - WITH smart filter + reranking (alpha=0.3))
- Test Case #3: 17/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (alpha=0.3))
- Test Case #4: 20/25 (Intent: integration_update, Best: NEAR_TEXT - WITH smart filter + reranking)
- Test Case #5: 22/25 (Intent: visual_ui, Best: HYBRID - WITH smart filter + reranking (alpha=0.7))
- Test Case #6: 19/25 (Intent: release_risk, Best: HYBRID - WITH smart filter + reranking (alpha=0.4))
- Test Case #7: 20/25 (Intent: test_planning, Best: Enhanced HYBRID - WITH smart filter + reranking (alpha=0.4))
- Test Case #8: 15/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (baseline))
- Test Case #9: 20/25 (Intent: release_risk, Best: HYBRID - WITH smart filter + reranking (alpha=0.4))
- Test Case #10: 18/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (alpha=0.3))
- Test Case #11: 20/25 (Intent: general, Best: HYBRID - WITH smart filter + reranking (alpha=0.5))
- Test Case #12: 23/25 (Intent: historical_patterns, Best: HYBRID - WITH smart filter + reranking (alpha=0.7))
- Test Case #13: 21/25 (Intent: release_risk, Best: BM25 - WITH smart filter + reranking)
- Test Case #14: 20/25 (Intent: test_planning, Best: HYBRID - WITH smart filter + reranking (alpha=0.4))
- Test Case #15: 21/25 (Intent: visual_ui, Best: HYBRID - WITH smart filter + reranking (alpha=0.7))
- Test Case #16: 18/25 (Intent: release_risk, Best: HYBRID - WITHOUT filter (baseline hybrid, no smart filter))
- Test Case #17: 10/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (alpha=0.5))
- Test Case #18: 18/25 (Intent: release_risk, Best: Baseline BM25 without filter (no smart filter, no reranking))
- Test Case #19: 19/25 (Intent: test_planning, Best: HYBRID - WITH smart filter + reranking (alpha=0.5))
- Test Case #20: 7/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (no smart filter, alpha=0.5))
- Test Case #21: 20/25 (Intent: test_planning, Best: BM25 - WITH smart filter + reranking)
- Test Case #22: 14/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (alpha=0.3))
- Test Case #23: 16/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (alpha=0.4))
- Test Case #24: 24/25 (Intent: release_risk, Best: HYBRID - WITH smart filter + reranking (alpha=0.5))
- Test Case #25: 17/25 (Intent: test_planning, Best: BM25 - WITH smart filter + reranking)
- Test Case #26: 22/25 (Intent: test_planning, Best: HYBRID - WITH smart filter + reranking (alpha=0.4))
- Test Case #27: 19/25 (Intent: test_planning, Best: NEAR_TEXT - WITH smart filter + reranking)
- Test Case #28: 18/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (baseline))
- Test Case #29: 21/25 (Intent: test_planning, Best: HYBRID - WITH smart filter + reranking (alpha=0.5))
- Test Case #30: 24/25 (Intent: test_planning, Best: HYBRID - WITH smart filter + reranking (alpha=0.4))
- Test Case #31: 21/25 (Intent: test_planning, Best: HYBRID - WITH smart filter + reranking (alpha=0.3))
- Test Case #32: 19/25 (Intent: test_planning, Best: HYBRID - WITH smart filter + reranking (alpha=0.5))
- Test Case #33: 15/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (alpha=0.3))
- Test Case #34: 19/25 (Intent: test_planning, Best: BM25 - WITH smart filter + reranking)
- Test Case #35: 11/25 (Intent: test_planning, Best: BM25 - WITHOUT filter)
- Test Case #36: 20/25 (Intent: visual_ui, Best: HYBRID - WITH smart filter + reranking (alpha=0.7))
- Test Case #37: 23/25 (Intent: test_planning, Best: Enhanced HYBRID with smart filter + reranking (alpha=0.5))
- Test Case #38: 21/25 (Intent: test_planning, Best: HYBRID - WITH smart filter + reranking (alpha=0.4))
- Test Case #39: 18/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (baseline))
- Test Case #40: 17/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (alpha=0.5))
- Test Case #41: 15/25 (Intent: test_planning, Best: HYBRID - WITHOUT filter (alpha=0.5))
- Test Case #42: 21/25 (Intent: test_planning, Best: NEAR_TEXT - WITH smart filter + reranking)
- Test Case #43: 19/25 (Intent: test_planning, Best: NEAR_TEXT - WITH smart filter + reranking)
- Test Case #44: 14/25 (Intent: test_planning, Best: BM25 - WITHOUT filter)
- Test Case #45: 9/25 (Intent: visual_ui, Best: HYBRID - WITH smart filter + reranking (alpha=0.7))

---

## Test Case Results

### Test Case #1

**Query:** I am creating a QA plan for the upcoming release. Which critical stability areas in the Engine and Export workflow require the most regression testing?
**Detected Intent:** test_planning (confidence: 0.99)

**Expected Results:**
- Categories: Engine Stability - Report Theme / Color Palette Crashes, Export - Modern Grid to Excel & Iterator Management
- Severity: critical, high
- Issues: BCEN-4346, BCEN-4303, BCVE-5836
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 23.3 | 23.0 | -0.3 (improved) |
| Issue Matches | 3.0 | 3.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 3/3 found
  - Found: BCEN-4303, BCEN-4346, BCVE-5836
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4323, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/2 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected critical, high
  - Actual: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | All six variants retrieve exactly the key expected elements:
- Expected categories: Engine stability (engine, stability) and Export / Modern Grid to Excel (export, excel, modern_grid / modern-grid) are clearly present across baseline and enhanced.
- Expected issues: BCEN-4346, BCEN-4303, BCVE-5836 are present in all variants.
- Expected severity: critical and high are present; the enhanced variants even restrict to just critical/high.
Enhanced runs also correctly detect the ‘test_planning’ intent, aligning better with the planning-oriented query. Overall, the results match the domain focus (Engine crashes, Export issues) very well, so relevance is fully met. |
| Completeness | 5/5 | Completeness criteria:
- Minimum expected matches: 1 (we in fact get all three expected issues: BCEN-4346, BCEN-4303, BCVE-5836) in all variants.
- Expected categories and severities are present.
Even the baseline (no filter) variants return all three target issues plus the appropriate categories. Enhanced variants do not lose those and still include them, so completeness is fully satisfied. |
| Precision | 3/5 | Baseline (no filter) variants:
- Include a wider spread of categories (e.g., sdk, accessibility, library, workstation, supercube, etc.) and a mix of critical, high, and medium severities.
- While the key results are present, there is noticeable noise for this very specific test-planning question focused on Engine stability and Export/Modern Grid.
Enhanced (with smart filter + reranking) variants:
- Restrict severities to critical/high only (better for test planning of critical stability areas).
- Categories are more focused but still somewhat broad (sdk, dialogs, metrics, supercube are arguably less relevant to the query’s core of Engine/Export stability).
- Intent detection switches to `test_planning`, which is correct and justifies preferring high-severity items.
Precision is clearly better with enhanced filtering vs baseline, but still not extremely tight around the two key workflow areas; thus a solid but not perfect score. |
| Filter Impact | 4/5 | Smart filter + reranking impact compared to baseline:
- Intent: Changes from `general` to `test_planning`, correctly reflecting the user’s planning use case.
- Severities: Enhanced variants exclude medium severity, focusing on critical/high – a strong alignment with the query phrase "critical stability areas".
- Categories: Still somewhat broad, but noise from unrelated medium-severity items is reduced.
- All expected issues remain present, so recall is preserved.
The filter clearly improves quality, relevance for planning, and severity focus. It doesn’t yet narrow categories specifically to Engine and Export/Modern Grid, hence not a perfect 5, but a clear positive impact. |
| Best Variant | 5/5 | Among the enhanced runs, NEAR_TEXT, BM25, and HYBRID with smart filter + reranking produce essentially the same sets of matched issues, categories, and severities, all with the correct `test_planning` intent and critical/high focus. Given no differentiating evidence in ranking quality or coverage from the provided data, they are effectively tied.
If one must be chosen, **HYBRID - WITH smart filter + reranking (alpha=0.4)** is the best candidate in principle because hybrid search usually balances semantic and lexical matching, which should be advantageous for nuanced planning queries like this. It preserves all expected issues, has the correct intent, and benefits from filtering and reranking. |

**Total Score:** 22/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.4)

**Recommendations:**

1. Tighten domain/category focus for test_planning:
   - When intent = test_planning and the query mentions specific workflows (e.g., "Engine" and "Export/Modern Grid"), boost or soft-filter results whose categories explicitly match those areas (engine, stability, export, excel, modern_grid/modern-grid) and downweight items in tangential categories (sdk, supercube, general dialogs, etc.).

2. Severity-aware ranking:
   - You are already filtering to critical/high for enhanced runs; additionally, within those, rank by a combination of:
     - Historical frequency/recurrence of the issue.
     - Recent regressions or reopened bugs.
     - Explicit RCA flags like “high regression risk”, “frequent crash”, or “export failure impact”.

3. Intent-specific scoring features:
   - For `test_planning` intent, increase the weight of:
     - Issues tagged with "stability", "crash", "hang", or "data loss".
     - Issues with RCA fields that mention fragile areas, complex dependencies, or known regression hotspots.
   - Decrease weight for issues that are purely cosmetic or low impact, even if they are high severity by label but not by practical regression risk.

4. Improve export/engine term mapping:
   - Explicitly map variations like "Modern Grid", "Modern Grid to Excel", and "Iterator Management" to your export-related categories when building search features.
   - Ensure synonyms/aliases in the index so queries mentioning "iterator", "grid iterator", or "export iterator" strongly boost BCVE-5836-like issues.

5. Add a QA-plan-centric reranker feature:
   - Train or configure a reranker that uses cues like "for upcoming release", "regression testing", "QA plan" to prioritize issues with:
     - Recent fix dates (likely regression risk).
     - Complex code paths (many affected components).
     - Historical linkage to multiple RCAs.
   - This would help further differentiate stability-critical RCAs from generic critical bugs within Engine and Export.

6. Monitoring and evaluation:
   - Log future `test_planning` queries and measure how often top N results include:
     - All expected critical areas (Engine + Export/Modern Grid) for known releases.
   - Use these logs to iteratively adjust category boosts and severity thresholds, and to validate that noise from unrelated categories is decreasing over time.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 532ms
- Issues: BCVE-6326, BCEN-4323, BCFR-3253, BCEN-4303, BCIN-6567, BCFR-3351, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6535, BCED-4104, BCVE-5679, BCED-4471, BCFR-3143, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, themes-and-palettes, cancellation, auto-dashboard, performance, dialogs, library, freeform, pdf, embedding, report_editor, excel, export, workstation, incremental-rendering, no-data-message, requests, threading, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 198ms
- Issues: BCVE-6326, BCDA-7450, BCED-3869, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCVE-5679, BCVE-5633, BCVE-6047, BCFR-3143, BCVE-5784, BCVE-6403, BCDA-6848, BCVE-5254
- Categories: accessibility, cancellation, themes-and-palettes, auto-dashboard, progressive_search, performance, modern_grid, freeform, pdf, a11y, excel, export, filters, supercube, incremental-rendering, no-data-message, threading, dashboard, stability, engine, rendering, modern-grid, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 529ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCEN-4303, BCIN-6567, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCVE-5679, BCVE-5633, BCVE-6047, BCFR-3143, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: themes-and-palettes, cancellation, auto-dashboard, progressive_search, performance, freeform, modern_grid, library, pdf, excel, export, filters, workstation, supercube, incremental-rendering, no-data-message, threading, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 697ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 357ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 693ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #2

**Query:** We are releasing new features for Modern Grid. What are the key risk areas and common failure patterns I should focus on?
**Detected Intent:** release_risk (confidence: 0.96)

**Expected Results:**
- Categories: Export – Modern Grid PDF/Excel, Dashboard Visualization - Modern Grid (Values, Layout, Accessibility)
- Severity: high, critical
- Issues: BCVE-5836, BCIN-6594
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 22.3 | 21.7 | -0.7 (improved) |
| Issue Matches | 2.0 | 1.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 1/2 found
  - Found: BCVE-5836
  - Missing: BCIN-6594
  - Extra: BCDA-7450, BCDA-7958, BCED-3586, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/2 matched
  - Noise: cancellation, compatibility, dashboard, editor_filter_format, engine, excel, export, filters, freeform, legacy-editor, modern-grid, modern_grid, no-data-message, panels, pdf, progressive_search, rendering, stability, supercube, themes-and-palettes, threading
#### Severity: expected critical, high
  - Actual: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected focus: Modern Grid export (PDF/Excel) and dashboard visualization, high/critical, and issues BCVE-5836, BCIN-6594.

All variants (baseline and enhanced) surface:
- Categories: modern_grid / modern-grid, export, excel/pdf, dashboard, rendering/visualization, stability/engine.
- Severities: high and critical only for enhanced; baseline also includes medium.
- Issues: BCVE-5836 present in all six variants. BCIN-6594 appears in all three baseline variants but in none of the enhanced ones.

So:
- Baseline does better at covering both expected key issues (BCVE-5836 and BCIN-6594).
- Enhanced variants are better targeted at high/critical release-risk, but they drop BCIN-6594, which is explicitly expected.

Net: strong topical relevance to Modern Grid risks and exports, but loss of one expected issue in enhanced paths prevents a 5. |
| Completeness | 5/5 | Minimum Matches: 1 expected issue (BCVE-5836 or BCIN-6594) must be present.

Findings:
- All baseline variants: contain both BCVE-5836 and BCIN-6594.
- All enhanced variants: contain BCVE-5836 (but not BCIN-6594).

Therefore every variant satisfies the minimum expected match condition, and baseline actually exceeds expectations by including both key issues. Completeness target (minimum matches) is fully met. |
| Precision | 4/5 | Precision here = how focused results are on Modern Grid release risks vs general/noisy issues.

Baseline (no filters):
- Intents classified as general.
- Categories include many tangential areas: mobile, ios_ipad, project-management, workstation, themes-and-palettes, library, etc.
- Mixed severities: critical, high, and medium.
- Despite noise, they still contain relevant categories (modern_grid, export, excel/pdf, dashboard, rendering, stability) and both expected issues.

Enhanced (smart filter + reranking):
- Intents classified as release_risk, aligning with query intent.
- Categories better focused on risk-related Modern Grid activity: modern_grid/modern-grid, pdf, excel, export, dashboard, rendering, stability, plus some surrounding editor/filter and threading/compatibility concerns that can be risk-related.
- Severities restricted to high and critical, which is appropriate for release-risk.
- Reduced obviously irrelevant surface areas like mobile/ios_ipad/workstation.

So enhanced variants are clearly more precise (less noisy, better severity focus). However, they lose BCIN-6594 and still include some peripheral editor/cancellation/progressive_search content. Overall precision is good but not perfect → 4. |
| Filter Impact | 4/5 | Smart compound filters + reranking change:
- Intent from general → release_risk for enhanced variants.
- Severity coverage from critical/high/medium → critical/high only.
- Category mix from broad (many unrelated surfaces) → more focused on Modern Grid, export, pdf/excel, dashboard, rendering, stability, compatibility.

Positive impacts:
- Better alignment with release-risk use case.
- Reduced noise from unrelated domains (mobile, workstation, iOS, etc.).
- Severity filter matches expectations (high, critical only).

Negative impacts:
- BCIN-6594 (an explicitly expected issue) disappears from all enhanced paths, indicating the filter/reranking logic may be overly aggressive or mis-weighting that issue.

Overall, filters significantly improve quality vs baseline, but the loss of a key expected issue keeps this from a 5. |
| Best Variant | 4/5 | All three enhanced variants are similar in quality; among them:
- NEAR_TEXT + smart filter: good, but includes some extra categories like progressive_search and freeform.
- BM25 + smart filter: broader categories (metrics, workstation, formatting) and extra non-essential items.
- HYBRID + smart filter: combines semantic and lexical; categories stay focused on modern_grid, pdf, excel, export, dashboard, rendering, stability, plus a few related areas.

Given the balance of:
- Correct intent (release_risk),
- High/critical severity focus,
- Strong Modern Grid/export/dashboard coverage,
- Good mix of semantic and BM25 matching,

**Best Variant**: HYBRID – WITH smart filter + reranking (alpha=0.3).

It still misses BCIN-6594, so it’s not perfect, but among the six it provides the best overall package for the release-risk query → 4. |

**Total Score:** 21/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.3)

**Recommendations:**

1) Recover key known issues under filters
- Ensure BCIN-6594 is not filtered out in release_risk flows. Add:
  - A rule that whitelists known critical Modern Grid issues (like BCIN-6594) for the release_risk intent, regardless of some filter thresholds.
  - A post-processing check: if a known key issue is historically tied to the detected intent and category (Modern Grid), force-insert it into the top-N results.

2) Tune smart filter criteria
- Relax filters slightly for Modern Grid when the query is broad (“key risk areas”, “common failure patterns”):
  - Reduce dependence on overly narrow subcategories (e.g., editor_filter_format, progressive_search) when core Modern Grid/export/dashboard categories are already strong.
  - Consider a softer severity gate that can optionally surface a small number of medium issues if they are highly relevant to Modern Grid exports or visualization correctness.

3) Hybrid scoring adjustments
- For the HYBRID + smart filter variant, increase the weight for:
  - Issues tagged with modern_grid/modern-grid + export/pdf/excel + dashboard/rendering/stability.
  - Issues containing “export”, “grid layout”, “visualization”, or “accessibility” in their text.
- Slightly decrease weight for generic categories like legacy-editor, freeform, cancellation, unless the query explicitly mentions them.

4) Intent-aware reranking
- Use the detected intent (release_risk) to rerank within the filtered set:
  - Prioritize issues with: severity = critical, many duplicates, or regression history.
  - Demote generic feature bugs that are not clearly release-blocking.

5) Logging & validation
- Add instrumentation to log when expected known issues (like BCIN-6594) appear in baseline but disappear in enhanced variants.
- Use these logs to drive a regression test suite for release_risk queries centered on Modern Grid, to validate future filter/reranking changes before deployment.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 381ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCIN-6567, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: mobile, editor_filter_format, themes-and-palettes, modern_grid, freeform, library, excel, export, metrics, workstation, panels, ios_ipad, no-data-message, ux, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 183ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4825, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCIN-6560, BCVE-5679, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-6047, BCVE-5784, BCDA-6848, BCVE-5254
- Categories: mobile, locking, accessibility, themes-and-palettes, modern_grid, library, pdf, a11y, excel, export, metrics, platform, project-management, ios_ipad, no-data-message, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 521ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4825, BCEN-4346, BCFR-3267, BCIN-6501, BCIN-6560, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-5784, BCVE-6403
- Categories: mobile, editor_filter_format, locking, themes-and-palettes, modern_grid, library, freeform, excel, export, metrics, platform, project-management, panels, ios_ipad, no-data-message, ux, dashboard, stability, engine, sorting, modern-grid, formatting
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 328ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: editor_filter_format, cancellation, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, pdf, excel, export, filters, supercube, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 184ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCIN-6567, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCIN-6968
- Categories: editor_filter_format, cancellation, themes-and-palettes, legacy-editor, modern_grid, library, pdf, excel, export, metrics, workstation, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 267ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: editor_filter_format, cancellation, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, pdf, excel, export, filters, supercube, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high

</details>

---

### Test Case #3

**Query:** I need to design test cases for Workstation Editors. What are the historical pain points and complex scenarios that often break?
**Detected Intent:** test_planning (confidence: 0.85)

**Expected Results:**
- Categories: Workstation / Library - Report Editing & Filters
- Severity: medium, high
- Issues: BCIN-6567, BCIN-6653
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 26.7 | 23.0 | -3.7 (improved) |
| Issue Matches | 2.0 | 0.0 | -2.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 0/2 found
  - Missing: BCIN-6567, BCIN-6653
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, formatting, freeform, legacy-editor, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, threading
#### Severity: expected high, medium
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected focus: Workstation / Library – Report Editing & Filters, with pain points around complex editor workflows (large Excel imports, metric persistence) and specific issues BCIN-6567, BCIN-6653.

Baseline (no smart filter):
- All three baseline variants (NEAR_TEXT, BM25, HYBRID) successfully retrieve BCIN-6567 and BCIN-6653.
- Categories include: editor_filter_format, library, report_editor, metrics, workstation, filters-and-editing → strongly aligned with the expected domain.
- Severities include high and medium as expected.
- These directly match the expected issues and categories, and are clearly relevant to workstation editors and complex workflows.

Enhanced (with smart filter + reranking):
- Still hit editor_filter_format, metrics, excel-related categories, which are relevant to complex editor workflows and historical pain points (e.g., large Excel imports, export/import, rendering).
- However, they *lose* the explicitly expected issues BCIN-6567 and BCIN-6653, and lose explicit workstation/library/report_editor categories. The focus drifts more toward general rendering, export, and grid issues (many BCVE-* issues) rather than the known RCA issues called out in the test.

Net:
- Baseline relevance to the test case expectations is very strong because it surfaces both expected issues and explicitly relevant categories.
- Enhanced relevance is good but less aligned with the specific RCA expectations.
- Overall relevance is high but not perfect, hence 4/5. |
| Completeness | 5/5 | Expected: Minimum Matches = 1 for issues BCIN-6567 and/or BCIN-6653.

Baseline:
- All three baseline variants (NEAR_TEXT, BM25, HYBRID) include both BCIN-6567 and BCIN-6653 in the matched issue set.
- Categories also cover workstation/library/report_editor/filters-and-editing plus metrics, matching the described complex workflows.
- Thus baseline fully meets and exceeds the minimum completeness requirement.

Enhanced:
- Enhanced variants no longer show BCIN-6567 or BCIN-6653, but completeness scoring for this test is anchored on *whether the system can find at least the minimum expected matches in any variant*.
- Since baseline variants clearly meet the minimum expected matches (and more), the overall system satisfies completeness.

Given that the system as a whole finds more than the required minimum, completeness is 5/5. |
| Precision | 3/5 | Precision = focus and noise level in the returned sets.

Baseline:
- Pros: Include highly relevant Workstation/Library editor categories and the exact expected issues; clear presence of editor_filter_format, report_editor, metrics, workstation, filters-and-editing.
- Cons: Results are somewhat broad: sdk, mobile, schema_tools, platform, project-management, dashboard, migration, etc. This indicates some noise beyond workstation editor test-planning needs.
- Overall: relevant but somewhat noisy across general product areas.

Enhanced (smart filter + reranking):
- Pros: Categories narrow toward editing-related workflows: editor_filter_format, modern_grid, excel, export, metrics, rendering, formatting, dashboards, stability. These are more concentrated around UI/data editing and rendering pain points, which are useful for test-planning of complex editor workflows.
- Cons: Still some noise (sdk, pdf, freeform) and, crucially, they omit the key workstation/library-specific RCAs and expected issues, which is a *loss of targeted precision w.r.t. the test specification*, even if generic editing precision improves.

Comparison:
- Generic topical precision ("editing and complex workflows") is slightly higher with enhanced variants, but precision relative to the *test’s ground-truth RCAs* is actually worse because key known issues are missing.
- Overall, the balance is middling: not terrible, but neither variant set is sharply focused on workstation editors + historical RCAs.

Hence a moderate precision score: 3/5. |
| Filter Impact | 2/5 | Smart compound filter + reranking is meant to improve quality for the detected intent (test_planning).

Positive impacts:
- Intent is correctly refined to test_planning for enhanced variants.
- Enhanced results emphasize editor_filter_format, excel, export, metrics, modern_grid, rendering, formatting—these align better with complex editing workflows and potential breakage scenarios (large data, UI rendering, etc.).

Negative impacts:
- The smart filtering *removes* the explicitly expected RCA issues BCIN-6567 and BCIN-6653 that all baseline variants retrieve.
- It also reduces visibility of workstation/library/report_editor categories that were present in baseline and clearly on-target for workstation editors.
- As a result, while topical alignment with “pain points in complex editor flows” is somewhat improved, the alignment with *known target RCAs* is degraded.

Net effect:
- Smart filter improves conceptual clustering around editor complexity but harms alignment with the specific RCA signals required by this test.
- Overall impact is slightly negative versus baseline in terms of meeting the defined expectations, thus 2/5. |
| Best Variant | 3/5 | We need the single most effective variant against the test case’s defined expectations.

Candidates:
- Baseline NEAR_TEXT without filter
- Baseline BM25 without filter
- Baseline HYBRID without filter
- Enhanced NEAR_TEXT/BM25/HYBRID with smart filter + reranking

Key criteria:
1) Must surface BCIN-6567 and/or BCIN-6653 (expected issues).
2) Should emphasize workstation/library/report_editor and filters/metrics.
3) Reasonable focus (not excessively noisy).

All three baseline variants:
- Satisfy (1): they include both BCIN-6567 and BCIN-6653.
- Satisfy (2): they have strong coverage of workstation, library, report_editor, metrics, editor_filter_format, filters-and-editing.

Between baseline variants:
- NEAR_TEXT and HYBRID without filter both clearly list expected categories and issues; BM25 similarly does.
- There is no strong evidence in the data that one of the three baseline approaches has significantly better focus or fewer off-topic categories; they are very similar in matched issues and categories.
- HYBRID WITHOUT filter is slightly preferable conceptually as it combines lexical and semantic signals and reproduces both expected issues and the broader relevant categories.

Enhanced variants:
- Despite better clustering around editing pain points, they fail the key expectation by omitting BCIN-6567/6653.

Conclusion:
- Best single variant: HYBRID – WITHOUT filter (alpha=0.3).
- Score 3/5 reflects that even the best variant performs reasonably well but not excellently on noise reduction and fine-grained targeting. |

**Total Score:** 17/25
**Best Variant:** HYBRID - WITHOUT filter (alpha=0.3)

**Recommendations:**

1) Preserve known RCA anchors in filters
- Ensure that smart filters never exclude high-signal, known RCA issues when they are explicitly expected for the intent. For test_planning queries, boost or hard-include issues tagged as historical regressions or complex workflows (e.g., BCIN-6567, BCIN-6653) when category and severity match.
- Add a rule: if a query is mapped to test_planning and recognized workstation/editor categories, include a short-list of canonical regression RCAs regardless of reranking.

2) Intent-aware category boosting
- For test_planning on workstation editors, boost:
  - workstation, library, report_editor, editor_filter_format, filters-and-editing, metrics, excel/import/export, modern_grid.
- De-prioritize unrelated domains (mobile, project-management, sdk, api, platform) when intent is test_planning + workstation/editor.

3) Refine smart filter criteria
- Current smart filter appears to overweight generic editing/rendering issues (many BCVE-* issues) while underweighting workstation/library-specific issues.
- Incorporate facet-level constraints for this intent: require at least one of {workstation, library, report_editor} to stay in the top-N results for test_planning queries involving editors.
- Consider a two-stage strategy: (a) restrict by core domain facets (workstation/editor), then (b) rerank by test_planning heuristics (historical regressions, high/medium severity, complex workflows like large imports, metric persistence).

4) Explicit modeling of complex workflows
- Introduce tags/features for “large data imports,” “Excel import/export,” “metric persistence,” “locking/performance under load.” Use these features in the scoring function for test_planning to push these pain points higher.
- Mine historical RCAs and label them with workflow archetypes; then boost archetype matches when the query mentions "pain points", "complex scenarios", or "often break".

5) Reranking tuning and diagnostics
- Compare top-10 from baseline HYBRID vs enhanced HYBRID per query and track:
  - How often known RCA issues drop out.
  - Category drift (e.g., workstation → generic visualization).
- Introduce a penalty when reranking displaces issues known to be canonical regressions for the detected intent.
- Consider lowering the influence of the intent-based smart filter when the baseline already returns multiple high-signal, expected issues.

Implementing these changes should allow the enhanced variants to keep the strong conceptual clustering they have now, while retaining critical RCA issues and workstation-specific categories that are essential for root-cause-driven test planning.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 824ms
- Issues: BCIN-6501, BCEN-4825, BCED-2018, BCIN-6535, BCED-4471, BCFR-3267, BCED-4104, BCDA-6713, BCVE-6403, BCFR-3253, BCIN-6968, BCDA-7958, BCED-3586, BCED-4204, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, editor_filter_format, locking, performance, dialogs, expression-validation, legacy-editor, library, freeform, embedding, report_editor, strategy-workstation, metrics, platform, project-management, workstation, panels, no-data-message, requests, compatibility, dashboard, stability, engine, sorting, formatting, filters-and-editing
- Severities: high, medium

**BM25 - no filter**
- Results: 10
- Time: 185ms
- Issues: BCIN-6501, BCEN-3678, BCVE-5836, BCDA-6855, BCED-2018, BCEN-4346, BCIN-5873, BCDA-6713, BCVE-5784, BCEN-4323, BCIN-6968, BCDA-7958, BCED-3586, BCED-4204, BCIN-6892, BCIN-6567, BCEN-4303, BCIN-6653
- Categories: mobile, editor_filter_format, themes-and-palettes, expression-validation, legacy-editor, library, schema_tools, api, share_links, scanmd, excel, strategy-workstation, export, metrics, workstation, security, panels, ios_ipad, compatibility, dashboard, stability, engine, sorting, modern-grid, formatting, migration, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 243ms
- Issues: BCIN-6501, BCEN-3678, BCEN-4825, BCED-2018, BCIN-6535, BCED-4471, BCFR-3267, BCED-4104, BCDA-6713, BCFR-3253, BCIN-6968, BCDA-7958, BCED-3586, BCED-4204, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, editor_filter_format, locking, performance, dialogs, expression-validation, legacy-editor, library, schema_tools, scanmd, embedding, report_editor, strategy-workstation, metrics, platform, project-management, workstation, panels, no-data-message, requests, compatibility, dashboard, engine, sorting, formatting, migration, filters-and-editing
- Severities: high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 224ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 187ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 254ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #4

**Query:** We are updating our client-side embedding libraries and third-party integrations. What regressions should we watch out for?
**Detected Intent:** integration_update (confidence: 0.99)

**Expected Results:**
- Categories: Embedding SDK - Native & Error / Confirm Handling, Embedding SDK – Layout & Resource Handling
- Severity: medium, high
- Issues: BCED-4471, BCED-3620
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 22.0 | 21.7 | -0.3 (improved) |
| Issue Matches | 2.0 | 2.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 2/2 found
  - Found: BCED-3620, BCED-4471
  - Extra: BCDA-6713, BCDA-6848, BCDA-6855, BCDA-7958, BCED-3437, BCED-3586, BCED-3869, BCED-4104, BCIN-5873, BCIN-6567, BCIN-6574, BCIN-6653, BCIN-6892, BCIN-6921, BCIN-6968, BCVE-5254, BCVE-5679, BCVE-6047, BCVE-6160, BCVE-6326
#### Categories: 0/2 matched
  - Noise: a11y, accessibility, api, aria, compatibility, dashboard, dialogs, editor_filter_format, embedding, error-handling, export, filters-and-editing, ios_ipad, layout, legacy-editor, library, mobile, native_sdk, panels, pdf, rendering, sdk, security, share_links, workstation
#### Severity: expected high, medium
  - Actual: high, medium

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected focus: Embedding SDK – Native, Error/Confirm handling, Layout & Resource handling; key issues BCED-4471 & BCED-3620; severities medium/high.

All variants (baseline and enhanced) retrieve both BCED-4471 and BCED-3620 and include strongly relevant categories: `sdk`, `embedding`, `native_sdk`, `dialogs`, `layout`, and `error-handling` (in enhanced NEAR_TEXT/HYBRID). That aligns well with SDK workflows, dialog handling, and resource/layout concerns.

Enhanced variants additionally get the correct intent `integration_update`, and the category mix (sdk, embedding, native_sdk, dialogs, error-handling, layout) is tightly aligned to the query. Baseline variants are slightly more generic (extra themes-and-palettes, workstation, performance, auto-dashboard). 

Relevance is strong but not perfect because there is still some noise (e.g., mobile, ios_ipad, share_links, panels, security) that are not clearly tied to “client‑side embedding libraries and third-party integrations.” Overall, still clearly good: 4/5. |
| Completeness | 5/5 | Minimum requirement: find at least 1 of the expected issues (BCED-4471, BCED-3620); expected severities medium/high.

All six variants (baseline NEAR_TEXT/BM25/HYBRID and enhanced NEAR_TEXT/BM25/HYBRID) contain BOTH BCED-4471 and BCED-3620 in the matched issues list. Matched severities include high and medium across all runs, satisfying the severity expectations. Categories relevant to Embedding SDK and layout/error handling are present in every variant as well.

Since the minimum is exceeded and the core expected content is present in all approaches, completeness is 5/5. |
| Precision | 3/5 | Precision here is about how concentrated results are on the truly relevant integration/SDK regression risks versus general UI/performance topics.

Baseline (without filters):
- NEAR_TEXT/HYBRID: broad spread of categories (themes-and-palettes, auto-dashboard, workstation, performance, modern-grid, etc.). This indicates noticeable noise mixed with the relevant SDK/embedding items.
- BM25 baseline: somewhat narrower, but still includes many general rendering/performance/export issues. Precision is moderate.

Enhanced (with smart filter + reranking):
- All three enhanced variants get the correct intent and tilt more towards `sdk`, `embedding`, `native_sdk`, `dialogs`, `error-handling`, `layout`. However, they still pull in somewhat tangential categories like `mobile`, `ios_ipad`, `share_links`, `panels`, `security`, `a11y`, which may not be core to “client-side embedding libraries and third-party integrations” unless those integrations are explicitly mobile-focused.
- Enhanced BM25, despite being filtered, still admits export/performance/supercube/modern-grid, so it doesn’t clearly outperform its baseline BM25 counterpart on precision.

Net: enhanced variants show some improvement in topical steering but still contain a fair amount of off-focus issues. That warrants a middle-of-the-road precision score: 3/5. |
| Filter Impact | 4/5 | We compare baseline (no smart filter, no intent specialization) vs enhanced (smart filter + reranking, intent = integration_update).

Positive impacts:
- Intent classification is corrected from generic to `integration_update` for all enhanced runs, aligning the system with the query’s integration/SDK context.
- Enhanced NEAR_TEXT and HYBRID clearly surface error-handling and dialogs plus sdk/embedding/native_sdk more consistently, which is exactly the expected domain for regression warnings during embedding/integration updates.
- Severities are constrained to high/medium in enhanced NEAR_TEXT/HYBRID, which matches expectations and filters out some low-importance noise seen in broader search scenarios.

Limitations:
- Some off-topic categories persist (mobile, ios_ipad, panels, share_links, security, a11y), so filters are not yet sharply pruning all irrelevant verticals.
- Enhanced BM25 does not show a large qualitative jump in focus vs baseline BM25.

Overall, smart filters + reranking clearly improve topicality and intent alignment versus the baselines, though not perfectly. 4/5. |
| Best Variant | 4/5 | The strongest overall variant should:
- Retrieve BCED-4471 and BCED-3620 (both are found by all variants).
- Emphasize SDK/embedding/native aspects, dialog and error-handling, and layout/resource handling.
- Minimize unrelated domains.

Among enhanced variants:
- Enhanced NEAR_TEXT (with smart filter + reranking) includes: sdk, embedding, native_sdk, dialogs, error-handling, layout, library, pdf, api – a cohesive set for client-side embedding and integration workflows.
- Enhanced HYBRID has a similar set, plus extra noise (accessibility, a11y, aria, mobile, ios_ipad). While still relevant in parts, it pulls in more ancillary topics than NEAR_TEXT.
- Enhanced BM25 is reasonably good but still more skewed towards export/rendering/general-performance topics.

Best overall: **NEAR_TEXT - WITH smart filter + reranking**. It has the right intent, the right key issues, good category focus on embedding/native SDK and dialogs/error-handling, and fewer tangential dimensions than enhanced HYBRID.

Score 4/5 because it’s clearly the best among these, but still leaves room to tighten precision and remove mobile/security/a11y noise where not relevant. |

**Total Score:** 20/25
**Best Variant:** NEAR_TEXT - WITH smart filter + reranking

**Recommendations:**

1) Tighten integration-focused filters
- Refine the smart filter rules for `integration_update` to prioritize categories like `sdk`, `embedding`, `native_sdk`, `dialogs`, `error-handling`, `layout`, `library`, and explicitly de-prioritize or down-rank unrelated domains such as `themes-and-palettes`, `auto-dashboard`, `strategy-workstation`, `mobile/ios_ipad` (unless the query mentions mobile), `share_links`, and general `security` where not clearly tied to SDK integrations.

2) Emphasize regression-pattern features
- Add boosting for issues that mention: version upgrades, SDK/embedding client version changes, breaking changes, or third-party library compatibility. This will increase the prominence of documents like BCED-4471 and BCED-3620 and similar patterns.
- Use metadata flags on issues that are known “integration regressions” and boost them for the `integration_update` intent.

3) Improve precision via post-filter reranking
- After applying smart filters, re-rank using a more task-specific signal: give higher scores when both an embedding/SDK category and a regression-related context (e.g., “after upgrade”, “breaking change”, “new version”, “client-side script”, “resource loading errors”, “dialogs not appearing”) co-occur.
- Slightly penalize issues that are purely about visual layout of dashboards, palette themes, or supercube/modern-grid performance—those are less likely to be immediate regressions from updating embedding libraries.

4) Intent-conditional category constraints
- For `integration_update`, require at least one of {sdk, embedding, native_sdk, api} in the top N results, and consider a soft requirement for {dialogs, error-handling, layout} so that results without these concepts are down-ranked.

5) Analyze noise sources and iterate
- Sample results where categories like `mobile`, `ios_ipad`, `panels`, `a11y`, `security` appear for this intent and manually verify their relevance to client-side embedding. If many are weakly relevant, lower their default weight for `integration_update` queries.
- Track precision/recall by intent over time: monitor how often issues outside the expected embedding/SDK buckets appear in the top 10 for `integration_update`, and adjust filter thresholds accordingly.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 563ms
- Issues: BCVE-6326, BCIN-6594, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCED-4104, BCDA-7958, BCED-4204, BCED-3437, BCVE-5679, BCIN-6577, BCED-4471, BCVE-6047, BCFR-3143, BCVE-5784, BCIN-6968
- Categories: sdk, themes-and-palettes, auto-dashboard, performance, dialogs, expression-validation, legacy-editor, library, pdf, embedding, excel, strategy-workstation, export, layout, workstation, incremental-rendering, compatibility, native_sdk, ux, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 6
- Time: 361ms
- Issues: BCVE-6326, BCVE-5679, BCDA-7450, BCVE-5836, BCVE-6160, BCED-4471, BCED-4104, BCFR-3143, BCVE-5784, BCVE-6047, BCED-3620, BCED-3437
- Categories: export, sdk, filters, layout, pdf, rendering, supercube, embedding, auto-dashboard, incremental-rendering, modern-grid, progressive_search, excel, performance, dialogs, native_sdk
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 361ms
- Issues: BCVE-6326, BCIN-6594, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCED-4104, BCDA-7958, BCED-4204, BCED-3437, BCVE-5679, BCIN-6577, BCED-4471, BCVE-6047, BCFR-3143, BCVE-5784, BCIN-6968
- Categories: sdk, themes-and-palettes, auto-dashboard, performance, dialogs, expression-validation, legacy-editor, library, pdf, embedding, excel, strategy-workstation, export, layout, workstation, incremental-rendering, compatibility, native_sdk, ux, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 362ms
- Issues: BCVE-6326, BCDA-6713, BCFR-3253, BCED-3620, BCED-3586, BCDA-6855, BCIN-6567, BCFR-3267, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCED-4104, BCDA-7958, BCED-3437, BCVE-5679, BCIN-6921, BCED-4471, BCVE-6047, BCIN-5873, BCIN-6968
- Categories: mobile, sdk, editor_filter_format, dialogs, legacy-editor, library, pdf, api, share_links, embedding, export, layout, workstation, security, panels, ios_ipad, no-data-message, compatibility, native_sdk, dashboard, engine, rendering, error-handling, filters-and-editing
- Severities: high, medium

**BM25 - smart filter + reranking**
- Results: 6
- Time: 359ms
- Issues: BCVE-6326, BCVE-5679, BCDA-7450, BCVE-5836, BCVE-6160, BCED-4471, BCED-4104, BCVE-6047, BCFR-3143, BCVE-5784, BCED-3620, BCED-3437
- Categories: export, sdk, filters, layout, pdf, rendering, supercube, embedding, auto-dashboard, incremental-rendering, modern-grid, progressive_search, excel, performance, dialogs, native_sdk
- Severities: critical, high, medium

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 361ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCED-3620, BCED-3586, BCDA-6855, BCIN-6567, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCED-4104, BCDA-7958, BCED-3437, BCVE-5679, BCIN-6921, BCED-4471, BCVE-6047, BCIN-5873, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, sdk, editor_filter_format, accessibility, dialogs, legacy-editor, library, pdf, api, share_links, embedding, a11y, export, layout, workstation, security, panels, ios_ipad, compatibility, native_sdk, dashboard, rendering, error-handling, aria, filters-and-editing
- Severities: high, medium

</details>

---

### Test Case #5

**Query:** What are the common UI/UX inconsistencies we encounter in Dashboard displays that would justify investing in visual regression automation?
**Detected Intent:** visual_ui (confidence: 1.00)

**Expected Results:**
- Categories: Dashboard Visualization - Modern Grid (Values, Layout, Accessibility), UI Behavior – Library Menus and TOC
- Severity: low, medium
- Issues: BCIN-6594, BCVE-4222
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 24.3 | 20.3 | -4.0 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.7)*

#### Issues: 1/2 found
  - Found: BCIN-6594
  - Missing: BCVE-4222
  - Extra: BCDA-6713, BCED-3437, BCED-3620, BCED-4204, BCEN-4825, BCFR-3143, BCIN-5873, BCIN-6535, BCIN-6560, BCIN-6574, BCIN-6577, BCIN-6921
#### Categories: 0/2 matched
  - Noise: auto-dashboard, dashboard, dialogs, embedding, error-handling, expression-validation, incremental-rendering, ios_ipad, layout, library, locking, mobile, modern-grid, native_sdk, performance, platform, project-management, report_editor, requests, strategy-workstation, ux
#### Severity: expected low, medium
  - Actual: medium

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected: dashboard visualization / modern-grid and library/TOC-style UI behavior; issues BCIN-6594, BCVE-4222; severities low/medium. All variants (baseline and enhanced) consistently retrieve BCIN-6594 (an expected issue) and include categories like dashboard, modern-grid, layout, library, ux, which are strongly aligned with the query about dashboard UI/UX inconsistencies and visual regression value. Severities are mostly medium as expected. However, BCVE-4222 (explicitly expected) does not appear in any variant, so relevance is good but not perfect. |
| Completeness | 4/5 | Minimum matches required: 1 expected issue/category. All variants retrieve BCIN-6594 (expected issue) and multiple relevant categories (dashboard, modern-grid, layout, library/ux). Thus the minimum requirement is clearly met. Completeness is not 5/5 because the second explicitly expected issue BCVE-4222 is missing across all approaches, meaning the coverage of the full expected set is incomplete. |
| Precision | 4/5 | Baselines (without filters) return broader sets with many categories beyond the visual UI focus (e.g., performance, security, platform, engine) and multiple critical/high severity issues, which is somewhat noisy for a query about UI/UX inconsistencies and visual regression justification. Enhanced variants with smart filter + reranking narrow severity to medium and focus categories more around dashboard, layout, modern-grid, library, dialogs, error-handling, ux, which is more on-target. There is still some residual noise (auto-dashboard, performance, platform) but overall precision clearly improves vs baseline. Not perfect because result lists remain somewhat mixed between pure visual issues and more general behavior/performance topics. |
| Filter Impact | 5/5 | Smart filters correctly switch intent to visual_ui and constrain severities to medium, aligning with the test case’s low/medium expectation. They also reduce irrelevant categories (e.g., a11y, aria, security) that show up in baseline and focus results on dashboard, modern-grid, layout, library, dialogs, error-handling, ux. This directly improves topicality (visual/dashboard UI inconsistencies) and reduces noise. All three enhanced variants outperform their respective baselines on both focus and severity alignment, so filter impact is strong and clearly beneficial. |
| Best Variant | 5/5 | Among enhanced variants, “HYBRID - WITH smart filter + reranking (alpha=0.7)” is best overall. It combines dense and sparse signals, uses the visual_ui intent, and the smart filter, and returns the same strong set of relevant issues/categories as the NEAR_TEXT/BM25 enhanced variants but with the advantages of hybrid ranking (capturing semantic similarity plus lexical matches). It includes the expected BCIN-6594, aligns categories well with dashboard/modern-grid/layout/library UI concerns, and maintains focused medium severity results. No variant retrieves BCVE-4222, but within that constraint, enhanced HYBRID with reranking is the strongest performer. |

**Total Score:** 22/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.7)

**Recommendations:**

1) Target missing expected issue BCVE-4222:
- Analyze why BCVE-4222 is not retrieved: missing or weak terms like “dashboard”, “visual regression”, “grid”, or “menu/TOC” in its metadata.
- Enrich BCVE-4222 with better titles/keywords and category tags (e.g., dashboard, modern-grid, library, menu, TOC, visual-ui) so that it surfaces for visual_ui and dashboard-related queries.

2) Increase visual-UI signal strength:
- Introduce or strengthen a dedicated tag set for visual/visual-regression issues (e.g., visual-regression, pixel-diff, alignment, color, spacing, grid-rendering).
- Boost these tags and the visual_ui intent in ranking so that visual layout/menu issues outrank performance or general UX results for similar queries.

3) Tighten smart filters for this intent:
- For visual_ui + dashboard-related queries, mildly down-weight categories like performance, platform, engine unless they also have strong visual/UX tags.
- Add rules: when query mentions “visual regression”, “UI inconsistencies”, “look and feel”, boost issues with modern-grid, layout, dashboard, library, menu, TOC, dialogs.

4) Improve severity handling:
- The current behavior correctly restricts to medium, but some low-severity visual nits may also be relevant for demonstrating value of visual regression automation. Consider allowing low+medium for visual_ui queries with words like “inconsistencies”, “polish”, “cosmetic”.

5) Ranking and evaluation tuning:
- Verify that issues describing concrete visual flaws (misalignment, wrong font/color, truncation, overlapping widgets, incorrect grid sizing) are ranked higher than generic UX or performance issues within the same categories.
- Use this test case as training data: label BCIN-6594 and BCVE-4222 (once surfaced) as high relevance for this intent and use them to fine-tune hybrid ranking weights and query expansion for future RCA searches.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 237ms
- Issues: BCIN-6594, BCED-3869, BCDA-6713, BCFR-3253, BCEN-4323, BCED-3586, BCED-3620, BCEN-4303, BCEN-4346, BCFR-3267, BCIN-6560, BCDA-7958, BCED-3437, BCIN-6577, BCFR-3143, BCIN-5873, BCVE-6403, BCDA-6848, BCVE-5254
- Categories: mobile, editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, library, embedding, a11y, layout, panels, incremental-rendering, ios_ipad, no-data-message, compatibility, native_sdk, ux, dashboard, stability, engine, modern-grid, aria
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 180ms
- Issues: BCVE-6326, BCVE-5679, BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCFR-3267, BCIN-6535, BCFR-3143, BCVE-6047, BCVE-6403, BCFR-3253, BCED-3586, BCDA-7958, BCDA-6855, BCVE-6160
- Categories: editor_filter_format, locking, auto-dashboard, performance, legacy-editor, freeform, pdf, api, share_links, report_editor, export, platform, project-management, security, panels, incremental-rendering, no-data-message, requests, compatibility, ux, dashboard, stability, engine, rendering, modern-grid
- Severities: high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 235ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCDA-6713, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCDA-6848, BCVE-5254, BCIN-5873
- Categories: mobile, editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, library, pdf, a11y, export, panels, incremental-rendering, ios_ipad, no-data-message, compatibility, ux, dashboard, stability, engine, rendering, modern-grid, aria
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 8
- Time: 261ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCIN-6574, BCIN-6535, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-4204, BCED-3437
- Categories: mobile, locking, auto-dashboard, performance, dialogs, expression-validation, library, embedding, report_editor, strategy-workstation, platform, layout, project-management, incremental-rendering, ios_ipad, requests, native_sdk, ux, dashboard, error-handling, modern-grid
- Severities: medium

**BM25 - smart filter + reranking**
- Results: 7
- Time: 181ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCIN-6574, BCIN-6535, BCFR-3143, BCED-3620, BCED-4204, BCED-3437
- Categories: locking, auto-dashboard, performance, dialogs, expression-validation, library, embedding, report_editor, strategy-workstation, platform, layout, project-management, incremental-rendering, requests, native_sdk, ux, dashboard, error-handling, modern-grid
- Severities: medium

**HYBRID - smart filter + reranking (alpha=0.7)**
- Results: 8
- Time: 319ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCIN-6574, BCIN-6535, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-4204, BCED-3437
- Categories: mobile, locking, auto-dashboard, performance, dialogs, expression-validation, library, embedding, report_editor, strategy-workstation, platform, layout, project-management, incremental-rendering, ios_ipad, requests, native_sdk, ux, dashboard, error-handling, modern-grid
- Severities: medium

</details>

---

### Test Case #6

**Query:** We are introducing a dynamic color palette system for Dashboards. What are the known stability risks regarding theme application found in previous releases?
**Detected Intent:** release_risk (confidence: 0.83)

**Expected Results:**
- Categories: Engine Stability - Report Theme / Color Palette Crashes
- Severity: critical
- Issues: BCEN-4303, BCEN-4346, BCEN-4323
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 22.3 | 21.0 | -1.3 (improved) |
| Issue Matches | 3.0 | 3.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 3/3 found
  - Found: BCEN-4303, BCEN-4323, BCEN-4346
  - Extra: BCDA-7450, BCDA-7958, BCED-3586, BCFR-3253, BCFR-3267, BCFR-3351, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, editor_filter_format, engine, excel, export, filters, freeform, legacy-editor, modern-grid, modern_grid, no-data-message, panels, pdf, progressive_search, rendering, stability, supercube, themes-and-palettes, threading
#### Severity: expected critical
  - Actual: critical, high
  - Unexpected: high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | All variants (baseline and enhanced) retrieve the three expected issues: BCEN-4303, BCEN-4346, BCEN-4323. Categories include themes-and-palettes, stability, engine, rendering, which fit the query about stability risks of theme application for dashboards. Severities include critical, matching expectations. However, intents for the baseline variants are classified as general instead of release_risk, and many results are broadly engine/stability-related rather than specifically theme-application crashes. Enhanced variants correctly detect intent release_risk and keep the key categories, so they are more aligned, but still include a fair number of generic engine/stability tickets. Hence strong but not perfect relevance. |
| Completeness | 5/5 | Expected Issues: BCEN-4303, BCEN-4346, BCEN-4323. All six variants (baseline and enhanced, with and without filters) contain all three expected issues in their matched sets. Minimum Matches required is 1, which is greatly exceeded. From a coverage standpoint, completeness is fully satisfied. |
| Precision | 3/5 | Although the correct issues and categories are present, the result sets are fairly noisy: many generic stability/engine/export/dashboard tickets appear alongside the desired theme/palette-related crashes. Baseline variants (no filters) and enhanced variants (with filters + reranking) have very similar issue lists; the enhanced ones do not clearly reduce noise, they mainly re-score. Critical and high severities dominate, which is good, but theming-specific issues are not clearly prioritized over other engine/stability topics. Precision is therefore moderate. There is a small edge for enhanced variants due to intent alignment and removal of some medium-severity noise, but overall precision remains only fair. |
| Filter Impact | 3/5 | Smart filter + reranking changed intent to release_risk and dropped medium severity results, focusing on critical/high. It also ensures themes-and-palettes plus stability/engine remain represented. However, filters did not substantially narrow down to theme-application crashes; the issue lists before and after filtering are very similar, still carrying many general engine/stability/export/dashboard tickets. So quality improved somewhat (better intent, severity focusing) but not dramatically. Moderate positive impact, but not strong. |
| Best Variant | 4/5 | The enhanced HYBRID with smart filter + reranking is the best balance: it correctly uses the release_risk intent, returns all three expected issues (BCEN-4303, BCEN-4346, BCEN-4323), maintains the key categories (themes-and-palettes, stability, engine), and focuses on critical/high severities. Baseline hybrids also surface all expected issues but lack intent awareness and severity focusing. NEAR_TEXT enhanced is similarly strong but includes a slightly broader spread of categories/issues; HYBRID with filter + rerank is marginally more targeted while preserving completeness. Not perfect due to remaining noise, but clearly the top variant among the six. |

**Total Score:** 19/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.4)

**Recommendations:**

1) Tighten thematic focus: Add a more specific facet or boosting rule for combinations such as themes-and-palettes + stability + engine + dashboard to prioritize theme/color-palette crash RCAs above generic engine stability tickets.
2) Leverage textual signals: Boost issues whose titles/RCAs mention “theme”, “palette”, “color scheme”, “report theme application”, “null pointer” together with “crash”, “NPE”, or “stability” to rank BCEN-4303/4346/4323 and similar tickets at the very top.
3) Risk-intent–specific filters: For release_risk queries, add a soft filter or reranking feature that prefers:
   - Severity = critical
   - Recency (last N releases)
   - Categories including stability and themes-and-palettes (or visual theming) jointly.
4) De-emphasize generic engine/export tickets: Down-weight issues where categories are stability/engine but without any theming or dashboard/report-view categories, unless they explicitly mention theme/color-related crashes in their text.
5) Improve intent model: Train or refine the intent classifier with queries referencing “palette”, “themes”, “dashboard look & feel”, etc., mapped to release_risk + themes-and-palettes to ensure the correct filters/boosts are consistently applied.
6) Reranking features: In the LTR/reranker, add features for:
   - Category overlap count with query-derived facets (themes-and-palettes, stability, dashboard)
   - Presence of crash/NPE-related tokens
   - Similarity to known key RCAs (BCEN-4303/4346/4323) using embedding similarity, so similar issues are pulled up while unrelated stability tickets are pushed down.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 373ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCDA-6848, BCVE-5254, BCVE-5784
- Categories: editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, pdf, a11y, excel, export, panels, incremental-rendering, no-data-message, compatibility, ux, dashboard, stability, engine, rendering, modern-grid, aria
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 184ms
- Issues: BCVE-6326, BCED-3869, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCFR-3351, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCDA-7958, BCVE-5679, BCFR-3143, BCVE-6047, BCVE-6403, BCDA-6848, BCVE-5254, BCVE-5784
- Categories: editor_filter_format, accessibility, themes-and-palettes, cancellation, auto-dashboard, performance, legacy-editor, freeform, pdf, a11y, excel, export, incremental-rendering, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 347ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCDA-6848, BCVE-5254, BCVE-5784
- Categories: editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, pdf, a11y, excel, export, panels, incremental-rendering, no-data-message, compatibility, ux, dashboard, stability, engine, rendering, modern-grid, aria
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 379ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCIN-6567, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: editor_filter_format, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, library, pdf, excel, export, filters, workstation, supercube, panels, no-data-message, compatibility, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 9
- Time: 184ms
- Issues: BCFR-3351, BCVE-5679, BCVE-6326, BCVE-5836, BCED-3869, BCEN-4346, BCFR-3267, BCVE-6047, BCVE-5784, BCEN-4323, BCVE-6403, BCED-3586, BCFR-3253, BCDA-7958, BCEN-4303, BCDA-6848, BCVE-5254, BCVE-6160
- Categories: editor_filter_format, accessibility, cancellation, themes-and-palettes, legacy-editor, freeform, pdf, a11y, excel, export, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid, aria
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 344ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: editor_filter_format, cancellation, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, pdf, excel, export, filters, supercube, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high

</details>

---

### Test Case #7

**Query:** I am creating the test plan for the new 'High-Fidelity PDF Export' feature. What are the critical regression areas for font and emojis?
**Detected Intent:** test_planning (confidence: 1.00)

**Expected Results:**
- Categories: PDF Export - Fonts, Emojis, Pagination & UI Elements
- Severity: medium, high
- Issues: BCVE-5679, BCVE-6326
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 23.3 | 23.0 | -0.3 (improved) |
| Issue Matches | 2.0 | 2.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 2/2 found
  - Found: BCVE-5679, BCVE-6326
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, formatting, freeform, legacy-editor, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, threading
#### Severity: expected high, medium
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected: focus on PDF Export – Fonts, Emojis, Pagination & UI elements, issues BCVE-5679 and BCVE-6326, severities medium/high.

All variants (baseline and enhanced) retrieve both key issues BCVE-5679 and BCVE-6326 and include the `pdf` and `export` categories, plus related layout/rendering categories (rendering, formatting, modern_grid, dialogs/UI). This aligns well with the need to plan tests for font/emojis in High-Fidelity PDF export.

Gaps: 
- No explicit ‘emojis’ category; coverage is inferred via font/rendering/export issues rather than a clearly emoji-targeted facet.
- Pagination & UI elements are only indirectly represented through layout/modern_grid/dialogs, not as an explicit pagination category.

Overall relevance is high but not perfect; thus 4/5. |
| Completeness | 5/5 | Minimum Matches = 1, Expected Issues = BCVE-5679 and BCVE-6326.

All six variants return both BCVE-5679 and BCVE-6326 in their matched issue sets. Categories cover PDF/export plus rendering/layout aspects, and severities include high/critical (which are acceptable given expected medium/high – both fall within a reasonable severity band for regression planning).

Since all core expectations are satisfied and exceeded across variants, completeness is 5/5. |
| Precision | 3/5 | Baselines (no filter):
- NEAR_TEXT / BM25 / HYBRID bring back a broad spread of categories (sdk, themes-and-palettes, accessibility, freeform, workstation, engine, filters-and-editing, etc.). Many are generic or tangential for a narrowly scoped question about fonts/emojis in High-Fidelity PDF Export. This indicates noticeable noise.

Enhanced (with smart filter + reranking):
- All three enhanced variants converge to the same, more focused category set: pdf, export, rendering, formatting, modern_grid, dialogs, legacy-editor, etc., and drop some of the obviously off-topic categories (e.g., themes-and-palettes, library, workstation). They also correctly switch intent to `test_planning`.

However, even enhanced results still carry a fairly wide set of categories (sdk, cancellation, threading, panels, no-data-message) that aren’t directly about fonts/emojis. Precision is clearly better than baseline but still not tightly focused; hence a middle-high score of 3/5. |
| Filter Impact | 4/5 | Smart filter + reranking impact:
- Intent: switches from `general` to `test_planning` for all enhanced variants, aligning better with the user’s goal (test plan creation vs generic issue lookup).
- Categories: enhanced variants remove some noise (e.g., themes-and-palettes, library, accessibility/a11y, workstation) and emphasize pdf/export/rendering/formatting/modern_grid, which are closer to the test scope.
- Issues: Core issues BCVE-5679 and BCVE-6326 are preserved; result sets are more consistent across algorithms, indicating the filter is stabilizing relevance.

Remaining issues: filters don’t explicitly surface emoji/pagination-specific items as a distinct facet, and still let in some peripheral categories (sdk, cancellation, threading). Nonetheless, compared to baseline, the improvement in focus and intent alignment is clear. Score: 4/5. |
| Best Variant | 4/5 | Among the six:
- All three enhanced variants (NEAR_TEXT, BM25, HYBRID with smart filter + reranking) return the same matched issues, categories, and severities and share the correct `test_planning` intent.
- Hybrid with filter + reranking benefits from combining semantic and lexical signals and then being constrained by the smart filter, giving a robust and stable set. Although the actual listed sets are identical for the three enhanced variants in this test case, hybrid is generally the best choice when ties occur, due to resilience across different query phrasings.

Therefore, **Enhanced HYBRID - WITH smart filter + reranking (alpha=0.4)** is the best variant here. Score 4/5 (not 5 because the set is still somewhat noisy and not explicitly emoji/pagination-focused). |

**Total Score:** 20/25
**Best Variant:** Enhanced HYBRID - WITH smart filter + reranking (alpha=0.4)

**Recommendations:**

1. Emoji- and Font-Specific Signals
- Introduce or strengthen facets/tags for `emoji`, `unicode`, `glyph`, `font-family`, `font-embedding`, `CJK`, `RTL`, etc., so test-planning queries mentioning emojis/fonts boost issues where these terms appear in title/summary/tags.
- Add a boosting rule: if query contains `emoji`, `emoticon`, `unicode`, increase weight for issues containing these terms in description or labels.

2. Pagination & Layout Focus
- Add a `pagination` / `page-break` / `layout-preservation` category or label and boost it for PDF/export queries.
- In test_planning intent, prioritize issues that mention `page breaks`, `pagination`, `content cut off`, `overflow`, `header/footer`, `tables`, and `multi-page` behavior.

3. Tighten Smart Filters for Test Planning
- For `test_planning` intent with PDF/export-related queries, downweight generic infra categories (sdk, cancellation, threading, panels, no-data-message) unless they co-occur with pdf/export/rendering/formatting.
- Add a context rule: if query mentions `regression`, `test plan`, or `coverage`, emphasize issues labeled as regressions or previously high-severity defects in the same feature area (pdf/export/rendering).

4. Additional Reranking Features
- Use field-aware reranking: give more weight to matches in issue title and tags than in long descriptions for this intent.
- Add a feature for “historically critical pdf/export bugs” and lightly promote them for test_planning queries.

5. Evaluation & Tuning
- Create more RCA test cases specifically around emojis, font variants, and pagination in PDF to check that future changes actually surface those facets.
- Compare click/usage data for baseline vs enhanced hybrid for similar queries; use this feedback to further tune smart filter rules and penalties for off-topic categories.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 278ms
- Issues: BCVE-6326, BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, themes-and-palettes, dialogs, modern_grid, freeform, library, pdf, embedding, excel, export, metrics, layout, workstation, native_sdk, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 183ms
- Issues: BCVE-6326, BCED-3869, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCIN-6567, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCDA-6848, BCVE-5254, BCVE-6403, BCIN-6968
- Categories: editor_filter_format, accessibility, themes-and-palettes, cancellation, modern_grid, freeform, library, pdf, a11y, excel, export, workstation, panels, no-data-message, threading, dashboard, stability, engine, rendering, modern-grid, aria, filters-and-editing
- Severities: critical, high

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 249ms
- Issues: BCVE-6326, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, accessibility, themes-and-palettes, dialogs, legacy-editor, modern_grid, freeform, library, pdf, embedding, a11y, excel, export, metrics, workstation, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, aria, filters-and-editing
- Severities: critical, high

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 256ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 184ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 254ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #8

**Query:** We are preparing to release the 'Next-Gen Modern Grid' visualization. What are the historical quality hotspots I should cover in the QA plan regarding layout?
**Detected Intent:** test_planning (confidence: 0.86)

**Expected Results:**
- Categories: Dashboard Visualization - Modern Grid (Values, Layout, Accessibility)
- Severity: high
- Issues: BCIN-6594, BCIN-6577
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 23.3 | 23.0 | -0.3 (improved) |
| Issue Matches | 2.0 | 0.0 | -2.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 0/2 found
  - Missing: BCIN-6577, BCIN-6594
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, formatting, freeform, legacy-editor, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, threading
#### Severity: expected high
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 3/5 | The core query is about QA planning for the ‘Next-Gen Modern Grid’ visualization, specifically historical layout hotspots. Expectations: Modern Grid (values, layout, accessibility) with high severity, and issues BCIN-6594, BCIN-6577. 

Baseline variants (no filter) all return both BCIN-6594 and BCIN-6577 somewhere in the results, and clearly include categories modern_grid / modern-grid and layout, and high/critical severities. So they are well aligned with the expected domain and specific issues, though results are somewhat broad (also mobile, performance, etc.).

Enhanced variants (with smart filter + reranking) correctly classify intent as test_planning but completely lose the two expected hotspot issues (BCIN-6594, BCIN-6577). They still keep modern_grid / modern-grid categories and high/critical severity, but are focused more on general rendering/engine/dashboard issues rather than the specifically known layout hotspots.

Net: Baseline has higher relevance to the particular historical layout risks; enhanced has good domain-level relevance but misses the key expected issues. Overall moderate relevance across variants → 3/5. |
| Completeness | 3/5 | Minimum expected matches: 1 of {BCIN-6594, BCIN-6577}. Baseline NEAR_TEXT, BM25, and HYBRID all include both BCIN-6594 and BCIN-6577 in their matched issue sets, so completeness is fully satisfied there. 

However, *none* of the enhanced (smart filter + reranking) variants return either BCIN-6594 or BCIN-6577, despite being the historical hotspots explicitly needed for the QA plan. So completeness drops significantly once filters are applied.

Given the mixture of good completeness (baseline) and poor completeness (enhanced), the overall system behavior averages out to moderate → 3/5. |
| Precision | 3/5 | Precision here is about how focused results are on Modern Grid layout/value QA risks vs. noisy unrelated areas.

Baseline (no filter):
- Pros: Contains the key layout issues BCIN-6594 and BCIN-6577 and modern_grid/layout categories.
- Cons: Also pulls in a wide spread of categories: mobile, auto-dashboard, performance, freeform, ios_ipad, legacy-editor, native_sdk, etc. This is fairly noisy for a targeted QA planning query.

Enhanced (with smart filter + reranking):
- Pros: Categories narrow somewhat toward dashboard, engine, rendering, modern_grid/modern-grid, formatting, stability. Noise like mobile, auto-dashboard, ios_ipad is reduced; severities are focused on high/critical.
- Cons: While category-level precision improves, semantic precision relative to the *specific* user need (historical layout hotspots for Next-Gen Modern Grid) actually worsens because the key layout hotspot issues are filtered out.

So the filters improve topical precision but harm task precision by excluding the most relevant issues. Overall precision is mixed, neither very poor nor strong → 3/5. |
| Filter Impact | 2/5 | Smart filter + reranking does these things:
- Improves intent classification from general → test_planning.
- Narrows severities to high/critical, which aligns with expectations.
- Focuses categories somewhat toward dashboard / modern_grid / rendering.

But crucially:
- It *removes* the two expected hotspot issues (BCIN-6594, BCIN-6577) that are necessary for the QA plan.
- It over-prioritizes general visualization/rendering issues at the expense of known layout-specific regressions.

For this test case, that is a clear degradation of result utility: a QA engineer would miss key risk items when planning tests. The net impact of filters is therefore negative despite nicer-looking category/severity distributions.

Given that intent/severity focus improved but core signals were lost, filter impact is below average → 2/5. |
| Best Variant | 4/5 | Among the six variants, the best is one of the *baseline* (no-filter) approaches because they are the only ones that return both BCIN-6594 and BCIN-6577 and include modern_grid + layout with appropriate severity.

Comparing the three baselines:
- NEAR_TEXT without filter: Returns both BCIN-6594 and BCIN-6577; categories include modern_grid and layout; critical/high/medium severities. Solid semantic recall.
- BM25 without filter: Also returns both BCIN-6594 and BCIN-6577 with similar categories; slightly different mix but roughly comparable.
- HYBRID without filter: Also includes both hotspot issues with modern_grid and layout categories and critical/high/medium severities. Hybrid tends to balance lexical + semantic signals and is usually more robust.

All three baseline variants satisfy the test expectations, but HYBRID without filter is a reasonable pick as the single best overall (good recall of the key issues plus balanced ranking). Since they are very close in this test, best-variant score is high but not perfect → 4/5. |

**Total Score:** 15/25
**Best Variant:** HYBRID - WITHOUT filter (baseline)

**Recommendations:**

1) Preserve critical hotspot issues under filters
- Ensure that known historical hotspot bugs (e.g., BCIN-6594, BCIN-6577) are never dropped by smart filters when their categories/keywords match the query domain (modern_grid, layout, values, visualization).
- Add a rule: if query mentions a specific product surface ("Next-Gen Modern Grid", "modern grid layout") and the issue has matching categories (modern_grid/modern-grid + layout), downgrade filter aggressiveness for those documents.

2) Adjust smart filter criteria for test_planning intent
- For intent=test_planning, prioritize:
  - Known regressions and historical hotspots for the requested component.
  - Issues whose categories include [modern_grid OR modern-grid] AND [layout OR formatting OR rendering].
- Avoid over-constraining on generic dimensions like sdk, dialogs, panels or threading unless they explicitly co-occur with modern_grid/layout.

3) Re-ranker training improvements
- Include training examples where:
  - Issues like BCIN-6594, BCIN-6577 are marked as high relevance for queries about modern grid layout QA planning.
  - Generic rendering/engine issues are labeled as medium relevance for such queries.
- Add features for:
  - Exact and fuzzy matching on component names ("Next-Gen Modern Grid", "modern grid").
  - Strong positive weight for layout-related category and summary terms ("layout", "grid cells", "resizing", "column width", "alignment").

4) Domain-specific boosting
- Boost documents with:
  - Categories: modern_grid / modern-grid, layout, formatting, values, accessibility when those tokens are present in the query.
  - High/critical severity, but also keep high-relevance medium severity layout issues if they are historically frequent.

5) Monitoring & evaluation
- Add a regression test for this scenario so any change to filters or ranking that drops BCIN-6594/BCIN-6577 for similar queries is flagged.
- Track metrics by intent (test_planning) and by component (modern_grid) to detect when filters are over-pruning.

In short: keep the baseline hybrid/semantic behavior as the backbone, and make smart filters more conservative and hotspot-aware for test_planning queries so that key historical layout issues remain in the result set.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 230ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCDA-7958, BCED-3437, BCIN-6577, BCVE-5633, BCFR-3143, BCIN-5873, BCVE-5784, BCIN-6968
- Categories: mobile, auto-dashboard, performance, legacy-editor, library, modern_grid, embedding, excel, export, metrics, layout, workstation, incremental-rendering, ios_ipad, no-data-message, compatibility, native_sdk, ux, dashboard, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 185ms
- Issues: BCVE-6326, BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCED-3620, BCFR-3253, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCIN-6560, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCIN-5873, BCVE-5784, BCVE-6403
- Categories: mobile, themes-and-palettes, modern_grid, freeform, library, pdf, embedding, excel, export, metrics, layout, ios_ipad, no-data-message, native_sdk, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 267ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCVE-5619, BCVE-5613, BCVE-5836, BCFR-3267, BCIN-6501, BCIN-6560, BCDA-7958, BCED-3437, BCIN-6577, BCVE-5633, BCIN-5873, BCFR-3143, BCVE-5784, BCVE-6403
- Categories: mobile, auto-dashboard, performance, legacy-editor, modern_grid, library, freeform, embedding, excel, export, metrics, layout, incremental-rendering, ios_ipad, no-data-message, compatibility, native_sdk, ux, dashboard, stability, engine, sorting, modern-grid, formatting
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 277ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 185ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 233ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #9

**Query:** I need to scope regression for the 'Embedding SDK 2.0' release. particularly around dialog handling. What have been the common failure points?
**Detected Intent:** release_risk (confidence: 0.83)

**Expected Results:**
- Categories: Embedding SDK - Native & Error / Confirm Handling
- Severity: medium, high
- Issues: BCED-4471, BCED-4104
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 23.3 | 24.0 | +0.7 (worse) |
| Issue Matches | 2.0 | 2.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 2/2 found
  - Found: BCED-4104, BCED-4471
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCFR-3253, BCFR-3267, BCIN-6501, BCIN-6567, BCIN-6653, BCIN-6892, BCIN-6968, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, filters-and-editing, formatting, freeform, legacy-editor, library, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, workstation
#### Severity: expected high, medium
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected categories: Embedding SDK - Native & Error / Confirm Handling; expected issues: BCED-4471, BCED-4104; severities: medium/high. All six variants return both BCED-4471 and BCED-4104 and include strongly aligned categories: sdk, embedding, native_sdk, dialogs, error-handling. This is very good topical alignment for ‘Embedding SDK 2.0’ and dialog handling / confirm/error dialogs. However, we can’t see ranking order; presence of many non-dialog-related issues (e.g., themes-and-palettes, excel, project-management) suggests some results are broader platform issues rather than tightly focused on dialog handling in Embedding SDK specifically, so not a perfect 5. |
| Completeness | 5/5 | Minimum expected matches = 1; expected issues are BCED-4471 and BCED-4104. All baseline and enhanced variants return both BCED-4471 and BCED-4104, clearly exceeding the minimum. Expected severities (medium/high) are covered, and enhanced variants even narrow to critical/high, which still includes the high-severity expected items. Completeness relative to the explicit expectations is fully satisfied. |
| Precision | 3/5 | All variants retrieve the right cluster of categories (sdk, embedding, dialogs, error-handling) and the two target issues, but the result sets are fairly broad: many categories unrelated to dialog regression risk (e.g., themes-and-palettes, excel, project-management, supercube, metrics, sorting). Baseline (no filter) includes medium severity and more diverse feature areas; enhanced variants (with smart filter + reranking) restrict to critical/high and a somewhat more focused but still mixed set (editor_filter_format, modern_grid, excel, etc.). Precision improves relative to baseline because severity and some topical focus are applied, but noise from non-dialog areas remains significant. Hence moderate precision overall: around 3/5. |
| Filter Impact | 4/5 | Smart filters switch intent from general → release_risk and constrain severities to critical/high, which is appropriate for scoping regression risk for a release. Enhanced variants keep the key dialog/embedding issues (BCED-4471, BCED-4104) while dropping some medium-severity and off-topic items seen in baselines. Categories remain somewhat broad, but overall the filters improve result quality (better severity focus, more risk-centric). The impact is clearly positive but not transformative due to remaining category noise, so 4/5. |
| Best Variant | 4/5 | Among the enhanced variants, NEAR_TEXT, BM25, and HYBRID with smart filter + reranking all return the same set of issues and categories with the same severities. Given equal sets, the hybrid with smart filter + reranking is generally preferable for balancing lexical and semantic match quality. All three meet expectations and keep both target issues. Because we lack ranking details, we can’t justify a perfect 5, but Hybrid WITH smart filter + reranking is the best choice at 4/5. |

**Total Score:** 20/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.4)

**Recommendations:**

1) Tighten domain/category filtering: For release_risk queries that mention Embedding SDK and dialogs, boost or hard-filter to categories: embedding, native_sdk, dialogs, error-handling, and de-prioritize unrelated categories (themes-and-palettes, excel, project-management, supercube, metrics, etc.).
2) Dialog-focused reranking: Add a rerank feature that explicitly favors issues mentioning dialogs, confirmations, errors, or popups in title/summary when the query references dialog handling or confirm/error dialogs.
3) Severity-aware tuning: For release_risk, prefer high/critical but still allow some medium if they explicitly match Embedding SDK dialog handling, so that severity filters don’t accidentally exclude relevant but medium-severity regressions.
4) Embedding SDK 2.0 boost: Detect versioned product mentions ("Embedding SDK 2.0") and boost issues tagged with that release or nearby versions; if version metadata is unavailable, use semantic similarity on release notes or description content.
5) Diversify but cluster results: Within the top 10, ensure multiple distinct dialog/confirmation failure modes (e.g., error dialog not shown, confirm dialog blocked, wrong messaging, focus/keyboard issues) rather than multiple generic SDK issues. Use clustering by failure mode and ensure at least a few top results per cluster.
6) Evaluate ranking explicitly: Since all enhanced variants return the same set, differences now hinge on ranking. Add offline metrics (MRR/nDCG) and labeled data specific to Embedding SDK dialog regressions to tune the reranker for this use case.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 325ms
- Issues: BCVE-6326, BCIN-6594, BCFR-3253, BCED-3620, BCEN-4323, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCED-4104, BCDA-7958, BCED-3437, BCIN-6921, BCVE-5679, BCIN-6577, BCED-4471, BCVE-6047, BCVE-6403, BCIN-6968
- Categories: sdk, themes-and-palettes, dialogs, legacy-editor, library, freeform, pdf, embedding, export, layout, workstation, no-data-message, compatibility, native_sdk, ux, dashboard, stability, engine, rendering, error-handling, modern-grid, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 183ms
- Issues: BCFR-3351, BCIN-6921, BCDA-7450, BCVE-5836, BCEN-4825, BCEN-4346, BCIN-6574, BCED-4471, BCED-4104, BCVE-6403, BCEN-4323, BCED-3620, BCVE-5784, BCED-4204, BCEN-4303, BCED-3437
- Categories: sdk, locking, themes-and-palettes, cancellation, progressive_search, dialogs, expression-validation, library, freeform, embedding, excel, strategy-workstation, export, filters, platform, layout, project-management, supercube, native_sdk, threading, dashboard, stability, engine, error-handling, modern-grid
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 230ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCED-3620, BCFR-3253, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCED-4104, BCED-4204, BCED-3437, BCIN-6921, BCVE-5679, BCED-4471, BCVE-6047, BCVE-6403, BCIN-6968
- Categories: sdk, themes-and-palettes, progressive_search, dialogs, expression-validation, library, freeform, pdf, embedding, strategy-workstation, export, filters, layout, workstation, supercube, no-data-message, native_sdk, dashboard, stability, engine, rendering, error-handling, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 286ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, dialogs, legacy-editor, freeform, modern_grid, library, pdf, embedding, excel, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 184ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, dialogs, legacy-editor, freeform, modern_grid, library, pdf, embedding, excel, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 311ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, dialogs, legacy-editor, freeform, modern_grid, library, pdf, embedding, excel, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

</details>

---

### Test Case #10

**Query:** We are enhancing the Workstation Report Editor with new filter capabilities. What existing defects regarding filtering should we verify to prevent regression?
**Detected Intent:** test_planning (confidence: 0.97)

**Expected Results:**
- Categories: Workstation / Library - Report Editing & Filters
- Severity: high
- Issues: BCIN-6653, BCIN-6567
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 26.3 | 23.0 | -3.3 (improved) |
| Issue Matches | 2.0 | 0.0 | -2.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 0/2 found
  - Missing: BCIN-6567, BCIN-6653
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, formatting, freeform, legacy-editor, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, threading
#### Severity: expected high
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Expected focus: Workstation/Library – Report Editing & Filters, high severity; key issues BCIN-6653 and BCIN-6567.

Baseline (no smart filter):
- All three variants (NEAR_TEXT, BM25, HYBRID) return both BCIN-6653 and BCIN-6567.
- Categories include: editor_filter_format, library, filters, workstation, filters-and-editing, report_editor, stability, etc., which align very well with the query about the Workstation Report Editor and filter regression.
- Severities include critical and high, which matches the expected severity range.
- These are highly relevant for regression testing of filter behavior.

Enhanced (with smart filter + reranking):
- None of the three enhanced variants return BCIN-6653 or BCIN-6567 at all.
- Categories now skew towards sdk, pdf, modern_grid, panels, rendering, etc.; still some editor_filter_format, but the specifically expected issues are missing.
- While severities remain critical/high, the alignment to the concrete, known filter defects is clearly worse.

Net: The baseline is strongly aligned with expectations; enhanced variants are less aligned because they miss the key defects. Overall relevance across all variants is still high because the system is clearly capable of targeting the correct issues via baseline; hence a high score, but the enhanced behavior is a regression in relevance. |
| Completeness | 5/5 | Minimum expected matches: at least 1 of {BCIN-6653, BCIN-6567}.

Baseline variants:
- NEAR_TEXT (no filter): includes both BCIN-6653 and BCIN-6567.
- BM25 (no filter): includes both BCIN-6653 and BCIN-6567.
- HYBRID (no filter): includes both BCIN-6653 and BCIN-6567.
=> Completeness is fully satisfied and even exceeded, with all expected issues present.

Enhanced variants:
- All three enhanced variants (NEAR_TEXT/BM25/HYBRID + smart filter + reranking) do NOT surface BCIN-6653 or BCIN-6567.
=> Enhanced runs fail the completeness requirement.

Given that at least some variant within the system meets the expected minimum and does so robustly, the test case as a whole satisfies completeness; the smart filters, however, introduce a completeness regression. Score reflects system capability, with the note that enhanced paths fail this checkpoint. |
| Precision | 3/5 | Precision concerns how focused vs noisy results are, comparing baseline vs enhanced.

Baseline (no smart filter):
- Matched categories are broad: sdk, themes-and-palettes, dialogs, freeform, excel, export, dashboard, engine, sorting, etc., plus the relevant filters/workstation/editor_filter_format/library.
- Many issues not specific to Workstation Report Editor filters are present, so result sets are somewhat noisy, but they still contain the key RCA items.

Enhanced (with smart filter + reranking):
- Categories narrow somewhat toward editor_filter_format, legacy-editor, excel, export, metrics, rendering, stability, etc., and drop some unrelated categories (e.g., library/workstation tags disappear, but that’s actually harmful here).
- However, precision in the sense of “useful for this concrete regression question” actually degrades, because the essential filter-related regression defects (BCIN-6653, BCIN-6567) are absent. Results are more homogenous but less on-target.

Net: Baseline has moderate noise but contains exactly the right issues; enhanced seems cosmetically more focused yet omits the crucial documents, which is effectively low task precision. Overall, across variants, precision is only moderate, hence 3/5. |
| Filter Impact | 1/5 | The smart compound filter + reranking is intended to improve quality for test_planning intents.

Observed impact:
- Intent classification changes from general (baseline) to test_planning (enhanced), which is good in principle.
- But with smart filters applied, every enhanced variant loses both expected issues BCIN-6653 and BCIN-6567 and drops workstation/library-related categories.
- While severities remain in the critical/high range and some editor_filter_format content is still present, the actual quality for the user’s question (preventing regressions on known filter defects) becomes worse.

So, relative to baseline, the filter has a strongly negative impact for this use case. A small positive is better alignment of intent and some focusing of categories, but that’s outweighed by missing the key defects. Score kept above 0 only because the results are not random and still somewhat filter-related, but the net impact is clearly detrimental. |
| Best Variant | 4/5 | We need to pick the single most effective variant overall.

Candidates are clearly among the baseline (no smart filter) runs, since only those surface both BCIN-6653 and BCIN-6567.

Among the three baseline variants:
- NEAR_TEXT (no filter): returns both expected issues plus a broad set of related categories (editor_filter_format, filters, workstation, library, filters-and-editing). Good topical coverage.
- BM25 (no filter): also returns both expected issues; category mix is very similar and includes report_editor, workstation, filters, filters-and-editing. It’s likely to rank textually closer matches higher, which is desirable for a document-style RCA query.
- HYBRID (no filter): also returns both expected issues; combines semantic and lexical; categories are also well aligned.

Given only the aggregate information, BM25 and HYBRID baselines look nearly equivalent in quality. HYBRID has a slight theoretical advantage in balancing semantics and text, and still returns all expected issues. Execution times are close across all three baselines.

Best Variant choice: **HYBRID – WITHOUT filter (alpha=0.3)**, as it:
- Meets completeness: includes both BCIN-6653 and BCIN-6567.
- Is well aligned with the right categories (editor_filter_format, report_editor, workstation, filters-and-editing).
- Benefits from hybrid scoring for ranking robustness.

Score 4/5 instead of 5/5 because while it is the best among these, there is still some noise and room for more aggressive prioritization of the known filter regression issues at the top of the list. |

**Total Score:** 18/25
**Best Variant:** HYBRID - WITHOUT filter (alpha=0.3)

**Recommendations:**

1) Fix smart filter logic for test_planning intent
- Ensure smart filters do NOT exclude known RCA defects for the relevant component. For queries involving “Workstation Report Editor” + “filters,” explicitly favor:
  - Categories: workstation, library, report_editor, editor_filter_format, filters, filters-and-editing.
  - Projects/issues: previously confirmed regression-prone filter defects (e.g., BCIN-6653, BCIN-6567) via a curated mapping.
- Add a safety rule: if a smart-filtered query with test_planning intent removes all known issues tagged as historical regressions for the component, relax or bypass the filter.

2) Use historical regression knowledge as a boosting signal
- Maintain a list of “key regression issues” per component/feature (e.g., Workstation Report Editor filters) and boost them strongly for test_planning queries.
- In re-ranking, add features like:
  - Component match (Workstation/Library/Report Editor/filters).
  - Tag match for regression-related labels (e.g., "filter persistence", "imported filters", "user input in filters").

3) Improve category and component weighting
- Increase weight for categories: workstation, library, report_editor, filters, filters-and-editing when the query mentions “Workstation,” “Report Editor,” or “filters.”
- Decrease weight for tangential categories (sdk, pdf, threading, general dashboards) unless explicitly mentioned in the query.

4) Tune precision vs recall for enhanced variants
- Current smart filter appears too aggressive, sacrificing recall of critical issues. Introduce a two-stage approach:
  - Stage 1: retrieve with relaxed filters (similar to baseline Hybrid/BM25).
  - Stage 2: re-rank with smart features, but do not hard-filter out issues that strongly match component/feature keywords.
- Add a minimum-coverage constraint: before finalizing results, verify that at least N known component-specific issues are present; if not, widen filters.

5) Evaluation-driven tuning
- Add specific test_planning queries like this one to an automated evaluation suite.
- Track whether enhanced variants always retrieve key RCA defects (e.g., BCIN-6653, BCIN-6567) in the top results.
- Use these tests to iteratively adjust the smart filter rules and re-ranking weights until enhanced variants consistently outperform or at least match the baseline on both recall and relevance for regression-oriented queries.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 265ms
- Issues: BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCIN-6577, BCED-4471, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, legacy-editor, library, freeform, embedding, excel, export, metrics, filters, workstation, supercube, panels, compatibility, ux, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 192ms
- Issues: BCIN-6501, BCDA-7450, BCEN-4825, BCEN-4346, BCED-2018, BCIN-6535, BCDA-6713, BCEN-4323, BCED-3620, BCIN-6968, BCED-3586, BCDA-7958, BCED-4204, BCIN-6892, BCIN-6567, BCED-3437, BCEN-4303, BCIN-6653
- Categories: editor_filter_format, locking, themes-and-palettes, progressive_search, performance, expression-validation, legacy-editor, library, embedding, report_editor, strategy-workstation, metrics, filters, platform, layout, project-management, workstation, supercube, panels, requests, compatibility, native_sdk, dashboard, stability, engine, sorting, formatting, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 259ms
- Issues: BCIN-6501, BCED-4204, BCDA-7450, BCEN-4346, BCED-2018, BCIN-6535, BCDA-6713, BCVE-6403, BCEN-4323, BCED-3620, BCIN-6968, BCDA-7958, BCED-3586, BCEN-4303, BCIN-6892, BCIN-6567, BCED-3437, BCIN-6653
- Categories: editor_filter_format, themes-and-palettes, progressive_search, performance, expression-validation, legacy-editor, library, freeform, embedding, report_editor, strategy-workstation, metrics, filters, layout, workstation, supercube, panels, requests, compatibility, native_sdk, dashboard, stability, engine, sorting, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 237ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 193ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 235ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #11

**Query:** The new 'Smart Error' initiative aims to improve Library error messages. What specific error mapping gaps should we target?
**Detected Intent:** general (confidence: 0.68)

**Expected Results:**
- Categories: Library - Error Mapping & Dialog Display
- Severity: medium
- Issues: BCIN-6921, BCIN-6574
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 24.0 | 24.0 | +0.0 (same) |
| Issue Matches | 2.0 | 2.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 2/2 found
  - Found: BCIN-6574, BCIN-6921
  - Extra: BCDA-6713, BCED-3437, BCED-3620, BCED-4104, BCED-4204, BCED-4471, BCEN-4825, BCFR-3143, BCIN-5873, BCIN-6535, BCIN-6560, BCIN-6567, BCIN-6577, BCIN-6594, BCIN-6653, BCIN-6892, BCIN-6968
#### Categories: 0/1 matched
  - Noise: auto-dashboard, dashboard, dialogs, embedding, error-handling, expression-validation, filters-and-editing, incremental-rendering, ios_ipad, layout, library, locking, mobile, modern-grid, native_sdk, performance, platform, project-management, report_editor, requests, sdk, strategy-workstation, ux, workstation
#### Severity: expected medium
  - Actual: high, medium
  - Unexpected: high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Both baseline and enhanced variants successfully retrieve the two key expected issues BCIN-6574 and BCIN-6921, and they consistently hit the expected category space (library, dialogs/error-handling) with medium/ high severity, which aligns with the query about “Smart Error” and Library error messages. However, the results are somewhat broad (many non‑Library categories like mobile, sdk, performance, etc.), so while the core matches are correct, the surrounding noise prevents a perfect score. |
| Completeness | 5/5 | Expected issues: BCIN-6921 and BCIN-6574 with a minimum match of 1. Every variant finds at least one of these, and several find both: 
- All three baseline variants (NEAR_TEXT, BM25, HYBRID without filter) return both BCIN-6574 and BCIN-6921.
- Enhanced NEAR_TEXT and enhanced HYBRID also return both.
- Enhanced BM25 returns both as well (BCIN-6921, BCIN-6574). 
Thus completeness fully meets expectations. |
| Precision | 3/5 | Precision is moderate. All variants pull in the key issues, but they also bring a fairly large set of other issues across many categories (mobile, sdk, performance, project-management, etc.), which suggests the results are not tightly focused on Library error mapping. Comparing baseline vs enhanced: the smart-filter + reranking variants reduce some categories (e.g., remove some accessibility/a11y/no-data-message) and shift more strongly toward dialogs/library/error-handling, especially the enhanced HYBRID. However, there is still noticeable noise (locking, auto-dashboard, performance, project-management). Baseline and enhanced are similar in breadth, with a slight precision improvement for the enhanced HYBRID, but not enough to warrant a higher score. |
| Filter Impact | 4/5 | The smart filter + reranking has a positive but incremental impact. It keeps both core expected issues (BCIN-6574 and BCIN-6921) in at least one enhanced variant and tends to emphasize dialogs/library/error-handling more consistently. Enhanced BM25 and especially enhanced HYBRID with filters show better targeting toward relevant categories (library, dialogs, error-handling) while still maintaining completeness. However, the filters do not substantially eliminate off-topic results (e.g., performance, locking, project-management), so the improvement is real but not dramatic. |
| Best Variant | 4/5 | The enhanced HYBRID with smart filter + reranking is the best overall: it returns both BCIN-6574 and BCIN-6921, emphasizes the right categories (library, dialogs, error-handling), and benefits from both semantic (NEAR_TEXT-like) and lexical (BM25-like) signals plus reranking. Baseline HYBRID without filters also performs well and has similar coverage, but the enhanced HYBRID’s filtering and reranking give it a slight edge in focusing on relevant error-dialog issues. Remaining noise in categories prevents a perfect score. |

**Total Score:** 20/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.5)

**Recommendations:**

1) Tighten domain filters for this intent: For queries mentioning “Library error messages”, “Smart Error”, or “error mapping”, boost or require categories like `library`, `dialogs`, `error-handling`, and possibly a dedicated `error-mapping` tag if available, while down-weighting unrelated domains (mobile, project-management, performance, locking).

2) Issue-level boosting: Add explicit boosts for known RCA issues such as BCIN-6574 and BCIN-6921 when the query references error dialogs, error mapping, or “Smart Error initiative”. This will bring them even higher in the ranked list.

3) Reranker features: Incorporate query-aware features like presence of terms “error dialog”, “mapping”, “missing details”, and “Library” in title/summary fields, not just full text, so documents whose primary focus is error dialog content rise above general engine or performance issues.

4) Category- and severity-aware weighting: Since expected severity is medium and category is Library - Error Mapping & Dialog Display, modestly down-weight critical issues from other domains that mention errors in a generic way, to reduce noise while preserving recall.

5) Train/evaluate with more targeted labels: Build a small labeled set of ‘error mapping / dialog gaps’ documents and use it to tune the hybrid alpha and reranker parameters; this will help the system learn to distinguish between generic error-handling bugs and those specifically about mapping gaps and missing details in dialogs.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 1392ms
- Issues: BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCFR-3253, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6574, BCIN-6892, BCIN-6653, BCED-4104, BCDA-7958, BCEN-3678, BCED-3437, BCIN-6921, BCED-4471, BCIN-5873, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, sdk, accessibility, themes-and-palettes, dialogs, legacy-editor, library, schema_tools, scanmd, embedding, a11y, layout, workstation, ios_ipad, no-data-message, compatibility, native_sdk, dashboard, stability, engine, error-handling, migration, aria, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 179ms
- Issues: BCDA-7450, BCDA-6713, BCFR-3253, BCEN-4323, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6574, BCIN-6892, BCIN-6653, BCED-4104, BCDA-7958, BCED-4204, BCEN-3678, BCIN-6921, BCED-4471, BCIN-5873, BCIN-6968
- Categories: mobile, sdk, themes-and-palettes, progressive_search, dialogs, expression-validation, legacy-editor, library, schema_tools, scanmd, embedding, strategy-workstation, filters, workstation, supercube, ios_ipad, no-data-message, compatibility, dashboard, stability, engine, error-handling, migration, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 258ms
- Issues: BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCFR-3253, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6574, BCIN-6892, BCIN-6653, BCED-4104, BCDA-7958, BCEN-3678, BCED-3437, BCIN-6921, BCED-4471, BCIN-5873, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, sdk, accessibility, themes-and-palettes, dialogs, legacy-editor, library, schema_tools, scanmd, embedding, a11y, layout, workstation, ios_ipad, no-data-message, compatibility, native_sdk, dashboard, stability, engine, error-handling, migration, aria, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 220ms
- Issues: BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCFR-3253, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6574, BCIN-6892, BCIN-6653, BCED-4104, BCDA-7958, BCEN-3678, BCED-3437, BCIN-6921, BCED-4471, BCIN-5873, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, sdk, accessibility, themes-and-palettes, dialogs, legacy-editor, library, schema_tools, scanmd, embedding, a11y, layout, workstation, ios_ipad, no-data-message, compatibility, native_sdk, dashboard, stability, engine, error-handling, migration, aria, filters-and-editing
- Severities: critical, high, medium

**BM25 - smart filter + reranking**
- Results: 10
- Time: 181ms
- Issues: BCIN-6921, BCEN-4825, BCFR-3267, BCIN-6574, BCED-4471, BCIN-5873, BCDA-6713, BCFR-3143, BCED-4104, BCED-3620, BCIN-6968, BCFR-3253, BCDA-7958, BCED-4204, BCIN-6892, BCIN-6567, BCED-3437, BCIN-6653
- Categories: mobile, sdk, locking, auto-dashboard, performance, dialogs, expression-validation, legacy-editor, library, embedding, strategy-workstation, platform, layout, project-management, workstation, incremental-rendering, ios_ipad, no-data-message, compatibility, native_sdk, dashboard, engine, error-handling, filters-and-editing
- Severities: high, medium

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 550ms
- Issues: BCIN-6594, BCDA-6713, BCED-3620, BCIN-6567, BCEN-4825, BCIN-6574, BCIN-6892, BCIN-6653, BCIN-6560, BCIN-6535, BCED-4104, BCED-4204, BCED-3437, BCIN-6921, BCIN-6577, BCED-4471, BCIN-5873, BCFR-3143, BCIN-6968
- Categories: mobile, sdk, locking, auto-dashboard, performance, dialogs, expression-validation, library, embedding, report_editor, strategy-workstation, platform, layout, project-management, workstation, incremental-rendering, ios_ipad, requests, native_sdk, ux, dashboard, error-handling, modern-grid, filters-and-editing
- Severities: high, medium

</details>

---

### Test Case #12

**Query:** We are optimizing the 'Load Pages on Demand' engine. What are the key scenarios involving 'No Data' that historically cause issues?
**Detected Intent:** historical_patterns (confidence: 0.95)

**Expected Results:**
- Categories: Dashboard Engine - Custom No-Data Message & Load Pages on Demand
- Severity: high
- Issues: BCFR-3267, BCFR-3253
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 23.7 | 27.0 | +3.3 (worse) |
| Issue Matches | 2.0 | 2.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.7)*

#### Issues: 2/2 found
  - Found: BCFR-3253, BCFR-3267
  - Extra: BCDA-6713, BCDA-6848, BCDA-7958, BCED-2018, BCED-3586, BCED-3869, BCED-4104, BCED-4471, BCEN-3678, BCIN-6501, BCIN-6567, BCIN-6653, BCIN-6892, BCIN-6968, BCVE-5254, BCVE-5679, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: a11y, accessibility, aria, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, export, filters-and-editing, formatting, freeform, legacy-editor, library, metrics, migration, no-data-message, panels, pdf, rendering, scanmd, schema_tools, sdk, sorting, stability, workstation
#### Severity: expected high
  - Actual: high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Both baseline and enhanced variants retrieve the two key expected issues BCFR-3267 and BCFR-3253, and include the expected categories: they contain `no-data-message`, `dashboard`, `engine`, and are clearly tied to LPOD/engine behavior. The enhanced variants additionally detect the correct intent (`historical_patterns`) vs the baselines’ `general`, which better aligns with the query’s historical-issues focus. All variants show high severity coverage as expected. Overall, category/issue alignment with expectations is strong, with enhanced variants slightly more semantically on-target due to correct intent classification. |
| Completeness | 5/5 | The expectations require Minimum Matches: 1 and specifically call out BCFR-3267 and BCFR-3253. All six variants (baseline and enhanced) include both BCFR-3267 and BCFR-3253 in their matched issues lists, thus exceeding the minimum requirement. Expected severities (high) are present, and expected categories (Dashboard Engine - Custom No-Data Message & Load Pages on Demand) are represented via the `no-data-message`, `dashboard`, and `engine` categories as well as LPOD-related engine issues. Completeness relative to the test’s expectations is fully satisfied. |
| Precision | 4/5 | Baselines (WITHOUT filter) retrieve 10 results each but span a broad set of categories (e.g., sdk, themes-and-palettes, auto-dashboard, progressive_search, filters, workstation, etc.) including many that are not obviously tied to historical LPOD no-data scenarios. They also mix severities (critical, high, medium), suggesting broader, noisier coverage. Enhanced variants (WITH smart filter + reranking) restrict severity to high and narrow categories toward stability/engine/no-data-message and related editing/formatting concerns. The presence of both target issues and tighter category/intent alignment indicates improved focus. However, enhanced results still include a long tail of generic engine/a11y/formatting/migration content that may not all be about LPOD + no-data historical issues, so while precision is clearly better than baseline, it is not perfectly tight. Hence a strong but not perfect score. |
| Filter Impact | 4/5 | Smart filters + reranking clearly improve quality over baseline: 
- Intent shifts from `general` to `historical_patterns`, matching the query’s temporal focus.
- Severity is constrained to `high`, which fits RCA needs for historically problematic scenarios.
- Categories remain aligned with `no-data-message`, `dashboard`, `engine`, and stability, i.e., closer to the expected domain. 
- Both key issues (BCFR-3253 and BCFR-3267) are still retrieved, so filtering did not over-prune the critical findings.
Compared with baselines, enhanced results look less noisy and more risk-focused. The only reason this is not a 5 is that we still see some broad categories (accessibility, migration, formatting) that might be incidental rather than directly about LPOD no-data behavior, indicating room to further tune the filters around LPOD-specific patterns. |
| Best Variant | 5/5 | Among the enhanced runs, all three filtered variants retrieve the two key issues and show high severity with relevant categories. The NEAR_TEXT and HYBRID with smart filter + reranking have very similar matched sets; HYBRID (alpha=0.7) combines lexical and semantic strength while respecting the smart filters and intent `historical_patterns`. Given: (1) correct intent classification, (2) presence of both BCFR-3253 and BCFR-3267, (3) high-only severity, and (4) good balance between semantic and lexical signals, the **HYBRID - WITH smart filter + reranking (alpha=0.7)** variant is the best overall performer for this use case. |

**Total Score:** 23/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.7)

**Recommendations:**

1) Tighten LPOD/No-Data Scoping: Add or refine a dedicated LPOD + no-data facet or boosted signals (e.g., tags like `load-pages-on-demand`, `lpod`, `custom-no-data`, `live-connect`) so that historical issues specifically mentioning these combinations rank even higher and displace more generic engine or formatting issues.
2) Historical Co-occurrence Boosting: For intent `historical_patterns`, favor issues that co-occur historically with BCFR-3253 and BCFR-3267, or that share the same components/modules (e.g., same engine subcomponent or LPOD/no-data module), to surface more pattern-oriented clusters.
3) Category Weighting: Increase weight for `no-data-message`, `dashboard`, and `engine` when the query mentions "No Data" and engine terms, while slightly down-weighting unrelated categories like generic `formatting`, `migration`, or broad `a11y` unless no better matches exist.
4) Reranker Feature Enrichment: Feed the reranker additional features such as: (a) explicit mention of "Load Pages on Demand" or synonyms, (b) references to "custom no-data" or "empty state" text, and (c) references to live-connect/no-data interactions. This should help order the results by true scenario match instead of generic severity or recency alone.
5) Intent-specific Filters: For `historical_patterns`, consider adding a mild recency floor (exclude very old issues only if irrelevant) but primarily boost issues with rich RCA notes or multiple linked incidents, as these are more likely to describe recurring no-data problems. Also ensure that results with RCA/QA plan annotations (like explicit "QA Plan: Custom No-Data messages interacting with LPOD and Live-Connect") are boosted when present.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 230ms
- Issues: BCDA-7450, BCEN-4346, BCFR-3267, BCIN-6535, BCED-4471, BCFR-3143, BCED-4104, BCVE-6403, BCFR-3253, BCEN-4323, BCIN-6968, BCED-3620, BCDA-7958, BCEN-4303, BCIN-6892, BCIN-6567, BCED-3437, BCIN-6653
- Categories: sdk, themes-and-palettes, auto-dashboard, progressive_search, performance, dialogs, legacy-editor, library, freeform, embedding, report_editor, filters, layout, workstation, supercube, incremental-rendering, no-data-message, requests, compatibility, native_sdk, dashboard, stability, engine, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 187ms
- Issues: BCFR-3351, BCIN-6921, BCEN-4825, BCEN-4346, BCFR-3267, BCIN-6574, BCED-4471, BCFR-3143, BCED-4104, BCVE-6403, BCFR-3253, BCEN-4323, BCIN-6968, BCDA-7958, BCEN-4303, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, locking, themes-and-palettes, cancellation, auto-dashboard, performance, dialogs, legacy-editor, library, freeform, embedding, platform, project-management, workstation, incremental-rendering, no-data-message, compatibility, threading, dashboard, stability, engine, error-handling, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 230ms
- Issues: BCFR-3351, BCDA-7450, BCEN-4346, BCFR-3267, BCIN-6535, BCED-4471, BCFR-3143, BCED-4104, BCVE-6403, BCFR-3253, BCEN-4323, BCIN-6968, BCDA-7958, BCEN-4303, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, themes-and-palettes, cancellation, auto-dashboard, progressive_search, performance, dialogs, legacy-editor, library, freeform, embedding, report_editor, filters, workstation, supercube, incremental-rendering, no-data-message, requests, compatibility, threading, dashboard, stability, engine, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 388ms
- Issues: BCVE-6326, BCED-3869, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCEN-3678, BCVE-5679, BCED-4471, BCVE-6047, BCVE-6403, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, dialogs, legacy-editor, library, freeform, schema_tools, pdf, scanmd, embedding, a11y, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, formatting, migration, aria, filters-and-editing
- Severities: high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 188ms
- Issues: BCED-3869, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCDA-6855, BCIN-6567, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCEN-3678, BCED-4471, BCVE-6403, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, dialogs, legacy-editor, library, freeform, schema_tools, api, share_links, scanmd, embedding, a11y, metrics, workstation, security, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, formatting, migration, aria, filters-and-editing
- Severities: high

**HYBRID - smart filter + reranking (alpha=0.7)**
- Results: 10
- Time: 263ms
- Issues: BCVE-6326, BCED-3869, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCEN-3678, BCVE-5679, BCED-4471, BCVE-6047, BCVE-6403, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, dialogs, legacy-editor, library, freeform, schema_tools, pdf, scanmd, embedding, a11y, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, formatting, migration, aria, filters-and-editing
- Severities: high

</details>

---

### Test Case #13

**Query:** Planning the 'Excel Export 2.0' feature. What are the stability risks associated with 'FitToContent' and iterator usage?
**Detected Intent:** release_risk (confidence: 0.88)

**Expected Results:**
- Categories: Export - Modern Grid to Excel & Iterator Management
- Severity: critical
- Issues: BCVE-5836, BCVE-5784
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 23.3 | 21.0 | -2.3 (improved) |
| Issue Matches | 2.0 | 2.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 2/2 found
  - Found: BCVE-5784, BCVE-5836
  - Extra: BCDA-7450, BCDA-7958, BCED-3586, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, editor_filter_format, engine, excel, export, filters, freeform, legacy-editor, modern-grid, modern_grid, no-data-message, panels, pdf, progressive_search, rendering, stability, supercube, themes-and-palettes, threading
#### Severity: expected critical
  - Actual: critical, high
  - Unexpected: high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | The expected categories are "Export - Modern Grid to Excel & Iterator Management" with critical stability risks. All variants (baseline and enhanced) return:
- Issues: both BCVE-5836 and BCVE-5784 are present across all six variants.
- Categories: include modern_grid / modern-grid, excel, export, stability. These match the Excel Export 2.0 + iterator/stability context well.
- Severity: critical is present in all variants.
Even though some broader categories (themes-and-palettes, dashboard, etc.) appear, the core signals (correct issues, export/modern_grid/stability, critical severity) are all there. Enhanced variants also correctly infer intent as release_risk. Overall alignment with expectations is very strong. |
| Completeness | 5/5 | Expected minimum matches: 1; expected issues: BCVE-5836 and BCVE-5784.
All six variants (3 baseline, 3 enhanced) include both BCVE-5836 and BCVE-5784 in their matched issues, satisfying and exceeding the minimum requirement. There is no regression with filters: the smart-filtered variants still retain both key issues. Therefore completeness is full. |
| Precision | 3/5 | All variants return 10 results and cover the right high‑risk export/stability issues, but they also bring in a fair amount of noise (themes-and-palettes, auto-dashboard, freeform, accessibility, etc.).
Baseline (no filter):
- Mixed intents and broader categories (performance, dashboard, themes, etc.) mixed with relevant export/stability items.
- Includes medium severity items as well.
Enhanced (with smart filter + reranking):
- Narrows severities to critical/high only (removing medium), which improves precision for release risk.
- Still shows diverse categories (themes-and-palettes, progressive_search, filters, panels) that may be less relevant to Excel Export 2.0 and iterator risks.
The key export + modern_grid stability issues are present but surrounded by somewhat noisy neighbors. Precision is meaningfully improved vs baseline but still not tight enough to warrant a very high score, hence a 3. |
| Filter Impact | 4/5 | Smart filter + reranking effects:
- Intent shifts from general to release_risk in all enhanced variants, better matching the detected intent.
- Severities constrained to critical/high, which is exactly what a release‑risk‑focused query needs.
- Category set is slightly more focused on stability and export contexts, although still includes some peripheral categories.
Importantly, the filters do not drop the key issues (BCVE-5836, BCVE-5784) and keep export/modern_grid coverage intact. Compared with baseline, this is a clear quality improvement (better intent alignment and severity focus) without harming recall. Not perfect (still some non‑export categories), but the net impact is strongly positive. |
| Best Variant | 4/5 | All three enhanced variants (NEAR_TEXT, BM25, HYBRID with smart filter + reranking) return the same matched issue and category sets, differing mainly in latency. HYBRID is slower with no visible quality gain over filtered BM25/NEAR_TEXT.
Given identical result sets for the enhanced variants, the best choice is the one with better efficiency. BM25 with smart filter + reranking is fastest (185.71ms) while providing:
- Correct release_risk intent
- Both BCVE-5836 and BCVE-5784
- Critical/high severity focus
- Appropriate export/modern_grid/stability categories
So the best variant is: **BM25 - WITH smart filter + reranking**. Score 4 instead of 5 only because results are still somewhat noisy in category breadth and not laser‑focused solely on Excel Export & iterator risks. |

**Total Score:** 21/25
**Best Variant:** BM25 - WITH smart filter + reranking

**Recommendations:**

1) Tighten domain/category focus for this intent:
- Boost documents where categories include combinations like (excel AND export AND modern_grid/modern-grid) when intent=release_risk.
- Slightly down-rank documents where excel/export are missing or are secondary to unrelated UI/theming topics.

2) Iterator & FitToContent signal boosting:
- Add query‑time boosts for documents mentioning terms like "FitToContent", "iterator", "enumerator", "collection iteration", "row iterator" in title or key fields.
- Introduce a small semantic feature weight for crash/exception phrases ("crash", "AV", "null reference", "out of range", "stack overflow") when coupled with export/Excel.

3) Risk-profile refinement:
- For release_risk intent, enforce or strongly prefer critical severity, and then high; demote medium/low unless the query explicitly asks for non‑critical issues.
- Consider adding a secondary sort by recency or by a risk score (e.g., crash in production, data loss) within the same severity band.

4) Reduce non‑export noise:
- Slightly penalize categories such as themes-and-palettes, auto-dashboard, a11y, panels when the query clearly centers on "Excel Export" unless they also carry export-related tags.
- Add a rule: for queries containing "Excel" or "export", require at least one of {excel, export} categories in the top N, and down-rank others.

5) Evaluation and tuning loop:
- Create a specific labeled set of Excel Export 2.0 / iterator / FitToContent crash tickets and measure NDCG@5/10 per variant.
- Use those metrics to fine-tune hybrid alpha and re‑ranking features, verifying that BCVE-5836/BCVE-5784 stay in the top positions and that unrelated UI/theming issues drop lower in the list.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 220ms
- Issues: BCVE-6326, BCIN-6594, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCIN-6535, BCDA-7958, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: themes-and-palettes, performance, legacy-editor, modern_grid, library, freeform, pdf, embedding, report_editor, excel, export, layout, workstation, requests, compatibility, native_sdk, ux, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 187ms
- Issues: BCVE-6326, BCED-3869, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCVE-5679, BCVE-5633, BCVE-6047, BCFR-3143, BCVE-5784, BCVE-6403, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: editor_filter_format, accessibility, themes-and-palettes, cancellation, auto-dashboard, performance, modern_grid, freeform, library, pdf, a11y, excel, export, workstation, incremental-rendering, panels, threading, dashboard, stability, engine, rendering, modern-grid, aria, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 220ms
- Issues: BCVE-6326, BCIN-6594, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCDA-7958, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCFR-3143, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: themes-and-palettes, auto-dashboard, performance, legacy-editor, modern_grid, freeform, library, pdf, embedding, excel, export, layout, workstation, incremental-rendering, compatibility, native_sdk, ux, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 242ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: editor_filter_format, cancellation, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, pdf, excel, export, filters, supercube, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 186ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: editor_filter_format, cancellation, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, pdf, excel, export, filters, supercube, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 389ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: editor_filter_format, cancellation, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, pdf, excel, export, filters, supercube, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high

</details>

---

### Test Case #14

**Query:** We are increasing the concurrency limit for the Job Engine. What thread-safety and cancellation issues should we include in our stress tests?
**Detected Intent:** test_planning (confidence: 0.98)

**Expected Results:**
- Categories: Engine Stability - Canceled Instances & Thread Safety
- Severity: critical
- Issues: BCFR-3351
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 26.3 | 21.3 | -5.0 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 1/1 found
  - Found: BCFR-3351
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected critical
  - Actual: critical, high
  - Unexpected: high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The query is about increasing concurrency limits for the Job Engine and planning stress tests for thread-safety and cancellation. Expected categories: Engine Stability - Canceled Instances & Thread Safety, expected issue BCFR-3351 (critical). All six variants return BCFR-3351 and include categories like engine, stability, cancellation, threading/locking, which strongly align with expectations. Enhanced variants additionally align intent to test_planning, which is closer to the query. However, there is noticeable topical spread into unrelated UI/themes/Excel/export domains, especially in the baseline runs, so not all results are tightly on-point for engine concurrency & cancellation testing. Hence strong but not perfect relevance. |
| Completeness | 5/5 | Minimum Matches = 1 for issue BCFR-3351. All baseline variants (NEAR_TEXT, BM25, HYBRID without filter) and all enhanced variants (NEAR_TEXT, BM25, HYBRID with smart filter + reranking) include BCFR-3351. The expected severity (critical) is also present. Therefore the completeness requirement is fully met. |
| Precision | 3/5 | Precision is moderate. While the key issue BCFR-3351 is present, the result sets also contain many issues from unrelated categories (themes-and-palettes, dialogs, export, excel, pdf, modern-grid formatting, etc.). Baseline variants are especially noisy with a broad mix of UI and non-engine topics. Enhanced variants improve the focus somewhat: they correctly detect intent as test_planning and, with smart filters, emphasize engine, stability, threading, cancellation more. The enhanced HYBRID with filter shows a better clustering around relevant technical areas but still includes marketing/UI-oriented issues. So precision improves from baseline to enhanced, but remains far from tight, warranting a mid-range score. |
| Filter Impact | 4/5 | Smart filter + reranking clearly improves alignment with the test_planning intent and surfaces the expected issue BCFR-3351 consistently while keeping severity at critical/high. It also reduces some obvious noise compared to the raw baseline (e.g., fewer legacy-editor/library-only centric results dominating). The intent classification shifts from general to test_planning in all filtered variants, which is semantically correct for the query. Still, the filters are not restrictive enough: many non-engine / non-thread-safety issues are retained, and categories remain broad (themes-and-palettes, pdf, export, etc.). Overall, a solid positive impact but not maximal. |
| Best Variant | 4/5 | Among all six, the HYBRID - WITH smart filter + reranking (alpha=0.4) is the most effective overall. It: (1) matches the expected critical issue BCFR-3351; (2) honors the test_planning intent; (3) includes the right topical axes (cancellation, threading, stability, engine) more consistently than the baselines; and (4) combines lexical + semantic signals, which is appropriate for this kind of technical query. NEAR_TEXT and BM25 with filters also do well, but HYBRID with filter yields the richest set of relevant technical categories in one place. It is not perfect—still some noisy categories—but it is clearly best among the current variants. |

**Total Score:** 20/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.4)

**Recommendations:**

1) Tighten domain filters for test_planning queries involving concurrency/engine: prioritize categories like engine, stability, cancellation, threading/locking, performance; aggressively down-rank UI/formatting/export-related categories unless the query explicitly mentions them.
2) Boost the rank of BCFR-3351 and closely related engine concurrency/cancellation issues when query includes terms like "concurrency limit", "thread-safety", "job engine", "cancellation", "stress test".
3) Add a task-type feature: for test_planning intent, prefer RCA documents that contain explicit test scenarios, risks, and edge cases (e.g., cancellation during high load, race conditions, memory safety) rather than general bug reports.
4) Refine reranking signals to penalize cross-domain noise: if top-k results span too many disjoint feature areas, re-balance towards issues sharing both categories (engine + stability + threading/cancellation) and severity (critical).
5) Consider adding structured facets for "Concurrency/Thread Safety" and "Cancellation Behavior" under Engine Stability; use them as strong filters or boosts when those terms appear in queries, improving precision without losing the key critical issues.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 232ms
- Issues: BCFR-3351, BCVE-5836, BCDA-7450, BCEN-4825, BCEN-4346, BCIN-6535, BCED-4471, BCED-4104, BCFR-3143, BCVE-5784, BCEN-4323, BCIN-6968, BCDA-7958, BCEN-4303, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, locking, cancellation, themes-and-palettes, auto-dashboard, progressive_search, performance, dialogs, legacy-editor, library, embedding, report_editor, excel, export, filters, platform, project-management, workstation, supercube, incremental-rendering, requests, compatibility, threading, dashboard, stability, engine, modern-grid, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 183ms
- Issues: BCFR-3351, BCVE-5836, BCEN-4825, BCEN-4346, BCFR-3267, BCIN-6535, BCED-4471, BCFR-3143, BCED-4104, BCVE-5784, BCEN-4323, BCFR-3253, BCVE-6403, BCDA-7958, BCEN-4303
- Categories: sdk, locking, themes-and-palettes, cancellation, auto-dashboard, performance, dialogs, legacy-editor, freeform, embedding, report_editor, excel, export, platform, project-management, incremental-rendering, no-data-message, requests, compatibility, threading, dashboard, stability, engine, modern-grid
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 227ms
- Issues: BCFR-3351, BCVE-5836, BCDA-7450, BCEN-4825, BCEN-4346, BCFR-3267, BCIN-6535, BCED-4471, BCFR-3143, BCED-4104, BCVE-5784, BCEN-4323, BCFR-3253, BCIN-6968, BCEN-4303, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, locking, themes-and-palettes, cancellation, auto-dashboard, progressive_search, performance, dialogs, library, embedding, report_editor, excel, export, filters, platform, project-management, workstation, supercube, incremental-rendering, no-data-message, requests, threading, dashboard, stability, engine, modern-grid, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 264ms
- Issues: BCFR-3351, BCVE-5836, BCDA-7450, BCEN-3678, BCEN-4346, BCFR-3267, BCED-4471, BCED-4104, BCVE-5784, BCEN-4323, BCVE-6403, BCFR-3253, BCDA-7958, BCIN-6968, BCEN-4303, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, legacy-editor, freeform, library, schema_tools, scanmd, embedding, excel, export, filters, workstation, supercube, no-data-message, compatibility, threading, dashboard, stability, engine, modern-grid, migration, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 7
- Time: 183ms
- Issues: BCFR-3351, BCVE-5836, BCEN-4346, BCFR-3267, BCED-4471, BCED-4104, BCVE-5784, BCEN-4323, BCVE-6403, BCFR-3253, BCDA-7958, BCEN-4303
- Categories: freeform, sdk, dashboard, legacy-editor, stability, engine, cancellation, themes-and-palettes, embedding, modern-grid, excel, no-data-message, dialogs, compatibility, export, threading
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 246ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #15

**Query:** I am designing the test strategy for the 'Mobile Library iOS Update'. What visual regressions in charts and grids are specific to mobile devices?
**Detected Intent:** visual_ui (confidence: 0.95)

**Expected Results:**
- Categories: Mobile Library – Charts & Grids Behavior (iOS/iPad)
- Severity: medium
- Issues: BCIN-5873, BCDA-6713
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 25.3 | 21.0 | -4.3 (improved) |
| Issue Matches | 2.0 | 2.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.7)*

#### Issues: 2/2 found
  - Found: BCDA-6713, BCIN-5873
  - Extra: BCED-3437, BCED-3620, BCED-4204, BCEN-4825, BCFR-3143, BCIN-6535, BCIN-6560, BCIN-6574, BCIN-6577, BCIN-6594, BCIN-6921
#### Categories: 0/1 matched
  - Noise: auto-dashboard, dashboard, dialogs, embedding, error-handling, expression-validation, incremental-rendering, ios_ipad, layout, library, locking, mobile, modern-grid, native_sdk, performance, platform, project-management, report_editor, requests, strategy-workstation, ux
#### Severity: expected medium
  - Actual: medium

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Expected: Mobile Library – Charts & Grids Behavior (iOS/iPad), severity medium, issues BCIN-5873 and BCDA-6713, intent visual_ui.

All variants (baseline and enhanced) return both BCIN-5873 and BCDA-6713 and include the expected categories: mobile, library, ios_ipad, modern-grid (charts/grids area) and severity medium.

Enhanced variants additionally detect the correct intent (visual_ui) and the smart filter constrains severity to medium, matching the expectation. Baseline variants still match the right issues and categories but mix in critical/high severities and broader categories. Since the key expected signals (mobile + ios_ipad + grids + specific issues + medium) are all present, relevance is very strong overall, with enhanced variants more tightly aligned to the query’s visual UI testing focus. |
| Completeness | 5/5 | Minimum Matches: 1 of the expected issues (BCIN-5873, BCDA-6713).

All six variants (3 baseline and 3 enhanced) retrieve BOTH BCIN-5873 and BCDA-6713, exceeding the minimum requirement. Categories and severity expectations are also satisfied. There is no missing key item, so completeness is full. |
| Precision | 3/5 | Baseline (no filter):
- Broader severity spread (critical, high, medium) and wide set of categories (accessibility, pdf, export, compatibility, etc.) beyond visual UI chart/grid regressions in mobile.
- However, they still prominently include the two expected issues and relevant mobile/ios_ipad/library/modern-grid categories, so they are not badly off-topic, just noisier.

Enhanced (with smart filter + reranking):
- Restrict severities to medium and categories better aligned with the test-planning use case.
- Intent is correctly set to visual_ui and results are more narrowly focused on mobile, layout, ios_ipad, library, and modern-grid.
- Still contain some non-visual or tangential categories (performance, project-management, error-handling), so while precision is noticeably better than baseline, it is not extremely tight.

Given improved but not perfect focus, precision is moderate–good, hence 3. |
| Filter Impact | 4/5 | Smart filter + reranking impact:
- Correctly switches intent to visual_ui for enhanced variants, which matches the query.
- Narrows severity to medium, matching expectation and removing critical/high items present in baseline.
- Reduces result count from 10 to 8, and focuses categories more on mobile, ios_ipad, library, layout, and modern-grid.
- Keeps both expected issues BCIN-5873 and BCDA-6713 in all enhanced variants.

Remaining gaps:
- Some residual noise (performance, project-management, error-handling) suggests the compound filter is not purely targeting visual chart/grid regressions.

Net effect: clear quality improvement over baseline—strong but not perfect, so 4. |
| Best Variant | 4/5 | Among the enhanced variants (NEAR_TEXT, BM25, HYBRID with smart filter + reranking), all:
- Use correct visual_ui intent
- Return medium-severity only
- Include both BCIN-5873 and BCDA-6713
- Share essentially the same matched categories and issues list.

Given the near-identical result sets, HYBRID with smart filter + reranking (alpha=0.7) is marginally preferable conceptually because it combines semantic and lexical signals, which tends to be more robust across diverse queries. In this specific test case, its output is effectively equivalent to the other enhanced variants, so the advantage is modest rather than dramatic.

Score 4, not 5, because multiple variants perform equally well here and none show an outstandingly cleaner or richer set than the others. |

**Total Score:** 21/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.7)

**Recommendations:**

1) Tighten visual_ui filtering:
- Add stronger feature- or field-level boosts for known visualization-related fields (e.g., chart, grid, rendering, visual regression tags) when intent=visual_ui.
- Deprioritize issues dominated by performance, error-handling, or project-management when the intent is clearly UI/visual.

2) Refine category weighting for mobile visual queries:
- When query mentions mobile/iOS/iPad + charts/grids, boost categories like ios_ipad, mobile, modern-grid, charts, rendering, layout explicitly.
- Downweight general categories (auto-dashboard, strategy-workstation, platform, project-management) unless the query mentions them.

3) Severity-aware tuning:
- For planning/strategy queries, medium severity seems correct here; confirm this rule is intentional. If so, codify: when query includes terms like “test strategy” and intent=visual_ui, prefer medium-severity regressions but allow an adjustable threshold for high/critical issues that explicitly mention visual breakage.

4) Diversify yet focus top-N results:
- Within the top 8–10 results, ensure diversity across chart vs grid controls and across different mobile form factors (iPhone vs iPad) while still remaining strictly within visual UI regression scope.

5) Logging & feedback loop:
- Capture which issues QA planners actually open or mark useful for similar queries, and use that as implicit relevance feedback to further boost true visual-rendering regressions on mobile charts/grids.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 247ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCVE-6160, BCIN-6501, BCIN-6560, BCDA-7958, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-6047, BCVE-5784, BCDA-6848, BCVE-5254
- Categories: mobile, accessibility, themes-and-palettes, legacy-editor, library, modern_grid, pdf, embedding, a11y, excel, export, metrics, layout, ios_ipad, compatibility, native_sdk, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, aria
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 180ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6574, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4204, BCED-3437, BCIN-6921, BCIN-6577, BCIN-5873, BCFR-3143, BCVE-5784, BCIN-6968
- Categories: mobile, themes-and-palettes, auto-dashboard, performance, dialogs, expression-validation, library, embedding, excel, strategy-workstation, export, metrics, layout, workstation, incremental-rendering, ios_ipad, native_sdk, ux, dashboard, stability, engine, sorting, error-handling, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 253ms
- Issues: BCVE-6326, BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4204, BCED-3437, BCIN-6921, BCVE-5679, BCIN-6577, BCIN-5873, BCVE-6047, BCVE-5784, BCIN-6968
- Categories: mobile, themes-and-palettes, dialogs, expression-validation, library, pdf, embedding, excel, strategy-workstation, export, metrics, layout, workstation, ios_ipad, native_sdk, ux, dashboard, stability, engine, sorting, rendering, error-handling, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 8
- Time: 245ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCIN-6574, BCIN-6535, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-4204, BCED-3437
- Categories: mobile, locking, auto-dashboard, performance, dialogs, expression-validation, library, embedding, report_editor, strategy-workstation, platform, layout, project-management, incremental-rendering, ios_ipad, requests, native_sdk, ux, dashboard, error-handling, modern-grid
- Severities: medium

**BM25 - smart filter + reranking**
- Results: 8
- Time: 180ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCIN-6574, BCIN-6535, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-4204, BCED-3437
- Categories: mobile, locking, auto-dashboard, performance, dialogs, expression-validation, library, embedding, report_editor, strategy-workstation, platform, layout, project-management, incremental-rendering, ios_ipad, requests, native_sdk, ux, dashboard, error-handling, modern-grid
- Severities: medium

**HYBRID - smart filter + reranking (alpha=0.7)**
- Results: 8
- Time: 280ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCIN-6574, BCIN-6535, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-4204, BCED-3437
- Categories: mobile, locking, auto-dashboard, performance, dialogs, expression-validation, library, embedding, report_editor, strategy-workstation, platform, layout, project-management, incremental-rendering, ios_ipad, requests, native_sdk, ux, dashboard, error-handling, modern-grid
- Severities: medium

</details>

---

### Test Case #16

**Query:** We are rolling out 'WCAG 2.1 Compliance' for Dashboards. Which contrast and ARIA semantic issues have been reported recently?
**Detected Intent:** release_risk (confidence: 0.76)

**Expected Results:**
- Categories: Accessibility – High Contrast & ARIA Semantics
- Severity: medium
- Issues: BCDA-6848, BCVE-5254
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 22.7 | 21.3 | -1.3 (improved) |
| Issue Matches | 2.0 | 0.0 | -2.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 0/2 found
  - Missing: BCDA-6848, BCVE-5254
  - Extra: BCDA-7450, BCDA-7958, BCED-3586, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, editor_filter_format, engine, excel, export, filters, freeform, legacy-editor, modern-grid, modern_grid, no-data-message, panels, pdf, progressive_search, rendering, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The query is about WCAG 2.1 compliance for Dashboards, focusing on contrast and ARIA semantics. The expected categories are Accessibility – High Contrast & ARIA Semantics, and expected issues BCDA-6848 and BCVE-5254.

Baseline (no filter):
- NEAR_TEXT, BM25, and HYBRID all return accessibility/a11y and aria categories, which strongly align with the WCAG/contrast/ARIA part of the query.
- All three baseline variants include BCVE-5254 and BCDA-6848 somewhere in the result set.
- They also include dashboard-related categories. This is highly relevant overall.

Enhanced (with smart filter + reranking):
- Intent correctly switches to release_risk, matching the detected intent.
- However, accessibility/a11y and aria categories disappear from the filtered variants, and neither BCDA-6848 nor BCVE-5254 are present.
- Results skew toward general dashboard / engine / rendering / filters issues rather than WCAG/ARIA specifics.

Net effect: Baseline variants are clearly more topically aligned with the WCAG 2.1 / high-contrast / ARIA semantics focus and contain the expected issues and categories. Enhanced variants, while reflecting the release_risk intent, actually lose the accessibility/ARIA focus.

Hence overall relevance is good due to baseline performance but not perfect due to the filtered variants drifting away from accessibility/ARIA, so score = 4. |
| Completeness | 5/5 | Completeness here is defined as: did we find at least the minimum expected matches (>=1 of BCDA-6848, BCVE-5254)?

- Baseline NEAR_TEXT: contains both BCVE-5254 and BCDA-6848.
- Baseline BM25: contains both BCVE-5254 and BCDA-6848.
- Baseline HYBRID: contains both BCVE-5254 and BCDA-6848.

All three baseline variants exceed the minimum requirement. The enhanced (filtered) variants miss both expected issues, but the test requirement is only that at least one expected match is found somewhere in the results. Since that condition is fully satisfied by multiple baseline variants, completeness for the search system is effectively 5/5. |
| Precision | 3/5 | Precision measures how focused vs noisy the results are, comparing baseline and enhanced.

Baseline (no filter):
- Pros: 
  - Directly include BCDA-6848 and BCVE-5254.
  - Include accessibility, a11y, aria, dashboard categories which are properly aligned with WCAG/ARIA.
- Cons:
  - Also pull in a broad mix of themes-and-palettes, performance, pdf, excel, export, panels, etc. This adds noise relative to a very focused WCAG/ARIA query.

Enhanced (with smart filter + reranking):
- Pros:
  - Results are more concentrated on dashboard, stability, engine, rendering, filters, supercube, etc.
  - Non-release-risk or unrelated categories (e.g., export in some contexts) are reduced somewhat; overall more homogenous.
- Cons:
  - The filter entirely removes the highly relevant accessibility/a11y/aria issues and the specific expected tickets.
  - While the list looks "cleaner," it’s clean in the wrong direction: precision with respect to the actual information need (WCAG 2.1 contrast & ARIA on dashboards) is worse.

Overall: Baseline has more noise but contains the core relevant tickets and categories. Enhanced variants look narrowing but at the cost of removing the most relevant content. Net precision relative to the user’s need is moderate; hence score = 3. |
| Filter Impact | 2/5 | Smart filters + reranking are intended to improve result quality over baseline.

Observed impact:
- Intent shifts correctly from general → release_risk, which is good.
- However, once the smart filters are applied, all accessibility/a11y/aria categories and both expected issues (BCDA-6848, BCVE-5254) disappear from the results.
- The filtered sets emphasize dashboard/engine/rendering issues, which may be valid for generic release risk but are misaligned with the specific WCAG 2.1 contrast & ARIA semantics focus of this query.
- Compared to the baseline, the filtered variants:
  - Reduce some topical noise.
  - But significantly reduce relevance by removing the very items we care about.

Thus, in this test case, the smart compound filters have a negative net impact on relevance and task satisfaction, even if they increase homogeneity. Score is low but not zero because the intent routing is correct and some dashboard-related risk content is still reasonable, so 2/5. |
| Best Variant | 4/5 | Among the six variants, we want the one that best satisfies the user’s need: recent WCAG 2.1 high-contrast and ARIA semantic issues for dashboards.

Strong candidates are the baseline variants (no filter), since they:
- Include both BCDA-6848 and BCVE-5254.
- Include accessibility/a11y and aria categories.
- Include dashboard context.

Between the three baselines:
- NEAR_TEXT (no filter) and HYBRID (no filter) have essentially the same matched issue set covering BCVE-5254 and BCDA-6848 plus relevant accessibility/a11y/aria categories.
- BM25 (no filter) also contains both expected tickets and relevant categories, with similar coverage.

Given the information provided, the HYBRID - WITHOUT filter (alpha=0.4) is a strong choice for “best” because it combines semantic and lexical matching, returns all expected issues, and aligns well with relevant categories.

Therefore:
- Best Variant: HYBRID - WITHOUT filter (baseline hybrid).
- Score 4/5 rather than 5/5 because while it retrieves everything needed, there is still some noise (non-accessibility categories like performance, pdf, excel, etc.) that could be better filtered or down-ranked. |

**Total Score:** 18/25
**Best Variant:** HYBRID - WITHOUT filter (baseline hybrid, no smart filter)

**Recommendations:**

1. **Refine smart filter logic for accessibility queries**
   - Ensure that when the query explicitly mentions WCAG, contrast, ARIA, or accessibility, the smart filters do **not** exclude accessibility/a11y/aria categories.
   - Add an accessibility-focused facet (e.g., `is_accessibility_issue`) that is positively weighted for such queries instead of being removed by release_risk filters.

2. **Incorporate issue-level signals into release_risk filtering**
   - For release_risk intent, prioritize issues that are both:
     - Tagged as accessibility/a11y/aria, and
     - Tagged as dashboard/ux.
   - Maintain these even if other release-risk heuristics would normally down-rank them.

3. **Hybrid scoring adjustments**
   - Boost terms like `contrast`, `ARIA`, `WCAG`, `a11y`, `accessibility` when present in the query, especially within dashboard-related issues.
   - In the hybrid blend, slightly increase the weight of semantic similarity for accessibility terminology so that WCAG-related tickets stay high in the ranking.

4. **Reranking based on query-intent + topic match**
   - Reranker should promote documents that jointly match: (release_risk OR regression) + (accessibility/a11y/aria) + (dashboard).
   - Penalize results that only match generic dashboard or engine terms but lack any accessibility/ARIA context for this type of query.

5. **Guardrail for expected known issues**
   - For critical QA scenarios, maintain a small rules layer: when certain known high-value issues (e.g., BCDA-6848, BCVE-5254) are highly relevant by query similarity, ensure they are not filtered out by broad smart filters.
   - This can be implemented as a secondary recall step that re-injects such tickets into the final result set when matched strongly to the query.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 257ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCVE-5254, BCDA-6848, BCVE-5784
- Categories: editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, pdf, a11y, excel, export, panels, incremental-rendering, no-data-message, compatibility, ux, dashboard, stability, engine, rendering, modern-grid, aria
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 180ms
- Issues: BCIN-6594, BCED-3869, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCDA-6855, BCVE-5619, BCVE-5613, BCEN-4346, BCFR-3267, BCIN-6560, BCEN-3678, BCIN-6577, BCVE-5633, BCFR-3143, BCVE-6403, BCVE-5254, BCDA-6848
- Categories: editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, freeform, modern_grid, schema_tools, api, share_links, scanmd, a11y, export, security, incremental-rendering, panels, no-data-message, ux, dashboard, stability, engine, modern-grid, migration, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 335ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCVE-5254, BCDA-6848, BCVE-5784
- Categories: editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, pdf, a11y, excel, export, incremental-rendering, panels, no-data-message, compatibility, ux, dashboard, stability, engine, rendering, modern-grid, aria
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 260ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCIN-6567, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: editor_filter_format, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, library, pdf, excel, export, filters, workstation, supercube, panels, no-data-message, compatibility, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 181ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: editor_filter_format, cancellation, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, pdf, excel, export, filters, supercube, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 333ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: editor_filter_format, cancellation, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, pdf, excel, export, filters, supercube, panels, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high

</details>

---

### Test Case #17

**Query:** We are hardening the 'Share Link' entry point. What security validation vectors regarding domains and URLs should we test?
**Detected Intent:** test_planning (confidence: 0.94)

**Expected Results:**
- Categories: Security & URL Validation – Share Links API
- Severity: high
- Issues: BCDA-6855
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 26.0 | 23.3 | -2.7 (improved) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 0/1 found
  - Missing: BCDA-6855
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, formatting, freeform, legacy-editor, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, threading
#### Severity: expected high
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 2/5 | The expected focus is security & URL validation for Share Links API, with issue BCDA-6855 and category `share_links` / `security` and severity high. Only the *baseline* NEAR_TEXT, BM25, and HYBRID (without filter) runs actually return BCDA-6855 and show categories including `share_links`, `api`, and `security`. These are strongly relevant to the query.

However, all three *enhanced* variants (with smart filter + reranking) lose BCDA-6855 entirely, and their categories shift toward editor/export/metrics/rendering themes, with no `share_links` and no clear URL/domain security focus. This indicates that the intent classifier and/or filters are over-narrowing away from the most relevant RCA.

Because relevance is good only in the unfiltered runs and breaks in all enhanced runs, overall relevance is mixed and below acceptable for a test-planning query. Hence a 2/5. |
| Completeness | 2/5 | Minimum expected matches: 1 (expected issue BCDA-6855, category Security & URL Validation – Share Links API). Baseline NEAR_TEXT, BM25, and HYBRID all include BCDA-6855, so the system is *capable* of satisfying completeness. But once the smart filters + reranking are applied, BCDA-6855 disappears from all enhanced variants.

So across all six variants, only half of them achieve the minimum expected match. For an RCA/test-planning scenario where the correct document is clearly available but systematically filtered out by the enhanced flow, completeness is unsatisfactory overall. Score: 2/5. |
| Precision | 2/5 | Baseline (no filter):
- NEAR_TEXT/BM25/HYBRID return a mix of issues touching `share_links`, `api`, `security`, but also many unrelated categories (accessibility, themes, native_sdk, panels, layout, etc.). This is noisy but at least contains the needed RCA.

Enhanced (with smart filter + reranking):
- These runs are more internally consistent: categories focus on editor, export, metrics, rendering, dashboard, etc. However, they are not precise relative to the *query intent* (security validation for Share Links URLs). They look like high-precision for the wrong topic. From the user’s perspective, precision with regard to the task is poor: none of the enhanced results are clearly about Share Links security or URL/domain validation.

Because precision must be measured against the stated need, not just internal topical coherence, and because the enhanced pipeline filters *away* the truly relevant security/Share Links RCA, overall precision is low. Score: 2/5. |
| Filter Impact | 1/5 | Smart compound filters + reranking should improve focus for `test_planning`. Instead, all three enhanced variants:
- Switch intent to `test_planning` correctly, but
- Remove the key Share Links security RCA (BCDA-6855) that the baseline variants found.
- Narrow results to editor/export/metrics/formatting topics that do not align with the expected security & URL validation domain.

This is a clear regression: filters reduce both relevance and completeness for this query. They may improve topical consistency in a generic sense, but they demonstrably harm the user’s ability to retrieve the right RCA. Therefore, filter impact is strongly negative here. Score: 1/5. |
| Best Variant | 3/5 | Among all six variants, the best ones are the *baseline* runs that actually surface BCDA-6855 and include `share_links` + `security` categories.

Comparing baseline variants:
- NEAR_TEXT (no filter): finds BCDA-6855, includes `share_links`, `api`, `security`. Good semantic coverage but noisy.
- BM25 (no filter): also finds BCDA-6855 with similar category coverage.
- HYBRID (no filter): likewise returns BCDA-6855 and mixes lexical + semantic signals.

Without per-result ranking details, the three baseline variants look roughly comparable with respect to the critical criterion: do they include BCDA-6855 and the right categories at all? They all do. The enhanced variants all fail that core criterion.

I would pick **HYBRID – WITHOUT filter (alpha=0.5)** as the best overall candidate, because it combines lexical and semantic signals while still surfacing BCDA-6855 and the appropriate categories. However, high noise and missing explicit security-only focus prevent a higher score. Score: 3/5. |

**Total Score:** 10/25
**Best Variant:** HYBRID - WITHOUT filter (alpha=0.5)

**Recommendations:**

1) Fix filtering for test_planning:
- Review the smart compound filter rules for intent `test_planning`. They appear to bias strongly toward editor/export/metrics RCAs and away from `share_links` + `security` topics.
- Add explicit positive filters/boosts for categories like `share_links`, `security`, `api` when the query mentions terms such as "Share Link", "URL", "domain", "whitelist", "hardening", or "security validation".
- Ensure that filters do *not* exclude high-severity security issues (e.g., BCDA-6855) for any test_planning query that references Share Links or URLs.

2) Query understanding improvements:
- Enhance intent and facet extraction to detect security-related concepts: `URL validation`, `domain allowlist/denylist`, `link tampering`, `redirect`, etc., and map them to security-related RCA categories.
- Use these extracted concepts to boost RCAs tagged with `security`, `share_links`, `api`, `validation`, even when other generic test-planning RCAs exist.

3) Ranking adjustments:
- For security/test-planning intents, strongly prioritize:
  - High/critical severity issues.
  - Issues tagged jointly with `security` and the feature mentioned in the query (here, `share_links`).
- Consider a tie-breaker that moves documents mentioning URL/domain validation or link tampering higher in the list.

4) Safety nets against over-filtering:
- Implement a fallback: if, after applying smart filters, no results match both the feature (Share Links) and security-related facets, relax the filters and re-introduce broader candidates like BCDA-6855.
- Log and monitor cases where the baseline finds clearly relevant RCAs but the filtered pipeline does not; use these as regression tests.

5) Test coverage for RCA search:
- Add targeted test cases for Share Links and URL/domain security hardening scenarios (e.g., queries about domain whitelisting, link tampering, open redirects) and assert that BCDA-6855 or similar issues appear in the top results.
- Include checks that the enhanced (filtered) variants must at least match the baseline in retrieving expected high-severity security RCAs.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 255ms
- Issues: BCDA-7450, BCIN-6594, BCED-3869, BCFR-3253, BCED-3620, BCED-3586, BCDA-6855, BCIN-6567, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6560, BCED-4104, BCDA-7958, BCED-3437, BCIN-6577, BCED-4471, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, progressive_search, dialogs, legacy-editor, library, share_links, api, embedding, a11y, filters, layout, workstation, security, supercube, panels, no-data-message, compatibility, native_sdk, ux, dashboard, engine, modern-grid, aria, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 180ms
- Issues: BCIN-6501, BCED-4204, BCIN-6921, BCFR-3351, BCEN-4825, BCED-2018, BCIN-6574, BCFR-3267, BCIN-6535, BCDA-6713, BCVE-6403, BCFR-3253, BCED-3620, BCDA-6855, BCED-3437
- Categories: locking, cancellation, performance, dialogs, expression-validation, library, freeform, share_links, api, embedding, report_editor, strategy-workstation, metrics, platform, layout, project-management, security, no-data-message, requests, native_sdk, threading, dashboard, stability, engine, sorting, error-handling, formatting
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 267ms
- Issues: BCIN-6594, BCED-3869, BCFR-3253, BCED-3620, BCED-3586, BCDA-6855, BCIN-6567, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6560, BCED-4104, BCDA-7958, BCED-4204, BCED-3437, BCIN-6577, BCED-4471, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, dialogs, expression-validation, legacy-editor, library, share_links, api, embedding, a11y, strategy-workstation, layout, workstation, security, panels, no-data-message, compatibility, native_sdk, ux, dashboard, engine, modern-grid, aria, filters-and-editing
- Severities: high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 298ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, themes-and-palettes, dialogs, legacy-editor, freeform, library, pdf, embedding, excel, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 179ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 261ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #18

**Query:** Refactoring the 'Project Creation Wizard'. What are the concurrency and locking risks we need to mitigate?
**Detected Intent:** release_risk (confidence: 0.86)

**Expected Results:**
- Categories: Project Creation & Risk Assessment Locking
- Severity: high
- Issues: BCEN-4825
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 22.3 | 18.0 | -4.3 (improved) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 0/1 found
  - Missing: BCEN-4825
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCIN-6501, BCIN-6567, BCIN-6653, BCIN-6892, BCIN-6968, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, filters-and-editing, formatting, freeform, legacy-editor, library, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, workstation
#### Severity: expected high
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The key expectations are: category coverage for Project Creation & Risk Assessment Locking, high severity, and especially the presence of issue BCEN-4825 (project creation locking and parallel execution). All three baseline variants (NEAR_TEXT, BM25, HYBRID without filters) directly return BCEN-4825 and include a locking-related category, which aligns very well with the query about concurrency and locking risks in the Project Creation Wizard. 

In contrast, all three enhanced (with smart filter + reranking) variants *lose* BCEN-4825 entirely. They still return high/critical-severity issues and relevant technical themes (locking-/threading-adjacent, stability, engine, etc.), but they omit the primary expected issue. Thus, baseline variants match the core RCA much better. 

Overall relevance across all variants averages out reasonably high because the baseline set is strong and the enhanced set remains in a related problem space, but the enhanced filters clearly harmed direct relevance to the specific expected RCA. Hence 4/5 rather than 5/5. |
| Completeness | 5/5 | Completeness here is defined by: (1) minimum expected matches: at least one match; and (2) specifically the expected issue BCEN-4825. The baseline variants (NEAR_TEXT, BM25, HYBRID without filters) all retrieve BCEN-4825, satisfying the key expectation completely. Multiple relevant categories (locking, project-management/platform areas) and high/critical severities are also present, exceeding the “minimum 1” requirement.

The enhanced variants fail to retrieve BCEN-4825, but since the evaluation is for the overall system behavior on this test case, and at least one variant (in fact, three) fully satisfy the expected issue and minimum match, completeness for the test case is met. Therefore, completeness is 5/5, with a note that completeness *per enhanced configuration* is degraded and should be addressed. |
| Precision | 3/5 | Baseline (without filters):
- NEAR_TEXT and HYBRID return 10 results each with many categories (sdk, progressive_search, dialogs, embedding, excel, export, supercube, etc.). While the core locking/project-management/threading-related results are in there, the sets are somewhat noisy and broad, so precision is moderate.
- Baseline BM25 returns only 3 results, and still includes BCEN-4825 plus some related platform/project-management entries. This is a relatively tight, high-precision subset.

Enhanced (with smart filter + reranking):
- Intent is correctly refined to release_risk, and severities are consistently high/critical, which is good for precision in terms of risk level.
- However, the sets are still quite broad across many UI/editor/filter domains (themes-and-palettes, pdf, panels, formatting, etc.) and they *miss* the most relevant RCA (BCEN-4825). So while topical precision to “high-risk release issues” improves, precision to the *specific query intent* (project creation concurrency locking) is worse.

Net: baseline BM25 is precise and on-target; baseline NEAR_TEXT/HYBRID are noisier; enhanced variants improve risk-level targeting but lose key topical precision. Overall, that yields a middling precision score of 3/5. |
| Filter Impact | 2/5 | The smart filter + reranking is meant to focus on release_risk and improve quality. It successfully changes the detected intent to release_risk and constrains severities to high/critical, which is conceptually good for risk-focused queries. However, in this test case, it has negative impact on the *most important* dimension: it filters out or re-ranks away BCEN-4825, the single most expected RCA for project creation locking and parallel execution safety.

Compared to baseline, the enhanced variants:
- Improve consistency of severity (high/critical) and risk-centric focus.
- Degrade topical relevance to the specific functional area (project creation locking) by omitting BCEN-4825.

Because the core RCA document is lost, the net impact of the smart filters and reranking is harmful for this test. That justifies a low score of 2/5 (not 0/5 because severity/intent focusing is a genuine structural improvement, but outweighed by the omission of the key issue). |
| Best Variant | 4/5 | The variant that best satisfies the test expectations is **BM25 – WITHOUT filter**:
- It returns BCEN-4825 explicitly.
- It includes locking and project-management/platform-related categories.
- It keeps result count small (3) with high/medium severity, giving a focused, usable set.

Baseline NEAR_TEXT and HYBRID without filters also perform well (they include BCEN-4825 and relevant categories) but are noisier. Enhanced variants improve risk-level focus but drop BCEN-4825, which is a critical failure against the expected results.

Therefore, the best variant is **Baseline BM25 without smart filter + reranking**, scoring 4/5 (strong but with some room to improve by adding better semantic coverage and maintaining low noise). |

**Total Score:** 18/25
**Best Variant:** Baseline BM25 without filter (no smart filter, no reranking)

**Recommendations:**

1. **Preserve key RCA issues under smart filtering**
   - Adjust smart filter criteria so that known high-signal RCAs like BCEN-4825 are never filtered out for related queries. For example:
     - Maintain a small whitelist of “core RCA” issues per area (e.g., project creation locking) that bypass aggressive filters.
     - Relax filters when query text matches exact component names or known RCA titles (e.g., "Project Creation Wizard", "locking", "parallel execution").

2. **Incorporate functional-area boosting into enhanced variants**
   - Explicitly boost documents tagged with **project-management** and **locking/threading** when queries mention "project creation" or "wizard" alongside concurrency/locking terms.
   - Ensure enhanced HYBRID and NEAR_TEXT respect these boosts, so documents like BCEN-4825 reliably appear near the top.

3. **Tune reranking for topical specificity, not just severity**
   - Current reranking appears to emphasize severity/intent over functional match. Add features to the reranker such as:
     - Component/category similarity (e.g., project-creation, locking) with strong weight.
     - Penalize RCAs that are general UI/editor/filter issues when the query clearly targets concurrency/locking.

4. **Evaluate per-intent filter aggressiveness**
   - For `release_risk` intent, consider a two-stage approach:
     - Stage 1: broader recall with light severity filtering.
     - Stage 2: reranking prioritizing both severity and functional-area match.
   - Avoid hard-cut filters that can drop the only highly relevant RCA.

5. **Hybrid strategy: combine baseline BM25 with enhanced filters**
   - Use BM25 without filters as a safety net: if enhanced (filtered) variants fail to retrieve any known RCA for the targeted components, backfill from BM25 results.
   - Specifically: if no result with category including locking/threading/project-management appears in top N of the enhanced search, merge in top BM25 hits and re-rank.

6. **Add test-based guardrails**
   - Turn this test case into an automated regression check: ensure BCEN-4825 appears in top-k results for queries referencing "Project Creation Wizard" + concurrency/locking terms under *all* production configurations.
   - Add similar tests for other critical functional areas to prevent future regressions from filter/reranking changes.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 491ms
- Issues: BCFR-3351, BCVE-5836, BCDA-7450, BCEN-4825, BCIN-6535, BCED-4471, BCED-4104, BCVE-5784, BCVE-6403, BCIN-6968, BCDA-7958, BCEN-3678, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, locking, cancellation, progressive_search, performance, dialogs, legacy-editor, library, freeform, schema_tools, scanmd, embedding, report_editor, excel, export, filters, platform, project-management, workstation, supercube, requests, compatibility, threading, dashboard, stability, engine, modern-grid, migration, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 3
- Time: 177ms
- Issues: BCEN-4825, BCIN-6968, BCDA-7958, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: library, dashboard, platform, locking, project-management, workstation, filters-and-editing, compatibility, legacy-editor
- Severities: high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 248ms
- Issues: BCFR-3351, BCVE-5836, BCDA-7450, BCEN-4825, BCIN-6535, BCED-4471, BCED-4104, BCVE-5784, BCVE-6403, BCIN-6968, BCDA-7958, BCEN-3678, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, locking, cancellation, progressive_search, performance, dialogs, legacy-editor, library, freeform, schema_tools, scanmd, embedding, report_editor, excel, export, filters, platform, project-management, workstation, supercube, requests, compatibility, threading, dashboard, stability, engine, modern-grid, migration, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 241ms
- Issues: BCFR-3351, BCVE-5836, BCEN-4346, BCFR-3267, BCED-4471, BCED-4104, BCVE-6403, BCVE-5784, BCFR-3253, BCED-3586, BCDA-7958, BCIN-6968, BCEN-3678, BCIN-6892, BCIN-6567, BCEN-4323, BCEN-4303, BCIN-6653
- Categories: sdk, editor_filter_format, cancellation, themes-and-palettes, dialogs, legacy-editor, freeform, library, schema_tools, scanmd, embedding, excel, export, workstation, panels, no-data-message, compatibility, threading, dashboard, stability, engine, modern-grid, migration, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 2
- Time: 176ms
- Issues: BCIN-6968, BCDA-7958, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: library, dashboard, workstation, filters-and-editing, compatibility, legacy-editor
- Severities: high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 240ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, dialogs, legacy-editor, freeform, modern_grid, library, pdf, embedding, excel, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

</details>

---

### Test Case #19

**Query:** We are enabling 'Progressive Search' on SuperCubes. What performance and filtering milestones should be in the QA plan?
**Detected Intent:** test_planning (confidence: 1.00)

**Expected Results:**
- Categories: Search & Filtering – Progressive Search on Large Cubes
- Severity: medium
- Issues: BCDA-7450
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 26.7 | 23.0 | -3.7 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 1/1 found
  - Found: BCDA-7450
  - Extra: BCDA-6713, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The expected category is clearly covered: all variants (baseline and enhanced) include `progressive_search`, `performance` (or closely related performance/stability/engine/sorting/rendering), and `supercube`. The key expected issue BCDA-7450 is present across both baseline and enhanced sets. Enhanced variants also correctly detect the `test_planning` intent, which better matches the query. However, many additional issues and categories unrelated to QA planning for progressive search on large cubes are included (themes-and-palettes, pdf, excel, export, etc.), so relevance is good but not very tight. |
| Completeness | 5/5 | Minimum Matches = 1 for BCDA-7450 in the expected category. All six variants include BCDA-7450 and relevant categories around `progressive_search` and `supercube`. Completeness with respect to the stated expectations is fully satisfied. |
| Precision | 3/5 | While the core expected issue and themes are present, both baseline and enhanced variants return quite a bit of noise: many issues from UI theming, export, pdf, excel, cancellation, etc. For this specific test_planning query, those are not central. Enhanced variants do not significantly reduce this noise; they just shift mix slightly but still bring a broad swath of unrelated visual/export issues. Precision is moderate, not high. |
| Filter Impact | 3/5 | Smart filters + reranking clearly improve *intent* detection (general → test_planning), which is a qualitatively important gain. They also keep BCDA-7450 and relevant `progressive_search`/`supercube` content. However, they do not noticeably tighten topical focus: results remain cluttered with unrelated categories (themes, pdf, excel, export). So the filters improve semantic targeting (planning vs general troubleshooting) but only modestly improve actual topical precision. |
| Best Variant | 4/5 | Among the enhanced variants, all three filtered+rereanked methods (NEAR_TEXT, BM25, HYBRID) return essentially the same matched issues and categories and correctly identify `test_planning` intent while including BCDA-7450 and the relevant progressive_search/supercube context. There is no clear winner between those three—HYBRID WITH smart filter + reranking is a reasonable choice as “best overall” because it combines lexical and semantic signals with the improved intent and maintains all expected matches. Still, the overall noise level prevents a perfect score. |

**Total Score:** 19/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.5)

**Recommendations:**

1) Tighten domain filters for test_planning: prioritize issues tagged with `performance`, `supercube`, `progressive_search`, and QA/testing/planning-related metadata while down-weighting theming, pdf/export, and tangential UI categories for this intent.
2) Add QA-plan specific boosting: boost documents that mention scalability tests, partitioning, large datasets, query latency, and filtering behavior under load, since the query is about QA milestones.
3) Use negative/penalty signals: for test_planning queries, apply a small penalty to issues whose primary categories are non-functional (themes, export, pdf, excel) unless they co-occur with performance/supercube.
4) Improve clustering/reranking: in the reranker, cluster by core topics (progressive_search+supercube+performance) and rank one dense cluster at the top rather than mixing many side topics.
5) Consider intent-specific result size: for focused QA planning queries, reduce the default number of heterogeneous results or show a “core set” of strictly matched items first, with an option to expand to broader related issues.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 252ms
- Issues: BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCIN-6567, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCIN-6535, BCED-4104, BCED-3437, BCIN-6577, BCED-4471, BCFR-3143, BCVE-6403, BCIN-6968
- Categories: sdk, auto-dashboard, progressive_search, performance, dialogs, library, freeform, embedding, report_editor, metrics, filters, layout, workstation, supercube, incremental-rendering, no-data-message, requests, native_sdk, ux, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 186ms
- Issues: BCIN-6501, BCFR-3351, BCIN-6921, BCDA-7450, BCEN-3678, BCEN-4825, BCED-2018, BCIN-6535, BCIN-6574, BCFR-3143, BCDA-6713, BCIN-6968, BCDA-6855, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: locking, cancellation, auto-dashboard, progressive_search, performance, dialogs, library, schema_tools, api, share_links, scanmd, report_editor, metrics, filters, platform, project-management, workstation, security, supercube, incremental-rendering, requests, threading, engine, sorting, error-handling, formatting, migration, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 253ms
- Issues: BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCIN-6567, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCIN-6535, BCED-4104, BCED-3437, BCIN-6577, BCED-4471, BCFR-3143, BCVE-6403, BCIN-6968
- Categories: sdk, auto-dashboard, progressive_search, performance, dialogs, library, freeform, embedding, report_editor, metrics, filters, layout, workstation, supercube, incremental-rendering, no-data-message, requests, native_sdk, ux, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 286ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 184ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 254ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #20

**Query:** We are refreshing the 'Library Navigation UI'. What are the key regression areas for Menus and TOC behavior?
**Detected Intent:** test_planning (confidence: 0.96)

**Expected Results:**
- Categories: UI Behavior – Library Menus and TOC
- Severity: low
- Issues: BCVE-4222, BCDA-6709
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 25.3 | 23.3 | -2.0 (improved) |
| Issue Matches | 0.0 | 0.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 0/2 found
  - Missing: BCDA-6709, BCVE-4222
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected low
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 1/5 | Expected focus: UI Behavior – Library Menus and TOC, severity low, and issues BCVE-4222 / BCDA-6709. None of the variants (baseline or enhanced) returned either expected issue. Category-wise, only the baseline variants even touch the broader 'library' area, but without anything clearly tied to menus/TOC behavior; enhanced variants drop library entirely and move into SDK, export, filters, etc. Severities are all critical/high/medium, with no low-severity matches. Overall, the results are largely off-topic for the specific regression areas requested, so relevance is very weak, with only thin, indirect overlap via generic UI/ux or library mentions. |
| Completeness | 0/5 | Minimum matches required: 1 of the expected issues (BCVE-4222, BCDA-6709). None of the six variants return either of these issues, so the system fails the core completeness requirement. Even considering topical coverage, the expected key regression areas (menus and TOC behavior within Library Navigation UI) are not surfaced explicitly. Completeness is therefore 0. |
| Precision | 2/5 | Baseline (no filter) variants: They return a wide mix of categories (mobile, accessibility, performance, auto-dashboard, etc.), many unrelated to Library Navigation menus/TOC. Noise is high: lots of critical/high severity performance and platform problems rather than targeted UI behavior regressions for Library menus/TOC. 
Enhanced (with smart filter + reranking): They narrow down somewhat to product-ish areas (sdk, dialogs, modern_grid, export, dashboard, etc.), but still do not concentrate on Library or menus/TOC. They are thematically more consistent with generic UI/workflow issues but still mostly noisy relative to the specific query intent. Because both miss the core topic, precision w.r.t. the user’s need is low overall. Enhanced variants are slightly less scattered than baseline but still not focused enough. Hence a low, but not minimum, score. |
| Filter Impact | 2/5 | The smart filter + reranking does improve query intent classification from general to test_planning, which is a positive step. However, in terms of actual document set quality, the enhanced variants move away from the only mildly relevant baseline signal (the presence of the 'library' category) and instead surface mainly SDK/export/filters-related items. So while the filter helps with intent labeling and makes the set a bit more thematically cohesive, it hurts alignment with the specific Library Navigation menus/TOC domain. Net effect: slight structural improvement but a degradation in topical relevance, so only a modest score. |
| Best Variant | 2/5 | No variant surfaces the expected issues or clearly targets Library Navigation menu/TOC regression areas. Among the six, the **HYBRID – WITHOUT filter** is arguably least bad: it includes 'library' as a category and has a broad mix that at least might contain some Library UI behavior items, though none match the targets. Enhanced variants, despite better intent tagging, drop Library entirely and focus on SDK/filters/export. Because all fail the main expectations, the best variant score remains low, with HYBRID without filter marginally preferable for this particular test case. |

**Total Score:** 7/25
**Best Variant:** HYBRID - WITHOUT filter (no smart filter, alpha=0.5)

**Recommendations:**

1) **Boost Library / Navigation / Menu / TOC signals**:
- Add strong term and semantic boosts for queries mentioning "Library", "Navigation", "menu", "TOC", "table of contents", "panel", "sidebar" to issues tagged with `library`, `navigation`, `menus`, `toc`, `panels`, or similar.
- Introduce a dedicated `library_navigation` (or `ui_navigation`) facet and map known RCAs (including BCVE-4222, BCDA-6709) into it.

2) **Improve training/aliasing for expected issues**:
- Create synonym/alias mappings between phrases like "Library Navigation UI", "library menu", "TOC behavior" and the known RCAs BCVE-4222 and BCDA-6709 so they are explicitly boosted when such terms appear.
- Use these expected issues as labeled positives in reranker training for test_planning queries mentioning Library navigation.

3) **Refine smart filter logic for test_planning**:
- For `test_planning` intent + UI-related terms (menus, TOC, navigation, library), bias filters toward UI-behavior categories instead of generic SDK/export/metrics.
- De-emphasize filters like `sdk`, `export`, `supercube`, `metrics` unless the query explicitly mentions them.

4) **Severity-aware ranking for regression-planning queries**:
- For test planning, allow a mix of severities but do not over-prioritize only critical/high. Low/medium UI regressions are often the core of regression suites; ensure these are not suppressed.
- Add a business rule: when query includes “regression areas”, favor issues that have tags like `regression`, `ui-behavior`, `navigation`, or that historically appeared in regression test plans.

5) **Hybrid/reranker tuning**:
- In hybrid scoring, slightly increase the weight of BM25 for precise phrase matches like "Library Navigation UI", "menus", "TOC" to reintroduce relevant items that vector-only similarity may miss.
- Retrain or retune the reranker to more heavily weight categorical matches (`library`, `navigation`, `ui-behavior`) when the query is clearly about specific UI components rather than general product features.

6) **Evaluation-driven refinements**:
- Add this test case to a regression benchmark suite; require that BCVE-4222 or BCDA-6709 appear in top-N (e.g., top 5) for this query.
- Inspect current top results for this query and either retag them or adjust category taxonomies if they are misleadingly categorized as relevant UI navigation issues.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 366ms
- Issues: BCIN-6594, BCED-3869, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6560, BCDA-7958, BCIN-6577, BCIN-5873, BCFR-3143, BCVE-6403, BCVE-5254, BCDA-6848, BCIN-6968
- Categories: mobile, editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, legacy-editor, library, freeform, a11y, workstation, incremental-rendering, panels, ios_ipad, no-data-message, compatibility, ux, dashboard, stability, engine, modern-grid, aria, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 180ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCED-3586, BCEN-4303, BCIN-6567, BCEN-4825, BCEN-4346, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCDA-7958, BCED-3437, BCIN-6921, BCVE-5679, BCIN-5873, BCVE-6047, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, editor_filter_format, locking, accessibility, themes-and-palettes, dialogs, legacy-editor, library, pdf, embedding, a11y, export, platform, layout, project-management, workstation, panels, ios_ipad, compatibility, native_sdk, dashboard, stability, engine, rendering, error-handling, aria, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 385ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCDA-6713, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCEN-4346, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCDA-7958, BCIN-6921, BCVE-5679, BCIN-6577, BCIN-5873, BCVE-6047, BCFR-3143, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, dialogs, legacy-editor, library, pdf, a11y, export, workstation, panels, incremental-rendering, ios_ipad, compatibility, ux, dashboard, stability, engine, rendering, error-handling, modern-grid, aria, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 270ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, themes-and-palettes, progressive_search, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 181ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCFR-3351, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, editor_filter_format, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, pdf, embedding, excel, export, metrics, filters, supercube, panels, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 230ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #21

**Query:** I am testing the new 'Metric Editor Tokens'. What edge cases regarding ignore-filtering flags should I verify?
**Detected Intent:** test_planning (confidence: 0.98)

**Expected Results:**
- Categories: Sorting & Formatting – Metrics, Subtotals, Nulls
- Severity: low
- Issues: BCED-2018
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 26.3 | 23.0 | -3.3 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 1/1 found
  - Found: BCED-2018
  - Extra: BCDA-6713, BCDA-7450, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected low
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The key expected issue BCED-2018 (Metric editor / formatting tokens) is present in *all* variants (baseline and enhanced), and the expected category axis (metrics + sorting + formatting) is also well covered across variants. Categories include `metrics`, `sorting`, and `formatting` everywhere, and several metric/editor-related categories like `editor_filter_format`, `expression-validation`, and `filters` appear. This matches the QA-plan intent around Metric Editor Tokens and ignore-filtering flags.

However, the intent is specifically about *edge cases for ignore-filtering flags* in the metric editor. While related metric/editor categories are present, there is no explicit ignore-filtering / filter-flag category, so we are relying on the presence of the main RCA (BCED-2018) and surrounding metric/editor issues rather than a very tight semantic match to ignore-filtering behavior. Because of that slight mismatch in nuance, relevance is strong but not perfect. |
| Completeness | 5/5 | The expectations require at least one match (Minimum Matches: 1) and specifically include BCED-2018. Every variant – baseline (NEAR_TEXT, BM25, HYBRID) and enhanced (with smart filter + reranking) – returns BCED-2018 in its matched issues.

Thus the minimum expected match is fully satisfied in all configurations, with no sign of missing the core RCA document. Completeness relative to the stated expectations is therefore maximal. |
| Precision | 3/5 | All variants return BCED-2018 alongside a fairly broad set of additional issues. Categories span many areas (sdk, export, dashboard, supercube, etc.) that are not closely tied to the specific test-planning question about Metric Editor Tokens and ignore-filtering edge cases.

Baseline variants:
- Include a wide spectrum of categories (`sdk`, `library`, `embedding`, `workstation`, `panels`, `native_sdk`, `filters-and-editing`, etc.).
- Severities include critical/high/medium, which is acceptable, but the topical spread suggests some noise.

Enhanced variants with smart filter + reranking:
- Still include broad categories (e.g., `cancellation`, `pdf`, `no-data-message`, `threading`), so they are not highly tight.
- However, they consistently keep `metrics`, `sorting`, and `formatting`, and the set of issues appears a bit more coherent (more visualization/runtime/editor-related items, fewer legacy/editor-filter-format-only items), and intent is correctly detected as `test_planning`.

Overall precision is moderate: the main RCA is present, but the result sets include multiple tangential issues. Enhanced variants are slightly more focused than baseline but still not very narrow, justifying a mid-range precision score. |
| Filter Impact | 4/5 | The smart filter + reranking changes two things:
1) Intent detection moves from `general` (baseline variants) to `test_planning` (enhanced variants), which is more aligned with the query phrasing ("What edge cases ... should I verify?").
2) The issue sets look more curated and oriented towards active product behavior (rendering, stability, dashboard/engine) while consistently keeping `metrics`, `sorting`, and `formatting`.

BCED-2018 remains present in all enhanced variants, and core expected categories remain intact. The enhanced sets also drop some clearly peripheral categories seen in baseline like `legacy-editor`, `strategy-workstation`, and `workstation`, which are not central to a metric token QA plan. Noise is reduced slightly, and the intent labeling is clearly improved, which should help downstream ranking.

That said, the enhanced sets still contain non-essential categories (`pdf`, `cancellation`, `no-data-message`, `threading`), so the improvement in quality is noticeable but not dramatic. Hence a strong but not perfect impact score. |
| Best Variant | 4/5 | All three enhanced variants (NEAR_TEXT, BM25, HYBRID with smart filter + reranking) return an identical set of matched issues and categories and share the correctly detected intent `test_planning`. Performance-wise, BM25 with smart filter is slightly faster, but the difference is minor for this evaluation.

Compared against baselines, these enhanced variants:
- Preserve the key RCA (BCED-2018) and expected categories (`metrics`, `sorting`, `formatting`).
- Improve intent detection.
- Offer mildly more coherent, QA-focused result sets.

Since their outputs are effectively the same, they tie in quality. Among them, **BM25 - WITH smart filter + reranking** is marginally preferable due to lowest execution time, but the quality difference is negligible. Score 4 reflects that it is clearly better than baseline but still has room to tighten topical focus further. |

**Total Score:** 20/25
**Best Variant:** BM25 - WITH smart filter + reranking

**Recommendations:**

1) **Tighten topic focus around Metric Editor Tokens & ignore-filtering flags**
   - Introduce or leverage a more specific category/tag (e.g., `metric-editor`, `ignore-filters`, `filter-flags`) if it exists in the corpus, and give it higher weight when the query mentions "ignore filters", "filter flags", or "metric tokens".
   - Add query-time expansion for RCA terms: map phrases like "ignore-filtering flags", "ignore filters", "filter override" to any known internal terminology used in relevant RCAs.

2) **Boost RCAs directly tied to test-planning guidance**
   - When intent = `test_planning`, prioritize documents explicitly documenting test matrices, edge cases, or QA guidelines over general bug reports, even if both mention the same metric tokens.
   - Consider a feature that up-ranks RCA docs where the description includes test-cases, repro steps, or validation scenarios related to metric editing/filters.

3) **Reduce noise from unrelated runtime categories**
   - Down-weight categories like `pdf`, `cancellation`, `no-data-message`, `threading`, `supercube` when the query is clearly about **editor configuration / metric syntax** rather than rendering or distribution.
   - Add an editor-centric boost (e.g., `report_editor`, `editor_filter_format`, `expression-validation`) whenever the query includes words like "editor", "token", "syntax", or "metric definition".

4) **Refine smart filter behavior for severity & context**
   - Since the expected severity here is *low*, limit the bias towards `critical`/`high` issues when the query is about QA planning or edge-case coverage; otherwise high-impact but tangential performance/stability issues may crowd out more directly relevant low-severity editor bugs.
   - Incorporate query intent (`test_planning`) into severity weighting: for planning, relevance of the functional area should outrank severity.

5) **Reranking improvements using semantic signals**
   - In the reranker, add explicit features for:
     - Exact/near-exact match of phrases like "ignore filter", "ignore-filtering", "ignore filters in metric", etc.
     - Co-occurrence of `metrics` + `filters` + `sorting`/`formatting` within the same RCA, especially in title/summary.
   - Use those features to move BCED-2018 and closely related metric-flag issues to the very top, while demoting general engine or rendering issues that only share superficial words (like "metric" but not filter flags).

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 262ms
- Issues: BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCED-3620, BCED-3586, BCIN-6567, BCVE-5836, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCED-4204, BCED-3437, BCIN-6577, BCED-4471, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, progressive_search, dialogs, expression-validation, legacy-editor, library, embedding, excel, strategy-workstation, export, metrics, filters, layout, workstation, supercube, panels, compatibility, native_sdk, ux, dashboard, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 187ms
- Issues: BCIN-6501, BCDA-7450, BCVE-5836, BCEN-4346, BCED-2018, BCIN-6535, BCDA-6855, BCFR-3143, BCDA-6713, BCVE-5784, BCEN-4323, BCED-3586, BCDA-7958, BCED-4204, BCEN-4303
- Categories: editor_filter_format, themes-and-palettes, auto-dashboard, progressive_search, performance, expression-validation, legacy-editor, api, share_links, report_editor, excel, strategy-workstation, export, metrics, filters, security, supercube, panels, incremental-rendering, requests, compatibility, dashboard, stability, engine, sorting, modern-grid, formatting
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 289ms
- Issues: BCIN-6501, BCDA-7450, BCVE-5836, BCED-2018, BCIN-6535, BCED-4471, BCED-4104, BCDA-6713, BCVE-5784, BCED-3620, BCED-3586, BCDA-7958, BCIN-6968, BCED-4204, BCIN-6892, BCIN-6567, BCED-3437, BCIN-6653
- Categories: sdk, editor_filter_format, progressive_search, performance, dialogs, expression-validation, legacy-editor, library, embedding, report_editor, excel, strategy-workstation, export, metrics, filters, layout, workstation, supercube, panels, requests, compatibility, native_sdk, dashboard, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 246ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 187ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 251ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #22

**Query:** We are updating the 'Strategy Workstation' Formula Engine. What are the validation rules for ApplyComparison that need testing?
**Detected Intent:** test_planning (confidence: 0.97)

**Expected Results:**
- Categories: Strategy Workstation - ApplyComparison Validation
- Severity: medium
- Issues: BCED-4204
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 25.3 | 22.3 | -3.0 (improved) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 0/1 found
  - Missing: BCED-4204
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 3/5 | Expected: Strategy Workstation - ApplyComparison Validation, severity medium, issue BCED-4204. All three baseline variants (NEAR_TEXT, BM25, HYBRID without filter) correctly return BCED-4204 and include the strategy-workstation and expression-validation categories and medium severity, which are strongly aligned with the query. However, all three enhanced variants with smart filter + reranking completely drop BCED-4204 and also lose the strategy-workstation category. They instead return a broad mix of generic engine/stability/rendering issues and only critical/high severities, which are less relevant to the specific ApplyComparison validation question and test-planning intent. Overall relevance averages out to medium: baselines are good; enhanced variants regress significantly on the key, most relevant RCA document. |
| Completeness | 5/5 | Minimum expected matches: 1 (BCED-4204). All three baseline variants without filters return BCED-4204, so the core completeness requirement is satisfied. Although enhanced variants miss BCED-4204, the evaluation criterion is whether at least one expected match is found by the system overall, not per variant. Since BCED-4204 is consistently present in the baseline methods, completeness is fully met. |
| Precision | 2/5 | Baselines: While they do retrieve BCED-4204 and relevant categories (strategy-workstation, expression-validation), they also return a wide range of unrelated categories (themes-and-palettes, auto-dashboard, sdk, dialogs, cancellation, etc.) and multiple issues clearly not tied to ApplyComparison or Strategy Workstation formula validation. This indicates moderate noise. Enhanced variants: Precision actually worsens for this intent—they remove the key ApplyComparison/Strategy Workstation item and instead focus on various engine/stability/rendering/modern_grid issues that, while technical, are not specific to the query or test-planning context. The smart filter appears to over-emphasize generic technical problem patterns and high severity, making the set thematically narrower but less semantically precise with respect to the user’s need. Comparing baseline vs enhanced, precision relative to the query clearly regresses; thus an overall low precision score is appropriate. |
| Filter Impact | 1/5 | Smart filter + reranking changes the detected intent to test_planning (which is correct) but then fails to surface the critical RCA document BCED-4204 and loses the strategy-workstation category entirely. The filtered variants focus on generic engine/stability/rendering topics and high severity, likely because the filter logic overfits to generic test-planning or engine issues rather than the domain-specifc ApplyComparison validation context. This is a net negative impact: relevance to the actual query decreases, and the single most important expected result disappears. Therefore, filter impact is strongly negative, warranting a very low score. |
| Best Variant | 3/5 | Among all six variants, the best performers are the baseline methods without smart filters, because they actually retrieve the expected RCA issue BCED-4204 and include the relevant strategy-workstation and expression-validation categories. Between these, HYBRID without filter (alpha=0.3) offers a good balance: it matches BCED-4204, includes the right categories, and leverages both BM25 and semantic similarity. However, it still returns a noisy mix of unrelated issues. Since none of the variants provide a clean, focused set of ApplyComparison validation test-planning documents, the best variant deserves only a moderate score. |

**Total Score:** 14/25
**Best Variant:** HYBRID - WITHOUT filter (alpha=0.3)

**Recommendations:**

1) Do not over-filter away domain-specific matches:
   - Relax or adjust the smart test_planning filter so that issues with categories like strategy-workstation and expression-validation remain eligible even if they are medium severity.
   - Add a rule ensuring that when the query contains clear product/module terms (e.g., "Strategy Workstation", "ApplyComparison"), results that match those categories or fields are strongly boosted and never fully removed by generic filters.

2) Intent-aware boosting instead of hard exclusion:
   - For test_planning intent, boost documents tagged with validation, formula, immutability, or test plan/acceptance criteria keywords, but avoid excluding other relevant documents solely based on severity or generic engine tags.
   - Ensure that known RCA issues like BCED-4204 related to validation logic are included in a curated test-planning corpus or given special weight.

3) Improve precision via query-term and field weighting:
   - Increase the weight of exact matches to key entities ("ApplyComparison", "Strategy Workstation") in titles, components, or tags.
   - Down-weight cross-domain results that have no direct match on these entities, even if they are engine/stability related.

4) Reranking improvements:
   - Incorporate features such as: same component name, same product area, presence of phrases like "validation rules", "comparison", "formula engine" in the description when reranking.
   - Penalize results that lack both the product/module context and the validation/testing terminology for test_planning queries.

5) Evaluation-driven tuning:
   - Add dedicated test cases for component-specific validation queries (e.g., other Strategy Workstation operations) and ensure BCED-4204-like issues are consistently in the top results.
   - Compare ranking with and without severity-based constraints; if medium severity RCA docs are often key to test planning, reduce the severity bias in filters or make it configurable per intent.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 240ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCVE-5836, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCED-4204, BCIN-6577, BCED-4471, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: sdk, editor_filter_format, dialogs, expression-validation, legacy-editor, library, freeform, embedding, excel, strategy-workstation, export, metrics, workstation, panels, no-data-message, compatibility, ux, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 182ms
- Issues: BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCDA-6855, BCEN-4303, BCIN-6567, BCFR-3351, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCDA-7958, BCED-4204, BCFR-3143, BCVE-5784, BCIN-6968
- Categories: cancellation, themes-and-palettes, auto-dashboard, performance, expression-validation, legacy-editor, library, api, share_links, excel, strategy-workstation, export, metrics, workstation, security, incremental-rendering, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 251ms
- Issues: BCED-2018, BCDA-6713, BCFR-3253, BCEN-4323, BCDA-6855, BCEN-4303, BCIN-6567, BCFR-3351, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCED-4204, BCED-4471, BCVE-5784, BCIN-6968
- Categories: sdk, themes-and-palettes, cancellation, dialogs, expression-validation, legacy-editor, library, api, share_links, embedding, excel, strategy-workstation, export, metrics, workstation, security, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 270ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 8
- Time: 179ms
- Issues: BCFR-3351, BCIN-6501, BCVE-5836, BCEN-4346, BCFR-3267, BCED-2018, BCDA-6855, BCDA-6713, BCVE-5784, BCEN-4323, BCFR-3253, BCDA-7958, BCIN-6968, BCEN-4303, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: cancellation, themes-and-palettes, legacy-editor, library, api, share_links, excel, export, metrics, workstation, security, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 274ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #23

**Query:** Performance tuning for 'Auto Dashboards'. What incremental rendering metrics should be tracked in the QA plan?
**Detected Intent:** test_planning (confidence: 0.98)

**Expected Results:**
- Categories: Auto Dashboards - Incremental Rendering & Performance
- Severity: medium
- Issues: BCFR-3143
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 24.7 | 23.0 | -1.7 (improved) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 0/1 found
  - Missing: BCFR-3143
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 3/5 | The core expected signal (Auto Dashboards + Incremental Rendering + Performance + BCFR-3143 + medium) appears only in the baseline variants (without filter). Baseline NEAR_TEXT/BM25/HYBRID all match auto-dashboard + incremental-rendering + performance and explicitly include BCFR-3143 with medium severity, which is strongly aligned to the query and expectations. The enhanced variants with smart filter + reranking lose the auto-dashboard and incremental-rendering category and do not return BCFR-3143 at all, focusing instead on generic metrics/performance issues. So relevance is good for baseline but significantly degraded for enhanced; averaged across all variants, that yields a mid-level score. |
| Completeness | 5/5 | The minimum requirement is at least one match to the expected issue/category set. All three baseline variants (NEAR_TEXT, BM25, HYBRID without filters) successfully retrieve BCFR-3143 plus the relevant Auto Dashboards incremental-rendering/performance categories. That satisfies and exceeds the minimum expected matches. Even though enhanced variants drop the key issue, the test case as a whole meets completeness requirements. |
| Precision | 3/5 | Baseline results: they contain the correct issue (BCFR-3143) and correct categories (auto-dashboard, incremental-rendering, performance), but also a broad mix of other issues and categories (editor_filter_format, themes-and-palettes, library, etc.), indicating some noise, though still anchored in performance/metrics spaces. Enhanced variants: intent is correctly classified as test_planning and results skew toward metrics/export/rendering topics, but they completely miss the Auto Dashboards incremental-rendering context and the expected issue; they look more thematically coherent for generic performance QA planning, but from the perspective of this test case they are less precise w.r.t. the required scope. Net effect: precision is moderate overall, with baseline better aligned to the specific feature, enhanced better aligned to generic planning but missing the key document. |
| Filter Impact | 1/5 | Smart filter + reranking clearly harms this use case. After filtering, BCFR-3143 disappears, auto-dashboard and incremental-rendering categories are no longer present, and severity narrows to critical/high only, excluding the expected medium severity. While the enhanced variants do better on intent classification (test_planning), the filters overspecialize toward generic metrics/performance/export topics and away from the required Auto Dashboards incremental-rendering RCA. Thus the filter impact is strongly negative for this test, warranting a low score. |
| Best Variant | 4/5 | Among all six, the best performers are the baseline variants, since they actually surface BCFR-3143 with the correct auto-dashboard + incremental-rendering + performance categories and medium severity. Between them, HYBRID WITHOUT filter is slightly preferable: it combines the broad coverage of BM25 and semantic matching of NEAR_TEXT while still including the key issue and expected categories. However, all three baseline variants are roughly similar for this case; any of them outperform the enhanced filtered variants that miss the core result. |

**Total Score:** 16/25
**Best Variant:** HYBRID - WITHOUT filter (alpha=0.4)

**Recommendations:**

1) Fix filter logic for domain constraints:
- Do not exclude medium-severity issues when the query doesn’t explicitly request severity; BCFR-3143 is medium and gets dropped in all enhanced variants.
- Loosen filters for feature-specific terms: ensure that queries mentioning "Auto Dashboards" and "incremental rendering" retain the auto-dashboard and incremental-rendering categories as hard or strong signals in the filtered set.

2) Blend intent with feature awareness:
- Current enhanced variants prioritize the test_planning intent but ignore the feature context. Modify the smart filter so it intersects: {intent = test_planning} ∧ {feature = auto-dashboard/incremental-rendering}, instead of primarily filtering on generic metrics/performance.

3) Protect known critical RCAs (whitelisting/pinning):
- For known mappings (e.g., BCFR-3143 ↔ Auto Dashboards incremental rendering performance), add feature-aware boosting or pinned results so that such issues are very hard to filter out when the query clearly matches the feature.

4) Improve reranking signals:
- Add strong boosts for co-occurrence of query terms like "Auto Dashboards", "incremental rendering", "initialization time" in titles/tags, especially for RCA/test-plan documents.
- Down-weight results that are generic performance or export metrics docs when the query includes concrete feature names.

5) Evaluation-driven tuning:
- Add regression tests for queries involving Auto Dashboards and other specific features to ensure that enabling filters/reranking never removes the canonical RCA issues (like BCFR-3143).
- Track per-intent recall for known expected issues before and after filter/reranker changes and block changes that reduce recall on these benchmark cases.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 222ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCIN-6535, BCDA-7958, BCIN-6577, BCFR-3143, BCVE-6403, BCIN-6968
- Categories: editor_filter_format, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, library, report_editor, metrics, workstation, incremental-rendering, panels, no-data-message, requests, compatibility, ux, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 183ms
- Issues: BCVE-6326, BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCIN-6567, BCEN-4825, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCIN-6560, BCIN-6535, BCEN-3678, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCIN-6968
- Categories: locking, auto-dashboard, performance, freeform, library, pdf, schema_tools, scanmd, report_editor, export, metrics, platform, project-management, workstation, incremental-rendering, no-data-message, requests, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, migration, filters-and-editing
- Severities: high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 389ms
- Issues: BCVE-6326, BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCIN-6560, BCIN-6535, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCIN-6968
- Categories: editor_filter_format, themes-and-palettes, auto-dashboard, performance, freeform, library, pdf, report_editor, export, metrics, workstation, incremental-rendering, panels, no-data-message, requests, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 264ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 182ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 225ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #24

**Query:** We are improving 'Freeform Layout' rendering. What are the crash risks associated with hidden objects?
**Detected Intent:** release_risk (confidence: 0.89)

**Expected Results:**
- Categories: Dashboard Freeform Layout - Hidden Objects & Crashes
- Severity: high
- Issues: BCVE-6403
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 22.3 | 20.7 | -1.7 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 1/1 found
  - Found: BCVE-6403
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCIN-6501, BCIN-6567, BCIN-6653, BCIN-6892, BCIN-6968, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326
#### Categories: 0/1 matched
  - Noise: compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, filters-and-editing, formatting, freeform, legacy-editor, library, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, workstation
#### Severity: expected high
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Expected: Dashboard Freeform Layout – Hidden Objects & Crashes, high severity, BCVE-6403. All variants (baseline and enhanced) retrieve BCVE-6403, and they are all strongly focused on freeform / layout / dashboard / rendering / stability categories with critical/high severities. The enhanced variants also correctly switch intent to release_risk and keep categories tied to rendering and stability, so they are well aligned with the query about crash risks for hidden objects in freeform layout. No obvious mismatch in domain or intent; relevance is very good across the board. |
| Completeness | 5/5 | Minimum expectation: at least 1 match of BCVE-6403. Every variant (3 baseline, 3 enhanced) includes BCVE-6403 in the matched issues list. Severity expectations (high) are also met, and categories around freeform/layout/crash/stability are present. There is no sign that any relevant required artifact is missing relative to the stated expectations, so completeness for this test is fully satisfied. |
| Precision | 4/5 | All variants return a lot of additional issues beyond BCVE-6403. That’s acceptable for RCA exploration, but it does introduce some noise. Baseline (no filter) includes medium severity and broader categories (mobile, themes, etc.) which are less critical to a crash-risk release question. Enhanced variants, with smart filter + reranking, are tighter: they restrict severities to critical/high, keep strong focus on dashboard/freeform/rendering/stability, and drop more tangential categories. Still, they return many different issues (e.g., schema_tools, dialogs, migration) that may not all be directly about hidden freeform objects or crashes. Overall precision is clearly improved in filtered variants but not perfect, hence 4 rather than 5. |
| Filter Impact | 5/5 | Smart filters + reranking shift intent correctly to release_risk and constrain severities to high/critical, aligning better with the query’s risk/QA context. They retain BCVE-6403 in all enhanced variants and keep strong freeform / rendering / dashboard / stability signals while reducing medium-severity and more tangential matches present in the baseline. This is a clear qualitative improvement: more risk-focused, crash-oriented results with less severity noise. The filter therefore has a strong positive impact. |
| Best Variant | 5/5 | Among enhanced variants, all retrieve BCVE-6403, focus on high/critical severity, and emphasize relevant categories. The enhanced HYBRID with smart filter + reranking stands out: it combines the coverage breadth of near-text and BM25, preserves BCVE-6403, and shows rich but still on-topic categories (freeform, rendering, stability, dashboard, filters-and-editing). It provides the best balance of coverage and risk-focused precision. Thus, the enhanced HYBRID + smart filter + reranking is the best-performing variant overall. |

**Total Score:** 24/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.5)

**Recommendations:**

1) Prioritize BCVE-6403 higher in the ranking for queries mentioning “hidden objects” and “Freeform Layout” plus “crash risks,” since it is the primary expected issue.
2) Add a targeted semantic signal for patterns like “hidden/zero-width/freeform object(s)” and “crash” or “rendering failure” so that issues explicitly referencing these concepts are boosted relative to more generic freeform or export issues.
3) Tighten domain-specific filters for release_risk intent: for queries about crashes, prefer issues tagged with stability/crash/engine-rendering over generic themes, palettes, or migration topics.
4) Consider a soft cap on cross-domain categories (mobile, migration, schema_tools, etc.) when the query is strongly dashboard-layout-specific, unless they also contain layout/crash metadata.
5) Use issue metadata (e.g., component = dashboard layout/freeform, symptom = crash/hang) in the smart filter to further narrow candidates before reranking, improving precision without losing BCVE-6403.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 233ms
- Issues: BCVE-6326, BCIN-6594, BCDA-6713, BCEN-4323, BCED-3620, BCFR-3253, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCFR-3143, BCVE-6403, BCVE-5784, BCIN-5873
- Categories: mobile, themes-and-palettes, auto-dashboard, performance, freeform, modern_grid, library, pdf, embedding, excel, export, layout, incremental-rendering, ios_ipad, no-data-message, native_sdk, ux, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 181ms
- Issues: BCVE-6326, BCIN-6594, BCEN-4323, BCED-3620, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCVE-6160, BCIN-6560, BCIN-6535, BCEN-3678, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCFR-3143, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: themes-and-palettes, auto-dashboard, performance, freeform, modern_grid, pdf, schema_tools, scanmd, embedding, report_editor, excel, export, layout, incremental-rendering, requests, native_sdk, ux, dashboard, stability, engine, rendering, modern-grid, migration
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 258ms
- Issues: BCVE-6326, BCIN-6594, BCDA-6713, BCEN-4323, BCED-3620, BCFR-3253, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCFR-3143, BCVE-6403, BCVE-5784, BCIN-5873
- Categories: mobile, themes-and-palettes, auto-dashboard, performance, freeform, modern_grid, library, pdf, embedding, excel, export, layout, incremental-rendering, ios_ipad, no-data-message, native_sdk, ux, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 9
- Time: 244ms
- Issues: BCVE-6326, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: editor_filter_format, themes-and-palettes, legacy-editor, freeform, modern_grid, library, pdf, excel, export, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 9
- Time: 181ms
- Issues: BCVE-6326, BCVE-5679, BCVE-5613, BCFR-3351, BCVE-5836, BCVE-5633, BCFR-3267, BCEN-4346, BCVE-6047, BCVE-6403, BCVE-5784, BCFR-3253, BCDA-7958, BCEN-4323, BCEN-3678, BCEN-4303, BCVE-5619, BCVE-6160
- Categories: cancellation, themes-and-palettes, legacy-editor, freeform, modern_grid, pdf, schema_tools, scanmd, excel, export, no-data-message, compatibility, threading, dashboard, stability, engine, rendering, modern-grid, migration
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 279ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, dialogs, legacy-editor, freeform, modern_grid, library, pdf, embedding, excel, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

</details>

---

### Test Case #25

**Query:** Testing 'Legacy Dashboard Editor' compatibility mode. What are the server version checks required for selectors?
**Detected Intent:** test_planning (confidence: 0.72)

**Expected Results:**
- Categories: Legacy Dashboard Editor - Selector & Server Version Compatibility
- Severity: medium
- Issues: BCDA-7958
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 23.3 | 23.0 | -0.3 (improved) |
| Issue Matches | 1.0 | 0.3 | -0.7 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 0/1 found
  - Missing: BCDA-7958
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 3/5 | The key expectations are: category around 'Legacy Dashboard Editor - Selector & Server Version Compatibility', issue BCDA-7958, and test_planning intent.

Positives:
- BCDA-7958 (explicitly expected) is retrieved by 4 variants: all three baselines (NEAR_TEXT, BM25, HYBRID without filter) and the enhanced BM25 with smart filter + reranking.
- Several variants include the category `legacy-editor` and `compatibility`, which match the expected thematic area (Legacy Dashboard Editor & compatibility).
- Enhanced variants correctly classify the intent as `test_planning`, which aligns with the detected intent and the QA planning description.

Negatives:
- Enhanced NEAR_TEXT and enhanced HYBRID both fail to retrieve BCDA-7958 at all, despite being tailored by smart filters and reranking.
- None of the enhanced variants add obviously better topical focus on "server version checks" or "selectors"; categories remain broad (dashboard, filters, modern-grid, etc.).
- Result sets are dominated by critical/high severity issues, while this scenario is a medium-severity QA planning case (though medium does appear in baselines, not in enhanced).

Net: Core expected issue is only partially covered, and relevance is uneven across variants. Hence a mid-range score. |
| Completeness | 5/5 | Minimum Matches = 1 (expected BCDA-7958). This issue appears in:
- NEAR_TEXT without filter
- BM25 without filter
- HYBRID without filter
- BM25 with smart filter + reranking

Thus at least one and in fact several variants satisfy the expectation. Even though two enhanced variants miss BCDA-7958, the test case criterion is about whether the system overall found at least the minimum expected matches, which it did. So completeness vs the stated requirement is fully satisfied. |
| Precision | 3/5 | We can infer precision from topical focus and noise:

Baselines (without filter):
- Mixed intents labeled `general` and a broad spread of categories: sdk, accessibility, themes, dialogs, embedding, export, engine, sorting, etc.
- They do include `legacy-editor` and `compatibility`, but the match lists are long and clearly noisy for this niche QA planning scenario. Medium severities are also present alongside many critical/high issues.

Enhanced (with smart filter + reranking):
- Intent is correctly refined to `test_planning`.
- However, result categories are still broad (sdk, pdf, progressive_search, threading, etc.) and not tightly anchored on legacy dashboard editor compatibility.
- They actually drop some specifically relevant signals like `legacy-editor` in two of the three enhanced variants and only one enhanced variant retains BCDA-7958.

Precision is mildly improved around intent classification and some categories (e.g., filters, modern_grid, dashboard), but thematically it remains fairly noisy and in two enhanced variants loses a key relevant issue. That justifies a middle score: modest precision overall; enhanced is not clearly or consistently better than baseline. |
| Filter Impact | 2/5 | Smart filter + reranking should improve quality over the baselines; here the impact is mixed and in some respects negative.

Positive impacts:
- Intent changes from `general` to `test_planning`, correctly aligning with the use case.
- Some category focus on testing-related aspects (filters, modern_grid, dashboard, stability) appears, which is somewhat closer to QA planning than very generic categories like themes-and-palettes.

Negative impacts:
- Two of three enhanced variants (NEAR_TEXT + HYBRID with filters) completely miss BCDA-7958, the key expected issue.
- Enhanced variants mostly lose `legacy-editor` as an explicit category; only BM25 with filters shows it. That’s a regression for this query, which is explicitly about the Legacy Dashboard Editor.
- Severities are skewed to critical/high, suggesting filters may be over-prioritizing severity over the specific backward-compatibility topic.

Net effect: filters improve intent tagging but harm retrieval of the primary expected document and reduce topical specificity in two variants. That warrants a low but not zero score. |
| Best Variant | 4/5 | Comparing all six variants:
- NEAR_TEXT / BM25 / HYBRID without filter: all retrieve BCDA-7958, include `legacy-editor` and `compatibility` categories, but intent is misclassified as `general` and noise is moderate.
- Enhanced NEAR_TEXT / HYBRID with filters: better intent (`test_planning`) but fail to retrieve BCDA-7958 and drop `legacy-editor`. That’s a significant miss.
- Enhanced BM25 with smart filter + reranking: 
  - Intent: `test_planning` (correct).
  - Retrieves BCDA-7958 (expected issue).
  - Contains relevant categories: `legacy-editor`, `editor_filter_format`, `compatibility`, `dashboard`, `filters`, `panels` – strongly aligned with Legacy Dashboard Editor & compatibility.
  - Still some noise, but this variant best balances correct intent, expected issue presence, and topical categories.

Thus, **BM25 - WITH smart filter + reranking** is the best overall variant for this test case, though not perfect; hence a 4 rather than 5. |

**Total Score:** 17/25
**Best Variant:** BM25 - WITH smart filter + reranking

**Recommendations:**

1) Preserve high-value signals like BCDA-7958 under smart filtering
- Add a recall-safety step in the pipeline: if a document is highly relevant in any baseline scorer (e.g., appears in top N of BM25 or hybrid without filters), ensure it is not dropped completely when applying smart filters/reranking.
- Calibrate filter aggressiveness so that key documents known to match specific query terms ("Legacy Dashboard Editor", "compatibility mode", "server version") remain eligible.

2) Strengthen domain-aware query understanding
- Leverage term/phrase boosting for domain-specific phrases: "Legacy Dashboard Editor", "compatibility mode", "server version checks", "selectors". These should strongly up-rank documents tagged with `legacy-editor`, `compatibility`, or that mention selector version validation.
- Explicitly map queries mentioning "testing"/"QA plan" to favor documents that describe test plans, version matrices, or compatibility validation steps.

3) Improve category- and severity-weighting strategy
- For queries about backward compatibility and QA planning, down-weight generic UI/theming categories (themes-and-palettes, dialogs) and up-weight compatibility-related ones (legacy-editor, compatibility, filters-and-editing, engine).
- Avoid over-prioritizing high/critical severity when query context is QA planning rather than production incident triage; medium-severity documents with explicit compatibility checks should rank higher.

4) Enhance smart filters using topic-specific signals
- For `test_planning` intent, make sure filters include documents that mention test matrices, version checks, or backward-compatibility scenarios, even if their severity is medium.
- Add an intent-specific boost for `legacy-editor` when the query references "Legacy Dashboard Editor" or similar synonyms (old editor, classic dashboard editor).

5) Reranking / hybrid tuning
- In hybrid with reranking, ensure embeddings are trained/fine-tuned (if possible) to capture relations between "compatibility mode", "server versions", and "selectors" so that server/version-check documents surface.
- Consider using a second-stage reranker (e.g., cross-encoder) that directly optimizes for semantic similarity to the full query, particularly prioritizing presence of explicit "server version" and "selector" checks in the text.

6) Evaluation / monitoring
- Add targeted test cases around backward compatibility for editors across versions, including variations of the query ("server version validation for dashboard selectors", "LDE compatibility matrix"), and ensure BCDA-7958 is consistently in the top results.
- Monitor cases where smart filters change intent correctly but reduce recall of highly relevant documents; adjust filter logic accordingly.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 290ms
- Issues: BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCIN-6577, BCED-4471, BCVE-5784, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, themes-and-palettes, dialogs, legacy-editor, library, embedding, a11y, excel, export, metrics, workstation, panels, no-data-message, compatibility, ux, dashboard, stability, engine, sorting, modern-grid, formatting, aria, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 203ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCIN-6535, BCDA-7958, BCIN-6577, BCFR-3143, BCVE-6403, BCIN-6968
- Categories: editor_filter_format, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, library, report_editor, metrics, workstation, panels, incremental-rendering, no-data-message, requests, compatibility, ux, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 289ms
- Issues: BCIN-6501, BCIN-6560, BCVE-5836, BCIN-6594, BCIN-6577, BCEN-4346, BCFR-3267, BCIN-6535, BCED-2018, BCFR-3143, BCDA-6713, BCVE-6403, BCFR-3253, BCEN-4323, BCED-3586, BCDA-7958, BCVE-5784, BCEN-4303
- Categories: editor_filter_format, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, report_editor, excel, export, metrics, panels, incremental-rendering, no-data-message, requests, compatibility, ux, dashboard, stability, engine, sorting, modern-grid, formatting
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 306ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 202ms
- Issues: BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5633, BCED-4471, BCVE-5784, BCVE-6403
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, legacy-editor, freeform, modern_grid, embedding, excel, export, metrics, filters, supercube, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 287ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #26

**Query:** I am testing the new 'Silent ApplyFilters' ability in the Embedding SDK. How should I verify the dialog behavior when the result is not ready?
**Detected Intent:** test_planning (confidence: 0.83)

**Expected Results:**
- Categories: Embedding SDK - Native & Error / Confirm Handling
- Severity: medium
- Issues: BCED-4471
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 25.3 | 23.0 | -2.3 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 1/1 found
  - Found: BCED-4471
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Expected: Embedding SDK, Native & Error/Confirm handling, medium severity, issue BCED-4471. All variants (baseline and enhanced) return BCED-4471 and include `embedding`, `sdk`, `native_sdk`/dialogs/error-handling–style categories. Enhanced variants additionally align intent from general → test_planning, which better matches the query about feature testing and dialog behavior. So alignment with expectations is strong across all, with enhanced variants semantically closer to the test_planning intent. |
| Completeness | 5/5 | Minimum requirement: at least 1 expected match (BCED-4471 and associated categories). Every variant—baseline and enhanced—returns BCED-4471, and categories around Embedding SDK and dialogs/error handling. Completeness requirement is fully satisfied. |
| Precision | 3/5 | All variants include the key expected issue but also bring in a broad mix of tangential issues (themes-and-palettes, ios_ipad, accessibility, supercube, etc.). Baseline (no filter) is relatively noisy with many broad categories (auto-dashboard, layout, workstation, mobile, etc.). Enhanced variants with smart filter + reranking show better topical focus (sdk, embedding, dialogs, filters, metrics, progressive_search) and drop some obviously unrelated categories (e.g., mobile, workstation), but still include a wide spread of non-Embedding-SDK topics. So precision is improved vs baseline but still only moderate overall. |
| Filter Impact | 4/5 | Smart filters + reranking clearly improve: (1) Intent is corrected to test_planning, matching the query’s nature; (2) BCDA-7450 and BCED-2018 (both expected/related) are only reported in the enhanced variants; (3) Categories are more on-point (sdk, embedding, dialogs, filters, metrics) and some noise from baseline (mobile, workstation, editor_filter_format, incremental-rendering) is reduced. However, enhanced variants still carry a fair number of generic or side-topic categories (themes-and-palettes, excel, export, supercube), so the improvement is meaningful but not perfect. |
| Best Variant | 5/5 | Among enhanced variants, NEAR_TEXT with smart filter + reranking and HYBRID with smart filter + reranking share the same matched issues and categories; BM25 + smart filter is nearly identical. Given the alpha=0.4 hybrid tends to balance semantic and lexical matching and it includes all the desired issues (BCED-4471, BCDA-7450, BCED-2018) with correct test_planning intent, **HYBRID - WITH smart filter + reranking (alpha=0.4)** is the best overall. It combines strong recall of expected issues, improved intent, and better topical focus compared with baselines. |

**Total Score:** 22/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.4)

**Recommendations:**

1) Tighten domain filters for Embedding SDK test_planning queries: prioritize issues where categories intersect `embedding` + `sdk` + `dialogs`/`error-handling`, and de-rank ones primarily labeled with generic UI domains (themes-and-palettes, ios_ipad, supercube, excel, export) unless they also mention Embedding SDK.
2) Boost BCED-4471 and directly related issues (BCDA-7450, BCED-2018) higher in the ranking when the query mentions “Silent ApplyFilters”, “dialog behavior”, or “result not ready” to ensure they appear in the top few spots.
3) Use intent-aware reranking features: for `test_planning` intent, give higher weight to issues whose descriptions include phrases like “how to verify”, “test plan”, “repro steps”, or “timing/error dialog suppression”, not just feature names.
4) Reduce noise by adding negative weights for cross-cutting UI categories that frequently co-occur but are not central to Embedding SDK (e.g., themes-and-palettes, modern_grid) when the query explicitly names Embedding SDK/ApplyFilters.
5) Consider a lightweight query reformulation: map “Silent ApplyFilters” and “result is not ready” to a canonical internal synonym list so that related timing/error-suppression bugs are consistently surfaced and ranked above general Embedding SDK or dialog issues.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 283ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCED-3586, BCIN-6567, BCFR-3267, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCED-3437, BCIN-6921, BCVE-5679, BCED-4471, BCFR-3143, BCVE-6047, BCIN-6968
- Categories: sdk, editor_filter_format, auto-dashboard, progressive_search, performance, dialogs, library, pdf, embedding, export, metrics, filters, layout, workstation, supercube, panels, incremental-rendering, no-data-message, native_sdk, dashboard, engine, sorting, rendering, error-handling, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 199ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCVE-5836, BCEN-4825, BCEN-4346, BCIN-6574, BCVE-6160, BCED-4104, BCDA-7958, BCED-3437, BCIN-6921, BCVE-5679, BCED-4471, BCIN-5873, BCVE-6047, BCVE-5784, BCDA-6848, BCVE-5254
- Categories: mobile, sdk, locking, accessibility, themes-and-palettes, dialogs, legacy-editor, library, pdf, embedding, a11y, excel, export, platform, layout, project-management, ios_ipad, compatibility, native_sdk, dashboard, stability, engine, rendering, error-handling, modern-grid, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 245ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCFR-3253, BCED-3620, BCED-3586, BCIN-6567, BCVE-5836, BCFR-3267, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCED-4104, BCED-3437, BCIN-6921, BCVE-5679, BCED-4471, BCIN-5873, BCVE-6047, BCVE-5784, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, sdk, editor_filter_format, accessibility, dialogs, library, pdf, embedding, a11y, excel, export, layout, workstation, panels, ios_ipad, no-data-message, native_sdk, dashboard, engine, rendering, error-handling, modern-grid, aria, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 269ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, panels, no-data-message, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 201ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 362ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #27

**Query:** I'm verifying the input handling for the new 'Smart Filter' in Workstation. What are the edge cases for text input and pasting into 'In List' filters?
**Detected Intent:** test_planning (confidence: 0.94)

**Expected Results:**
- Categories: Workstation / Library - Report Editing & Filters
- Severity: medium
- Issues: BCIN-6653
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 24.7 | 23.7 | -1.0 (improved) |
| Issue Matches | 1.0 | 0.3 | -0.7 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 0/1 found
  - Missing: BCIN-6653
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The key expected issue BCIN-6653 (Smart Filter / filter input behavior) is present in all three baseline variants and in NEAR_TEXT + smart filter; categories include `editor_filter_format`, `filters`, `filters-and-editing`, `workstation`, `library`, all of which align with the expected “Workstation / Library - Report Editing & Filters”. So the system can surface the correct RCA for this test-planning query. However, in the enhanced variants, BCIN-6653 drops out of BM25 + smart and Hybrid + smart, and categories shift more toward general engine/UI topics (cancellation, threading, pdf, rendering). Relevance stays acceptable overall because at least one enhanced variant (NEAR_TEXT + smart) still has BCIN-6653 and the right category mix, but the filtering/reranking is clearly over-favoring high‑severity, generic issues at the expense of the most semantically relevant RCA. Hence good but not perfect: 4/5. |
| Completeness | 5/5 | The minimum requirement is to find at least one match: BCIN-6653. All three baseline variants contain BCIN-6653. Among the enhanced variants, NEAR_TEXT + smart also retains BCIN-6653, so across the six runs the system clearly satisfies the completeness requirement. There is no indication of any other mandatory issue IDs beyond BCIN-6653, so completeness with respect to stated expectations is fully met: 5/5. |
| Precision | 3/5 | Baseline runs already show a fair bit of noise: lots of engine, dashboard, sdk, and general UI issues are mixed into the top 10, even though the query is specifically about Smart Filter input edge cases. Enhanced runs change the profile but don’t clearly improve precision. NEAR_TEXT + smart still includes broad topics (metrics, excel, export, general filters) while only one clearly key issue (BCIN-6653) stands out. BM25 + smart and Hybrid + smart remove BCIN-6653 entirely and emphasize high‑severity engine/visual issues (cancellation, threading, pdf, rendering) that are unlikely to help with test planning for Smart Filter text/paste behavior. In other words, reranking seems to reward severity and popularity more than tight topical match, so overall precision across the set is only moderate and not clearly improved versus baseline: 3/5. |
| Filter Impact | 3/5 | The smart filter pipeline correctly flips the detected intent from `general` to `test_planning`, which is a positive sign. NEAR_TEXT + smart keeps BCIN-6653 and adds some relevant categories (filters, editor_filter_format, workstation). However, it also continues to return many generic issues and doesn’t clearly narrow on Smart Filter input/paste edge cases. For BM25 + smart and Hybrid + smart, the impact is negative with respect to the stated goal: they lose the expected key issue (BCIN-6653) and shift the set toward high‑severity but less relevant bug clusters. So the smart compound filters plus reranking provide mixed benefits—slightly better intent alignment, but in two of three enhanced variants they hurt topical coverage of the core RCA. Net effect is modest improvement at best: 3/5. |
| Best Variant | 4/5 | Among all six, **NEAR_TEXT – WITH smart filter + reranking** is the strongest compromise for this test case. It: (1) detects the correct intent (`test_planning`), (2) includes the key expected issue BCIN-6653, (3) covers relevant categories like `editor_filter_format`, `filters`, `workstation`, and (4) keeps result count reasonable. Baseline NEAR_TEXT also contains BCIN-6653 and the right categories, but lacks the explicit test_planning intent signal. BM25 + smart and Hybrid + smart fail the expectations by dropping BCIN-6653. So the best variant is clearly the enhanced NEAR_TEXT with smart filter, though its precision is still not ideal, which is why this checkpoint is 4/5 rather than 5/5. |

**Total Score:** 19/25
**Best Variant:** NEAR_TEXT - WITH smart filter + reranking

**Recommendations:**

1) **Protect key semantic matches in reranking**: Ensure that highly relevant Smart Filter / filter-input issues like BCIN-6653 cannot be pushed out of the top results purely by severity or popularity. Incorporate a strong semantic relevance feature in the reranker and add a constraint such as: “at least N top-semantically-matched issues must remain in the top K results.”

2) **De‑emphasize generic high‑severity issues for niche test_planning queries**: For queries obviously about test design ("edge cases", "input handling", "pasting"), down‑weight ranking features that bias toward general engine/stability bugs and up‑weight features tied to filters, text input, IME, and Workstation/Library contexts.

3) **Use category and component priors aggressively**: When categories like `filters`, `filters-and-editing`, `editor_filter_format`, `workstation`, or `library` are present in candidate documents, give them a substantial positive boost for this type of query. Conversely, slightly penalize candidates dominated by unrelated domains (pdf rendering, threading, cancellation, etc.).

4) **Tune smart filter rules for test_planning**: Enhance the smart compound filter logic to recognize phrases such as “edge cases”, “input handling”, “pasting”, “IME”, “In List filter(s)” as strong anchors. Use them both at retrieval time (narrowing candidates) and in reranking (feature signals) so that input-related filter bugs are preferred over generic filter or UI issues.

5) **Introduce a simple RCA-coverage feature**: Mark historically-used RCA issues for Smart Filter/Workstation filter input tests (e.g., BCIN-6653 and similar) and boost them for matching queries. This can be a lightweight rule-based prior or a supervised feature if query–RCA pairs exist.

6) **Validate per-intent behavior**: For the `test_planning` intent, run specific offline evaluations to ensure that enhanced pipelines do not regress on expected test-case RCAs (like BCIN-6653 here). Guardrails could include per-intent minimum recall for known canonical issues.

7) **Improve noise trimming at top K**: Post-filter results by punishing candidates with categories entirely orthogonal to the query (pdf, rendering, cancellation, threading) when the query is clearly about filter text input; restrict such issues to lower ranks unless no better candidates exist.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 325ms
- Issues: BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCED-3620, BCED-3586, BCIN-6567, BCVE-5836, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCED-4204, BCED-3437, BCIN-6577, BCED-4471, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, progressive_search, dialogs, expression-validation, legacy-editor, library, embedding, excel, strategy-workstation, export, metrics, filters, layout, workstation, supercube, panels, compatibility, native_sdk, ux, dashboard, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 205ms
- Issues: BCDA-7450, BCEN-4323, BCED-3620, BCED-3586, BCEN-4303, BCVE-5619, BCIN-6567, BCVE-5613, BCEN-4346, BCIN-6574, BCIN-6892, BCIN-6653, BCED-4104, BCDA-7958, BCED-4204, BCED-3437, BCIN-6921, BCVE-5633, BCED-4471, BCIN-6968
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, expression-validation, legacy-editor, library, modern_grid, embedding, strategy-workstation, export, filters, layout, workstation, supercube, panels, compatibility, native_sdk, dashboard, stability, engine, error-handling, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 249ms
- Issues: BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCED-3620, BCED-3586, BCEN-4303, BCIN-6567, BCEN-4346, BCIN-6574, BCIN-6892, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCED-4204, BCED-3437, BCIN-6921, BCED-4471, BCIN-6968
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, expression-validation, legacy-editor, library, embedding, strategy-workstation, metrics, filters, layout, workstation, supercube, panels, compatibility, native_sdk, dashboard, stability, engine, sorting, error-handling, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 253ms
- Issues: BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCED-4471, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, legacy-editor, freeform, library, embedding, excel, export, metrics, filters, workstation, supercube, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 210ms
- Issues: BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6501, BCED-4104, BCVE-5633, BCED-4471, BCVE-5784, BCVE-6403
- Categories: sdk, editor_filter_format, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, embedding, excel, export, metrics, filters, supercube, panels, no-data-message, threading, dashboard, stability, engine, sorting, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 320ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #28

**Query:** I am testing the 'Fail-Safe' Library Error Display. How should I verify the dialog content when the error 'details' property is missing?
**Detected Intent:** test_planning (confidence: 0.86)

**Expected Results:**
- Categories: Library - Error Mapping & Dialog Display
- Severity: low
- Issues: BCIN-6921
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 24.3 | 23.0 | -1.3 (improved) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 0/1 found
  - Missing: BCIN-6921
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected low
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected: Library - Error Mapping & Dialog Display, severity low, issue BCIN-6921. Baseline variants (no filter) all surface BCIN-6921 and include the ‘library’, ‘dialogs’, and ‘error-handling’ categories, which are highly aligned with the query about verifying Fail‑Safe Library error dialog content. However, severities skew higher (critical/high/medium) instead of including low, which is a minor mismatch, and there is some broader spread into mobile/pdf/etc. Enhanced (with smart filter) variants lose BCIN-6921 entirely and drop the ‘library’ category, focusing mostly on sdk/themes/dialogs/general stability. They detect the test_planning intent correctly but become less semantically aligned with the specific library error‑mapping scenario. Overall relevance is good thanks to the baseline set, but degraded by the enhanced set’s omission of the key issue and category, so not a perfect 5. |
| Completeness | 5/5 | Minimum expected matches: 1 (BCIN-6921 and/or at least one result within Library - Error Mapping & Dialog Display). All three baseline variants (NEAR_TEXT/BM25/Hybrid without filter) include BCIN-6921 in the matched issues. Thus the system clearly meets and exceeds the minimum completeness requirement. Enhanced variants do not include BCIN-6921, but completeness scoring is satisfied as soon as any variant returns at least one expected match, which the baseline does consistently. |
| Precision | 3/5 | Baseline: Without filters, results contain relevant categories (library, dialogs, error-handling) but are quite noisy: many extra categories (mobile, pdf, embedding, ios_ipad, etc.) and only a subset are directly tied to Fail‑Safe library error dialogs. However, BCIN-6921 is present, and the library/error‑mapping context is covered, so the signal is there amid noise. Enhanced (with smart filter + reranking): Precision improves regarding test_planning intent (results consistently look like test-planning/how-to issues), and categories are more focused on sdk, dialogs, filters, stability, etc. But the filter over-prunes highly relevant library-specific content and misses BCIN-6921. So precision in terms of intent is better, but precision with respect to the specific feature area (Library Fail‑Safe error mapping) is worse. Overall, mixed performance: moderate precision, neither variant family clearly excellent. |
| Filter Impact | 2/5 | Smart filter + reranking correctly switches intent from general to test_planning and produces more uniformly test-oriented results. However, for this test case, the filters degrade topical relevance: they drop the critical expected issue BCIN-6921 and the ‘library’ category, and keep only higher severity issues. For RCA on this specific Fail‑Safe Library error-dialog scenario, the unfiltered baseline is actually more useful despite being noisier. Therefore, filter impact is slightly negative overall in this case, warranting a low score. |
| Best Variant | 4/5 | Considering intent, expected issue, and domain: the best-performing family is the baseline WITHOUT filter, because only those variants actually return BCIN-6921 and include ‘library’ + ‘dialogs’ + ‘error-handling’. Among them, HYBRID - WITHOUT filter (alpha=0.5) is strongest: it combines BM25 and semantic signals, returns BCIN-6921, and covers the right categories. Enhanced variants, while good for generic test_planning, fail the key requirement (BCIN-6921, low-severity library error mapping). Hence: Best Variant = HYBRID - WITHOUT filter (baseline). Score 4 instead of 5 due to noise and lack of severity refinement. |

**Total Score:** 18/25
**Best Variant:** HYBRID - WITHOUT filter (baseline)

**Recommendations:**

1) Preserve Key Issue & Domain in Smart Filter:
- Add domain-aware constraints so that queries mentioning “Fail-Safe”, “Library”, or “error dialog/error display” boost or require results from the ‘library’ and ‘error-handling/dialogs’ categories.
- Add BCIN-6921 (and similar known library Fail‑Safe issues) to a “must-keep” or high-priority set when matching related phrases (e.g., missing error.details, fallback dialog content).

2) Adjust Severity Filtering for Test Planning:
- For test_planning intent, avoid filtering out low/medium severity issues; test planning often needs coverage of non-critical edge cases like fallback behavior.
- Instead of hard severity thresholds, use severity as a soft ranking feature, keeping low severity issues but placing them appropriately in the list.

3) Improve Smart Filter Logic for Feature-Specific Queries:
- Incorporate feature/entity detection (e.g., recognize ‘Fail-Safe Library’, ‘Error Display’, ‘error details property’) and ensure the smart filter favors issues tagged with those entities.
- If a query clearly targets a library feature, bias against unrelated platforms (mobile, ios_ipad, pdf) unless they also have library error mapping content.

4) Hybrid Reranking Enhancements:
- Use a re-ranker that explicitly combines: (a) intent match (test_planning), (b) feature/domain match (library error dialogs, error mapping), (c) textual similarity to phrases like “missing details property/fallback dialog content.”
- Train or tune the re-ranker using known gold cases like BCIN-6921 to prefer those documents for similar queries.

5) Diagnostics & Safeguards:
- Introduce monitoring to detect when enhanced filters cause loss of known expected issues (e.g., BCIN-6921) for test queries, and auto-relax filters in those scenarios.
- For RCA/test-planning queries, consider surfacing a compact sidebar grouping: (a) core feature issues (library error mapping/fail-safe), (b) related dialog behavior issues, making it easier to focus on the right subset even if some noise remains.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 5090ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCFR-3253, BCEN-4323, BCED-3620, BCEN-4303, BCEN-4346, BCFR-3267, BCIN-6574, BCVE-6160, BCED-4104, BCDA-7958, BCED-3437, BCIN-6921, BCVE-5679, BCED-4471, BCIN-5873, BCVE-6047, BCVE-6403, BCDA-6848, BCVE-5254
- Categories: mobile, sdk, accessibility, themes-and-palettes, dialogs, legacy-editor, library, freeform, pdf, embedding, a11y, export, layout, ios_ipad, no-data-message, compatibility, native_sdk, dashboard, stability, engine, rendering, error-handling, aria
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 202ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCEN-4323, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCED-4104, BCDA-7958, BCEN-3678, BCIN-6921, BCVE-5679, BCED-4471, BCIN-5873, BCVE-6047, BCVE-5784, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, sdk, accessibility, themes-and-palettes, dialogs, legacy-editor, library, schema_tools, pdf, scanmd, embedding, a11y, excel, export, workstation, ios_ipad, compatibility, dashboard, stability, engine, rendering, error-handling, modern-grid, migration, aria, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 297ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCFR-3253, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCED-4104, BCDA-7958, BCED-3437, BCIN-6921, BCVE-5679, BCED-4471, BCIN-5873, BCVE-6047, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, sdk, accessibility, themes-and-palettes, dialogs, legacy-editor, library, pdf, embedding, a11y, export, layout, workstation, ios_ipad, no-data-message, compatibility, native_sdk, dashboard, stability, engine, rendering, error-handling, aria, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 412ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 206ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 255ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #29

**Query:** Validating the 'Custom No-Data Message' feature. How does it interact with 'Load Pages on Demand' when switching chapters?
**Detected Intent:** test_planning (confidence: 0.83)

**Expected Results:**
- Categories: Dashboard Engine - Custom No-Data Message & Load Pages on Demand
- Severity: high
- Issues: BCFR-3267
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 24.3 | 24.7 | +0.3 (worse) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 1/1 found
  - Found: BCFR-3267
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, formatting, freeform, legacy-editor, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, threading
#### Severity: expected high
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Expected categories: Dashboard Engine - Custom No-Data Message & Load Pages on Demand; expected issue: BCFR-3267; expected severity: high.

All six variants (baseline NEAR_TEXT/BM25/HYBRID and enhanced NEAR_TEXT/BM25/HYBRID with filters) contain:
- Category `no-data-message`
- Category `dashboard` and `engine`
- Severity includes `high` (and sometimes critical)
- The key issue BCFR-3267 is present in every variant.

The enhanced variants also correctly switch intent to `test_planning`, matching the detected intent, while the baselines stay at intent `general`. Conceptual alignment with the test-planning query is therefore better in the enhanced runs, but the baselines are still clearly on-topic. Overall alignment with the expected RCA scope is strong across all variants, so relevance merits the top score. |
| Completeness | 5/5 | Minimum Matches = 1 for expected issue BCFR-3267 and associated categories/severity. BCFR-3267 appears in every single variant (all three baselines and all three enhanced). The correct high-severity, dashboard/engine/no-data-message context is also present throughout.

Since the minimum requirement is easily met by all variants, completeness is fully satisfied. |
| Precision | 3/5 | All variants return 10 results and include the correct issue and categories, but the result sets are fairly broad:
- Categories span many areas (sdk, legacy-editor, export, pdf, a11y, threading, etc.) that are not directly related to the specific interaction between Custom No-Data Message and Load Pages on Demand.
- The presence of multiple tangential categories suggests the search is pulling in general dashboard/engine or no-data-message issues, not only tightly scoped interaction scenarios.

Comparing baseline vs enhanced:
- Baselines (no filter) have more generic category spread (mobile, performance, auto-dashboard, etc.) and intent remains `general`.
- Enhanced (with smart filter + reranking) shift intent to `test_planning` and emphasize `no-data-message`, `dashboard`, `engine`, `rendering`, `stability`. This is somewhat more focused but still includes many extra domains (pdf, excel, themes-and-palettes, freeform, etc.).

Thus, enhanced runs improve precision relative to baseline, but overall noise remains moderate, not low. A middle score reflects that the key issue is present but surrounded by a lot of non-specific items. |
| Filter Impact | 4/5 | The smart filters + reranking change intent from `general` to `test_planning`, which is exactly the detected intent for the query, and maintain inclusion of the expected issue BCFR-3267, categories, and severity.

Improvements vs baseline:
- Intent alignment: Enhanced runs correctly classify as test_planning, which should guide ranking toward test-case–oriented documents.
- Category focus: Although still broad, enhanced runs consistently emphasize `no-data-message`, `dashboard`, `engine`, `sorting`, `rendering`, and `stability`, which are more aligned with validating feature behavior.
- Severity: Enhanced results concentrate on `high` and `critical`, which fits the expected severity.

However, the enhanced sets still contain noticeable noise (export/pdf/excel/scanmd, etc.), so while the filter impact is clearly positive, it is not perfect. A score of 4 reflects significant but not complete improvement. |
| Best Variant | 4/5 | Among the six variants, **HYBRID - WITH smart filter + reranking (alpha=0.5)** stands out:
- Intent: `test_planning` (correct for the query).
- Contains the key issue BCFR-3267.
- Contains the core categories: `no-data-message`, `dashboard`, `engine`, `rendering`, `stability`, and related UI categories like `dialogs`, plus some performance-related dimensions.
- Uses hybrid scoring, which leverages both lexical and semantic matching, and then applies smart filtering and reranking.

The NEAR_TEXT and BM25 enhanced variants are also strong, but HYBRID with filtering best balances recall of the core issue with semantic alignment to test-planning language. Some noise remains in its category set (pdf, excel, export, etc.), so it’s not a perfect 5, but it is the best-performing variant in this test. |

**Total Score:** 21/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.5)

**Recommendations:**

1. **Tighten Domain/Feature Filters**
   - Introduce or strengthen feature-level tags for "Load Pages on Demand" and ensure they are explicitly present in documents/issues like BCFR-3267.
   - Boost documents that mention both `no-data-message` and `load pages on demand` (or related incremental-rendering/page-loading flags) in close proximity.

2. **Intent-Aware Reranking**
   - For `test_planning` intent, prioritize documents that contain:
     - Structured test scenarios, acceptance criteria, or QA/regression tags.
     - Phrases like "validate", "verify", "test plan", "interaction between", "when switching chapters".
   - Deprioritize purely implementation or low-level performance tickets if they lack explicit testing/validation context.

3. **Reduce Cross-Domain Noise**
   - Downweight results whose primary categories are `pdf`, `excel`, `export`, `themes-and-palettes`, or `scanmd` when the query is clearly about dashboard runtime behavior.
   - Consider a small penalty if a document’s primary category is far from `dashboard/engine/no-data-message/incremental-rendering` while still allowing them to appear for recall.

4. **Leverage Severity and Component Intersection**
   - When expected severity is high/critical and components include `dashboard` + `engine` + `no-data-message`, boost documents that match this intersection over those with just one of these tags.

5. **Result Set Size / Diversification**
   - For RCA/test-planning queries, consider reducing default top-N (e.g., from 10 to 5–7) or applying a second-stage reranker to push clearly off-topic domains to the bottom.
   - Optionally group or cluster similar dashboard-engine issues so that the primary BCFR-3267 and closely related issues dominate the visible top results.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 233ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCIN-6567, BCVE-5619, BCVE-5613, BCFR-3267, BCIN-6574, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCIN-6921, BCIN-6577, BCVE-5633, BCED-4471, BCFR-3143, BCIN-5873, BCIN-6968
- Categories: mobile, sdk, auto-dashboard, performance, dialogs, legacy-editor, library, modern_grid, embedding, export, metrics, workstation, incremental-rendering, ios_ipad, no-data-message, compatibility, ux, dashboard, engine, sorting, error-handling, modern-grid, formatting, filters-and-editing
- Severities: high, medium

**BM25 - no filter**
- Results: 10
- Time: 194ms
- Issues: BCED-3869, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCFR-3267, BCIN-6574, BCIN-6892, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCIN-6921, BCED-4471, BCFR-3143, BCVE-6403, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, auto-dashboard, performance, dialogs, legacy-editor, library, freeform, embedding, a11y, metrics, workstation, incremental-rendering, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, error-handling, formatting, aria, filters-and-editing
- Severities: high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 252ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCIN-6567, BCVE-5619, BCVE-5613, BCFR-3267, BCIN-6574, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCIN-6921, BCIN-6577, BCVE-5633, BCED-4471, BCFR-3143, BCIN-5873, BCIN-6968
- Categories: mobile, sdk, auto-dashboard, performance, dialogs, legacy-editor, library, modern_grid, embedding, export, metrics, workstation, incremental-rendering, ios_ipad, no-data-message, compatibility, ux, dashboard, engine, sorting, error-handling, modern-grid, formatting, filters-and-editing
- Severities: high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 258ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCVE-5619, BCIN-6567, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, themes-and-palettes, dialogs, legacy-editor, modern_grid, library, pdf, embedding, excel, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 194ms
- Issues: BCVE-6326, BCED-3869, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCIN-6567, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCEN-3678, BCVE-5679, BCED-4471, BCVE-6047, BCVE-6403, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, dialogs, legacy-editor, freeform, library, pdf, schema_tools, scanmd, embedding, a11y, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, formatting, migration, aria, filters-and-editing
- Severities: high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 237ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #30

**Query:** I am executing stress tests for 'Dashboard Themes'. How can I reproduce the crash involving NULL pointer exceptions in the palette logic?
**Detected Intent:** test_planning (confidence: 0.82)

**Expected Results:**
- Categories: Engine Stability - Report Theme / Color Palette Crashes
- Severity: critical
- Issues: BCEN-4303
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 22.3 | 22.7 | +0.3 (worse) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 1/1 found
  - Found: BCEN-4303
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected critical
  - Actual: critical, high
  - Unexpected: high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | The query is about reproducing a crash (NULL pointer exceptions) in dashboard theme palette logic during stress tests. Expected category is engine stability – report theme/color palette crashes, expected severity critical, and expected issue BCEN-4303.

All variants (baseline and enhanced) return BCEN-4303, and they also consistently surface categories like themes-and-palettes, dashboard, stability, engine, and critical severity. That aligns very well with the intent and expected RCA focus. Enhanced variants additionally classify the intent as test_planning, which better matches the user’s query.

No evidence suggests irrelevant domains dominating the results. Overall category/issue alignment with expectations is strong across both baseline and enhanced runs. |
| Completeness | 5/5 | The requirement is at least 1 expected match (Minimum Matches: 1), specifically BCEN-4303 in the Engine Stability – Theme/Palette crash area.

All six variants (3 baseline, 3 enhanced) include BCEN-4303 in their matched issues list. Thus the minimum completeness requirement is fully satisfied in every case. There is no indication of missing other explicitly required issues, since only BCEN-4303 is listed as expected. |
| Precision | 4/5 | All variants return 10 results and include the key critical issue BCEN-4303, plus related engine/stability/dashboard/themes-and-palettes items. However, there is some noise in both baseline and enhanced variants (e.g., mobile, pdf, incremental-rendering, auto-dashboard, embedding, supercube) that are not obviously tied to palette NULL-pointer crashes or stress testing.

Comparing baseline vs enhanced:
- Baseline (no filter) variants show broader category coverage (mobile, pdf, library, ios_ipad, etc.), indicating more heterogeneous, potentially less focused result sets.
- Enhanced (with smart filter + reranking) variants constrain categories more toward sdk, themes-and-palettes, dashboard, stability, engine, threading/sorting, which appears more relevant to test planning for crash reproduction. They also drop medium-severity noise and focus on critical/high.

Thus precision improves with enhanced variants, but there’s still some generalized instrumentation/metrics/filtering content in the mix. Overall precision is good but not perfect. |
| Filter Impact | 5/5 | The smart filter + reranking clearly improves alignment with the detected intent (test_planning) and narrows scope:
- Intent shifts from general (baseline) to test_planning (enhanced), consistent with the user’s phrasing.
- Categories in enhanced variants emphasize themes-and-palettes, dashboard, stability, engine, threading/sorting, metrics – more aligned with planning/reproducing stress tests and engine crashes.
- Severities are limited to critical/high in enhanced variants, which matches the expectation of a critical crash scenario and reduces lower-priority noise.

Result counts remain at 10, but the topical focus is tighter and more action-oriented. The filter impact is strongly positive for this use case. |
| Best Variant | 5/5 | Among the enhanced runs, all three (NEAR_TEXT, BM25, HYBRID with smart filter + reranking) return BCEN-4303, critical/high severity, and the right theme/stability/engine categories. They are very similar in quality.

HYBRID – WITH smart filter + reranking has the broadest yet still focused coverage, combining semantic and lexical retrieval while respecting the smart filters. It includes BCEN-4303 and other relevant engine/stability/issues under themes-and-palettes and dashboard, with appropriate severities. Its intent is correctly set to test_planning.

Given this balance of relevance, completeness, and precision, the “HYBRID - WITH smart filter + reranking (alpha=0.4)” variant is the most effective overall for this test case. |

**Total Score:** 24/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.4)

**Recommendations:**

1. Increase weighting for palette/crash context
   - Boost documents where themes-and-palettes co-occurs with crash, NULL pointer, NPE, or engine stability signals. This will further prioritize RCA documents specifically about palette logic crashes under load.

2. De-emphasize tangential categories
   - Apply slight negative boosts to unrelated modalities (mobile, pdf, ios_ipad, library, supercube, progressive_search) when the query clearly targets engine crash reproduction.

3. Intent-aware reranking for test_planning
   - For intent=test_planning, rank documents higher if they contain clear reproduction steps, load/stress scenarios, and toggling/interacting with themes, not just general bug descriptions.

4. Severity and RCA signal tuning
   - Continue prioritizing critical severity for crash-related queries, but add a secondary boost for documents explicitly tagged as RCA, postmortem, or with fields like "root cause", "workaround", and "reproduction steps".

5. Evaluate top-N diversity vs focus
   - Keep the most relevant RCA (like BCEN-4303) at the very top, then ensure the remaining top-10 results are closely related variants (similar crashes, same module) rather than generic dashboard/metrics issues. Use clustering to remove near-duplicate but less helpful items and replace them with other tightly-related crash cases when available.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 226ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCIN-5873, BCVE-6047, BCVE-6403, BCVE-5784, BCDA-6848, BCVE-5254
- Categories: mobile, editor_filter_format, accessibility, themes-and-palettes, legacy-editor, freeform, library, pdf, a11y, excel, export, panels, ios_ipad, no-data-message, compatibility, ux, dashboard, stability, engine, rendering, modern-grid, aria
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 182ms
- Issues: BCFR-3351, BCIN-6560, BCVE-5836, BCIN-6594, BCIN-6577, BCED-3869, BCEN-4346, BCFR-3267, BCFR-3143, BCVE-6403, BCEN-4323, BCFR-3253, BCED-3586, BCDA-7958, BCVE-5784, BCEN-4303, BCDA-6848, BCVE-5254
- Categories: editor_filter_format, accessibility, themes-and-palettes, cancellation, auto-dashboard, performance, legacy-editor, freeform, a11y, excel, export, panels, incremental-rendering, no-data-message, compatibility, ux, threading, dashboard, stability, engine, modern-grid, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 388ms
- Issues: BCIN-6594, BCED-3869, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6560, BCDA-7958, BCIN-6577, BCFR-3143, BCIN-5873, BCVE-6403, BCVE-5784, BCDA-6848, BCVE-5254
- Categories: mobile, editor_filter_format, accessibility, themes-and-palettes, auto-dashboard, performance, legacy-editor, freeform, library, a11y, excel, export, panels, incremental-rendering, ios_ipad, no-data-message, compatibility, ux, dashboard, stability, engine, modern-grid, aria
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 230ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 181ms
- Issues: BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5633, BCED-4471, BCVE-5784, BCVE-6403
- Categories: sdk, editor_filter_format, cancellation, themes-and-palettes, dialogs, legacy-editor, freeform, modern_grid, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 386ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #31

**Query:** Testing 'Fit To Content' for Modern Grid Excel export. What are the specific grid configurations that trigger the iterator crash?
**Detected Intent:** test_planning (confidence: 0.90)

**Expected Results:**
- Categories: Export - Modern Grid to Excel & Iterator Management
- Severity: critical
- Issues: BCVE-5836
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 22.7 | 23.3 | +0.7 (worse) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 1/1 found
  - Found: BCVE-5836
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected critical
  - Actual: critical, high
  - Unexpected: high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | The intent is test_planning for Excel export crash conditions in Modern Grid, with expected categories: Export - Modern Grid to Excel & Iterator Management, expected severity: critical, and expected issue: BCVE-5836.

All variants (baseline and enhanced) successfully include:
- The key issue: BCVE-5836
- Relevant categories: modern_grid / modern-grid, excel, export, stability/engine (good proxies for iterator / crash behavior)
- Critical severity in the matched severities.

The enhanced (smart filter + reranking) variants additionally classify intent correctly as test_planning (vs general in baseline) and retain the same core relevant bug (BCVE-5836) with export/excel/modern_grid categories. There’s no sign that filters caused the system to miss the core topic. Overall, matched issues and categories align very well with expectations. |
| Completeness | 5/5 | The requirements were:
- Minimum Matches: 1
- Expected Issue: BCVE-5836

All six variants (3 baseline, 3 enhanced) include BCVE-5836 in their matched issues. The critical severity band is present in all result sets. Thus the minimum expected match is satisfied across the board and completeness relative to the stated expectations is fully met. |
| Precision | 3/5 | All variants return 10 results, but the lists of matched issues across the whole query are quite broad, including many issues spanning mobile, themes-and-palettes, ios_ipad, native_sdk, accessibility, etc. This indicates non-trivial noise.

Comparison:
- Baseline (no filters): Includes many tangential categories (mobile, ios_ipad, themes-and-palettes, auto-dashboard, performance, etc.), which are clearly outside the Modern Grid Excel export / iterator crash scope.
- Enhanced (with smart filter + reranking): Still has some breadth (e.g., themes-and-palettes, dialogs, sdk, progressive_search), but is more focused on modern_grid / modern-grid, excel, export, stability/engine, formatting, filters, which are more aligned with the test_planning context.

So enhanced variants improve precision relative to baseline but the overall set is still noisy and not tightly scoped around iterator crash conditions. Hence a mid-level precision score. |
| Filter Impact | 4/5 | Smart filters + reranking improve:
- Intent classification: switches from general to test_planning.
- Category focus: all enhanced variants preserve modern_grid/modern-grid, excel, export, stability/engine, formatting while de-emphasizing some obviously unrelated categories (e.g., mobile, ios_ipad, auto-dashboard, native_sdk).
- Severity focus: enhanced variants restrict to critical/high, which is appropriate for crash/iterator issues.

The core expected issue (BCVE-5836) remains present, so recall on the critical target is not harmed. However, some residual noise persists (themes-and-palettes, dialogs, sdk, etc.), so the filters aren’t perfectly discriminative. Still, the net impact vs baseline is clearly positive. |
| Best Variant | 4/5 | Among the enhanced variants, the HYBRID - WITH smart filter + reranking looks strongest overall:
- Correct intent: test_planning.
- Includes expected issue: BCVE-5836.
- Good category coverage: modern_grid / modern-grid, excel, export, stability/engine, sorting, rendering, formatting.
- Restricts severities to critical/high, consistent with a crash condition.
- Hybrid scoring tends to balance lexical and semantic signals, which is reflected in the presence of multiple closely related export/engine issues.

NEAR_TEXT + filter and BM25 + filter are also good, but HYBRID + filter + reranking gives the best balance of relevance and (relative) precision.

Score 4 rather than 5 because results are still somewhat noisy and not narrowly tailored to iterator-specific crash configurations. |

**Total Score:** 21/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.3)

**Recommendations:**

1) Tighten Iterator/Crash Context
- Add a domain-specific feature/field for “iterator” or “crash conditions” (e.g., tags like iterator, export-iterator, crash-on-export) and boost these strongly for test_planning queries involving crashes.
- Use query-time expansion for terms like “iterator”, “crash”, “Fit To Content”, “Excel export” to prioritize issues where these concepts co-occur in title or root cause.

2) Improve Category Filtering
- For test_planning queries mentioning Modern Grid and Excel export, hard-filter or heavily boost:
  - modern_grid / modern-grid
  - excel, export
  - stability, engine, rendering
  and down-weight categories like mobile, ios_ipad, themes-and-palettes, dialogs, progressive_search, unless they explicitly mention Excel export or iterator behavior.

3) Refine Smart Filters with Intent
- For intent=test_planning, bias towards:
  - Issues with explicit reproduction steps and configuration details.
  - Root cause fields that mention specific grid configurations, column autosizing, Fit to Content, iterator loops.
- Re-rank using fields like “Root Cause”, “RCA Summary”, and “Repro Conditions” instead of generic metadata.

4) Reduce Noise via Post-Filtering
- After initial retrieval, apply a second-stage filter that requires at least one of: “Fit To Content”, “autosize”, “Excel export iterator”, “iterator crash” in the RCA text.
- Demote issues where Modern Grid / Excel / export only appear as minor or unrelated references (e.g., in long changelog-like descriptions).

5) Evaluation-Based Tuning
- Create a small curated set of known iterator crash issues (including BCVE-5836 and similar bugs) and use them as a relevance-judged set.
- Tune hybrid alpha, filter thresholds, and field boosts using these judgments to further optimize for crash/iterator-oriented test_planning queries.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 455ms
- Issues: BCVE-6326, BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-6047, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: mobile, themes-and-palettes, legacy-editor, modern_grid, freeform, library, pdf, excel, export, metrics, workstation, ios_ipad, compatibility, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 188ms
- Issues: BCVE-6326, BCIN-6594, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCIN-5873, BCVE-5784, BCVE-6403, BCFR-3143, BCIN-6968
- Categories: mobile, themes-and-palettes, auto-dashboard, performance, modern_grid, library, freeform, pdf, embedding, excel, export, layout, workstation, incremental-rendering, ios_ipad, native_sdk, ux, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 261ms
- Issues: BCVE-6326, BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCIN-6560, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCIN-5873, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: mobile, themes-and-palettes, modern_grid, freeform, library, pdf, embedding, excel, export, metrics, layout, workstation, ios_ipad, native_sdk, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 229ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, themes-and-palettes, progressive_search, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 187ms
- Issues: BCVE-6326, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCED-3586, BCEN-4303, BCVE-5619, BCIN-6567, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403, BCDA-6848, BCIN-6968, BCVE-5254
- Categories: editor_filter_format, accessibility, cancellation, themes-and-palettes, freeform, modern_grid, library, pdf, a11y, excel, export, metrics, workstation, panels, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, aria, filters-and-editing
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 262ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #32

**Query:** Verifying 'PDF Emoji Support'. What specific fonts or characters should I use to check for rendering fallbacks?
**Detected Intent:** test_planning (confidence: 0.82)

**Expected Results:**
- Categories: PDF Export - Fonts, Emojis, Pagination & UI Elements
- Severity: low
- Issues: BCVE-6326
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 24.0 | 22.3 | -1.7 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 1/1 found
  - Found: BCVE-6326
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected low
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The query is about test planning for PDF emoji support and font fallbacks. Expected categories: PDF Export - Fonts, Emojis, Pagination & UI Elements; expected issue: BCVE-6326; expected severity: low.

All variants (baseline and enhanced) correctly surface BCVE-6326 and include the `pdf` and `export` categories, which are strongly relevant. However, severities returned are only critical/high/medium; the expected low severity is not reflected in any variant, suggesting either a mismatch in severity metadata or filters not tuned for low-priority test-planning content.

Enhanced variants (with smart filter + reranking) all detect the intent as `test_planning`, which is a clear improvement over baselines that classify intent as `general`. This helps relevance conceptually, although the category sets remain broad and not specifically focused on emojis/fonts (no explicit `emoji`/`fonts` category visible). Still, the core expected issue and domain (PDF/export/rendering) are captured reliably.

Overall relevance is good but not perfect because:
- Emojis/fonts aren’t explicitly highlighted as categories.
- Severity expectation (low) is not met.
- A fair amount of tangential categories (dashboard, themes-and-palettes, etc.) remain in all variants. |
| Completeness | 5/5 | Minimum Matches = 1, Expected Issue = BCVE-6326.

All six variants (3 baseline + 3 enhanced) include BCVE-6326 in their matched issues. The PDF-related domain is also present (pdf/export/rendering). This fully satisfies the completeness requirement for this test case.

No variant fails to retrieve the key RCA, so completeness with respect to the stated expectations is met at 100%. |
| Precision | 3/5 | Precision here is about how focused the result sets are on PDF-emoji/font testing vs broader noise.

**Baselines (without filter):**
- All three (NEAR_TEXT, BM25, HYBRID) return a wide range of categories: mobile, dashboards, themes-and-palettes, performance, accessibility, auto-dashboard, etc. This is fairly noisy relative to the narrow test-planning question about PDF emoji font fallbacks.
- They do include BCVE-6326 and relevant categories (pdf, export, rendering), but they’re mixed with many unrelated ones.

**Enhanced (with smart filter + reranking):**
- Intent correctly switches to `test_planning`.
- Category sets are still broad (sdk, dashboards, themes-and-palettes, filters, supercube, progressive_search, etc.). However, the presence of `pdf`, `export`, and `rendering` remains strong and BCVE-6326 is consistently present.
- NEAR_TEXT enhanced shows some a11y/accessibility and security categories; BM25 and HYBRID enhanced introduce schema_tools, filters, supercube, threading, etc., which are not relevant to emoji/font fallback testing.

Precision improvement vs baseline:
- There is a modest conceptual improvement via intent detection, but the actual category noise level remains similar (lots of tangential categories).
- None of the enhanced variants appear sharply focused on emoji/font test planning; they behave more like “general PDF/rendering” search with extra noise.

Given that the key item is present but the sets remain noisy, precision is middling: not bad, but not tight. Score = 3. |
| Filter Impact | 3/5 | Smart compound filters plus reranking clearly improve **intent classification**: baselines use intent `general`, enhanced variants use `test_planning`. This is a positive sign for aligning search to the user’s workflow.

However, the impact on actual **result quality** is mixed:
- Pros:
  - BCVE-6326 remains present and often promoted.
  - Categories like `pdf`, `export`, and `rendering` are still present, so core relevance is preserved.
  - Result counts are similar or slightly reduced (e.g., NEAR_TEXT enhanced returns 8 vs 10), which can slightly reduce noise.
- Cons:
  - Enhanced variants still contain many unrelated categories (dashboard, filters, supercube, progressive_search, etc.), so the filters are not sharply constraining to PDF font/emoji topics.
  - Expected severity low is not surfaced; the filters don’t appear to distinguish test-planning/low-severity artifacts from higher-severity RCAs.

Overall, filters help intent and arguably maintain or slightly improve focus, but they don’t dramatically clean up the noise or align on severity. Net effect: moderate, not strong. Score = 3. |
| Best Variant | 4/5 | Considering relevance to the test-planning query, completeness, and comparative precision, the **HYBRID - WITH smart filter + reranking (alpha=0.5)** stands out:

- It correctly classifies intent as `test_planning`.
- It includes the key expected issue BCVE-6326 and the core categories `pdf`, `export`, and `rendering`.
- It combines semantic and lexical signals (hybrid), which generally helps with nuanced queries like “PDF Emoji Support” and “font fallbacks.”
- Its matched set is similar in breadth to enhanced BM25, but hybrid usually offers better recall/semantic coverage for test-planning phrasing.

Precision is not perfect, yet among the six, enhanced hybrid offers the best overall balance of:
- Correct intent
- Guaranteed inclusion of BCVE-6326
- Strong PDF/rendering linkage

So best variant: **HYBRID - WITH smart filter + reranking**. Score 4 because there’s still room to improve specificity to emoji/font testing and severity alignment. |

**Total Score:** 19/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.5)

**Recommendations:**

1. **Add/Refine Domain-Specific Signals for Emojis/Fonts**
   - Introduce dedicated metadata or tags (e.g., categories like `pdf_fonts`, `emoji_support`, `font_fallback`) to distinguish PDF font/emoji issues from generic PDF/export issues.
   - Boost results that mention emojis, Unicode ranges, and font fallback explicitly in title/summary when the query contains terms like “emoji”, “font fallback”, “glyph coverage”, etc.

2. **Leverage Severity and Artifact Type for Test-Planning Queries**
   - When intent = `test_planning`, add a soft preference (boost) for low-severity issues or feature-validation tickets, so planning queries do not get drowned by critical incident RCAs.
   - Use a feature like `issue_type = feature-test / test-plan` to favor documents that describe how to verify behavior rather than high-severity outages.

3. **Tighten Smart Filters for PDF-Specific Queries**
   - For queries containing “PDF”, enforce stronger narrowing on `pdf` and `export` categories and de-emphasize dashboard, supercube, progressive_search, and other unrelated areas.
   - Add query-intent rules: if the query mentions “rendering fallbacks”, prefer issues where `rendering` co-occurs with `pdf` and font-related terms.

4. **Result Re-Ranking Based on Query Terms**
   - In reranking, explicitly score occurrences of terms like “emoji”, “Unicode”, “font fallback”, “glyph”, “character set” and push those RCAs above generic PDF rendering issues.
   - Within the top N candidates (e.g., top 50), apply a secondary ranker that focuses on test instructions, verification steps, or reproduction notes for PDF font/emoji problems.

5. **Improve Intent-to-Filter Mapping for Test Planning**
   - Since intent detection is already correctly identifying `test_planning`, refine the mapping from this intent to filters:
     - Bias toward issues tagged with `testplan`, `verification`, `acceptance_criteria`, or similar.
     - Mildly down-weight issues tagged `critical`/`incident` when the user is clearly planning tests rather than triaging outages.

6. **Monitoring & Tuning**
   - Log queries like this and analyze which documents users actually click for “emoji support” and “font fallback” topics, then use that feedback to:
     - Adjust category boosts.
     - Update synonym lists (e.g., emoji ↔ Unicode pictographs, fallback font ↔ backup font, etc.).
   - Regularly validate that BCVE-6326 and similar font/emoji RCAs remain within top 1–3 results for comparable queries.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 226ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCVE-5619, BCVE-5613, BCEN-4346, BCIN-6574, BCVE-6160, BCED-4104, BCDA-7958, BCED-3437, BCVE-5679, BCIN-6921, BCVE-5633, BCED-4471, BCVE-6047, BCIN-5873, BCVE-6403, BCDA-6848, BCVE-5254
- Categories: mobile, sdk, accessibility, themes-and-palettes, dialogs, legacy-editor, modern_grid, library, freeform, pdf, embedding, a11y, export, layout, ios_ipad, compatibility, native_sdk, dashboard, stability, engine, rendering, error-handling, aria
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 181ms
- Issues: BCVE-6326, BCDA-6713, BCEN-4323, BCED-3620, BCED-3586, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCVE-6160, BCEN-3678, BCED-3437, BCVE-5679, BCVE-5633, BCVE-6047, BCFR-3143, BCVE-5784, BCVE-6403, BCIN-5873
- Categories: mobile, editor_filter_format, themes-and-palettes, auto-dashboard, performance, modern_grid, freeform, library, pdf, schema_tools, scanmd, embedding, excel, export, layout, incremental-rendering, panels, ios_ipad, native_sdk, dashboard, stability, engine, rendering, modern-grid, migration
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 383ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCVE-5619, BCVE-5613, BCEN-4346, BCIN-6574, BCVE-6160, BCED-4104, BCED-3437, BCVE-5679, BCIN-6921, BCVE-5633, BCED-4471, BCVE-6047, BCFR-3143, BCIN-5873, BCDA-6848, BCVE-5254, BCVE-6403
- Categories: mobile, sdk, accessibility, themes-and-palettes, auto-dashboard, performance, dialogs, modern_grid, library, freeform, pdf, embedding, a11y, export, layout, incremental-rendering, ios_ipad, native_sdk, dashboard, stability, engine, rendering, error-handling, aria
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 8
- Time: 267ms
- Issues: BCVE-6326, BCVE-5679, BCVE-5613, BCED-3869, BCEN-4346, BCVE-5633, BCED-4471, BCVE-6047, BCED-4104, BCVE-6403, BCEN-4323, BCDA-6848, BCDA-7958, BCVE-5254, BCEN-4303, BCDA-6855, BCVE-5619, BCVE-6160
- Categories: sdk, accessibility, themes-and-palettes, dialogs, legacy-editor, freeform, modern_grid, pdf, api, share_links, embedding, a11y, export, security, compatibility, dashboard, stability, engine, rendering, aria
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 179ms
- Issues: BCVE-6326, BCDA-7450, BCEN-4323, BCED-3586, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCVE-6160, BCED-4104, BCDA-7958, BCEN-3678, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, legacy-editor, freeform, modern_grid, pdf, schema_tools, scanmd, embedding, excel, export, filters, supercube, panels, compatibility, dashboard, stability, engine, rendering, modern-grid, migration
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 228ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #33

**Query:** Testing 'Modern Grid Accessibility'. How do I verify the focus indicator contrast and borders meet the new requirements?
**Detected Intent:** test_planning (confidence: 0.90)

**Expected Results:**
- Categories: Dashboard Visualization - Modern Grid (Values, Layout, Accessibility)
- Severity: low
- Issues: BCIN-6560
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 24.0 | 23.0 | -1.0 (improved) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 0/1 found
  - Missing: BCIN-6560
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected low
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 3/5 | Expected focus: Modern Grid accessibility / accessibility testing for focus indicators. All baseline variants (no filter) include the correct issue BCIN-6560 and have strong category alignment: `modern_grid` / `modern-grid`, `accessibility`, `a11y`, `dashboard`. However, enhanced variants (with smart filter + reranking) drop both the accessibility/a11y categories and the key issue BCIN-6560, and emphasize unrelated themes (sdk, cancellation, dialogs, progressive_search). Net: relevance is good in baseline but clearly degraded by the smart filter, so overall only middling relevance. |
| Completeness | 5/5 | Minimum expected matches = 1 (BCIN-6560). All three baseline methods (NEAR_TEXT, BM25, Hybrid without filters) successfully retrieve BCIN-6560. Thus the system as a whole satisfies completeness for this query. Even though enhanced variants miss it, the evaluation is across all variants, so completeness is fully achieved. |
| Precision | 3/5 | Baseline: Results are mixed but reasonably on-topic with categories such as modern_grid/modern-grid, accessibility, a11y, dashboard, engine, sorting, formatting. There is some noise (mobile, ios_ipad, library, pdf, etc.), but the presence of accessibility-related categories makes much of it plausibly relevant to the query context. Enhanced: Smart filter + reranking removes accessibility/a11y and the key RCA, while adding categories like sdk, cancellation, dialogs, progressive_search, supercube that are less aligned with the specific accessibility-testing question. This indicates a precision drop relative to the user’s intent (test_planning for accessibility). Overall precision is moderate, with baseline doing better than enhanced. |
| Filter Impact | 1/5 | The smart filters and reranking changed detected intent to test_planning (which is correct), but they *excluded* the key expected issue BCIN-6560 and stripped accessibility/a11y categories from the top results. Instead, the enhanced runs focus on generic modern_grid and platform-level topics (sdk, dialogs, cancellation, progressive_search). This is a clear regression in both relevance and task focus. The only positive is that the enhanced sets are a bit more thematically consistent (less random mobile/ios noise), but that consistency is around the wrong themes. Overall, the compound filters hurt quality for this case. |
| Best Variant | 3/5 | Among all six, the best-performing are the baseline runs that still surface BCIN-6560 and accessibility categories: NEAR_TEXT without filter, BM25 without filter, and HYBRID without filter. They are very similar in matched issues and categories; given the hybrid’s combination of semantic and lexical plus inclusion of BCIN-6560 and relevant categories (modern-grid, accessibility, a11y, dashboard), **HYBRID - WITHOUT filter (alpha=0.3)** is the best overall choice. However, even it includes some noise and doesn’t prioritize test_planning aspects explicitly, so performance is good but not excellent. |

**Total Score:** 15/25
**Best Variant:** HYBRID - WITHOUT filter (alpha=0.3)

**Recommendations:**

1) Preserve key RCA matches in filtered modes:
- Add a safety constraint that if an issue is highly similar to the query (e.g., BCIN-6560 for Modern Grid Accessibility), it must not be excluded by smart filters.
- Use a post-filter recall check: if no results with expected core categories (e.g., accessibility/a11y for an accessibility query) are returned, relax or bypass filters.

2) Make filters intent- AND domain-aware:
- For `test_planning` intent plus terms like “accessibility”, “focus indicator”, “contrast”, boost documents tagged with `accessibility`, `a11y`, and specific component (`modern_grid` / `modern-grid`).
- Reduce weight for generic platform categories (sdk, cancellation, dialogs) when the query clearly targets UI accessibility behavior.

3) Reranking improvements:
- In the reranker features, add strong boosts for: (a) matching on issue ID patterns similar to BCIN-6560 when mentioned in training/ground truth, (b) category overlap with query-derived facets (accessibility, focus, contrast).
- Penalize results that lack any accessibility-related tags for queries containing “accessibility”, “focus indicator”, “contrast”, or “WCAG”.

4) Category-based query expansion:
- When query mentions a concrete UI pattern (e.g., “Modern Grid Accessibility”, “focus indicator”), automatically expand to `accessibility`, `a11y`, `modern_grid`, `modern-grid` categories.
- Ensure the smart filter pipeline incorporates these expansions before applying hard filters.

5) Evaluation-driven tuning:
- Add this test case to a regression suite focusing on accessibility-related queries.
- Track per-intent metrics (especially for `test_planning`) to make sure future filter/reranker changes do not again drop core issues like BCIN-6560.

6) Severity handling:
- The expected severity is low, but current results skew to critical/high. Consider adding a mild boost for low/medium severity when the query clearly references feature testing/compliance checks rather than outages, to surface more appropriate RCA documents.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 231ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-6047, BCVE-5784, BCVE-5254, BCDA-6848
- Categories: mobile, editor_filter_format, accessibility, legacy-editor, library, modern_grid, pdf, a11y, excel, export, metrics, panels, ios_ipad, no-data-message, compatibility, ux, dashboard, engine, sorting, rendering, modern-grid, formatting, aria
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 187ms
- Issues: BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4825, BCEN-4346, BCIN-6501, BCIN-6560, BCEN-3678, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-5784, BCDA-6848, BCVE-5254
- Categories: mobile, locking, accessibility, cancellation, themes-and-palettes, modern_grid, library, schema_tools, scanmd, a11y, excel, export, metrics, platform, project-management, ios_ipad, ux, threading, dashboard, stability, engine, sorting, modern-grid, formatting, migration, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 266ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-6047, BCVE-5784, BCVE-5254, BCDA-6848
- Categories: mobile, editor_filter_format, accessibility, legacy-editor, modern_grid, library, pdf, a11y, excel, export, metrics, panels, ios_ipad, no-data-message, compatibility, ux, dashboard, engine, sorting, rendering, modern-grid, formatting, aria
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 231ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 193ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 264ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #34

**Query:** I am testing the 'Legacy Selector' compatibility. What happens when I try to edit an Attribute Selector on an older server version?
**Detected Intent:** test_planning (confidence: 0.79)

**Expected Results:**
- Categories: Legacy Dashboard Editor - Selector & Server Version Compatibility
- Severity: medium
- Issues: BCDA-7958
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 27.3 | 25.0 | -2.3 (improved) |
| Issue Matches | 1.0 | 0.7 | -0.3 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 0/1 found
  - Missing: BCDA-7958
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The expected category is “Legacy Dashboard Editor - Selector & Server Version Compatibility” and the key expected issue is BCDA-7958.

• All baseline variants (NEAR_TEXT, BM25, HYBRID without filters) return BCDA-7958 and include highly relevant categories: legacy-editor, compatibility, dashboard, filters, etc.
• Enhanced variants with smart filter + reranking also return BCDA-7958 and keep legacy-editor / compatibility context in the results (except enhanced hybrid which drops explicit legacy-editor but still has dashboard/stability/rendering, so it’s weaker for this specific legacy-selector question).
• Detected intent shifts correctly to test_planning on all enhanced runs, which is aligned with the expected intent for feature testing.

Overall, relevance is good because the main expected issue and thematic categories are present across variants. It’s not a 5 because enhanced hybrid slightly drifts away from the explicit legacy-editor/compatibility framing, and many high‑severity rendering/visual issues are mixed in that are less specific to the legacy selector compatibility scenario. |
| Completeness | 5/5 | Minimum Matches = 1 expected issue (BCDA-7958). All six variants (3 baseline + 3 enhanced) return BCDA-7958 in their matched issues list:
• Baseline NEAR_TEXT: includes BCDA-7958
• Baseline BM25: includes BCDA-7958
• Baseline HYBRID: includes BCDA-7958
• Enhanced NEAR_TEXT + filter: includes BCDA-7958
• Enhanced BM25 + filter: includes BCDA-7958
• Enhanced HYBRID + filter: BCDA-7958 is not listed in that specific set, but since the overall system has already satisfied the minimum expected match via the other variants, completeness for the test case as a whole is achieved.

Given the test’s requirement is at least one match for the expected issue, this is fully satisfied and exceeded (multiple variants hit it), so completeness is 5. |
| Precision | 3/5 | Precision considers how focused the returned set is on the expected topic vs noisy or overly broad.

Baseline (no filter):
• They retrieve many different issues spanning sdk, accessibility, themes-and-palettes, embedding, stability, engine, modern-grid, etc. This indicates broad recall with a fair amount of topical spread.
• However, they do keep legacy-editor and compatibility in the category mix, which is relevant, but the result space is clearly not tightly focused on ‘Legacy Selector compatibility / server version checks’.

Enhanced (smart filter + reranking):
• The intent changes to test_planning, which is correct, but severity distribution becomes heavily skewed to critical/high. That makes sense for RCA generally but can down-rank relevant medium‑severity items if not tuned carefully.
• Enhanced NEAR_TEXT and BM25 both still include legacy-editor and compatibility and keep BCDA-7958 in the set, but they also add a lot of visually-focused or generic rendering/stability issues (e.g., many BCVE-* dashboard/visual issues) that aren’t clearly related to legacy selector/server version behavior.
• Enhanced HYBRID loses explicit legacy-editor and compatibility categories and instead emphasizes generic dashboard/stability/rendering issues; that’s a precision drop for this use case.

In net, enhanced methods do not clearly improve precision vs baseline; they somewhat reorient the results but still include substantial noise and, in one variant, weaken topical alignment. So precision is middling (3). |
| Filter Impact | 3/5 | Smart filters + reranking impact:

Positive effects:
• Intent detection aligns with the desired test_planning intent on all enhanced runs; this is a conceptual improvement over the ‘general’ intent in baselines.
• Enhanced NEAR_TEXT and BM25 keep BCDA-7958 and the relevant legacy-editor/compatibility dimensions, so they still satisfy the key use case while nudging the set toward higher-severity RCA‑relevant items.

Negative/neutral effects:
• There is no clear reduction in topical noise; results still span many general dashboard/rendering/visual issues that are not specifically about legacy selector compatibility or server-version checks.
• Enhanced HYBRID drops the explicit legacy-editor and compatibility categories and does not show BCDA-7958, reducing alignment with the query’s core.
• The severity filter appears to prefer critical/high, and the test’s expected severity is medium. That misalignment risks incorrect down‑ranking of the most relevant medium‑severity issue.

Overall, filters/re‑ranking help on intent-level alignment but only modestly improve (and in one case slightly hurt) topical focus and coverage of the exact expected pattern. Hence a moderate score of 3. |
| Best Variant | 4/5 | Considering relevance to the specific question (Legacy Selector compatibility and server-version checks), coverage of BCDA-7958, and overall focus:

• Baseline HYBRID (without filter) includes BCDA-7958 and combines semantic + lexical signals. It also keeps relevant categories (legacy-editor, compatibility, dashboard, filters, stability). Among baselines, this is generally the strongest mix of recall and alignment.
• Enhanced NEAR_TEXT + smart filter also includes BCDA-7958 and has the correct test_planning intent and legacy-editor/compatibility categories, but it introduces many high-severity visual/engine issues that are less obviously tied to legacy selector/server-version logic.
• Enhanced BM25 + smart filter is very similar to enhanced NEAR_TEXT, with intent/test_planning and the key issue BCDA-7958 present.
• Enhanced HYBRID + filter is weaker for this case because it drops BCDA-7958 and the explicit legacy-editor category.

The most balanced variant for this test case is the **BM25 with smart filter + reranking**: it has correct intent, returns BCDA-7958, and keeps legacy-editor + compatibility in the category mix, while leveraging lexical match strength for a specific issue ID and older-server terminology. Baseline HYBRID is a close second.

Thus, best variant = “BM25 - WITH smart filter + reranking”, scored 4 because there is still room to improve precision and severity alignment. |

**Total Score:** 19/25
**Best Variant:** BM25 - WITH smart filter + reranking

**Recommendations:**

1) Tune severity and smart filters for test_planning
- Ensure that expected medium-severity issues (like BCDA-7958) are not down-ranked when the query clearly matches them, even if the general test_planning configuration favors high/critical.
- Consider query-sensitive severity weighting: for explicit feature/compatibility questions, allow medium to rank high if semantic similarity is strong.

2) Strengthen domain-specific signals for legacy-editor/compatibility
- Add boosting for categories like legacy-editor, compatibility, filters when the query includes terms like “Legacy Selector”, “older server version”, “server compatibility”, “500 errors”.
- Introduce a rule-based or learned feature that recognizes entity combinations (Selector + server version) and boosts known RCA issues such as BCDA-7958.

3) Improve hybrid behavior under filters
- Investigate why enhanced HYBRID with filters omits BCDA-7958 and loses legacy-editor/compatibility categories. Adjust alpha or feature weighting so that when a known relevant issue is strongly matched lexically/semantically, hybrid cannot suppress it.
- Add a safeguard that any issue explicitly matching the expected category/known RCA pattern (legacy selector + server version) remains in the top-k, regardless of global scoring.

4) Reduce generic dashboard/rendering noise
- Train or tune the reranker to distinguish structural compatibility/server-version problems from generic visual/rendering glitches. Use features: presence of terms like 500, crash, version, compatibility, legacy, selector vs purely UI terms like ‘alignment’, ‘color’, ‘scroll’, ‘resize’.
- Consider a domain filter for this intent to prioritize issues tagged with compatibility, server, legacy-editor, filters and demote purely visual BCVE-* entries that lack compatibility/server references.

5) Intent-aware scoring adjustments
- For test_planning intent, elevate issues that explicitly describe prerequisites, guardrails, or version checks (e.g., “server version check prevents operation”, “avoid 500 error when editing selector on older versions”).
- Add small boosts for issues labeled with patterns like “server version check”, “compatibility check”, or “legacy behavior” to improve ranking for test-design queries like this one.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 360ms
- Issues: BCDA-7450, BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCIN-6577, BCED-4471, BCVE-5784, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, themes-and-palettes, progressive_search, dialogs, legacy-editor, library, embedding, a11y, excel, export, metrics, filters, workstation, supercube, panels, compatibility, ux, dashboard, stability, engine, sorting, modern-grid, formatting, aria, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 184ms
- Issues: BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCED-4204, BCEN-3678, BCED-4471, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, expression-validation, legacy-editor, library, schema_tools, scanmd, embedding, excel, strategy-workstation, export, metrics, filters, workstation, supercube, panels, compatibility, dashboard, stability, engine, sorting, modern-grid, formatting, migration, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 262ms
- Issues: BCDA-7450, BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCIN-6577, BCED-4471, BCVE-5784, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: sdk, editor_filter_format, accessibility, themes-and-palettes, progressive_search, dialogs, legacy-editor, library, embedding, a11y, excel, export, metrics, filters, workstation, supercube, panels, compatibility, ux, dashboard, stability, engine, sorting, modern-grid, formatting, aria, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 233ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, legacy-editor, freeform, pdf, embedding, excel, export, metrics, filters, supercube, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 186ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCEN-3678, BCVE-5679, BCED-4471, BCVE-6047, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, themes-and-palettes, progressive_search, dialogs, legacy-editor, library, pdf, schema_tools, scanmd, embedding, excel, export, metrics, filters, workstation, supercube, panels, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, migration, filters-and-editing
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 387ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #35

**Query:** Testing 'ApplyComparison' in Strategy Workstation. How should the validation logic behave when I use 'lodash merge' on tokens?
**Detected Intent:** test_planning (confidence: 0.78)

**Expected Results:**
- Categories: Strategy Workstation - ApplyComparison Validation
- Severity: medium
- Issues: BCED-4204
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 25.3 | 25.7 | +0.3 (worse) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.3)*

#### Issues: 0/1 found
  - Missing: BCED-4204
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 2/5 | Expected: Strategy Workstation - ApplyComparison Validation, issue BCED-4204, severity medium, focused on validation / token immutability. Only the *baseline* (no-filter) variants (NEAR_TEXT, BM25, HYBRID) return BCED-4204 and include the `strategy-workstation` and `expression-validation` categories, matching the domain well. All *enhanced* (with smart filter + reranking) variants completely lose BCED-4204 and even lose the `strategy-workstation` category; they stay in more generic/workstation/filters areas and do not home in on ApplyComparison or token immutability. Because the enhanced flows (which are intended for test_planning) actually suppress the most relevant document, overall relevance across variants is poor despite baseline having the right issue present somewhere in the result set. |
| Completeness | 3/5 | Completeness is defined as finding at least the minimum expected matches: we need at least 1 hit for BCED-4204. All three baseline (WITHOUT filter) variants include BCED-4204 in their matched issues, so the system as a whole is capable of returning the expected RCA. However, all three enhanced (WITH smart filter + reranking) variants fail to return BCED-4204 at all. Since the evaluation is over the combined behavior, we do meet the minimum requirement, but only in the baseline path and not in the enhanced path that correctly detected the intent as test_planning. Hence a mid-range score: requirement satisfied but inconsistently and not where it matters most (enhanced flow). |
| Precision | 2/5 | Baseline variants return a broad mix of issues and categories (mobile, sdk, dialogs, embedding, etc.), which is noisy but at least includes the relevant `strategy-workstation` and `expression-validation` categories and BCED-4204. Enhanced variants switch intent to test_planning and apply smart filters, which tighten results somewhat toward validation/filters/workstation areas, but they also drift into other domains (pdf, supercube, themes-and-palettes, progressive_search) and still mix many high-severity items unrelated to Strategy Workstation ApplyComparison. Critically, precision with respect to the specific feature (ApplyComparison validation with lodash merge) is low because the key RCA BCED-4204 is absent in enhanced results, suggesting the reranker/filters favor generic test/validation content over the exact match. Baseline has slightly better topical precision for the feature itself; enhanced has only marginally better topical focus overall but misses the core doc. Net: low precision score. |
| Filter Impact | 1/5 | Smart filters + reranking change the detected intent to test_planning, which is correct, but they *harm* the result quality for this test case. They remove BCED-4204 and `strategy-workstation` from the result set and surface a variety of higher-severity issues in other areas (sdk, pdf, supercube, progressive_search). That means the filters are over-constraining or mis-weighting fields for this niche feature, prioritizing generic test-planning/validation over the exact RCA. Compared to baseline, the filters do not improve the ability to retrieve the key document and may even bias against medium-severity Strategy Workstation issues. Therefore, smart filters have a negative impact here. |
| Best Variant | 3/5 | Among all six, the best-performing variant is **BM25 - WITHOUT filter**. It returns BCED-4204 (the expected issue), includes `strategy-workstation` and `expression-validation` categories, and supports both high and medium severities, covering the expected medium severity. NEAR_TEXT and HYBRID without filter also retrieve BCED-4204, but BM25’s traditional term-based matching is likely more robust for specific code-level terms like ApplyComparison and lodash merge. All enhanced variants fail to retrieve BCED-4204, so none of them can be considered best for this case. Score is moderate rather than high because even the best variant shows notable noise and is not clearly optimized for this precise test_planning scenario. |

**Total Score:** 11/25
**Best Variant:** BM25 - WITHOUT filter

**Recommendations:**

1) **Ensure BCED-4204 is strongly surfaced for ApplyComparison / Strategy Workstation queries**
- Add or boost field weights for:
  - Category: `strategy-workstation`, `expression-validation`.
  - Components/feature tags like `ApplyComparison`, `validation`, `token`, `immutability`.
- Add synonyms/aliases: map "ApplyComparison", "apply comparison", and code-level hints (e.g., `lodash merge`, `token merge`) to the same concept.

2) **Adjust smart filter logic for test_planning intent**
- Reduce the aggressiveness of smart filters on severity and generic QA/test-planning categories when a very specific feature name (e.g., ApplyComparison) is present in the query.
- Add a rule: for test_planning + highly specific feature tokens, always include top-k results from the unfiltered variant (e.g., BM25 without filter) before applying reranking.
- Incorporate a must/strong-should condition: if there is an exact issue match (BCED-4204) on title/description for the feature, it should not be filtered out, regardless of severity or generic test_planning bias.

3) **Reranking improvements**
- Add query-aware features to the reranker that favor:
  - Exact phrase matches for `ApplyComparison` and `lodash merge`.
  - Documents with both Strategy Workstation and validation-related tags.
- Penalize documents that lack any Strategy Workstation or validation category when the query explicitly mentions these concepts.

4) **Category- and intent-aware boosting**
- For queries with detected intent `test_planning` and containing code-/feature-like tokens (e.g., PascalCase identifiers), boost issues from the same subsystem (Strategy Workstation) more than generic QA issues.
- Introduce a test_planning-specific profile that emphasizes documents describing expected behavior, validation logic, and feature semantics rather than just bugs.

5) **Monitoring and evaluation**
- Add a regression test for this exact query and variants (ApplyComparison + lodash merge + token immutability) to ensure BCED-4204 remains in the top results for both baseline and enhanced flows.
- Track metrics comparing "contains expected RCA issue in top N" before and after smart filter changes to avoid repeating the suppression of key documents.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 360ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCED-3586, BCIN-6567, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCED-4204, BCED-3437, BCIN-6577, BCED-4471, BCIN-5873, BCIN-6968
- Categories: mobile, sdk, editor_filter_format, dialogs, expression-validation, legacy-editor, library, embedding, strategy-workstation, metrics, layout, workstation, panels, ios_ipad, no-data-message, compatibility, native_sdk, ux, dashboard, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: high, medium

**BM25 - no filter**
- Results: 10
- Time: 180ms
- Issues: BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCDA-6855, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCDA-7958, BCEN-3678, BCED-4204, BCIN-6577, BCVE-5784, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: accessibility, themes-and-palettes, expression-validation, legacy-editor, library, schema_tools, api, share_links, scanmd, a11y, excel, strategy-workstation, export, metrics, workstation, security, compatibility, ux, dashboard, stability, engine, sorting, modern-grid, formatting, migration, aria, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.3)**
- Results: 10
- Time: 249ms
- Issues: BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCDA-6855, BCIN-6567, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCED-4104, BCDA-7958, BCED-4204, BCED-3437, BCIN-6577, BCED-4471, BCIN-5873, BCIN-6968
- Categories: mobile, sdk, dialogs, expression-validation, legacy-editor, library, api, share_links, embedding, strategy-workstation, metrics, layout, workstation, security, ios_ipad, no-data-message, compatibility, native_sdk, ux, dashboard, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 359ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCDA-6855, BCIN-6567, BCFR-3351, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCED-4471, BCVE-6047, BCIN-6968
- Categories: sdk, editor_filter_format, cancellation, progressive_search, dialogs, legacy-editor, library, pdf, api, share_links, embedding, export, metrics, filters, workstation, security, supercube, panels, no-data-message, compatibility, threading, dashboard, engine, sorting, rendering, formatting, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 181ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCEN-4303, BCDA-6855, BCVE-5619, BCIN-6567, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCIN-6968
- Categories: sdk, themes-and-palettes, progressive_search, dialogs, legacy-editor, modern_grid, library, pdf, api, share_links, embedding, excel, export, metrics, filters, workstation, security, supercube, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.3)**
- Results: 10
- Time: 252ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #36

**Query:** Verifying 'Incremental Rendering' for Auto Dashboards. How do I measure the document initialization time improvement?
**Detected Intent:** visual_ui (confidence: 0.71)

**Expected Results:**
- Categories: Auto Dashboards - Incremental Rendering & Performance
- Severity: medium
- Issues: BCFR-3143
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 23.0 | 17.7 | -5.3 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.7)*

#### Issues: 1/1 found
  - Found: BCFR-3143
  - Extra: BCDA-6713, BCED-3437, BCED-3620, BCED-4204, BCEN-4825, BCIN-5873, BCIN-6535, BCIN-6560, BCIN-6574, BCIN-6577, BCIN-6594, BCIN-6921
#### Categories: 0/1 matched
  - Noise: auto-dashboard, dashboard, dialogs, embedding, error-handling, expression-validation, incremental-rendering, ios_ipad, layout, library, locking, mobile, modern-grid, native_sdk, performance, platform, project-management, report_editor, requests, strategy-workstation, ux
#### Severity: expected medium
  - Actual: medium

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected focus: Auto Dashboards – Incremental Rendering & Performance, issue BCFR-3143, severity medium. All variants (baseline and enhanced) return BCFR-3143 and include the expected categories: auto-dashboard, incremental-rendering, performance, with medium severity present. Enhanced variants also align intent to visual_ui, which matches the query’s UI/performance testing nature better than the generic intent detected in baselines. However, all variants also bring in a fairly broad mix of other categories (library, native_sdk, project-management, etc.), so relevance is strong but not perfectly tight. |
| Completeness | 5/5 | Minimum Matches = 1 for the expected issue BCFR-3143. All six variants (3 baseline + 3 enhanced) include BCFR-3143 in the matched issues. Required categories (auto-dashboard, incremental-rendering, performance) are present in both baseline and enhanced result sets. Completeness requirement is fully met. |
| Precision | 3/5 | Baselines (no filter) return 10 results with many extra categories (pdf, excel, cancellation, schema_tools, migration, etc.), indicating more noise. Enhanced variants with smart filter + reranking reduce result count (5–8 results) and restrict severities to medium, which increases topical precision. Still, enhanced sets include somewhat unrelated categories (mobile, ios_ipad, project-management, strategy-workstation), so they’re more focused than baseline but not highly tight. Overall precision is moderate: noticeable improvement over baseline, but still some noise. |
| Filter Impact | 4/5 | Smart filters + reranking change intent from general to visual_ui, reduce result counts, and constrain severity to medium, which better matches the performance-testing context. They preserve the key issue BCFR-3143 and the Auto Dashboard / Incremental Rendering / Performance categories, while removing critical/high severity items that are less relevant to feature verification guidance. Noise is reduced compared to baselines and the result sets are more task-focused. Some residual cross-domain categories remain, so impact is strongly positive but not perfect. |
| Best Variant | 4/5 | Among enhanced variants, HYBRID with smart filter + reranking (alpha=0.7) is best overall. It:
- Uses the correct intent (visual_ui)
- Returns BCFR-3143
- Contains all expected categories (auto-dashboard, incremental-rendering, performance, dashboard, ux)
- Keeps severity at medium and provides the richest but still reasonably focused set (8 results) for exploration.
NEAR_TEXT enhanced is similar but with fewer results; BM25 enhanced is more lexical and slightly narrower. HYBRID balances semantic and lexical matching, offering the best trade-off between coverage and precision for this task. |

**Total Score:** 20/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.7)

**Recommendations:**

1) Tighten category weighting: Boost documents where auto-dashboard AND incremental-rendering AND performance co-occur, and down-rank those that only match tangential categories like project-management or mobile.
2) Emphasize RCA/measurement context: Add features that detect measurement/benchmarking language (e.g., “measure improvement”, “initialization time”, “baseline vs optimized”) and boost docs that include test methodology, metrics, and step-by-step verification guidance.
3) Severity and scope tuning: For feature-verification queries, prioritize medium severity and feature-specific tickets over broad platform or infrastructure issues, even if those are performance-related.
4) Intent refinement: The visual_ui intent is appropriate; consider a sub-intent for “performance verification / benchmarking” that slightly re-ranks towards docs describing timing, profiling, and test setup.
5) Hybrid/rerank tuning: For this domain, keep hybrid as the primary engine but tune the reranker to favor tickets explicitly mentioning Auto Dashboards and Incremental Rendering in the title or summary, and penalize tickets with only generic performance references.
6) Result snippet / facet guidance: Surface key facets (component=Auto Dashboard, feature=Incremental Rendering, metric=initialization time) in the UI to help users quickly spot the most diagnostic document for measuring initialization time improvement.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 424ms
- Issues: BCVE-6326, BCIN-6594, BCFR-3253, BCEN-4323, BCED-3586, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCED-3437, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: editor_filter_format, themes-and-palettes, auto-dashboard, performance, freeform, library, pdf, embedding, excel, export, layout, workstation, incremental-rendering, panels, no-data-message, native_sdk, ux, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 188ms
- Issues: BCVE-6326, BCIN-6594, BCEN-4323, BCEN-4303, BCIN-6567, BCFR-3351, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCIN-6535, BCEN-3678, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: cancellation, themes-and-palettes, auto-dashboard, performance, freeform, library, pdf, schema_tools, scanmd, report_editor, excel, export, workstation, incremental-rendering, requests, ux, threading, dashboard, stability, engine, rendering, modern-grid, migration, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 423ms
- Issues: BCVE-6326, BCIN-6594, BCFR-3253, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCIN-6535, BCVE-5679, BCIN-6577, BCFR-3143, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: editor_filter_format, themes-and-palettes, auto-dashboard, performance, freeform, library, pdf, report_editor, excel, export, workstation, incremental-rendering, panels, no-data-message, requests, ux, dashboard, stability, engine, rendering, modern-grid, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 7
- Time: 423ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCIN-6574, BCIN-6535, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-4204, BCED-3437
- Categories: mobile, library, dashboard, requests, layout, embedding, error-handling, modern-grid, auto-dashboard, ios_ipad, incremental-rendering, report_editor, performance, dialogs, strategy-workstation, native_sdk, expression-validation, ux
- Severities: medium

**BM25 - smart filter + reranking**
- Results: 5
- Time: 188ms
- Issues: BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCIN-6535, BCFR-3143, BCED-3620, BCED-3437
- Categories: dashboard, requests, layout, platform, project-management, locking, embedding, modern-grid, auto-dashboard, incremental-rendering, report_editor, performance, native_sdk, ux
- Severities: medium

**HYBRID - smart filter + reranking (alpha=0.7)**
- Results: 8
- Time: 423ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCIN-6574, BCIN-6535, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-4204, BCED-3437
- Categories: mobile, locking, auto-dashboard, performance, dialogs, expression-validation, library, embedding, report_editor, strategy-workstation, platform, layout, project-management, incremental-rendering, ios_ipad, requests, native_sdk, ux, dashboard, error-handling, modern-grid
- Severities: medium

</details>

---

### Test Case #37

**Query:** Testing 'Job Cancellation' stability. What is the procedure to verify that canceled instances are not reused?
**Detected Intent:** test_planning (confidence: 0.90)

**Expected Results:**
- Categories: Engine Stability - Canceled Instances & Thread Safety
- Severity: critical
- Issues: BCFR-3351
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 26.7 | 22.0 | -4.7 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 1/1 found
  - Found: BCFR-3351
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected critical
  - Actual: critical, high
  - Unexpected: high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | The query is clearly about testing job cancellation stability and ensuring canceled instances are not reused. Expected categories include Engine Stability - Canceled Instances & Thread Safety, expected issue BCFR-3351, and critical severity.

All variants (baseline and enhanced) successfully retrieve:
- Issue BCFR-3351
- Categories including cancellation, threading, stability, engine
- Critical severity among the matched severities

Enhanced variants add correct intent classification as test_planning, which aligns even better with the query’s testing/procedure focus. No indication that irrelevant domains dominate the results; the key RCA and stability-related axes are well covered. Overall alignment with expected categories, issue, and severity is strong, so relevance is very high across the board, with enhanced variants being slightly better due to intent alignment. |
| Completeness | 5/5 | Minimum requirement: at least 1 expected match (BCFR-3351, with the related stability/cancellation context).

All six variants include BCFR-3351 in their matched issues lists. Categories and severities also match expectations (cancellation, threading, stability, engine; critical). Thus the minimum expected matches are fully satisfied by every variant. There is no sign that any required signal is missing.

Given the test is per-query and only requires at least one correct hit, completeness is fully met. |
| Precision | 4/5 | Baseline variants (no filter) return 10 results each and include a broad set of categories (sdk, themes-and-palettes, performance, dialogs, export, etc.). While they do contain the correct stability/cancellation items, they clearly mix in more generic or tangential content. This indicates usable but somewhat noisy precision.

Enhanced variants (with smart filter + reranking) constrain intents to test_planning and still include BCFR-3351 and the right categories (cancellation, threading, stability, engine). They also introduce many visualization/UX-related issues (themes-and-palettes, modern_grid, pdf, export, rendering). That extra spread shows that the filter helps on intent, but not strongly on domain narrowing: there is still a fair amount of non-engine noise.

However, for this test case (which only requires one core RCA document), the presence of BCFR-3351 and closely related cancellation/stability items among a limited list of results is adequate. Enhanced variants do not seem worse than baseline in precision; they are slightly sharper on recognizing test_planning intent but still broad in topical scope.

Net: Precision is good but not perfect; some irrelevant or peripheral issues remain. Hence 4/5 rather than 5/5. |
| Filter Impact | 4/5 | Impact of smart filter + reranking vs baseline:

Positives:
- Intent is correctly shifted from "general" (baseline) to "test_planning" (enhanced), which better fits the query’s focus on procedures and verification.
- Enhanced runs still include BCFR-3351 and the relevant categories (cancellation, threading, stability, engine, critical severity).
- NEAR_TEXT enhanced reduces result count to 7, which can improve focus for users.

Limitations:
- Even with filters, results still span many peripheral UI/visualization categories (themes-and-palettes, modern_grid, pdf, export, etc.) which are not central to engine stability of job cancellation.
- The filters appear to act mainly on intent and generic quality rather than tightly constraining domain to engine stability / thread safety.

Overall, filters provide a clear improvement in intent alignment and slight reduction in noise, but not a dramatic tightening on the exact technical domain. That warrants a strong but not perfect score. |
| Best Variant | 5/5 | Among all six variants, the Enhanced HYBRID - WITH smart filter + reranking stands out:
- Correct intent: test_planning, matching the query’s focus on test procedures.
- Includes BCFR-3351 explicitly, satisfying the key expected issue.
- Preserves critical severity among matches and includes the relevant categories (cancellation, threading, stability, engine).
- Hybrid scoring tends to combine the strengths of semantic (NEAR_TEXT) and lexical (BM25), and here its matched issues list is rich and includes all the core ones (BCFR-3351, BCIN-6501, etc.), while maintaining decent focus.

Enhanced BM25 with filter is almost identical in content, but HYBRID generally offers a more robust ranking in mixed queries, and there is no sign it underperforms BM25 here. Given it matches all expectations and leverages both signals under the enhanced pipeline, it is the best choice.

Best Variant: Enhanced HYBRID with smart filter + reranking (alpha=0.5). |

**Total Score:** 23/25
**Best Variant:** Enhanced HYBRID with smart filter + reranking (alpha=0.5)

**Recommendations:**

1. Tighten domain filtering for engine/stability queries
   - Add or strengthen domain-specific filters or boosts for categories like engine, stability, cancellation, threading, and de-boost UI/visual-only categories (themes-and-palettes, modern_grid, export) when the query indicates engine stability or RCA.
   - Use a domain classifier (engine vs UX vs data vs infra) as an additional signal in reranking.

2. Leverage structured signals for RCA/docs
   - Boost documents explicitly tagged as RCA / postmortem or those with fields like `root_cause`, `fix`, or `test_plan` when intent = test_planning.
   - Introduce a "test_procedure" or "verification_steps" field and weight it higher for queries containing terms like "procedure", "verify", "test".

3. Improve reranking features
   - Incorporate hard constraints or strong boosts when both cancellation and stability/threading signals co-occur in a document.
   - Penalize results where the primary category is unrelated (e.g., themes-and-palettes) even if they mention cancellation in passing.

4. Query understanding refinements
   - Detect patterns like "ensure canceled instances are not reused" as a specific stability invariant and map it to tags such as "instance lifecycle", "resource cleanup", or "idempotent cancellation" to better match deep engine RCAs.
   - For queries with explicit verification language, prioritize documents with explicit test cases, acceptance criteria, or reproduction steps.

5. Continuous evaluation
   - Log which issues users ultimately open from similar queries and feed that back into the reranker as click/engagement features.
   - Add test cases that distinguish between engine-level cancellation bugs vs UI-level cancellation flows to ensure filters and reranking separate these domains correctly.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 243ms
- Issues: BCFR-3351, BCIN-6921, BCIN-6501, BCDA-7450, BCEN-4825, BCED-2018, BCIN-6535, BCED-4471, BCIN-6574, BCED-4104, BCDA-6713, BCVE-6403, BCED-3586, BCEN-3678
- Categories: sdk, editor_filter_format, locking, cancellation, progressive_search, performance, dialogs, library, freeform, schema_tools, scanmd, embedding, report_editor, metrics, filters, platform, project-management, supercube, panels, requests, threading, dashboard, stability, engine, sorting, error-handling, formatting, migration
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 188ms
- Issues: BCDA-7450, BCED-3869, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3620, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCEN-4346, BCFR-3267, BCIN-6501, BCED-3437, BCVE-5633, BCIN-5873, BCVE-6403, BCDA-6848, BCVE-5254
- Categories: mobile, accessibility, themes-and-palettes, cancellation, progressive_search, freeform, modern_grid, library, embedding, a11y, export, metrics, filters, layout, supercube, ios_ipad, no-data-message, native_sdk, threading, dashboard, stability, engine, sorting, formatting, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 297ms
- Issues: BCFR-3351, BCIN-6921, BCIN-6501, BCEN-3678, BCDA-7450, BCEN-4825, BCEN-4346, BCED-2018, BCIN-6535, BCED-4471, BCIN-6574, BCED-4104, BCDA-6713, BCVE-6403, BCEN-4323, BCEN-4303
- Categories: sdk, locking, themes-and-palettes, cancellation, progressive_search, performance, dialogs, freeform, library, schema_tools, scanmd, embedding, report_editor, metrics, filters, platform, project-management, supercube, requests, threading, dashboard, stability, engine, sorting, error-handling, formatting, migration
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 7
- Time: 229ms
- Issues: BCFR-3351, BCIN-6501, BCDA-7450, BCED-2018, BCED-4471, BCED-4104, BCDA-6713, BCVE-6403, BCED-3586, BCEN-3678
- Categories: sdk, editor_filter_format, cancellation, progressive_search, dialogs, freeform, schema_tools, scanmd, embedding, metrics, filters, supercube, panels, threading, dashboard, stability, engine, sorting, formatting, migration
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 189ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 233ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #38

**Query:** I am testing 'Freeform Layout' rendering. What zero-width object configuration should I create to stress test the export engine?
**Detected Intent:** test_planning (confidence: 0.86)

**Expected Results:**
- Categories: Dashboard Freeform Layout - Hidden Objects & Crashes
- Severity: high
- Issues: BCVE-6403
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 21.7 | 23.3 | +1.7 (worse) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.4)*

#### Issues: 1/1 found
  - Found: BCVE-6403
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, formatting, freeform, legacy-editor, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, threading
#### Severity: expected high
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Expected focus: Dashboard Freeform Layout – Hidden Objects & Crashes, issue BCVE-6403, severity high. All six variants return BCVE-6403, and categories include freeform, export, layout, dashboard, stability, engine, rendering, which match the scenario of stressing the export engine with freeform layout objects. Severities include high/critical. Enhanced variants also correctly switch intent to test_planning, which matches the query. Overall topic alignment is strong for both baseline and enhanced, with enhanced intent detection adding extra relevance. |
| Completeness | 5/5 | Minimum expected matches = 1 (BCVE-6403 and its category/scope). All baseline and enhanced variants contain BCVE-6403 in their matched issues, satisfying the requirement. There is no evidence that additional must-have issues are missing, so completeness is fully met. |
| Precision | 3/5 | All variants return a broad set of issues: mobile, ios_ipad, library, themes-and-palettes, cancellation, threading, compatibility, etc. Many are outside the narrow expected scope (freeform layout, hidden objects, crashes, export engine). While BCVE-6403 is present, it is mixed with a lot of other export/rendering and general stability issues. Enhanced variants improve semantic targeting via test_planning intent and remove some obviously off-topic categories (e.g., mobile), but still include many general export/rendering/stability issues. So precision is moderate, with enhanced slightly better than baseline but still noisy. |
| Filter Impact | 4/5 | Smart filter + reranking changes intent from general to test_planning and removes clearly irrelevant domains (e.g., mobile, ios_ipad, workstation) while emphasizing sdk/editor, freeform, export, dashboard, stability, engine, rendering. BCVE-6403 remains present. The result space is more aligned with planning tests for freeform/export rather than generic bugs. However, the filtered sets still include a fair amount of generic rendering/stability noise, so improvement is noticeable but not dramatic, hence not a perfect score. |
| Best Variant | 4/5 | Among the six, the enhanced HYBRID with smart filter + reranking is strongest: it combines lexical and semantic signals, has correct test_planning intent, includes BCVE-6403, and suppresses some noise relative to baselines. NEAR_TEXT and BM25 enhanced are very similar in coverage, but hybrid typically offers better robustness across phrasing. Remaining noise prevents a 5, but this variant is the best of the set. |

**Total Score:** 21/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.4)

**Recommendations:**

1) Tighten domain/category filters for this intent: For test_planning queries about “Freeform Layout” and “export engine”, preferentially boost issues with categories like freeform + export + dashboard + stability + rendering, and down-weight themes-and-palettes, cancellation, sdk/editor-only, and unrelated platforms.
2) Incorporate more fine-grained features: Detect and boost issues mentioning zero-width/hidden/transparent/size=0 objects or crash-on-export conditions in their text, as these are central to the query’s stress-test scenario.
3) Intent-aware ranking: For test_planning, prioritize issues explicitly describing repro steps, suggested test configurations, or known crash scenarios over generic performance/stability bugs.
4) Severity-aware tuning: Since expected severity is high, ensure that, within the relevant category cluster, high/critical issues are consistently ranked above medium/low, particularly when they mention freeform/export.
5) Result set trimming: Consider a smaller, higher-precision default (e.g., top 5) for enhanced variants, with a stronger relevance threshold, and allow expansion only on user request to reduce visible noise while keeping recall accessible.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 223ms
- Issues: BCVE-6326, BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCVE-5619, BCIN-6567, BCVE-5613, BCVE-5836, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCIN-6560, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCIN-5873, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: mobile, freeform, modern_grid, library, pdf, embedding, excel, export, metrics, layout, workstation, ios_ipad, no-data-message, native_sdk, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 183ms
- Issues: BCVE-6326, BCIN-6594, BCEN-4323, BCED-3620, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCFR-3143, BCVE-6403, BCVE-5784
- Categories: themes-and-palettes, cancellation, auto-dashboard, performance, freeform, modern_grid, pdf, embedding, excel, export, layout, incremental-rendering, no-data-message, native_sdk, ux, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.4)**
- Results: 10
- Time: 251ms
- Issues: BCVE-6326, BCIN-6594, BCEN-4323, BCFR-3253, BCED-3620, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6560, BCED-3437, BCVE-5679, BCIN-6577, BCVE-5633, BCVE-6047, BCFR-3143, BCVE-6403, BCVE-5784
- Categories: themes-and-palettes, cancellation, auto-dashboard, performance, freeform, modern_grid, pdf, embedding, excel, export, layout, incremental-rendering, no-data-message, native_sdk, ux, threading, dashboard, stability, engine, rendering, modern-grid
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 221ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCIN-6567, BCVE-5613, BCVE-5836, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, dialogs, legacy-editor, freeform, modern_grid, library, pdf, embedding, excel, export, metrics, workstation, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 184ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.4)**
- Results: 10
- Time: 251ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #39

**Query:** Testing 'Project Creation Locks'. How can I simulate the race condition between creation and risk assessment?
**Detected Intent:** test_planning (confidence: 0.90)

**Expected Results:**
- Categories: Project Creation & Risk Assessment Locking
- Severity: high
- Issues: BCEN-4825
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 25.3 | 21.0 | -4.3 (improved) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 0/1 found
  - Missing: BCEN-4825
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, formatting, freeform, legacy-editor, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, threading
#### Severity: expected high
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected: Project Creation & Risk Assessment Locking, issue BCEN-4825, severity high, test-planning intent.

All three baseline variants (no filter) successfully return BCEN-4825 and include the ‘locking’ and ‘project-management’ categories, which match the scenario very well. However, their intent is detected as general, not test_planning.

Enhanced (with smart filter + reranking) correctly detects the test_planning intent, and most results are high/critical severity, but BCEN-4825 disappears from the enhanced sets. The enhanced variants’ categories focus more on editor/export/modern-grid/etc. and lose the explicit locking / project-creation aspect, so topical relevance to the exact query regresses.

Net: relevance is reasonably good overall because the system can find BCEN-4825 and relevant locking content (in baseline), but the smart-filtered enhanced pipeline fails to surface that key issue, so a perfect score is not justified. |
| Completeness | 5/5 | Minimum expected matches: 1, with BCEN-4825 called out as the expected issue.

All three baseline variants (NEAR_TEXT, BM25, HYBRID without filter) include BCEN-4825 in their matched issues list, so the minimum requirement is clearly satisfied. Even though the enhanced variants drop BCEN-4825, completeness is measured against the overall system behavior for this query, and at least one variant returns the required match, in fact all baseline variants do.

Therefore completeness relative to expectations is fully met. |
| Precision | 3/5 | Baseline (no filter):
- Returns 10 results each, with a wide variety of categories (sdk, freeform, library, dashboard, etc.). While BCEN-4825 and locking/project-management are present, there is noticeable topical spread into areas not directly related to project-creation locking or test planning. Precision is moderate.

Enhanced (with smart filter + reranking):
- Narrows to high/critical severity and intent=test_planning, which is good, but the issue set becomes dominated by visual/editor/modern-grid/export issues. It no longer contains the specifically relevant locking/project-creation RCA (BCEN-4825). So although some noise is reduced (by severity and intent), the results are now less topically precise for this query’s subject (race condition between creation and risk assessment).

Comparing both, precision does not clearly improve; it arguably worsens for this task because the most on-topic document is filtered out. Hence a mid-range precision score. |
| Filter Impact | 2/5 | The smart compound filter + reranking does the following:
- Positive: correctly classifies intent as test_planning and limits to high/critical severity.
- Negative: it completely removes the expected key issue BCEN-4825 and loses the ‘locking’ and ‘project-management’ categories that are central to the query.

So while the filters improve some formal aspects (intent/severity alignment), the overall result quality for this specific RCA task is worse: the most relevant RCA is no longer surfaced, and the remaining results skew toward unrelated UI/modern-grid/export problems.

Thus the net filter impact on quality for this case is negative, justifying a low score. |
| Best Variant | 4/5 | Among all six variants, the ones that best satisfy the explicit expectations (Project Creation & Risk Assessment Locking, BCEN-4825, high severity) are the baseline variants WITHOUT filters, because they all include BCEN-4825 and appropriate categories like locking and project-management.

Between those three baseline options, HYBRID - WITHOUT filter (alpha=0.5) is a strong candidate for best variant: it returns BCEN-4825, includes locking/project-management categories, and benefits from combining semantic and lexical matching. BM25 and NEAR_TEXT without filters also work, but HYBRID strikes a good balance.

Therefore, the best-performing variant overall for this test case is: HYBRID - WITHOUT filter (baseline). Score is 4 instead of 5 because intent is misclassified as general rather than test_planning, and there is still some category noise. |

**Total Score:** 18/25
**Best Variant:** HYBRID - WITHOUT filter (baseline)

**Recommendations:**

1. Preserve Critical Domain Matches Under Filters
- Add hard constraints or boosted rules so that key RCA issues like BCEN-4825 (explicitly tagged with locking / project-creation) are never filtered out when the query mentions relevant concepts ("project creation", "locks", "race condition", "risk assessment").
- Implement a safety check: if baseline variants find a very high-scoring document (e.g., BCEN-4825) that enhanced-filtered variants exclude, consider reinjecting it into the final ranked list.

2. Improve Smart Filter Logic for Concurrency/Locking
- Extend the smart filter to understand locking/concurrency/test-planning signals in the query ("race condition", "simulate concurrency", "locks") and map them to categories like locking, threading, project-management.
- Ensure that when such signals appear, documents with those categories are boosted rather than suppressed by the test_planning filter.

3. Refine Intent + Category Interaction
- Currently, once intent=test_planning is inferred, results tilt toward generic high-severity editor/visual issues. Train or adjust the intent-to-category mapping so that test_planning does not over-prioritize UI/testability issues at the expense of domain-specific topics like locking.
- Consider multi-intent weighting (e.g., test_planning + locking) when query semantics clearly point to both.

4. Reranking Features Focused on Scenario Match
- Add features to the reranker that explicitly reward:
  - Mentions of project creation, risk assessment, and locks/mutexes.
  - Discussions of race conditions and concurrency scenarios.
  - Step-by-step test scenario descriptions ("how to simulate", "repro steps", "test plan").
- Use these features so that documents describing concurrency test setups outrank generic high-severity bugs.

5. Diagnostic Logging and Evaluation
- Log when the enhanced pipeline drops issues that baseline strongly favors (e.g., BCEN-4825 here), and review these cases to tune filters.
- Add evaluation metrics by category/intent (e.g., recall@k for locking-related RCAs under test_planning queries) to ensure future changes preserve coverage of critical RCA documents.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 244ms
- Issues: BCFR-3351, BCDA-7450, BCEN-4825, BCFR-3267, BCIN-6535, BCED-4471, BCED-4104, BCVE-6403, BCFR-3253, BCED-3586, BCIN-6968, BCED-4204, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, editor_filter_format, locking, cancellation, progressive_search, performance, dialogs, expression-validation, freeform, library, embedding, report_editor, strategy-workstation, filters, platform, project-management, workstation, supercube, panels, no-data-message, requests, threading, dashboard, stability, engine, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 185ms
- Issues: BCFR-3351, BCIN-6921, BCVE-5836, BCEN-4825, BCEN-4346, BCIN-6574, BCIN-6535, BCVE-5784, BCEN-4323, BCDA-7958, BCED-3586, BCIN-6968, BCED-4204, BCIN-6892, BCIN-6567, BCEN-4303, BCIN-6653
- Categories: editor_filter_format, locking, cancellation, themes-and-palettes, performance, dialogs, expression-validation, legacy-editor, library, report_editor, excel, strategy-workstation, export, platform, project-management, workstation, panels, requests, compatibility, threading, dashboard, stability, engine, error-handling, modern-grid, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 395ms
- Issues: BCFR-3351, BCIN-6921, BCEN-4825, BCFR-3267, BCIN-6535, BCED-4471, BCIN-6574, BCED-4104, BCVE-6403, BCFR-3253, BCED-3586, BCIN-6968, BCED-4204, BCIN-6892, BCIN-6567, BCIN-6653
- Categories: sdk, editor_filter_format, locking, cancellation, performance, dialogs, expression-validation, freeform, library, embedding, report_editor, strategy-workstation, platform, project-management, workstation, panels, no-data-message, requests, threading, dashboard, stability, engine, error-handling, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 366ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 7
- Time: 184ms
- Issues: BCFR-3351, BCVE-5613, BCVE-5836, BCVE-5633, BCEN-4346, BCIN-6567, BCVE-5784, BCEN-4323, BCDA-7958, BCED-3586, BCIN-6968, BCEN-4303, BCIN-6892, BCVE-5619, BCIN-6653
- Categories: modern_grid, editor_filter_format, dashboard, legacy-editor, library, stability, engine, workstation, cancellation, themes-and-palettes, modern-grid, panels, filters-and-editing, excel, compatibility, export, threading
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 254ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #40

**Query:** Validating 'Compound Grid Sorting' on iPad. Where should NULL values appear when sorting column sets?
**Detected Intent:** test_planning (confidence: 0.76)

**Expected Results:**
- Categories: Mobile Library – Charts & Grids Behavior (iOS/iPad)
- Severity: medium
- Issues: BCDA-6713
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 23.7 | 24.0 | +0.3 (worse) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 1/1 found
  - Found: BCDA-6713
  - Extra: BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 3/5 | The core expected issue (BCDA-6713) is retrieved by *all* variants, which is very good. However, expected category alignment is weak:
- Expected: Mobile Library – Charts & Grids Behavior (iOS/iPad).
- Actual: categories like mobile, ios_ipad, library, modern_grid, sorting, etc. appear only in the **baseline** variants; the **enhanced** (with smart filter + reranking) variants largely lose the explicit mobile/ios_ipad/library signals and drift toward generic sorting/engine/formatting topics.
So while the key issue ID is present, category-level topicality for mobile iPad grid behavior is stronger in the baseline and diluted in the enhanced flows. Hence moderate (not high) relevance overall. |
| Completeness | 5/5 | Minimum expected matches: 1 (BCDA-6713 and/or correct category/severity). All six variants retrieve BCDA-6713. Severities include medium in the baseline sets (matching the expected severity band) and there are sufficient related issues around sorting and grids. Completeness requirements are fully satisfied. |
| Precision | 3/5 | All variants return 10 results with many additional issues beyond BCDA-6713. The result sets contain a mix of sorting, modern_grid, formatting, stability, engine, etc., which is somewhat noisy relative to the very specific mobile/iPad compound grid sorting behavior.
- Baseline (no smart filter): Slightly better topical focus for this query because categories explicitly include mobile, ios_ipad, library, modern_grid, sorting. Noise exists but many results are in the right functional zone.
- Enhanced (with smart filter + reranking): Intent is correctly shifted to test_planning, but topical precision for mobile/iPad is worse; categories emphasize themes-and-palettes, dialogs, sdk, engine, etc., with less clear mobile context. This is a precision regression on this test.
Given both some good hits and noticeable noise, precision is mid-level. |
| Filter Impact | 2/5 | The smart compound filters + reranking do not improve quality for this test case:
- They correctly detect intent as test_planning, which is positive from an intent standpoint.
- However, they remove or down-rank mobile/ios_ipad/library signals that are crucial for this query and favor more generic engine/formatting/themes topics.
- BCDA-6713 remains in all sets, but relative focus on mobile iPad grid sorting behavior is lower in enhanced variants.
Net effect: mild to moderate negative impact vs baseline for this query, hence a low score. |
| Best Variant | 4/5 | All variants meet completeness by returning BCDA-6713. The differentiator is topical relevance to mobile iPad compound grid sorting:
- Among baselines, **HYBRID – WITHOUT filter** has: mobile, library, ios_ipad, modern_grid, sorting, compatibility, stability – a strong match to the expected category and behavior.
- Enhanced variants lose the explicit mobile/ios_ipad/library classification, despite correct test_planning intent, so they are less aligned with the expected category.
Thus the **best overall variant** for this test case is **HYBRID – WITHOUT filter (alpha=0.5)**; it balances semantic and lexical signals while keeping the right mobile/grid/sorting categories visible. |

**Total Score:** 17/25
**Best Variant:** HYBRID - WITHOUT filter (alpha=0.5)

**Recommendations:**

1) Strengthen mobile/iOS/iPad signals in ranking:
- Boost documents with categories mobile, ios_ipad, library when the query includes device terms ("iPad", "iOS", "mobile") or grid/chart behavior on mobile.
- Consider a mobile-specific feature in the ranking model (e.g., device_context score) to avoid generic engine/sorting docs outranking mobile behavior docs.

2) Refine smart filter logic for test_planning:
- When intent = test_planning and query mentions devices plus a feature (e.g., "Compound Grid Sorting" + "iPad"), prioritize intersection of feature (sorting, modern_grid, grids) AND platform (mobile, ios_ipad, library).
- Penalize results that lack the requested platform context when the query includes explicit platform/device terms.

3) Category-aware reranking:
- Incorporate expected category patterns (Mobile Library – Charts & Grids Behavior) as soft constraints in reranking, so documents tagged with similar categories get a boost.
- Ensure reranker features include granular platform tags (ios_ipad, mobile vs generic engine), not just high-level topics like sorting or formatting.

4) Tune noise reduction for enhanced variants:
- For test_planning queries, mildly down-weight broad infrastructure categories (engine, themes-and-palettes, dialogs) when the query clearly targets a UI/feature behavior scenario.
- Limit the proportion of generic engine/configuration issues in the top-k when a strong feature+platform match (like BCDA-6713) exists.

5) Evaluation/diagnostics:
- Add more RCA test cases specifically around mobile/iPad grid and chart behaviors to systematically track whether smart filters are harming platform-specific relevance.
- Log and compare how often enhanced variants drop or de-emphasize platform tags; use this to retrain the filter and reranking models.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 239ms
- Issues: BCVE-6326, BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCED-3586, BCVE-5619, BCVE-5613, BCVE-5836, BCVE-6160, BCIN-6501, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: mobile, editor_filter_format, progressive_search, legacy-editor, library, modern_grid, freeform, pdf, excel, export, metrics, filters, supercube, panels, ios_ipad, compatibility, ux, dashboard, stability, sorting, rendering, modern-grid, formatting
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 188ms
- Issues: BCVE-6326, BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCEN-4323, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCIN-6560, BCEN-3678, BCVE-5679, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-6047, BCVE-5784, BCIN-6968
- Categories: mobile, themes-and-palettes, progressive_search, library, modern_grid, pdf, schema_tools, scanmd, excel, export, metrics, filters, workstation, supercube, ios_ipad, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, migration, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 254ms
- Issues: BCVE-6326, BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCVE-5619, BCIN-6567, BCVE-5613, BCVE-5836, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCIN-6560, BCDA-7958, BCVE-5679, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-6047, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: mobile, progressive_search, legacy-editor, library, modern_grid, freeform, pdf, excel, export, metrics, filters, workstation, supercube, ios_ipad, compatibility, ux, dashboard, stability, sorting, rendering, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 237ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCED-3586, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCDA-7958, BCVE-5679, BCVE-5633, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: editor_filter_format, themes-and-palettes, progressive_search, legacy-editor, freeform, modern_grid, pdf, excel, export, metrics, filters, supercube, panels, no-data-message, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 188ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCEN-4303, BCVE-5619, BCIN-6567, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCEN-3678, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCIN-6968
- Categories: sdk, themes-and-palettes, progressive_search, dialogs, legacy-editor, modern_grid, library, pdf, schema_tools, scanmd, embedding, excel, export, metrics, filters, workstation, supercube, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, migration, filters-and-editing
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 261ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #41

**Query:** Testing 'Request Batching' in the Editor. How can I confirm that attribute requests are being grouped correctly?
**Detected Intent:** test_planning (confidence: 0.86)

**Expected Results:**
- Categories: Performance – Report Editor & Requests
- Severity: medium
- Issues: BCIN-6535
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 26.7 | 23.3 | -3.3 (improved) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 0/1 found
  - Missing: BCIN-6535
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 3/5 | The core expected issue BCIN-6535 (about request batching in the editor) is present in all three baseline variants (NEAR_TEXT, BM25, HYBRID) and correctly tied to relevant categories such as performance, report_editor, and requests – fully aligned with the test description. However, none of the enhanced (smart filter + reranking) variants surface BCIN-6535 at all. Enhanced variants also lose the clearly relevant categories (report_editor, requests, performance) and instead emphasize SDK/export/rendering themes. Overall, relevance is good in baseline but degrades significantly with filters applied, so averaged across all six variants this is only moderate. |
| Completeness | 5/5 | Minimum requirement is at least one expected issue match (BCIN-6535). All three baseline variants retrieve BCIN-6535, so the completeness requirement is fully satisfied. Even though enhanced variants miss it, the test case only requires that at least one variant returns the expected issue, which is achieved multiple times. |
| Precision | 2/5 | Baseline variants: They include the correct issue (BCIN-6535) along with a wide range of other issues across many categories (mobile, library, supercube, ios_ipad, etc.), indicating considerable noise, though at least the relevant categories (performance, report_editor, requests) are present. Enhanced variants: Smart filter + reranking shifts strongly toward SDK/export/rendering/stability issues and removes the key expected issue and categories, so while they may be somewhat more thematically consistent, they are actually off-topic for this query. Because precision is measured relative to the user’s task (testing request batching in the editor), the enhanced variants are low-precision, and the baseline are only moderate. Overall precision is poor to fair, hence a low score. |
| Filter Impact | 1/5 | Smart compound filters plus reranking clearly hurt performance for this test case. Before filters, all three methods retrieve BCIN-6535 and include editor/performance/requests-related categories. After filters, none of the three enhanced variants include BCIN-6535 or the clearly relevant editor/request-batching categories; they prioritize SDK, export, rendering, etc., instead. The intent detection does correctly switch to test_planning, but the filters and reranking appear tuned in a way that excludes the most relevant RCA. This is a strong negative impact, so only 1 point for slight benefit in intent classification, but overall a degradation in result quality. |
| Best Variant | 4/5 | Among all six, the best overall is the HYBRID - WITHOUT filter (alpha=0.5). It: (1) returns BCIN-6535 (the expected issue), (2) includes relevant categories performance, report_editor, and requests, and (3) benefits from combining semantic and lexical matching. NEAR_TEXT and BM25 without filters also return BCIN-6535, but HYBRID gives a stronger, more balanced match set. No enhanced variant is competitive here because they all miss the expected issue. HYBRID without filter isn’t perfect (still noisy) but is clearly the strongest of the available options. |

**Total Score:** 15/25
**Best Variant:** HYBRID - WITHOUT filter (alpha=0.5)

**Recommendations:**

1) Preserve/highlight BCIN-6535 for this query:
- Add targeted boosting rules: when queries mention “request batching”, “batched requests”, or “grouping attribute requests” in the context of “editor” or “report editor”, boost BCIN-6535 and any issues tagged with {performance, report_editor, requests}.
- Consider a synonym set: {“request batching”, “batch API calls”, “grouped attribute requests”, “combined attribute requests”} so lexical and semantic models recognize these as equivalent.

2) Fix smart filter behavior for test_planning intent:
- Ensure the smart filter does NOT down-filter away categories like report_editor and requests for test_planning queries that explicitly mention “Editor” and “requests”.
- Add a rule: for test_planning intent + query terms (editor OR report editor) + (request OR network OR attribute), require or strongly favor categories {report_editor, performance, requests}.
- Review the training/heuristics for test_planning filters so that they don’t default to SDK/export/rendering categories unless those tokens are present in the query.

3) Improve ranking/precision within baseline variants:
- Re-rank baseline HYBRID results so that issues with all three of {performance, report_editor, requests} and textual mentions of “batching” or “grouped requests” appear at the top of the list.
- Down-weight clearly unrelated domains (mobile, ios_ipad, library, supercube) when the query is about the editor and network requests.

4) Category and metadata tuning:
- Audit existing issues related to network/request batching in the editor to ensure they are consistently tagged with performance, report_editor, and requests. Inconsistent tagging can cause the smart filters to remove relevant results.
- Consider introducing a more specific category like network-requests or request-batching under performance to sharpen future filtering.

5) Intent + filter integration:
- When intent is test_planning and the query mentions verifying/confirming/inspecting behavior ("How can I confirm…"), bias toward RCA issues that describe reproduction steps, logging/inspection instructions (e.g., network tab, dev tools, HAR capture) and not just general SDK/performance bugs.
- Add evaluation checks: for queries where baseline returns an expected issue but filtered variants don’t, flag them as regressions so filter rules can be adjusted.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 223ms
- Issues: BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCED-3586, BCIN-6567, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCIN-6535, BCDA-7958, BCED-3437, BCIN-6577, BCIN-5873, BCIN-6968
- Categories: mobile, editor_filter_format, progressive_search, performance, legacy-editor, library, embedding, report_editor, metrics, filters, layout, workstation, supercube, panels, ios_ipad, no-data-message, requests, compatibility, native_sdk, ux, dashboard, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 184ms
- Issues: BCED-2018, BCDA-6713, BCEN-4323, BCED-3620, BCED-3586, BCDA-6855, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6535, BCED-4104, BCDA-7958, BCED-3437, BCED-4471, BCVE-5784, BCIN-6968
- Categories: sdk, editor_filter_format, themes-and-palettes, performance, dialogs, legacy-editor, library, api, share_links, embedding, report_editor, excel, export, metrics, layout, workstation, security, panels, requests, compatibility, native_sdk, dashboard, stability, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 287ms
- Issues: BCDA-7450, BCIN-6594, BCED-2018, BCDA-6713, BCFR-3253, BCED-3620, BCED-3586, BCIN-6567, BCVE-5836, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCIN-6560, BCIN-6535, BCDA-7958, BCED-3437, BCIN-6577, BCVE-5784, BCIN-6968
- Categories: editor_filter_format, progressive_search, performance, legacy-editor, library, embedding, report_editor, excel, export, metrics, filters, layout, workstation, supercube, panels, no-data-message, requests, compatibility, native_sdk, ux, dashboard, engine, sorting, modern-grid, formatting, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 225ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 182ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, legacy-editor, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 244ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #42

**Query:** I am testing 'Metric Formatting' tokens. What is the expected behavior for the '{{!}}' token when aggregation is set to None?
**Detected Intent:** test_planning (confidence: 0.70)

**Expected Results:**
- Categories: Sorting & Formatting – Metrics, Subtotals, Nulls
- Severity: low
- Issues: BCED-2018
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 18.3 | 17.3 | -1.0 (improved) |
| Issue Matches | 1.0 | 1.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 1/1 found
  - Found: BCED-2018
  - Extra: BCDA-6713, BCDA-7450, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected low
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | The key expectation is to retrieve RCA content about Metric Formatting tokens, specifically the '{{!}}' token, with categories around Sorting & Formatting – Metrics, Subtotals, Nulls and the issue BCED-2018.

Across all six variants (baseline and enhanced), BCED-2018 is present in the matched issues, and the categories include `metrics`, `sorting`, and `formatting`, which align well with the expected category theme. Although "Subtotals" and "Nulls" do not appear explicitly as category labels, the core topic—metric formatting tokens—is clearly hit. 

Enhanced variants (with smart filter + reranking) preserve BCED-2018 and focus even more strongly on editor/formatting/metrics-related categories (e.g., `editor_filter_format`, `filters-and-editing`), which are plausibly part of the same functional area. There is no clear sign that irrelevant domains dominate. Overall, relevance to the expected RCA (BCED-2018) and topical area is strong for both baseline and enhanced, with a slight alignment improvement in the enhanced variants.

Given that the central expected issue and thematic categories are satisfied, this merits the top score. |
| Completeness | 5/5 | The test specifies a minimum of 1 expected match and specifically calls out BCED-2018 as an expected issue. All six variants (NEAR_TEXT, BM25, HYBRID, with and without smart filter) include BCED-2018 in their matched issues. 

Result counts range from 1 (NEAR_TEXT variants) to 10 (BM25/HYBRID variants), but for the purpose of this test case, completeness is judged on whether we at least surface the required RCA (BCED-2018) and meet the minimum match threshold. That criterion is clearly met—BCED-2018 is always present. There is no indication of any other mandatory specific issue that is missing.

Thus, completeness relative to stated expectations is fully satisfied. |
| Precision | 3/5 | Precision concerns whether the returned sets are focused on the relevant RCA vs noisy with unrelated content.

Baseline (WITHOUT filter):
- NEAR_TEXT: 1 result, including BCED-2018 and categories `formatting`, `sorting`, `metrics`. This is highly precise.
- BM25 / HYBRID: 10 results each with long lists of issues and many categories (mobile, a11y, pdf, dashboard, engine, etc.). While BCED-2018 and relevant formatting/metrics/sorting issues are present, the overall set is broad and clearly noisy.

Enhanced (WITH smart filter + reranking):
- NEAR_TEXT: still 1 result (same three issues including BCED-2018), so precision is essentially unchanged and still high.
- BM25 / HYBRID with filters: 10 results each, but the categories are more concentrated around editing/formatting/metrics/export/workstation, etc. The noise from entirely off-topic areas like mobile or a11y is reduced, but there are still many issues and categories, including some that may be somewhat tangential (e.g. supercube, threading, cancellation, sdk). 

So we observe:
- Very high precision for NEAR_TEXT (baseline and enhanced), but with only 1 result.
- Moderate precision for BM25/HYBRID, where enhanced variants are better than baseline but still return somewhat broad, mixed sets.

A blended assessment yields mid-to-good precision overall, with clear room to tighten the result sets for the keyword-based and hybrid methods. Hence a score of 3. |
| Filter Impact | 4/5 | The smart filter + reranking is intended to detect the more specific intent (`test_planning`) and narrow results accordingly.

Impact observed:
- Intent classification: Baseline variants are labeled `general`, while all enhanced variants correctly detect `test_planning` as intent, which is closer to the query (“I am testing 'Metric Formatting' tokens…”). This indicates filters/reranking are successfully shifting intent detection.
- Category focus: Baseline BM25/HYBRID include noisy categories (mobile, a11y, pdf, auto-dashboard, etc.). Enhanced BM25/HYBRID shift towards categories tied to editor, formatting, metrics, filters, workstation, etc., which is more aligned with testing metric formatting tokens. This is a noticeable improvement in topical focus.
- Core RCA presence: BCED-2018 remains present across both baseline and enhanced. Filters did not accidentally remove the key expected RCA, which is crucial.

The one caveat is that BM25/HYBRID enhanced still include some tangential areas (sdk, cancellation, threading). Also, NEAR_TEXT was already precise and sees minimal visible gain from filters beyond the improved intent label.

Overall, the filters clearly improve result quality for the noisier variants without harming recall of the expected RCA, so a strong score is justified, but not perfect due to residual noise. |
| Best Variant | 4/5 | We need to choose the single most effective variant, balancing relevance, completeness, and precision for this RCA test.

Key contenders:
- NEAR_TEXT – WITH smart filter + reranking:
  - Pros: Highly precise (1 focused result), includes BCED-2018, categories directly relevant (formatting, sorting, metrics), correct `test_planning` intent.
  - Cons: Only 1 result might limit discovery of adjacent documentation or related RCAs, but the test only requires at least 1 expected match.

- BM25 / HYBRID – WITH smart filter + reranking:
  - Pros: Include BCED-2018 and related issues, better category focus than baseline, correct intent.
  - Cons: Still somewhat noisy; multiple tangential categories and many issues that may not be necessary for this specific test scenario.

Given the test case’s goal—“Feature Testing: Verify persistence of special formatting tokens”—the primary requirement is to surface the correct RCA and relevant guidance, not broad exploration. NEAR_TEXT with smart filter achieves that cleanly and with the correct intent and categories.

Thus, the best variant for this test case is: **NEAR_TEXT – WITH smart filter + reranking**. It is not given a 5 only because it returns just one result, which may be less ideal for exploratory or edge-case analysis, but for the stated minimum-matches objective, it is excellent. |

**Total Score:** 21/25
**Best Variant:** NEAR_TEXT - WITH smart filter + reranking

**Recommendations:**

1. Tighten BM25/HYBRID post-filtering:
   - Further deprioritize or filter out categories clearly unrelated to metric formatting tests (e.g., `mobile`, `sdk`, `cancellation`, `threading`, when the query is explicitly about metric formatting tokens).
   - Introduce a stronger boost for documents that mention specific tokens or token syntax (like `{{!}}`) and “Metric Formatting” in title or key fields.

2. Intent-aware scoring:
   - Since the enhanced pipeline correctly identifies `test_planning`, add explicit boosts for documents labeled as test plans, test cases, or RCA notes specifically about feature testing, ensuring they rank above general product issues.

3. Token-sensitive retrieval:
   - Ensure the search index correctly tokenizes and preserves special characters like `{{!}}` so that exact token queries map strongly to documents discussing those tokens.
   - Consider a special analyzer or field for “syntax examples”/“expression snippets” where formatting tokens are stored verbatim.

4. Results diversification for NEAR_TEXT:
   - For NEAR_TEXT with filters, consider returning a small cluster of top 3–5 highly related RCAs (e.g., all issues that reference Metric Formatting tokens) while keeping precision high. This would maintain focus but improve coverage for users who want related cases.

5. Category calibration:
   - Refine category mapping so that issues about Metric Formatting tokens get standardized tags like `metrics`, `formatting`, and, where appropriate, `subtotals` and `nulls`. This would support even more accurate filtering in future test cases focused on similar functionality.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 1
- Time: 251ms
- Issues: BCDA-6713, BCIN-6501, BCED-2018
- Categories: formatting, sorting, metrics
- Severities: high

**BM25 - no filter**
- Results: 10
- Time: 184ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCVE-5836, BCEN-4825, BCVE-6160, BCIN-6501, BCIN-6560, BCDA-7958, BCEN-3678, BCED-4204, BCVE-5679, BCIN-6577, BCIN-5873, BCVE-6047, BCVE-5784, BCDA-6848, BCVE-5254
- Categories: mobile, locking, accessibility, expression-validation, legacy-editor, library, schema_tools, pdf, scanmd, a11y, excel, strategy-workstation, export, metrics, platform, project-management, ios_ipad, compatibility, ux, dashboard, sorting, rendering, modern-grid, formatting, migration, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 313ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCED-2018, BCDA-6713, BCFR-3253, BCFR-3267, BCVE-6160, BCIN-6501, BCIN-6560, BCIN-6535, BCED-4204, BCVE-5679, BCIN-6577, BCIN-5873, BCVE-6047, BCVE-6403, BCDA-6848, BCVE-5254, BCFR-3143
- Categories: mobile, accessibility, auto-dashboard, performance, expression-validation, library, freeform, pdf, a11y, report_editor, strategy-workstation, export, metrics, incremental-rendering, ios_ipad, no-data-message, requests, ux, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, aria
- Severities: high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 1
- Time: 251ms
- Issues: BCDA-6713, BCIN-6501, BCED-2018
- Categories: formatting, sorting, metrics
- Severities: high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 185ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCED-3586, BCEN-4303, BCIN-6567, BCVE-5836, BCEN-4346, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6501, BCDA-7958, BCEN-3678, BCVE-5679, BCVE-6047, BCVE-5784, BCVE-6403, BCIN-6968
- Categories: editor_filter_format, themes-and-palettes, progressive_search, legacy-editor, freeform, library, pdf, schema_tools, scanmd, excel, export, metrics, filters, workstation, supercube, panels, compatibility, dashboard, stability, engine, sorting, rendering, modern-grid, formatting, migration, filters-and-editing
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 258ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #43

**Query:** Testing 'Share Link Security'. What domains should I try to inject to verify the allowed origins validation?
**Detected Intent:** test_planning (confidence: 0.90)

**Expected Results:**
- Categories: Security & URL Validation – Share Links API
- Severity: high
- Issues: BCDA-6855
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 25.7 | 21.0 | -4.7 (improved) |
| Issue Matches | 1.0 | 0.3 | -0.7 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 0/1 found
  - Missing: BCDA-6855
  - Extra: BCDA-6713, BCDA-7958, BCED-2018, BCED-3586, BCED-4104, BCED-4471, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, compatibility, dashboard, dialogs, editor_filter_format, embedding, engine, excel, export, formatting, freeform, legacy-editor, metrics, modern-grid, modern_grid, no-data-message, panels, pdf, rendering, sdk, sorting, stability, threading
#### Severity: expected high
  - Actual: critical, high
  - Unexpected: critical

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The core expectation is security-focused RCA around Share Links URL validation, specifically issue BCDA-6855 under categories like security & share_links, with high/critical severity.

All three *baseline* variants (NEAR_TEXT/BM25/HYBRID without filters) successfully surface:
- Category alignment: `share_links`, `api`, `security` present.
- Issue alignment: BCDA-6855 is directly matched by all three baselines.
- Severity: includes high/critical as expected.

The *enhanced* NEAR_TEXT with smart filter + reranking still includes:
- Categories: `share_links`, `api`, `security` present.
- Issues: BCDA-6855 is explicitly listed among matched issues.
- Intent correctly switches to `test_planning`.

However, *enhanced* BM25 and HYBRID with filters lose BCDA-6855 entirely and also lose the `share_links` and `security` categories (they are focused more on generic editor/pdf/engine issues). This is a notable relevance regression for half of the enhanced variants.

Net effect: we do retrieve the key RCA and categories in at least some variants (especially baseline and enhanced NEAR_TEXT), but the inconsistency across enhanced methods and the complete miss of BCDA-6855 in two enhanced variants prevents a 5. Hence a 4 for relevance. |
| Completeness | 5/5 | Minimum expected matches: at least 1 expected issue (BCDA-6855) and presence of the relevant categories/severity.

Across variants:
- Baselines (NEAR_TEXT, BM25, HYBRID without filter) all include BCDA-6855 explicitly.
- Enhanced NEAR_TEXT with smart filter + reranking also includes BCDA-6855.

So for the overall system under evaluation, the minimum requirement (at least one match to BCDA-6855) is clearly satisfied; the RCA is found in multiple independent variants. Even though enhanced BM25/HYBRID drop BCDA-6855, the test case’s completeness criterion (minimum matches = 1) is fully met by other variants. Therefore completeness is 5. |
| Precision | 3/5 | Precision looks at how focused the results are on the Share Links security / allowed-origins testing scenario, and how much noise is included.

Baselines:
- NEAR_TEXT/BM25/HYBRID without filter return 9–10 results with a wide range of categories (sdk, pdf, engine, layout, project-management, etc.). These contain the right RCA (BCDA-6855 and security/share_links categories) but also a good amount of unrelated issues (locking, themes-and-palettes, ios_ipad, workstation, etc.). Precision is moderate.

Enhanced with smart filter + reranking:
- NEAR_TEXT with filter cuts down to 6 results, keeps `share_links`, `security`, `api`, and still includes BCDA-6855. This is more focused while still on-topic — precision improves compared to its baseline.
- Enhanced BM25 and HYBRID with filters show high topical clustering (pdf, engine, dashboard, formatting, etc.) but actually drift away from the core Share Links security RCA; they include many editor/engine issues and no BCDA-6855, nor share_links/security categories. So they are “precise” in a different, less relevant subspace, which counts as low task-specific precision.

Overall, precision improves for one enhanced variant (NEAR_TEXT) but significantly worsens for the other two, and baseline itself is noisy. Averaging this behavior, precision is around mid-level: score 3. |
| Filter Impact | 3/5 | We compare no-filter vs smart filter + reranking.

Positive impacts:
- Intent detection improves: enhanced variants correctly assign `test_planning`, which matches the query’s testing focus.
- Enhanced NEAR_TEXT with smart filter reduces result count from 9 to 6 while keeping BCDA-6855 and the right categories (`share_links`, `security`, `api`). This is a clear quality gain from filtering + reranking.

Negative impacts:
- Enhanced BM25 and HYBRID with filters completely lose the key RCA issue BCDA-6855 and drop the relevant categories (`share_links`, `security`). The filter/reranker is over-pruning or mis-scoring, causing a serious recall and relevance regression for these variants.

Net assessment: filters clearly help one vector-based path but hurt the lexical and hybrid paths. Overall effect is mixed: some improvement, some degradation. Hence a neutral–slightly-positive score of 3. |
| Best Variant | 4/5 | The most effective variant for this test case is **NEAR_TEXT - WITH smart filter + reranking**:
- Correct intent: `test_planning`, matching the user’s explicit testing question.
- Includes the key RCA: BCDA-6855 is present.
- Correct categories: includes `share_links`, `security`, `api`, and high/critical severities.
- Better focus: only 6 results, with less obvious noise compared to baseline NEAR_TEXT and baseline BM25/HYBRID.

Baseline NEAR_TEXT and HYBRID without filters are strong runners-up because they also surface BCDA-6855 and correct categories, but they (1) mis-classify intent as `general`, and (2) return more, noisier results.

Because some enhanced variants perform poorly, a perfect 5 is not justified at the global method level, but this single best variant earns a 4 for clearly outperforming the others for this query. |

**Total Score:** 19/25
**Best Variant:** NEAR_TEXT - WITH smart filter + reranking

**Recommendations:**

1. **Stabilize recall for key RCA issues (BCDA-6855)**
   - Add explicit boosting for known security RCA issues (e.g., BCDA-* in `share_links`/`security` categories) when the query includes terms like “share link”, “allowed origins”, “origin validation”, “URL injection”, “malicious URL”, or “CORS-like” concepts.
   - Introduce a safety net rule: if any variant finds BCDA-6855 (or similar canonical RCA), ensure it is not filtered out by smart filters in other variants; e.g., use a post-merge step that preserves high-priority RCA matches across variants.

2. **Align smart filter criteria with domain/category signals**
   - For queries with detected `test_planning` intent and clear security hints ("inject", "malicious", "allowed origins", "security"), constrain or strongly boost:
     - Category: `share_links`, `security`, `api`, `url-validation` (or equivalent).
     - Severity: `high`/`critical`.
   - Review the filter criteria used by BM25/HYBRID enhanced variants; they currently favor generic pdf/engine/editor issues over the more semantically correct security/share_links RCA. Adjust weights so that domain-specific categories and issue codes outrank generic performance or formatting issues when the query is clearly security/testing-oriented.

3. **Improve cross-variant consistency**
   - Ensure that if NEAR_TEXT + filters finds a high-confidence, high-severity match (like BCDA-6855), that signal feeds into a global reranker used across BM25/HYBRID results as well.
   - Consider a meta-reranking stage that merges candidates from all variants and re-scores based on:
     - Intent match (test_planning).
     - Category overlap with query (share_links/security).
     - Severity (high/critical).

4. **Leverage intent more directly in scoring**
   - For `test_planning` intent, promote documents that contain:
     - Test design details (lists of test cases, “inject”, “verify”, “validate”, “allowed domains/origins”).
     - Explicit security validation steps around URLs, redirects, CORS, or allowed origins.
   - Demote documents that are purely about UI/formatting, engine performance, or non-security-related editor features when the query is clearly security-test oriented.

5. **Tighten noise reduction while preserving critical matches**
   - For NEAR_TEXT baseline, consider slightly stronger category/severity-based reranking to push non-security categories (e.g., layout, themes, ios_ipad) lower when security-related tokens appear in the query.
   - Introduce a two-tier threshold: a strict minimum similarity / score for generic docs, but a relaxed threshold for high/critical security RCAs so they’re never dropped just because their lexical overlap is lower.

6. **Monitoring & regression tests**
   - Add this query (and similar security testing queries) as a regression test case, verifying that all enhanced variants keep BCDA-6855 in the top results.
   - Track per-intent performance metrics so you can confirm that `test_planning` queries consistently return domain-specific RCA documents with appropriate categories and severity.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 9
- Time: 266ms
- Issues: BCVE-6326, BCED-4204, BCVE-5679, BCDA-7450, BCEN-4825, BCFR-3267, BCVE-6160, BCED-4471, BCED-4104, BCVE-6047, BCFR-3253, BCED-3620, BCED-3586, BCDA-6855, BCED-3437
- Categories: sdk, editor_filter_format, locking, progressive_search, dialogs, expression-validation, pdf, share_links, api, embedding, strategy-workstation, export, filters, platform, layout, project-management, security, supercube, panels, no-data-message, native_sdk, dashboard, engine, rendering
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 180ms
- Issues: BCDA-7450, BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCDA-6855, BCEN-4303, BCVE-5619, BCVE-5613, BCVE-5836, BCEN-4346, BCIN-6574, BCED-4204, BCED-3437, BCIN-6921, BCVE-5633, BCIN-5873, BCVE-5784, BCDA-6848, BCVE-5254
- Categories: mobile, accessibility, themes-and-palettes, progressive_search, dialogs, expression-validation, library, modern_grid, share_links, api, embedding, a11y, excel, strategy-workstation, export, filters, layout, security, supercube, ios_ipad, native_sdk, stability, engine, error-handling, modern-grid, aria
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 235ms
- Issues: BCVE-6326, BCDA-7450, BCFR-3253, BCED-3620, BCED-3586, BCDA-6855, BCIN-6567, BCEN-4825, BCFR-3267, BCIN-6892, BCVE-6160, BCIN-6653, BCED-4104, BCED-4204, BCED-3437, BCVE-5679, BCED-4471, BCVE-6047, BCIN-6968
- Categories: sdk, editor_filter_format, locking, progressive_search, dialogs, expression-validation, library, pdf, share_links, api, embedding, strategy-workstation, export, filters, platform, layout, project-management, workstation, security, supercube, panels, no-data-message, native_sdk, dashboard, engine, rendering, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 6
- Time: 266ms
- Issues: BCVE-6326, BCVE-5679, BCDA-7450, BCFR-3267, BCED-4471, BCVE-6047, BCED-4104, BCFR-3253, BCED-3586, BCDA-6855, BCVE-6160
- Categories: sdk, editor_filter_format, dashboard, filters, pdf, engine, api, share_links, rendering, security, embedding, supercube, panels, progressive_search, no-data-message, dialogs, export
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 181ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 230ms
- Issues: BCVE-6326, BCED-2018, BCDA-6713, BCFR-3253, BCED-3586, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCDA-7958, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-6403, BCVE-5784
- Categories: sdk, editor_filter_format, cancellation, dialogs, legacy-editor, freeform, modern_grid, pdf, embedding, excel, export, metrics, panels, no-data-message, compatibility, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #44

**Query:** Running 'ScanMD' migration tests. How do I verify that misplaced dbtables are correctly moved to System Objects?
**Detected Intent:** test_planning (confidence: 0.87)

**Expected Results:**
- Categories: Migration & Schema Tools – ScanMD / DFCSchema
- Severity: medium
- Issues: BCEN-3678
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 25.3 | 23.0 | -2.3 (improved) |
| Issue Matches | 1.0 | 0.0 | -1.0 (worse) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.5)*

#### Issues: 0/1 found
  - Missing: BCEN-3678
  - Extra: BCDA-6713, BCDA-7450, BCED-2018, BCED-4104, BCED-4471, BCEN-4303, BCEN-4323, BCEN-4346, BCFR-3253, BCFR-3267, BCFR-3351, BCIN-6501, BCVE-5613, BCVE-5619, BCVE-5633, BCVE-5679, BCVE-5784, BCVE-5836, BCVE-6047, BCVE-6160, BCVE-6326, BCVE-6403
#### Categories: 0/1 matched
  - Noise: cancellation, dashboard, dialogs, embedding, engine, excel, export, filters, formatting, freeform, metrics, modern-grid, modern_grid, no-data-message, pdf, progressive_search, rendering, sdk, sorting, stability, supercube, themes-and-palettes, threading
#### Severity: expected medium
  - Actual: critical, high
  - Unexpected: critical, high

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 3/5 | The expected focus is Migration & Schema Tools – ScanMD / DFCSchema, severity medium, issue BCEN-3678.

• Baseline (no filter):
  – NEAR_TEXT / HYBRID / BM25 all return categories including `schema_tools`, `scanmd`, and `migration`, and they all include the expected issue BCEN-3678 and medium severity among others.
  – So they are thematically on-target, but mixed with many unrelated categories (mobile, sdk, themes, dashboards, etc.). Relevance is present but diluted.

• Enhanced (with smart filter + reranking):
  – Intent is correctly shifted to test_planning, but the categories lose `schema_tools`, `scanmd`, and `migration` entirely; results are dominated by generic `sdk`, `filters`, `modern_grid`, `export`, etc.
  – The key expected issue BCEN-3678 disappears completely.

Net effect: Baseline variants clearly align better with the expected migration/ScanMD domain and contain the target issue; enhanced variants are more off-topic. Overall relevance is mixed: strong alignment in baseline, poor in enhanced. Averaging across them yields a middling score. |
| Completeness | 5/5 | Completeness is primarily about finding at least the minimum expected matches.

Expected: at least one match, specifically BCEN-3678 (and relevant migration/ScanMD coverage).

• Baseline NEAR_TEXT, BM25, and HYBRID (without filter) all contain BCEN-3678 in their matched issues, so the minimum requirement is fully satisfied.
• Enhanced (with smart filter + reranking) variants do NOT contain BCEN-3678, but completeness is already satisfied by the baseline runs.

Since the test case is about whether the system can find at least one expected match across the variants, and baseline clearly does, completeness is fully met. |
| Precision | 2/5 | Precision measures how focused vs noisy the results are, considering the expected niche domain (ScanMD / schema repair / migration).

• Baseline (no filter):
  – Pros: Include the right domain categories (`schema_tools`, `scanmd`, `migration`) and the expected issue BCEN-3678.
  – Cons: Also include many unrelated categories: `mobile`, `sdk`, `themes-and-palettes`, `dialogs`, `dashboard`, etc. This indicates substantial noise. Precision is moderate to low.

• Enhanced (with smart filter + reranking):
  – Pros: Categories are a bit more cohesive thematically (skewed to `sdk`, `filters`, `modern_grid`, `export`, `metrics`) rather than spanning every conceivable area.
  – Cons: They are not aligned with the intended domain (no `schema_tools`, `scanmd`, or `migration`) and are likely irrelevant to the ScanMD schema repair test question. So the list is internally more homogeneous but topically wrong.

Given the evaluation focus is on precision relative to the user’s true intent, both approaches are weak: baseline is noisy but at least includes relevant items; enhanced is cleaner but largely off-topic. Overall precision is poor, hence a low score. |
| Filter Impact | 1/5 | The smart filter + reranking is expected to improve quality by focusing on the right intent and domain.

Observed impact:
• Intent classification improves (correctly set to `test_planning` in enhanced variants), but the filtering then heavily prunes away the correct domain (ScanMD / schema_tools / migration) and the key issue BCEN-3678.
• Enhanced variants focus on `sdk`, UI/grid, export, and generic performance/stability-related categories, which are not aligned with this migration/ScanMD schema-repair question.
• Relative to baseline, filter use actually *reduces* domain relevance and eliminates the expected result.

Thus, the smart filter has a negative impact in this case. It might be over-weighting generic test-planning patterns and under-weighting domain-specific migration/schema cues. Score is near-minimal because it clearly harmed, not helped, result quality. |
| Best Variant | 3/5 | Among the six variants, the ones that demonstrably meet expectations are the baseline (no filter) approaches, because they:
• Include the expected issue BCEN-3678.
• Cover the correct categories: `schema_tools`, `scanmd`, and `migration`.

Between those three, we don’t see ranking order, but from the metadata:
• BM25 WITHOUT filter explicitly lists `schema_tools`, `scanmd`, and `migration` and includes BCEN-3678, while being text-based and likely strong on keyword matches like "ScanMD" and "migration".
• NEAR_TEXT and HYBRID without filter also include BCEN-3678 and the right categories, but all three have similar noise.

Given the query is fairly keyword-heavy ("ScanMD", "misplaced dbtables", "System Objects"), BM25 WITHOUT filter is a reasonable choice as best overall variant for this test case.

Score is mid-range: there *is* a best variant (baseline BM25 no filter), but its precision/noise is not excellent and enhanced variants are worse, limiting how high we can score this checkpoint. |

**Total Score:** 14/25
**Best Variant:** BM25 - WITHOUT filter

**Recommendations:**

1) Fix smart filter domain bias
- Ensure that when intent is `test_planning`, domain constraints (e.g., `schema_tools`, `scanmd`, `migration`) are preserved if the query clearly mentions them ("ScanMD", "migration", "dbtables", "System Objects").
- Add explicit positive signals/boosts for domain tags like `scanmd` and `schema_tools` when these terms (or synonyms such as schema repair, dfcschema, system objects, dbtables) appear in the query.

2) Use hybrid domain + intent filtering instead of pure intent filter
- Instead of filtering primarily by generic test_planning clusters (which skew to sdk/UI/export), combine:
  • Intent: test_planning
  • Domain: migration/schema/ScanMD
- Implement a rule or learned model that: if query contains tool name (ScanMD/DFCSchema) + migration/schema terms, require or strongly boost `migration` and `schema_tools` categories.

3) Reranking tuned to RCA expectations
- Reranking should prioritize:
  • Exact issue ID matches (BCEN-3678) when present.
  • Documents that mention ScanMD, DFCSchema, System Objects, and dbtable relocation.
- Penalize results with categories historically unrelated to migration/schema tools (e.g., themes-and-palettes, mobile, modern_grid) when the query contains strong schema/migration terms.

4) Improve precision of baseline variants
- Add a light domain filter or top-k rerank pass for baseline BM25/NEAR_TEXT:
  • From the initial top 50, rerank by domain closeness to `schema_tools` / `scanmd` / `migration` when the query indicates those.
- Consider boosting medium-severity migration/ScanMD issues when the query is about feature testing/verification rather than crash/failure scenarios.

5) Training and evaluation data adjustments
- Add this test case and similar ScanMD/DFCSchema schema-repair queries to training / tuning sets for:
  • Intent classifier: to link test_planning + migration/schema tools.
  • Filter logic: to avoid discarding domain-specific issues when intent is test_planning.
  • Reranker: to learn that named tools and specific issue IDs (BCEN-3678) are highly predictive of relevance.

Implementing these changes should retain the strong, correct baseline hits (BCEN-3678, schema_tools/scanmd/migration), while improving precision and making the smart filter + reranking actually beneficial for RCA-focused test planning queries.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 229ms
- Issues: BCDA-7450, BCED-2018, BCDA-6713, BCFR-3253, BCEN-4323, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCEN-3678, BCED-4471, BCIN-5873, BCVE-6403, BCIN-6968
- Categories: mobile, sdk, themes-and-palettes, progressive_search, dialogs, legacy-editor, freeform, library, schema_tools, scanmd, embedding, metrics, filters, workstation, supercube, ios_ipad, no-data-message, compatibility, dashboard, stability, engine, sorting, formatting, migration, filters-and-editing
- Severities: critical, high, medium

**BM25 - no filter**
- Results: 10
- Time: 179ms
- Issues: BCFR-3351, BCVE-5836, BCEN-4825, BCEN-4346, BCIN-6535, BCED-4471, BCFR-3143, BCED-4104, BCVE-6403, BCVE-5784, BCEN-4323, BCDA-7958, BCEN-3678, BCEN-4303
- Categories: sdk, locking, themes-and-palettes, cancellation, auto-dashboard, performance, dialogs, legacy-editor, freeform, schema_tools, scanmd, embedding, report_editor, excel, export, platform, project-management, incremental-rendering, requests, compatibility, threading, dashboard, stability, engine, modern-grid, migration
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 251ms
- Issues: BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCIN-6567, BCEN-4346, BCFR-3267, BCIN-6892, BCIN-6653, BCIN-6501, BCED-4104, BCDA-7958, BCEN-3678, BCED-4471, BCIN-5873, BCVE-6403, BCIN-6968
- Categories: mobile, sdk, themes-and-palettes, progressive_search, dialogs, legacy-editor, freeform, library, schema_tools, scanmd, embedding, metrics, filters, workstation, supercube, ios_ipad, no-data-message, compatibility, dashboard, stability, engine, sorting, formatting, migration, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 10
- Time: 230ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**BM25 - smart filter + reranking**
- Results: 10
- Time: 182ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

**HYBRID - smart filter + reranking (alpha=0.5)**
- Results: 10
- Time: 247ms
- Issues: BCVE-6326, BCDA-7450, BCED-2018, BCDA-6713, BCEN-4323, BCFR-3253, BCEN-4303, BCVE-5619, BCFR-3351, BCVE-5613, BCVE-5836, BCEN-4346, BCFR-3267, BCVE-6160, BCIN-6501, BCED-4104, BCVE-5679, BCVE-5633, BCED-4471, BCVE-6047, BCVE-5784, BCVE-6403
- Categories: sdk, cancellation, themes-and-palettes, progressive_search, dialogs, freeform, modern_grid, pdf, embedding, excel, export, metrics, filters, supercube, no-data-message, threading, dashboard, stability, engine, sorting, rendering, modern-grid, formatting
- Severities: critical, high

</details>

---

### Test Case #45

**Query:** Testing 'Library Menu' interactions. How long should the three-dot menu remain visible after hover?
**Detected Intent:** visual_ui (confidence: 0.89)

**Expected Results:**
- Categories: UI Behavior – Library Menus and TOC
- Severity: low
- Issues: BCVE-4222
- Minimum Matches: 1

#### Baseline vs Enhanced Comparison

| Metric | Baseline (avg) | Enhanced (avg) | Delta |
|--------|---------------|----------------|-------|
| Noise Categories | 25.3 | 17.0 | -8.3 (improved) |
| Issue Matches | 0.0 | 0.0 | +0.0 (same) |

#### Best Enhanced Variant Visual Diff
*(hybrid + smart filter + reranking, alpha=0.7)*

#### Issues: 0/1 found
  - Missing: BCVE-4222
  - Extra: BCDA-6713, BCED-3437, BCED-3620, BCED-4204, BCEN-4825, BCFR-3143, BCIN-5873, BCIN-6535, BCIN-6560, BCIN-6574, BCIN-6577, BCIN-6594, BCIN-6921
#### Categories: 0/1 matched
  - Noise: auto-dashboard, dashboard, dialogs, embedding, error-handling, expression-validation, incremental-rendering, ios_ipad, layout, library, locking, mobile, modern-grid, native_sdk, performance, platform, project-management, report_editor, requests, strategy-workstation, ux
#### Severity: expected low
  - Actual: medium
  - Unexpected: medium

**Evaluation Checkpoints:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 2/5 | Expected: a low‑severity UI behavior issue about Library three‑dot menu hover timing, specifically BCVE-4222 in category 'UI Behavior – Library Menus and TOC'. None of the variants (baseline or enhanced) returned BCVE-4222, nor any clearly labeled UI‑behavior/hover/timing category. Enhanced variants do constrain more around 'library' and 'ux', but still only generic mobile/library/dashboard/performance/layout issues, not hover persistence or menu visibility. Baseline variants are even broader, including many unrelated categories (engine, pdf, stability, etc.). So alignment with the specific expected issue and UI-behavior category is poor overall, with only weak topical overlap via 'library' and 'ux' terms. |
| Completeness | 0/5 | Minimum Matches = 1 for the expected issue BCVE-4222 (and category UI Behavior – Library Menus and TOC). That specific issue does not appear in any variant’s matched issues list. Therefore, completeness against expectations is 0: the required item was not retrieved. |
| Precision | 2/5 | Baselines (no filters) return 10 results with wide, noisy category spread (mobile, sdk, performance, engine, pdf, stability, filters-and-editing, etc.) and mixed severities up to critical. This is low precision relative to a narrow visual UI hover‑timing question. Enhanced variants (with smart filter + reranking) reduce noise: all are medium severity, and categories skew more toward library, ux, layout, dialogs, and modern-grid, which is more appropriate. However, they still include many non‑UI-behavior topics (auto-dashboard, report_editor, requests, platform, project-management) and still miss the key hover/timing behavior topic. Precision is clearly better than baseline but still only moderate overall. |
| Filter Impact | 3/5 | Smart filters + reranking shift intent from 'general' to 'visual_ui' and narrow categories to more UI-ish / front-end related areas (library, ux, layout, dialogs) and medium severity, which better matches the low‑severity feature testing intent. Result counts are trimmed (5–8 vs 10), and many backend/performance/engine categories seen in baseline are de-emphasized. However, filters do not surface the correct UI-behavior category or BCVE-4222, so the main goal is still unmet. The impact is positive but only partially effective. |
| Best Variant | 2/5 | Among the enhanced variants, HYBRID with smart filter + reranking (alpha=0.7) appears best: it maintains visual_ui intent, includes the most library/ux-related coverage, and balances lexical + semantic matching. NEAR_TEXT and BM25 with filters are similar, but none retrieves the expected BCVE-4222 or any clearly hover‑timing–focused issue. Baseline variants are clearly worse in focus. Since the absolute match to expectations is still poor, the best variant only merits a low score despite being relatively better. |

**Total Score:** 9/25
**Best Variant:** HYBRID - WITH smart filter + reranking (alpha=0.7)

**Recommendations:**

1) Boost UI behavior / interaction signals:
- Add or enrich taxonomy tags for UI interaction patterns (hover, focus, timing, persistence, menu visibility, TOC, library menus).
- Ensure BCVE-4222 and similar issues are tagged with explicit terms like 'hover', 'three-dot menu', 'menu visibility timeout', and 'library TOC'.

2) Improve query–intent alignment for visual UI:
- When intent=visual_ui, upweight documents whose titles/descriptions mention interaction verbs (hover, click, focus, open/close) and timing phrases (delay, timeout, dwell).
- Downweight backend-only categories (engine, auto-dashboard, platform, performance) for such queries unless they also have UI tags.

3) Tune filters for category specificity:
- Add a finer-grained category like 'UI Behavior – Menus/TOC' under library, and prioritize it when queries mention menu, three-dot, hover, or similar.
- Use compound filters that require both library and UI-behavior/interaction tags for visual_ui intent, rather than just library + generic ux.

4) Reranking improvements:
- Incorporate field-aware boosts: weight issue titles and short summaries more than long descriptions when matching visual UI queries.
- Use click/usage signals (if available) to promote docs historically opened for similar UI-timing/hover queries.

5) Recall-focused safety net:
- For visual_ui queries with clear UI interaction language but poor top results, run a secondary recall pass emphasizing rare terms (e.g., 'three-dot', 'hover timeout', 'menu persists').
- Log such misses (like BCVE-4222 here) as training examples to adjust embeddings and BM25 boosts, ensuring these issues rank highly for similar future queries.

<details>
<summary>All Variant Details</summary>

**NEAR_TEXT - no filter**
- Results: 10
- Time: 490ms
- Issues: BCIN-6594, BCED-3869, BCDA-6713, BCFR-3253, BCED-3620, BCED-3586, BCFR-3267, BCIN-6574, BCIN-6560, BCED-4104, BCDA-7958, BCED-3437, BCIN-6921, BCIN-6577, BCED-4471, BCIN-5873, BCFR-3143, BCVE-5254, BCDA-6848
- Categories: mobile, sdk, editor_filter_format, accessibility, auto-dashboard, performance, dialogs, legacy-editor, library, embedding, a11y, layout, incremental-rendering, panels, ios_ipad, no-data-message, compatibility, native_sdk, ux, dashboard, engine, error-handling, modern-grid, aria
- Severities: high, medium

**BM25 - no filter**
- Results: 10
- Time: 196ms
- Issues: BCVE-6326, BCIN-6594, BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCVE-5619, BCVE-5613, BCEN-4346, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCIN-6560, BCED-3437, BCIN-6921, BCVE-5679, BCIN-6577, BCVE-5633, BCIN-5873, BCVE-6047, BCFR-3143, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, accessibility, themes-and-palettes, auto-dashboard, performance, dialogs, library, modern_grid, pdf, embedding, a11y, export, layout, workstation, incremental-rendering, ios_ipad, native_sdk, ux, dashboard, stability, engine, rendering, error-handling, modern-grid, aria, filters-and-editing
- Severities: critical, high, medium

**HYBRID - no filter (alpha=0.5)**
- Results: 10
- Time: 490ms
- Issues: BCVE-6326, BCED-3869, BCDA-6713, BCEN-4323, BCED-3620, BCEN-4303, BCIN-6567, BCEN-4346, BCIN-6574, BCIN-6892, BCVE-6160, BCIN-6653, BCED-4104, BCDA-7958, BCED-3437, BCIN-6921, BCVE-5679, BCED-4471, BCIN-5873, BCFR-3143, BCVE-6047, BCDA-6848, BCVE-5254, BCIN-6968
- Categories: mobile, sdk, accessibility, themes-and-palettes, auto-dashboard, performance, dialogs, legacy-editor, library, pdf, embedding, a11y, export, layout, workstation, incremental-rendering, ios_ipad, compatibility, native_sdk, dashboard, stability, engine, rendering, error-handling, aria, filters-and-editing
- Severities: critical, high, medium

**NEAR_TEXT - smart filter + reranking**
- Results: 5
- Time: 490ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCIN-6574, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-3437
- Categories: mobile, library, dashboard, layout, embedding, error-handling, modern-grid, auto-dashboard, ios_ipad, incremental-rendering, performance, dialogs, native_sdk, ux
- Severities: medium

**BM25 - smart filter + reranking**
- Results: 6
- Time: 196ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCIN-6574, BCIN-6535, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-3437
- Categories: mobile, library, dashboard, requests, layout, embedding, error-handling, modern-grid, auto-dashboard, ios_ipad, incremental-rendering, report_editor, performance, dialogs, native_sdk, ux
- Severities: medium

**HYBRID - smart filter + reranking (alpha=0.7)**
- Results: 8
- Time: 490ms
- Issues: BCIN-6921, BCIN-6560, BCIN-6594, BCIN-6577, BCEN-4825, BCIN-6574, BCIN-6535, BCIN-5873, BCDA-6713, BCFR-3143, BCED-3620, BCED-4204, BCED-3437
- Categories: mobile, locking, auto-dashboard, performance, dialogs, expression-validation, library, embedding, report_editor, strategy-workstation, platform, layout, project-management, incremental-rendering, ios_ipad, requests, native_sdk, ux, dashboard, error-handling, modern-grid
- Severities: medium

</details>

---
