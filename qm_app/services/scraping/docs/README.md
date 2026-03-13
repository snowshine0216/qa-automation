# Web Scraping Service Documentation

## Overview

The Scraping Service provides robust, async web scraping capabilities for extracting test failure information from ABA test result pages. It features intelligent parsing, caching, and retry logic.

## Key Features

- **Async Web Scraping**: Non-blocking HTTP requests with `httpx`
- **Intelligent Parsing**: Extracts structured data from HTML using BeautifulSoup
- **Retry Logic**: Automatic retry with exponential backoff using `tenacity`
- **Caching**: Multi-level caching to avoid redundant scraping
- **Error Handling**: Robust error handling with detailed logging
- **Similarity Detection**: Deduplicates similar failure messages

## Directory Structure

- `aba_scraper.py`: Main scraper for ABA test results (645 lines)
- `web_scraper.py`: Generic web scraping utilities
- `models/`: Data models for scraped content

## Quick Start

```python
from qm_app.services.scraping.aba_scraper import AbaScraper

scraper = AbaScraper(debug=False)

# Scrape a single URL
results = await scraper.process_url('11.5.0600.0100/Regression/T123/Linux/output.html')

# Scrape by result link
link, log_data = await scraper.crawl_log_by_link(result_link)
```

Refer to the following documents for more details:

- [Components](components.md)
- [API Usage](api_usage.md)
- [Future Enhancements](future_enhancements.md)
