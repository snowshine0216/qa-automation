"""
Quick test script to verify the report_generator.py fix works correctly.
This tests the find_static_file function with both development and production scenarios.
"""

import sys
from pathlib import Path

# Add the project root to the path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Setup Django
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

from qm_app.utils.report_generator import find_static_file
from django.conf import settings


def test_find_static_file():
    """Test the find_static_file function"""
    print("Testing find_static_file function...")
    print(f"STATIC_ROOT: {settings.STATIC_ROOT}")
    print(f"BASE_DIR: {settings.BASE_DIR}")
    print()

    # Test CSS file
    print("1. Testing CSS file lookup:")
    css_path = find_static_file("dist/css/aba/report_styles*.css")
    if css_path:
        print(f"   ✅ Found: {css_path}")
        print(f"   Exists: {css_path.exists()}")
        if css_path.exists():
            file_size = css_path.stat().st_size
            print(f"   Size: {file_size} bytes")
    else:
        print("   ❌ Not found")
    print()

    # Test runtime JS
    print("2. Testing runtime.js lookup:")
    runtime_path = find_static_file("dist/js/runtime*.js")
    if runtime_path:
        print(f"   ✅ Found: {runtime_path}")
        print(f"   Exists: {runtime_path.exists()}")
    else:
        print("   ❌ Not found")
    print()

    # Test common JS
    print("3. Testing common.js lookup:")
    common_path = find_static_file("dist/js/common*.js")
    if common_path:
        print(f"   ✅ Found: {common_path}")
        print(f"   Exists: {common_path.exists()}")
    else:
        print("   ❌ Not found")
    print()

    # Test analytics JS
    print("4. Testing analytics report.js lookup:")
    analytics_path = find_static_file("dist/js/aba/analytics/report*.js")
    if analytics_path:
        print(f"   ✅ Found: {analytics_path}")
        print(f"   Exists: {analytics_path.exists()}")
    else:
        print("   ❌ Not found")
    print()

    # Test report main JS
    print("5. Testing report main.js lookup:")
    report_path = find_static_file("dist/js/aba/report/main*.js")
    if report_path:
        print(f"   ✅ Found: {report_path}")
        print(f"   Exists: {report_path.exists()}")
    else:
        print("   ❌ Not found")
    print()

    # Summary
    all_found = all([css_path, runtime_path, common_path, analytics_path, report_path])
    if all_found:
        print("✅ All static files found successfully!")
    else:
        print("⚠️  Some static files were not found. Check webpack build.")


if __name__ == "__main__":
    test_find_static_file()
