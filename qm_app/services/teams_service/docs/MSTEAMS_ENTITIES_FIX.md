# Fix: msteams Entities for @Mentions in Adaptive Cards

**Date**: 2026-01-09  
**Status**: Fixed (v5)  
**Affected Files**: 
- `qm_app/services/teams_service/teams_base_service.py`
- `qm_app/services/teams_service/customer_defect_notification_service.py`
- `qm_app/services/teams_service/models/adaptive_card_elements.py` (new file for MentionEntity)

---

## Summary

This document covers fixes for @mentions in Microsoft Teams Adaptive Cards and provides **best practices for using existing dataclasses** from `adaptive_card_elements.py` instead of raw dictionaries.

---

## Best Practice: Use Existing Dataclasses

When building Adaptive Card elements, **always use existing dataclasses** from `adaptive_card_elements.py` instead of raw dictionaries. This provides:

1. **Type safety** - IDE autocomplete and error detection
2. **Fluent API** - Readable, chainable method calls
3. **Consistency** - Matches patterns in `TEAMS_SERVICE_BASE.md`
4. **Maintainability** - Single source of truth for element structure

### Available Dataclasses

| Dataclass | Purpose |
|-----------|---------|
| `TextBlock` | Text with styling (bold, size, color, wrap) |
| `Column` | Column container with width and items |
| `ColumnSet` | Multi-column horizontal layout |
| `FactSet` | Key-value pair display |
| `Image` | Image element with size and alignment |
| `ActionOpenUrl` | Clickable URL button |
| `Container` | Grouping container with style |

### Import Statement

```python
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock, Column, ColumnSet, FactSet, Image, ActionOpenUrl, Container
)
```

---

## v5 Enhancement: Add MentionEntity Dataclass

**Status**: Recommended  
**Reason**: Currently, `msteams_entities` are built as raw dictionaries. Adding a `MentionEntity` dataclass would provide consistency with the fluent API pattern.

### Proposed MentionEntity Dataclass

Add to `qm_app/services/teams_service/models/adaptive_card_elements.py` (new file):

```python
@dataclass
class MentionEntity:
    """
    Microsoft Teams mention entity for @mentions in Adaptive Cards.

    The mention entity maps the <at>display_name</at> text in the card body
    to a user's email/ID for Teams to resolve the @mention.

    Rules:
        - The `text` field MUST use display name, not email
        - The `text` in entity MUST exactly match <at>...</at> text in card body
        - The `id` in `mentioned` uses email (UPN) or Teams user ID

    Usage:
        entity = MentionEntity(
            display_name="John Doe",
            user_id="john.doe@example.com"
        ).build()

    Result:
        {
            "type": "mention",
            "text": "<at>John Doe</at>",
            "mentioned": {
                "id": "john.doe@example.com",
                "name": "John Doe"
            }
        }
    """
    display_name: str
    user_id: str  # Email (UPN), Entra Object ID, or Teams User ID

    def get_at_text(self) -> str:
        """Get the <at>display_name</at> text for use in card body."""
        return f"<at>{self.display_name}</at>"

    def build(self) -> Dict[str, Any]:
        """Build the mention entity dict for msteams.entities array."""
        return {
            "type": "mention",
            "text": self.get_at_text(),
            "mentioned": {
                "id": self.user_id,
                "name": self.display_name
            }
        }

    @classmethod
    def from_owner(cls, owner_name: str, email: str) -> "MentionEntity":
        """Create from owner name and email."""
        return cls(display_name=owner_name, user_id=email)
```

### File Structure

**File**: `qm_app/services/teams_service/models/adaptive_card_elements.py`

```python
# File: qm_app/services/teams_service/models/adaptive_card_elements.py
"""
Adaptive Card Entity Models for Microsoft Teams.

This module provides dataclasses for building msteams entities
(e.g., @mentions) in Adaptive Cards.
"""

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class MentionEntity:
    # ... (implementation as shown above)
    pass


__all__ = ["MentionEntity"]
```

### Update `models/__init__.py`

```python
# File: qm_app/services/teams_service/models/__init__.py
from .teams_defect_model import TeamsDefectItem, TeamsDefectNotification, NotificationPriority
from .adaptive_card_elements import MentionEntity

__all__ = [
    "TeamsDefectItem",
    "TeamsDefectNotification", 
    "NotificationPriority",
    "MentionEntity",  # NEW
]
```

### Import Statement for MentionEntity

```python
# Import MentionEntity from models
from qm_app.services.teams_service.models import MentionEntity

# Or import with other models
from qm_app.services.teams_service.models import (
    TeamsDefectItem,
    TeamsDefectNotification,
    MentionEntity,
)
```

---

## Changelog

### v5 (2026-01-09) - Refactor: Use Dataclasses Instead of Raw Dictionaries

**Change**: Refactored `_build_defect_table()` to use existing dataclasses (`TextBlock`, `Column`, `ColumnSet`) from `adaptive_card_elements.py`.

**Why**:
- Matches the fluent API patterns documented in `TEAMS_SERVICE_BASE.md`
- Provides type safety and IDE support
- Reduces errors from manual dictionary construction
- Improves code readability

