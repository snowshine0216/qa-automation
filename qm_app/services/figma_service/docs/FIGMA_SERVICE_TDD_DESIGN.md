# Figma Service - TDD Design Document

> **Implementation Status**: ✅ **COMPLETED** (2026-01-23)
>
> All components implemented and tested. See `docs/README.md` for usage guide.

## 1. Overview

### 1.1 Objective

Create a `FigmaService` to fetch Figma design files, export images, and convert them to base64 data URIs for LLM vision model processing. This service will be used by the QA Plan Service's `fetch_figma_design_tool`.

### 1.2 Key Requirements

| Requirement                 | Details                                                        |
| --------------------------- | -------------------------------------------------------------- |
| **URL Parsing**             | Support full Figma URLs and raw `file_key`/`node_ids`          |
| **Rate Limiting**           | Respect Figma's 60 req/min limit with rate limiter             |
| **Retry + Circuit Breaker** | Use `qm_app/utils/retry.py` patterns                           |
| **Base64 Conversion**       | Convert images to base64 data URIs using `ImageStorageService` |
| **Depth Control**           | Configurable max depth for file fetching                       |

### 1.3 Design Principles

- **Functional & Pure**: Each extraction function is pure, testable in isolation
- **Modular**: Functions are 10-20 lines, single responsibility
- **Configurable**: All settings via dataclass + YAML (following `qa_defects_config_models.py` pattern)
- **Immutable**: Return new objects, no mutation

---

## 2. Architecture

### 2.1 Module Structure

```
qm_app/services/figma_service/
├── __init__.py                     # Export public API
├── figma_service.py                # Main async service
├── figma_base_service.py           # HTTP client, auth, singleton
├── exceptions.py                   # FigmaServiceError, FigmaAuthError, etc.
├── url_parser.py                   # Parse Figma URLs to file_key/node_ids
├── rate_limiter.py                 # Token bucket rate limiter
├── models/
│   ├── __init__.py
│   ├── figma_config_models.py      # Configuration dataclasses
│   └── figma_response_models.py    # FigmaFile, FigmaNode, FigmaImage, FigmaDesignResult
├── docs/
│   └── FIGMA_SERVICE_TDD_DESIGN.md
└── tests/
    ├── test_figma_service.py
    ├── test_url_parser.py
    ├── test_rate_limiter.py
    └── test_figma_service_integration.py
```

### 2.2 Data Flow

```
User Input (URL or file_key)
          │
          ▼
    parse_figma_url()          ← Pure function
          │
          ▼
    FigmaService.fetch_design_complete()
          │
    ┌─────┴─────┐
    ▼           ▼
get_file()   export_images()   ← Rate limited + retry
    │           │
    ▼           ▼
parse_nodes()  download_parallel()  ← Via ImageStorageService.download_service
    │           │
    └─────┬─────┘
          ▼
    generate_base64_data_uri() ← Pure function from ImageStorageService
          │
          ▼
    FigmaDesignResult
```

---

## 3. Configuration Models

### 3.1 YAML Configuration

```yaml
# config/figma_config.yaml

figma:
  # Authentication
  access_token: ${FIGMA_ACCESS_TOKEN} # From environment
  base_url: https://api.figma.com

  # Request settings
  timeout_seconds: 30
  max_depth: 3 # Limit tree depth

  # Image export settings
  image_format: png # png, svg, jpg, pdf
  image_scale: 2.0 # 1x, 2x, 3x
  max_concurrent_downloads: 5 # Parallel image downloads
  max_total_image_size_mb: 50 # Stop processing if total image size exceeds this limit

  # Rate limiting (Figma: 60 req/min)
  rate_limit:
    requests_per_minute: 60
    burst_size: 10

  # Retry settings
  retry:
    max_attempts: 5
    min_wait: 0.5
    max_wait: 60.0
    jitter: 2.0

  # Circuit breaker
  circuit_breaker:
    fail_max: 5
    reset_timeout: 30
```

### 3.2 Configuration Dataclasses

```python
# File: qm_app/services/figma_service/models/figma_config_models.py

"""
Figma Service - Configuration Models

Frozen dataclasses for loading configuration from YAML files.
Pattern follows qa_defects_config_models.py.

Usage:
    from qm_app.services.configuration_service import get_config_service
    config_service = get_config_service()
    figma_config = FigmaConfig.from_config(config_service)
"""

from dataclasses import dataclass
from qm_app.services.configuration_service import ConfigurationService


@dataclass(frozen=True)
class FigmaConfig:
    """Main Figma API configuration."""
    access_token: str
    base_url: str
    timeout_seconds: int
    max_depth: int
    image_format: str
    image_scale: float
    max_concurrent_downloads: int
    max_total_image_size_mb: float  # Stop processing if total image size exceeds this limit

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'FigmaConfig':
        """Load from config/figma_config.yaml."""
        config = config_service.get_config("figma_config")
        figma = config.get("figma", {})

        return cls(
            access_token=figma.get("access_token", ""),
            base_url=figma.get("base_url", "https://api.figma.com"),
            timeout_seconds=figma.get("timeout_seconds", 30),
            max_depth=figma.get("max_depth", 3),
            image_format=figma.get("image_format", "png"),
            image_scale=figma.get("image_scale", 2.0),
            max_concurrent_downloads=figma.get("max_concurrent_downloads", 5),
            max_total_image_size_mb=figma.get("max_total_image_size_mb", 50.0),
        )


@dataclass(frozen=True)
class FigmaRateLimitConfig:
    """Rate limiting configuration."""
    requests_per_minute: int
    burst_size: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'FigmaRateLimitConfig':
        config = config_service.get_config("figma_config")
        rate_limit = config.get("figma", {}).get("rate_limit", {})

        return cls(
            requests_per_minute=rate_limit.get("requests_per_minute", 60),
            burst_size=rate_limit.get("burst_size", 10),
        )


@dataclass(frozen=True)
class FigmaRetryConfig:
    """Retry configuration for Figma API calls."""
    max_attempts: int
    min_wait: float
    max_wait: float
    jitter: float

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'FigmaRetryConfig':
        config = config_service.get_config("figma_config")
        retry = config.get("figma", {}).get("retry", {})

        return cls(
            max_attempts=retry.get("max_attempts", 5),
            min_wait=retry.get("min_wait", 0.5),
            max_wait=retry.get("max_wait", 60.0),
            jitter=retry.get("jitter", 2.0),
        )


@dataclass(frozen=True)
class FigmaCircuitBreakerConfig:
    """Circuit breaker configuration."""
    fail_max: int
    reset_timeout: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'FigmaCircuitBreakerConfig':
        config = config_service.get_config("figma_config")
        cb = config.get("figma", {}).get("circuit_breaker", {})

        return cls(
            fail_max=cb.get("fail_max", 5),
            reset_timeout=cb.get("reset_timeout", 30),
        )
```

