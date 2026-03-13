# ImageConvertService - Implementation Checklist

## Overview

This checklist provides step-by-step implementation guidance for creating the ImageConvertService with its layered architecture (Encoding, Download, Convert).

---

## Phase 1: Foundation - ImageEncodingService

### Step 1.1: Create Exception Classes

**File**: `qm_app/services/image_convert_service/exceptions.py`

```python
"""Custom exceptions for image conversion service"""


class ImageConvertError(Exception):
    """Base exception for image conversion errors"""
    pass


class ImageDownloadError(ImageConvertError):
    """Image download failed"""
    def __init__(self, message: str, url: str, status_code: int = 0):
        self.url = url
        self.status_code = status_code
        super().__init__(message)


class ImageEncodingError(ImageConvertError):
    """Image encoding failed"""
    pass


class ImageSizeError(ImageConvertError):
    """Image exceeds size limit"""
    def __init__(self, message: str, actual_size: int, max_size: int):
        self.actual_size = actual_size
        self.max_size = max_size
        super().__init__(message)


class ImageAccessibilityError(ImageConvertError):
    """Image URL not accessible"""
    pass
```

**Checklist**:
- [ ] Create exceptions.py
- [ ] Define exception hierarchy
- [ ] Add docstrings and custom attributes
- [ ] Test import: `from qm_app.services.image_convert_service.exceptions import ImageConvertError`

---

### Step 1.2: Create ImageEncodingService

**File**: `qm_app/services/image_convert_service/image_encoding_service.py`

```python
"""
Image Encoding Service
Handles base64 encoding/decoding and data URI creation
"""

import base64
from typing import Optional
from qm_app.utils.logger import visual_diff_logger as logger
from qm_app.services.image_convert_service.exceptions import ImageEncodingError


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
        
        Raises:
            ImageEncodingError: If encoding fails
        """
        try:
            encoded = base64.b64encode(image_bytes).decode('ascii')
            logger.debug(f"Encoded {len(image_bytes)} bytes to base64")
            return encoded
        except Exception as e:
            logger.error(f"Base64 encoding failed: {e}")
            raise ImageEncodingError(f"Encoding failed: {e}")
    
    @staticmethod
    def create_data_uri(
        image_bytes: bytes,
        mime_type: str = "image/png"
    ) -> str:
        """
        Create data URI from image bytes
        
        Args:
            image_bytes: Raw image bytes
            mime_type: MIME type (default: image/png)
        
        Returns:
            Data URI string (data:image/png;base64,...)
        
        Raises:
            ImageEncodingError: If creation fails
        """
        try:
            b64_encoded = ImageEncodingService.encode_to_base64(image_bytes)
            data_uri = f"data:{mime_type};base64,{b64_encoded}"
            logger.debug(f"Created data URI: {len(data_uri)} chars")
            return data_uri
        except Exception as e:
            logger.error(f"Data URI creation failed: {e}")
            raise ImageEncodingError(f"Data URI creation failed: {e}")
    
    @staticmethod
    def decode_from_base64(data_uri: str) -> bytes:
        """
        Decode base64 data URI to bytes
        
        Args:
            data_uri: Data URI string or base64 string
        
        Returns:
            Decoded image bytes
        
        Raises:
            ImageEncodingError: If decoding fails
        """
        try:
            # Extract base64 part from data URI
            if data_uri.startswith("data:"):
                b64_data = data_uri.split(",", 1)[1]
            else:
                b64_data = data_uri
            
            decoded = base64.b64decode(b64_data)
            logger.debug(f"Decoded {len(decoded)} bytes from base64")
            return decoded
        except Exception as e:
            logger.error(f"Base64 decoding failed: {e}")
            raise ImageEncodingError(f"Decoding failed: {e}")
    
    @staticmethod
    def is_data_uri(url: str) -> bool:
        """
        Check if string is a data URI
        
        Args:
            url: URL or data URI string
        
        Returns:
            True if data URI, False otherwise
        """
        return url.startswith("data:image/")
```

**Checklist**:
- [ ] Create image_encoding_service.py
- [ ] Implement encode_to_base64()
- [ ] Implement create_data_uri()
- [ ] Implement decode_from_base64()
- [ ] Implement is_data_uri() helper
- [ ] Add logging and error handling
- [ ] Add docstrings

---

### Step 1.3: Test ImageEncodingService

**File**: `qm_app/services/image_convert_service/tests/test_image_encoding_service.py`

