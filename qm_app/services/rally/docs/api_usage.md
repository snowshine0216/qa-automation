# Rally Service API Usage

## Basic Usage

### Initialize Rally API

```python
from qm_app.services.rally.rally_api import RallyAPI

rally = RallyAPI()
```

Configuration is loaded from Django settings:
- `RALLY_SERVER`
- `RALLY_API_KEY`
- `RALLY_WORKSPACE`
- `RALLY_PROJECT`

## Searching Defects

### By Name (Keyword Search)

```python
# Search for defects containing keywords
defects = await rally.get_defects_by_name_search(['login', 'authentication'])

for defect in defects:
    print(f"{defect.rally_id}: {defect.name}")
    print(f"Severity: {defect.severity}, State: {defect.state}")
    print(f"Description: {defect.description}")
```

### By Defect ID

```python
# Fetch specific defects
defects = await rally.get_defects_by_id(['DE12345', 'DE12346', 'DE12347'])

for defect in defects:
    print(f"Defect: {defect.rally_id}")
    print(f"Owner: {defect.owner}")
    print(f"Test Cases: {len(defect._test_cases) if defect._test_cases else 0}")
```

## Working with Test Cases

### Get Test Cases from Folder

```python
# Fetch active test cases from a test folder
test_cases = rally.get_active_test_cases_in_folder('TF10132')

for tc in test_cases:
    print(f"{tc.id}: {tc.title}")
    print(f"Owner: {tc.owner}, Method: {tc.method}")
    print(f"Link: {tc.link}")
```

### Get Single Test Case

```python
test_case = rally.get_test_case_by_id('TC12345')
print(f"Test Case: {test_case.title}")
print(f"Method: {test_case.method}")
```

## Accessing Related Data

### Defect with Related Objects

```python
defects = await rally.get_defects_by_id(['DE12345'])
defect = defects[0]

# Access related test cases (stored as temporary attribute)
if hasattr(defect, '_test_cases') and defect._test_cases:
    for tc in defect._test_cases:
        print(f"Related Test Case: {tc.name}")
        if hasattr(tc, '_steps') and tc._steps:
            for step in tc._steps:
                print(f"  Step {step.step_index}: {step.input}")

# Access defect suites
if hasattr(defect, '_defect_suites') and defect._defect_suites:
    for suite in defect._defect_suites:
        print(f"Defect Suite: {suite.name}")

# Access discussion
if defect.discussion:
    print(f"Discussion: {defect.discussion}")
```

## Data Export

Results are automatically saved to JSON files:

```python
# Defects are saved to: data/rally_analysis/defects_{keywords}.json
defects = await rally.get_defects_by_name_search(['login'])
# Saved to: data/rally_analysis/defects_login.json

# Load saved data
import json
with open('data/rally_analysis/defects_login.json') as f:
    saved_defects = json.load(f)
```

## Database Storage

Defects and related objects are automatically stored in the database:

```python
from qm_app.models.rally_models import DefectInfo, TestCaseInfo

# Fetch defects (automatically stored)
defects = await rally.get_defects_by_id(['DE12345'])

# Query from database
from qm_app.models.rally_models import Defect
db_defect = Defect.objects.get(rally_id='DE12345')
```

## Error Handling

```python
try:
    defects = await rally.get_defects_by_name_search(['nonexistent'])
    if not defects:
        print("No defects found")
except Exception as e:
    logger.error(f"Rally API error: {e}")
```

## Advanced Usage

### Custom Field Fetching

Modify the `fields` list to fetch additional Rally fields:

```python
class RallyAPI:
    def __init__(self):
        self.fields = [
            'ObjectID', 'Name', 'Description',
            # Add custom fields
            'c_CustomField1',
            'c_CustomField2'
        ]
```

### Filtering Results

```python
# Get defects and filter by severity
defects = await rally.get_defects_by_name_search(['login'])
critical_defects = [d for d in defects if d.severity == 'Critical']

# Filter by state
open_defects = [d for d in defects if d.state in ['Open', 'In Progress']]
```

## Best Practices

### 1. Batch Requests

```python
# Good: Single request for multiple defects
defects = await rally.get_defects_by_id(['DE1', 'DE2', 'DE3'])

# Avoid: Multiple individual requests
for defect_id in ['DE1', 'DE2', 'DE3']:
    defect = await rally.get_defects_by_id([defect_id])  # Inefficient
```

### 2. Handle Missing Data

```python
defect = defects[0]

# Check for optional fields
owner = defect.owner if defect.owner else "Unassigned"
discussion = defect.discussion if defect.discussion else "No discussion"
```

### 3. Use Async Properly

```python
# Good: Concurrent fetching
results = await asyncio.gather(
    rally.get_defects_by_id(['DE1']),
    rally.get_defects_by_id(['DE2']),
    rally.get_defects_by_id(['DE3'])
)

# Avoid: Sequential fetching
results = []
for defect_id in ['DE1', 'DE2', 'DE3']:
    result = await rally.get_defects_by_id([defect_id])
    results.append(result)
```
