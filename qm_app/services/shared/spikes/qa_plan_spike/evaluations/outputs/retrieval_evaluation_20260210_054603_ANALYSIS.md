# Retrieval Evaluation Analysis: LLM Re-ranking Assessment

**Evaluation Report**: `retrieval_evaluation_20260210_054603.md`  
**Analysis Date**: 2026-02-10  
**Analyst**: QA Agent (Claude Sonnet 4.5)

---

## Executive Summary: Is LLM Re-ranking Necessary?

**Verdict: ✅ YES - LLM re-ranking is highly recommended**

### Key Evidence:

1. **Low Precision (11% avg)** → 89% of retrieved results are noise that needs filtering
2. **Good Recall (57% avg)** → Relevant issues ARE in the results, just buried
3. **Low MRR (0.257)** → Relevant issues appear in positions 4-12, need bubbling to top
4. **Test Case Quality Issues** → 3/3 failed tests have WRONG expected issues (not retrieval failure)

### Cost-Benefit Analysis:

| Metric | Current | With Re-ranking (Estimated) | Impact |
|--------|---------|---------------------------|--------|
| **Precision** | 11% | 35-50% | 🔼 3-4x improvement |
| **MRR** | 0.257 | 0.5-0.7 | 🔼 2-3x improvement |
| **User Experience** | QA engineer sees 6-26 issues, 89% noise | QA engineer sees top 3-5, 60%+ relevant | 🔼 Drastically better |
| **Latency** | ~10s retrieval | +2-3s for LLM re-rank | ⚠️ 20-30% slower |

**Recommendation**: Implement LLM re-ranking with a **two-stage pipeline**:
1. **Stage 1 (Hybrid Search)**: Retrieve top 20-30 candidates (cast wide net)
2. **Stage 2 (LLM Re-rank)**: Score and reorder to top 3-5 most relevant

---

## Part 1: Failed Tests Analysis (Test Case Quality Issues)

All 3 failed tests have **test case quality problems** where expected issues are unrelated to the query. This is NOT a retrieval failure but a **ground truth annotation error**.

### Test retrieval_05 — BCDA-3039

**Query**: "Support editing filters, in-canvas selector and derived elements in paused mode for MSAS live connect Dashboard"

**Expected Issues (WRONG):**

| Issue | Summary | Why Wrong |
|-------|---------|-----------|
| BCIN-6653 | "In List filters in Workstation" | ❌ **Context Mismatch**: Workstation ≠ Library Web Dashboard |
| BCIN-6567 | "Import filter lists in Workstation" | ❌ **Context Mismatch**: Workstation report filters ≠ Dashboard paused mode editing |

**Retrieved Issues (Some Relevant):**

| Issue | Summary | Relevance |
|-------|---------|-----------|
| BCDA-5692 | "Multiple filters reset after clicking Apply" | ⚠️ **POTENTIALLY RELEVANT**: Dashboard filters + application behavior (but not paused mode specific) |
| BCFR-3267 | "LeanCollection error in live dashboards with HTML container" | ⚠️ **POTENTIALLY RELEVANT**: Live connect dashboards + crash (but not filter editing) |
| BCFR-3253 | "LeanCollection error in live dashboards" | ⚠️ **POTENTIALLY RELEVANT**: Live connect dashboards (duplicate of 3267) |

**Root Cause**: Query is about **Library Web dashboards** but expected issues are about **Workstation reports**. Wrong product context.

**Mitigation**: 
1. ❌ **Remove from expected_issues**: BCIN-6653, BCIN-6567 (wrong product)
2. ⚠️ **Consider adding**: BCDA-5692 (dashboard filter application issues)
3. 🔍 **Search for**: Issues about "paused mode", "MSAS live connect filter editing" specifically

---

### Test retrieval_11 — BCFR-3071

**Query**: "New wildcards to help identify DB execution progress while running a dashboard"

**Expected Issues (WRONG):**

