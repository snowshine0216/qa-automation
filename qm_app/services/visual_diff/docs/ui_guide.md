# Visual Diff Service - Web UI Guide

## Overview

The Visual Diff web interface provides an intuitive, real-time dashboard for analyzing Jenkins CI visual test failures using AI. The interface features live progress tracking, interactive reports, and comprehensive test result visualization.

## Accessing the Dashboard

Navigate to: `http://your-server.com/visual-diff/`

## Interface Layout

```
┌─────────────────────────────────────────────────────────────┐
│                    Visual Diff Analysis                      │
│          Analyze Jenkins CI visual test failures             │
├──────────────────────────────┬──────────────────────────────┤
│                              │                              │
│   Configuration Panel        │      Console Monitor         │
│   ┌────────────────────┐    │   ┌────────────────────┐    │
│   │ Jenkins URL        │    │   │ [CONSOLE OUTPUT]   │    │
│   │ Credentials        │    │   │ Step 1: Scraping...│    │
│   │ Options            │    │   │ Step 2: Converting.│    │
│   │ Vision Model       │    │   │ Step 3: Analyzing..│    │
│   │                    │    │   │ Step 4: Reporting..│    │
│   │ [Start Analysis]   │    │   └────────────────────┘    │
│   └────────────────────┘    │   Progress: [████░░] 75%    │
│                              │                              │
└──────────────────────────────┴──────────────────────────────┘
│                                                               │
│                     Analysis Report                          │
│   ┌─────────────────────────────────────────────────────┐  │
│   │ Statistics: 25 Tests | 8 Failed | 15 Passed         │  │
│   ├─────────────────────────────────────────────────────┤  │
│   │ ▼ Likely Failed Tests (8)                           │  │
│   │   • Test 1: Layout shift detected                   │  │
│   │   • Test 2: Color deviation in chart                │  │
│   ├─────────────────────────────────────────────────────┤  │
│   │ ▼ Likely Passed Tests (15)                          │  │
│   │ ▼ Needs Human Review (2)                            │  │
│   └─────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────┘
```

## Configuration Panel

### 1. Jenkins Job/View URL

**Field**: Jenkins URL input

**Description**: Enter the URL of a Jenkins view (collection of jobs) or a specific job.

**Examples**:
- View: `http://ci-master.labs.microstrategy.com:8011/view/SNOW_JOBS/`
- Job: `http://ci-master.labs.microstrategy.com:8011/job/MyJob/`
- Build: `http://ci-master.labs.microstrategy.com:8011/job/MyJob/123/`

**Tips**:
- Use view URLs to analyze multiple jobs at once
- Use job URLs to analyze all builds of a specific job
- Use build URLs to analyze a specific build

### 2. Jenkins Credentials (Optional)

**Fields**:
- Username
- API Token

**When to Use**:
- Jenkins requires authentication
- Accessing private jobs
- Fetching images from protected URLs

**How to Get API Token**:
1. Log in to Jenkins
2. Click your name (top right)
3. Click "Configure"
4. Under "API Token", click "Add new Token"
5. Copy the generated token

**Security Note**: API tokens are never stored on the server, only used for the current analysis.

### 3. Max Jobs to Analyze

**Field**: Number input

**Description**: Limit the number of jobs to process (useful for testing or large views).

**Examples**:
- Leave blank: Analyze all jobs
- Set to 5: Analyze only the first 5 jobs
- Set to 1: Quick test with single job

**Use Cases**:
- **Testing**: Set to 1-2 to verify configuration
- **Large Views**: Set to 10-20 to avoid long wait times
- **Full Analysis**: Leave blank to process everything

### 4. Vision Model Selection

**Field**: Dropdown menu

**Available Models**:
- `qwen/qwen3-vl-8b-instruct` ($0.05/1M tokens) - **Default, Recommended**
- `mistralai/mistral-small-3.1-24b-instruct` ($0.10/1M tokens)
- Other models as configured

**Considerations**:
- **Qwen**: Faster, cheaper, good accuracy
- **Mistral**: Higher accuracy, more expensive
- Cost scales with number of images analyzed

### 5. Advanced Options

