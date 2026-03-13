# Design Document: Add GitHub Repo Field to TeamOwnerService

## Document Info

| Field             | Value                                                   |
| ----------------- | ------------------------------------------------------- |
| **Author**        | QAnalyst Team                                           |
| **Created**       | 2026-01-11                                              |
| **Status**        | Implemented                                             |
| **Related Files** | `config/team_owner.yaml`, `qm_app/services/team_owner/` |

---

## 1. Overview

### 1.1 Problem Statement

The TeamOwnerService currently supports `github_user` for mapping team owners to their GitHub accounts. However, there is no way to associate team owners with specific **GitHub repositories** they are responsible for.

The new `github_repo` field in `config/team_owner.yaml` allows mapping team owners to their assigned repositories for:

- Scoping GitHub activity summaries to relevant repositories per owner
- Identifying repository ownership for code review assignments
- Filtering PR/commit data to specific repositories per team member
- Enabling repository-based activity reporting

### 1.2 Current YAML Configuration (Updated)

```yaml
- name: "Yaoli, Li"
  email: "yaolli@microstrategy.com"
  github_user: "yaolli_mstr"
  features:
    - Transaction
    - Backend features
    - Custom Crash
  github_repo: # NEW FIELD
    - "mstr-tech/Yati"
    - "mstr-tech/VizTestAutomation"
    - "mstr-kiai/web-dossier"
    - "mstr-kiai/biweb"
    - "mstr-kiai/workstation-automation"
    - "mstr-kiai/dossier-mobile"
```

### 1.3 Proposed Solution

Add a new optional field `github_repo` to the team owner data model that stores a list of GitHub repository names (in `org/repo` format) for each team owner.

---

## 2. Requirements

### 2.1 Functional Requirements

| ID   | Requirement                                             | Priority |
| ---- | ------------------------------------------------------- | -------- |
| FR-1 | Parse `github_repo` field from YAML configuration       | High     |
| FR-2 | Include `github_repo` in TeamOwnerDTO data model        | High     |
| FR-3 | Expose `github_repo` in all owner-related API responses | High     |
| FR-4 | Support lookup of owners by repository name             | Medium   |
| FR-5 | Support lookup of all repositories for a specific owner | Medium   |
| FR-6 | Provide deduplication of repositories across all owners | Low      |

### 2.2 Non-Functional Requirements

| ID    | Requirement                                                  | Priority |
| ----- | ------------------------------------------------------------ | -------- |
| NFR-1 | `github_repo` field should be optional (backward compatible) | High     |
| NFR-2 | No performance impact on existing operations                 | High     |
| NFR-3 | Maintain existing cache behavior                             | Medium   |
| NFR-4 | Consistent repository format validation (`org/repo`)         | High     |
| NFR-5 | Normalize repository names to lowercase                      | High     |

---

## 3. Design

### 3.1 Configuration Schema Update (DONE ✅)

**File**: `config/team_owner.yaml`

The YAML configuration already includes the `github_repo` field. Schema definition:

```yaml
# Team owner with GitHub repos
- name: "Owner Name"
  email: "owner@company.com"
  github_user: "owner_github_username"
  github_repo: # NEW: Optional list of repos
    - "org/repo-name-1"
    - "org/repo-name-2"
  features:
    - Feature Area 1
```

**Field Specification**:

| Field         | Type           | Required | Default | Description                               |
| ------------- | -------------- | -------- | ------- | ----------------------------------------- |
| `github_repo` | `List[string]` | No       | `[]`    | List of GitHub repos in `org/repo` format |

### 3.2 Validation Utility Function

**File**: `qm_app/services/team_owner/models.py`

Add a validation function to ensure repository names follow the `org/repo` format:

