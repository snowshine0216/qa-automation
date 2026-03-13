# Customer Column Enhancement for Defect Table

## Overview

This document describes the enhancement to add a **Customer** column to the Teams notification defect table. The column will be inserted between the existing "Summary" and "Priority" columns.

**Issue Date**: 2026-01-09  
**Status**: Implemented  
**Priority**: Medium

---

## Current State

### Previous Table Structure (5 Columns)

The `_build_defect_table` method previously built a single row with 5 columns: Issue, Summary, Customer, Priority, Owner. This resulted in cramped text and poor readability on smaller screens or when content was long.

### New Stacked Layout (Option 1)

To improve readability and aesthetics, we have switched to a **Stacked Layout**. Each defect is now a self-contained block (Container) composed of two rows (ColumnSets).

#### Row 1 (Core Info)
| Column | Width | Description |
|--------|-------|-------------|
| Issue | Auto | Jira issue key as clickable link |
| Summary | Stretch | Truncated issue summary (max 100 chars) |
| Owner | Auto | Proposed owner (with optional @mention) |

#### Row 2 (Details)
| Column | Width | Description |
|--------|-------|-------------|
| Customer | 1 | **Customer:** [Customer Name] (Subtle small text) |
| Priority | 1 | **Priority:** [Emoji] [Level] (Subtle small text) |

**Total Width Ratio**: Distributed across two rows for better spacing.

---

## Changes Implemented

### 1. Service Implementation

**File**: `qm_app/services/teams_service/customer_defect_notification_service.py`

#### 1.1 Stacked Layout Logic
Replaced the single `ColumnSet` per defect with a `Container` holding two `ColumnSet` items:
- **Row 1**: Issue, Summary, Owner
- **Row 2**: Customer, Priority (with styling)

#### 1.2 Component Updates
- `DEFAULT_SUMMARY_MAX_LENGTH` increased to **100** (from 60) as the stacked layout provides more horizontal space for the summary.
- `_build_priority_text_block` updated to return a `TextBlock` builder (instead of a Dict) to support fluent chaining of `.small().subtle()`.
- Added labels ("Customer:", "Priority:") to the second row for clarity.

### 2. Test Updates

**File**: `qm_app/services/teams_service/tests/test_customer_defect_notification_service.py`

- Updated layout tests to verify `Container` structure instead of just `ColumnSet`.
- Updated verification logic to check for content in the correct rows (Owner in Row 1, Priority in Row 2).
- Added tests for edge cases (long summary, stacked layout structure).

---

### 4. Test Model Updates

#### 4.1 Sample Fixture Updates

**Location**: `sample_api_defect` fixture

Ensure all test fixtures include `affected_customers` field for comprehensive testing.

#### 4.2 Minimal Fixture Updates

**Location**: `sample_api_defect_minimal` fixture

**Consideration**: Add optional test for defect without `affected_customers` to verify fallback behavior (display "—" or empty).

---

## Card Layout Visual Preview

### Before Enhancement (Example)

```
┌─────────────────────────────────────────────────────────────────────┐
│ 🔔 Customer Defects Notification                                    │
│ Category: Unscheduled | Total: 3 defects | 2026-01-09               │
├────────┬────────────────────────────────┬──────────┬────────────────┤
│ Issue  │ Summary                        │ Priority │ Owner          │
├────────┼────────────────────────────────┼──────────┼────────────────┤
│ BCDA-1 │ Dashboard not loading when...  │ 🔴 High  │ Shuai, Xiong   │
└────────┴────────────────────────────────┴──────────┴────────────────┘
```

### After Enhancement (Stacked Layout)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 🔔 Customer Defects Notification                                            │
│ Category: Unscheduled | Total: 3 defects | 2026-01-09                       │
├─────────────────────────────────────────────────────────────────────────────┤
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ BCDA-1   Dashboard not loading when executing a...         Shuai, Xiong │ │
│ │ Customer: The Hartford - CS0997033                    Priority: 🔴 High │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ BCDA-2   Export fails with large dataset...               Lingping, Zhu │ │
│ │ Customer: thyssenkrupp Steel                          Priority: 🟡 Med  │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Implementation Checklist

### Phase 1: Service Updates
- [x] Implement stacked layout (Container with 2 rows)
- [x] Move Owner to Row 1
- [x] Move Priority to Row 2
- [x] Increase Summary max length to 100
- [x] Update `_build_priority_text_block` logic

### Phase 2: Test Updates
- [x] Update tests for stacked layout structure
- [x] Verify position of Owner (Row 1) and Priority (Row 2)
- [x] Verify Edge Cases

---

## Edge Cases to Handle

1. **Empty Customer Field**: Display "—" or empty cell when `affected_customers` is `None` or empty string
2. **Long Customer List**: Multiple customers may be comma-separated; layout should handle wrapping
3. **Unicode Characters**: Customer names may contain unicode (e.g., Chinese characters)
4. **Special Characters**: Customer names may contain special characters that need proper handling in Adaptive Cards

---

## Rollback Plan

If issues arise after deployment:
1. Revert to `_build_defect_table` previous implementation (single row ColumnSet)
2. Restore Summary column width settings
3. Revert test changes

The rollback is low-risk as no database or model changes are required.

---

## Related Files Reference

| File | Purpose |
|------|---------|
| `customer_defect_notification_service.py` | Main service implementation |
| `teams_defect_model.py` | Data model with `affected_customers` |
| `test_customer_defect_notification_service.py` | Service tests |
| `adaptive_card_elements.py` | ColumnSet/Column builders |

---

## See Also

- [TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md](./TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md)
- [MSTEAMS_ENTITIES_FIX.md](./MSTEAMS_ENTITIES_FIX.md)
- [POWER_AUTOMATE_MENTIONS_GUIDE.md](./POWER_AUTOMATE_MENTIONS_GUIDE.md)