---

## 4. Response Models

```python
# File: qm_app/services/figma_service/models/figma_response_models.py

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class FigmaNode(BaseModel):
    """Represents a Figma node (frame, component, etc.)."""
    id: str
    name: str
    type: str                              # FRAME, COMPONENT, TEXT, GROUP, etc.
    children: list["FigmaNode"] = Field(default_factory=list)
    visible: bool = True


class FigmaImage(BaseModel):
    """Represents an exported Figma image with base64 data URI for LLM processing."""
    node_id: str
    node_name: str
    figma_export_url: str                  # Original Figma export URL
    base64_data_uri: Optional[str] = None  # Base64 data URI for LLM vision models
    content_type: str = "image/png"        # MIME type
    format: str = "png"
    scale: float = 2.0
    size_bytes: int = 0                    # Size of downloaded image in bytes


class FigmaDesignResult(BaseModel):
    """Complete result from fetching a Figma design."""
    file_key: str
    file_name: str
    last_modified: datetime
    version: str
    thumbnail_url: Optional[str] = None
    nodes: list[FigmaNode] = Field(default_factory=list)
    images: list[FigmaImage] = Field(default_factory=list)

    # Metadata
    total_nodes: int = 0
    renderable_nodes: int = 0
    fetch_duration_seconds: float = 0.0

    # Image size tracking
    total_image_size_bytes: int = 0                      # Total size of all downloaded images
    max_total_image_size_reached: bool = False           # True if processing stopped due to size limit
    images_skipped_due_to_size_limit: int = 0            # Number of images not processed due to limit


class ParsedFigmaUrl(BaseModel):
    """Result of parsing a Figma URL."""
    file_key: str
    node_ids: list[str] = Field(default_factory=list)
    is_prototype: bool = False
    branch_key: Optional[str] = None
```

---

## 5. Pure Functions

### 5.1 URL Parser

```python
# File: qm_app/services/figma_service/url_parser.py

"""
Figma URL Parser - Pure functions for parsing Figma URLs.

Supports:
- https://www.figma.com/file/{file_key}/{title}
- https://www.figma.com/design/{file_key}/{title}
- https://www.figma.com/file/{file_key}?node-id={node_id}
- https://www.figma.com/proto/{file_key}/...
- Raw file_key string
"""

import re
from urllib.parse import urlparse, parse_qs
from typing import Tuple, Optional

from qm_app.services.figma_service.models.figma_response_models import ParsedFigmaUrl


# Regex patterns for Figma URLs
FIGMA_FILE_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?figma\.com/"
    r"(?:file|design|proto)/([a-zA-Z0-9]+)"
)
FIGMA_NODE_ID_PATTERN = re.compile(r"(\d+-\d+)")
FILE_KEY_PATTERN = re.compile(r"^[a-zA-Z0-9]{22}$")


def parse_figma_url(url_or_key: str) -> ParsedFigmaUrl:
    """
    Parse Figma URL or file key into structured components.

    Pure function: No side effects, deterministic output.

    Args:
        url_or_key: Full Figma URL or raw file key

    Returns:
        ParsedFigmaUrl with file_key, node_ids, etc.

    Raises:
        ValueError: If URL/key is invalid

    Examples:
        >>> parse_figma_url("https://figma.com/file/abc123/MyDesign?node-id=1-2")
        ParsedFigmaUrl(file_key='abc123', node_ids=['1-2'], ...)

        >>> parse_figma_url("abc123XYZ789012345678")
        ParsedFigmaUrl(file_key='abc123XYZ789012345678', node_ids=[], ...)
    """
    url_or_key = url_or_key.strip()

    # Check if it's a raw file key (22 alphanumeric chars)
    if FILE_KEY_PATTERN.match(url_or_key):
        return ParsedFigmaUrl(file_key=url_or_key)

    # Parse as URL
    match = FIGMA_FILE_PATTERN.search(url_or_key)
    if not match:
        raise ValueError(f"Invalid Figma URL or file key: {url_or_key}")

    file_key = match.group(1)
    is_prototype = "/proto/" in url_or_key

    # Extract node IDs from query params
    parsed = urlparse(url_or_key)
    query_params = parse_qs(parsed.query)
    node_ids = _extract_node_ids(query_params)

    return ParsedFigmaUrl(
        file_key=file_key,
        node_ids=node_ids,
        is_prototype=is_prototype,
    )


def _extract_node_ids(query_params: dict) -> list[str]:
    """Extract node IDs from query parameters."""
    node_id_param = query_params.get("node-id", [])
    if not node_id_param:
        return []

    # Node IDs can be comma-separated
    raw_ids = ",".join(node_id_param)
    return [nid.strip() for nid in raw_ids.split(",") if nid.strip()]


def is_valid_figma_url(url: str) -> bool:
    """Check if a string is a valid Figma URL or file key."""
    try:
        parse_figma_url(url)
        return True
    except ValueError:
        return False
```

### 5.2 Rate Limiter

