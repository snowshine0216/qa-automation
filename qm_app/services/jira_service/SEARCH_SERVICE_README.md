# Jira Search Service

The `JiraSearchService` provides configurable JQL-based issue searching capabilities for the Quality Management Dashboard. It inherits from `JiraBaseService` and adds search-specific functionality with flexible filtering options.

## Features

- **Configurable JQL Generation**: Automatically builds JQL queries from filter parameters
- **Multiple Filter Types**: Support for releases, stages, project keys, keywords, and issue types
- **Flexible Operators**: Configurable OR/AND operators between list items
- **Async Support**: Both synchronous and asynchronous search methods
- **Pagination**: Built-in support for result pagination
- **Field Selection**: Option to specify which fields to return
- **Search Suggestions**: Get suggestions for projects, issue types, and versions
- **JQL Validation**: Validate JQL queries before execution
- **Caching Support**: Built-in cache key generation for result caching

## Installation and Setup

The service inherits from `JiraBaseService`, so it uses the same configuration:

```python
# Ensure these settings are configured in Django settings
JIRA_SERVER = "https://your-jira-instance.com"
JIRA_EMAIL = "your-email@company.com"
JIRA_API_TOKEN = "your-api-token"
```

## Basic Usage

### Import the Service

```python
from qm_app.services.jira_service import JiraSearchService

# Initialize the service
search_service = JiraSearchService()
```

### Simple Search Examples

```python
# Search by project names
result = search_service.search_issues(
    project_names=['QAC', 'DM'],
    fields=['key']  # Only fetch key field for efficiency
)
issue_keys = result.issue_keys

# Search by issue types
result = search_service.search_issues(
    issue_types=['Test Set', 'Task'],
    fields=['key']
)
issue_keys = result.issue_keys

# Search by keywords
result = search_service.search_issues(
    keywords=['test', 'validation'],
    fields=['key']
)
issue_keys = result.issue_keys
```

### Advanced Search Examples

```python
# Combined search with multiple filters
result = search_service.search_issues(
    project_names=['QAC'],
    issue_types=['Test Set'],
    keywords=['automation'],
    releases=['25.11', '25.12'],
    stages=['Release Validation', 'GA Build Validation'],
    fields=['key', 'summary', 'status', 'assignee']
)

print(f"Found {len(result.issue_keys)} issues out of {result.total} total")
print(f"JQL Query: {result.jql_query}")
```

### Async Usage

```python
import asyncio

async def async_search():
    search_service = JiraSearchService()
    
    # Async search
    result = await search_service.search_issues_async(
        project_names=['QAC'],
        issue_types=['Test Set'],
        fields=['key']  # Only fetch key field for efficiency
    )
    issue_keys = result.issue_keys
    
    # Multiple concurrent searches
    tasks = [
        search_service.search_issues_async(
            project_names=['QAC'],
            fields=['key']
        ),
        search_service.search_issues_async(
            project_names=['DM'],
            fields=['key']
        )
    ]
    
    results = await asyncio.gather(*tasks)
    # Extract issue keys from each result
    all_keys = [result.issue_keys for result in results]
    
    search_service.close()
    return all_keys

# Run async search
results = asyncio.run(async_search())
```

## API Reference

### Constructor

```python
JiraSearchService()
```

Initializes the search service. Inherits singleton pattern from `JiraBaseService`.

### Main Search Methods

#### `search_issues()`

```python
search_issues(
    releases: Optional[List[str]] = None,
    stages: Optional[List[str]] = None,
    project_names: Optional[List[str]] = None,
    keywords: Optional[List[str]] = None,
    issue_types: Optional[List[str]] = None,
    custom_jql: Optional[str] = None,
    sprints: Optional[List[str]] = None,
    operator: str = "OR",
    start_at: int = 0,
    fields: Optional[List[str]] = None
) -> JiraSearchResult
```

**Parameters:**
- `releases`: List of release versions to filter by (uses `Release` field)
- `stages`: List of stages to filter by (uses `Stage` custom field)
- `project_names`: List of project names to filter by
- `keywords`: List of keywords to search in summary and description
- `issue_types`: List of issue types to filter by
- `custom_jql`: Custom JQL query to append to the generated query
- `sprints`: List of sprint names to filter by
- `operator`: Operator to use between list items ("OR" or "AND")
- `start_at`: Starting index for pagination
- `fields`: Specific fields to return (None for all fields). Use `['key']` for efficiency when only keys are needed.

**Returns:**

A `JiraSearchResult` object with the following attributes:
```python
JiraSearchResult(
    total: int,              # Total number of matching issues
    start_at: int,           # Starting index
    issue_keys: List[str],   # List of issue keys found
    jql_query: str,          # Generated JQL query
    has_more: bool,          # Whether there are more results
    cached: bool             # Whether result was from cache
)
```

**Example:**
```python
result = search_service.search_issues(project_names=['QAC'])
print(f"Total: {result.total}")
print(f"Keys: {result.issue_keys}")
print(f"Has more: {result.has_more}")
```

### Async Methods

#### `search_issues_async()`

Async version of `search_issues()` with the same parameters and return type.

**Example:**
```python
result = await search_service.search_issues_async(
    project_names=['QAC'],
    fields=['key']  # Only fetch key field for efficiency
)
issue_keys = result.issue_keys
```

### Utility Methods

#### `get_search_suggestions()`

```python
get_search_suggestions(
    field_type: str,
    query: str = "",
    limit: int = 20
) -> List[Dict[str, Any]]
```

Get search suggestions for specific field types.

**Parameters:**
- `field_type`: Type of field ("project", "issuetype", "version")
- `query`: Search query for filtering suggestions
- `limit`: Maximum number of suggestions to return

