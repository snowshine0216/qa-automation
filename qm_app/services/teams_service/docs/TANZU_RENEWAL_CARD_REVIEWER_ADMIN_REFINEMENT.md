# Tanzu Renewal Card — Reviewer/Admin Sections Refinement

**Date**: 2026-02-09
**Status**: Design Review
**Scope**: Success card footer — split single "Approvers" section into two role-based sections

---

## 1. Requirement Summary

The `config/teams_service.yaml` has been updated:

| Change | Before | After |
|--------|--------|-------|
| Config key `approver` | 5 emails (flat list) | **Removed** |
| New key `reviewer` | — | 2 emails (lizhu, jiazhang) |
| New key `admin` | — | 5 emails (jmao, daoli, yumao, phkumar, jsethna) |

The success card footer must change from a single "Approvers" line to **two explicit call-to-action sections**:

```
Before:
─────────────────────────────────────────
👤 Approvers: Jmao, Daoli, Yumao, Phkumar, Jsethna

After:
─────────────────────────────────────────
✅ Please Approve: @Lizhu, @Jiazhang
🔀 Please Merge After Approved: @Jmao, @Daoli, @Yumao, @Phkumar, @Jsethna
```

**Failure card**: No changes required.

---

## 2. Updated YAML Config (Already Applied)

```yaml
# config/teams_service.yaml
tanzu_helper_renew_notification:
  enabled: true
  notify_owner: true          # Single toggle: @mention for BOTH reviewer & admin
  webhook_url: "https://..."
  admin:                       # People who merge AFTER approval
    - jmao@microstrategy.com
    - daoli@microstrategy.com
    - yumao@microstrategy.com
    - phkumar@microstrategy.com
    - jsethna@microstrategy.com
  reviewer:                    # People who approve the PR
    - lizhu@microstrategy.com
    - jiazhang@microstrategy.com
```

---

## 3. Architecture Overview

No new files or services are needed. This is a refinement of existing components:

```
┌──────────────────────────────────────────────────────────────────┐
│ Files Changed (4 source + 2 test files)                          │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  config/teams_service.yaml                    ✅ Already done    │
│                                                                  │
│  models/tanzu_notification_config.py          🔧 Dataclass       │
│    - Remove: approvers field                                     │
│    - Add: reviewers, admins fields                               │
│    - Rename: should_tag_approvers → should_tag_users             │
│    - Update: load_tanzu_notification_config()                    │
│                                                                  │
│  tanzu_helper_renew_notification_service.py   🔧 Service         │
│    - Remove: _build_approvers_footer()                           │
│    - Remove: _build_approvers_entities()                         │
│    - Add: _build_reviewer_section()                              │
│    - Add: _build_admin_section()                                 │
│    - Add: _build_all_mention_entities()                          │
│    - Update: _build_success_card_body()                          │
│                                                                  │
│  debug_playground_tanzu_notify.py             🔧 Playground      │
│    - No code changes (uses service directly)                     │
│                                                                  │
│  tests/test_tanzu_notification_config.py      🔧 Tests           │
│  tests/test_tanzu_helper_notification_service.py 🔧 Tests        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

---

## 4. Data Model Changes

### 4.1 `tanzu_notification_config.py` — Config Dataclass

**Current:**
```python
@dataclass(frozen=True)
class TanzuNotificationConfig:
    enabled: bool = False
    notify_owner: bool = False
    webhook_url: str = ""
    approvers: List[str] = field(default_factory=list)   # ← REMOVE
    default_webhook_url: str = ""
    default_notifier: str = ""

    def should_tag_approvers(self) -> bool:               # ← RENAME
        return self.notify_owner
```

**Proposed:**
```python
@dataclass(frozen=True)
class TanzuNotificationConfig:
    enabled: bool = False
    notify_owner: bool = False
    webhook_url: str = ""
    reviewers: List[str] = field(default_factory=list)    # NEW (was approvers)
    admins: List[str] = field(default_factory=list)       # NEW
    default_webhook_url: str = ""
    default_notifier: str = ""

    def should_tag_users(self) -> bool:                   # RENAMED
        """Check if reviewers/admins should be @mentioned."""
        return self.notify_owner

    def get_success_webhook_url(self) -> str:             # UNCHANGED
        return self.webhook_url or self.default_webhook_url

    def get_failure_webhook_url(self) -> str:             # UNCHANGED
        return self.default_webhook_url