```python
# File: qm_app/services/figma_service/rate_limiter.py

"""
Token Bucket Rate Limiter for Figma API.

Implements async-safe rate limiting with configurable tokens per minute.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TokenBucketRateLimiter:
    """
    Async-safe token bucket rate limiter.

    Args:
        tokens_per_minute: Maximum requests per minute
        burst_size: Maximum burst capacity
    """
    tokens_per_minute: int = 60
    burst_size: int = 10
    _tokens: float = field(init=False)
    _last_refill: float = field(init=False)
    _lock: asyncio.Lock = field(init=False, default_factory=asyncio.Lock)

    def __post_init__(self):
        self._tokens = float(self.burst_size)
        self._last_refill = time.monotonic()

    @property
    def _refill_rate(self) -> float:
        """Tokens added per second."""
        return self.tokens_per_minute / 60.0

    async def acquire(self, tokens: int = 1) -> float:
        """
        Acquire tokens, waiting if necessary.

        Returns:
            Wait time in seconds (0 if no wait needed)
        """
        async with self._lock:
            self._refill()
            wait_time = 0.0

            if self._tokens < tokens:
                # Calculate wait time
                tokens_needed = tokens - self._tokens
                wait_time = tokens_needed / self._refill_rate
                await asyncio.sleep(wait_time)
                self._refill()

            self._tokens -= tokens
            return wait_time

    def _refill(self) -> None:
        """Refill tokens based on elapsed time."""
        now = time.monotonic()
        elapsed = now - self._last_refill
        tokens_to_add = elapsed * self._refill_rate
        self._tokens = min(self.burst_size, self._tokens + tokens_to_add)
        self._last_refill = now

    @property
    def available_tokens(self) -> float:
        """Current available tokens (approximate)."""
        return self._tokens
```

---

## 6. Service Implementation

### 6.1 Exceptions

```python
# File: qm_app/services/figma_service/exceptions.py

class FigmaServiceError(Exception):
    """Base exception for Figma service errors."""
    pass


class FigmaAuthError(FigmaServiceError):
    """Authentication/authorization error (401/403)."""
    pass


class FigmaNotFoundError(FigmaServiceError):
    """Resource not found (404)."""
    pass


class FigmaRateLimitError(FigmaServiceError):
    """Rate limit exceeded (429)."""
    pass


class FigmaInvalidUrlError(FigmaServiceError):
    """Invalid Figma URL or file key."""
    pass
```

### 6.2 Base Service (HTTP Client)

```python
# File: qm_app/services/figma_service/figma_base_service.py

"""
Figma Base Service - HTTP client with auth, retry, and circuit breaker.

Reuses patterns from qm_app/utils/retry.py and circuit_breaker.py.
"""

import httpx
from typing import Optional, Dict, Any

from qm_app.utils.retry import create_retry_decorator, api_retry
from qm_app.utils.circuit_breaker import (
    create_circuit_breaker,
    async_circuit_breaker,
    register_circuit_breaker,
)
from qm_app.utils.logger import app_logger as logger

from qm_app.services.figma_service.models.figma_config_models import (
    FigmaConfig,
    FigmaRetryConfig,
    FigmaCircuitBreakerConfig,
)
from qm_app.services.figma_service.exceptions import (
    FigmaAuthError,
    FigmaNotFoundError,
    FigmaRateLimitError,
    FigmaServiceError,
)
from qm_app.services.figma_service.rate_limiter import TokenBucketRateLimiter


# Create Figma-specific circuit breaker
figma_breaker = create_circuit_breaker(
    name="figma_api",
    fail_max=5,
    reset_timeout=30,
)
register_circuit_breaker(figma_breaker)


class FigmaBaseService:
    """
    Base HTTP client for Figma API with resilience patterns.

    Features:
    - Token-based authentication
    - Rate limiting (token bucket)
    - Retry with exponential backoff
    - Circuit breaker for fail-fast
    """
    _instance: Optional["FigmaBaseService"] = None

    def __new__(cls, *args, **kwargs):
        """Singleton pattern."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
        self,
        config: Optional[FigmaConfig] = None,
        retry_config: Optional[FigmaRetryConfig] = None,
        rate_limiter: Optional[TokenBucketRateLimiter] = None,
    ):
        if hasattr(self, "_initialized") and self._initialized:
            return

        self.config = config or self._load_config()
        self.retry_config = retry_config or self._load_retry_config()

        self._client = httpx.AsyncClient(
            base_url=self.config.base_url,
            headers={"X-FIGMA-TOKEN": self.config.access_token},
            timeout=self.config.timeout_seconds,
        )

        self._rate_limiter = rate_limiter or TokenBucketRateLimiter(
            tokens_per_minute=60,
            burst_size=10,
        )

        self._initialized = True
        logger.info(f"FigmaBaseService initialized: base_url={self.config.base_url}")

    def _load_config(self) -> FigmaConfig:
        from qm_app.services.configuration_service import get_config_service
        return FigmaConfig.from_config(get_config_service())

    def _load_retry_config(self) -> FigmaRetryConfig:
        from qm_app.services.configuration_service import get_config_service
        return FigmaRetryConfig.from_config(get_config_service())

    @async_circuit_breaker(figma_breaker)
    async def _get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict:
        """
        Perform GET request with rate limiting, retry, and circuit breaker.

        Args:
            endpoint: API endpoint (e.g., "/v1/files/{key}")
            params: Query parameters

        Returns:
            JSON response as dict

        Raises:
            FigmaAuthError: On 401/403
            FigmaNotFoundError: On 404
            FigmaRateLimitError: On 429
            FigmaServiceError: On other errors
        """
        # Rate limit
        await self._rate_limiter.acquire()

        # Retry decorator
        figma_retry = create_retry_decorator(
            max_attempts=self.retry_config.max_attempts,
            min_wait=self.retry_config.min_wait,
            max_wait=self.retry_config.max_wait,
            jitter=self.retry_config.jitter,
        )

        @figma_retry
        async def _do_request():
            response = await self._client.get(endpoint, params=params)
            return self._handle_response(response)

        return await _do_request()

    def _handle_response(self, response: httpx.Response) -> Dict:
        """Handle HTTP response and raise appropriate exceptions."""
        if response.status_code == 200:
            return response.json()
        if response.status_code in (401, 403):
            raise FigmaAuthError(f"Authentication failed: {response.status_code}")
        if response.status_code == 404:
            raise FigmaNotFoundError(f"Resource not found: {response.url}")
        if response.status_code == 429:
            raise FigmaRateLimitError("Rate limit exceeded")
        response.raise_for_status()
        return {}

    async def close(self) -> None:
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()
            logger.debug("FigmaBaseService HTTP client closed")
```

### 6.3 Main Figma Service

