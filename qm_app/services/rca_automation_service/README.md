# RSA Automation Service

Automated Root Cause Analysis (RCA) generation for Jira customer defects using LLM capabilities.

## Overview

The RSA Automation Service automates the process of generating RCA content for Jira issues by:
1. Analyzing Jira issue descriptions and comments
2. Extracting and summarizing related GitHub pull requests
3. Using LLM to generate concise, professional RCA statements
4. Supporting both single and batch processing with progress tracking

## Quick Links

- **[Design Document](./docs/design_doc.md)** - Complete technical design and implementation guide
- **[Data Models](./models/rsa_models.py)** - Data structures used by the service

## Features

### Core Capabilities
- ✅ **Single Issue Processing**: Generate RCA for individual issues
- ✅ **Batch Processing**: Process multiple issues concurrently with progress tracking
- ✅ **GitHub PR Integration**: Extract and summarize PRs mentioned in Jira comments
- ✅ **LLM-Powered Analysis**: Use Azure OpenAI to generate high-quality RCA content
- ✅ **User Review & Edit**: Allow users to review and modify generated content before updating Jira
- ✅ **Error Handling**: Comprehensive error handling with retry logic

### UI Integration
- Checkbox-based multi-selection in "Requires RCA" tab
- "Update" button for single issue processing
- "Update All" button for batch processing
- Real-time progress tracking for batch operations
- Pop-up editor for content review and modification

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  Customer Defects UI                        │
│  - Multi-selection checkboxes                               │
│  - Single & Batch update buttons                            │
│  - Progress tracking & Pop-up editor                        │
└────────────┬────────────────────────────────────────────────┘
             │
┌────────────▼─────────────────────────────────────────────────┐
│            RSA Automation Service                            │
│                                                               │
│  • generate_rsa_for_issue_async(issue_key)                  │
│  • generate_rsa_for_issues_async(issue_keys)                │
│  • update_jira_issue_status_async(issue_key, rca_content)   │
└────────────┬─────────────────────────────────────────────────┘
             │
     ┌───────┴───────┬────────────┬───────────┐
     │               │            │           │
┌────▼──────┐  ┌────▼────┐  ┌───▼──────┐  ┌─▼──────────┐
│   Jira    │  │ GitHub  │  │   LLM    │  │  Prompt    │
│  Service  │  │ Service │  │ Service  │  │  Template  │
└───────────┘  └─────────┘  └──────────┘  └────────────┘
```

## Directory Structure

```
rsa_automation_service/
├── README.md                    # This file
├── docs/
│   └── design_doc.md           # Complete design document
├── models/
│   ├── __init__.py
│   └── rsa_models.py           # Data models
├── tests/                       # Test files (to be created)
│   ├── __init__.py
│   ├── test_rsa_automation_service.py
│   └── test_rsa_integration.py
└── rsa_automation_service.py   # Main service implementation (to be created)
```

## Data Models

### Core Models

#### `RSAGenerationResult`
Result of RCA generation for a single issue.

```python
@dataclass
class RSAGenerationResult:
    issue_key: str
    success: bool
    rca_content: Optional[str]
    pr_urls: List[str]
    processing_time_seconds: float
    error_message: Optional[str]
    timestamp: datetime
```

#### `RSABatchResult`
Result of batch RCA generation.

```python
@dataclass
class RSABatchResult:
    total_issues: int
    successful_count: int
    failed_count: int
    results: List[RSAGenerationResult]
    processing_time_seconds: float
    error_message: Optional[str]
```

#### `GitHubPRSummary`
Summary of a GitHub Pull Request.

```python
@dataclass
class GitHubPRSummary:
    url: str
    title: Optional[str]
    summary: Optional[str]
    files_changed: int
    additions: int
    deletions: int
    success: bool
    error_message: Optional[str]
```

#### `JiraIssueSummary`
Summary of Jira issue content.

```python
@dataclass
class JiraIssueSummary:
    summary: str
    description_summary: Optional[str]
    comment_count: int
    success: bool
    error_message: Optional[str]
```

## API Endpoints

### Generate RCA (Single Issue)
```http
POST /api/jira/rsa/generate/
Content-Type: application/json

