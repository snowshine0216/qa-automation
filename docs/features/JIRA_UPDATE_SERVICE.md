# Jira Update Service

## Overview

The `JiraUpdateService` provides methods for updating Jira issue fields and adding comments to issues. It inherits from `JiraService` to access the Jira client and implements retry logic with exponential backoff for reliable operations.

**Key Features**:
- Update custom fields in Jira issues (single and batch)
- Add comments to Jira issues (single and batch)
- Automatic retry with exponential backoff using `tenacity`
- Parallel execution for batch operations using `asyncio.gather`
- Atlassian Document Format (ADF) transformation for rich text

**Location**: `qm_app/services/jira_service/jira_update_service.py`

## Field Update Functionality

### Single Field Update

Update a specific field in a single Jira issue with automatic retry.

**Method**: `update_issue_field_async(issue_key: str, field_name: str, field_value: str) -> bool`

**Parameters**:
- `issue_key`: Jira issue key (e.g., `'BCVE-5106'`)
- `field_name`: Field name or custom field ID (e.g., `'customfield_10050'`)
- `field_value`: Value to set in the field

**Returns**: `True` if successful, `False` otherwise

**Retry Logic**: 3 attempts with exponential backoff (4-15 seconds)

**Example**:
```python
from qm_app.services.jira_service.jira_update_service import JiraUpdateService
import asyncio

async def update_rca_field():
    service = JiraUpdateService()
    success = await service.update_issue_field_async(
        issue_key="BCVE-5106",
        field_name="customfield_10050",  # RCA field
        field_value="Root cause: Database connection timeout due to network latency"
    )
    print(f"Update successful: {success}")

asyncio.run(update_rca_field())
```

### Batch Field Update

Update the same field across multiple Jira issues in parallel.

**Method**: `update_issue_field_batch_async(updates: List[Tuple[str, str]], field_name: str) -> Dict[str, bool]`

**Parameters**:
- `updates`: List of tuples `[(issue_key, field_value), ...]`
- `field_name`: Field name or custom field ID to update

**Returns**: Dictionary mapping `issue_key` to success status

**Example**:
```python
async def batch_update_rca():
    service = JiraUpdateService()
    updates = [
        ("BCVE-5106", "Root cause identified: API timeout"),
        ("BCVE-5107", "Root cause identified: Memory leak in service"),
        ("BCVE-5108", "Root cause identified: Invalid configuration"),
    ]
    
    results = await service.update_issue_field_batch_async(
        updates=updates,
        field_name="customfield_10050"
    )
    
    # results = {"BCVE-5106": True, "BCVE-5107": True, "BCVE-5108": True}
    successful = sum(1 for success in results.values() if success)
    print(f"Updated {successful}/{len(results)} issues successfully")

asyncio.run(batch_update_rca())
```

## Comment Functionality

### Single Comment

Add a comment to a single Jira issue with automatic retry.

**Method**: `add_comment_async(issue_key: str, comment_body: str) -> bool`

**Parameters**:
- `issue_key`: Jira issue key (e.g., `'BCVE-5106'`)
- `comment_body`: Comment text to add

**Returns**: `True` if successful, `False` otherwise

**Retry Logic**: 3 attempts with exponential backoff (4-15 seconds)

**Example**:
```python
async def add_analysis_comment():
    service = JiraUpdateService()
    success = await service.add_comment_async(
        issue_key="BCVE-5106",
        comment_body="Analysis completed. Root cause has been identified and documented in the RCA field."
    )
    print(f"Comment added: {success}")

asyncio.run(add_analysis_comment())
```

### Batch Comments

Add comments to multiple Jira issues in parallel.

**Method**: `add_comment_batch_async(comments: List[Tuple[str, str]]) -> Dict[str, bool]`

**Parameters**:
- `comments`: List of tuples `[(issue_key, comment_body), ...]`

**Returns**: Dictionary mapping `issue_key` to success status