```python
# File: qm_app/services/figma_service/figma_service.py

"""
Figma Service - High-level API for fetching Figma designs.

Orchestrates file fetching, image export, and base64 conversion.
Uses ImageStorageService as the single abstraction layer for:
- Image downloading (via ImageStorageService.download_service)
- Base64 data URI generation (via generate_base64_data_uri)
"""

import asyncio
import time
from datetime import datetime
from typing import Optional, List

from qm_app.utils.logger import app_logger as logger

from qm_app.services.figma_service.figma_base_service import FigmaBaseService
from qm_app.services.figma_service.url_parser import parse_figma_url
from qm_app.services.figma_service.models.figma_config_models import FigmaConfig
from qm_app.services.figma_service.models.figma_response_models import (
    FigmaDesignResult,
    FigmaNode,
    FigmaImage,
    ParsedFigmaUrl,
)


# Renderable node types (can be exported as images)
RENDERABLE_TYPES = {"FRAME", "COMPONENT", "COMPONENT_SET", "GROUP", "INSTANCE", "VECTOR"}


class FigmaService(FigmaBaseService):
    """
    High-level Figma API service.

    Usage:
        service = FigmaService()
        result = await service.fetch_design_complete(
            "https://figma.com/file/abc123/MyDesign"
        )
    """

    async def fetch_design_complete(
        self,
        url_or_key: str,
        node_ids: Optional[List[str]] = None,
        export_images: bool = True,
    ) -> FigmaDesignResult:
        """
        Fetch complete Figma design with optional image export.

        This is the main entry point for the fetch_figma_design_tool.
        Images are always converted to base64 data URIs for LLM processing.

        Args:
            url_or_key: Figma URL or file key
            node_ids: Optional specific node IDs (overrides URL node-id param)
            export_images: Whether to export renderable nodes as images

        Returns:
            FigmaDesignResult with nodes and images (with base64_data_uri)
        """
        start_time = time.monotonic()

        # Parse URL
        parsed = parse_figma_url(url_or_key)
        file_key = parsed.file_key
        effective_node_ids = node_ids or parsed.node_ids

        logger.info(f"Fetching Figma design: file_key={file_key}, nodes={effective_node_ids}")

        # Fetch file/nodes metadata
        if effective_node_ids:
            result = await self._get_file_nodes(file_key, effective_node_ids)
        else:
            result = await self._get_file(file_key)

        # Export images if requested
        if export_images:
            renderable_ids = self._extract_renderable_node_ids(result.nodes)
            if renderable_ids:
                images = await self._export_images(file_key, renderable_ids)

                # Download and convert to base64 (with size limit enforcement)
                images, size_info = await self._convert_images_to_base64(images)

                result.images = images
                result.renderable_nodes = len(renderable_ids)
                result.total_image_size_bytes = size_info["total_size_bytes"]
                result.max_total_image_size_reached = size_info["limit_reached"]
                result.images_skipped_due_to_size_limit = size_info["images_skipped"]

        result.fetch_duration_seconds = time.monotonic() - start_time

        # Log with size limit info
        if result.max_total_image_size_reached:
            logger.warning(
                f"Figma design fetched: {result.total_nodes} nodes, {len(result.images)} images "
                f"(SIZE LIMIT REACHED: {result.total_image_size_bytes / 1024 / 1024:.2f}MB, "
                f"{result.images_skipped_due_to_size_limit} images skipped)"
            )
        else:
            logger.info(f"Figma design fetched: {result.total_nodes} nodes, {len(result.images)} images")

        return result

    async def _get_file(self, file_key: str) -> FigmaDesignResult:
        """Fetch full file with depth limit."""
        params = {"depth": self.config.max_depth}
        data = await self._get(f"/v1/files/{file_key}", params)
        return self._parse_file_response(file_key, data)

    async def _get_file_nodes(self, file_key: str, node_ids: List[str]) -> FigmaDesignResult:
        """Fetch specific nodes."""
        ids_str = ",".join(node_ids)
        data = await self._get(f"/v1/files/{file_key}/nodes", {"ids": ids_str})
        return self._parse_nodes_response(file_key, data)

    async def _export_images(
        self,
        file_key: str,
        node_ids: List[str],
    ) -> List[FigmaImage]:
        """Export nodes as images via Figma API."""
        if not node_ids:
            return []

        ids_str = ",".join(node_ids)
        params = {
            "ids": ids_str,
            "format": self.config.image_format,
            "scale": self.config.image_scale,
        }

        data = await self._get(f"/v1/images/{file_key}", params)
        image_urls = data.get("images", {})

        return [
            FigmaImage(
                node_id=nid,
                node_name=nid,  # TODO: Map to actual names
                figma_export_url=url,
                format=self.config.image_format,
                scale=self.config.image_scale,
            )
            for nid, url in image_urls.items()
            if url  # Skip null URLs
        ]

    async def _convert_images_to_base64(
        self,
        images: List[FigmaImage],
    ) -> tuple[List[FigmaImage], dict]:
        """
        Download images and convert to base64 data URIs with size limit enforcement.

        Uses ImageStorageService for downloading and base64 conversion.
        This centralizes image handling through a single service abstraction.

        Returns:
            Tuple of (processed images list, size_info dict with tracking data)
            size_info contains:
            - total_size_bytes: Total size of all downloaded images
            - limit_reached: True if processing stopped due to max_total_image_size_mb
            - images_skipped: Number of images not processed due to limit
        """
        from qm_app.services.storage.image_storage_service import (
            get_figma_image_storage,
            generate_base64_data_uri,
        )

        size_info = {
            "total_size_bytes": 0,
            "limit_reached": False,
            "images_skipped": 0,
        }

        if not images:
            return images, size_info

        # Calculate max size in bytes
        max_size_bytes = self.config.max_total_image_size_mb * 1024 * 1024

        # Use Figma-specific storage service (handles download + base64 conversion)
        storage_service = get_figma_image_storage()

        # Track total size across all downloads (thread-safe with lock)
        total_size_lock = asyncio.Lock()
        total_size = 0
        limit_reached = False

        async def convert_one(image: FigmaImage) -> FigmaImage:
            nonlocal total_size, limit_reached

            # Check if limit already reached before processing
            async with total_size_lock:
                if limit_reached:
                    return image  # Return unprocessed

            try:
                # Use ImageStorageService's download_service for downloading
                image_bytes = await storage_service.download_service.download_image(
                    image.figma_export_url
                )
                if not image_bytes:
                    logger.warning(f"Failed to download Figma image: {image.figma_export_url}")
                    return image

                image_size = len(image_bytes)

                # Check if adding this image would exceed the limit
                async with total_size_lock:
                    if limit_reached:
                        return image  # Return unprocessed
                    if total_size + image_size > max_size_bytes:
                        limit_reached = True
                        logger.warning(
                            f"Max total image size limit reached ({self.config.max_total_image_size_mb}MB). "
                            f"Stopping image processing at {total_size / 1024 / 1024:.2f}MB."
                        )
                        return image  # Return unprocessed

                    total_size += image_size

                # Detect content type using storage service's download service
                content_type = storage_service.download_service.detect_mime_type(
                    image.figma_export_url, image_bytes
                )

                # Generate base64 data URI using ImageStorageService pure function
                base64_data_uri = generate_base64_data_uri(image_bytes, content_type)

                return image.model_copy(update={
                    "base64_data_uri": base64_data_uri,
                    "content_type": content_type,
                    "size_bytes": image_size,
                })

            except Exception as e:
                logger.error(f"Failed to convert image {image.node_id}: {e}")
                return image

        # Parallel download with concurrency limit
        semaphore = asyncio.Semaphore(self.config.max_concurrent_downloads)

        async def convert_with_semaphore(img: FigmaImage) -> FigmaImage:
            async with semaphore:
                return await convert_one(img)

        processed_images = await asyncio.gather(*[convert_with_semaphore(img) for img in images])

        # Count skipped images (those without base64_data_uri after processing)
        images_skipped = sum(1 for img in processed_images if img.base64_data_uri is None)

        size_info = {
            "total_size_bytes": total_size,
            "limit_reached": limit_reached,
            "images_skipped": images_skipped if limit_reached else 0,
        }

        return processed_images, size_info

    # =========================================================================
    # Pure parsing functions
    # =========================================================================

    def _parse_file_response(self, file_key: str, data: dict) -> FigmaDesignResult:
        """Parse /v1/files response."""
        nodes = self._parse_node_tree(data.get("document", {}))
        return FigmaDesignResult(
            file_key=file_key,
            file_name=data.get("name", ""),
            last_modified=datetime.fromisoformat(
                data.get("lastModified", "").replace("Z", "+00:00")
            ),
            version=data.get("version", ""),
            thumbnail_url=data.get("thumbnailUrl"),
            nodes=nodes,
            total_nodes=self._count_nodes(nodes),
        )

    def _parse_nodes_response(self, file_key: str, data: dict) -> FigmaDesignResult:
        """Parse /v1/files/{key}/nodes response."""
        nodes_data = data.get("nodes", {})
        nodes = []
        for node_id, node_info in nodes_data.items():
            if node_info and node_info.get("document"):
                nodes.extend(self._parse_node_tree(node_info["document"]))

        return FigmaDesignResult(
            file_key=file_key,
            file_name=data.get("name", ""),
            last_modified=datetime.fromisoformat(
                data.get("lastModified", "").replace("Z", "+00:00")
            ),
            version=data.get("version", ""),
            nodes=nodes,
            total_nodes=self._count_nodes(nodes),
        )

    def _parse_node_tree(self, node_data: dict, depth: int = 0) -> List[FigmaNode]:
        """Recursively parse node tree with depth limit."""
        if not node_data or depth > self.config.max_depth:
            return []

        node = FigmaNode(
            id=node_data.get("id", ""),
            name=node_data.get("name", ""),
            type=node_data.get("type", ""),
            visible=node_data.get("visible", True),
        )

        children_data = node_data.get("children", [])
        node.children = []
        for child_data in children_data:
            node.children.extend(self._parse_node_tree(child_data, depth + 1))

        return [node]

    def _extract_renderable_node_ids(self, nodes: List[FigmaNode]) -> List[str]:
        """Extract IDs of nodes that can be rendered as images."""
        renderable = []
        for node in self._flatten_nodes(nodes):
            if node.type in RENDERABLE_TYPES and node.visible:
                renderable.append(node.id)
        return renderable

    def _flatten_nodes(self, nodes: List[FigmaNode]) -> List[FigmaNode]:
        """Flatten node tree into list."""
        result = []
        for node in nodes:
            result.append(node)
            result.extend(self._flatten_nodes(node.children))
        return result

    def _count_nodes(self, nodes: List[FigmaNode]) -> int:
        """Count total nodes in tree."""
        return len(self._flatten_nodes(nodes))
```