{
    "issue_key": "BCVE-5106"
}
```

**Response:**
```json
{
    "success": true,
    "issue_key": "BCVE-5106",
    "rca_content": "RCA: this defect is not regression but functionality missing case...",
    "pr_urls": ["https://github.com/..."],
    "processing_time_seconds": 3.5
}
```

### Generate RCA (Batch)
```http
POST /api/jira/rsa/generate-batch/
Content-Type: application/json

{
    "issue_keys": ["BCVE-5106", "BCED-1559", ...]
}
```

**Response:**
```json
{
    "success": true,
    "task_id": "uuid",
    "status": "started",
    "message": "Processing started",
    "total_issues": 10
}
```

### Check Batch Status
```http
GET /api/jira/rsa/batch-status/{task_id}/
```

**Response:**
```json
{
    "success": true,
    "status": "running",
    "progress": 50,
    "message": "Processing BCVE-5106 (5/10)",
    "result": {...}  // Only when completed
}
```

### Update Jira Issues
```http
POST /api/jira/rsa/update/
Content-Type: application/json

{
    "updates": [
        {
            "issue_key": "BCVE-5106",
            "rca_content": "RCA: ..."
        }
    ]
}
```

**Response:**
```json
{
    "success": true,
    "updated_count": 8,
    "failed_count": 2,
    "results": [...]
}
```

## Usage Examples

### Python Service Usage

```python
from qm_app.services.rsa_automation_service.rsa_automation_service import RSAAutomationService

# Initialize service
rsa_service = RSAAutomationService()

# Generate RCA for single issue
result = await rsa_service.generate_rsa_for_issue_async('BCVE-5106')
if result.success:
    print(f"Generated RCA: {result.rca_content}")
else:
    print(f"Error: {result.error_message}")

# Generate RCA for multiple issues
issue_keys = ['BCVE-1', 'BCVE-2', 'BCVE-3']

def progress_callback(processed, total, current_key):
    print(f"Processing {current_key} ({processed}/{total})")

batch_result = await rsa_service.generate_rsa_for_issues_async(
    issue_keys,
    progress_callback=progress_callback
)

print(f"Batch complete: {batch_result.successful_count} successful, {batch_result.failed_count} failed")

# Update Jira issue with RCA
success = await rsa_service.update_jira_issue_status_async(
    'BCVE-5106',
    'RCA: this defect is not regression...'
)
```

### JavaScript Frontend Usage

```javascript
// Generate RCA for single issue
async function generateRcaSingle(issueKey) {
    const response = await fetch('/api/jira/rsa/generate/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCSRFToken()
        },
        body: JSON.stringify({ issue_key: issueKey })
    });
    
    const data = await response.json();
    if (data.success) {
        showRcaEditor(data.rca_content);
    }
}

// Generate RCA for batch
async function generateRcaBatch(issueKeys) {
    const response = await fetch('/api/jira/rsa/generate-batch/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCSRFToken()
        },
        body: JSON.stringify({ issue_keys: issueKeys })
    });
    
    const data = await response.json();
    if (data.success) {
        pollBatchStatus(data.task_id);
    }
}