```python
import pytest
from qm_app.services.image_convert_service.image_encoding_service import ImageEncodingService
from qm_app.services.image_convert_service.exceptions import ImageEncodingError


def test_encode_to_base64():
    """Test base64 encoding"""
    test_bytes = b"Hello, World!"
    encoded = ImageEncodingService.encode_to_base64(test_bytes)
    
    assert isinstance(encoded, str)
    assert len(encoded) > 0


def test_create_data_uri():
    """Test data URI creation"""
    test_bytes = b"\x89PNG\r\n\x1a\n"  # PNG header
    data_uri = ImageEncodingService.create_data_uri(test_bytes, "image/png")
    
    assert data_uri.startswith("data:image/png;base64,")
    assert len(data_uri) > 30


def test_decode_from_base64():
    """Test base64 decoding"""
    test_bytes = b"Hello, World!"
    encoded = ImageEncodingService.encode_to_base64(test_bytes)
    
    # Decode from plain base64
    decoded = ImageEncodingService.decode_from_base64(encoded)
    assert decoded == test_bytes
    
    # Decode from data URI
    data_uri = f"data:image/png;base64,{encoded}"
    decoded2 = ImageEncodingService.decode_from_base64(data_uri)
    assert decoded2 == test_bytes


def test_is_data_uri():
    """Test data URI detection"""
    assert ImageEncodingService.is_data_uri("data:image/png;base64,abc123")
    assert ImageEncodingService.is_data_uri("data:image/jpeg;base64,xyz")
    assert not ImageEncodingService.is_data_uri("https://example.com/image.png")
    assert not ImageEncodingService.is_data_uri("not-a-url")


def test_encode_invalid_data():
    """Test encoding error handling"""
    with pytest.raises(ImageEncodingError):
        # Pass invalid type (should raise error)
        ImageEncodingService.encode_to_base64(None)
```

**Checklist**:
- [ ] Create test_image_encoding_service.py
- [ ] Test encode_to_base64()
- [ ] Test create_data_uri()
- [ ] Test decode_from_base64()
- [ ] Test is_data_uri()
- [ ] Test error handling
- [ ] Run tests: `pytest qm_app/services/image_convert_service/tests/test_image_encoding_service.py`

---

## Phase 2: Download Layer - ImageDownloadService

### Step 2.1: Create ImageDownloadService (Basic Structure)

**File**: `qm_app/services/image_convert_service/image_download_service.py`

```python
"""
Image Download Service
Handles image downloading with authentication, retry, and format detection
"""

import asyncio
import base64
import httpx
from typing import Optional, Dict
from qm_app.utils.logger import visual_diff_logger as logger
from qm_app.services.image_convert_service.exceptions import (
    ImageDownloadError,
    ImageSizeError,
    ImageAccessibilityError
)


class ImageDownloadService:
    """Image download with authentication and retry"""
    
    def __init__(
        self,
        credentials: Optional[Dict[str, str]] = None,
        max_image_size: int = 5 * 1024 * 1024,  # 5MB
        timeout: int = 120
    ):
        """
        Initialize download service
        
        Args:
            credentials: Dict with 'username' and 'password'
            max_image_size: Maximum image size in bytes
            timeout: Request timeout in seconds
        """
        self.credentials = credentials
        self.max_image_size = max_image_size
        self.timeout = timeout
        self.auth_headers = self._build_auth_headers()
    
    # Methods to implement below
```

**Checklist**:
- [ ] Create image_download_service.py
- [ ] Add class definition and __init__
- [ ] Import dependencies
- [ ] Add docstrings

---

### Step 2.2: Implement _build_auth_headers()

Add to `ImageDownloadService`:

```python
def _build_auth_headers(self) -> Dict[str, str]:
    """
    Build Basic Auth headers from credentials
    
    Returns:
        Dict with Authorization header
    """
    if not self.credentials or not isinstance(self.credentials, dict):
        return {}
    
    username = self.credentials.get('username', '')
    password = self.credentials.get('password', '')
    
    if username and password:
        auth_string = f"{username}:{password}"
        auth_bytes = auth_string.encode('ascii')
        auth_b64 = base64.b64encode(auth_bytes).decode('ascii')
        logger.debug("Built authentication headers")
        return {'Authorization': f'Basic {auth_b64}'}
    
    return {}
```

**Checklist**:
- [ ] Implement _build_auth_headers()
- [ ] Handle missing credentials gracefully
- [ ] Add logging
- [ ] Test with various credential inputs

---

### Step 2.3: Implement check_accessibility()

Add to `ImageDownloadService`:

```python
async def check_accessibility(self, url: str) -> bool:
    """
    Check if URL is accessible
    
    Args:
        url: Image URL
    
    Returns:
        True if accessible (200 or 403), False otherwise
    """
    if not url:
        return False
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.head(url, follow_redirects=True)
            is_accessible = response.status_code in [200, 403]
            
            if is_accessible:
                logger.debug(f"URL accessible: {url} (status: {response.status_code})")
            else:
                logger.debug(f"URL not accessible: {url} (status: {response.status_code})")
            
            return is_accessible
            
    except Exception as e:
        logger.debug(f"URL check failed: {url} - {e}")
        return False
```

