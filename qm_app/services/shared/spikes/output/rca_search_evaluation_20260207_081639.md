# RCA Search Verification & Evaluation Report (Metrics Only)

**Generated:** 2026-02-07 08:16:39
**Total Test Cases:** 45

## Overall Messages

Evaluated 45 test cases.
Overall Metrics (Average across all 135 variants):
  - Precision: 22.20%
  - Recall:    93.70%
  - MRR:       0.9062

## Metrics by Alpha

| Alpha | Precision | Recall | MRR |
|-------|-----------|--------|-----|
| 0.3 | 22.30% | 92.22% | 0.8815 |
| 0.5 | 22.53% | 94.44% | 0.9185 |
| 0.7 | 21.77% | 94.44% | 0.9185 |

---

## Test Case Details

### Test Case #1
**Query:** `I am creating a QA plan for the upcoming release. Which critical stability areas in the Engine and Export workflow require the most regression testing?`
**Expected Issues:** BCEN-4346, BCEN-4303, BCVE-5836

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 50.00% | 100.00% | 1.0000 | BCEN-4303, BCEN-4346, BCEN-4323, BCFR-3351, BCVE-5836, BCVE-5784 |
| hybrid | relative_score | 0.5 | 50.00% | 100.00% | 1.0000 | BCEN-4303, BCEN-4346, BCEN-4323, BCVE-5836, BCVE-5784, BCFR-3351 |
| hybrid | relative_score | 0.7 | 50.00% | 100.00% | 1.0000 | BCEN-4303, BCEN-4346, BCEN-4323, BCVE-5836, BCVE-5784, BCVE-6403 |

---

### Test Case #2
**Query:** `We are releasing new features for Modern Grid. What are the key risk areas and common failure patterns I should focus on?`
**Expected Issues:** BCVE-5836, BCIN-6594

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 25.00% | 100.00% | 1.0000 | BCIN-6594, BCIN-6577, BCIN-6560, BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613 |
| hybrid | relative_score | 0.5 | 25.00% | 100.00% | 1.0000 | BCIN-6594, BCIN-6577, BCIN-6560, BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613 |
| hybrid | relative_score | 0.7 | 25.00% | 100.00% | 1.0000 | BCIN-6594, BCIN-6577, BCIN-6560, BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613 |

---

### Test Case #3
**Query:** `I need to design test cases for Workstation Editors. What are the historical pain points and complex scenarios that often break?`
**Expected Issues:** BCIN-6567, BCIN-6653

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 33.33% | 100.00% | 0.5000 | BCED-4204, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCDA-7958 |
| hybrid | relative_score | 0.5 | 33.33% | 100.00% | 1.0000 | BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCED-4204, BCDA-7958 |
| hybrid | relative_score | 0.7 | 33.33% | 100.00% | 1.0000 | BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCED-4204, BCDA-7958 |

---

### Test Case #4
**Query:** `We are updating our client-side embedding libraries and third-party integrations. What regressions should we watch out for?`
**Expected Issues:** BCED-4471, BCED-3620

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 40.00% | 100.00% | 1.0000 | BCED-3620, BCED-3437, BCED-4471, BCED-4104, BCDA-7958 |
| hybrid | relative_score | 0.5 | 40.00% | 100.00% | 1.0000 | BCED-3620, BCED-3437, BCED-4471, BCED-4104, BCDA-7958 |
| hybrid | relative_score | 0.7 | 40.00% | 100.00% | 1.0000 | BCED-3620, BCED-3437, BCED-4471, BCED-4104, BCDA-7958 |

---

### Test Case #5
**Query:** `What are the common UI/UX inconsistencies we encounter in Dashboard displays that would justify investing in visual regression automation?`
**Expected Issues:** BCIN-6594, BCVE-4222

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 16.67% | 50.00% | 1.0000 | BCIN-6594, BCIN-6577, BCIN-6560, BCED-3586, BCFR-3267, BCFR-3253 |
| hybrid | relative_score | 0.5 | 16.67% | 50.00% | 1.0000 | BCIN-6594, BCIN-6577, BCIN-6560, BCED-3586, BCFR-3267, BCFR-3253 |
| hybrid | relative_score | 0.7 | 16.67% | 50.00% | 1.0000 | BCIN-6594, BCIN-6577, BCIN-6560, BCED-3586, BCFR-3267, BCFR-3253 |

