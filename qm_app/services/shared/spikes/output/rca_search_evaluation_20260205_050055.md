# RCA Search Verification & Evaluation Report

**Generated:** 2026-02-05 05:00:55
**Total Test Cases:** 5
**Average Score:** 19.6/25

---

## Executive Summary

Evaluated 5 test cases with average score: 19.6/25
- Test Case #1: 21/25 (Best: hybrid with filter)
- Test Case #2: 21/25 (Best: All variants (near_text, bm25, hybrid) with or without filter performed equivalently; if one must be chosen, “hybrid with filter (type=rca)” is a reasonable default best variant.)
- Test Case #3: 21/25 (Best: BM25 - WITHOUT filter)
- Test Case #4: 21/25 (Best: HYBRID - WITH filter (type=rca))
- Test Case #5: 14/25 (Best: Tie between all filtered variants (NEAR_TEXT with filter, BM25 with filter, HYBRID with filter) – same effectiveness; BM25/HYBRID slightly preferred on performance grounds.)

---

## Test Case Results

### Test Case #1

**Query:** I am creating a QA plan for the upcoming release. Which critical stability areas in the Engine and Export workflow require the most regression testing?

**Expected Results:**
- Categories: I-Server Engine Stability, Export - Modern Grid to Excel Stability
- Severity: critical, high
- Issues: BCEN-4346, BCEN-4303, BCVE-5836
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | All three expected key issues (BCEN-4346, BCEN-4303, BCVE-5836) are present across variants. Expected categories are matched: I-Server Engine Stability is covered via 'iserver' + 'stability', and Export workflow via 'excel', 'modern-grid', 'export', and 'stability'. Severities include critical and high. The additional categories (dashboard, visualization-logic, etc.) are related platform areas and not obviously irrelevant to the user’s high-level QA planning question. Overall alignment with expectations is strong. |
| Completeness | 5/5 | Minimum Matches = 1; all variants return all three expected issues (BCEN-4346, BCEN-4303, BCVE-5836). Both expected categories (engine / iserver stability and export/modern-grid-to-excel) and expected severities (critical, high) are represented. This fully satisfies and exceeds the defined completeness requirement for this test. |
| Precision | 4/5 | Returned sets include the correct high‑risk engine and export stability issues, but also bring in several additional issues and categories (e.g., dashboard, visualization-logic, client-integration, workstation, editors). These are not obviously wrong but broaden scope beyond the narrow “Engine and Export stability” focus. Noise is moderate, not severe, and key results are clearly present; thus precision is good but not perfect. |
| Filter Impact | 3/5 | Adding the type=rca filter does not change result counts or matched issues for any method; the lists of issues, categories, and severities are effectively identical before vs. after filtering. This means the filter neither improves nor harms relevance or precision for this query—its practical impact is neutral. Some minor benefit is possible in ensuring only RCA docs are considered, but it’s not reflected in the observed metrics. |
| Best Variant | 4/5 | HYBRID (with or without filter) surfaces all expected issues, categories, and severities and has slightly broader coverage (5 results vs. 4 for others), combining strengths of near_text and BM25. However, this broader coverage also introduces a bit more noise. NEAR_TEXT results are similarly strong and slightly more semantically aligned with the user’s QA-planning language. Overall, HYBRID WITH FILTER is marginally the best-balanced choice (high recall and strong relevance) but only slightly better than the others, so not a perfect 5. |

**Total Score:** 21/25

**Best Variant:** hybrid with filter

**Recommendations:**

1) Tighten domain weighting for this query intent:
   - Boost RCA documents that explicitly mention regression risk, prior release regressions, or phrases like "crash", "export failure", "stability issue".
   - Slightly down‑weight generic dashboard/visualization categories when the query includes terms like "Engine stability" and "Export workflow".

2) Enhance category-based scoring:
   - Map "Engine" explicitly to categories/tags such as `iserver`, `engine`, `stability` so that those issues rank at the very top.
   - Map "Export" and "Export workflow" to `export`, `excel`, `modern-grid`, and `stability`, giving them a higher score than loosely related UI or dashboard bugs.

