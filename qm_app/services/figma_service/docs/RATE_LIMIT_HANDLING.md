# Figma Rate Limit Handling

## Overview

The Figma service implements intelligent rate limit handling with **tiered classification** that distinguishes between:

1. **Temporary Rate Limits**: Short `Retry-After` values (≤ quota threshold) - worth retrying
2. **Quota Exhaustion**: Large `Retry-After` values (> quota threshold) - fail fast, don't retry

## Problem

Figma API returns 429 errors with `Retry-After` headers. The original implementation ignored this header and used fixed exponential backoff (max 60s), which failed to:

1. Respect the server's `Retry-After` guidance for temporary rate limits
2. Fail fast when `Retry-After` indicates quota exhaustion (e.g., `retry_after=398627s` ~4.6 days)

## Solution

### 1. Tiered Classification

Rate limits are classified based on the `Retry-After` value:

```python
# In exceptions.py
class FigmaRateLimitError(FigmaServiceError):
    """Temporary rate limit (worth retrying)."""

    @property
    def is_quota_exhausted(self) -> bool:
        return self.retry_after > self.quota_threshold

class FigmaQuotaExhaustedError(FigmaServiceError):
    """Quota exhausted (fail fast, don't retry)."""
```

### 2. Retry-After Aware Wait Strategy

The `WaitRetryAfter` strategy in `qm_app/utils/retry.py` respects the server's `Retry-After` header:

```python
from qm_app.utils.retry import WaitRetryAfter, create_retry_decorator_with_retry_after

# Uses Retry-After from exception when available, falls back to exponential backoff
retry_decorator = create_retry_decorator_with_retry_after(
    max_attempts=5,
    max_retry_after=300.0,  # Cap at 5 minutes
    fallback_initial=0.5,
    fallback_max=60.0,
)
```

### 3. Flow Diagram

```
HTTP 429 Response
       │
       ▼
┌──────────────────────┐
│ Parse Retry-After    │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────────────────┐
│ retry_after > quota_threshold?   │
└──────────┬───────────────────────┘
           │
     ┌─────┴─────┐
     │           │
     ▼           ▼
   YES          NO
     │           │
     ▼           ▼
┌─────────────┐  ┌─────────────────────────┐
│ Raise       │  │ Raise FigmaRateLimitError│
│ FigmaQuota- │  │ (temporary)             │
│ Exhausted-  │  └───────────┬─────────────┘
│ Error       │              │
│ (no retry)  │              ▼
└─────────────┘  ┌─────────────────────────┐
                 │ Tenacity retry with     │
                 │ WaitRetryAfter strategy │
                 │ (respects Retry-After)  │
                 └───────────┬─────────────┘
                             │
                             ▼
                 ┌─────────────────────────┐
                 │ Wait min(retry_after,   │
                 │ max_retry_after) + jitter│
                 └───────────┬─────────────┘
                             │
                             ▼
                      Retry request
```

## Configuration

```yaml
# config/figma_config.yaml
figma:
  rate_limit:
    requests_per_minute: 60
    burst_size: 10
    # Threshold: retry_after > this = quota exhaustion (don't retry)
    quota_threshold: 300 # 5 minutes
    # Cap: max Retry-After value to respect when retrying
    max_retry_after: 300 # 5 minutes

  retry:
    max_attempts: 5
    min_wait: 0.5
    max_wait: 60.0
    jitter: 2.0
```

## Exception Types

| Exception                  | Condition                       | Retry Behavior                       |
| -------------------------- | ------------------------------- | ------------------------------------ |
| `FigmaRateLimitError`      | `retry_after ≤ quota_threshold` | Retry with Retry-After aware backoff |
| `FigmaQuotaExhaustedError` | `retry_after > quota_threshold` | No retry, fail fast                  |

## Example Scenarios

### Scenario 1: Temporary Rate Limit (retry_after = 30s)

```
429 Response: Retry-After: 30
  → FigmaRateLimitError raised (temporary)
  → WaitRetryAfter waits 30s + jitter
  → Retry request
  → Success (or retry again up to max_attempts)
```

