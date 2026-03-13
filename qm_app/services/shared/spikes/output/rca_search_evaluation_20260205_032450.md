# RCA Search Verification & Evaluation Report

**Generated:** 2026-02-05 03:24:50
**Total Test Cases:** 10
**Average Score:** 3.6/25

---

## Executive Summary

Evaluated 10 test cases with average score: 3.6/25
- Test Case #1: 3/25 (Best: BM25 with filter (type=rca), with HYBRID with filter as a close equivalent; neither meets relevance requirements, but they are the least-bad choices based on scope and performance.)
- Test Case #2: 3/25 (Best: HYBRID - WITHOUT filter)
- Test Case #3: 5/25 (Best: BM25 without filter (narrowly over Hybrid without filter, though both failed to retrieve expected RCAs))
- Test Case #4: 3/25 (Best: BM25 with filter or HYBRID with filter (tie; both have same poor but maximal coverage among RCA-filtered runs))
- Test Case #5: 3/25 (Best: NEAR_TEXT - WITHOUT filter)
- Test Case #6: 4/25 (Best: hybrid without filter)
- Test Case #7: 4/25 (Best: Hybrid with filter (type=rca))
- Test Case #8: 4/25 (Best: hybrid without filter)
- Test Case #9: 3/25 (Best: hybrid with filter)
- Test Case #10: 4/25 (Best: Hybrid without filter (very weakly preferred; none of the variants retrieved the expected RCA signals))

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
| Relevance | 0/5 | None of the variants returned any of the expected elements: no matching issues (BCIN-6594, BCVE-5836, BCVE-5784), no expected categories (Grid (Modern) Visualization & Export, export, excel), and no expected severities (high, critical). From the data given, there is effectively zero demonstrated relevance to the query intent of Modern Grid Excel export/null handling RCAs. |
| Completeness | 0/5 | The minimum expected matches is 1 (any of the listed issues, categories, or severities). All variants show zero matches on all expected dimensions. Therefore the system completely fails the completeness requirement for this query. |
| Precision | 1/5 | Conceptually, precision cannot be properly assessed because we do not know whether the returned documents are actually relevant; we only know they do NOT match the specific expected issues/categories/severities. However, given that the query is very specific and none of the known relevant signals were hit, it is likely that the results are mostly or entirely off-topic, indicating poor precision with respect to the true user intent. A low but non-zero score (1) is given to reflect this uncertainty rather than assuming absolute worst-case noise. |
| Filter Impact | 1/5 | Adding the RCA filter reduced NEAR_TEXT results from 3 to 0 (over-filtering and losing any potential candidates) and did not improve alignment with expectations for BM25 or HYBRID (still zero matches on all expected signals). Filter use neither improved relevance nor completeness; in the NEAR_TEXT case, it likely harmed recall. A score of 1 reflects that filters at least constrained scope but did not add quality. |
| Best Variant | 1/5 | BM25 WITH filter and HYBRID WITH filter both returned 6 results but none matched the expected issues/categories/severities. NEAR_TEXT WITHOUT filter returned 3 results but also no matches. Since no variant shows clear superiority in relevance, the best we can say is that BM25/HYBRID WITH filter provide more candidates within RCA type while still failing to hit known relevant signals. They are only marginally preferable due to better runtime (BM25 with filter) and fully RCA-scoped results (vs NEAR_TEXT without filter), but effectiveness is still extremely poor. |

**Total Score:** 3/25

**Best Variant:** BM25 with filter (type=rca), with HYBRID with filter as a close equivalent; neither meets relevance requirements, but they are the least-bad choices based on scope and performance.

**Recommendations:**

1) Query & synonym tuning
- Add domain-specific synonyms and boosting around key terms:
  - "Modern Grid", "Grid (Modern)", "grid visualization", component codenames if any.
  - "export", "Excel", "XLSX", "download", "spreadsheet".
  - "null handling", "NULL", "blank", "empty cells", "missing values".
  - "fit-to-content", "auto-size column", "auto-fit", "column width".
- Ensure issue IDs (BCIN-6594, BCVE-5836, BCVE-5784) are strongly indexed and boosted when present in title, tags, or body.

2) Field-level boosting and structure
- Boost RCA fields commonly used to encode this intent:
  - Component/module/category fields containing: Grid (Modern), Visualization, Export, Excel.
  - Severity fields: high, critical.
  - Problem description/summary fields containing both "grid" and "excel" or both "export" and "null".
- Make sure issue keys (BCIN-*, BCVE-*) are tokenized as a single term and searchable as exact matches.

3) Hybrid search tuning
- For hybrid:
  - Increase BM25 contribution for exact lexical terms like "Excel", issue IDs, and "Modern Grid".
  - Ensure the vector model is trained or fine-tuned on internal RCA text so it understands domain-specific phrasing (e.g., mapping "null handling" to NPE, null cell, empty value issues).
  - Add query-time expansion: e.g., from "null handling" to ["null", "NullPointer", "NPE", "empty", "missing", "blank"].

4) Filter and recall improvements
- Review the RCA `type=rca` filter:
  - Validate that all known relevant RCAs (BCIN-6594, BCVE-5836, BCVE-5784) are actually indexed with `type=rca`.
  - Check there is no misclassification (e.g., some RCAs stored as "incident", "bug", or another type).
- Consider a two-step process:
  - Step 1: Run a broader search (no type filter) to verify that relevant issues are retrievable at all.
  - Step 2: Then constrain to RCA type once you confirm indexing and mapping are correct.

