# RCA Categorization Report

**Generated**: 2026-02-06T08:10:55.442326

**Total Issues Analyzed**: 50

**Batches Processed**: 2 (max 5 concurrent)


## Batch 1

RunResult:
- Last agent: Agent(name="RCACategorizeAgent", ...)
- Final output (str):
    Below is the categorized summary.
    
    ---
    
    ### Embedding SDK - Native & Error / Confirm Handling  
    Issues: BCED-4471, BCED-4104  
    Why grouped: Both concern Native Embedding SDK workflows and dialog handling (applyFilters readiness and confirm vs error dialogs).
    
    **Common Pattern:** SDK lifecycle, dialogs, readiness  
    
    **QA Checkpoints (keywords):** ready-state; bookmark dossier; applyFilters; confirm vs error dialogs; version-compat  
    
    **Test Scenarios:**
    1. Native-embedded dossier from bookmark: call applyFilters at various timings; no “result not ready” errors.  
    2. Embedded delete/confirm flows: confirmation dialogs appear; error dialogs unaffected.  
    3. Cross-version (pre-25.11, 25.11+, 26.02+): SDK workflows and dialogs behave consistently.  
    4. Concurrent SDK calls (navigation + filters + prompts): state and dialogs stay correct.  
    5. Backend error responses: only error dialogs use error actions; confirm flows remain intact.
    
    ---
    
    ### Workstation / Library - Report Editing & Filters  
    Issues: BCIN-6653, BCIN-6567, BCIN-6968, BCIN-6892  
    Why grouped: All are Workstation/Library client issues around report editing, filters, and performance/timeouts.
    
    **Common Pattern:** filters, editor, performance  
    
    **QA Checkpoints (keywords):** manual filter input; Excel filter import; default data-load behavior; global search fetch; timeout/401  
    
    **Test Scenarios:**
    1. Workstation report editor: type/paste/IME input in “In List” filters; values persist and execute.  
    2. Import large Excel lists into filters with complex AND/OR; values populate correctly on first import.  
    3. Create from template: verify blank-vs-auto-data behavior across versions (pre- and post-25.12).  
    4. Edit users/projects/content groups with/without Global Search; no “Failed to update/timeout” and acceptable latency.  
    5. Repeat above on 24.12, 25.06, 25.12, 26.x to validate regression and env-specific fixes.
    
    ---
    
    ### Library - Error Mapping & Dialog Display  
    Issues: BCIN-6921, BCIN-6574  
    Why grouped: Same functional gap: Library report error dialogs lack detail when `details` field is missing.
    
    **Common Pattern:** error fallback, dialog consistency  
    
    **QA Checkpoints (keywords):** error.details presence; fallback to message; dialog content; env-agnostic  
    
    **Test Scenarios:**
    1. Inject errors with/without `details`; dialog should always show a clear message.  
    2. Run failing reports repeatedly; no intermittent empty/partial dialogs.  
    3. Compare behavior across envs (customer-like vs QA); same mapping behavior.  
    4. Validate titles/codes/stack remain correct with fallback.  
    5. Regression on other Library dialogs (prompts, access, security) for no regressions.
    
    ---
    
    ### Dashboard Engine - Custom No-Data Message & Load Pages on Demand  
    Issues: BCFR-3267, BCFR-3253  
    Why grouped: Both are the same “custom no-data + Load Pages on Demand + live-connect” engine error.
    
    **Common Pattern:** no-data message, LPOD, recalculation  
    
    **QA Checkpoints (keywords):** custom no-data; special field group; LPOD; live-connect; DDA attributes  
    
    **Test Scenarios:**
    1. Live-connect dashboards with ≥3 chapters, LPOD, custom no-data; page nav yields no LeanCollection or calc errors.  
    2. Toggle custom no-data on/off; verify evaluation skips special field group correctly.  
    3. Include dashboard background + HTML containers; re-test page switching stability.  
    4. Import problematic dashboard into new one; both old/new work post-fix.  
    5. Rapid page switching/back-forward; no crashes or unexpected errors.
    
    ---
    
    ### Engine Stability - Report Theme / Color Palette Crashes  
    Issues: BCEN-4303, BCEN-4346, BCEN-4323  
    Why grouped: All are I-Server crashes tied to report theme/color palette backend support and missing NULL checks.
    
    **Common Pattern:** NULL-pointer, themes/palettes, Library 25.11  
    
    **QA Checkpoints (keywords):** dependent reports; embedded palettes; NULL guards; Library-saved reports  
    
    **Test Scenarios:**
    1. Dashboard with two datasets: one Library-saved 25.11 report, another with report-as-filter; run, no crash.  
    2. Nested report-as-filter chains saved in Library 25.11; execute without crash.  
    3. Vary color palettes/themes (including image palettes); loading stays stable.  
    4. Upgrade 25.11→25.12+; verify defensive checks prevent crashes.  
    5. Concurrent executions of themed reports; confirm no intermittent failures.
    
    ---
    
    ### Export - Modern Grid to Excel & Iterator Management  
    Issues: BCVE-5836, BCVE-5784  
    Why grouped: Same underlying iterator/raw pointer crash when exporting Modern Grid with FitToContent and CGB.
    
    **Common Pattern:** iterator lifetime, FitToContent, modern grid export  
    
    **QA Checkpoints (keywords):** Modern Grid+CGB; FitToContentForExcelPage; iterator parent safety; crash-free export  
    
    **Test Scenarios:**
    1. Export dashboards with Modern Grid targeted by CGB to Excel with fit-to-content on/off; no crashes, correct widths.  
    2. Repeat exports (sequential and concurrent); no memory corruption.  
    3. Validate registry toggle FitToContentForExcelPage across 25.11/25.12+.  
    4. Combine with prompts/live-connect/themes; export remains stable.  
    5. Regression: Modern Grid → Excel without CGB still works as expected.
    
    ---
    
    ### PDF Export - Fonts, Emojis, Pagination & UI Elements  
    Issues: BCVE-5679, BCVE-6326, BCVE-6047, BCVE-6160  
    Why grouped: All concern PDF export rendering (fonts, emoji/icons, pagination, hiding non-functional UI).
    
    **Common Pattern:** PDF rendering, fonts/emojis, layout  
    
    **QA Checkpoints (keywords):** fallback fonts; emoji rendering; Adobe PDF version; cell pagination; hide UI in export  
    
    **Test Scenarios:**
    1. Arial-heavy content with Arial removed OOTB; PDF uses fallback (e.g., Liberation Sans) with acceptable layout.  
    2. PDFs (incl. subscription) containing emojis/icons; render correctly without crashes across PDF library versions.  
    3. Toggle EmbedFontForPDF and related registry settings; verify font embedding impact.  
    4. Export large grids; cell pagination works—no truncation/overlaps.  
    5. Ensure Refresh and similar buttons disappear in PDF but show in interactive UI.
    
    ---
    
    ### Dashboard Visualization - Modern Grid (Values, Layout, Accessibility)  
    Issues: BCIN-6594, BCIN-6577, BCIN-6560  
    Why grouped: All target Modern Grid UX: incorrect values, column resizing, and accessibility.
    
    **Common Pattern:** modern grid UX, outline, accessibility  
    
    **QA Checkpoints (keywords):** outline with multi-attributes; null rendering; auto resize; focus contrast  
    
    **Test Scenarios:**
    1. Modern Grid with >2 attributes + Enable outline; nulls appear as empty/expected, not technical tokens.  
    2. Scroll horizontally / resize browser; columns auto-fit and avoid unnecessary ellipsis.  
    3. Keyboard navigation: focus indicator and borders meet WCAG contrast/visibility.  
    4. Run automated Modern Grid regression packs on 24.12, 25.12, 26.01+.  
    5. Combine with grouping/totals/conditional formatting; outline and resize remain correct.
    
    ---
    
    ### Legacy Dashboard Editor - Selector & Server Version Compatibility  
    Issue: BCDA-7958  
    
    **QA Checkpoints (keywords):** legacy editor; selector properties; server version check; 500 error  
    
    **Test Scenarios:**
    1. Use Workstation 25.12/26.02 Legacy Dashboard Editor against older servers; create/edit attribute selectors without 500 errors.  
    2. Unsupported properties (Hint/Data Labels) are hidden/disabled on old servers but available on new ones.  
    3. Compare selector workflows via Library web vs Workstation; behavior consistent.  
    4. Regression on selector filtering across simple/complex dashboards.  
    5. Upgrade path where Workstation > server: legacy editor degrades gracefully.
    
    ---
    
    ### Strategy Workstation - ApplyComparison Validation  
    Issue: BCED-4204  
    
    **QA Checkpoints (keywords):** ApplyComparison; token immutability; lodash merge  
    
    **Test Scenarios:**
    1. Create complex ApplyComparison expressions; validation does not inject extra commas or invalid tokens.  
    2. Edit/validate repeatedly; tokens remain stable.  
    3. Compare same expressions in Strategy Workstation vs Strategy Developer for parity.  
    4. Target cases using lodash merge; ensure copies, not originals, are mutated.  
    5. Invalid syntax still produces appropriate validation errors.
    
    ---
    
    ### Auto Dashboards - Incremental Rendering & Performance  
    Issue: BCFR-3143  
    
    **QA Checkpoints (keywords):** doc init time; query latency; incremental render; live-connect  
    
    **Test Scenarios:**
    1. Measure doc init + SQL time before/after enhancements on complex dashboards.  
    2. Load tests on query engine for Nuqleous-like scenarios; verify reduced latency.  
    3. Check incremental render during interactions (paging/filtering) for smoothness.  
    4. Long-duration runs for memory/performance stability.  
    5. Compare metrics across short-term and long-term optimization features.
    
    ---
    
    ### Engine Stability - Canceled Instances & Thread Safety  
    Issue: BCFR-3351  
    
    **QA Checkpoints (keywords):** instance lifecycle; cancel handling; multi-thread safety  
    
    **Test Scenarios:**
    1. Run many documents concurrently; cancel some mid-run; no crashes, no reuse of canceled instances.  
    2. Monitor memory/pointers under cancel/retry loops on multi-node clusters.  
    3. New runs after cancel create fresh instances with no stale references.  
    4. Try Hilton-like workflows in scaled QA; confirm stability.  
    5. Regression of other cancellation paths (prompts, subscriptions).
    
    ---
    
    ### Dashboard Freeform Layout - Hidden Objects & Crashes  
    Issue: BCVE-6403  
    
    **QA Checkpoints (keywords):** hidden zero-width objects; freeform layout; export stability  
    
    **Test Scenarios:**
    1. Dashboards with zero-width hidden objects on freeform pages; render/export without crash.  
    2. Change/remove hidden objects; ensure behavior remains stable.  
    3. Compare 11.4.09 vs 11.4.12+ for regression/fix confirmation.  
    4. Stress dashboards with many hidden/overlapping objects; verify MSTRSvr stability.  
    5. Run ABA regression tied to DE305654/BCVE-3936.
    
    ---
    
    ### Project Creation & Risk Assessment Locking  
    Issue: BCEN-4825  
    
    **QA Checkpoints (keywords):** project creation lock; risk assessment; concurrency  
    
    **Test Scenarios:**
    1. Simultaneous project creation attempts; locks prevent conflicts/partials.  
    2. Run risk assessments in parallel with creation; no deadlocks or inconsistent state.  
    3. Fail mid-operation; system leaves projects in clean, consistent state.  
    4. Regression of standard project management actions for performance/usability.  
    5. High-concurrency load tests to observe lock contention behavior.
    
    ---
    
    ### Export - PDF / Auto Narratives / Icons / Pagination / Refresh  
    Issue: BCVE-6160 (already covered under PDF Export category above)  
    
    *(No additional category—handled under “PDF Export - Fonts, Emojis, Pagination & UI Elements”.)*  
    
    ---
    
    ### Performance / Incremental Rendering Features  
    Issue: BCFR-3143 (already covered above under Auto Dashboards).  
    
    ---
    
    **Weaviate Save Status**  
    - Collection: RCAReports  
    - Documents attempted: 14  
    - Success count: 14  
    - Failed count: 0
