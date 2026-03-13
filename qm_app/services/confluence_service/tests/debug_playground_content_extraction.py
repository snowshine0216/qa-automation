"""
Debug playground for content extraction.

Run with:
    python -m qm_app.services.confluence_service.tests.debug_playground_content_extraction

Or run directly:
    cd /path/to/qanalyst
    python qm_app/services/confluence_service/tests/debug_playground_content_extraction.py

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 12
"""

import sys
from pathlib import Path

# Add project root to path for direct execution
project_root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(project_root))

from qm_app.services.confluence_service.content_extraction.html_parser import (
    html_to_plain_text,
)
from qm_app.services.confluence_service.content_extraction.url_extractor import (
    extract_urls_from_html,
)
from qm_app.services.confluence_service.content_extraction.table_extractor import (
    extract_tables_from_html,
)


SAMPLE_HTML = """
<div>
    <h1>Feature Documentation</h1>
    <p>This feature allows users to <a href="https://docs.example.com">view documentation</a>.</p>
    <p>See also: <a href="https://DOCS.EXAMPLE.COM/api">API Reference</a> (case variation).</p>
    
    <h2>Screenshots</h2>
    <img src="https://cdn.example.com/screenshot1.png" alt="Main screen">
    <ac:image>
        <ri:attachment ri:filename="workflow-diagram.png"/>
    </ac:image>
    
    <h2>Requirements</h2>
    <table>
        <thead>
            <tr><th>Requirement</th><th>Priority</th><th>Status</th></tr>
        </thead>
        <tbody>
            <tr><td>Login</td><td>High</td><td>Done</td></tr>
            <tr><td>Dashboard</td><td>Medium</td><td>In Progress</td></tr>
        </tbody>
    </table>
    
    <h2>Additional Links</h2>
    <ul>
        <li><a href="https://github.com/example/repo">GitHub Repository</a></li>
        <li><a href="https://wiki.example.com/wiki/spaces/TEAM/page">Wiki Page</a></li>
        <li><a href="mailto:support@example.com">Contact Support</a></li>
    </ul>
    
    <script>alert('should be removed')</script>
    <style>.hidden { display: none; }</style>
    <noscript>Enable JavaScript</noscript>
</div>
"""


def main():
    """Main function to demonstrate content extraction capabilities."""
    print("=" * 60)
    print("CONTENT EXTRACTION DEBUG PLAYGROUND")
    print("=" * 60)

    # 1. Plain Text Extraction
    print("\n📝 PLAIN TEXT:")
    print("-" * 40)
    plain_text = html_to_plain_text(SAMPLE_HTML)
    print(plain_text[:500] + "..." if len(plain_text) > 500 else plain_text)
    print(f"\n[Total length: {len(plain_text)} characters]")

    # 2. Image Extraction
    # NOTE: Images are now extracted via Confluence Attachments API
    # Use ConfluenceService.extract_images_from_page_async(page_id) for real pages
    print("\n🖼️  IMAGES:")
    print("-" * 40)
    print("  Image extraction now uses Confluence Attachments API.")
    print("  For testing, use ConfluenceService.extract_images_from_page_async(page_id)")
    print("  See debug_playground_confluence_service.py for API-based extraction examples.")

    # 3. URL Extraction (case-insensitive dedup)
    print("\n🔗 URLS (deduplicated, case-insensitive):")
    print("-" * 40)
    urls = extract_urls_from_html(SAMPLE_HTML, case_insensitive_dedup=True)
    for i, (url, text, url_type) in enumerate(urls, 1):
        url_display = url[:50] + "..." if len(url) > 50 else url
        print(f"  {i}. [{url_type:10}] {text}")
        print(f"     {url_display}")
    print(f"\n[Total unique URLs: {len(urls)}]")

    # 4. URL Extraction (case-sensitive for comparison)
    print("\n🔗 URLS (case-sensitive, for comparison):")
    print("-" * 40)
    urls_cs = extract_urls_from_html(SAMPLE_HTML, case_insensitive_dedup=False)
    print(f"[Total URLs without dedup: {len(urls_cs)}]")

    # 5. Table Extraction
    print("\n📊 TABLES:")
    print("-" * 40)
    tables = extract_tables_from_html(SAMPLE_HTML)
    for i, table in enumerate(tables, 1):
        print(f"  Table {i}:")
        print(f"    Headers: {table['headers']}")
        print(f"    Rows: {len(table['rows'])}")
        for j, row in enumerate(table["rows"]):
            print(f"      Row {j + 1}: {row}")
        raw_json_preview = table["raw_json"][:100]
        print(f"    Compact JSON: {raw_json_preview}...")
    print(f"\n[Total tables: {len(tables)}]")

    # 6. Verification of non-content removal
    print("\n🧹 NON-CONTENT REMOVAL VERIFICATION:")
    print("-" * 40)
    should_be_removed = ["alert", "should be removed", "hidden", "display: none", "Enable JavaScript"]
    for item in should_be_removed:
        if item.lower() in plain_text.lower():
            print(f"  ❌ FAILED: '{item}' was NOT removed")
        else:
            print(f"  ✅ PASSED: '{item}' was removed")

    print("\n" + "=" * 60)
    print("EXTRACTION COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()
