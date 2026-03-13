# RCA Automation Service - Implementation Guide

## Summary

This document provides a step-by-step guide to implementing the RCA (Root Cause Analysis) Automation Service based on the [Design Document](./design_doc.md).

## What Has Been Created

### 1. Documentation ✅
- **`docs/design_doc.md`**: Comprehensive design document with architecture, API specs, and code examples
- **`docs/implementation_guide.md`**: This file - implementation roadmap
- **`README.md`**: Service overview and quick reference guide

### 2. Data Models ✅
- **`models/rca_models.py`**: Complete data models including:
  - `RCAGenerationResult`: Single issue RCA result
  - `RcabatchResult`: Batch processing result
  - `GitHubPRSummary`: GitHub PR summary
  - `JiraIssueSummary`: Jira issue summary
  - Legacy models for backward compatibility

### 3. Package Structure ✅
- **`__init__.py`**: Package initialization with exports
- **`models/__init__.py`**: Models package initialization

## Implementation Roadmap

### Phase 1: Core Service Implementation (Week 1)

#### Step 1.1: Create Main Service File
**File**: `qm_app/services/rca_automation_service/rca_automation_service.py`

**Tasks**:
1. Copy the service implementation from the design document (Section 3.1)
2. Implement the `RCAAutomationService` class with methods:
   - `generate_rca_for_issue_async()`
   - `generate_rca_for_issues_async()`
   - `update_jira_issue_status_async()`
   - Helper methods for PR extraction, summarization, etc.

**Validation**:
```bash
# Test imports
python -c "from qm_app.services.rca_automation_service.rca_automation_service import RCAAutomationService; print('Success')"
```

#### Step 1.2: Create Prompt Templates
**File**: `qm_app/services/prompt_templates/prompt_template_files/rca_automation.yaml`

**Tasks**:
1. Copy the YAML content from design document (Section 7)
2. Create three prompt templates:
   - `github-pr-summary`
   - `jira-issue-summary`
   - `rca-generation`

**Validation**:
```python
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService

prompt = PromptTemplateService.load_prompt_template(
    prompt_file='rca_automation.yaml',
    template_name='github-pr-summary'
)
print("Prompt loaded successfully")
```

#### Step 1.3: Update JiraService
**File**: `qm_app/services/jira_service/jira_service.py`

**Tasks**:
1. Add `update_issue_field_async()` method (from design doc Section 4.1)
2. Map Jira RCA field ID in settings
3. Test field update functionality

**Code to Add**:
```python
async def update_issue_field_async(
    self,
    issue_key: str,
    field_name: str,
    field_value: str
) -> bool:
    # Implementation from design doc Section 4.1
    ...
```

**Validation**:
```python
from qm_app.services.jira_service.jira_service import JiraService

jira_service = JiraService()
# Test with a non-critical issue
# await jira_service.update_issue_field_async('TEST-1', 'RCA', 'Test RCA content')
```

### Phase 2: API Layer Implementation (Week 2)

#### Step 2.1: Create Views File
**File**: `qm_app/views/rca_views/rca_automation_views.py`

**Tasks**:
1. Create the `rca_views` directory: `mkdir -p qm_app/views/rca_views`
2. Create `__init__.py` in `rca_views`
3. Copy the views implementation from design document (Section 5.1)
4. Implement four API endpoints:
   - `generate_rca_single()`
   - `generate_rca_batch()`
   - `get_batch_status()`
   - `update_jira_issues()`

**Validation**:
```bash
# Test imports
python -c "from qm_app.views.rca_views.rca_automation_views import generate_rca_single; print('Success')"
```

#### Step 2.2: Create URL Configuration
**File**: `qm_app/urls/rca_automation_urls.py`

**Tasks**:
1. Copy URL configuration from design document (Section 5.2)
2. Define four URL patterns

**Code to Add**:
```python
from django.urls import path
from qm_app.views.rca_views import rca_automation_views

urlpatterns = [
    path('generate/', rca_automation_views.generate_rca_single, name='rca_generate_single'),
    path('generate-batch/', rca_automation_views.generate_rca_batch, name='rca_generate_batch'),
    path('batch-status/<str:task_id>/', rca_automation_views.get_batch_status, name='rca_batch_status'),
    path('update/', rca_automation_views.update_jira_issues, name='rca_update_jira'),
]
```

#### Step 2.3: Update Main URLs
**File**: `quality_management/urls.py`

**Tasks**:
1. Add RCA automation URLs to main urlpatterns

**Code to Add**:
```python
# Add to urlpatterns
path('api/jira/rca/', include('qm_app.urls.rca_automation_urls')),
```

**Validation**:
```bash
# Check URL routing
python manage.py show_urls | grep rca
```

### Phase 3: Frontend Integration (Week 2-3)

#### Step 3.1: Update Customer Defects HTML
**File**: `templates/jira/customer_defects.html`