#### Use Database Cache

**Toggle**: Enabled by default

**Description**: Cache image data and analysis results in database.

**Benefits**:
- Faster repeated analyses (skip image fetching)
- Avoid re-running expensive LLM calls
- Persistent across sessions

**When to Disable**:
- Testing new features
- Debugging issues
- First-time setup

#### Force Refresh

**Toggle**: Disabled by default

**Description**: Ignore all cached results and re-analyze everything.

**Use Cases**:
- Images have changed
- Want fresh AI analysis
- Testing different vision models
- Debugging cache issues

**Note**: Enabling this will increase analysis time and cost.

## Starting Analysis

Click the **"Start Analysis"** button to begin.

**What Happens**:
1. Form validation
2. Task created with unique ID
3. Background processing starts
4. Console begins showing progress
5. Progress bar updates in real-time

## Console Monitor

### Real-Time Output

The console displays live progress updates:

```
==================================================
Starting Visual Diff Analysis
Target: http://jenkins.example.com/view/MY_VIEW/
Vision Model: qwen/qwen3-vl-8b-instruct
Database Cache: Enabled
==================================================
Step 1: Scraping test reports from Jenkins...
Fetching Jenkins view: http://jenkins.example.com/view/MY_VIEW/
Found job 1: Library_Phone_AcceptanceTest - 5 tests
Found job 2: Library_Dossier_Transaction - 8 tests
...and 3 more jobs
✓ Scraped 5 test groups with 25 total tests

Step 2: Converting image URLs to base64 format...
Processing 25 test images...
Converted images for Library_Phone_AcceptanceTest: 5 tests (5/25)
Converted images for Library_Dossier_Transaction: 8 tests (13/25)
✓ Image conversion complete: 10/25 from cache, 15 converted

Step 3: Analyzing images with Vision LLM (qwen/qwen3-vl-8b-instruct)...
Processing 15 new images with AI...
✓ AI Analysis complete: 15 tests analyzed, 10 from cache

Step 4: Generating summary report...
Classifying test results (passed vs failed)...
Categorizing differences...
✓ Report generated: 8 failed, 15 passed

==================================================
✓ Analysis Complete!
Total Tests Processed: 25
Failed Tests: 8
Passed Tests: 15
Total Differences Found: 42
DB Cache Hits: 10/25
==================================================
```

### Console Controls

- **Clear Button**: Clear console output
- **Connection Status Badge**: Shows polling status (Connected/Disconnected)

### Progress Bar

Visual indicator showing analysis progress (0-100%):
- **0-25%**: Scraping Jenkins
- **30-50%**: Converting images
- **55-80%**: AI analysis
- **85-100%**: Report generation

## Analysis Report

### Summary Statistics

Four key metrics displayed at the top:

```
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│ Total Tests  │ │ Failed Tests │ │Likely Passed │ │  Total Diffs │
│      25      │ │       8      │ │      15      │ │      42      │
└──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘
```

### Test Group Filter

**Dropdown**: Filter results by test group (job name)

**Options**:
- "All Test Groups" (default)
- Individual job names

**Use Case**: Focus on specific job results in large analyses.

### All Tests Table

Comprehensive table showing all test results:

| # | Test ID | Scenario Name | Group | Status | Differences | Categories | Actions |
|---|---------|---------------|-------|--------|-------------|------------|---------|
| 1 | [8](#) | Login Test | `Job1` | `Likely Failed` | 5 | TEXT_CHANGE, LAYOUT_SHIFT | [Details] [🔗] |
| 2 | [9](#) | Dashboard | `Job1` | `Likely Passed` | 2 | COLOR_DEVIATION | [Details] [🔗] |

**Columns**:
- **#**: Row number
- **Test ID**: Clickable link to Jenkins build (opens in new tab)
- **Scenario Name**: Test case name
- **Group**: Job name badge
- **Status**: Passed/Failed/Needs Review badge
- **Differences**: Count badge
- **Categories**: Category badges
- **Actions**: 
  - **Details Button**: Opens test details modal
  - **Jenkins Link (🔗)**: Opens Jenkins URL in new tab

### Likely Failed Tests Section

**Badge**: Red badge showing count

**Collapsible**: Click header to expand/collapse

**Content**: Test groups with failed test cases

**Each Test Group Shows**:
- Job name and build number
- Test URL (clickable)
- Number of differences
- Categories of differences
- List of failed test cases

**Each Test Case Shows**:
- Test name with status badge (Likely Passed/Failed)
- Test ID with Jenkins link
- Category badges
- Image comparison cards (Diff/Actual/Baseline)
- Differences list (numbered)
- AI Analysis (collapsed by default - click "Show" to expand)
- "Needs Review" badge if applicable

### Image Comparison Viewer

**Enhanced Display**:

Images are displayed larger (up to 400px height) without card frames for better visibility and analysis:

```
┌───────────────────────────────────────────────────────────────┐
│  Diff Image          Actual Image        Baseline Image       │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐     │
│  │               │  │               │  │               │     │
│  │   [Image]     │  │   [Image]     │  │   [Image]     │     │
│  │  400px max    │  │  400px max    │  │  400px max    │     │
│  │               │  │               │  │               │     │
│  └───────────────┘  └───────────────┘  └───────────────┘     │
└───────────────────────────────────────────────────────────────┘
```

**Features**:
- **Larger Display**: Images shown at up to 400px height (previously 150px) for better detail visibility
- **No Frames**: Clean display without card borders for better focus on image content
- **Click to Enlarge**: Click any image to open full-size viewer with zoom controls
- **Lazy Loading**: Images load on-demand with smooth animations
- **Hover Effect**: Subtle scale animation (1.02x) and enhanced shadow on hover
- **Responsive**: Adapts to screen size (300px max on mobile devices)
- **Rounded Corners**: 8px border radius for modern aesthetic
- **Subtle Shadow**: Box shadow for depth without distraction

**Image Types**:
- **Diff Image** (Red label): Highlighted differences overlay showing visual changes
- **Actual Image** (Blue label): Current test result from the latest run
- **Baseline Image** (Green label): Expected result/reference image

**Click Interaction**:
1. Click any image to open in full-screen modal
2. Modal includes:
   - Zoom In/Out controls
   - Reset zoom button
   - Open in new tab option
3. Click image in modal to toggle 2x zoom
4. Escape key or close button to dismiss modal

**Visual States**:
- **Default**: Clean display with subtle shadow
- **Hover**: Slight scale up (1.02x) with enhanced shadow
- **Loading**: Lazy loading with smooth fade-in animation
- **Error**: Red dashed border if image fails to load

### AI Analysis Text

**Format**: Collapsible text area (collapsed by default)

**Display**:
```
🤖 AI Analysis: [Show ▼]
```

Click "Show" to expand the raw LLM response.

**Content**:
- Summary of differences
- Specific locations of changes
- Severity assessment
- Pass/fail recommendation

**Collapsed by Default**: To reduce visual clutter, the raw AI analysis is hidden. Click the "Show" button to view the full analysis text.

**Example** (when expanded):
```json
{
  "differences": [
    {
      "category": "TEXT_CHANGE",
      "confidence": 0.95,
      "location_description": "Header text changed from 'Dashboard' to 'My Dashboard'",
      "location_bounds": "x:100,y:50,w:200,h:30"
    },
    {
      "category": "LAYOUT_SHIFT",
      "confidence": 0.88,
      "location_description": "Sidebar shifted 10px to the right"
    }
  ],
  "test_likely_passed": false,
  "needs_human_review": false
}
```

### Difference Categories

**10 Standard Categories**:

1. **TEXT_CHANGE** - Text content differences
2. **NUMBER_FORMAT** - Number formatting changes
3. **DATE_FORMAT** - Date/time format differences
4. **COLOR_DEVIATION** - Color value changes
5. **LAYOUT_SHIFT** - Element position changes
6. **CHART_VALUE_ANOMALY** - Chart data differences
7. **INTERACTIVE_CONTROL_STATE** - Button/control state changes
8. **MISSING_ELEMENT** - Elements not present
9. **EXTRA_ELEMENT** - Unexpected elements
10. **RENDERING_ISSUE** - Display/rendering problems

**Visual Indicators**:
- Color-coded badges
- Category icons
- Severity levels (high/medium/low)

### Needs Human Review Section

**Badge**: Yellow/orange badge

**Purpose**: Tests where AI is uncertain

**Criteria**:
- `needs_human_review == True`
- Ambiguous differences
- Edge cases requiring human judgment

**Action**: Manual review recommended

### Likely Passed Tests Section

**Badge**: Green badge

**Purpose**: Tests that likely passed despite minor differences

**Criteria**:
- `test_likely_passed == True`
- Minor, acceptable differences
- No critical issues found

**Use Case**: Quick verification of "safe" differences

## Interactive Features

### Expand/Collapse All

**Buttons**: Top right of report

- **Expand All**: Open all collapsible sections
- **Collapse All**: Close all sections

**Use Case**: Quick overview vs. detailed review

### Collapsible Sections

**Click Header**: Toggle section visibility

**Indicator**: Chevron icon (▼/▶)

**Sections**:
- All Tests Table
- Likely Failed Tests
- Needs Human Review
- Likely Passed Tests
- Individual test groups

### Test Case Details Modal

**Click "Details" Button**: Opens a comprehensive modal with all test information

**Modal Header**:
- Test name
- Close button (X)

**Modal Body**:

```
┌─────────────────────────────────────────────────────────┐
│ Test: 001_FormatPanel_VizOptions_Default_NoShade    [X] │
├─────────────────────────────────────────────────────────┤
│ Test ID: 8         Test URL: [link]      Platform: Web  │
│ Job/Group: [badge] Status: [Likely Passed]              │
├─────────────────────────────────────────────────────────┤
│ 🔧 Raw Response: [Expand ▼]                             │
│ ┌─────────────────────────────────────────────────────┐ │
│ │ (Collapsed JSON response from LLM)                  │ │
│ └─────────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────────┤
│ ⚠️ Differences Detected:                                │
│   1. Bottom right of the panel                          │
├─────────────────────────────────────────────────────────┤
│ 🖼️ Test Images (1 screenshot):                          │
│ ┌──────────┐ ┌──────────┐ ┌──────────┐                 │
│ │Diff Image│ │ Actual   │ │ Baseline │                 │
│ └──────────┘ └──────────┘ └──────────┘                 │
├─────────────────────────────────────────────────────────┤
│                    [Open in Jenkins]  [Close]           │
└─────────────────────────────────────────────────────────┘
```

**Sections**:
1. **Header Info**: Test ID, URL (clickable), Platform
2. **Status Info**: Job/Group badge, Status badge, Categories
3. **Raw Response**: Collapsible section with full LLM JSON response
4. **Differences Detected**: Numbered list of identified differences
5. **Test Images**: All screenshots with Diff/Actual/Baseline cards

**Modal Footer**:
- **Open in Jenkins**: Link to Jenkins build page
- **Close**: Dismiss modal

### Filtering

**Test Group Filter**: Show only specific job results

**Status Filter** (implicit): Sections pre-filtered by status

## Keyboard Shortcuts

- **Ctrl/Cmd + Enter**: Start analysis (when form focused)
- **Escape**: Close expanded image viewer
- **Space**: Expand/collapse focused section

## Mobile Responsiveness

The UI adapts to mobile devices:

- **Stacked Layout**: Configuration and console stack vertically
- **Scrollable Tables**: Horizontal scroll for wide tables
- **Touch-Friendly**: Large buttons and touch targets
- **Collapsible Sections**: Conserve screen space

## Best Practices

### 1. Start Small

- Use `max_jobs=1` for first test
- Verify configuration works
- Then analyze full view

### 2. Use Filters

- Filter by test group for focused review
- Collapse passed tests to focus on failures
- Use "All Tests" table for comprehensive view

### 3. Review Failed Tests First

1. Open "Likely Failed Tests" section
2. Review each test case
3. Check AI analysis
4. Verify with image comparison
5. Determine if true failure or false positive

### 4. Leverage Caching

- Enable "Use Database Cache"
- Disable "Force Refresh" for repeated analyses
- Re-analyze same view quickly

### 5. Monitor Progress

- Watch console for errors
- Check progress percentage
- Verify expected job count

## Troubleshooting

### No Tests Found

**Symptom**: "No test groups found" message

**Causes**:
- Invalid Jenkins URL
- No failed builds in view/job
- Authentication required but not provided

**Solutions**:
- Verify URL is correct
- Check Jenkins for failed builds
- Provide credentials if needed

### Analysis Stuck

**Symptom**: Progress stops updating

**Causes**:
- Network timeout
- Jenkins server down
- LLM API timeout

**Solutions**:
- Check console for error messages
- Refresh page and retry
- Check Jenkins server status

### Images Not Loading

**Symptom**: Broken image icons or red dashed borders in report

**Causes**:
- CORS restrictions
- Authentication required
- Image proxy issues
- Network timeout

**Solutions**:
- Provide Jenkins credentials in the form
- Check image proxy endpoint is accessible
- Verify image URLs are accessible from Jenkins
- Check browser console for specific errors
- Clear image cache and retry: `visualDiffAnalyzer.lazyImageLoader.clearCache()`

**Image Loading Indicators**:
- **Shimmer animation**: Image is waiting to load
- **Blurred**: Image is currently loading
- **Red dashed border**: Image failed to load

### Slow Analysis

**Symptom**: Analysis takes very long

**Causes**:
- Large number of tests
- No database cache
- Slow LLM API

**Solutions**:
- Limit max jobs
- Enable database cache
- Use faster vision model (Qwen)

## Tips & Tricks

### Quick Test

```
1. Enter Jenkins URL
2. Set max_jobs = 1
3. Enable use_db
4. Click Start Analysis
5. Verify results in ~30 seconds
```

### Batch Analysis

```
1. Analyze view with max_jobs = 10
2. Review results
3. Re-analyze same view (uses cache)
4. Results in ~10 seconds
```

### Compare Models

```
1. Analyze with Qwen model
2. Note results
3. Force refresh + use Mistral model
4. Compare analysis quality
```

### Export Results

```
1. Complete analysis
2. Open browser DevTools
3. Console: copy(reportData)
4. Paste into text editor
5. Save as JSON
```

## Accessibility

- **Keyboard Navigation**: Full keyboard support
- **Screen Readers**: ARIA labels and semantic HTML
- **High Contrast**: Supports high contrast mode
- **Zoom**: Scales properly at 200%+ zoom

## Image Loading & Caching

### Lazy Loading

Images are loaded on-demand using the Intersection Observer API:

**How it Works**:
1. Images start with a shimmer placeholder animation
2. When scrolled into view (+ 100px buffer), loading begins
3. Image fades in smoothly when loaded
4. Cached images display instantly (no animation)

**Visual States**:
| State | Visual Indicator |
|-------|------------------|
| Placeholder | Animated shimmer gradient |
| Loading | Blurred + 50% opacity |
| Loaded | Smooth fade-in animation |
| From Cache | Instant display |
| Error | Red dashed border |

### Image Caching

Viewed images are cached in sessionStorage:

**Cache Features**:
- **Max Size**: 50 images per session
- **Persistence**: Survives page navigation within session
- **Lookup**: Instant display for previously viewed images
- **Auto-Cleanup**: Oldest images removed when cache is full

**Benefits**:
- Faster navigation between test cases
- Reduced network requests
- Smoother user experience when reviewing multiple tests

**Developer Tools**:
```javascript
// Check cache statistics
visualDiffAnalyzer.lazyImageLoader.getCacheStats();
// Returns: { cachedImages: 15, loadedElements: 20, maxCacheSize: 50 }

// Preload specific images
visualDiffAnalyzer.lazyImageLoader.preload([url1, url2, url3]);

// Clear cache (if needed)
visualDiffAnalyzer.lazyImageLoader.clearCache();
```

---

## Browser Compatibility

**Supported Browsers**:
- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

**Features Requiring Modern Browser**:
- Async/await (polling)
- Fetch API
- CSS Grid
- Flexbox
- Intersection Observer (for lazy loading)
- sessionStorage (for image caching)