**Checklist**:
- [ ] Implement check_accessibility()
- [ ] Use HEAD request for efficiency
- [ ] Handle redirects
- [ ] Test with various URL types

---

### Step 2.4: Implement download_image()

Add to `ImageDownloadService`:

```python
async def download_image(self, url: str) -> Optional[bytes]:
    """
    Download image (single attempt)
    
    Args:
        url: Image URL
    
    Returns:
        Image bytes or None if failed
    
    Raises:
        ImageSizeError: If image exceeds size limit
        ImageDownloadError: On download failure
    """
    if not url:
        return None
    
    try:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                url,
                headers=self.auth_headers,
                follow_redirects=True
            )
            
            if response.status_code != 200:
                logger.warning(
                    f"Download failed: {url} - Status {response.status_code}"
                )
                raise ImageDownloadError(
                    f"HTTP {response.status_code}",
                    url=url,
                    status_code=response.status_code
                )
            
            content = response.content
            
            # Check size limit
            if len(content) > self.max_image_size:
                logger.error(
                    f"Image too large: {len(content)} bytes "
                    f"(limit: {self.max_image_size})"
                )
                raise ImageSizeError(
                    f"Image exceeds size limit",
                    actual_size=len(content),
                    max_size=self.max_image_size
                )
            
            logger.debug(f"Downloaded {len(content)} bytes from {url}")
            return content
            
    except ImageSizeError:
        raise  # Re-raise size errors
    except Exception as e:
        logger.error(f"Download error: {url} - {e}")
        raise ImageDownloadError(f"Download failed: {e}", url=url)
```

**Checklist**:
- [ ] Implement download_image()
- [ ] Add size validation
- [ ] Handle HTTP errors
- [ ] Use authentication headers
- [ ] Test with various scenarios

---

### Step 2.5: Implement retry_download()

Add to `ImageDownloadService`:

```python
async def retry_download(
    self,
    url: str,
    max_retries: int = 3
) -> Optional[bytes]:
    """
    Download image with retry logic
    
    Args:
        url: Image URL
        max_retries: Maximum retry attempts
    
    Returns:
        Image bytes or None if all attempts failed
    """
    if not url:
        return None
    
    last_error = None
    
    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"Download attempt {attempt}/{max_retries}: {url}")
            
            image_bytes = await self.download_image(url)
            
            logger.info(f"Download successful on attempt {attempt}")
            return image_bytes
            
        except ImageSizeError as e:
            # Don't retry on size errors
            logger.error(f"Image too large, not retrying: {url}")
            last_error = e
            break
            
        except ImageDownloadError as e:
            last_error = e
            
            if attempt < max_retries:
                wait_time = 2 ** (attempt - 1)  # Exponential backoff: 1s, 2s, 4s
                logger.warning(f"Download failed, retrying in {wait_time}s...")
                await asyncio.sleep(wait_time)
            else:
                logger.error(f"Download failed after {max_retries} attempts: {url}")
    
    return None
```

**Checklist**:
- [ ] Implement retry_download()
- [ ] Add exponential backoff
- [ ] Don't retry size errors
- [ ] Add comprehensive logging
- [ ] Test retry behavior

---

### Step 2.6: Implement detect_mime_type()

Add to `ImageDownloadService`:

```python
def detect_mime_type(self, url: str, content: bytes) -> str:
    """
    Detect MIME type from URL or content
    
    Args:
        url: Image URL
        content: Image bytes
    
    Returns:
        MIME type string (e.g., 'image/png')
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
    elif url_lower.endswith('.bmp'):
        return "image/bmp"
    
    # Try from content (magic bytes)
    if content.startswith(b'\x89PNG'):
        return "image/png"
    elif content.startswith(b'\xFF\xD8\xFF'):
        return "image/jpeg"
    elif content.startswith(b'GIF87a') or content.startswith(b'GIF89a'):
        return "image/gif"
    elif content.startswith(b'RIFF') and b'WEBP' in content[:12]:
        return "image/webp"
    elif content.startswith(b'BM'):
        return "image/bmp"
    
    # Default to PNG
    logger.debug(f"Could not detect MIME type, defaulting to image/png")
    return "image/png"
```

**Checklist**:
- [ ] Implement detect_mime_type()
- [ ] Check URL extension first
- [ ] Check magic bytes as fallback
- [ ] Default to image/png
- [ ] Test with various image types

---