5) Evaluation and tuning loop
- Build targeted test queries for each of the expected RCAs:
  - E.g., query: "BCIN-6594", "BCVE-5836", "BCVE-5784", "Modern Grid Excel export null", "Modern Grid export fit-to-content".
- Verify that each of these returns the correct RCA in top positions; if not:
  - Inspect per-document fields to ensure issue ID, category, and severity are indexed and not analyzed in a way that breaks matching.
  - Adjust analyzers (e.g., keep hyphens in issue IDs, avoid over-stemming technical terms like "Excel").

6) Result presentation & debugging aids
- Add debug output for each returned result:
  - Which fields matched the query terms.
  - Contribution of lexical vs vector scores.
  - Applied filters.
- Use this to see why documents that clearly should match "Modern Grid" or "Excel" are not surfaced, then adjust analyzers/weights accordingly.

Implementing these changes should ensure that RCAs for Modern Grid Excel export issues (null handling and fit-to-content) are reliably retrieved and ranked highly for similar queries.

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
| Relevance | 0/5 | No categories, issues, or severities matched the expectations for any variant. The query is clearly about I-Server engine crashes tied to embedded color palettes and specific BCEN issues, but the system reported zero matched categories and zero matched issues across all runs. This indicates no demonstrated topical relevance to the expected RCA documents. |
| Completeness | 0/5 | Minimum expected matches is 1 (e.g., one of BCEN-4346 or BCEN-4303, or at least one RCA on I-Server engine crashes with embedded objects/color palettes). The results show zero matched expected issues and zero matched expected categories/severities for all variants, so completeness is not achieved at all. |
| Precision | 1/5 | While there is no evidence of correct matches, the result counts are small (3–6 results), which suggests the system is not returning a large volume of noisy documents. However, because we have no indication that any of these few results are relevant, precision cannot be considered good. A minimal score is given only because the results are not obviously over-broad or excessively noisy by count. |
| Filter Impact | 1/5 | Adding the RCA-type filter did not surface any of the expected issues or categories and, in some cases (e.g., NEAR_TEXT), reduced the result count to zero. There is no quality improvement in terms of relevance or completeness; the only effect is fewer (still non-matching) results. This is a slight negative impact on recall without any observed gain in precision, so the filter impact is poor. |
| Best Variant | 1/5 | All variants failed to retrieve any expected issues or categories. The only minor differentiator is that the HYBRID WITHOUT filter produced the largest set (6 results), which at least offers slightly more opportunity for a relevant hit if re-ranked or manually inspected. However, since no matches to expectations are reported, no variant clearly ‘performs well’; any preference is marginal and based solely on potential coverage rather than demonstrated effectiveness. |

**Total Score:** 3/25

**Best Variant:** HYBRID - WITHOUT filter

**Recommendations:**

1) Query understanding & synonym expansion:
- Add domain-specific synonyms and embeddings that connect “I-Server”, “engine”, “crash”, “embedded color palettes”, and “report themes” to known RCA terminology (e.g., “engine stability”, “embedded objects”, “palette traversal”, “NULL pointer dereference”).
- Ensure issue IDs patterns like BCEN-#### are strongly indexed and heavily weighted when they appear in documents so that queries that mention (or are similar to) those IDs map directly.

2) Field boosting & structured metadata:
- Boost fields that store issue ID, category, and severity. For RCA-only searches, an RCA’s issue ID or category match should dominate over generic text similarity.
- Explicitly tag RCAs with categories like “I-Server Engine Stability” and “embedded objects/color palettes” and ensure these tags are part of the searchable metadata.

3) Improve RCA filter behavior:
- Verify that the type=rca filter is correctly aligned with the data: confirm that the expected RCAs (BCEN-4346, BCEN-4303) are tagged with type=rca and not excluded by other filters.
- If the filter is too restrictive or misconfigured (e.g., different type values or missing type on legacy records), fix the metadata or the filter condition.

4) Retrieval tuning:
- For BM25: Adjust analyzers so that multi-word phrases like “I-Server crashes” and “embedded color palettes” are indexed as phrases and given higher weight; ensure hyphenated tokens like “I-Server” are normalized consistently.
- For NEAR_TEXT: Retrain or expand the vector model with domain RCAs so it better captures relationships between “embedded color palette traversal” and “NULL pointer checks/segfaults”.
- For HYBRID: Increase the weight of the vector component for semantic matches about crashes and embedded objects while still allowing exact-issue-ID and category matches from BM25.

