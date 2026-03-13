# Team Owner Service

## Overview

The Team Owner Service provides centralized management of team owner data loaded from YAML configuration files. It replaces direct database access with a YAML-based approach, enabling easier configuration management and explicit handling of Out of Office (OOO) status.

## Key Features

1. **YAML-based Configuration**: Team owners are defined in `config/team_owner.yaml`
2. **Out of Office Handling**: Automatically excludes OOO owners from defect assignments
3. **Manager Fallback**: Designated manager serves as fallback when primary owners are OOO
4. **Integration with ConfigurationService**: Uses cached configuration loading
5. **Jinja2 Prompt Templates**: Dynamic prompt generation with team owner context
6. **GitHub User Mapping**: Map owners to GitHub usernames for activity tracking
7. **GitHub Repository Assignment**: Assign repositories to owners for scoped activity queries

## Architecture

```
TeamOwnerService
├── models.py              # TeamOwnerDTO, OwnerStatus
├── team_owner_service.py  # Core business logic
├── __init__.py           # Module exports
├── tests/
│   └── test_team_owner_service.py
└── docs/
    └── README.md
```

## Usage

### Basic Usage

```python
from qm_app.services.team_owner import TeamOwnerService, get_team_owner_service

# Using singleton instance (recommended)
service = get_team_owner_service()

# Get all owners
all_owners = service.get_all_owners()

# Get only available owners (excludes OOO)
available_owners = service.get_available_owners()

# Get OOO owners
ooo_owners = service.get_out_of_office_owners()

# Get designated manager
manager = service.get_manager()

# Search owners
results = service.search_owners("zhu")

# Get formatted context for LLM prompts
prompt_context = service.format_owners_for_prompt()

# GitHub repository operations (NEW in v1.2)
# Get all owners for a specific repository (returns ALL matching owners)
owners = service.get_owners_by_repo('mstr-kiai/web-dossier')

# Get repositories for a specific owner (by name, email, or github_user)
repos = service.get_repos_for_owner('Yaoli, Li')

# Get all unique repositories across all owners
all_repos = service.get_all_repos(deduplicate=True)
```

### Integration with DefectOwnerAssignmentService

The `DefectOwnerAssignmentService` uses `TeamOwnerService` for loading team owners:

```python
# In DefectOwnerAssignmentService._render_prompt_with_jinja2():
available_owners = self.team_owner_service.get_available_owners()
ooo_owners = self.team_owner_service.get_out_of_office_owners()
manager = self.team_owner_service.get_manager()
```

## Configuration

### team_owner.yaml Structure

```yaml
# Team owner without special flags (default: available, not manager)
- name: "Owner Name"
  email: "owner@company.com"
  features:
    - Feature Area 1
    - Feature Area 2

# Team manager (fallback for OOO assignments)
- name: "Lingping, Zhu"
  manager: true # This owner is the designated manager/fallback
  email: "lizhu@strategy.com"
  features:
    - iOS App
    - Other features

# Out of Office owner (will be excluded from assignments)
- name: "Shuang, Wang"
  email: "shuanwang@strategy.com"
  features:
    - Library Home Page
    - BIWeb
  status: "Out of Office" # This owner is currently unavailable

# Owner with GitHub user and repositories
- name: "Yaoli, Li"
  email: "yaolli@microstrategy.com"
  github_user: "yaolli_mstr"
  github_repo: # NEW: GitHub repositories this owner is responsible for
    - "mstr-tech/Yati"
    - "mstr-kiai/web-dossier"
    - "mstr-kiai/workstation-automation"
  features:
    - Transaction
    - Backend features
```

### Field Definitions