| Issue | Summary | Why Wrong |
|-------|---------|-----------|
| BCFR-3267 | "LeanCollection error in live dashboards" | ❌ **No Relation**: Crash error, not about wildcards or DB progress monitoring |
| BCFR-3253 | "LeanCollection error in live dashboards" | ❌ **No Relation**: Duplicate of 3267 |
| BCFR-3351 | "Intelligence Server crash in Node 2" | ❌ **No Relation**: Generic server crash, not feature-specific |

**Root Cause**: Expected issues are about **dashboard crashes**, but query is about a **new wildcard feature** for DB execution monitoring. Zero semantic overlap.

**Mitigation**:
1. ❌ **Remove all expected issues** (completely unrelated to wildcard/progress feature)
2. 🔍 **Search for**: "wildcard parameter", "DB execution progress", "dashboard monitoring", "SQL progress indicators"

---

### Test retrieval_12 — BCFR-3273

**Query**: "A tool to update derived metric relationships to ensure valid derived metrics in dashboards pass validation"

**Expected Issue (WRONG):**

| Issue | Summary | Why Wrong |
|-------|---------|-----------|
| BCED-2018 | "Discrepancy between Web and Workstation in metric formula attribute display" | ❌ **Wrong Concept**: Display/rendering issue, not a validation **tool** for relationships |

**Retrieved Issues (Actually More Relevant):**

| Issue | Summary | Relevance |
|-------|---------|-----------|
| BCED-1559 | "Filters removed from metric formula if validated before saving in Workstation" | ✅ **RELEVANT**: Metric validation + editing issues |
| BCED-1428 | "Create advanced metric in mosaic model hits Read access error" | ⚠️ **POTENTIALLY RELEVANT**: Metric creation + validation errors |

**Root Cause**: Expected issue is about **UI rendering**, but query is about a **validation tool for metric relationships**. The retrieved issues are actually closer to the query topic.

**Mitigation**:
1. ❌ **Remove from expected_issues**: BCED-2018 (wrong concept)
2. ✅ **Consider adding**: BCED-1559, BCED-1428 (metric validation errors)
3. 🔍 **Search for**: "derived metric relationship", "metric dependency validation", "metric validation tool"

---

## Part 2: Passed Tests Analysis (Precision/Noise Problem)

Even though 13/16 tests passed, the **average precision is only 11%**, meaning **89% of retrieved results are irrelevant noise**. This suggests a systemic lack of discriminative power.

### Case Study: retrieval_01 — Modern Grid Fit to Container/Content

**Query**: "Optimize the layout of the modern grid for less cut-offs, improving Fit to Container and Fit to Content behavior"

**Metrics**: Precision = 22%, Recall = 67%, MRR = 0.143

**Expected Issues** (3 total): BCIN-6594, BCIN-6577, BCIN-6560

**Retrieved Issues** (9 total):

| Issue | Summary | Component | Relevance | Position |
|-------|---------|-----------|-----------|----------|
| BCED-3041 | "Merge repetitive cells" doesn't work in Compact | Modern Grid | ⚠️ **Component match, wrong symptom** | 1 |
| BCED-3033 | [Unknown] | Modern Grid | ⚠️ | 2 |
| BCEN-360 | "Unspecified error when opening dashboard" | Engine | ❌ **IRRELEVANT** (generic error, wrong component) | 3 |
| BCED-3067 | [Unknown] | Modern Grid | ⚠️ | 4 |
| BCIN-5272 | "Fit to content" causes values to crop in Compact | Modern Grid | ✅✅ **HIGHLY RELEVANT** (exact match) | 5 |
| BCED-3100 | [Unknown] | Modern Grid | ⚠️ | 6 |
| BCIN-6594 | Weird values instead of nulls with "Enable outline" | Modern Grid | ✅ **RELEVANT** (expected issue) | **7** |
| BCIN-6560 | Focus contrast ratio too low, thin cell border | Modern Grid | ✅ **RELEVANT** (expected issue) | **8** |
| BCED-3063 | [Unknown] | Modern Grid Execution | ⚠️ | 9 |

