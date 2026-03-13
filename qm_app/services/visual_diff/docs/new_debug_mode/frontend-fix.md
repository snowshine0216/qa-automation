# Debug Mode - Frontend Fixes

## Table of Contents

1. [Overview](#overview)
2. [Fix 1: Prefill Image URLs on View Button Click](#fix-1-prefill-image-urls-on-view-button-click)
3. [Fix 2: Display Cost Metrics in Report Details](#fix-2-display-cost-metrics-in-report-details)
4. [Implementation Checklist](#implementation-checklist)

---

## Overview

This document details two frontend fixes for the Debug Mode feature:

1. **Prefill Image URLs**: When user clicks "View" button for a debug report, automatically populate the Image URLs input fields with the original analysis URLs
2. **Cost Metrics Display**: Show cost metrics information in the report details modal

### Visual Reference

**Report List with View Button:**

```
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 📊 Analysis Reports                                                                                               │
├─────────────────┬──────────────────────────────┬─────────────────────┬──────────────┬────────┬────────┬──────────┤
│ Date            │ Jenkins URL                  │ Model               │ Analysis Mode│ Cost   │ Time   │ Actions  │
├─────────────────┼──────────────────────────────┼─────────────────────┼──────────────┼────────┼────────┼──────────┤
│ Dec 17, 2025    │ debug://57071a3f-ec5b...     │ openai/gpt-5.1...   │ 🔧 debug     │ $0.0038│ 15.1s  │ 👁 View  │
│                 │                              │                     │              │        │        │ ↻ Re-run │
└─────────────────┴──────────────────────────────┴─────────────────────┴──────────────┴────────┴────────┴──────────┘
                                                                                              ↑
                                            Clicking "View" should prefill Image URLs ────────┘
```

---

## Fix 1: Prefill Image URLs on View Button Click

### Current Behavior

When user clicks "View" button for a debug report, the report details modal opens but the Image URLs section remains empty.

### Expected Behavior

When user clicks "View" button for a debug report:

1. Fetch report details including original image URLs
2. Populate the Image URLs input fields with:
   - `baseline_image_url` → Baseline Image URL field
   - `actual_image_url` → Actual Image URL field
   - `mismatch_image_url` → Mismatch Image URL field

### API Response Reference

From `GET /visual-diff/api/reports/<id>/` response (per [api.md](./api.md)):

```json
{
  "id": 103,
  "jenkins_url": "debug://2d6257db-89d9-4d41-9937-b3f8278c1cf3",
  "vision_model": "openai/gpt-5.1-codex-mini",
  "total_tests": 1,
  "failed_tests": 1,
  "passed_tests": 0,
  "needs_review_tests": 1,
  "total_differences": 3,
  "total_groups": 1,
  "category_counts": {
    "INTERACTIVE_CONTROL_STATE": 3
  },
  "severity_distribution": {
    "LOW": 1
  },
  "group_stats": [
    {
      "group_url": "debug://2d6257db-89d9-4d41-9937-b3f8278c1cf3",
      "group_name": "Debug Analysis",
      "total_tests": 1,
      "tests_passed": 0,
      "overall_severity": "LOW",
      "tests_with_issues": 1,
      "total_differences": 3
    }
  ],
  "analyzed_at": "2025-12-17T13:13:59.889291Z",
  "analysis_mode": "debug",
  "analysis_mode_display": "debug",
  "feature_context": null,
  "cost_metrics": {
    "model_used": "openai/gpt-5.1-codex-mini",
    "test_count": 1,
    "total_tokens": 4827,
    "prompt_tokens": 3083,
    "response_time_ms": 13152,
    "completion_tokens": 1744,
    "estimated_cost_usd": 0.00425875
  },
  "test_analyses": [
    {
      "id": 97,
      "test_id": "debug-2d6257db-89d9-4d41-9937-b3f8278c1cf3",
      "scenario": "Debug Analysis2",
      "test_url": "debug://2d6257db-89d9-4d41-9937-b3f8278c1cf3",
      "report_type": "unknown",
      "group_name": "Debug Analysis",
      "match_result": "Unknown",
      "compare_result": "Unknown",
      "total_differences": 3,
      "severity": "LOW",
      "test_likely_passed": true,
      "needs_human_review": true,
      "vision_analysis_time": 13155,
      "differences": [
        {
          "summary": "Additional selection highlight appears on the high-profit bubble that was previously unselected",
          "category": "INTERACTIVE_CONTROL_STATE",
          "confidence": 0.68,
          "current_value": "Bubble now displays a thick black selection outline",
          "baseline_value": "Bubble rendered without a selection outline",
          "location_bounds": "x:450,y:210,w:60,h:60",
          "screenshot_name": "Debug Analysis2",
          "location_description": "Upper-middle cluster bubble near Freight ~$7.5K / Profit ~$130K"
        },
        {
          "summary": "A highlight outline is now applied to the mid-range freight bubble that was unaccented before",
          "category": "INTERACTIVE_CONTROL_STATE",
          "confidence": 0.62,
          "current_value": "Bubble now shows a rounded black outline highlighting it",
          "baseline_value": "Bubble rendered normally without focus ring",
          "location_bounds": "x:640,y:480,w:70,h:70",
          "screenshot_name": "Debug Analysis2",
          "location_description": "Lower-middle bubble near Freight ~$10.3K / Profit ~$22K"
        },
        {
          "summary": "Additional selection outline appears on the highest-freight bubble that previously lacked the focus state",
          "category": "INTERACTIVE_CONTROL_STATE",
          "confidence": 0.59,
          "current_value": "Bubble now features a thick black outline indicating active/highlighted state",
          "baseline_value": "Bubble displayed without selection emphasis",
          "location_bounds": "x:760,y:490,w:80,h:80",
          "screenshot_name": "Debug Analysis2",
          "location_description": "Lower-right bubble near Freight ~$16K / Profit ~$11K"
        }
      ],
      "image_results": [
        {
          "severity": "LOW",
          "image_data": {
            "original_urls": {
              "current": "http://tec-l-1081462.labs.microstrategy.com:8080/job/testGM.T013_GM_ContextMenu_Element_Bubble/361/HTML_20Report/output/T03_ElementContextMenue/030_Calculation%20Absolute.png",
              "baseline": "http://tec-l-1081462.labs.microstrategy.com:8080/job/testGM.T013_GM_ContextMenu_Element_Bubble/361/HTML_20Report/baselines/T03_ElementContextMenue/030_Calculation%20Absolute.png",
              "mismatch": null
            },
            "current_minio_key": "debug/7b24c4d6-676/actual.png",
            "baseline_minio_key": "debug/7b24c4d6-676/baseline.png",
            "mismatch_minio_key": null
          },
          "differences": [
            {
              "summary": "Additional selection highlight appears on the high-profit bubble that was previously unselected",
              "category": "INTERACTIVE_CONTROL_STATE",
              "confidence": 0.68,
              "current_value": "Bubble now displays a thick black selection outline",
              "baseline_value": "Bubble rendered without a selection outline",
              "location_bounds": "x:450,y:210,w:60,h:60",
              "screenshot_name": "Debug Analysis2",
              "location_description": "Upper-middle cluster bubble near Freight ~$7.5K / Profit ~$130K"
            },
            {
              "summary": "A highlight outline is now applied to the mid-range freight bubble that was unaccented before",
              "category": "INTERACTIVE_CONTROL_STATE",
              "confidence": 0.62,
              "current_value": "Bubble now shows a rounded black outline highlighting it",
              "baseline_value": "Bubble rendered normally without focus ring",
              "location_bounds": "x:640,y:480,w:70,h:70",
              "screenshot_name": "Debug Analysis2",
              "location_description": "Lower-middle bubble near Freight ~$10.3K / Profit ~$22K"
            },
            {
              "summary": "Additional selection outline appears on the highest-freight bubble that previously lacked the focus state",
              "category": "INTERACTIVE_CONTROL_STATE",
              "confidence": 0.59,
              "current_value": "Bubble now features a thick black outline indicating active/highlighted state",
              "baseline_value": "Bubble displayed without selection emphasis",
              "location_bounds": "x:760,y:490,w:80,h:80",
              "screenshot_name": "Debug Analysis2",
              "location_description": "Lower-right bubble near Freight ~$16K / Profit ~$11K"
            }
          ],
          "error_message": null,
          "screenshot_name": "Debug Analysis2",
          "total_differences": 3,
          "needs_human_review": true,
          "test_likely_passed": true,
          "vision_analysis_time": 13152
        }
      ],
      "analyzed_at": "2025-12-17T13:13:59.916763Z",
      "cost_metrics": {
        "model_used": "openai/gpt-5.1-codex-mini",
        "image_count": 1,
        "total_tokens": 4827,
        "prompt_tokens": 3083,
        "response_time_ms": 13152,
        "completion_tokens": 1744,
        "estimated_cost_usd": 0.00425875
      },
      "images": [
        {
          "screenshot_name": "Debug Analysis2",
          "baseline_minio_key": "debug/7b24c4d6-676/baseline.png",
          "current_minio_key": "debug/7b24c4d6-676/actual.png",
          "mismatch_minio_key": null
        }
      ]
    }
  ]
}
```

### UI Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           User Clicks "View" Button                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│            Fetch Report Details: GET /visual-diff/api/reports/<id>/          │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    Check if analysis_mode === 'debug'                        │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                          ┌───────────┴───────────┐
                          │ Yes                   │ No
                          ▼                       ▼
┌─────────────────────────────────────┐   ┌──────────────────────────────────┐
│  Extract image URLs from response:   │   │  Skip URL prefill                │
│  Path: test_analyses[0]              │   │  (Jenkins URL already displayed) │
│        .image_results[0]             │   └──────────────────────────────────┘
│        .image_data.original_urls     │
│  - .baseline                         │
│  - .current                          │
│  - .mismatch                         │
└─────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    Prefill Image URL Input Fields                            │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │ 🔗 Image URLs                                                          │ │
│  │ Enter image URLs for analysis                                          │ │
│  │                                                                        │ │
│  │ Baseline Image URL                                                     │ │
│  │ ┌────────────────────────────────────────────────────────────────────┐│ │
│  │ │ 🖼 https://jenkins.example.com/baseline.png      [prefilled ✓]     ││ │
│  │ └────────────────────────────────────────────────────────────────────┘│ │
│  │                                                                        │ │
│  │ Actual Image URL                                                       │ │
│  │ ┌────────────────────────────────────────────────────────────────────┐│ │
│  │ │ 🖼 https://jenkins.example.com/actual.png        [prefilled ✓]     ││ │
│  │ └────────────────────────────────────────────────────────────────────┘│ │
│  │                                                                        │ │
│  │ Mismatch Image URL                                                     │ │
│  │ ┌────────────────────────────────────────────────────────────────────┐│ │
│  │ │ ≠ https://jenkins.example.com/diff.png          [prefilled ✓]      ││ │
│  │ └────────────────────────────────────────────────────────────────────┘│ │
│  └────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

### JavaScript Implementation

#### File: `static/visual_diff/js/analysis-mode.js`

Update `handleViewDebugReport()` function:

```javascript
/**
 * Handle clicking "View" button for a debug report.
 * Fetches report details and prefills image URL inputs.
 *
 * @param {number} reportId - The report ID to view
 */
async function handleViewDebugReport(reportId) {
  try {
    // Fetch report details
    const response = await fetch(
      `${CONFIG.endpoints.reportDetail}${reportId}/`
    );
    if (!response.ok) {
      throw new Error("Failed to fetch report details");
    }

    const reportData = await response.json();

    // Check if this is a debug mode report
    if (reportData.analysis_mode === "debug") {
      // Switch to debug mode in the analysis mode selector
      setAnalysisMode("debug");

      // Extract image URLs from test_analyses (first test case)
      // Path: test_analyses[0].image_results[0].image_data.original_urls
      const testAnalysis = reportData.test_analyses?.[0];
      const imageResult = testAnalysis?.image_results?.[0];
      if (imageResult?.image_data?.original_urls) {
        prefillDebugImageUrls(imageResult.image_data.original_urls);
      }
    }

    // Show report details modal (existing logic)
    showReportDetailsModal(reportData);
  } catch (error) {
    console.error("Error loading debug report:", error);
    showNotification("Failed to load report details", "error");
  }
}

/**
 * Prefill debug mode image URL input fields.
 *
 * @param {Object} originalUrls - Original URLs object from API response (image_data.original_urls)
 * @param {string} originalUrls.baseline - Baseline image URL
 * @param {string} originalUrls.current - Current/actual image URL
 * @param {string} originalUrls.mismatch - Mismatch image URL (may be null)
 */
function prefillDebugImageUrls(originalUrls) {
  const fields = {
    "debug-baseline-url": originalUrls.baseline,
    "debug-actual-url": originalUrls.current,
    "debug-mismatch-url": originalUrls.mismatch,
  };

  for (const [fieldId, url] of Object.entries(fields)) {
    const input = document.getElementById(fieldId);
    if (input && url) {
      input.value = url;
      // Trigger validation after prefilling
      input.dispatchEvent(new Event("input", { bubbles: true }));
      // Update status indicator to show "prefilled"
      updateUrlStatus(fieldId, "valid", "Prefilled from report");
    }
  }

  // Scroll to image URL section if not visible
  const imageUrlSection = document.getElementById("debug-image-urls-section");
  if (imageUrlSection) {
    imageUrlSection.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}
```

---

## Fix 2: Display Cost Metrics in Report Details

### Current Behavior

Report details modal shows test differences and images but does not display cost metrics information.

### Expected Behavior

Report details modal should include a "Cost Metrics" section displaying:

- **Total Tokens**: Combined prompt + completion tokens
- **Prompt Tokens**: Input tokens used
- **Completion Tokens**: Output tokens generated
- **Response Time**: API response time in seconds
- **Estimated Cost**: Cost in USD

### API Response Reference

From `GET /visual-diff/api/reports/<id>/` response (per [api.md](./api.md)):

```json
{
  "id": 123,
  "analysis_mode": "debug",
  "cost_metrics": {
    "test_count": 1,
    "prompt_tokens": 2870,
    "completion_tokens": 2922,
    "total_tokens": 5792,
    "response_time_ms": 3086,
    "model_used": "openai/gpt-5.1-codex-mini",
    "estimated_cost_usd": 0.0065615
  },
  "test_analyses": [
    {
      "id": 456,
      "cost_metrics": {
        "prompt_tokens": 2870,
        "completion_tokens": 2922,
        "total_tokens": 5792,
        "response_time_ms": 3086,
        "model_used": "openai/gpt-5.1-codex-mini",
        "estimated_cost_usd": 0.0065615,
        "image_count": 2
      }
    }
  ]
}
```

### UI Design

#### Report Details Modal with Cost Metrics

```
┌───────────────────────────────────────────────────────────────────────────────┐
│ ✏️ Test: Snowtest                                                       [X]  │
├───────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│ Job/Group:                Status:                    Categories:             │
│ ┌─────────────────────┐  ┌───────────────┐          ┌────────────────────┐   │
│ │ Debug Analysis      │  │ Likely Passed │          │ INTERACTIVE_STATE  │   │
│ └─────────────────────┘  │ Needs Review  │          └────────────────────┘   │
│                          └───────────────┘                                    │
│                                                                               │
│ ┌─────────────────────────────────────────────────────────────────────────┐  │
│ │ 💰 Cost Metrics                                                          │  │
│ ├─────────────────────────────────────────────────────────────────────────┤  │
│ │                                                                          │  │
│ │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │  │
│ │  │ Total Tokens │  │ Prompt       │  │ Completion   │  │ Response     │ │  │
│ │  │    5,792     │  │   2,870      │  │    2,922     │  │   3.09s      │ │  │
│ │  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘ │  │
│ │                                                                          │  │
│ │  ┌────────────────────────────────────────────────────────────────────┐ │  │
│ │  │ Estimated Cost: $0.0066                                             │ │  │
│ │  │ Model: openai/gpt-5.1-codex-mini                                    │ │  │
│ │  └────────────────────────────────────────────────────────────────────┘ │  │
│ │                                                                          │  │
│ │  Token Usage                                                             │  │
│ │  ████████████████████░░░░░░░░░░ Prompt: 49.5%                           │  │
│ │  ░░░░░░░░░░░░░░░░░░░███████████ Completion: 50.5%                       │  │
│ │                                                                          │  │
│ └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                               │
│ ⚠️ Differences Detected:                                                      │
│ ┌─────┬────────────────────┬──────────────┬────────────┬──────────────────┐  │
│ │ #   │ Category           │ Summary      │ Confidence │ Current Value    │  │
│ ├─────┼────────────────────┼──────────────┼────────────┼──────────────────┤  │
│ │ 1   │ INTERACTIVE_STATE  │ Interactive  │ 65%        │ Three bubbles... │  │
│ │     │                    │ highlight... │            │                  │  │
│ └─────┴────────────────────┴──────────────┴────────────┴──────────────────┘  │
│                                                                               │
│ 🖼 Test Images (1 screenshots):                                              │
│ ┌────────────────┐  ┌────────────────┐  ┌────────────────┐                   │
│ │  Diff Image    │  │  Actual Image  │  │ Baseline Image │                   │
│ │    No image    │  │    [image]     │  │    [image]     │                   │
│ └────────────────┘  └────────────────┘  └────────────────┘                   │
│                                                                               │
│                              ┌───────────────────┐  ┌─────────┐              │
│                              │ 🔗 Open in Jenkins│  │  Close  │              │
│                              └───────────────────┘  └─────────┘              │
└───────────────────────────────────────────────────────────────────────────────┘
```

### HTML Template Update

#### File: `templates/visual_diff/partials/_report_detail_modal.html`

Add cost metrics section after the status/categories row:

```html
<!-- Cost Metrics Section -->
<div
  id="report-cost-metrics"
  class="cost-metrics-section"
  style="display: none;"
>
  <h5 class="section-title"><i class="fas fa-dollar-sign"></i> Cost Metrics</h5>

  <div class="cost-metrics-grid">
    <!-- Token Stats Row -->
    <div class="metrics-row">
      <div class="metric-card">
        <span class="metric-label">Total Tokens</span>
        <span class="metric-value" id="cost-total-tokens">-</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Prompt</span>
        <span class="metric-value" id="cost-prompt-tokens">-</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Completion</span>
        <span class="metric-value" id="cost-completion-tokens">-</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Response Time</span>
        <span class="metric-value" id="cost-response-time">-</span>
      </div>
    </div>

    <!-- Cost Summary -->
    <div class="cost-summary">
      <div class="cost-amount">
        <span class="cost-label">Estimated Cost:</span>
        <span class="cost-value" id="cost-estimated-usd">$0.00</span>
      </div>
      <div class="cost-model">
        <span class="model-label">Model:</span>
        <span class="model-value" id="cost-model-used">-</span>
      </div>
    </div>

    <!-- Token Usage Bar -->
    <div class="token-usage-bar">
      <div class="usage-label">Token Usage</div>
      <div class="usage-bar-container">
        <div
          class="usage-bar prompt-bar"
          id="prompt-usage-bar"
          style="width: 0%"
        ></div>
        <div
          class="usage-bar completion-bar"
          id="completion-usage-bar"
          style="width: 0%"
        ></div>
      </div>
      <div class="usage-legend">
        <span class="legend-item prompt">
          <span class="legend-color"></span> Prompt:
          <span id="prompt-percent">0%</span>
        </span>
        <span class="legend-item completion">
          <span class="legend-color"></span> Completion:
          <span id="completion-percent">0%</span>
        </span>
      </div>
    </div>
  </div>
</div>
```

### JavaScript Implementation

#### File: `static/visual_diff/js/report-details.js`

Add function to populate cost metrics:

```javascript
/**
 * Populate cost metrics section in report details modal.
 *
 * @param {Object} costMetrics - Cost metrics from API response
 * @param {number} costMetrics.prompt_tokens - Prompt tokens used
 * @param {number} costMetrics.completion_tokens - Completion tokens used
 * @param {number} costMetrics.total_tokens - Total tokens used
 * @param {number} costMetrics.response_time_ms - Response time in milliseconds
 * @param {string} costMetrics.model_used - Model identifier
 * @param {number} costMetrics.estimated_cost_usd - Estimated cost in USD
 */
function populateCostMetrics(costMetrics) {
  const section = document.getElementById("report-cost-metrics");

  if (!costMetrics || !section) {
    // Hide section if no cost data
    if (section) section.style.display = "none";
    return;
  }

  // Show section
  section.style.display = "block";

  // Populate token values with formatting
  setElementText("cost-total-tokens", formatNumber(costMetrics.total_tokens));
  setElementText("cost-prompt-tokens", formatNumber(costMetrics.prompt_tokens));
  setElementText(
    "cost-completion-tokens",
    formatNumber(costMetrics.completion_tokens)
  );

  // Format and display response time
  const responseTimeSec = costMetrics.response_time_ms
    ? (costMetrics.response_time_ms / 1000).toFixed(2) + "s"
    : "-";
  setElementText("cost-response-time", responseTimeSec);

  // Format and display cost
  const costDisplay =
    costMetrics.estimated_cost_usd != null
      ? "$" + costMetrics.estimated_cost_usd.toFixed(4)
      : "-";
  setElementText("cost-estimated-usd", costDisplay);

  // Display model
  setElementText(
    "cost-model-used",
    formatModelName(costMetrics.model_used) || "-"
  );

  // Calculate and display token usage percentages
  if (costMetrics.total_tokens > 0) {
    const promptPercent = (
      (costMetrics.prompt_tokens / costMetrics.total_tokens) *
      100
    ).toFixed(1);
    const completionPercent = (
      (costMetrics.completion_tokens / costMetrics.total_tokens) *
      100
    ).toFixed(1);

    // Update progress bars
    const promptBar = document.getElementById("prompt-usage-bar");
    const completionBar = document.getElementById("completion-usage-bar");

    if (promptBar) promptBar.style.width = promptPercent + "%";
    if (completionBar) completionBar.style.width = completionPercent + "%";

    // Update percentage labels
    setElementText("prompt-percent", promptPercent + "%");
    setElementText("completion-percent", completionPercent + "%");
  }
}

/**
 * Helper: Set text content of element by ID
 */
function setElementText(elementId, text) {
  const el = document.getElementById(elementId);
  if (el) el.textContent = text;
}

/**
 * Helper: Format number with comma separators
 */
function formatNumber(num) {
  if (num == null) return "-";
  return num.toLocaleString();
}

/**
 * Helper: Format model name for display (shorten if needed)
 */
function formatModelName(modelId) {
  if (!modelId) return null;
  // Show just the last part after slash if present
  const parts = modelId.split("/");
  return parts.length > 1 ? parts[parts.length - 1] : modelId;
}
```

#### Update `showReportDetailsModal()` to call `populateCostMetrics()`

```javascript
/**
 * Show report details modal with all data including cost metrics.
 *
 * @param {Object} reportData - Full report data from API
 */
function showReportDetailsModal(reportData) {
  // ... existing modal population logic ...

  // Populate cost metrics (NEW)
  if (reportData.cost_metrics) {
    populateCostMetrics(reportData.cost_metrics);
  }

  // ... rest of existing logic ...
}
```

### CSS Styles

#### File: `static/visual_diff/css/debug-mode.css`

Add styles for cost metrics display:

```css
/* ============================================
   Cost Metrics Section Styles
   ============================================ */

.cost-metrics-section {
  background: #f8f9fa;
  border: 1px solid #e9ecef;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 20px;
}

.cost-metrics-section .section-title {
  font-size: 14px;
  font-weight: 600;
  color: #495057;
  margin-bottom: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.cost-metrics-section .section-title i {
  color: #28a745;
}

/* Metrics Grid */
.cost-metrics-grid {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.metrics-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}

@media (max-width: 768px) {
  .metrics-row {
    grid-template-columns: repeat(2, 1fr);
  }
}

.metric-card {
  background: white;
  border: 1px solid #dee2e6;
  border-radius: 6px;
  padding: 12px;
  text-align: center;
}

.metric-label {
  display: block;
  font-size: 11px;
  color: #6c757d;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 4px;
}

.metric-value {
  display: block;
  font-size: 18px;
  font-weight: 600;
  color: #212529;
}

/* Cost Summary */
.cost-summary {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: linear-gradient(135deg, #1e3a5f 0%, #2c5282 100%);
  color: white;
  padding: 16px 20px;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
}

.cost-amount {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.cost-amount .cost-label {
  font-size: 12px;
  opacity: 0.85;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.cost-amount .cost-value {
  font-size: 24px;
  font-weight: 700;
  color: #ffffff; /* WHITE color for cost value */
}

.cost-model {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}

.cost-model .model-label {
  font-size: 11px;
  opacity: 0.75;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.cost-model .model-value {
  font-size: 14px;
  font-weight: 500;
  color: rgba(255, 255, 255, 0.95);
  background: rgba(255, 255, 255, 0.1);
  padding: 4px 10px;
  border-radius: 4px;
}

/* Token Usage Bar */
.token-usage-bar {
  margin-top: 8px;
}

.usage-label {
  font-size: 12px;
  color: #6c757d;
  margin-bottom: 6px;
}

.usage-bar-container {
  height: 8px;
  background: #e9ecef;
  border-radius: 4px;
  overflow: hidden;
  display: flex;
}

.usage-bar {
  height: 100%;
  transition: width 0.3s ease;
}

.usage-bar.prompt-bar {
  background: #007bff;
}

.usage-bar.completion-bar {
  background: #17a2b8;
}

.usage-legend {
  display: flex;
  gap: 16px;
  margin-top: 6px;
  font-size: 12px;
  color: #6c757d;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 4px;
}

.legend-item .legend-color {
  width: 12px;
  height: 12px;
  border-radius: 2px;
}

.legend-item.prompt .legend-color {
  background: #007bff;
}

.legend-item.completion .legend-color {
  background: #17a2b8;
}
```

---

## Fix 3: Validation Message Showing Incorrectly After URL Prefill

### Issue Description

When URLs are prefilled from a report (e.g., clicking "View" on a debug report), the validation warning message "Please provide either (baseline + actual) URLs or mismatch URL" still appears even though valid URLs are filled in.

**Screenshot Reference**: First image shows the mismatch URL filled in but validation warning still displayed.

### Root Cause

In `prefillDebugImageUrls()`, the URLs are being set and validation state is updated, but the `validateDebugMode()` function call at the end may not be hiding the validation message correctly because:

1. The validation message visibility is controlled by checking if the validation passes
2. The `validateDebugMode()` updates `debugValidationMessage` display based on `isValid`
3. However, the initial page load may show the message before prefill completes

### Solution

Update `prefillDebugImageUrls()` to explicitly hide the validation message after successful prefill:

#### File: `static/visual_diff/js/analysis-mode.js`

```javascript
/**
 * Prefill debug mode image URL input fields.
 *
 * @param {Object} originalUrls - Original URLs object from API response (image_data.original_urls)
 * @param {string} originalUrls.baseline - Baseline image URL
 * @param {string} originalUrls.current - Current/actual image URL
 * @param {string} originalUrls.mismatch - Mismatch image URL (may be null)
 */
prefillDebugImageUrls(originalUrls) {
    const fields = {
        'debugBaselineUrl': originalUrls.baseline,
        'debugActualUrl': originalUrls.current,
        'debugMismatchUrl': originalUrls.mismatch
    };

    for (const [fieldId, url] of Object.entries(fields)) {
        const input = document.getElementById(fieldId);
        const statusElement = document.getElementById(`${fieldId}Status`);

        if (input && url) {
            input.value = url;
            // Trigger validation after prefilling
            input.dispatchEvent(new Event('input', { bubbles: true }));

            // Update status indicator to show "prefilled"
            if (statusElement) {
                updateUrlStatus(statusElement, 'valid', 'Prefilled from report');
            }

            // Update internal state
            const imageType = fieldId.replace('debug', '').replace('Url', '').toLowerCase();
            this.debugUrls[imageType] = url;
            this.debugUrlValidation[imageType] = { valid: true, validating: false };
        }
    }

    // CRITICAL: Explicitly validate and hide message after all URLs are set
    this.validateDebugMode();

    // ADDITIONAL FIX: Force hide validation message if any valid URL combo exists
    const hasValidUrls = (this.debugUrls.baseline && this.debugUrls.actual) || this.debugUrls.mismatch;
    if (hasValidUrls) {
        const validationMsg = document.getElementById('debugValidationMessage');
        if (validationMsg) {
            validationMsg.style.display = 'none';
        }

        // Also enable the submit button
        const startBtn = document.getElementById('startAnalysisBtn');
        if (startBtn) {
            startBtn.disabled = false;
        }
    }

    // Scroll to image URL section if not visible
    const debugSection = document.getElementById('debugModeSection');
    if (debugSection) {
        debugSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
}
```

### Additional Fix: Update validateDebugMode to be more permissive during prefill

Also update `validateDebugMode()` to handle the case where URLs are present but validation hasn't completed:

```javascript
/**
 * Validate debug mode form (URL-based)
 * Returns true if validation passes, false otherwise
 */
validateDebugMode() {
    // Check if URLs are present (regardless of validation state for prefilled URLs)
    const hasBaseline = this.debugUrls.baseline && this.debugUrls.baseline.length > 0;
    const hasActual = this.debugUrls.actual && this.debugUrls.actual.length > 0;
    const hasMismatch = this.debugUrls.mismatch && this.debugUrls.mismatch.length > 0;

    // Check validation state (for freshly entered URLs)
    const hasValidBaseline = hasBaseline && this.debugUrlValidation.baseline.valid;
    const hasValidActual = hasActual && this.debugUrlValidation.actual.valid;
    const hasValidMismatch = hasMismatch && this.debugUrlValidation.mismatch.valid;

    // Consider valid if:
    // 1. Both baseline and actual are validated, OR
    // 2. Mismatch is validated, OR
    // 3. URLs are present but validation is still in progress (prefill case)
    const isValidByValidation = (hasValidBaseline && hasValidActual) || hasValidMismatch;
    const isValidByPresence = (hasBaseline && hasActual) || hasMismatch;

    // Check if any validation is still in progress
    const isValidating = Object.values(this.debugUrlValidation).some(v => v.validating);

    // If validating, assume URLs will be valid (optimistic)
    // If not validating, require actual validation
    const isValid = isValidating ? isValidByPresence : isValidByValidation;

    // Update validation UI
    const validationMsg = document.getElementById('debugValidationMessage');
    const startBtn = document.getElementById('startAnalysisBtn');

    if (validationMsg) {
        validationMsg.style.display = isValid ? 'none' : 'block';
    }

    // Only affect button if in debug mode
    const mode = document.getElementById('analysisMode')?.value;
    if (mode === 'debug' && startBtn) {
        startBtn.disabled = !isValid;
    }

    return isValid;
}
```

---

## Fix 4: Cost Metrics Not Showing in Test Details Modal

### Issue Description

When clicking "Details" on a test case in the report, the test details modal opens but does not display cost metrics, even though the `test-details-modal.js` has `renderCostMetrics()` implemented.

**Screenshot Reference**: Second image shows the test details modal without any cost metrics section.

### Root Cause

The `transformReportData()` function in `main.js` creates the `testCase` object but does **not** copy the `cost_metrics` field from the test analysis data.

Looking at line 596-608 in `main.js`:

```javascript
const testCase = {
  test_id: test.test_id,
  test_name: test.scenario || test.test_id,
  test_url: test.test_url,
  status: test.match_result || "unknown",
  // ... other fields
  // MISSING: cost_metrics is not copied!
};
```

The `test-details-modal.js` expects `testCase.cost_metrics` (line 172):

```javascript
const costMetricsHtml = this.renderCostMetrics(testCase.cost_metrics);
```

### Solution

Update `transformReportData()` in `main.js` to include `cost_metrics` in the testCase object:

#### File: `static/visual_diff/js/main.js`

Update the testCase creation around line 596:

```javascript
// Transform test analysis to test case format
const testCase = {
  test_id: test.test_id,
  test_name: test.scenario || test.test_id,
  test_url: test.test_url,
  status: test.match_result || "unknown",
  // Keep both field names for compatibility
  likely_passed: test.test_likely_passed,
  test_likely_passed: test.test_likely_passed,
  needs_review: test.needs_human_review,
  needs_human_review: test.needs_human_review,
  categories: this.extractCategories(test.differences),
  differences: test.differences || [],
  groupName: groupName,
  // ADD THIS LINE: Include cost metrics for modal display
  cost_metrics: test.cost_metrics || null,
};
```

### Complete Fix

The full updated section of `transformReportData()` should be:

```javascript
// Transform test analysis to test case format
const testCase = {
  test_id: test.test_id,
  test_name: test.scenario || test.test_id,
  test_url: test.test_url,
  status: test.match_result || "unknown",
  // Keep both field names for compatibility
  likely_passed: test.test_likely_passed,
  test_likely_passed: test.test_likely_passed,
  needs_review: test.needs_human_review,
  needs_human_review: test.needs_human_review,
  categories: this.extractCategories(test.differences),
  differences: test.differences || [],
  groupName: groupName,
  // Cost metrics for modal display
  cost_metrics: test.cost_metrics || null,
};

// Add image URLs from image_results (new API format)
// ... existing image processing code ...
```

### Styling Note

The CSS for cost metrics is already implemented in `static/visual_diff/css/debug-mode.css` (lines 7-175). Ensure this CSS file is loaded by the page.

---

## Fix 5: Images Not Loading in Test Details Modal

### Issue Description

When viewing the test details modal, all three image slots (Diff Image, Actual Image, Baseline Image) show "No image" even though the API response contains valid image URLs.

### Root Cause

The `transformReportData()` function in `main.js` was checking `images.length > 0` first, but the `images` array in the API response only contains `minio_key` fields (not full URLs):

```json
"images": [
  {
    "screenshot_name": "Debug Analysis2",
    "baseline_minio_key": "debug/7b24c4d6-676/baseline.png",
    "current_minio_key": "debug/7b24c4d6-676/actual.png",
    "mismatch_minio_key": null
  }
]
```

The actual URLs are in `image_results[].image_data.original_urls`:

```json
"image_results": [
  {
    "image_data": {
      "original_urls": {
        "current": "http://jenkins.example.com/.../actual.png",
        "baseline": "http://jenkins.example.com/.../baseline.png",
        "mismatch": null
      }
    }
  }
]
```

Since `images.length > 0` was true, the code took the wrong path and tried to use `expected_url`, `actual_url` fields which don't exist.

### Solution

Update `transformReportData()` to prioritize `image_results` when it contains `original_urls`:

#### File: `static/visual_diff/js/main.js`

```javascript
// Add image URLs from API response
// Priority: image_results with original_urls (contains actual URLs)
// Fallback: images array (may only contain minio_keys without full URLs)
const imageResults = test.image_results || [];
const images = test.images || [];

// Check if image_results has original_urls (preferred source)
const hasOriginalUrls =
  imageResults.length > 0 && imageResults[0]?.image_data?.original_urls;

if (hasOriginalUrls) {
  // Use image_results with image_data.original_urls
  const firstImgResult = imageResults[0];
  const imageData = firstImgResult.image_data || {};
  const originalUrls = imageData.original_urls || {};

  // Set main image URLs for card display
  testCase.expected_image_url = originalUrls.baseline || "";
  testCase.actual_image_url = originalUrls.current || "";
  testCase.diff_image_url = originalUrls.mismatch || "";

  // Store all images for modal display
  testCase.images = imageResults.map((imgResult) => {
    const data = imgResult.image_data || {};
    const urls = data.original_urls || {};

    return {
      screenshot_name: imgResult.screenshot_name || "",
      baseline_image_url: urls.baseline || "",
      current_image_url: urls.current || "",
      mismatch_image_url: urls.mismatch || "",
      differences: imgResult.differences || [],
    };
  });
} else if (images.length > 0) {
  // Fallback: images array with expected_url, actual_url, mismatch_url
  // ... fallback logic ...
}
```

---

## Implementation Checklist

### Fix 1: Prefill Image URLs

- [ ] Add `handleViewDebugReport()` function to `analysis-mode.js`
- [ ] Add `prefillDebugImageUrls()` helper function
- [ ] Update "View" button click handler to call `handleViewDebugReport()` for debug reports
- [ ] Add `updateUrlStatus()` function for showing prefilled status indicator
- [ ] Test prefilling with baseline + actual URLs
- [ ] Test prefilling with mismatch URL only
- [ ] Test scroll-to-section behavior

### Fix 2: Cost Metrics Display

- [ ] Add cost metrics HTML section to `_report_detail_modal.html`
- [ ] Add `populateCostMetrics()` function to `report-details.js`
- [ ] Add helper functions (`setElementText`, `formatNumber`, `formatModelName`)
- [ ] Update `showReportDetailsModal()` to call `populateCostMetrics()`
- [ ] Add CSS styles for cost metrics section
- [ ] Test display with full cost metrics data
- [ ] Test display when cost metrics is null/missing
- [ ] Test responsive layout on mobile

### Fix 3: Validation Message Showing Incorrectly (BUG)

- [ ] Update `prefillDebugImageUrls()` in `analysis-mode.js` to force hide validation message
- [ ] Update `validateDebugMode()` to be more permissive during prefill/validation-in-progress
- [ ] Test that validation message hides when mismatch URL is prefilled
- [ ] Test that validation message hides when baseline + actual URLs are prefilled
- [ ] Test that submit button is enabled after prefill

### Fix 4: Cost Metrics Not Showing in Modal (BUG)

- [ ] Update `transformReportData()` in `main.js` to include `cost_metrics` field
- [ ] Add `cost_metrics: test.cost_metrics || null` to testCase object creation
- [ ] Verify `test-details-modal.js` properly calls `renderCostMetrics(testCase.cost_metrics)`
- [ ] Ensure `debug-mode.css` is loaded on the analysis page
- [ ] Test that cost metrics appear in modal for debug mode reports
- [ ] Test that cost metrics appear in modal for standard mode reports (if available)

### Fix 5: Images Not Loading in Modal (BUG)

- [x] Update `transformReportData()` in `main.js` to prioritize `image_results` with `original_urls`
- [x] Check for `image_results[0]?.image_data?.original_urls` before falling back to `images` array
- [ ] Test that images load correctly in test details modal for debug mode reports
- [ ] Test that images load correctly in report card view
- [ ] Test with reports that have mismatch images (not null)

---

## Document History

| Version | Date       | Author       | Changes                                                                                                                                                                                                                                                               |
| ------- | ---------- | ------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.0     | 2025-12-17 | AI Assistant | Initial frontend fixes document                                                                                                                                                                                                                                       |
| 1.1     | 2025-12-17 | AI Assistant | Added Fix 3 (validation message) and Fix 4 (cost metrics in modal)                                                                                                                                                                                                    |
| 1.2     | 2025-12-17 | AI Assistant | Updated API response structure to use `image_data.original_urls` format with `current`, `baseline`, `mismatch` keys and minio keys. Fixed cost metrics CSS: changed estimated cost value color to white (#ffffff) and updated background gradient to dark blue theme. |
| 1.3     | 2025-12-17 | AI Assistant | Corrected image URL access path to `test_analyses[0].image_results[0].image_data.original_urls` based on full API response structure. Updated JS implementation in analysis-mode.js and main.js.                                                                      |
| 1.4     | 2025-12-17 | AI Assistant | Added Fix 5: Images not loading in modal. Fixed `transformReportData()` to prioritize `image_results` with `original_urls` over `images` array (which only contains minio keys).                                                                                      |