```python
import re
from typing import List, Tuple

# Regex pattern for validating org/repo format
# - org: alphanumeric, hyphens, underscores (1+ chars)
# - repo: alphanumeric, hyphens, underscores, dots (1+ chars)
REPO_FORMAT_PATTERN = re.compile(r'^[a-z0-9_-]+/[a-z0-9._-]+$')


def validate_repo_format(repo: str) -> bool:
    """
    Validate that a repository name follows the 'org/repo' format.

    Args:
        repo: Repository name to validate (should be lowercase)

    Returns:
        True if valid format, False otherwise

    Examples:
        >>> validate_repo_format('mstr-kiai/web-dossier')
        True
        >>> validate_repo_format('invalid-format')
        False
        >>> validate_repo_format('org/repo/extra')
        False
    """
    if not repo or not isinstance(repo, str):
        return False
    return bool(REPO_FORMAT_PATTERN.match(repo))


def normalize_and_validate_repos(repos: List[str]) -> Tuple[List[str], List[str]]:
    """
    Normalize repository names to lowercase and validate format.

    Args:
        repos: List of repository names from YAML

    Returns:
        Tuple of (valid_repos, invalid_repos)
        - valid_repos: Normalized lowercase repos that passed validation
        - invalid_repos: Original repos that failed validation

    Example:
        >>> normalize_and_validate_repos(['MSTR-KIAI/Web-Dossier', 'invalid'])
        (['mstr-kiai/web-dossier'], ['invalid'])
    """
    valid_repos = []
    invalid_repos = []

    for repo in repos:
        if not isinstance(repo, str):
            invalid_repos.append(str(repo))
            continue

        normalized = repo.lower().strip()
        if validate_repo_format(normalized):
            valid_repos.append(normalized)
        else:
            invalid_repos.append(repo)

    return valid_repos, invalid_repos
```

### 3.3 Data Model Changes

**File**: `qm_app/services/team_owner/models.py`

#### TeamOwnerDTO Updates

```python
@dataclass
class TeamOwnerDTO:
    name: str
    email: str
    features: List[str] = field(default_factory=list)
    team_po: Optional[str] = None
    status: OwnerStatus = OwnerStatus.ACTIVE
    is_manager: bool = False
    github_user: Optional[str] = None
    github_repos: List[str] = field(default_factory=list)  # NEW FIELD
```

#### Method Updates

**`from_yaml_dict()`** - Parse `github_repo` from YAML with validation and normalization:

```python
@classmethod
def from_yaml_dict(cls, data: Dict[str, Any]) -> 'TeamOwnerDTO':
    """Create TeamOwnerDTO from YAML dictionary."""
    # ... existing parsing ...

    # NEW: Extract and normalize github_repos with validation
    raw_repos = data.get('github_repo', [])
    valid_repos, invalid_repos = normalize_and_validate_repos(raw_repos)

    # Log warning for invalid repos (but don't fail)
    if invalid_repos:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(
            f"Invalid repo format for owner '{data.get('name', 'unknown')}': "
            f"{invalid_repos}. Expected 'org/repo' format (lowercase)."
        )

    return cls(
        name=data.get('name', ''),
        email=data.get('email', ''),
        features=data.get('features', []),
        team_po=data.get('team_po'),
        status=OwnerStatus.from_string(data.get('status')),
        is_manager=data.get('manager', False),
        github_user=data.get('github_user'),
        github_repos=valid_repos,  # NEW: Include only valid, normalized repos
    )
```

**`to_dict()`** - Include `github_repos` in serialization:

```python
def to_dict(self) -> dict:
    return {
        'name': self.name,
        'email': self.email,
        'features': self.features,
        'team_po': self.team_po,
        'status': self.status.value,
        'is_manager': self.is_manager,
        'github_user': self.github_user,
        'github_repos': self.github_repos,  # NEW: Include in output
    }
```

### 3.4 Service Layer Changes

**File**: `qm_app/services/team_owner/team_owner_service.py`

#### New Method: `get_owners_by_repo()`

```python
def get_owners_by_repo(self, repo_name: str) -> List[TeamOwnerDTO]:
    """
    Get all team owners responsible for a specific repository.

    Returns ALL owners that have this repo in their github_repos list.
    When a repository is shared between multiple owners, all matching
    owners are returned.

    Args:
        repo_name: Repository name in 'org/repo' format (case-insensitive)

    Returns:
        List of TeamOwnerDTO objects that have this repo in their github_repos.
        Returns empty list if no owners found or invalid repo format.

    Example:
        >>> service.get_owners_by_repo('mstr-kiai/web-dossier')
        [<TeamOwnerDTO: Yaoli, Li>, <TeamOwnerDTO: Xue, Yin>, ...]  # All owners with this repo
    """
    pass  # STUB - Implementation to be added
```

**Implementation Logic**:

1. Validate `repo_name` format using `validate_repo_format()`
2. Normalize `repo_name` to lowercase for case-insensitive comparison
3. Load all owners from cache or configuration
4. Filter owners where normalized `repo_name` exists in their `github_repos` list
5. Return ALL matching owners (shared repos return multiple owners)

#### New Method: `get_repos_for_owner()`

