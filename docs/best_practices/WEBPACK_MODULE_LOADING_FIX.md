# Webpack Module Loading Issues - Fix Documentation

## Date: November 24, 2024

## Summary

Fixed critical issue where webpack-bundled JavaScript modules were loading but not executing, causing complete JavaScript initialization failure on the customer defects page.

---

## Symptoms

1. **No JavaScript initialization**: Page showed "Loading job history..." indefinitely
2. **No console messages**: No debug logs, no initialization messages in the UI console panel
3. **Files loading successfully**: Network tab showed 200 status for all JS files with correct sizes
4. **Inline scripts working**: Simple `<script>` tags executed fine
5. **Silent failure**: No JavaScript errors in console
6. **Webpack chunks loaded but not executing**: `webpackChunkqanalyst_frontend` array populated but modules never ran

---

## Root Causes Discovered (In Order)

### 1. DOMContentLoaded Timing Issue

**Problem**: Scripts with `defer` attribute load AFTER DOMContentLoaded fires, so event listeners added too late  
**File**: `static/jira/js/customer-defects/main.js`  
**Fix**: Added document.readyState check:

```javascript
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initializeApp);
} else {
  initializeApp(); // DOM already ready, run immediately
}
```

### 2. **CRITICAL: Missing Webpack Common Chunk** ⚠️

**Problem**: Main.js bundle was waiting for `common.js` chunk to load before executing, but `common.js` was never included in HTML  
**Files**: `templates/components/scripts.html`  
**Evidence**:

- Last line of `main.js`: `__webpack_require__.O(0, ["common"], () => ...)`
- `common.js` existed (122 KB) but wasn't loaded
- Webpack chunks registered but never executed

**Fix**: Added common chunk to script loading order:

```html
<!-- Webpack Runtime (MUST load synchronously first!) -->
{% webpack_js 'runtime' False %}

<!-- Webpack Common Chunk (shared code, MUST load before page-specific bundles) -->
{% webpack_js 'common' False %}

<!-- Shared Utilities -->
{% webpack_js 'utils/modal-manager' False %} {% webpack_js
'utils/console-logger' False %} {% webpack_js 'utils/api-client' False %} {%
webpack_js 'utils/error-handler' False %}
```

---

## Webpack Module Loading Order (CRITICAL)

For webpack to work correctly with `splitChunks` and `runtimeChunk`, scripts MUST load in this order:

1. **runtime.js** - Webpack module system initialization
2. **common.js** - Shared code chunk (if using splitChunks)
3. **Utility modules** - Shared utilities
4. **Page-specific bundle** - Main application code

**Missing ANY of these breaks the entire chain!**

---

## How to Diagnose Similar Issues

### Step 1: Verify Basic JavaScript Works

Add inline script to test:

```html
<script>
  console.log("✅ JavaScript is working");
  console.log("Document state:", document.readyState);
</script>
```

### Step 2: Check Webpack Runtime Initialized

In browser console:

```javascript
typeof __webpack_require__; // Should be 'function'
self.webpackChunkqanalyst_frontend; // Should be an array
```

### Step 3: Verify All Chunks Loaded

```javascript
// Should show runtime, common, utils, and your bundle
self.webpackChunkqanalyst_frontend.forEach((chunk, i) =>
  console.log(`Chunk ${i}:`, chunk[0])
);
```

### Step 4: Check for Missing Dependencies

Look at the last lines of your main bundle:

```bash
tail -5 static/dist/js/your-bundle/main.js
```

If you see `__webpack_require__.O(0, ["common"], ...)`, you MUST load `common.js`.

### Step 5: Check Script Loading Order

View page source and verify scripts load in order:

1. runtime.js (no defer)
2. common.js (no defer)
3. Other dependencies
4. Your main bundle

### Step 6: Browser Cache Issues

**Always test with**:

- "Disable cache" checked in DevTools Network tab
- Hard refresh (Cmd+Shift+R or Ctrl+Shift+F5)
- Incognito mode for completely fresh load

---

## Key Webpack Configuration

### webpack.config.js

```javascript
optimization: {
    runtimeChunk: 'single',  // Creates runtime.js
    splitChunks: {
        chunks: 'all',  // Creates common.js when code is shared
        cacheGroups: {
            common: {
                minChunks: 2,
                priority: 5,
                reuseExistingChunk: true,
                name: 'common',  // ← This creates common.js
            },
        },
    },
}
```