```

### 4.2 `load_tanzu_notification_config()` — Config Loader

**Current reads:** `prefix.approver` → `approvers`

**Proposed reads:**
```python
def load_tanzu_notification_config() -> TanzuNotificationConfig:
    config_service = get_config_service()
    config_name = "teams_service"
    prefix = "teams.tanzu_helper_renew_notification"

    return TanzuNotificationConfig(
        enabled=config_service.get_value(config_name, f"{prefix}.enabled", default=False),
        notify_owner=config_service.get_value(config_name, f"{prefix}.notify_owner", default=False),
        webhook_url=config_service.get_value(config_name, f"{prefix}.webhook_url", default=""),
        reviewers=config_service.get_value(config_name, f"{prefix}.reviewer", default=[]),   # CHANGED
        admins=config_service.get_value(config_name, f"{prefix}.admin", default=[]),          # NEW
        default_webhook_url=config_service.get_value(config_name, "teams.default_webhook_url", default=""),
        default_notifier=config_service.get_value(config_name, "teams.default_notifier", default=""),
    )
```

### 4.3 `tanzu_renewal_notification_model.py` — Pydantic Models

**No changes required.** The Pydantic models (`RenewalDetailItem`, `TanzuRenewalTriggerResponse`, `TanzuNotificationResult`) are API-facing and don't reference reviewer/admin roles.

---

## 5. Service Changes

### 5.1 Methods to Remove

| Method | Reason |
|--------|--------|
| `_build_approvers_footer()` | Replaced by `_build_reviewer_section()` + `_build_admin_section()` |
| `_build_approvers_entities()` | Replaced by `_build_all_mention_entities()` |

### 5.2 Methods to Add

#### `_build_reviewer_section() -> dict`

Builds the "Please Approve" footer line for reviewers.

```python
def _build_reviewer_section(self) -> dict:
    """
    Build reviewer 'Please Approve' section.

    Returns:
        TextBlock dict with reviewer names/mentions.
        Example: "✅ Please Approve: @Lizhu, @Jiazhang"
    """
    reviewers = self._config.reviewers
    if not reviewers:
        return TextBlock("✅ Please Approve: Not configured").subtle().build()

    if self._config.should_tag_users():
        reviewer_tags = ", ".join(
            f"<at>{self._email_to_name(email)}</at>" for email in reviewers
        )
        text = f"✅ Please Approve: {reviewer_tags}"
    else:
        reviewer_names = ", ".join(
            self._email_to_name(email) for email in reviewers
        )
        text = f"✅ Please Approve: {reviewer_names}"

    return TextBlock(text).build()
```

#### `_build_admin_section() -> dict`

Builds the "Please Merge After Approved" footer line for admins.

```python
def _build_admin_section(self) -> dict:
    """
    Build admin 'Please Merge After Approved' section.

    Returns:
        TextBlock dict with admin names/mentions.
        Example: "🔀 Please Merge After Approved: @Jmao, @Daoli, ..."
    """
    admins = self._config.admins
    if not admins:
        return TextBlock("🔀 Please Merge After Approved: Not configured").subtle().build()

    if self._config.should_tag_users():
        admin_tags = ", ".join(
            f"<at>{self._email_to_name(email)}</at>" for email in admins
        )
        text = f"🔀 Please Merge After Approved: {admin_tags}"
    else:
        admin_names = ", ".join(
            self._email_to_name(email) for email in admins
        )
        text = f"🔀 Please Merge After Approved: {admin_names}"

    return TextBlock(text).build()
```

#### `_build_all_mention_entities() -> list[dict]`

Builds msteams.entities for both reviewer AND admin @mentions.

```python
def _build_all_mention_entities(self) -> list[dict]:
    """Build msteams.entities for all reviewer + admin @mentions."""
    entities = []
    for email in self._config.reviewers:
        name = self._email_to_name(email)
        entities.append(MentionEntity.from_owner(name, email).build())
    for email in self._config.admins:
        name = self._email_to_name(email)
        entities.append(MentionEntity.from_owner(name, email).build())
    return entities
