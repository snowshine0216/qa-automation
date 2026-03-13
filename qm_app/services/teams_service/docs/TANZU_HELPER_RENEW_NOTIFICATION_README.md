# Tanzu Helper Renewal Notification Service

## Overview

The Tanzu Helper Renewal Notification Service sends Microsoft Teams notifications for Tanzu environment certificate renewal PRs. It processes responses from the `/api/tanzu-renewal/trigger` endpoint and creates rich Adaptive Cards listing PRs waiting for approval.

## Features

- ✅ **Dual Notification Strategy**: Success PRs sent to dedicated channel, failures to default webhook
- ✅ **PR Deduplication**: Automatically deduplicates PRs by URL (for batch renewals)
- ✅ **Role-Based Sections**: Separate reviewer and admin sections in success cards
- ✅ **Conditional @Mentions**: Configurable tagging (plain text or @mention) for reviewers and admins
- ✅ **Dry Run Support**: Automatically skips notifications in dry_run mode
- ✅ **Color-Coded Cards**: Green for success, red for failures
- ✅ **Comprehensive Error Handling**: Isolated failures per card type

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│         Tanzu Renewal Notification Flow                    │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  POST /api/tanzu-renewal/trigger                           │
│              │                                              │
│              ▼                                              │
│  POST /api/tanzu-renewal/notify                            │
│              │                                              │
│              ▼                                              │
│  TanzuHelperRenewNotificationService                       │
│              │                                              │
│      ┌───────┴────────┐                                    │
│      │                │                                    │
│      ▼                ▼                                    │
│  Success Card    Failure Card                             │
│  (tanzu_helper)  (default webhook + @mention)             │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Configuration

Add to `config/teams_service.yaml`:

```yaml
teams:
  # Default notifier for system alerts and failures
  default_notifier: xuyin@microstrategy.com
  
  # Tanzu Helper Renewal Notification Settings
  tanzu_helper_renew_notification:
    # Master toggle for sending renewal notifications to Teams
    enabled: true
    
    # Whether to tag/mention reviewers and admins in the notification
    # When true: Includes @mention for both reviewers and admins in the card
    # When false: Shows names as plain text without mention
    notify_owner: true
    
    # Webhook URL for Tanzu renewal notifications (tanzu_helper channel)
    webhook_url: "https://outlook.office.com/webhook/..."
    
    # List of reviewers who approve the PRs (emails for @mention resolution)
    reviewer:
      - lizhu@microstrategy.com
      - jiazhang@microstrategy.com
    
    # List of admins who merge after approval (emails for @mention resolution)
    admin:
      - jmao@microstrategy.com
      - daoli@microstrategy.com
      - yumao@microstrategy.com
      - phkumar@microstrategy.com
      - jsethna@microstrategy.com
```

## Usage

### From Python Code

```python
from qm_app.services.teams_service.tanzu_helper_renew_notification_service import (
    get_tanzu_helper_notification_service,
)
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuRenewalTriggerResponse,
)

# Get service instance
service = get_tanzu_helper_notification_service()

# Send notification
trigger_response = TanzuRenewalTriggerResponse(
    success=True,
    triggered_at="2026-02-08T10:00:00Z",
    environments_checked=2,
    renewals_triggered=2,
    dry_run=False,
    details=[...]
)

result = await service.send_renewal_notification(trigger_response)

if result.success:
    print(f"✅ {result.message}")
    print(f"   PRs notified: {result.prs_notified}")
else:
    print(f"❌ Errors: {result.errors}")
```

### From API Endpoint

```bash
# Send notification
curl -X POST http://localhost:8000/api/tanzu-renewal/notify \
  -H "Content-Type: application/json" \
  -d '{
    "trigger_response": {
      "success": true,
      "triggered_at": "2026-02-08T10:00:00Z",
      "environments_checked": 2,
      "renewals_triggered": 2,
      "dry_run": false,
      "details": [
        {
          "environment_name": "mci-u6btx-dev",
          "success": true,
          "status": "pr_created",
          "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/124",
          "pr_number": 124,
          "new_expiry": "2026-04-08"
        }
      ]
    }
  }'
```

## Testing

### Automated Tests

```bash
# Run unit tests
source .venv/bin/activate
python -m pytest qm_app/services/teams_service/tests/test_tanzu_renewal_notification_model.py -v
python -m pytest qm_app/services/teams_service/tests/test_tanzu_notification_config.py -v
```

### Debug Playground

```bash
# Run playground script for real-world testing
source .venv/bin/activate
python -m qm_app.services.teams_service.debug_playground_tanzu_notify
```

The playground script tests:
- ✅ Dry run skip logic
- ✅ PR deduplication (3 environments → 2 distinct PRs)
- ✅ Success notification (2 PRs)
- ✅ Failure notification (1 failure)
- ✅ Mixed notification (success + failure)

## Card Examples

### Success Card

```
┌─────────────────────────────────────────────────────────────┐
│  🔔 Tanzu Renewal PRs Waiting for Merge                    │
│  Triggered: 2026-02-08 | Renewals: 2 PRs                   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  mci-u6btx-dev       #124         2026-02-21               │
│  mci-ac4b2-dev       #125         2026-02-21               │
│                                                             │
│  ─────────────────────────────────────────────────────────  │
│  👤 Approvers: Jian Mao, Dao Li, Yu Mao                    │
│                                                             │
│  [View All PRs in GitHub]                                  │
└─────────────────────────────────────────────────────────────┘
```

