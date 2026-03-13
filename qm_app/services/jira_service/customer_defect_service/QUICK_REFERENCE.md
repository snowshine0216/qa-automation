# Customer Defect Processing Service - Quick Reference

## Quick Start

```python
from qm_app.services.jira_service.customer_defect_service import (
    CustomerDefectProcessingService
)
from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_models import (
    DefectCategory
)

# Create service
service = CustomerDefectProcessingService()

# Process all categories and generate report
batch_result = await service.process_all_categories_async()
report = await service.generate_processing_report_async("job_001", batch_result)
```

## Categories

| Category | Description | Priority |
|----------|-------------|----------|
| `UNSCHEDULED` | Defects with Unscheduled/Empty release | Highest |
| `URGENT_RESEARCH` | Defects stuck without updates (14+ days) | High |
| `FUTURE_RELEASE` | Long-term planned fixes (26 H1, 26 H2) | Low |
| `REQUIRES_RCA` | Fixed defects needing Root Cause Analysis | Medium |

## Key Methods

### Process Single Category
```python
result = await service.identify_defects_by_category_async(
    category=DefectCategory.UNSCHEDULED,
    assign_owners=True,      # Auto-assign using LLM
    use_cache=True,         # Use cached results
    force_refresh=False     # Force cache refresh
)
```

**Returns:** `DefectProcessingResult`
- `category` - Category processed
- `defects` - List of JiraIssue objects
- `total_count` - Total defects found
- `assigned_count` - Defects with assigned owners
- `unassigned_count` - Defects without owners
- `errors` - List of error messages
- `warnings` - List of warning messages
- `processing_time_seconds` - Time taken

### Process All Categories
```python
batch_result = await service.process_all_categories_async(
    categories=None,        # None = all categories
    assign_owners=True,     # Auto-assign using LLM
    use_cache=True         # Use cached results
)
```

**Returns:** `BatchProcessingResult`
- `results_by_category` - Dict of category → result
- `total_defects` - Total across all categories
- `total_assigned` - Total assigned
- `total_unassigned` - Total unassigned
- `categories_processed` - Number of categories
- `start_time` - Start timestamp
- `end_time` - End timestamp
- `total_processing_time_seconds` - Total time
- `errors` - List of error messages

### Generate Report
```python
report = await service.generate_processing_report_async(
    job_id="job_123",           # Unique job identifier
    batch_result=batch_result,   # BatchProcessingResult
    output_dir=None,            # None = default location
    generate_excel=True,        # Generate Excel report
    generate_json=True          # Generate JSON report
)
```

**Returns:** `ProcessingReport`
- `job_id` - Job identifier
- `batch_result` - Processing results
- `report_generated_at` - Generation timestamp
- `excel_file_path` - Path to Excel file
- `json_file_path` - Path to JSON file

### Get Defect Details
```python
defects = await service.get_defect_details_async(
    issue_keys=["PROJ-123", "PROJ-456"],
    include_comments=False
)
```

**Returns:** `List[JiraIssue]`

## Common Usage Patterns

### Pattern: Process and Report
```python
service = CustomerDefectProcessingService()

# Process all categories
batch_result = await service.process_all_categories_async()

# Generate report if defects found
if batch_result.total_defects > 0:
    import uuid
    job_id = uuid.uuid4().hex[:8]
    report = await service.generate_processing_report_async(job_id, batch_result)
    print(f"Report: {report.excel_file_path}")
```

### Pattern: Single Category with Error Handling
```python
service = CustomerDefectProcessingService()

result = await service.identify_defects_by_category_async(
    DefectCategory.UNSCHEDULED
)

if result.errors:
    for error in result.errors:
        print(f"Error: {error}")
else:
    print(f"Success: {result.total_count} defects, {result.assigned_count} assigned")
```

### Pattern: Custom Category List
```python
service = CustomerDefectProcessingService()

# Only process critical categories
categories = [
    DefectCategory.UNSCHEDULED,
    DefectCategory.URGENT_RESEARCH
]

batch_result = await service.process_all_categories_async(categories=categories)
```

### Pattern: Force Refresh (No Cache)
```python
service = CustomerDefectProcessingService()

# Get fresh data from Jira
result = await service.identify_defects_by_category_async(
    category=DefectCategory.UNSCHEDULED,
    use_cache=False  # Bypass cache
)
```

## Result Models Reference

### JiraIssue Fields
```python
defect.key              # Issue key (e.g., "PROJ-123")
defect.summary          # Issue title
defect.description      # Issue description
defect.status           # Current status
defect.priority         # Priority level
defect.assignee         # Current assignee
defect.proposed_owner   # LLM-suggested owner
defect.reporter         # Reporter name
defect.created          # Creation date
defect.updated          # Last update date
defect.url              # Jira URL
defect.comments         # List of comments
```

### DefectProcessingResult Methods
```python
result.to_dict()        # Convert to dictionary
result.get_summary()    # Human-readable summary
```

### BatchProcessingResult Methods
```python
batch_result.to_dict()              # Convert to dictionary
batch_result.get_summary()          # Human-readable summary
batch_result.add_category_result()  # Add category result
```

## Configuration

Default config: `config/customer_defect_config.yaml`

Key settings:
```yaml
processing:
  enable_cache: true
  search_cache_ttl: 3600      # 1 hour
  batch_size: 50              # Owner assignment batch size
  max_concurrent: 10          # Max concurrent operations

date_thresholds:
  urgent_research_no_update_days: 14
  rca_tracking_start_date: "2025-01-01"
  rca_lookback_months: 3
  timezone: "Asia/Shanghai"
```

## Error Handling

Errors are collected but don't stop execution:

```python
result = await service.identify_defects_by_category_async(
    DefectCategory.UNSCHEDULED
)

# Check for errors
if result.errors:
    print("Errors occurred:")
    for error in result.errors:
        print(f"  - {error}")

# Check for warnings
if result.warnings:
    print("Warnings:")
    for warning in result.warnings:
        print(f"  - {warning}")

# Results are still available even if errors occurred
print(f"Found {result.total_count} defects")
```

## Performance Tips

1. **Use caching** - Default is enabled, provides ~5-10x speedup
2. **Batch processing** - Configure `batch_size` based on API limits
3. **Sequential categories** - Categories process sequentially to avoid throttling
4. **Monitor timing** - Use `processing_time_seconds` to identify bottlenecks

## Output Locations

Reports saved to: `reports/customer_defects/`

Files:
- `customer_defects_{job_id}_{timestamp}.xlsx`
- `customer_defects_{job_id}_{timestamp}.json`

## Testing

Run tests:
```bash
python qm_app/services/jira_service/customer_defect_service/test_customer_defect_processing.py
```

Run examples:
```bash
python qm_app/services/jira_service/customer_defect_service/customer_defect_search_service.py
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| No defects found | Check JQL queries and project access |
| Owner assignment fails | Verify TeamOwner data and LLM service config |
| Report generation error | Check output directory permissions |
| Cache errors | Redis issues logged but don't block operations |
| Slow performance | Enable caching, reduce batch_size |

## Related Files

- `customer_defect_processing_service.py` - Main service
- `customer_defect_search_service.py` - Search functionality
- `defect_owner_assignment_service.py` - Owner assignment
- `customer_defect_config.py` - Configuration management
- `customer_defect_processing_models.py` - Data models
- `README.md` - Detailed documentation
- `IMPLEMENTATION_SUMMARY.md` - Implementation details
