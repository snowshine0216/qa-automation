# RCA Search Verification & Evaluation Report

**Generated:** 2026-02-05 04:50:46
**Total Test Cases:** 10
**Average Score:** 19.8/25

---

## Executive Summary

Evaluated 10 test cases with average score: 19.8/25
- Test Case #1: 22/25 (Best: HYBRID - WITH filter (type=rca))
- Test Case #2: 22/25 (Best: hybrid without filter)
- Test Case #3: 18/25 (Best: NEAR_TEXT with filter (type=rca))
- Test Case #4: 18/25 (Best: hybrid with filter)
- Test Case #5: 18/25 (Best: HYBRID - WITH filter)
- Test Case #6: 21/25 (Best: HYBRID with filter)
- Test Case #7: 18/25 (Best: hybrid with filter)
- Test Case #8: 19/25 (Best: BM25 with filter)
- Test Case #9: 20/25 (Best: HYBRID - WITH filter)
- Test Case #10: 22/25 (Best: hybrid with filter)

---

## Test Case Results

### Test Case #1

**Query:** Modern Grid visualization export to Excel with null handling issues

**Expected Results:**
- Categories: Grid (Modern) Visualization & Export, export, excel
- Severity: high, critical
- Issues: BCIN-6594, BCVE-5836, BCVE-5784
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | All three expected issues (BCIN-6594, BCVE-5836, BCVE-5784) appear across all variants. Expected categories (Grid/Modern Grid visualization & export, export, excel) are all present: categories include modern-grid, export, excel, visualization-logic. Expected severities (high, critical) are also present. While there are some additional categories, the core alignment with the query (Modern Grid + export to Excel + null/logic issues) is strong, so relevance is very high. |
| Completeness | 5/5 | Minimum matches required: 1; all variants return all three target issues (BCIN-6594, BCVE-5836, BCVE-5784). Result counts are 4–5 documents, which is reasonable breadth for this query. From the standpoint of the stated expectations, completeness is fully satisfied and exceeds the minimum. |
| Precision | 4/5 | Results are strongly focused on the relevant space: export, modern-grid, excel, visualization-logic, and appropriate severities. There are some extra issues and categories (e.g., javascript, client-integration, embedding, stability, themes-and-palettes) that may not be directly tied to the modern grid export/null-handling scenario, which introduces some mild noise. However, the noise level is not excessive given the small result set (4–5), and all core expected items are included, so precision is good but not perfect. |
| Filter Impact | 3/5 | Adding the type=rca filter does not change matched issues, categories, or severities for any of the search strategies; it only slightly changes execution time and, in the hybrid/BM25 cases, leaves result count the same (5 vs 5) and near_text (4 vs 4). This suggests the filter is either redundant for this query or the corpus is already mostly RCA-type for these hits. Filter does not harm quality, but it also does not clearly improve it, so impact is moderate/neutral. |
| Best Variant | 5/5 | BM25 and HYBRID variants (with or without filter) return 5 results vs 4 for near_text, while still including all three expected issues and correct categories/severities. HYBRID combines semantic and lexical signals and matches all expectations with a slightly richer set of related issues, making it the most robust. Between filtered and unfiltered hybrid, quality is effectively identical; using the RCA filter is preferable from a business-logic standpoint. Thus, “HYBRID - WITH filter (type=rca)” is the best-performing variant. |

**Total Score:** 22/25

**Best Variant:** HYBRID - WITH filter (type=rca)

**Recommendations:**

1) Tighten category weighting: Increase weights for `modern-grid`, `export`, `excel`, and `visualization-logic` for this and similar queries so that issues outside these areas (e.g., generic javascript/client-integration/embedding) are ranked lower.
2) Emphasize issue-level signals: Boost documents containing the specific issue IDs (BCIN-6594, BCVE-5836, BCVE-5784) when those strings appear in the query or are strongly implied (e.g., by synonyms like “null handling”, “fit-to-content”, “Excel export”).
3) Improve semantic handling of problem patterns: Add or tune embeddings around phrases like “null handling”, “null values”, “fit to content”, “grid export formatting” so that semantically similar RCAs are preferred over generic export or stability issues.
4) Make RCA filter more discriminative: Review how `type=rca` is populated to ensure it excludes non-RCA documents; once cleaner, you can safely rely on this filter to reduce noise without needing additional manual constraints.
5) Result-size tuning for this intent: For RCA troubleshooting queries that mention a specific component (e.g., modern grid) and operation (Excel export), cap or down-rank tangential categories beyond a small top-k (e.g., 5–7 docs) and ensure the top positions are dominated by the exact or very close matches to the component and operation mentioned in the query.

---

### Test Case #2

**Query:** I-Server crashes when processing embedded color palettes in report themes

