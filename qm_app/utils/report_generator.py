from pathlib import Path
from django.template.loader import render_to_string
from django.conf import settings
from django.middleware.csrf import get_token
from django.test import RequestFactory


def find_static_file(pattern: str) -> Path | None:
    """
    Find a static file using Django's static file finders.
    Handles both development (static/) and production (staticfiles/ with hashed names).

    Args:
        pattern: File pattern to search for (e.g., "dist/css/aba/report_styles*.css")

    Returns:
        Path object if file is found, None otherwise
    """
    import logging
    logger = logging.getLogger(__name__)

    # Try using Django's static file finders first (works in both dev and prod)
    # For production with hashed names, we need to search in STATIC_ROOT
    if hasattr(settings, 'STATIC_ROOT') and settings.STATIC_ROOT:
        static_root = Path(settings.STATIC_ROOT)
        if static_root.exists():
            # Use glob to find files matching the pattern (handles hashed names)
            matches = list(static_root.glob(pattern))
            if matches:
                logger.debug(f"Found static file in STATIC_ROOT: {matches[0]}")
                return matches[0]
            else:
                logger.debug(f"No matches in STATIC_ROOT for pattern: {pattern}")
        else:
            logger.debug(f"STATIC_ROOT does not exist: {static_root}")

    # Fallback to development static directory with glob pattern support
    dev_static_dir = Path(settings.BASE_DIR) / "static"
    if dev_static_dir.exists():
        # Try glob pattern first (handles hashed names in static/dist/)
        matches = list(dev_static_dir.glob(pattern))
        if matches:
            logger.debug(f"Found static file in dev static dir: {matches[0]}")
            return matches[0]

        # Fallback to exact path (without glob, for development non-hashed files)
        dev_static_path = dev_static_dir / pattern.replace('*', '')
        if dev_static_path.exists():
            logger.debug(f"Found static file at exact path: {dev_static_path}")
            return dev_static_path

    logger.warning(f"Static file not found for pattern: {pattern}")
    return None


def generate_standalone_html(template_name: str, context: dict) -> str:
    """
    Generate standalone HTML with embedded CSS and JS from webpack bundles.
    Works in both development and production environments with hashed filenames.

    Args:
        template_name: The template to render
        context: Template context data

    Returns:
        HTML string with embedded CSS and JS
    """
    import logging
    logger = logging.getLogger(__name__)

    # Read CSS content from webpack-built file (handles hashed names in production)
    css_path = find_static_file("dist/css/aba/report_styles*.css")
    css_content = ""
    if css_path and css_path.exists():
        with open(css_path, 'r', encoding='utf-8') as f:
            css_content = f.read()
        logger.debug(f"Loaded CSS content from {css_path} ({len(css_content)} bytes)")
    else:
        # Log warning if CSS file not found
        logger.warning("CSS file not found. Searched pattern: dist/css/aba/report_styles*.css")

    # Read webpack runtime and common chunks (required for module system)
    runtime_js_path = find_static_file("dist/js/runtime*.js")
    common_js_path = find_static_file("dist/js/common*.js")

    runtime_js_content = ""
    if runtime_js_path and runtime_js_path.exists():
        with open(runtime_js_path, 'r', encoding='utf-8') as f:
            runtime_js_content = f.read()

    common_js_content = ""
    if common_js_path and common_js_path.exists():
        with open(common_js_path, 'r', encoding='utf-8') as f:
            common_js_content = f.read()

    # Read Analytics JS content from webpack bundle (replaces old useranalytics.js)
    analytics_js_path = find_static_file("dist/js/aba/analytics/report*.js")
    analytics_js_content = ""
    if analytics_js_path and analytics_js_path.exists():
        with open(analytics_js_path, 'r', encoding='utf-8') as f:
            analytics_js_content = f.read()

    # Read Report Scripts JS content from webpack bundle (replaces old report_scripts.js)
    report_js_path = find_static_file("dist/js/aba/report/main*.js")
    report_js_content = ""
    if report_js_path and report_js_path.exists():
        with open(report_js_path, 'r', encoding='utf-8') as f:
            report_js_content = f.read()

    # Generate a CSRF token for the standalone report
    # Create a fake request to generate CSRF token
    factory = RequestFactory()
    fake_request = factory.get('/')
    csrf_token = get_token(fake_request)

    # Combine JS content: runtime -> common -> analytics -> report
    # Order matters for webpack module system to work correctly
    combined_js = f"{runtime_js_content}\n\n{common_js_content}\n\n{analytics_js_content}\n\n{report_js_content}"

    # Add CSS, JS content, and CSRF token to context
    context.update({
        'embedded_css': css_content,
        'embedded_analytics_js': analytics_js_content,  # Keep for backward compatibility
        'embedded_js': combined_js,  # All JS combined in correct order
        'csrf_token': csrf_token
    })

    # Render the template
    return render_to_string(template_name, context)
