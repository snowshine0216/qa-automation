# Customer Defect Processing Service

## Overview

The Customer Defect Processing Service automates the identification, owner assignment, and reporting of customer defects across multiple categories. It orchestrates the entire workflow from searching for defects to generating comprehensive reports.

## Architecture

```
CustomerDefectProcessingService (Main Orchestrator)
├── CustomerDefectSearchService (Search & Filtering)
├── DefectOwnerAssignmentService (LLM-based Assignment)
└── Report Generation (Excel & JSON)
```

## Key Components

### 1. CustomerDefectProcessingService
Main orchestration service that coordinates the entire workflow.

**Key Methods:**
- `identify_defects_by_category_async()` - Process a single category
- `process_all_categories_async()` - Process all categories in one run
- `generate_processing_report_async()` - Generate Excel and JSON reports

### 2. CustomerDefectSearchService
Specialized search service for category-specific queries.

**Supported Categories:**
- **Unscheduled/Empty Release** - Defects needing initial investigation
- **Urgent Research** - Defects stuck without updates
- **Future Release** - Long-term planned fixes
- **Requires RCA** - Fixed defects needing Root Cause Analysis

### 3. DefectOwnerAssignmentService
LLM-powered intelligent owner assignment based on feature responsibilities.

### 4. Data Models

**DefectCategory Enum:**
```python
DefectCategory.UNSCHEDULED
DefectCategory.URGENT_RESEARCH
DefectCategory.FUTURE_RELEASE
DefectCategory.REQUIRES_RCA
```

**Result Models:**
- `DefectProcessingResult` - Single category result
- `BatchProcessingResult` - All categories result
- `ProcessingReport` - Final report with file paths

## Usage Examples

### Example 1: Process Single Category

```python
from qm_app.services.jira_service.customer_defect_service import (
    CustomerDefectProcessingService
)
from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_models import (
    DefectCategory
)

# Initialize service
service = CustomerDefectProcessingService()

# Process unscheduled defects
result = await service.identify_defects_by_category_async(
    category=DefectCategory.UNSCHEDULED,
    assign_owners=True,
    use_cache=True
)

print(f"Found {result.total_count} defects")
print(f"Assigned: {result.assigned_count}")
print(f"Unassigned: {result.unassigned_count}")

# Access defects
for defect in result.defects:
    print(f"{defect.key}: {defect.summary}")
    print(f"  Owner: {defect.proposed_owner or 'Not Assigned'}")
```

### Example 2: Process All Categories

```python
service = CustomerDefectProcessingService()

# Process all categories
batch_result = await service.process_all_categories_async(
    assign_owners=True,
    use_cache=True
)

print(batch_result.get_summary())

# Access results by category
for category, result in batch_result.results_by_category.items():
    print(f"\n{category.value}:")
    print(f"  Total: {result.total_count}")
    print(f"  Assigned: {result.assigned_count}")
```

### Example 3: Generate Reports

```python
import uuid

service = CustomerDefectProcessingService()

# Process all categories
batch_result = await service.process_all_categories_async()

# Generate reports
job_id = uuid.uuid4().hex[:8]
report = await service.generate_processing_report_async(
    job_id=job_id,
    batch_result=batch_result,
    generate_excel=True,
    generate_json=True
)

print(f"Excel Report: {report.excel_file_path}")
print(f"JSON Report: {report.json_file_path}")
```

### Example 4: Custom Category Selection

```python
service = CustomerDefectProcessingService()

# Process only specific categories
categories = [
    DefectCategory.UNSCHEDULED,
    DefectCategory.REQUIRES_RCA
]

batch_result = await service.process_all_categories_async(
    categories=categories,
    assign_owners=True
)
```

## Configuration

Configuration is loaded from `config/customer_defect_config.yaml`:

```yaml
# Project configuration
projects:
  - "BI-Framework CTC"
  - "BI-Engine CTC"
  - "BI-Modeling Editors CTC"

# Release configuration
releases:
  unscheduled:
    - "Unscheduled"
    - "EMPTY"
  urgent_research: "Urgent Research"
  future_releases:
    - "26 H1"
    - "26 H2"

# Date thresholds
date_thresholds:
  urgent_research_no_update_days: 14
  rca_tracking_start_date: "2025-01-01"
  rca_lookback_months: 3
  timezone: "Asia/Shanghai"

# Processing configuration
processing:
  enable_cache: true
  search_cache_ttl: 3600  # 1 hour
  batch_size: 50
  max_concurrent: 10
```

## Report Generation

### Excel Report Structure

The Excel report contains:

1. **Summary Sheet**
   - Overall statistics
   - Processing metadata
   - Category breakdown table