**Expected Results:**
- Categories: I-Server Engine Stability, embedded objects, color palettes
- Severity: critical, high
- Issues: BCEN-4346, BCEN-4303
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Both expected RCAs (BCEN-4303, BCEN-4346) are found across all variants. Categories include iserver, stability, and themes-and-palettes, which align well with I-Server engine stability and color palettes in report themes. Embedded objects are indirectly covered via themes-and-palettes/visualization-logic/embedding. Severities include critical and high (in hybrid), which matches the expectation for critical/high impact engine crashes. Overall, strong alignment with the query intent and expected metadata. |
| Completeness | 5/5 | Minimum Matches = 1 for expected issues; all variants return both BCEN-4303 and BCEN-4346, exceeding the requirement. Relevant categories and severities are also present. Result counts (3–5) are reasonably comprehensive without missing the key expected RCAs. |
| Precision | 4/5 | All variants retrieve the two target RCAs along with a small set of additional issues (BCIN-6594, BCVE-5836, BCVE-5784, BCDA-7122, BCED-3889, BCDA-6846, etc.). Most carry related categories like iserver, stability, themes-and-palettes, visualization-logic, or embedding, which could plausibly co-occur with palette/theme problems or embedded content. Noise level is low given the narrow result set, but some issues (e.g., general export or javascript/client-integration issues) may be less directly tied to embedded color palettes and engine crashes. Hence, very good but not perfect precision. |
| Filter Impact | 3/5 | Adding type=rca filter does not change result counts or matched issues for any search type; the sets with and without filter are identical in terms of Issues/Categories/Severities, only slower in execution time. This suggests (a) most or all of these documents are already of type=rca, and (b) the filter currently has negligible effect on quality. Quality is not harmed, but also not improved, so impact is neutral. |
| Best Variant | 5/5 | All three approaches (near_text, bm25, hybrid) retrieve the key RCAs and relevant categories/severities. Hybrid (with or without filter) has slightly broader but still coherent coverage, including high severity and richer category spread (embedding, filters-and-metrics, workstation, etc.) while keeping the result set small (5 docs). Among them, **Hybrid WITHOUT filter** is preferred: same quality as with filter, faster, and surfaces all expected issues and metadata. Thus, it is the most effective for this query. |

**Total Score:** 22/25

**Best Variant:** hybrid without filter

**Recommendations:**

1) **Boost palette/theme + crash signals**: Increase term or semantic weight for combinations of: 
   - "I-Server" / "engine" + "crash" / "segfault" / "NULL pointer" + "palette" / "color theme" / "embedded theme".
   This will further prioritize documents explicitly describing engine crashes during embedded color palette processing.

2) **Metadata refinement for embedded objects**: Ensure RCAs like BCEN-4303 and BCEN-4346 are tagged with a specific `embedded-objects` category (in addition to themes-and-palettes) so future queries mentioning "embedded" get more direct matches and allow better filtering.

3) **Severity-aware ranking**: Add a ranking boost for `critical` and `high` severity when the query contains words like "crashes", "crash", or "fatal". This will further push the most severe engine-crash RCAs to the top when users describe crash behavior.

4) **Tune hybrid blending weights**: Given hybrid already performs best, experiment with slightly higher weight on semantic (near_text) similarity for queries containing natural-language descriptions like this one. This can reduce any residual noise from lexical-only matches (e.g., generic export or javascript issues) that happen to share a few terms.

5) **Evaluate filter behavior**: Since `type=rca` currently shows no effect, verify that this field is correctly populated and indexed. If it is, adjust filters or ranking so that non-RCA documents are actually excluded when requested, and consider soft boosts for `type=rca` rather than hard filters when users are exploring issues more broadly.

---

### Test Case #3

**Query:** Iterator and pointer lifetime management causing use-after-free crashes

**Expected Results:**
- Categories: I-Server Engine, Iterator / Pointer Management, memory safety
- Severity: critical
- Issues: BCVE-5836, BCVE-5784
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | Expected categories: I-Server Engine, Iterator / Pointer Management, memory safety; expected issues: BCVE-5836, BCVE-5784; expected severity: critical.

All variants correctly return both key expected issues (BCVE-5836 and BCVE-5784) and flag critical severity. Categories include `iserver` and `stability`, which are directionally correct for I-Server Engine and memory-safety defects, though nothing explicitly labeled as "iterator / pointer management" or "memory safety". There is additional noise in categories (e.g., export, excel, themes-and-palettes), but the presence of both core RCAs and appropriate severity makes relevance high but not perfect. |
| Completeness | 5/5 | Minimum expected matches: 1. All six variants return both expected issues BCVE-5836 and BCVE-5784, so the system exceeds the minimum requirement on every approach. Completeness relative to the explicit expectations is fully satisfied. |
| Precision | 3/5 | The system captures the two critical, correct RCAs but also returns multiple additional issues (BCED-3889, BCIN-6594, BCIN-6567, BCED-3909, BCDA-7122, BCEN-4303, BCEN-4346, BCDA-6846) and a wide spread of categories (editors, javascript, dashboard, excel, themes-and-palettes, etc.).