### Step 2.7: Test ImageDownloadService

**File**: `qm_app/services/image_convert_service/tests/test_image_download_service.py`

```python
import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.image_convert_service.image_download_service import ImageDownloadService
from qm_app.services.image_convert_service.exceptions import (
    ImageDownloadError,
    ImageSizeError
)


def test_build_auth_headers():
    """Test authentication header creation"""
    service = ImageDownloadService(
        credentials={'username': 'user', 'password': 'pass'}
    )
    
    assert 'Authorization' in service.auth_headers
    assert service.auth_headers['Authorization'].startswith('Basic ')


def test_build_auth_headers_no_credentials():
    """Test without credentials"""
    service = ImageDownloadService()
    assert service.auth_headers == {}


@pytest.mark.asyncio
async def test_check_accessibility_success():
    """Test URL accessibility check"""
    service = ImageDownloadService()
    
    mock_response = Mock()
    mock_response.status_code = 200
    
    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.head = AsyncMock(
            return_value=mock_response
        )
        
        result = await service.check_accessibility("https://example.com/image.png")
        assert result is True


@pytest.mark.asyncio
async def test_download_image_success():
    """Test successful image download"""
    service = ImageDownloadService()
    
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.content = b"fake image data"
    
    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(
            return_value=mock_response
        )
        
        image_bytes = await service.download_image("https://example.com/image.png")
        assert image_bytes == b"fake image data"


@pytest.mark.asyncio
async def test_download_image_size_limit():
    """Test size limit enforcement"""
    service = ImageDownloadService(max_image_size=100)
    
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.content = b"x" * 200  # Exceeds limit
    
    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(
            return_value=mock_response
        )
        
        with pytest.raises(ImageSizeError):
            await service.download_image("https://example.com/large.png")


@pytest.mark.asyncio
async def test_retry_download():
    """Test retry logic"""
    service = ImageDownloadService()
    
    # Mock: fail twice, succeed on 3rd attempt
    mock_responses = [
        Mock(status_code=500, content=b""),
        Mock(status_code=500, content=b""),
        Mock(status_code=200, content=b"success")
    ]
    
    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(
            side_effect=mock_responses
        )
        
        image_bytes = await service.retry_download(
            "https://example.com/image.png",
            max_retries=3
        )
        
        assert image_bytes == b"success"


def test_detect_mime_type():
    """Test MIME type detection"""
    service = ImageDownloadService()
    
    # Test from URL
    assert service.detect_mime_type("test.png", b"") == "image/png"
    assert service.detect_mime_type("test.jpg", b"") == "image/jpeg"
    assert service.detect_mime_type("test.gif", b"") == "image/gif"
    
    # Test from content (PNG magic bytes)
    png_bytes = b'\x89PNG\r\n\x1a\n'
    assert service.detect_mime_type("unknown", png_bytes) == "image/png"
    
    # Test from content (JPEG magic bytes)
    jpeg_bytes = b'\xFF\xD8\xFF\xE0'
    assert service.detect_mime_type("unknown", jpeg_bytes) == "image/jpeg"
```

**Checklist**:
- [ ] Create test_image_download_service.py
- [ ] Test _build_auth_headers()
- [ ] Test check_accessibility()
- [ ] Test download_image() success
- [ ] Test download_image() size limit
- [ ] Test retry_download()
- [ ] Test detect_mime_type()
- [ ] Run tests: `pytest qm_app/services/image_convert_service/tests/test_image_download_service.py`

---

## Phase 3: High-Level API - ImageConvertService

### Step 3.1: Create ImageConvertService (Basic Structure)

**File**: `qm_app/services/image_convert_service/image_convert_service.py`

```python
"""
Image Convert Service
High-level API for converting image URLs to data URIs
"""

import asyncio
from typing import List, Optional, Dict, Tuple
from qm_app.utils.logger import visual_diff_logger as logger
from qm_app.services.image_convert_service.image_encoding_service import ImageEncodingService
from qm_app.services.image_convert_service.image_download_service import ImageDownloadService
from qm_app.services.image_convert_service.exceptions import ImageConvertError
from qm_app.services.visual_diff.data_model import TestCase, TestGroup, ImageModel
from qm_app.services.visual_diff.db_utils import get_analysis_result_from_db


class ImageConvertService:
    """High-level image conversion operations"""
    
    def __init__(
        self,
        download_service: ImageDownloadService,
        encoding_service: Optional[ImageEncodingService] = None,
        concurrency_limit: int = 10,
        use_db: bool = True,
        vision_model: str = "qwen/qwen3-vl-8b-instruct"
    ):
        """
        Initialize conversion service
        
        Args:
            download_service: Image download service
            encoding_service: Image encoding service (optional)
            concurrency_limit: Max concurrent conversions
            use_db: Check database for existing results
            vision_model: Vision model for DB queries
        """
        self.download_service = download_service
        self.encoding_service = encoding_service or ImageEncodingService()
        self.concurrency_limit = concurrency_limit
        self.use_db = use_db
        self.vision_model = vision_model
        self.semaphore = asyncio.Semaphore(concurrency_limit)
    
    # Methods to implement below
```