---

## 7. Test Strategy

### 7.1 Test File Structure

```
qm_app/services/figma_service/tests/
├── __init__.py
├── test_url_parser.py              # Unit tests for URL parsing
├── test_rate_limiter.py            # Unit tests for rate limiter
├── test_figma_config_models.py     # Unit tests for config loading
├── test_figma_service.py           # Unit tests with mocked HTTP
└── test_figma_service_integration.py  # Integration tests (optional, requires API token)
```

### 7.2 Test Cases

#### URL Parser Tests (test_url_parser.py)

| Test ID | Case Type | Description                      |
| ------- | --------- | -------------------------------- |
| UP-01   | Happy     | Parse standard file URL          |
| UP-02   | Happy     | Parse design URL (new format)    |
| UP-03   | Happy     | Parse URL with node-id param     |
| UP-04   | Happy     | Parse URL with multiple node-ids |
| UP-05   | Happy     | Parse prototype URL              |
| UP-06   | Happy     | Parse raw 22-char file key       |
| UP-07   | Negative  | Invalid URL raises ValueError    |
| UP-08   | Negative  | Empty string raises ValueError   |
| UP-09   | Edge      | URL with trailing slash          |
| UP-10   | Edge      | URL with URL-encoded characters  |

#### Rate Limiter Tests (test_rate_limiter.py)

| Test ID | Case Type | Description                          |
| ------- | --------- | ------------------------------------ |
| RL-01   | Happy     | Acquire within burst limit (no wait) |
| RL-02   | Happy     | Acquire refills tokens over time     |
| RL-03   | Negative  | Acquire exceeds burst (waits)        |
| RL-04   | Edge      | Concurrent acquires respect limit    |
| RL-05   | Edge      | Available tokens property accurate   |

#### Figma Service Tests (test_figma_service.py)

