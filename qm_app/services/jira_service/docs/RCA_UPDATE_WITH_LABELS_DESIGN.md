# RCA Update with Labels Feature Design

## Document Info
- **Feature**: Add Label Support to RCA Update Workflow
- **Author**: Auto-generated
- **Date**: 2026-01-05
- **Status**: Draft - Pending Approval

---

## 1. Overview

### 1.1 Feature Description

Enhance the RCA (Root Cause Analysis) update workflow to allow users to optionally add one or more labels to Jira issues when updating RCA content. The labels will be added to the Jira issue's `labels` field (which is a list of strings). Multiple labels can be specified by separating them with commas.

### 1.2 User Story

> As a QA engineer, I want to add custom labels (e.g., `xuyin_q1_rca` or `xuyin_q1_rca, xuyin_q1, high_priority`) when updating a Jira issue with RCA content, so that I can easily track and filter issues that have been analyzed.

### 1.3 Requirements

| Requirement | Description | Priority |
|-------------|-------------|----------|
| **REQ-1** | Add optional text field for labels input in RCA modal | Must Have |
| **REQ-2** | Labels field should accept comma-separated label strings | Must Have |
| **REQ-3** | Labels are optional - RCA can be updated without adding labels | Must Have |
| **REQ-4** | Labels are added to Jira's labels field (not replaced) | Must Have |
| **REQ-5** | Support both single and batch RCA updates with labels | Must Have |
| **REQ-6** | Individual label validation: alphanumeric, underscores, hyphens only | Should Have |
| **REQ-7** | Whitespace around commas should be trimmed (e.g., `label1, label2` → `["label1", "label2"]`) | Should Have |
| **REQ-8** | Empty labels after split should be ignored | Should Have |

---

## 2. Architecture

### 2.1 Component Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            Frontend (JavaScript)                             │
├─────────────────────────────────────────────────────────────────────────────┤
│  customer_defects.html  │  rca-modal.js  │  main.js  │  customer-defect-api.js │
│  (Label Input Field)    │  (State Mgmt)  │  (Flow)   │  (API Client)           │
└────────────────────────────────┬────────────────────────────────────────────┘
                                 │ POST /api/jira/rca/update/
                                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            Backend (Django)                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│  rca_automation_views.py  │  rca_automation_service.py  │  jira_update_service.py │
│  (API Endpoint)           │  (Orchestration)            │  (Jira API)             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Data Flow

```
User Input                API Request                 Jira Update
┌─────────┐              ┌─────────────┐             ┌──────────────┐
│ RCA     │              │ issue_key   │             │ Latest Status│
│ Content │  ──────►     │ rca_content │  ──────►    │ (ADF append) │
│ Labels  │              │ labels      │             │ Labels[]     │
│ (opt)   │              │ (optional)  │             │ (add labels) │
└─────────┘              └─────────────┘             └──────────────┘
```

---

## 3. API Changes

### 3.1 Endpoint: `POST /api/jira/rca/update/`

#### Current Request Body
```json
{
    "updates": [
        {
            "issue_key": "BCVE-5106",
            "rca_content": "RCA: Root cause identified..."
        }
    ]
}
```

#### New Request Body (Backward Compatible)
```json
{
    "updates": [
        {
            "issue_key": "BCVE-5106",
            "rca_content": "RCA: Root cause identified...",
            "labels": "xuyin_q1_rca, high_priority"
        }
    ],
    "labels": "xuyin_q1_rca"
}
```

**Notes:**
- `labels` at item level: Apply to specific issue (comma-separated string)
- `labels` at root level: Apply to all issues (fallback if item-level not provided)
- Both are optional for backward compatibility
- Labels are parsed by splitting on comma and trimming whitespace
- Example: `"label1, label2, label3"` → `["label1", "label2", "label3"]`

#### Response (No Change)
```json
{
    "success": true,
    "updated_count": 2,
    "failed_count": 0,
    "results": [
        {
            "issue_key": "BCVE-5106",
            "success": true,
            "labels_added": ["xuyin_q1_rca", "high_priority"]
        }
    ]
}
```

### 3.2 Label Validation Rules

| Rule | Description | Example |
|------|-------------|---------|
| Separator | Labels separated by comma | `label1, label2, label3` ✓ |
| Characters | Each label: Alphanumeric, underscore, hyphen only | `xuyin_q1_rca` ✓ |
| Length | Each label: 1-255 characters | - |
| No Spaces | Spaces not allowed within labels (Jira limitation) | `my label` ✗ |
| Trim | Whitespace around commas is trimmed | `a , b` → `["a", "b"]` |
| Case | Case-sensitive in Jira | `RCA` ≠ `rca` |
| Empty | Empty labels after split are ignored | `a,,b` → `["a", "b"]` |

---

## 4. Frontend Changes

### 4.1 HTML Template Changes (`customer_defects.html`)

Add labels input field inside the RCA modal, after the RCA content textarea:

```html
<!-- Add inside #singleRcaEditor div, after rcaContentEditor -->
<div class="mb-3">
    <label for="rcaLabelsInput" class="form-label">
        <strong>Labels (Optional):</strong>
    </label>
    <input 
        type="text" 
        class="form-control" 
        id="rcaLabelsInput" 
        placeholder="e.g., xuyin_q1_rca, high_priority, q1_2026"
        maxlength="1000"
    >
    <small class="form-text text-muted">
        Add labels to tag this issue. Separate multiple labels with commas.
        Use letters, numbers, underscores, or hyphens only.
    </small>
</div>
```

### 4.2 RCA Modal Changes (`rca-modal.js`)

