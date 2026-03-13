# Activity Summary Feature

## Overview

The Activity Summary feature provides a unified UI for generating combined GitHub and Jira activity summaries for team members within a specified date range. This feature is located under the **Others** tab in the navigation menu.

**No authentication required** - The feature is publicly accessible.

## Features

- **Team Member Selection**: Multi-select dropdown populated from `team_owner.yaml`
- **Date Range Selection**: Start and end date pickers with default 7-day range
- **Parallel API Calls**: Simultaneously fetches GitHub and Jira summaries
- **Real-time Progress Tracking**: Combined progress display with service-specific indicators
- **Tabbed Results View**: Separate tabs for GitHub and Jira summaries

## Usage

1. Navigate to **Others → Activity Summary**
2. Select one or more team members from the dropdown
3. Adjust the date range if needed (default: last 7 days)
4. Click **Generate Summary**
5. Monitor progress while both GitHub and Jira summaries are generated
6. View results in the tabbed interface

## Architecture

### Frontend Components

```
static/others/js/activity-summary/
├── config.js                     # Configuration constants
├── constants.js                  # Task status constants
├── main.js                       # Main orchestrator
├── services/
│   ├── activity-summary-api.js   # API service
│   └── dual-polling-service.js   # Parallel polling for GitHub/Jira
├── components/
│   ├── team-member-selector.js   # Multi-select dropdown
│   ├── date-range-picker.js      # Date range inputs
│   ├── progress-tracker.js       # Progress display
│   └── summary-renderer.js       # Tabbed results view
└── utils/
    └── date-utils.js             # Date formatting helpers
```

### Backend Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/activity-summary/` | Activity Summary page |
| GET | `/api/others/team-members/` | Team members list |
| POST | `/api/github/activity-summary/` | Start GitHub summary (existing) |
| GET | `/api/github/activity-summary/{task_id}/` | Poll GitHub status (existing) |
| POST | `/api/jira/activity-summary/` | Start Jira summary (existing) |
| GET | `/api/jira/activity-summary/{task_id}/` | Poll Jira status (existing) |

### Team Members API Response

```json
{
  "success": true,
  "members": [
    {
      "name": "Xue, Yin",
      "email": "xuyin@microstrategy.com",
      "github_user": "xuyin_mstr"
    }
  ],
  "count": 5
}
```

## Technical Details

### Polling Strategy

- Uses **recursive setTimeout** instead of setInterval to prevent request overlap
- 2-second polling interval (within 60/min rate limit)
- 30-minute maximum duration with automatic timeout
- **AbortController** for graceful request cancellation
- Exponential backoff on 429 (rate limit) errors

### Request Mapping

Team members are mapped differently for each service:
- **GitHub API**: Uses `github_user` field
- **Jira API**: Uses `email` field

### Timezone Handling

- Client timezone is automatically detected using `Intl.DateTimeFormat()`
- Included in all API requests
- Date range converted to ISO format with timezone offset

## Testing

### Run Backend Tests
```bash
source .venv/bin/activate
pytest qm_app/views/others_views/tests/test_activity_summary_views.py -v
```

### Run Frontend Tests (Jest)
```bash
# Requires Jest configuration
npm test -- static/others/js/activity-summary/__tests__/
```

## Configuration

### team_owner.yaml

Team members are configured in `config/team_owner.yaml`:

```yaml
- name: "Xue, Yin"
  email: "xuyin@microstrategy.com"
  github_user: "xuyin_mstr"
  features:
    - Report Editor
  github_repo:
    - "mstr-kiai/web-dossier"
  # status: "Out of Office"  # Excluded members
```

Members with `status: "Out of Office"` are automatically excluded.

### Webpack Bundles

Entry points in `webpack.config.js`:
```javascript
'others/activity-summary': './static/others/js/activity-summary/main.js',
'others/activity-summary-styles': './static/others/css/activity-summary.css',
```

## Error Handling

- **Rate Limiting (429)**: Shows "System is busy" message with exponential backoff
- **Network Errors**: Automatic retry with polling continuation
- **Partial Failures**: Displays successful results even if one service fails
- **Timeout**: Graceful handling after 30 minutes maximum duration

## Files Created/Modified

### New Files
- `static/others/js/activity-summary/` - JavaScript modules
- `static/others/css/activity-summary.css` - Styles
- `templates/others/activity_summary.html` - Page template
- `qm_app/views/others_views/` - Backend views
- `qm_app/urls/others_urls.py` - URL configuration

### Modified Files
- `qm_app/urls/__init__.py` - Added others_urlpatterns
- `webpack.config.js` - Added entry points
- `templates/base.html` - Added navigation links

## UI Fix Implementation (2026-01-15)

The following fixes were implemented to address UI rendering issues:

### User Name Display Fix
- Fixed "Unknown User" display issue in user summaries
- `getUserDisplayName()` method now correctly handles both Jira and GitHub response formats:
  - **Jira**: Extracts from `user_name` or `user_email`
  - **GitHub**: Extracts from `name` or `github_user`

### Table-Based User Summaries
User summaries are now displayed in structured tables instead of accordions:

**Jira Table Columns:**
| User Name | Customer Issues (RCA/Processed) | Feature Issues | Total Summary | Customer Summary | Non-Customer Summary |

**GitHub Table Columns:**
| User | Commits | PRs | Files Changed | Lines (Add/Del) | Summary |

### Storage Integration
- GitHub task now uses `StoredResultReference` pattern matching Jira
- Large results automatically stored in MinIO with presigned URLs
- Fallback to inline results if storage fails

### CSS Enhancements
- Added responsive table styling for user summaries
- Mobile-optimized column widths and text truncation

See [ACTIVITY_SUMMARY_UI_FIX_DOC.md](./ACTIVITY_SUMMARY_UI_FIX_DOC.md) for detailed implementation documentation.

## Design Reference

See [ACTIVITY_SUMMARY_UI_TDD_PLAN.md](./ACTIVITY_SUMMARY_UI_TDD_PLAN.md) for the complete TDD implementation plan.