| Test ID | Case Type | Description                                        |
| ------- | --------- | -------------------------------------------------- |
| FS-01   | Happy     | fetch_design_complete with URL                     |
| FS-02   | Happy     | fetch_design_complete with file key                |
| FS-03   | Happy     | fetch_design_complete with node_ids                |
| FS-04   | Happy     | Export images returns FigmaImage list              |
| FS-05   | Happy     | Images converted to base64_data_uri                |
| FS-06   | Negative  | Auth error (401) raises FigmaAuthError             |
| FS-07   | Negative  | Not found (404) raises FigmaNotFoundError          |
| FS-08   | Negative  | Rate limit (429) triggers retry                    |
| FS-09   | Negative  | Circuit breaker opens after failures               |
| FS-10   | Edge      | Empty file (no nodes)                              |
| FS-11   | Edge      | Deep node tree respects max_depth                  |
| FS-12   | Edge      | No renderable nodes skips image export             |
| FS-13   | Negative  | Download failure keeps original image (no base64)  |
| FS-14   | Happy     | Content type correctly detected                    |
| FS-15   | Edge      | Total image size within limit (no truncation)      |
| FS-16   | Edge      | Total image size exceeds limit (processing stops)  |
| FS-17   | Edge      | Result includes size limit metadata when reached   |
| FS-18   | Edge      | images_skipped_due_to_size_limit count is accurate |

### 7.3 Test Stub Examples

```python
# File: qm_app/services/figma_service/tests/test_url_parser.py

import pytest
from qm_app.services.figma_service.url_parser import (
    parse_figma_url,
    is_valid_figma_url,
)


class TestParseFigmaUrl:
    """Tests for parse_figma_url function."""

    # UP-01: Happy - Parse standard file URL
    def test_parse_standard_file_url(self):
        url = "https://www.figma.com/file/abc123XYZ789012345678/MyDesign"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"
        assert result.node_ids == []
        assert not result.is_prototype

    # UP-03: Happy - Parse URL with node-id
    def test_parse_url_with_node_id(self):
        url = "https://figma.com/file/abc123XYZ789012345678/Design?node-id=1-234"
        result = parse_figma_url(url)
        assert result.file_key == "abc123XYZ789012345678"
        assert result.node_ids == ["1-234"]

    # UP-06: Happy - Parse raw file key
    def test_parse_raw_file_key(self):
        file_key = "abc123XYZ789012345678"
        result = parse_figma_url(file_key)
        assert result.file_key == file_key
        assert result.node_ids == []

    # UP-07: Negative - Invalid URL
    def test_invalid_url_raises_error(self):
        with pytest.raises(ValueError, match="Invalid Figma URL"):
            parse_figma_url("https://google.com/not-figma")

    # UP-08: Negative - Empty string
    def test_empty_string_raises_error(self):
        with pytest.raises(ValueError):
            parse_figma_url("")


class TestIsValidFigmaUrl:
    """Tests for is_valid_figma_url function."""

    def test_valid_url_returns_true(self):
        assert is_valid_figma_url("https://figma.com/file/abc123XYZ789012345678/Test")

    def test_invalid_url_returns_false(self):
        assert not is_valid_figma_url("https://google.com")
```