Given the fairly specific query (iterator/pointer lifetime causing use-after-free), the extra issues and broad category set indicate notable noise. However, since the key results are still present and critical severity appears correctly, precision is moderate rather than poor. |
| Filter Impact | 2/5 | Adding the `type=rca` filter does not change result counts or matched issues for any of the three search methods. NEAR_TEXT stays at 2 results, BM25 and HYBRID stay at 5 results each, with identical issue and category sets.

Thus, the filter currently has minimal or no impact on quality for this query. It neither improves precision nor harms recall; its effect is effectively neutral, so it earns a low-but-not-zero score. |
| Best Variant | 4/5 | All three methods retrieve both expected RCAs (BCVE-5836 and BCVE-5784) and the correct critical severity. NEAR_TEXT returns only 2 results (just the overlapping set including the key RCAs), while BM25 and HYBRID return 5 results, adding more noise.

Given the test’s focus on RCA retrieval for a specific memory-safety issue, NEAR_TEXT (with or without filter) appears more focused while still fully meeting completeness. BM25 and HYBRID do not clearly add relevant iterator/pointer-lifetime content but do add unrelated categories.

So the best-performing variant in practice is NEAR_TEXT (with filter is equally good in this case). |

**Total Score:** 18/25

**Best Variant:** NEAR_TEXT with filter (type=rca)

**Recommendations:**

1. **Category alignment and enrichment**
   - Introduce or enforce more specific categories/tags such as `iterator-management`, `pointer-lifetime`, `memory-safety`, or `use-after-free` and ensure RCAs like BCVE-5836 and BCVE-5784 are tagged with them.
   - Map existing categories like `stability` under a broader `memory-safety` concept so semantic search can better favor those for similar queries.

2. **Improve precision for BM25 and HYBRID**
   - Boost fields relevant to memory and crash-related issues (e.g., RCA root cause text, stack trace fields, memory-management tags) when the query includes terms like `lifetime`, `iterator`, `pointer`, `use-after-free`.
   - Down-weight generic UI or feature categories (e.g., `excel`, `dashboard`, `themes-and-palettes`) when the query clearly refers to low-level memory-safety topics.

3. **Refine filters**
   - Make the `type=rca` filter more discriminative by ensuring all RCA documents are correctly typed and that non-RCA documents are excluded. If all returned documents are already RCAs, consider complementary filters (e.g., `component=iserver`, `tags:memory-safety`) to further refine results.
   - Consider a secondary filter layer for `severity>=high` when the query implies crashes or security-like problems.

4. **Hybrid ranking tuning**
   - For HYBRID search, increase the weight of the semantic (vector) component for technical, low-level queries like this one, so it behaves more like NEAR_TEXT when matching memory-safety/iterator concepts.
   - Combine a semantic similarity boost for queries containing `use-after-free` with a keyword boost on the same phrase in RCA titles/descriptions.

5. **Query understanding**
   - Add a query-to-tag expansion: when the query includes `use-after-free`, `dangling pointer`, or `iterator lifetime`, automatically expand to internal tags/keywords used in your RCAs.
   - Maintain a small synonym/thesaurus for memory errors (`dangling reference`, `stale iterator`, `freed container`, etc.) and apply it in both BM25 and HYBRID pipelines to surface all related RCAs while keeping ranking focused.

---

### Test Case #4

**Query:** Workstation filter editor import validation issues with large Excel files

**Expected Results:**
- Categories: Workstation, Filter & Metric Editors, AttributeFormListEditor
- Severity: high, medium
- Issues: BCIN-6567
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The key expected issue BCIN-6567 is present across all variants, along with relevant categories: workstation, filters-and-metrics (Filter & Metric Editors), and excel. This matches the intent around workstation filter editor and Excel import/validation behavior. AttributeFormListEditor is not explicitly listed as a matched category, but the broader editor-related categories (editors, filters-and-metrics) likely cover the same document set. Some extra categories (dashboard, themes-and-palettes, etc.) suggest some side-topic matches, so not perfectly tight, but core relevance is strong. |
| Completeness | 5/5 | Minimum Matches is 1 and the primary expected issue (BCIN-6567) is clearly retrieved by every variant. Expected severities high and medium are both present. The relevant categories for workstation and filter/editors are present. For the defined expectations, completeness is fully satisfied. |
| Precision | 3/5 | While the relevant RCA (BCIN-6567) is consistently included and the core categories (workstation, excel, filters-and-metrics) are present, the result sets also include a fairly wide spread of categories (iserver, library, javascript, client-integration, embedding, themes-and-palettes, etc.) and multiple extra issues that may not be directly related to “workstation filter editor import validation with large Excel files.” The noise level is moderate rather than low, so precision is acceptable but not high. |
| Filter Impact | 2/5 | Adding the type=rca filter does not change the result counts or the sets of matched issues, categories, or severities for any of the three approaches. Quality appears effectively identical with and without the filter. The filter is at least not harmful, but it does not demonstrably improve focus or precision for this query, so impact is low. |
| Best Variant | 4/5 | All three approaches (near_text, BM25, hybrid) retrieve BCIN-6567 and the relevant categories/severities. BM25 and hybrid return more results (5 vs 3 for near_text) with similar signal, offering slightly better recall at the cost of some additional noise. Hybrid with filter and BM25 with filter behave identically in terms of matched issues and categories; given the goal of robust retrieval, the hybrid variants typically balance semantic and lexical signals better, so “hybrid with filter” is marginally preferable overall, though the advantage here is small. |