```python
def get_repos_for_owner(self, owner_identifier: str) -> List[str]:
    """
    Get all repositories assigned to a specific owner.

    Args:
        owner_identifier: Owner's name, email, or github_user

    Returns:
        List of repository names in 'org/repo' format, or empty list if not found
    """
    pass  # STUB - Implementation to be added
```

**Implementation Logic**:

1. Try to find owner by name, email, or github_user (in that order)
2. If owner found, return their `github_repos` list
3. If owner not found, return empty list

#### New Method: `get_all_repos()`

```python
def get_all_repos(self) -> List[str]:
    """
    Get all unique repositories across all team owners.

    Returns:
        List of repository names in 'org/repo' format
    """
    pass  # STUB - Implementation to be added
```

**Implementation Logic**:

1. Load all owners
2. Collect all `github_repos` from all owners
3. Return unique set as sorted list

### 3.5 API Endpoint Changes

**File**: `qm_app/views/jira/team_owner_views.py`

#### Existing Endpoints Updates

All existing endpoints will automatically include `github_repos` in responses since `TeamOwnerDTO.to_dict()` will include it:

- `GET /api/jira/customer-defects/owners`
- `GET /api/jira/customer-defects/owners/name/{owner_name}`
- `GET /api/jira/customer-defects/owners/manager`

#### New Endpoint: Get Owners by Repository

```
GET /api/jira/customer-defects/owners/repo/{repo_name}
```

**Path Parameter**:

- `repo_name`: Repository name in URL-encoded `org/repo` format (e.g., `mstr-kiai%2Fweb-dossier`)

**Response** (200):

```json
{
  "repository": "mstr-kiai/web-dossier",
  "owners": [
    {
      "name": "Yaoli, Li",
      "email": "yaolli@microstrategy.com",
      "github_user": "yaolli_mstr",
      "github_repos": ["mstr-tech/Yati", "mstr-kiai/web-dossier", "..."],
      "features": ["Transaction", "Backend features"],
      "status": "active",
      "is_manager": false
    }
  ],
  "total": 1
}
```

**Response** (404):

```json
{
  "error": "No owners found for repository",
  "repository": "unknown/repo"
}
```

#### New Endpoint: Get All Repositories

```
GET /api/jira/customer-defects/owners/repos
```

**Response** (200):

```json
{
  "repositories": [
    "mstr-kiai/android-dossier",
    "mstr-kiai/biweb",
    "mstr-kiai/dossier-mobile",
    "mstr-kiai/quality-tool-suite",
    "mstr-kiai/web-dossier",
    "mstr-kiai/workstation-automation",
    "mstr-tech/android-test",
    "mstr-tech/application_jenkins_configfile",
    "mstr-tech/mobile-test-automation",
    "mstr-tech/VizTestAutomation",
    "mstr-tech/Yati"
  ],
  "total": 11
}
```

### 3.6 URL Configuration

**File**: `qm_app/urls/jira_urls.py`

Add new URL patterns:

```python
# GitHub repository related endpoints
path(
    'customer-defects/owners/repo/<path:repo_name>',
    team_owner_views.get_owners_by_repo,
    name='get_owners_by_repo'
),
path(
    'customer-defects/owners/repos',
    team_owner_views.get_all_repos,
    name='get_all_repos'
),
```

---

## 4. API Response Examples

### 4.1 Owner Response with GitHub Repos

```json
{
  "name": "Xue, Yin",
  "email": "xuyin@microstrategy.com",
  "github_user": "xuyin_mstr",
  "github_repos": [
    "mstr-tech/mobile-test-automation",
    "mstr-kiai/web-dossier",
    "mstr-kiai/workstation-automation",
    "mstr-kiai/android-dossier",
    "mstr-kiai/quality-tool-suite",
    "mstr-tech/application_jenkins_configfile"
  ],
  "features": ["Report Editor", "Custom Application", "Collaboration Service"],
  "status": "active",
  "is_manager": false
}
```

### 4.2 Owner Without GitHub Repos

For backward compatibility, owners without `github_repo` configured will return empty list:

```json
{
  "name": "Lingping, Zhu",
  "email": "lizhu@microstrategy.com",
  "github_user": "lizhu_mstr",
  "github_repos": [],
  "features": [
    "iOS App",
    "Other features like Developer parity, other editors"
  ],
  "status": "active",
  "is_manager": true
}
```

---

## 5. Integration Points

### 5.1 Affected Components

