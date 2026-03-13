# Scraping Service

Web scraping utilities for ABA data extraction and content parsing.

## Overview

Provides:
- ABA-specific scraping
- General web scraping
- HTML parsing
- Data extraction

## Quick Start

```python
from qm_app.services.scraping import ABAScraperService

scraper = ABAScraperService()

# Scrape build data
data = await scraper.scrape_build_data(
    job_url='https://jenkins.example.com/job/MyJob/123'
)
```

## Running Tests

```bash
pytest qm_app/services/scraping/tests/ -v
```

## Support

For issues, check test files or open an issue.
