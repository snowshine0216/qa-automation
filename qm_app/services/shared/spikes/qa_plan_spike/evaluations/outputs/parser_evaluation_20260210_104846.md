# QA Agent Parser - Evaluation Report

**Generated**: 2026-02-10T10:48:16.499556
**Model**: `azure/5.1`
**Execution Time**: 30.24s

## Executive Summary

- **Total Test Cases**: 20
- **Passed**: 20 ✅
- **Failed**: 0 ❌
- **Accuracy**: 100.0%

## Overall Metrics by Field

| Field | Precision | Recall | F1 Score | TP | FP | FN |
|-------|-----------|--------|----------|----|----|-----|
| **confluence_links** | 1.000 | 1.000 | 1.000 | 8 | 0 | 0 |
| **github_prs** | 1.000 | 1.000 | 1.000 | 14 | 0 | 0 |
| **jira_issue_keys** | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |

## Detailed Metrics

### confluence_links

- **Precision**: 1.000 (8 correct out of 8 predicted)
- **Recall**: 1.000 (8 found out of 8 expected)
- **F1 Score**: 1.000

### github_prs

- **Precision**: 1.000 (14 correct out of 14 predicted)
- **Recall**: 1.000 (14 found out of 14 expected)
- **F1 Score**: 1.000

### jira_issue_keys

- **Precision**: 1.000 (20 correct out of 20 predicted)
- **Recall**: 1.000 (20 found out of 20 expected)
- **F1 Score**: 1.000

## Test Case Results

### ✅ Passed Tests (20)

- **full_input_all_types**: Full input containing Confluence link, GitHub PR, and JIRA keys
- **confluence_display_format**: Confluence URL using /display/ path format
- **confluence_atlassian_net**: Confluence URL on atlassian.net domain
- **github_pr_full_url**: GitHub PR as full URL
- **github_pr_short_form**: GitHub PR in owner/repo#number short form
- **github_pr_with_prefix_text**: GitHub PR short form preceded by 'PR:' label
- **multiple_github_prs**: Multiple GitHub PR references in one input
- **jira_single_key**: Single JIRA issue key
- **jira_multiple_keys**: Multiple JIRA issue keys with different project prefixes
- **empty_input**: Empty string — no references
- **no_references**: Natural language with no extractable references
- **duplicate_references**: Same reference appears multiple times — should be deduplicated
- **github_url_and_short_same_pr**: Same PR referenced as full URL and short form — deduplicated
- **mixed_with_noise**: References mixed with irrelevant URLs and text
- **multiline_input**: Input spread across multiple lines
- **confluence_with_trailing_punctuation**: Confluence URL followed by punctuation (comma, period)
- **jira_key_not_in_url**: JIRA key should not be extracted from inside a URL path
- **real_world_complex**: Realistic complex input mimicking actual user request
- **only_jira_with_prose**: Just JIRA keys embedded in conversational text
- **github_pr_in_parentheses**: GitHub PR reference inside parentheses

## Appendix: All Test Case Details

### 1. full_input_all_types ✅ PASS

**Description**: Full input containing Confluence link, GitHub PR, and JIRA keys

**Expected**:
- Confluence Links: `['https://confluence.example.com/wiki/spaces/PROJ/pages/12345/Feature+Design']`
- GitHub PRs: `['microstrategy/web-dossier#4567']`
- JIRA Keys: `['BCIN-7044', 'BCIN-6518']`

**Actual**:
- Confluence Links: `['https://confluence.example.com/wiki/spaces/PROJ/pages/12345/Feature+Design']`
- GitHub PRs: `['microstrategy/web-dossier#4567']`
- JIRA Keys: `['BCIN-6518', 'BCIN-7044']`

### 2. confluence_display_format ✅ PASS

**Description**: Confluence URL using /display/ path format

**Expected**:
- Confluence Links: `['https://confluence.example.com/display/PROJ/Content+Group+Editor+Redesign']`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `['https://confluence.example.com/display/PROJ/Content+Group+Editor+Redesign']`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

### 3. confluence_atlassian_net ✅ PASS

**Description**: Confluence URL on atlassian.net domain

**Expected**:
- Confluence Links: `['https://myteam.atlassian.net/wiki/spaces/ENG/pages/98765/API+Redesign+Spec']`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `['https://myteam.atlassian.net/wiki/spaces/ENG/pages/98765/API+Redesign+Spec']`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

### 4. github_pr_full_url ✅ PASS

**Description**: GitHub PR as full URL

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#4567']`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#4567']`
- JIRA Keys: `[]`

### 5. github_pr_short_form ✅ PASS

**Description**: GitHub PR in owner/repo#number short form

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#4567']`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#4567']`
- JIRA Keys: `[]`

### 6. github_pr_with_prefix_text ✅ PASS

**Description**: GitHub PR short form preceded by 'PR:' label

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#789']`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#789']`
- JIRA Keys: `[]`