**Total Score:** 18/25

**Best Variant:** hybrid with filter

**Recommendations:**

1) Boost RCA-specific signals for this query type: Since the filter (type=rca) does not change results, ensure the type field is actually influencing scoring, not just hard-filtering. Consider a scoring boost for type=rca when the query looks like an incident/bug description.

2) Emphasize key domain terms in ranking: Increase weight for tokens like “filter editor”, “workstation”, “Excel import”, and “validation” in BM25/hybrid scoring so documents that mention this combination rank higher than generic editor or Excel issues.

3) Add field-level weighting: Give higher weight to matches in title/summary/issue-id versus body text. That will help RCAs directly about workstation filter-editor Excel import problems outrank tangentially related dashboard or theming items.

4) Refine category mapping: Ensure AttributeFormListEditor is mapped as a subcategory or alias under filters-and-metrics/editors so that RCAs tagged specifically with that component are strongly surfaced for relevant queries.

5) Consider query-time expansion: For queries mentioning “import validation” and “large Excel files,” expand internally to include synonyms like “upload,” “file size,” “row limit,” “Excel workbook,” and “validation failures” to catch RCAs that may phrase the same problem differently while still prioritizing workstation + filter-editor context.

---

### Test Case #5

**Query:** Level Editor failing to persist metric configuration changes

**Expected Results:**
- Categories: Workstation, Filter & Metric Editors, Level Editor
- Severity: high, medium
- Issues: BCED-3909
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The key expected issue BCED-3909 is present across all variants, and the expected high/medium severities are covered. Expected categories "workstation" and "filters-and-metrics" appear, which map well to Workstation and Filter & Metric Editors. However, there is no explicit "Level Editor" category; instead, only a generic "editors" category shows up, so relevance is good but not perfect to the specific Level Editor context. |
| Completeness | 5/5 | Minimum Matches = 1 and the specific expected issue BCED-3909 is found in all variants. Expected severities (high, medium) are present. While more Level-Editor-specific hits might exist, the test’s explicit minimum requirements are fully satisfied. |
| Precision | 3/5 | Results also include a number of other issues (BCIN-6594, BCVE-5836, BCIN-6567, BCDA-7122, BCVE-5784, plus additional ones in hybrid) spanning export, dashboard, modern-grid, themes, etc. These are adjacent product areas but not tightly scoped to the Level Editor persistence problem. Noise is moderate: we do get the key RCA, but several results are likely tangential. Hence, mid-level precision. |
| Filter Impact | 2/5 | Adding type=rca made no difference in result counts, matched issues, categories, or severities for near_text and bm25, and only increased recall (more issues) in hybrid without improving alignment to the specific Level Editor persistence scenario. There is no clear qualitative improvement; in hybrid it arguably reduces precision slightly by adding more non-core categories. Some minimal credit because filters at least did not harm recall of the key RCA. |
| Best Variant | 4/5 | All three approaches retrieve BCED-3909 and the right general categories. Hybrid (with or without filter) has higher recall (more issues and categories), which can be useful for RCA exploration, but it also increases noise. Given this trade-off, hybrid slightly edges out others because it still contains the core RCA while offering broader coverage around editors/workstation/filters-and-metrics. However, the gain is incremental rather than dramatic. |

**Total Score:** 18/25

**Best Variant:** HYBRID - WITH filter

**Recommendations:**

1) Boost Level Editor semantics: Ensure that documents related specifically to the Level Editor are tagged with a distinct category (e.g., `level-editor`) or strongly associated keywords, and configure the search ranking to boost that category when queries mention "Level Editor".
2) Phrase & field boosting: Increase weight for phrases like "persist metric configuration", "derived metric", and "save metric changes" in title and summary fields so that RCAs directly addressing persistence of metric configs rank above tangential editor/dashboard issues.
3) Category-level re-ranking: When the query mentions editors and metrics together, prioritize results that include both `workstation` and `filters-and-metrics` (and future `level-editor`) over generic `editors`, `dashboard`, or `export` categories.
4) Improve RCA filter behavior: Verify that the `type=rca` filter is correctly mapped and consider adding a secondary filter or boost for RCA-specific fields (root cause, resolution) that contain "persistence"/"saving" + "metric"; this should increase the specificity of filtered results.
5) Hybrid tuning: In the hybrid search, slightly decrease the weight of the lexical component for broad, generic term matches (e.g., just "editor" or "dashboard") and increase weight for semantic similarity around persistence-saving problems; this should reduce noise while preserving the key RCA (BCED-3909).