5) Relevance feedback & evaluation data:
- Manually label the key RCAs (BCEN-4346, BCEN-4303) and similar crash-related RCAs as positive examples for this and related queries, then tune ranking using these labels.
- Add unit tests for queries involving engine crashes with embedded content so that future changes must demonstrate retrieval of the correct RCA issues before deployment.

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
| Relevance | 0/5 | No results in any variant matched the expected categories (I-Server Engine, Iterator / Pointer Management, memory safety), expected severity (critical), or expected BCVE issues (BCVE-5836, BCVE-5784). From the available data, none of the retrieved documents are confirmed relevant to iterator/pointer lifetime or use-after-free crashes, so relevance is effectively zero. |
| Completeness | 0/5 | Minimum expected matches is 1 RCA related to unsafe iterator ownership / memory management. Across all 6 variants, there are zero matched expected issues or categories, and the near_text+filter variant even returns 0 results. The system did not retrieve any of the target RCAs, so completeness is 0. |
| Precision | 2/5 | Although we cannot see document contents, we know that none of the results match the expected categories/issues/severity. That strongly suggests the results are off-topic for the specific RCA need. However, result counts are relatively small (max 6), indicating the system is not returning huge amounts of noise. Low—but not worst—precision: 2/5. |
| Filter Impact | 1/5 | Applying the RCA type filter did not introduce any correct matches and, for near_text, actually reduced results from 1 to 0. For BM25 and Hybrid, result counts remained high but still with no correct matches. The filter neither improved relevance nor precision for this query and in one case degraded recall. Very limited positive impact: 1/5. |
| Best Variant | 2/5 | All variants failed to retrieve the expected RCAs. Among them, BM25 (with or without filter) and Hybrid (with or without filter) at least returned several documents, which might contain partially related content, but we have no evidence any are correct. NEAR_TEXT with filter returned 0 results, which is strictly worse. The relatively least-bad options are BM25 without filter and Hybrid without filter, but since none fulfilled the expectations, the best-variant performance is low: 2/5. |

**Total Score:** 5/25

**Best Variant:** BM25 without filter (narrowly over Hybrid without filter, though both failed to retrieve expected RCAs)

**Recommendations:**

1) Query understanding & expansion:
- Add domain-specific synonyms and expansions for "iterator" and "pointer" (e.g., "smart pointer", "shared_ptr", "unique_ptr", "raw pointer", "iterator invalidation").
- Expand "use-after-free" to include phrases like "dangling pointer", "freed memory access", "lifetime bug", "invalid iterator".
- Use query rewriting to boost terms tied to memory safety and lifetime issues when those appear in the query.

2) RCA metadata & indexing improvements:
- Ensure RCAs BCVE-5836 and BCVE-5784 are correctly tagged with categories: I-Server Engine, Iterator / Pointer Management, memory safety, and severity: critical.
- Confirm that issue IDs (BCVE-5836, BCVE-5784) are indexed as searchable fields and are included in BM25 and vector indexing.
- Add more fine-grained tags like "use-after-free", "lifetime management", "iterator invalidation" to relevant RCAs.

3) Ranking & hybrid tuning:
- For queries mentioning "use-after-free", boost documents with memory-safety categories or text mentions of "use after free", "dangling", "freed", "lifetime", "iterator".
- In hybrid search, increase the weight of lexical (BM25) signals for highly technical bug descriptions, as they often rely on exact terminology.
- Add field-wise boosts so that matches in categories, severity, and issue IDs strongly influence rank.

4) Filter behavior:
- Validate the `type=rca` filter: confirm all RCA documents, including BCVE-5836 and BCVE-5784, actually have `type=rca` set.
- If some RCAs are mis-labeled or missing the `type` field, fix and reindex.
- Consider a fallback strategy: if `type=rca` + query yields 0 results, relax filter or switch to a broader type set while keeping strong ranking on RCA-like documents.

5) Diagnostics & evaluation:
- Run targeted lookups for BCVE-5836 and BCVE-5784 by ID to confirm they are in the index and inspect their stored text and metadata.
- Check whether those RCAs contain the key query terms; if not, enrich them with a short "search synopsis" field summarizing the bug using typical terms ("iterator lifetime", "use-after-free crash").
- Add test cases that directly use those issue IDs and variations of this query (e.g., "iterator invalidation causing use after free"), and tune ranking until at least one expected RCA appears in top 3 for each.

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
| Relevance | 0/5 | None of the variants matched the expected issue (BCIN-6567), categories (Workstation, Filter & Metric Editors, AttributeFormListEditor), or severities (high/medium). From the data provided, there is effectively zero confirmed alignment with the expected RCA topic of filter editor state validation and large Excel import problems. |
| Completeness | 0/5 | Minimum expected matches is 1 (for either the specific issue BCIN-6567 or at least a correctly categorized RCA). The reported matched issues/categories/severities are all ‘None’ for every variant, so the minimum requirement is not met. |
| Precision | 1/5 | We know there are results (up to 6 for BM25 and Hybrid), but none are identified as correct matches. Without relevance signals, precision is presumed poor with respect to the specific RCA needed. A small partial score is given only because result counts are modest (not obviously extremely noisy), but in terms of true problem-focused precision, they are essentially 0. |
| Filter Impact | 1/5 | Applying the type=rca filter did not surface any correct matches or expected metadata. NEAR_TEXT with filter returned 0 results (worse coverage), while BM25 and HYBRID with filter returned the same count as without filter, still with no relevant matches. There’s no evidence of improved quality; at best, the filter slightly constrained NEAR_TEXT but failed to retrieve the desired RCA. |
| Best Variant | 1/5 | BM25 and HYBRID (with and without filter) returned more documents (6) than NEAR_TEXT without filter (2) and NEAR_TEXT with filter (0), providing at least some coverage. However, since none of the variants surfaced any expected issue/category/severity, the performance is broadly similar and poor. A minimal score is assigned to reflect that BM25/HYBRID at least retrieved some candidates that could potentially be reranked or improved. |

**Total Score:** 3/25

**Best Variant:** BM25 with filter or HYBRID with filter (tie; both have same poor but maximal coverage among RCA-filtered runs)

**Recommendations:**