#### Stub: Reset Method Update
```javascript
/**
 * Reset modal to initial state
 * UPDATED: Also reset labels input field
 */
reset() {
    // ... existing reset logic ...
    
    // Reset labels input
    const labelsInput = document.getElementById('rcaLabelsInput');
    if (labelsInput) labelsInput.value = '';
}
```

#### Stub: Get Edited RCA Data Update
```javascript
/**
 * Get edited RCA data including optional labels
 * @returns {Object} Object with issue keys, RCA content, and optional labels
 */
getEditedRcaData() {
    // ... existing logic to get rca content ...
    
    // Get labels value (comma-separated string)
    const labelsInput = document.getElementById('rcaLabelsInput');
    const labelsRaw = labelsInput?.value?.trim() || null;
    
    return {
        rcaData: result,  // existing { issueKey: rcaContent } object
        labels: labelsRaw  // optional comma-separated labels string (e.g., "label1, label2")
    };
}
```

### 4.3 Main.js Changes

#### Stub: saveRcaToJira Update
```javascript
/**
 * Save RCA to Jira with optional labels
 * UPDATED: Include labels in API request
 */
async saveRcaToJira() {
    try {
        const { rcaData, labels } = this.rcaModal.getEditedRcaData();
        
        const updates = Object.entries(rcaData).map(([issueKey, rca]) => ({
            issue_key: issueKey,
            rca_content: rca,
            labels: labels  // Apply same labels to all issues in batch
        }));
        
        // ... rest of existing logic ...
        
        const response = await this.api.updateJiraRca(updates, labels);
        
        // ... existing success/error handling ...
    } catch (error) {
        // ... existing error handling ...
    }
}
```

### 4.4 API Service Changes (`customer-defect-api.js`)

#### Stub: updateJiraRca Update
```javascript
/**
 * Update Jira issues with RCA content and optional labels
 * @param {Array} updates - Array of {issue_key, rca_content, labels?} objects
 * @param {string} globalLabels - Optional comma-separated labels to apply to all issues
 * @returns {Promise<Object>} Update result
 */
async updateJiraRca(updates, globalLabels = null) {
    try {
        const payload = { updates };
        if (globalLabels) {
            payload.labels = globalLabels;
        }
        
        const response = await apiClient.post(
            CONFIG.api.endpoints.updateJiraRca,
            payload,
            { timeout: CONFIG.polling.timeout }
        );
        return response;
    } catch (error) {
        ErrorHandler.handle(error, 'CustomerDefectAPI.updateJiraRca');
        throw error;
    }
}
```

---

## 5. Backend Changes

### 5.1 Serializer Changes (`rca_automation_views.py`)

#### New/Updated Serializers
```python
import re
from typing import List, Optional


def parse_labels(labels_str: Optional[str]) -> List[str]:
    """
    Parse comma-separated labels string into a list of validated labels.
    
    Args:
        labels_str: Comma-separated labels string (e.g., "label1, label2, label3")
    
    Returns:
        List of validated label strings
    
    Example:
        parse_labels("xuyin_q1_rca, high_priority") -> ["xuyin_q1_rca", "high_priority"]
        parse_labels("a,,b") -> ["a", "b"]  # Empty labels ignored
        parse_labels(" a , b ") -> ["a", "b"]  # Whitespace trimmed
    """
    if not labels_str:
        return []
    
    labels = []
    for label in labels_str.split(','):
        label = label.strip()
        if label:  # Ignore empty labels
            labels.append(label)
    return labels


def validate_single_label(label: str) -> bool:
    """Validate a single label format: alphanumeric, underscore, hyphen only."""
    return bool(re.match(r'^[a-zA-Z0-9_\-]+$', label))


class RCAUpdateItemSerializer(serializers.Serializer):
    """Serializer for a single RCA update item."""
    issue_key = serializers.CharField(
        required=True,
        min_length=1,
        max_length=50
    )
    rca_content = serializers.CharField(
        required=True,
        min_length=1,
        help_text="RCA content to update"
    )
    # NEW: Optional labels field (comma-separated)
    labels = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=1000,
        help_text="Optional comma-separated labels to add to the Jira issue (e.g., 'label1, label2')"
    )
    
    def validate_labels(self, value):
        """Validate labels format: each label must be alphanumeric, underscore, hyphen only."""
        if not value:
            return None
        
        labels = parse_labels(value)
        if not labels:
            return None
        
        invalid_labels = [label for label in labels if not validate_single_label(label)]
        if invalid_labels:
            raise serializers.ValidationError(
                f"Invalid labels: {invalid_labels}. Each label must contain only letters, numbers, underscores, or hyphens"
            )
        return value  # Return original string, parsing done in view


class UpdateJiraIssuesSerializer(serializers.Serializer):
    """Serializer for updating Jira issues with RCA content."""
    updates = serializers.ListField(
        child=RCAUpdateItemSerializer(),
        required=True,
        min_length=1,
        max_length=100,
        help_text="List of issue updates"
    )
    # NEW: Global labels field (applies to all issues if item-level not provided)
    labels = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=1000,
        help_text="Optional comma-separated labels to apply to all issues"
    )
    
    def validate_labels(self, value):
        """Validate global labels format."""
        if not value:
            return None
        
        labels = parse_labels(value)
        if not labels:
            return None
        
        invalid_labels = [label for label in labels if not validate_single_label(label)]
        if invalid_labels:
            raise serializers.ValidationError(
                f"Invalid labels: {invalid_labels}. Each label must contain only letters, numbers, underscores, or hyphens"
            )
        return value
```

### 5.2 View Changes (`rca_automation_views.py`)