---

### Test Case #6
**Query:** `We are introducing a dynamic color palette system for Dashboards. What are the known stability risks regarding theme application found in previous releases?`
**Expected Issues:** BCEN-4303, BCEN-4346, BCEN-4323

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 60.00% | 100.00% | 1.0000 | BCEN-4303, BCEN-4346, BCEN-4323, BCVE-6403, BCFR-3143 |
| hybrid | relative_score | 0.5 | 60.00% | 100.00% | 1.0000 | BCEN-4303, BCEN-4346, BCEN-4323, BCVE-6403, BCED-3586 |
| hybrid | relative_score | 0.7 | 42.86% | 100.00% | 1.0000 | BCEN-4303, BCEN-4346, BCEN-4323, BCED-3586, BCIN-6594, BCIN-6577, BCIN-6560 |

---

### Test Case #7
**Query:** `I am creating the test plan for the new 'High-Fidelity PDF Export' feature. What are the critical regression areas for font and emojis?`
**Expected Issues:** BCVE-5679, BCVE-6326

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 22.22% | 100.00% | 1.0000 | BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160, BCVE-5633, BCVE-5619, BCVE-5613, BCVE-5836, BCVE-5784 |
| hybrid | relative_score | 0.5 | 22.22% | 100.00% | 1.0000 | BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160, BCVE-5633, BCVE-5619, BCVE-5613, BCVE-5836, BCVE-5784 |
| hybrid | relative_score | 0.7 | 22.22% | 100.00% | 1.0000 | BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160, BCVE-5633, BCVE-5619, BCVE-5613, BCVE-5836, BCVE-5784 |

---

### Test Case #8
**Query:** `We are preparing to release the 'Next-Gen Modern Grid' visualization. What are the historical quality hotspots I should cover in the QA plan regarding layout?`
**Expected Issues:** BCIN-6594, BCIN-6577

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 25.00% | 100.00% | 1.0000 | BCIN-6594, BCIN-6577, BCIN-6560, BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613 |
| hybrid | relative_score | 0.5 | 25.00% | 100.00% | 1.0000 | BCIN-6594, BCIN-6577, BCIN-6560, BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613 |
| hybrid | relative_score | 0.7 | 25.00% | 100.00% | 1.0000 | BCIN-6594, BCIN-6577, BCIN-6560, BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613 |

---

### Test Case #9
**Query:** `I need to scope regression for the 'Embedding SDK 2.0' release. particularly around dialog handling. What have been the common failure points?`
**Expected Issues:** BCED-4471, BCED-4104

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 33.33% | 100.00% | 1.0000 | BCED-4471, BCED-4104, BCED-3620, BCED-3437, BCIN-6921, BCIN-6574 |
| hybrid | relative_score | 0.5 | 33.33% | 100.00% | 1.0000 | BCED-4471, BCED-4104, BCED-3620, BCED-3437, BCIN-6921, BCIN-6574 |
| hybrid | relative_score | 0.7 | 33.33% | 100.00% | 1.0000 | BCED-4471, BCED-4104, BCED-3620, BCED-3437, BCIN-6921, BCIN-6574 |

---

### Test Case #10
**Query:** `We are enhancing the Workstation Report Editor with new filter capabilities. What existing defects regarding filtering should we verify to prevent regression?`
**Expected Issues:** BCIN-6653, BCIN-6567

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 33.33% | 100.00% | 1.0000 | BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCIN-6535, BCDA-7958 |
| hybrid | relative_score | 0.5 | 33.33% | 100.00% | 1.0000 | BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCIN-6535, BCDA-7958 |
| hybrid | relative_score | 0.7 | 33.33% | 100.00% | 1.0000 | BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCDA-7958, BCIN-6535 |

---

