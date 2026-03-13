# Ready for Test Service - Test Suite

## Overview

Comprehensive unit tests for the Ready for Test Defect Monitor Service covering:
- Service methods (search, analysis, batch operations)
- Base service methods (user management, assignee history)
- Update service methods (mark done, reopen)
- API view functions

## File Structure

```
tests/
├── __init__.py                        # Package init
├── README.md                          # This file
├── test_ready_for_test_service.py     # Unit tests (pytest)
├── example_jira_base_service.py       # Example: JiraBaseService methods
├── example_jira_update_service.py     # Example: JiraUpdateService methods
├── example_ready_for_test_service.py  # Example: ReadyForTestService methods
└── example_api_endpoints.py           # Example: REST API endpoints
```

## Test Structure

### Test Classes

1. **TestReadyForTestService** - Tests main service functionality
   - `test_search_ready_defects_async_success` - Successful defect search
   - `test_search_ready_defects_async_cache_hit` - Cache hit scenario
   - `test_analyze_defect_async_success` - Successful defect analysis
   - `test_analyze_defect_async_cache_hit` - Analysis cache hit
   - `test_analyze_defect_async_extraction_failure` - Extraction failure handling
   - `test_analyze_defects_batch_async` - Batch analysis
   - `test_mark_defects_done_batch_async` - Batch mark as done
   - `test_reopen_defects_batch_async` - Batch reopen

2. **TestJiraBaseServiceMethods** - Tests base service methods
   - `test_search_user_success_by_email` - User search by email
   - `test_search_user_success_by_username` - User search by username
   - `test_search_user_not_found` - User not found scenario
   - `test_search_user_empty_query` - Empty query handling
   - `test_get_assignee_history_success` - Assignee history retrieval
   - `test_get_previous_assignee_identifier_success` - Previous assignee retrieval
   - `test_get_previous_assignee_identifier_none_from` - Handling None values
   - `test_reassign_issue_success` - Issue reassignment
   - `test_reassign_issue_fallback` - Fallback to alternative format

3. **TestJiraUpdateServiceMethods** - Tests update service methods
   - `test_mark_defect_done_async_success` - Mark defect as done
   - `test_reopen_defect_async_success` - Reopen defect

4. **TestAPIViews** - Tests API endpoints
   - `test_search_user_view_success_by_email` - Search user by email API
   - `test_search_user_view_success_by_username` - Search user by username API
   - `test_search_user_view_missing_query` - Missing query parameter handling
   - `test_search_user_view_not_found` - User not found scenario
   - `test_search_ready_defects_view_success` - Search defects API
   - `test_analyze_defect_view_success` - Analyze defect API
   - `test_analyze_defect_view_missing_key` - Missing parameter handling
   - `test_mark_defect_done_view_success` - Mark done API
   - `test_reopen_defect_view_success` - Reopen API

## Running Tests

### Unit Tests (pytest)

```bash
# Run all tests
pytest qm_app/services/jira_service/ready_for_test_service/tests/test_ready_for_test_service.py -v

# Run specific test class
pytest qm_app/services/jira_service/ready_for_test_service/tests/test_ready_for_test_service.py::TestReadyForTestService -v

# Run with coverage
pytest qm_app/services/jira_service/ready_for_test_service/tests/test_ready_for_test_service.py --cov=qm_app.services.jira_service.ready_for_test_service --cov-report=html
```

### Example Scripts (Manual Testing)

Example scripts allow you to test each function against a real Jira instance. Navigate to the project root first:

```bash
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
```

#### 1. JiraBaseService Methods (`example_jira_base_service.py`)

Tests: `search_user()`, `get_assignee_history()`, `get_previous_assignee_identifier()`, `reassign_issue()`

```bash
# Run all read-only tests
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --issue BCVE-5106 --query john.doe@microstrategy.com

# Test specific functions
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test search_user --query john.doe@microstrategy.com
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test search_user --query jdoe
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test get_history --issue BCVE-5106
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test get_previous --issue BCVE-5106
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test reassign --issue BCVE-5106 --assignee user-account-id
```

