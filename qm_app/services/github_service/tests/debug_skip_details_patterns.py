"""
Debug script to verify skip_details_patterns functionality.

This script tests the two-tier exclusion mechanism with real GitHub API calls:
1. exclude_patterns: Files completely excluded from results
2. skip_details_patterns: Files included with metadata only (no patch)

Usage:
    source .venv/bin/activate
    python qm_app/services/github_service/tests/debug_skip_details_patterns.py

Expected Output:
    - Python/TypeScript files: FULL (with patch content)
    - Markdown/CSS files: METADATA ONLY (no patch)
    - Lock/minified files: Not shown (excluded)
"""
import asyncio
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[4]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import FileChangesFetchConfig


def print_section(title: str):
    """Print a formatted section header."""
    print("\n" + "=" * 60)
    print(f" {title}")
    print("=" * 60)


def print_file_result(file_change, config: FileChangesFetchConfig):
    """Print file result with inclusion mode."""
    mode = config.get_file_inclusion_mode(file_change.filename)
    has_patch = file_change.patch is not None

    # Color coding for terminal
    if mode == 'exclude':
        status = "EXCLUDED"
    elif has_patch:
        status = "FULL"
    else:
        status = "METADATA ONLY"

    patch_size = len(file_change.patch) if file_change.patch else 0
    print(f"  [{status:13}] {file_change.filename}")
    print(f"                 Status: {file_change.status}, +{file_change.additions}/-{file_change.deletions}")
    if has_patch:
        print(f"                 Patch size: {patch_size} bytes")


async def test_with_config(
    service: GitHubPRService,
    pr_url: str,
    config: FileChangesFetchConfig,
    test_name: str
):
    """Run a test with specific configuration."""
    print_section(test_name)
    print(f"PR URL: {pr_url}")
    print(f"exclude_patterns: {config.exclude_patterns}")
    print(f"skip_details_patterns: {config.skip_details_patterns}")

    try:
        results = await service.fetch_multiple_prs_async(
            pr_urls=[pr_url],
            cache_enabled=False,
            file_changes_config=config
        )

        for pr_data in results:
            if pr_data.success and pr_data.file_details:
                print(f"\nPR: {pr_data.pr_title}")
                print(f"Author: {pr_data.author}")
                print(f"Total files in result: {len(pr_data.file_details)}")
                print(f"Total additions: {pr_data.additions}")
                print(f"Total deletions: {pr_data.deletions}")
                print("\nFile Details:")

                for file in pr_data.file_details:
                    print_file_result(file, config)

                # Summary statistics
                full_count = sum(1 for f in pr_data.file_details if f.patch is not None)
                metadata_only_count = sum(1 for f in pr_data.file_details if f.patch is None)
                print(f"\n  Summary: {full_count} full, {metadata_only_count} metadata-only")

            elif pr_data.success:
                print(f"\nPR: {pr_data.pr_title} (no file details)")
            else:
                print(f"\nFailed to fetch: {pr_data.error_message}")

    except Exception as e:
        print(f"Error: {e}")


async def main():
    """Main entry point for debug script."""
    print_section("GitHub PR Skip Details Patterns Debug Script")

    service = GitHubPRService()

    # Example PR URL - replace with a real PR for testing
    # This should be a PR with various file types: .py, .md, .lock, .tsx, etc.
    pr_url = "https://github.com/mstr-kiai/quality-tool-suite/pull/153"

    # Test 1: Default config (no skip_details_patterns)
    config_default = FileChangesFetchConfig(
        fetch_file_changes=True
    )
    await test_with_config(
        service, pr_url, config_default,
        "Test 1: Default Config (all patches fetched)"
    )

    # Test 2: Skip markdown files
    config_skip_md = FileChangesFetchConfig(
        fetch_file_changes=True,
        skip_details_patterns=('*.md', '*.txt')
    )
    await test_with_config(
        service, pr_url, config_skip_md,
        "Test 2: Skip Markdown/Text Patches"
    )

    # Test 3: Skip docs and CSS
    config_skip_docs = FileChangesFetchConfig(
        fetch_file_changes=True,
        skip_details_patterns=('*.md', '*.css', '*.html', 'docs/*', '*.yaml')
    )
    await test_with_config(
        service, pr_url, config_skip_docs,
        "Test 3: Skip Docs and Styling Patches"
    )

    # Test 4: Combined exclude and skip_details
    config_combined = FileChangesFetchConfig(
        fetch_file_changes=True,
        exclude_patterns=(
            '*.lock',
            'package-lock.json',
            'yarn.lock',
            '*.min.js',
            '*.min.css',
            '*.map'
        ),
        skip_details_patterns=(
            '*.md',
            '*.txt',
            '*.css',
            'docs/*',
            'LICENSE*',
            'CHANGELOG*',
            '*.yaml'
        )
    )
    await test_with_config(
        service, pr_url, config_combined,
        "Test 4: Combined Exclude + Skip Details (Recommended Config)"
    )

    # Test 5: Model method verification
    print_section("Test 5: Model Method Verification")
    config = config_combined

    test_files = [
        "src/api.py",           # Should be: full
        "README.md",            # Should be: metadata_only
        "package-lock.json",    # Should be: exclude
        "styles.css",           # Should be: metadata_only
        "docs/API.md",          # Should be: metadata_only
        "bundle.min.js",        # Should be: exclude
        "main.tsx",             # Should be: full
    ]

    for filename in test_files:
        mode = config.get_file_inclusion_mode(filename)
        print(f"  {filename:30} -> {mode}")

    print_section("Debug Script Complete")


if __name__ == "__main__":
    asyncio.run(main())
