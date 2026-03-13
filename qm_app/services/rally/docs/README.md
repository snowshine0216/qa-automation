# Rally Service Documentation

## Overview

The Rally Service provides async integration with Rally (Agile Central) for fetching defects, test cases, and related artifacts. It uses the `pyral` library with async wrappers for non-blocking operations.

## Key Features

- **Async Rally API Integration**: Non-blocking Rally API calls
- **Defect Management**: Search and retrieve defects by name or ID
- **Test Case Retrieval**: Fetch test cases from folders
- **Relationship Traversal**: Automatically fetch related objects (discussions, test cases, defect suites)
- **Data Persistence**: Stores fetched data in local database
- **JSON Export**: Saves results to JSON files for analysis

## Directory Structure

- `rally_api.py`: Main Rally API integration class
- `rally_scraper.py`: Web scraping utilities for Rally
- `db_utils.py`: Database storage utilities

## Quick Start

```python
from qm_app.services.rally.rally_api import RallyAPI

rally = RallyAPI()

# Search defects by name
defects = await rally.get_defects_by_name_search(['login', 'authentication'])

# Get defects by ID
defects = await rally.get_defects_by_id(['DE12345', 'DE12346'])

# Get test cases from folder
test_cases = rally.get_active_test_cases_in_folder('TF10132')
```

Refer to the following documents for more details:

- [Components](components.md)
- [API Usage](api_usage.md)
- [Future Enhancements](future_enhancements.md)