| Component                      | Impact | Changes Required                                                       |
| ------------------------------ | ------ | ---------------------------------------------------------------------- |
| `TeamOwnerDTO`                 | High   | Add `github_repos` field                                               |
| `TeamOwnerService`             | Medium | Add `get_owners_by_repo()`, `get_repos_for_owner()`, `get_all_repos()` |
| `team_owner_views.py`          | Medium | Add new endpoints                                                      |
| `jira_urls.py`                 | Low    | Add URL patterns                                                       |
| `GitHubActivitySummaryService` | High   | Use repos to scope activity queries                                    |

### 5.2 Downstream Consumers

The following services will benefit from the `github_repos` field:

1. **GitHubActivitySummaryService** - Use owner's repos to scope activity fetching
2. **GitHub PR Service** - Filter PRs by owner's repositories
3. **Reporting Services** - Generate per-owner repository activity reports
4. **Code Ownership Service** - Map repositories to responsible owners

### 5.3 Integration with GitHubActivitySummaryService

The primary consumer of `github_repos` will be the `GitHubActivitySummaryService`:

```python
# In GitHubActivitySummaryService._resolve_repos_for_user()
def _resolve_repos_for_user(self, github_user: str, override_repos: Optional[List[str]] = None) -> List[str]:
    """
    Resolve which repositories to query for a user's activity.

    Priority:
    1. Explicit override_repos (if provided)
    2. User's configured github_repos from team_owner.yaml
    3. Empty list (no repos to query)
    """
    if override_repos:
        return override_repos

    owner = self.team_owner_service.get_owner_by_github_user(github_user)
    if owner:
        return owner.github_repos

    return []
```

---

## 6. Testing Strategy

### 6.1 Unit Tests

| Test Case                                   | Description                                               |
| ------------------------------------------- | --------------------------------------------------------- |
| `test_github_repos_parsing`                 | Verify `github_repo` is correctly parsed from YAML        |
| `test_github_repos_normalized_lowercase`    | Verify repos are normalized to lowercase                  |
| `test_github_repos_invalid_format_filtered` | Verify invalid format repos are filtered out with warning |
| `test_github_repos_in_dto`                  | Verify field is included in TeamOwnerDTO                  |
| `test_github_repos_default_empty`           | Test default empty list when `github_repo` not configured |
| `test_to_dict_includes_github_repos`        | Verify serialization includes field                       |
| `test_validate_repo_format_valid`           | Test valid org/repo formats pass validation               |
| `test_validate_repo_format_invalid`         | Test invalid formats fail validation                      |
| `test_get_owners_by_repo`                   | Test lookup by repository name                            |
| `test_get_owners_by_repo_case_insensitive`  | Test case-insensitive repo lookup                         |
| `test_get_owners_by_repo_returns_all`       | Test shared repo returns ALL matching owners              |
| `test_get_owners_by_repo_no_match`          | Test empty result for unknown repo                        |
| `test_get_owners_by_repo_invalid_format`    | Test empty result for invalid repo format                 |
| `test_get_repos_for_owner_by_name`          | Test getting repos by owner name                          |
| `test_get_repos_for_owner_by_github_user`   | Test getting repos by github user                         |
| `test_get_all_repos_deduplicated`           | Test all repos with deduplication                         |
| `test_get_all_repos_with_duplicates`        | Test all repos without deduplication                      |

### 6.2 Test Stubs