#### Stub: update_jira_issues View Update
```python
@api_view(['POST'])
@permission_classes([AllowAny])
def update_jira_issues(request):
    """
    Update Jira issues with RCA content and optional labels.
    
    UPDATED: Support for adding multiple labels (comma-separated) to Jira issues.
    """
    try:
        serializer = UpdateJiraIssuesSerializer(data=request.data)
        if not serializer.is_valid():
            return JsonResponse({
                'success': False,
                'error': 'Validation error',
                'details': serializer.errors
            }, status=400)

        updates = serializer.validated_data['updates']
        global_labels_str = serializer.validated_data.get('labels')
        global_labels = parse_labels(global_labels_str) if global_labels_str else []

        # Build update tuples with labels
        # Format: (issue_key, rca_content, labels_list)
        update_tuples = []
        for u in updates:
            issue_key = u['issue_key']
            rca_content = u['rca_content']
            # Use item-level labels if provided, else fall back to global labels
            item_labels_str = u.get('labels')
            if item_labels_str:
                labels = parse_labels(item_labels_str)
            else:
                labels = global_labels
            update_tuples.append((issue_key, rca_content, labels))

        # Run async update with labels
        result_container = {}
        error_container = {}

        def run_async_in_thread():
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    rca_service = RCAAutomationService()
                    batch_results = loop.run_until_complete(
                        rca_service.update_jira_issues_with_labels_batch_async(
                            update_tuples
                        )
                    )
                    result_container['batch_results'] = batch_results
                finally:
                    loop.close()
            except Exception as e:
                error_container['error'] = e

        thread = threading.Thread(target=run_async_in_thread)
        thread.start()
        thread.join()

        if 'error' in error_container:
            raise error_container['error']

        batch_results = result_container.get('batch_results', {})

        # Format results
        results = []
        for issue_key, rca_content, labels in update_tuples:
            result = batch_results.get(issue_key, {})
            results.append({
                'issue_key': issue_key,
                'success': result.get('rca_success', False),
                'labels_added': result.get('labels_added', []) if labels else []
            })

        updated_count = sum(1 for r in results if r['success'])
        failed_count = len(results) - updated_count

        return JsonResponse({
            'success': True,
            'updated_count': updated_count,
            'failed_count': failed_count,
            'results': results
        })

    except Exception as e:
        logger.error(f"Error updating Jira issues: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
```

### 5.3 RCA Automation Service Changes (`rca_automation_service.py`)

#### Stub: New Method for Update with Labels
```python
async def update_jira_issues_with_labels_batch_async(
    self,
    updates: List[Tuple[str, str, List[str]]],
    append_mode: bool = True
) -> Dict[str, Dict[str, Any]]:
    """
    Update multiple Jira issues with RCA content and optional labels.
    
    Args:
        updates: List of tuples (issue_key, rca_content, labels_list)
                 labels_list is a list of label strings (can be empty)
        append_mode: If True, append RCA to existing Latest Status
    
    Returns:
        Dictionary mapping issue_key to result dict:
        {
            "BCVE-5106": {
                "rca_success": True,
                "labels_added": ["xuyin_q1_rca", "high_priority"]
            }
        }
    
    Example:
        updates = [
            ("BCVE-5106", "RCA: Memory leak...", ["xuyin_q1_rca", "high_priority"]),
            ("BCVE-5107", "RCA: Config error...", []),  # No labels
        ]
        results = await service.update_jira_issues_with_labels_batch_async(updates)
    """
    try:
        self.logger.info(
            f"Starting batch update with labels for {len(updates)} issues"
        )
        
        results: Dict[str, Dict[str, Any]] = {}
        
        for issue_key, rca_content, labels in updates:
            result = {
                'rca_success': False,
                'labels_added': []
            }
            
            # Update RCA content
            try:
                rca_success = await self.update_jira_issue_latest_status_async(
                    issue_key=issue_key,
                    field_value=rca_content,
                    append_mode=append_mode
                )
                result['rca_success'] = rca_success
            except Exception as e:
                self.logger.error(f"Failed to update RCA for {issue_key}: {e}")
            
            # Add labels if provided
            if labels:
                try:
                    added_labels = await self.jira_update_service.add_labels_async(
                        issue_key=issue_key,
                        labels=labels
                    )
                    result['labels_added'] = added_labels
                except Exception as e:
                    self.logger.error(f"Failed to add labels for {issue_key}: {e}")
            
            results[issue_key] = result
        
        successful_rca = sum(1 for r in results.values() if r['rca_success'])
        total_labels_added = sum(len(r['labels_added']) for r in results.values())
        
        self.logger.info(
            f"Batch update completed: {successful_rca} RCAs, {total_labels_added} labels added"
        )
        
        return results
        
    except Exception as e:
        self.logger.error(f"Batch update with labels failed: {e}", exc_info=True)
        return {
            issue_key: {'rca_success': False, 'labels_added': []}
            for issue_key, _, _ in updates
        }
```


### 5.4 Jira Update Service Changes (`jira_update_service.py`)