**Checklist**:
- [ ] Create image_convert_service.py
- [ ] Add class definition and __init__
- [ ] Import dependencies
- [ ] Add docstrings

---

### Step 3.2: Implement convert_image_url()

Add to `ImageConvertService`:

```python
async def convert_image_url(self, url: str) -> Optional[str]:
    """
    Convert single image URL to data URI
    
    Args:
        url: Image URL
    
    Returns:
        Data URI or None if failed
    """
    if not url:
        return None
    
    # Skip if already a data URI
    if self.encoding_service.is_data_uri(url):
        logger.debug(f"Already a data URI, skipping conversion")
        return url
    
    async with self.semaphore:
        try:
            # Check accessibility
            is_accessible = await self.download_service.check_accessibility(url)
            if not is_accessible:
                logger.warning(f"Image not accessible: {url}")
                return None
            
            # Download with retry
            image_bytes = await self.download_service.retry_download(url)
            if not image_bytes:
                logger.error(f"Failed to download image: {url}")
                return None
            
            # Detect MIME type
            mime_type = self.download_service.detect_mime_type(url, image_bytes)
            
            # Create data URI
            data_uri = self.encoding_service.create_data_uri(
                image_bytes,
                mime_type
            )
            
            logger.info(f"Converted image: {len(data_uri)} chars")
            return data_uri
            
        except Exception as e:
            logger.error(f"Image conversion failed: {url} - {e}")
            return None
```

**Checklist**:
- [ ] Implement convert_image_url()
- [ ] Skip if already data URI
- [ ] Use semaphore for concurrency control
- [ ] Chain download and encoding services
- [ ] Add comprehensive error handling
- [ ] Test with various URLs

---

### Step 3.3: Implement convert_batch_images()

Add to `ImageConvertService`:

```python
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
    logger.info(f"Converting {len(urls)} images in batch")
    
    tasks = [self.convert_image_url(url) for url in urls]
    results = await asyncio.gather(*tasks)
    
    success_count = sum(1 for r in results if r is not None)
    logger.info(
        f"Batch conversion complete: {success_count}/{len(urls)} successful"
    )
    
    return results
```

**Checklist**:
- [ ] Implement convert_batch_images()
- [ ] Use asyncio.gather for parallel conversion
- [ ] Add progress logging
- [ ] Test with multiple images

---

### Step 3.4: Implement _convert_image_model()

Add to `ImageConvertService`:

```python
async def _convert_image_model(
    self,
    image_model: ImageModel
) -> ImageModel:
    """
    Convert images in an ImageModel
    
    Args:
        image_model: ImageModel with image URLs
    
    Returns:
        ImageModel with converted data URIs
    """
    logger.debug(f"Converting ImageModel: {image_model.screenshot_name}")
    
    urls = []
    url_types = []
    
    # Collect URLs
    if image_model.baseline_image_url:
        urls.append(image_model.baseline_image_url)
        url_types.append('baseline')
    
    if image_model.current_image_url:
        urls.append(image_model.current_image_url)
        url_types.append('current')
    
    if image_model.mismatch_image_url:
        urls.append(image_model.mismatch_image_url)
        url_types.append('mismatch')
    
    if not urls:
        return image_model
    
    # Convert in parallel
    results = await self.convert_batch_images(urls)
    
    # Assign results
    for url_type, result in zip(url_types, results):
        if result:
            if url_type == 'baseline':
                image_model.baseline_image_element = result
            elif url_type == 'current':
                image_model.current_image_element = result
            elif url_type == 'mismatch':
                image_model.mismatch_image_element = result
    
    logger.debug(
        f"ImageModel converted: baseline={'✓' if image_model.baseline_image_element else '✗'}, "
        f"current={'✓' if image_model.current_image_element else '✗'}, "
        f"mismatch={'✓' if image_model.mismatch_image_element else '✗'}"
    )
    
    return image_model
```

**Checklist**:
- [ ] Implement _convert_image_model()
- [ ] Handle all three image types (baseline, current, mismatch)
- [ ] Use convert_batch_images() for parallel processing
- [ ] Test with ImageModel objects

---

### Step 3.5: Implement _convert_legacy_fields()

Add to `ImageConvertService`:

```python
async def _convert_legacy_fields(self, test_case: TestCase):
    """
    Convert legacy baseline/current/mismatch fields
    
    Args:
        test_case: TestCase with legacy image URL lists
    """
    all_urls = []
    
    # Collect all URLs
    if test_case.baseline_image_url:
        all_urls.extend(test_case.baseline_image_url)
    if test_case.current_image_url:
        all_urls.extend(test_case.current_image_url)
    if test_case.mismatch_image_url:
        all_urls.extend(test_case.mismatch_image_url)
    
    if not all_urls:
        return
    
    # Convert all in parallel
    results = await self.convert_batch_images(all_urls)
    
    # Split results back
    baseline_count = len(test_case.baseline_image_url or [])
    current_count = len(test_case.current_image_url or [])
    
    baseline_results = results[:baseline_count]
    current_results = results[baseline_count:baseline_count + current_count]
    mismatch_results = results[baseline_count + current_count:]
    
    # Assign results (filter None)
    test_case.baseline_image_element = [r for r in baseline_results if r]
    test_case.current_image_element = [r for r in current_results if r]
    test_case.mismatch_image_element = [r for r in mismatch_results if r]
    
    logger.debug(
        f"Legacy fields converted: "
        f"baseline={len(test_case.baseline_image_element)}, "
        f"current={len(test_case.current_image_element)}, "
        f"mismatch={len(test_case.mismatch_image_element)}"
    )
```

**Checklist**:
- [ ] Implement _convert_legacy_fields()
- [ ] Handle legacy URL lists
- [ ] Filter None values
- [ ] Test backward compatibility

---

### Step 3.6: Implement convert_test_case()

Add to `ImageConvertService`:

```python
async def convert_test_case(
    self,
    test_case: TestCase,
    vision_model: Optional[str] = None
) -> Tuple[TestCase, bool]:
    """
    Convert all images in a test case
    
    Args:
        test_case: Test case with image URLs
        vision_model: Vision model for DB query (optional)
    
    Returns:
        Tuple of (updated test_case, skip_analysis_flag)
        - skip_analysis_flag is True if DB result exists
    """
    logger.info(
        f"Converting test case: {test_case.test_id} / {test_case.scenario}"
    )
    
    model = vision_model or self.vision_model
    
    # Check database first
    if self.use_db:
        db_result = get_analysis_result_from_db(
            test_case.test_id,
            test_case.scenario,
            model
        )
        if db_result:
            logger.info(f"DB cache hit for {test_case.test_id}")
            return test_case, True  # Skip image download
    
    logger.info("No DB cache, proceeding with image conversion")
    
    # Convert ImageModel objects
    if test_case.images:
        tasks = [
            self._convert_image_model(img)
            for img in test_case.images
        ]
        test_case.images = await asyncio.gather(*tasks)
        logger.info(f"Converted {len(test_case.images)} ImageModel objects")
    
    # Convert legacy fields
    await self._convert_legacy_fields(test_case)
    
    return test_case, False
```

**Checklist**:
- [ ] Implement convert_test_case()
- [ ] Check DB cache first
- [ ] Convert ImageModel objects
- [ ] Convert legacy fields
- [ ] Return skip flag
- [ ] Test with various test cases

---

### Step 3.7: Test ImageConvertService

**File**: `qm_app/services/image_convert_service/tests/test_image_convert_service.py`

