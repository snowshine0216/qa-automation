# Pytest Testing and Debugging Guide

This guide provides a quick reference for running and debugging Python tests in this project using `pytest`.

## 1. How to Run Tests

### Run all tests in a file
```bash
pytest path/to/test_file.py
```

### Run tests with specific markers
If a test is marked with `@pytest.mark.integration`, you can run it using:
```bash
pytest -m integration path/to/test_file.py
```

### Run with verbose output
```bash
pytest -v path/to/test_file.py
```

---

## 2. How to Run Specific Tests

### Filter by test name
Use the `-k` flag to filter tests by name. This works for substrings from the test function name or class name.
```bash
pytest -k "test_fetch_user_commits" path/to/test_file.py
```

### Run a specific test class
```bash
pytest -k "TestGitHubPRService" path/to/test_file.py
```

### Filter by multiple conditions
```bash
pytest -k "ClassName and test_method_name" path/to/test_file.py
```

---

## 3. How to Debug Tests

### Adding a `main` block for IDE debugging
To easily debug a single test from within your IDE (like VS Code or PyCharm), add this block to the end of your test file:

```python
if __name__ == "__main__":
    import pytest
    # -v: verbose, -s: show print output, -k: filter by name
    pytest.main([__file__, "-v", "-s", "-k", "test_name_to_debug"])
```

### Essential Debugging Flags
*   **`-s`**: Disables capturing of `stdout`. This allows you to see `print()` statements and interact with the debugger (`pdb`).
*   **`--pdb`**: Automatically drops into the Python debugger on failure.
*   **`--lf` (Last Failed)**: Runs only the tests that failed during the last run.

### Using Breakpoints
You can drop into a debugger anywhere in your code or test by inserting:
```python
breakpoint()
```
*Note: Ensure you run pytest with the `-s` flag so you can interact with the debugger.*

---

## Other commands
``` bash
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
source .venv/bin/activate
pytest qm_app/services/github_service/tests/test_github_activity_integration.py::TestGitHubPRServiceActivityFetching::test_fetch_activity_with_file_changes_real -v -s -m integration
```
## Environment Activation Reminder
Always ensure your virtual environment is activated before running tests:
```bash
source .venv/bin/activate
```

