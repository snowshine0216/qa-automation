# Rally Service

Rally (Agile project management) API integration for QAnalyst.

## Overview

Provides:
- Rally API integration
- Project and iteration management
- Story and defect tracking
- Data scraping and ETL

## Quick Start

```python
from qm_app.services.rally import RallyService

rally = RallyService()

# Get projects
projects = await rally.get_projects()

# Get iterations
iterations = await rally.get_iterations('Project Name')

# Get stories
stories = await rally.get_stories('Project Name')

# Get defects
defects = await rally.get_defects('Project Name')
```

## Core Components

### Rally API Service
**File**: `rally_api.py`

```python
from qm_app.services.rally.rally_api import RallyAPI

api = RallyAPI()

# Fetch project
project = await api.get_project_by_name('My Project')

# Query stories
stories = await api.query_stories(project_id)
```

### Rally Scraper
**File**: `rally_scraper.py`

```python
from qm_app.services.rally.rally_scraper import RallyScraper

scraper = RallyScraper()

# Scrape project data
data = await scraper.scrape_project(project_name='My Project')
```

## Running Tests

```bash
pytest qm_app/services/rally/tests/ -v
```

## Configuration

```python
RALLY_CONFIG = {
    'api_key': 'your-rally-api-key',
    'workspace': 'your-workspace',
    'base_url': 'https://rally1.rallydev.com',
}
```

## Common Operations

```python
rally = RallyService()

# Get all projects
projects = await rally.get_all_projects()

# Get project by name
project = await rally.get_project('Project Name')

# Get project statistics
stats = await rally.get_project_statistics('Project Name')

# Export project data
await rally.export_project_data(
    project_name='Project Name',
    format='csv',
    output_file='export.csv'
)
```

## Integration Examples

### With JIRA Service

```python
from qm_app.services.rally import RallyService
from qm_app.services.jira_service import JiraService

rally = RallyService()
jira = JiraService()

# Get Rally stories
stories = await rally.get_stories('Project Name')

# Create JIRA issues from Rally stories
for story in stories:
    await jira.create_issue(
        project='PROJ',
        summary=story['name'],
        description=f"Rally Story: {story['ref_object_name']}"
    )
```

## Support

For issues or questions:
1. Check test files for usage examples
2. Check design documentation
3. Open an issue in the repository