#### Stub: New Method to Add Multiple Labels
```python
@async_circuit_breaker(jira_breaker)
@api_retry
async def add_labels_async(
    self,
    issue_key: str,
    labels: List[str]
) -> List[str]:
    """
    Add multiple labels to a Jira issue.
    
    The labels are added to the existing labels list (not replaced).
    Labels that already exist on the issue are skipped (idempotent).
    
    Args:
        issue_key: Jira issue key (e.g., 'BCVE-5106')
        labels: List of label strings to add (e.g., ['xuyin_q1_rca', 'high_priority'])
    
    Returns:
        List of labels that were actually added (excludes already-existing labels)
    
    Example:
        added = await jira_update_service.add_labels_async(
            issue_key="BCVE-5106",
            labels=["xuyin_q1_rca", "high_priority"]
        )
        # Returns: ["xuyin_q1_rca", "high_priority"] (or fewer if some already existed)
    """
    try:
        if not labels:
            self.logger.warning(f"Empty labels list provided for {issue_key}, skipping")
            return []
        
        # Filter out empty labels and strip whitespace
        labels = [label.strip() for label in labels if label and label.strip()]
        if not labels:
            return []
        
        self.logger.info(f"Adding labels {labels} to issue {issue_key}")
        
        # Get Jira client
        jira_client = self.get_jira_service()
        issue = jira_client.issue(issue_key)
        
        # Get current labels
        current_labels = set(issue.fields.labels or [])
        
        # Find labels that don't already exist
        new_labels = [label for label in labels if label not in current_labels]
        
        if not new_labels:
            self.logger.info(f"All labels already exist on {issue_key}")
            return []
        
        # Add new labels to existing labels
        updated_labels = list(current_labels) + new_labels
        
        # Update issue with new labels list
        update_async = sync_to_async(issue.update)
        await update_async(fields={'labels': updated_labels})
        
        self.logger.info(f"Successfully added labels {new_labels} to {issue_key}")
        return new_labels
        
    except Exception as e:
        self.logger.error(
            f"Failed to add labels {labels} to {issue_key}: {str(e)}",
            exc_info=True
        )
        return []


async def add_labels_batch_async(
    self,
    updates: List[Tuple[str, List[str]]]
) -> Dict[str, List[str]]:
    """
    Add labels to multiple Jira issues in batch.
    
    Args:
        updates: List of tuples (issue_key, labels_list)
    
    Returns:
        Dictionary mapping issue_key to list of labels actually added
    
    Example:
        updates = [
            ("BCVE-5106", ["xuyin_q1_rca", "high_priority"]),
            ("BCVE-5107", ["xuyin_q1_rca"]),
        ]
        results = await service.add_labels_batch_async(updates)
        # Returns: {"BCVE-5106": ["xuyin_q1_rca", "high_priority"], "BCVE-5107": ["xuyin_q1_rca"]}
    """
    try:
        self.logger.info(f"Starting batch labels addition for {len(updates)} issues")
        
        async def add_single(issue_key: str, labels: List[str]) -> Tuple[str, List[str]]:
            added = await self.add_labels_async(issue_key, labels)
            return (issue_key, added)
        
        tasks = [add_single(issue_key, labels) for issue_key, labels in updates]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        result_dict: Dict[str, List[str]] = {}
        for idx, result in enumerate(results):
            issue_key = updates[idx][0]
            if isinstance(result, Exception):
                self.logger.error(f"Exception adding labels to {issue_key}: {result}")
                result_dict[issue_key] = []
            else:
                result_dict[result[0]] = result[1]
        
        total_added = sum(len(labels) for labels in result_dict.values())
        self.logger.info(f"Batch labels addition: {total_added} labels added across {len(updates)} issues")
        
        return result_dict
        
    except Exception as e:
        self.logger.error(f"Batch labels addition failed: {e}", exc_info=True)
        return {issue_key: [] for issue_key, _ in updates}
```

---

## 6. Test Cases

### 6.1 Unit Tests for Labels Validation

```python
# qm_app/views/jira_views/tests/test_rca_labels_validation.py

import pytest
from rest_framework import serializers


class TestLabelsValidation:
    """Tests for labels validation in RCA update."""
    
    def test_valid_single_label(self):
        """Test valid single label."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer
        
        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'xuyin_q1_rca'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data['labels'] == 'xuyin_q1_rca'
    
    def test_valid_multiple_labels_comma_separated(self):
        """Test valid comma-separated labels."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer
        
        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'xuyin_q1_rca, high_priority, q1_2026'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
    
    def test_valid_labels_with_hyphen(self):
        """Test valid labels with hyphens."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer
        
        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'rca-2026-q1, feature-xyz'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
    
    def test_invalid_label_with_spaces_in_label(self):
        """Test invalid label with spaces within a label name."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer
        
        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'my label, valid_label'  # 'my label' is invalid
        }
        serializer = RCAUpdateItemSerializer(data=data)
        assert not serializer.is_valid()
        assert 'labels' in serializer.errors
    
    def test_invalid_label_with_special_chars(self):
        """Test invalid label with special characters."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer
        
        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'label@#$%, valid_label'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        assert not serializer.is_valid()
    
    def test_optional_labels_null(self):
        """Test labels is optional - null value."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer
        
        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': None
        }
        serializer = RCAUpdateItemSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
    
    def test_optional_labels_missing(self):
        """Test labels is optional - field not provided."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer
        
        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
    
    def test_labels_whitespace_trimmed(self):
        """Test whitespace around labels is trimmed."""
        from qm_app.views.rca_views.rca_automation_views import parse_labels
        
        result = parse_labels('  label1  ,  label2  ,  label3  ')
        assert result == ['label1', 'label2', 'label3']
    
    def test_empty_labels_ignored(self):
        """Test empty labels after split are ignored."""
        from qm_app.views.rca_views.rca_automation_views import parse_labels
        
        result = parse_labels('label1,,label2,,,label3')
        assert result == ['label1', 'label2', 'label3']
    
    def test_labels_max_length(self):
        """Test labels max length validation (1000 chars total)."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer
        
        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'a' * 1001  # Exceeds 1000 char limit
        }
        serializer = RCAUpdateItemSerializer(data=data)
        assert not serializer.is_valid()
```

### 6.2 Unit Tests for Jira Update Service

