# Microsoft Teams Webhook Posting Guide

This document describes how to post Adaptive Cards or messages to a Microsoft Teams channel using Power Automate webhook triggers.

## Overview

Power Automate provides webhook endpoints that allow external systems to post messages directly to Teams channels. This is useful for integrating JIRA data, automated notifications, and other system-generated content into Teams.

## Reference Documentation

- **Microsoft Teams Connector Documentation:** [https://learn.microsoft.com/en-us/connectors/teams/](https://learn.microsoft.com/en-us/connectors/teams/)
- **Adaptive Card Samples:** [https://adaptivecards.io/samples](https://adaptivecards.io/samples)
- **Adaptive Card Designer:** [https://adaptivecards.io/designer](https://adaptivecards.io/designer)

---

## Webhook URL Structure

The Power Automate webhook URL follows this pattern:

```
https://{environment}.api.powerplatform.com:443/powerautomate/automations/direct/workflows/{workflow-id}/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig={signature}
```

### Example Webhook URL

```
https://default901c038b46384259b115c1753c7735.aa.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/2cf117cd92574428bce8b138e7b5ff60/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=c2BNxuK-8dQuimkD5Oqhft9x6kD7TAekGd8PU9khJOQ
```

---

## Request Format

### HTTP Method
`POST`

### Headers
```
Content-Type: application/json
```

### Body Structure (Adaptive Card)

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
        "version": "1.2",
        "body": [
          {
            "type": "TextBlock",
            "text": "Your message content here",
            "wrap": true
          }
        ]
      }
    }
  ]
}
```

### Required Fields

| Field | Required Value | Description |
|-------|----------------|-------------|
| `type` | `"message"` | Must be exactly "message" |
| `attachments[].contentType` | `"application/vnd.microsoft.card.adaptive"` | Adaptive Card MIME type |
| `attachments[].content.type` | `"AdaptiveCard"` | Card type identifier |
| `attachments[].content.version` | `"1.2"` | Adaptive Card schema version |

---

## Curl Examples

### Basic Adaptive Card

```bash
curl -X POST \
  '<WEBHOOK_URL>' \
  -H 'Content-Type: application/json' \
  -d '{
    "type": "message",
    "attachments": [
      {
        "contentType": "application/vnd.microsoft.card.adaptive",
        "contentUrl": null,
        "content": {
          "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
          "type": "AdaptiveCard",
          "version": "1.2",
          "body": [
            {
              "type": "TextBlock",
              "text": "Hello from the API!",
              "wrap": true
            }
          ]
        }
      }
    ]
  }'
```

### Rich Adaptive Card with Header

```bash
curl -X POST \
  '<WEBHOOK_URL>' \
  -H 'Content-Type: application/json' \
  -d '{
    "type": "message",
    "attachments": [
      {
        "contentType": "application/vnd.microsoft.card.adaptive",
        "contentUrl": null,
        "content": {
          "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
          "type": "AdaptiveCard",
          "version": "1.2",
          "body": [
            {
              "type": "TextBlock",
              "text": "Customer Defects Report",
              "weight": "Bolder",
              "size": "Large"
            },
            {
              "type": "TextBlock",
              "text": "Category: Completed Unscheduled",
              "wrap": true
            },
            {
              "type": "FactSet",
              "facts": [
                { "title": "Total Issues:", "value": "15" },
                { "title": "Critical:", "value": "3" },
                { "title": "High:", "value": "5" }
              ]
            }
          ]
        }
      }
    ]
  }'
```

### One-Liner

```bash
curl -X POST '<WEBHOOK_URL>' -H 'Content-Type: application/json' -d '{"type":"message","attachments":[{"contentType":"application/vnd.microsoft.card.adaptive","contentUrl":null,"content":{"$schema":"http://adaptivecards.io/schemas/adaptive-card.json","type":"AdaptiveCard","version":"1.2","body":[{"type":"TextBlock","text":"Test message"}]}}]}'
```

---

## Authentication

| Trigger Setting | Authentication Required |
|-----------------|------------------------|
| **Anyone** | ❌ No token required (do NOT pass auth header) |
| **Any user in my tenant** | ✅ OAuth token required |
| **Specific users in my tenant** | ✅ OAuth token required |

> **Warning:** If the trigger is set to "Anyone" and you pass an authentication token, the POST request will **fail**.

---

## Common Adaptive Card Elements

### TextBlock
```json
{
  "type": "TextBlock",
  "text": "Your text here",
  "weight": "Bolder",
  "size": "Large",
  "wrap": true
}
```

### FactSet (Key-Value Pairs)
```json
{
  "type": "FactSet",
  "facts": [
    { "title": "Label 1:", "value": "Value 1" },
    { "title": "Label 2:", "value": "Value 2" }
  ]
}
```

### Container with Columns
```json
{
  "type": "ColumnSet",
  "columns": [
    {
      "type": "Column",
      "width": "auto",
      "items": [
        { "type": "TextBlock", "text": "Left column" }
      ]
    },
    {
      "type": "Column",
      "width": "stretch",
      "items": [
        { "type": "TextBlock", "text": "Right column" }
      ]
    }
  ]
}
```

### Image
```json
{
  "type": "Image",
  "url": "https://example.com/image.png",
  "size": "Medium"
}
```

### Action Button
```json
{
  "type": "Action.OpenUrl",
  "title": "View in JIRA",
  "url": "https://jira.example.com/browse/ISSUE-123"
}
```

---

## Integration with JIRA API

### Workflow

1. **Fetch JIRA Data:**
   ```
   GET http://10.23.35.208:8070/api/jira/customer-defects/details/?category=unscheduled&limit=50
   ```

2. **Transform Response to Adaptive Card JSON**

3. **POST to Teams Webhook URL**

### Example Integration Pattern

```
┌─────────────────┐     ┌──────────────────────┐     ┌─────────────────┐
│   JIRA API      │────▶│  Transform to Card   │────▶│  Teams Webhook  │
│   GET Request   │     │  JSON Format         │     │  POST Request   │
└─────────────────┘     └──────────────────────┘     └─────────────────┘
```

---

## Response Codes

| Status Code | Meaning |
|-------------|---------|
| `200 OK` | Message posted successfully |
| `202 Accepted` | Request accepted, processing |
| `400 Bad Request` | Invalid JSON or missing required fields |
| `401 Unauthorized` | Authentication required but not provided |
| `403 Forbidden` | User not authorized to trigger webhook |

---

## Troubleshooting

### Common Issues

1. **Message not appearing in Teams:**
   - Verify the webhook URL is correct and not expired
   - Check that `type` is set to `"message"` (not `"AdaptiveCard"`)
   - Ensure `contentType` is exactly `"application/vnd.microsoft.card.adaptive"`

2. **401/403 Errors:**
   - Check authentication settings in Power Automate
   - If set to "Anyone", ensure you're NOT sending auth headers

3. **400 Bad Request:**
   - Validate JSON format using a JSON validator
   - Ensure all required fields are present
   - Check for trailing commas or syntax errors

---

## Changelog

| Date | Version | Description |
|------|---------|-------------|
| 2026-01-07 | 1.0 | Initial documentation created |