### Template Tag Usage

```html
<!-- CORRECT: No defer for critical chunks -->
{% webpack_js 'runtime' False %} {% webpack_js 'common' False %}

<!-- Page-specific -->
{% webpack_js 'jira/customer-defects/main' False %}
```

**Note**: The `False` parameter removes the `defer` attribute, ensuring synchronous execution.

---

## Files Modified

1. `static/jira/css/customer_defects.css` - CSS variables
2. `static/jira/js/customer-defects/main.js` - Console logger + DOMContentLoaded fix
3. `static/jira/js/customer-defects/config.js` - API endpoint paths
4. `templates/components/scripts.html` - Added common.js chunk
5. `templates/jira/customer_defects.html` - Removed defer from main.js
6. `webpack.config.js` - Added jira/customer_defects to CSS entry (line 55)

---

## Testing Checklist

After making webpack changes:

- [ ] Clean webpack cache: `rm -rf node_modules/.cache static/dist`
- [ ] Rebuild: `npm run build -- --mode development`
- [ ] Restart Django: `touch quality_management/wsgi.py`
- [ ] Hard refresh browser with DevTools open
- [ ] Verify console shows initialization messages
- [ ] Check Network tab: all JS files return 200 (not 304)
- [ ] Confirm webpack initialized: `typeof __webpack_require__` → 'function'
- [ ] Verify common chunk loaded: Check `webpackChunkqanalyst_frontend` array

---

## Common Pitfalls

### 1. Browser Caching

**Problem**: Browser serves old 304 cached files even after rebuild  
**Solution**: Always enable "Disable cache" in DevTools while developing

### 2. Django Template Cache

**Problem**: Django caches webpack manifest  
**Solution**: Touch wsgi.py to reload: `touch quality_management/wsgi.py`

### 3. npm run watch vs npm run build

**Problem**: Running `npm run watch` in dev while Django expects production builds  
**Solution**: Kill watch process, run clean build

### 4. Missing defer="False" Parameter

**Problem**: Webpack template tag adds defer by default  
**Solution**: Always pass `False` for critical chunks: `{% webpack_js 'runtime' False %}`

### 5. Production Build Stripping Logs

**Problem**: Can't debug because terser removes console.log  
**Solution**: Build in dev mode: `npm run build -- --mode development`

---

## Prevention

### Always Include Common Chunk

If using webpack splitChunks, ALWAYS check for and include common.js:

```bash
# After webpack build, check if common.js exists
ls -lh static/dist/js/common.js

# If exists, MUST add to templates/components/scripts.html
```

### Script Loading Template Pattern

Use this order in all templates:

```html
<!-- Base scripts (from components/scripts.html) -->
{% include 'components/scripts.html' %}

<!-- Page-specific bundle -->
{% block extra_js %} {% load webpack_assets %} {% webpack_js 'your-bundle/main'
False %} {% endblock %}
```

---

## Related Documentation

- [Webpack Code Splitting](https://webpack.js.org/guides/code-splitting/)
- [Webpack Runtime Chunk](https://webpack.js.org/configuration/optimization/#optimizationruntimechunk)
- [Project Frontend Conventions](../static/docs/FRONTEND_CONVENTIONS.md)
- [Build Workflow](./build-workflow.md)

---

## Lessons Learned

1. **Webpack chunk dependencies are implicit** - If your bundle uses splitChunks, the dependency on common.js isn't obvious until you look at the bundle's last lines

2. **Silent failures are the hardest** - No error messages meant extensive debugging to find the issue

3. **Browser caching is aggressive** - Even "hard refresh" sometimes isn't enough; "Disable cache" is essential

4. **Script loading order matters critically** - One missing script in the chain breaks everything downstream

5. **Development vs Production builds behave differently** - Always test in the same mode you'll deploy

---

## Quick Reference Commands

```bash
# Clean rebuild
rm -rf node_modules/.cache static/dist
npm run build -- --mode development

# Check what webpack generated
ls -lh static/dist/js/*.js

# Verify bundle contents
grep -c "MODULE" static/dist/js/your-bundle/main.js

# Restart Django
touch quality_management/wsgi.py

# Check manifest
cat static/dist/manifest.json | python3 -m json.tool
```

---

## Contact

For questions about this fix, refer to the git history for this file or the related commit messages.

**Last Updated**: November 24, 2024