**Before (Raw Dictionaries) ❌**:
```python
def _build_defect_table(self, defects, jira_base_url, include_owner_mention) -> List[Dict[str, Any]]:
    rows = []
    # Header row - manual dictionary construction
    header_row = {
        "type": "ColumnSet",
        "columns": [
            {
                "type": "Column",
                "width": 1,
                "items": [
                    {"type": "TextBlock", "text": "Issue", "weight": "Bolder"}
                ]
            },
            # ... more manual dictionaries
        ]
    }
    rows.append(header_row)
    # ...
    return rows
```

**After (Using Dataclasses) ✅**:
```python
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock, Column, ColumnSet
)

def _build_defect_table(self, defects, jira_base_url, include_owner_mention) -> List[Dict[str, Any]]:
    rows = []
    
    # Header row - using fluent API
    header_row = (
        ColumnSet()
        .add_column(
            Column()
            .width("1")
            .add_item(TextBlock("Issue").bold().build())
        )
        .add_column(
            Column()
            .width("3")
            .add_item(TextBlock("Summary").bold().build())
        )
        .add_column(
            Column()
            .width("1")
            .add_item(TextBlock("Priority").bold().build())
        )
        .add_column(
            Column()
            .width("2")
            .add_item(TextBlock("Owner").bold().build())
        )
        .build()
    )
    rows.append(header_row)
    
    # Data rows
    for defect in defects:
        issue_link = defect.get_key_as_link(jira_base_url)
        summary = self._truncate_summary(defect.summary)
        priority_text = defect.get_formatted_priority()
        owner = defect.get_effective_owner() or "Unassigned"
        owner_text = self._format_owner_mention(owner) if include_owner_mention else owner
        
        data_row = (
            ColumnSet()
            .add_column(
                Column()
                .width("1")
                .add_item(TextBlock(issue_link).build())
            )
            .add_column(
                Column()
                .width("3")
                .add_item(TextBlock(summary).build())  # TextBlock wraps by default
            )
            .add_column(
                Column()
                .width("1")
                .add_item(TextBlock(priority_text).build())
            )
            .add_column(
                Column()
                .width("2")
                .add_item(TextBlock(owner_text).build())  # @mention text here
            )
            .build()
        )
        rows.append(data_row)
    
    return rows
```

**After (Using Dataclasses + MentionEntity) ✅✅**:
```python
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock, Column, ColumnSet
)
from qm_app.services.teams_service.models import MentionEntity

def _build_msteams_entities(self, notification: TeamsDefectNotification) -> List[Dict[str, Any]]:
    """Build msteams.entities array for @mentions using MentionEntity dataclass."""
    if not self._should_notify_owner():
        return []

    entities = []
    seen_emails = set()

    for defect in notification.defects:
        owner_name = defect.get_effective_owner()
        if not owner_name:
            continue

        email = self._lookup_owner_email(owner_name)
        if not email or email in seen_emails:
            continue

        seen_emails.add(email)
        # Using MentionEntity dataclass instead of raw dict
        entities.append(
            MentionEntity.from_owner(owner_name, email).build()
        )

    return entities
```

---

### v4 (2026-01-09) - Fix: Table Element Does NOT Support @Mentions

**Error**: `"One or more mention entity could not be found in card text"`

**Root Cause**: The **Table** element (introduced in Adaptive Card v1.5) does **NOT** support @mentions in Microsoft Teams. Even with the correct version 1.5, Teams cannot resolve `<at>` tags inside `TableCell > TextBlock` elements.

**Why This Happens**:
- The Table element is a newer component not fully integrated with Teams' mention resolution
- Teams' mention text search does not traverse into Table > TableRow > TableCell > TextBlock
- The `<at>` tags inside Table cells are never found, causing the entity mismatch error

**Solution**: Use **ColumnSet/Column** elements instead of Table to create a table-like layout. ColumnSet is a standard Adaptive Card component that properly supports mentions.

**Key Takeaway**: For table-like layouts that need @mentions, always use **ColumnSet/Column** instead of **Table**.

**Complete Working Example (Using Dataclasses)**:

```python
from qm_app.services.teams_service import TeamsBaseService
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock, Column, ColumnSet
)

service = TeamsBaseService()

# Build table-like layout using ColumnSet with fluent API
card_body = [
    # Header row
    (
        ColumnSet()
        .add_column(
            Column()
            .stretch_width()
            .add_item(TextBlock("Task").bold().build())
        )
        .add_column(
            Column()
            .stretch_width()
            .add_item(TextBlock("Assignee").bold().build())
        )
        .build()
    ),
    # Data row with mention
    (
        ColumnSet()
        .add_column(
            Column()
            .stretch_width()
            .add_item(TextBlock("Review documentation").build())
        )
        .add_column(
            Column()
            .stretch_width()
            .add_item(TextBlock("<at>John Doe</at>").build())
        )
        .build()
    ),
]

# Mention entities (using proposed MentionEntity dataclass)
# After MentionEntity is added:
# msteams_entities = [MentionEntity("John Doe", "john.doe@example.com").build()]

# Current implementation (raw dict):
msteams_entities = [
    {
        "type": "mention",
        "text": "<at>John Doe</at>",
        "mentioned": {
            "id": "john.doe@example.com",
            "name": "John Doe"
        }
    }
]

await service.post_adaptive_card(
    webhook_url="https://...",
    card_body=card_body,
    msteams_entities=msteams_entities
)
```