```python
# File: qm_app/services/team_owner/tests/test_team_owner_service.py

class TestRepoFormatValidation:
    """Tests for repository format validation utility."""

    def test_validate_repo_format_valid_simple(self):
        """Test valid simple org/repo format."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('mstr-kiai/web-dossier') is True
        assert validate_repo_format('org/repo') is True

    def test_validate_repo_format_valid_with_special_chars(self):
        """Test valid format with allowed special characters."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('mstr_tech/viz-test_automation') is True
        assert validate_repo_format('org123/repo.config') is True

    def test_validate_repo_format_invalid_no_slash(self):
        """Test invalid format without slash."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('invalidformat') is False

    def test_validate_repo_format_invalid_multiple_slashes(self):
        """Test invalid format with multiple slashes."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('org/sub/repo') is False

    def test_validate_repo_format_invalid_empty(self):
        """Test invalid empty or None input."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('') is False
        assert validate_repo_format(None) is False

    def test_validate_repo_format_invalid_uppercase(self):
        """Test that uppercase is invalid (must be lowercase)."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('MSTR-KIAI/Web-Dossier') is False

    def test_normalize_and_validate_repos_mixed(self):
        """Test normalization and validation with mixed input."""
        from qm_app.services.team_owner.models import normalize_and_validate_repos
        valid, invalid = normalize_and_validate_repos([
            'MSTR-KIAI/Web-Dossier',  # Valid but uppercase -> normalized
            'org/repo',                # Valid
            'invalid-no-slash',        # Invalid
            'too/many/slashes',        # Invalid
        ])
        assert valid == ['mstr-kiai/web-dossier', 'org/repo']
        assert invalid == ['invalid-no-slash', 'too/many/slashes']


class TestGitHubReposField:
    """Tests for github_repos field functionality."""

    @pytest.fixture
    def mock_yaml_data_with_repos(self):
        """Sample YAML data with github_repo field (mixed case for normalization test)."""
        return [
            {
                'name': 'Owner A',
                'email': 'a@example.com',
                'github_user': 'owner_a',
                'github_repo': ['ORG/Repo-1', 'org/repo-2', 'org/shared-repo'],  # Mixed case
                'features': ['Feature A']
            },
            {
                'name': 'Owner B',
                'email': 'b@example.com',
                'github_user': 'owner_b',
                'github_repo': ['org/repo-3', 'org/shared-repo'],  # shared-repo overlaps
                'features': ['Feature B']
            },
            {
                'name': 'Owner C',
                'email': 'c@example.com',
                'github_user': 'owner_c',
                'features': ['Feature C']
                # No github_repo - tests backward compatibility
            },
            {
                'name': 'Owner D',
                'email': 'd@example.com',
                'github_user': 'owner_d',
                'github_repo': ['valid/repo', 'invalid-no-slash'],  # Has invalid entry
                'features': ['Feature D']
            }
        ]

    def test_github_repos_parsing(self, mock_service_with_repos):
        """Verify github_repo is correctly parsed from YAML."""
        pass  # STUB

    def test_github_repos_normalized_lowercase(self, mock_service_with_repos):
        """Verify repos are normalized to lowercase during parsing."""
        # Owner A has 'ORG/Repo-1' which should become 'org/repo-1'
        pass  # STUB

    def test_github_repos_invalid_format_filtered(self, mock_service_with_repos):
        """Verify invalid format repos are filtered out with warning."""
        # Owner D has 'invalid-no-slash' which should be filtered
        pass  # STUB

    def test_github_repos_default_empty_list(self, mock_service_with_repos):
        """Verify default empty list when github_repo not configured."""
        # Owner C has no github_repo field
        pass  # STUB

    def test_to_dict_includes_github_repos(self, mock_service_with_repos):
        """Verify serialization includes github_repos field."""
        pass  # STUB

    def test_get_owners_by_repo_single_match(self, mock_service_with_repos):
        """Test lookup returns single owner for unique repo."""
        # 'org/repo-1' only belongs to Owner A
        pass  # STUB

    def test_get_owners_by_repo_returns_all_for_shared(self, mock_service_with_repos):
        """Test lookup returns ALL owners for shared repo."""
        # 'org/shared-repo' belongs to both Owner A and Owner B
        # Should return BOTH owners, not just one
        pass  # STUB

    def test_get_owners_by_repo_case_insensitive(self, mock_service_with_repos):
        """Test case-insensitive repository lookup."""
        # Query 'ORG/REPO-1' should match 'org/repo-1'
        pass  # STUB

    def test_get_owners_by_repo_no_match(self, mock_service_with_repos):
        """Test empty result for unknown repository."""
        pass  # STUB

    def test_get_owners_by_repo_invalid_format_returns_empty(self, mock_service_with_repos):
        """Test that invalid repo format returns empty list."""
        # Query 'invalid-no-slash' should return empty (format validation)
        pass  # STUB

    def test_get_repos_for_owner_by_name(self, mock_service_with_repos):
        """Test getting repos by owner name."""
        pass  # STUB

    def test_get_repos_for_owner_by_github_user(self, mock_service_with_repos):
        """Test getting repos by github username."""
        pass  # STUB

    def test_get_repos_for_owner_not_found(self, mock_service_with_repos):
        """Test empty list for unknown owner."""
        pass  # STUB

    def test_get_all_repos_deduplicated(self, mock_service_with_repos):
        """Test all repos with deduplication removes shared-repo duplicate."""
        pass  # STUB

    def test_get_all_repos_with_duplicates(self, mock_service_with_repos):
        """Test all repos without deduplication includes duplicates."""
        pass  # STUB
```

### 6.3 Integration Tests

