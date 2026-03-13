# Bug Fix: Artifact Filename Double Extension Issue

## Problem Statement

When saving artifacts with a filename that already contains an extension (e.g., `qa_plan.md`), the `build_artifact_path` function appends another `.md` extension, resulting in files like `qa_plan.md.md`.

**Observed Behavior:**
```
output/qa_plans/test-artifact-001/test_qa_plan.md.md  # Wrong
```

**Expected Behavior:**
```
output/qa_plans/test-artifact-001/test_qa_plan.md     # Correct
```

## Root Cause

In `qm_app/services/qa_service/qa_plan_service/storage/metadata_manager.py`, the `build_artifact_path` function blindly appends an extension without checking if the filename already has one:

```python
def build_artifact_path(
    session_dir: Path,
    document_type: str,
    filename: str | None = None,
) -> Path:
    name = filename if filename is not None else document_type
    extension = ".json" if document_type == "data" else ".md"
    return session_dir / f"{name}{extension}"  # BUG: Always appends extension
```

## Solution

Modify `build_artifact_path` to detect if the filename already has a valid extension before appending one.

### Updated Implementation

```python
# Location: qm_app/services/qa_service/qa_plan_service/storage/metadata_manager.py

# Valid artifact extensions
VALID_EXTENSIONS = {".md", ".json"}


def _has_valid_extension(filename: str) -> bool:
    """
    Check if filename already has a valid artifact extension.
    
    Args:
        filename: Filename to check
        
    Returns:
        True if filename ends with a valid extension
    """
    return any(filename.endswith(ext) for ext in VALID_EXTENSIONS)


def _get_extension_for_document_type(document_type: str) -> str:
    """
    Get appropriate extension for document type.
    
    Args:
        document_type: Type of document
        
    Returns:
        Extension string (e.g., ".md" or ".json")
    """
    return ".json" if document_type == "data" else ".md"


def build_artifact_path(
    session_dir: Path,
    document_type: str,
    filename: str | None = None,
) -> Path:
    """
    Build artifact file path.

    Args:
        session_dir: Path to session directory
        document_type: Type of document
        filename: Optional custom filename. If None, uses document_type.
                  If filename already has a valid extension, it is preserved.

    Returns:
        Path to the artifact file
    """
    name = filename if filename is not None else document_type
    
    # Only append extension if filename doesn't already have a valid one
    if _has_valid_extension(name):
        return session_dir / name
    
    extension = _get_extension_for_document_type(document_type)
    return session_dir / f"{name}{extension}"
```

---

## Test Strategy

### Happy Path Tests

| Test Case | Description | Input | Expected Output |
|:----------|:------------|:------|:----------------|
| `test_filename_without_extension` | Adds extension | `"qa_plan"` | `qa_plan.md` |
| `test_filename_with_md_extension` | Preserves .md | `"qa_plan.md"` | `qa_plan.md` |
| `test_filename_with_json_extension` | Preserves .json | `"data.json"` | `data.json` |
| `test_document_type_data` | Uses .json for data type | `document_type="data"` | `*.json` |
| `test_no_filename_uses_type` | Falls back to type | `filename=None` | `{document_type}.md` |

### Edge Cases

| Test Case | Description | Input | Expected Output |
|:----------|:------------|:------|:----------------|
| `test_filename_with_md_in_middle` | Not fooled by .md in name | `"qa.md.plan"` | `qa.md.plan.md` |
| `test_uppercase_extension` | Case insensitive | `"plan.MD"` | `plan.MD` |
| `test_double_extension_input` | Already doubled | `"file.md.md"` | `file.md.md` |
| `test_empty_filename_string` | Empty string | `""` | Falls back to document_type |

---

## Implementation

### Unit Tests