3) Improve severity handling:
   - Positively weight issues with severity `critical` or `high` when the query mentions "critical", "stability", or "regression" to surface the highest‑risk RCAs first.

4) Query understanding / intent features:
   - Add an intent detector for “test planning / regression planning” queries that boosts:
     • Issues with labels like `regression`, `crash`, `data loss`, `export failure`, `system unresponsive`.
     • Categories matching platform core services such as engine/iserver and core exports.

5) Hybrid tuning:
   - For HYBRID search, slightly reduce the BM25 contribution for generic UI and dashboard keywords when the query includes platform‑level terms (engine, server, export workflow).
   - Add a small penalty for categories that are not engine or export‑related when the query explicitly names those areas.

6) Filtering strategy:
   - Ensure `type=rca` is correctly and consistently populated so that using the filter actually removes non-RCA documents.
   - Consider adding a second filter or boost on `component` (e.g., `iserver`, `export`) for queries like this, rather than relying solely on free-text matching.

---

### Test Case #2

**Query:** We are releasing new features for Modern Grid. What are the key risk areas and common failure patterns I should focus on?

**Expected Results:**
- Categories: Grid (Modern) Visualization & Export, Dashboard Visualization - Modern Grid Rendering
- Severity: high, critical
- Issues: BCVE-5836, BCIN-6594
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Both expected issues (BCVE-5836, BCIN-6594) are present, and the categories include `modern-grid` and `export`, which directly match “Modern Grid” and “export/visualization correctness” risk areas. Severities include high and critical as expected. Additional categories like visualization-logic, dashboard, and stability are sensible related risk areas for a query about key risk areas and common failure patterns in Modern Grid. Overall, alignment with the intent is strong. |
| Completeness | 5/5 | Minimum expected matches = 1; we have both expected issues (BCVE-5836 and BCIN-6594), correct severity range (high, critical), and relevant categories including modern-grid and export. This fully satisfies and exceeds the completeness requirement for this query. |
| Precision | 4/5 | Results contain multiple closely related categories (visualization-logic, dashboard, stability, excel) that are reasonably connected to Modern Grid rendering and export. There is some breadth (e.g., client-integration, embedding, workstation, themes-and-palettes, library) that may be less central to the user’s stated focus, but they are not wildly off-topic and still plausibly related to grid rendering/export usage contexts. Noise is present but limited; most signals are relevant to visualization/export behavior and risk. Hence high but not perfect precision. |
| Filter Impact | 3/5 | Adding the `type=rca` filter does not change result count, matched issues, categories, or severities compared with the unfiltered runs for each search type. So, in this particular case, filter use neither improves nor harms quality—it mainly constrains document type without observable ranking or content benefit. Neutral impact → mid score. |
| Best Variant | 4/5 | All three methods (near_text, bm25, hybrid) return effectively identical issue sets, categories, and severities, so they perform equivalently from a relevance/precision/completeness standpoint for this query. Execution times differ slightly but not materially. Hybrid usually offers a better balance in general, but here there is no observable quality advantage. Thus, they all perform well but none clearly outperforms the others for this specific case. |

**Total Score:** 21/25

**Best Variant:** All variants (near_text, bm25, hybrid) with or without filter performed equivalently; if one must be chosen, “hybrid with filter (type=rca)” is a reasonable default best variant.

**Recommendations:**

