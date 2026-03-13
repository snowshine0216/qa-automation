# Design Document: Add GitHub User Field to TeamOwnerService

## Document Info

| Field             | Value                                                   |
| ----------------- | ------------------------------------------------------- |
| **Author**        | QAnalyst Team                                           |
| **Created**       | 2026-01-11                                              |
| **Status**        | Draft                                                   |
| **Related Files** | `config/team_owner.yaml`, `qm_app/services/team_owner/` |

---

## 1. Overview

### 1.1 Problem Statement

The TeamOwnerService currently manages team owner information including name, email, features, manager status, and OOO status. However, it lacks GitHub user information which is essential for:

- Correlating code contributions with team owners
- Automating PR assignments and reviews
- Integrating with GitHub-based workflows
- Mapping commits/PRs to responsible team members

### 1.2 Proposed Solution

Add a new optional field `github_user` to the team owner data model that stores the GitHub username for each team owner.

---

## 2. Requirements

### 2.1 Functional Requirements

| ID   | Requirement                                             | Priority |
| ---- | ------------------------------------------------------- | -------- |
| FR-1 | Support `github_user` field in YAML configuration       | High     |
| FR-2 | Include `github_user` in TeamOwnerDTO data model        | High     |
| FR-3 | Expose `github_user` in all owner-related API responses | High     |
| FR-4 | Support lookup of owner by GitHub username              | Medium   |
| FR-5 | Include `github_user` in prompt context for LLM         | Medium   |

### 2.2 Non-Functional Requirements

| ID    | Requirement                                                  | Priority |
| ----- | ------------------------------------------------------------ | -------- |
| NFR-1 | `github_user` field should be optional (backward compatible) | High     |
| NFR-2 | No performance impact on existing operations                 | High     |
| NFR-3 | Maintain existing cache behavior                             | Medium   |

---

## 3. Design

### 3.1 Configuration Schema Update (DONE)

**File**: `config/team_owner.yaml`

The YAML configuration already supports the `github_user` field. The schema definition:

```yaml
# Team owner with GitHub user
- name: "Owner Name"
  email: "owner@company.com"
  github_user: "owner_github_username" # NEW: Optional GitHub username
  features:
    - Feature Area 1
    - Feature Area 2
```

**Field Specification**:

| Field         | Type   | Required | Default | Description                      |
| ------------- | ------ | -------- | ------- | -------------------------------- |
| `github_user` | string | No       | `None`  | GitHub username without @ prefix |

### 3.2 Data Model Changes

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
    github_user: Optional[str] = None  # NEW FIELD
```

#### Method Updates

**`from_yaml_dict()`** - Parse `github_user` from YAML:

```python
@classmethod
def from_yaml_dict(cls, data: dict) -> 'TeamOwnerDTO':
    # ... existing parsing ...
    github_user = data.get('github_user')  # NEW: Extract github_user
    return cls(
        name=name,
        email=email,
        features=features,
        team_po=team_po,
        status=status,
        is_manager=is_manager,
        github_user=github_user,  # NEW: Include in constructor
    )
```

**`to_dict()`** - Include `github_user` in serialization:

```python
def to_dict(self) -> dict:
    return {
        'name': self.name,
        'email': self.email,
        'features': self.features,
        'team_po': self.team_po,
        'status': self.status.value,
        'is_manager': self.is_manager,
        'github_user': self.github_user,  # NEW: Include in output
    }
```

### 3.3 Service Layer Changes

**File**: `qm_app/services/team_owner/team_owner_service.py`

#### New Method: `get_owner_by_github_user()`

```python
def get_owner_by_github_user(self, github_user: str) -> Optional[TeamOwnerDTO]:
    """
    Get team owner by GitHub username.

    Args:
        github_user: GitHub username to search for

    Returns:
        TeamOwnerDTO if found, None otherwise
    """
