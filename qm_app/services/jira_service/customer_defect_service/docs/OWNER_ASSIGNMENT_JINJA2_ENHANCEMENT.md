# Owner Assignment Prompt Template Jinja2 Enhancement

## Overview

This document outlines the enhancement plan for refactoring the owner assignment prompt template to use Jinja2 templating with dynamic team owner loading from `config/team_owner.yaml`. The key enhancement includes automatically excluding team owners who are "Out of Office" from assignment consideration.

## Goals

1. **Jinja2 Template Migration**: Convert the existing YAML-based prompt template to use Jinja2 templating syntax
2. **Dynamic Team Owner Loading**: Read team owner data from `config/team_owner.yaml` using the existing `ConfigurationService`
3. **Out of Office Handling**: Explicitly exclude team owners with `status: "Out of Office"` from defect assignment
4. **Centralized Team Owner Service**: Create a dedicated `TeamOwnerService` in `qm_app/services/team_owner/` for YAML-based team owner operations
5. **API Refactoring**: Refactor `team_owner_views.py` to use the new `TeamOwnerService`
6. **Dead Code Removal**: Remove deprecated database-based team owner code after migration

## Current State

### Current Prompt Template Location
- `qm_app/services/prompt_templates/prompt_template_files/customer_defect_assignment.yaml`

### Current Team Owner Configuration
- `config/team_owner.yaml`
- Contains team owner list with name, email, features, optional status field, and optional manager flag

### Current Owner Context Building
- `DefectOwnerAssignmentService._build_owner_context()` builds context from database `TeamOwner` model
- No filtering for out-of-office status
- No fallback to manager for OOO owners

### Current API Structure
- `qm_app/views/jira_views/team_owner_views.py` directly accesses `TeamOwner` model
- Contains duplicated serialization logic
- No separation between business logic and API layer

## Proposed Changes

---

## Phase 1: Team Owner Service (New Module)

### 1.1 Create Team Owner Service Module Structure

```
qm_app/services/team_owner/
├── __init__.py
├── team_owner_service.py       # Core business logic (YAML-based only)
├── models.py                   # Data models/dataclasses
├── docs/
│   └── README.md
└── tests/
    └── test_team_owner_service.py
```

### 1.2 Team Owner Data Models

```python
# File: qm_app/services/team_owner/models.py

from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum

class OwnerStatus(Enum):
    """Team owner availability status."""
    ACTIVE = "active"
    OUT_OF_OFFICE = "out_of_office"

@dataclass
class TeamOwnerDTO:
    """Data Transfer Object for team owner information."""
    name: str
    email: str
    features: List[str] = field(default_factory=list)
    team_po: Optional[str] = None
    status: OwnerStatus = OwnerStatus.ACTIVE
    is_manager: bool = False  # True if this owner is the fallback manager
    
    @classmethod
    def from_yaml_dict(cls, data: dict) -> 'TeamOwnerDTO':
        """Create TeamOwnerDTO from YAML dictionary."""
        pass
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        pass
    
    def is_available(self) -> bool:
        """Check if owner is available for assignment."""
        pass
```

### 1.3 Team Owner Service Implementation