### Test Case #11
**Query:** `The new 'Smart Error' initiative aims to improve Library error messages. What specific error mapping gaps should we target?`
**Expected Issues:** BCIN-6921, BCIN-6574

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 33.33% | 100.00% | 1.0000 | BCIN-6921, BCIN-6574, BCED-4471, BCED-4104, BCIN-5873, BCDA-6713 |
| hybrid | relative_score | 0.5 | 25.00% | 100.00% | 1.0000 | BCIN-6921, BCIN-6574, BCED-4471, BCED-4104, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |
| hybrid | relative_score | 0.7 | 25.00% | 100.00% | 1.0000 | BCIN-6921, BCIN-6574, BCED-4471, BCED-4104, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |

---

### Test Case #12
**Query:** `We are optimizing the 'Load Pages on Demand' engine. What are the key scenarios involving 'No Data' that historically cause issues?`
**Expected Issues:** BCFR-3267, BCFR-3253

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 33.33% | 100.00% | 1.0000 | BCFR-3267, BCFR-3253, BCEN-4303, BCEN-4346, BCEN-4323, BCFR-3351 |
| hybrid | relative_score | 0.5 | 33.33% | 100.00% | 1.0000 | BCFR-3267, BCFR-3253, BCFR-3143, BCEN-4303, BCEN-4346, BCEN-4323 |
| hybrid | relative_score | 0.7 | 33.33% | 100.00% | 1.0000 | BCFR-3267, BCFR-3253, BCFR-3143, BCEN-4303, BCEN-4346, BCEN-4323 |

---

### Test Case #13
**Query:** `Planning the 'Excel Export 2.0' feature. What are the stability risks associated with 'FitToContent' and iterator usage?`
**Expected Issues:** BCVE-5836, BCVE-5784

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 22.22% | 100.00% | 1.0000 | BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613, BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160 |
| hybrid | relative_score | 0.5 | 22.22% | 100.00% | 1.0000 | BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613, BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160 |
| hybrid | relative_score | 0.7 | 22.22% | 100.00% | 1.0000 | BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613, BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160 |

---

### Test Case #14
**Query:** `We are increasing the concurrency limit for the Job Engine. What thread-safety and cancellation issues should we include in our stress tests?`
**Expected Issues:** BCFR-3351

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 20.00% | 100.00% | 1.0000 | BCFR-3351, BCEN-4303, BCEN-4346, BCEN-4323, BCEN-4825 |
| hybrid | relative_score | 0.5 | 20.00% | 100.00% | 1.0000 | BCFR-3351, BCEN-4825, BCEN-4303, BCEN-4346, BCEN-4323 |
| hybrid | relative_score | 0.7 | 33.33% | 100.00% | 1.0000 | BCFR-3351, BCEN-4825, BCIN-6535 |

---

### Test Case #15
**Query:** `I am designing the test strategy for the 'Mobile Library iOS Update'. What visual regressions in charts and grids are specific to mobile devices?`
**Expected Issues:** BCIN-5873, BCDA-6713

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 33.33% | 100.00% | 1.0000 | BCIN-5873, BCDA-6713, BCED-4204, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.5 | 33.33% | 100.00% | 1.0000 | BCIN-5873, BCDA-6713, BCIN-6594, BCIN-6577, BCIN-6560, BCED-4204 |
| hybrid | relative_score | 0.7 | 28.57% | 100.00% | 1.0000 | BCIN-5873, BCDA-6713, BCIN-6594, BCIN-6577, BCIN-6560, BCED-3620, BCED-3437 |

---

### Test Case #16
**Query:** `We are rolling out 'WCAG 2.1 Compliance' for Dashboards. Which contrast and ARIA semantic issues have been reported recently?`
**Expected Issues:** BCDA-6848, BCVE-5254

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 28.57% | 100.00% | 1.0000 | BCDA-6848, BCVE-5254, BCED-3869, BCIN-6594, BCIN-6577, BCIN-6560, BCFR-3143 |
| hybrid | relative_score | 0.5 | 28.57% | 100.00% | 1.0000 | BCDA-6848, BCVE-5254, BCED-3869, BCIN-6594, BCIN-6577, BCIN-6560, BCED-3586 |
| hybrid | relative_score | 0.7 | 28.57% | 100.00% | 1.0000 | BCDA-6848, BCVE-5254, BCED-3869, BCIN-6594, BCIN-6577, BCIN-6560, BCED-3586 |