| Test Case                        | Description                                 |
| -------------------------------- | ------------------------------------------- |
| `test_api_includes_github_repos` | Verify API responses include `github_repos` |
| `test_api_get_owners_by_repo`    | Test `/owners/repo/{repo}` endpoint         |
| `test_api_get_all_repos`         | Test `/owners/repos` endpoint               |
| `test_integration_with_yaml`     | Test parsing from real `team_owner.yaml`    |

---

## 7. Implementation Checklist

### Phase 1: Data Model & Service (No Breaking Changes)

- [x] Update `TeamOwnerDTO` with `github_repos: List[str]` field
- [x] Update `from_yaml_dict()` to parse `github_repo` from YAML
- [x] Update `to_dict()` to include `github_repos`
- [x] Add `get_owners_by_repo()` method to service
- [x] Add `get_repos_for_owner()` method to service
- [x] Add `get_all_repos()` method to service
- [x] Write unit tests for all new functionality

### Phase 2: API Updates

- [x] Existing endpoints automatically include `github_repos` in responses
- [x] Add new `/owners/repo/{repo_name}` endpoint
- [x] Add new `/owners/repos` endpoint
- [x] Update API documentation

### Phase 3: Integration with GitHubActivitySummaryService

- [ ] Update `_resolve_repos_for_user()` to use owner's `github_repos`
- [ ] Add integration tests for activity fetching with configured repos

---

## 8. Backward Compatibility

| Aspect             | Compatibility                                      |
| ------------------ | -------------------------------------------------- |
| YAML Configuration | ✅ Backward compatible - `github_repo` is optional |
| API Responses      | ✅ Additive change only - new field `github_repos` |
| Existing Endpoints | ✅ No breaking changes                             |
| Data Model         | ✅ New optional field with empty list default      |

---

## 9. Design Decisions (Resolved)

The following questions were reviewed and decisions made:

| Question                              | Decision                           | Rationale                                                                |
| ------------------------------------- | ---------------------------------- | ------------------------------------------------------------------------ |
| **Repository format validation**      | ✅ Yes, validate `org/repo` format | Use regex pattern `^[a-z0-9_-]+/[a-z0-9._-]+$` to ensure consistency     |
| **Case sensitivity**                  | ✅ Yes, enforce lowercase          | Normalize all repos to lowercase during parsing to avoid case mismatches |
| **Shared repositories**               | ✅ Return ALL owners               | `get_owners_by_repo()` returns all matching owners for transparency      |
| **Repository aliasing (.git suffix)** | ❌ Not implemented                 | Out of scope for initial implementation; can be added later if needed    |

### Validation Behavior

- **Valid repos**: Parsed, normalized to lowercase, stored in DTO
- **Invalid repos**: Filtered out with a warning log (does not fail parsing)
- **Lookup behavior**: All lookups are case-insensitive (query is normalized)

---

## 10. Changelog

| Date       | Version | Author   | Changes                                                                |
| ---------- | ------- | -------- | ---------------------------------------------------------------------- |
| 2026-01-11 | 1.0     | QAnalyst | Initial design document for github_repo                                |
| 2026-01-11 | 1.1     | QAnalyst | Implementation complete: models, service methods, API endpoints, tests |

---

## 11. Appendix

### A. Current YAML Sample (with github_repo)

```yaml
# config/team_owner.yaml (current state)
- name: "Yaoli, Li"
  email: "yaolli@microstrategy.com"
  github_user: "yaolli_mstr"
  features:
    - Transaction
    - Backend features
    - Custom Crash
  github_repo:
    - "mstr-tech/Yati"
    - "mstr-tech/VizTestAutomation"
    - "mstr-kiai/web-dossier"
    - "mstr-kiai/biweb"
    - "mstr-kiai/workstation-automation"
    - "mstr-kiai/dossier-mobile"

- name: "Xue, Yin"
  email: "xuyin@microstrategy.com"
  github_user: "xuyin_mstr"
  features:
    - Report Editor
    - Custom Application
    - Collaboration Service
  github_repo:
    - "mstr-tech/mobile-test-automation"
    - "mstr-kiai/web-dossier"
    - "mstr-kiai/workstation-automation"
    - "mstr-kiai/android-dossier"
    - "mstr-kiai/quality-tool-suite"
    - "mstr-tech/application_jenkins_configfile"
```

### B. Related Documentation

- [DESIGN_GITHUB_USER_FIELD.md](DESIGN_GITHUB_USER_FIELD.md) - Previous design for `github_user` field
- [TeamOwnerService README](README.md)
- [GitHubActivitySummaryService Design](../../github_service/docs/github_activity_summary/)