**Example**:
```python
async def batch_add_comments():
    service = JiraUpdateService()
    comments = [
        ("BCVE-5106", "Analysis complete. Issue has been resolved."),
        ("BCVE-5107", "Waiting for verification from QA team."),
        ("BCVE-5108", "Root cause identified. Fix deployed to staging."),
    ]
    
    results = await service.add_comment_batch_async(comments)
    
    # results = {"BCVE-5106": True, "BCVE-5107": True, "BCVE-5108": True}
    successful = sum(1 for success in results.values() if success)
    print(f"Added comments to {successful}/{len(results)} issues")

asyncio.run(batch_add_comments())
```

## Batch Comments API Endpoint

### Endpoint Details

**URL**: `POST /api/jira/comments/batch/`

**Authentication**: CSRF exempt (for API access)

**Content-Type**: `application/json`

### Request Format

```json
{
  "comments": [
    {
      "issue_key": "BCVE-5106",
      "comment_body": "Analysis complete for this issue"
    },
    {
      "issue_key": "BCVE-5107",
      "comment_body": "Issue has been resolved"
    }
  ]
}
```

``` bash
curl -X POST http://10.23.35.208:8070/api/jira/comments/batch/ \
  -H "Content-Type: application/json" \
  -d '{
    "comments": [
      {"issue_key": "BCVE-5106", "comment_body": "Test comment"},
      {"issue_key": "BCVE-5107","comment_body": "Issue has been resolved"
    }
    ]
  }'
```
**Validation Rules**:
- `comments`: Required, non-empty list (max 50 items)
- `issue_key`: Required, non-empty string in format `PROJECT-NUMBER`
- `comment_body`: Required, non-empty string

### Response Format

**Success (200 OK)**:
```json
{
  "success": true,
  "total": 2,
  "successful": 2,
  "failed": 0,
  "results": {
    "BCVE-5106": true,
    "BCVE-5107": true
  }
}
```

**Partial Success (200 OK)**:
```json
{
  "success": false,
  "total": 3,
  "successful": 2,
  "failed": 1,
  "results": {
    "BCVE-5106": true,
    "BCVE-5107": true,
    "BCVE-9999": false
  },
  "failed_issues": ["BCVE-9999"]
}
```

**Validation Error (400 Bad Request)**:
```json
{
  "error": "Validation failed",
  "details": {
    "comments": [
      "This field is required."
    ]
  }
}
```

**Server Error (500 Internal Server Error)**:
```json
{
  "error": "Failed to process batch comment request: <error message>"
}
```

### API Usage Example

**Using curl**:
```bash
curl -X POST http://localhost:8000/api/jira/comments/batch/ \
  -H "Content-Type: application/json" \
  -d '{
    "comments": [
      {"issue_key": "BCVE-5106", "comment_body": "Analysis complete"},
      {"issue_key": "BCVE-5107", "comment_body": "Issue resolved"}
    ]
  }'
```

**Using Python requests**:
```python
import requests

url = "http://localhost:8000/api/jira/comments/batch/"
payload = {
    "comments": [
        {"issue_key": "BCVE-5106", "comment_body": "Analysis complete"},
        {"issue_key": "BCVE-5107", "comment_body": "Issue resolved"}
    ]
}

response = requests.post(url, json=payload)
result = response.json()

print(f"Success: {result['success']}")
print(f"Successful: {result['successful']}/{result['total']}")
```

## Technical Details

### Atlassian Document Format (ADF)

Comments and field values are automatically transformed to Atlassian Document Format:

```python
{
    "type": "doc",
    "version": 1,
    "content": [
        {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "Your comment text here"}
            ]
        }
    ]
}
```

This transformation is handled automatically by the `transform_to_atlassian_document()` method.

### Retry Configuration

Both field update and comment methods use `@retry` decorator from `tenacity`:

```python
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
```

**Retry Behavior**:
- **Attempts**: 3 total attempts (1 initial + 2 retries)
- **Wait Strategy**: Exponential backoff
- **Wait Times**: 4s, 8s, 15s (capped at 15s)
- **Retries On**: All exceptions

### Async/Await Patterns

The service uses `sync_to_async` to call synchronous Jira client methods:

```python
# Get Jira client (synchronous)
jira_client = self.get_jira_service()
issue = jira_client.issue(issue_key)

# Convert synchronous method to async
add_comment_sync = sync_to_async(issue.add_comment)

# Call asynchronously
await add_comment_sync(body=comment_adf)
```

### Parallel Execution

Batch methods use `asyncio.gather` for parallel execution:

```python
tasks = [add_single(issue_key, comment_body) for issue_key, comment_body in comments]
results = await asyncio.gather(*tasks, return_exceptions=True)
```

**Benefits**:
- Processes multiple issues concurrently
- Significantly faster than sequential processing
- Handles individual failures gracefully

### Error Handling

**Service Layer**:
- Each method returns success/failure status
- Exceptions are caught and logged with full context
- Batch methods continue processing even if individual items fail

**API Layer**:
- Input validation using DRF serializers
- Proper HTTP status codes (400, 500)
- Detailed error messages in response

## Code Examples

### Combining Field Updates and Comments

```python
async def update_and_comment():
    service = JiraUpdateService()
    issue_key = "BCVE-5106"
    
    # Update RCA field
    rca_success = await service.update_issue_field_async(
        issue_key=issue_key,
        field_name="customfield_10050",
        field_value="Root cause: Database connection timeout"
    )
    
    # Add comment
    if rca_success:
        comment_success = await service.add_comment_async(
            issue_key=issue_key,
            comment_body="RCA field has been updated with root cause analysis."
        )
        print(f"Update and comment successful: {comment_success}")

asyncio.run(update_and_comment())
```

### Batch Processing with Error Handling

```python
async def batch_process_with_retry():
    service = JiraUpdateService()
    
    # Prepare batch data
    comments = [
        ("BCVE-5106", "Analysis complete"),
        ("BCVE-5107", "Issue resolved"),
        ("INVALID-KEY", "This will fail"),  # Invalid key
    ]
    
    # Process batch
    results = await service.add_comment_batch_async(comments)
    
    # Handle results
    successful_issues = [k for k, v in results.items() if v]
    failed_issues = [k for k, v in results.items() if not v]
    
    print(f"Successful: {successful_issues}")
    print(f"Failed: {failed_issues}")
    
    # Retry failed issues individually if needed
    for issue_key in failed_issues:
        print(f"Retrying {issue_key}...")
        # Custom retry logic here

asyncio.run(batch_process_with_retry())
```

## Best Practices

### Batch Size Recommendations

- **API Endpoint**: Maximum 50 comments per request (enforced by serializer)
- **Service Layer**: No hard limit, but recommended max 100 for performance
- **Optimal Size**: 20-30 items for best balance of speed and reliability

### When to Use Single vs Batch Methods

**Use Single Methods When**:
- Processing one issue at a time
- Need immediate feedback for each operation
- Operations are dependent on each other

**Use Batch Methods When**:
- Processing multiple independent issues
- Performance is critical
- Can tolerate partial failures

### Error Recovery Strategies

1. **Check Results**: Always check the returned dictionary for failures
2. **Log Failures**: Log failed issue keys for investigation
3. **Retry Logic**: Implement custom retry for failed items if needed
4. **Partial Success**: Handle partial success gracefully in your workflow

### Performance Considerations

**Parallel Execution**:
- Batch methods process items concurrently
- 10 items: ~10-15 seconds (vs 30-45 seconds sequential)
- 50 items: ~30-40 seconds (vs 150-225 seconds sequential)

**Rate Limiting**:
- Jira Cloud has rate limits (varies by plan)
- Monitor for 429 (Too Many Requests) errors
- Consider adding delays for very large batches

**Network Considerations**:
- Retry logic handles transient network issues
- Exponential backoff prevents overwhelming the server
- Failed items can be retried separately

## Related Documentation

- [Jira Service README](../../../qm_app/services/jira_service/README.md)
- [Development Workflow](../../../.cursor/rules/development-workflow.mdc)
- [Django Conventions](../../../.cursor/rules/django-conventions.mdc)
- [Jira Copy Test Sets Workflow](JIRA_COPY_TEST_SETS_WORKFLOW.md)