---

### Test Case #17
**Query:** `We are hardening the 'Share Link' entry point. What security validation vectors regarding domains and URLs should we test?`
**Expected Issues:** BCDA-6855

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 25.00% | 100.00% | 1.0000 | BCDA-6855, BCED-4204, BCED-3620, BCED-3437 |
| hybrid | relative_score | 0.5 | 25.00% | 100.00% | 1.0000 | BCDA-6855, BCED-4204, BCED-3620, BCED-3437 |
| hybrid | relative_score | 0.7 | 25.00% | 100.00% | 1.0000 | BCDA-6855, BCED-3620, BCED-3437, BCED-4204 |

---

### Test Case #18
**Query:** `Refactoring the 'Project Creation Wizard'. What are the concurrency and locking risks we need to mitigate?`
**Expected Issues:** BCEN-4825

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 14.29% | 100.00% | 1.0000 | BCEN-4825, BCED-4471, BCED-4104, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |
| hybrid | relative_score | 0.5 | 14.29% | 100.00% | 1.0000 | BCEN-4825, BCED-4471, BCED-4104, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |
| hybrid | relative_score | 0.7 | 14.29% | 100.00% | 1.0000 | BCEN-4825, BCED-4471, BCED-4104, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |

---

### Test Case #19
**Query:** `We are enabling 'Progressive Search' on SuperCubes. What performance and filtering milestones should be in the QA plan?`
**Expected Issues:** BCDA-7450

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 33.33% | 100.00% | 1.0000 | BCDA-7450, BCFR-3143, BCIN-6535 |
| hybrid | relative_score | 0.5 | 33.33% | 100.00% | 1.0000 | BCDA-7450, BCFR-3143, BCIN-6535 |
| hybrid | relative_score | 0.7 | 16.67% | 100.00% | 1.0000 | BCDA-7450, BCFR-3143, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |

---

### Test Case #20
**Query:** `We are refreshing the 'Library Navigation UI'. What are the key regression areas for Menus and TOC behavior?`
**Expected Issues:** BCVE-4222, BCDA-6709

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 0.00% | 0.00% | 0.0000 | BCIN-5873, BCDA-6713, BCIN-6921, BCIN-6574, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |
| hybrid | relative_score | 0.5 | 0.00% | 0.00% | 0.0000 | BCIN-5873, BCDA-6713, BCIN-6921, BCIN-6574, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |
| hybrid | relative_score | 0.7 | 0.00% | 0.00% | 0.0000 | BCIN-5873, BCDA-6713, BCDA-6848, BCVE-5254, BCED-3869, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |

---

### Test Case #21
**Query:** `I am testing the new 'Metric Editor Tokens'. What edge cases regarding ignore-filtering flags should I verify?`
**Expected Issues:** BCED-2018

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 0.00% | 0.00% | 0.0000 | BCIN-6535, BCDA-7958, BCED-3586 |
| hybrid | relative_score | 0.5 | 20.00% | 100.00% | 1.0000 | BCED-2018, BCIN-6501, BCDA-6713, BCDA-7958, BCIN-6535 |
| hybrid | relative_score | 0.7 | 20.00% | 100.00% | 1.0000 | BCED-2018, BCIN-6501, BCDA-6713, BCDA-7958, BCED-3586 |

---

### Test Case #22
**Query:** `We are updating the 'Strategy Workstation' Formula Engine. What are the validation rules for ApplyComparison that need testing?`
**Expected Issues:** BCED-4204

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 12.50% | 100.00% | 1.0000 | BCED-4204, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCED-2018, BCIN-6501, BCDA-6713 |
| hybrid | relative_score | 0.5 | 12.50% | 100.00% | 1.0000 | BCED-4204, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCED-2018, BCIN-6501, BCDA-6713 |
| hybrid | relative_score | 0.7 | 12.50% | 100.00% | 1.0000 | BCED-4204, BCED-2018, BCIN-6501, BCDA-6713, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |

---

