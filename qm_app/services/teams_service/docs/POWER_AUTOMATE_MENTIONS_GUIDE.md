str# Power Automate @Mention Configuration Guide

> **Configuring Power Automate webhooks to support @mentions in Microsoft Teams**

**Date**: 2026-01-09  
**Status**: Active  
**Related Documents**:
- [MSTEAMS_ENTITIES_FIX.md](./MSTEAMS_ENTITIES_FIX.md) - @Mention entity implementation details
- [TEAMS_WEBHOOK_POSTING.md](./TEAMS_WEBHOOK_POSTING.md) - Webhook posting basics
- [TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md](./TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md) - Service design

---

## Table of Contents

1. [Overview](#overview)
2. [Understanding @Mention Methods](#understanding-mention-methods)
3. [Method 1: Adaptive Card with msteams.entities (Recommended)](#method-1-adaptive-card-with-msteamsentities-recommended)
4. [Method 2: Power Automate Flow with Post Message Action](#method-2-power-automate-flow-with-post-message-action)
5. [Power Automate Flow Configuration](#power-automate-flow-configuration)
6. [Payload Format Reference](#payload-format-reference)
7. [Limitations and Considerations](#limitations-and-considerations)
8. [Troubleshooting](#troubleshooting)
9. [References](#references)

---

## Overview

Microsoft Teams @mentions allow you to notify specific users in a channel message. With Power Automate webhooks, you have two approaches to implement @mentions:

| Method | Complexity | @Mention Support | Control Level |
|--------|------------|------------------|---------------|
| Adaptive Card with `msteams.entities` | Low | ✅ Full | High (card design) |
| Power Automate "Post message" action | Medium | ✅ Full | Medium (flow logic) |
| Bot Framework API | High | ✅ Full | Complete |

**This guide focuses on the simpler Power Automate approaches.**

---

## Understanding @Mention Methods

### How @Mentions Work in Teams

For @mentions to work, Microsoft Teams needs:

1. **`<at>` tag in message text**: The display text uses `<at>Display Name</at>` format
2. **Entity mapping**: A mapping from the display name to the user's identity (email/ID)
3. **User identity resolution**: Teams resolves the email/ID to the actual user

```
┌─────────────────────────────────────────────────────────────────┐
│  Message Text: "Hey <at>John Doe</at>, please review this."    │
│                          │                                      │
│                          ▼                                      │
│  ┌─────────────────────────────────────────┐                   │
│  │ msteams.entities: [{                    │                   │
│  │   "type": "mention",                    │                   │
│  │   "text": "<at>John Doe</at>", ◄────────┼── Must match!     │
│  │   "mentioned": {                        │                   │
│  │     "id": "john.doe@example.com",       │                   │
│  │     "name": "John Doe"                  │                   │
│  │   }                                     │                   │
│  │ }]                                      │                   │
│  └─────────────────────────────────────────┘                   │
└─────────────────────────────────────────────────────────────────┘
```

### User ID Formats Supported

| Format | Example | Recommended For |
|--------|---------|-----------------|
| Email (UPN) | `john.doe@example.com` | ✅ Power Automate webhooks |
| Microsoft Entra Object ID | `87d349ed-44d7-43e1-9a83-5f2406dee5bd` | Azure AD integrations |
| Teams User ID | `29:123124124124` | Bot Framework |

**Recommendation**: Use **email (UPN)** format for Power Automate integrations.

---

## Method 1: Adaptive Card with msteams.entities (Recommended)

This is the simplest approach. You send an Adaptive Card JSON payload with the `msteams.entities` array directly to the Power Automate webhook.

### Prerequisites

1. A Power Automate flow with "When an HTTP request is received" trigger
2. The flow should forward the incoming JSON to Teams

### JSON Payload Structure

```json
{
  "type": "message",
  "attachments": [
    {
      "contentType": "application/vnd.microsoft.card.adaptive",
      "contentUrl": null,
      "content": {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
          {
            "type": "TextBlock",
            "text": "Hello <at>John Doe</at>, please review this issue.",
            "wrap": true
          }
        ],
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
    }
  ]
}
```

### Key Requirements

| Requirement | Details |
|-------------|---------|
| Adaptive Card version | `1.4` or higher |
| `<at>` text must match | The text in `msteams.entities[].text` must exactly match the `<at>...</at>` in the card body |
| Use display name in `<at>` | Use `<at>John Doe</at>`, NOT `<at>john.doe@example.com</at>` |
| Email in `mentioned.id` | The email goes in the `id` field, not the `<at>` tag |

### Python Implementation (Using TeamsBaseService)

```python
from qm_app.services.teams_service import TeamsBaseService
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock, FactSet, MentionEntity  # MentionEntity if implemented
)

service = TeamsBaseService()

# Build the card body with mention
card_body = [
    TextBlock("Task Assignment Notification").bold().large().build(),
    TextBlock("Hello <at>John Doe</at>, you have been assigned to:").build(),
    FactSet.from_dict({
        "Task": "Review PR #1234",
        "Priority": "High",
        "Due Date": "2026-01-15"
    }).build(),
]

# Build mention entities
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

# Post to Teams
await service.post_adaptive_card(
    webhook_url="https://...powerplatform.com/.../invoke?...",
    card_body=card_body,
    msteams_entities=msteams_entities
)
```

### Multiple @Mentions

```python
# Card body with multiple mentions
card_body = [
    TextBlock("Team Update").bold().large().build(),
    TextBlock(
        "Hey <at>John Doe</at> and <at>Jane Smith</at>, "
        "the build is ready for testing."
    ).build(),
]

# All mention entities
msteams_entities = [
    {
        "type": "mention",
        "text": "<at>John Doe</at>",
        "mentioned": {"id": "john.doe@example.com", "name": "John Doe"}
    },
    {
        "type": "mention",
        "text": "<at>Jane Smith</at>",
        "mentioned": {"id": "jane.smith@example.com", "name": "Jane Smith"}
    }
]
```

---

## Method 2: Power Automate Flow with Post Message Action

In this approach, you create a more sophisticated Power Automate flow that receives data via webhook and uses the native "Post message in a chat or channel" action to send messages with mentions.

### When to Use This Method

- When you want Power Automate to handle the mention resolution
- When you need to use Teams' native mention picker
- When you have complex business logic in the flow

### Flow Architecture

```
┌──────────────────┐     ┌─────────────────────┐     ┌──────────────────┐
│  Your App        │     │  Power Automate     │     │  Teams Channel   │
│  (Python/API)    │────▶│  Flow               │────▶│                  │
│                  │     │                     │     │                  │
│  POST webhook    │     │  1. Receive JSON    │     │  Message with    │
│  with user data  │     │  2. Build message   │     │  @mention        │
└──────────────────┘     │  3. Post to Teams   │     └──────────────────┘
                         └─────────────────────┘
```

### Step-by-Step Flow Configuration

#### Step 1: Create Flow with HTTP Trigger

1. Go to [Power Automate](https://make.powerautomate.com)
2. Create new **Instant cloud flow**
3. Select trigger: **When an HTTP request is received**
4. Set "Who can trigger the flow" to **Anyone** (or configure OAuth)

#### Step 2: Define Request Body JSON Schema

Click "Use sample payload to generate schema" and paste:

```json
{
  "title": "Customer Defect Alert",
  "message": "New critical defects require attention",
  "mentions": [
    {
      "name": "John Doe",
      "email": "john.doe@example.com"
    }
  ],
  "defects": [
    {
      "key": "JIRA-123",
      "summary": "Application crash on login",
      "priority": "Critical"
    }
  ]
}
```

This generates the schema:

```json
{
  "type": "object",
  "properties": {
    "title": {"type": "string"},
    "message": {"type": "string"},
    "mentions": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "name": {"type": "string"},
          "email": {"type": "string"}
        }
      }
    },
    "defects": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "key": {"type": "string"},
          "summary": {"type": "string"},
          "priority": {"type": "string"}
        }
      }
    }
  }
}
```

#### Step 3: Add "Post message in a chat or channel" Action

1. Add action: **Microsoft Teams** → **Post message in a chat or channel**
2. Configure:
   - **Post as**: Flow bot
   - **Post in**: Channel
   - **Team**: Select your team
   - **Channel**: Select your channel
   - **Message**: Build dynamically (see below)

#### Step 4: Build Message with Mentions

In the Message field, use the `@mention` token:

**Option A: Simple mention with dynamic content**

```
Title: @{triggerBody()?['title']}

@{triggerBody()?['message']}

@{mentionToken(triggerBody()?['mentions'][0]?['email'])}

Defects:
@{body('Compose_Defect_List')}
```

**Option B: Using Compose action for complex messages**

1. Add **Compose** action before posting
2. Build the Adaptive Card JSON with mentions
3. Use the compose output in the Teams action

#### Step 5: Handle Multiple Mentions with Apply to Each

```
┌─────────────────────────────────────────────────┐
│  Apply to each (mentions array)                 │
│  ┌─────────────────────────────────────────┐   │
│  │  Append to array variable:               │   │
│  │  @{mentionToken(items('Apply_to_each')   │   │
│  │    ?['email'])}                          │   │
│  └─────────────────────────────────────────┘   │
└─────────────────────────────────────────────────┘
```

#### Step 6: Complete Flow Example

```
Trigger: When an HTTP request is received
    ↓
Initialize variable: mentionList (Array)
    ↓
Apply to each: triggerBody()?['mentions']
    ├─ Append to array: @{mentionToken(item()?['email'])}
    ↓
Compose: Build message text with mentions
    ↓
Post message in a chat or channel
    └─ Message: @{outputs('Compose')}
```

### Python Code to Call This Flow

```python
import httpx

async def send_notification_with_mentions(
    webhook_url: str,
    title: str,
    message: str,
    mentions: list[dict],
    defects: list[dict]
):
    """
    Send notification to Power Automate flow that handles mentions.
    
    Args:
        webhook_url: Power Automate HTTP trigger URL
        title: Notification title
        message: Main message text
        mentions: List of {"name": "...", "email": "..."} dicts
        defects: List of defect info dicts
    """
    payload = {
        "title": title,
        "message": message,
        "mentions": mentions,
        "defects": defects
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            webhook_url,
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()
        return response.status_code == 202

# Usage
await send_notification_with_mentions(
    webhook_url="https://...powerplatform.com/.../invoke?...",
    title="Critical Defects Alert",
    message="The following defects need immediate attention:",
    mentions=[
        {"name": "John Doe", "email": "john.doe@example.com"},
        {"name": "Jane Smith", "email": "jane.smith@example.com"}
    ],
    defects=[
        {"key": "JIRA-123", "summary": "Login crash", "priority": "Critical"}
    ]
)
```

---

## Power Automate Flow Configuration

### Recommended Flow: Direct Adaptive Card Forwarding

This is the simplest flow that forwards Adaptive Cards with mentions directly to Teams.

```
┌─────────────────────────────────────────────────────────────────┐
│  Flow: Forward Adaptive Card to Teams                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ TRIGGER: When an HTTP request is received                │   │
│  │ Method: POST                                              │   │
│  │ Who can trigger: Anyone (or configure OAuth)             │   │
│  │ Request body: application/json                            │   │
│  └─────────────────────────────────────────────────────────┘   │
│                           ↓                                     │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ ACTION: Post adaptive card in a chat or channel          │   │
│  │ Post as: Flow bot                                         │   │
│  │ Post in: Channel                                          │   │
│  │ Team: [Your Team]                                         │   │
│  │ Channel: [Your Channel]                                   │   │
│  │ Adaptive Card: @{triggerBody()}                          │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Step-by-Step Setup

1. **Create New Flow**
   - Go to Power Automate → Create → Instant cloud flow
   - Name: "Forward Adaptive Card to Teams"
   - Trigger: "When an HTTP request is received"

2. **Configure Trigger**
   - Who can trigger: "Anyone" (simplest) or configure OAuth
   - Request Body JSON Schema: Leave empty to accept any JSON

3. **Add Teams Action**
   - Search for "Post adaptive card in a chat or channel"
   - Configure:
     - Post as: Flow bot
     - Post in: Channel
     - Team: Select from dropdown
     - Channel: Select from dropdown
     - Adaptive Card: `@{triggerBody()}`

4. **Save and Get URL**
   - Save the flow
   - Copy the HTTP POST URL from the trigger

### Advanced Flow: Parse and Enrich

For flows that need to process the data before posting:

```
Trigger: When an HTTP request is received
    ↓
Parse JSON: Parse the incoming payload
    ↓
Compose: Build mention entities from parsed data
    ↓
Compose: Build Adaptive Card JSON
    ↓
Post adaptive card in a chat or channel
```

---

## Payload Format Reference

### Complete Adaptive Card with @Mentions

```json
{
  "type": "message",
  "attachments": [
    {
      "contentType": "application/vnd.microsoft.card.adaptive",
      "contentUrl": null,
      "content": {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
          {
            "type": "TextBlock",
            "text": "🚨 Customer Defects Report",
            "weight": "Bolder",
            "size": "Large",
            "wrap": true
          },
          {
            "type": "TextBlock",
            "text": "Attention <at>John Doe</at> and <at>Jane Smith</at>:",
            "wrap": true
          },
          {
            "type": "FactSet",
            "facts": [
              {"title": "Total Issues", "value": "15"},
              {"title": "Critical", "value": "3"},
              {"title": "High Priority", "value": "5"}
            ]
          },
          {
            "type": "ColumnSet",
            "columns": [
              {
                "type": "Column",
                "width": "1",
                "items": [
                  {"type": "TextBlock", "text": "Issue", "weight": "Bolder"}
                ]
              },
              {
                "type": "Column",
                "width": "2",
                "items": [
                  {"type": "TextBlock", "text": "Summary", "weight": "Bolder"}
                ]
              },
              {
                "type": "Column",
                "width": "1",
                "items": [
                  {"type": "TextBlock", "text": "Owner", "weight": "Bolder"}
                ]
              }
            ]
          },
          {
            "type": "ColumnSet",
            "columns": [
              {
                "type": "Column",
                "width": "1",
                "items": [
                  {"type": "TextBlock", "text": "[JIRA-123](https://jira.example.com/browse/JIRA-123)"}
                ]
              },
              {
                "type": "Column",
                "width": "2",
                "items": [
                  {"type": "TextBlock", "text": "Application crash on login", "wrap": true}
                ]
              },
              {
                "type": "Column",
                "width": "1",
                "items": [
                  {"type": "TextBlock", "text": "<at>John Doe</at>"}
                ]
              }
            ]
          }
        ],
        "actions": [
          {
            "type": "Action.OpenUrl",
            "title": "View All Issues",
            "url": "https://jira.example.com/issues"
          }
        ],
        "msteams": {
          "entities": [
            {
              "type": "mention",
              "text": "<at>John Doe</at>",
              "mentioned": {
                "id": "john.doe@example.com",
                "name": "John Doe"
              }
            },
            {
              "type": "mention",
              "text": "<at>Jane Smith</at>",
              "mentioned": {
                "id": "jane.smith@example.com",
                "name": "Jane Smith"
              }
            }
          ]
        }
      }
    }
  ]
}
```

### Minimal @Mention Example

```json
{
  "type": "message",
  "attachments": [
    {
      "contentType": "application/vnd.microsoft.card.adaptive",
      "contentUrl": null,
      "content": {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
          {
            "type": "TextBlock",
            "text": "Hey <at>John Doe</at>!",
            "wrap": true
          }
        ],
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
    }
  ]
}
```

---

## Limitations and Considerations

### Supported Elements for @Mentions

| Element | @Mention Support | Notes |
|---------|------------------|-------|
| TextBlock | ✅ Yes | Standard support |
| ColumnSet/Column | ✅ Yes | Use for table-like layouts |
| Container | ✅ Yes | Works with nested TextBlocks |
| RichTextBlock | ✅ Yes | Supports inline mentions |
| **Table** | ❌ No | Table element does NOT support mentions |
| FactSet | ⚠️ Limited | Mentions may not render correctly |

**Important**: Do NOT use the **Table** element (Adaptive Card v1.5+) for layouts that need @mentions. Use **ColumnSet/Column** instead. See [MSTEAMS_ENTITIES_FIX.md](./MSTEAMS_ENTITIES_FIX.md) for details.

### Message Size Limits

| Limit | Value |
|-------|-------|
| Adaptive Card payload | ~28 KB |
| Maximum mentions per message | ~50 (practical limit) |
| Entity text matching | Case-sensitive |

### Common Mistakes

| Mistake | Correct Approach |
|---------|------------------|
| Using email in `<at>` tag | Use display name: `<at>John Doe</at>` |
| Text mismatch between body and entity | Ensure exact match including whitespace |
| Wrong Adaptive Card version | Use version "1.4" or higher |
| `msteams` outside card content | Place `msteams` inside `content`, not at message root |
| Using Table element | Use ColumnSet/Column for mention support |

---

## Troubleshooting

### Error: "One or more mention entity could not be found in card text"

**Causes**:
1. The `text` in `msteams.entities` doesn't match the `<at>...</at>` in card body
2. Using email in `<at>` tag instead of display name
3. Using Table element (not supported)
4. Whitespace or case mismatch

**Fix**:
```python
# Entity
entity = {
    "type": "mention",
    "text": "<at>John Doe</at>",  # Must match EXACTLY
    "mentioned": {
        "id": "john.doe@example.com",
        "name": "John Doe"
    }
}

# In card body
text_block = {
    "type": "TextBlock",
    "text": "Hello <at>John Doe</at>!"  # Exact same text
}
```

### Error: Mention not highlighted in Teams

**Causes**:
1. User email doesn't exist in the tenant
2. User is external/guest and not supported
3. Email format is incorrect

**Fix**:
- Verify the email is a valid UPN in the organization
- For external users, use their full email from the tenant

### Error: 400 Bad Request

**Causes**:
1. Invalid JSON syntax
2. Missing required fields
3. Adaptive Card schema errors

**Fix**:
- Validate JSON at [jsonlint.com](https://jsonlint.com)
- Test card at [Adaptive Cards Designer](https://adaptivecards.io/designer)

### @Mention appears as plain text

**Causes**:
1. Adaptive Card version too low
2. `msteams` property missing or misplaced

**Fix**:
```json
{
  "content": {
    "type": "AdaptiveCard",
    "version": "1.4",  // Must be 1.4+
    "body": [...],
    "msteams": {       // Must be inside content
      "entities": [...]
    }
  }
}
```

---

## References

- [Microsoft: Mention support in Adaptive Cards](https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format#mention-support-in-adaptive-cards)
- [Microsoft: Format cards in Teams](https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format)
- [Power Automate: Post adaptive card in a chat or channel](https://learn.microsoft.com/en-us/connectors/teams/#post-adaptive-card-in-a-chat-or-channel)
- [Adaptive Cards Designer](https://adaptivecards.io/designer)
- [Adaptive Cards Schema Explorer](https://adaptivecards.io/explorer/)

---

## Summary: Quick Reference

### Method 1: Direct Adaptive Card (Recommended)

```python
# 1. Build card body with <at> tags
card_body = [
    TextBlock("Hello <at>John Doe</at>!").build()
]

# 2. Build msteams.entities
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

# 3. Post via TeamsBaseService
await service.post_adaptive_card(
    webhook_url="...",
    card_body=card_body,
    msteams_entities=msteams_entities
)
```

### Method 2: Power Automate Flow

1. Create flow with HTTP trigger
2. Define JSON schema for your payload
3. Use "Post message in a chat or channel" action
4. Use `@{mentionToken('email@example.com')}` for mentions

---

## Changelog

| Date | Version | Description |
|------|---------|-------------|
| 2026-01-09 | 1.0 | Initial document created |
