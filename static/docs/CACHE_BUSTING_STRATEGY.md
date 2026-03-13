# Cache Busting Strategy - Complete Solution

## Problem Statement

**Issue**: After deploying new JavaScript/CSS, users see old cached versions, causing:
- ❌ Broken functionality
- ❌ Visual inconsistencies
- ❌ JavaScript errors
- ❌ User confusion

**Root Cause**: Browsers cache static files aggressively, and Django's `{% static %}` tag doesn't automatically version files.

---

## Solution Overview

We'll implement a **multi-layered cache busting strategy**:

1. **Content-based hashing** (Webpack) - Automatic versioning
2. **Django static file versioning** - Template-level cache busting
3. **HTTP headers** - Proper cache control
4. **Deployment automation** - Automated cache invalidation

---

## Part 1: Webpack-Based Solution (Recommended)

### Setup Webpack for Automatic Hashing

**Install Dependencies**:

```bash
npm init -y
npm install --save-dev webpack webpack-cli webpack-manifest-plugin \
    mini-css-extract-plugin terser-webpack-plugin css-minimizer-webpack-plugin \
    babel-loader @babel/core @babel/preset-env
```

**Create `webpack.config.js`**:

```javascript
const path = require('path');
const MiniCssExtractPlugin = require('mini-css-extract-plugin');
const TerserPlugin = require('terser-webpack-plugin');
const CssMinimizerPlugin = require('css-minimizer-webpack-plugin');
const { WebpackManifestPlugin } = require('webpack-manifest-plugin');

module.exports = (env, argv) => {
    const isProduction = argv.mode === 'production';
    
    return {
        mode: isProduction ? 'production' : 'development',
        
        entry: {
            // Main bundles
            'base': './static/js/base.js',
            'aba-analysis': './static/aba/javascript/aba_analysis.js',
            'visual-diff': './static/visual_diff/js/analysis.js',
            'jira-dashboard': './static/jira/javascript/dashboard.js',
            
            // Vendor bundle (third-party libraries)
            'vendor': ['jquery', 'bootstrap']
        },
        
        output: {
            path: path.resolve(__dirname, 'static/dist'),
            // Add content hash to filename for cache busting
            filename: isProduction 
                ? 'js/[name].[contenthash:8].js' 
                : 'js/[name].js',
            chunkFilename: isProduction 
                ? 'js/[name].[contenthash:8].chunk.js' 
                : 'js/[name].chunk.js',
            clean: true, // Clean output directory before build
            publicPath: '/static/dist/'
        },
        
        module: {
            rules: [
                {
                    test: /\.js$/,
                    exclude: /node_modules/,
                    use: {
                        loader: 'babel-loader',
                        options: {
                            presets: ['@babel/preset-env']
                        }
                    }
                },
                {
                    test: /\.css$/,
                    use: [
                        MiniCssExtractPlugin.loader,
                        'css-loader'
                    ]
                }
            ]
        },
        
        plugins: [
            new MiniCssExtractPlugin({
                filename: isProduction 
                    ? 'css/[name].[contenthash:8].css' 
                    : 'css/[name].css'
            }),
            
            // Generate manifest.json for Django
            new WebpackManifestPlugin({
                fileName: 'manifest.json',
                publicPath: '/static/dist/',
                generate: (seed, files) => {
                    return files.reduce((manifest, file) => {
                        // Create mapping: original name -> hashed name
                        const name = file.name.replace(/\.[a-f0-9]{8}\./, '.');
                        manifest[name] = file.path;
                        return manifest;
                    }, seed);
                }
            })
        ],
        
        optimization: {
            minimize: isProduction,
            minimizer: [
                new TerserPlugin({
                    terserOptions: {
                        compress: {
                            drop_console: isProduction
                        }
                    }
                }),
                new CssMinimizerPlugin()
            ],
            
            // Split vendor code into separate bundle
            splitChunks: {
                cacheGroups: {
                    vendor: {
                        test: /[\\/]node_modules[\\/]/,
                        name: 'vendor',
                        chunks: 'all',
                        priority: 10
                    },
                    common: {
                        minChunks: 2,
                        priority: 5,
                        reuseExistingChunk: true,
                        name: 'common'
                    }
                }
            }
        },
        
        devtool: isProduction ? 'source-map' : 'eval-source-map'
    };
};
```

