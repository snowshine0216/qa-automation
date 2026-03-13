# Single Issue RCA Generation Enhancement - Design Document

## 📋 Overview

### 1.1 Purpose
This design document outlines the enhancement to the RCA (Root Cause Analysis) automation feature in the Customer Defects page. The change simplifies the user workflow by:
1. **Removing** the batch "Generate RCA" button from the "Requires RCA" tab
2. **Adding** a new Jira Issue ID input field with a dedicated "Generate RCA" button in the RCA tab

### 1.2 Goals
- **Simplify UX**: Replace batch selection approach with direct issue ID input
- **Improve Accuracy**: Allow users to specify exact Jira issue key for RCA generation
- **Reuse Existing Workflow**: Leverage current RCA generation infrastructure
- **Maintain Consistency**: Follow existing UI/UX patterns

### 1.3 Scope
This design covers **Frontend Changes Only** (Phase 1):
- HTML template modifications
- JavaScript logic updates
- CSS styling (if needed)

Backend infrastructure remains unchanged - existing RCA generation workflow is reused.

---

## 2. Current State Analysis

### 2.1 Current UI (Requires RCA Tab)

Based on the uploaded screenshot, the current "Requires RCA" tab includes:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  Defect Analysis Results                          [All Proposed Owners ▼]       │
├─────────────────────────────────────────────────────────────────────────────────┤
│  [All (26)] [Unscheduled (0)] [Urgent Research (14)] [Future Release (0)] [Requires RCA (8)] │
├─────────────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────┐                                                 │
│  │ ✏ Generate RCA  0 selected │  <-- Button to be REMOVED                       │
│  └─────────────────────────────┘                                                 │
├─────┬──────────────┬────────────────────────────────────────┬───────────────────┤
│ ☐   │ Issue Key    │ Summary                                │ Affected Customers│
├─────┼──────────────┼────────────────────────────────────────┼───────────────────┤
│ ☐   │ BCDA-7861    │ The Accent Color applied to ...        │ {The Hartford}    │
└─────┴──────────────┴────────────────────────────────────────┴───────────────────┘
```

### 2.2 Existing Code Locations

**HTML Template**: `templates/jira/customer_defects.html`
- Lines 208-235: Requires RCA Tab panel with batch button

**JavaScript Component**: `static/jira/js/customer-defects/components/rca-modal.js`
- RCA modal for displaying generation progress and editing

**Main JavaScript**: `static/jira/js/customer-defects/main.js`
- Event handlers and RCA generation workflow

### 2.3 Existing RCA Generation Workflow

```
User Action → Frontend API Call → Backend RCA Service → LLM Processing → Modal Display
     ↓
POST /api/jira/rca/generate/
{
    "issue_key": "BCVE-5106"
}
     ↓
RCAAutomationService.generate_rca_for_issue_async()
     ↓
Response → Display in Modal → User Edit → Update Jira
```

---

## 3. Proposed Changes

### 3.1 UI Design (After Changes)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  Defect Analysis Results                          [All Proposed Owners ▼]       │
├─────────────────────────────────────────────────────────────────────────────────┤
│  [All (26)] [Unscheduled (0)] [Urgent Research (14)] [Future Release (0)] [Requires RCA (8)] │
├─────────────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────────────────────┐   │
│  │ Jira Issue ID: [BCIN-123____________] [🔮 Generate RCA]                   │   │
│  │ <small>Enter the Jira issue key (e.g., BCIN-123) to generate RCA</small> │   │
│  └──────────────────────────────────────────────────────────────────────────┘   │
├──────────────┬────────────────────────────────────────┬────────────────────────┤
│ Issue Key    │ Summary                                │ Affected Customers     │
├──────────────┼────────────────────────────────────────┼────────────────────────┤
│ BCDA-7861    │ The Accent Color applied to ...        │ {The Hartford}        │
└──────────────┴────────────────────────────────────────┴────────────────────────┘
```

### 3.2 Key Changes Summary

| Item | Current State | New State |
|------|---------------|-----------|
| Batch "Generate RCA" button | ✅ Present | ❌ **Removed** |
| Checkbox column in table | ✅ Present | ❌ **Removed** |
| "Select All" checkbox | ✅ Present | ❌ **Removed** |
| Selected count display | ✅ Present | ❌ **Removed** |
| Jira Issue ID input field | ❌ Not present | ✅ **Added** |
| Single "Generate RCA" button | ❌ Not present | ✅ **Added** |