### Test Case #23
**Query:** `Performance tuning for 'Auto Dashboards'. What incremental rendering metrics should be tracked in the QA plan?`
**Expected Issues:** BCFR-3143

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 20.00% | 100.00% | 1.0000 | BCFR-3143, BCIN-6535, BCED-2018, BCIN-6501, BCDA-6713 |
| hybrid | relative_score | 0.5 | 20.00% | 100.00% | 1.0000 | BCFR-3143, BCIN-6535, BCED-2018, BCIN-6501, BCDA-6713 |
| hybrid | relative_score | 0.7 | 16.67% | 100.00% | 1.0000 | BCFR-3143, BCFR-3267, BCFR-3253, BCIN-6594, BCIN-6577, BCIN-6560 |

---

### Test Case #24
**Query:** `We are improving 'Freeform Layout' rendering. What are the crash risks associated with hidden objects?`
**Expected Issues:** BCVE-6403

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 25.00% | 100.00% | 1.0000 | BCVE-6403, BCED-3620, BCED-3437, BCFR-3143 |
| hybrid | relative_score | 0.5 | 14.29% | 100.00% | 1.0000 | BCVE-6403, BCED-3620, BCED-3437, BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160 |
| hybrid | relative_score | 0.7 | 14.29% | 100.00% | 1.0000 | BCVE-6403, BCIN-6594, BCIN-6577, BCIN-6560, BCEN-4303, BCEN-4346, BCEN-4323 |

---

### Test Case #25
**Query:** `Testing 'Legacy Dashboard Editor' compatibility mode. What are the server version checks required for selectors?`
**Expected Issues:** BCDA-7958

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 20.00% | 100.00% | 1.0000 | BCDA-7958, BCED-3586, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.5 | 20.00% | 100.00% | 1.0000 | BCDA-7958, BCED-3586, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.7 | 20.00% | 100.00% | 1.0000 | BCDA-7958, BCED-3586, BCIN-6594, BCIN-6577, BCIN-6560 |

---

### Test Case #26
**Query:** `I am testing the new 'Silent ApplyFilters' ability in the Embedding SDK. How should I verify the dialog behavior when the result is not ready?`
**Expected Issues:** BCED-4471

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 16.67% | 100.00% | 1.0000 | BCED-4471, BCED-4104, BCED-3620, BCED-3437, BCIN-6921, BCIN-6574 |
| hybrid | relative_score | 0.5 | 16.67% | 100.00% | 1.0000 | BCED-4471, BCED-4104, BCED-3620, BCED-3437, BCIN-6921, BCIN-6574 |
| hybrid | relative_score | 0.7 | 16.67% | 100.00% | 1.0000 | BCED-4471, BCED-4104, BCED-3620, BCED-3437, BCIN-6921, BCIN-6574 |

---

### Test Case #27
**Query:** `I'm verifying the input handling for the new 'Smart Filter' in Workstation. What are the edge cases for text input and pasting into 'In List' filters?`
**Expected Issues:** BCIN-6653

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 16.67% | 100.00% | 1.0000 | BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCED-4204, BCDA-7450 |
| hybrid | relative_score | 0.5 | 14.29% | 100.00% | 1.0000 | BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCED-4204, BCED-4471, BCED-4104 |
| hybrid | relative_score | 0.7 | 14.29% | 100.00% | 1.0000 | BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCED-4471, BCED-4104, BCED-4204 |

---

### Test Case #28
**Query:** `I am testing the 'Fail-Safe' Library Error Display. How should I verify the dialog content when the error 'details' property is missing?`
**Expected Issues:** BCIN-6921

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 16.67% | 100.00% | 1.0000 | BCIN-6921, BCIN-6574, BCED-4471, BCED-4104, BCIN-5873, BCDA-6713 |
| hybrid | relative_score | 0.5 | 16.67% | 100.00% | 1.0000 | BCIN-6921, BCIN-6574, BCED-4471, BCED-4104, BCIN-5873, BCDA-6713 |
| hybrid | relative_score | 0.7 | 16.67% | 100.00% | 1.0000 | BCIN-6921, BCIN-6574, BCED-4471, BCED-4104, BCIN-5873, BCDA-6713 |