- 3 new item(s)
- 2 raw response(s)
- 0 input guardrail result(s)
- 0 output guardrail result(s)
(See `RunResult` for more details)
## Batch 2

RunResult:
- Last agent: Agent(name="RCACategorizeAgent", ...)
- Final output (str):
    Below is the categorized analysis plus the Weaviate save status.
    
    ---
    
    ## 1) Export – Modern Grid PDF/Excel  
    **Issues**: BCVE-5633, BCVE-5619, BCVE-5613  
    **Why grouped**: All are export defects on grids (modern grid in dashboards) where export logic mishandles layout/metadata, causing rendering errors or incorrect headers/indicators.
    
    **Common Pattern**: export logic, grid layout, state not cleared
    
    **QA Checkpoints** (keywords):
    - rendering correctness  
    - hidden indicators excluded  
    - title/subtitle handling  
    - large text & scroll  
    - export subtitle reset  
    
    **Test Scenarios**:
    1. Export modern grid with expanded rows, large text, scrollbars, and bottom-of-dashboard placement to PDF; verify no errors and full content rendered.  
    2. Export modern grid with hidden columns to PDF; verify hidden column indicators and hidden columns are not visible in output.  
    3. Toggle grid title between 1-line and 2-line and back, then export to Excel; verify no extra header/subtitle rows.  
    4. Vary grid sizes, pagination, and scroll positions before PDF/Excel export; verify layout and content integrity.  
    5. Combine hidden columns, expanded groups, and long text cells, then export; verify export conditions are applied correctly.
    
    ---
    
    ## 2) Search & Filtering – Progressive Search on Large Cubes  
    **Issues**: BCDA-7450  
    
    **QA Checkpoints** (keywords):
    - progressive search  
    - large attribute sets  
    - partition cube handling  
    - blockBegin value  
    - error handling  
    
    **Test Scenarios**:
    1. Apply progressive search on large-attribute filters from standard cubes; confirm responsive search and successful report build.  
    2. Repeat on large Partition Cubes; verify valid blockBegin values and successful report building.  
    3. Apply multiple progressive filters in search boxes on large SuperCubes; ensure no server errors/crashes.  
    4. Test element pagination boundaries (first/middle/last blocks) in progressive search; verify results and navigation.  
    5. Validate behavior after plugin/patch deployment across internal and customer-like environments.
    
    ---
    
    ## 3) Embedding SDK – Layout & Resource Handling  
    **Issues**: BCED-3620, BCED-3437  
    **Why grouped**: Both concern Native Embedding SDK behavior—layout refresh and script/resource loading—causing incorrect rendering or unnecessary HTTP requests.
    
    **Common Pattern**: embedding SDK, layout refresh, resource URL
    
    **QA Checkpoints** (keywords):
    - layout refresh  
    - resize after filter  
    - script URL resolution  
    - redundant requests  
    
    **Test Scenarios**:
    1. In Native Embedding SDK, apply filters that change container size; verify visualizations refit after refresh().  
    2. Trigger applyFilter then resize in various layouts; verify no stale rendering or clipping.  
    3. Confirm native-embedding-sdk.js loads via correct Library URL, not hardcoded URLs.  
    4. Open dossiers with placeholder images; ensure no unnecessary /diskFile 404 requests.  
    5. Regression-test embedding in different host environments (Library vs SDK) for consistent override logic.
    
    ---
    
    ## 4) Accessibility – High Contrast & ARIA Semantics  
    **Issues**: BCDA-6848, BCVE-5254, BCED-3869  
    **Why grouped**: All are accessibility (a11y) defects: high contrast icon visibility, ARIA attributes on menus, and heading levels.
    
    **Common Pattern**: a11y, aria, high contrast
    
    **QA Checkpoints** (keywords):
    - high contrast icons  
    - aria-expanded on menus  
    - heading levels  
    - screen reader behavior  
    
    **Test Scenarios**:
    1. Verify OPDS Library icons (Maximize, Context Menu) in Windows high contrast modes are visible and distinguishable.  
    2. Inspect export context menu; ensure aria-expanded exists and updates when submenus open/close.  
    3. With NVDA/JAWS, navigate export menu; confirm collapsed/expanded states are announced.  
    4. Open “Show data” dialog; verify main title uses aria-level="1"/h1 and hierarchy is logical.  
    5. Run focused a11y checks on dashboard dialogs and menus for keyboard focus and ARIA roles.
    
    ---
    
    ## 5) Panel & Editor Controls – Dashboard UI  
    **Issues**: BCED-3586  
    
    **QA Checkpoints** (keywords):
    - panel independence  
    - privilege-based access  
    - regression on combined controls  
    
    **Test Scenarios**:
    1. Verify Editor, Filter, and Format panels can be toggled independently for various privilege profiles.  
    2. Save dashboards with specific panels disabled and reopen as non-edit users; ensure Filter panel access is correct.  
    3. Test panel state combinations across versions (pre/post-2025); verify no access loss.  
    4. Validate combined/segmented panel controls don’t hide panels unexpectedly.  
    5. Confirm automated coverage around BCDE-3509 for panel visibility flows.
    
    ---
    
    ## 6) Mobile Library – Charts & Grids Behavior (iOS/iPad)  
    **Issues**: BCIN-5873, BCDA-6713  
    **Why grouped**: Both are iOS/iPad Library visual behavior issues—bar chart labels and modern grid sorting.
    
    **Common Pattern**: mobile, iOS charts, iOS grids
    
    **QA Checkpoints** (keywords):
    - show-total labels  
    - device-specific configs  
    - null sorting  
    - compound grid context  
    
    **Test Scenarios**:
    1. On iPad, configure stacked vs non-stacked bar charts with/without break-by; verify “Show Total” only where valid and no overlapping labels.  
    2. Switch chart types and label options; ensure no stale “Show Total” settings persist.  
    3. In modern grids, sort columns with nulls; confirm nulls appear in expected position (e.g., bottom).  
    4. Test compound grids with multiple column sets and nulls; verify row context and sorting.  
    5. Compare iOS vs web library for same visualizations to ensure consistent behavior.
    
    ---
    
    ## 7) Performance – Report Editor & Requests  
    **Issues**: BCIN-6535  
    
    **QA Checkpoints** (keywords):
    - request batching  
    - max concurrent requests  
    - editor responsiveness  
    - large-object handling  
    
    **Test Scenarios**:
    1. Open report editor with many attributes/metrics; confirm requests are batched (e.g., ≤20 concurrent).  
    2. Measure open/edit times pre/post batching; ensure responsiveness improves.  
    3. Simulate high-latency networks; verify editor remains usable and non-blocking.  
    4. Stress by adding/removing many objects; ensure request limits respected, no UI freeze.  
    5. Verify no functional regressions in object retrieval under batching.
    
    ---
    
    ## 8) Sorting & Formatting – Metrics, Subtotals, Nulls  
    **Issues**: BCED-2018, BCIN-6501, BCDA-6713  
    **Why grouped**: All relate to logic for metrics/formatting/sorting—metric editor tokens, subtotal formatting, info window selector and null handling.
    
    **Common Pattern**: metric logic, formatting, sorting
    
    **QA Checkpoints** (keywords):
    - metric editor tokens  
    - subtotal lp calculation  
    - info window selectors  
    - custom grouping  
    - null classification  
    
    **Test Scenarios**:
    1. In Metric Editor, edit metrics with Filtering=Ignore & Aggregation=None; verify {{!}} token persists.  
    2. Validate subtotal formatting in NDE with column-level formatting; ensure lp calculation ignores conflicting legacy behavior.  
    3. Configure info window selectors using metrics/custom grouping; confirm correct selection is sent and filtering is accurate.  
    4. Test Normal/Modern Grids with custom grouped attributes; verify column span (cs) handled correctly.  
    5. Regression-test grid null sorting to ensure they’re not misclassified as totals.
    
    ---
    
    ## 9) Security & URL Validation – Share Links API  
    **Issues**: BCDA-6855  
    
    **QA Checkpoints** (keywords):
    - domain validation  
    - allowed origins config  
    - URL tampering  
    - phishing prevention  
    
    **Test Scenarios**:
    1. Use /emails API with share URLs on whitelisted domains in security.allowedShareLinkOrigins; verify accepted.  
    2. Edit share links to point to non-whitelisted domains; verify rejection with clear error.  
    3. Confirm validation applies to both new and edited share links across clients.  
    4. Test edge cases (subdomains, ports, schemes) vs allowed origins.  
    5. Ensure existing /emails automation still passes and covers core flows.
    
    ---
    
    ## 10) Migration & Schema Tools – ScanMD / DFCSchema  
    **Issues**: BCEN-3678  
    
    **QA Checkpoints** (keywords):
    - schema integrity  
    - object placement  
    - error handling  
    - migration resilience  
    
    **Test Scenarios**:
    1. Run migration/ScanMD on varied schemas; verify dbtables and managed objects in correct folders.  
    2. Open complex reports post-migration; ensure no DFCSchema missing-object errors.  
    3. Intentionally misplace dbtables; verify tools detect and correct or give clear guidance.  
    4. Confirm enhanced ScanMD fixes misplacements without impacting other reports.  
    5. Document expected tool behavior for inconsistent schemas.
    
    ---
    
    ## 11) UI Behavior – Library Menus and TOC  
    **Issues**: BCVE-4222, BCDA-6709  
    **Why grouped**: Both concern Library UI behavior—three-dot menu hover/timeout and table-of-contents text cropping.
    
    **Common Pattern**: library UI, menus, TOC
    
    **QA Checkpoints** (keywords):
    - menu visibility  
    - hover behavior  
    - timeout handling  
    - text cropping  
    - regression vs prior fixes  
    
    **Test Scenarios**:
    1. In Library, hover over three-dot menus across browsers; ensure they stay visible/clickable without disappearing.  
    2. Regression-test button overlap scenarios to confirm they stay fixed without new regressions.  
    3. Verify TOC entries show full text (including long titles) without cropping.  
    4. Cross-version test (e.g., m2021) to ensure consistent menu and TOC behavior.  
    5. Where feasible, automate hover/focus state checks for context menus.
    
    ---
    
    ## 12) Other Tickets Without Functional RCA Content
    These have no substantive technical RCA to categorize (mostly closure/AI notes):
    
    - BCIN-5843  
    - BCDA-6709 (also involved in UI category as behavior description exists in AI note)  
    
    ---
    
    ## Weaviate Save Status
    
    - Collection name: `RCAReports`  
    - Total documents attempted: 11  
    - Success count: 10  
    - Failed count: 1  
    
    **Failed document**  
    - Title: UI Behavior – Library Menus and TOC  
    - Source ID: `RCA-ui-library-menus-toc-20260206-1`  
    - Error: Upstream embedding request timeout (`context deadline exceeded` while calling embeddings endpoint).
- 3 new item(s)
- 2 raw response(s)
- 0 input guardrail result(s)
- 0 output guardrail result(s)
(See `RunResult` for more details)



