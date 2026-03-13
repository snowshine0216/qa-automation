# ImageURLConverter Tests

Comprehensive test suite for the ImageURLConverter service with MinIO S3 storage integration.

## Overview

This test suite validates the image URL conversion functionality described in:
- **Implementation**: `qm_app/services/visual_diff/image_analyzer/image_url_converter.py`
- **Configuration**: `config/image_convert.yaml`
- **Design Document**: `qm_app/services/visual_diff/docs/refactors/REFACTORING_IMAGE_URLCONVERT.md`

## Test Files

### 1. `test_image_url_converter.py` - Unit Tests

Fast, isolated unit tests using mocks. No external dependencies required.

**Test Coverage:**
- ✅ Initialization and configuration
- ✅ Authentication setup (Basic Auth)
- ✅ Single image URL conversion
- ✅ ImageModel conversion (baseline, current, mismatch)
- ✅ Test case conversion (with ImageModel objects)
- ✅ Legacy field support (backward compatibility)
- ✅ Batch conversion (multiple test cases)
- ✅ Batch group conversion (test groups)
- ✅ Error handling and recovery
- ✅ Parallel execution validation

**Run Unit Tests:**
```bash
# Activate environment
source .venv/bin/activate

# Run all unit tests
pytest tests/test_image_url_converter.py -v

# Run specific test class
pytest tests/test_image_url_converter.py::TestImageURLConversion -v

# Run with coverage
pytest tests/test_image_url_converter.py --cov=qm_app.services.visual_diff.image_analyzer.image_url_converter
```

### 2. `test_image_url_converter_integration.py` - Integration Tests

Real integration tests with actual services. Requires running MinIO and Redis.

**Test Coverage:**
- ✅ Configuration loading from `image_convert.yaml`
- ✅ Real image downloads from public URLs
- ✅ MinIO S3 storage integration
- ✅ Redis caching behavior
- ✅ Presigned URL generation
- ✅ Metadata storage in MinIO
- ✅ Concurrent conversion performance
- ✅ Authentication with real credentials
- ✅ Error recovery from partial failures
- ✅ Complete end-to-end workflows

**Prerequisites:**
```bash
# Start MinIO and Redis (if using Docker)
docker-compose up -d minio redis

# Or use existing services configured in settings.py
```

**Run Integration Tests:**
```bash
# Run all integration tests
pytest tests/test_image_url_converter_integration.py -v -m integration

# Skip integration tests (run only unit tests)
pytest tests/test_image_url_converter.py -v -m "not integration"

# Run specific integration test
pytest tests/test_image_url_converter_integration.py::TestMinIOIntegration -v
```

### 3. `conftest.py` - Shared Fixtures

Pytest configuration and reusable fixtures for all tests.

**Provides:**
- Configuration fixtures (loaded from `image_convert.yaml`)
- Test data fixtures (sample URLs, credentials)
- Data model fixtures (ImageModel, TestCase, TestGroup)
- Progress tracking helpers
- Pytest markers (integration, unit, slow)
- Auto-skip helpers (no MinIO, no Redis)

## Test Structure

```
tests/
├── conftest.py                              # Shared fixtures and configuration
├── test_image_url_converter.py             # Unit tests (fast, mocked)
├── test_image_url_converter_integration.py # Integration tests (slow, real services)
└── README_IMAGE_URL_CONVERTER_TESTS.md     # This file
```

## Configuration

Tests load configuration from `config/image_convert.yaml`:

```yaml
image_convert:
  concurrency_limit: 10
  max_image_size: 5242880  # 5MB
  cache_enabled: true
  use_minio: true
  
  minio:
    endpoint: "minio:9000"
    bucket_name: "visual-diff-images"
    ttl_days: 7
    secure: false
    presigned_url_expiry_hours: 24
```

## Running Tests

### Quick Start

```bash
# Activate environment
source .venv/bin/activate

# Run all tests (unit + integration)
pytest tests/test_image_url_converter*.py -v

# Run only unit tests (fast)
pytest tests/test_image_url_converter.py -v

# Run only integration tests (requires services)
pytest tests/test_image_url_converter_integration.py -v -m integration
```

### With Coverage

```bash
# Generate coverage report
pytest tests/test_image_url_converter*.py \
  --cov=qm_app.services.visual_diff.image_analyzer.image_url_converter \
  --cov-report=html \
  --cov-report=term

# View HTML report
open htmlcov/index.html
```

### Filtering Tests

```bash
# Run tests matching pattern
pytest tests/ -k "test_convert_image" -v

# Run tests by marker
pytest tests/ -m "integration" -v
pytest tests/ -m "not slow" -v

# Run specific test class
pytest tests/test_image_url_converter.py::TestImageModelConversion -v
```

### Parallel Execution

```bash
# Install pytest-xdist
pip install pytest-xdist

# Run tests in parallel (faster)
pytest tests/test_image_url_converter.py -n auto -v
```

## Test Markers

Tests use pytest markers for organization:

- `@pytest.mark.integration` - Requires external services (MinIO, Redis)
- `@pytest.mark.unit` - Pure unit tests, no external dependencies
- `@pytest.mark.slow` - Tests that take longer to execute
- `@pytest.mark.asyncio` - Async tests using pytest-asyncio

**Example:**
```python
@pytest.mark.asyncio
@pytest.mark.integration
async def test_minio_storage(converter, test_image_url):
    # Integration test with MinIO
    pass
```

## Key Test Scenarios

### 1. Single Image Conversion

```python
async def test_convert_image_url():
    converter = ImageURLConverter()
    result = await converter.convert_image_url(
        url='http://jenkins.com/image.png',
        test_id='test123',
        scenario='scenario1',
        screenshot_name='screenshot',
        image_type='baseline'
    )
    assert result.success is True
    assert result.presigned_url or result.data_uri
```