---

### Test Case #29
**Query:** `Validating the 'Custom No-Data Message' feature. How does it interact with 'Load Pages on Demand' when switching chapters?`
**Expected Issues:** BCFR-3267

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 20.00% | 100.00% | 1.0000 | BCFR-3267, BCFR-3253, BCIN-6921, BCIN-6574, BCFR-3143 |
| hybrid | relative_score | 0.5 | 20.00% | 100.00% | 1.0000 | BCFR-3267, BCFR-3253, BCIN-6921, BCIN-6574, BCFR-3143 |
| hybrid | relative_score | 0.7 | 20.00% | 100.00% | 1.0000 | BCFR-3267, BCFR-3253, BCIN-6921, BCIN-6574, BCFR-3143 |

---

### Test Case #30
**Query:** `I am executing stress tests for 'Dashboard Themes'. How can I reproduce the crash involving NULL pointer exceptions in the palette logic?`
**Expected Issues:** BCEN-4303

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 14.29% | 100.00% | 1.0000 | BCEN-4303, BCEN-4346, BCEN-4323, BCVE-6403, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.5 | 14.29% | 100.00% | 1.0000 | BCEN-4303, BCEN-4346, BCEN-4323, BCVE-6403, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.7 | 14.29% | 100.00% | 1.0000 | BCEN-4303, BCEN-4346, BCEN-4323, BCVE-6403, BCIN-6594, BCIN-6577, BCIN-6560 |

---

### Test Case #31
**Query:** `Testing 'Fit To Content' for Modern Grid Excel export. What are the specific grid configurations that trigger the iterator crash?`
**Expected Issues:** BCVE-5836

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 12.50% | 100.00% | 1.0000 | BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.5 | 12.50% | 100.00% | 1.0000 | BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.7 | 12.50% | 100.00% | 1.0000 | BCVE-5836, BCVE-5784, BCVE-5633, BCVE-5619, BCVE-5613, BCIN-6594, BCIN-6577, BCIN-6560 |

---

### Test Case #32
**Query:** `Verifying 'PDF Emoji Support'. What specific fonts or characters should I use to check for rendering fallbacks?`
**Expected Issues:** BCVE-6326

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 12.50% | 100.00% | 0.5000 | BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160, BCVE-5633, BCVE-5619, BCVE-5613, BCFR-3143 |
| hybrid | relative_score | 0.5 | 12.50% | 100.00% | 0.5000 | BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160, BCVE-5633, BCVE-5619, BCVE-5613, BCFR-3143 |
| hybrid | relative_score | 0.7 | 12.50% | 100.00% | 0.5000 | BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160, BCVE-5633, BCVE-5619, BCVE-5613, BCFR-3143 |

---

### Test Case #33
**Query:** `Testing 'Modern Grid Accessibility'. How do I verify the focus indicator contrast and borders meet the new requirements?`
**Expected Issues:** BCIN-6560

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 12.50% | 100.00% | 0.3333 | BCIN-6594, BCIN-6577, BCIN-6560, BCDA-6848, BCVE-5254, BCED-3869, BCVE-5836, BCVE-5784 |
| hybrid | relative_score | 0.5 | 11.11% | 100.00% | 0.3333 | BCIN-6594, BCIN-6577, BCIN-6560, BCDA-6848, BCVE-5254, BCED-3869, BCVE-5633, BCVE-5619, BCVE-5613 |
| hybrid | relative_score | 0.7 | 11.11% | 100.00% | 0.3333 | BCIN-6594, BCIN-6577, BCIN-6560, BCDA-6848, BCVE-5254, BCED-3869, BCVE-5633, BCVE-5619, BCVE-5613 |

---

### Test Case #34
**Query:** `I am testing the 'Legacy Selector' compatibility. What happens when I try to edit an Attribute Selector on an older server version?`
**Expected Issues:** BCDA-7958

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 14.29% | 100.00% | 1.0000 | BCDA-7958, BCEN-4303, BCEN-4346, BCEN-4323, BCED-2018, BCIN-6501, BCDA-6713 |
| hybrid | relative_score | 0.5 | 14.29% | 100.00% | 1.0000 | BCDA-7958, BCED-2018, BCIN-6501, BCDA-6713, BCEN-4303, BCEN-4346, BCEN-4323 |
| hybrid | relative_score | 0.7 | 14.29% | 100.00% | 1.0000 | BCDA-7958, BCED-2018, BCIN-6501, BCDA-6713, BCEN-4303, BCEN-4346, BCEN-4323 |

