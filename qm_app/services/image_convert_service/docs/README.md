# ImageConvertService - Architecture & Design

## Overview

The ImageConvertService is a dedicated service for converting internal image URLs to LLM-accessible formats. It handles image downloading, base64 encoding, format detection, and caching.

This service extracts and refactors the image conversion logic from `image_url_converter.py` into a reusable, modular service.

---

## Architecture

### Service Layers

```
┌─────────────────────────────────────────────────────────┐
│               ImageProcessor / Other Clients             │
│           (Visual Diff Analysis, Testing, etc.)          │
└────────────────────┬────────────────────────────────────┘
                     │ uses
                     ↓
┌─────────────────────────────────────────────────────────┐
│              ImageConvertService                         │
│            (High-Level Conversion API)                   │
│  • convert_image_url() - Single image                   │
│  • convert_batch_images() - Multiple images             │
│  • convert_test_case() - Test case images               │
│  • convert_test_group() - Test group images             │
└────────────────────┬────────────────────────────────────┘
                     │ uses
                     ↓
┌─────────────────────────────────────────────────────────┐
│              ImageDownloadService                        │
│            (Download & Format Detection)                 │
│  • download_image() - Download with retry               │
│  • check_accessibility() - Check if URL is accessible   │
│  • detect_mime_type() - Detect image format             │
└────────────────────┬────────────────────────────────────┘
                     │ uses
                     ↓
┌─────────────────────────────────────────────────────────┐
│              ImageEncodingService                        │
│            (Base64 Encoding Operations)                  │
│  • encode_to_base64() - Encode image bytes              │
│  • create_data_uri() - Create data URI                  │
│  • decode_from_base64() - Decode if needed              │
└─────────────────────────────────────────────────────────┘
```

### Component Details

#### 1. ImageEncodingService (Foundation)

**Purpose**: Base64 encoding/decoding operations

**Core Functions**:
- `encode_to_base64(image_bytes: bytes) -> str` - Encode to base64
- `create_data_uri(image_bytes: bytes, mime_type: str) -> str` - Create data URI
- `decode_from_base64(data_uri: str) -> bytes` - Decode if needed

**Responsibilities**:
- Base64 encoding/decoding
- Data URI creation
- Format validation

#### 2. ImageDownloadService (Download Layer)

**Purpose**: Download images with authentication and retry

**Core Functions**:
- `download_image(url: str, max_retries: int = 3) -> Optional[bytes]` - Download with retry (uses retry service)
- `check_accessibility(url: str) -> bool` - Check if URL is accessible
- `detect_mime_type(url: str, content: bytes) -> str` - Detect image format

**Responsibilities**:
- HTTP image downloading
- Authentication handling
- Retry logic with exponential backoff (via retry service)
- MIME type detection
- Size validation

#### 3. ImageConvertService (High-Level API)

**Purpose**: High-level image conversion operations

**Core Functions**:
- `convert_image_url(url: str, use_cache: Optional[bool] = None) -> Optional[str]` - Convert single image with optional caching
- `convert_batch_images(urls: List[str]) -> List[str]` - Convert multiple images


**Responsibilities**:
- Orchestrate conversion workflow
- Handle concurrency and rate limiting
- Redis caching for converted data URIs (30-minute TTL, optional)
- Database integration for skip logic
- Progress tracking

---

## Service Design

### 1. ImageEncodingService

```python
class ImageEncodingService:
    """Base64 encoding/decoding operations"""
    
    @staticmethod
    def encode_to_base64(image_bytes: bytes) -> str:
        """
        Encode image bytes to base64
        
        Args:
            image_bytes: Raw image bytes
        
        Returns:
            Base64 encoded string
        """
        return base64.b64encode(image_bytes).decode('ascii')
    
    @staticmethod
    def create_data_uri(
        image_bytes: bytes,
        mime_type: str = "image/png"
    ) -> str:
        """
        Create data URI from image bytes
        
        Args:
            image_bytes: Raw image bytes
            mime_type: MIME type (e.g., 'image/png')
        
        Returns:
            Data URI string (data:image/png;base64,...)
        """
        b64_encoded = ImageEncodingService.encode_to_base64(image_bytes)
        return f"data:{mime_type};base64,{b64_encoded}"
    
    @staticmethod
    def decode_from_base64(data_uri: str) -> bytes:
        """
        Decode base64 data URI to bytes
        
        Args:
            data_uri: Data URI string
        
        Returns:
            Decoded image bytes
        """
        # Extract base64 part from data URI
        if data_uri.startswith("data:"):
            b64_data = data_uri.split(",", 1)[1]
        else:
            b64_data = data_uri
        
        return base64.b64decode(b64_data)
```

---

### 2. ImageDownloadService

