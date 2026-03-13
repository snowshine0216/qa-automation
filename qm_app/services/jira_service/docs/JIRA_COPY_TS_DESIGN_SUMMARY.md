# Jira Copy Test Set - Celery Integration Design Summary

## Overview
This document summarizes the finalized design for refactoring the Jira copy test set feature to use Celery and copy descriptions in ADF format.

## Key Design Decisions

### 1. ✅ Celery Queue: `jira`
- **Reuses existing Jira queue** (same as `jira.summarize_activity`)
- All 4 tasks route to `jira` queue
- No new queue infrastructure needed

### 2. ✅ Task Granularity: 4 Separate Tasks

```
┌─────────────────────────────────────┐
│  copy_test_sets_task (Orchestrator) │
│  - Search for test sets             │
│  - Dispatch child tasks             │
└────────────┬────────────────────────┘
             │
             ▼
┌─────────────────────────────────────┐
│  create_test_set_copy_task          │
│  - Create test set with ADF desc    │
│  - Update story points              │
│  - Dispatch subtask/link tasks      │
└────────┬────────────────────────┬───┘
         │                        │
         ▼                        ▼
┌────────────────────┐  ┌────────────────────┐
│ create_test_set_   │  │ create_test_set_   │
│ subtasks_task      │  │ links_task         │
│ - Create subtasks  │  │ - Create links     │
└────────────────────┘  └────────────────────┘
```

**Benefits**:
- Subtasks and links run in parallel
- Finer-grained progress tracking
- Easier to debug/retry specific operations

### 3. ✅ Retry Strategy: Service-Level (Granular)

**NO retries at Celery task level**

Retries happen at `JiraOperationService` method level:
- ✅ `_create_test_set_copy_with_retry()` - 3 attempts
- ✅ `_update_story_points()` - 3 attempts  
- ✅ `_create_subtasks()` - 3 attempts per subtask
- ✅ `_create_groups_links()` - 3 attempts per link

**Celery tasks**:
- Call service methods
- Handle results (success/partial/failure)
- Update job status
- Dispatch child tasks
- **Do NOT retry themselves**

### 4. ✅ ADF Description Copying

Following pattern from `JIRA_INCLUDE_LATEST_STATUS_DESIGN.md`:

```python
# Extract ADF description
description_adf = _extract_description_adf(fields)
# Returns: {
#   'raw_adf': {...},  # Full ADF structure
#   'text': '...',     # Plain text
#   'type': 'doc',
#   'version': 1
# }

# Include in create fields
prepared_fields['description'] = description_adf['raw_adf']
```

### 5. ✅ No Result Storage
- Results are lightweight (test set keys + links)
- Job tracking database stores all information
- No MinIO storage needed

## Task Registration

**File**: `qm_app/tasks/jira_copy_tasks.py` (NEW)

```python
# 1. Orchestrator
@shared_task(bind=True, name='jira.copy_test_sets')
def copy_test_sets_task(self, job_id, target_version, sprint_mapping, criteria):
    """Search and dispatch copy tasks"""
    
# 2. Test Set Creation
@shared_task(bind=True, name='jira.create_test_set_copy')
def create_test_set_copy_task(self, job_id, test_set_key, target_version, sprint_mapping):
    """Create test set with ADF description"""
    
# 3. Subtask Creation
@shared_task(bind=True, name='jira.create_test_set_subtasks')
def create_test_set_subtasks_task(self, job_id, original_key, new_key, subtask_keys):
    """Create all subtasks for one test set"""
    
# 4. Link Creation
@shared_task(bind=True, name='jira.create_test_set_links')
def create_test_set_links_task(self, job_id, original_key, new_key, linked_issue_keys):
    """Create all groups links for one test set"""
```

**Celery Configuration** (`quality_management/celery.py`):
```python
app.autodiscover_tasks([
    # ... existing ...
    'qm_app.tasks.jira_copy_tasks',
])
```

**Settings** (`quality_management/settings.py`):
```python
CELERY_TASK_ROUTES = {
    # ... existing ...
    'jira.copy_test_sets': {'queue': 'jira'},
    'jira.create_test_set_copy': {'queue': 'jira'},
    'jira.create_test_set_subtasks': {'queue': 'jira'},
    'jira.create_test_set_links': {'queue': 'jira'},
}
```

## Implementation Phases

### Phase 1: Foundation (Day 1-2)
- Create `qm_app/tasks/jira_copy_tasks.py`
- Implement skeleton tasks
- Register in Celery
- Update settings

### Phase 2: ADF Description (Day 3-4)
- Implement `_extract_description_adf()`
- Update `JiraTestSetFields` model
- Add cache support

### Phase 3: Task Implementation (Day 5-7)
- Implement all 4 Celery tasks
- Service layer integration
- Job status updates

### Phase 4: Resilience & Observability (Day 8-9)
- Verify service-level retries
- Add structured logging
- Circuit breaker integration

### Phase 5: Testing (Day 10-12)
- Unit tests (8+ test cases)
- Integration tests
- Edge case testing

## Key Files to Modify

### New Files
- `qm_app/tasks/jira_copy_tasks.py` - Celery tasks
- `qm_app/tasks/tests/test_jira_copy_tasks.py` - Task tests
- `config/celery_config.yaml` - Configuration

### Modified Files
- `qm_app/services/jira_service/jira_operation_service.py` - ADF extraction
- `qm_app/services/jira_service/models/jira_data_model.py` - Model updates
- `qm_app/services/jira_service/jira_copy_ts.py` - Celery integration
- `quality_management/celery.py` - Task registration
- `quality_management/settings.py` - Task routes

## Testing Strategy

### Unit Tests (8 test cases)
1. Orchestrator task success
2. Orchestrator task empty search
3. Test set creation task success
4. Test set creation task failure
5. Subtask creation task success
6. Subtask creation task partial failure
7. Link creation task success
8. Link creation task partial failure

### Integration Tests (4 test cases)
1. End-to-end Celery copy workflow
2. Batch copy (20 test sets)
3. Cache hit scenario
4. Granular task execution verification

### Edge Cases (8 scenarios)
1. Empty description
2. Large description (>10KB)
3. Malformed ADF
4. No subtasks
5. No links
6. Subtask creation failure
7. Worker failure
8. Concurrent copies

## Success Criteria

✅ **Functional**
- Test sets copied via Celery
- ADF descriptions preserved
- Job tracking integrated
- Backward compatible

✅ **Performance**
- 50 test sets in < 10 minutes
- Individual test set < 2 minutes
- Cache hit rate > 70%

✅ **Resilience**
- Service-level retries work
- Partial failures tolerated
- Worker failures handled

✅ **Observability**
- All operations logged
- Task progress visible
- Errors traceable

## References
- Full TDD Plan: `JIRA_COPY_TS_CELERY_TDD_PLAN.md`
- ADF Design: `JIRA_INCLUDE_LATEST_STATUS_DESIGN.md`
- Existing Tasks: `qm_app/tasks/jira_activity_tasks.py`
