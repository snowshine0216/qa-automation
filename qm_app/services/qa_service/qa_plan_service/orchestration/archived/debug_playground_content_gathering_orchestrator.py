"""
Debug Playground for Content Gathering Orchestrator.

Run this file directly to test the orchestrator with REAL data.
Set breakpoints in the orchestrator or helper functions to step through the code.

Usage:
    python -m qm_app.services.qa_service.qa_plan_service.orchestration.debug_playground_content_gathering_orchestrator
"""
import asyncio
import sys
from pathlib import Path


# Add project root to path
project_root = Path(__file__).parents[5]
sys.path.insert(0, str(project_root))

from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import LocalStorageConfig
from qm_app.services.qa_service.qa_plan_service.storage.local_file_storage import LocalFileStorageService
from qm_app.services.qa_service.qa_plan_service.config.content_gathering_config import (
    ContentGatheringConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    MaterialURLs,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
    ContentGatheringOrchestrator,
)


async def main():
    """
    Main function to test content gathering orchestrator.

    This uses REAL Jira URLs to test the full flow.
    GitHub and Confluence URLs are placeholders - replace with real ones as needed.
    """
    print("=" * 80)
    print("Content Gathering Orchestrator - Debug Playground")
    print("=" * 80)
    print()

    # Initialize storage service
    storage = LocalFileStorageService(config=LocalStorageConfig("debug_content_gathering"))

    # Create config with moderate settings for testing
    config = ContentGatheringConfig(
        max_depth=2,  # Allow 2 levels of expansion
        max_urls_per_batch=5,  # Limit batch size
        max_total_urls=20,  # Prevent runaway expansion
        discover_prs_from_jira=True,  # Enable PR discovery
        discover_urls_from_confluence=True,  # Enable Confluence URL discovery
        high_signal_types=frozenset(["jira_url", "github_pr", "confluence_url"]),
    )

    # Create orchestrator
    orchestrator = ContentGatheringOrchestrator(
        storage=storage,
        config=config,
    )

    # Test Case 1: REAL Jira URLs with placeholder GitHub/Confluence
    # ================================================================
    # Replace these with actual Jira URLs from your system
    # These should be real issue keys that exist in your Jira instance

    materials = MaterialURLs(
        # REAL Jira URLs - Update these with actual issue keys from your Jira
        jira_urls=[
            # "https://strategyagile.atlassian.net/browse/BCIN-6587",  # Replace with real issue key
            # "https://strategyagile.atlassian.net/browse/BCIN-7060",  # Replace with real issue key
            # Add more real Jira URLs as needed
        ],

        # Placeholder GitHub PR URLs - Replace when testing GitHub integration
        github_urls=[
            # "https://github.com/mstr-kiai/mojojs/pull/8314",
            # "https://github.com/mstr-kiai/quality-tool-suite/pull/153",
        ],

        # Placeholder Confluence URLs - Replace when testing Confluence integration
        confluence_urls=[
            "https://microstrategy.atlassian.net/wiki/spaces/TPAC/pages/5578359311/BCIN-6637+Enhance+the+multi-form+attribute+support+in+modern+grid.",
            "https://microstrategy.atlassian.net/wiki/spaces/~6102bba3ec92ab007082a489/pages/5691999229/Inergate+the+Application+Content+Group+into+WebStation",
        ],
        figma_urls=["https://www.figma.com/design/6NDZn3SQVcwgeh9X3mDxyO/F44481--Support-display-dashboard-TOC-content-panel-horizontally-and-pinned-in-Library-Web-Consumpti?node-id=538-591&p=f"],
        external_urls=["https://antigravity.google/auth-success"],
    )

    # Generate session ID for this test run
    session_id = f"debug_{asyncio.get_event_loop().time():.0f}"

    print(f"Session ID: {session_id}")
    print(f"Config: max_depth={config.max_depth}, max_urls_per_batch={config.max_urls_per_batch}")
    print()
    print("Input URLs:")
    print(f"  Jira: {len(materials.jira_urls)} URLs")
    print(f"  GitHub: {len(materials.github_urls)} URLs")
    print(f"  Confluence: {len(materials.confluence_urls)} URLs")
    print()
    print("-" * 80)
    print("Starting content gathering...")
    print("-" * 80)
    print()

    # Execute gathering
    result = await orchestrator.gather_all_context(
        materials=materials,
        session_id=session_id,
    )

    # Display results
    print()
    print("=" * 80)
    print("RESULTS")
    print("=" * 80)
    print()

    if result.success:
        print("✅ Content gathering completed successfully!")
        print()

        manifest = result.manifest
        if manifest:
            stats = manifest.stats
            print(f"📊 Statistics:")
            print(f"  Total URLs processed: {stats.total_urls_processed}")
            print(f"  Successful fetches: {stats.successful_fetches}")
            print(f"  Failed fetches: {stats.failed_fetches}")
            print(f"  Batches executed: {stats.batches_executed}")
            print(f"  Total content: {stats.total_content_bytes:,} bytes ({stats.total_content_bytes / 1024:.2f} KB)")
            print(f"  Duration: {stats.duration_seconds:.2f} seconds")
            print(f"  Success rate: {stats.success_rate:.1f}%")
            print()

            print(f"📁 Raw Materials:")
            # print(f"  Total entries: {len(manifest.raw_materials)}")
            for entry in manifest.raw_materials:
                print(f"  - {entry.material_type}: {entry.file_path}")
                print(f"    Batch: {entry.batch_number}, Size: {entry.content_size_bytes:,} bytes")
            print()

            if manifest.errors:
                print(f"⚠️  Errors ({len(manifest.errors)}):")
                for error in manifest.errors:
                    print(f"  - {error}")
                print()

        print(f"📄 Manifest saved to: {result.design_artifact_path}")
        print()

        # Show where files are stored
        from qm_app.services.qa_service.qa_plan_service.storage.artifact_storage_service import (
            ArtifactStorageService,
        )
        base_path = ArtifactStorageService().get_session_directory(session_id)
        print(f"📂 All artifacts stored in: {base_path}")
        print()

    else:
        print("❌ Content gathering failed!")
        print(f"Error: {result.error_message}")
        print()

    print("=" * 80)
    print("Debug session complete. Check the files above for gathered content.")
    print("=" * 80)


if __name__ == "__main__":
    """
    Run this script directly to test the orchestrator.

    Before running:
    1. Update the jira_urls list with real Jira issue keys from your system
    2. Optionally add real GitHub PR URLs and Confluence page URLs
    3. Set breakpoints in content_gathering_orchestrator.py to step through
    4. Run with: python -m qm_app.services.qa_service.qa_plan_service.orchestration.debug_playground_content_gathering_orchestrator

    Or debug in VS Code:
    1. Open this file
    2. Set breakpoints in orchestrator or helper functions
    3. Press F5 to start debugging
    4. Step through the code to see how batches are processed
    """
    asyncio.run(main())