```python
# File: qm_app/services/team_owner/team_owner_service.py

from typing import List, Optional, Dict, Any
from qm_app.services.configuration_service import ConfigurationService
from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

class TeamOwnerService:
    """
    Centralized service for team owner operations.
    
    Data source: YAML configuration (config/team_owner.yaml)
    Uses ConfigurationService for loading and caching.
    """
    
    def __init__(self):
        """Initialize with ConfigurationService."""
        pass
    
    # =========================================================================
    # YAML-based Operations
    # =========================================================================
    
    def get_all_owners(self) -> List[TeamOwnerDTO]:
        """
        Load all team owners from config/team_owner.yaml.
        Uses ConfigurationService for YAML loading with caching.
        """
        pass
    
    def get_available_owners(self) -> List[TeamOwnerDTO]:
        """
        Get team owners excluding those with 'Out of Office' status.
        """
        pass
    
    def get_out_of_office_owners(self) -> List[TeamOwnerDTO]:
        """
        Get team owners who are currently out of office.
        """
        pass
    
    def get_owner_by_name(self, name: str) -> Optional[TeamOwnerDTO]:
        """Get a specific team owner by name."""
        pass
    
    def get_owner_by_email(self, email: str) -> Optional[TeamOwnerDTO]:
        """Get a specific team owner by email."""
        pass
    
    def get_manager(self) -> Optional[TeamOwnerDTO]:
        """
        Get the team manager (owner with manager: true).
        Used as fallback when primary owner is Out of Office.
        
        Returns:
            TeamOwnerDTO with is_manager=True, or None if not found
        """
        pass
    
    def format_owners_for_prompt(
        self,
        include_ooo_section: bool = True
    ) -> str:
        """
        Format team owners for prompt template injection.
        
        Args:
            include_ooo_section: Whether to include OOO owners section
            
        Returns:
            Formatted string for prompt template
        """
        pass
    
    def search_owners(self, query: str) -> List[TeamOwnerDTO]:
        """
        Search team owners by name or email.
        
        Args:
            query: Search string to match against name or email
            
        Returns:
            List of matching TeamOwnerDTO objects
        """
        pass
    
    # =========================================================================
    # Cache Management
    # =========================================================================
    
    def reload_config(self) -> None:
        """Reload team_owner.yaml configuration."""
        pass
    
    def invalidate_cache(self) -> None:
        """Invalidate all owner-related caches."""
        pass
```

### 1.4 Service Initialization

```python
# File: qm_app/services/team_owner/__init__.py

from qm_app.services.team_owner.team_owner_service import TeamOwnerService
from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

__all__ = ['TeamOwnerService', 'TeamOwnerDTO', 'OwnerStatus']
```

---

## Phase 2: Jinja2 Prompt Template

### 2.1 Create Jinja2 Template File

```jinja2
{# File: qm_app/services/prompt_templates/prompt_template_files/customer_defect_assignment.j2 #}

{# Template content will be defined during implementation #}
```

### 2.2 Template Variables

| Variable | Type | Description |
|----------|------|-------------|
| `team_owners` | List[TeamOwnerDTO] | Available team owners (excludes OOO) |
| `ooo_owners` | List[TeamOwnerDTO] | Team owners currently out of office |
| `manager` | TeamOwnerDTO | Team manager (fallback for OOO assignments) |
| `defect_context` | str | Defect information (key, summary, description, etc.) |
| `qa_name_from_label` | str | Extracted QA name from labels (if any) |

### 2.3 Key Template Logic

```jinja2
{# Example template structure - details to be filled during implementation #}

=== AVAILABLE TEAM OWNERS (ACTIVE) ===
{% for owner in team_owners %}
- {{ owner.name }} ({{ owner.email }}): Features: {{ owner.features | join(", ") }}{% if owner.is_manager %} [MANAGER]{% endif %}
{% endfor %}

{% if manager %}
=== TEAM MANAGER (FALLBACK FOR OOO) ===
- {{ manager.name }} ({{ manager.email }}): This is the designated manager for fallback assignments
{% endif %}

{% if ooo_owners %}
=== OUT OF OFFICE OWNERS (DO NOT ASSIGN) ===
{% for owner in ooo_owners %}
- {{ owner.name }} - Status: Out of Office (DO NOT ASSIGN TO THIS OWNER)
{% endfor %}

IMPORTANT: Do NOT assign defects to any team owner listed in the "OUT OF OFFICE" section above.
If the best-matching owner is Out of Office, assign to the MANAGER instead.
{% endif %}
```

### 2.4 Out of Office Assignment Rules

The prompt template must explicitly instruct the LLM:

```text
CRITICAL ASSIGNMENT RULES:
1. NEVER assign defects to team owners listed in the "OUT OF OFFICE" section
2. If the best-matching owner is Out of Office, assign to the MANAGER (marked with [MANAGER] or listed in "TEAM MANAGER" section)
3. Include a note in the reason field if the primary match was skipped due to OOO status
4. The manager is the designated fallback for all OOO situations

Example when primary owner is Out of Office:
{
  "owner_name": "Lingping, Zhu",
  "confidence": 0.80,
  "reason": "Primary match 'Shuang, Wang' is Out of Office. Assigned to manager 'Lingping, Zhu' as fallback."
}
```