```python
from typing import Optional, Dict
import httpx
from qm_app.services.retry_service.retry_service import retry_with_backoff_async
from qm_app.utils.logger import get_logger

logger = get_logger(__name__)

class ImageDownloadService:
    """Image download with authentication and retry"""
    
    def __init__(
        self,
        credentials: Optional[Dict[str, str]] = None,
        max_image_size: int = 5 * 1024 * 1024,  # 5MB
        timeout: int = 120,
        max_retries: int = 3
    ):
        """
        Initialize download service
        
        Args:
            credentials: Dict with 'username' and 'password'
            max_image_size: Maximum image size in bytes
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts (default: 3)
        """
        self.credentials = credentials
        self.max_image_size = max_image_size
        self.timeout = timeout
        self.max_retries = max_retries
        self.auth_headers = self._build_auth_headers()
    
    def _build_auth_headers(self) -> Dict[str, str]:
        """Build Basic Auth headers from credentials"""
        if not self.credentials:
            return {}
        
        username = self.credentials.get('username', '')
        password = self.credentials.get('password', '')
        
        if username and password:
            auth_string = f"{username}:{password}"
            auth_bytes = auth_string.encode('ascii')
            auth_b64 = base64.b64encode(auth_bytes).decode('ascii')
            return {'Authorization': f'Basic {auth_b64}'}
        
        return {}
    
    async def check_accessibility(self, url: str) -> bool:
        """
        Check if URL is accessible
        
        Args:
            url: Image URL
        
        Returns:
            True if accessible (200 or 403), False otherwise
        """
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.head(url, follow_redirects=True)
                return response.status_code in [200, 403]
        except Exception:
            return False
    
    async def _download_image_attempt(self, url: str) -> bytes:g
        """
        Single download attempt (internal method)
        
        Args:
            url: Image URL
        
        Returns:
            Image bytes
        
        Raises:
            Exception: If download fails or image is too large
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                url,
                headers=self.auth_headers,
                follow_redirects=True
            )
            
            if response.status_code != 200:
                raise Exception(f"HTTP {response.status_code}: Failed to download image")
            
            content = response.content
            
            # Check size limit
            if len(content) > self.max_image_size:
                raise Exception(f"Image too large: {len(content)} bytes (max: {self.max_image_size})")
            
            return content
    
    async def download_image(
        self,
        url: str,
        max_retries: Optional[int] = None
    ) -> Optional[bytes]:
        """
        Download image with retry (uses retry service)
        
        Args:
            url: Image URL
            max_retries: Maximum retry attempts (defaults to self.max_retries)
        
        Returns:
            Image bytes or None if all attempts failed
        """
        if not url:
            return None
        
        retries = max_retries if max_retries is not None else self.max_retries
        
        async def _download_with_retry() -> bytes:
            """Download attempt wrapper for retry service"""
            return await self._download_image_attempt(url)
        
        try:
            image_bytes = await retry_with_backoff_async(
                func=_download_with_retry,
                logger_func=logger,
                max_retries=retries,
                initial_delay=1.0,
                backoff_factor=2.0
            )
            return image_bytes
        except Exception as e:
            logger.error(f"Download failed after {retries} attempts: {url} - {e}")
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
```

---

### 3. ImageConvertService