```

### 5.3 Methods to Update

#### `_build_success_card_body()` — Replace Single Footer with Two Sections

**Current** (lines 254-256):
```python
# Approvers footer
approvers_footer = self._build_approvers_footer()
card_body.append(approvers_footer)
```

**Proposed:**
```python
# Reviewer section: "Please Approve"
reviewer_section = self._build_reviewer_section()
card_body.append(reviewer_section)

# Admin section: "Please Merge After Approved"
admin_section = self._build_admin_section()
card_body.append(admin_section)
```

#### `send_renewal_notification()` — Update Entity Builder Call

**Current** (line 103):
```python
msteams_entities = self._build_approvers_entities() if self._config.should_tag_approvers() else None
```

**Proposed:**
```python
msteams_entities = self._build_all_mention_entities() if self._config.should_tag_users() else None
```

---

## 6. Updated Card Layout

### Success Card (After)

```
┌─────────────────────────────────────────────────────────────┐
│  🔔 Tanzu Renewal PRs Waiting for Merge                    │
│  Triggered: 2026-02-09 | Renewals: 1 PRs                   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Environment        Renewal PR    New Expiry                │
│  mci-u6btx-dev      #599          2026-04-09               │
│                                                             │
│  ─────────────────────────────────────────────────────────  │
│  ✅ Please Approve: @Lizhu, @Jiazhang                       │
│  🔀 Please Merge After Approved: @Jmao, @Daoli, @Yumao,    │
│     @Phkumar, @Jsethna                                      │
│                                                             │
│  [View All PRs in GitHub]                                   │
└─────────────────────────────────────────────────────────────┘
```

### Failure Card (Unchanged)

```
┌─────────────────────────────────────────────────────────────┐
│  ⚠️ Tanzu Renewal Failures                                 │
│  Triggered: 2026-02-09 | Failures: 1                       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  mci-xyz99-dev       GitHub API rate limit exceeded        │
│                                                             │
│  ─────────────────────────────────────────────────────────  │
│  🔔 @xuyin                                                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 7. Skeleton Implementation

### 7.1 `tanzu_notification_config.py`

```python
@dataclass(frozen=True)
class TanzuNotificationConfig:
    enabled: bool = False
    notify_owner: bool = False
    webhook_url: str = ""
    reviewers: List[str] = field(default_factory=list)
    admins: List[str] = field(default_factory=list)
    default_webhook_url: str = ""
    default_notifier: str = ""

    def should_tag_users(self) -> bool:
        """Check if reviewers/admins should be @mentioned (single toggle)."""
        return self.notify_owner

    def get_success_webhook_url(self) -> str:
        """Get webhook URL for success notifications."""
        return self.webhook_url or self.default_webhook_url

    def get_failure_webhook_url(self) -> str:
        """Get webhook URL for failure notifications (always default)."""
        return self.default_webhook_url


def load_tanzu_notification_config() -> TanzuNotificationConfig:
    config_service = get_config_service()
    config_name = "teams_service"
    prefix = "teams.tanzu_helper_renew_notification"

    return TanzuNotificationConfig(
        enabled=config_service.get_value(config_name, f"{prefix}.enabled", default=False),
        notify_owner=config_service.get_value(config_name, f"{prefix}.notify_owner", default=False),
        webhook_url=config_service.get_value(config_name, f"{prefix}.webhook_url", default=""),
        reviewers=config_service.get_value(config_name, f"{prefix}.reviewer", default=[]),
        admins=config_service.get_value(config_name, f"{prefix}.admin", default=[]),
        default_webhook_url=config_service.get_value(config_name, "teams.default_webhook_url", default=""),
        default_notifier=config_service.get_value(config_name, "teams.default_notifier", default=""),
    )
```

### 7.2 `tanzu_helper_renew_notification_service.py` — Changed Methods Only