---

## Phase 3: Service Layer Updates

### 3.1 Update DefectOwnerAssignmentService

```python
# File: qm_app/services/jira_service/customer_defect_service/defect_owner_assignment_service.py

from qm_app.services.team_owner import TeamOwnerService

class DefectOwnerAssignmentService:
    
    def __init__(self, config=None):
        """Initialize with TeamOwnerService."""
        pass
    
    def _build_owner_context_jinja2(self) -> str:
        """
        Build owner context using TeamOwnerService and Jinja2 template.
        Delegates to TeamOwnerService.format_owners_for_prompt().
        """
        pass
    
    def _render_prompt_with_jinja2(
        self,
        defect_context: str,
        qa_name_from_label: Optional[str] = None
    ) -> str:
        """Render the complete prompt using Jinja2 template."""
        pass
```

### 3.2 Update Prompt Template Service

```python
# File: qm_app/services/prompt_templates/prompt_template_service.py

from jinja2 import Environment, FileSystemLoader, Template

class PromptTemplateService:
    
    def __init__(self):
        """Initialize Jinja2 environment."""
        pass
    
    def load_jinja2_template(self, template_file: str) -> Template:
        """Load Jinja2 template from file."""
        pass
    
    def render_jinja2_template(
        self,
        template_file: str,
        context: Dict[str, Any]
    ) -> str:
        """Render Jinja2 template with context."""
        pass
```

---

## Phase 4: API Layer Refactoring

### 4.1 Refactored team_owner_views.py

The current `team_owner_views.py` directly accesses the `TeamOwner` database model. This should be refactored to use the new `TeamOwnerService` which reads from YAML.

#### Current State Issues:
- Direct database access in view functions
- Duplicated serialization logic
- No separation of concerns
- Hardcoded error handling

#### Proposed Changes:

```python
# File: qm_app/views/jira_views/team_owner_views.py

from qm_app.services.team_owner import TeamOwnerService

# Initialize service
team_owner_service = TeamOwnerService()


@api_view(['GET'])
@permission_classes([AllowAny])
def list_team_owners(request):
    """
    List all team owners from YAML configuration.
    
    Query Parameters:
    - active_only: Filter available owners only (default: true)
    - search: Search by name or email (optional)
    
    Refactored to use TeamOwnerService.get_all_owners() or 
    TeamOwnerService.get_available_owners()
    """
    pass


@api_view(['GET'])
@permission_classes([AllowAny])
def get_team_owner(request, owner_name):
    """
    Get a specific team owner by name.
    
    Refactored to use TeamOwnerService.get_owner_by_name()
    """
    pass


@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def reload_team_owners(request):
    """
    Reload team owners from YAML configuration.
    
    Refactored to use TeamOwnerService.reload_config()
    """
    pass


@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def batch_reassign_owners(request):
    """
    Batch reassign owners for multiple defects.
    
    Refactored to use TeamOwnerService for owner lookup
    and DefectOwnerAssignmentService for assignment.
    """
    pass
```

### 4.2 API Endpoint Mapping (After Refactoring)

| Endpoint | Current Implementation | New Implementation |
|----------|----------------------|-------------------|
| `GET /api/jira/customer-defects/owners` | Direct DB query | `team_owner_service.get_all_owners()` |
| `GET /api/jira/customer-defects/owners?active_only=true` | Direct DB query | `team_owner_service.get_available_owners()` |
| `GET /api/jira/customer-defects/owners?search=<query>` | Direct DB query | `team_owner_service.search_owners()` |
| `GET /api/jira/customer-defects/owners/{name}` | Direct DB query | `team_owner_service.get_owner_by_name()` |
| `POST /api/jira/customer-defects/owners/reload` | N/A | `team_owner_service.reload_config()` |
| `POST /api/jira/customer-defects/defects/batch-reassign` | Mock implementation | Use `TeamOwnerService` + `DefectOwnerAssignmentService` |

### 4.3 Removed Endpoints (Database CRUD Operations)