```python
# qm_app/services/jira_service/tests/test_jira_add_labels.py

import pytest
from unittest.mock import MagicMock, AsyncMock, patch


class TestJiraAddLabels:
    """Tests for adding labels to Jira issues."""
    
    @pytest.fixture
    def jira_update_service(self):
        """Create JiraUpdateService instance with mocked Jira client."""
        from qm_app.services.jira_service.jira_update_service import JiraUpdateService
        
        service = JiraUpdateService()
        service.get_jira_service = MagicMock()
        return service
    
    @pytest.mark.asyncio
    async def test_add_multiple_labels_success(self, jira_update_service):
        """Test successfully adding multiple labels to an issue."""
        # Mock issue with no existing labels
        mock_issue = MagicMock()
        mock_issue.fields.labels = []
        mock_issue.update = MagicMock()
        
        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue
        
        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock()
            
            result = await jira_update_service.add_labels_async(
                issue_key='BCVE-5106',
                labels=['xuyin_q1_rca', 'high_priority']
            )
        
        assert result == ['xuyin_q1_rca', 'high_priority']
    
    @pytest.mark.asyncio
    async def test_add_labels_some_already_exist(self, jira_update_service):
        """Test adding labels when some already exist."""
        # Mock issue with existing label
        mock_issue = MagicMock()
        mock_issue.fields.labels = ['xuyin_q1_rca', 'other_label']
        mock_issue.update = MagicMock()
        
        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue
        
        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock()
            
            result = await jira_update_service.add_labels_async(
                issue_key='BCVE-5106',
                labels=['xuyin_q1_rca', 'high_priority']  # xuyin_q1_rca already exists
            )
        
        # Should only return the newly added label
        assert result == ['high_priority']
    
    @pytest.mark.asyncio
    async def test_add_labels_all_already_exist(self, jira_update_service):
        """Test adding labels that all already exist."""
        # Mock issue with existing labels
        mock_issue = MagicMock()
        mock_issue.fields.labels = ['xuyin_q1_rca', 'high_priority']
        
        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue
        
        result = await jira_update_service.add_labels_async(
            issue_key='BCVE-5106',
            labels=['xuyin_q1_rca', 'high_priority']
        )
        
        # Should return empty list (no new labels added)
        assert result == []
    
    @pytest.mark.asyncio
    async def test_add_labels_empty_list(self, jira_update_service):
        """Test adding empty labels list returns empty list."""
        result = await jira_update_service.add_labels_async(
            issue_key='BCVE-5106',
            labels=[]
        )
        
        assert result == []
    
    @pytest.mark.asyncio
    async def test_add_labels_preserves_existing(self, jira_update_service):
        """Test adding labels preserves existing labels."""
        # Mock issue with existing labels
        mock_issue = MagicMock()
        mock_issue.fields.labels = ['existing_label_1', 'existing_label_2']
        mock_issue.update = MagicMock()
        
        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue
        
        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_update = AsyncMock()
            mock_sync.return_value = mock_update
            
            await jira_update_service.add_labels_async(
                issue_key='BCVE-5106',
                labels=['new_label_1', 'new_label_2']
            )
            
            # Verify the update was called with all labels
            mock_update.assert_called_once()
            call_kwargs = mock_update.call_args[1]
            labels = call_kwargs['fields']['labels']
            assert 'existing_label_1' in labels
            assert 'existing_label_2' in labels
            assert 'new_label_1' in labels
            assert 'new_label_2' in labels
    
    @pytest.mark.asyncio
    async def test_add_labels_jira_error(self, jira_update_service):
        """Test handling Jira API error."""
        jira_update_service.get_jira_service.return_value.issue.side_effect = Exception("Jira error")
        
        result = await jira_update_service.add_labels_async(
            issue_key='BCVE-5106',
            labels=['xuyin_q1_rca', 'high_priority']
        )
        
        assert result == []
```

### 6.3 Integration Tests

```python
# qm_app/services/rca_automation_service/tests/test_rca_update_with_labels_integration.py

import pytest
from django.test import TestCase, Client
from unittest.mock import patch, MagicMock, AsyncMock
import json


class TestRCAUpdateWithLabelsAPI(TestCase):
    """Integration tests for RCA update API with labels."""
    
    def setUp(self):
        self.client = Client()
        self.url = '/api/jira/rca/update/'
    
    @patch('qm_app.views.rca_views.rca_automation_views.RCAAutomationService')
    def test_update_rca_with_single_label(self, mock_service_class):
        """Test updating RCA with a single label via API."""
        # Setup mock
        mock_service = MagicMock()
        mock_service.update_jira_issues_with_labels_batch_async = AsyncMock(
            return_value={
                'BCVE-5106': {'rca_success': True, 'labels_added': ['xuyin_q1_rca']}
            }
        )
        mock_service_class.return_value = mock_service
        
        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA: Root cause identified',
                    'labels': 'xuyin_q1_rca'
                }
            ]
        }
        
        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['updated_count'], 1)
        self.assertEqual(data['results'][0]['labels_added'], ['xuyin_q1_rca'])
    
    @patch('qm_app.views.rca_views.rca_automation_views.RCAAutomationService')
    def test_update_rca_with_multiple_labels(self, mock_service_class):
        """Test updating RCA with multiple comma-separated labels via API."""
        mock_service = MagicMock()
        mock_service.update_jira_issues_with_labels_batch_async = AsyncMock(
            return_value={
                'BCVE-5106': {'rca_success': True, 'labels_added': ['xuyin_q1_rca', 'high_priority']}
            }
        )
        mock_service_class.return_value = mock_service
        
        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA: Root cause identified',
                    'labels': 'xuyin_q1_rca, high_priority'
                }
            ]
        }
        
        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['results'][0]['labels_added'], ['xuyin_q1_rca', 'high_priority'])
    
    @patch('qm_app.views.rca_views.rca_automation_views.RCAAutomationService')
    def test_update_rca_without_labels(self, mock_service_class):
        """Test updating RCA without labels (backward compatibility)."""
        mock_service = MagicMock()
        mock_service.update_jira_issues_with_labels_batch_async = AsyncMock(
            return_value={
                'BCVE-5106': {'rca_success': True, 'labels_added': []}
            }
        )
        mock_service_class.return_value = mock_service
        
        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA: Root cause identified'
                }
            ]
        }
        
        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
    
    @patch('qm_app.views.rca_views.rca_automation_views.RCAAutomationService')
    def test_update_rca_with_global_labels(self, mock_service_class):
        """Test updating multiple RCAs with global labels."""
        mock_service = MagicMock()
        mock_service.update_jira_issues_with_labels_batch_async = AsyncMock(
            return_value={
                'BCVE-5106': {'rca_success': True, 'labels_added': ['xuyin_q1_rca', 'batch_rca']},
                'BCVE-5107': {'rca_success': True, 'labels_added': ['xuyin_q1_rca', 'batch_rca']}
            }
        )
        mock_service_class.return_value = mock_service
        
        payload = {
            'updates': [
                {'issue_key': 'BCVE-5106', 'rca_content': 'RCA 1'},
                {'issue_key': 'BCVE-5107', 'rca_content': 'RCA 2'}
            ],
            'labels': 'xuyin_q1_rca, batch_rca'  # Global labels
        }
        
        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['updated_count'], 2)
    
    def test_update_rca_invalid_label_in_list(self):
        """Test validation error for invalid label in comma-separated list."""
        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA content',
                    'labels': 'valid_label, invalid label with spaces, another_valid'
                }
            ]
        }
        
        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('error', data)
```