---

## 4. Implementation Details

### 4.1 HTML Template Changes

**File**: `templates/jira/customer_defects.html`

#### 4.1.1 Remove Batch RCA Button and Checkboxes (Lines ~208-235)

**Before (Current Code)**:
```html
<!-- Requires RCA Tab -->
<div class="tab-pane fade" id="completed-requires_rca-panel" role="tabpanel">
    <div class="mb-3">
        <button class="btn btn-sm btn-success" id="completedBatchRcaBtn" disabled>
            <i class="fas fa-magic me-1"></i>Generate RCA
            <span class="ms-1" id="completedSelectedRcaCount">0 selected</span>
        </button>
    </div>
    <div class="table-responsive">
        <table class="table table-hover completed-defect-table" id="completedDefectsTable-requires_rca">
            <thead>
                <tr>
                    <th class="col-checkbox">
                        <input type="checkbox" class="form-check-input" id="completedSelectAllRca">
                    </th>
                    <th class="col-issue-key">Issue Key</th>
                    <!-- ... other columns -->
                </tr>
            </thead>
            <tbody></tbody>
        </table>
    </div>
</div>
```

**After (Proposed Code)**:
```html
<!-- Requires RCA Tab -->
<div class="tab-pane fade" id="completed-requires_rca-panel" role="tabpanel">
    <!-- Single Issue RCA Generation Input -->
    <div class="card mb-3 rca-generation-card">
        <div class="card-body">
            <div class="row align-items-end">
                <div class="col-md-6">
                    <label for="singleIssueIdInput" class="form-label">
                        <strong>Jira Issue ID</strong>
                    </label>
                    <input 
                        type="text" 
                        class="form-control" 
                        id="singleIssueIdInput" 
                        placeholder="e.g., BCIN-123"
                        pattern="[A-Z]+-\d+"
                        maxlength="20"
                    >
                    <small class="form-text text-muted">
                        Enter the Jira issue key to generate RCA content
                    </small>
                </div>
                <div class="col-md-4">
                    <button class="btn btn-success" id="singleGenerateRcaBtn">
                        <i class="fas fa-magic me-1"></i>Generate RCA
                    </button>
                </div>
            </div>
        </div>
    </div>
    
    <div class="table-responsive">
        <table class="table table-hover completed-defect-table" id="completedDefectsTable-requires_rca">
            <thead>
                <tr>
                    <!-- Checkbox column REMOVED -->
                    <th class="col-issue-key">Issue Key</th>
                    <th class="col-summary">Summary</th>
                    <th class="col-affected-customers">Affected Customers</th>
                    <th class="col-priority">Priority</th>
                    <th class="col-status">Status</th>
                    <th class="col-owner">Proposed Owner</th>
                    <th class="col-actions">Actions</th>
                </tr>
            </thead>
            <tbody></tbody>
        </table>
    </div>
</div>
```

### 4.2 JavaScript Changes

**File**: `static/jira/js/customer-defects/main.js`

#### 4.2.1 Add Event Listener for New Generate RCA Button