The following endpoints will be removed as team owners are now managed via YAML:

| Removed Endpoint | Reason |
|-----------------|--------|
| `POST /api/jira/customer-defects/owners` (Create) | Team owners managed via YAML file |
| `PUT /api/jira/customer-defects/owners/{id}` (Update) | Team owners managed via YAML file |
| `DELETE /api/jira/customer-defects/owners/{id}` (Delete) | Team owners managed via YAML file |

### 4.4 Cache Invalidation

When YAML configuration is reloaded:

```python
def reload_config(self) -> None:
    """Reload team_owner.yaml and invalidate caches."""
    # Reload via ConfigurationService
    self.config_service.reload_config('team_owner')
    
    # Invalidate owner-related caches
    self.invalidate_cache()
    
    # Also invalidate DefectOwnerAssignmentService cache
    from qm_app.services.jira_service.customer_defect_service.defect_owner_assignment_service import DefectOwnerAssignmentService
    assignment_service = DefectOwnerAssignmentService()
    assignment_service.invalidate_owner_context_cache()
```

---

## Phase 5: Testing

### 5.1 Team Owner Service Unit Tests

```python
# File: qm_app/services/team_owner/tests/test_team_owner_service.py

class TestTeamOwnerService:
    
    def test_get_all_owners(self):
        """Test loading all team owners from YAML."""
        pass
    
    def test_get_available_owners_excludes_ooo(self):
        """Test that OOO owners are excluded from available list."""
        pass
    
    def test_get_out_of_office_owners(self):
        """Test retrieving only OOO owners."""
        pass
    
    def test_get_owner_by_name(self):
        """Test retrieving owner by name."""
        pass
    
    def test_get_owner_by_email(self):
        """Test retrieving owner by email."""
        pass
    
    def test_search_owners(self):
        """Test searching owners by name or email."""
        pass
    
    def test_format_owners_for_prompt(self):
        """Test formatting team owners for prompt injection."""
        pass
    
    def test_configuration_service_integration(self):
        """Test integration with ConfigurationService."""
        pass
    
    def test_reload_config(self):
        """Test reloading configuration."""
        pass
    
    def test_cache_invalidation(self):
        """Test cache invalidation."""
        pass
```

### 5.2 Jinja2 Prompt Rendering Tests

```python
# File: qm_app/services/jira_service/customer_defect_service/tests/test_jinja2_prompt_rendering.py

class TestJinja2PromptRendering:
    
    def test_render_with_ooo_owners(self):
        """Test that OOO owners are properly marked in rendered prompt."""
        pass
    
    def test_render_with_all_available_owners(self):
        """Test prompt rendering with all owners available."""
        pass
    
    def test_render_without_ooo_section(self):
        """Test rendering when no owners are OOO."""
        pass
    
    def test_render_with_manager_section(self):
        """Test that manager is properly marked in rendered prompt."""
        pass
    
    def test_ooo_fallback_to_manager(self):
        """Test that OOO fallback correctly references manager."""
        pass
```

### 5.3 API Refactoring Tests

```python
# File: qm_app/views/jira_views/tests/test_team_owner_views.py

class TestTeamOwnerViewsRefactored:
    
    def test_list_team_owners_uses_yaml_service(self):
        """Test that list endpoint uses TeamOwnerService with YAML."""
        pass
    
    def test_list_team_owners_with_active_only(self):
        """Test filtering active/available owners."""
        pass
    
    def test_search_team_owners(self):
        """Test searching owners."""
        pass
    
    def test_get_owner_by_name(self):
        """Test getting owner by name."""
        pass
    
    def test_reload_config_endpoint(self):
        """Test configuration reload endpoint."""
        pass
```

---

## Phase 6: Dead Code Removal

### 6.1 Files to Remove

After successful migration and verification, the following dead code should be removed:

| File/Code | Location | Reason for Removal |
|-----------|----------|-------------------|
| `TeamOwner` model | `qm_app/models/customer_defect_service_model.py` | No longer needed - using YAML |
| Database migration files | `qm_app/migrations/*team_owner*` | Database table no longer used |
| `from_db_model()` method | `TeamOwnerDTO` class (if added) | No database integration |
| Old serialization logic | `team_owner_views.py` | Replaced by TeamOwnerDTO.to_dict() |
| Direct DB queries | `team_owner_views.py` | Replaced by TeamOwnerService |
| `_build_owner_context()` | `defect_owner_assignment_service.py` | Replaced by `_build_owner_context_jinja2()` |

### 6.2 Code to Remove in team_owner_views.py

```python
# REMOVE: Direct database imports
from qm_app.models.customer_defect_service_model import TeamOwner  # REMOVE

# REMOVE: create_team_owner endpoint
@api_view(['POST'])
def create_team_owner(request):  # REMOVE ENTIRE FUNCTION
    ...

# REMOVE: manage_team_owner endpoint (PUT, DELETE operations)
@api_view(['GET', 'PUT', 'DELETE'])
def manage_team_owner(request, owner_id):  # REMOVE ENTIRE FUNCTION
    ...

# REMOVE: Direct database queries in remaining endpoints
queryset = TeamOwner.objects.all()  # REMOVE - use TeamOwnerService
owner = TeamOwner.objects.get(id=owner_id)  # REMOVE - use TeamOwnerService
```

### 6.3 Code to Remove in defect_owner_assignment_service.py

```python
# REMOVE: Database imports for TeamOwner
from qm_app.models import TeamOwner  # REMOVE

# REMOVE: Old owner context building
def _build_owner_context(self, owners) -> str:  # REMOVE - replaced by _build_owner_context_jinja2
    ...

# REMOVE: Direct database queries
owners = TeamOwner.objects.filter(is_active=True)  # REMOVE - use TeamOwnerService
```

### 6.4 Database Cleanup

```sql
-- Optional: Drop the TeamOwner table after migration
-- Only execute after confirming all functionality works with YAML

-- Backup first
CREATE TABLE team_owner_backup AS SELECT * FROM team_owner;

-- Drop table (after verification period)
DROP TABLE IF EXISTS team_owner;
```

### 6.5 Dead Code Removal Checklist

- [ ] Remove `TeamOwner` model from `customer_defect_service_model.py`
- [ ] Remove or archive database migrations for `TeamOwner`
- [ ] Remove `create_team_owner` endpoint from `team_owner_views.py`
- [ ] Remove `manage_team_owner` endpoint from `team_owner_views.py`
- [ ] Remove direct database imports from `team_owner_views.py`
- [ ] Remove `_build_owner_context()` from `defect_owner_assignment_service.py`
- [ ] Remove direct `TeamOwner` database queries from `defect_owner_assignment_service.py`
- [ ] Update URL routing to remove deleted endpoints
- [ ] Remove any orphaned test files for deleted code
- [ ] Update API documentation to reflect removed endpoints

---

## Phase 7: Migration & Rollback

### 7.1 Migration Strategy

1. Create new `TeamOwnerService` with all YAML-based methods
2. Create new Jinja2 template alongside existing YAML template
3. Add feature flag to switch between old and new implementations
4. Refactor `team_owner_views.py` to use new service
5. Update `DefectOwnerAssignmentService` to use new service
6. Test in staging environment
7. Gradual rollout with monitoring
8. Remove dead code after verification period (Phase 6)

### 7.2 Feature Flags

```python
# config/feature_flags.yaml
team_owner:
  use_jinja2_prompts: false  # Toggle Jinja2 vs YAML templates
  use_yaml_source: true       # Use YAML file (new) vs database (old)
```

### 7.3 Rollback Plan

1. Set feature flags to use old implementation
2. No code deployment required for quick rollback
3. Database remains available during transition period

---

## File Changes Summary

