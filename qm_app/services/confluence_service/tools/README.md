# Confluence Content Tools

OpenAI Agent SDK tools for extracting Confluence page content for LLM consumption.

## Tools Available

| Tool | Description |
|:---|:---|
| `fetch_confluence_content_tool` | Fetch and extract content from a single Confluence page |
| `fetch_confluence_contents_batch_tool` | Batch-fetch content from multiple pages (max 20) |

## Features

- **Token-aware chunking** - Large pages are automatically split into LLM-friendly chunks
- **Circuit breaker protection** - Automatic failover when Confluence API is unavailable
- **Retry with backoff** - Transient failures are automatically retried
- **Structured output** - Returns Pydantic models with tables, URLs, and plain text

## Usage

```python
from qm_app.services.confluence_service.tools import (
    fetch_confluence_content_tool,
    fetch_confluence_contents_batch_tool,
)

# Single page fetch
result = await fetch_confluence_content_tool(
    page_identifier="123456",  # or full URL
    extract_plain_text=True,
    extract_tables=True,
    extract_urls=True,
)

# Batch fetch
batch_result = await fetch_confluence_contents_batch_tool(
    page_identifiers=["123456", "789012"],
    max_concurrent=5,
)
```

## Output Models

- `ConfluenceContentResult` - Single page extraction result
- `ConfluenceBatchContentResult` - Batch extraction result
- `ConfluenceContentChunk` - Individual content chunk (for large pages)
- `ConfluenceUrlInfo` - Extracted URL with context
- `ConfluenceTableInfo` - Table metadata

## Running Tests

```bash
# Activate virtual environment
source .venv/bin/activate

# Run Confluence tool tests
python -m pytest qm_app/services/confluence_service/tests/test_fetch_content_tool.py -v

# Run TextContentChunker tests
python -m pytest qm_app/utils/tests/test_text_chunker.py -v

# Run all related tests
python -m pytest qm_app/services/confluence_service/tests/ qm_app/utils/tests/test_text_chunker.py -v
```

## Debug Playground

For manual testing with real Confluence pages:

```bash
source .venv/bin/activate
python -m qm_app.services.confluence_service.tools.debug_playground
```

## Architecture

```
tools/
├── __init__.py           # Package exports
├── models.py             # Pydantic output models
├── content_adapter.py    # ChunkableContent adapter
├── fetch_content_tool.py # Tool implementations
├── debug_playground.py   # Interactive testing
└── README.md            # This file
```

## Related Components

- `qm_app/services/shared/text_chunker.py` - Generic token-aware chunking
- `qm_app/utils/circuit_breaker.py` - Circuit breaker (`confluence_breaker`)