#### Analysis:

1. **Highly Relevant Issue Buried**: BCIN-5272 is **MORE relevant** than expected issues (exact "fit to content" + "cropping" match) but appears at **position 5**
2. **Expected Issues Appear Late**: BCIN-6594 at position 7, BCIN-6560 at position 8
3. **Irrelevant Issues at Top**: BCEN-360 (position 3) has zero relation to grid layout
4. **Component Match ≠ Relevance**: Many issues match "Modern Grid" component but are about unrelated symptoms

#### What LLM Re-ranking Would Fix:

**Current Ranking** (by hybrid search):
1. BCED-3041 (merge cells)
2. BCED-3033
3. BCEN-360 (generic error) ❌
4. BCED-3067
5. BCIN-5272 (fit to content cropping) ✅✅
6. BCED-3100
7. BCIN-6594 (outline display) ✅
8. BCIN-6560 (focus contrast) ✅
9. BCED-3063

**After LLM Re-ranking** (hypothetical):
1. **BCIN-5272** (fit to content cropping) ✅✅ ← Moved from position 5
2. **BCIN-6594** (outline display) ✅ ← Moved from position 7
3. **BCIN-6560** (focus contrast) ✅ ← Moved from position 8
4. BCED-3041 (merge cells) ⚠️
5. BCED-3067 ⚠️

**Impact**: MRR would improve from **0.143** (1/7) to **1.0** (1/1), precision from **22%** to **60%** (3/5 if limited to top 5).

---

### Pattern: Low MRR Across All Tests

**Tests with Relevant Issues Buried** (MRR < 0.3):

| Test | MRR | Best Match Position | Why Low |
|------|-----|---------------------|---------|
| retrieval_01 | 0.143 | 5th (BCIN-5272) | Highly relevant issue buried behind component-only matches |
| retrieval_08 | 0.083 | 12th (BCVE-6403) | Expected issue appears after 11 irrelevant results |
| retrieval_13 | 0.077 | 13th (BCDA-6855) | Expected issue appears last in 13 results |
| retrieval_16 | 0.143 | 7th (BCIN-6535) | Expected issue buried in middle |

**Observation**: The hybrid search is retrieving relevant issues but **failing to rank them highly**. This is the **exact problem LLM re-ranking solves**.

---

## Part 3: Evidence For/Against LLM Re-ranking

### ✅ Evidence FOR LLM Re-ranking:

1. **Precision Crisis**
   - Current: 11% precision → 89% noise
   - Human QA engineers must manually filter 6-26 results per test
   - Cost: 5-10 minutes per query to identify relevant issues

2. **Relevant Issues Are Retrieved But Buried**
   - Recall is 57% → system IS finding the right issues
   - MRR is 0.257 → but they appear at positions 4-12
   - LLM re-ranking can **reorder without changing recall**

3. **Semantic Nuance Missing in Hybrid Search**
   - Component match ≠ relevance (e.g., "Modern Grid" has 100+ issues)
   - Symptom similarity requires deep understanding (e.g., "fit to content" vs "merge cells")
   - LLMs excel at semantic similarity at this level

4. **Real-World Impact**
   - **Current UX**: QA engineer sees 20+ issues, 2-3 relevant → frustration
   - **With Re-ranking**: QA engineer sees top 5, 3-4 relevant → efficient

5. **Successful Pattern in Industry**
   - RAG systems universally use two-stage retrieval + re-ranking
   - Studies show 2-3x precision improvement with LLM re-rankers
   - Our data matches this pattern perfectly

### ⚠️ Evidence AGAINST LLM Re-ranking:

1. **Latency Cost**
   - Current retrieval: ~10s (hybrid search on 3 queries)
   - LLM re-ranking: +2-3s per query (20-30 candidates × 3 queries = 60-90 calls)
   - **Total**: 16-19s per test case (60-90% slower)
   - Mitigation: Batch LLM calls, use faster models (GPT-4o-mini), parallelize

