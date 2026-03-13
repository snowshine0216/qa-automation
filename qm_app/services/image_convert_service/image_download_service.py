from typing import Optional, Dict, Tuple
import html
import httpx
from qm_app.utils.retry import api_retry, async_circuit_breaker, image_service_breaker
from qm_app.utils.logger import app_logger as logger


class ImageDownloadService:
    """
    Image download service with authentication, retry, and circuit breaker.

    Features:
    - HTTP Basic Auth support
    - Automatic retry with exponential backoff via @api_retry
    - Circuit breaker pattern for resilience via @async_circuit_breaker
    - Size limit enforcement
    - HTML entity decoding for URLs

    Usage:
        service = ImageDownloadService(credentials={'username': 'user', 'password': 'pass'})
        image_bytes = await service.download_image('https://example.com/image.png')
    """

    def __init__(
        self,
        credentials: Optional[Dict[str, str]] = None,
        max_image_size: int = 5 * 1024 * 1024,  # 5MB
        timeout: int = 120,
    ):
        """
        Initialize download service.

        Args:
            credentials: Dict with 'username' and 'password' for Basic Auth
            max_image_size: Maximum image size in bytes (default: 5MB)
            timeout: Request timeout in seconds (default: 120)
        """
        self.credentials = credentials
        self.max_image_size = max_image_size
        self.timeout = timeout
        self.auth = self._build_auth()

    def _build_auth(self) -> Optional[Tuple[str, str]]:
        """
        Build auth tuple from credentials for httpx.

        Uses httpx's built-in auth parameter which handles Basic Auth
        properly (similar to requests.get(url, auth=(username, password))).

        Returns:
            Tuple of (username, password) or None if no credentials
        """
        if not self.credentials:
            return None

        username = self.credentials.get('username', '')
        password = self.credentials.get('password', '')

        if username and password:
            return (username, password)

        return None

    def _normalize_url(self, url: str) -> str:
        """
        Normalize URL by decoding HTML entities.

        Confluence and other systems may return URLs with HTML-encoded characters
        (e.g., &amp; instead of &). This method decodes them for proper HTTP requests.

        Args:
            url: Raw URL that may contain HTML entities

        Returns:
            URL with HTML entities decoded
        """
        return html.unescape(url)

    @async_circuit_breaker(image_service_breaker)
    @api_retry
    async def check_accessibility(self, url: str) -> bool:
        """
        Check if URL is accessible

        Args:
            url: Image URL

        Returns:
            True if accessible (200, 401, or 403), False otherwise.
            401 is included because some servers require auth on GET but not HEAD.

        Retry:
            3 attempts with exponential backoff (4-15 seconds)
        """
        try:
            normalized_url = self._normalize_url(url)
            async with httpx.AsyncClient(timeout=10.0, auth=self.auth) as client:
                response = await client.head(normalized_url, follow_redirects=True)
                # Include 401 as accessible - auth may work on GET request
                return response.status_code in [200, 401, 403]
        except Exception:
            return False

    @async_circuit_breaker(image_service_breaker)
    @api_retry
    async def _download_image_attempt(self, url: str) -> bytes:
        """
        Single download attempt with retry and circuit breaker.

        Uses @api_retry decorator (5 attempts, 0.5-60s exponential backoff)
        and circuit breaker for resilience.

        Args:
            url: Image URL (will be normalized internally)

        Returns:
            Image bytes

        Raises:
            httpx.HTTPStatusError: If HTTP request fails (triggers retry)
            ValueError: If image exceeds size limit (not retried)
        """
        normalized_url = self._normalize_url(url)
        async with httpx.AsyncClient(timeout=self.timeout, auth=self.auth) as client:
            response = await client.get(
                normalized_url,
                follow_redirects=True
            )
            response.raise_for_status()

            content = response.content

            # Check size limit - ValueError is not retried
            if len(content) > self.max_image_size:
                raise ValueError(
                    f"Image too large: {len(content)} bytes (max: {self.max_image_size})"
                )

            return content

    async def download_image(self, url: str) -> Optional[bytes]:
        """
        Download image with automatic retry and circuit breaker.

        Retry behavior is handled by @api_retry decorator:
        - 5 attempts with exponential backoff (0.5-60s)
        - Retries on transient HTTP errors (5xx, 429, timeouts)
        - Does NOT retry on 4xx client errors

        Args:
            url: Image URL

        Returns:
            Image bytes or None if all attempts failed
        """
        if not url:
            return None

        try:
            return await self._download_image_attempt(url)
        except ValueError as e:
            # Size limit exceeded - log warning, don't retry
            logger.warning(f"Image size limit exceeded: {url} - {e}")
            return None
        except Exception as e:
            logger.error(f"Download failed after retries: {url} - {e}")
            return None

    def detect_mime_type(self, url: str, content: bytes) -> str:
        """
        Detect MIME type from URL or content

        Args:
            url: Image URL
            content: Image bytes

        Returns:
            MIME type string
        """
        # Try from URL extension
        url_lower = url.lower()
        if url_lower.endswith(('.jpg', '.jpeg')):
            return "image/jpeg"
        elif url_lower.endswith('.png'):
            return "image/png"
        elif url_lower.endswith('.gif'):
            return "image/gif"
        elif url_lower.endswith('.webp'):
            return "image/webp"

        # Try from content (magic bytes)
        if content.startswith(b'\x89PNG'):
            return "image/png"
        elif content.startswith(b'\xFF\xD8\xFF'):
            return "image/jpeg"
        elif content.startswith(b'GIF87a') or content.startswith(b'GIF89a'):
            return "image/gif"

        # Default
        return "image/png"