```javascript
/**
 * Initialize single issue RCA generation
 */
initSingleRcaGeneration() {
    const generateBtn = document.getElementById('singleGenerateRcaBtn');
    const issueIdInput = document.getElementById('singleIssueIdInput');
    
    if (generateBtn && issueIdInput) {
        // Button click handler
        generateBtn.addEventListener('click', () => {
            this.handleSingleRcaGeneration();
        });
        
        // Enter key handler for input field
        issueIdInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                this.handleSingleRcaGeneration();
            }
        });
        
        // Input validation - format as user types
        issueIdInput.addEventListener('input', (e) => {
            // Convert to uppercase and validate format
            e.target.value = e.target.value.toUpperCase();
        });
    }
}

/**
 * Handle single issue RCA generation
 */
async handleSingleRcaGeneration() {
    const issueIdInput = document.getElementById('singleIssueIdInput');
    const issueKey = issueIdInput?.value?.trim();
    
    // Validate input
    if (!issueKey) {
        this.showToast('Please enter a Jira Issue ID', 'warning');
        issueIdInput?.focus();
        return;
    }
    
    // Validate format (e.g., BCIN-123)
    const issueKeyPattern = /^[A-Z]+-\d+$/;
    if (!issueKeyPattern.test(issueKey)) {
        this.showToast('Invalid Issue ID format. Use format: PROJ-123', 'warning');
        issueIdInput?.focus();
        return;
    }
    
    console.log(`[RCA] Generating RCA for issue: ${issueKey}`);
    
    try {
        // Show progress modal
        this.rcaModal.showProgress(`Generating RCA for ${issueKey}...`, 0);
        
        // Call existing API endpoint (REUSING existing workflow)
        const result = await this.customerDefectApi.generateRca(issueKey);
        
        if (result.success) {
            // Show generated RCA in modal for editing
            this.rcaModal.showSingleRca(issueKey, result.rca_content);
            
            // Clear input field after successful generation
            issueIdInput.value = '';
        } else {
            this.rcaModal.showError(result.error || 'Failed to generate RCA');
        }
    } catch (error) {
        console.error('[RCA] Generation error:', error);
        this.rcaModal.showError(`Error: ${error.message}`);
    }
}
```

#### 4.2.2 Remove Batch RCA Button Event Handlers

The following event handlers should be **removed or commented out**:

```javascript
// REMOVE: Batch RCA button initialization in completed defects section
// initCompletedBatchRcaBtn() { ... }

// REMOVE: Select all checkbox handler
// initCompletedSelectAllRca() { ... }

// REMOVE: Individual checkbox handlers for RCA selection
// updateCompletedRcaSelection() { ... }
```

#### 4.2.3 Update Initialization

**In the `init()` method**, add:

```javascript
async init() {
    // ... existing initialization code ...
    
    // Initialize single issue RCA generation
    this.initSingleRcaGeneration();
    
    // REMOVE: this.initCompletedBatchRcaBtn();
    // REMOVE: this.initCompletedSelectAllRca();
}
```

### 4.3 CSS Changes (Optional)

**File**: `static/jira/css/customer_defects.css` (or equivalent)

```css
/* RCA Generation Input Card */
.rca-generation-card {
    background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);
    border: 1px solid #dee2e6;
    border-radius: 8px;
}

.rca-generation-card .card-body {
    padding: 1.25rem;
}

#singleIssueIdInput {
    font-family: 'Courier New', monospace;
    font-weight: 600;
    letter-spacing: 0.5px;
    text-transform: uppercase;
}

#singleIssueIdInput:focus {
    border-color: #28a745;
    box-shadow: 0 0 0 0.2rem rgba(40, 167, 69, 0.25);
}

#singleGenerateRcaBtn {
    min-width: 150px;
}
```

---

## 5. Data Flow

### 5.1 User Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          SINGLE ISSUE RCA GENERATION                            │
└─────────────────────────────────────────────────────────────────────────────────┘

User enters "BCIN-123" in input field
           │
           ▼
User clicks "Generate RCA" button (or presses Enter)
           │
           ▼