```python
from typing import Optional, List
import asyncio
import hashlib
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.utils.logger import image_service_logger as logger

# Cache TTL: 30 minutes
CACHE_TTL_SECONDS = 30 * 60

class ImageConvertService:
    """High-level image conversion operations"""
    
    def __init__(
        self,
        download_service: ImageDownloadService,
        encoding_service: ImageEncodingService = None,
        concurrency_limit: int = 10,
        use_db: bool = True,
        vision_model: str = "qwen/qwen3-vl-8b-instruct",
        use_cache: bool = False
    ):
        """
        Initialize conversion service
        
        Args:
            download_service: Image download service
            encoding_service: Image encoding service (optional)
            concurrency_limit: Max concurrent conversions
            use_db: Check database for existing results
            vision_model: Vision model for DB queries
            use_cache: Enable Redis caching for converted data URIs (default: False)
        """
        self.download_service = download_service
        self.encoding_service = encoding_service or ImageEncodingService()
        self.concurrency_limit = concurrency_limit
        self.use_db = use_db
        self.vision_model = vision_model
        self.use_cache = use_cache
        self.semaphore = asyncio.Semaphore(concurrency_limit)
    
    def _get_cache_key(self, url: str) -> str:
        """
        Generate cache key for image URL
        
        Args:
            url: Image URL
        
        Returns:
            Cache key string
        """
        url_hash = hashlib.sha256(url.encode('utf-8')).hexdigest()
        return f"image_convert:{url_hash}"
    
    async def convert_image_url(
        self,
        url: str,
        use_cache: Optional[bool] = None
    ) -> Optional[str]:
        """
        Convert single image URL to data URI with optional caching
        
        Args:
            url: Image URL
            use_cache: Override instance-level cache setting (defaults to self.use_cache)
        
        Returns:
            Data URI or None if failed
        """
        if not url:
            return None
        
        # Use method-level override if provided, otherwise use instance setting
        cache_enabled = use_cache if use_cache is not None else self.use_cache
        
        # Check cache first if enabled
        if cache_enabled:
            cache_key = self._get_cache_key(url)
            cached_data_uri = safe_cache_get(cache_key)
            if cached_data_uri:
                logger.info(f"Cache hit for image conversion: {url}")
                return cached_data_uri
            logger.debug(f"Cache miss for image conversion: {url}")
        
        async with self.semaphore:
            # Check accessibility
            is_accessible = await self.download_service.check_accessibility(url)
            if not is_accessible:
                logger.warning(f"Image not accessible: {url}")
                return None
            
            # Download with retry
            image_bytes = await self.download_service.download_image(url)
            if not image_bytes:
                return None
            
            # Detect MIME type
            mime_type = self.download_service.detect_mime_type(url, image_bytes)
            
            # Create data URI
            data_uri = self.encoding_service.create_data_uri(
                image_bytes,
                mime_type
            )
            
            # Store in cache if enabled and conversion successful
            if cache_enabled and data_uri:
                cache_key = self._get_cache_key(url)
                safe_cache_set(cache_key, data_uri, timeout=CACHE_TTL_SECONDS)
                logger.debug(f"Cached data URI: {url} (TTL: {CACHE_TTL_SECONDS}s)")
            
            logger.info(f"Converted image: {len(data_uri)} chars")
            return data_uri
    
    async def convert_batch_images(
        self,
        urls: List[str]
    ) -> List[Optional[str]]:
        """
        Convert multiple image URLs in parallel
        
        Args:
            urls: List of image URLs
        
        Returns:
            List of data URIs (None for failed conversions)
        """
        tasks = [self.convert_image_url(url) for url in urls]
        results = await asyncio.gather(*tasks)
        return results
    

## Configuration

### Configuration File

**config/image_convert.yaml**:
```yaml
image_convert:
  concurrency_limit: 10
  max_image_size: 5242880  # 5MB in bytes
  timeout: 120
  max_retries: 3
  use_db_cache: true
  use_cache: false  # Enable Redis caching for converted data URIs (TTL: 30min)
  default_vision_model: qwen/qwen3-vl-8b-instruct
```
### Environment Variables

---

## Usage Examples

### Example 1: Convert Single Image with Caching

```python
from qm_app.services.image_convert_service import (
    ImageConvertService,
    ImageDownloadService,
    ImageEncodingService
)

# Create services with caching enabled
download_service = ImageDownloadService(
    credentials={'username': 'user', 'password': 'pass'},
    max_image_size=5 * 1024 * 1024,
    timeout=120
)

convert_service = ImageConvertService(
    download_service=download_service,
    concurrency_limit=10,
    use_cache=True  # Enable Redis caching (30min TTL)
)

# Convert image (will use cache if available)
data_uri = await convert_service.convert_image_url(
    "https://example.com/image.png"
)

print(f"Converted: {len(data_uri)} chars")
```

### Example 1b: Cache Override per Request

```python
# Create service with caching disabled by default
convert_service = ImageConvertService(
    download_service=download_service,
    use_cache=False
)

# Convert with cache enabled for this specific call
data_uri = await convert_service.convert_image_url(
    "https://example.com/image.png",
    use_cache=True  # Override instance setting
)

# Convert without cache (even if instance has caching enabled)
data_uri = await convert_service.convert_image_url(
    "https://example.com/image.png",
    use_cache=False  # Override instance setting
)
```


---

## Error Handling

### Exception Hierarchy

```python
class ImageConvertError(Exception):
    """Base exception for image conversion errors"""

class ImageDownloadError(ImageConvertError):
    """Image download failed"""

class ImageEncodingError(ImageConvertError):
    """Image encoding failed"""

class ImageSizeError(ImageConvertError):
    """Image too large"""
```

---

## Testing Strategy

### Unit Tests
- Test `ImageEncodingService` independently
- Test `ImageDownloadService` with mocked HTTP
- Test `ImageConvertService` with mocked dependencies

### Integration Tests
- Test with real image URLs
- Test with ImageProcessor
- Test end-to-end workflow

---

## Performance Metrics

### Conversion Performance
- Single image: ~150ms (download + encode)
- Batch (10 images): ~200ms (parallel download)
- Test case (3 images): ~180ms

### Resource Usage
- Memory: ~10MB per image (temporarily)
- Network: ~5MB max per image
- Concurrency: 10 parallel downloads (configurable)

---