```python
# File: qm_app/services/figma_service/tests/test_figma_service.py

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime

from qm_app.services.figma_service.figma_service import FigmaService
from qm_app.services.figma_service.exceptions import (
    FigmaAuthError,
    FigmaNotFoundError,
)


@pytest.fixture
def mock_config():
    """Create mock FigmaConfig."""
    config = MagicMock()
    config.base_url = "https://api.figma.com"
    config.access_token = "test-token"
    config.timeout_seconds = 30
    config.max_depth = 3
    config.image_format = "png"
    config.image_scale = 2.0
    config.max_concurrent_downloads = 5
    config.max_total_image_size_mb = 50.0  # Default 50MB limit
    return config


@pytest.fixture
def figma_service(mock_config):
    """Create FigmaService with mocked config."""
    with patch.object(FigmaService, '_load_config', return_value=mock_config):
        with patch.object(FigmaService, '_load_retry_config'):
            service = FigmaService.__new__(FigmaService)
            service.config = mock_config
            service._rate_limiter = MagicMock()
            service._rate_limiter.acquire = AsyncMock(return_value=0)
            return service


class TestFigmaServiceFetchDesign:
    """Tests for FigmaService.fetch_design_complete."""

    # FS-01: Happy - fetch with URL
    @pytest.mark.asyncio
    async def test_fetch_design_with_url(self, figma_service):
        mock_response = {
            "name": "Test Design",
            "lastModified": "2024-01-01T00:00:00Z",
            "version": "123",
            "document": {"id": "0:0", "name": "Document", "type": "DOCUMENT"},
        }

        with patch.object(figma_service, '_get', new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_response

            result = await figma_service.fetch_design_complete(
                "https://figma.com/file/abc123XYZ789012345678/Test",
                export_images=False,
            )

            assert result.file_name == "Test Design"
            assert result.file_key == "abc123XYZ789012345678"

    # FS-05: Happy - Images converted to base64_data_uri
    @pytest.mark.asyncio
    async def test_images_converted_to_base64(self, figma_service):
        """Verify images are converted to base64 data URIs using ImageStorageService."""
        from qm_app.services.figma_service.models.figma_response_models import FigmaImage

        mock_image = FigmaImage(
            node_id="1-1",
            node_name="Frame 1",
            figma_export_url="https://s3.figma.com/test.png",
        )

        # Mock get_figma_image_storage factory and its download_service property
        mock_bytes = b"fake-png-bytes"
        with patch('qm_app.services.figma_service.figma_service.get_figma_image_storage') as mock_factory:
            mock_storage = MagicMock()
            mock_download = MagicMock()
            mock_download.download_image = AsyncMock(return_value=mock_bytes)
            mock_download.detect_mime_type.return_value = "image/png"
            mock_storage.download_service = mock_download
            mock_factory.return_value = mock_storage

            with patch('qm_app.services.figma_service.figma_service.generate_base64_data_uri') as mock_base64:
                mock_base64.return_value = "data:image/png;base64,ZmFrZS1wbmctYnl0ZXM="

                result, size_info = await figma_service._convert_images_to_base64([mock_image])

                assert len(result) == 1
                assert result[0].base64_data_uri == "data:image/png;base64,ZmFrZS1wbmctYnl0ZXM="
                assert result[0].content_type == "image/png"
                assert result[0].size_bytes == len(mock_bytes)
                assert size_info["limit_reached"] is False
                assert size_info["total_size_bytes"] == len(mock_bytes)

    # FS-06: Negative - Auth error
    @pytest.mark.asyncio
    async def test_auth_error_raises_exception(self, figma_service):
        with patch.object(figma_service, '_get', new_callable=AsyncMock) as mock_get:
            mock_get.side_effect = FigmaAuthError("Unauthorized")

            with pytest.raises(FigmaAuthError):
                await figma_service.fetch_design_complete("abc123XYZ789012345678")

    # FS-13: Negative - Download failure keeps original image
    @pytest.mark.asyncio
    async def test_download_failure_keeps_original(self, figma_service):
        """Verify failed downloads return original image without base64."""
        from qm_app.services.figma_service.models.figma_response_models import FigmaImage

        mock_image = FigmaImage(
            node_id="1-1",
            node_name="Frame 1",
            figma_export_url="https://s3.figma.com/test.png",
        )

        with patch('qm_app.services.figma_service.figma_service.get_figma_image_storage') as mock_factory:
            mock_storage = MagicMock()
            mock_download = MagicMock()
            mock_download.download_image = AsyncMock(return_value=None)  # Download fails
            mock_storage.download_service = mock_download
            mock_factory.return_value = mock_storage

            result, size_info = await figma_service._convert_images_to_base64([mock_image])

            assert len(result) == 1
            assert result[0].base64_data_uri is None  # Original unchanged

    # FS-15: Edge - Total image size within limit (no truncation)
    @pytest.mark.asyncio
    async def test_images_within_size_limit(self, figma_service):
        """Verify all images processed when total size is within limit."""
        from qm_app.services.figma_service.models.figma_response_models import FigmaImage

        mock_images = [
            FigmaImage(node_id="1-1", node_name="Frame 1", figma_export_url="https://s3.figma.com/1.png"),
            FigmaImage(node_id="1-2", node_name="Frame 2", figma_export_url="https://s3.figma.com/2.png"),
        ]

        # Each image is 1MB, limit is 50MB (default)
        mock_bytes = b"x" * (1 * 1024 * 1024)  # 1MB

        with patch('qm_app.services.figma_service.figma_service.get_figma_image_storage') as mock_factory:
            mock_storage = MagicMock()
            mock_download = MagicMock()
            mock_download.download_image = AsyncMock(return_value=mock_bytes)
            mock_download.detect_mime_type.return_value = "image/png"
            mock_storage.download_service = mock_download
            mock_factory.return_value = mock_storage

            with patch('qm_app.services.figma_service.figma_service.generate_base64_data_uri') as mock_base64:
                mock_base64.return_value = "data:image/png;base64,..."

                result, size_info = await figma_service._convert_images_to_base64(mock_images)

                assert len(result) == 2
                assert all(img.base64_data_uri is not None for img in result)
                assert size_info["limit_reached"] is False
                assert size_info["images_skipped"] == 0
                assert size_info["total_size_bytes"] == 2 * 1024 * 1024  # 2MB total

    # FS-16: Edge - Total image size exceeds limit (processing stops)
    @pytest.mark.asyncio
    async def test_images_exceed_size_limit(self, figma_service):
        """Verify processing stops when total size exceeds limit."""
        from qm_app.services.figma_service.models.figma_response_models import FigmaImage

        # Set a low limit for testing (5MB)
        figma_service.config = MagicMock()
        figma_service.config.max_total_image_size_mb = 5.0
        figma_service.config.max_concurrent_downloads = 1  # Sequential for predictable order

        mock_images = [
            FigmaImage(node_id="1-1", node_name="Frame 1", figma_export_url="https://s3.figma.com/1.png"),
            FigmaImage(node_id="1-2", node_name="Frame 2", figma_export_url="https://s3.figma.com/2.png"),
            FigmaImage(node_id="1-3", node_name="Frame 3", figma_export_url="https://s3.figma.com/3.png"),
        ]

        # Each image is 3MB, limit is 5MB - only first 1 should fit
        mock_bytes = b"x" * (3 * 1024 * 1024)  # 3MB

        with patch('qm_app.services.figma_service.figma_service.get_figma_image_storage') as mock_factory:
            mock_storage = MagicMock()
            mock_download = MagicMock()
            mock_download.download_image = AsyncMock(return_value=mock_bytes)
            mock_download.detect_mime_type.return_value = "image/png"
            mock_storage.download_service = mock_download
            mock_factory.return_value = mock_storage

            with patch('qm_app.services.figma_service.figma_service.generate_base64_data_uri') as mock_base64:
                mock_base64.return_value = "data:image/png;base64,..."

                result, size_info = await figma_service._convert_images_to_base64(mock_images)

                assert size_info["limit_reached"] is True
                assert size_info["images_skipped"] >= 1  # At least 1 image skipped
                # First image processed, subsequent images skipped
                processed_count = sum(1 for img in result if img.base64_data_uri is not None)
                assert processed_count == 1  # Only first 3MB image fits in 5MB limit

    # FS-17: Edge - Result includes size limit metadata when reached
    @pytest.mark.asyncio
    async def test_result_includes_size_limit_metadata(self, figma_service):
        """Verify FigmaDesignResult includes size limit tracking fields."""
        from qm_app.services.figma_service.models.figma_response_models import FigmaImage

        # Set a low limit for testing
        figma_service.config = MagicMock()
        figma_service.config.max_total_image_size_mb = 1.0  # 1MB limit
        figma_service.config.max_concurrent_downloads = 1
        figma_service.config.max_depth = 3
        figma_service.config.image_format = "png"
        figma_service.config.image_scale = 2.0

        # 2MB image exceeds 1MB limit
        mock_bytes = b"x" * (2 * 1024 * 1024)

        with patch.object(figma_service, '_get', new_callable=AsyncMock) as mock_get:
            mock_get.return_value = {
                "name": "Test Design",
                "lastModified": "2024-01-01T00:00:00Z",
                "version": "123",
                "document": {
                    "id": "0:0",
                    "name": "Document",
                    "type": "DOCUMENT",
                    "children": [
                        {"id": "1:1", "name": "Frame 1", "type": "FRAME", "visible": True},
                        {"id": "1:2", "name": "Frame 2", "type": "FRAME", "visible": True},
                    ]
                },
                "images": {"1:1": "https://s3.figma.com/1.png", "1:2": "https://s3.figma.com/2.png"},
            }

            with patch.object(figma_service, '_export_images', new_callable=AsyncMock) as mock_export:
                mock_export.return_value = [
                    FigmaImage(node_id="1:1", node_name="Frame 1", figma_export_url="https://s3.figma.com/1.png"),
                    FigmaImage(node_id="1:2", node_name="Frame 2", figma_export_url="https://s3.figma.com/2.png"),
                ]

                with patch('qm_app.services.figma_service.figma_service.get_figma_image_storage') as mock_factory:
                    mock_storage = MagicMock()
                    mock_download = MagicMock()
                    mock_download.download_image = AsyncMock(return_value=mock_bytes)
                    mock_download.detect_mime_type.return_value = "image/png"
                    mock_storage.download_service = mock_download
                    mock_factory.return_value = mock_storage

                    with patch('qm_app.services.figma_service.figma_service.generate_base64_data_uri') as mock_base64:
                        mock_base64.return_value = "data:image/png;base64,..."

                        result = await figma_service.fetch_design_complete(
                            "https://figma.com/file/abc123XYZ789012345678/Test",
                            export_images=True,
                        )

                        # Verify size limit metadata is included in result
                        assert hasattr(result, 'max_total_image_size_reached')
                        assert hasattr(result, 'total_image_size_bytes')
                        assert hasattr(result, 'images_skipped_due_to_size_limit')
                        assert result.max_total_image_size_reached is True
                        assert result.images_skipped_due_to_size_limit >= 1
```