---

### Test Case #6

**Query:** JavaScript prototype modification conflicts in embedding library

**Expected Results:**
- Categories: Embedding & Client-Side JavaScript Integration
- Severity: medium, high
- Issues: BCED-3889
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | The expected issue BCED-3889 is present in all variants. Expected categories (embedding & client-side JavaScript integration) are clearly matched via `embedding`, `client-integration`, and `javascript` in every approach. Severities include `medium` (as expected) and also `high/critical` in hybrid/BM25, which is acceptable since the description mentions prototype conflicts and integration issues that can be serious. Overall, the results strongly align with the intent of JavaScript prototype modification/embedding conflicts. |
| Completeness | 5/5 | The minimum requirement was at least 1 expected match (BCED-3889). All six variants return BCED-3889, satisfying the minimum. Hybrid and BM25 variants additionally surface related issues in similar areas (library/javascript/client-integration/embedding), so the set is more than complete with respect to the specified minimum. |
| Precision | 4/5 | All variants include the highly relevant BCED-3889. NEAR_TEXT is very focused (only that plus another related issue id in the same result), giving high precision. BM25 and HYBRID introduce more results with broader categories (iserver, dashboard, themes-and-palettes, etc.), which suggests some noise but still in reasonably related technical domains (library, javascript, stability, embedding). There is some dilution of focus in hybrid (5 results with many categories), but nothing blatantly irrelevant. Precision is good but not perfect due to added breadth/noise. |
| Filter Impact | 3/5 | Adding the `type=rca` filter does not change result counts or matched issues for any method (NEAR_TEXT: 1→1, BM25: 2→2, HYBRID: 5→5) and the categories/severities remain essentially identical. That indicates the filter is functioning but provides no visible quality improvement for this query—neither in relevance, completeness, nor precision. Neutral impact rather than helpful or harmful, so a mid score is appropriate. |
| Best Variant | 4/5 | HYBRID (with or without filter) appears to perform best overall: it finds BCED-3889 consistently, includes the right categories (embedding, javascript, client-integration), and surfaces additional potentially relevant integration/JS/library issues, giving good recall at acceptable precision. NEAR_TEXT is extremely precise but may miss other useful related RCAs. BM25 finds BCED-3889 plus other issues but with slightly less semantic assurance than hybrid. However, hybrid also introduces more breadth/noise (many categories), so it’s strong but not perfect, warranting 4 instead of 5. |

**Total Score:** 21/25

**Best Variant:** HYBRID with filter

**Recommendations:**

1) **Boost core intent terms**: Increase weights for terms/concepts related to prototype modification and conflicts (e.g., "prototype pollution", "prototype override", "global object modification", "host application conflicts") within the embedding and BM25 layers so that items explicitly mentioning these issues rank higher than generic JS/library items.

2) **Category-aware ranking**: For queries mentioning embedding and JavaScript, increase ranking boosts for documents tagged with `embedding`, `javascript`, and `client-integration` and reduce weights for more generic categories like `dashboard`, `themes-and-palettes`, or `excel` when they co-occur, to tighten focus.

3) **Hybrid re-ranking**: In the hybrid pipeline, apply a second-stage re-ranker that prioritizes:
   - Presence of issue BCED-3889 when query strongly matches it.
   - Textual patterns like "prototype" + ("modify" | "pollution" | "conflict" | "override").
   - High overlap with embedding/client-integration terminology.
   This can keep hybrid’s good recall while trimming noisy results.

4) **Result capping and diversity**: For queries of this type, consider a smaller default result window (e.g., top 3) plus diversity constraints so that returned RCAs are tightly aligned with client-side JS integration issues rather than spanning too many distant categories.

5) **Filter diagnostics**: Since `type=rca` did not change results, verify whether:
   - Non-RCA docs are even eligible for this query.
   - The filter is redundant with the underlying index for these docs. If so, consider either removing it in this context or enhancing document typing so the filter can meaningfully exclude non-RCAs when they exist.

---

### Test Case #7

**Query:** Tooltip display showing incorrect maximize minimize text