---

## 7. Implementation Checklist

### Phase 1: Backend (Service Layer)
- [x] Add `add_labels_async()` method to `JiraUpdateService`
- [x] Add `add_labels_batch_async()` method to `JiraUpdateService`
- [x] Add `update_jira_issues_with_labels_batch_async()` to `RCAAutomationService`
- [x] Add `parse_labels()` helper function for comma-separated parsing
- [x] Write unit tests for `add_labels_async()`
- [x] Write unit tests for `parse_labels()` and `validate_single_label()`

### Phase 2: Backend (API Layer)
- [x] Update `RCAUpdateItemSerializer` with optional `labels` field (comma-separated)
- [x] Update `UpdateJiraIssuesSerializer` with optional global `labels` field
- [x] Update `update_jira_issues()` view to handle labels with parsing
- [x] Write integration tests for API 

### Phase 3: Frontend
- [x] Add labels input field to `customer_defects.html`
- [x] Update `reset()` method in `rca-modal.js`
- [x] Update `getEditedRcaData()` method in `rca-modal.js`
- [x] Update `saveRcaToJira()` method in `main.js`
- [x] Update `updateJiraRca()` method in `customer-defect-api.js`

### Phase 4: Documentation & Testing
- [ ] Update `CUSTOMER_DEFECTS_WORKFLOW.md`
- [ ] Execute unit tests for labels validation
- [ ] Execute unit tests for Jira service labels functionality  
- [ ] Execute integration tests for API endpoint
- [ ] Perform end-to-end testing in development environment
- [ ] Manual testing with real Jira issues
- [ ] Code review

---

## 10. Testing Methodology

This section provides comprehensive testing procedures for verifying the RCA Update with Labels feature.

### 10.1 Unit Testing

#### 10.1.1 Labels Validation Tests

**Test File**: `qm_app/views/jira_views/tests/test_rca_labels_validation.py`

**Run Command**:
```bash
# Run all labels validation tests
pytest qm_app/views/jira_views/tests/test_rca_labels_validation.py -v

# Run specific test class
pytest qm_app/views/jira_views/tests/test_rca_labels_validation.py::TestLabelsValidation -v

# Run with coverage
pytest qm_app/views/jira_views/tests/test_rca_labels_validation.py --cov=qm_app.views.rca_views.rca_automation_views --cov-report=term-missing
```

**Test Cases Coverage**:
| Test Case | Description | Expected Result |
|-----------|-------------|-----------------|
| `test_valid_single_label` | Single valid label | Serializer validates successfully |
| `test_valid_multiple_labels_comma_separated` | Multiple comma-separated labels | Serializer validates successfully |
| `test_valid_labels_with_hyphen` | Labels containing hyphens | Serializer validates successfully |
| `test_invalid_label_with_spaces_in_label` | Label with internal spaces | Validation error |
| `test_invalid_label_with_special_chars` | Label with @#$% characters | Validation error |
| `test_optional_labels_null` | Null labels value | Serializer validates successfully |
| `test_optional_labels_missing` | Labels field omitted | Serializer validates successfully |
| `test_labels_whitespace_trimmed` | Extra whitespace around labels | Whitespace trimmed correctly |
| `test_empty_labels_ignored` | Empty labels in comma string | Empty labels filtered out |
| `test_labels_max_length` | Labels exceeding 1000 chars | Validation error |

#### 10.1.2 Jira Update Service Tests

**Test File**: `qm_app/services/jira_service/tests/test_jira_add_labels.py`

**Run Command**:
```bash
# Run all Jira add labels tests
pytest qm_app/services/jira_service/tests/test_jira_add_labels.py -v

# Run async tests with asyncio mode
pytest qm_app/services/jira_service/tests/test_jira_add_labels.py -v --asyncio-mode=auto

# Run with coverage
pytest qm_app/services/jira_service/tests/test_jira_add_labels.py --cov=qm_app.services.jira_service.jira_update_service --cov-report=term-missing
```