1) Tighten category weighting: Increase ranking weight for documents tagged specifically with `modern-grid`, `export`, and `visualization-logic` when the query mentions “Modern Grid” and “features”/“rendering/export”. This can help push the most central RCAs above more generic categories like `client-integration` or `themes-and-palettes`.
2) Boost expected issues for deployment scenarios: For queries mentioning “releasing new features” or “launch”, add a small semantic or rule-based boost to issues with `modern-grid` + `export` tags and high/critical severity to ensure these RCAs are prioritized at the top of the result list.
3) Penalize weakly-related categories: Apply a slight downweight to categories such as `workstation`, `themes-and-palettes`, or `embedding` when the query is explicitly about grid rendering/export risk, unless those docs also have strong grid/export signals.
4) Filter tuning and diagnostics: Since `type=rca` did not materially change results here, verify that the filter is correctly defined and that RCA-tagged docs are not being underindexed. Consider logging/ranking comparisons to see where the filter actually improves quality for other queries and tune it accordingly.
5) Query understanding rules: Add simple heuristic rewriting or classification so that any query referencing “Modern Grid” and “risk/failure patterns” automatically emphasizes: (a) category: modern-grid, export, visualization-logic; (b) severity: high, critical; thereby ensuring consistent retrieval behavior across similar risk-focused queries.

---

### Test Case #3

**Query:** I need to design test cases for Workstation Editors. What are the historical pain points and complex scenarios that often break?

**Expected Results:**
- Categories: Workstation - Filter & Metric Editors
- Severity: medium, high
- Issues: BCIN-6567, BCED-3909
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | The retrieved items hit the key expectations: categories include `workstation`, `editors`, `filters-and-metrics`, and `excel`, which map directly to Workstation Filter & Metric Editors and complex editor workflows like large Excel imports and metric persistence. Expected issues BCIN-6567 and BCED-3909 are both present, and severities include medium and high (plus critical). Overall, the category/issue alignment is very strong for this query. |
| Completeness | 5/5 | Both expected issues (BCIN-6567, BCED-3909) are found, which exceeds the minimum requirement of at least one match. The categories also cover the expected area (Workstation - Filter & Metric Editors) and related workflows (Excel, editors, filters-and-metrics). For the defined expectations, completeness is fully met. |
| Precision | 4/5 | Results are strongly focused on relevant themes (workstation, editors, filters-and-metrics, excel, modern-grid). There is some broader spread into areas like dashboard, embedding, client-integration, and library which may not be central to workstation editor pain points, but they are not obviously wrong either and might relate to embedded or integrated editor use cases. Noise is modest, so precision is high but not perfect. |
| Filter Impact | 3/5 | Applying the `type=rca` filter did not change the result set or matched metadata at all (issues, categories, severities, counts are identical for with vs without filter across all methods). So the filter does not currently improve quality for this query, but it also does not harm it. That yields a neutral-to-slightly-positive score for correctness (at least it doesn’t degrade results) but no demonstrated benefit. |
| Best Variant | 4/5 | All three variants (near_text, bm25, hybrid) return effectively identical matched issues, categories, and severities. The only meaningful difference is performance: BM25 without filter is fastest (~216ms) while hybrid without filter is slowest (~855ms). Given equivalent quality, BM25 without filter offers best overall effectiveness (quality + speed). However, from a pure retrieval quality standpoint they are tied. |

**Total Score:** 21/25

**Best Variant:** BM25 - WITHOUT filter

**Recommendations:**

1) Tighten domain focus for this query: boost or prioritize results where categories include combinations like (workstation + editors) and (filters-and-metrics OR excel), to reduce reliance on broader categories like dashboard or embedding.
2) Scenario-aware ranking: increase weight for documents mentioning ‘Excel import’, ‘large dataset imports’, ‘metric persistence’, ‘save/apply in editors’, or ‘performance with many filters/metrics’ since the query is about complex, historically brittle workflows.
3) RCA-type filter refinement: currently `type=rca` does not change results. Ensure the `type` field is correctly populated and that RCA-specific boosting or filtering is applied so that RCA documents rank above general bug reports or feature notes when the filter is on.
4) Metric/editor-specific signals: add boosts for issues tagged with BCIN-*, BCED-* when the query mentions ‘design test cases’ or ‘pain points’ for editors, since those seem to map to core editor problems.
5) Evaluate precision by rank: inspect the top 5 results’ full content to verify they truly describe editor-breaking scenarios (e.g., import failures, save issues, performance degradation). Use this to tune hybrid weights or BM25 field boosts (e.g., upweight titles/summaries containing “Workstation Editor”, “Filter Editor”, “Metric Editor”).