| Field         | Type    | Required | Description                                                                                                                                                                   |
| ------------- | ------- | -------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`        | string  | Yes      | Team owner's display name                                                                                                                                                     |
| `email`       | string  | Yes      | Team owner's email address                                                                                                                                                    |
| `features`    | list    | Yes      | List of feature areas the owner is responsible for                                                                                                                            |
| `manager`     | boolean | No       | If `true`, this owner is the fallback for OOO assignments (default: `false`)                                                                                                  |
| `status`      | string  | No       | If `"Out of Office"`, owner is excluded from assignments (default: available)                                                                                                 |
| `github_user` | string  | No       | GitHub username for code contribution mapping (default: `null`)                                                                                                               |
| `github_repo` | list    | No       | List of GitHub repositories in `org/repo` format this owner is responsible for. Normalized to lowercase on load. Invalid formats are filtered with a warning. (default: `[]`) |

## Data Models

### TeamOwnerDTO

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
    github_repos: List[str] = field(default_factory=list)  # NEW in v1.2

    # Methods
    def from_yaml_dict(cls, data: dict) -> 'TeamOwnerDTO'
    def to_dict(self) -> dict
    def is_available(self) -> bool
```

### OwnerStatus Enum

```python
class OwnerStatus(Enum):
    ACTIVE = "active"
    OUT_OF_OFFICE = "out_of_office"
```

## API Endpoints

### List Team Owners

```
GET /api/jira/customer-defects/owners
```

Query Parameters:

- `active_only`: Filter available owners only (default: true)
- `search`: Search by name or email (optional)

### Get Owner by Name

```
GET /api/jira/customer-defects/owners/name/{owner_name}
```

### Get Team Manager

```
GET /api/jira/customer-defects/owners/manager
```

### Get Owner by GitHub User

```
GET /api/jira/customer-defects/owners/github/{github_user}
```

Returns owner details if found, or 404 if not found.

### Get All Repositories (NEW in v1.2)

```
GET /api/jira/customer-defects/owners/repos
```

Query Parameters:

- `deduplicate`: If true (default), return unique repositories. If false, include duplicates.

Returns all GitHub repositories assigned to team owners.

### Get Owners by Repository (NEW in v1.2)

```
GET /api/jira/customer-defects/owners/repo/{repo_name}
```

Path Parameter:

- `repo_name`: Repository in `org/repo` format (URL-encoded, e.g., `mstr-kiai%2Fweb-dossier`)

Returns **all** team owners responsible for the given repository. When a repository is shared between multiple owners, all matching owners are returned.

### Reload Configuration

```
POST /api/jira/customer-defects/owners/reload
```

## Cache Management

The service implements two-level caching:

1. **Internal Cache**: `_owners_cache` in TeamOwnerService
2. **ConfigurationService Cache**: in-memory YAML data cache

### Invalidating Caches

```python
# Reload configuration and invalidate all caches
service.reload_config()

# Just invalidate internal cache
service.invalidate_cache()
```

## Testing

Run unit tests:

```bash
source ./venv/bin/activate
pytest qm_app/services/team_owner/tests/test_team_owner_service.py -v
```

## Integration Points

- **ConfigurationService**: YAML loading with caching
- **DefectOwnerAssignmentService**: Uses TeamOwnerService for prompt context
- **Jinja2PromptTemplateService**: Renders templates with team owner data
- **team_owner_views.py**: API endpoints for team owner management

## Changelog

| Version | Date       | Changes                                                                                                                                                                                                                                                                                                                                              |
| ------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.2     | 2026-01-11 | Added `github_repos` field to TeamOwnerDTO for repository assignment. New service methods: `get_owners_by_repo()` (returns ALL owners for shared repos), `get_repos_for_owner()`, `get_all_repos()`. New API endpoints: `/owners/repos`, `/owners/repo/{repo_name}`. Repository names are normalized to lowercase with `org/repo` format validation. |
| 1.1     | 2026-01-11 | Added `github_user` field to TeamOwnerDTO, new `get_owner_by_github_user()` method, new API endpoint `/owners/github/{github_user}`, and updated prompt formatting to include GitHub user info                                                                                                                                                       |
| 1.0     | 2026-01-07 | Initial implementation with YAML-based team owner loading, OOO handling, and Jinja2 integration                                                                                                                                                                                                                                                      |