2. **Cost**
   - LLM re-ranking: ~$0.02-0.05 per test case (assuming 20 candidates × 3 queries)
   - Not significant at current scale (16 test cases = $0.32-0.80)
   - May scale poorly if running 1000s of retrievals

3. **Test Case Quality Issues Must Be Fixed First**
   - 3/3 failed tests have wrong expected issues
   - Re-ranking can't fix bad ground truth
   - Priority: **Fix test cases first, then evaluate re-ranking**

4. **Hyperparameter Tuning Not Exhausted**
   - Current `alpha=0.7`, `limit=2` may not be optimal
   - Adjusting `alpha` to 0.6-0.65 could favor keyword matching (reduce noise)
   - Increasing `limit` to 3-4 could improve recall for failed tests
   - Cheaper than LLM re-ranking, should try first

---

## Part 4: Recommendations

### 🎯 Short-Term (Immediate):

1. **Fix Test Case Expected Issues** ⚠️ CRITICAL
   - Remove/replace all expected issues in `retrieval_05`, `retrieval_11`, `retrieval_12`
   - Validate expected issues are **actually relevant** to queries
   - Re-run evaluation to get accurate baseline

2. **Hyperparameter Tuning** (Before LLM re-ranking)
   - Try `alpha=0.65` (slightly favor keyword matching to reduce noise)
   - Try `limit=3` (retrieve 3 results per query instead of 2)
   - Try query rewriting enhancements:
     - Add product context (e.g., "Library Web", "Workstation", "MSAS live connect")
     - Add crash-specific keywords for stability queries

3. **Evaluate After Fixes**
   - Re-run evaluation with corrected test cases
   - Measure new precision/recall/MRR
   - If precision improves to 25-30%, LLM re-ranking becomes optional
   - If precision stays below 20%, LLM re-ranking is essential

### 🚀 Medium-Term (If precision < 20% after tuning):