### Failure Card

```
┌─────────────────────────────────────────────────────────────┐
│  ⚠️ Tanzu Renewal Failures                                 │
│  Triggered: 2026-02-08 | Failures: 1                       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  mci-xyz99-dev       GitHub API rate limit exceeded        │
│                                                             │
│  ─────────────────────────────────────────────────────────  │
│  🔔 @xuyin                                                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## File Structure

```
qm_app/
├── services/
│   └── teams_service/
│       ├── models/
│       │   ├── tanzu_renewal_notification_model.py   # Pydantic + dataclass models
│       │   └── tanzu_notification_config.py          # Config dataclass
│       ├── tanzu_helper_renew_notification_service.py  # Main service
│       ├── debug_playground_tanzu_notify.py          # Playground script
│       └── tests/
│           ├── test_tanzu_renewal_notification_model.py
│           └── test_tanzu_notification_config.py
```

## Key Features

### PR Deduplication

The service automatically deduplicates PRs by URL. This handles scenarios where multiple environments are renewed in a single PR:

```python
# Input: 3 environments, but 2 share the same PR
response.details = [
    RenewalDetailItem(environment="env1", pr_url="...pull/124", pr_number=124),
    RenewalDetailItem(environment="env2", pr_url="...pull/124", pr_number=124),  # Duplicate!
    RenewalDetailItem(environment="env3", pr_url="...pull/127", pr_number=127),
]

# Output: Only 2 distinct PRs notified
distinct_prs = response.get_distinct_prs()  # Returns 2 PRs (124, 127)
```

### Dry Run Skip

Notifications are automatically skipped in dry_run mode to avoid noise:

```python
result = await service.send_renewal_notification(
    trigger_response=TanzuRenewalTriggerResponse(dry_run=True, ...),
    force_send=False  # Force override for testing
)

assert result.skipped_dry_run is True
assert result.success_cards_sent == 0
```

### Conditional Approver @Mentions

Reviewers and admins can be displayed as plain text or with @mentions based on configuration:

```yaml
# Plain text (notify_owner: false)
✅ Please Approve: Lizhu, Jiazhang
🔀 Please Merge After Approved: Jmao, Daoli, Yumao, Phkumar, Jsethna

# With @mention (notify_owner: true)
✅ Please Approve: @Lizhu, @Jiazhang
🔀 Please Merge After Approved: @Jmao, @Daoli, @Yumao, @Phkumar, @Jsethna
```

## Changelog

### 2026-02-09: Reviewer/Admin Role Separation

**Breaking Change**: Configuration structure updated to split single `approver` field into `reviewer` and `admin`:

**Before:**
```yaml
tanzu_helper_renew_notification:
  approver:
    - jmao@microstrategy.com
    - daoli@microstrategy.com
    - yumao@microstrategy.com
    - phkumar@microstrategy.com
    - jsethna@microstrategy.com
```

**After:**
```yaml
tanzu_helper_renew_notification:
  reviewer:  # People who approve the PR
    - lizhu@microstrategy.com
    - jiazhang@microstrategy.com
  admin:  # People who merge after approval
    - jmao@microstrategy.com
    - daoli@microstrategy.com
    - yumao@microstrategy.com
    - phkumar@microstrategy.com
    - jsethna@microstrategy.com
```

**Success Card Footer Changes:**

- **Before**: Single "👤 Approvers:" section
- **After**: Two sections:
  - "✅ Please Approve:" for reviewers
  - "🔀 Please Merge After Approved:" for admins

**API Changes:**

- `TanzuNotificationConfig.approvers` → removed
- `TanzuNotificationConfig.reviewers` → added
- `TanzuNotificationConfig.admins` → added
- `should_tag_approvers()` → renamed to `should_tag_users()`
- `_build_approvers_footer()` → replaced by `_build_reviewer_section()` + `_build_admin_section()`
- `_build_approvers_entities()` → replaced by `_build_all_mention_entities()`

**Migration**: Update `config/teams_service.yaml` to use `reviewer` and `admin` keys instead of `approver`.


## Error Handling

The service uses comprehensive error handling to isolate failures:

```python
# Success card fails, but failure card still sends
result = TanzuNotificationResult(
    success=False,  # Overall failure
    success_cards_sent=0,
    failure_cards_sent=1,
    errors=["Success card error: Connection timeout"]
)
```

## Design Decisions

### Why Separate `_post_success_card` and `_post_failure_card`?

While these methods are similar, they're kept separate for **operational clarity**:

- Different logging contexts ("success" vs "failure")
- Different webhook URLs (tanzu_helper vs default)
- Different alerting levels (info vs warning)
- Easier debugging and monitoring

## Related Documentation

- [TDD Implementation Plan](./TANZU_HELPER_RENEW_NOTIFICATION_TDD_PLAN.md)
- [Review Results](./REVIEW_RESULTS_TANZU_HELPER_RENEW_NOTIFICATION_TDD_PLAN.md)
- [Customer Defects Notification](./CUSTOMER_DEFECTS_TEAMS_NOTIFICATION_PLAN.md)
- [Teams Base Service](./TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md)

## Support

For issues or questions:
- Check the playground script for testing scenarios
- Review the TDD plan for detailed implementation specs
- Contact: xuyin@microstrategy.com