```python
# Location: qm_app/services/qa_service/qa_plan_service/storage/tests/test_metadata_manager.py

import pytest
from pathlib import Path
from ..metadata_manager import (
    build_artifact_path,
    _has_valid_extension,
)


class TestHasValidExtension:
    """Tests for _has_valid_extension helper."""

    def test_md_extension_returns_true(self):
        assert _has_valid_extension("file.md") is True

    def test_json_extension_returns_true(self):
        assert _has_valid_extension("file.json") is True

    def test_no_extension_returns_false(self):
        assert _has_valid_extension("file") is False

    def test_other_extension_returns_false(self):
        assert _has_valid_extension("file.txt") is False

    def test_md_in_middle_returns_false(self):
        assert _has_valid_extension("file.md.something") is False

    def test_uppercase_md_returns_true(self):
        # Should be case-insensitive
        assert _has_valid_extension("file.MD") is True


class TestBuildArtifactPath:
    """Tests for build_artifact_path function."""

    def test_filename_without_extension_adds_md(self):
        result = build_artifact_path(Path("/tmp"), "qa_plan", "my_plan")
        assert result == Path("/tmp/my_plan.md")

    def test_filename_with_md_extension_preserved(self):
        result = build_artifact_path(Path("/tmp"), "qa_plan", "my_plan.md")
        assert result == Path("/tmp/my_plan.md")

    def test_filename_with_json_extension_preserved(self):
        result = build_artifact_path(Path("/tmp"), "data", "config.json")
        assert result == Path("/tmp/config.json")

    def test_no_filename_uses_document_type(self):
        result = build_artifact_path(Path("/tmp"), "qa_plan", None)
        assert result == Path("/tmp/qa_plan.md")

    def test_data_type_uses_json_extension(self):
        result = build_artifact_path(Path("/tmp"), "data", "settings")
        assert result == Path("/tmp/settings.json")

    def test_double_extension_not_added(self):
        """Regression test for the original bug."""
        result = build_artifact_path(Path("/tmp"), "qa_plan", "test_qa_plan.md")
        assert result == Path("/tmp/test_qa_plan.md")
        assert ".md.md" not in str(result)
```

---

## Verification Steps

```bash
# 1. Run unit tests
source .venv/bin/activate
pytest qm_app/services/qa_service/qa_plan_service/storage/tests/test_metadata_manager.py -v

# 2. Manual verification
DJANGO_SETTINGS_MODULE=quality_management.settings \
python -c "
from pathlib import Path
from qm_app.services.qa_service.qa_plan_service.storage.metadata_manager import build_artifact_path

# Test case: filename with extension
result = build_artifact_path(Path('/tmp'), 'qa_plan', 'test.md')
print(f'With extension: {result}')
assert str(result) == '/tmp/test.md', 'Should not add double extension'

# Test case: filename without extension
result = build_artifact_path(Path('/tmp'), 'qa_plan', 'test')
print(f'Without extension: {result}')
assert str(result) == '/tmp/test.md', 'Should add extension'

print('✅ All checks passed')
"

# 3. Integration test - save artifact
DJANGO_SETTINGS_MODULE=quality_management.settings \
python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_draft_agent

# 4. Verify no double extensions in output
ls output/qa_plans/*/
# Should NOT see any .md.md files
```

---

## Implementation Checklist

- [ ] Add `VALID_EXTENSIONS` constant to `metadata_manager.py`
- [ ] Add `_has_valid_extension` helper function
- [ ] Add `_get_extension_for_document_type` helper function
- [ ] Update `build_artifact_path` to check for existing extension
- [ ] Add unit tests for the new functions
- [ ] Run existing tests to ensure no regression
- [ ] Manual verification with artifact saving

---

## Impact Analysis

### Files Modified

| File | Change |
|:-----|:-------|
| `storage/metadata_manager.py` | Add extension checking logic |
| `storage/tests/test_metadata_manager.py` | Add new tests |

### Backward Compatibility

- **No breaking changes**: The function signature remains unchanged
- **Existing behavior preserved**: Files without extensions still get `.md` added
- **Existing double-extension files**: Already saved files with `.md.md` are not affected (manual cleanup may be needed)

---

## Related Issues

- Observed in: `output/qa_plans/45221382-43e1-4724-966b-84bcd72b6b17/qa_plan_webstation_app_content_integration.md.md`
- Observed in: `output/qa_plans/test-artifact-001/test_qa_plan.md.md`