---

### Test Case #4

**Query:** We are updating our client-side embedding libraries and third-party integrations. What regressions should we watch out for?

**Expected Results:**
- Categories: Embedding & Client-Side JavaScript Integration
- Severity: medium, high
- Issues: BCED-3889, BCDA-6846
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Both expected issues (BCED-3889 and BCDA-6846) are present across all variants. Categories include `embedding`, `javascript`, `library`, and `client-integration`, which match the expected focus on embedding & client-side JS integration. Severities include medium and high as expected (plus critical, which is acceptable). The results clearly cover the intended risk area (embedding/client integration regressions). |
| Completeness | 5/5 | Minimum Matches = 1; all variants return both expected issues, so completeness is fully satisfied and even exceeded. There is no indication that other specifically expected issues are missing for this test case. |
| Precision | 4/5 | Results are strongly centered on relevant categories (embedding, javascript, client-integration). Some additional categories (dashboard, visualization-logic, excel, modern-grid, export, themes-and-palettes, etc.) introduce mild noise, but they still plausibly relate to the broader product context. Overall precision is high but not perfectly tight around embedding/JS-only content. |
| Filter Impact | 3/5 | Adding the `type=rca` filter does not change the matched issues or categories for any of the three search types; result sets appear identical in composition with and without the filter. It also does not materially reduce result count/noise—only a marginal speed improvement. So the filter currently has neutral impact: neither harmful nor meaningfully beneficial for this query. |
| Best Variant | 4/5 | All three ranking strategies (near_text, bm25, hybrid) surface both key issues and relevant categories. HYBRID (with or without filter) provides the richest mix of categories with good recall and is generally the safest choice for semantic + lexical coverage. However, since rankings/contents appear effectively equivalent for the core expectations and we lack per-document ordering details, the advantage is modest rather than dramatic. |

**Total Score:** 21/25

**Best Variant:** HYBRID - WITH filter (type=rca)

**Recommendations:**

1) Tighten category weighting for this query type: increase weight for `embedding`, `javascript`, and `client-integration`, and slightly downweight generic categories like `dashboard`, `excel`, `themes-and-palettes` to reduce noise.
2) Use intent-aware boosting: for queries mentioning “client-side embedding libraries” or “third-party integrations”, boost issues whose descriptions mention terms like `prototype pollution`, `XSS`, `DOM`, `positioning`, `overlay`, `popup`, `iframe`, and `embed` to better surface prototype pollution and UI positioning regressions.
3) Improve filter utility: ensure the `type=rca` filter actually narrows to RCA documents only. If it already does, consider adding a more specific RCA sub-type (e.g., `rca-embedding-client`) so filters can more sharply focus on client-side integration regressions.
4) Add query-time rules: define a rule that, when “embedding” and “integration” occur together, explicitly boosts known key RCA issues like BCED-3889 and BCDA-6846 so they reliably appear at the top of the list.
5) Monitor noise at higher k: for larger result sets, apply post-filtering or reranking based on category and severity (prioritize medium/high embedding-client RCA issues over generic or UI-theming RCAs).

---

### Test Case #5

**Query:** What are the common UI/UX inconsistencies we encounter in Dashboard displays that would justify investing in visual regression automation?