---

### Test Case #35
**Query:** `Testing 'ApplyComparison' in Strategy Workstation. How should the validation logic behave when I use 'lodash merge' on tokens?`
**Expected Issues:** BCED-4204

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 16.67% | 100.00% | 1.0000 | BCED-4204, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCDA-6855 |
| hybrid | relative_score | 0.5 | 12.50% | 100.00% | 1.0000 | BCED-4204, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892, BCED-2018, BCIN-6501, BCDA-6713 |
| hybrid | relative_score | 0.7 | 12.50% | 100.00% | 1.0000 | BCED-4204, BCED-2018, BCIN-6501, BCDA-6713, BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892 |

---

### Test Case #36
**Query:** `Verifying 'Incremental Rendering' for Auto Dashboards. How do I measure the document initialization time improvement?`
**Expected Issues:** BCFR-3143

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 12.50% | 100.00% | 1.0000 | BCFR-3143, BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.5 | 16.67% | 100.00% | 1.0000 | BCFR-3143, BCIN-6594, BCIN-6577, BCIN-6560, BCFR-3267, BCFR-3253 |
| hybrid | relative_score | 0.7 | 16.67% | 100.00% | 1.0000 | BCFR-3143, BCFR-3267, BCFR-3253, BCIN-6594, BCIN-6577, BCIN-6560 |

---

### Test Case #37
**Query:** `Testing 'Job Cancellation' stability. What is the procedure to verify that canceled instances are not reused?`
**Expected Issues:** BCFR-3351

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 20.00% | 100.00% | 1.0000 | BCFR-3351, BCEN-4303, BCEN-4346, BCEN-4323, BCVE-6403 |
| hybrid | relative_score | 0.5 | 20.00% | 100.00% | 1.0000 | BCFR-3351, BCEN-4303, BCEN-4346, BCEN-4323, BCVE-6403 |
| hybrid | relative_score | 0.7 | 33.33% | 100.00% | 1.0000 | BCFR-3351, BCEN-4825, BCVE-6403 |

---

### Test Case #38
**Query:** `I am testing 'Freeform Layout' rendering. What zero-width object configuration should I create to stress test the export engine?`
**Expected Issues:** BCVE-6403

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 12.50% | 100.00% | 1.0000 | BCVE-6403, BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160, BCVE-5633, BCVE-5619, BCVE-5613 |
| hybrid | relative_score | 0.5 | 12.50% | 100.00% | 1.0000 | BCVE-6403, BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160, BCVE-5633, BCVE-5619, BCVE-5613 |
| hybrid | relative_score | 0.7 | 12.50% | 100.00% | 1.0000 | BCVE-6403, BCVE-5633, BCVE-5619, BCVE-5613, BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160 |

---

### Test Case #39
**Query:** `Testing 'Project Creation Locks'. How can I simulate the race condition between creation and risk assessment?`
**Expected Issues:** BCEN-4825

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 33.33% | 100.00% | 1.0000 | BCEN-4825, BCFR-3351, BCIN-6535 |
| hybrid | relative_score | 0.5 | 33.33% | 100.00% | 1.0000 | BCEN-4825, BCFR-3351, BCIN-6535 |
| hybrid | relative_score | 0.7 | 33.33% | 100.00% | 1.0000 | BCEN-4825, BCFR-3351, BCIN-6535 |

---