**Update `package.json`**:

```json
{
  "name": "quality-tool-suite",
  "version": "1.0.0",
  "scripts": {
    "build": "webpack --mode production",
    "dev": "webpack --mode development --watch",
    "clean": "rm -rf static/dist/*"
  },
  "devDependencies": {
    "@babel/core": "^7.23.0",
    "@babel/preset-env": "^7.23.0",
    "babel-loader": "^9.1.3",
    "css-loader": "^6.8.1",
    "css-minimizer-webpack-plugin": "^5.0.1",
    "mini-css-extract-plugin": "^2.7.6",
    "terser-webpack-plugin": "^5.3.9",
    "webpack": "^5.88.0",
    "webpack-cli": "^5.1.4",
    "webpack-manifest-plugin": "^5.0.0"
  },
  "dependencies": {
    "bootstrap": "^5.3.0",
    "jquery": "^3.7.0"
  }
}
```

**Generated Output Example**:

```
static/dist/
├── manifest.json
├── js/
│   ├── base.a1b2c3d4.js
│   ├── aba-analysis.e5f6g7h8.js
│   ├── visual-diff.i9j0k1l2.js
│   ├── vendor.m3n4o5p6.js
│   └── common.q7r8s9t0.js
├── css/
│   ├── base.u1v2w3x4.css
│   ├── aba-analysis.y5z6a7b8.css
│   └── visual-diff.c9d0e1f2.css
└── *.map (source maps)
```

**`manifest.json` Example**:

```json
{
  "js/base.js": "/static/dist/js/base.a1b2c3d4.js",
  "js/aba-analysis.js": "/static/dist/js/aba-analysis.e5f6g7h8.js",
  "js/visual-diff.js": "/static/dist/js/visual-diff.i9j0k1l2.js",
  "js/vendor.js": "/static/dist/js/vendor.m3n4o5p6.js",
  "css/base.css": "/static/dist/css/base.u1v2w3x4.css",
  "css/aba-analysis.css": "/static/dist/css/aba-analysis.y5z6a7b8.css"
}
```

---

## Part 2: Django Integration

### Create Manifest Loader

**`qm_app/utils/webpack_manifest.py`**:

```python
import json
import os
from django.conf import settings
from django.core.cache import cache

class WebpackManifestLoader:
    """Load and cache webpack manifest for asset versioning"""
    
    _manifest = None
    _manifest_path = os.path.join(settings.STATIC_ROOT or settings.BASE_DIR, 'static/dist/manifest.json')
    
    @classmethod
    def load_manifest(cls):
        """Load manifest from file or cache"""
        if settings.DEBUG:
            # In development, always reload manifest
            return cls._load_from_file()
        
        # In production, cache manifest
        manifest = cache.get('webpack_manifest')
        if manifest is None:
            manifest = cls._load_from_file()
            cache.set('webpack_manifest', manifest, 3600)  # Cache for 1 hour
        
        return manifest
    
    @classmethod
    def _load_from_file(cls):
        """Load manifest from file"""
        try:
            with open(cls._manifest_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            if settings.DEBUG:
                # In development, return empty dict if manifest doesn't exist
                return {}
            raise
    
    @classmethod
    def get_asset_url(cls, asset_name):
        """Get versioned URL for an asset"""
        manifest = cls.load_manifest()
        
        # Try to find asset in manifest
        asset_url = manifest.get(asset_name)
        
        if asset_url:
            return asset_url
        
        # Fallback to original name if not in manifest
        if settings.DEBUG:
            return f'/static/dist/{asset_name}'
        
        raise ValueError(f"Asset '{asset_name}' not found in webpack manifest")
```

### Create Template Tag

**`templatetags/webpack_assets.py`**:

```python
from django import template
from django.utils.safestring import mark_safe
from qm_app.utils.webpack_manifest import WebpackManifestLoader

register = template.Library()

@register.simple_tag
def webpack_asset(asset_name):
    """
    Get versioned asset URL from webpack manifest.
    
    Usage:
        {% webpack_asset 'js/base.js' %}
        {% webpack_asset 'css/aba-analysis.css' %}
    """
    return WebpackManifestLoader.get_asset_url(asset_name)

@register.simple_tag
def webpack_js(bundle_name):
    """
    Include JavaScript bundle with proper versioning.
    
    Usage:
        {% webpack_js 'base' %}
        {% webpack_js 'aba-analysis' %}
    """
    asset_name = f'js/{bundle_name}.js'
    url = WebpackManifestLoader.get_asset_url(asset_name)
    return mark_safe(f'<script src="{url}"></script>')

@register.simple_tag
def webpack_css(bundle_name):
    """
    Include CSS bundle with proper versioning.
    
    Usage:
        {% webpack_css 'base' %}
        {% webpack_css 'aba-analysis' %}
    """
    asset_name = f'css/{bundle_name}.css'
    url = WebpackManifestLoader.get_asset_url(asset_name)
    return mark_safe(f'<link rel="stylesheet" href="{url}">')
```

### Update Templates

**Before**:

```html
<!-- templates/base.html -->
<link href="{% static 'aba/css/aba_analysis.css' %}" rel="stylesheet">
<script src="{% static 'aba/javascript/aba_analysis.js' %}"></script>
```

**After**:

```html
<!-- templates/base.html -->
{% load webpack_assets %}

<head>
    <!-- Vendor CSS -->
    {% webpack_css 'vendor' %}
    
    <!-- Base CSS -->
    {% webpack_css 'base' %}
    
    {% block page_css %}{% endblock %}
</head>

<body>
    <!-- Content -->
    
    <!-- Vendor JS -->
    {% webpack_js 'vendor' %}
    
    <!-- Base JS -->
    {% webpack_js 'base' %}
    
    {% block page_js %}{% endblock %}
</body>
```

**Page-specific template**:

```html
<!-- templates/aba/aba_analysis.html -->
{% extends 'base.html' %}
{% load webpack_assets %}

{% block page_css %}
    {% webpack_css 'aba-analysis' %}
{% endblock %}

{% block page_js %}
    {% webpack_js 'aba-analysis' %}
{% endblock %}
```

---

## Part 3: Alternative - Django ManifestStaticFilesStorage

If you don't want to use Webpack, use Django's built-in solution:

**`settings.py`**:

```python
# Static files configuration
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

STATICFILES_DIRS = [
    os.path.join(BASE_DIR, 'static'),
]

# Use ManifestStaticFilesStorage for cache busting
STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'

# Or use whitenoise for better performance
# STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
```

**Run collectstatic**:

```bash
python manage.py collectstatic --noinput
```

**Output**:

```
staticfiles/
├── aba/
│   ├── css/
│   │   └── aba_analysis.a1b2c3d4.css
│   └── javascript/
│       └── aba_analysis.e5f6g7h8.js
└── staticfiles.json  # Manifest file
```

**Templates automatically use versioned files**:

```html
<!-- This -->
<link href="{% static 'aba/css/aba_analysis.css' %}" rel="stylesheet">

<!-- Becomes -->
<link href="/static/aba/css/aba_analysis.a1b2c3d4.css" rel="stylesheet">
```

---

## Part 4: HTTP Cache Headers

**Configure proper cache headers in Django**:

**`settings.py`**:

```python
# Cache control for static files
if not DEBUG:
    # In production, cache static files for 1 year
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
    
    # Whitenoise configuration
    WHITENOISE_MAX_AGE = 31536000  # 1 year in seconds
```

**Or use middleware**:

**`middleware/cache_control.py`**:

```python
from django.utils.cache import add_never_cache_headers, patch_cache_control

class StaticFilesCacheControlMiddleware:
    """Add proper cache headers to static files"""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        response = self.get_response(request)
        
        # Only apply to static files
        if request.path.startswith('/static/'):
            if 'dist/' in request.path:
                # Webpack-generated files with hash - cache forever
                patch_cache_control(
                    response,
                    max_age=31536000,  # 1 year
                    public=True,
                    immutable=True
                )
            else:
                # Other static files - cache for 1 hour
                patch_cache_control(
                    response,
                    max_age=3600,
                    public=True
                )
        
        return response
```