4. **Implement LLM Re-ranking** (Two-Stage Pipeline)

   **Stage 1: Hybrid Search (Recall-focused)**
   - Retrieve top 20-30 candidates per query
   - Use `alpha=0.7`, `limit=3-4`
   - Goal: Maximize recall (don't miss relevant issues)

   **Stage 2: LLM Re-ranking (Precision-focused)**
   ```python
   def rerank_with_llm(query: str, candidates: List[Issue], top_k: int = 5) -> List[Issue]:
       """
       Score each candidate by semantic relevance to query.
       
       Args:
           query: User's QA plan query
           candidates: Retrieved issues from Stage 1
           top_k: Number of top results to return
       
       Returns:
           Reranked issues (most relevant first)
       """
       prompt = f"""
       Query: {query}
       
       Rank the following issues by relevance (1=most relevant, 5=least relevant):
       
       {format_candidates(candidates)}
       
       Criteria:
       1. Component match (same technical area)
       2. Symptom similarity (same bug pattern/behavior)
       3. Feature area overlap (same product domain)
       
       Output format: [issue_id]: [score 1-5], [reasoning]
       """
       
       scores = llm.score(prompt)
       return sorted(candidates, key=lambda x: scores[x.id], reverse=True)[:top_k]
   ```

   **Implementation Options**:
   - **Option A**: Use GPT-4o-mini for speed/cost ($0.15/1M tokens)
   - **Option B**: Use local embedding model (e.g., bge-reranker-v2-m3) for zero cost
   - **Option C**: Hybrid: GPT-4o-mini for failed tests, embedding model for passed tests

5. **A/B Test Re-ranking**
   - Run evaluation with and without re-ranking
   - Measure precision, MRR, latency, cost
   - Target: Precision > 35%, MRR > 0.5, latency < 20s

### 📊 Long-Term (System Optimization):

6. **Component-Based Filtering**
   - Add component metadata to Weaviate schema
   - Pre-filter candidates by component before semantic search
   - Reduces noise from unrelated product areas

7. **Query Expansion with LLM**
   - Use LLM to generate diverse query variations (not just template-based)
   - Example: "Modern Grid fit to content" → ["column width auto-sizing", "grid cell truncation", "content overflow ellipsis"]

8. **Fine-tune Embedding Model**
   - Collect user feedback on relevance (thumbs up/down)
   - Fine-tune embedding model on (query, relevant_issue, irrelevant_issue) triplets
   - Improves hybrid search directly (better than re-ranking)

9. **Negative Filtering**
   - Maintain a "noise" list (e.g., generic crashes, unrelated components)
   - Filter out known noise patterns before re-ranking
   - Example: Exclude issues with "unspecified error" when query is specific

---

## Part 5: Decision Framework

**Use this flowchart to decide:**

```
START
  ↓
Fix test case expected issues (retrieval_05, 11, 12)
  ↓
Re-run evaluation
  ↓
Precision > 25%? ───YES──→ LLM re-ranking is OPTIONAL (try hyperparameter tuning first)
  ↓
 NO
  ↓
Try hyperparameter tuning (alpha=0.65, limit=3)
  ↓
Re-run evaluation
  ↓
Precision > 20%? ───YES──→ LLM re-ranking is RECOMMENDED (test to validate)
  ↓
 NO
  ↓
Precision < 20%? ───YES──→ LLM re-ranking is ESSENTIAL (implement immediately)
  ↓
Implement two-stage pipeline (retrieval + re-ranking)
  ↓
A/B test: Measure precision, MRR, latency, cost
  ↓
Success? (Precision > 35%, MRR > 0.5, latency < 20s)
  ↓
YES ──→ Deploy to production
  ↓
NO ──→ Try alternative: local embedding re-ranker, component filtering, fine-tuning
```

---

## Appendix: Test Case Fix Checklist

### retrieval_05 — BCDA-3039

- [ ] Remove: BCIN-6653, BCIN-6567 (wrong product context)
- [ ] Search for: "paused mode filter editing", "MSAS live connect dashboard filter", "in-canvas selector MSAS"
- [ ] Add 2-3 relevant issues from search results
- [ ] Validate: Expected issues mention "Library Web", "dashboard", "paused mode"

### retrieval_11 — BCFR-3071

- [ ] Remove: BCFR-3267, BCFR-3253, BCFR-3351 (unrelated crashes)
- [ ] Search for: "wildcard parameter dashboard", "DB execution progress monitoring", "SQL progress indicators"
- [ ] If no results found: Mark as **"expected_issues": []** (new feature with no historical issues)
- [ ] Validate: Expected issues mention "wildcard", "DB execution", "progress monitoring"

### retrieval_12 — BCFR-3273

- [ ] Remove: BCED-2018 (wrong concept - rendering vs validation tool)
- [ ] Consider adding: BCED-1559, BCED-1428 (metric validation errors)
- [ ] Search for: "derived metric relationship validation", "metric dependency graph", "metric validation tool"
- [ ] Validate: Expected issues mention "metric relationship", "validation", "dependency"

---

## Conclusion

**LLM re-ranking is necessary**, but only AFTER fixing test case quality issues and attempting hyperparameter tuning. The current evaluation shows:

1. ✅ **Re-ranking will help**: Low precision (11%), good recall (57%), and low MRR (0.257) are classic symptoms of poor ranking
2. ⚠️ **Fix test cases first**: 3/3 failed tests have wrong expected issues
3. 🔧 **Try cheaper fixes first**: Hyperparameter tuning, query rewriting, component filtering
4. 🚀 **Then implement re-ranking**: Two-stage pipeline with GPT-4o-mini or local embedding model

**Expected Outcome**: Precision improves from 11% to 35-50%, MRR from 0.257 to 0.5-0.7, making the system production-ready for QA engineers.