1) Query & Index Tuning:
- Ensure BCIN-6567 and related RCA documents explicitly contain key terms from the query (e.g., “AttributeFormListEditor”, “filter editor”, “Excel import”, “large Excel files”, “validation”) in searchable fields (title, summary, tags).
- Add domain-specific synonyms and expansions: map “large Excel files” to terms like “big spreadsheets”, “XLSX import performance”, “file size limit”, “Excel upload”, “bulk attribute import”. Map “filter editor” to “Filter & Metric Editors”, “AttributeFormListEditor”, “filter UI”.

2) Metadata & Facets:
- Normalize and enforce category/severity metadata (Workstation, Filter & Metric Editors, AttributeFormListEditor; high/medium) on the relevant RCAs so filters and boosting can work reliably.
- Introduce a dedicated field for issue IDs (e.g., BCIN-6567) and boost it heavily when the query contains an issue-like pattern.

3) Ranking Strategy:
- For hybrid search, explicitly boost matches on category, issue ID, and severity when present, so that any RCA about BCIN-6567 or AttributeFormListEditor ranks at the top.
- Add a short, curated summary field for RCAs and boost that field; it often carries the most semantically rich description (“Workstation filter editor import validation fails for large Excel files”).

4) Filter Behavior:
- Verify that type=rca is correctly set on RCA documents and that the filter is not excluding valid items by mistake.
- Consider soft-filtering (boosting type=rca) instead of hard-filtering when queries are very specific but yield 0 results with a hard filter.

5) Recall Improvements:
- Add a fallback step: if no results match issue/category/severity, run an expanded query (synonyms, stemming, phrase relaxations) or a pure semantic (near_text) search over all RCA content.
- Periodically evaluate which queries fail to find the expected BCIN issues and create targeted synonym/boost rules or manual mappings for those high-value RCAs.

6) Monitoring:
- Log queries that mention known issue IDs (e.g., BCIN-*) and verify that the corresponding RCA appears in top results. Use this as a regression test whenever search configuration changes.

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
| Relevance | 0/5 | No variants matched the expected issue (BCED-3909), categories (Workstation, Filter & Metric Editors, Level Editor), or severities (high, medium). Reported ‘Matched Issues/Categories/Severities: None’ across all variants, so relevance against ground truth is effectively zero. |
| Completeness | 0/5 | Minimum expected matches is 1 (for the specified RCA about Level Editor persistence issues with derived metrics). All variants show zero matched expected entities, so the system failed to retrieve the required RCA at all. |
| Precision | 1/5 | We know there are returned results (2 for NEAR_TEXT without filter, 6 for others), but none match the expected RCA or metadata. Without seeing the actual documents, we can’t confirm topicality; however, from a ground-truth perspective, all are effectively false positives. Precision against the defined expectations is near zero. A score of 1 reflects that results are at least constrained in count (not hundreds of random hits) but are not hitting the known relevant item. |
| Filter Impact | 1/5 | Applying the RCA type filter did not improve quality. NEAR_TEXT with filter returned 0 results (worse recall than without filter). BM25 and HYBRID had identical match stats with and without filters (same result counts, no expected matches). Filter neither improved relevance nor helped isolate the known RCA, and in one case removed all results. Minimal positive impact, hence low score. |
| Best Variant | 1/5 | All variants failed to retrieve the known relevant RCA. NEAR_TEXT without filter returned only 2 results (likely more focused but still not relevant per expectations). BM25 and HYBRID (with/without filter) returned 6 results but also no expected matches. Since none shows evidence of correctly retrieving BCED-3909 or matching expected metadata, no variant clearly performs well. Assigning a minimal score and picking a ‘best’ only in a very weak sense. |

**Total Score:** 3/25

**Best Variant:** NEAR_TEXT - WITHOUT filter

**Recommendations:**

1) Query–Document Language Alignment:
- Ensure the RCA for BCED-3909 contains explicit terms like “Level Editor”, “metric configuration”, “derived metric(s)”, “persist/persistence/save/saving”, and “configuration changes” in searchable fields (title, summary, problem description). If not, enrich metadata or add normalized keywords/synonyms.
- Add synonyms and domain-specific expansions in the retrieval pipeline: e.g., map “persist” ↔ “save/store/commit”, “metric configuration” ↔ “metric settings/metric definition/derived metric config”.

2) Field-Boosting / BM25 Tuning:
- Heavily boost RCA title, component/module fields (e.g., Category: Level Editor, Filter & Metric Editors, Workstation) and issue key fields (BCED-3909) so that documents tagged with these rise to the top on related queries.
- Verify that issue identifiers (BCED-3909) and categories are indexed as separate fields and are searchable/boosted.

3) Semantic (NEAR_TEXT) Improvements:
- Check that NEAR_TEXT is using a domain-tuned embedding model; if not, consider fine-tuning on RCA titles and summaries so it learns relationships between “Level Editor” and “metric configuration persistence” issues.
- Use hybrid scoring that explicitly combines semantic similarity with exact term and metadata matching (e.g., BM25 + embedding), and tune weights so that a strong metadata match (Level Editor + metric/derived metric) can override weaker semantic matches.

4) Filtering Logic and Data Quality:
- Validate that the RCA for BCED-3909 is correctly tagged with type=rca. The NEAR_TEXT + filter variant returning 0 results suggests possible mis-tagging or filter mismatches.
- Confirm that categories (Workstation, Filter & Metric Editors, Level Editor) and severity values (high/medium) are consistently populated and indexed as filterable and searchable attributes.

