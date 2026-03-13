# ABA ETL - Temporary Table Generator

## Overview

This module creates a temporary table for ABA (Automated Build Analysis) with advanced note processing capabilities. It addresses the requirement to split concatenated notes and perform individual lookups for comprehensive analysis.

## Key Features

## ABA ETL Temporary Analysis Table APIs (No Auth)

Two public endpoints are available to build and inspect the ABA temporary analysis table. These do not require login and operate entirely server-side using the Django ORM.

- `POST /api/aba/etl/generate-analysis-table`
  - Drops and recreates `qm_app_aba_etl_table`, splitting concatenated note ids and enriching with analysis/category data.
  - Response example:
  ```json
  {
    "success": true,
    "table_name": "qm_app_aba_etl_table",
    "records_inserted": 12345,
    "statistics": {
      "total_records": 12345,
      "unique_test_results": 4567,
      "unique_notes": 2345,
      "records_with_analysis": 10000,
      "records_without_analysis": 2345
    },
    "message": "Successfully generated temporary table 'qm_app_aba_etl_table' with 12345 records starting from build number ..."
  }
  ```

- `GET /api/aba/etl/table-statistics`
  - Returns statistics for the current `qm_app_aba_etl_table` if present.
  - Response example:
  ```json
  {
    "success": true,
    "table_name": "qm_app_aba_etl_table",
    "statistics": {
      "total_records": 12345,
      "unique_test_results": 4567,
      "unique_notes": 2345,
      "records_with_analysis": 10000,
      "records_without_analysis": 2345
    }
  }
  ```

### Curl Examples

```bash
curl -X POST http://10.23.35.208:8070/api/aba/etl/generate-analysis-table
curl -X GET  http://10.23.35.208:8070/api/aba/etl/table-statistics
```

- **Smart Note Splitting**: Automatically splits comma-separated note IDs (e.g., "DE323385,DE324378" → ["DE323385", "DE324378"])
- **Individual Note Processing**: Queries each note separately to get analysis data
- **Comprehensive Joins**: Joins with `qm_app_aba_lu_analysis` and `qm_app_lu_result_category` tables
- **Automatic Table Management**: Drops existing temporary table before creating a new one
- **Detailed Logging**: Comprehensive logging with progress tracking
- **Statistical Reporting**: Provides detailed statistics about the generated data

## 

## Files Structure

```
qm_app/services/aba_v2/aba_etl/
├── __init__.py                 # Package initialization
├── tmp_table_generator.py      # Main ETL logic
├── usage_example.py           # Usage examples and demonstrations
└── README.md                  # This documentation
```

## Usage

### Quick Start

```python
from qm_app.services.aba_v2.aba_etl import generate_aba_analysis_table

# Generate the temporary table
result = generate_aba_analysis_table()

if result['success']:
    print(f"✅ {result['message']}")
    print(f"📊 Records inserted: {result['records_inserted']:,}")
else:
    print(f"❌ Error: {result['message']}")
```

### Advanced Usage

```python
from qm_app.services.aba_v2.aba_etl import ABAAnalysisTableGenerator

# Create generator instance
generator = ABAAnalysisTableGenerator()

# Optional: Customize table name
# generator.temp_table_name = "custom_tmp_table_name"

# Generate table
result = generator.generate_analysis_table()

# Get detailed statistics
stats = generator.get_table_statistics()
```

### Command Line Usage

```bash
# Navigate to the aba_etl directory
cd qm_app/services/aba_v2/aba_etl/

# Run the generator directly
python tmp_table_generator.py

# Run usage examples
python usage_example.py
```

## Generated Table Schema

The temporary table `qm_app_aba_etl_table` includes:

| Column | Type | Description |
|--------|------|-------------|
| `id` | BIGINT | Auto-increment primary key |
| `test_id` | INT | Original test ID |
| `test_result_id` | BIGINT | Test result identifier |
| `fullname` | VARCHAR(255) | Tester's full name |
| `email` | VARCHAR(255) | Tester's email |
| `team_name` | VARCHAR(48) | Team name |
| `test_name` | VARCHAR(255) | Test name |
| `original_concatenated_notes` | TEXT | Original comma-separated notes |
| `individual_note_id` | VARCHAR(50) | Individual note ID (split from concatenated) |
| `build_number` | VARCHAR(50) | Build number |
| `note_title` | TEXT | Note title from analysis |
| `category_id` | INT | Category ID from analysis |
| `category_type` | VARCHAR(100) | Category type description |
| `created_at` | TIMESTAMP | Record creation timestamp |

### Indexes

The table includes optimized indexes for:
- `test_result_id`
- `build_number` 
- `category_id`
- `individual_note_id`

## Data Processing Logic

1. **Base Query**: Retrieves test results where:
   - `consolidate_status != 0`
   - `build_number > '11.5.0600.0000'`
   - `concatenated_notes` is not null/empty

2. **Note Splitting**: For each test result:
   - Splits `concatenated_notes` by comma
   - Trims whitespace from each note ID
   - Processes each note individually

3. **Analysis Lookup**: For each individual note:
   - Queries `qm_app_aba_lu_analysis` for note details
   - Joins with `qm_app_lu_result_category` for category information
   - Handles missing analysis data gracefully

4. **Data Insertion**: Creates detailed records with:
   - Original test result information
   - Individual note processing results
   - Analysis and category data (where available)

## Example Queries

After generating the table, you can query it for analysis:

```sql
-- Get category distribution
SELECT 
    category_type, 
    COUNT(*) as count 
FROM qm_app_aba_etl_table 
WHERE category_type IS NOT NULL 
GROUP BY category_type 
ORDER BY count DESC;

-- Get test results by build
SELECT 
    build_number, 
    COUNT(DISTINCT test_result_id) as test_count,
    COUNT(*) as total_records
FROM qm_app_aba_etl_table 
GROUP BY build_number 
ORDER BY build_number DESC;

-- Find records without analysis data
SELECT 
    test_result_id,
    individual_note_id,
    original_concatenated_notes
FROM qm_app_aba_etl_table 
WHERE note_title IS NULL 
    AND individual_note_id IS NOT NULL
LIMIT 10;
```

## Error Handling

The module includes comprehensive error handling:

- **Database Connection Errors**: Proper exception handling and logging
- **Missing Data**: Graceful handling of null/empty concatenated notes
- **Analysis Lookup Failures**: Logs warnings for missing analysis data
- **Transaction Management**: Uses database transactions for data consistency

## Logging

All operations are logged with different severity levels:

- **INFO**: Progress updates, successful operations
- **WARNING**: Missing analysis data for specific notes
- **ERROR**: Database errors, processing failures

## Performance Considerations

- **Batch Processing**: Processes records efficiently with progress logging
- **Indexed Queries**: Uses proper indexes for optimal query performance
- **Memory Management**: Processes data in manageable chunks
- **Connection Management**: Proper database connection handling

## Testing

Run the usage examples to test functionality:

```bash
python usage_example.py
```

This will:
1. Generate the temporary table
2. Show detailed statistics
3. Run sample queries to verify data

## Dependencies

- Django ORM
- Python 3.x
- Database connection (MySQL/PostgreSQL)
- Project-specific models and utilities

## Integration

This module integrates with the existing ABA analysis workflow and can be used as part of larger analysis pipelines or as a standalone data preparation tool.