```

**Implementation Logic**:

1. Load owners from cache or configuration
2. Search for matching `github_user` (case-insensitive comparison)
3. Return first match or None

### 3.4 API Endpoint Changes

**File**: `qm_app/views/jira/team_owner_views.py`

#### Existing Endpoints Updates

All existing endpoints will automatically include `github_user` in responses since `TeamOwnerDTO.to_dict()` will include it:

- `GET /api/jira/customer-defects/owners`
- `GET /api/jira/customer-defects/owners/name/{owner_name}`
- `GET /api/jira/customer-defects/owners/manager`

#### New Endpoint: Get Owner by GitHub User

```
GET /api/jira/customer-defects/owners/github/{github_user}
```

**Response**:

```json
{
  "name": "Yaoli, Li",
  "email": "yaolli@microstrategy.com",
  "github_user": "yaolli_mstr",
  "features": ["Transaction", "Backend features", "Custom Crash"],
  "status": "active",
  "is_manager": false
}
```

**Error Response** (404):

```json
{
  "error": "Owner not found",
  "github_user": "unknown_user"
}
```

### 3.5 URL Configuration

**File**: `qm_app/urls/jira_urls.py`

Add new URL pattern:

```python
path(
    'customer-defects/owners/github/<str:github_user>',
    team_owner_views.get_owner_by_github_user,
    name='get_owner_by_github_user'
),
```

---

## 4. API Response Examples

### 4.1 List Owners Response (Updated)

```json
{
  "owners": [
    {
      "name": "Yaoli, Li",
      "email": "yaolli@microstrategy.com",
      "github_user": "yaolli_mstr",
      "features": ["Transaction", "Backend features", "Custom Crash"],
      "status": "active",
      "is_manager": false
    },
    {
      "name": "Xue, Yin",
      "email": "xuyin@microstrategy.com",
      "github_user": "xuyin_mstr",
      "features": [
        "Report Editor",
        "Custom Application",
        "Collaboration Service"
      ],
      "status": "active",
      "is_manager": false
    }
  ],
  "total": 2
}
```

### 4.2 Owner Without GitHub User

For backward compatibility, owners without `github_user` configured will return `null`:

```json
{
  "name": "Legacy Owner",
  "email": "legacy@company.com",
  "github_user": null,
  "features": ["Feature A"],
  "status": "active",
  "is_manager": false
}
```

---

## 5. Integration Points

### 5.1 Affected Components

| Component             | Impact | Changes Required                        |
| --------------------- | ------ | --------------------------------------- |
| `TeamOwnerDTO`        | High   | Add `github_user` field                 |
| `TeamOwnerService`    | Medium | Add `get_owner_by_github_user()` method |
| `team_owner_views.py` | Medium | Add new endpoint                        |
| `jira_urls.py`        | Low    | Add URL pattern                         |
| Jinja2 Templates      | Low    | Optional: use in prompts                |

### 5.2 Downstream Consumers

The following services may benefit from the `github_user` field:

1. **GitHub Service** - Map PRs/commits to team owners
2. **Code Migration Service** - Identify code ownership
3. **DefectOwnerAssignmentService** - Enhanced owner context in prompts
4. **Reporting Services** - Correlate GitHub activity with owners

---

## 6. Testing Strategy

### 6.1 Unit Tests

| Test Case                           | Description                                        |
| ----------------------------------- | -------------------------------------------------- |
| `test_github_user_parsing`          | Verify `github_user` is correctly parsed from YAML |
| `test_github_user_in_dto`           | Verify field is included in TeamOwnerDTO           |
| `test_get_owner_by_github_user`     | Test lookup by GitHub username                     |
| `test_github_user_none_handling`    | Test when `github_user` is not configured          |
| `test_to_dict_includes_github_user` | Verify serialization includes field                |
| `test_case_insensitive_search`      | Test case-insensitive GitHub user lookup           |

### 6.2 Integration Tests

| Test Case                       | Description                                |
| ------------------------------- | ------------------------------------------ |
| `test_api_includes_github_user` | Verify API responses include `github_user` |
| `test_new_endpoint_found`       | Test `/owners/github/{user}` returns owner |
| `test_new_endpoint_not_found`   | Test 404 for unknown GitHub user           |

---

## 7. Rollout Plan

### Phase 1: Data Model & Service (No Breaking Changes)

1. Update `TeamOwnerDTO` with optional `github_user` field
2. Update `from_yaml_dict()` to parse `github_user`
3. Update `to_dict()` to include `github_user`
4. Add `get_owner_by_github_user()` method

### Phase 2: API Updates

1. Existing endpoints automatically include `github_user` in responses
2. Add new `/owners/github/{github_user}` endpoint
3. Update API documentation

### Phase 3: Integration

1. Update consuming services to utilize `github_user`
2. Update Jinja2 prompt templates if needed

---

## 8. Backward Compatibility

| Aspect             | Compatibility                                      |
| ------------------ | -------------------------------------------------- |
| YAML Configuration | ✅ Backward compatible - `github_user` is optional |
| API Responses      | ✅ Additive change only - new field `github_user`  |
| Existing Endpoints | ✅ No breaking changes                             |
| Data Model         | ✅ New optional field with `None` default          |

---

## 9. Future Considerations

1. **GitHub User Validation**: Consider validating GitHub usernames against GitHub API
2. **Multiple GitHub Accounts**: Support for owners with multiple GitHub accounts
3. **GitHub Team Integration**: Map team owners to GitHub teams
4. **Auto-Discovery**: Automatically populate `github_user` from email domain patterns

---

## 10. Appendix

### A. Current Configuration Sample

```yaml
# config/team_owner.yaml (current state with github_user)
- name: "Yaoli, Li"
  email: "yaolli@microstrategy.com"
  github_user: "yaolli_mstr"
  features:
    - Transaction
    - Backend features
    - Custom Crash
```

### B. Related Documentation

- [TeamOwnerService README](README.md)
- [ConfigurationService Documentation](../../configuration_service/docs/)
- [Jira URL Patterns](../../../urls/jira_urls.py)