**Complete JSON Output**:
```json
{
  "type": "AdaptiveCard",
  "body": [
    {
      "type": "ColumnSet",
      "columns": [
        {
          "type": "Column",
          "width": "stretch",
          "items": [{"type": "TextBlock", "weight": "Bolder", "text": "Task"}]
        },
        {
          "type": "Column",
          "width": "stretch",
          "items": [{"type": "TextBlock", "weight": "Bolder", "text": "Assignee"}]
        }
      ]
    },
    {
      "type": "ColumnSet",
      "columns": [
        {
          "type": "Column",
          "width": "stretch",
          "items": [{"type": "TextBlock", "text": "Review documentation"}]
        },
        {
          "type": "Column",
          "width": "stretch",
          "items": [{"type": "TextBlock", "text": "<at>John Doe</at>"}]
        }
      ]
    }
  ],
  "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
  "version": "1.4",
  "msteams": {
    "entities": [
      {
        "type": "mention",
        "text": "<at>John Doe</at>",
        "mentioned": {
          "id": "john.doe@example.com",
          "name": "John Doe"
        }
      }
    ]
  }
}
```

---

### v3 (2026-01-09) - Fix: Adaptive Card Version Mismatch with Table Element

**Error**: `"One or more mention entity could not be found in card text"`

**Root Cause**: The Adaptive Card was using `"version": "1.2"` but included a **Table** element which was introduced in version **1.5**.

**Fix Applied**: Changed `build_adaptive_card_payload()` to use version 1.5.

**Note**: This fix was superseded by v4, which replaces Table with ColumnSet entirely due to Table not supporting mentions.

---

### v2 (2026-01-09) - Fix: Mention Entity Text Mismatch

**Error**: `"One or more mention entity could not be found in card text"`

**Root Cause**: The `<at>` tag text was using **email** instead of **display name**.

**Fix Applied**:
1. Changed `_format_owner_mention()` to use `<at>{owner_name}</at>` instead of `<at>{email}</at>`
2. Changed `_build_msteams_entities()` to set `text: <at>{owner_name}</at>` instead of `text: <at>{email}</at>`

**Correct Format**:
```json
// In card body:
"text": "<at>Shuai, Xiong</at>"

// In msteams.entities:
{
    "type": "mention",
    "text": "<at>Shuai, Xiong</at>",  // ✅ Display name
    "mentioned": {
        "id": "sxiong@strategy.com",  // Email goes here only
        "name": "Shuai, Xiong"
    }
}
```

**Reference**: [Microsoft Docs - Mention support in Adaptive Cards](https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format#mention-support-in-adaptive-cards)

---

### v1 (2026-01-09) - Fix: msteams Property Placement

**Issue**: The `msteams` property was placed at the **message root level** instead of **inside the Adaptive Card content**.

**Fix Applied**: Moved `msteams` property inside `card_content`:

```python
# AFTER (correct):
card_content: Dict[str, Any] = {
    "$schema": "...",
    "type": "AdaptiveCard",
    "version": "1.4",
    "body": body,
}
if msteams_entities:
    card_content["msteams"] = {"entities": msteams_entities}  # ✅ Inside content
```

---

## Summary: @Mention Implementation Checklist

| # | Requirement | Correct Approach |
|---|-------------|------------------|
| 1 | Use ColumnSet for tables | ✅ `ColumnSet().add_column(Column()...)` |
| 2 | TextBlock for mentions | ✅ `TextBlock("<at>Name</at>").build()` |
| 3 | Entity text uses display name | ✅ `"text": "<at>John Doe</at>"` |
| 4 | Entity id uses email | ✅ `"id": "john.doe@example.com"` |
| 5 | msteams inside card content | ✅ `card_content["msteams"] = {...}` |
| 6 | Adaptive Card version 1.4+ | ✅ `"version": "1.4"` |

---

## References

- [Microsoft: Mention support in Adaptive Cards](https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format#mention-support-in-adaptive-cards)
- [Microsoft: Format cards in Teams](https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format)
- [Adaptive Cards Schema Explorer](https://adaptivecards.io/explorer/)
- [TEAMS_SERVICE_BASE.md](./TEAMS_SERVICE_BASE.md) - Service usage guide

---

## Notes on User ID Formats

The `id` field in `mentioned` can use different formats:

| Format | Example |
|--------|---------|
| Email (UPN) | `user@domain.com` |
| Microsoft Entra Object ID | `87d349ed-44d7-43e1-9a83-5f2406dee5bd` |
| Teams User ID | `29:123124124124` |

For Incoming Webhooks and Power Automate, **email (UPN)** format is recommended.