### 7. multiple_github_prs ✅ PASS

**Description**: Multiple GitHub PR references in one input

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/mstr-react#200', 'microstrategy/web-dossier#100', 'acme/backend#300']`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `['acme/backend#300', 'microstrategy/mstr-react#200', 'microstrategy/web-dossier#100']`
- JIRA Keys: `[]`

### 8. jira_single_key ✅ PASS

**Description**: Single JIRA issue key

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `['BCIN-7044']`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `['BCIN-7044']`

### 9. jira_multiple_keys ✅ PASS

**Description**: Multiple JIRA issue keys with different project prefixes

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `['BCIN-7044', 'BCIN-6518', 'DE-12345', 'PROJ-999']`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `['BCIN-6518', 'BCIN-7044', 'DE-12345', 'PROJ-999']`

### 10. empty_input ✅ PASS

**Description**: Empty string — no references

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

### 11. no_references ✅ PASS

**Description**: Natural language with no extractable references

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

### 12. duplicate_references ✅ PASS

**Description**: Same reference appears multiple times — should be deduplicated

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#100']`
- JIRA Keys: `['BCIN-7044']`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#100']`
- JIRA Keys: `['BCIN-7044']`

### 13. github_url_and_short_same_pr ✅ PASS

**Description**: Same PR referenced as full URL and short form — deduplicated

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `['owner/repo#42']`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `['owner/repo#42']`
- JIRA Keys: `[]`

### 14. mixed_with_noise ✅ PASS

**Description**: References mixed with irrelevant URLs and text

**Expected**:
- Confluence Links: `['https://confluence.example.com/display/TEAM/Design+Doc']`
- GitHub PRs: `['org/repo#55']`
- JIRA Keys: `['FEAT-101']`

**Actual**:
- Confluence Links: `['https://confluence.example.com/display/TEAM/Design+Doc']`
- GitHub PRs: `['org/repo#55']`
- JIRA Keys: `['FEAT-101']`

### 15. multiline_input ✅ PASS

**Description**: Input spread across multiple lines

**Expected**:
- Confluence Links: `['https://confluence.example.com/display/ENG/New+Feature']`
- GitHub PRs: `['microstrategy/web-dossier#789']`
- JIRA Keys: `['BCIN-1234', 'BCIN-5678']`

**Actual**:
- Confluence Links: `['https://confluence.example.com/display/ENG/New+Feature']`
- GitHub PRs: `['microstrategy/web-dossier#789']`
- JIRA Keys: `['BCIN-1234', 'BCIN-5678']`

### 16. confluence_with_trailing_punctuation ✅ PASS

**Description**: Confluence URL followed by punctuation (comma, period)

**Expected**:
- Confluence Links: `['https://confluence.example.com/display/PROJ/Feature', 'https://confluence.example.com/wiki/spaces/PROJ/pages/111/Other']`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `['https://confluence.example.com/display/PROJ/Feature', 'https://confluence.example.com/wiki/spaces/PROJ/pages/111/Other']`
- GitHub PRs: `[]`
- JIRA Keys: `[]`

### 17. jira_key_not_in_url ✅ PASS

**Description**: JIRA key should not be extracted from inside a URL path

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `['BCIN-1111']`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `['BCIN-1111']`

### 18. real_world_complex ✅ PASS

**Description**: Realistic complex input mimicking actual user request

**Expected**:
- Confluence Links: `['https://confluence.example.com/wiki/spaces/WEBARCH/pages/54321/Content+Group+Editor+Redesign+V2']`
- GitHub PRs: `['microstrategy/mstr-react#890', 'microstrategy/web-dossier#4567']`
- JIRA Keys: `['BCIN-7044', 'BCIN-7045', 'BCIN-7046', 'BCIN-7047', 'DE-5555']`

**Actual**:
- Confluence Links: `['https://confluence.example.com/wiki/spaces/WEBARCH/pages/54321/Content+Group+Editor+Redesign+V2']`
- GitHub PRs: `['microstrategy/mstr-react#890', 'microstrategy/web-dossier#4567']`
- JIRA Keys: `['BCIN-7044', 'BCIN-7045', 'BCIN-7046', 'BCIN-7047', 'DE-5555']`

### 19. only_jira_with_prose ✅ PASS

**Description**: Just JIRA keys embedded in conversational text

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `['BCIN-7044', 'BCIN-7000', 'DE-100']`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `[]`
- JIRA Keys: `['BCIN-7000', 'BCIN-7044', 'DE-100']`

### 20. github_pr_in_parentheses ✅ PASS

**Description**: GitHub PR reference inside parentheses

**Expected**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#321']`
- JIRA Keys: `[]`

**Actual**:
- Confluence Links: `[]`
- GitHub PRs: `['microstrategy/web-dossier#321']`
- JIRA Keys: `[]`