**Tasks**:
1. Add checkbox column to "Requires RCA" tab table header
2. Add "Update All Selected" button above the table
3. Add RCA Generation Modal (copy from design doc Section 6.1)
4. Update table row generation to include checkbox for RCA issues

**Key Changes**:
- Line ~235: Add checkbox column header
- Line ~237: Add "Update All Selected" button
- After line ~307: Add RCA Generation Modal
- In `defectsTable-requires_rca` tbody: Add checkbox cells

#### Step 3.2: Update Customer Defects JavaScript
**File**: `static/jira/js/customer_defects.js`

**Tasks**:
1. Add to class initialization:
   - `this.selectedRcaIssues = new Set()`
   - `this.setupRcaEventListeners()`
2. Add new methods (copy from design doc Section 6.2):
   - `setupRcaEventListeners()`
   - `toggleRcaIssueSelection()`
   - `toggleSelectAllRca()`
   - `updateSelectedRcaCount()`
   - `generateRcaSingle()`
   - `updateAllRca()`
   - `pollBatchRcaStatus()`
   - `displayBatchRcaResults()`
   - `saveRcaToJira()`
3. Update `createDefectRow()` to add checkbox for RCA category

**Validation**:
- Open browser console
- Check for JavaScript errors
- Test checkbox functionality

#### Step 3.3: Update Customer Defects CSS
**File**: `static/jira/css/customer_defects.css`

**Tasks**:
1. Add RCA-specific styles (copy from design doc Section 6.3)

**Code to Add**:
```css
/* RCA Automation Styles */
.rca-checkbox {
    cursor: pointer;
}

#rcaProgressIndicator {
    min-height: 200px;
}

.batch-rca-content {
    font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
    font-size: 13px;
}
```

### Phase 4: Configuration & Settings (Week 3)

#### Step 4.1: Update Django Settings
**File**: `quality_management/settings.py`

**Tasks**:
1. Add RCA_AUTOMATION configuration dict
2. Map Jira RCA field ID (get from Jira admin)

**Code to Add**:
```python
# RCA Automation Settings
RCA_AUTOMATION = {
    'LLM_MODEL': 'gpt-4',
    'LLM_TEMPERATURE': 0.2,
    'LLM_MAX_TOKENS': 500,
    'BATCH_SIZE': 5,
    'MAX_PR_FILES_TO_ANALYZE': 20,
    'MAX_COMMENTS_TO_ANALYZE': 10,
    'JIRA_RCA_FIELD': 'customfield_xxxxx',  # Update with actual field ID
    'GENERATION_TIMEOUT_SECONDS': 30,
    'BATCH_TIMEOUT_SECONDS': 300,
}
```

**How to Find Jira Field ID**:
1. Go to Jira issue in browser
2. Open browser developer tools (F12)
3. Inspect RCA field
4. Look for `customfield_` ID in the HTML

### Phase 5: Testing (Week 3-4)

#### Step 5.1: Create Unit Tests
**File**: `qm_app/services/rca_automation_service/tests/test_rca_automation_service.py`

**Tasks**:
1. Create tests directory: `mkdir -p qm_app/services/rca_automation_service/tests`
2. Create `__init__.py`
3. Copy test implementation from design document (Section 8.1)

**Tests to Implement**:
- `test_generate_rca_for_issue_success()`
- `test_generate_rca_for_issues_batch()`
- `test_extract_github_prs_from_comments()`

**Run Tests**:
```bash
python manage.py test qm_app.services.rca_automation_service.tests.test_rca_automation_service
```

#### Step 5.2: Create Integration Tests
**File**: `qm_app/services/rca_automation_service/tests/test_rca_integration.py`

**Tasks**:
1. Copy integration test implementation from design document (Section 8.2)

**Tests to Implement**:
- `test_generate_rca_single_endpoint()`
- `test_generate_rca_batch_endpoint()`

**Run Tests**:
```bash
python manage.py test qm_app.services.rca_automation_service.tests.test_rca_integration
```

#### Step 5.3: Manual Testing Checklist

**Single Issue Flow**:
- [ ] Click "Update" button on single issue in Requires RCA tab
- [ ] Verify modal opens with progress indicator
- [ ] Verify RCA content is generated and displayed
- [ ] Edit the content in the text area
- [ ] Click "Update Jira" button
- [ ] Verify issue is updated in Jira
- [ ] Check logs for errors

**Batch Flow**:
- [ ] Select multiple issues via checkboxes
- [ ] Click "Update All Selected" button
- [ ] Verify modal opens with progress tracking
- [ ] Verify progress bar updates
- [ ] Verify all RCA contents are displayed
- [ ] Edit contents for multiple issues
- [ ] Click "Update All" button
- [ ] Verify all issues are updated in Jira
- [ ] Check logs for errors

**Error Handling**:
- [ ] Test with non-existent issue key
- [ ] Test with issue having no comments
- [ ] Test with invalid GitHub PR URL
- [ ] Test with LLM service down
- [ ] Verify error messages are user-friendly