**Expected Results:**
- Categories: Dashboard Visualization, Library & UI
- Severity: low, medium
- Issues: BCDA-7122
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 3/5 | The key expected issue BCDA-7122 is present across all variants, and the categories include `dashboard` and `library`, which map reasonably to the expected Dashboard Visualization and Library & UI. However, the severity distribution skews toward critical/high/medium, whereas the expectations call for low/medium, and many categories (javascript, embedding, client-integration, iserver, etc.) are broader than necessary for UI/UX visual inconsistencies. So results are somewhat relevant but not tightly aligned with the specific UI/UX visual regression focus and severity expectations. |
| Completeness | 5/5 | Minimum Matches = 1 and the expected issue BCDA-7122 is clearly included in all variants. Both expected high-level categories (Dashboard Visualization via `dashboard`, and Library & UI via `library`) are represented. From the data provided, all core expectations are at least minimally satisfied. |
| Precision | 2/5 | Although the key issue and related categories are present, the result set shows a wide spread of categories (javascript, embedding, client-integration, iserver, filters-and-metrics, workstation, excel, export, stability, etc.), which suggests many results are not tightly about UI/UX visual inconsistencies in dashboards. Severities also include critical/high, which does not match the expected low/medium range for typical visual/UX inconsistencies. This indicates noticeable noise relative to the specific intent around visual regression justification. |
| Filter Impact | 1/5 | Adding the `type=rca` filter did not change result counts, matched issues, categories, or severities for any of the three search strategies. There is no observable improvement in focus, noise reduction, or alignment with expectations. Impact appears effectively neutral, so a low score is warranted. |
| Best Variant | 3/5 | All three strategies (near_text, BM25, hybrid) surface the same issues, categories, and severities with identical counts. There is no quality difference across them for this query; only execution times differ slightly, with NEAR_TEXT being slower. Since none clearly outperforms the others in quality, they are effectively tied. A mid score reflects that there is no best-in-class performer but also no obvious failure among them. |

**Total Score:** 14/25

**Best Variant:** Tie between all filtered variants (NEAR_TEXT with filter, BM25 with filter, HYBRID with filter) – same effectiveness; BM25/HYBRID slightly preferred on performance grounds.

**Recommendations:**

1) Refine Category Boosting: Increase weight for categories that more directly map to the intent, such as `dashboard`, `library`, `themes-and-palettes`, `editors`, and any explicit UI/UX or layout-related tags. Deprioritize infrastructure-oriented categories (iserver, client-integration, workstation, stability) for this type of query.

2) Emphasize Visual/UI Signals in Ranking: Add or boost signals for terms like 'tooltip', 'layout', 'alignment', 'font', 'color', 'visual regression', 'UI inconsistency', 'CSS', etc. in titles, summaries, and RCA descriptions so that visual/UI issues rank higher than generic dashboard or logic problems.

3) Severity-Aware Ranking: For queries about common visual/UI inconsistencies that justify automation (often non-blocking), boost RCAs with low/medium severities when the query mentions UX, UI, visual, or layout, and slightly demote critical/high issues unless they explicitly mention visual breakage.

4) Query Understanding / Synonym Expansion: Map phrases like 'UI/UX inconsistencies', 'visual regression', 'look and feel', 'styling bugs' to a common internal concept or synonym set, and ensure those are tied to appropriate RCA tags and fields (e.g., layout issues, styling issues, tooltip defects).

5) Field-Level Weighting: Increase weight of UI-specific fields (e.g., UI component names, screenshot annotations, or tags) over generic text fields for this query type. If RCAs have structured attributes for 'visual defect', 'layout', or 'tooltip', heavily prioritize those.

6) Improve Filter Semantics: The `type=rca` filter currently does not affect results. Consider adding more granular filters (e.g., `area=ui`, `component=dashboard`, `defect_type=visual`) and using them in conjunction with text search for this kind of query.

7) Evaluation Data Enrichment: Explicitly tag known visual-defect RCAs (like BCDA-7122) with consistent categories (e.g., `dashboard-visualization`, `ui-library`, `visual-defect`) to make it easier for both vector and lexical search to cluster relevant items and reduce noise.

8) Reranking Layer: Add a learned or rule-based reranker that specifically promotes issues whose descriptions mention visual, layout, or tooltip behavior when the query contains terms like 'UI/UX', 'visual regression', or 'dashboard displays' to prioritize the most illustrative visual RCAs at the top.

---
