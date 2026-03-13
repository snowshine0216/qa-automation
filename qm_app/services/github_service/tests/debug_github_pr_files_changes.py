"""
Debug Playground for PR Details Fetching with FileChangesFetchConfig

This script provides manual verification of:
- Enhanced PR fetching with commits and file details
- Author filtering via exclude_authors in FileChangesFetchConfig
- Parallel fetching and graceful error handling

Run with: `source .venv/bin/activate && python qm_app/services/github_service/tests/debug_github_pr_files_changes.py`
"""

import os
import sys
import asyncio
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[4]))

# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models
import django
django.setup()

from qm_app.services.github_service.models.models import FileChangesFetchConfig
from qm_app.services.github_service.github_pr_service import GitHubPRService

# Sample PR URLs for testing
SAMPLE_PRS = ['https://github.com/mstr-kiai/quality-tool-suite/pull/153']


async def github_pr_files_changes_async() -> None:
    """Demonstrate PR fetching with author filtering and file changes."""
    print("=" * 60)
    print("Begin Fetching Github PRs with Enhanced Details")
    print("=" * 60)

    # Create config with author filtering
    config = FileChangesFetchConfig()  # default config

    service = GitHubPRService()

    print(f"\nFetching {len(SAMPLE_PRS)} PRs with config:")
    print(f"  - fetch_file_changes: {config.fetch_file_changes}")
    print(f"  - max_commits_per_pr: {config.max_commits_per_pr}")
    print(f"  - exclude_authors: {config.exclude_authors}")
    print()

    # Fetch PRs with the enhanced config
    pr_data_list = await service.fetch_multiple_prs_async(
        SAMPLE_PRS,
        cache_enabled=False,  # Bypass cache for fresh results
        file_changes_config=config
    )

    # Process and display results
    for pr_data in pr_data_list:
        if pr_data.success:
            print(f"✅ PR #{pr_data.pr_number}: {pr_data.pr_title}")
            print(f"   Author: {pr_data.author or 'unknown'}")
            print(f"   State: {pr_data.state or 'unknown'}")
            print(f"   Excluded: {pr_data.excluded}")
            print(f"   Files: {pr_data.file_count}, +{pr_data.additions} -{pr_data.deletions}")
            if pr_data.commits:
                print(f"   Commits: {len(pr_data.commits)}")
            if pr_data.file_details:
                print(f"   File details: {len(pr_data.file_details)} files")
                txt = pr_data.to_text()
                print(txt[:1000])

            print()
        else:
            print(f"❌ PR {pr_data.pr_url}: {pr_data.error_message}")
            print()

    print("=" * 60)
    print("✅ All demonstrations completed successfully!")
    print("=" * 60)


def main() -> None:
    """Main entry point."""
    asyncio.run(github_pr_files_changes_async())


if __name__ == "__main__":
    main()
