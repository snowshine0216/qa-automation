"""
Django template tags for Webpack assets with cache busting
"""

import json
import os
from django import template
from django.conf import settings
from django.utils.safestring import mark_safe
import logging

register = template.Library()
logger = logging.getLogger(__name__)

# Cache the manifest
_manifest_cache = None


def load_manifest():
    """
    Load webpack manifest file
    Returns dict mapping bundle names to hashed filenames
    """
    global _manifest_cache

    # Use cache in production
    if _manifest_cache is not None and not settings.DEBUG:
        return _manifest_cache

    manifest_path = os.path.join(
        settings.BASE_DIR,
        'static',
        'dist',
        'manifest.json'
    )

    try:
        with open(manifest_path, 'r') as f:
            _manifest_cache = json.load(f)
            logger.info(f"Loaded webpack manifest with {len(_manifest_cache)} entries")
            return _manifest_cache
    except FileNotFoundError:
        logger.warning(f"Webpack manifest not found at {manifest_path}")
        return {}
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing webpack manifest: {e}")
        return {}


@register.simple_tag
def webpack_js(bundle_name, defer=True):
    """
    Load JavaScript bundle with cache busting

    Usage: {% webpack_js 'visual-diff/main' %}
    Output: <script type="module" src="/static/dist/js/visual-diff/main.a1b2c3d4.js"></script>
    """
    manifest = load_manifest()

    # Try multiple key patterns to support different bundle structures
    # Pattern 1: Direct key (for some bundles)
    # Pattern 2: With js/ prefix (standard pattern)
    keys_to_try = [
        f'{bundle_name}.js',      # Direct key: 'jira/ready-for-test.js'
        f'js/{bundle_name}.js',   # With js/ prefix: 'js/jira/ready-for-test.js'
    ]

    logger.debug(f"Looking for JS bundle '{bundle_name}' with keys: {keys_to_try}")

    for key in keys_to_try:
        if key in manifest:
            url = manifest[key]
            # Runtime must load synchronously, others can defer
            defer_attr = ' defer' if defer else ''
            return mark_safe(f'<script{defer_attr} src="{url}"></script>')

    # Fallback for development (when webpack hasn't run)
    fallback_url = f'/static/dist/js/{bundle_name}.js'
    logger.warning(f"Bundle '{bundle_name}' not found in manifest with keys {keys_to_try}, using fallback: {fallback_url}")
    defer_attr = ' defer' if defer else ''
    return mark_safe(f'<script{defer_attr} src="{fallback_url}"></script>')


@register.simple_tag
def webpack_css(bundle_name):
    """
    Load CSS bundle with cache busting

    Usage: {% webpack_css 'css/base' %} or {% webpack_css 'aba/user_analytics_dashboard' %}
    Output: <link rel="stylesheet" href="/static/dist/css/base.a1b2c3d4.css">
    """
    manifest = load_manifest()

    # Try multiple key patterns to support both global and feature-specific CSS
    # Pattern 1: Direct key (for feature-specific CSS like 'aba/user_analytics_dashboard')
    # Pattern 2: With css/ prefix (for global CSS like 'css/base')
    keys_to_try = [
        f'{bundle_name}.css',           # Direct key: 'aba/user_analytics_dashboard.css'
        f'css/{bundle_name}.css',       # With prefix: 'css/css/base.css'
    ]

    logger.debug(f"Looking for CSS bundle '{bundle_name}' with keys: {keys_to_try}")

    for key in keys_to_try:
        if key in manifest:
            url = manifest[key]
            logger.debug(f"Found CSS bundle '{bundle_name}' with key '{key}' -> {url}")
            return mark_safe(f'<link rel="stylesheet" href="{url}">')

    # Fallback for development
    fallback_url = f'/static/dist/css/{bundle_name}.css'
    logger.warning(f"CSS bundle '{bundle_name}' not found in manifest with keys {keys_to_try}, using fallback: {fallback_url}")
    logger.debug(f"Available manifest keys: {list(manifest.keys())}")
    return mark_safe(f'<link rel="stylesheet" href="{fallback_url}">')


@register.simple_tag
def webpack_preload(bundle_name, as_type='script'):
    """
    Preload webpack bundle for better performance

    Usage: {% webpack_preload 'visual-diff/main' 'script' %}
    Output: <link rel="preload" href="/static/dist/js/visual-diff/main.a1b2c3d4.js" as="script">
    """
    manifest = load_manifest()

    # Determine the key based on type
    if as_type == 'script':
        key = f'js/{bundle_name}.js'
    elif as_type == 'style':
        key = f'css/{bundle_name}.css'
    else:
        logger.error(f"Unknown preload type: {as_type}")
        return ''

    if key in manifest:
        url = manifest[key]
        return mark_safe(f'<link rel="preload" href="{url}" as="{as_type}">')

    return ''


@register.simple_tag
def webpack_prefetch(bundle_name, as_type='script'):
    """
    Prefetch webpack bundle for future navigation

    Usage: {% webpack_prefetch 'jira/main' 'script' %}
    """
    manifest = load_manifest()

    if as_type == 'script':
        key = f'js/{bundle_name}.js'
    elif as_type == 'style':
        key = f'css/{bundle_name}.css'
    else:
        return ''

    if key in manifest:
        url = manifest[key]
        return mark_safe(f'<link rel="prefetch" href="{url}" as="{as_type}">')

    return ''


@register.simple_tag
def clear_manifest_cache():
    """
    Clear the manifest cache (useful in development)

    Usage: {% clear_manifest_cache %}
    """
    global _manifest_cache
    _manifest_cache = None
    return ''