### 2. ImageModel Conversion

```python
async def test_convert_image_model():
    image_model = ImageModel(
        screenshot_name='test',
        baseline_image_url='http://jenkins.com/baseline.png',
        current_image_url='http://jenkins.com/current.png',
        mismatch_image_url='http://jenkins.com/mismatch.png'
    )
    
    result = await converter.convert_image_model(
        image_model=image_model,
        test_id='test123',
        scenario='scenario1'
    )
    
    assert result.baseline_image_element is not None
    assert result.current_image_element is not None
    assert result.mismatch_image_element is not None
```

### 3. Batch Conversion

```python
async def test_batch_conversion():
    test_cases = [create_test_case(i) for i in range(10)]
    
    results = await converter.convert_batch_images(
        test_cases,
        progress_callback=lambda c, t: print(f"{c}/{t}")
    )
    
    assert len(results) == 10
    assert all(tc.images for tc in results)
```

### 4. MinIO Integration

```python
async def test_minio_storage():
    result = await converter.convert_image_url(
        url='http://jenkins.com/image.png',
        test_id='minio_test',
        scenario='test',
        screenshot_name='screen',
        image_type='baseline'
    )
    
    assert result.minio_object_key is not None
    assert 'visual-diff/minio_test/test/screen_baseline.png' in result.minio_object_key
    assert result.presigned_url.startswith('http')
```

## Troubleshooting

### Common Issues

#### 1. MinIO Connection Error

```
Error: Failed to connect to MinIO
```

**Solution:**
```bash
# Check MinIO is running
docker ps | grep minio

# Start MinIO if needed
docker-compose up -d minio

# Verify endpoint in settings.py
MINIO_ENDPOINT = 'minio:9000'  # or 'localhost:9000'
```

#### 2. Redis Connection Error

```
Error: Redis connection failed
```

**Solution:**
```bash
# Check Redis is running
docker ps | grep redis

# Start Redis if needed
docker-compose up -d redis

# Test Redis connection
python check_redis.py
```

#### 3. Configuration Not Found

```
Error: Configuration file not found
```

**Solution:**
```bash
# Verify config file exists
ls -la config/image_convert.yaml

# Check YAML syntax
python -c "import yaml; yaml.safe_load(open('config/image_convert.yaml'))"
```

#### 4. Import Errors

```
ModuleNotFoundError: No module named 'qm_app'
```

**Solution:**
```bash
# Ensure PYTHONPATH is set correctly
export PYTHONPATH=/path/to/qanalyst:$PYTHONPATH

# Or run from project root
cd /path/to/qanalyst
pytest tests/test_image_url_converter.py
```

## Performance Expectations

### Unit Tests (Mocked)
- **Total runtime**: < 5 seconds
- **Individual test**: < 0.1 seconds
- **Parallel-safe**: Yes

### Integration Tests (Real Services)
- **Total runtime**: 30-60 seconds
- **Individual test**: 0.5-5 seconds
- **Parallel-safe**: Limited (shared MinIO/Redis)

### Benchmarks

```bash
# Measure test performance
pytest tests/test_image_url_converter.py --durations=10

# Profile slow tests
pytest tests/ --profile --profile-svg
```

## Continuous Integration

### GitHub Actions Example

```yaml
name: Test ImageURLConverter

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    services:
      minio:
        image: minio/minio
        ports:
          - 9000:9000
      redis:
        image: redis
        ports:
          - 6379:6379
    
    steps:
      - uses: actions/checkout@v2
      - uses: conda-incubator/setup-miniconda@v2
        with:
          python-version: 3.13
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Run unit tests
        run: pytest tests/test_image_url_converter.py -v
      
      - name: Run integration tests
        run: pytest tests/test_image_url_converter_integration.py -v -m integration
```

## Test Data

### Sample URLs Used

- **Public placeholder images**: `https://via.placeholder.com/150`
- **Invalid URLs**: `http://invalid-domain-12345.com/image.png`
- **Jenkins URLs (mocked)**: `http://jenkins.com/job/*/image.png`

### Test Credentials

```python
{
    'username': 'testuser',
    'password': 'testpassword'
}
```

## Related Documentation

- **Implementation**: `qm_app/services/visual_diff/image_analyzer/image_url_converter.py`
- **Design**: `qm_app/services/visual_diff/docs/refactors/REFACTORING_IMAGE_URLCONVERT.md`
- **MinIO Integration**: `qm_app/services/image_convert_service/docs/MINIOS3.md`
- **Configuration**: `config/image_convert.yaml`
- **Data Models**: `qm_app/services/visual_diff/data_model.py`

## Contributing

When adding new tests:

1. **Unit tests** go in `test_image_url_converter.py`
   - Use mocks for external dependencies
   - Keep tests fast (< 0.1s)
   - Test single responsibilities

2. **Integration tests** go in `test_image_url_converter_integration.py`
   - Mark with `@pytest.mark.integration`
   - Test real service interactions
   - Document service requirements

3. **Shared fixtures** go in `conftest.py`
   - Reusable across all tests
   - Clearly documented
   - Scoped appropriately

4. **Follow naming conventions**:
   - `test_<function_name>_<scenario>`
   - Clear, descriptive names
   - Group related tests in classes

## Maintainers

- Tests created based on design: `REFACTORING_IMAGE_URLCONVERT.md`
- Configuration: `image_convert.yaml`
- Service: `ImageURLConverter`

## Version History

- **v1.0** (2024-12): Initial test suite
  - Unit tests for all core functionality
  - Integration tests for MinIO and Redis
  - Comprehensive fixtures and documentation