2. **Category Sheets** (one per category)
   - Detailed defect list with:
     - Key, Summary, Status, Priority
     - Current Assignee
     - Proposed Owner (from LLM)
     - Reporter, Created, Updated
     - Jira URL

### JSON Report Structure

```json
{
  "job_id": "abc12345",
  "generated_at": "2025-01-15T10:30:00",
  "batch_result": {
    "total_defects": 45,
    "total_assigned": 38,
    "total_unassigned": 7,
    "categories_processed": 4,
    "results_by_category": {
      "unscheduled": {
        "total_count": 12,
        "assigned_count": 10,
        "defects": [...]
      },
      ...
    }
  }
}
```

## Caching Strategy

The service implements multi-level caching:

1. **Search Results Cache** (1 hour TTL)
   - Inherits from JiraSearchService
   - Key pattern: `jira:customer_defect_search:jql_results:{hash}`

2. **LLM Assignment Cache** (1 hour TTL)
   - Handled by DefectOwnerAssignmentService
   - Prevents redundant API calls

3. **Team Owner Context Cache** (24 hours TTL)
   - Long-lived due to infrequent changes

**Cache Control:**
```python
# Force cache refresh
result = await service.identify_defects_by_category_async(
    category=DefectCategory.UNSCHEDULED,
    use_cache=False  # Bypass cache
)

# Use cache (default)
result = await service.identify_defects_by_category_async(
    category=DefectCategory.UNSCHEDULED,
    use_cache=True
)
```

## Error Handling

The service provides comprehensive error tracking:

```python
result = await service.identify_defects_by_category_async(
    category=DefectCategory.UNSCHEDULED
)

# Check for errors
if result.errors:
    for error in result.errors:
        print(f"Error: {error}")

# Check for warnings
if result.warnings:
    for warning in result.warnings:
        print(f"Warning: {warning}")
```

## Testing

Run the test suite:

```bash
# Test all functionality
python qm_app/services/jira_service/customer_defect_service/test_customer_defect_processing.py

# Or use the main script with examples
python qm_app/services/jira_service/customer_defect_service/customer_defect_search_service.py
```

## Performance Considerations

1. **Batch Processing**
   - Categories are processed sequentially to avoid API throttling
   - Owner assignment uses configurable batch sizes (default: 50)

2. **Caching**
   - Enable caching for repeated queries
   - 1-hour TTL balances freshness and performance

3. **Concurrent Processing**
   - `max_concurrent` setting controls parallel operations
   - Default: 10 concurrent requests

## Integration Points

The service integrates with:

1. **JiraSearchService** - Base search functionality with caching
2. **JiraService** - Issue data fetching
3. **LLMService** - Azure OpenAI for owner assignment
4. **PromptTemplateService** - Template management
5. **TeamOwnerService** - YAML-based team owner configuration (NEW)
6. **Jinja2PromptTemplateService** - Dynamic prompt rendering with OOO handling (NEW)
7. **Cache Utils** - Redis caching with graceful fallback

## Future Enhancements

Planned improvements:

1. **Web UI Integration**
   - Dashboard under Jira tab
   - Manual trigger interface
   - Report download page

2. **Scheduled Processing**
   - Automated daily/weekly runs
   - Email notifications
   - Trend analysis

3. **Advanced Analytics**
   - Assignment accuracy tracking
   - Category trend analysis
   - SLA monitoring

## Troubleshooting

### Issue: No defects found
**Solution:** Check JQL queries in configuration and verify project access

### Issue: Owner assignment failures
**Solution:** Verify TeamOwner data exists in `config/team_owner.yaml` and LLM service is configured

### Issue: Report generation errors
**Solution:** Ensure output directory is writable and openpyxl is installed

### Issue: Cache errors
**Solution:** Redis connection issues are logged but don't block operations

### Issue: OOO owners being assigned
**Solution:** Ensure the owner has `status: "Out of Office"` in `config/team_owner.yaml` and call reload endpoint

## Related Documentation

- [Customer Defect Automation Design](../../../../../mds/CUSTOMER_DEFECT_AUTOMATION_DESIGN.md)
- [Jira Search Service](../jira_search_service.py)
- [Owner Assignment Service](./defect_owner_assignment_service.py)
- [Team Owner Service](../../team_owner/docs/README.md)
- [Owner Assignment Jinja2 Enhancement](./docs/OWNER_ASSIGNMENT_JINJA2_ENHANCEMENT.md)

## Changelog

| Date | Version | Changes |
|------|---------|---------|
| 2026-01-07 | 2.0 | **Owner Assignment Jinja2 Enhancement**: Added TeamOwnerService for YAML-based team owner management, Jinja2 prompt templates with dynamic OOO handling, manager fallback support, and refactored API endpoints to use YAML configuration |
| 2025-11-07 | 1.0 | Initial implementation with database-based team owner management |
