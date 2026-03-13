# qm_app/services/scraping/web_scraper.py
import httpx
from bs4 import BeautifulSoup
from qm_app.utils.retry import api_retry, async_circuit_breaker, external_api_breaker
from qm_app.utils.logger import app_logger as logger


class WebScraper:
    def __init__(self, concurrency_limit=20):
        self.client = None
        # self.semaphore = asyncio.Semaphore(concurrency_limit)

    async def __aenter__(self):
        self.client = httpx.AsyncClient(
            limits=httpx.Limits(max_connections=200, max_keepalive_connections=100),
            timeout=httpx.Timeout(60.0),
            follow_redirects=True  # Follow HTTP 302 redirects automatically
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()

    # async def safe_fetch(self, url):
    #     async with self.semaphore:
    #         response = await self.fetch_page(url)
    #         if response is None:
    #             raise Exception(f"Failed to fetch {url}")
    #         if response.status_code != 200:
    #             raise Exception(f"Failed to fetch {url}: HTTP {response.status_code}")
    #         return response.text
    @async_circuit_breaker(external_api_breaker)
    @api_retry
    async def fetch_page(self, url):
        """
        Fetch a web page and return its HTML content

        Args:
            url (str): The URL to fetch

        Returns:
            str: The HTML content of the page
        """
        try:
            response = await self.client.get(url)
            if response.status_code == 200:
                return response.text
            else:
                logger.warning(f"Failed to fetch {url}: HTTP {response.status_code}")
                return response.status_code if response.status_code == 404 else None
        except Exception as e:
            logger.error(f"Error fetching {url}: {str(e)}")
            return None

    async def parse_html(self, html_content):
        """
        Parse HTML content using BeautifulSoup

        Args:
            html_content (str): The HTML content to parse

        Returns:
            BeautifulSoup: The parsed HTML
        """
        if not html_content:
            return None

        return BeautifulSoup(html_content, 'lxml')