// Poll batch status
async function pollBatchStatus(taskId) {
    const response = await fetch(`/api/jira/rsa/batch-status/${taskId}/`);
    const data = await response.json();
    
    updateProgress(data.progress, data.message);
    
    if (data.status === 'completed') {
        displayBatchResults(data.result);
    } else if (data.status === 'running') {
        setTimeout(() => pollBatchStatus(taskId), 2000);
    }
}
```

## Configuration

Add to `quality_management/settings.py`:

```python
# RSA Automation Settings
RSA_AUTOMATION = {
    'LLM_MODEL': 'gpt-4',
    'LLM_TEMPERATURE': 0.2,
    'LLM_MAX_TOKENS': 500,
    'BATCH_SIZE': 5,
    'MAX_PR_FILES_TO_ANALYZE': 20,
    'MAX_COMMENTS_TO_ANALYZE': 10,
    'JIRA_RCA_FIELD': 'customfield_xxxxx',
    'GENERATION_TIMEOUT_SECONDS': 30,
    'BATCH_TIMEOUT_SECONDS': 300,
}
```

## Implementation Checklist

### Phase 1: Core Service (Week 1)
- [ ] Implement `RSAAutomationService` class
- [ ] Add GitHub PR extraction logic
- [ ] Implement PR summarization with LLM
- [ ] Implement Jira issue summarization
- [ ] Add RCA generation with LLM
- [ ] Create prompt templates
- [ ] Add unit tests

### Phase 2: API Layer (Week 2)
- [ ] Create `rsa_automation_views.py`
- [ ] Implement single RCA generation endpoint
- [ ] Implement batch RCA generation endpoint
- [ ] Implement batch status polling endpoint
- [ ] Implement Jira update endpoint
- [ ] Add URL configuration
- [ ] Add integration tests

### Phase 3: Frontend Integration (Week 2-3)
- [ ] Update customer defects HTML template
- [ ] Add checkboxes to "Requires RCA" tab
- [ ] Implement "Update" button for single issue
- [ ] Implement "Update All" button for batch
- [ ] Add RCA generation modal
- [ ] Implement progress tracking UI
- [ ] Add content editor functionality
- [ ] Add CSS styles

### Phase 4: Jira Integration (Week 3)
- [ ] Add `update_issue_field_async()` to JiraService
- [ ] Map RCA field in Jira
- [ ] Test field updates
- [ ] Add error handling

### Phase 5: Testing & Deployment (Week 4)
- [ ] Complete unit tests
- [ ] Complete integration tests
- [ ] User acceptance testing
- [ ] Documentation updates
- [ ] Deploy to staging
- [ ] Deploy to production

## Testing

### Run Unit Tests
```bash
python manage.py test qm_app.services.rsa_automation_service.tests.test_rsa_automation_service
```

### Run Integration Tests
```bash
python manage.py test qm_app.services.rsa_automation_service.tests.test_rsa_integration
```

## Dependencies

### Python Packages
- `langchain-openai`: LLM integration
- `PyGithub`: GitHub API client
- `jira`: Jira API client
- `asyncio`: Async processing
- `django`: Web framework
- `rest_framework`: API framework

### External Services
- **Azure OpenAI**: LLM for content generation
- **GitHub API**: PR data retrieval
- **Jira API**: Issue data and updates

## Monitoring

### Metrics to Track
- Number of RCA generations per day
- Success/failure rate
- Average processing time
- User edit rate (how often users modify generated content)
- Jira update success rate

### Logging
All operations are logged to `logs/jira_service.log` with appropriate log levels:
- `INFO`: Successful operations
- `WARNING`: Recoverable issues
- `ERROR`: Failed operations with stack traces

## Troubleshooting

### Common Issues

**Issue**: "Failed to generate RCA: Issue not found"
- **Solution**: Verify issue key exists in Jira and user has read permissions

**Issue**: "GitHub PR not found"
- **Solution**: Check GitHub token permissions and PR URL format

**Issue**: "LLM timeout"
- **Solution**: Increase `GENERATION_TIMEOUT_SECONDS` in settings

**Issue**: "Batch processing stuck"
- **Solution**: Check async job logs, verify Redis is running

## Future Enhancements

1. **Machine Learning Improvements**
   - Fine-tune LLM on historical RCA data
   - Learn from user edits to improve quality

2. **Additional Features**
   - Auto-detect related issues
   - Suggest preventive actions
   - Integration with Confluence for RCA documentation

3. **Performance Optimization**
   - Cache GitHub PR summaries
   - Parallel processing improvements
   - Real-time status updates via WebSocket

## Contributing

When contributing to this service:
1. Follow Django coding conventions (see `.cursor/rules/django-conventions.mdc`)
2. Keep Python files under 600 lines
3. Add comprehensive docstrings
4. Include unit tests for all new functionality
5. Update this README with any new features

## Support

For issues or questions:
- Check the [Design Document](./docs/design_doc.md) for detailed technical information
- Review logs in `logs/jira_service.log`
- Contact the QM App team

## License

Internal use only - MicroStrategy Quality Management Team

---

**Last Updated**: 2025-11-21  
**Version**: 1.0  
**Status**: Design Phase - Ready for Implementation