**Expected Results:**
- Categories: Library & UI, Tooltip
- Severity: low, medium
- Issues: BCDA-7122
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The key expected issue BCDA-7122 is present across all variants, which is strong topical alignment with the tooltip/state-coupling query. However, the matched categories skew toward modern-grid, visualization-logic, dashboard, etc., and do not surface the more specific expected categories (Library & UI, Tooltip). So issue-level relevance is very good, but category-level alignment is only partial, not perfect. |
| Completeness | 5/5 | Minimum expected matches = 1 and the critical expected issue BCDA-7122 is found by all six variants. Some variants (BM25 and Hybrid) also retrieve additional related issues, so the minimum bar for completeness is fully met and slightly exceeded. |
| Precision | 3/5 | NEAR_TEXT is very focused (1 result, includes BCDA-7122) and therefore high precision. BM25 returns 2 results including BCDA-7122 plus other issues that may be less directly tied to tooltip text, slightly diluting precision. HYBRID returns 5 results and introduces several issues across broad categories (iserver, themes-and-palettes, etc.), which is noticeably noisier. Overall signal is good but there is non-trivial noise, especially in Hybrid, so precision is moderate rather than high. |
| Filter Impact | 2/5 | Adding the type=rca filter does not change result counts, issues, categories, or severities for any of the three methods: NEAR_TEXT, BM25, and HYBRID all have identical matched sets with and without the filter. Thus, the filter neither improves nor harms result quality and appears functionally redundant for this query. Very limited positive impact, hence a low but non-zero score. |
| Best Variant | 4/5 | HYBRID with filter is the best overall: it finds the expected BCDA-7122 and more potentially relevant surrounding RCAs, giving better recall and context than NEAR_TEXT (which is too narrow) and slightly richer coverage than BM25. However, HYBRID also brings more noise, so its advantage is not perfect, but in aggregate it provides the strongest mix of completeness and relevance for RCA discovery. |

**Total Score:** 18/25

**Best Variant:** hybrid with filter

**Recommendations:**

1) Category tuning: Ensure RCAs like BCDA-7122 are additionally tagged or boosted under categories such as `Library & UI` and `Tooltip` so that category-level signals align with expectations for UI text/tooltip queries.
2) Tooltip synonym expansion: Add domain synonyms and phrase mappings such as `tooltip`, `hover text`, `button label`, `maximize/minimize`, `window state`, and `icon state` into the query expansion logic, particularly in the semantic/NEAR_TEXT component.
3) Hybrid re-ranking: In the HYBRID pipeline, re-rank results to prioritize those with (a) direct mention of tooltip/hover text/state-coupling and (b) lower severity (low/medium) when the query suggests minor UI text correctness issues. This should push BCDA-7122-like items to the top and demote generic dashboard/export/stability RCAs.
4) Filter usefulness: Since `type=rca` did not change results, verify the filter is correctly implemented and consider adding stronger type-based boosts or additional facets (e.g., `component=UI` or `area=Library`) that actually influence ranking.
5) Precision safeguards for HYBRID: Limit the number of low-similarity tail results or apply a similarity threshold for HYBRID so that obviously off-topic categories (e.g., iserver, themes-and-palettes) are less likely to appear high when the query is narrowly about tooltip text and window-state labels.

---

### Test Case #8

**Query:** Transaction popup positioning broken with Pendo integration

**Expected Results:**
- Categories: Library & UI, Transaction Popup, Pendo Integration
- Severity: medium
- Issues: BCDA-6846
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 4/5 | The key expected issue BCDA-6846 is present in all variants, which is the most important relevance signal. Expected severity (medium) is also present. Category-wise, we do see partially aligned concepts: `client-integration` and `embedding` map reasonably to "Pendo integration" and third‑party UI embedding, and `javascript` + UI-related categories (dashboard, modern-grid, visualization-logic, library in hybrid) are directionally aligned with UI positioning issues. However, the specifically expected categories (Library & UI, Transaction Popup, Pendo Integration) are not explicitly surfaced in the matched category list, which indicates only approximate rather than exact topical alignment. Hence, high but not perfect relevance. |
| Completeness | 5/5 | Minimum Matches is 1 and the primary expected issue BCDA-6846 is clearly retrieved by all six variants. Severity medium is found as well. Even though some additional expected categories are not explicitly listed, from the test definition perspective (at least one expected issue), completeness is fully satisfied. |
| Precision | 3/5 | NEAR_TEXT and BM25 each return 1–2 results and appear focused, with both including BCDA-6846 and only a small set of related issues. HYBRID returns 5 results and introduces a broader mix of issues and categories (e.g., iserver, stability, themes-and-palettes, workstation, excel, etc.), which are likely less directly related to a transaction popup + Pendo positioning bug, indicating more noise. Overall precision is acceptable but not tight across all variants, especially hybrid, so a mid-range score is appropriate. |
| Filter Impact | 3/5 | Adding the type=rca filter does not change result counts or the lists of matched issues, categories, or severities for any search type. That suggests the filter is correctly non-destructive (it does not remove needed RCAs) but also does not noticeably improve the focus or relevance of the results for this query. Neutral to mildly positive impact (ensures RCA type) but no tangible quality gain in these metrics, so a middle score fits best. |
| Best Variant | 4/5 | All three search approaches retrieve the key RCA BCDA-6846. NEAR_TEXT and BM25 give concise sets, with BM25 being particularly targeted (1 result set, still including BCDA-6846 and correct severity and integration-related categories). HYBRID covers more issues and categories but at the cost of increased noise. For this specific query, BM25 (with or without filter) appears most effective: it surfaces the crucial RCA while keeping the result set small and focused. It doesn’t earn a 5 because relevance categories are only partially aligned with the expected domain and we lack strong evidence that BM25 ranks BCDA-6846 first, but among the options it is the strongest overall performer. |