┌──────────────────────────────────┐
│      Input Validation            │
│  - Check if empty                │
│  - Validate format (PROJ-###)    │
└──────────────────────────────────┘
           │
           ▼ (Valid)
┌──────────────────────────────────┐
│    Show Progress Modal           │
│  "Generating RCA for BCIN-123...│
│  [████████████████░░░░] 80%     │
└──────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────┐
│    API Call (EXISTING)           │
│  POST /api/jira/rca/generate/    │
│  { "issue_key": "BCIN-123" }     │
└──────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────┐
│    Display Generated RCA         │
│  - Show in modal editor          │
│  - User can edit content         │
│  - Add optional labels           │
│  - Click "Update Jira" to save   │
└──────────────────────────────────┘
```

### 5.2 API Endpoint (No Changes Required)

The existing endpoint is reused:

```http
POST /api/jira/rca/generate/
Content-Type: application/json

{
    "issue_key": "BCIN-123"
}
```

**Response**:
```json
{
    "success": true,
    "issue_key": "BCIN-123",
    "rca_content": "RCA: this defect is not regression but functionality missing case...",
    "pr_urls": ["https://github.com/..."],
    "processing_time_seconds": 3.5
}
```

---

## 6. Files to Modify

| File | Change Type | Description |
|------|-------------|-------------|
| `templates/jira/customer_defects.html` | **Modify** | Remove batch button, add input field + button |
| `static/jira/js/customer-defects/main.js` | **Modify** | Add single RCA generation handler |
| `static/jira/css/customer_defects.css` | **Modify** | Add styling for new input card (optional) |

### 6.1 Files NOT Modified (Backend Reused)

| File | Reason |
|------|--------|
| `qm_app/services/rca_automation_service/rca_automation_service.py` | Existing workflow reused |
| `qm_app/views/rca_automation_views.py` | Existing API endpoint reused |
| `static/jira/js/customer-defects/components/rca-modal.js` | Existing modal component reused |
| `static/jira/js/customer-defects/services/customer-defect-api.js` | Existing API service reused |

---

## 7. Testing Plan

### 7.1 Manual Testing Checklist

| Test Case | Expected Result | Priority |
|-----------|-----------------|----------|
| Enter valid issue ID (BCIN-123) and click Generate | RCA generation starts, modal shows progress | High |
| Press Enter after typing issue ID | Same as clicking button | High |
| Enter empty input and click Generate | Warning toast: "Please enter a Jira Issue ID" | High |
| Enter invalid format (bcin123) | Warning toast: "Invalid Issue ID format" | High |
| Enter lowercase (bcin-123) | Auto-converted to uppercase (BCIN-123) | Medium |
| Enter issue that doesn't exist | Error displayed in modal | Medium |
| Verify batch button is removed | Button no longer visible | High |
| Verify checkbox column is removed | Table has no checkbox column | High |
| RCA modal displays generated content | Content editable in textarea | High |
| Update Jira button works | RCA saved to Jira successfully | High |

### 7.2 Browser Testing

| Browser | Status |
|---------|--------|
| Chrome (latest) | To be tested |
| Firefox (latest) | To be tested |
| Edge (latest) | To be tested |
| Safari (latest) | To be tested |

---

## 8. Rollback Plan

If issues are encountered after deployment:

1. **Revert HTML Template**: Restore `customer_defects.html` to previous version
2. **Revert JavaScript**: Restore `main.js` to previous version
3. **Revert CSS**: Restore CSS file to previous version

All backend services remain unchanged, so rollback only requires frontend changes.

---

## 9. Future Enhancements (Out of Scope)

These items are **not** part of this design but could be considered for future iterations:

1. **Auto-complete for Issue ID**: Suggest issue keys as user types
2. **Issue ID Validation**: Check if issue exists before generating RCA
3. **Recent Issues List**: Show recently generated RCA issues
4. **Quick Actions**: Add "Generate RCA" action button directly in table rows

---

## 10. Changelog

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-01-06 | AI Assistant | Initial design document |
| 1.1 | 2026-01-06 | AI Assistant | Implementation completed |

---

## 11. Implementation Summary

### Files Modified:

| File | Changes Made |
|------|--------------|
| `templates/jira/customer_defects.html` | ✅ Replaced batch button with Jira Issue ID input field and Generate RCA button. Removed checkbox column from table header. |
| `static/jira/js/customer-defects/main.js` | ✅ Added `handleSingleIssueRcaGeneration()` method, added event listeners for new input/button, added `showToast()` utility, updated table row generation to remove checkbox column. |

### Key Changes:
1. ✅ Batch "Generate RCA" button removed
2. ✅ Checkbox column removed from Requires RCA table
3. ✅ New Jira Issue ID input field added with styling
4. ✅ New "Generate RCA" button added
5. ✅ Input validation with toast notifications
6. ✅ Auto-uppercase conversion for issue keys
7. ✅ Enter key support for quick generation
8. ✅ Per-row RCA button retained in Actions column

---

## 12. Approval

| Role | Name | Date | Status |
|------|------|------|--------|
| Product Owner | | | Pending Review |
| Tech Lead | | | Pending Review |
| Developer | | | Pending Review |

---

**Document Status**: ✅ **Implemented**

**Testing Required**:
1. Navigate to Customer Defects page
2. Go to "Requires RCA" tab
3. Enter a valid Jira issue key (e.g., BCIN-123)
4. Click "Generate RCA" or press Enter
5. Verify RCA modal appears with generated content
6. Test input validation with empty/invalid input

