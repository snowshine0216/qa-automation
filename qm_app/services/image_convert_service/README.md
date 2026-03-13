# Image Convert Service

Image format conversion, encoding, and MinIO storage integration.

## Overview

Provides:
- Image format conversion
- Image encoding/decoding
- Image download and caching
- MinIO storage integration

## Quick Start

```python
from qm_app.services.image_convert_service import ImageConvertService

service = ImageConvertService()

# Convert image format
converted = await service.convert_image(
    input_path='image.png',
    output_format='jpg',
    quality=90
)

# Upload to MinIO
url = await service.upload_to_storage(converted)
```

## Core Components

### Image Converter
**File**: `image_convert_service.py`

```python
from qm_app.services.image_convert_service.image_convert_service import ImageConverter

converter = ImageConverter()

# Convert format
await converter.convert(
    input_file='input.png',
    output_file='output.jpg',
    quality=95
)

# Resize
await converter.resize(
    input_file='large.jpg',
    output_file='small.jpg',
    size=(400, 300)
)
```

### Image Encoding Service
**File**: `image_encoding_service.py`

```python
from qm_app.services.image_convert_service.image_encoding_service import ImageEncodingService

encoder = ImageEncodingService()

# Encode to base64
encoded = await encoder.encode_to_base64('image.png')

# Decode from base64
decoded = await encoder.decode_from_base64(encoded)
```

### MinIO Storage
**File**: `minio_storage_service.py`

```python
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorage

storage = MinIOStorage()

# Upload
url = await storage.upload('local_image.jpg')

# Download
await storage.download(url, 'local_path.jpg')

# Delete
await storage.delete(url)
```

## Running Tests

```bash
pytest qm_app/services/image_convert_service/tests/ -v
```

## Configuration

```python
IMAGE_CONFIG = {
    'max_size': (2560, 1440),
    'quality': 90,
    'supported_formats': ['jpg', 'png', 'webp'],
}

MINIO_CONFIG = {
    'endpoint': 'minio.example.com',
    'access_key': 'key',
    'secret_key': 'secret',
    'bucket': 'images',
}
```

## Common Operations

```python
service = ImageConvertService()

# Convert and upload
result = await service.convert_and_upload(
    input_file='original.png',
    format='webp',
    quality=85
)

# Batch convert
results = await service.batch_convert(
    files=['img1.png', 'img2.png'],
    output_format='jpg'
)
```

## Support

For issues, check test files or open an issue.