**Total Score:** 19/25

**Best Variant:** BM25 with filter

**Recommendations:**

1) Strengthen domain-specific category mapping
- Add or refine taxonomy fields so that documents like BCDA-6846 are explicitly tagged with:
  - `transaction-popup` or an equivalent UI component tag
  - `pendo` or a more generic `third-party-analytics` / `third-party-overlay` tag
  - A clear `library-ui` / `ui-layout` category.
- Backfill these tags for historical RCAs related to UI overlay/positioning bugs with third-party integrations.

2) Improve semantic understanding of integration + UI terms
- Expand synonyms and query rewriting so that terms like "Pendo integration", "embedded guides", "in-app tours", "third-party widgets" map to a shared concept.
- Similarly, normalize "popup positioning", "overlay alignment", "modal placement", "tooltip offset" to a unified positioning/overlay concept.
- Use these normalized concepts in the vector index so NEAR_TEXT can better align queries to RCAs like BCDA-6846 and related cases.

3) Tune ranking to emphasize component + integration matches
- Boost documents where:
  - Component tags (transaction-popup / modal) and integration tags (pendo / client-integration / embedding) co-occur.
  - UI-positioning-related keywords appear in the RCA title or summary.
- For BM25 and HYBRID, add field-level boosts on RCA titles and root-cause fields if they mention both the UI element and the integration provider.

4) Reduce noise in HYBRID results
- For hybrid search, slightly downweight generic infrastructure categories (`iserver`, `stability`, `excel`, etc.) when the query clearly references a UI feature and named integration.
- Consider a post-filter/rerank step that demotes results lacking any explicit UI-component or integration tags when the query includes words like "popup" and "Pendo".

5) Validate filter utility
- Confirm that type=rca is correctly and consistently set on all RCA documents; if some RCAs are mis-typed, cleaning this up will make the filter more meaningful.
- Explore more granular filters (e.g., `component=transaction-popup`, `integration=pendo`) to give users the option to narrow results further when searching for integration-specific UI regressions.

---

### Test Case #9

**Query:** NULL pointer exceptions in engine object traversal workflows

**Expected Results:**
- Categories: I-Server Engine Stability, memory safety
- Severity: critical, high
- Issues: BCEN-4346, BCEN-4303
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | Both expected RCAs (BCEN-4303, BCEN-4346) are found across all variants. Categories include `iserver` and `stability`, which align with the expected I-Server Engine Stability and memory safety/root-cause theme of null pointer dereferences. Severity includes `critical`, matching expectations. While there are some extra issues from nearby domains (e.g., export, modern-grid), the core match to expected issues, categories, and severity is strong, so relevance is high. |
| Completeness | 5/5 | The test requires a minimum of 1 expected match and lists BCEN-4346 and BCEN-4303 as key issues. All 6 variants return both BCEN-4303 and BCEN-4346. Thus completeness relative to the test expectations is fully satisfied. |
| Precision | 4/5 | Results are centered on the correct issues and contain appropriate categories and severities. However, several additional issues and categories (e.g., BCVE-5784, BCVE-5836, BCIN-6594, dashboards, filters-and-metrics, themes-and-palettes) suggest some topical spread beyond strictly engine null-pointer RCAs. The signal is still strong (expected issues are present and critical/stability are emphasized), but there is a moderate amount of noise, especially in BM25 and hybrid where more non-engine issues appear. Hence, precision is good but not perfect. |
| Filter Impact | 2/5 | Adding the `type=rca` filter does not change result counts or matched issues for any of the three search types. The quality profile (issues, categories, severities) remains essentially identical. Filters neither improve nor degrade quality, and they don’t help remove noise in this case. Score is low because the filter brings no observable benefit even though it is conceptually appropriate for an RCA-only search. |
| Best Variant | 4/5 | All three approaches successfully surface both expected issues and correct categories/severities. The hybrid variants return slightly more results (5 vs 2 for near_text and 4 for BM25) and cover the same expected issues and categories, so hybrid offers the best balance of recall with acceptable precision. Between filtered and unfiltered, behavior is identical, so the best specific variant is “HYBRID - WITH filter” (semantically strongest setup, even if filter had no effect here). Score 4 rather than 5 because the extra noise prevents calling it clearly optimal in terms of precision. |

**Total Score:** 20/25

**Best Variant:** HYBRID - WITH filter

**Recommendations:**

1) Tighten RCA focus via filters or boosting:
- Ensure `type=rca` is enforced at index/query level so it can actually exclude non-RCA documents.
- Add boosting on fields like `root_cause`, `fix_description`, or tags related to memory safety, null pointer, NPE, dereference, etc.