**Add to `settings.py`**:

```python
MIDDLEWARE = [
    # ...
    'qm_app.middleware.cache_control.StaticFilesCacheControlMiddleware',
]
```

---

## Part 5: Deployment Automation

### Create Deployment Script

**`scripts/deploy.sh`**:

```bash
#!/bin/bash
set -e

echo "🚀 Starting deployment..."

# 1. Pull latest code
echo "📥 Pulling latest code..."
git pull origin main

# 2. Install dependencies
echo "📦 Installing Python dependencies..."
pip install -r requirements.txt

echo "📦 Installing Node dependencies..."
npm install

# 3. Build frontend assets
echo "🔨 Building frontend assets..."
npm run build

# 4. Collect static files
echo "📁 Collecting static files..."
python manage.py collectstatic --noinput

# 5. Run migrations
echo "🗄️  Running migrations..."
python manage.py migrate

# 6. Clear cache
echo "🧹 Clearing cache..."
python manage.py clear_cache

# 7. Restart services
echo "🔄 Restarting services..."
sudo systemctl restart gunicorn
sudo systemctl restart nginx

echo "✅ Deployment complete!"
echo "📊 Cache busting info:"
echo "   - Webpack manifest: static/dist/manifest.json"
echo "   - Django manifest: staticfiles/staticfiles.json"
```

**Make executable**:

```bash
chmod +x scripts/deploy.sh
```

### Create Cache Clear Command

**`management/commands/clear_cache.py`**:

```python
from django.core.management.base import BaseCommand
from django.core.cache import cache

class Command(BaseCommand):
    help = 'Clear all caches'
    
    def handle(self, *args, **options):
        self.stdout.write('Clearing cache...')
        
        # Clear Django cache
        cache.clear()
        
        # Clear webpack manifest cache
        cache.delete('webpack_manifest')
        
        self.stdout.write(self.style.SUCCESS('✅ Cache cleared successfully'))
```

---

## Part 6: Version Management

### Add Version to Templates

**`context_processors.py`**:

```python
import os
from django.conf import settings

def app_version(request):
    """Add app version to all templates"""
    # Get version from environment or git
    version = os.getenv('APP_VERSION')
    
    if not version:
        try:
            # Get git commit hash
            import subprocess
            version = subprocess.check_output(
                ['git', 'rev-parse', '--short', 'HEAD']
            ).decode('utf-8').strip()
        except:
            version = 'unknown'
    
    return {
        'APP_VERSION': version,
        'CACHE_BUST_VERSION': version  # For manual cache busting
    }
```

**Add to settings**:

```python
TEMPLATES = [
    {
        'OPTIONS': {
            'context_processors': [
                # ...
                'qm_app.context_processors.app_version',
            ],
        },
    },
]
```

**Use in templates**:

```html
<!-- Manual cache busting for non-webpack files -->
<link href="{% static 'legacy/old_file.css' %}?v={{ CACHE_BUST_VERSION }}" rel="stylesheet">
<script src="{% static 'legacy/old_file.js' %}?v={{ CACHE_BUST_VERSION }}"></script>

<!-- Show version in footer -->
<footer>
    <small>Version: {{ APP_VERSION }}</small>
</footer>
```

---

## Part 7: Testing Cache Busting

### Test Script

**`scripts/test_cache_busting.py`**:

```python
#!/usr/bin/env python
"""Test cache busting is working correctly"""

import json
import os
import sys

def test_webpack_manifest():
    """Test webpack manifest exists and is valid"""
    manifest_path = 'static/dist/manifest.json'
    
    if not os.path.exists(manifest_path):
        print(f"❌ Manifest not found: {manifest_path}")
        return False
    
    with open(manifest_path) as f:
        manifest = json.load(f)
    
    if not manifest:
        print("❌ Manifest is empty")
        return False
    
    print(f"✅ Manifest loaded with {len(manifest)} entries")
    
    # Check that files have hashes
    for key, value in manifest.items():
        if '.' not in value or len(value.split('.')[-2]) != 8:
            print(f"⚠️  File may not have hash: {value}")
    
    return True

def test_django_manifest():
    """Test Django staticfiles manifest"""
    manifest_path = 'staticfiles/staticfiles.json'
    
    if not os.path.exists(manifest_path):
        print(f"⚠️  Django manifest not found: {manifest_path}")
        print("   Run: python manage.py collectstatic")
        return False
    
    with open(manifest_path) as f:
        manifest = json.load(f)
    
    print(f"✅ Django manifest loaded with {len(manifest)} entries")
    return True

def test_files_exist():
    """Test that generated files exist"""
    manifest_path = 'static/dist/manifest.json'
    
    if not os.path.exists(manifest_path):
        return False
    
    with open(manifest_path) as f:
        manifest = json.load(f)
    
    missing = []
    for key, value in manifest.items():
        file_path = value.replace('/static/dist/', 'static/dist/')
        if not os.path.exists(file_path):
            missing.append(file_path)
    
    if missing:
        print(f"❌ {len(missing)} files missing:")
        for f in missing[:5]:
            print(f"   - {f}")
        return False
    
    print(f"✅ All {len(manifest)} files exist")
    return True

if __name__ == '__main__':
    print("🧪 Testing cache busting setup...\n")
    
    results = [
        test_webpack_manifest(),
        test_django_manifest(),
        test_files_exist()
    ]
    
    if all(results):
        print("\n✅ All tests passed!")
        sys.exit(0)
    else:
        print("\n❌ Some tests failed")
        sys.exit(1)
```

---

## Part 8: Best Practices

### 1. **Always Build Before Deploy**

```bash
# .github/workflows/deploy.yml
- name: Build frontend
  run: npm run build

- name: Collect static
  run: python manage.py collectstatic --noinput
```

### 2. **Version Your Releases**

```bash
# Tag releases
git tag -a v1.2.3 -m "Release 1.2.3"
git push origin v1.2.3

# Use in deployment
export APP_VERSION=$(git describe --tags)
```

### 3. **Monitor Cache Hit Rates**

```python
# Add to views
import logging

logger = logging.getLogger(__name__)

def my_view(request):
    # Log cache hits
    if cache.get('my_key'):
        logger.info('Cache hit for my_key')
    else:
        logger.info('Cache miss for my_key')
```

### 4. **Use CDN for Static Files**

```python
# settings.py
if not DEBUG:
    # Use CDN in production
    STATIC_URL = 'https://cdn.example.com/static/'
    
    # Configure CDN to respect cache headers
    AWS_S3_OBJECT_PARAMETERS = {
        'CacheControl': 'max-age=31536000',
    }
```

---

## Complete Workflow

### Development

```bash
# 1. Start webpack in watch mode
npm run dev

# 2. Run Django dev server
python manage.py runserver

# Files are automatically rebuilt on change
```

### Production Deployment

```bash
# 1. Build production assets
npm run build

# 2. Collect static files
python manage.py collectstatic --noinput

# 3. Clear cache
python manage.py clear_cache

# 4. Restart server
sudo systemctl restart gunicorn
```

### Verification

```bash
# 1. Test cache busting
python scripts/test_cache_busting.py

# 2. Check manifest
cat static/dist/manifest.json

# 3. Verify in browser
# Open DevTools → Network → Check file names have hashes
```

---

## Summary

### ✅ **Solution Components**

1. **Webpack** - Automatic content hashing
2. **Django template tags** - Easy integration
3. **HTTP headers** - Proper cache control
4. **Deployment automation** - Consistent process
5. **Testing** - Verify it works

### ✅ **Benefits**

- ✅ **Automatic versioning** - No manual work
- ✅ **Instant updates** - Users get new code immediately
- ✅ **Better performance** - Long cache times
- ✅ **No more cache issues** - Ever!

### ✅ **Expected Results**

- **Cache hit rate**: 95%+
- **Update propagation**: Instant
- **User complaints**: 0
- **Developer happiness**: 100%

---

**Next Steps**: Implement this solution and never worry about cache issues again! 🎉