**Test Cases Coverage**:
| Test Case | Description | Expected Result |
|-----------|-------------|-----------------|
| `test_add_multiple_labels_success` | Add multiple labels to empty issue | All labels added successfully |
| `test_add_labels_some_already_exist` | Add labels when some exist | Only new labels added |
| `test_add_labels_all_already_exist` | Add labels that all exist | Empty list returned (no-op) |
| `test_add_labels_empty_list` | Provide empty labels list | Empty list returned |
| `test_add_labels_preserves_existing` | Add labels to issue with labels | Existing labels preserved |
| `test_add_labels_jira_error` | Jira API error handling | Empty list returned, error logged |

#### 10.1.3 Parse Labels Helper Tests

**Test File**: Include in `test_rca_labels_validation.py`

**Run Command**:
```bash
# Run parse_labels tests specifically
pytest qm_app/views/jira_views/tests/test_rca_labels_validation.py -k "parse" -v
```

**Test Cases for `parse_labels()` function**:
```python
# Example test data for parse_labels()
| Input | Expected Output |
|-------|-----------------|
| "label1, label2, label3" | ["label1", "label2", "label3"] |
| "  label1  ,  label2  " | ["label1", "label2"] |
| "label1,,label2,,,label3" | ["label1", "label2", "label3"] |
| "single_label" | ["single_label"] |
| "" | [] |
| None | [] |
| "  " | [] |
```

### 10.2 Integration Testing

#### 10.2.1 API Integration Tests

**Test File**: `qm_app/services/rca_automation_service/tests/test_rca_update_with_labels_integration.py`

**Run Command**:
```bash
# Run all integration tests
pytest qm_app/services/rca_automation_service/tests/test_rca_update_with_labels_integration.py -v

# Run with Django test runner
python manage.py test qm_app.services.rca_automation_service.tests.test_rca_update_with_labels_integration

# Run specific test
pytest qm_app/services/rca_automation_service/tests/test_rca_update_with_labels_integration.py::TestRCAUpdateWithLabelsAPI::test_update_rca_with_single_label -v
```

**API Test Scenarios**:
| Scenario | Payload | Expected Status | Expected Response |
|----------|---------|-----------------|-------------------|
| Single RCA with single label | `{"updates": [{"issue_key": "X", "rca_content": "Y", "labels": "label1"}]}` | 200 | `labels_added: ["label1"]` |
| Single RCA with multiple labels | `{"updates": [{"issue_key": "X", "rca_content": "Y", "labels": "label1, label2"}]}` | 200 | `labels_added: ["label1", "label2"]` |
| Batch RCA with global labels | `{"updates": [...], "labels": "global_label"}` | 200 | All issues get global labels |
| RCA without labels (backward compat) | `{"updates": [{"issue_key": "X", "rca_content": "Y"}]}` | 200 | `labels_added: []` |
| Invalid label format | `{"updates": [{"issue_key": "X", "rca_content": "Y", "labels": "my label"}]}` | 400 | Validation error |
| Item-level overrides global | `{"updates": [{"issue_key": "X", "rca_content": "Y", "labels": "item_label"}], "labels": "global_label"}` | 200 | `labels_added: ["item_label"]` |

### 10.3 End-to-End Testing

#### 10.3.1 E2E Test Scenarios

**Prerequisites**:
- Development server running (`python manage.py runserver`)
- Valid Jira credentials configured in environment
- Test Jira issues available (use sandbox/test project)

**Test Procedure**:

##### Scenario 1: Single RCA Update with Labels
```
1. Navigate to Customer Defects page
2. Select a single Jira issue with existing RCA
3. Click "Edit RCA" to open the RCA modal
4. Enter/modify RCA content in the text area
5. In the "Labels (Optional)" field, enter: `test_rca_label`
6. Click "Update Jira"
7. Verify success toast notification
8. Open Jira issue in browser → Verify:
   - RCA content added to Latest Status field
   - Label "test_rca_label" added to issue labels
```

##### Scenario 2: Multiple Labels (Comma-Separated)
```
1. Navigate to Customer Defects page
2. Select a Jira issue
3. Open RCA modal
4. Enter labels: `rca_q1, high_priority, team_alpha`
5. Click "Update Jira"
6. Verify in Jira:
   - All three labels are added
   - Existing labels are preserved
```

##### Scenario 3: Batch Update with Global Labels
```
1. Navigate to Customer Defects page
2. Select multiple Jira issues (checkbox selection)
3. Click "Batch Update RCA"
4. Enter RCA content that applies to all
5. Enter labels: `batch_rca, q1_2026`
6. Click "Update All"
7. Verify all issues have both labels added
```

##### Scenario 4: Backward Compatibility (No Labels)
```
1. Navigate to Customer Defects page
2. Select a Jira issue
3. Open RCA modal
4. Enter RCA content but leave Labels field empty
5. Click "Update Jira"
6. Verify:
   - RCA content is updated
   - No new labels are added
   - Existing labels are NOT removed
```

##### Scenario 5: Invalid Label Validation
```
1. Navigate to Customer Defects page
2. Select a Jira issue
3. Open RCA modal
4. Enter invalid labels: `my label with spaces`
5. Attempt to submit
6. Verify:
   - Validation error is shown
   - Request is not sent to server
   - User is prompted to fix the input
```

#### 10.3.2 Browser Testing Matrix

| Browser | Version | OS | Status |
|---------|---------|-----|--------|
| Chrome | Latest | macOS | [ ] Pass |
| Chrome | Latest | Windows | [ ] Pass |
| Firefox | Latest | macOS | [ ] Pass |
| Safari | Latest | macOS | [ ] Pass |
| Edge | Latest | Windows | [ ] Pass |

