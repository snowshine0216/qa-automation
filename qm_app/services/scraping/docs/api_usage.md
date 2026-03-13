# Web Scraping Service API Usage

## Basic Usage

### Initialize Scraper

```python
from qm_app.services.scraping.aba_scraper import AbaScraper

# Production mode (with caching)
scraper = AbaScraper(debug=False)

# Debug mode (no caching, always fetch fresh)
scraper = AbaScraper(debug=True)
```

### Scrape a Single URL

```python
# Scrape test result page
url = '11.5.0600.0100/Regression/T123/Linux/output.html'
results = await scraper.process_url(url)

# Results is a list of AbaScraperModel instances
for result in results:
    print(f"Action: {result.action}")
    print(f"Log: {result.log[:100]}...")  # First 100 chars
    print(f"Scenarios: {result.scenario}")
    print(f"Type: {result.type}")
    print("---")
```

### Scrape by Result Link

```python
# Crawl log by full link
result_link = 'https://aba.example.com/11.5.0600.0100/Regression/T123/Linux/output.html'
link, log_data = await scraper.crawl_log_by_link(result_link)

# log_data is a list of AbaScraperModel instances
for entry in log_data:
    print(f"{entry.action}: {entry.log}")
```

## Working with Results

### AbaScraperModel Structure

```python
from qm_app.services.scraping.models.aba_scraper_model import AbaScraperModel

# Create instance
model = AbaScraperModel(
    action='CheckXML',
    log='XML validation failed: ...',
    scenario={'Scenario1', 'Scenario2'}
)

# Add scenarios
model.add_scenario('Scenario3')
model.add_scenarios({'Scenario4', 'Scenario5'})

# Find matching model in list
matching = AbaScraperModel.find_matching(results, 'CheckXML', 'XML validation...')
```

## Batch Processing

### Process Multiple URLs

```python
import asyncio

urls = [
    '11.5.0600.0100/Regression/T123/Linux/output.html',
    '11.5.0600.0100/Regression/T124/Linux/output.html',
    '11.5.0600.0100/Regression/T125/Linux/output.html',
]

# Process concurrently
results = await asyncio.gather(
    *(scraper.process_url(url) for url in urls)
)

# results is a list of lists
for url, url_results in zip(urls, results):
    print(f"URL: {url}")
    print(f"Found {len(url_results)} log entries")
```

### Process Test Results from Database

```python
from qm_app.models.aba_models import ABATestResult

async def scrape_test_results(build_number):
    # Get test results from database
    test_results = ABATestResult.objects.filter(
        build_number=build_number,
        result_type_id__ne=10  # Exclude passed
    ).values_list('result_link', flat=True)
    
    scraper = AbaScraper()
    
    # Scrape all result links
    tasks = [scraper.crawl_log_by_link(link) for link in test_results]
    results = await asyncio.gather(*tasks)
    
    # Process results
    for link, log_data in results:
        if log_data and log_data[0].log != '404':
            print(f"Link: {link}")
            print(f"Logs: {len(log_data)}")
```

## Caching

### Cache Behavior

```python
# First call: Fetches from web
results1 = await scraper.process_url(url)  # Takes ~2 seconds

# Second call: Returns from cache
results2 = await scraper.process_url(url)  # Takes ~0.01 seconds

# Debug mode: Always fetches fresh
debug_scraper = AbaScraper(debug=True)
results3 = await debug_scraper.process_url(url)  # Always fetches
```

### Cache Key Format

Cache keys are generated using:
```python
cache_key = f"{self.cache_key_prefix}_{hash_content(full_url)}"
# Example: "aba_scraper_v9_abc123def456"
```

Cache TTL: 30 days

## Error Handling

### Handle 404 Errors

```python
results = await scraper.process_url(url)

if results and len(results) == 1 and results[0].log == '404':
    print("Page not found")
else:
    # Process results
    for result in results:
        print(result.action, result.log)
```

### Handle Network Errors

```python
try:
    results = await scraper.process_url(url)
    if not results:
        print("No data extracted or error occurred")
except Exception as e:
    logger.error(f"Scraping failed: {e}")
```

### Handle Server Errors

The scraper automatically detects break conditions:
- "Server is not running"
- "Login failed"
- "503"

When detected, it stops processing and adds all remaining scenarios to the error log.

## Advanced Usage

### Custom Similarity Detection

```python
# Access similarity API
similarity_api = scraper.get_similarity_api()

# Use for custom comparisons
similarity = await similarity_api.compare_texts(text1, text2)
```

### Filter Results

```python
# Get only specific action types
results = await scraper.process_url(url)
check_xml_errors = [r for r in results if r.action == 'CheckXML']
summary_errors = [r for r in results if r.action == 'Summary']

# Get logs with specific scenarios
scenario_logs = [r for r in results if 'MyScenario' in r.scenario]
```

### Extract Specific Information

```python
# Get all unique actions
actions = {r.action for r in results}

# Get all scenarios
all_scenarios = set()
for r in results:
    all_scenarios.update(r.scenario)

# Group by action
from collections import defaultdict
by_action = defaultdict(list)
for r in results:
    by_action[r.action].append(r)
```

## Integration with ABA V2

### Used in Analysis Pipeline

```python
from qm_app.services.aba_v2.aba_etl.aba_log_scraper import AbaLogScraper

# The scraper is used in the ETL pipeline
log_scraper = AbaLogScraper()
await log_scraper.scrape_and_store_logs(build_number)
```

### Store Scraped Data

```python
from qm_app.models.aba_models import ABALULog

async def store_scraped_logs(result_link, log_data):
    # Convert to JSON
    log_json = [
        {
            'action': entry.action,
            'log': entry.log,
            'scenario': list(entry.scenario),
            'type': entry.type
        }
        for entry in log_data
    ]
    
    # Store in database
    await ABALULog.objects.aupdate_or_create(
        test_result_link=result_link,
        defaults={'log_data': json.dumps(log_json)}
    )
```

## Performance Tips

### 1. Use Batch Processing

```python
# Good: Process concurrently
results = await asyncio.gather(*(scraper.process_url(url) for url in urls))

# Avoid: Process sequentially
results = []
for url in urls:
    result = await scraper.process_url(url)
    results.append(result)
```

### 2. Limit Concurrency

```python
from asyncio import Semaphore

async def scrape_with_limit(urls, max_concurrent=10):
    semaphore = Semaphore(max_concurrent)
    
    async def scrape_one(url):
        async with semaphore:
            return await scraper.process_url(url)
    
    return await asyncio.gather(*(scrape_one(url) for url in urls))
```

### 3. Use Caching

```python
# Enable caching in production
scraper = AbaScraper(debug=False)  # Caching enabled

# Only disable for testing
scraper = AbaScraper(debug=True)   # Caching disabled
```

## Testing

### Unit Test Example

```python
import pytest
from unittest.mock import AsyncMock, MagicMock

@pytest.mark.asyncio
async def test_process_url():
    scraper = AbaScraper(debug=True)
    
    # Mock HTML content
    mock_soup = MagicMock()
    scraper.get_html_content_parse = AsyncMock(return_value=mock_soup)
    
    results = await scraper.process_url('test/url')
    
    assert isinstance(results, list)
```

### Integration Test

```python
@pytest.mark.integration
@pytest.mark.asyncio
async def test_real_scraping():
    scraper = AbaScraper(debug=True)
    
    # Use a known test URL
    url = '11.5.0600.0100/Regression/T123/Linux/output.html'
    results = await scraper.process_url(url)
    
    assert len(results) > 0
    assert all(isinstance(r, AbaScraperModel) for r in results)
```