### Phase 6: Deployment (Week 4)

#### Step 6.1: Deploy to Staging

**Commands**:
```bash
# 1. Pull latest code
git pull origin main

# 2. Install dependencies
pip install -r requirements.txt

# 3. Collect static files
python manage.py collectstatic --noinput

# 4. Restart services
systemctl restart qanalyst
```

**Validation**:
- [ ] Access staging URL
- [ ] Test single issue generation
- [ ] Test batch generation
- [ ] Check logs for errors

#### Step 6.2: Deploy to Production

**Pre-deployment Checklist**:
- [ ] All tests passing
- [ ] Code review completed
- [ ] Documentation updated
- [ ] Jira field mapping verified
- [ ] LLM service connectivity tested
- [ ] GitHub token permissions verified

**Deployment Commands**:
```bash
# 1. Create backup
python manage.py dumpdata > backup_$(date +%Y%m%d_%H%M%S).json

# 2. Pull latest code
git pull origin main

# 3. Install dependencies
pip install -r requirements.txt

# 4. Collect static files
python manage.py collectstatic --noinput

# 5. Restart services (no downtime)
systemctl reload qanalyst
```

**Post-deployment Validation**:
- [ ] Smoke test on production
- [ ] Monitor logs for 24 hours
- [ ] Check error rates
- [ ] Verify user access

## Quick Reference Commands

### Development
```bash
# Run development server
python manage.py runserver

# Run tests
python manage.py test qm_app.services.rca_automation_service

# Check code style
flake8 qm_app/services/rca_automation_service/

# View logs
tail -f logs/jira_service.log
```

### Debugging
```bash
# Test service initialization
python -c "from qm_app.services.rca_automation_service.rca_automation_service import RCAAutomationService; s = RCAAutomationService(); print('Success')"

# Test API endpoint
curl -X POST http://localhost:8000/api/jira/rca/generate/ \
  -H "Content-Type: application/json" \
  -d '{"issue_key": "BCVE-5106"}'

# Check URL routing
python manage.py show_urls | grep rca
```

### Monitoring
```bash
# Check service status
systemctl status qanalyst

# View recent errors
grep ERROR logs/jira_service.log | tail -50

# Monitor real-time logs
tail -f logs/jira_service.log | grep -i rca
```

## Troubleshooting Guide

### Issue: Import errors when running service
**Solution**:
1. Verify `__init__.py` files exist in all directories
2. Check Python path includes project root
3. Restart Django server

### Issue: API returns 404
**Solution**:
1. Verify URL patterns in `rca_automation_urls.py`
2. Check main `urls.py` includes RCA URLs
3. Run `python manage.py show_urls | grep rca`

### Issue: LLM timeout errors
**Solution**:
1. Increase `GENERATION_TIMEOUT_SECONDS` in settings
2. Check Azure OpenAI service status
3. Verify API key is valid

### Issue: GitHub PR not found
**Solution**:
1. Check GitHub token has PR read permissions
2. Verify PR URL format is correct
3. Test GitHub API directly: `curl -H "Authorization: token YOUR_TOKEN" https://api.github.com/repos/owner/repo/pulls/123`

### Issue: Jira field update fails
**Solution**:
1. Verify `JIRA_RCA_FIELD` setting has correct field ID
2. Check user has permission to edit the field
3. Test field update manually in Jira UI

## Success Criteria

The implementation is complete when:
- [ ] All unit tests pass
- [ ] All integration tests pass
- [ ] Single issue RCA generation works end-to-end
- [ ] Batch RCA generation works with progress tracking
- [ ] Users can edit generated content before updating Jira
- [ ] Jira issues are successfully updated with RCA content
- [ ] Error handling works for all failure scenarios
- [ ] UI is user-friendly and follows current design patterns
- [ ] Documentation is complete and accurate
- [ ] Code is modular (files <600 lines, no duplicated code)

## Next Steps After Implementation

1. **User Training**
   - Create user guide
   - Conduct training session
   - Create demo video

2. **Monitoring**
   - Set up dashboards for usage metrics
   - Configure alerts for error rates
   - Track user satisfaction

3. **Optimization**
   - Analyze performance metrics
   - Optimize slow operations
   - Cache frequently accessed data

4. **Future Enhancements**
   - Implement learning from user edits
   - Add auto-detection of related issues
   - Create Confluence integration

## Support

For questions or issues during implementation:
- Review the [Design Document](./design_doc.md) for detailed specifications
- Check the [README](../README.md) for usage examples
- Review existing similar services for patterns (e.g., `customer_defect_service`)
- Check Django and workspace rules in `.cursor/rules/`

---

**Document Version**: 1.0  
**Last Updated**: 2025-11-21  
**Status**: Ready for Implementation  
**Estimated Time**: 4 weeks with 1 developer