```python
import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.image_convert_service.image_convert_service import ImageConvertService
from qm_app.services.image_convert_service.image_download_service import ImageDownloadService
from qm_app.services.image_convert_service.image_encoding_service import ImageEncodingService
from qm_app.services.visual_diff.data_model import TestCase, ImageModel, ReportType


@pytest.mark.asyncio
async def test_convert_image_url():
    """Test single image conversion"""
    # Mock services
    download_service = Mock(spec=ImageDownloadService)
    download_service.check_accessibility = AsyncMock(return_value=True)
    download_service.retry_download = AsyncMock(return_value=b"fake image")
    download_service.detect_mime_type = Mock(return_value="image/png")
    
    encoding_service = Mock(spec=ImageEncodingService)
    encoding_service.is_data_uri = Mock(return_value=False)
    encoding_service.create_data_uri = Mock(return_value="data:image/png;base64,abc")
    
    convert_service = ImageConvertService(
        download_service=download_service,
        encoding_service=encoding_service
    )
    
    result = await convert_service.convert_image_url("https://example.com/img.png")
    
    assert result == "data:image/png;base64,abc"
    download_service.check_accessibility.assert_called_once()
    download_service.retry_download.assert_called_once()


@pytest.mark.asyncio
async def test_convert_batch_images():
    """Test batch image conversion"""
    download_service = Mock(spec=ImageDownloadService)
    download_service.check_accessibility = AsyncMock(return_value=True)
    download_service.retry_download = AsyncMock(return_value=b"fake")
    download_service.detect_mime_type = Mock(return_value="image/png")
    
    encoding_service = Mock(spec=ImageEncodingService)
    encoding_service.is_data_uri = Mock(return_value=False)
    encoding_service.create_data_uri = Mock(return_value="data:image/png;base64,abc")
    
    convert_service = ImageConvertService(
        download_service=download_service,
        encoding_service=encoding_service
    )
    
    urls = ["https://example.com/1.png", "https://example.com/2.png"]
    results = await convert_service.convert_batch_images(urls)
    
    assert len(results) == 2
    assert all(r == "data:image/png;base64,abc" for r in results)


@pytest.mark.asyncio
async def test_convert_test_case_with_db_cache():
    """Test test case conversion with DB cache hit"""
    download_service = Mock(spec=ImageDownloadService)
    
    convert_service = ImageConvertService(
        download_service=download_service,
        use_db=True
    )
    
    test_case = TestCase(
        test_id="test_001",
        scenario="Test",
        test_url="http://example.com",
        match_result="FAIL",
        compare_result="FAIL",
        report_type=ReportType.EXTENT_REPORT
    )
    
    # Mock DB result
    with patch("qm_app.services.image_convert_service.image_convert_service.get_analysis_result_from_db") as mock_db:
        mock_db.return_value = {"exists": True}  # DB cache hit
        
        result_case, skip_flag = await convert_service.convert_test_case(test_case)
        
        assert skip_flag is True  # Should skip analysis
        mock_db.assert_called_once()


# Add more tests...
```

**Checklist**:
- [ ] Create test_image_convert_service.py
- [ ] Test convert_image_url()
- [ ] Test convert_batch_images()
- [ ] Test convert_test_case() with DB cache
- [ ] Test convert_test_case() without DB cache
- [ ] Test _convert_image_model()
- [ ] Run tests: `pytest qm_app/services/image_convert_service/tests/test_image_convert_service.py`

---

## Phase 4: Integration & Migration

### Step 4.1: Update ImageProcessor

**File**: `qm_app/services/visual_diff/image_analyzer/image_processor.py`

**Changes**:

```python
# OLD (at top of file)
from qm_app.services.visual_diff.image_analyzer.image_url_converter import ImageURLConverter

# NEW (at top of file)
from qm_app.services.image_convert_service.image_convert_service import ImageConvertService
from qm_app.services.image_convert_service.image_download_service import ImageDownloadService

# OLD (in __init__)
self.converter = ImageURLConverter(
    credentials=credentials,
    concurrency_limit=10,
    use_db=True,
    vision_model=vision_model
)

# NEW (in __init__)
download_service = ImageDownloadService(
    credentials=credentials,
    max_image_size=5 * 1024 * 1024,
    timeout=120
)

self.converter = ImageConvertService(
    download_service=download_service,
    concurrency_limit=10,
    use_db=True,
    vision_model=vision_model
)
```

**Checklist**:
- [ ] Update imports
- [ ] Replace ImageURLConverter with ImageConvertService
- [ ] Test that existing functionality works
- [ ] Run integration tests

---

### Step 4.2: Deprecate Old Code

**File**: `qm_app/services/visual_diff/image_analyzer/image_url_converter.py`

Add deprecation warning at the top:

```python
import warnings

warnings.warn(
    "ImageURLConverter is deprecated. Use ImageConvertService instead.",
    DeprecationWarning,
    stacklevel=2
)

# ... rest of the file ...
```

**Checklist**:
- [ ] Add deprecation warning
- [ ] Update docstrings with deprecation notice
- [ ] Plan removal date (e.g., 2 releases from now)

---

## Phase 5: Configuration & Documentation

### Step 5.1: Create Configuration File

**File**: `config/image_convert.yaml`

```yaml
image_convert:
  concurrency_limit: 10
  max_image_size: 5242880  # 5MB in bytes
  timeout: 120
  max_retries: 3
  use_db_cache: true
  default_vision_model: qwen/qwen3-vl-8b-instruct
  
  # Optional: Credentials for protected images
  credentials:
    username: ${IMAGE_SERVER_USERNAME}
    password: ${IMAGE_SERVER_PASSWORD}
```

**Checklist**:
- [ ] Create config/image_convert.yaml
- [ ] Add environment variable references
- [ ] Document all options

---

### Step 5.2: Create __init__.py

**File**: `qm_app/services/image_convert_service/__init__.py`