5) Query Rewriting and Hints:
- Implement query rewriting to add likely synonyms and related terms: from “Level Editor failing to persist metric configuration changes” to something like “Level Editor metric save failure derived metrics configuration not saved”.
- Allow users to filter directly by component/category (e.g., Level Editor) and severity to narrow down RCA documents when the free-text match is weak.

6) Evaluation & Debugging:
- For this specific query, run a debug search to see where BCED-3909 ranks (if retrieved at all). If it appears but low, adjust boosts/weights until it surfaces in the top results.
- Add this case as a regression test in your search evaluation suite so changes to indexing or ranking can be measured against the expectation that BCED-3909 must appear for this query.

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
| Relevance | 0/5 | No results matched the expected category (Embedding & Client-Side JavaScript Integration), severity (medium/high), or the specific issue BCED-3889. All variants report zero matched categories/issues/severities, so topical alignment to the intent (JS prototype modification / prototype pollution in embedding library) is effectively unknown and must be treated as not relevant for this evaluation. |
| Completeness | 0/5 | The test requires at least 1 match to the expected RCA (BCED-3889 or equivalent). All six variants show ‘Matched Issues: None’ and no expected categories or severities, so the minimum required matches (1) were not met. |
| Precision | 2/5 | Without details on the actual documents returned, we can’t fully assess topical precision. However, the low result counts (3–6 docs) suggest the queries are not returning a large volume of noisy content. Still, since none of the results map to the expected RCA, whatever was retrieved is effectively non-relevant from the test’s perspective, so precision cannot be considered good. A low, but non-zero score reflects that at least the system didn’t flood with random results, yet failed to surface the needed RCA. |
| Filter Impact | 1/5 | Adding the `type=rca` filter did not improve alignment with expected issues or categories. In fact, NEAR_TEXT with filter returned zero results, making it strictly worse in recall than NEAR_TEXT without filter. BM25 and HYBRID with filter preserved some results but still did not find BCED-3889 or the expected categories. The filter enforces document-type constraints but does not improve semantic quality here, so its impact on quality is minimal or negative. |
| Best Variant | 1/5 | None of the search types (near_text, bm25, hybrid) retrieved the expected RCA or categories. Among the three, HYBRID WITHOUT filter produced the largest result set (6), giving at least some chance that the relevant RCA might be among them (even though no matches were identified according to the tracking). However, since measured relevance is still zero, the overall effectiveness of all variants is poor. HYBRID slightly edges out others only by virtue of broader retrieval. |

**Total Score:** 4/25

**Best Variant:** hybrid without filter

**Recommendations:**

1) Query understanding / synonym expansion:
- Add domain-specific synonyms and phrase mappings so that queries mentioning "prototype modification", "prototype pollution", "host app integration", or "client-side JS embedding" map to RCAs tagged with terms like "JavaScript prototype pollution", "global object modification", "monkey patching conflicts", or specific library names.
- Consider query rewriting from high-level description ("prototype modification conflicts") to more canonical failure patterns used in RCA titles and tags.

2) RCA metadata and tagging:
- Ensure RCA BCED-3889 and similar issues are richly annotated with:
  - Category: Embedding & Client-Side JavaScript Integration
  - Keywords: prototype pollution, prototype modification, Object.prototype, Array.prototype, client-side SDK, host app conflict, global namespace
- Normalize fields for severity and categories and ensure they are indexed in both BM25 and vector representations.

3) Vector model tuning:
- Fine-tune or re-train the embedding model on your RCA corpus, focusing on JavaScript/embedding issues so that semantically similar phrases (e.g., "prototype modification" vs "prototype pollution" vs "monkey-patching") are closer in vector space.
- Use field-aware embeddings: prioritize title, summary, and root cause fields when generating vectors to better represent the RCA’s main theme.

4) Retrieval configuration:
- For NEAR_TEXT:
  - Increase recall parameters (e.g., larger candidate pool) and consider using multi-vector (per-field) search.
  - Add a boosted constraint on category and technology fields (e.g., language=JavaScript, platform=browser/client-side).
- For BM25:
  - Ensure titles, key tags, and issue IDs (like BCED-3889) are heavily weighted.
  - Verify that issue IDs are tokenized/indexed so exact-issue searches work reliably.
- For HYBRID:
  - Increase the weight of semantic (vector) part for this type of conceptual query and reduce over-reliance on keyword overlap.

5) Re-ranking and filters:
- Use an RCA-aware re-ranker (cross-encoder or LLM) that considers both the query and document fields to push JavaScript embedding/ prototype issues to the top.
- Maintain the `type=rca` filter, but guard against over-filtering by:
  - Allowing a fallback mode: if NEAR_TEXT+filter yields 0 results, automatically relax either the filter or the similarity threshold and then re-rank.

6) Diagnostics and test coverage:
- Run a direct search for the known RCA ID (BCED-3889) to validate indexing and filter behavior; fix any issues where ID searches fail.
- Add more test cases around:
  - Different phrasings of prototype pollution ("global object override", "extending native prototypes", etc.).
  - Other JavaScript embedding conflicts (e.g., multiple versions of libraries, global namespace collisions).