```python
# In _build_success_card_body(), replace the footer section:

    # Separator before footer
    card_body.append({"type": "TextBlock", "text": "─" * 40, "spacing": "Medium"})

    # Reviewer section: "Please Approve"
    card_body.append(self._build_reviewer_section())

    # Admin section: "Please Merge After Approved"
    card_body.append(self._build_admin_section())

    return card_body


# In send_renewal_notification(), update the entity builder:

    msteams_entities = self._build_all_mention_entities() if self._config.should_tag_users() else None


# New methods:

def _build_reviewer_section(self) -> dict:
    """Build reviewer 'Please Approve' section."""
    reviewers = self._config.reviewers
    if not reviewers:
        return TextBlock("✅ Please Approve: Not configured").subtle().build()

    if self._config.should_tag_users():
        tags = ", ".join(f"<at>{self._email_to_name(e)}</at>" for e in reviewers)
        text = f"✅ Please Approve: {tags}"
    else:
        names = ", ".join(self._email_to_name(e) for e in reviewers)
        text = f"✅ Please Approve: {names}"

    return TextBlock(text).build()


def _build_admin_section(self) -> dict:
    """Build admin 'Please Merge After Approved' section."""
    admins = self._config.admins
    if not admins:
        return TextBlock("🔀 Please Merge After Approved: Not configured").subtle().build()

    if self._config.should_tag_users():
        tags = ", ".join(f"<at>{self._email_to_name(e)}</at>" for e in admins)
        text = f"🔀 Please Merge After Approved: {tags}"
    else:
        names = ", ".join(self._email_to_name(e) for e in admins)
        text = f"🔀 Please Merge After Approved: {names}"

    return TextBlock(text).build()


def _build_all_mention_entities(self) -> list[dict]:
    """Build msteams.entities for all reviewer + admin @mentions."""
    entities = []
    for email in self._config.reviewers:
        name = self._email_to_name(email)
        entities.append(MentionEntity.from_owner(name, email).build())
    for email in self._config.admins:
        name = self._email_to_name(email)
        entities.append(MentionEntity.from_owner(name, email).build())
    return entities
```

---

## 8. Test Impact Assessment

### 8.1 `tests/test_tanzu_notification_config.py`

| Test | Impact | Action |
|------|--------|--------|
| `test_should_tag_approvers_returns_notify_owner_value` | **Rename** | → `test_should_tag_users_returns_notify_owner_value`; call `should_tag_users()` |
| `test_should_tag_approvers_returns_false_when_notify_owner_false` | **Rename** | → `test_should_tag_users_returns_false_when_notify_owner_false`; call `should_tag_users()` |
| `test_get_success_webhook_url_prefers_specific_url` | Unchanged | — |
| `test_get_success_webhook_url_falls_back_to_default` | Unchanged | — |
| `test_get_failure_webhook_url_always_returns_default` | Unchanged | — |
| `test_config_is_frozen` | Unchanged | — |
| `test_load_config_from_yaml` | **Update** | Assert `reviewers` and `admins` instead of `approvers` |
| `test_load_config_uses_defaults_for_missing_values` | **Update** | Assert `config.reviewers == []` and `config.admins == []` |
| — | **New** | `test_config_with_both_reviewers_and_admins` |
| — | **New** | `test_config_with_empty_reviewers` |
| — | **New** | `test_config_with_empty_admins` |

### 8.2 `tests/test_tanzu_helper_notification_service.py`

#### Helper `_make_config()` update:

```python
# BEFORE:
defaults = dict(
    ...
    approvers=["approver1@example.com", "approver2@example.com", "approver3@example.com"],
    ...
)

# AFTER:
defaults = dict(
    ...
    reviewers=["reviewer1@example.com", "reviewer2@example.com"],
    admins=["admin1@example.com", "admin2@example.com", "admin3@example.com"],
    ...
)
```

#### Tests to Rename / Rewrite:

| Current Test | Action | New Test(s) |
|-------------|--------|-------------|
| `test_build_approvers_footer_shows_all_approvers` | **Remove** | `test_build_reviewer_section_shows_all_reviewers` + `test_build_admin_section_shows_all_admins` |
| `test_build_approvers_footer_plain_text_when_notify_owner_false` | **Remove** | `test_build_reviewer_section_plain_text_when_notify_owner_false` + `test_build_admin_section_plain_text_when_notify_owner_false` |
| `test_build_approvers_footer_with_mention_when_notify_owner_true` | **Remove** | `test_build_reviewer_section_with_mention_when_notify_owner_true` + `test_build_admin_section_with_mention_when_notify_owner_true` |
| `test_build_approvers_footer_not_configured` | **Remove** | `test_build_reviewer_section_not_configured` + `test_build_admin_section_not_configured` |
| `test_approver_entities_built_when_notify_owner_true` | **Update** | Assert `len(entities) == 7` (2 reviewers + 5 admins) |
| `test_no_approver_entities_when_notify_owner_false` | **Rename** | `test_no_mention_entities_when_notify_owner_false` (logic unchanged) |

#### New Tests to Add:

| New Test | Description |
|----------|-------------|
| `test_build_reviewer_section_contains_please_approve` | Assert text contains "✅ Please Approve:" |
| `test_build_admin_section_contains_please_merge` | Assert text contains "🔀 Please Merge After Approved:" |
| `test_success_card_body_has_reviewer_and_admin_sections` | Assert card body contains both footer TextBlocks |
| `test_mention_entities_includes_both_reviewers_and_admins` | Assert entity list contains all 7 entries |

### 8.3 `tests/test_tanzu_renewal_notification_model.py`

**No changes required.** Pydantic models are unaffected by this refinement.

---

## 9. Cross-Cutting Concerns

### 9.1 Cache Strategy
**No changes.** This feature does not involve cacheable data.

### 9.2 Logging Strategy
**No changes.** Existing `logger.info` / `logger.exception` calls in the service remain adequate. The new `_build_reviewer_section` and `_build_admin_section` methods are pure builders and don't need logging.

### 9.3 Resilience Strategy
**No changes.** Retry and circuit breaker are handled by `TeamsBaseService.post_adaptive_card()` and are unaffected by card content changes.

### 9.4 Configuration Strategy
**Already applied.** The YAML config has been updated. The dataclass and loader need updating as specified in Section 4.

---

## 10. Risk Assessment

| Risk | Severity | Mitigation |
|------|----------|------------|
| `should_tag_approvers()` referenced elsewhere | Low | Grep codebase for all call sites; only the service file uses it |
| Config key `approver` still referenced in loader | Medium | Must update `load_tanzu_notification_config()` to read `reviewer` and `admin` |
| Entity count mismatch (tests expect 3, now 7) | Low | Update `_make_config()` helper and entity count assertions |
| Debug playground uses service directly | Low | No code changes needed; playground will pick up new config |

---

## 11. Implementation Order

1. **Update `tanzu_notification_config.py`** — dataclass fields + loader (smallest, most foundational change)
2. **Update `tanzu_helper_renew_notification_service.py`** — remove old methods, add new methods, update callers
3. **Update `test_tanzu_notification_config.py`** — rename/add tests for config
4. **Update `test_tanzu_helper_notification_service.py`** — rename/add tests for service
5. **Run full test suite** to verify no regressions
6. **Run debug playground** to visually verify card layout in Teams (manually verification)
7. **Update** Update documentation to reflect the changes. (TANZU_HELPER_RENEW_NOTIFICATION_README.md)

---

## 12. Verification Plan

| Step | Method | Expected Result |
|------|--------|-----------------|
| Unit tests pass | `pytest qm_app/services/teams_service/tests/ -v` | All green |
| Config loads correctly | `load_tanzu_notification_config()` returns `reviewers=[2]`, `admins=[5]` | Fields populated |
| Card renders in Teams | Run `debug_playground_tanzu_notify.py` | Two footer sections visible |
| @mentions work | Set `notify_owner: true` in YAML | All 7 users get @mentioned |
| Plain text mode | Set `notify_owner: false` in YAML | Names shown without @mention |

---

## Related Documentation

- [Current Implementation README](./TANZU_HELPER_RENEW_NOTIFICATION_README.md)
- [Original TDD Plan](./TANZU_HELPER_RENEW_NOTIFICATION_TDD_PLAN.md)
- [Teams Base Service](./TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md)
