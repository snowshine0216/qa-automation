# Web Scraping Service Components

## Architecture

```
AbaScraper
├── process_url()                    # Main entry point
├── get_html_content_parse()         # Fetch & parse HTML
├── get_failed_tests()               # Extract failed test list
├── get_actions_and_logs()           # Extract failure details
├── extract_failed_message_*()       # Message extraction helpers
└── review_and_add_if_not_match()    # Deduplication logic
```

## Core Components

### 1. AbaScraper

**Location**: `aba_scraper.py`

The main scraper class for ABA test result pages.

#### Key Features

- **Retry Logic**: 10 retries with 30s delay for network failures
- **Caching**: 30-day cache TTL to avoid re-scraping
- **Deduplication**: Uses similarity detection to avoid duplicate logs
- **Structured Output**: Returns `AbaScraperModel` instances

#### Data Model

```python
@dataclass
class AbaScraperModel:
    action: str              # Test action (e.g., 'CheckXML', 'Summary')
    log: str                 # Failure log content
    scenario: Set[str]       # Set of scenario names
    type: Optional[str]      # Type of failure (e.g., 'case_table')
```

### 2. HTML Parsing Pipeline

#### Step 1: Fetch HTML

```python
async def get_html_content_parse(self, url: str) -> BeautifulSoup:
    """
    Fetch and parse HTML with retry logic.
    
    - Max 10 retries
    - 30s delay between retries
    - Returns BeautifulSoup object or None
    """
```

#### Step 2: Extract Failed Tests

```python
def get_failed_tests(self, soup: BeautifulSoup) -> List[Dict]:
    """
    Extract all failed tests from the Result div.
    
    Returns:
        [{'id': 'test123', 'name': 'TestScenario1'}, ...]
    """
```

Looks for:
- `<div id="Result">`
- `<h3 class="controlPanelOptionSubPanelTitle">Fail</h3>`
- `<p class="controlPanelOptionSubPanelItemFail">`

#### Step 3: Extract Actions and Logs

```python
def get_actions_and_logs(self, soup: BeautifulSoup, failed_items: list) -> List[AbaScraperModel]:
    """
    Extract failure details for each failed test.
    
    For each failed test:
    1. Find test section by ID
    2. Extract error rows
    3. Parse action and log messages
    4. Handle special cases (Summary, CucumberTest)
    5. Extract sibling table data if present
    """
```

### 3. Message Extraction

Multiple extraction strategies for different failure types:

#### Failed Message Extraction

```python
def extract_failed_message_from_case_table(self, case_table) -> str:
    """
    Extract from case tables:
    - Regular <p> messages
    - Red font text from <pre> tags
    - Text from detailTableContentPass cells
    """
```

#### CheckServerJson Extraction

```python
def extract_failed_message_from_check_server_json(self, sibling) -> str:
    """
    Extract JSON diff from CheckServerJson failures.
    Looks for <table class="diff"> and <span class="diff_sub">
    """
```

#### Error Compare Cell Extraction

```python
def extract_texts_from_error_compare_cell(self, case_table) -> str:
    """
    Extract from error comparison cells.
    Handles <textarea class="comparisonTextarea">
    """
```

### 4. Deduplication Logic

```python
def review_and_add_if_not_match(
    self,
    new_log: str,
    action: str,
    results: list,
    scenario: str,
    type: str
):
    """
    Deduplicate logs using:
    1. Exact string matching
    2. Action-based grouping
    3. Similarity API (if enabled)
    
    If log is unique, add to results.
    If similar log exists, add scenario to existing entry.
    """
```

### 5. Special Handling

#### Memory Leak Detection

```python
def get_memory_leak_call_stacks(self, soup, results: list) -> str:
    """
    Extract memory leak call stacks from memoryLeakTable.
    Filters out Jenkins paths and duplicates.
    """
```

#### Assertion Errors

```python
def get_sibling_table_under_memory_leak_table(self, soup, results: list) -> str:
    """
    Extract assertion errors from table following memoryLeakTable.
    """
```

#### Summary Log Filtering

```python
def filter_logs_if_has_both_summary_and_detailed_logs_by_scenario(
    results: List[AbaScraperModel]
) -> List[AbaScraperModel]:
    """
    If both Summary and detailed logs exist for a scenario:
    - Prefer detailed logs
    - Fall back to Summary if no detailed logs
    - Limit to 5 distinct logs per scenario
    """
```

### 6. WebScraper (Base Class)

**Location**: `web_scraper.py`

Generic async web scraping utilities.

```python
class WebScraper:
    def __init__(self, concurrency_limit=20):
        self.client = httpx.AsyncClient(
            limits=httpx.Limits(max_connections=200, max_keepalive_connections=100),
            timeout=httpx.Timeout(60.0),
            follow_redirects=True
        )
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
    async def fetch_page(self, url: str) -> str:
        """Fetch page with automatic retry."""
    
    async def parse_html(self, html_content: str) -> BeautifulSoup:
        """Parse HTML using lxml parser."""
```

**Features**:
- Connection pooling (200 max connections)
- Automatic retries (3 attempts with exponential backoff)
- HTTP redirect following
- Context manager support

## Design Patterns

### 1. Template Method Pattern

The scraping process follows a template:
1. Fetch HTML
2. Parse HTML
3. Extract failed tests
4. Extract details for each test
5. Deduplicate
6. Cache results

### 2. Strategy Pattern

Different extraction strategies for different failure types:
- Case table extraction
- CheckServerJson extraction
- Error compare cell extraction

### 3. Caching Pattern

Multi-level caching:
- L1: In-memory cache (via `safe_cache_get/set`)
- L2: Persistent cache (30-day TTL)

## Performance Optimizations

1. **Connection Pooling**: Reuses HTTP connections
2. **Async I/O**: Non-blocking network operations
3. **Caching**: Avoids redundant scraping
4. **Batch Processing**: Can process multiple URLs concurrently

## Error Handling

- **Network Errors**: Retry up to 10 times
- **Parse Errors**: Log and return empty list
- **404 Errors**: Return special marker `{'log': '404'}`
- **Break Conditions**: Detect server errors and stop processing