**Returns:**
List of suggestion dictionaries with relevant field information.

#### `validate_jql()`

```python
validate_jql(jql_query: str) -> Dict[str, Any]
```

Validate a JQL query without executing it.

**Parameters:**
- `jql_query`: JQL query to validate

**Returns:**
```python
{
    'valid': bool,      # Whether the query is valid
    'message': str,     # Validation message
    'error_code': int   # Error code if invalid (optional)
}
```

## JQL Query Generation

The service automatically generates JQL queries based on the provided filters:

### Filter Mapping

- **Project Names**: `project = "NAME1" OR project = "NAME2"`
- **Issue Types**: `issuetype = "Type1" OR issuetype = "Type2"`
- **Releases**: `fixVersion = "Release1" OR fixVersion = "Release2"`
- **Stages**: `"Stage" = "Stage1" OR "Stage" = "Stage2"`
- **Keywords**: `(summary ~ "keyword1" OR description ~ "keyword1") OR (summary ~ "keyword2" OR description ~ "keyword2")`

### Operator Configuration

By default, items within each filter list are combined with "OR". You can change this by setting the `operator` parameter:

```python
# OR operator (default)
result = search_service.search_issues(
    project_names=['QAC', 'DM'],
    operator="OR"  # project = "QAC" OR project = "DM"
)

# AND operator
result = search_service.search_issues(
    project_names=['QAC', 'DM'],
    operator="AND"  # project = "QAC" AND project = "DM" (usually not useful)
)
```

### Custom JQL

You can append custom JQL to the generated query:

```python
result = search_service.search_issues(
    project_names=['QAC'],
    custom_jql="status != Done AND assignee is not EMPTY"
)
```

This generates: `project = "QAC" AND (status != Done AND assignee is not EMPTY) ORDER BY created DESC`

## Error Handling

The service includes comprehensive error handling:

```python
try:
    result = search_service.search_issues(project_names=['QAC'])
    print(f"Found {len(result.issue_keys)} issues")
except JIRAError as e:
    print(f"Jira API error: {str(e)}")
except Exception as e:
    print(f"Unexpected error: {str(e)}")
finally:
    search_service.close()
```

## Performance Considerations

### Batch Processing

For large result sets, use pagination:

```python
all_issue_keys = []
start_at = 0

while True:
    result = search_service.search_issues(
        project_names=['QAC'],
        start_at=start_at,
        fields=['key']  # Only fetch key field for efficiency
    )
    
    all_issue_keys.extend(result.issue_keys)
    
    if not result.has_more:
        break
    
    start_at += len(result.issue_keys)

print(f"Total issues found: {len(all_issue_keys)}")
```

### Async Concurrency

Use async methods for better performance with multiple searches:

```python
async def multiple_searches():
    search_service = JiraSearchService()
    
    tasks = [
        search_service.search_issues_async(
            project_names=['QAC'],
            fields=['key']
        ),
        search_service.search_issues_async(
            project_names=['DM'],
            fields=['key']
        ),
        search_service.search_issues_async(
            keywords=['bug'],
            fields=['key']
        )
    ]
    
    results = await asyncio.gather(*tasks)
    # Extract issue keys from each result
    all_keys = [result.issue_keys for result in results]
    search_service.close()
    return all_keys
```

### Field Selection

For better performance, specify only the fields you need:

```python
# Only fetch key field (most efficient)
result = search_service.search_issues(
    project_names=['QAC'],
    fields=['key']
)
issue_keys = result.issue_keys

# Fetch specific fields
result = search_service.search_issues(
    project_names=['QAC'],
    fields=['key', 'summary', 'status']
)
```

## Integration with Other Services

The search service can be integrated with other services in the quality management system:

```python
from qm_app.services.jira_service import JiraSearchService
from qm_app.services.jira_service import JiraService

# Search for issues
search_service = JiraSearchService()
result = search_service.search_issues(
    project_names=['QAC'],
    issue_types=['Test Set'],
    fields=['key']  # Only fetch key field for efficiency
)

# Get detailed issue data
jira_service = JiraService()
detailed_issues = await jira_service.batch_get_data_async(result.issue_keys)

search_service.close()
```

## Testing

Run the included examples to test the service:

```bash
# Run simple examples
python qm_app/services/jira_service/usage_examples_simple.py

# Run the service directly for testing
python qm_app/services/jira_service/jira_search_service.py
```

## Troubleshooting

### Common Issues

1. **Authentication Errors**: Ensure `JIRA_EMAIL` and `JIRA_API_TOKEN` are correctly configured
2. **Permission Errors**: Verify the API token has appropriate permissions for the projects
3. **Field Not Found**: Some custom fields may not exist in all projects
4. **Large Result Sets**: Use pagination for large result sets to avoid timeouts

### Debug Mode

Enable debug logging to see generated JQL queries:

```python
import logging
logging.getLogger('qm_app.utils.logger').setLevel(logging.DEBUG)
```

### JQL Validation

Always validate custom JQL before using it:

```python
validation = search_service.validate_jql("project = QAC AND custom_field = 'value'")
if not validation['valid']:
    print(f"JQL Error: {validation['message']}")
```

## Best Practices

1. **Use Specific Filters**: Be as specific as possible with filters to reduce result sets
2. **Implement Pagination**: For large searches, always use pagination
3. **Cache Results**: Use the built-in cache key generation for result caching
4. **Handle Errors**: Always implement proper error handling
5. **Close Services**: Always call `close()` when done with the service
6. **Use Async**: Use async methods for better performance in web applications
7. **Field Selection**: Specify only needed fields for better performance
8. **Validate JQL**: Validate custom JQL queries before using them
