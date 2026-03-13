# Token Counting Performance Best Practices

## Problem: Expensive Per-Item Tokenization in Loops

### Symptoms

- Processing takes minutes for moderate-sized content (e.g., 6 minutes for 12k tokens)
- High CPU usage during text chunking/splitting operations
- Slow response times when processing documents with many lines

### Root Cause

Calling expensive tokenizer functions (e.g., `tiktoken.encode()`, LLM token counters) inside loops that iterate over lines or items:

```python
# ❌ BAD: O(n) expensive tokenizer calls
for line in content.split('\n'):
    line_tokens = self.count_tokens(line)  # Expensive! Called N times
    if line_tokens > threshold:
        # ...
```

Each `count_tokens()` call may involve:

- Tokenizer encoding (CPU-intensive)
- Cache key generation (hashing entire text)
- Redis/cache lookup (network round-trip)

---

## Solution: Character-Based Estimation + Selective Exact Counting

### Pattern 1: Fast Token Estimation

Use character count as a proxy for tokens (~3-4 chars per token for English):

```python
# ✅ GOOD: O(1) estimation
@staticmethod
def _estimate_tokens(text: str) -> int:
    """Fast token estimation: ~4 chars per token, use 3 for safety margin."""
    if not text:
        return 0
    return max(1, len(text) // 3 + 1)
```

### Pattern 2: Batch Pre-computation

Pre-compute all estimates in a single pass:

```python
# ✅ GOOD: Single pass, no external calls
lines = content.split('\n')
line_estimates = [len(line) // 3 + 1 for line in lines]

for line, estimated_tokens in zip(lines, line_estimates):
    # Use estimated_tokens for decisions
```

### Pattern 3: Threshold-Based Exact Counting

Only call expensive tokenizer for potentially problematic items:

```python
# ✅ GOOD: Expensive call only when necessary
oversized_threshold = max_tokens * 0.8  # 80% of limit

for line, estimated_tokens in zip(lines, line_estimates):
    if estimated_tokens > oversized_threshold:
        # Might be oversized - verify with exact count
        exact_tokens = self.count_tokens(line)
        if exact_tokens > max_tokens:
            handle_oversized(line)
    else:
        # Safe to use estimate
        process_line(line, estimated_tokens)
```

---

## Performance Impact

| Scenario                 | Before (per-line counting) | After (estimation) |
| ------------------------ | -------------------------- | ------------------ |
| 1000 lines, no oversized | ~1000 tokenizer calls      | ~0 calls           |
| 1000 lines, 5 oversized  | ~1000 tokenizer calls      | ~5 calls           |
| 12,670 tokens document   | **6 minutes**              | **< 1 second**     |

---

## Checklist: Avoiding This Issue

- [ ] **Never call tokenizers inside tight loops** without caching or estimation
- [ ] **Pre-compute token estimates** before loop iteration
- [ ] **Use character-based estimation** for initial filtering (3-4 chars ≈ 1 token)
- [ ] **Only use exact tokenization** for boundary cases (near limits)
- [ ] **Consider in-memory LRU cache** for repeated strings

---

## Reference Implementation

See `qm_app/services/shared/text_chunker.py`:

- `_estimate_tokens()` - Fast character-based estimation
- `_estimate_tokens_batch()` - Batch estimation for lists
- `_split_large_section()` - Example of threshold-based exact counting

---

## Related Issues

- **Date Fixed**: 2026-01-25
- **Files Modified**: `text_chunker.py`
- **Impact**: Reduced Confluence page chunking from 6 minutes to < 1 second