### Test Case #40
**Query:** `Validating 'Compound Grid Sorting' on iPad. Where should NULL values appear when sorting column sets?`
**Expected Issues:** BCDA-6713

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 14.29% | 100.00% | 0.3333 | BCED-2018, BCIN-6501, BCDA-6713, BCIN-5873, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.5 | 14.29% | 100.00% | 0.5000 | BCIN-5873, BCDA-6713, BCED-2018, BCIN-6501, BCIN-6594, BCIN-6577, BCIN-6560 |
| hybrid | relative_score | 0.7 | 14.29% | 100.00% | 0.5000 | BCIN-5873, BCDA-6713, BCED-2018, BCIN-6501, BCIN-6594, BCIN-6577, BCIN-6560 |

---

### Test Case #41
**Query:** `Testing 'Request Batching' in the Editor. How can I confirm that attribute requests are being grouped correctly?`
**Expected Issues:** BCIN-6535

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 33.33% | 100.00% | 1.0000 | BCIN-6535, BCDA-7958, BCED-3586 |
| hybrid | relative_score | 0.5 | 33.33% | 100.00% | 1.0000 | BCIN-6535, BCDA-7958, BCED-3586 |
| hybrid | relative_score | 0.7 | 20.00% | 100.00% | 1.0000 | BCIN-6535, BCDA-7958, BCED-2018, BCIN-6501, BCDA-6713 |

---

### Test Case #42
**Query:** `I am testing 'Metric Formatting' tokens. What is the expected behavior for the '{{!}}' token when aggregation is set to None?`
**Expected Issues:** BCED-2018

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 20.00% | 100.00% | 1.0000 | BCED-2018, BCIN-6501, BCDA-6713, BCED-4204, BCIN-5873 |
| hybrid | relative_score | 0.5 | 20.00% | 100.00% | 1.0000 | BCED-2018, BCIN-6501, BCDA-6713, BCED-4204, BCIN-5873 |
| hybrid | relative_score | 0.7 | 14.29% | 100.00% | 1.0000 | BCED-2018, BCIN-6501, BCDA-6713, BCED-4204, BCIN-6594, BCIN-6577, BCIN-6560 |

---

### Test Case #43
**Query:** `Testing 'Share Link Security'. What domains should I try to inject to verify the allowed origins validation?`
**Expected Issues:** BCDA-6855

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 25.00% | 100.00% | 1.0000 | BCDA-6855, BCED-4204, BCED-3620, BCED-3437 |
| hybrid | relative_score | 0.5 | 25.00% | 100.00% | 1.0000 | BCDA-6855, BCED-4204, BCED-3620, BCED-3437 |
| hybrid | relative_score | 0.7 | 25.00% | 100.00% | 1.0000 | BCDA-6855, BCED-3620, BCED-3437, BCED-4204 |

---

### Test Case #44
**Query:** `Running 'ScanMD' migration tests. How do I verify that misplaced dbtables are correctly moved to System Objects?`
**Expected Issues:** BCEN-3678

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 20.00% | 100.00% | 1.0000 | BCEN-3678, BCVE-6403, BCEN-4303, BCEN-4346, BCEN-4323 |
| hybrid | relative_score | 0.5 | 33.33% | 100.00% | 1.0000 | BCEN-3678, BCVE-6403, BCDA-7450 |
| hybrid | relative_score | 0.7 | 33.33% | 100.00% | 1.0000 | BCEN-3678, BCVE-6403, BCDA-7450 |

---

### Test Case #45
**Query:** `Testing 'Library Menu' interactions. How long should the three-dot menu remain visible after hover?`
**Expected Issues:** BCVE-4222

| Variant | Fusion | Alpha | P@10 | Recall | MRR | Found Issues |
|---------|--------|-------|------|--------|-----|--------------|
| hybrid | relative_score | 0.3 | 0.00% | 0.00% | 0.0000 | BCIN-6921, BCIN-6574, BCIN-5873, BCDA-6713, BCDA-6848, BCVE-5254, BCED-3869 |
| hybrid | relative_score | 0.5 | 0.00% | 0.00% | 0.0000 | BCIN-6921, BCIN-6574, BCIN-5873, BCDA-6713, BCDA-6848, BCVE-5254, BCED-3869 |
| hybrid | relative_score | 0.7 | 0.00% | 0.00% | 0.0000 | BCDA-6848, BCVE-5254, BCED-3869, BCIN-6921, BCIN-6574, BCIN-5873, BCDA-6713 |

---