| File | Action | Description |
|------|--------|-------------|
| `qm_app/services/team_owner/__init__.py` | Create | Module initialization |
| `qm_app/services/team_owner/team_owner_service.py` | Create | Core service (YAML-based only) |
| `qm_app/services/team_owner/models.py` | Create | TeamOwnerDTO and OwnerStatus |
| `qm_app/services/team_owner/docs/README.md` | Create | Service documentation |
| `qm_app/services/team_owner/tests/test_team_owner_service.py` | Create | Unit tests |
| `prompt_template_files/customer_defect_assignment.j2` | Create | Jinja2 prompt template |
| `defect_owner_assignment_service.py` | Modify | Use TeamOwnerService, remove old DB code |
| `prompt_template_service.py` | Modify | Add Jinja2 template loading |
| `team_owner_views.py` | Modify | Refactor to YAML-based, remove CRUD endpoints |
| `customer_defect_service_model.py` | Modify | Remove TeamOwner model (Phase 6) |
| `test_jinja2_prompt_rendering.py` | Create | Jinja2 rendering tests |
| `test_team_owner_views.py` | Create | API refactoring tests |

---

## Dependencies

- `jinja2` (already available in Django projects)
- `ConfigurationService` (existing service for YAML loading)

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
  manager: true  # This owner is the designated manager/fallback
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
  status: "Out of Office"  # This owner is currently unavailable
```

### Field Definitions

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Team owner's display name |
| `email` | string | Yes | Team owner's email address |
| `features` | list | Yes | List of feature areas the owner is responsible for |
| `manager` | boolean | No | If `true`, this owner is the fallback for OOO assignments (default: `false`) |
| `status` | string | No | If `"Out of Office"`, owner is excluded from assignments (default: available) |

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              API Layer                                       │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                     team_owner_views.py                              │    │
│  │  - list_team_owners()      (GET - read from YAML)                   │    │
│  │  - get_team_owner()        (GET - read from YAML)                   │    │
│  │  - reload_team_owners()    (POST - reload YAML config)              │    │
│  │  - batch_reassign_owners() (POST - use services)                    │    │
│  └──────────────────────────────┬──────────────────────────────────────┘    │
└─────────────────────────────────┼───────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            Service Layer                                     │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                      TeamOwnerService                                 │   │
│  │  (qm_app/services/team_owner/team_owner_service.py)                  │   │
│  │                                                                       │   │
│  │  YAML Operations:                                                    │   │
│  │  - get_all_owners()                                                  │   │
│  │  - get_available_owners()                                            │   │
│  │  - get_out_of_office_owners()                                        │   │
│  │  - get_owner_by_name()                                               │   │
│  │  - get_owner_by_email()                                              │   │
│  │  - search_owners()                                                   │   │
│  │  - format_owners_for_prompt()                                        │   │
│  │  - reload_config()                                                   │   │
│  └──────────────────────────────┬───────────────────────────────────────┘   │
│                                 │                                            │
│                                 ▼                                            │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                    ConfigurationService                              │    │
│  │  (loads config/team_owner.yaml with caching)                        │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │              DefectOwnerAssignmentService                             │   │
│  │  - Uses TeamOwnerService.format_owners_for_prompt()                  │   │
│  │  - Renders Jinja2 prompt template                                    │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           Data Source                                        │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                    config/team_owner.yaml                            │    │
│  │  (Single source of truth for team owner configuration)              │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Timeline

| Phase | Estimated Duration |
|-------|-------------------|
| Phase 1: Team Owner Service | 1 day |
| Phase 2: Jinja2 Template | 1 day |
| Phase 3: Service Integration | 1 day |
| Phase 4: API Refactoring | 0.5 days |
| Phase 5: Testing | 1 day |
| Phase 6: Dead Code Removal | 0.5 days |
| Phase 7: Migration | 0.5 days |
| **Total** | **5.5 days** |

---

## Success Criteria

1. `TeamOwnerService` successfully loads from YAML via `ConfigurationService`
2. Prompt template renders correctly with team owners from YAML
3. Out of Office owners are explicitly excluded from assignment
4. LLM respects OOO constraint in assignment decisions
5. All API endpoints work with refactored YAML-based service
6. Cache invalidation works correctly on config reload
7. All dead code removed without breaking functionality
8. Unit tests pass with >80% coverage

---

## Changelog

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-01-07 | - | Initial enhancement plan |
| 1.1 | 2026-01-07 | - | Added TeamOwnerService, API refactoring, ConfigurationService integration |
| 1.2 | 2026-01-07 | - | Removed database operations, added Phase 6 for dead code removal |