### 10.4 Manual Testing Checklist

#### 10.4.1 Frontend Verification
- [ ] Labels input field is visible in RCA modal
- [ ] Placeholder text is displayed: "e.g., xuyin_q1_rca, high_priority, q1_2026"
- [ ] Helper text explains label format requirements
- [ ] Labels field is cleared when modal is reset
- [ ] Labels value is captured correctly in `getEditedRcaData()`
- [ ] Labels are included in API request payload
- [ ] Success response shows `labels_added` count

#### 10.4.2 Backend Verification  
- [ ] API accepts requests with `labels` field at item level
- [ ] API accepts requests with `labels` field at global level
- [ ] Item-level labels override global labels
- [ ] Empty/null labels are handled gracefully
- [ ] Invalid labels return 400 with clear error message
- [ ] Labels are parsed correctly (comma-separated, trimmed)
- [ ] Labels are added to Jira (not replaced)
- [ ] Existing labels are preserved
- [ ] Duplicate labels are not added again

#### 10.4.3 Error Handling Verification
- [ ] Jira API error returns graceful response
- [ ] Partial success (some issues updated, some failed) is reported correctly
- [ ] Invalid label characters are rejected with specific error message
- [ ] Network timeout is handled with user-friendly message

### 10.5 Test Data Examples

#### 10.5.1 Sample API Requests

**Request 1: Single Issue with Single Label**
```json
POST /api/jira/rca/update/
{
    "updates": [
        {
            "issue_key": "BCVE-5106",
            "rca_content": "RCA: Root cause identified as memory leak in module X. Fix applied in commit abc123.",
            "labels": "xuyin_q1_rca"
        }
    ]
}
```

**Request 2: Single Issue with Multiple Labels**
```json
POST /api/jira/rca/update/
{
    "updates": [
        {
            "issue_key": "BCVE-5106",
            "rca_content": "RCA: Configuration issue resolved.",
            "labels": "xuyin_q1_rca, high_priority, memory_issue"
        }
    ]
}
```

**Request 3: Batch Update with Global Labels**
```json
POST /api/jira/rca/update/
{
    "updates": [
        {"issue_key": "BCVE-5106", "rca_content": "RCA 1: Issue identified"},
        {"issue_key": "BCVE-5107", "rca_content": "RCA 2: Issue identified"},
        {"issue_key": "BCVE-5108", "rca_content": "RCA 3: Issue identified"}
    ],
    "labels": "batch_rca, q1_2026_cleanup"
}
```

**Request 4: Mixed (Item + Global Labels)**
```json
POST /api/jira/rca/update/
{
    "updates": [
        {
            "issue_key": "BCVE-5106",
            "rca_content": "RCA 1",
            "labels": "special_case"  // This issue gets special_case, not global
        },
        {
            "issue_key": "BCVE-5107",
            "rca_content": "RCA 2"
            // This issue gets global labels
        }
    ],
    "labels": "batch_rca"
}
```

#### 10.5.2 Sample API Responses

**Success Response**:
```json
{
    "success": true,
    "updated_count": 2,
    "failed_count": 0,
    "results": [
        {
            "issue_key": "BCVE-5106",
            "success": true,
            "labels_added": ["xuyin_q1_rca", "high_priority"]
        },
        {
            "issue_key": "BCVE-5107",
            "success": true,
            "labels_added": ["xuyin_q1_rca"]
        }
    ]
}
```

**Partial Success Response**:
```json
{
    "success": true,
    "updated_count": 1,
    "failed_count": 1,
    "results": [
        {
            "issue_key": "BCVE-5106",
            "success": true,
            "labels_added": ["xuyin_q1_rca"]
        },
        {
            "issue_key": "INVALID-999",
            "success": false,
            "labels_added": []
        }
    ]
}
```

**Validation Error Response**:
```json
{
    "success": false,
    "error": "Validation error",
    "details": {
        "updates": [
            {
                "labels": [
                    "Invalid labels: ['my label']. Each label must contain only letters, numbers, underscores, or hyphens"
                ]
            }
        ]
    }
}
```

### 10.6 Running All Tests

**Run Complete Test Suite for Labels Feature**:
```bash
# All unit tests
source .venv/bin/activate
pytest qm_app/views/jira_views/tests/test_rca_labels_validation.py -v
pytest qm_app/services/jira_service/tests/test_jira_add_labels.py -v

# All integration tests
pytest qm_app/services/rca_automation_service/tests/test_rca_update_with_labels_integration.py -v

# Combined with coverage
pytest qm_app/views/jira_views/tests/test_rca_labels_validation.py \
       qm_app/services/jira_service/tests/test_jira_add_labels.py \
       qm_app/services/rca_automation_service/tests/test_rca_update_with_labels_integration.py \
       --cov=qm_app.views.rca_views.rca_automation_views \
       --cov=qm_app.services.jira_service.jira_update_service \
       --cov-report=html

# Open coverage report
open htmlcov/index.html
```

**Expected Test Results**:
- Unit Tests: 15+ test cases, all passing
- Integration Tests: 6+ test cases, all passing
- Coverage Target: >80% for modified files

---

## 11. Rollback Plan

If issues are found after deployment:

1. **Immediate Rollback**: Revert frontend changes to remove labels input field
2. **Backend**: Labels fields are optional with defaults, so existing API calls continue to work
3. **No database changes required** - this feature doesn't modify database schema

---

## 12. Approval

| Reviewer | Status | Date | Comments |
|----------|--------|------|----------|
| [Your Name] | PENDING | - | - |

---

**Please review and approve this design before implementation proceeds.**