- Log which fields and terms matched for top results; use this to refine weighting and synonym dictionaries so that similar future queries route correctly to JavaScript embedding RCAs.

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
| Relevance | 0/5 | No variant returned any of the expected elements: category (Library & UI, Tooltip), severity (low/medium), or the specific issue BCDA-7122. With zero alignment to expected metadata, relevance must be scored as 0. |
| Completeness | 0/5 | The test requires at least 1 expected match (BCDA-7122 or a similar UI tooltip RCA). All variants reported ‘Matched Issues: None’ and no expected categories or severities. Minimum matches (1) were not achieved, so completeness is 0. |
| Precision | 2/5 | We only know counts, not content, but: NEAR_TEXT returned 0 results (perfectly precise but not useful). BM25 and HYBRID returned 4–6 results, none of which matched expectations. That strongly suggests the returned set is noisy with respect to the target issue type. Some precision exists (results are at least about something retrievable), but relative to the intent (RCA tooltip problem), precision is poor. Score: 2. |
| Filter Impact | 1/5 | Adding the RCA-type filter reduced result counts (e.g., HYBRID 6→4, BM25 4→4, NEAR_TEXT 0→0), which may marginally cut noise, but there is no improvement in matches: expected issues/categories/severities are still not found. The filter slightly tightens the set but does not improve quality in a meaningful way. Score: 1. |
| Best Variant | 1/5 | All variants failed to retrieve the expected RCA (BCDA-7122) or even match the right categories/severity. HYBRID WITH filter at least focuses on RCAs and reduces results slightly, which is marginally better than others, but the overall performance is still very poor. Score: 1, since there is a nominal ‘best’ but with very low effectiveness. |

**Total Score:** 4/25

**Best Variant:** Hybrid with filter (type=rca)

**Recommendations:**

1) Query understanding & expansion
- Add synonym/phrase mappings for UI/tooltip vocabulary: “maximize/minimize button,” “window controls,” “hover text,” “tooltip label,” “icon text,” “state-dependent label,” “incorrect tooltip,” “wrong hint text.”
- Normalize directionality and state language: map “maximize/minimize” ↔ “expand/collapse,” “open/close,” “full screen/restore.” This helps when the RCA uses different phrasing.
- Introduce semantic paraphrase expansion for state-coupling problems: e.g., queries mentioning “incorrect maximize minimize text” should boost documents mentioning “tooltip not updated with state,” “tooltip desynchronized from button state,” or “tooltip label mismatch.”

2) Indexing / metadata improvements
- Ensure RCA BCDA-7122 has rich textual fields indexed (title, description, root cause, fix, components like ‘UI’, ‘tooltip’, ‘maximize/minimize buttons’).
- Tag RCAs with finer-grained UI categories: `ui`, `tooltip`, `window-controls`, `button-labels`, and index these as searchable/filterable facets.
- Normalize severity labels (e.g., `low`, `medium`) and ensure they’re included in the indexed text or as filterable attributes.

3) Ranking & hybrid tuning
- For this type of short, specific UI query, increase the weight of BM25 term overlap on key fields like `title` and `summary`, and let NEAR_TEXT contribute semantic similarity on longer `description`/`root_cause` fields.
- Add field-level boosts for titles containing tooltip-related tokens, and for issues where components include `tooltip`, `UI`, or `window controls`.

4) Filter & facet strategy
- Make `category=UI` and `subcategory=Tooltip` (or equivalent) easily filterable in the UI and promote them for queries containing “tooltip”.
- Combine `type=rca` with a boosted filter or facet for tooltip-related components, rather than relying on type alone.

5) Diagnostics & data quality
- Manually verify why BCDA-7122 is not returned: 
  • Is it correctly indexed? 
  • Does it contain any of the obvious query tokens (tooltip, maximize, minimize, button, icon)? If not, update the RCA text to include them in a natural way (e.g., in summary or tags).
- Add test queries similar to this one (e.g., “wrong tooltip for collapse/expand,” “tooltip not matching button state,” “tooltip shows incorrect text on maximize button”) and use them to tune ranking/hybrid weights.

6) Fallback / recall mechanisms
- If semantic search (NEAR_TEXT) returns 0 results, introduce a fallback to relaxed BM25 with partial matching and broadened fields.
- Consider a light spelling/phrase relaxation: map “maximize minimize” without ‘/’ or ‘-’ to multiple token combinations and ensure the index keeps both tokenized forms (maximize, minimise/minimize) for language variants.

By implementing richer UI/tooltip-specific metadata, better synonym/state modeling, and more targeted ranking, the system should be able to surface BCDA-7122 and related tooltip RCAs for this query.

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
| Relevance | 0/5 | No results in any variant matched the expected issue (BCDA-6846), categories (Library & UI, Transaction Popup, Pendo Integration), or severity (medium). From the metadata summary, there is effectively zero alignment with the specified expectations, so relevance must be scored as 0. |
| Completeness | 0/5 | The test requires at least 1 expected match. Across all six variants, there were no matched issues, categories, or severities corresponding to the expectations. Therefore the minimum match requirement was not satisfied at all, yielding a completeness score of 0. |
| Precision | 2/5 | We lack detailed content of the returned documents, but we know that none map to the expected RCA (BCDA-6846) or related categories. That implies that whatever was returned was not strongly aligned with the user’s clearly scoped need. There is no evidence of massive noise (result counts are low), but the results also fail to capture the core intent (transaction popup positioning with Pendo integration). Given the failure on key intent with unknown but likely only weak topical overlap, precision is scored low at 2 rather than 0, to reflect that at least the result set is small and not obviously spammy/noisy. |
| Filter Impact | 1/5 | Adding the RCA filter reduced result counts (e.g., HYBRID from 6 → 2, NEAR_TEXT from 1 → 0), but did not introduce any correct matches. For NEAR_TEXT, the filter actually removed the only result. Since there is no measurable improvement in relevance or alignment with expectations, but some narrowing, this deserves a very low positive score: 1 for slightly tightening the set without improving quality. |
| Best Variant | 1/5 | All variants failed to retrieve the expected RCA or categories. HYBRID without filter returned the most results (6) and thus had the highest chance to contain something tangentially related, but from the evaluation data none matched the expectations. HYBRID with filter kept 2 results, still with no correct match. Since there is no clear success among variants, HYBRID can be regarded as the least-worst approach, but the overall performance is still very poor, so this checkpoint is scored 1. |