```python
"""
Image Convert Service
Converts image URLs to LLM-accessible data URIs
"""

from qm_app.services.image_convert_service.image_convert_service import ImageConvertService
from qm_app.services.image_convert_service.image_download_service import ImageDownloadService
from qm_app.services.image_convert_service.image_encoding_service import ImageEncodingService
from qm_app.services.image_convert_service.exceptions import (
    ImageConvertError,
    ImageDownloadError,
    ImageEncodingError,
    ImageSizeError,
    ImageAccessibilityError
)

__all__ = [
    'ImageConvertService',
    'ImageDownloadService',
    'ImageEncodingService',
    'ImageConvertError',
    'ImageDownloadError',
    'ImageEncodingError',
    'ImageSizeError',
    'ImageAccessibilityError',
]
```

**Checklist**:
- [ ] Create __init__.py
- [ ] Export all public classes
- [ ] Test imports

---

### Step 5.3: Create Usage Examples

**File**: `qm_app/services/image_convert_service/examples/test_image_convert.py`

```python
"""Example usage of ImageConvertService"""
import asyncio
from qm_app.services.image_convert_service import (
    ImageConvertService,
    ImageDownloadService
)


async def main():
    """Example: Convert single image"""
    # Create services
    download_service = ImageDownloadService(
        credentials={'username': 'user', 'password': 'pass'},
        max_image_size=5 * 1024 * 1024,
        timeout=120
    )
    
    convert_service = ImageConvertService(
        download_service=download_service,
        concurrency_limit=10
    )
    
    # Convert single image
    data_uri = await convert_service.convert_image_url(
        "https://example.com/image.png"
    )
    
    if data_uri:
        print(f"Converted: {len(data_uri)} chars")
    else:
        print("Conversion failed")
    
    # Convert batch
    urls = [
        "https://example.com/img1.png",
        "https://example.com/img2.png",
        "https://example.com/img3.png"
    ]
    
    results = await convert_service.convert_batch_images(urls)
    success_count = sum(1 for r in results if r is not None)
    print(f"Batch: {success_count}/{len(urls)} converted")


if __name__ == "__main__":
    asyncio.run(main())
```

**Checklist**:
- [ ] Create examples directory
- [ ] Add usage examples
- [ ] Test examples
- [ ] Add comments

---

## Phase 6: Testing & Deployment

### Step 6.1: Run All Tests

```bash
# Unit tests
pytest qm_app/services/image_convert_service/tests/ -v

# Integration tests
pytest qm_app/services/visual_diff/image_analyzer/tests/ -v

# Full test suite
pytest qm_app/services/ -v
```

**Checklist**:
- [ ] All unit tests pass
- [ ] All integration tests pass
- [ ] No regressions
- [ ] Code coverage > 80%

---

### Step 6.2: Code Review

**Code Quality**:
- [ ] All files < 600 lines
- [ ] No duplicated code
- [ ] Proper error handling
- [ ] Comprehensive logging
- [ ] Type hints
- [ ] Docstrings

**Architecture**:
- [ ] Clear separation of concerns
- [ ] Services are independent
- [ ] No tight coupling
- [ ] Proper exception hierarchy

---

### Step 6.3: Deployment

**Steps**:
1. Deploy new services alongside old code
2. Run integration tests in staging
3. Monitor logs and errors
4. Gradually enable for production traffic
5. Validate performance metrics

**Checklist**:
- [ ] Deploy to staging
- [ ] Run smoke tests
- [ ] Deploy to production
- [ ] Monitor metrics
- [ ] No errors or regressions

---

## Rollback Plan

If issues occur:
1. Revert to ImageURLConverter
2. Investigate and fix issues
3. Re-test and re-deploy

---

## Success Criteria

- [ ] All tests passing
- [ ] No performance regression
- [ ] Code is cleaner and more maintainable
- [ ] Services are reusable
- [ ] Old code deprecated successfully

---

## Estimated Timeline

- **Phase 1** (ImageEncodingService): 2-3 hours
- **Phase 2** (ImageDownloadService): 4-5 hours
- **Phase 3** (ImageConvertService): 4-5 hours
- **Phase 4** (Integration): 2-3 hours
- **Phase 5** (Config & Docs): 2-3 hours
- **Phase 6** (Testing & Deploy): 3-4 hours

**Total**: 17-23 hours (~3 days)

---

## Completion Status

- [ ] Phase 1: ImageEncodingService (0/3 steps)
- [ ] Phase 2: ImageDownloadService (0/7 steps)
- [ ] Phase 3: ImageConvertService (0/7 steps)
- [ ] Phase 4: Integration (0/2 steps)
- [ ] Phase 5: Configuration (0/3 steps)
- [ ] Phase 6: Testing & Deployment (0/3 steps)

**Overall Progress**: 0/25 steps completed

