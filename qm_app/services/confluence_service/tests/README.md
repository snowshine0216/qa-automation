# Confluence Service Tests

This directory contains comprehensive test suites for the Confluence Service implementation.

## Test Structure

- **test_base_service.py**: Unit tests for `ConfluenceBaseService` (singleton pattern, initialization, retry logic)
- **test_page_operations.py**: Integration tests for page CRUD operations
- **test_search_operations.py**: Integration tests for search and CQL operations
- **test_performance.py**: Performance tests for batch operations and caching
- **test_utils.py**: Unit tests for utility functions (URL parser, image extractor, CQL builder)

## Running Tests

### Run all tests
```bash
pytest qm_app/services/confluence_service/tests/
```

### Run specific test file
```bash
pytest qm_app/services/confluence_service/tests/test_base_service.py
pytest qm_app/services/confluence_service/tests/test_page_operations.py
pytest qm_app/services/confluence_service/tests/test_search_operations.py
pytest qm_app/services/confluence_service/tests/test_performance.py
pytest qm_app/services/confluence_service/tests/test_utils.py
```

### Run specific test class
```bash
pytest qm_app/services/confluence_service/tests/test_base_service.py::TestConfluenceBaseService
```

### Run specific test method
```bash
pytest qm_app/services/confluence_service/tests/test_base_service.py::TestConfluenceBaseService::test_singleton_pattern
```

### Run with verbose output
```bash
pytest qm_app/services/confluence_service/tests/ -v
```

### Run with coverage
```bash
pytest qm_app/services/confluence_service/tests/ --cov=qm_app.services.confluence_service --cov-report=html
```

## Test Requirements

### Unit Tests (test_base_service.py, test_utils.py)
- **No external dependencies**: These tests use mocks and don't require a live Confluence instance
- **Fast execution**: Can be run frequently during development
- **Isolated**: Each test is independent

### Integration Tests (test_page_operations.py, test_search_operations.py)
- **May require Confluence connection**: Some tests mock API calls, but for full integration testing, a valid Confluence instance is recommended
- **Test space required**: If running against a real Confluence instance, use a dedicated test space
- **Cleanup**: Tests should clean up created pages (see test fixtures)

### Performance Tests (test_performance.py)
- **Mocked by default**: Uses mocks to simulate network delays
- **Benchmarking**: Can be used to measure performance improvements
- **Adjustable thresholds**: Time thresholds can be adjusted based on network conditions

## Test Fixtures

### Common Fixtures
- `service`: Returns a `ConfluenceService` instance
- `test_space_key`: Returns a test space key (default: "TEST")
- `mock_page_data`: Returns mock Confluence page data for testing

## Writing New Tests

When adding new tests:

1. **Follow existing patterns**: Use the same structure and naming conventions
2. **Use fixtures**: Leverage existing fixtures or create new ones as needed
3. **Mock external calls**: Use `unittest.mock` to mock Confluence API calls
4. **Clean up**: Ensure tests clean up any created resources
5. **Document**: Add docstrings explaining what each test validates

## Example Test

```python
@pytest.mark.asyncio
async def test_example(self, service):
    """Test example operation."""
    # Arrange
    test_data = "test"
    
    # Act
    result = await service.some_method_async(test_data)
    
    # Assert
    assert result is not None
    assert result == expected_value
```

## Notes

- Tests use `pytest` and `pytest-asyncio` for async test support
- Django setup is handled automatically in each test file
- Mock objects are used extensively to avoid external dependencies
- Performance tests include timing assertions that may need adjustment based on system performance