#### 2. JiraUpdateService Methods (`example_jira_update_service.py`)

Tests: `find_transitionid_by_name()`, `mark_defect_done_async()`, `reopen_defect_async()`

```bash
# Run read-only tests (find_transition only)
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_update_service --issue BCVE-5106

# Test specific functions
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_update_service --test find_transition --issue BCVE-5106 --transition Done
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_update_service --test mark_done --issue BCVE-5106
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_update_service --test reopen --issue BCVE-5106
```

#### 3. ReadyForTestService Methods (`example_ready_for_test_service.py`)

Tests: `search_ready_defects_async()`, `analyze_defect_async()`, `analyze_defects_batch_async()`, batch operations

```bash
# Run all read-only tests
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service

# Test specific functions
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service --test search --assignee currentUser()
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service --test analyze --issue BCVE-5106
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service --test analyze_batch --issues BCVE-5106,BCVE-5107
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service --test mark_done_batch --issues BCVE-5106
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service --test reopen_batch --issues BCVE-5106

# Disable cache
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service --test analyze --issue BCVE-5106 --no-cache
```

#### 4. API Endpoints (`example_api_endpoints.py`)

Tests REST API endpoints via HTTP requests. **Requires Django server running.**

```bash
# Start Django server first (in another terminal)
python manage.py runserver

# Run all read-only API tests
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints

# Test specific endpoints
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test search_user --query john.doe@microstrategy.com
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test search_user --query jdoe
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test search --assignee currentUser()
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test analyze --issue BCVE-5106
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test analyze_batch --issues BCVE-5106,BCVE-5107
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test mark_done --issue BCVE-5106
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test reopen --issue BCVE-5106

# Custom server URL
python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --base-url http://localhost:8080
```

## Test Coverage

### Service Methods (ReadyForTestService)
- ✅ Search defects (with/without cache)
- ✅ Analyze defect (with/without cache, extraction failures)
- ✅ Batch analyze defects
- ✅ Batch mark defects as done
- ✅ Batch reopen defects

### Base Service Methods (JiraBaseService)
- ✅ Search user by email or username (Cloud/Server compatibility)
- ✅ Get assignee history
- ✅ Get previous assignee identifier (with None handling)
- ✅ Reassign issue (with fallback)

### Update Service Methods (JiraUpdateService)
- ✅ Find transition ID by name (English/Chinese)
- ✅ Mark defect as done
- ✅ Reopen defect (with reassignment)

### API Views
- ✅ Search user by email or username endpoint (with validation)
- ✅ Search defects endpoint
- ✅ Analyze defect endpoint (with validation)
- ✅ Mark done endpoint
- ✅ Reopen endpoint

## Mocking Strategy

Tests use comprehensive mocking to avoid external dependencies:
- Jira API client mocked
- LLM service mocked
- Cache service mocked
- Configuration service mocked
- Django request objects mocked

## Notes

- All async tests use `@pytest.mark.asyncio` decorator
- Tests follow pytest conventions and patterns from existing codebase
- Mock fixtures provided for common test scenarios
- Error cases and edge cases are covered

## ⚠️ Warning: Destructive Operations

The following operations will **actually modify Jira issues** and require confirmation:

| Script | Operation | Effect |
|--------|-----------|--------|
| `example_jira_base_service.py` | `--test reassign` | Reassigns issue to another user |
| `example_jira_update_service.py` | `--test mark_done` | Transitions issue to Done status |
| `example_jira_update_service.py` | `--test reopen` | Sets Ready State to No, reassigns |
| `example_ready_for_test_service.py` | `--test mark_done_batch` | Batch mark issues as Done |
| `example_ready_for_test_service.py` | `--test reopen_batch` | Batch reopen issues |
| `example_api_endpoints.py` | `--test mark_done` | Mark issue as Done via API |
| `example_api_endpoints.py` | `--test reopen` | Reopen issue via API |

**Always test with non-production issues first!**