**Total Score:** 4/25

**Best Variant:** hybrid without filter

**Recommendations:**

1) Query understanding & synonyms:
- Add domain-specific synonyms and phrase mappings: map queries mentioning "Transaction popup", "transaction modal", "payment dialog" to the internal category/tag for Transaction Popup.
- Explicitly link "Pendo" to any third-party integration tags, such as "Pendo integration", "in-app guidance", or broader "third-party JS widget".
- Add a synonym rule for "positioning broken" → "UI positioning issue", "overlay misaligned", "popup off-screen" to match RCA language.

2) Metadata & tagging improvements:
- Ensure RCA BCDA-6846 is tagged with: categories Library & UI, Transaction Popup, Pendo Integration, and keywords like "popup positioning", "Pendo", "third-party script".
- Audit similar RCAs related to UI overlays/popup alignment with third-party tools and ensure consistent tagging with those categories.

3) Ranking and retrieval tuning:
- For BM25, increase field boosts for issue IDs and category names so that any mention of BCDA-6846, Transaction Popup, or Pendo Integration in title/summary is heavily weighted.
- For NEAR_TEXT and HYBRID, fine-tune or reconfigure embeddings to better capture relationships between “positioning broken”, “popup alignment”, “overlay position”, and integration-related failures.
- Consider adding a re-ranking step that boosts documents that jointly mention a popup/modal component and a third-party integration (e.g., Pendo) in close proximity.

4) Filter behavior:
- Investigate why applying type=rca filter removes all potentially relevant NEAR_TEXT results: verify that RCAs, including BCDA-6846, are correctly indexed with type=rca.
- Ensure that all RCA documents have consistent type metadata and that the filter is not mis-specified (e.g., wrong field name or value casing).

5) Query expansion and boosting:
- Implement query expansion so that a query containing an explicit third-party name ("Pendo") also searches for generic phrases like "third-party integration", "third-party UI script".
- Boost results mentioning both the UI component (popup/modal/transaction dialog) and the integration term (Pendo/third-party guide) within the same sentence or paragraph.

6) Evaluation feedback loop:
- Add a test assertion in your search QA suite that this query must retrieve BCDA-6846 in the top N (e.g., top 3) results.
- Use this test to iteratively adjust weights, synonyms, and filters until the expected RCA is consistently returned and ranked highly.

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
| Relevance | 0/5 | No expected categories (I-Server Engine Stability, memory safety), severities (critical/high), or issues (BCEN-4346, BCEN-4303) were matched by any variant. From the data provided, there is zero evidence of topical alignment with the query intent around null pointer dereferences and missing defensive checks. |
| Completeness | 0/5 | Minimum expected matches is 1 (for either category, severity, or specific issues). All variants show Matched Issues/Categories/Severities = None, so the system failed to retrieve even a single expected RCA. Completeness is therefore 0. |
| Precision | 1/5 | We see low result counts (4–6), which suggests the results are not wildly noisy in volume, but we have no indication that any of them are actually about null pointer exceptions or engine object traversal. Since there are no relevant matches reported, effective precision with respect to the expected RCAs is essentially 0; a token score of 1 is given only because the system did not flood the user with a very large set of clearly random results. |
| Filter Impact | 1/5 | Applying the RCA type filter generally reduces or keeps the result counts similar (e.g., hybrid: 6 → 4; near_text: 4 → 0; bm25: 4 → 4), which could be positive for focus, but there is no observable improvement in relevance to the expected RCAs. In one case (near_text) the filter removed all results without surfacing any expected issues. Minimal positive impact is observed, so score is 1. |
| Best Variant | 1/5 | All three engines (near_text, bm25, hybrid) failed to retrieve the expected RCAs. Hybrid without filter returns the largest set (6) which might marginally increase the chance of containing something tangentially related, but there is no evidence of that from the provided matches. BM25 with filter at least stays within RCA documents, but still surfaces no expected entities. Since no variant clearly succeeds, we assign a minimal score and choose the least-bad variant primarily by structural behavior rather than proven relevance. |

**Total Score:** 3/25

**Best Variant:** hybrid with filter

**Recommendations:**

1) Query / synonym tuning:
- Expand the index and query vocabulary to include common variants for these concepts: "null pointer exception", "NPE", "null dereference", "nullptr", "null reference", "missing null check", "defensive check", "guard clause".
- Ensure that domain-specific phrases like "engine object traversal" and "object graph traversal" are present in embeddings and BM25 term statistics (e.g., by adding them into RCA titles, tags, or summaries).

2) Metadata and tagging improvements:
- Tag existing RCAs BCEN-4346 and BCEN-4303 explicitly with categories I-Server Engine Stability, memory safety, and keywords like "null pointer", "null dereference".
- Add a dedicated boolean or categorical field such as root_cause_type = "null_pointer" / "memory_safety" so filterable metadata can be used to boost or constrain queries.

