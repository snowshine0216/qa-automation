# Confluence Service

Confluence integration with content extraction, search, and caching.

## Quick Start

```python
from qm_app.services.confluence_service import ConfluenceService

service = ConfluenceService()

# Get page with extracted content (default)
page = await service.get_page_by_id_async("123456")

print(page.title)
print(page.plain_text)                    # Extracted plain text
print(len(page.extracted_content.images)) # Extracted images
print(len(page.extracted_content.urls))   # Extracted URLs
print(len(page.extracted_content.tables)) # Extracted tables
```

## Page Retrieval

```python
# By ID
page = await service.get_page_by_id_async("123456")

# By URL
page = await service.get_page_by_url_async("https://confluence.example.com/wiki/spaces/TEAM/pages/123456")

# By title
page = await service.get_page_by_title_async(space_key="TEAM", title="My Page")

# Batch fetch
pages = await service.batch_get_pages_async(["123", "456", "789"])
```

## Customizing Extraction

```python
from qm_app.services.confluence_service.models import ContentExtractionOptions

# Only extract what you need
options = ContentExtractionOptions(
    extract_plain_text=True,
    extract_images=False,
    extract_urls=False,
    extract_tables=True,
)
page = await service.get_page_by_id_async("123456", extraction_options=options)

# Skip extraction entirely
page = await service.get_page_by_id_async("123456", extract_content=False)
```

## Page Operations

```python
# Create page
page = await service.create_page_async(
    space_key="TEAM",
    title="New Page",
    body="<p>Content here</p>",
)

# Update page
page = await service.update_page_async(
    page_id="123456",
    body="<p>Updated content</p>",
)

# Delete page
await service.delete_page_async("123456")
```

## Search

```python
from qm_app.services.confluence_service import ConfluenceSearchService

search = ConfluenceSearchService()

# CQL search
results = await search.search_pages_async(
    cql='space = "TEAM" AND title ~ "API"',
    limit=50,
)
```

## Configuration

Set in `.env`:

```bash
CONFLUENCE_SERVER=https://your-company.atlassian.net/wiki
CONFLUENCE_EMAIL=your-email@company.com
CONFLUENCE_API_TOKEN=your-api-token
```

## Testing

```bash
# Run tests
pytest qm_app/services/confluence_service/tests/ -v

# Manual testing
python qm_app/services/confluence_service/tests/debug_playground_confluence_service.py
python qm_app/services/confluence_service/tests/debug_playground_enriched_page.py
```