### Scenario 2: Quota Exhaustion (retry_after = 398627s)

```
429 Response: Retry-After: 398627
  → retry_after (398627) > quota_threshold (300)
  → FigmaQuotaExhaustedError raised
  → No retry, fail fast
  → Error propagated to caller with clear message:
    "Figma API quota exhausted. Retry after 398627s (~110.7h)"
```

## Best Practices

1. **Monitor quota usage**: Log `FigmaQuotaExhaustedError` occurrences to detect when quotas are being hit
2. **Implement rate limiting proactively**: Use the token bucket rate limiter to avoid hitting limits
3. **Handle quota exhaustion in UI**: Show users a clear message when quota is exhausted
4. **Consider caching**: Cache Figma responses to reduce API calls

## Additional Solutions for Bulk Image Export

When exporting a large number of nodes (e.g., hundreds of frames), even smart retries are not enough because the sheer volume of requests will trigger rate limits or timeouts. The following strategies provide a robust architecture for bulk operations.

### 1. Client-Side Throttling (Token Bucket Strategy)

Before even sending the request, the client should throttle itself to stay below the known `requests_per_minute` limit.

- **Mechanism:** Implement a `TokenBucketRateLimiter` that consumes tokens for each request.
- **Application:** In `_export_images`, instead of just creating batches, we must `await` a delay between batches.
- **Formula:** `delay = 60s / requests_per_minute * safety_factor`.
  - Example: If limit is 60 RPM, delay 1s between batches (safety factor 1x), or 2s (safety factor 2x).

### 2. Adaptive Batching

Static batch sizes (e.g., 15) are rigid. If we hit a 429, we should assume the server is under load or our requests are too heavy (complex render).

- **Start:** Batch size = 15.
- **On Success:** Slightly increase or keep steady.
- **On 429:**
  - **Halve the batch size**.
  - **Increase the delay** between batches.
- **Benefit:** This "TCP Congestion Control" style approach finds the optimal throughput dynamically.

### 3. Asynchronous Queue Architecture (Recommended for Production)

Decouple the "user request" from the "Figma processing".

- **Current Sync Flow:** User Request -> Server -> Fetch All Images (User waits) -> 429 Error (User waits forever or fails).
- **Async Flow:**
  1.  User Request -> Server -> "Job Accepted (Job ID: 123)" -> Return immediately.
  2.  **Background Worker:**
      - Picks up Job 123.
      - Fetches node metadata.
      - Puts image export tasks into a `PriorityQueue` with strict rate limiting (e.g., 1 request / 2 seconds).
      - Updates Job status as images come in.
  3.  User polls Job status or gets a webhook.

This completely removes the timeout risk for the HTTP request and allows the worker to sleep for minutes/hours if needed without blocking resources.

### 4. Aggressive Caching (Cache-First)

Never ask Figma for the same image version twice.

- **Key:** `figma_file_key + node_id + last_modified_date + scale + format`.
- **Check:** Before adding a node to the export list, check if we already have the image in MinIO/S3.
- **Hit:** Use the stored URL/Base64.
- **Miss:** Add to fetch list.
- **Impact:** Drastically reduces API calls for stable designs where only a few frames change interactively.

### 5. "Lazy" On-Demand Fetching

Instead of downloading _all_ images upfront:

1.  Fetch the file structure (metadata is cheap).
2.  Present the structure to the LLM/User.
3.  **Only export images when the LLM specifically "looks" at that node.**
    - e.g., `view_node_image(node_id)` tool.
4.  **Benefit:** If a file has 100 frames but the user asks about the "Login Page", we save 99 heavy API calls.

### 6. Human-in-the-Loop Handling for Massive delays

If `Retry-After` > 5 minutes (user interaction threshold):

1.  **Do not retry automatically.**
2.  **Return a specific "QuotaExceeded" state** to the LLM/User agent.
3.  **Action:** The Agent can then decide to:
    - Ask the user: "Figma is rate limiting us for 4 hours. Do you want to process partial results (text/metadata only)?"
    - Wait: "I will sleep for X and try again." (Only in async mode).