3) Ranking and boosting adjustments:
- Boost matches on critical/high severity and categories related to engine stability and memory safety when the query contains terms like "exception", "null", "crash", "segfault", or "dereference".
- For hybrid search, increase the weight of BM25 for very specific error-type queries (like NPEs), since they often rely on exact string matches of error names and stack-trace terms.

4) Filter behavior:
- Investigate why the near_text+filter combination produces 0 results while BM25+filter returns 4; verify that the type=rca filter is applied consistently across all vector and hybrid pipelines.
- Consider adding a soft filter/boost on type=rca (instead of a hard filter) when the strict filter yields no results, then fall back to broader document types but show a warning to the user.

5) Content normalization and extraction:
- Ensure exception names and stack traces in RCAs are extracted into searchable fields (e.g., error_signatures, stacktrace_summary) so that a query with "NULL pointer exceptions" can match exactly.
- Normalize various forms ("NullPointerException", "null pointer exc.", "NPE") into a standard form stored in a dedicated field to improve both BM25 and vector search.

6) Evaluation and regression tests:
- Add explicit regression tests for this query and related ones (e.g., "BCEN-4346 NPE in engine traversal", "null dereference in engine stability") to ensure BCEN-4346 and BCEN-4303 rank in the top results.
- Monitor per-query metrics (recall@k for known RCA IDs) and adjust ranking and indexing configurations iteratively based on these measurements.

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
| Relevance | 0/5 | None of the variants matched any of the expected issues (BCVE-5836, BCVE-5784, BCIN-6594), categories (Grid (Modern) Visualization & Export, I-Server Engine), or severities (high, critical). With zero alignment to the defined expectations, relevance is effectively null. |
| Completeness | 0/5 | Minimum Matches is 1 (at least one of the expected issues/categories/severities must be hit). All variants report 'Matched Issues: None, Matched Categories: None, Matched Severities: None', so the minimum threshold is not met. |
| Precision | 2/5 | Because no expected matches were found, precision relative to the ground-truth signals cannot be measured. However, the result counts are small (5–6 documents), so the system is not obviously returning large volumes of noise. Given the lack of any relevant hits, precision against the user intent is still poor, but not demonstrably chaotic; a low, non-zero score is appropriate. |
| Filter Impact | 1/5 | Adding the RCA filter either reduced results to zero (near_text) or maintained the same count with no improvement in relevance signals (bm25, hybrid). The filter did not surface any expected RCA documents and in one case removed all results, so the impact is slightly negative or neutral overall. |
| Best Variant | 1/5 | All three search strategies (near_text, bm25, hybrid) failed to retrieve any expected issues/categories/severities. HYBRID WITHOUT filter returns 6 results (the most coverage), but none are known to be relevant; BM25 WITH filter keeps 5 results, also with no matches. Since none demonstrate meaningful success, only a token score is given, and the distinction between them is minimal. |

**Total Score:** 4/25

**Best Variant:** Hybrid without filter (very weakly preferred; none of the variants retrieved the expected RCA signals)

**Recommendations:**

1) Query understanding & synonyms:
- Add domain-specific synonym/expansion mappings for terms like:
  • "Modern Grid" → product/component aliases and internal feature codes.
  • "CGB" → full component name, known module names, and associated tags.
  • "export" → "report export", "grid export", "data export", specific export formats.
- Incorporate phrase-level expansions for "feature interaction defects", e.g., "integration bug", "cross-feature defect", "combined workflow issue".

2) Metadata & field boosting:
- Ensure RCAs for BCVE-5836, BCVE-5784, BCIN-6594 have rich, consistent metadata:
  • Categories: explicitly tagged as "Grid (Modern) Visualization & Export" and "I-Server Engine".
  • Severity: high/critical clearly present in structured fields.
- Boost fields for issue IDs, categories, and severity so that when a query mentions these aspects indirectly (e.g., feature interaction, combined workflows), the associated RCAs rank higher.

3) RCA-specific ranking and filters:
- Make the RCA filter a core part of the search for RCA-focused queries (detectable by patterns like "RCA", "root cause", or known issue ID formats) but ensure it doesn’t zero out results if metadata is missing.
- Consider a soft RCA boost (ranking preference) rather than a hard filter when the filter leads to 0 results.

4) Hybrid retrieval tuning:
- For NEAR_TEXT, fine-tune or re-train embeddings on internal RCA content so that multi-component workflow descriptions (Modern Grid + CGB + export) map closer to known RCA documents.
- For HYBRID, adjust the weighting so that semantic similarity can compensate when exact terms (e.g., specific issue IDs or exact component names) are missing from the query.

5) Diagnostics & coverage checks:
- Audit RCAs for the expected issues (BCVE-5836, BCVE-5784, BCIN-6594):
  • Confirm they are indexed.
  • Verify that fields for categories, severity, and components are populated and searchable.
- Run targeted queries (e.g., using just the issue IDs or exact titles of those RCAs) to validate that they can be retrieved at all; if not, fix indexing or analyzers first.

6) Query rewriting layer:
- Implement a lightweight query-rewrite step that:
  • Splits the query into key facets: feature (Modern Grid), component (CGB), operation (export), and defect type (feature interaction).
  • Generates expanded sub-queries combining these facets with RCA-related terms (e.g., "Modern Grid CGB export defect", "integration issue Modern Grid export").
- Use these rewritten queries as OR/SHOULD clauses to improve recall of RCAs involving complex combined workflows.

---