---

## 8. Debug Playground

```python
# File: qm_app/services/figma_service/tests/debug_playground_figma_service.py

"""
Debug playground for testing FigmaService interactively.

Usage:
    cd qm_app
    source .venv/bin/activate
    python -m services.figma_service.tests.debug_playground_figma_service
"""

import asyncio
import os


async def main():
    from qm_app.services.figma_service.figma_service import FigmaService
    from qm_app.services.figma_service.url_parser import parse_figma_url

    # Test URL parsing
    print("=== URL Parsing Test ===")
    test_urls = [
        "https://www.figma.com/file/abc123XYZ789012345678/MyDesign",
        "https://figma.com/design/xyz789ABC123456789012/NewDesign?node-id=1-234",
        "abc123XYZ789012345678",
    ]

    for url in test_urls:
        try:
            result = parse_figma_url(url)
            print(f"✓ {url[:50]}... -> file_key={result.file_key}, nodes={result.node_ids}")
        except ValueError as e:
            print(f"✗ {url[:50]}... -> Error: {e}")

    # Test Figma API (requires FIGMA_ACCESS_TOKEN env var)
    token = os.getenv("FIGMA_ACCESS_TOKEN")
    if token:
        print("\n=== Figma API Test ===")
        service = FigmaService()

        # Replace with a real file key for testing
        file_key = os.getenv("FIGMA_TEST_FILE_KEY", "YOUR_FILE_KEY_HERE")

        try:
            result = await service.fetch_design_complete(
                file_key,
                export_images=True,  # Set True to test image export with base64
            )
            print(f"✓ File: {result.file_name}")
            print(f"  Nodes: {result.total_nodes}")
            print(f"  Images: {len(result.images)}")
            print(f"  Duration: {result.fetch_duration_seconds:.2f}s")

            # Show size limit information
            print(f"  Total image size: {result.total_image_size_bytes / 1024 / 1024:.2f}MB")
            if result.max_total_image_size_reached:
                print(f"  ⚠️  SIZE LIMIT REACHED - {result.images_skipped_due_to_size_limit} images skipped")

            # Check if base64 data URIs were generated
            for img in result.images[:3]:  # Show first 3
                has_base64 = img.base64_data_uri is not None
                size_kb = img.size_bytes / 1024 if img.size_bytes else 0
                uri_preview = img.base64_data_uri[:50] + "..." if has_base64 else "None"
                print(f"    - {img.node_name}: base64={has_base64}, size={size_kb:.1f}KB ({uri_preview})")

        except Exception as e:
            print(f"✗ API Error: {e}")

        await service.close()
    else:
        print("\n⚠ Set FIGMA_ACCESS_TOKEN to test API calls")


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 9. Verification Checklist

### Manual Verification

- [ ] Parse various Figma URL formats
- [ ] Fetch a real Figma file (requires token)
- [ ] Export images and verify format/scale
- [ ] Verify images are converted to base64 data URIs
- [ ] Test rate limiting by making rapid requests
- [ ] Verify circuit breaker opens after failures

### Automated Verification

```bash
# Run unit tests
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
source .venv/bin/activate
pytest qm_app/services/figma_service/tests/ -v

# Run with coverage
pytest qm_app/services/figma_service/tests/ --cov=qm_app/services/figma_service --cov-report=html
```

---

## 10. Implementation Order

| Phase | Component                                             | Priority |
| ----- | ----------------------------------------------------- | -------- |
| 1     | `figma_config_models.py` + `config/figma_config.yaml` | P0       |
| 2     | `figma_response_models.py`                            | P0       |
| 3     | `exceptions.py`                                       | P0       |
| 4     | `url_parser.py` + tests                               | P0       |
| 5     | `rate_limiter.py` + tests                             | P1       |
| 6     | `figma_base_service.py`                               | P0       |
| 7     | `figma_service.py` + tests                            | P0       |
| 8     | Integration tests                                     | P2       |
| 9     | `__init__.py` exports                                 | P0       |

---

## 11. Dependencies

### Existing (Reuse)

- `qm_app/utils/retry.py` - Retry decorators and `create_retry_decorator`
- `qm_app/utils/circuit_breaker.py` - Circuit breaker patterns
- `qm_app/services/storage/image_storage_service.py` - Image downloading, storage, and base64 conversion
  - `ImageStorageService` - Main service for image handling
  - `ImageStorageConfig` - Configuration dataclass
  - `generate_base64_data_uri()` - Pure function for base64 data URI generation
- `qm_app/services/configuration_service/` - YAML config loading

**Note**: We use `ImageStorageService` as the single abstraction layer for all image operations.
It internally manages `ImageDownloadService` via its `download_service` property, so we don't
directly depend on `ImageDownloadService` in FigmaService.

### New (To Install)

None - all dependencies already exist in the project.