2) Improve precision for engine/memory-safety queries:
- Boost documents that have categories/tags `iserver`, `engine`, `stability`, `memory-safety`, and down-rank those dominated by `export`, `excel`, `themes-and-palettes`, or dashboard/UI-related tags when the query mentions engine/NULL pointer.
- Add a domain-specific synonym/keyword list: map phrases like “null pointer exception”, “NPE”, “null dereference”, “missing null check”, “defensive checks” to a shared concept and boost documents tagged with that concept.

3) Hybrid tuning:
- Rebalance the hybrid scoring weights slightly toward semantic similarity when queries mention low-level fault patterns (e.g., exceptions, segmentation fault, null pointer) to favor RCAs with matching technical language.
- Consider a reranking step over the top N hybrid results using a more precise model tuned for RCA root-cause relevance.

4) Result set control:
- For this query type, consider a modest cap on results or a higher score threshold so that only strongly related engine/null-pointer RCAs are returned in the first page.

5) Diagnostics for filters:
- Investigate why adding `type=rca` does not change results (e.g., check data quality of the `type` field, confirm all target docs are correctly labeled as RCA, and verify the filter logic in the query pipeline). Ensuring that filters behave as intended will be important for more complex RCA-only searches.

---

### Test Case #10

**Query:** Feature interaction defects combining Modern Grid with CGB and export

**Expected Results:**
- Categories: Grid (Modern) Visualization & Export, I-Server Engine
- Severity: high, critical
- Issues: BCVE-5836, BCVE-5784, BCIN-6594
- Minimum Matches: 1

**Evaluation Results:**

| Checkpoint | Score | Reasoning |
|------------|-------|-----------|
| Relevance | 5/5 | All three expected issues (BCVE-5836, BCVE-5784, BCIN-6594) are present across variants. Expected categories are hit: Grid (Modern) → modern-grid; Visualization & Export → visualization-logic + export; I-Server Engine → iserver. Severities include both high and critical as expected. Additional categories (library, dashboard, stability, etc.) are plausible context rather than noise. Overall, the matched content closely aligns with the described feature interaction defects around Modern Grid, CGB/export, and server integration. |
| Completeness | 5/5 | Minimum expected matches = 1, but the system retrieves all three expected issues: BCVE-5836, BCVE-5784, BCIN-6594. Both NEAR_TEXT and HYBRID variants (with and without filter) surface these, and BM25 also surfaces the three expected issues. Completeness is fully satisfied for this test case. |
| Precision | 4/5 | Results are strongly clustered around relevant categories (modern-grid, export, iserver, visualization-logic, stability). There are some extra issues and categories (e.g., javascript, client-integration, editors, workstation, themes-and-palettes) that may be only partially related to the specific feature interaction scenario, but the noise is moderate, not overwhelming. Given that all expected issues are present and the category set still makes functional sense for a complex workflow, precision is good but not perfect. |
| Filter Impact | 3/5 | Adding type=rca filter did not change result counts or matched entities for any search type: NEAR_TEXT stays at 4 results, BM25 at 3, HYBRID at 5, with identical matched issues/categories/severities. This suggests the filter is either redundant for this query or not providing additional focus. It doesn’t harm quality but also doesn’t clearly improve it. Neutral/slightly low score because a well-tuned RCA filter should typically tighten precision for RCA-only retrieval. |
| Best Variant | 5/5 | HYBRID (with or without filter) provides the broadest but still highly relevant coverage: it includes all expected issues, all expected category signals (modern-grid, export, iserver, visualization-logic), and the desired severities. Compared to NEAR_TEXT and BM25, HYBRID adds a bit more context (e.g., client-integration) useful for understanding complex combined workflows, aligning with the description of integration fragility. Therefore HYBRID WITH FILTER is the best overall variant for this query. |

**Total Score:** 22/25

**Best Variant:** hybrid with filter

**Recommendations:**

1) Boost Multi-Feature Interaction Signals: Strengthen ranking when multiple key facets co-occur in the same document: modern-grid + export + iserver (and possibly stability). This will further prioritize RCAs that explicitly involve complex workflows.

2) Emphasize Integration / Workflow Terms: Add term and embedding boosts for phrases like "feature interaction", "combined workflow", "integration", "chained actions", and “export from Modern Grid/CGB”. This will help distinguish simple grid issues from multi-feature interaction defects.

3) Tune Category Weights: Slightly down-weight more generic or tangential categories (themes-and-palettes, editors, javascript) when modern-grid + export + iserver are present, to improve precision for this query pattern.

4) Make RCA Filter More Discriminative: Investigate why type=rca does not change results for this query. Ensure the filter is:
   - Correctly mapped to RCA-specific metadata.
   - Potentially combined with a ranking boost (not just a hard filter) that prefers RCA documents over non-RCAs, especially when multiple candidate docs match.

5) Query Understanding Template for Similar Cases: For queries that mention multiple features (e.g., “Modern Grid + CGB + export”), parse them into facets and ensure the retrieval pipeline explicitly looks for documents that mention all (or most) of these facets together, rather than any one of them independently. This will further enhance precision for feature-interaction RCA searches.

---
